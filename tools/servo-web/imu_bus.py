# -*- coding: utf-8 -*-
"""slave servo TTL Bus read IMU Small board(ID 200).By default, the Feetech protocol provided by the warehouse is used. 56/15; Optional compatible DXL2 of 124/12.

Servo and IMU Different bus protocols can be run: the servo status is still determined by Feetech SCS Decoding, IMU The block is handed over here.
Feit protocol 15 Byte block criterion according to master control(fork of duck-control
imu.rs / bus.rs)write, follow tools/imu200/imu200.py Same set:

- Quaternion three-component total 0 → The number of fusions has not been calculated yet (the main control will use the previous frame and will not be counted. ready)
- Not a finite number / norm² > 1.02 → Master rejects this frame
- front 12 Bytes consecutive 25 Frames are exactly the same → Master control report orientation is frozen
- reserved bytes(byte 14)Must be 0; Status bit BIT1/BIT2 The fault is reported by the board itself.

Board continuous 5 Suspend reading when there is no response, every time 2 seconds alone PING A moment 200.Freet mode still uses IMU and servo
Synchronous reading of; DXL2 Mode will IMU Read separately from the servo, the servo is always used Feetech Request.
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
WINDOW = 12               # The main control only looks at the front 12 Byte, StaleImuTracker Only better than this 12 Byte
FROZEN_FRAMES = 25        # bus.rs: Continuous 25 Report if the frames are the same frozen
GYRO_DPS_PER_LSB = 0.0175
MISS_DEGRADE = 5          # So many frames in a row 200 No answer: remove it first sync_read
RETRY_S = 2.0             # Alone after this long interval after removal PING it once

BIT_FUSION_NOT_READY = 0x01
BIT_IMU_COMM_FAIL = 0x02
BIT_SELF_TEST_FAIL = 0x04
BIT_READER_TOO_SLOW = 0x08
SLOW_READER_HZ = 30      # firmware BIT3 = Refresh between reads > 4 times(120 Hz Sampling)≈ Read better than 30 Hz slow


def decode_block(block):
    """Jie Feetech 15 Byte block or DXL2 12 Byte block, no coordinate transformation."""
    if len(block) not in (FEETECH_BLOCK_LEN, DXL2_BLOCK_LEN):
        raise BridgeError(f"block length {len(block)}, should be 12(DXL2)or 15(Feetech)")
    gyro = struct.unpack_from("<3h", block, 0)
    packed = struct.unpack_from("<3H", block, 6)
    is_dxl2 = len(block) == DXL2_BLOCK_LEN
    return {"gyro_raw": list(gyro), "gyro_dps": [v * GYRO_DPS_PER_LSB for v in gyro],
            "quat_fp16": list(packed), "counter": None if is_dxl2 else block[12],
            "bits": 0 if is_dxl2 else block[13], "reserved": 0 if is_dxl2 else block[14],
            "window": bytes(block[:WINDOW])}


class BusImuService:
    """Follow BridgeService Same interface(start/stop/get_status), Data from server The status is polled and fed in."""

    demo = False
    backend = "bus"

    def __init__(self, poll_hz=None, protocol="feetech"):
        # Press the debugging station by yourself poll_hz Read (default 10 Hz).Below 30 Hz hour BIT3 It will light up every frame. That is because we are reading slowly, not the main control, and there is no prompt.
        self.poll_hz = poll_hz
        self.protocol = protocol
        self.lock = threading.Lock()
        self.frame = self._frame("disconnected", "Waiting for the first strip ID 200 of sync_read.")
        self.last_publish = time.monotonic()
        self.misses = 0
        self.total_misses = 0
        self.excluded_since = None       # Removed sync_read The moment of; None = Carry normally 200
        self.last_probe = None
        self.last_window = None
        self.same_run = 0
        self.previous_ok = None
        self.smooth_hz = 0.0
        self.frames = 0

    # ---- Life cycle: does not have its own thread, the interface follows BridgeService Alignment ----
    def start(self):
        pass

    def stop(self):
        pass

    def set_protocol(self, protocol):
        if protocol not in ("dxl2", "feetech"):
            raise ValueError(f"Not supported IMU Bus protocol: {protocol}")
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
            self.frame = self._frame("disconnected", f"Switched to {protocol}, Waiting ID 200 Answer.")
            self.last_publish = time.monotonic()
        return True

    def _frame(self, status, message, **extra):
        frame = empty_frame("live", status, message)
        frame.update(backend="bus", probe_name="Servo bus ID 200", **extra)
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
                          message="Bus polling stopped (no web page connected, or calibration is in progress), attitude paused.")
        return result

    # ---- Polling side ----
    def include_in_sync(self):
        """This frame sync_read Do you want to bring it? 200."""
        return self.excluded_since is None

    def due_probe(self, now=None):
        """During the demobilization period, it’s time to be alone when the time comes PING once 200."""
        if self.excluded_since is None:
            return False
        now = time.monotonic() if now is None else now
        if self.last_probe is None or now - self.last_probe >= RETRY_S:
            self.last_probe = now
            return True
        return False

    def probe_result(self, answered):
        """Alone PING Result: put back after answering sync_read.Return whether to put it back."""
        if answered and self.excluded_since is not None:
            self.excluded_since = None
            self.misses = 0
            self._publish(self._frame("disconnected", "ID 200 of PING There is a response, bring it again in the next frame."))
            return True
        return False

    def feed(self, block, now=None):
        """block = 200 of 15 Byte; None = It did not respond to this frame (or did not bring it). Return the generated frame."""
        now = time.monotonic() if now is None else now
        if block is None:
            self.misses += 1
            self.total_misses += 1
            if self.misses >= MISS_DEGRADE and self.excluded_since is None:
                self.excluded_since = now
            frame = self._frame("disconnected",
                                f"ID 200 Continuous {self.misses} No response to the frame: Check the power supply of the small board and the bus wiring.(J1/J2 of DATA)"
                                f"and IMU Agreement (current {self.protocol}); The servo has been changed to be read separately, each {RETRY_S:.0f} seconds alone PING once 200.",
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
            frame = self._frame("error", f"Reserved bytes for blocks(byte 14)Yes {d['reserved']}, Specification requirements 0: Firmware does not comply with bus protocol §3.", **extra)
        elif d["bits"] & BIT_SELF_TEST_FAIL:
            frame = self._frame("error", "Small board report IMU Self-test failed(BIT2, WHO_AM_I Wrong): Check IMU Chip soldering.", **extra)
        elif d["bits"] & BIT_IMU_COMM_FAIL:
            frame = self._frame("error", "Small board report and follow IMU Chip communication failed(BIT1: SPI/Reset/Configuration/FIFO/Data expired).", **extra)
        elif not any(d["quat_fp16"]) or d["bits"] & BIT_FUSION_NOT_READY:
            frame = self._frame("stale", "IMU The fusion has not been completed yet (the quaternions are all 0 / BIT0), Just called to make an appointment 0.5 Normal within seconds.", **extra)
        elif self.same_run + 1 >= FROZEN_FRAMES:
            frame = self._frame("stale", f"front 12 Bytes consecutive {self.same_run + 1} The frames are exactly the same: the master will report orientation is frozen."
                                "The low bit of the real chip is still jumping when it is resting, and the firmware cannot smooth or quantize the gyroscope..", **extra)
        else:
            try:
                quaternion = decode_quaternion(tuple(d["quat_fp16"]))
            except BridgeError as exc:
                frame = self._frame("error", f"Quaternion master will refuse: {exc}", **extra)
            else:
                if self.previous_ok is not None:
                    instant = 1.0 / max(1e-4, now - self.previous_ok)
                    self.smooth_hz = instant if self.smooth_hz == 0 else self.smooth_hz * 0.8 + instant * 0.2
                self.previous_ok = now
                slow = ("; BIT3: Block refreshed between reads 4 More than 10 times, reading too slowly"
                        if d["bits"] & BIT_READER_TOO_SLOW
                        and (self.poll_hz is None or self.poll_hz >= SLOW_READER_HZ) else "")
                frame = self._frame("live", "Reading from servo bus ID 200(Same as the main control sync_read)" + slow + ".",
                                    live=True, quaternion_xyzw=quaternion, gyro_dps=d["gyro_dps"],
                                    hz=round(self.smooth_hz, 1), age_ms=None, **extra)
        self.frames += 1
        self._publish(frame)
        return frame


class FakeImu200:
    """Fake bus(--fake)Used fake board: 120 Hz Change the block, the low position of the gyroscope is shaking, and the quaternion is wound Z Turn slowly."""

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
        quat = (0.05, 0.0, math.sin(yaw / 2))   # With a slight slant, z Even when it crosses zero, it will not be all 0 of"Not ready"Mark
        return (struct.pack("<3h", *gyro) + struct.pack("<3e", *quat)
                + bytes([n & 0xFF, 0, 0]))
