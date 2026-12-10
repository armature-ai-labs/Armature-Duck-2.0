# -*- coding: utf-8 -*-
"""Minimal Feetech STS/SMS bus client: packet framing, read/write, sync read/write, reboot.

Written against the SCS communication protocol v1.0 (2026-06-09) and magnetic-encoder
STS memory table manual v1.1 (2026-08-27) without depending on the Feetech SDK.
Byte order follows the magnetic-encoder series: little-endian.
"""
import struct
import threading
import time

import serial

PING, READ, WRITE, REG_WRITE, ACTION = 0x01, 0x02, 0x03, 0x04, 0x05
RECOVERY, REBOOT, BACKUP, RESET_TURNS, CALIBRATE = 0x06, 0x08, 0x09, 0x0A, 0x0B
SYNC_READ, SYNC_WRITE = 0x82, 0x83
INSTR_NAMES = {0x01: "PING", 0x02: "READ", 0x03: "WRITE", 0x04: "REG_WRITE", 0x05: "ACTION",
               0x06: "RECOVERY", 0x08: "REBOOT", 0x09: "BACKUP", 0x0A: "RESET_TURNS", 0x0B: "CALIBRATE",
               0x82: "SYNC_READ", 0x83: "SYNC_WRITE"}
BROADCAST = 0xFE

# Memory table: addr -> (name, byte_size, area). Used for register dumps.
REGISTERS = {
    0: ("Firmware Major", 1, "RO"), 1: ("Firmware Minor", 1, "RO"), 2: ("END Byte Order (0=LE)", 1, "RO"),
    3: ("Servo Major", 1, "RO"), 4: ("Servo Minor", 1, "RO"),
    5: ("ID", 1, "EEPROM"), 6: ("Baud Rate (0=1M)", 1, "EEPROM"), 7: ("Reserved (STS has no return delay reg)", 1, "EEPROM"),
    8: ("Status Return Level", 1, "EEPROM"), 9: ("Min Angle Limit", 2, "EEPROM"), 11: ("Max Angle Limit", 2, "EEPROM"),
    13: ("Max Temp Limit", 1, "EEPROM"), 14: ("Max Input Voltage", 1, "EEPROM"), 15: ("Min Input Voltage", 1, "EEPROM"),
    16: ("Max Torque", 2, "EEPROM"), 18: ("Phase", 1, "EEPROM"), 19: ("Unloading Condition", 1, "EEPROM"),
    20: ("LED Alarm Condition", 1, "EEPROM"), 21: ("Position P", 1, "EEPROM"), 22: ("Position D", 1, "EEPROM"),
    23: ("Position I", 1, "EEPROM"), 24: ("Min Startup Torque", 1, "EEPROM"), 25: ("Integral Limit", 1, "EEPROM"),
    26: ("CW Dead Band", 1, "EEPROM"), 27: ("CCW Dead Band", 1, "EEPROM"), 28: ("Protection Current", 2, "EEPROM"),
    30: ("Angle Resolution", 1, "EEPROM"), 31: ("Position Offset", 2, "EEPROM"), 33: ("Operating Mode", 1, "EEPROM"),
    34: ("Holding Torque", 1, "EEPROM"), 35: ("Protection Time", 1, "EEPROM"), 36: ("Overload Torque", 1, "EEPROM"),
    37: ("Speed P", 1, "EEPROM"), 38: ("Overcurrent Prot Time", 1, "EEPROM"), 39: ("Speed I", 1, "EEPROM"),
    40: ("Torque Enable", 1, "SRAM"), 41: ("Acceleration", 1, "SRAM"), 42: ("Goal Position", 2, "SRAM"),
    44: ("PWM Open-Loop Speed", 2, "SRAM"), 46: ("Running Speed", 2, "SRAM"), 48: ("Torque Limit", 2, "SRAM"),
    55: ("Lock Flag", 1, "SRAM"),
    56: ("Present Position", 2, "Feedback"), 58: ("Present Speed", 2, "Feedback"), 60: ("Present Load", 2, "Feedback"),
    62: ("Present Voltage (0.1V)", 1, "Feedback"), 63: ("Present Temp (C)", 1, "Feedback"), 64: ("Async Write Flag", 1, "Feedback"),
    65: ("Servo Status", 1, "Feedback"), 66: ("Moving Flag", 1, "Feedback"), 67: ("Goal Position (Readback)", 2, "Feedback"),
    69: ("Present Current (6.5mA)", 2, "Feedback"),
    80: ("Moving Speed Threshold", 1, "Factory"), 81: ("DTs (ms)", 1, "Factory"), 82: ("Speed Unit Factor", 1, "Factory"),
    83: ("Min Speed Limit", 1, "Factory"), 84: ("Max Speed Limit", 1, "Factory"), 85: ("Accel Limit", 1, "Factory"),
    86: ("Accel Multiplier", 1, "Factory"),
}
STATUS_BITS = {0: "Voltage", 1: "Encoder", 2: "Temp", 3: "Current", 5: "Load"}
DUMP_END = max(REGISTERS) + 1   # 87: register table ends at addr 86


def sign15(v):
    """16-bit sign-magnitude value where BIT15 is the sign bit (position, speed, current)."""
    return -(v & 0x7FFF) if v & 0x8000 else v


def sign10(v):
    """11-bit sign-magnitude value where BIT10 is the sign bit (load)."""
    return -(v & 0x3FF) if v & 0x400 else v


class BusError(Exception):
    pass


class BusTimeout(BusError):
    """No reply or incomplete reply. At status level 0 writes never reply; caller decides if that is an error."""


def hexs(b):
    return " ".join(f"{x:02x}" for x in b)


class FeetechBus:
    def __init__(self, port, baud=1_000_000, timeout=0.02, ser=None):
        # ser is injected by the simulator (sim_bus.SimSerial); hardware uses serial.Serial
        self.ser = ser if ser is not None else serial.Serial(port, baud, timeout=timeout, write_timeout=0.1)
        # Serial mutex. Do NOT name this self.lock: it would shadow the lock(sid) EEPROM-lock method (2026-09-20 hardware bug)
        self._io = threading.Lock()
        # Raw wire trace: set a trace(text) callback to log frames. Unsupported Feetech ops still return "OK",
        # so raw hex is the only way to distinguish real execution from silent no-ops. Skip 10-50 Hz polling to avoid spam.
        self.trace = None
        self.trace_skip = {SYNC_READ, SYNC_WRITE}
        self._last = (None, None)
        self.stats = {"tx": 0, "rx_ok": 0, "timeout": 0, "bad_checksum": 0, "bad_id": 0}

    def close(self):
        self.ser.close()

    # ---- Packets ----
    @staticmethod
    def _packet(sid, instr, params=b""):
        length = len(params) + 2
        chk = (~(sid + length + instr + sum(params))) & 0xFF
        return bytes([0xFF, 0xFF, sid, length, instr]) + bytes(params) + bytes([chk])

    def _send(self, sid, instr, params=b""):
        self.ser.reset_input_buffer()
        pkt = self._packet(sid, instr, params)
        self.ser.write(pkt)
        self.stats["tx"] += 1
        self._last = (sid, instr)
        if self.trace and instr not in self.trace_skip:
            note = ""
            if instr in (READ, WRITE) and params:
                reg = REGISTERS.get(params[0])
                note = f"  addr {params[0]}" + (f" [{reg[0]}]" if reg else "") + (
                    f" write {list(params[1:])}" if instr == WRITE else f" read {params[1]} B")
            self.trace(f"-> #{sid} {INSTR_NAMES.get(instr, hex(instr))} {hexs(pkt)}{note}")

    def _read_status(self, expect_id=None):
        """Read one status packet, returning (id, error, params)."""
        # Scan for FF FF header
        hdr = b""
        deadline = time.monotonic() + self.ser.timeout * 3
        while time.monotonic() < deadline:
            b = self.ser.read(1)
            if not b:
                break
            hdr = (hdr + b)[-2:]
            if hdr == b"\xff\xff":
                break
        who = f"id {expect_id}" if expect_id is not None else "servo"
        if hdr != b"\xff\xff":
            self.stats["timeout"] += 1
            raise BusTimeout(f"{who} no reply (no frame header within {self.ser.timeout * 3 * 1000:.0f} ms)")
        rest = self.ser.read(2)
        if len(rest) < 2:
            self.stats["timeout"] += 1
            raise BusTimeout(f"{who} truncated at ID/length (got ff ff {hexs(rest)})")
        sid, length = rest[0], rest[1]
        body = self.ser.read(length)
        if len(body) < length:
            self.stats["timeout"] += 1
            raise BusTimeout(f"{who} incomplete reply: expected {length} got {len(body)} (ff ff {hexs(rest + body)})")
        err, params, chk = body[0], body[1:-1], body[-1]
        if ((~(sid + length + err + sum(params))) & 0xFF) != chk:
            self.stats["bad_checksum"] += 1
            raise BusError(f"{who} bad checksum (ff ff {hexs(rest + body)})")
        if expect_id is not None and sid != expect_id:
            self.stats["bad_id"] += 1
            raise BusError(f"expected reply from id {expect_id}, got id {sid} (ff ff {hexs(rest + body)})")
        self.stats["rx_ok"] += 1
        if self.trace and self._last[1] not in self.trace_skip:
            frame_hex = hexs(b'\xff\xff' + rest + body)
            data_suffix = f"  data {list(params)}" if params else ""
            self.trace(f"<- #{sid} status=0x{err:02X} {frame_hex}" + data_suffix)
        return sid, err, bytes(params)

    # ---- Commands ----
    def ping(self, sid):
        with self._io:
            self._send(sid, PING)
            try:
                _, err, _ = self._read_status(sid)
                return err
            except BusError:
                return None

    def read(self, sid, addr, n):
        with self._io:
            self._send(sid, READ, bytes([addr, n]))
            _, err, params = self._read_status(sid)
            if len(params) != n:
                raise BusError(f"id {sid} read {n} B from addr {addr}, got {len(params)} B")
            return err, params

    def write(self, sid, addr, data, wait=True):
        with self._io:
            self._send(sid, WRITE, bytes([addr]) + bytes(data))
            if not wait or sid == BROADCAST:
                return None
            try:
                _, err, _ = self._read_status(sid)
                return err
            except BusTimeout:
                # Status level 0 writes do not reply; caller handles None
                return None

    def write_u8(self, sid, addr, v):
        return self.write(sid, addr, [v & 0xFF])

    def write_u16(self, sid, addr, v):
        return self.write(sid, addr, struct.pack("<H", v & 0xFFFF))

    def read_u8(self, sid, addr):
        return self.read(sid, addr, 1)[1][0]

    def read_u16(self, sid, addr):
        return struct.unpack("<H", self.read(sid, addr, 2)[1])[0]

    def sync_write(self, addr, length, id_values):
        """id_values: [(id, bytes), ...], each bytes has len == length."""
        params = bytes([addr, length])
        for sid, data in id_values:
            assert len(data) == length
            params += bytes([sid]) + bytes(data)
        with self._io:
            self._send(BROADCAST, SYNC_WRITE, params)

    def sync_read(self, ids, addr, n):
        """Return {id: (err, params) or None}; keyed by packet ID so a missing packet never drops later ones."""
        out = dict.fromkeys(ids)
        with self._io:
            self._send(BROADCAST, SYNC_READ, bytes([addr, n]) + bytes(ids))
            for _ in ids:
                try:
                    sid, err, params = self._read_status()
                except BusTimeout:
                    break
                except BusError:
                    continue
                if sid not in out:
                    self.stats["bad_id"] += 1
                elif len(params) == n and out[sid] is None:
                    out[sid] = (err, params)
        return out

    def reboot(self, sid):
        """0x08, no reply; returns after ~800 ms."""
        with self._io:
            self._send(sid, REBOOT)

    def calibrate_to(self, sid, value=None):
        """0x0B position calibrate: remap current physical position to value (default 2048); servo computes/stores offset.
        Protocol manual 4.9: supported on STS >=3.10, HLS >=3.43. HD-1910 (fw 3.46) ignores torque=128 and needs 0x0B.
        Returns status byte from reply, or None on timeout."""
        params = b"" if value is None else struct.pack("<H", value & 0xFFFF)
        with self._io:
            self._send(sid, CALIBRATE, params)
            try:
                return self._read_status(sid)[1]
            except BusTimeout:
                return None

    def unlock(self, sid):
        return self.write_u8(sid, 55, 0)

    def lock(self, sid):
        return self.write_u8(sid, 55, 1)

    # ---- Compound operations ----
    def state(self, sid):
        """56..70: pos, speed, load, volt, temp, async, status, moving, goal, current = 15 bytes."""
        err, p = self.read(sid, 56, 15)
        return self._decode_state(err, p)

    @staticmethod
    def _decode_state(err, p):
        pos, spd, load = struct.unpack_from("<HHH", p, 0)
        goal, cur = struct.unpack_from("<HH", p, 11)
        return {
            "err": err, "pos": sign15(pos), "speed": sign15(spd), "load": sign10(load),
            "volt": p[6] / 10.0, "temp": p[7], "status": p[9], "moving": p[10],
            "goal": sign15(goal), "current_ma": sign15(cur) * 6.5,
            "status_text": ",".join(n for b, n in STATUS_BITS.items() if p[9] >> b & 1) or "",
        }

    def states(self, ids):
        """Fetch all states in one sync_read; missing IDs map to None."""
        raw = self.sync_read(ids, 56, 15)
        return {sid: (self._decode_state(*v) if v else None) for sid, v in raw.items()}

    def dump(self, sid):
        """Read full register range 0-86 and decode via REGISTERS."""
        raw = b""
        for start in range(0, DUMP_END, 10):          # HD-1910 table ends at 86; over-reading returns only remaining bytes
            n = min(10, DUMP_END - start)
            for attempt in range(4):
                try:
                    raw += self.read(sid, start, n)[1]
                    break
                except BusError as e:
                    if attempt == 3:
                        raise BusError(f"dump failed at addr {start}: {e}")
                    time.sleep(0.01)
        rows = []
        for addr in sorted(REGISTERS):
            name, size, area = REGISTERS[addr]
            v = raw[addr] if size == 1 else struct.unpack_from("<H", raw, addr)[0]
            rows.append({"addr": addr, "name": name, "area": area, "size": size, "value": v})
        return {"rows": rows, "raw": list(raw)}

    def set_id(self, old, new):
        self.unlock(old)
        # Reply to ID change may use old or new ID; do not wait, next packet flushes RX buffer
        self.write(old, 5, [new & 0xFF], wait=False)
        time.sleep(0.02)
        self.lock(new)
        return self.ping(new) is not None
