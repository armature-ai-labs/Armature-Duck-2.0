# -*- coding: utf-8 -*-
"""Feetech servo web debugging station: serial port + Web page slider + 3D Duck follows.

Usage:
  python server.py --port COM5                      # Windows, URT-2
  python server.py --port /dev/ttyUSB0              # On the board, URT-2 Insertion USB
  python server.py --port /dev/ttyS2                # On the board, use the half-duplex adapter board (first sudo systemctl stop robotd)
  python server.py --fake                           # No servo, see the interface
Then the browser opens http://<Host>:8080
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

# Debug bench version. If you change the front end or back end, add one: index.html Inside PAGE_VERSION It should be the same as here,
# The pages will be compared after being connected. If they are different, a prompt will appear."The page is old, Ctrl+F5".Changes noted in README The ”version” section of.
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
    """Stand-in without servo (simulation mode): The virtual servo moves at the speed of the real servo / The acceleration register takes a trapezoidal curve to the target,
    So poses, sliders, sequences, and animations are all there 3D The speed inside is the same as the real machine. The torque is on by default, and you can watch it move directly without connecting to the serial port.;
    When the torque is turned off, it will stop in place (there is no gravity and it will not fall down))."""

    MAX_SPEED = 3000                  # step/seconds: HD-1910 So many appointments at full speed, follow MAX_SPEED_REG consistent
    ACC_UNIT = 8.7 * 4096 / 360       # Register 41 One unit = 8.7°/s², Replace with step/s²
    ACC_MAX = 254 * ACC_UNIT          # 41 Write 0 = No acceleration limit, calculated according to the maximum

    def __init__(self, ids):
        self.pos = {i: 2048.0 for i in ids}
        self.vel = {i: 0.0 for i in ids}
        self.goal = {i: 2048 for i in ids}
        self.speed_reg = {i: 0 for i in ids}   # 46: 0 = No speed limit
        self.acc_reg = {i: 0 for i in ids}     # 41: 0 = Unlimited acceleration
        self.torque = {i: 1 for i in ids}
        self.offset = {i: 0 for i in ids}
        self.locked = {i: 1 for i in ids}   # Factory locked
        self.regs = {}                      # Other registers can be written and read at will., (id, Address) -> value
        self.stats = {"tx": 0, "rx_ok": 0, "timeout": 0, "bad_checksum": 0, "bad_id": 0}
        self.imu200 = None                  # Simulation IMU One when hanging imu_bus.FakeImu200, Answer ID 200
        self._t = time.monotonic()

    def _advance(self):
        """Press the wall clock to advance each virtual servo: accelerate towards the target, press when you are close to the target v² = 2·a·d Deceleration, the same as the servo’s own trapezoidal curve.
        Advance once before writing the register: otherwise, the time between the last read and this write will be made up according to the new target.."""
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
            if step * err > 0 and abs(step) >= abs(err):   # Walk towards the goal, and that’s it: stop on the goal. Carrying the target on your back (just changing direction) does not count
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
        # 42 Target, 46 Speed, 31 The offset is the same symbol as the real servo.-Amplitude(BIT15 = Negative), server use enc_sm Edit it and then write it
        self._advance()
        v &= 0xFFFF
        self.regs[(sid, addr)] = v
        if addr == 42:
            self.goal[sid] = feetech.sign15(v)
        elif addr == 46:
            self.speed_reg[sid] = v & 0x7FFF
        elif addr == 31:
            off = feetech.sign15(v)
            self.pos[sid] += off - self.offset[sid]       # Reading = Original + Offset(OFFSET_SIGN = +1)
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
        if addr == 40 and v != 128:          # Write 128 Follow HD-1910 Same: return success, do nothing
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
            if addr == 41:                   # Acceleration(+ target position + Time + Speed)
                self.acc_reg[sid] = data[0]
                if length >= 3:
                    self.goal[sid] = feetech.sign15(struct.unpack("<H", bytes(data[1:3]))[0])
                if length >= 7:
                    self.speed_reg[sid] = struct.unpack("<H", bytes(data[5:7]))[0] & 0x7FFF   # Symbol-Amplitude, take the amplitude
            if addr == 46:
                self.speed_reg[sid] = struct.unpack("<H", bytes(data[:2]))[0] & 0x7FFF
            if addr == 40:
                self.torque[sid] = data[0]

    def sync_read(self, ids, addr, n):
        out = {i: (0, bytes([self.torque[i]]) + bytes(n - 1) if addr == 40 else bytes(n)) if i in self.pos else None
               for i in ids}
        imu = self.imu200                    # The page may unplug the virtual board at any time: take it once, don’t judge it and then read it again. None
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
PORT = None        # Current serial port name; None = Fake bus
BAUD = 1_000_000
IDS = []
PRESENT = []
CLIENTS = set()
IMU_SERVICE = None  # optional IMU Reader(J-Link DLL or pyOCD); Shared with servo status /ws, Do not accept web control probe
LOG = []           # [{"n": serial number, "t": "hour:points:seconds", "cat": Classification, "level": info/warn/error, "msg": Text}]
LOG_N = 0
LOG_DIR = os.path.join(HERE, "logs")
LOG_CATS = ["System", "Bus", "Movement", "Calibration", "Register", "Posture", "Direction", "IMU"]   # The page itself also has a type of ”page’
LEVEL_TAG = {"info": "", "warn": "[Warning]", "error": "[Error]", "debug": "[Debug]"}
_log_io = threading.Lock()
STREAM_HZ = 50
FAKE_STREAM_HZ = 30    # Simulation mode does not occupy the bus, push faster, 3D Move smoothly
SPEED_UNIT = 1.0   # Speed register 46 One unit = How many steps/Seconds: Phase 18 BIT2=1 → 1(0.0146 rpm), BIT2=0 → 50(0.732 rpm)
MAX_SPEED_REG = 3000   # "No speed limit"How much to write: Phase BIT3=1 hour 0 = Fastest; BIT3=0 hour 0 = Stop, you have to write a large number(HD-1910 Full speed appointment 3000 step/seconds)
STREAM_LAST = {}       # goals_stream The target given to each star in the previous frame is used to calculate how fast this frame should be.


def release_speed(ids):
    """Release the upper limit of speed and set the maximum acceleration(41 = 0, 46 = MAX_SPEED_REG).Just write these two, **Do not touch target location 42**:
    Written in the previous package 41..47 Together with the target, the target is taken from the readback 67.The calibration is completed and the target is aligned with the current reading.,
    67 If you haven’t caught up yet, write the old goal back, and the torque joint will be pulled away next time.."""
    ids = list(ids)
    if ids:
        BUS.sync_write(41, 1, [(i, bytes([0])) for i in ids])
        BUS.sync_write(46, 2, [(i, struct.pack("<H", enc_sm(MAX_SPEED_REG))) for i in ids])


def read_phase():
    """Read only phase when connected 18, Determine the speed unit; retain the existing speed, acceleration and target of the servo."""
    global SPEED_UNIT, MAX_SPEED_REG
    if is_fake() or not PRESENT:
        return
    try:
        ph = BUS.read_u8(PRESENT[0], 18)
        SPEED_UNIT = 1.0 if ph & 0x04 else 50.0
        MAX_SPEED_REG = 0 if ph & 0x08 else int(3000 / SPEED_UNIT)
        log(f"Phase 18 = {ph}(BIT2={'1' if ph & 4 else '0'} → Speed unit {SPEED_UNIT:g} step/seconds; BIT3={'1 Speed 0=Fastest' if ph & 8 else '0 Speed 0=Stop'} → No limit to sketching {MAX_SPEED_REG})")
    except Exception as e:
        log(f"Failed to read phase, speed unit press 1 step/seconds: {type(e).__name__}: {e}", "System", "warn", exc=True)


def list_ports():
    """What serial ports are currently in the system. unplug USB The slogan will change afterward. You can select it directly on the page without restarting the service.."""
    try:
        from serial.tools import list_ports as lp
        return [{"device": p.device, "desc": (p.description or "").strip()} for p in lp.comports()]
    except Exception as e:
        log(f"Failed to list serial port: {type(e).__name__}: {e}", "Bus", "warn")
        return []


def bus_trace(line):
    """The original bytes sent and received by the serial port are only entered into the log file (the page will not be displayed, otherwise the screen will be refreshed)).
    When something goes wrong grep in the log file → / ← You can restore what happened on the bus at that time."""
    log(line, "Bus", "debug")


def open_bus(port, baud=None):
    """Open the serial port and take over the bus. Failure does not throw an exception and returns {ok, msg}, The page can still be used (fake bus)."""
    global BUS, PORT, BAUD, PRESENT
    baud = baud or BAUD
    try:
        bus = feetech.FeetechBus(port, baud)
    except Exception as e:
        ports = ", ".join(p["device"] for p in list_ports()) or "None"
        msg = f"Can’t open {port}: {type(e).__name__}: {e}; The serial port that can be seen now: {ports}"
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
    log(f"Serial port {port} @ {baud} Opened", "Bus")
    drop_sim_imu("Connect to the real serial port")
    do_scan(IDS)
    read_phase()
    return {"ok": True, "msg": f"{port} Connected, online {len(PRESENT)} pellets"}


def fallback_fake(why):
    """Return to the false bus when there is no serial port: the page opens and you can see the interface and 3D, The real servo just won’t move.."""
    global BUS, PORT, PRESENT
    BUS, PORT = FakeBus(IDS), None
    PRESENT = list(IDS)
    if imu_backend(IMU_SERVICE) == "bus":   # Startup parameters --imu-bus But there is no serial port: a virtual small board is hung on the fake bus. ID 200
        import imu_bus
        BUS.imu200 = imu_bus.FakeImu200()
    log(f"{why}, First use the dummy bus to lift up the page; plug it in USB Then select the serial port in the top bar of the page and click ”Connect’", "Bus", "warn")


def log_path():
    return os.path.join(LOG_DIR, f"servo-web-{time.strftime('%Y-%m-%d')}.log")


def log(msg, cat="System", level="info", exc=False):
    """cat: System / Bus / Movement / Calibration / Register / Posture / Direction / IMU.level: info / warn / error / debug.
    Each line is appended to logs/servo-web-Date.log(debug Only enter files, not page); exc=True Change the current exception traceback Write to file together.
    This file is the scene when a problem occurs. Send it or ask it to Claude Direct reading."""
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
    """Response to write command: 0 = normal; None = No reply (response level 0, or lost); others = There is an alarm in the servo status bit."""
    return "✓" if err == 0 else ("(No answer)" if err is None else f"(Status 0x{err:02X})")


def fmt_off(v):
    """Offset register 31: HD-1910 No. 15 bit is sign bit, 34279 = -1511.
    What is passed in may be the original register value, or it may be a negative number whose sign has been solved. Both must be printed correctly.."""
    if v is None:
        return "?"
    if v < 0:
        return str(v)                                  # Already signed, print directly
    return f"{feetech.sign15(v)}(Original{v})" if v & 0x8000 else str(v)


def is_fake():
    return isinstance(BUS, FakeBus)


async def index(request):
    # Prevent the browser from caching the page: After changing the front end, the old pages in the cache will run using the old logic. The phenomenon is like"The change did not take effect"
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
        return JSONResponse({"error": "model The directory is not generated, run build_model.py"}, status_code=404)
    return FileResponse(path)


POSES_DIR = os.path.join(HERE, "poses")
DIRS_FILE = os.path.join(HERE, "directions.json")


def load_dirs():
    """Direction of each servo +1 / -1.Click if it is not written in the file +1."""
    try:
        with open(DIRS_FILE, encoding="utf-8") as f:
            raw = json.load(f)
        return {int(k): (-1 if v == -1 else 1) for k, v in raw.items() if not k.startswith("_")}
    except FileNotFoundError:
        return {}
    except Exception as e:
        log(f"directions.json Unable to read, press all +1: {e}", "Direction", "warn")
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
SIM_CALIB_DIR = None   # Calibration backup of simulation mode: put it in the temporary directory, and the service will be gone as soon as it is turned off.


def calib_dir():
    """Where to put the calibration backup. Simulation mode cannot be used for real calib/: If the offset of the virtual servo is mixed in,
    Connect the real servo and click ”Undo” to write the virtual offset into the real servo.."""
    global SIM_CALIB_DIR
    if not is_fake():
        return CALIB_DIR
    if SIM_CALIB_DIR is None or not os.path.isdir(SIM_CALIB_DIR):
        SIM_CALIB_DIR = tempfile.mkdtemp(prefix="servo-web-sim-calib-")
    return SIM_CALIB_DIR


def backup_calibration(ids):
    """The offset of each chip (register 31), Write down the reading, torque, lock mark, and firmware version for cancellation.."""
    rows = {}
    for i in ids:
        try:
            ver = BUS.read(i, 0, 5)[1]
            rows[str(i)] = {"offset": BUS.read_u16(i, 31), "pos": feetech.sign15(BUS.read_u16(i, 56)),
                            "torque": BUS.read_u8(i, 40), "lock": BUS.read_u8(i, 55), "firmware": f"{ver[0]}.{ver[1]}"}
        except Exception as e:
            rows[str(i)] = {"error": f"{type(e).__name__}: {e}"}
            log(f"#{i} Unable to read during backup: {type(e).__name__}: {e}", "Calibration", "warn", exc=True)
    d = calib_dir()
    os.makedirs(d, exist_ok=True)
    now = time.time()                                  # With millisecond: the same second point will not conflict with the name twice, dictionary order = Chronological order
    fn = f"eeprom-{time.strftime('%Y%m%d-%H%M%S', time.localtime(now))}{int(now * 1000) % 1000:03d}.json"
    with open(os.path.join(d, fn), "w", encoding="utf-8") as f:
        json.dump({"time": time.strftime("%Y-%m-%d %H:%M:%S"), "servos": rows}, f, ensure_ascii=False, indent=1)
    return fn, rows


def shift_saved_poses(deltas, sign=1, only=None, exclude=()):
    """Readings for the same physical posture changed after recalibration delta.put poses/ The original reading stored in it is moved accordingly to avoid sending the old numbers incorrectly..
    only: Only move these files (used when undoing: only move the files that were moved back, and the newly saved files will not be touched.); exclude: Not moving (the posture that serves as the benchmark)).
    Sequence file only saved"How many degrees relative to a certain posture", No need to move. Returns the list of moved file names."""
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


CALIB_TOLERANCE = 2      # How many steps is the reading from the target after calibration?
DROOP_TOLERANCE = 3      # During the few milliseconds when the torque is turned off, the joint will not be compensated within the number of steps when the joint hangs down.
OFFSET_LIMIT = 2047      # Offset register 31 Safety range: the manual says 0~2047 means positive, 2048~4095 means negative,
                         # only |Offset| ≤ 2047 The understanding of several codes in this paragraph is consistent. If it exceeds the limit, it will not be written.
CALIB_LOCK = threading.Lock()   # Do not allow status polling to grab the bus during calibration: once sync_read Stuck can take hundreds of milliseconds,
                                # Just falls in the window of turning off torque, and the joint hangs down.
OFFSET_SIGN = None       # +1: Reading = Original + Offset; -1: Reading = Original − Offset. The manual is not written down, just turn it on and check it out.
CALIB_BIG_DEG = 30       # The set position is more than this many degrees away from the target: Confirm the page again, and the log will be listed separately (without blocking)


def enc_sm(v):
    """Symbol-Amplitude encoding: register 31(Offset), 42(target position), 46(Speed) are both BIT15 When the direction bit,
    Not two’s complement. write -5 To write 0x8005; written as 0xFFFB The servo will be understood as -32763, Then hit the limit at full speed."""
    v = int(v)
    return (0x8000 | (-v & 0x7FFF)) if v < 0 else (v & 0x7FFF)


enc_off = enc_sm          # The old name remains and is still used elsewhere.


def read_off(i):
    return feetech.sign15(BUS.read_u16(i, 31))


def read_pos(i):
    return feetech.sign15(BUS.read_u16(i, 56))


def write_off(i, v):
    return BUS.write_u16(i, 31, enc_sm(v))


def wait_off_change(i, was, ms=20):
    """After writing the offset, poll whether it has landed. Wait at most. ms milliseconds. than fixed sleep Strong:
    Normal landing 1~2 ms, Fixed sleep 20 ms It’s like giving it away for free 18 ms Gravity sag. Return (Offset read, Has it changed?)."""
    end = time.monotonic() + ms / 1000.0
    off = was
    while True:
        off = read_off(i)
        if off != was or time.monotonic() >= end:
            return off, off != was


def probe_offset_sign(i):
    """Detect the sign direction of an offset: when the torque is on, set the offset +1, See which way the reading moves.

    Only move 1 step(0.09°), And it is done outside the calibration window, so it does not affect the accuracy. The firmware of the same model is the same, please check it once 15 Shared.
    It relies on it to write the bottom-up plan in place at once; if you can’t find it out, try both directions (slow, but still safe))."""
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
        write_off(i, o0)                      # Restore immediately, just explore
        wait_off_change(i, o0 + 1)
        BUS.lock(i)
        if r1 == r0:
            log(f"Offset Sign Probe: #{i} Offset +1 Reading has not changed({r0}), The direction is unknown, try both directions when trying to find out.", "Calibration", "warn")
            return None
        OFFSET_SIGN = 1 if r1 > r0 else -1
        log(f"Offset Sign Probe: #{i} Offset +1 → Reading {r0}→{r1}, That is, ”reading = Original {'+' if OFFSET_SIGN > 0 else '−'} Offset’", "Calibration")
        return OFFSET_SIGN
    except Exception as e:
        log(f"Offset symbol probe failed: {type(e).__name__}: {e}", "Calibration", "warn", exc=True)
        return None


def calibrate_by_offset(i, target, trail):
    """The bottom line: servo company 0x0B Doesn’t recognize time either, calculates offset and writes register by itself 31.

    The symbol direction gives priority to the result of the probe (one write is enough); if it cannot be detected, try both directions and read back for verification..
    As long as it fails, the original offset will be written back, even if an exception is thrown midway. —— Never leave a random offset for the servo.
    Back (Success or failure, Reading after calibration, Current offset)."""
    o0, r0 = read_off(i), read_pos(i)
    signs = [OFFSET_SIGN] if OFFSET_SIGN else [1, -1]
    ok, pos, off = False, r0, o0
    try:
        for sign in signs:
            cand = o0 + sign * (target - r0)
            if abs(cand) > OFFSET_LIMIT:
                trail.append(f"Offset{cand:+d}Over range skip")
                continue
            write_off(i, cand)
            off, _ = wait_off_change(i, off)
            pos = read_pos(i)
            trail.append(f"Write offset{cand}→Reading{pos}")
            if abs(pos - target) <= CALIB_TOLERANCE:
                ok = True
                return True, pos, off
        return False, pos, off
    finally:
        if not ok and off != o0:
            try:
                write_off(i, o0)
                off, _ = wait_off_change(i, off)
                trail.append(f"failed, the offset has been restored to{o0}")
            except Exception as e:
                log(f"#{i} Restoring the offset also failed after the cover-up failed.: {type(e).__name__}: {e}", "Calibration", "error", exc=True)


def calibrate_one(i, before, target=2048):
    """Position calibration of a servo: let its ”current position” reading become target(Default 2048 = Official zero position).

    Two roads: use first 0x0B Position calibration command (the servo calculates the offset and saves it by itself) EEPROM), If it does not take effect, calculate the offset and write the register by yourself. 31.
    HD-1910(firmware 3.46)Does not recognize torque switch writing 128: 2026-09-20 Actual measurement 4 Wheel, unlock, torque off write 128,
    15 None of the offsets have changed, and the response is still the same."Succeeded"Answer —— So**The criterion does not depend on the response, but on whether the offset register has changed.**.

    During the off-torque period, the joint is pressed down by gravity (actual measurement of the neck 0.62 step/milliseconds), while USB One round trip to the serial port 1~16 ms, The window cannot be zeroed.
    The countermeasure is to reduce the sagging**Calculate compensation**:

        Reading before calibration pre(The torque is still on, and the servo is against your position.)
        Read this position after calibration target(0x0B definition), the offset has changed Δ
        Sagging d = pre − target + Symbol × Δ          ← All three numbers can be read

    Move the offset further d, The position you set is just right for reading. target.The joint itself does not move (stops where it hangs down)),
    Even after the torque is restored, it will not go back on its own. —— If you want to go back, use ”Return to Zero” and drive at the normal speed limit..

    Sequence: Suppress acceleration/Speed → Unlock → Read pre → Turn off torque and**Readback confirmation is really off** → 0x0B → Poll offset confirmation landing
    → Tell everything before you hit the ground → Calculate sagging compensation → Goal written**Current reading**(Never write target, Even if you make a mistake in judgment, your joints will not be strained.)
    → Torque recovery → Lock → Recovery speed. An error occurred, finally Still writing the target, restoring torque, and locking.
    Back {"ok", "pre", "pos", "target", "droop", "method", "why"}."""
    was_on = before.get("torque") == 1
    old_off = before.get("offset")
    trail, step, ok, pre, pos, off, why = [], "Speed limit", False, None, None, None, ""
    method, droop = "0x0B", 0
    try:
        # Safety Net: Squeeze this to slow and small acceleration during calibration. If a step is misjudged, the joints will move slowly and people can reach out to block it.
        BUS.write_u8(i, 41, 10)
        BUS.write_u16(i, 46, enc_sm(200))
        step = "Unlock"
        trail.append("Unlock" + _ack(BUS.unlock(i)))
        step = "Read current position"
        pre = read_pos(i)                     # The torque is still on, and what is read is the position of the servo. = Your position
        o_before = read_off(i)
        if was_on:
            step = "Off torque"
            BUS.write_u8(i, 40, 0)
            if BUS.read_u8(i, 40) != 0:       # If this bag is lost 0x0B It will be executed when the torque is on. Once the offset is changed, it will pull at full speed.
                BUS.write_u8(i, 40, 0)
                if BUS.read_u8(i, 40) != 0:
                    raise feetech.BusError("Torque off is not effective (readback is not 0), Don’t dare to do it further")
            trail.append("Off torque✓")
        step = "0x0B Position calibration"
        trail.append(f"0x0B→{target}" + _ack(BUS.calibrate_to(i, target)))
        step = "Confirm that the offset has changed"
        off, changed = wait_off_change(i, o_before)
        pos = read_pos(i)
        ok = changed or abs(pre - target) <= CALIB_TOLERANCE   # It is already on the target, so the offset remains unchanged.
        if not ok:
            step = "Bottom line: write offset register 31"
            trail.append("0x0B The offset is not changed, and the write offset is used instead.")
            ok, pos, off = calibrate_by_offset(i, target, trail)
            method = "Write offset 31"
        if ok:
            step = "Calculate sagging and compensate"
            sign = OFFSET_SIGN or 1
            droop = pre - target + sign * (off - o_before)
            if abs(droop) > DROOP_TOLERANCE and abs(off - sign * droop) <= OFFSET_LIMIT:
                write_off(i, off - sign * droop)
                off, _ = wait_off_change(i, off)
                pos = read_pos(i)
                trail.append(f"Drooped during torque off{droop:+d}step, offset and then add{-sign * droop:+d}")
            elif abs(droop) > DROOP_TOLERANCE:
                trail.append(f"drooped{droop:+d}The step compensation exceeds the range and there is no compensation.")
        step = "Write goals"
        trail.append(f"Target{pos}" + _ack(BUS.write_u16(i, 42, enc_sm(pos))))   # Always write the current reading
        if was_on:
            step = "Open torque"
            trail.append("Open torque" + _ack(BUS.write_u8(i, 40, 1)))
        if not ok:
            why = f"0x0B Neither the offset nor the write offset changed the offset (still {fmt_off(o_before)}), Reading {pos} No {target}"
    except Exception as e:
        ok = False
        why = f"Stuck in‘{step}’: {type(e).__name__}: {e}"
        trail.append("✗" + why)
        log(f"#{i} {why}", "Calibration", "error", exc=True)
    finally:
        # No matter how wrong the above is, the target must be aligned with the current reading (the next time the torque is turned on, the joint will not be pulled away according to the old coordinate system.)→ Torque recovery → Lock → Recovery speed
        try:
            p = read_pos(i)
            BUS.write_u16(i, 42, enc_sm(p))
            if was_on and BUS.read_u8(i, 40) != 1:
                BUS.write_u8(i, 40, 1)
                trail.append("Torque restored")
        except Exception as e:
            trail.append(f"✗Closing (write goals/Restoring torque): {type(e).__name__}: {e}")
            log(f"#{i} Ending failed. This engine may be unloading and the target register points to the old position. Write the target manually before turning on the torque.: "
                f"{type(e).__name__}: {e}", "Calibration", "error", exc=True)
        try:
            BUS.lock(i)
            locked = BUS.read_u8(i, 55)
            trail.append("Lock✓" if locked == 1 else f"Read back the lock flag after locking {locked}")
        except Exception as e:
            trail.append(f"✗Lock: {type(e).__name__}: {e}")
            log(f"#{i} Locking failed, the servo may still be unlocked.: {type(e).__name__}: {e}", "Calibration", "error", exc=True)
        try:
            release_speed([i])
        except Exception:
            pass
    gap = "" if pre is None else f", Poor {(target - pre) * 360 / 4096:+.1f}°"
    head = (f"#{i} Reading {pre if pre is not None else '?'}→{pos if pos is not None else '?'}(Target {target}{gap}, {method})"
            f" Offset {fmt_off(old_off)}→{fmt_off(off)}"
            + (f" Sagging{droop:+d}step" if droop else "")
            + ("" if before.get("lock") == 1 else f" Calibrate front lock mark {before.get('lock')}")
            + f" Torque original{'On' if was_on else 'Off'}")
    log(head + " · " + " ".join(trail) + ("" if ok else f" · Failed: {why}"), "Calibration", "info" if ok else "warn")
    return {"ok": ok, "pre": pre, "pos": pos, "target": target, "droop": droop, "method": method, "why": why}


def save_json_atomic(path, obj):
    """Write first .tmp Change the name again: json.dump If it crashes after writing half of it, a half file will be left.,
    The posture that cannot be read/Backup files will only be silently skipped, which is equivalent to silently losing data.."""
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


# Official pose: microduck_rl src/mjlab_microduck/robot/microduck/scene.xml of keyframe(d424a0c), Radian, model convention.
# Follow index.html of OFFICIAL_POSES It’s the same one. Only ”folding” can be used as a calibration benchmark: the duck can lie on its own when folded, with its knees supported by the parts.
OFFICIAL_FOLD = {20: 0, 21: 0, 22: 1.57, 23: 1.57, 24: 0, 30: 1, 31: 1, 32: 0, 33: 0,
                 10: 0, 11: 0, 12: -1.57, 13: -1.57, 14: 0}
# Folding for calibration: Leg press official FOLD, Straighten the head and neck (neck, head pitch 0°), Shut your mouth. official FOLD neck / Head 57° Not a point of contact
# (When the legs are folded, the neck should be turned 66.6° Just came across parts, fold_contact Forget it), it’s not possible to place it accurately with your eyes; it’s much easier to place it with your neck upright and your head looking straight. Zero o’clock is still official 2048
FOLD_CALIB = {**OFFICIAL_FOLD, 30: 0, 31: 0, 34: 0}
OFFICIAL_REFS = {"@official:FOLD": ("Official folding (head and neck straightened)", FOLD_CALIB)}


def official_targets(ref):
    """Target reading for official benchmark: 2048 + angle × 4096/2π × ±.± use directions.json, Follow 3D, The posture is sent consistently."""
    label, rad = OFFICIAL_REFS[ref]
    dirs = load_dirs()
    return label, {i: int(round(2048 + a * 4096 / (2 * math.pi) * dirs.get(i, 1))) for i, a in rad.items()}


def read_pose_file(fn):
    if not fn or os.path.basename(fn) != fn or not fn.endswith(".json"):
        raise ValueError(f"Unknown gesture file {fn!r}")
    with open(os.path.join(POSES_DIR, fn), encoding="utf-8") as f:
        return json.load(f)


def calib_targets(ref):
    """Baseline → (name, {id: Target reading}, Is it an official benchmark?).The page confirmation box and the true calibration use the same copy, and they are not counted separately.."""
    if not ref:
        return "Zero position 2048", {i: 2048 for i in IDS}, False
    if ref in OFFICIAL_REFS:
        label, targets = official_targets(ref)
        return label, targets, True
    pose = read_pose_file(ref)
    return (f"Posture‘{pose.get('name', ref)}’({ref})",
            {int(r["id"]): int(r["pos"]) for r in pose.get("rows", [])}, False)


def calib_plan(ids, ref=None):
    """Show the page before calibration: how much does each one read now, how much should it be written, and how many degrees are it different from? Read only, do not write to the servo.
    Much worse(> CALIB_BIG_DEG)No blocking: This is how it turned half a turn when installing the steering wheel. The calibration just corrected it.;
    The page will confirm again, reminding you to exclude ”Direction ± Set reversed’."""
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
    """(see below). Hold the entire section CALIB_LOCK: Status polling and another tab have to make way."""
    with CALIB_LOCK:
        return _calibrate_mid_all(ids, ref)


def _calibrate_mid_all(ids, ref=None):
    """Calibrate the ”current position” of the selected servo to the target reading, one by one: each servo will only turn off the torque for a few milliseconds, and the other servos will still be supported..

    ref=None: All goals are 2048, The duck should be in the official zero position (legs straight, feet vertical, head looking straight, mouth closed)).
    ref=Attitude file name: The target is the reading stored in that attitude. For example, ”shrink”: the duck can shrink and stabilize itself, and it relies on mechanical contact to position it more accurately than holding it by hand..
    Zero is always official 2048, The posture is only used as a ”calibration fixture”, so there is no need to add official codes, strategies, or other postures. offset.

    The posture of saving can’t be moved: school is here 2048 The zero position has been changed. The previously saved attitude is the old reading, so it needs to be moved accordingly.;
    Calibrating by attitude is the set of readings that brings the servo back to the reference attitude. Other attitude and reference are stored in the same set of readings and will not be moved (after the servos are replaced or the steering wheel is reinstalled, they will be correct again after calibration))."""
    # Official reference (folding) and zero position 2048 The same is done when setting the zero point: the target comes from the official angle, not the stored reading, so the stored posture must be converted accordingly.
    name, targets, official = calib_targets(ref)
    if official:
        name += "(" + " ".join(f"{i}→{targets[i]}" for i in ids if i in targets) + ")"
    elif not ref:
        targets = {i: 2048 for i in ids}
    pose_ref = bool(ref) and not official
    sim = is_fake()
    # Simulation: The readings of the virtual servo have nothing to do with the real servo. None of the saved postures (the readings of the real servo) will be moved.
    shift = not pose_ref and not sim
    log(f"Start calibration {len(ids)} Arrived{name}: {ids}" + ("(Simulation: only change the virtual servo, save the backup in the temporary directory, and the saved posture will not be moved.)" if sim else ""), "Calibration")
    fn, before = backup_calibration(ids)
    log(f"Original offset, readings, torque, lock flags are backed up in {'Temporary directory ' + calib_dir() + os.sep if sim else 'calib/'}{fn}", "Calibration")
    probe_offset_sign(next((i for i in ids if "offset" in before.get(str(i), {})), ids[0]))
    ok, bad, deltas, big = [], {}, {}, {}
    for i in ids:
        b = before.get(str(i), {})
        if i not in targets:
            bad[i] = "This one is not included in the reference pose."
            continue
        if not 0 <= targets[i] <= 4095:               # The posture file can be modified by experts JSON, Correcting a single number will result in a ridiculous reading.
            bad[i] = f"Target {targets[i]} Absent 0~4095, Leave it alone"
            continue
        if "offset" not in b:
            bad[i] = "Unable to read during backup, it was not touched."
            continue
        r = calibrate_one(i, b, targets[i])
        if r["ok"]:
            ok.append(i)
            # The same physical location (the one you placed), the reading is from pre became target —— Sagging has been compensated
            deltas[str(i)] = r["target"] - r["pre"]
            if abs(deltas[str(i)]) * 360 / 4096 > CALIB_BIG_DEG:
                big[i] = deltas[str(i)] * 360 / 4096
        else:
            bad[i] = r["why"]
    # First place ”what you plan to move” before actually moving it: if it’s the other way around, if it collapses in the middle, you can’t move it back.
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
        log(f"The saved posture is converted to the new zero point: {moved}(" + " ".join(f"#{k}{v:+d}" for k, v in deltas.items() if v) + ")", "Posture")
    if big:
        # Don’t block it, just mark it: it will be worse if the steering wheel is turned half a turn when installing it. 180°, The calibration is corrected exactly; direction ± If the setting is reversed, the difference will be so much. It is wrong to enter that kind of school.
        log(f"The positions of these stars are far from the target. {CALIB_BIG_DEG}° above: " + " ".join(f"#{i} {d:+.1f}°" for i, d in big.items())
            + ".It doesn’t matter if the steering wheel is turned half a turn when installing it; if the direction ± The setting is reversed. The zero point calibrated this time is wrong: use the slider to open the torque a little., "
            "Look 3D Is the direction of rotation of the joint here consistent with that of the real thing? If not, undo or modify it. ±, Recalibrate", "Calibration", "warn")
    log(f"Calibration completed({name}): Succeeded {len(ok)} pellets {ok}" + (f"; Failed {len(bad)} pellets {sorted(bad)}, See the row above for each star for the reason." if bad else "")
        + f"; Backup {'Temporary directory (simulated)' if sim else 'calib/'}{fn}", "Calibration", "warn" if bad or big else "info")
    return {"type": "calib_result", "ok": ok, "bad": {str(k): v for k, v in bad.items()}, "backup": fn,
            "big": {str(k): round(v, 1) for k, v in big.items()}}


def undo_calibration():
    """(see below). Hold the entire section CALIB_LOCK."""
    with CALIB_LOCK:
        return _undo_calibration()


def _undo_calibration():
    """Write back the offset in the latest backup (turn off torque → Unlock → Write 31 → Lock), the target position is changed to the current reading, and the torque status remains the same.."""
    d = calib_dir()
    files = sorted(f for f in os.listdir(d) if f.startswith("eeprom-")) if os.path.isdir(d) else []
    if not files:
        log("No reversible median calibration" + ("(Simulation mode only undoes the calibration done in simulation)" if is_fake() else ""), "Calibration", "warn")
        return {"type": "calib_result", "ok": [], "bad": {}, "backup": None}
    fn = files[-1]
    with open(os.path.join(d, fn), encoding="utf-8") as f:
        rec = json.load(f)
    log(f"Start undoing: put calib/{fn}({rec.get('time', '?')})Write back the offset in", "Calibration")
    ok, bad = [], {}
    for k, row in rec["servos"].items():
        i = int(k)
        if "offset" not in row:
            log(f"#{i} No offset in backup({row.get('error', '?')}), Skip", "Calibration", "warn")
            continue
        trail, step, on = [], "Read current status", False
        try:
            on = BUS.read_u8(i, 40) == 1
            off0, p0 = BUS.read_u16(i, 31), read_pos(i)
            if on:
                step = "Off torque"
                BUS.write_u8(i, 40, 0)
                if BUS.read_u8(i, 40) != 0:     # Same as calibration: this package is lost, changing the offset is equivalent to letting the joint run at full speed
                    BUS.write_u8(i, 40, 0)
                    if BUS.read_u8(i, 40) != 0:
                        raise feetech.BusError("Torque off is not effective (readback is not 0), Don’t dare to write offset")
                trail.append("Off torque✓")
            step = "Unlock"
            trail.append("Unlock" + _ack(BUS.unlock(i)))
            step = "Write offset"
            trail.append(f"Write offset{fmt_off(row['offset'])}" + _ack(BUS.write_u16(i, 31, row["offset"])))
            step = "Read back"
            wait_off_change(i, feetech.sign15(off0))   # Polling landing, don’t sleep regularly 20 ms Let the joints hang more
            off1, p1 = BUS.read_u16(i, 31), read_pos(i)
            step = "Write goals"
            trail.append(f"Target{p1}" + _ack(BUS.write_u16(i, 42, enc_sm(p1))))
            if on:
                step = "Open torque"
                trail.append("Open torque" + _ack(BUS.write_u8(i, 40, 1)))
            good = off1 == row["offset"]
            (ok.append(i) if good else bad.__setitem__(i, f"offset written {row['offset']} Read back {off1}"))
            log(f"#{i} Offset {fmt_off(off0)}→{fmt_off(off1)}(Backup value {fmt_off(row['offset'])}) Reading {p0}→{p1} · " + " ".join(trail),
                "Calibration", "info" if good else "warn")
        except Exception as e:
            bad[i] = f"Stuck in‘{step}’: {type(e).__name__}: {e}"
            log(f"#{i} Cancel{bad[i]}(Torque{'Not restored' if on else 'Originally closed'})", "Calibration", "error", exc=True)
        finally:
            try:                                       # Same ending as calibration: target current reading and restore torque
                p = read_pos(i)
                BUS.write_u16(i, 42, enc_sm(p))
                if on and BUS.read_u8(i, 40) != 1:
                    BUS.write_u8(i, 40, 1)
            except Exception as e:
                log(f"#{i} Failed to undo the ending, this star may be unloading: {type(e).__name__}: {e}", "Calibration", "error", exc=True)
            try:
                BUS.lock(i)
            except Exception as e:
                log(f"#{i} Lock failed: {type(e).__name__}: {e}", "Calibration", "error", exc=True)
    if rec.get("sim"):
        pass                                           # From the school in the simulation: I didn’t move my posture at that time, and I didn’t move even after canceling it.
    elif "shifted" in rec:
        # What was moved previously must be moved back; the newly saved posture after calibration is saved according to the new coordinate system and must be moved back.,
        # Otherwise, after canceling the physical postures they point to, the overall position will be biased. delta Step, push the joint to the limit as soon as you move
        later = []
        t0 = rec.get("time", "")
        for p in list_poses():
            if p["file"] in rec["shifted"] or not p.get("goals"):
                continue
            if (p.get("time") or "") >= t0[:16]:
                later.append(p["file"])
        moved = shift_saved_poses(rec.get("deltas", {}), sign=-1, only=set(rec["shifted"]) | set(later))
        if moved:
            log(f"Convert the saved posture back to the original zero point: {moved}" + (f"(among them {later} It is saved after calibration, and it needs to be moved if it is saved according to the new zero point.)" if later else ""), "Posture")
    elif any(rec.get("deltas", {}).values()):
        log("This backup is 0.8.0 In the past, I don’t remember which postures were moved at that time. The postures did not move back automatically. If necessary, check manually.", "Posture", "warn")
    os.rename(os.path.join(d, fn), os.path.join(d, "undone-" + fn))
    log(f"Cancellation completed({fn} Name changed undone-{fn}): {len(ok)} offset writeback" + (f"; Failed {sorted(bad)}" if bad else ""),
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
                    log(f"Posture file {fn} Can’t read: {type(e).__name__}: {e}", "Posture", "warn")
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
    log(f"The posture has been saved poses/{fn}({len(rows)} pellets)" + (f"; Cannot read {missing}, Not saved" if missing else ""), "Posture", "warn" if missing else "info")
    return fn


def delete_pose(fn):
    """Not really deleted: move in poses/.trash/, Add time before the file name. If you delete it by mistake, get it back from there. Only recognize poses/ Inside .json."""
    if not fn or os.path.basename(fn) != fn or not fn.endswith(".json"):
        raise ValueError(f"Unknown gesture file {fn!r}")
    src = os.path.join(POSES_DIR, fn)
    if not os.path.isfile(src):
        raise ValueError(f"poses/ None {fn}")
    trash = os.path.join(POSES_DIR, ".trash")
    os.makedirs(trash, exist_ok=True)
    dst = os.path.join(trash, f"{time.strftime('%Y%m%d-%H%M%S')}-{fn}")
    os.replace(src, dst)
    log(f"Posture deleted: {fn}(Move to poses/.trash/, If you want to find it, move it back.)", "Posture")


async def logfile(request):
    path = log_path()
    if not os.path.exists(path):
        return JSONResponse({"error": "No logs today"}, status_code=404)
    return FileResponse(path, media_type="text/plain; charset=utf-8", headers={"Cache-Control": "no-store"})


async def poses(request):
    return JSONResponse(list_poses())


async def info(request):
    return JSONResponse({"version": VERSION, "ids": IDS, "present": PRESENT, "names": JOINT_NAMES, "fake": is_fake(),
                         "stats": BUS.stats, "log": LOG[-50:]})


def torque_on_aligned(ids):
    """Set the target before turning on the torque(42)Align with current reading. When the torque is turned off, the joints are broken with hands, or the posture is turned off when the torque is turned off. / Calibrated,
    The target register still has the old value. As soon as the torque servo is turned on, it will rush over at the speed of release..
    Sequence: Read Torque → Closed reading position → Write goals = Position (with reply)→ Direct reading 42 Check → Open torque.
    Check reading 42 itself, don’t look at the status 67: 67 It has not been verified whether it can keep up with the real machine. It is already on and does not move its target (which may be walking).
    The one where the position cannot be read and the target cannot be written cannot be opened. Return (Open, {id: Target}, {id: Reason for not opening})."""
    tq = BUS.sync_read(ids, 40, 1)
    already = [i for i in ids if tq.get(i) and tq[i][1][0] == 1]
    need = [i for i in ids if i not in already]
    aligned, bad = {}, {}
    st = BUS.states(need) if need else {}
    for i in need:
        if not st.get(i):
            bad[i] = "The position cannot be read, and the torque is not turned on (it may rush to the old target if it is turned on))"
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
                bad[i] = f"Target writing {p} Read back {got}, No torque on"
        except Exception as e:
            bad[i] = f"Error writing target({type(e).__name__}: {e}), No torque on"
    on = already + [i for i in need if i in aligned]
    if on:
        BUS.sync_write(40, 1, [(i, bytes([1])) for i in on])
    return on, aligned, bad


def do_scan(ids):
    global PRESENT
    found = [i for i in ids if BUS.ping(i) is not None]
    PRESENT = found
    lost = [i for i in ids if i not in found] if len(ids) <= 32 else []
    log(f"Scan {ids[0]}..{ids[-1]}: Online {len(found)} pellets {found}" + (f"; Not online {lost}" if lost else ""),
        "Bus", "warn" if lost else "info")
    return found


def do_timing(n=200):
    """sync_read All online servos n times, depending on time consumption and failure."""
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


SIM_IMU_OWNED = False   # current IMU_SERVICE Is it connected in the ”Simulation” page (the startup parameters are not under its control))
SIM_IMU_LOCK = threading.Lock()   # If you click two tabs at the same time or bump into ”Connect Serial Port”, don’t change half of them.


def imu_config_frame():
    return {"type": "imu_config", "enabled": IMU_SERVICE is not None,
            "protocol": getattr(IMU_SERVICE, "protocol", None), "sim_imu": sim_imu_mode()}


def drop_sim_imu(why):
    """When connecting to the real serial port, unplug the virtual board connected in the simulation: there is no it on the real bus, and the page will always display the fake posture if it is left on. Given by the startup parameters IMU Not moving."""
    global IMU_SERVICE, SIM_IMU_OWNED
    with SIM_IMU_LOCK:
        if not SIM_IMU_OWNED:
            return False
        IMU_SERVICE, SIM_IMU_OWNED = None, False
    log(f"{why}: Virtual connected in simulation IMU The small board has been pulled out; true IMU Use startup parameters --imu-bus / --imu-swd / --imu-jlink", "IMU")
    return True


def sim_imu_mode():
    """Simulation IMU Now is: off No answer / on Virtual board online / lost The virtual board is offline; it is not a return of simulated connection. None."""
    if not SIM_IMU_OWNED or IMU_SERVICE is None:
        return "off" if is_fake() and IMU_SERVICE is None else None
    return "on" if getattr(BUS, "imu200", None) is not None else "lost"


def set_sim_imu(mode):
    """Connect in simulation mode / Unplug virtual IMU Small board. Going is --imu-bus Same path: virtual small board is hung on the fake bus Answer ID 200."""
    with SIM_IMU_LOCK:
        return _set_sim_imu(mode)


def _set_sim_imu(mode):
    global IMU_SERVICE, SIM_IMU_OWNED
    import imu_bus
    if not is_fake():
        raise ValueError("The real serial port is connected and the virtual one cannot be used. IMU; True IMU Use startup parameters --imu-bus / --imu-swd / --imu-jlink")
    if IMU_SERVICE is not None and not SIM_IMU_OWNED:
        raise ValueError("Already specified when starting the service IMU(startup parameters), do not change in the page")
    if mode == "off":
        IMU_SERVICE, SIM_IMU_OWNED = None, False
        BUS.imu200 = None
        log("Simulation: Unplug virtual IMU Small board, the page hides the posture panel", "IMU")
    elif mode in ("on", "lost"):
        if IMU_SERVICE is None:
            IMU_SERVICE, SIM_IMU_OWNED = imu_bus.BusImuService(poll_hz=FAKE_STREAM_HZ), True
        if mode == "on":
            if BUS.imu200 is None:
                BUS.imu200 = imu_bus.FakeImu200()
            log("Simulation: connect to virtual IMU Small board (on the fake bus ID 200, Follow --imu-bus Same road)", "IMU")
        else:
            BUS.imu200 = None
            log("Simulation: virtual board disconnected —— See what happens on the debugging bench 200 Dequeue, change to separate PING", "IMU")
    else:
        raise ValueError(f"Unknown simulation IMU Mode: {mode}")
    return imu_config_frame()


def handle(cmd):
    """WebSocket Instruction, executed synchronously (running in thread). Return to the front end dict or None."""
    op = cmd.get("op")
    if op == "sim_imu":
        set_sim_imu(cmd.get("mode"))
        return None                  # ws_endpoint Broadcast the new configuration to all pages
    if op == "imu_protocol":
        service = IMU_SERVICE
        if service is None or imu_backend(service) != "bus":
            raise ValueError("Only enabled --imu-bus The bus protocol can be switched only when")
        protocol = cmd.get("protocol")
        if protocol not in ("dxl2", "feetech"):
            raise ValueError("The protocol must be dxl2 or feetech")
        # Wait for an in-flight serial transaction to finish before changing
        # protocol, so the old request cannot be mistaken for the new one.
        if isinstance(BUS, FakeBus):
            changed = service.set_protocol(protocol)
        else:
            with BUS._io:
                changed = service.set_protocol(protocol)
        log(f"IMU Bus protocol{'Switch to ' + protocol if changed else 'keep ' + protocol}", "IMU")
        return imu_config_frame()
    if op == "goal":
        BUS.write_u16(int(cmd["id"]), 42, int(cmd["pos"]) & 0xFFFF)
    elif op == "goals":  # {id: pos}
        items = [(int(i), struct.pack("<H", int(p) & 0xFFFF)) for i, p in cmd["goals"].items()]
        BUS.sync_write(42, 2, items)
    elif op == "goals_stream":
        # Continuous flow: Give the target position each frame, and set the upper speed limit to"Just in time dt Walk inside", Maximum acceleration.
        # The servo will continue to move at the matching speed and will not rush and stop every frame. Sent at the end stream_end Release the speed.
        dt = max(0.01, float(cmd.get("dt", 0.05)))
        want = {int(i): int(p) & 0xFFFF for i, p in cmd["goals"].items()}
        fresh = [i for i in want if i not in STREAM_LAST]
        if fresh:
            st = BUS.states(fresh)
            for i in fresh:
                STREAM_LAST[i] = (st[i]["pos"] if st.get(i) else want[i])
        items = []
        for i, p in want.items():
            sps = abs(p - STREAM_LAST[i]) / dt * 1.2          # stay 20% There is room left, I would rather arrive earlier.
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
        # Smooth motion: write once 41..47 = Acceleration(1) target position(2) Time(2)=0 Speed(2), The servo takes a trapezoidal curve to the end point on its own.
        # Speed button |end point-current| / seconds Calculation, the unit is by phase BIT2 fixed(SPEED_UNIT step/seconds per unit).
        # Return immediately after sending, don’t wait here - if you wait, all subsequent instructions (such as the smart head flow) will be blocked. The page will be posted after it is finished. goals_verify and release.
        seconds = max(0.2, float(cmd.get("seconds", 2)))
        acc = max(1, min(254, int(cmd.get("acc", 30))))
        want = {int(i): int(p) & 0xFFFF for i, p in cmd["goals"].items()}
        st = BUS.states(list(want))
        items, speeds = [], {}
        for i, p in want.items():
            cur = st[i]["pos"] if st.get(i) else p
            sps = abs(p - cur) / seconds                       # step/seconds
            reg = max(1, min(32767, int(round(sps / SPEED_UNIT)))) if sps > 0 else 1
            speeds[i] = reg
            items.append((i, bytes([acc]) + struct.pack("<H", p) + struct.pack("<H", 0) + struct.pack("<H", reg)))
        BUS.sync_write(41, 7, items)
        for i in want:
            STREAM_LAST.pop(i, None)
        log(f"Smooth {seconds}s acc={acc} Speed unit={SPEED_UNIT:g}step/s → " + " ".join(f"{i}:{want[i]}@{speeds[i]}" for i in want), "Movement")
    elif op == "release":
        ids = [int(i) for i in cmd.get("ids", [])] or (PRESENT or IDS)
        release_speed(ids)
        for i in ids:
            STREAM_LAST.pop(i, None)
    elif op == "goals_verify":  # Same as above, but read back the target position in the servo, and resend if not received, at most 4 wheel
        want = {int(i): int(p) & 0xFFFF for i, p in cmd["goals"].items()}
        for attempt in range(4):
            BUS.sync_write(42, 2, [(i, struct.pack("<H", p)) for i, p in want.items()])
            time.sleep(0.02)
            st = BUS.states(list(want))
            want = {i: p for i, p in want.items() if not st.get(i) or (st[i]["goal"] & 0xFFFF) != p}
            if not want:
                break
        if want:
            log(f"Target readback: {len(want)} pellets 4 The post-round goal is still not written in {sorted(want)}", "Movement", "warn")
        return {"type": "goals_verify", "missing": sorted(want), "attempts": attempt + 1}
    elif op == "torque":
        if cmd.get("ids"):
            ids = [int(i) for i in cmd["ids"]]
        else:
            ids = [int(cmd["id"])] if cmd.get("id") is not None else (PRESENT or IDS)
        if int(cmd["on"]):
            on, aligned, bad = torque_on_aligned(ids)
            log(f"Torque on → {on}" + (f"; The target is aligned with the current position before opening: " + " ".join(f"#{i}→{p}" for i, p in aligned.items()) if aligned else "")
                + (f"; Not open " + " ".join(f"#{i}({w})" for i, w in bad.items()) if bad else ""), "Movement", "warn" if bad else "info")
            return {"type": "torque", "on": 1, "ids": on, "aligned": {str(i): p for i, p in aligned.items()},
                    "bad": {str(i): w for i, w in bad.items()}}
        BUS.sync_write(40, 1, [(i, bytes([0])) for i in ids])
        log(f"Torque off → {ids}", "Movement")
    elif op == "scan":
        return {"type": "scan", "present": do_scan(parse_ids(cmd.get("ids") or DEFAULT_IDS))}
    elif op == "scan_all":
        return {"type": "scan", "present": do_scan(list(range(0, 254)))}
    elif op == "dump":
        sid = int(cmd["id"])
        d = BUS.dump(sid)
        r = d["raw"]
        log(f"Export #{sid}: firmware {r[0]}.{r[1]} servo {r[3]}.{r[4]} END={r[2]} Mode={r[33]} Phase={r[18]} "
            f"P/D/I={r[21]}/{r[22]}/{r[23]} Offset={fmt_off(r[31] | r[32] << 8)} Torque={r[40]} Lock={r[55]} Response level={r[8]}", "Register")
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
        log(f"#{sid} Write {addr}‘{name}’{old} → {val}{_ack(err)}, Read back {new}" + ("(Unlocked for writing, relocked)" if unlock else "")
            + ("" if same else "(Reading back is different from writing: read only? Out of range? torque switch write 128 This type of command value cannot be read back.)"),
            "Register", "info" if same else "warn")
    elif op == "reboot":
        sid = int(cmd["id"])
        BUS.write_u8(sid, 40, 0)
        BUS.reboot(sid)
        log(f"#{sid} Restart 0x08(Turn off the torque first, approx. 0.8 s Come back later)", "Register")
    elif op == "calibrate":
        return calibrate_mid_all([int(cmd["id"])], cmd.get("ref") or None)
    elif op == "set_id":
        ok = BUS.set_id(int(cmd["old"]), int(cmd["new"]))
        log(f"Change ID {cmd['old']} → {cmd['new']}: " + ("new ID ping OK" if ok else "new ID ping No way"), "Register", "info" if ok else "error")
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
        log(f"Direction #{sid} → {d:+d}(Saved directions.json)", "Direction")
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
            log(f"ID 200 of {service.protocol} PING There is a response, resume IMU Polling", "IMU")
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
    """Do you need to read the bus for this beat?.--imu-bus Even if the servo is not scanned, please read: There may only be a small board connected to the stand.(ID 200 Not within the scanning range)."""
    return bool(CLIENTS) and (bool(PRESENT) or imu_backend(IMU_SERVICE) == "bus") \
        and not CALIB_LOCK.locked()


async def stream():
    """Press STREAM_HZ Broadcast all servo status and new logs. A collection of unreadable servos 3 Report once every second, the same error 5 Only recorded once per second."""
    sent_n = LOG_N
    miss, miss_t0 = {}, time.monotonic()
    err_last, err_t = "", 0.0
    while True:
        t0 = time.monotonic()
        if stream_should_poll():
            # No bus grabbing during calibration: once sync_read Packet drops can take hundreds of milliseconds,
            # Just stuck in the torque-off window, the joint will hang down.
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
                    log(f"Error refreshing status: {text}", "Bus", "error", exc=True)
                    err_last, err_t = text, t0
        if t0 - miss_t0 >= 3:
            if miss:
                log("3 Unable to read within seconds: " + " ".join(f"#{i}×{n}" for i, n in sorted(miss.items()))
                    + f"(Reads per second {STREAM_HZ} times; cumulative timeout {BUS.stats.get('timeout')}, Check error {BUS.stats.get('bad_checksum')})", "Bus", "warn")
            miss, miss_t0 = {}, t0
        if CLIENTS and LOG_N > sent_n:
            items = [e for e in LOG if e["n"] > sent_n]
            if items:
                sent_n = items[-1]["n"]
                await broadcast(json.dumps({"type": "logs", "items": items}))
        hz = FAKE_STREAM_HZ if is_fake() else STREAM_HZ
        await asyncio.sleep(max(0.0, 1.0 / hz - (time.monotonic() - t0)))


# Command → Log classification; QUIET These are high-frequency instructions such as dragging sliders and streaming, and do not record them one by one.
OP_CAT = {"goal": "Movement", "goals": "Movement", "goals_stream": "Movement", "stream_end": "Movement", "goals_profile": "Movement",
          "release": "Movement", "goals_verify": "Movement", "torque": "Movement", "scan": "Bus", "scan_all": "Bus", "timing": "Bus",
          "dump": "Register", "write_reg": "Register", "reboot": "Register", "set_id": "Register", "calibrate": "Calibration",
          "calib_mid_all": "Calibration", "calib_undo": "Calibration", "calib_plan": "Calibration", "sim_imu": "IMU", "set_dir": "Direction", "save_pose": "Posture", "poses": "Posture",
          "delete_pose": "Posture", "log": "System", "page_log": "Page"}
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
    CLIENTS.add(ws)  # hello Must broadcast in the background first, and the front end receives the function configuration first
    try:
        while True:
            cmd = json.loads(await ws.receive_text())
            op = cmd.get("op")
            if op not in QUIET:
                log(f"Received {json.dumps(cmd, ensure_ascii=False)[:300]}", OP_CAT.get(op, "System"), "debug")
            try:
                reply = await asyncio.to_thread(handle, cmd)
            except Exception as e:
                msg = f"{op} Error: {type(e).__name__}: {e}"
                log(msg, OP_CAT.get(op, "System"), "error", exc=True)
                reply = {"type": "error", "msg": msg}
            if reply:
                await ws.send_text(json.dumps(reply))
            if op in ("sim_imu", "reconnect", "imu_protocol"):
                # Broadcast both success and failure: when failure occurs, the page drop-down box returns to the actual state; other tabs also change accordingly.
                await broadcast(json.dumps(imu_config_frame()))
    except WebSocketDisconnect:
        pass
    finally:
        CLIENTS.discard(ws)


class ImuLogHandler(logging.Handler):
    """J-Link SDK/The bridge also writes existing classification logs and maintains a troubleshooting timeline.."""

    def emit(self, record):
        level = ("error" if record.levelno >= logging.ERROR else
                 "warn" if record.levelno >= logging.WARNING else
                 "info" if record.levelno >= logging.INFO else "debug")
        log(self.format(record), "IMU", level)


def imu_backend(service):
    """Probe backend name for the service(jlink / swd), Just can’t get it None; Only recognize strings to avoid stuffing strange objects into JSON."""
    backend = getattr(service, "backend", None)
    return backend if isinstance(backend, str) else None


def imu_error_frame(message, backend=None):
    return {"type": "imu", "status": "error", "mode": "live", "live": False,
            "connected": False, "quaternion_xyzw": None, "message": message,
            "backend": backend, "timestamp_ms": int(time.time() * 1000)}


async def imu_stream(service, startup_error=None):
    """Independent reading status/Broadcast task: serial port timeout will not slow down IMU, Abnormalities do not affect the servo flow.."""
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
                log(f"Status {frame.get('mode')}/{frame.get('status')}: {frame.get('message', '')}", "IMU", level)
                previous = state
            if CLIENTS:
                await broadcast(json.dumps(frame))
        except Exception as exc:
            message = f"Read IMU Status failed: {type(exc).__name__}: {exc}"
            now = time.monotonic()
            if message != error_last or now - error_time >= 5:
                log(message, "IMU", "error", exc=True)
                error_last, error_time = message, now
            if CLIENTS:
                await broadcast(json.dumps(imu_error_frame(message, imu_backend(service))))
        await asyncio.sleep(0.05)


async def imu_stream_dynamic():
    """Simulation mode: virtual IMU Can be connected at any time on the page / Unplug, push task will follow IMU_SERVICE Change."""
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
    # pyOCD My log is very verbose. I only accept warnings and above, which is the same as the bridge. IMU Timeline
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
                log("Attitude reading started (demo data)" if service.demo else
                    "SWD Attitude reading started(pyOCD)" if imu_backend(service) == "swd" else
                    "Bus IMU Enabled: ID 200 On the same line as the servo sync_read Reading inside (polling only when there is a web page connected to it))"
                    if imu_backend(service) == "bus" else "J-Link Attitude reading started", "IMU")
            except Exception as exc:
                startup_error = f"Start IMU Failed: {type(exc).__name__}: {exc}"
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
                log("Attitude reading stopped, probe connection released", "IMU")
            except Exception as exc:
                log(f"Stop IMU Failed: {type(exc).__name__}: {exc}", "IMU", "error", exc=True)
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
    ap.add_argument("--port", help="Serial port, such as COM5 / /dev/ttyUSB0 / /dev/ttyS2")
    ap.add_argument("--baud", type=int, default=1_000_000)
    ap.add_argument("--ids", default=DEFAULT_IDS, help="To be managed ID, as 20-24,30-34,10-14")
    ap.add_argument("--fake", action="store_true", help="Do not connect the servo, interface demonstration")
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--http-port", type=int, default=8080)
    imu = ap.add_mutually_exclusive_group()
    imu.add_argument("--imu-jlink", type=Path, metavar="CONFIG.json",
                     help="Enable with native configuration file J-Link IMU Reading, the data is still current /ws")
    imu.add_argument("--imu-swd", nargs="?", const="auto", metavar="UID",
                     help="use pyOCD Sutra ST-Link / DAPLink Read IMU(Can be omitted when only one debugger is plugged in UID; J-Link use --imu-jlink)")
    imu.add_argument("--imu-bus", action="store_true",
                     help="Read from servo bus IMU Small board ID 200(Default Feetech protocol; HD-1910 The servo still adopts Feetech protocol)")
    imu.add_argument("--imu-demo", action="store_true", help="Synthesis IMU Data, not connected J-Link")
    ap.add_argument("--imu-bus-protocol", choices=("dxl2", "feetech"), default="feetech",
                    help="IMU bus protocol; default feetech; dxl2 For compatibility with sellers’ DXL2 firmware")
    return ap.parse_args(argv)


def create_imu_service(args):
    # Bridge is not imported when not enabled and is not required J-Link SDK / pyOCD.
    imu_swd = getattr(args, "imu_swd", None)
    imu_bus = getattr(args, "imu_bus", False)
    if not args.imu_jlink and not args.imu_demo and imu_swd is None and not imu_bus:
        return None
    if imu_bus:
        from imu_bus import BusImuService
        # Follow stream() The actual frequency of reading the bus is consistent: simulation 30 Hz, True serial port 50 Hz(Even if the serial port is not provided during startup, it will be counted as simulation.)
        return BusImuService(poll_hz=FAKE_STREAM_HZ if args.fake or not args.port else STREAM_HZ,
                             protocol=getattr(args, "imu_bus_protocol", "feetech"))
    from imu_bridge import BridgeService, DEFAULT_FIRMWARE, validate_probe_settings
    if args.imu_demo:
        return BridgeService(demo=True)
    if imu_swd is not None:
        if not imu_swd.strip():
            raise ValueError("--imu-swd Behind UID cannot be empty; write directly when only one debugger is inserted --imu-swd")
        import importlib.util
        if importlib.util.find_spec("pyocd") is None:
            raise ValueError("--imu-swd Required pyOCD: pip install pyocd")
        if not DEFAULT_FIRMWARE.is_file():
            raise ValueError(f"IMU Firmware file does not exist: {DEFAULT_FIRMWARE}")
        return BridgeService(backend="swd", probe_id=imu_swd.strip())
    path = args.imu_jlink.resolve()
    try:
        config = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        raise ValueError(f"IMU Configuration read failed {path}: {exc}") from exc
    if not isinstance(config, dict):
        raise ValueError("IMU Configuration must be JSON Object")
    unknown = set(config) - {"dll", "probe_serial", "firmware", "hz", "resume"}
    if unknown:
        raise ValueError("Unknown IMU Configuration item: " + ", ".join(sorted(unknown)))
    if not isinstance(config.get("dll"), str) or not config["dll"].strip():
        raise ValueError("IMU Configuration must fill in the local machine JLink_x64.dll path dll")
    serial = config.get("probe_serial")
    if isinstance(serial, bool) or not isinstance(serial, int) or serial <= 0:
        raise ValueError("IMU Configuration must fill in its own positive integer probe_serial, No automatic probe selection")
    resume = config.get("resume", False)
    if not isinstance(resume, bool):
        raise ValueError("IMU Configuration resume Must be true or false")
    hz = config.get("hz", 20)
    if isinstance(hz, bool) or not isinstance(hz, (int, float)) or not math.isfinite(hz) or not 1 <= hz <= 20:
        raise ValueError("IMU Configuration hz Must be 1 Arrive 20 Finite value between")

    def config_path(value):
        if not isinstance(value, str) or not value.strip():
            raise ValueError("IMU File path must be a non-empty string")
        candidate = Path(value).expanduser()
        return (candidate if candidate.is_absolute() else path.parent / candidate).resolve()

    dll = config_path(config["dll"])
    dll, serial = validate_probe_settings(dll, serial)
    firmware = config_path(config["firmware"]) if "firmware" in config else DEFAULT_FIRMWARE
    if not firmware.is_file():
        raise ValueError(f"IMU Firmware file does not exist: {firmware}")
    return BridgeService(dll_path=dll, serial=serial, firmware=firmware, hz=float(hz), resume=resume)


def main(argv=None):
    global BUS, IDS, PRESENT, BAUD, IMU_SERVICE
    a = parse_args(argv)
    try:
        IMU_SERVICE = create_imu_service(a)
    except (ValueError, RuntimeError, OSError) as exc:
        raise SystemExit(f"IMU Configuration error: {exc}") from exc
    IDS = parse_ids(a.ids)
    BAUD = a.baud
    log(f"Steering gear debugging bench v{VERSION} Start, log written in {log_path()}", "System")
    if a.fake or not a.port:
        fallback_fake("Not given --port(or used --fake)" if not a.port else "--fake")
    elif not open_bus(a.port, a.baud)["ok"]:
        # The serial port cannot be opened(USB If it is not inserted, the slogan has changed, or it is occupied by another program, the page must also be opened.,
        # After plugging it in, just select the serial port in the top bar of the page and click ”Connect”. There is no need to restart the service.
        fallback_fake(f"Serial port {a.port} Can’t open")
    print(f"Steering gear debugging bench v{VERSION} · Browser open http://127.0.0.1:{a.http_port}  (This machine is for LAN IP)", flush=True)
    uvicorn.run(app, host=a.host, port=a.http_port, log_level="warning")


if __name__ == "__main__":
    main()
