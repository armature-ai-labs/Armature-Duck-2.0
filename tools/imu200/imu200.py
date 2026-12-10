# -*- coding: utf-8 -*-
"""ID 200 IMU block: codec + simulated board + hardware conformance check.

The `imu_to_dxl` board impersonates a servo at ID 200 on the servo bus so the host controller's
per-tick sync_read (address 56, length 15) reads it alongside the 15 servos in one transaction.
For the full protocol spec, see
[bus protocol](../../hardware/imu_to_dxl/%E6%80%BB%E7%BA%BF%E5%8D%8F%E8%AE%AE.md); this file is its
**executable specification**:

  python imu200.py demo                  # Simulated board + real host check in memory
  python imu200.py vectors               # Print hex test vectors for firmware reference
  python imu200.py check --port COM6     # Run conformance checks on real hardware (PASS/FAIL)

All criteria match the host controller's actual code (forked `duck-control/src/imu.rs` and `bus.rs`)
rather than prose alone, so passing here means the controller will accept it. Logs follow the repo
convention: `logs/imu200-YYYY-MM-DD.log` (including raw TX/RX hex), plus one JSONL line per frame
for post-mortem inspection.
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
import feetech  # noqa: E402  Reuse the repo's Feetech protocol implementation

IMU_ID = 200
BLOCK_ADDR = 56           # Same address range as servos so ID 200 fits in the same sync_read
BLOCK_LEN = 15            # Host uses first 12 bytes (imu.rs: IMU_BLOCK_LEN = 12); last 3 match servo block len
IMU_WINDOW = 12           # Host window and byte-for-byte comparison range for StaleImuTracker
GYRO_LSB_DPS = 0.0175     # +/-500 dps range, 17.5 mdps/LSB (imu.rs: GYRO_RAD_PER_LSB)
GYRO_MAX_LSB = 28571      # LSB count corresponding to +/-500 dps full scale; exceeding implies wrong range config
READY_FRAMES = 25         # Host requires 25 cumulative (not necessarily consecutive) valid quaternions for ready (imu.rs: quat_samples)
NORM_SQ_MAX = 1.02        # imu.rs criterion: fp16 rounding margin at full scale
STALE_RUN_MAX = 25        # bus.rs: StaleImuTracker flags frozen if 12 bytes are identical for 25 consecutive frames
TICK_BUDGET_MS = 6.0      # Architecture doc section 5 item 4: budget for one sync_read of 16 devices
MOUNT = (math.sqrt(0.5), 0.0, math.sqrt(0.5), 0.0)   # imu.rs: DEFAULT_MOUNT, +90 deg around Y

JOINT_IDS = [20, 21, 22, 23, 24, 30, 31, 32, 33, 34, 10, 11, 12, 13, 14]
FULL_IDS = [IMU_ID] + JOINT_IDS        # Exact ID list sent by host every tick, 200 first


# ---- Logging: matches servo-web format; debug goes to file only ----
LOG_DIR = os.path.join(HERE, "logs")
_log_file = None


def log(msg, cat="bus", level="info"):
    global _log_file
    tag = {"info": "", "warn": "[WARN]", "error": "[ERROR]", "debug": "[DEBUG]"}[level]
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
    """Route raw TX/RX into the log. Clear trace_skip because by default it filters out
    SYNC_READ, which is the exact packet we are debugging."""
    bus.trace_skip = set()
    bus.trace = lambda s: log(s, "bus", "debug")


# ---- Half precision: firmware side usually lacks native support; follows IEEE 754 binary16 ----
def f32_to_f16(x):
    return struct.unpack("<H", struct.pack("<e", x))[0]


def f16_to_f32(h):
    return struct.unpack("<e", struct.pack("<H", h))[0]


def encode_block(gyro_dps=(0.0, 0.0, 0.0), quat_xyz=(0.0, 0.0, 0.0), counter=0, status=0):
    """15 bytes: gyro x/y/z (i16 LE, 17.5 mdps/LSB) + quat x/y/z (half) + sample counter + status + reserved.

    Validates both gyro and quaternion against host criteria: silently generating a block that
    the host will reject is the worst possible failure mode for this tool.
    """
    raw = [int(round(v / GYRO_LSB_DPS)) for v in gyro_dps]
    if any(abs(v) > GYRO_MAX_LSB for v in raw):
        raise ValueError(f"Gyro out of range: {gyro_dps} dps; +/-500 dps corresponds to +/-{GYRO_MAX_LSB} LSB")
    norm_sq = sum(v * v for v in quat_xyz)
    if not all(math.isfinite(v) for v in quat_xyz) or norm_sq > NORM_SQ_MAX:
        raise ValueError(f"Quaternion rejected by host: {quat_xyz}, norm^2 = {norm_sq:.3f} > {NORM_SQ_MAX}")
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
    """Decode 15 bytes with validation rules mirrored from imu.rs:

    - All 3 quaternion components 0 -> fusion not ready yet; host reuses previous frame, not counted toward ready
    - Any component non-finite, or norm^2 > 1.02 -> host **rejects** this frame (tool must be equally strict,
      otherwise broken firmware looks green here while imu_ready() stays false on the robot)
    - w = sqrt(1 - norm^2), then multiply by conjugate of mount; reject if norm <= 0.5
    """
    if len(b) != BLOCK_LEN:
        raise ValueError(f"Expected {BLOCK_LEN} bytes, got {len(b)}")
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
            # gravity = gravity vector in trunk frame, [0, 0, -1] when upright (same as imu.rs)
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
        "accepted": accepted,                  # whether host counts this frame toward ready
        "window_hex": b[:IMU_WINDOW].hex(),     # exact 12 bytes compared by StaleImuTracker
    }


class SimImu200:
    """Simulated IMU board: plug into sim_bus.SimSerial to be read by real host code.

    Follows the protocol specification:
    - Block updates are driven by IMU data-ready (default 120 Hz), **not incremented per bus read** -
      the counter is a sample counter, so a 50 Hz host poll steps by 2~3. Incrementing on each read
      would mask "IMU died while bus MCU is still alive" faults.
    - Bus MCU boots before IMU: responds after bus_up_ms, outputs quaternions after imu_ready_ms
      (zeros before that).
    - Gyro includes noise: real hardware LSBs jitter at rest, changing the block bytewise. If firmware
      over-smooths and freezes all 12 bytes, the host flags frozen in 0.5 s.
    - answer=False simulates an unresponsive board (consequence on robot: entire sync_read fails and
      all 15 servo readings are lost).
    """

    def __init__(self, sid=IMU_ID, sample_hz=120, bus_up_ms=0, imu_ready_ms=500,
                 answer=True, noise=True):
        self.r = bytearray(feetech.DUMP_END)
        self.r[0], self.r[1] = 0, 1           # firmware version 0.1, distinct from servo 3.46
        self.r[2], self.r[5], self.r[6], self.r[8] = 0, sid, 0, 1   # END little-endian, ID, 1 Mbps, response level 1
        self.sample_hz, self.bus_up_ms, self.imu_ready_ms = sample_hz, bus_up_ms, imu_ready_ms
        self.answer, self.noise = answer, noise
        self.counter, self.samples, self.last_ms = 0, 0, 0.0
        self.muted = set()
        self.block = encode_block(counter=0, status=0x01)

    @property
    def id(self):
        return self.r[5]

    def tick(self, clock_ms=0.0):
        """Advance sampling by virtual clock: refresh block every 1/sample_hz s regardless of read count."""
        while clock_ms - self.last_ms >= 1000.0 / self.sample_hz:
            self.last_ms += 1000.0 / self.sample_hz
            self.samples += 1
            self.counter = (self.counter + 1) & 0xFF
            t = self.last_ms / 1000.0
            n = (self.samples % 7 - 3) * 0.02 if self.noise else 0.0   # LSB jitter so block varies bytewise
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
        pass          # Protocol: host never writes this board; ACK writes anyway without modifying state


# ---- Host side: conformance check ----
def check(bus, sid=IMU_ID, frames=200, hz=50, full_bus=True, frame_log=None):
    """Query the board with the exact packets the host sends and evaluate each criterion.
    Returns [(passed?, description), ...]."""
    out = []

    def ok(cond, what, level=None):
        out.append((bool(cond), what))
        log(("PASS: " if cond else "FAIL: ") + what, "bus", level or ("info" if cond else "warn"))
        return cond

    # 1. Power-on: wait up to 5 s for PING, record first response time
    t0 = time.monotonic()
    while time.monotonic() - t0 < 5.0:
        if bus.ping(sid) is not None:
            break
        time.sleep(0.05)
    boot_ms = (time.monotonic() - t0) * 1000
    if not ok(bus.ping(sid) is not None, f"PING ID {sid} responded ({boot_ms:.0f} ms after start)"):
        return out

    # 2. Unicast READ returns the block (needed by web console)
    try:
        _, blk = bus.read(sid, BLOCK_ADDR, BLOCK_LEN)
        ok(len(blk) == BLOCK_LEN, f"READ addr {BLOCK_ADDR} len {BLOCK_LEN} returned {len(blk)} bytes")
        d = decode_block(blk)
        ok(d["reserved"] == 0, f"Reserved byte (byte 14) is 0 (actual {d['reserved']})")
    except Exception as e:
        ok(False, f"READ addr {BLOCK_ADDR}: {type(e).__name__}: {e}")
        return out

    # 3. Version/model registers (0-4) readable, END is little-endian
    try:
        _, head = bus.read(sid, 0, 5)
        ok(head[2] == 0, f"END endianness = 0 little-endian (actual {head[2]})")
        log(f"Version regs 0-4 = {list(head)}", "bus")
    except Exception as e:
        ok(False, f"READ addr 0 len 5: {type(e).__name__}: {e}")

    # 4. Exact host packet: sync_read all 16 IDs together
    ids = FULL_IDS if full_bus else [sid]
    stats0 = dict(bus.stats)
    counters, accepted, windows, times, misses, partial = [], 0, [], [], 0, 0
    first_quat_ms = ready_ms = None
    t_start = time.monotonic()
    for k in range(frames):
        t = time.perf_counter()
        got = bus.sync_read(ids, BLOCK_ADDR, BLOCK_LEN)
        times.append((time.perf_counter() - t) * 1000)      # transaction time only, excluding our sleep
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

    ok(misses == 0, f"IMU dropped 0/{frames} frames (missed {misses})")
    if full_bus:
        ok(partial == 0, f"All 15 servos also replied in same sync_read (missing {partial})")
    ok(dstats.get("bad_id", 0) == 0,
       f"No response mis-framing (bad_id {dstats.get('bad_id', 0)}) - one slip ruins the remaining 15")
    ok(dstats.get("bad_checksum", 0) == 0, f"Zero checksum errors ({dstats.get('bad_checksum', 0)})")

    # 5. Counter: sample counter; 50 Hz poll of 120 Hz sampling -> +1~4/frame; constant 0 means IMU stopped sampling
    steps = [(b - a) % 256 for a, b in zip(counters, counters[1:])]
    ok(steps and all(1 <= s <= 4 for s in steps),
       f"Sample counter +1~4 per frame (observed {sorted(set(steps))[:5]}) - constant 0 means IMU stalled while bus MCU stayed up")

    # 6. Frozen check: host compares first 12 bytes, flags frozen after 25 identical consecutive frames
    run = best = 0
    for a, b in zip(windows, windows[1:]):
        run = run + 1 if a == b else 0
        best = max(best, run)
    ok(best < STALE_RUN_MAX,
       f"Max consecutive identical 12-byte windows = {best} frames (host flags frozen at >={STALE_RUN_MAX})")

    # 7. Enough host-accepted frames and time to ready
    ok(accepted >= READY_FRAMES,
       f"{accepted}/{frames} frames accepted by host ({READY_FRAMES} cumulative required for ready)"
       + (f", ready at {ready_ms:.0f} ms" if ready_ms else ", did not reach ready"))
    if first_quat_ms is not None:
        log(f"First valid quaternion at {first_quat_ms:.0f} ms after start", "bus")

    # 8. Timing: measure bus transaction only; criterion is tick budget, not timeout
    times.sort()
    p99 = times[max(0, int(len(times) * 0.99) - 1)]
    ok(p99 < TICK_BUDGET_MS,
       f"Transaction latency min {times[0]:.2f} / mean {sum(times)/len(times):.2f} / p99 {p99:.2f} / max {times[-1]:.2f} ms"
       f" (budget {TICK_BUDGET_MS} ms, not 60 ms timeout)")

    # 9. Broadcast PING must not reply (manual section 4.1: broadcast PING cannot be used with multiple devices on bus)
    try:
        bus._send(feetech.BROADCAST, feetech.PING)
        time.sleep(0.01)
        noise = bus.ser.read(64)
        ok(not noise, f"Broadcast PING silent (received {len(noise)} bytes)")
    except Exception as e:
        log(f"Broadcast PING test skipped: {type(e).__name__}: {e}", "bus", "warn")

    # 10. Register write: should ACK without corrupting data (host never writes it, but web console might)
    try:
        before = bus.read(sid, BLOCK_ADDR, BLOCK_LEN)[1][:IMU_WINDOW]
        bus.write_u8(sid, 40, 0)
        after = bus.read(sid, BLOCK_ADDR, BLOCK_LEN)[1][:IMU_WINDOW]
        ok(True, "Register write does not break block reads")
        log(f"12 bytes before/after write: {before.hex()} -> {after.hex()}", "bus", "debug")
    except Exception as e:
        ok(False, f"Block read failed after register write: {type(e).__name__}: {e}")

    log(f"Bus stat deltas: {dstats}", "bus")
    return out


def run_demo():
    from sim_bus import SimSerial
    port = SimSerial(JOINT_IDS)
    port.latency_ms = 0.25                       # 0.25 ms per packet, close to 1 Mbps wire time
    port.servos[IMU_ID] = SimImu200(imu_ready_ms=200)
    bus = feetech.FeetechBus(None, ser=port)
    attach_trace(bus)

    print("== Single sync_read reading IMU + 15 servos (what host sends every tick) ==")
    for n in range(6):
        got = bus.sync_read(FULL_IDS, BLOCK_ADDR, BLOCK_LEN)
        d = decode_block(got[IMU_ID][1])
        miss = [i for i in JOINT_IDS if got.get(i) is None]
        print(f"  frame {n} cnt={d['counter']:>3} gyro {d['gyro_dps'][0]:+6.2f},{d['gyro_dps'][1]:+6.2f},"
              f"{d['gyro_dps'][2]:+6.2f} dps  {'host accepted' if d['accepted'] else 'fusion not ready'}"
              f"  missing servos={len(miss)}")
        time.sleep(0.02)

    print("\n== Conformance check (same criteria as check --port on real hardware) ==")
    bad = sum(not g for g, _ in check(bus, frames=60, frame_log=None))

    print("\n== Unresponsive board: entire sync_read fails, all 15 servos lost ==")
    port.servos[IMU_ID].answer = False
    got = bus.sync_read(FULL_IDS, BLOCK_ADDR, BLOCK_LEN)
    lost = [i for i in FULL_IDS if got.get(i) is None]
    print(f"  IMU dropped this frame, {len(lost)}/{len(FULL_IDS)} devices missing: {lost[:6]}...")
    port.servos[IMU_ID].answer = True

    print("\n== Bad firmware example: quaternion norm^2 = 2 (host rejects, tool must reject) ==")
    bad_blk = struct.pack("<hhh", 0, 0, 0) + struct.pack("<HHH", f32_to_f16(1.0), f32_to_f16(1.0),
                                                         f32_to_f16(0.0)) + bytes([9, 0, 0])
    d = decode_block(bad_blk)
    print(f"  norm^2={d['norm_sq']:.2f} -> host accepted? {d['accepted']} (expected False)")
    print(f"\nLogs in {LOG_DIR}")
    return bad


def run_vectors():
    def frame(sid, instr, params):
        ln = len(params) + 2
        body = [sid, ln, instr] + list(params)
        return "ff ff " + " ".join(f"{b:02x}" for b in body + [(~sum(body)) & 0xFF])

    print("Full sync_read sent by host every tick (16 IDs, 200 first):")
    print("  " + frame(0xFE, feetech.SYNC_READ, [BLOCK_ADDR, BLOCK_LEN] + FULL_IDS))
    print("\nSimplified query for ID 200 only (debug):")
    print("  " + frame(0xFE, feetech.SYNC_READ, [BLOCK_ADDR, BLOCK_LEN, IMU_ID]))
    print("\nPING 200:")
    print("  " + frame(IMU_ID, feetech.PING, []))
    print("\nReply - fusion not ready (quat all 0, status BIT0=1, counter 0):")
    blk = encode_block(counter=0, status=0x01)
    print("  " + frame(IMU_ID, 0x00, list(blk)) + "\n  Payload: " + " ".join(f"{b:02x}" for b in blk))
    print("\nReply - valid (gyro +1.75/-0.875/+0.0525 dps, quat z=0.3827, counter 7):")
    blk = encode_block(gyro_dps=(1.75, -0.875, 0.0525), quat_xyz=(0.0, 0.0, 0.3827), counter=7)
    print("  " + frame(IMU_ID, 0x00, list(blk)) + "\n  Payload: " + " ".join(f"{b:02x}" for b in blk))
    d = decode_block(blk)
    print(f"\nDecoded: gyro {d['gyro_raw']} LSB, quat {d['quat_packed']} (half), "
          f"accepted={d['accepted']}, trunk gravity {tuple(round(v, 3) for v in d['gravity'])}")


def main():
    ap = argparse.ArgumentParser(description="ID 200 IMU block: simulation, test vectors, hardware check")
    ap.add_argument("cmd", choices=["demo", "vectors", "check"])
    ap.add_argument("--port", help="Serial port of real hardware (for check)")
    ap.add_argument("--baud", type=int, default=1_000_000)
    ap.add_argument("--frames", type=int, default=200)
    ap.add_argument("--only-imu", action="store_true", help="Query ID 200 only, without the 15 servos")
    a = ap.parse_args()
    if a.cmd == "demo":
        sys.exit(run_demo() and 1)
    if a.cmd == "vectors":
        return run_vectors()
    if not a.port:
        sys.exit("check requires --port, e.g. --port COM6")
    bus = feetech.FeetechBus(a.port, a.baud)
    attach_trace(bus)
    os.makedirs(LOG_DIR, exist_ok=True)
    fl = open(os.path.join(LOG_DIR, f"imu200-frames-{time.strftime('%Y%m%d-%H%M%S')}.jsonl"),
              "w", encoding="utf-8")
    try:
        log(f"Checking ID {IMU_ID} on {a.port} @ {a.baud}, {a.frames} frames", "bus")
        bad = sum(not g for g, _ in check(bus, frames=a.frames,
                                          full_bus=not a.only_imu, frame_log=fl))
        print("\nALL PASSED" if not bad else f"\n{bad} CHECK(S) FAILED")
        print(f"Logs: {LOG_DIR}")
        sys.exit(1 if bad else 0)
    finally:
        fl.close()
        bus.close()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
