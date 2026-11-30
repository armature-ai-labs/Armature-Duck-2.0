# -*- coding: utf-8 -*-
"""Feetech STS/SMS Minimal implementation of the bus: packet format, read and write, synchronous read and write, restart.

Control docs/feetech-reference/SCS-communication-protocol-v1.0-2026-06-09.md and magnetic-encoder-STS-register-manual-v1.1-2026-08-27.md Written,
Not dependent on Feetech SDK.Byte order according to the magnetic encoding series: little endian.
"""
import struct
import threading
import time

import serial

PING, READ, WRITE, REG_WRITE, ACTION = 0x01, 0x02, 0x03, 0x04, 0x05
RECOVERY, REBOOT, BACKUP, RESET_TURNS, CALIBRATE = 0x06, 0x08, 0x09, 0x0A, 0x0B
SYNC_READ, SYNC_WRITE = 0x82, 0x83
INSTR_NAMES = {0x01: "PING", 0x02: "READ", 0x03: "WRITE", 0x04: "REG_WRITE", 0x05: "ACTION",
               0x06: "Parameter recovery", 0x08: "REBOOT", 0x09: "Parameter backup", 0x0A: "Clear laps", 0x0B: "Position calibration",
               0x82: "SYNC_READ", 0x83: "SYNC_WRITE"}
BROADCAST = 0xFE

# Memory table: address -> (name, number of bytes, District).For register export.
REGISTERS = {
    0: ("Firmware major version", 1, "Read-only"), 1: ("Firmware minor version", 1, "Read-only"), 2: ("END Endianness(0=little endian)", 1, "Read-only"),
    3: ("Servo main version", 1, "Read-only"), 4: ("Servo minor version", 1, "Read-only"),
    5: ("ID", 1, "EEPROM"), 6: ("Baud rate(0=1M)", 1, "EEPROM"), 7: ("Reserved address(STS No response delay register)", 1, "EEPROM"),
    8: ("Answer status level", 1, "EEPROM"), 9: ("Minimum angle limit", 2, "EEPROM"), 11: ("Maximum angle limit", 2, "EEPROM"),
    13: ("Maximum temperature limit", 1, "EEPROM"), 14: ("Maximum input voltage", 1, "EEPROM"), 15: ("Minimum input voltage", 1, "EEPROM"),
    16: ("Maximum torque", 2, "EEPROM"), 18: ("Phase", 1, "EEPROM"), 19: ("Uninstall conditions", 1, "EEPROM"),
    20: ("LED Alarm condition", 1, "EEPROM"), 21: ("Position loop P", 1, "EEPROM"), 22: ("Position loop D", 1, "EEPROM"),
    23: ("Position loop I", 1, "EEPROM"), 24: ("Minimum starting torque", 1, "EEPROM"), 25: ("Points limit value", 1, "EEPROM"),
    26: ("Forward insensitive area", 1, "EEPROM"), 27: ("Negative insensitive area", 1, "EEPROM"), 28: ("Protection current", 2, "EEPROM"),
    30: ("Angular resolution", 1, "EEPROM"), 31: ("Position offset", 2, "EEPROM"), 33: ("Operation mode", 1, "EEPROM"),
    34: ("Maintain torque", 1, "EEPROM"), 35: ("Protection time", 1, "EEPROM"), 36: ("Overload torque", 1, "EEPROM"),
    37: ("Speed Loop P", 1, "EEPROM"), 38: ("Overcurrent protection time", 1, "EEPROM"), 39: ("Speed Loop I", 1, "EEPROM"),
    40: ("Torque switch", 1, "SRAM"), 41: ("Acceleration", 1, "SRAM"), 42: ("target position", 2, "SRAM"),
    44: ("PWM Open loop speed", 2, "SRAM"), 46: ("Running speed", 2, "SRAM"), 48: ("Torque limit", 2, "SRAM"),
    55: ("Lock symbol", 1, "SRAM"),
    56: ("Current location", 2, "Feedback"), 58: ("Current speed", 2, "Feedback"), 60: ("Current load", 2, "Feedback"),
    62: ("Current voltage(0.1V)", 1, "Feedback"), 63: ("Current temperature(°C)", 1, "Feedback"), 64: ("Asynchronous write flag", 1, "Feedback"),
    65: ("Servo status bit", 1, "Feedback"), 66: ("Moving logo", 1, "Feedback"), 67: ("target position(Read back)", 2, "Feedback"),
    69: ("Current current(6.5mA)", 2, "Feedback"),
    80: ("Movement speed threshold", 1, "Factory"), 81: ("DTs(ms)", 1, "Factory"), 82: ("Speed unit coefficient", 1, "Factory"),
    83: ("Minimum speed limit", 1, "Factory"), 84: ("Maximum speed limit", 1, "Factory"), 85: ("Acceleration limit", 1, "Factory"),
    86: ("Acceleration multiple", 1, "Factory"),
}
STATUS_BITS = {0: "Voltage", 1: "Magnetic encoding", 2: "Temperature", 3: "Current", 5: "Load"}
DUMP_END = max(REGISTERS) + 1   # 87: Last address of register table 86


def sign15(v):
    """BIT15 It’s in the direction 16 Bit quantity (position, speed, current)."""
    return -(v & 0x7FFF) if v & 0x8000 else v


def sign10(v):
    """BIT10 It is the direction bit (load)."""
    return -(v & 0x3FF) if v & 0x400 else v


class BusError(Exception):
    pass


class BusTimeout(BusError):
    """No response or incomplete response. response level 0 There is no packet return when writing instructions. The caller decides whether it is an error.."""


def hexs(b):
    return " ".join(f"{x:02x}" for x in b)


class FeetechBus:
    def __init__(self, port, baud=1_000_000, timeout=0.02, ser=None):
        # ser For simulator use(sim_bus.SimSerial), Real machine uses serial port
        self.ser = ser if ser is not None else serial.Serial(port, baud, timeout=timeout, write_timeout=0.1)
        # Serial port mutex lock. Don’t bark self.lock: Will cover the lower part lock(sid)‘Add EEPROM Lock method(2026-09-20 Real machine stepped on)
        self._io = threading.Lock()
        # Original sending and receiving record: set one trace(Text) Start recording when there is a callback. Operations not supported by Feetech will still be returned"Succeeded",
        # Only by looking at the hexadecimal system can you tell the difference between ”really doing it” and ”pretending to do it”’.10 Hz The status polling is not recorded, otherwise the log will be all about it.
        self.trace = None
        self.trace_skip = {SYNC_READ, SYNC_WRITE}
        self._last = (None, None)
        self.stats = {"tx": 0, "rx_ok": 0, "timeout": 0, "bad_checksum": 0, "bad_id": 0}

    def close(self):
        self.ser.close()

    # ---- bag ----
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
                note = f"  Address{params[0]}" + (f"‘{reg[0]}’" if reg else "") + (
                    f" Write {list(params[1:])}" if instr == WRITE else f" Read {params[1]} Byte")
            self.trace(f"→ #{sid} {INSTR_NAMES.get(instr, hex(instr))} {hexs(pkt)}{note}")

    def _read_status(self, expect_id=None):
        """Read a response frame and return (id, error, params)."""
        # Find FF FF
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
            raise BusTimeout(f"{who} No answer({self.ser.timeout * 3 * 1000:.0f} ms No frame header received)")
        rest = self.ser.read(2)
        if len(rest) < 2:
            self.stats["timeout"] += 1
            raise BusTimeout(f"{who} The response is broken. ID/length (received ff ff {hexs(rest)})")
        sid, length = rest[0], rest[1]
        body = self.ser.read(length)
        if len(body) < length:
            self.stats["timeout"] += 1
            raise BusTimeout(f"{who} Incomplete response: length {length} Only received {len(body)}(ff ff {hexs(rest + body)})")
        err, params, chk = body[0], body[1:-1], body[-1]
        if ((~(sid + length + err + sum(params))) & 0xFF) != chk:
            self.stats["bad_checksum"] += 1
            raise BusError(f"{who} Incorrect checksum(ff ff {hexs(rest + body)})")
        if expect_id is not None and sid != expect_id:
            self.stats["bad_id"] += 1
            raise BusError(f"Wait id {expect_id} The response comes from id {sid}(ff ff {hexs(rest + body)})")
        self.stats["rx_ok"] += 1
        if self.trace and self._last[1] not in self.trace_skip:
            frame_hex = hexs(b'\xff\xff' + rest + body)
            data_suffix = f"  Data {list(params)}" if params else ""
            self.trace(f"← #{sid} Status 0x{err:02X} {frame_hex}" + data_suffix)
        return sid, err, bytes(params)

    # ---- Command ----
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
                raise BusError(f"id {sid} Read address {addr} Starting {n} Bytes, only returned {len(params)} Byte")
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
                # Response level 0 When writing instructions without returning the packet, it is not an error; the caller gets None Judge for yourself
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
        """id_values: [(id, bytes), ...], each bytes Length = length."""
        params = bytes([addr, length])
        for sid, data in id_values:
            assert len(data) == length
            params += bytes([sid]) + bytes(data)
        with self._io:
            self._send(BROADCAST, SYNC_WRITE, params)

    def sync_read(self, ids, addr, n):
        """Back {id: (err, params) or None}; Press in answer ID Archive, missing packets will not cause subsequent packets to be lost.."""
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
        """0x08, No response, approx. 800 ms Come back later."""
        with self._io:
            self._send(sid, REBOOT)

    def calibrate_to(self, sid, value=None):
        """0x0B Position calibration: Change the reading of the servo ”current position” to value(If you don’t give it, you will be in the middle. 2048), The offset servo is calculated and stored by itself..
        Protocol Manual 4.9: STS ≥3.10, HLS ≥3.43 Support with parameters.HD-1910(firmware 3.46)Does not recognize torque switch writing 128, This is the only way to go.
        Return the status byte in the response; return if no response None."""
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

    # ---- Combination actions ----
    def state(self, sid):
        """56..70: Position Speed Load Voltage Temperature Asynchronous writing Status Move Target Current = 15 Byte."""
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
            "status_text": "".join(n for b, n in STATUS_BITS.items() if p[9] >> b & 1) or "",
        }

    def states(self, ids):
        """once sync_read Take it all, failed ID The value is None."""
        raw = self.sync_read(ids, 56, 15)
        return {sid: (self._decode_state(*v) if v else None) for sid, v in raw.items()}

    def dump(self, sid):
        """0–86 Read all, press REGISTERS Decoding."""
        raw = b""
        for start in range(0, DUMP_END, 10):          # HD-1910 The table has arrived 86 So far, the read servo only returns the remaining bytes.
            n = min(10, DUMP_END - start)
            for attempt in range(4):
                try:
                    raw += self.read(sid, start, n)[1]
                    break
                except BusError as e:
                    if attempt == 3:
                        raise BusError(f"Export to address {start}: {e}")
                    time.sleep(0.01)
        rows = []
        for addr in sorted(REGISTERS):
            name, size, area = REGISTERS[addr]
            v = raw[addr] if size == 1 else struct.unpack_from("<H", raw, addr)[0]
            rows.append({"addr": addr, "name": name, "area": area, "size": size, "value": v})
        return {"rows": rows, "raw": list(raw)}

    def set_id(self, old, new):
        self.unlock(old)
        # Change ID The response to this packet may use new ID Return, it may be old ID Reply, wait for it; the receiving buffer will be cleared before sending the next packet.
        self.write(old, 5, [new & 0xFF], wait=False)
        time.sleep(0.02)
        self.lock(new)
        return self.ping(new) is not None
