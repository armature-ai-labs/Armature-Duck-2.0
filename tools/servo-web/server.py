# -*- coding: utf-8 -*-
"""Feetech servo web console: serial bus + web sliders + live 3D duck viewer.

Usage:
  python server.py --port COM5                      # Windows, URT-2
  python server.py --port /dev/ttyUSB0              # SBC, URT-2 over USB
  python server.py --port /dev/ttyS2                # SBC, half-duplex adapter (run sudo systemctl stop robotd first)
  python server.py --fake                           # No hardware, UI demo mode
Then open http://<host>:8080 in a browser.
"""
import argparse
import asyncio
import contextlib
import json
import logging
import math
from pathlib import Path
import os
import struct
import tempfile
import threading
import time
import traceback

import uvicorn
from starlette.applications import Starlette
from starlette.responses import FileResponse, JSONResponse
from starlette.routing import Route, WebSocketRoute
from starlette.websockets import WebSocketDisconnect

import feetech

HERE = os.path.dirname(os.path.abspath(__file__))

# Console version. Bump on frontend or backend changes: PAGE_VERSION in index.html must match;
# clients compare on connect and warn on mismatch ("stale page, Ctrl+F5"). Document changes in README.
VERSION = "0.15.6"
DEFAULT_IDS = "20-24,30-34,10-14"
JOINT_NAMES = {
    20: "left_hip_yaw", 21: "left_hip_roll", 22: "left_hip_pitch", 23: "left_knee", 24: "left_ankle",
    30: "neck_pitch", 31: "head_pitch", 32: "head_yaw", 33: "head_roll", 34: "mouth",
    10: "right_hip_yaw", 11: "right_hip_roll", 12: "right_hip_pitch", 13: "right_knee", 14: "right_ankle",
}


def parse_ids(text):
    ids = []
    for part in text.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-")
            ids += list(range(int(a), int(b) + 1))
        else:
            ids.append(int(part))
    return ids


class FakeBus:
    """Stand-in bus for --fake mode: virtual servos follow trapezoidal velocity/accel profiles
    matching real servo registers so poses, sliders, sequences, and idle gestures animate at
    realistic speeds. Torque defaults to on; when off, joints hold in place (no gravity droop)."""

    MAX_SPEED = 3000                  # steps/s: HD-1910 top speed, matches MAX_SPEED_REG
    ACC_UNIT = 8.7 * 4096 / 360       # Reg 41 unit = 8.7 deg/s^2, converted to steps/s^2
    ACC_MAX = 254 * ACC_UNIT          # Reg 41 = 0 means unlimited acceleration (use max)

    def __init__(self, ids):
        self.pos = {i: 2048.0 for i in ids}
        self.vel = {i: 0.0 for i in ids}
        self.goal = {i: 2048 for i in ids}
        self.speed_reg = {i: 0 for i in ids}   # Reg 46: 0 = unlimited
        self.acc_reg = {i: 0 for i in ids}     # Reg 41: 0 = unlimited
        self.torque = {i: 1 for i in ids}
        self.offset = {i: 0 for i in ids}
        self.locked = {i: 1 for i in ids}   # Factory locked
        self.regs = {}                      # Arbitrary register store: (id, addr) -> value
        self.stats = {"tx": 0, "rx_ok": 0, "timeout": 0, "bad_checksum": 0, "bad_id": 0}
        self.imu200 = None                  # Optional imu_bus.FakeImu200 responding at ID 200
        self._t = time.monotonic()

    def _advance(self):
        """Advance virtual servos by wall clock using trapezoidal decel v^2 = 2*a*d.
        Called before register writes so elapsed time up to the write uses the previous target."""
        now = time.monotonic()
        dt, self._t = min(0.2, now - self._t), now
        if dt <= 0:
            return
        for i in self.pos:
            if not self.torque[i]:
                self.vel[i] = 0.0
                continue
            err = self.goal[i] - self.pos[i]
            if abs(err) < 0.5 and abs(self.vel[i]) < 1:
                self.pos[i], self.vel[i] = float(self.goal[i]), 0.0
                continue
            limit = self.speed_reg[i] * SPEED_UNIT
            vmax = limit if 0 < limit < self.MAX_SPEED else self.MAX_SPEED
            amax = self.acc_reg[i] * self.ACC_UNIT if self.acc_reg[i] else self.ACC_MAX
            want = math.copysign(min(vmax, math.sqrt(2 * amax * abs(err))), err)
            dv = max(-amax * dt, min(amax * dt, want - self.vel[i]))
            self.vel[i] += dv
            step = self.vel[i] * dt
            if step * err > 0 and abs(step) >= abs(err):   # Snap only when moving toward goal, not right after reversal
                self.pos[i], self.vel[i] = float(self.goal[i]), 0.0
            else:
                self.pos[i] += step

    def ping(self, sid):
        return 0 if sid in self.pos or (sid == 200 and self.imu200 is not None) else None

    def states(self, ids):
        self._advance()
        out = {}
        for i in ids:
            if i not in self.pos:
                out[i] = None
                continue
            pos = int(round(self.pos[i]))
            out[i] = {"err": 0, "pos": pos, "speed": int(round(self.vel[i])), "load": 0, "volt": 7.9, "temp": 31,
                      "status": 0, "moving": int(abs(self.goal[i] - pos) > 2 or abs(self.vel[i]) > 1),
                      "goal": self.goal[i], "current_ma": 0.0, "status_text": ""}
        self.stats["tx"] += 1
        self.stats["rx_ok"] += len(ids)
        return out

    def write_u16(self, sid, addr, v):
        # Regs 42 (goal), 46 (speed), 31 (offset) use sign-magnitude (BIT15 = negative); encoded via enc_sm
        self._advance()
        v &= 0xFFFF
        self.regs[(sid, addr)] = v
        if addr == 42:
            self.goal[sid] = feetech.sign15(v)
        elif addr == 46:
            self.speed_reg[sid] = v & 0x7FFF
        elif addr == 31:
            off = feetech.sign15(v)
            self.pos[sid] += off - self.offset[sid]       # pos = raw + offset (OFFSET_SIGN = +1)
            self.offset[sid] = off
        return 0

    def write_u8(self, sid, addr, v):
        self._advance()
        if addr == 41:
            self.acc_reg[sid] = v & 0xFF
        if addr == 55:
            self.locked[sid] = 1 if v else 0
        elif addr != 40:
            self.regs[(sid, addr)] = v & 0xFF
        if addr == 40 and v != 128:          # Writing 128 matches HD-1910: returns OK as a no-op
            self.torque[sid] = 1 if v == 1 else 0
        return 0

    def calibrate_to(self, sid, value=None):
        self._advance()
        value = 2048 if value is None else value
        self.offset[sid] += value - int(round(self.pos[sid]))
        self.pos[sid], self.vel[sid] = float(value), 0.0
        return 0

    def read_u8(self, sid, addr):
        return {40: self.torque[sid], 55: self.locked[sid]}.get(addr, self.regs.get((sid, addr), 0))

    def read_u16(self, sid, addr):
        self._advance()
        return {31: enc_sm(self.offset[sid]), 56: enc_sm(int(round(self.pos[sid]))),
                42: enc_sm(self.goal[sid])}.get(addr, self.regs.get((sid, addr), 0))

    def sync_write(self, addr, length, id_values):
        self._advance()
        for sid, data in id_values:
            if sid not in self.pos:
                continue
            if addr == 42:
                self.goal[sid] = feetech.sign15(struct.unpack("<H", bytes(data[:2]))[0])
            if addr == 41:                   # Accel (+ goal + time + speed)
                self.acc_reg[sid] = data[0]
                if length >= 3:
                    self.goal[sid] = feetech.sign15(struct.unpack("<H", bytes(data[1:3]))[0])
                if length >= 7:
                    self.speed_reg[sid] = struct.unpack("<H", bytes(data[5:7]))[0] & 0x7FFF   # Sign-magnitude, keep magnitude
            if addr == 46:
                self.speed_reg[sid] = struct.unpack("<H", bytes(data[:2]))[0] & 0x7FFF
            if addr == 40:
                self.torque[sid] = data[0]

    def sync_read(self, ids, addr, n):
        out = {i: (0, bytes([self.torque[i]]) + bytes(n - 1) if addr == 40 else bytes(n)) if i in self.pos else None
               for i in ids}
        imu = self.imu200                    # UI may unplug virtual board concurrently; snapshot reference once
        if imu is not None and 200 in out and addr == 56 and n == 15:
            out[200] = (0, imu.block())
        return out

    def dump(self, sid):
        raw = [0] * feetech.DUMP_END
        raw[5], raw[8], raw[21], raw[22], raw[33], raw[55] = sid, 1, 32, 32, 4, self.locked.get(sid, 1)
        if sid in self.pos:
            off, pos = enc_sm(self.offset[sid]), enc_sm(int(round(self.pos[sid])))
            raw[31], raw[32], raw[40], raw[56], raw[57] = off & 0xFF, off >> 8, self.torque[sid], pos & 0xFF, pos >> 8
        rows = [{"addr": a, "name": feetech.REGISTERS[a][0], "area": feetech.REGISTERS[a][2],
                 "size": feetech.REGISTERS[a][1], "value": raw[a]} for a in sorted(feetech.REGISTERS)]
        return {"rows": rows, "raw": raw}

    def read(self, sid, addr, n):
        if addr == 0 and n == 5:
            return 0, bytes([3, 10, 0, 3, 11])
        return 0, bytes(n)

    def reboot(self, sid):
        pass

    def unlock(self, sid):
        self.locked[sid] = 0
        return 0

    def lock(self, sid):
        self.locked[sid] = 1
        return 0

    def set_id(self, old, new):
        self.pos[new] = self.pos.pop(old, 2048.0)
        self.vel[new] = self.vel.pop(old, 0.0)
        self.goal[new] = self.goal.pop(old, 2048)
        self.speed_reg[new] = self.speed_reg.pop(old, 0)
        self.acc_reg[new] = self.acc_reg.pop(old, 0)
        self.torque[new] = self.torque.pop(old, 1)
        self.offset[new] = self.offset.pop(old, 0)
        self.locked[new] = self.locked.pop(old, 1)
        return True

    def close(self):
        pass


BUS = None
PORT = None        # Active serial port name; None = FakeBus
BAUD = 1_000_000
IDS = []
PRESENT = []
CLIENTS = set()
IMU_SERVICE = None  # Optional IMU reader (J-Link DLL, pyOCD, or bus); shares /ws without remote probe control
LOG = []           # [{"n": seq, "t": "HH:MM:SS", "cat": category, "level": info/warn/error, "msg": text}]
LOG_N = 0
LOG_DIR = os.path.join(HERE, "logs")
LOG_CATS = ["System", "Bus", "Motion", "Calibration", "Register", "Pose", "Direction", "IMU"]   # Frontend also emits "Page"
LEVEL_TAG = {"info": "", "warn": "[WARN]", "error": "[ERROR]", "debug": "[DEBUG]"}
_log_io = threading.Lock()
STREAM_HZ = 50
FAKE_STREAM_HZ = 30    # Fake mode does not hit serial hardware; stream smoothly for 3D view
SPEED_UNIT = 1.0   # Reg 46 unit in steps/s: phase reg 18 BIT2=1 -> 1 (0.0146 rpm), BIT2=0 -> 50 (0.732 rpm)
MAX_SPEED_REG = 3000   # Value for unlimited speed: BIT3=1 -> 0=max; BIT3=0 -> 0=stop, so use large reg (~3000 steps/s)
STREAM_LAST = {}       # Previous frame goal per servo in goals_stream for velocity matching


def release_speed(ids):
    """Unlimit speed and set max accel (41=0, 46=MAX_SPEED_REG) without touching goal position 42.
    Previously wrote 41..47 with goal from readback 67; if 67 lagged right after calibration,
    writing it back into 42 would yank the joint on next torque-on."""
    ids = list(ids)
    if ids:
        BUS.sync_write(41, 1, [(i, bytes([0])) for i in ids])
        BUS.sync_write(46, 2, [(i, struct.pack("<H", enc_sm(MAX_SPEED_REG))) for i in ids])


def read_phase():
    """On connect, read phase reg 18 to determine speed unit while preserving existing speed, accel, and goal."""
    global SPEED_UNIT, MAX_SPEED_REG
    if is_fake() or not PRESENT:
        return
    try:
        ph = BUS.read_u8(PRESENT[0], 18)
        SPEED_UNIT = 1.0 if ph & 0x04 else 50.0
        MAX_SPEED_REG = 0 if ph & 0x08 else int(3000 / SPEED_UNIT)
        log(f"Phase 18 = {ph} (BIT2={'1' if ph & 4 else '0'} -> speed unit {SPEED_UNIT:g} steps/s; "
            f"BIT3={'1 speed 0=max' if ph & 8 else '0 speed 0=stop'} -> unlimited={MAX_SPEED_REG})")
    except Exception as e:
        log(f"Failed to read phase, defaulting speed unit to 1 step/s: {type(e).__name__}: {e}", "System", "warn", exc=True)


def list_ports():
    """List available serial ports so users can reconnect in UI after USB replug without restarting."""
    try:
        from serial.tools import list_ports as lp
        return [{"device": p.device, "desc": (p.description or "").strip()} for p in lp.comports()]
    except Exception as e:
        log(f"Failed to list serial ports: {type(e).__name__}: {e}", "Bus", "warn")
        return []


def bus_trace(line):
    """Raw serial TX/RX bytes, written to log file only (kept off web UI to avoid flooding).
    Grep -> / <- in the log file to reconstruct exact wire traffic when debugging."""
    log(line, "Bus", "debug")


def open_bus(port, baud=None):
    """Open serial port and take over the bus. Never raises; returns {ok, msg} and falls back cleanly."""
    global BUS, PORT, BAUD, PRESENT
    baud = baud or BAUD
    try:
        bus = feetech.FeetechBus(port, baud)
    except Exception as e:
        ports = ", ".join(p["device"] for p in list_ports()) or "none"
        msg = f"Cannot open {port}: {type(e).__name__}: {e}; detected ports: {ports}"
        log(msg, "Bus", "error")
        return {"ok": False, "msg": msg}
    bus.trace = bus_trace
    old = BUS
    BUS, PORT, BAUD = bus, port, baud
    if old is not None and not isinstance(old, FakeBus):
        try:
            old.close()
        except Exception:
            pass
    log(f"Serial port {port} @ {baud} opened", "Bus")
    drop_sim_imu("Real serial port connected")
    do_scan(IDS)
    read_phase()
    return {"ok": True, "msg": f"{port} connected, {len(PRESENT)} online"}


def fallback_fake(why):
    """Fall back to FakeBus when no serial port is available so the UI and 3D view remain usable."""
    global BUS, PORT, PRESENT
    BUS, PORT = FakeBus(IDS), None
    PRESENT = list(IDS)
    if imu_backend(IMU_SERVICE) == "bus":   # Started with --imu-bus but no serial port: attach virtual ID 200
        import imu_bus
        BUS.imu200 = imu_bus.FakeImu200()
    log(f"{why}; starting with FakeBus (select a serial port in the top bar and click Connect once plugged in)", "Bus", "warn")


def log_path():
    return os.path.join(LOG_DIR, f"servo-web-{time.strftime('%Y-%m-%d')}.log")


def log(msg, cat="System", level="info", exc=False):
    """cat: System / Bus / Motion / Calibration / Register / Pose / Direction / IMU. level: info / warn / error / debug.
    Appends every entry to logs/servo-web-YYYY-MM-DD.log (debug entries stay in file only); exc=True appends traceback."""
    global LOG_N
    t = time.strftime("%H:%M:%S")
    line = f"{t} [{cat}]{LEVEL_TAG.get(level, '')} {msg}"
    tb = traceback.format_exc() if exc else ""
    with _log_io:
        try:
            os.makedirs(LOG_DIR, exist_ok=True)
            with open(log_path(), "a", encoding="utf-8") as f:
                f.write(line + "\n" + tb)
        except OSError:
            pass
        if level != "debug":
            LOG_N += 1
            LOG.append({"n": LOG_N, "t": t, "cat": cat, "level": level, "msg": msg})
            del LOG[:-400]
    print(line + ("\n" + tb.rstrip() if tb else ""), flush=True)
    return line


def _ack(err):
    """Write status reply: 0 = OK; None = no reply (level 0 or dropped); otherwise servo status alarm byte."""
    return " OK" if err == 0 else (" (no reply)" if err is None else f" (status 0x{err:02X})")


def fmt_off(v):
    """Offset register 31: HD-1910 uses BIT15 as sign bit, e.g. 34279 = -1511.
    Handles both raw unsigned register values and already-decoded signed ints."""
    if v is None:
        return "?"
    if v < 0:
        return str(v)                                  # Already signed
    return f"{feetech.sign15(v)} (raw {v})" if v & 0x8000 else str(v)


def is_fake():
    return isinstance(BUS, FakeBus)


async def index(request):
    # Prevent browser caching so frontend edits take effect immediately without stale scripts
    return FileResponse(os.path.join(HERE, "index.html"),
                        headers={"Cache-Control": "no-store, max-age=0"})


async def imu_attitude_file(request):
    return FileResponse(os.path.join(HERE, "imu_attitude.js"), media_type="text/javascript",
                        headers={"Cache-Control": "no-store"})


async def model_file(request):
    name = request.path_params["name"]
    if name not in ("model.json", "meshes.bin"):
        return JSONResponse({"error": "not found"}, status_code=404)
    path = os.path.join(HERE, "model", name)
    if not os.path.exists(path):
        return JSONResponse({"error": "model directory not generated; run build_model.py"}, status_code=404)
    return FileResponse(path)


POSES_DIR = os.path.join(HERE, "poses")
DIRS_FILE = os.path.join(HERE, "directions.json")


def load_dirs():
    """Per-servo direction (+1 / -1); defaults to +1 when omitted."""
    try:
        with open(DIRS_FILE, encoding="utf-8") as f:
            raw = json.load(f)
        return {int(k): (-1 if v == -1 else 1) for k, v in raw.items() if not k.startswith("_")}
    except FileNotFoundError:
        return {}
    except Exception as e:
        log(f"Cannot read directions.json, defaulting all to +1: {e}", "Direction", "warn")
        return {}


def save_dirs(dirs):
    note = ""
    try:
        with open(DIRS_FILE, encoding="utf-8") as f:
            note = json.load(f).get("_note", "")
    except Exception:
        pass
    out = {"_note": note} if note else {}
    for i in IDS:
        out[str(i)] = dirs.get(i, 1)
    with open(DIRS_FILE, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)


CALIB_DIR = os.path.join(HERE, "calib")
SIM_CALIB_DIR = None   # Calibration backups in sim mode go to a temp dir discarded on exit


def calib_dir():
    """Select backup directory. Sim mode must never touch real calib/ so fake offsets cannot
    be written to real servos on Undo."""
    global SIM_CALIB_DIR
    if not is_fake():
        return CALIB_DIR
    if SIM_CALIB_DIR is None or not os.path.isdir(SIM_CALIB_DIR):
        SIM_CALIB_DIR = tempfile.mkdtemp(prefix="servo-web-sim-calib-")
    return SIM_CALIB_DIR


def backup_calibration(ids):
    """Save offset (reg 31), pos, torque, lock flag, and firmware version before calibration for undo."""
    rows = {}
    for i in ids:
        try:
            ver = BUS.read(i, 0, 5)[1]
            rows[str(i)] = {"offset": BUS.read_u16(i, 31), "pos": feetech.sign15(BUS.read_u16(i, 56)),
                            "torque": BUS.read_u8(i, 40), "lock": BUS.read_u8(i, 55), "firmware": f"{ver[0]}.{ver[1]}"}
        except Exception as e:
            rows[str(i)] = {"error": f"{type(e).__name__}: {e}"}
            log(f"#{i} failed to read during backup: {type(e).__name__}: {e}", "Calibration", "warn", exc=True)
    d = calib_dir()
    os.makedirs(d, exist_ok=True)
    now = time.time()                                  # Millisecond suffix avoids collisions and preserves chronological sort
    fn = f"eeprom-{time.strftime('%Y%m%d-%H%M%S', time.localtime(now))}{int(now * 1000) % 1000:03d}.json"
    with open(os.path.join(d, fn), "w", encoding="utf-8") as f:
        json.dump({"time": time.strftime("%Y-%m-%d %H:%M:%S"), "servos": rows}, f, ensure_ascii=False, indent=1)
    return fn, rows


def shift_saved_poses(deltas, sign=1, only=None, exclude=()):
    """After recalibration, the same physical pose reads shifted by delta. Update saved raw positions in poses/.
    only: restrict to these files (used on undo to revert only previously shifted files); exclude: reference pose.
    Sequences store relative degrees and do not need shifting. Returns list of modified filenames."""
    changed = []
    if not os.path.isdir(POSES_DIR) or not any(deltas.values()):
        return changed
    for fn in sorted(os.listdir(POSES_DIR)):
        if not fn.endswith(".json") or fn in exclude or (only is not None and fn not in only):
            continue
        p = os.path.join(POSES_DIR, fn)
        with open(p, encoding="utf-8") as f:
            pose = json.load(f)
        rows = pose.get("rows")
        if not rows:
            continue
        hit = False
        for r in rows:
            d = deltas.get(str(r.get("id")))
            if d:
                r["pos"] = int(r["pos"]) + sign * int(d)
                r["deg"] = round((r["pos"] - 2048) * 360 / 4096, 1)
                hit = True
        if hit:
            with open(p, "w", encoding="utf-8") as f:
                json.dump(pose, f, ensure_ascii=False, indent=1)
            changed.append(fn)
    return changed


CALIB_TOLERANCE = 2      # Allowed step error after calibration
DROOP_TOLERANCE = 3      # Ignore gravity droop within this step count during torque-off window
OFFSET_LIMIT = 2047      # Safe range for offset reg 31: manual defines 0..2047 positive, 2048..4095 negative;
                         # only |offset| <= 2047 agrees across all encoding interpretations
CALIB_LOCK = threading.Lock()   # Block status polling during calibration so a slow sync_read cannot widen the torque-off window
OFFSET_SIGN = None       # +1: pos = raw + offset; -1: pos = raw - offset. Probed once at startup
CALIB_BIG_DEG = 30       # Prompt an extra confirmation (without blocking) if delta exceeds this angle


def enc_sm(v):
    """Sign-magnitude encoding for regs 31 (offset), 42 (goal), and 46 (speed): BIT15 is sign, not two's complement.
    -5 must be written as 0x8005; writing 0xFFFB would be decoded as -32763 and slam into limits."""
    v = int(v)
    return (0x8000 | (-v & 0x7FFF)) if v < 0 else (v & 0x7FFF)


enc_off = enc_sm          # Legacy alias kept for compatibility


def read_off(i):
    return feetech.sign15(BUS.read_u16(i, 31))


def read_pos(i):
    return feetech.sign15(BUS.read_u16(i, 56))


def write_off(i, v):
    return BUS.write_u16(i, 31, enc_sm(v))


def wait_off_change(i, was, ms=20):
    """Poll until offset write commits or timeout (up to ms). Usually takes 1-2 ms instead of a fixed 20 ms droop wait."""
    end = time.monotonic() + ms / 1000.0
    off = was
    while True:
        off = read_off(i)
        if off != was or time.monotonic() >= end:
            return off, off != was


def probe_offset_sign(i):
    """Probe offset sign once with torque on by bumping offset +1 and checking position direction.

    Moves only 1 step (0.09 deg) outside the calibration window; shared across all 15 servos of the same firmware.
    Allows single-write fallback; if indeterminate, fallback tries both signs safely."""
    global OFFSET_SIGN
    if OFFSET_SIGN is not None:
        return OFFSET_SIGN
    try:
        o0, r0 = read_off(i), read_pos(i)
        if abs(o0 + 1) > OFFSET_LIMIT:
            return None
        BUS.unlock(i)
        write_off(i, o0 + 1)
        wait_off_change(i, o0)
        r1 = read_pos(i)
        write_off(i, o0)                      # Restore immediately
        wait_off_change(i, o0 + 1)
        BUS.lock(i)
        if r1 == r0:
            log(f"Offset sign probe: #{i} offset +1 left pos unchanged ({r0}); fallback will try both signs", "Calibration", "warn")
            return None
        OFFSET_SIGN = 1 if r1 > r0 else -1
        log(f"Offset sign probe: #{i} offset +1 -> pos {r0}->{r1} (pos = raw {'+' if OFFSET_SIGN > 0 else '-'} offset)", "Calibration")
        return OFFSET_SIGN
    except Exception as e:
        log(f"Offset sign probe failed: {type(e).__name__}: {e}", "Calibration", "warn", exc=True)
        return None


def calibrate_by_offset(i, target, trail):
    """Fallback when 0x0B is unsupported: compute offset directly and write reg 31.

    Uses probed sign first (single write), or tries both signs with readback verification.
    Always restores original offset on failure or exception.
    Returns (ok, post_pos, post_offset)."""
    o0, r0 = read_off(i), read_pos(i)
    signs = [OFFSET_SIGN] if OFFSET_SIGN else [1, -1]
    ok, pos, off = False, r0, o0
    try:
        for sign in signs:
            cand = o0 + sign * (target - r0)
            if abs(cand) > OFFSET_LIMIT:
                trail.append(f"offset {cand:+d} out of range, skipped")
                continue
            write_off(i, cand)
            off, _ = wait_off_change(i, off)
            pos = read_pos(i)
            trail.append(f"write offset {cand}->pos {pos}")
            if abs(pos - target) <= CALIB_TOLERANCE:
                ok = True
                return True, pos, off
        return False, pos, off
    finally:
        if not ok and off != o0:
            try:
                write_off(i, o0)
                off, _ = wait_off_change(i, off)
                trail.append(f"failed, restored offset {o0}")
            except Exception as e:
                log(f"#{i} failed to restore offset after fallback failure: {type(e).__name__}: {e}", "Calibration", "error", exc=True)


def calibrate_one(i, before, target=2048):
    """Calibrate one servo so its current physical pose reads target (default 2048 = official zero).

    Two paths: try 0x0B CALIBRATE first (servo updates EEPROM offset), or fall back to computing
    and writing reg 31. HD-1910 (fw 3.46) ignores torque=128 (verified across 4 rounds on 2026-09-20)
    while still replying OK, so success is judged by checking whether the offset register changed.

    To compensate for gravity droop during the brief torque-off window (~0.62 steps/ms on neck):
        pre = reading before torque-off (joint held in posed position)
        after 0x0B, current drooped position reads target; offset changed by delta
        droop d = pre - target + sign * delta
    Shifting offset by -sign * d makes the original posed position read target without moving the joint.

    Sequence: limit speed/accel -> unlock -> read pre -> torque off + verify -> 0x0B -> poll offset
    -> fallback if unchanged -> droop compensation -> write goal = current pos -> restore torque -> lock -> release speed.
    Returns {"ok", "pre", "pos", "target", "droop", "method", "why"}."""
    was_on = before.get("torque") == 1
    old_off = before.get("offset")
    trail, step, ok, pre, pos, off, why = [], "speed limit", False, None, None, None, ""
    method, droop = "0x0B", 0
    try:
        # Safety net: limit speed and accel during calibration so any unexpected move is slow enough to catch
        BUS.write_u8(i, 41, 10)
        BUS.write_u16(i, 46, enc_sm(200))
        step = "unlock"
        trail.append("unlock" + _ack(BUS.unlock(i)))
        step = "read current position"
        pre = read_pos(i)                     # Torque is still on, so this is the posed position
        o_before = read_off(i)
        if was_on:
            step = "torque off"
            BUS.write_u8(i, 40, 0)
            if BUS.read_u8(i, 40) != 0:       # If missed, 0x0B would run with torque on and yank at full speed
                BUS.write_u8(i, 40, 0)
                if BUS.read_u8(i, 40) != 0:
                    raise feetech.BusError("torque off did not stick (readback != 0), aborting")
            trail.append("torque off OK")
        step = "0x0B calibrate"
        trail.append(f"0x0B->{target}" + _ack(BUS.calibrate_to(i, target)))
        step = "verify offset change"
        off, changed = wait_off_change(i, o_before)
        pos = read_pos(i)
        ok = changed or abs(pre - target) <= CALIB_TOLERANCE   # Already at target: unchanged offset is still OK
        if not ok:
            step = "fallback: write offset reg 31"
            trail.append("0x0B did not change offset, falling back to reg 31")
            ok, pos, off = calibrate_by_offset(i, target, trail)
            method = "write reg 31"
        if ok:
            step = "droop compensation"
            sign = OFFSET_SIGN or 1
            droop = pre - target + sign * (off - o_before)
            if abs(droop) > DROOP_TOLERANCE and abs(off - sign * droop) <= OFFSET_LIMIT:
                write_off(i, off - sign * droop)
                off, _ = wait_off_change(i, off)
                pos = read_pos(i)
                trail.append(f"drooped {droop:+d} steps, offset adjusted {-sign * droop:+d}")
            elif abs(droop) > DROOP_TOLERANCE:
                trail.append(f"drooped {droop:+d} steps but compensation out of range, skipped")
        step = "write goal"
        trail.append(f"goal {pos}" + _ack(BUS.write_u16(i, 42, enc_sm(pos))))   # Always write current pos
        if was_on:
            step = "torque on"
            trail.append("torque on" + _ack(BUS.write_u8(i, 40, 1)))
        if not ok:
            why = f"neither 0x0B nor offset write changed offset (still {fmt_off(o_before)}), pos {pos} != {target}"
    except Exception as e:
        ok = False
        why = f"Failed at '{step}': {type(e).__name__}: {e}"
        trail.append("FAIL " + why)
        log(f"#{i} {why}", "Calibration", "error", exc=True)
    finally:
        # Always align goal to current pos, restore torque, lock EEPROM, and release speed
        try:
            p = read_pos(i)
            BUS.write_u16(i, 42, enc_sm(p))
            if was_on and BUS.read_u8(i, 40) != 1:
                BUS.write_u8(i, 40, 1)
                trail.append("torque restored")
        except Exception as e:
            trail.append(f"FAIL cleanup (goal/torque): {type(e).__name__}: {e}")
            log(f"#{i} cleanup failed; servo may be limp with stale goal, write goal manually before enabling torque: "
                f"{type(e).__name__}: {e}", "Calibration", "error", exc=True)
        try:
            BUS.lock(i)
            locked = BUS.read_u8(i, 55)
            trail.append("lock OK" if locked == 1 else f"lock readback {locked}")
        except Exception as e:
            trail.append(f"FAIL lock: {type(e).__name__}: {e}")
            log(f"#{i} failed to lock EEPROM, servo may still be unlocked: {type(e).__name__}: {e}", "Calibration", "error", exc=True)
        try:
            release_speed([i])
        except Exception:
            pass
    gap = "" if pre is None else f", delta {(target - pre) * 360 / 4096:+.1f} deg"
    head = (f"#{i} pos {pre if pre is not None else '?'}->{pos if pos is not None else '?'} (target {target}{gap}, {method})"
            f" offset {fmt_off(old_off)}->{fmt_off(off)}"
            + (f" droop {droop:+d} steps" if droop else "")
            + ("" if before.get("lock") == 1 else f" pre-lock {before.get('lock')}")
            + f" torque was {'ON' if was_on else 'OFF'}")
    log(head + " | " + " ".join(trail) + ("" if ok else f" | failed: {why}"), "Calibration", "info" if ok else "warn")
    return {"ok": ok, "pre": pre, "pos": pos, "target": target, "droop": droop, "method": method, "why": why}


def save_json_atomic(path, obj):
    """Write to .tmp then replace atomically to prevent truncated JSON files from silently disappearing."""
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


# Official poses from microduck_rl src/mjlab_microduck/robot/microduck/scene.xml keyframes (d424a0c), in radians.
# Matches OFFICIAL_POSES in index.html. Only FOLD works as a physical calibration fixture (legs rest against stops).
OFFICIAL_FOLD = {20: 0, 21: 0, 22: 1.57, 23: 1.57, 24: 0, 30: 1, 31: 1, 32: 0, 33: 0,
                 10: 0, 11: 0, 12: -1.57, 13: -1.57, 14: 0}
# Calibration fold: legs match official FOLD, head/neck upright (0 deg), mouth closed (easier to align than 57 deg).
FOLD_CALIB = {**OFFICIAL_FOLD, 30: 0, 31: 0, 34: 0}
OFFICIAL_REFS = {"@official:FOLD": ("Official FOLD (head/neck upright)", FOLD_CALIB)}


def official_targets(ref):
    """Target readings for an official reference: 2048 + angle * 4096/(2*pi) * dir from directions.json."""
    label, rad = OFFICIAL_REFS[ref]
    dirs = load_dirs()
    return label, {i: int(round(2048 + a * 4096 / (2 * math.pi) * dirs.get(i, 1))) for i, a in rad.items()}


def read_pose_file(fn):
    if not fn or os.path.basename(fn) != fn or not fn.endswith(".json"):
        raise ValueError(f"Unknown pose file {fn!r}")
    with open(os.path.join(POSES_DIR, fn), encoding="utf-8") as f:
        return json.load(f)


def calib_targets(ref):
    """Resolve ref -> (name, {id: target_pos}, is_official). Shared between preview and execution."""
    if not ref:
        return "Zero 2048", {i: 2048 for i in IDS}, False
    if ref in OFFICIAL_REFS:
        label, targets = official_targets(ref)
        return label, targets, True
    pose = read_pose_file(ref)
    return (f"Pose '{pose.get('name', ref)}' ({ref})",
            {int(r["id"]): int(r["pos"]) for r in pose.get("rows", [])}, False)


def calib_plan(ids, ref=None):
    """Read-only calibration preview for the UI: current pos, target pos, and degree delta per servo."""
    name, targets, _ = calib_targets(ref)
    st = BUS.states(ids)
    rows = []
    for i in ids:
        s, t = st.get(i), targets.get(i)
        pos = s["pos"] if s else None
        rows.append({"id": i, "joint": JOINT_NAMES.get(i), "pos": pos, "target": t,
                     "diff_deg": None if pos is None or t is None else round((t - pos) * 360 / 4096, 1)})
    return {"type": "calib_plan", "ref": ref, "name": name, "rows": rows, "big_deg": CALIB_BIG_DEG, "fake": is_fake()}


def calibrate_mid_all(ids, ref=None):
    """Calibrate selected servos one by one while holding CALIB_LOCK so polling yields."""
    with CALIB_LOCK:
        return _calibrate_mid_all(ids, ref)


def _calibrate_mid_all(ids, ref=None):
    """Remap current position of selected servos to target readings one by one (brief per-servo torque-off).

    ref=None: target 2048 (official zero: straight legs, flat feet, level head, closed mouth).
    ref=pose file: target readings stored in that pose (e.g. Crouch, using mechanical stops as fixture).
    Official/zero calibrations shift saved poses to the new zero frame; pose-ref calibrations do not."""
    name, targets, official = calib_targets(ref)
    if official:
        name += " (" + " ".join(f"{i}->{targets[i]}" for i in ids if i in targets) + ")"
    elif not ref:
        targets = {i: 2048 for i in ids}
    pose_ref = bool(ref) and not official
    sim = is_fake()
    # In sim mode, virtual servo readings are unrelated to real hardware; never shift saved poses
    shift = not pose_ref and not sim
    log(f"Starting calibration of {len(ids)} servos to {name}: {ids}" + (" (sim: virtual servos only, temp backup, poses untouched)" if sim else ""), "Calibration")
    fn, before = backup_calibration(ids)
    log(f"Pre-calibration offset/pos/torque/lock backed up to {'temp dir ' + calib_dir() + os.sep if sim else 'calib/'}{fn}", "Calibration")
    probe_offset_sign(next((i for i in ids if "offset" in before.get(str(i), {})), ids[0]))
    ok, bad, deltas, big = [], {}, {}, {}
    for i in ids:
        b = before.get(str(i), {})
        if i not in targets:
            bad[i] = "not present in reference pose"
            continue
        if not 0 <= targets[i] <= 4095:               # Guard against hand-edited pose JSON out of range
            bad[i] = f"target {targets[i]} outside 0..4095, skipped"
            continue
        if "offset" not in b:
            bad[i] = "unreadable during backup, skipped"
            continue
        r = calibrate_one(i, b, targets[i])
        if r["ok"]:
            ok.append(i)
            # Same physical position changes reading from pre to target (droop already compensated)
            deltas[str(i)] = r["target"] - r["pre"]
            if abs(deltas[str(i)]) * 360 / 4096 > CALIB_BIG_DEG:
                big[i] = deltas[str(i)] * 360 / 4096
        else:
            bad[i] = r["why"]
    # Persist shift plan before modifying pose files so a crash mid-shift remains recoverable
    bp = os.path.join(calib_dir(), fn)
    with open(bp, encoding="utf-8") as f:
        rec = json.load(f)
    plan = [p["file"] for p in list_poses() if p.get("goals")] if shift else []
    rec.update({"ref": ref, "targets": {str(k): v for k, v in targets.items() if k in ids},
                "deltas": deltas, "shifted": plan, "bad": {str(k): v for k, v in bad.items()}, "sim": sim})
    save_json_atomic(bp, rec)
    moved = shift_saved_poses(deltas, only=set(plan)) if shift else []
    if moved != plan:
        rec["shifted"] = moved
        save_json_atomic(bp, rec)
    if moved:
        log(f"Shifted saved poses to new zero: {moved} (" + " ".join(f"#{k}{v:+d}" for k, v in deltas.items() if v) + ")", "Pose")
    if big:
        # Warn without blocking: horn offset of 180 deg is valid, whereas inverted +/- direction is wrong
        log(f"Positions differ from target by over {CALIB_BIG_DEG} deg: " + " ".join(f"#{i} {d:+.1f} deg" for i, d in big.items())
            + ". Fine if horn was rotated at assembly; if +/- direction was inverted, this zero is wrong: "
            "enable torque, nudge slider, verify 3D joint matches physical direction; if inverted, undo, flip +/-, and recalibrate",
            "Calibration", "warn")
    log(f"Calibration finished ({name}): {len(ok)} succeeded {ok}" + (f"; {len(bad)} failed {sorted(bad)} (see per-servo lines above)" if bad else "")
        + f"; backup {'temp dir (sim) ' if sim else 'calib/'}{fn}", "Calibration", "warn" if bad or big else "info")
    return {"type": "calib_result", "ok": ok, "bad": {str(k): v for k, v in bad.items()}, "backup": fn,
            "big": {str(k): round(v, 1) for k, v in big.items()}}


def undo_calibration():
    """Undo latest calibration while holding CALIB_LOCK."""
    with CALIB_LOCK:
        return _undo_calibration()


def _undo_calibration():
    """Restore offsets from latest backup (torque off -> unlock -> write 31 -> lock), align goal to current pos, keep torque state."""
    d = calib_dir()
    files = sorted(f for f in os.listdir(d) if f.startswith("eeprom-")) if os.path.isdir(d) else []
    if not files:
        log("No calibration available to undo" + (" (sim mode only undoes sim calibrations)" if is_fake() else ""), "Calibration", "warn")
        return {"type": "calib_result", "ok": [], "bad": {}, "backup": None}
    fn = files[-1]
    with open(os.path.join(d, fn), encoding="utf-8") as f:
        rec = json.load(f)
    log(f"Starting undo: restoring offsets from calib/{fn} ({rec.get('time', '?')})", "Calibration")
    ok, bad = [], {}
    for k, row in rec["servos"].items():
        i = int(k)
        if "offset" not in row:
            log(f"#{i} has no offset in backup ({row.get('error', '?')}), skipped", "Calibration", "warn")
            continue
        trail, step, on = [], "read state", False
        try:
            on = BUS.read_u8(i, 40) == 1
            off0, p0 = BUS.read_u16(i, 31), read_pos(i)
            if on:
                step = "torque off"
                BUS.write_u8(i, 40, 0)
                if BUS.read_u8(i, 40) != 0:     # Must confirm torque off before changing offset
                    BUS.write_u8(i, 40, 0)
                    if BUS.read_u8(i, 40) != 0:
                        raise feetech.BusError("torque off did not stick (readback != 0), refusing to write offset")
                trail.append("torque off OK")
            step = "unlock"
            trail.append("unlock" + _ack(BUS.unlock(i)))
            step = "write offset"
            trail.append(f"write offset {fmt_off(row['offset'])}" + _ack(BUS.write_u16(i, 31, row["offset"])))
            step = "readback"
            wait_off_change(i, feetech.sign15(off0))   # Poll until written instead of fixed 20 ms droop sleep
            off1, p1 = BUS.read_u16(i, 31), read_pos(i)
            step = "write goal"
            trail.append(f"goal {p1}" + _ack(BUS.write_u16(i, 42, enc_sm(p1))))
            if on:
                step = "torque on"
                trail.append("torque on" + _ack(BUS.write_u8(i, 40, 1)))
            good = off1 == row["offset"]
            (ok.append(i) if good else bad.__setitem__(i, f"wrote offset {row['offset']}, read back {off1}"))
            log(f"#{i} offset {fmt_off(off0)}->{fmt_off(off1)} (backup {fmt_off(row['offset'])}) pos {p0}->{p1} | " + " ".join(trail),
                "Calibration", "info" if good else "warn")
        except Exception as e:
            bad[i] = f"Failed at '{step}': {type(e).__name__}: {e}"
            log(f"#{i} undo {bad[i]} (torque {'not restored' if on else 'was off'})", "Calibration", "error", exc=True)
        finally:
            try:                                       # Same cleanup as calibration: align goal before restoring torque
                p = read_pos(i)
                BUS.write_u16(i, 42, enc_sm(p))
                if on and BUS.read_u8(i, 40) != 1:
                    BUS.write_u8(i, 40, 1)
            except Exception as e:
                log(f"#{i} undo cleanup failed, servo may be limp: {type(e).__name__}: {e}", "Calibration", "error", exc=True)
            try:
                BUS.lock(i)
            except Exception as e:
                log(f"#{i} lock failed: {type(e).__name__}: {e}", "Calibration", "error", exc=True)
    if rec.get("sim"):
        pass                                           # Sim calibration never shifted poses; do not shift on undo
    elif "shifted" in rec:
        # Revert poses shifted at calibration time AND poses saved afterward in the calibrated frame
        later = []
        t0 = rec.get("time", "")
        for p in list_poses():
            if p["file"] in rec["shifted"] or not p.get("goals"):
                continue
            if (p.get("time") or "") >= t0[:16]:
                later.append(p["file"])
        moved = shift_saved_poses(rec.get("deltas", {}), sign=-1, only=set(rec["shifted"]) | set(later))
        if moved:
            log(f"Reverted saved poses to previous zero: {moved}" + (f" (including post-calib poses {later})" if later else ""), "Pose")
    elif any(rec.get("deltas", {}).values()):
        log("Backup predates 0.8.0 and lacks shifted pose list; saved poses were not reverted automatically", "Pose", "warn")
    os.rename(os.path.join(d, fn), os.path.join(d, "undone-" + fn))
    log(f"Undo complete ({fn} renamed to undone-{fn}): {len(ok)} offsets restored" + (f"; failed {sorted(bad)}" if bad else ""),
        "Calibration", "warn" if bad else "info")
    return {"type": "calib_result", "ok": ok, "bad": {str(k): v for k, v in bad.items()}, "backup": fn}


def list_poses():
    out = []
    if os.path.isdir(POSES_DIR):
        for fn in sorted(os.listdir(POSES_DIR)):
            if fn.endswith(".json"):
                try:
                    with open(os.path.join(POSES_DIR, fn), encoding="utf-8") as f:
                        p = json.load(f)
                    out.append({"file": fn, "name": p.get("name", fn[:-5]), "time": p.get("time", ""), "note": p.get("note", ""),
                                "goals": {r["id"]: r["pos"] for r in p.get("rows", [])},
                                "steps": p.get("steps")})
                except Exception as e:
                    log(f"Cannot read pose file {fn}: {type(e).__name__}: {e}", "Pose", "warn")
    return out


def save_pose(name):
    st = BUS.states(PRESENT or IDS)
    rows = [{"id": i, "joint": JOINT_NAMES.get(i), "pos": s["pos"], "deg": round((s["pos"] - 2048) * 360 / 4096, 1)}
            for i, s in st.items() if s]
    os.makedirs(POSES_DIR, exist_ok=True)
    safe = "".join(c for c in name if c not in '\\/:*?"<>|').strip() or "pose"
    fn = f"{safe}-{time.strftime('%Y-%m-%d')}.json"
    with open(os.path.join(POSES_DIR, fn), "w", encoding="utf-8") as f:
        json.dump({"name": safe, "time": time.strftime("%Y-%m-%d %H:%M"), "rows": rows}, f, ensure_ascii=False, indent=1)
    missing = [i for i, v in st.items() if not v]
    log(f"Saved pose poses/{fn} ({len(rows)} servos)" + (f"; unreadable {missing} omitted" if missing else ""), "Pose", "warn" if missing else "info")
    return fn


def delete_pose(fn):
    """Soft-delete by moving into poses/.trash/ with timestamp prefix; accepts .json filenames in poses/ only."""
    if not fn or os.path.basename(fn) != fn or not fn.endswith(".json"):
        raise ValueError(f"Unknown pose file {fn!r}")
    src = os.path.join(POSES_DIR, fn)
    if not os.path.isfile(src):
        raise ValueError(f"{fn} not found in poses/")
    trash = os.path.join(POSES_DIR, ".trash")
    os.makedirs(trash, exist_ok=True)
    dst = os.path.join(trash, f"{time.strftime('%Y%m%d-%H%M%S')}-{fn}")
    os.replace(src, dst)
    log(f"Deleted pose {fn} (moved to poses/.trash/)", "Pose")


async def logfile(request):
    path = log_path()
    if not os.path.exists(path):
        return JSONResponse({"error": "No log file for today yet"}, status_code=404)
    return FileResponse(path, media_type="text/plain; charset=utf-8", headers={"Cache-Control": "no-store"})


async def poses(request):
    return JSONResponse(list_poses())


async def info(request):
    return JSONResponse({"version": VERSION, "ids": IDS, "present": PRESENT, "names": JOINT_NAMES, "fake": is_fake(),
                         "stats": BUS.stats, "log": LOG[-50:]})


def torque_on_aligned(ids):
    """Align goal (reg 42) to current position before enabling torque, preventing sudden jumps when joints
    were moved by hand, calibrated, or commanded while torque was off.
    Reads reg 42 directly for verification rather than relying on status reg 67. Leaves already-enabled servos untouched.
    Skips servos whose position cannot be read or goal cannot be verified. Returns (enabled_ids, {id: goal}, {id: reason})."""
    tq = BUS.sync_read(ids, 40, 1)
    already = [i for i in ids if tq.get(i) and tq[i][1][0] == 1]
    need = [i for i in ids if i not in already]
    aligned, bad = {}, {}
    st = BUS.states(need) if need else {}
    for i in need:
        if not st.get(i):
            bad[i] = "position unreadable, torque kept off (might jump to stale goal)"
            continue
        p = st[i]["pos"]
        try:
            for _ in range(2):
                BUS.write_u16(i, 42, enc_sm(p))
                got = feetech.sign15(BUS.read_u16(i, 42))
                if got == p:
                    aligned[i] = p
                    break
            else:
                bad[i] = f"goal write {p} read back {got}, torque kept off"
        except Exception as e:
            bad[i] = f"goal write error ({type(e).__name__}: {e}), torque kept off"
    on = already + [i for i in need if i in aligned]
    if on:
        BUS.sync_write(40, 1, [(i, bytes([1])) for i in on])
    return on, aligned, bad


def do_scan(ids):
    global PRESENT
    found = [i for i in ids if BUS.ping(i) is not None]
    PRESENT = found
    lost = [i for i in ids if i not in found] if len(ids) <= 32 else []
    log(f"Scan {ids[0]}..{ids[-1]}: {len(found)} online {found}" + (f"; offline {lost}" if lost else ""),
        "Bus", "warn" if lost else "info")
    return found


def do_timing(n=200):
    """Run sync_read across all online servos n times and report latency and failures."""
    ids = PRESENT or IDS
    times, fails = [], 0
    for _ in range(n):
        t = time.perf_counter()
        r = BUS.sync_read(ids, 56, 15)
        times.append((time.perf_counter() - t) * 1000)
        fails += sum(1 for v in r.values() if v is None)
    times.sort()
    res = {"n": n, "ids": len(ids), "min_ms": round(times[0], 2), "avg_ms": round(sum(times) / n, 2),
           "p99_ms": round(times[max(0, int(n * 0.99) - 1)], 2), "max_ms": round(times[-1], 2), "fails": fails,
           "stats": dict(BUS.stats)}
    log(f"Timing test: {res}", "Bus", "warn" if fails else "info")
    return res


SIM_IMU_OWNED = False   # True when IMU_SERVICE was created from the UI Sim panel (CLI-configured IMU is not managed by it)
SIM_IMU_LOCK = threading.Lock()   # Guard concurrent UI toggles or serial reconnects


def imu_config_frame():
    return {"type": "imu_config", "enabled": IMU_SERVICE is not None,
            "protocol": getattr(IMU_SERVICE, "protocol", None), "sim_imu": sim_imu_mode()}


def drop_sim_imu(why):
    """Detach UI-spawned virtual IMU board when connecting a real serial port (CLI IMU is preserved)."""
    global IMU_SERVICE, SIM_IMU_OWNED
    with SIM_IMU_LOCK:
        if not SIM_IMU_OWNED:
            return False
        IMU_SERVICE, SIM_IMU_OWNED = None, False
    log(f"{why}: detached virtual IMU board; use --imu-bus / --imu-swd / --imu-jlink for real IMU", "IMU")
    return True


def sim_imu_mode():
    """Return 'off', 'on', or 'lost' for UI-managed sim IMU; None if IMU is CLI-configured or serial is real."""
    if not SIM_IMU_OWNED or IMU_SERVICE is None:
        return "off" if is_fake() and IMU_SERVICE is None else None
    return "on" if getattr(BUS, "imu200", None) is not None else "lost"


def set_sim_imu(mode):
    """Attach/detach virtual IMU board in fake mode via the --imu-bus code path (ID 200 on FakeBus)."""
    with SIM_IMU_LOCK:
        return _set_sim_imu(mode)


def _set_sim_imu(mode):
    global IMU_SERVICE, SIM_IMU_OWNED
    import imu_bus
    if not is_fake():
        raise ValueError("Cannot enable virtual IMU on a real serial port; use --imu-bus / --imu-swd / --imu-jlink")
    if IMU_SERVICE is not None and not SIM_IMU_OWNED:
        raise ValueError("IMU was configured via CLI flags and cannot be changed from the UI")
    if mode == "off":
        IMU_SERVICE, SIM_IMU_OWNED = None, False
        BUS.imu200 = None
        log("Sim: unplugged virtual IMU board, hiding attitude panel", "IMU")
    elif mode in ("on", "lost"):
        if IMU_SERVICE is None:
            IMU_SERVICE, SIM_IMU_OWNED = imu_bus.BusImuService(poll_hz=FAKE_STREAM_HZ), True
        if mode == "on":
            if BUS.imu200 is None:
                BUS.imu200 = imu_bus.FakeImu200()
            log("Sim: attached virtual IMU board (ID 200 on FakeBus via --imu-bus path)", "IMU")
        else:
            BUS.imu200 = None
            log("Sim: virtual IMU board dropped offline (observing ID 200 exclusion and standalone PING)", "IMU")
    else:
        raise ValueError(f"Unknown sim IMU mode: {mode}")
    return imu_config_frame()


def handle(cmd):
    """Execute a WebSocket command synchronously (run in worker thread). Returns reply dict or None."""
    op = cmd.get("op")
    if op == "sim_imu":
        set_sim_imu(cmd.get("mode"))
        return None                  # ws_endpoint broadcasts imu_config_frame to all clients
    if op == "imu_protocol":
        service = IMU_SERVICE
        if service is None or imu_backend(service) != "bus":
            raise ValueError("Bus protocol switching requires --imu-bus")
        protocol = cmd.get("protocol")
        if protocol not in ("dxl2", "feetech"):
            raise ValueError("Protocol must be dxl2 or feetech")
        # Wait for an in-flight serial transaction to finish before changing
        # protocol, so the old request cannot be mistaken for the new one.
        if isinstance(BUS, FakeBus):
            changed = service.set_protocol(protocol)
        else:
            with BUS._io:
                changed = service.set_protocol(protocol)
        log(f"IMU bus protocol {'switched to ' + protocol if changed else 'kept as ' + protocol}", "IMU")
        return imu_config_frame()
    if op == "goal":
        BUS.write_u16(int(cmd["id"]), 42, int(cmd["pos"]) & 0xFFFF)
    elif op == "goals":  # {id: pos}
        items = [(int(i), struct.pack("<H", int(p) & 0xFFFF)) for i, p in cmd["goals"].items()]
        BUS.sync_write(42, 2, items)
    elif op == "goals_stream":
        # Streaming mode: set goal and speed limit to arrive in dt with max accel for smooth tracking;
        # stream_end releases speed limits afterward.
        dt = max(0.01, float(cmd.get("dt", 0.05)))
        want = {int(i): int(p) & 0xFFFF for i, p in cmd["goals"].items()}
        fresh = [i for i in want if i not in STREAM_LAST]
        if fresh:
            st = BUS.states(fresh)
            for i in fresh:
                STREAM_LAST[i] = (st[i]["pos"] if st.get(i) else want[i])
        items = []
        for i, p in want.items():
            sps = abs(p - STREAM_LAST[i]) / dt * 1.2          # 20% headroom to avoid lagging
            reg = max(3, min(32767, int(round(sps / SPEED_UNIT))))
            items.append((i, bytes([0]) + struct.pack("<H", p) + struct.pack("<H", 0) + struct.pack("<H", reg)))
            STREAM_LAST[i] = p
        BUS.sync_write(41, 7, items)
    elif op == "stream_end":
        ids = [int(i) for i in cmd.get("ids", [])] or list(STREAM_LAST)
        if ids:
            release_speed(ids)
        for i in ids:
            STREAM_LAST.pop(i, None)
    elif op == "goals_profile":
        # Profiled move: write 41..47 = accel(1), goal(2), time(2)=0, speed(2); returns immediately without blocking
        # subsequent commands (e.g. idle head motion). Frontend sends goals_verify and release on completion.
        seconds = max(0.2, float(cmd.get("seconds", 2)))
        acc = max(1, min(254, int(cmd.get("acc", 30))))
        want = {int(i): int(p) & 0xFFFF for i, p in cmd["goals"].items()}
        st = BUS.states(list(want))
        items, speeds = [], {}
        for i, p in want.items():
            cur = st[i]["pos"] if st.get(i) else p
            sps = abs(p - cur) / seconds                       # steps/s
            reg = max(1, min(32767, int(round(sps / SPEED_UNIT)))) if sps > 0 else 1
            speeds[i] = reg
            items.append((i, bytes([acc]) + struct.pack("<H", p) + struct.pack("<H", 0) + struct.pack("<H", reg)))
        BUS.sync_write(41, 7, items)
        for i in want:
            STREAM_LAST.pop(i, None)
        log(f"Profile {seconds}s acc={acc} speed_unit={SPEED_UNIT:g} steps/s -> " + " ".join(f"{i}:{want[i]}@{speeds[i]}" for i in want), "Motion")
    elif op == "release":
        ids = [int(i) for i in cmd.get("ids", [])] or (PRESENT or IDS)
        release_speed(ids)
        for i in ids:
            STREAM_LAST.pop(i, None)
    elif op == "goals_verify":  # Sync-write goals and verify via readback, retrying missing servos up to 4 rounds
        want = {int(i): int(p) & 0xFFFF for i, p in cmd["goals"].items()}
        for attempt in range(4):
            BUS.sync_write(42, 2, [(i, struct.pack("<H", p)) for i, p in want.items()])
            time.sleep(0.02)
            st = BUS.states(list(want))
            want = {i: p for i, p in want.items() if not st.get(i) or (st[i]["goal"] & 0xFFFF) != p}
            if not want:
                break
        if want:
            log(f"Goal readback: {len(want)} servos still missing goal after 4 rounds {sorted(want)}", "Motion", "warn")
        return {"type": "goals_verify", "missing": sorted(want), "attempts": attempt + 1}
    elif op == "torque":
        if cmd.get("ids"):
            ids = [int(i) for i in cmd["ids"]]
        else:
            ids = [int(cmd["id"])] if cmd.get("id") is not None else (PRESENT or IDS)
        if int(cmd["on"]):
            on, aligned, bad = torque_on_aligned(ids)
            log(f"Torque ON -> {on}" + (f"; aligned goals: " + " ".join(f"#{i}->{p}" for i, p in aligned.items()) if aligned else "")
                + (f"; skipped " + " ".join(f"#{i} ({w})" for i, w in bad.items()) if bad else ""), "Motion", "warn" if bad else "info")
            return {"type": "torque", "on": 1, "ids": on, "aligned": {str(i): p for i, p in aligned.items()},
                    "bad": {str(i): w for i, w in bad.items()}}
        BUS.sync_write(40, 1, [(i, bytes([0])) for i in ids])
        log(f"Torque OFF -> {ids}", "Motion")
    elif op == "scan":
        return {"type": "scan", "present": do_scan(parse_ids(cmd.get("ids") or DEFAULT_IDS))}
    elif op == "scan_all":
        return {"type": "scan", "present": do_scan(list(range(0, 254)))}
    elif op == "dump":
        sid = int(cmd["id"])
        d = BUS.dump(sid)
        r = d["raw"]
        log(f"Dump #{sid}: fw {r[0]}.{r[1]} servo {r[3]}.{r[4]} END={r[2]} mode={r[33]} phase={r[18]} "
            f"P/D/I={r[21]}/{r[22]}/{r[23]} offset={fmt_off(r[31] | r[32] << 8)} torque={r[40]} lock={r[55]} reply_level={r[8]}", "Register")
        return {"type": "dump", "id": sid, **d}
    elif op == "write_reg":
        sid, addr, size, val = int(cmd["id"]), int(cmd["addr"]), int(cmd.get("size", 1)), int(cmd["value"])
        unlock = bool(cmd.get("unlock"))
        name = feetech.REGISTERS.get(addr, ("?",))[0]
        rd = BUS.read_u8 if size == 1 else BUS.read_u16
        old = rd(sid, addr)
        if unlock:
            BUS.unlock(sid)
        try:
            err = (BUS.write_u8 if size == 1 else BUS.write_u16)(sid, addr, val)
        finally:
            if unlock:
                BUS.lock(sid)
        new = rd(sid, addr)
        same = new == val & (0xFF if size == 1 else 0xFFFF)
        log(f"#{sid} write {addr} [{name}] {old} -> {val}{_ack(err)}, readback {new}" + (" (unlocked, re-locked)" if unlock else "")
            + ("" if same else " (readback differs: read-only, out of range, or command-only value like 128)"),
            "Register", "info" if same else "warn")
    elif op == "reboot":
        sid = int(cmd["id"])
        BUS.write_u8(sid, 40, 0)
        BUS.reboot(sid)
        log(f"#{sid} reboot 0x08 (torque disabled first, returns in ~0.8 s)", "Register")
    elif op == "calibrate":
        return calibrate_mid_all([int(cmd["id"])], cmd.get("ref") or None)
    elif op == "set_id":
        ok = BUS.set_id(int(cmd["old"]), int(cmd["new"]))
        log(f"Set ID {cmd['old']} -> {cmd['new']}: " + ("new ID replied to PING" if ok else "new ID did not reply"), "Register", "info" if ok else "error")
        return {"type": "scan", "present": do_scan(IDS)}
    elif op == "timing":
        return {"type": "timing", **do_timing(int(cmd.get("n", 200)))}
    elif op == "log":
        return {"type": "logs", "items": LOG[-100:]}
    elif op == "calib_mid_all":
        ids = [int(i) for i in cmd.get("ids") or []] or list(PRESENT or IDS)
        return calibrate_mid_all([i for i in ids if i in (PRESENT or IDS)], cmd.get("ref") or None)
    elif op == "calib_plan":
        ids = [int(i) for i in cmd.get("ids") or []] or list(PRESENT or IDS)
        return {**calib_plan([i for i in ids if i in (PRESENT or IDS)], cmd.get("ref") or None),
                "for": cmd.get("for"), "id": cmd.get("id")}
    elif op == "ports":
        return {"type": "ports", "ports": list_ports(), "port": PORT, "fake": is_fake()}
    elif op == "reconnect":
        port = str(cmd.get("port") or PORT or "")
        if not port:
            return {"type": "reconnect", "ok": False, "msg": "Select a serial port first"}
        r = open_bus(port, int(cmd.get("baud") or BAUD))
        return {"type": "reconnect", **r, "port": PORT, "fake": is_fake(), "present": PRESENT,
                "ports": list_ports()}
    elif op == "calib_undo":
        return undo_calibration()
    elif op == "set_dir":
        dirs = load_dirs()
        sid, d = int(cmd["id"]), (-1 if int(cmd["dir"]) < 0 else 1)
        dirs[sid] = d
        save_dirs(dirs)
        log(f"Direction #{sid} -> {d:+d} (saved to directions.json)", "Direction")
        return {"type": "dirs", "dirs": dirs}
    elif op == "save_pose":
        save_pose(str(cmd.get("name") or "pose"))
        return {"type": "poses", "poses": list_poses()}
    elif op == "poses":
        return {"type": "poses", "poses": list_poses()}
    elif op == "page_log":
        log(str(cmd.get("msg", ""))[:500], str(cmd.get("cat") or "Page"), cmd.get("level") if cmd.get("level") in ("info", "warn", "error") else "info")
    elif op == "delete_pose":
        delete_pose(str(cmd.get("file") or ""))
        return {"type": "poses", "poses": list_poses()}
    else:
        log(f"Unknown command {cmd}", "System", "warn")
    return None


async def broadcast(text):
    for ws in list(CLIENTS):
        try:
            await ws.send_text(text)
        except Exception:
            CLIENTS.discard(ws)


def read_states_with_imu(ids, service):
    """Read the IMU with its configured protocol and HD-1910 servos with Feetech."""
    import imu_bus
    servo_ids = [i for i in ids if i != imu_bus.IMU_ID]
    with_imu = service.include_in_sync()
    if not with_imu and service.due_probe():
        if isinstance(BUS, FakeBus):
            answered = BUS.ping(imu_bus.IMU_ID) is not None
        elif service.protocol == "dxl2":
            import dxl2
            answered = dxl2.Dxl2Bus(BUS).ping(imu_bus.IMU_ID) is not None
        else:
            answered = BUS.ping(imu_bus.IMU_ID) is not None
        if service.probe_result(answered):
            log(f"ID 200 replied to {service.protocol} PING; resuming IMU polling", "IMU")
        with_imu = service.include_in_sync()
    if isinstance(BUS, FakeBus):
        st = BUS.states(servo_ids)
        got = BUS.sync_read([imu_bus.IMU_ID], imu_bus.BLOCK_ADDR, imu_bus.BLOCK_LEN) if with_imu else {}
        v = got.get(imu_bus.IMU_ID)
        if with_imu or v is not None:
            block = v[1] if v else None
            if block is not None and service.protocol == "dxl2":
                block = block[:imu_bus.DXL2_BLOCK_LEN]
            service.feed(block)
        return st

    if service.protocol == "dxl2":
        import dxl2
        imu_client = dxl2.Dxl2Bus(BUS)
        if with_imu:
            result = imu_client.sync_read([imu_bus.IMU_ID], imu_bus.DXL2_BLOCK_ADDR,
                                          imu_bus.DXL2_BLOCK_LEN).get(imu_bus.IMU_ID)
            service.feed(result[1] if result and result[0] == 0 and
                         len(result[1]) == imu_bus.DXL2_BLOCK_LEN else None)
        return BUS.states(servo_ids) if servo_ids else {}

    ids_sent = ([imu_bus.IMU_ID] if with_imu else []) + servo_ids
    got = BUS.sync_read(ids_sent, imu_bus.BLOCK_ADDR, imu_bus.BLOCK_LEN) if ids_sent else {}
    st = {sid: (feetech.FeetechBus._decode_state(*got[sid]) if got.get(sid) else None) for sid in servo_ids}
    v = got.get(imu_bus.IMU_ID)
    if with_imu or v is not None:
        service.feed(v[1] if v else None)
    return st


def stream_should_poll():
    """Whether to poll the bus this tick. With --imu-bus, poll even if no servos were scanned (bench IMU-only setup)."""
    return bool(CLIENTS) and (bool(PRESENT) or imu_backend(IMU_SERVICE) == "bus") \
        and not CALIB_LOCK.locked()


async def stream():
    """Broadcast servo states and new logs at STREAM_HZ. Aggregate missed servo reads every 3 s and rate-limit identical errors to 5 s."""
    sent_n = LOG_N
    miss, miss_t0 = {}, time.monotonic()
    err_last, err_t = "", 0.0
    while True:
        t0 = time.monotonic()
        if stream_should_poll():
            # Yield bus during calibration so slow sync_reads cannot widen the torque-off window
            try:
                if imu_backend(IMU_SERVICE) == "bus":
                    st = await asyncio.to_thread(read_states_with_imu, PRESENT, IMU_SERVICE)
                else:
                    st = await asyncio.to_thread(BUS.states, PRESENT)
                for i, v in st.items():
                    if v is None:
                        miss[i] = miss.get(i, 0) + 1
                await broadcast(json.dumps({"type": "state", "t": time.time(), "states": st, "stats": BUS.stats}))
            except Exception as e:
                text = f"{type(e).__name__}: {e}"
                if text != err_last or t0 - err_t > 5:
                    log(f"State refresh error: {text}", "Bus", "error", exc=True)
                    err_last, err_t = text, t0
        if t0 - miss_t0 >= 3:
            if miss:
                log("Unreadable in last 3 s: " + " ".join(f"#{i}x{n}" for i, n in sorted(miss.items()))
                    + f" (at {STREAM_HZ} Hz; total timeouts {BUS.stats.get('timeout')}, bad_checksum {BUS.stats.get('bad_checksum')})", "Bus", "warn")
            miss, miss_t0 = {}, t0
        if CLIENTS and LOG_N > sent_n:
            items = [e for e in LOG if e["n"] > sent_n]
            if items:
                sent_n = items[-1]["n"]
                await broadcast(json.dumps({"type": "logs", "items": items}))
        hz = FAKE_STREAM_HZ if is_fake() else STREAM_HZ
        await asyncio.sleep(max(0.0, 1.0 / hz - (time.monotonic() - t0)))


# Command -> log category; QUIET suppresses high-rate slider/stream commands from debug log
OP_CAT = {"goal": "Motion", "goals": "Motion", "goals_stream": "Motion", "stream_end": "Motion", "goals_profile": "Motion",
          "release": "Motion", "goals_verify": "Motion", "torque": "Motion", "scan": "Bus", "scan_all": "Bus", "timing": "Bus",
          "dump": "Register", "write_reg": "Register", "reboot": "Register", "set_id": "Register", "calibrate": "Calibration",
          "calib_mid_all": "Calibration", "calib_undo": "Calibration", "calib_plan": "Calibration", "sim_imu": "IMU", "set_dir": "Direction", "save_pose": "Pose", "poses": "Pose",
          "delete_pose": "Pose", "log": "System", "page_log": "Page"}
QUIET = {"goal", "goals", "goals_stream", "stream_end", "poses", "log", "release", "page_log"}


async def ws_endpoint(ws):
    await ws.accept()
    await ws.send_text(json.dumps({"type": "hello", "ids": IDS, "present": PRESENT, "names": JOINT_NAMES,
                                   "fake": is_fake(), "logs": LOG[-150:], "cats": LOG_CATS, "dirs": load_dirs(),
                                   "port": PORT, "ports": list_ports(),
                                   "regs": [[a, *feetech.REGISTERS[a]] for a in sorted(feetech.REGISTERS)],
                                   "version": VERSION, "imu_enabled": IMU_SERVICE is not None,
                                   "imu_protocol": getattr(IMU_SERVICE, "protocol", None),
                                   "sim_imu": sim_imu_mode()}))
    CLIENTS.add(ws)  # Send hello before registering client for background broadcasts
    try:
        while True:
            cmd = json.loads(await ws.receive_text())
            op = cmd.get("op")
            if op not in QUIET:
                log(f"Received {json.dumps(cmd, ensure_ascii=False)[:300]}", OP_CAT.get(op, "System"), "debug")
            try:
                reply = await asyncio.to_thread(handle, cmd)
            except Exception as e:
                msg = f"{op} error: {type(e).__name__}: {e}"
                log(msg, OP_CAT.get(op, "System"), "error", exc=True)
                reply = {"type": "error", "msg": msg}
            if reply:
                await ws.send_text(json.dumps(reply))
            if op in ("sim_imu", "reconnect", "imu_protocol"):
                # Broadcast on both success and failure so UI dropdowns stay synced across tabs
                await broadcast(json.dumps(imu_config_frame()))
    except WebSocketDisconnect:
        pass
    finally:
        CLIENTS.discard(ws)


class ImuLogHandler(logging.Handler):
    """Forward J-Link SDK / bridge logs into the IMU log category on the shared timeline."""

    def emit(self, record):
        level = ("error" if record.levelno >= logging.ERROR else
                 "warn" if record.levelno >= logging.WARNING else
                 "info" if record.levelno >= logging.INFO else "debug")
        log(self.format(record), "IMU", level)


def imu_backend(service):
    """Return probe backend name (jlink / swd / bus) or None if unavailable."""
    backend = getattr(service, "backend", None)
    return backend if isinstance(backend, str) else None


def imu_error_frame(message, backend=None):
    return {"type": "imu", "status": "error", "mode": "live", "live": False,
            "connected": False, "quaternion_xyzw": None, "message": message,
            "backend": backend, "timestamp_ms": int(time.time() * 1000)}


async def imu_stream(service, startup_error=None):
    """Independent IMU status/broadcast loop so serial timeouts never stall IMU frames and vice versa."""
    previous = None
    error_last, error_time = "", 0.0
    while True:
        try:
            frame = (imu_error_frame(startup_error, imu_backend(service))
                     if startup_error else service.get_status())
            state = (frame.get("mode"), frame.get("status"), frame.get("connected"))
            if state != previous:
                level = "error" if frame.get("status") == "error" else (
                    "info" if frame.get("live") else "warn")
                log(f"State {frame.get('mode')}/{frame.get('status')}: {frame.get('message', '')}", "IMU", level)
                previous = state
            if CLIENTS:
                await broadcast(json.dumps(frame))
        except Exception as exc:
            message = f"Failed to read IMU status: {type(exc).__name__}: {exc}"
            now = time.monotonic()
            if message != error_last or now - error_time >= 5:
                log(message, "IMU", "error", exc=True)
                error_last, error_time = message, now
            if CLIENTS:
                await broadcast(json.dumps(imu_error_frame(message, imu_backend(service))))
        await asyncio.sleep(0.05)


async def imu_stream_dynamic():
    """In sim mode, track dynamic attach/detach of the virtual IMU service from the UI."""
    current, task = None, None
    try:
        while True:
            svc = IMU_SERVICE
            if svc is not current:
                if task is not None:
                    task.cancel()
                    await asyncio.gather(task, return_exceptions=True)
                task = asyncio.create_task(imu_stream(svc)) if svc is not None else None
                current = svc
            await asyncio.sleep(0.2)
    finally:
        if task is not None:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)


@contextlib.asynccontextmanager
async def lifespan(app):
    tasks = [asyncio.create_task(stream())]
    service = IMU_SERVICE
    handler = None
    logger = logging.getLogger("imu_bridge")
    old_level, old_propagate = logger.level, logger.propagate
    # pyOCD is verbose at INFO; forward WARNING+ only onto the IMU timeline
    pyocd_logger = logging.getLogger("pyocd")
    pyocd_old = (pyocd_logger.level, pyocd_logger.propagate)
    pyocd_handler = None
    try:
        if service is not None:
            handler = ImuLogHandler()
            logger.addHandler(handler)
            logger.setLevel(logging.INFO)
            logger.propagate = False
            if imu_backend(service) == "swd":
                pyocd_handler = ImuLogHandler(level=logging.WARNING)
                pyocd_logger.addHandler(pyocd_handler)
                pyocd_logger.setLevel(logging.WARNING)
                pyocd_logger.propagate = False
            startup_error = None
            try:
                service.start()
                log("IMU attitude started (demo data)" if service.demo else
                    "SWD attitude reader started (pyOCD)" if imu_backend(service) == "swd" else
                    "Bus IMU enabled: ID 200 shares sync_read with servos (polled while clients connected)"
                    if imu_backend(service) == "bus" else "J-Link attitude reader started", "IMU")
            except Exception as exc:
                startup_error = f"Failed to start IMU: {type(exc).__name__}: {exc}"
                log(startup_error, "IMU", "error", exc=True)
            tasks.append(asyncio.create_task(imu_stream(service, startup_error)))
        else:
            tasks.append(asyncio.create_task(imu_stream_dynamic()))
        yield
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        if service is not None:
            try:
                await asyncio.to_thread(service.stop)
                log("IMU attitude stopped; probe connection released", "IMU")
            except Exception as exc:
                log(f"Failed to stop IMU: {type(exc).__name__}: {exc}", "IMU", "error", exc=True)
            finally:
                logger.removeHandler(handler)
                logger.setLevel(old_level)
                logger.propagate = old_propagate
                if pyocd_handler is not None:
                    pyocd_logger.removeHandler(pyocd_handler)
                    pyocd_logger.setLevel(pyocd_old[0])
                    pyocd_logger.propagate = pyocd_old[1]


app = Starlette(routes=[
    Route("/", index),
    Route("/imu_attitude.js", imu_attitude_file),
    Route("/api/info", info),
    Route("/api/poses", poses),
    Route("/api/logfile", logfile),
    Route("/model/{name}", model_file),
    WebSocketRoute("/ws", ws_endpoint),
], lifespan=lifespan)


def parse_args(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", help="Serial port, e.g. COM5 / /dev/ttyUSB0 / /dev/ttyS2")
    ap.add_argument("--baud", type=int, default=1_000_000)
    ap.add_argument("--ids", default=DEFAULT_IDS, help="Managed servo IDs, e.g. 20-24,30-34,10-14")
    ap.add_argument("--fake", action="store_true", help="No servos; run UI in simulation mode")
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--http-port", type=int, default=8080)
    imu = ap.add_mutually_exclusive_group()
    imu.add_argument("--imu-jlink", type=Path, metavar="CONFIG.json",
                     help="Enable J-Link IMU reader via local config JSON (streams over /ws)")
    imu.add_argument("--imu-swd", nargs="?", const="auto", metavar="UID",
                     help="Read IMU via pyOCD ST-Link / DAPLink (omit UID if only one probe attached; use --imu-jlink for J-Link)")
    imu.add_argument("--imu-bus", action="store_true",
                     help="Read IMU board ID 200 from the servo bus (defaults to Feetech; HD-1910 servos always use Feetech)")
    imu.add_argument("--imu-demo", action="store_true", help="Synthetic IMU data without J-Link")
    ap.add_argument("--imu-bus-protocol", choices=("dxl2", "feetech"), default="feetech",
                    help="IMU bus protocol; default feetech, or dxl2 for legacy DXL2 firmware")
    return ap.parse_args(argv)


def create_imu_service(args):
    # Skip importing J-Link / pyOCD bridges when IMU is disabled.
    imu_swd = getattr(args, "imu_swd", None)
    imu_bus = getattr(args, "imu_bus", False)
    if not args.imu_jlink and not args.imu_demo and imu_swd is None and not imu_bus:
        return None
    if imu_bus:
        from imu_bus import BusImuService
        # Match actual stream() polling rate: 30 Hz in fake/no-port mode, 50 Hz on real serial
        return BusImuService(poll_hz=FAKE_STREAM_HZ if args.fake or not args.port else STREAM_HZ,
                             protocol=getattr(args, "imu_bus_protocol", "feetech"))
    from imu_bridge import BridgeService, DEFAULT_FIRMWARE, validate_probe_settings
    if args.imu_demo:
        return BridgeService(demo=True)
    if imu_swd is not None:
        if not imu_swd.strip():
            raise ValueError("UID after --imu-swd cannot be empty; omit the argument when a single probe is attached")
        import importlib.util
        if importlib.util.find_spec("pyocd") is None:
            raise ValueError("--imu-swd requires pyOCD: pip install pyocd")
        if not DEFAULT_FIRMWARE.is_file():
            raise ValueError(f"IMU firmware file does not exist: {DEFAULT_FIRMWARE}")
        return BridgeService(backend="swd", probe_id=imu_swd.strip())
    path = args.imu_jlink.resolve()
    try:
        config = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        raise ValueError(f"Failed to read IMU config {path}: {exc}") from exc
    if not isinstance(config, dict):
        raise ValueError("IMU config must be a JSON object")
    unknown = set(config) - {"dll", "probe_serial", "firmware", "hz", "resume"}
    if unknown:
        raise ValueError("Unknown IMU config keys: " + ", ".join(sorted(unknown)))
    if not isinstance(config.get("dll"), str) or not config["dll"].strip():
        raise ValueError("IMU config must specify local JLink_x64.dll path in 'dll'")
    serial = config.get("probe_serial")
    if isinstance(serial, bool) or not isinstance(serial, int) or serial <= 0:
        raise ValueError("IMU config must specify a positive integer 'probe_serial' (no auto-selection)")
    resume = config.get("resume", False)
    if not isinstance(resume, bool):
        raise ValueError("IMU config 'resume' must be true or false")
    hz = config.get("hz", 20)
    if isinstance(hz, bool) or not isinstance(hz, (int, float)) or not math.isfinite(hz) or not 1 <= hz <= 20:
        raise ValueError("IMU config 'hz' must be a finite number between 1 and 20")

    def config_path(value):
        if not isinstance(value, str) or not value.strip():
            raise ValueError("IMU file path must be a non-empty string")
        candidate = Path(value).expanduser()
        return (candidate if candidate.is_absolute() else path.parent / candidate).resolve()

    dll = config_path(config["dll"])
    dll, serial = validate_probe_settings(dll, serial)
    firmware = config_path(config["firmware"]) if "firmware" in config else DEFAULT_FIRMWARE
    if not firmware.is_file():
        raise ValueError(f"IMU firmware file does not exist: {firmware}")
    return BridgeService(dll_path=dll, serial=serial, firmware=firmware, hz=float(hz), resume=resume)


def main(argv=None):
    global BUS, IDS, PRESENT, BAUD, IMU_SERVICE
    a = parse_args(argv)
    try:
        IMU_SERVICE = create_imu_service(a)
    except (ValueError, RuntimeError, OSError) as exc:
        raise SystemExit(f"IMU config error: {exc}") from exc
    IDS = parse_ids(a.ids)
    BAUD = a.baud
    log(f"Servo web console v{VERSION} starting, log file: {log_path()}", "System")
    if a.fake or not a.port:
        fallback_fake("No --port specified" if not a.port else "--fake")
    elif not open_bus(a.port, a.baud)["ok"]:
        # Keep server running if serial port fails to open so user can pick a port in the UI later
        fallback_fake(f"Cannot open serial port {a.port}")
    print(f"Servo web console v{VERSION} · Open http://127.0.0.1:{a.http_port}  (use host IP on LAN)", flush=True)
    uvicorn.run(app, host=a.host, port=a.http_port, log_level="warning")


if __name__ == "__main__":
    main()
