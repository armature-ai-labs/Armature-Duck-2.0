# -*- coding: utf-8 -*-
"""ID 200 IMU Block: Codec + Fake board (simulator)+ Real board consistency check.

`imu_to_dxl` The small board is going to pretend to be one on the servo bus. ID 200 The servo of the main control unit tick The one sync_read
(Address 56, Length 15)follow it 15 Each servo is read back at once. See the full text of the agreement
[`hardware/imu_to_dxl/bus-protocol.md`](../../hardware/imu_to_dxl/bus-protocol.md), This file belongs to**Executable version**:

  python imu200.py demo                  # Fake small board + The master controls the code and runs it in the memory
  python imu200.py vectors               # Print test vector (hexadecimal), copy it when writing firmware
  python imu200.py check --port COM6     # Run a consistency check on a real board, one by one PASS/FAIL

All criteria are written according to the real code of the main control(fork of `duck-control/src/imu.rs` and `bus.rs`), It is not written according to the agreement.,
So passed here = The master will recognize it. The log is consistent with the warehouse agreement: `logs/imu200-Date.log`(Contains original sending and receiving hexadecimal),
Add another line to each frame JSONL, Read the file directly if there is a problem.
"""
import argparse
import json
import math
import os
import struct
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "servo-web"))
import feetech  # noqa: E402  Feetech protocol is implemented in the warehouse, no re-invention

IMU_ID = 200
BLOCK_ADDR = 56           # The same address segment as the servo, ID 200 Only in order to squeeze into the same line sync_read
BLOCK_LEN = 15            # Before actual use of main control 12 Byte(imu.rs: IMU_BLOCK_LEN = 12), After 3 Bytes fill up the block length of the servo
IMU_WINDOW = 12           # The window viewed by the main control is also StaleImuTracker Range of byte-by-byte comparison
GYRO_LSB_DPS = 0.0175     # ±500 dps Range, 17.5 mdps/LSB(imu.rs: GYRO_RAD_PER_LSB)
GYRO_MAX_LSB = 28571      # ±500 dps Corresponding to full scale LSB, Exceeded description, firmware range mismatched
READY_FRAMES = 25         # Master control accumulation (not continuous)25 Frame valid quaternion counts ready(imu.rs: quat_samples)
NORM_SQ_MAX = 1.02        # imu.rs Criterion: Half precision at full scale rounding margin
STALE_RUN_MAX = 25        # bus.rs: StaleImuTracker Continuous 25 Frame 12 Bytes are exactly the same → Report frozen
TICK_BUDGET_MS = 6.0      # Architecture Documentation §5 No. 4 Item: one sync_read Read 16 Budget for each device
MOUNT = (math.sqrt(0.5), 0.0, math.sqrt(0.5), 0.0)   # imu.rs: DEFAULT_MOUNT, around Y +90°

JOINT_IDS = [20, 21, 22, 23, 24, 30, 31, 32, 33, 34, 10, 11, 12, 13, 14]
FULL_IDS = [IMU_ID] + JOINT_IDS        # Master control every tick This is the list sent, 200 at the front


# ---- Log: format and servo-web consistent, debug Only enter files ----
LOG_DIR = os.path.join(HERE, "logs")
_log_file = None


def log(msg, cat="Bus", level="info"):
    global _log_file
    tag = {"info": "", "warn": "[Warning]", "error": "[Error]", "debug": "[Debug]"}[level]
    line = f"{time.strftime('%H:%M:%S')} [{cat}]{tag} {msg}"
    try:
        if _log_file is None:
            os.makedirs(LOG_DIR, exist_ok=True)
            _log_file = open(os.path.join(LOG_DIR, f"imu200-{time.strftime('%Y-%m-%d')}.log"),
                             "a", encoding="utf-8")
        _log_file.write(line + "\n")
        _log_file.flush()
    except OSError:
        pass
    if level != "debug":
        print(line)


def attach_trace(bus):
    """Enter the original transceiver into the log. Pay attention to clear trace_skip: By default it puts SYNC_READ filtered out,
    And it is that one we want to adjust."""
    bus.trace_skip = set()
    bus.trace = lambda s: log(s, "Bus", "debug")


# ---- Half precision: The firmware side is probably not ready-made, press IEEE 754 binary16 Go, easy to copy ----
def f32_to_f16(x):
    return struct.unpack("<H", struct.pack("<e", x))[0]


def f16_to_f32(h):
    return struct.unpack("<e", struct.pack("<H", h))[0]


def encode_block(gyro_dps=(0.0, 0.0, 0.0), quat_xyz=(0.0, 0.0, 0.0), counter=0, status=0):
    """15 Byte: gyro x/y/z(i16 little endian, 17.5 mdps/LSB)+ quat x/y/z(half)+ Sample count + Status + Reserved.

    Both gyros and quaternions are verified according to the master’s criteria: generating a block that the master will definitely reject without reporting an error is the worst way for this tool to fail..
    """
    raw = [int(round(v / GYRO_LSB_DPS)) for v in gyro_dps]
    if any(abs(v) > GYRO_MAX_LSB for v in raw):
        raise ValueError(f"Gyro out of range: {gyro_dps} dps, ±500 dps corresponding ±{GYRO_MAX_LSB} LSB")
    norm_sq = sum(v * v for v in quat_xyz)
    if not all(math.isfinite(v) for v in quat_xyz) or norm_sq > NORM_SQ_MAX:
        raise ValueError(f"Quaternion master will refuse: {quat_xyz}, norm² = {norm_sq:.3f} > {NORM_SQ_MAX}")
    return (struct.pack("<hhh", *raw)
            + struct.pack("<HHH", *(f32_to_f16(v) for v in quat_xyz))
            + bytes([counter & 0xFF, status & 0xFF, 0]))


def _qmul(a, b):
    w1, x1, y1, z1 = a
    w2, x2, y2, z2 = b
    return (w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2,
            w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2,
            w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2,
            w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2)


def decode_block(b):
    """Solution 15 Bytes, copy the criteria one by one imu.rs:

    - Quaternion three-component total 0 → The fusion has not been completed yet. The main control will use the previous frame and will not be counted. ready
    - Either component is not a finite number, or norm² > 1.02 → Master control**Reject**This frame (the tool must be equally strict,
      Otherwise, the bad firmware will be completely green here and installed on the real machine. imu_ready() forever false)
    - w = √(1 − norm²), Take another ride mount Conjugate of, norm ≤ 0.5 Also refuse
    """
    if len(b) != BLOCK_LEN:
        raise ValueError(f"Yes {BLOCK_LEN} Bytes, given {len(b)}")
    gx, gy, gz = struct.unpack_from("<hhh", b, 0)
    packed = struct.unpack_from("<HHH", b, 6)
    qx, qy, qz = (f16_to_f32(h) for h in packed)
    finite = all(math.isfinite(v) for v in (qx, qy, qz))
    norm_sq = (qx * qx + qy * qy + qz * qz) if finite else float("inf")
    accepted, quat, gravity = False, None, None
    if any(packed) and finite and norm_sq <= NORM_SQ_MAX:
        w = math.sqrt(max(0.0, 1.0 - norm_sq))
        q = _qmul((w, qx, qy, qz), (MOUNT[0], -MOUNT[1], -MOUNT[2], -MOUNT[3]))
        n = math.sqrt(sum(v * v for v in q))
        if n > 0.5:
            accepted = True
            quat = tuple(v / n for v in q)
            # gravity = The direction of gravity under the torso system, when upright [0, 0, -1](imu.rs Same style)
            w0, x0, y0, z0 = quat
            gravity = (-2 * (x0 * z0 - w0 * y0), -2 * (y0 * z0 + w0 * x0),
                       -(1 - 2 * (x0 * x0 + y0 * y0)))
    return {
        "gyro_raw": (gx, gy, gz),
        "gyro_dps": (gx * GYRO_LSB_DPS, gy * GYRO_LSB_DPS, gz * GYRO_LSB_DPS),
        "quat_packed": packed,
        "quat_xyz": (qx, qy, qz),
        "quat_trunk": quat,
        "gravity": gravity,
        "norm_sq": norm_sq,
        "finite": finite,
        "counter": b[12],
        "status": b[13],
        "reserved": b[14],
        "accepted": accepted,                  # Will the master control this frame? ready
        "window_hex": b[:IMU_WINDOW].hex(),     # StaleImuTracker This is the comparison 12 Byte
    }


class SimImu200:
    """Fake small board: stuffed sim_bus.SimSerial can be read by the real main control code.

    Write according to the behavior of the protocol file:
    - block by IMU Data ready driver (default 120 Hz), **It is not updated once after being read once.** —— The counter is a sample count,
      Master control 50 Hz When reading, the step is 2~3.Made"Read once plus one"Will cover up"IMU Dead but bus processor still alive"This kind of fault
    - Bus processor ratio IMU Get up first: bus_up_ms Can answer later, imu_ready_ms The quaternion is released later and returns to full value in the middle. 0
    - The gyro is noisy: the low bits of the real chip are also jumping when it is resting, and the blocks are changing byte by byte. If the firmware is smoothed, it will cause 12 Bytes unchanged,
      Master control 0.5 Report within seconds frozen
    - answer=False Pretend to be a non-responsive board (results of the real machine: the entire sync_read Failed, 15 The servo data is lost together.)
    """

    def __init__(self, sid=IMU_ID, sample_hz=120, bus_up_ms=0, imu_ready_ms=500,
                 answer=True, noise=True):
        self.r = bytearray(feetech.DUMP_END)
        self.r[0], self.r[1] = 0, 1           # Firmware version 0.1, Don’t pretend to be a servo 3.46
        self.r[2], self.r[5], self.r[6], self.r[8] = 0, sid, 0, 1   # END little endian, ID, 1 Mbps, Response level 1
        self.sample_hz, self.bus_up_ms, self.imu_ready_ms = sample_hz, bus_up_ms, imu_ready_ms
        self.answer, self.noise = answer, noise
        self.counter, self.samples, self.last_ms = 0, 0, 0.0
        self.muted = set()
        self.block = encode_block(counter=0, status=0x01)

    @property
    def id(self):
        return self.r[5]

    def tick(self, clock_ms=0.0):
        """Advance samples by virtual clock: every 1/sample_hz Change a piece of new data every second, regardless of how many times it has been read.."""
        while clock_ms - self.last_ms >= 1000.0 / self.sample_hz:
            self.last_ms += 1000.0 / self.sample_hz
            self.samples += 1
            self.counter = (self.counter + 1) & 0xFF
            t = self.last_ms / 1000.0
            n = (self.samples % 7 - 3) * 0.02 if self.noise else 0.0   # Low bit jitter, the block will change byte by byte
            if self.last_ms < self.imu_ready_ms:
                self.block = encode_block(gyro_dps=(0, 0, 0), quat_xyz=(0, 0, 0),
                                          counter=self.counter, status=0x01)
            else:
                yaw = 0.3 * math.sin(t)
                self.block = encode_block(
                    gyro_dps=(5.0 * math.sin(t) + n, -2.0 + n, 0.5 + n),
                    quat_xyz=(0.0, 0.0, math.sin(yaw / 2)),
                    counter=self.counter, status=0x00)

    def alive(self, clock_ms):
        return self.answer and clock_ms >= self.bus_up_ms

    def read(self, addr, n, clock_ms=0.0):
        self.tick(clock_ms)
        if addr == BLOCK_ADDR and n == BLOCK_LEN:
            return self.block
        return bytes(self.r[addr:min(addr + n, feetech.DUMP_END)])

    def write(self, addr, data):
        pass          # Agreement: The master never writes to this board; if it does, it will still work ACK, But don’t change anything


# ---- Main control side: Consistency check ----
def check(bus, sid=IMU_ID, frames=200, hz=50, full_bus=True, frame_log=None):
    """Take the package sent by the main controller and ask the board to make a judgment one by one. Return [(Passed?, Description), ...]."""
    out = []

    def ok(cond, what, level=None):
        out.append((bool(cond), what))
        log(("✓ " if cond else "✗ ") + what, "Bus", level or ("info" if cond else "warn"))
        return cond

    # 1. Power on: ping Wait at most 5 seconds, record the time of the first response
    t0 = time.monotonic()
    while time.monotonic() - t0 < 5.0:
        if bus.ping(sid) is not None:
            break
        time.sleep(0.05)
    boot_ms = (time.monotonic() - t0) * 1000
    if not ok(bus.ping(sid) is not None, f"PING ID {sid} Answer (after power on {boot_ms:.0f} ms)"):
        return out

    # 2. Unicast READ Can read the block (required for debugging bench)
    try:
        _, blk = bus.read(sid, BLOCK_ADDR, BLOCK_LEN)
        ok(len(blk) == BLOCK_LEN, f"READ Address {BLOCK_ADDR} long {BLOCK_LEN} Back {len(blk)} Byte")
        d = decode_block(blk)
        ok(d["reserved"] == 0, f"reserved bytes(byte 14)Yes 0(Actual {d['reserved']})")
    except Exception as e:
        ok(False, f"READ Address {BLOCK_ADDR}: {type(e).__name__}: {e}")
        return out

    # 3. version/Model register(0–4)Able to read, END It is little endian
    try:
        _, head = bus.read(sid, 0, 5)
        ok(head[2] == 0, f"END Endianness = 0 little endian (actual {head[2]})")
        log(f"Version area 0–4 = {list(head)}", "Bus")
    except Exception as e:
        ok(False, f"READ Address 0 long 5: {type(e).__name__}: {e}")

    # 4. The one actually sent by the controller: 16 Only the servo with number 0001: can completely receive this command and return the response message. ID Read together
    ids = FULL_IDS if full_bus else [sid]
    stats0 = dict(bus.stats)
    counters, accepted, windows, times, misses, partial = [], 0, [], [], 0, 0
    first_quat_ms = ready_ms = None
    t_start = time.monotonic()
    for k in range(frames):
        t = time.perf_counter()
        got = bus.sync_read(ids, BLOCK_ADDR, BLOCK_LEN)
        times.append((time.perf_counter() - t) * 1000)      # Only this sentence is included, excluding our own sleep
        v = got.get(sid)
        if not v:
            misses += 1
        else:
            d = decode_block(v[1])
            counters.append(d["counter"])
            windows.append(d["window_hex"])
            if d["accepted"]:
                accepted += 1
                if first_quat_ms is None:
                    first_quat_ms = (time.monotonic() - t_start) * 1000
                if accepted == READY_FRAMES and ready_ms is None:
                    ready_ms = (time.monotonic() - t_start) * 1000
            if frame_log:
                frame_log.write(json.dumps({
                    "frame": k, "ms": round(times[-1], 3), "counter": d["counter"],
                    "gyro_raw": d["gyro_raw"], "quat_packed": d["quat_packed"],
                    "status": d["status"], "accepted": d["accepted"], "window": d["window_hex"],
                }, ensure_ascii=False) + "\n")
        if full_bus and got:
            partial += sum(1 for i in ids if got.get(i) is None and i != sid)
        time.sleep(max(0.0, 1.0 / hz - (time.perf_counter() - t)))
    dstats = {k: bus.stats[k] - stats0.get(k, 0) for k in bus.stats}

    ok(misses == 0, f"{frames} in frame IMU Not a single frame is missed (it is missed) {misses})")
    if full_bus:
        ok(partial == 0, f"Same article sync_read inside 15 All servos have been answered (missing {partial} Only the servo with number 0001: can completely receive this command and return the response message.)")
    ok(dstats.get("bad_id", 0) == 0,
       f"Incorrect response(bad_id {dstats.get('bad_id', 0)})—— After dislocation once 15 Completely useless")
    ok(dstats.get("bad_checksum", 0) == 0, f"No verification error({dstats.get('bad_checksum', 0)})")

    # 5. Counter: Sampling count, 50 Hz Read 120 Hz Sampling → every frame +1~4; Heng 0 Indicates that the board is not sampling
    steps = [(b - a) % 256 for a, b in zip(counters, counters[1:])]
    ok(steps and all(1 <= s <= 4 for s in steps),
       f"Sample count per frame +1~4(Actual {sorted(set(steps))[:5]})—— Heng 0 Description IMU Not counting, but the bus processor is still alive")

    # 6. Freeze: The main control ratio is the front 12 Bytes, consecutive 25 Report if the frames are the same frozen
    run = best = 0
    for a, b in zip(windows, windows[1:]):
        run = run + 1 if a == b else 0
        best = max(best, run)
    ok(best < STALE_RUN_MAX,
       f"12 The longest continuous byte window is the same {best} Frame (Master ≥{STALE_RUN_MAX} frame is reported frozen)")

    # 7. The master will recognize whether the frame is enough and how long it will take to arrive. ready
    ok(accepted >= READY_FRAMES,
       f"{frames} The master in the frame will accept {accepted} Frame (cumulative {READY_FRAMES} Frame ready)"
       + (f", {ready_ms:.0f} ms Arrive ready" if ready_ms else ", Not arrived ready"))
    if first_quat_ms is not None:
        log(f"The first valid quaternion after starting the run {first_quat_ms:.0f} ms", "Bus")

    # 8. Timing: only the bus transaction itself is counted, the criterion is tick Budget is not timeout
    times.sort()
    p99 = times[max(0, int(len(times) * 0.99) - 1)]
    ok(p99 < TICK_BUDGET_MS,
       f"Transaction time consuming min {times[0]:.2f} / average {sum(times)/len(times):.2f} / p99 {p99:.2f} / max {times[-1]:.2f} ms"
       f"(Budget {TICK_BUDGET_MS} ms, Not a timeout 60 ms)")

    # 9. Broadcast PING Should not answer (manual §4.1: Broadcast cannot be used when there are multiple devices on the bus PING)
    try:
        bus._send(feetech.BROADCAST, feetech.PING)
        time.sleep(0.01)
        noise = bus.ser.read(64)
        ok(not noise, f"Broadcast PING No answer (received {len(noise)} Byte)")
    except Exception as e:
        log(f"Broadcast PING Test skipped: {type(e).__name__}: {e}", "Bus", "warn")

    # 10. Write a register: should ACK and does not affect the data (the master never writes it, but the debugging station may slip)
    try:
        before = bus.read(sid, BLOCK_ADDR, BLOCK_LEN)[1][:IMU_WINDOW]
        bus.write_u8(sid, 40, 0)
        after = bus.read(sid, BLOCK_ADDR, BLOCK_LEN)[1][:IMU_WINDOW]
        ok(True, "Writing registers will not damage the board (blocks can still be read normally after writing))")
        log(f"Write before and after 12 Byte: {before.hex()} → {after.hex()}", "Bus", "debug")
    except Exception as e:
        ok(False, f"The block cannot be read after writing the register.: {type(e).__name__}: {e}")

    log(f"Bus statistics increment: {dstats}", "Bus")
    return out


def run_demo():
    from sim_bus import SimSerial
    port = SimSerial(JOINT_IDS)
    port.latency_ms = 0.25                       # per pack 0.25 ms, Close 1 Mbps online time
    port.servos[IMU_ID] = SimImu200(imu_ready_ms=200)
    bus = feetech.FeetechBus(None, ser=port)
    attach_trace(bus)

    print("== one sync_read Read simultaneously IMU and 15 servos (master control each tick That’s it)==")
    for n in range(6):
        got = bus.sync_read(FULL_IDS, BLOCK_ADDR, BLOCK_LEN)
        d = decode_block(got[IMU_ID][1])
        miss = [i for i in JOINT_IDS if got.get(i) is None]
        print(f"  No.{n}Frame Count={d['counter']:>3} Top {d['gyro_dps'][0]:+6.2f},{d['gyro_dps'][1]:+6.2f},"
              f"{d['gyro_dps'][2]:+6.2f} dps  {'Master accepts' if d['accepted'] else 'Fusion has not been completed yet'}"
              f"  Missing servo {len(miss)} Only the servo with number 0001: can completely receive this command and return the response message.")
        time.sleep(0.02)

    print("\n== Consistency check (the same set of criteria, for a real board check --port)==")
    bad = sum(not g for g, _ in check(bus, frames=60, frame_log=None))

    print("\n== The board does not respond: the entire line sync_read Follow the waste, 15 The servo data is lost together. ==")
    port.servos[IMU_ID].answer = False
    got = bus.sync_read(FULL_IDS, BLOCK_ADDR, BLOCK_LEN)
    lost = [i for i in FULL_IDS if got.get(i) is None]
    print(f"  IMU Do not answer this frame, {len(lost)}/{len(FULL_IDS)} Data for a device is gone: {lost[:6]}…")
    port.servos[IMU_ID].answer = True

    print("\n== Bad Firmware Example: Quaternion norm² = 2(The master will refuse, the tool must also refuse)==")
    bad_blk = struct.pack("<hhh", 0, 0, 0) + struct.pack("<HHH", f32_to_f16(1.0), f32_to_f16(1.0),
                                                         f32_to_f16(0.0)) + bytes([9, 0, 0])
    d = decode_block(bad_blk)
    print(f"  norm²={d['norm_sq']:.2f} → Master accepts?{d['accepted']}(Probably False)")
    print(f"\n Log in {LOG_DIR}")
    return bad


def run_vectors():
    def frame(sid, instr, params):
        ln = len(params) + 2
        body = [sid, ln, instr] + list(params)
        return "ff ff " + " ".join(f"{b:02x}" for b in body + [(~sum(body)) & 0xFF])

    print("Master control every tick Completely sent sync_read(16 Only the servo with number 0001: can completely receive this command and return the response message. ID, 200 at the front): ")
    print("  " + frame(0xFE, feetech.SYNC_READ, [BLOCK_ADDR, BLOCK_LEN] + FULL_IDS))
    print("\n Just ask 200 Simplified version (for debugging): ")
    print("  " + frame(0xFE, feetech.SYNC_READ, [BLOCK_ADDR, BLOCK_LEN, IMU_ID]))
    print("\nPING 200: ")
    print("  " + frame(IMU_ID, feetech.PING, []))
    print("\n Answer · The fusion has not been completed yet (the quaternions are all 0, Status BIT0=1, Count 0): ")
    blk = encode_block(counter=0, status=0x01)
    print("  " + frame(IMU_ID, 0x00, list(blk)) + "\n  Data segment " + " ".join(f"{b:02x}" for b in blk))
    print("\n Answer · Count (gyro +1.75/−0.875/+0.0525 dps, Quaternion z=0.3827, Count 7): ")
    blk = encode_block(gyro_dps=(1.75, -0.875, 0.0525), quat_xyz=(0.0, 0.0, 0.3827), counter=7)
    print("  " + frame(IMU_ID, 0x00, list(blk)) + "\n  Data segment " + " ".join(f"{b:02x}" for b in blk))
    d = decode_block(blk)
    print(f"\n Solution: Gyro {d['gyro_raw']} LSB, Quaternion {d['quat_packed']}(half), "
          f"Master accepts={d['accepted']}, Torso gravity {tuple(round(v, 3) for v in d['gravity'])}")


def main():
    ap = argparse.ArgumentParser(description="ID 200 IMU Blocks: Simulation, Test Vectors, Real Board Check")
    ap.add_argument("cmd", choices=["demo", "vectors", "check"])
    ap.add_argument("--port", help="Which serial port is the real board in?(check use)")
    ap.add_argument("--baud", type=int, default=1_000_000)
    ap.add_argument("--frames", type=int, default=200)
    ap.add_argument("--only-imu", action="store_true", help="Just ask 200, Without 15 Servo")
    a = ap.parse_args()
    if a.cmd == "demo":
        sys.exit(run_demo() and 1)
    if a.cmd == "vectors":
        return run_vectors()
    if not a.port:
        sys.exit("check Yes --port, Example --port COM6")
    bus = feetech.FeetechBus(a.port, a.baud)
    attach_trace(bus)
    os.makedirs(LOG_DIR, exist_ok=True)
    fl = open(os.path.join(LOG_DIR, f"imu200-frames-{time.strftime('%Y%m%d-%H%M%S')}.jsonl"),
              "w", encoding="utf-8")
    try:
        log(f"facing {a.port} @ {a.baud} Check ID {IMU_ID}, {a.frames} Frame", "Bus")
        bad = sum(not g for g, _ in check(bus, frames=a.frames,
                                          full_bus=not a.only_imu, frame_log=fl))
        print("\n All passed" if not bad else f"\n{bad} The item failed")
        print(f"Log: {LOG_DIR}")
        sys.exit(1 if bad else 0)
    finally:
        fl.close()
        bus.close()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
