# -*- coding: utf-8 -*-
"""Protocol-level HD-1910 simulator: acts as a serial port, parses Feetech packets, and replies from a register table.

Unlike FakeBus in server.py (which mocks the high-level bus API and bypasses feetech.py),
SimSerial lets a real FeetechBus exchange wire bytes against it, modeling framing, checksums,
sync read/write, EEPROM lock, torque enable, and center-calibration preconditions accurately.

  bus = feetech.FeetechBus(None, ser=SimSerial([20, 21, ...]))

Modeled hardware behaviors:
- Writing 128 to torque enable (reg 40): HD-1910 (fw 3.46) replies "OK" as a no-op (verified across 4 rounds
  on 2026-09-20 even when unlocked with torque off; protocol manual also notes HLS >=3.43 omits it).
  When accept_128=True, follows STS behavior: calibrates only when lock == 0 and torque == 0.
- 0x0B CALIBRATE: remaps current position reading to parameter value (default 2048). support_0b=False simulates ignoring 0x0B.
- Offset register 31: offset_adds selects pos = phys + off vs phys - off (both supported since manual is ambiguous).
- Gravity droop: when torque turns off, mounted joints droop under gravity (measured ~0.62 steps/ms on neck).
  Setting droop lets tests catch bugs like "waiting too long with torque off and calibrating the drooped position as zero".
- Bus latency: each real round-trip takes ~1-2 ms. latency_ms advances a virtual clock for deterministic droop tests;
  wall-clock time.sleep is also folded into the clock.
- Register table ends at 86; over-reading returns only the remaining bytes (verified on hardware: reading 10 from 80 returns 7).
- Position, speed, current, and offset reg 31 use BIT15 as sign bit (hardware readback seen: 34279 = -1511).
- REBOOT (0x08) sends no reply.
"""
import struct
import time

import feetech

TABLE_END = 87


def enc15(v):
    return (0x8000 | (-v & 0x7FFF)) if v < 0 else (v & 0x7FFF)


class SimServo:
    def __init__(self, sid, phys=2048):
        self.r = bytearray(TABLE_END)
        r = self.r
        r[0], r[1], r[2], r[3], r[4] = 3, 46, 0, 3, 10      # Firmware 3.46, END=0 little-endian
        r[5], r[6], r[8] = sid, 0, 1                        # ID, baud 1M, status return level 1
        struct.pack_into("<HH", r, 9, 0, 4095)
        r[13], r[15] = 70, 40
        struct.pack_into("<H", r, 16, 1000)
        r[18], r[21], r[22], r[33] = 52, 32, 32, 4          # Phase 52, P/D 32, mode 4
        struct.pack_into("<H", r, 48, 1000)
        r[55] = 1                                           # Factory locked
        r[62], r[63] = 74, 30
        self.phys = phys          # Raw encoder position (before offset)
        self.off = 0              # Offset: reported pos = phys + off
        self.goal = None
        self.calibrations = 0     # Count of actual calibrations performed (for test assertions)
        self.muted = set()        # Addresses that drop replies to simulate mid-op disconnect
        self.accept_128 = False   # HD-1910 ignores 128
        self.support_0b = True
        self.ignore_offset_writes = False   # Simulate servo ignoring reg 31 writes as well
        self.offset_adds = True   # pos = phys + off; False = phys - off (test both interpretations)
        self.droop = 0.0          # Steps/ms droop when torque is off (measured 0.62 on neck)
        self._t = 0.0             # Last tick virtual bus clock (ms)
        self.mute_after_calib = set()   # Addresses added to muted immediately after calibration

    @property
    def id(self):
        return self.r[5]

    def pos(self):
        return self.phys + (self.off if self.offset_adds else -self.off)

    def tick(self, clock_ms=0.0):
        """Move directly to goal when torque is on (no dynamics); droop by droop rate when torque is off.

        clock_ms is the virtual bus clock advanced by SimSerial per packet latency and real sleep.
        """
        dt_ms, self._t = clock_ms - self._t, clock_ms
        if self.r[40] == 1 and self.goal is not None:
            self.phys = self.goal - (self.off if self.offset_adds else -self.off)
        elif self.droop:
            self.phys -= self.droop * dt_ms
        p = round(self.pos())
        struct.pack_into("<H", self.r, 56, enc15(p))
        struct.pack_into("<H", self.r, 67, enc15(self.goal if self.goal is not None else p))
        struct.pack_into("<H", self.r, 31, enc15(self.off))

    def write(self, addr, data):
        for k, b in enumerate(data):
            a = addr + k
            if a >= TABLE_END:
                break
            if a == 40 and b == 128:
                if self.accept_128 and self.r[40] == 0 and self.r[55] == 0:
                    self.recalibrate(2048)
                continue                                     # Reply OK as a no-op
            self.r[a] = b
        # Commit multi-byte registers
        if addr <= 42 < addr + len(data):
            self.goal = feetech.sign15(struct.unpack_from("<H", self.r, 42)[0])
        if addr <= 31 < addr + len(data) and not self.ignore_offset_writes:
            self.off = feetech.sign15(struct.unpack_from("<H", self.r, 31)[0])
        if addr <= 40 < addr + len(data) and self.r[40] == 1 and self.goal is None:
            self.goal = self.pos()

    def recalibrate(self, value):
        # phys can be fractional due to droop; servo registers store integers only
        self.off = round((value - self.phys) if self.offset_adds else (self.phys - value))
        self.calibrations += 1
        self.muted |= self.mute_after_calib

    def read(self, addr, n, clock_ms=0.0):
        self.tick(clock_ms)
        return bytes(self.r[addr:min(addr + n, TABLE_END)])


class SimSerial:
    """Fake serial port: write() parses Feetech commands and queues status packets for read()."""

    def __init__(self, ids, phys=None):
        self.timeout = 0.02
        self.servos = {i: SimServo(i, (phys or {}).get(i, 2048)) for i in ids}
        self.rx = bytearray()
        self.latency_ms = 0.0     # Round-trip latency in ms; real URT-2 is ~1-2 ms
        self.clock = 0.0          # Virtual bus clock (ms): +latency per packet plus real wall sleep
        self._wall = time.monotonic()

    # ---- Serial interface ----
    def reset_input_buffer(self):
        self.rx.clear()

    def read(self, n=1):
        out = bytes(self.rx[:n])
        del self.rx[:n]
        return out

    def close(self):
        pass

    def write(self, data):
        data = bytes(data)
        while len(data) >= 6:
            if data[0] != 0xFF or data[1] != 0xFF:
                data = data[1:]
                continue
            sid, length = data[2], data[3]
            pkt = data[:4 + length]
            data = data[4 + length:]
            instr, params = pkt[4], pkt[5:-1]
            if ((~sum(pkt[2:-1])) & 0xFF) != pkt[-1]:
                continue                                         # Bad checksum: real servo ignores packet
            self._handle(sid, instr, params)
        return len(data)

    # ---- Servo dispatch ----
    def _by_id(self, sid):
        for s in self.servos.values():
            if s.id == sid:
                return s
        return None

    def _advance(self):
        """Advance virtual clock by per-packet latency plus real elapsed sleep time."""
        now = time.monotonic()
        self.clock += self.latency_ms + (now - self._wall) * 1000
        self._wall = now
        return self.clock

    def _reply(self, s, params=b""):
        s.tick(self.clock)
        err = s.r[65]
        length = len(params) + 2
        body = bytes([s.id, length, err]) + bytes(params)
        self.rx += bytes([0xFF, 0xFF]) + body + bytes([(~sum(body)) & 0xFF])

    def _handle(self, sid, instr, p):
        self._advance()
        if instr == feetech.SYNC_WRITE:
            addr, ln = p[0], p[1]
            rest = p[2:]
            for k in range(0, len(rest), ln + 1):
                s = self._by_id(rest[k])
                if s:
                    s.write(addr, rest[k + 1:k + 1 + ln])
            return
        if instr == feetech.SYNC_READ:
            addr, ln = p[0], p[1]
            for i in p[2:]:
                s = self._by_id(i)
                # alive() is used by fake IMU board to simulate boot delay and total disconnect
                if s and addr not in getattr(s, "muted", ()) and getattr(s, "alive", lambda _: True)(self.clock):
                    self._reply(s, s.read(addr, ln, self.clock))
            return
        s = self._by_id(sid)
        if s is None:
            return
        if instr == feetech.PING:
            if sid == feetech.BROADCAST or not getattr(s, "alive", lambda _: True)(self.clock):
                return                                       # Manual: never broadcast PING on multi-servo bus
            self._reply(s)
        elif instr == feetech.READ:
            if p[0] in s.muted or not getattr(s, "alive", lambda _: True)(self.clock):
                return
            self._reply(s, s.read(p[0], p[1], self.clock))
        elif instr == feetech.WRITE:
            s.write(p[0], p[1:])
            self._reply(s)                                       # Uses new ID after ID change
        elif instr == feetech.CALIBRATE:
            if s.support_0b:
                s.recalibrate(2048 if len(p) < 2 else feetech.sign15(p[0] | p[1] << 8))
            self._reply(s)
        elif instr == feetech.REBOOT:
            s.r[40] = 0                                          # No reply; reboots with torque disabled
