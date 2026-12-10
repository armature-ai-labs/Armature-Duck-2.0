# -*- coding: utf-8 -*-
"""Read the IMU daughterboard (ID 200) over the servo TTL bus. Defaults to Feetech 56/15; supports DXL2 124/12.

Servos and IMU may use different bus protocols: servo telemetry is still decoded via
Feetech SCS while the IMU block is handled here.
Validation rules for the 15-byte Feetech block match the controller (duck-control
imu.rs / bus.rs) and tools/imu200/imu200.py:

- All-zero quaternion -> fusion not ready (controller reuses previous frame, not counted as ready)
- Non-finite / norm^2 > 1.02 -> controller rejects frame
- First 12 bytes identical for 25 consecutive frames -> controller reports orientation is frozen
- Reserved byte (byte 14) must be 0; status BIT1/BIT2 indicate board-reported faults

If the board misses 5 consecutive reads, it is excluded from sync_read and probed every 2s
via standalone PING. Feetech mode uses a combined sync_read for IMU + servos; DXL2 mode reads
IMU and servos in separate transactions (servos always use Feetech).
"""
import math
import struct
import threading
import time

from imu_bridge import BridgeError, HOST_STALE_MS, decode_quaternion, empty_frame

IMU_ID = 200
FEETECH_BLOCK_ADDR = 56
FEETECH_BLOCK_LEN = 15
DXL2_BLOCK_ADDR = 124
DXL2_BLOCK_LEN = 12
BLOCK_ADDR = FEETECH_BLOCK_ADDR
BLOCK_LEN = FEETECH_BLOCK_LEN
WINDOW = 12               # Controller checks only the first 12 bytes; StaleImuTracker compares those 12 bytes
FROZEN_FRAMES = 25        # bus.rs: 25 identical consecutive frames triggers frozen error
GYRO_DPS_PER_LSB = 0.0175
MISS_DEGRADE = 5          # Consecutive missed frames before excluding ID 200 from sync_read
RETRY_S = 2.0             # Interval between standalone PING probes while excluded

BIT_FUSION_NOT_READY = 0x01
BIT_IMU_COMM_FAIL = 0x02
BIT_SELF_TEST_FAIL = 0x04
BIT_READER_TOO_SLOW = 0x08
SLOW_READER_HZ = 30      # Firmware BIT3 = >4 refreshes between reads (at 120 Hz sampling) ~= slower than 30 Hz


def decode_block(block):
    """Decode a 15-byte Feetech block or 12-byte DXL2 block without coordinate transforms."""
    if len(block) not in (FEETECH_BLOCK_LEN, DXL2_BLOCK_LEN):
        raise BridgeError(f"Block length {len(block)}, expected 12 (DXL2) or 15 (Feetech)")
    gyro = struct.unpack_from("<3h", block, 0)
    packed = struct.unpack_from("<3H", block, 6)
    is_dxl2 = len(block) == DXL2_BLOCK_LEN
    return {"gyro_raw": list(gyro), "gyro_dps": [v * GYRO_DPS_PER_LSB for v in gyro],
            "quat_fp16": list(packed), "counter": None if is_dxl2 else block[12],
            "bits": 0 if is_dxl2 else block[13], "reserved": 0 if is_dxl2 else block[14],
            "window": bytes(block[:WINDOW])}


class BusImuService:
    """Same interface as BridgeService (start/stop/get_status), fed by server state polling."""

    demo = False
    backend = "bus"

    def __init__(self, poll_hz=None, protocol="feetech"):
        # Console polls at poll_hz (default 10 Hz in older setups). Below 30 Hz BIT3 is always set due to slow console polling, so suppress warning.
        self.poll_hz = poll_hz
        self.protocol = protocol
        self.lock = threading.Lock()
        self.frame = self._frame("disconnected", "Waiting for first sync_read with ID 200.")
        self.last_publish = time.monotonic()
        self.misses = 0
        self.total_misses = 0
        self.excluded_since = None       # Timestamp when excluded from sync_read; None = included
        self.last_probe = None
        self.last_window = None
        self.same_run = 0
        self.previous_ok = None
        self.smooth_hz = 0.0
        self.frames = 0

    # ---- Lifecycle: no dedicated thread; matches BridgeService interface ----
    def start(self):
        pass

    def stop(self):
        pass

    def set_protocol(self, protocol):
        if protocol not in ("dxl2", "feetech"):
            raise ValueError(f"Unsupported IMU bus protocol: {protocol}")
        with self.lock:
            if protocol == self.protocol:
                return False
            self.protocol = protocol
            self.misses = 0
            self.excluded_since = None
            self.last_probe = None
            self.last_window = None
            self.same_run = 0
            self.previous_ok = None
            self.smooth_hz = 0.0
            self.frame = self._frame("disconnected", f"Switched to {protocol}, waiting for ID 200 reply.")
            self.last_publish = time.monotonic()
        return True

    def _frame(self, status, message, **extra):
        frame = empty_frame("live", status, message)
        frame.update(backend="bus", probe_name="Servo Bus ID 200", **extra)
        return frame

    def _publish(self, frame):
        frame["timestamp_ms"] = int(time.time() * 1000)
        with self.lock:
            self.frame = frame
            self.last_publish = time.monotonic()

    def get_status(self):
        with self.lock:
            result = dict(self.frame)
            elapsed_ms = (time.monotonic() - self.last_publish) * 1000
        if result["live"] and elapsed_ms >= HOST_STALE_MS:
            result.update(status="stale", live=False, quaternion_xyzw=None, gyro_dps=None, hz=0.0,
                          message="Bus polling stopped (no web client connected or calibration in progress); attitude paused.")
        return result

    # ---- Polling side ----
    def include_in_sync(self):
        """Whether this sync_read frame should include ID 200."""
        return self.excluded_since is None

    def due_probe(self, now=None):
        """While excluded, return True when it is time for a standalone PING to ID 200."""
        if self.excluded_since is None:
            return False
        now = time.monotonic() if now is None else now
        if self.last_probe is None or now - self.last_probe >= RETRY_S:
            self.last_probe = now
            return True
        return False

    def probe_result(self, answered):
        """Handle standalone PING result: restore to sync_read if answered. Returns True if restored."""
        if answered and self.excluded_since is not None:
            self.excluded_since = None
            self.misses = 0
            self._publish(self._frame("disconnected", "ID 200 replied to PING; re-including in next sync_read."))
            return True
        return False

    def feed(self, block, now=None):
        """block = 15/12 bytes from ID 200, or None if missing/skipped. Returns generated frame."""
        now = time.monotonic() if now is None else now
        if block is None:
            self.misses += 1
            self.total_misses += 1
            if self.misses >= MISS_DEGRADE and self.excluded_since is None:
                self.excluded_since = now
            frame = self._frame("disconnected",
                                f"ID 200 missed {self.misses} consecutive frames: check board power, bus wiring (J1/J2 DATA), "
                                f"and IMU protocol (current: {self.protocol}); servos read separately, standalone PING every {RETRY_S:.0f}s.",
                                misses=self.total_misses)
            self._publish(frame)
            return frame
        self.misses = 0
        self.excluded_since = None
        d = decode_block(block)
        extra = {"connected": True, "sample_count": d["counter"], "raw_gyro": d["gyro_raw"],
                 "quat_fp16": d["quat_fp16"], "status_bits": d["bits"] if self.protocol != "dxl2" else None,
                 "misses": self.total_misses,
                 "errors": {"imu": d["bits"] & (BIT_IMU_COMM_FAIL | BIT_SELF_TEST_FAIL), "spi": None,
                            "fifo": None, "quaternion": None, "recovery": None}}
        self.same_run = self.same_run + 1 if d["window"] == self.last_window else 0
        self.last_window = d["window"]
        if d["reserved"] != 0:
            frame = self._frame("error", f"Reserved byte (byte 14) is {d['reserved']}, expected 0 per bus protocol §3.", **extra)
        elif d["bits"] & BIT_SELF_TEST_FAIL:
            frame = self._frame("error", "Board reports IMU self-test failure (BIT2, invalid WHO_AM_I): check IMU chip soldering.", **extra)
        elif d["bits"] & BIT_IMU_COMM_FAIL:
            frame = self._frame("error", "Board reports IMU chip communication failure (BIT1: SPI/reset/config/FIFO/stale data).", **extra)
        elif not any(d["quat_fp16"]) or d["bits"] & BIT_FUSION_NOT_READY:
            frame = self._frame("stale", "IMU fusion not ready (all-zero quaternion / BIT0); normal within ~0.5s of power-up.", **extra)
        elif self.same_run + 1 >= FROZEN_FRAMES:
            frame = self._frame("stale", f"First 12 bytes identical for {self.same_run + 1} consecutive frames: controller will report orientation is frozen. "
                                "Real sensor noise toggles low bits at rest; firmware must not smooth or quantize gyro.", **extra)
        else:
            try:
                quaternion = decode_quaternion(tuple(d["quat_fp16"]))
            except BridgeError as exc:
                frame = self._frame("error", f"Quaternion rejected by controller: {exc}", **extra)
            else:
                if self.previous_ok is not None:
                    instant = 1.0 / max(1e-4, now - self.previous_ok)
                    self.smooth_hz = instant if self.smooth_hz == 0 else self.smooth_hz * 0.8 + instant * 0.2
                self.previous_ok = now
                slow = ("; BIT3: >4 refreshes between reads, polling too slow"
                        if d["bits"] & BIT_READER_TOO_SLOW
                        and (self.poll_hz is None or self.poll_hz >= SLOW_READER_HZ) else "")
                frame = self._frame("live", "Reading ID 200 from servo bus (same sync_read as controller)" + slow + ".",
                                    live=True, quaternion_xyzw=quaternion, gyro_dps=d["gyro_dps"],
                                    hz=round(self.smooth_hz, 1), age_ms=None, **extra)
        self.frames += 1
        self._publish(frame)
        return frame


class FakeImu200:
    """Virtual IMU board for --fake mode: updates at 120 Hz with gyro LSB jitter and slow Z-axis yaw."""

    def __init__(self, sample_hz=120.0, ready_after_s=0.5):
        self.t0 = time.monotonic()
        self.sample_hz, self.ready_after_s = sample_hz, ready_after_s

    def block(self, now=None):
        t = (time.monotonic() if now is None else now) - self.t0
        n = int(t * self.sample_hz)
        if t < self.ready_after_s:
            return bytes(12) + bytes([n & 0xFF, BIT_FUSION_NOT_READY, 0])
        jitter = (n % 7) - 3
        yaw = 0.6 * math.sin(t * 0.5)
        gyro = (int(17 * math.cos(t * 0.5)) + jitter, jitter, -jitter)
        quat = (0.05, 0.0, math.sin(yaw / 2))   # Slight tilt so zero-crossing yaw never produces an all-zero "not ready" marker
        return (struct.pack("<3h", *gyro) + struct.pack("<3e", *quat)
                + bytes([n & 0xFF, 0, 0]))
