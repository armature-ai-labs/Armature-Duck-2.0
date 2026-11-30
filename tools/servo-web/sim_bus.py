# -*- coding: utf-8 -*-
"""Protocol level HD-1910 Simulator: Pretend to be a serial port, receive special command packets, and respond to response packets according to the register table..

Follow server.py Inside FakeBus different: FakeBus The high-level interface is simulated and cannot be measured. feetech.py;
This makes it real FeetechBus To send and receive bytes to it, the prerequisites for packet format, checksum, synchronous reading and writing, lock, torque, and neutral calibration are all based on the real machine..

  bus = feetech.FeetechBus(None, ser=SimSerial([20, 21, ...]))

Simulated real machine behavior (with provenance):
- Torque switch write 128: HD-1910(firmware 3.46)Return ”success” but do nothing(2026-09-20 Actual measurement 4 wheel, same as unlocking and torque off;
  In the protocol manual HLS ≥3.43 Not supported either).accept_128=True Hour button STS Rules: Lock Sign = 0 And torque switch = 0 Just calibrated
- 0x0B Position calibration: The reading of the current position is changed to the parameter value (no parameters = 2048).support_0b=False Simulate a servo that does not recognize this command
- Offset register 31: offset_adds Control is ”Position = Original + ”Offset” or ”Original” − Offset”, the manual is not hard-coded, both can be simulated
- Gravity droop: Once the torque is turned off, the joints mounted on the duck’s body will fall down (real machine measured neck 130 ms drop 80 step ≈ 0.62 step/ms).
  droop Set to lose a few steps per millisecond —— Do not simulate this, "Wait too long to turn off the torque. Adjust the hanging position to zero."This type bug Unable to detect
- Bus delay: every round trip of the real machine (contract sending + Waiting for response + USB latency timer)approx. 1~2 ms.latency_ms simulate it,
  Drive a virtual clock at the same time: the droop is calculated according to this clock, so the test is deterministic and does not depend on the speed of the machine.; time.sleep Also included in the calculation
- Register table arrives 86 So far, after reading, only the remaining bytes are returned (real machine test: reading 80 Starting 10 one reply 7 Only the servo with number 0001: can completely receive this command and return the response message.)
- Position, speed, current 15 bit is sign bit; offset register 31 Press the same 15 Bit mark symbol (read on real machine) 34279 = -1511)
- REBOOT (0x08) No return package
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
        r[0], r[1], r[2], r[3], r[4] = 3, 46, 0, 3, 10      # firmware 3.46, END=0 little endian
        r[5], r[6], r[8] = sid, 0, 1                        # ID, Baud rate 1M, Response level 1
        struct.pack_into("<HH", r, 9, 0, 4095)
        r[13], r[15] = 70, 40
        struct.pack_into("<H", r, 16, 1000)
        r[18], r[21], r[22], r[33] = 52, 32, 32, 4          # Phase 52, P/D 32, Mode 4
        struct.pack_into("<H", r, 48, 1000)
        r[55] = 1                                           # Factory locked
        r[62], r[63] = 74, 30
        self.phys = phys          # Physical reading of the encoder (no offset added))
        self.off = 0              # Offset: Reported position = phys + off
        self.goal = None
        self.calibrations = 0     # Really performed several median calibrations for testing.
        self.muted = set()        # No packets are returned when reading these addresses, and the simulation is disconnected midway.
        self.accept_128 = False   # HD-1910 Deny 128
        self.support_0b = True
        self.ignore_offset_writes = False   # Simulate a servo that does not even recognize the written offset.
        self.offset_adds = True   # Report location = phys + off; False hour = phys − off(The manual is not written down to death, both must be able to run.)
        self.droop = 0.0          # When the torque is turned off, it drops a few steps per millisecond; measured on the neck of the real machine 0.62
        self._t = 0.0             # Last time tick Bus virtual clock (milliseconds))
        self.mute_after_calib = set()   # Add these addresses as soon as calibration is done muted

    @property
    def id(self):
        return self.r[5]

    def pos(self):
        return self.phys + (self.off if self.offset_adds else -self.off)

    def tick(self, clock_ms=0.0):
        """When the torque is on, it will go directly to the target (the simulator does not care about dynamics); when it is off, press droop Fall down.

        clock_ms is the virtual clock of the bus, represented by SimSerial Delayed and true per packet sleep Advance."""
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
                continue                                     # Return success, do nothing
            self.r[a] = b
        # Multi-byte register landing
        if addr <= 42 < addr + len(data):
            self.goal = feetech.sign15(struct.unpack_from("<H", self.r, 42)[0])
        if addr <= 31 < addr + len(data) and not self.ignore_offset_writes:
            self.off = feetech.sign15(struct.unpack_from("<H", self.r, 31)[0])
        if addr <= 40 < addr + len(data) and self.r[40] == 1 and self.goal is None:
            self.goal = self.pos()

    def recalibrate(self, value):
        # phys Because the droop is a decimal, the offset must be rounded: the register of the real servo can only store integers.
        self.off = round((value - self.phys) if self.offset_adds else (self.phys - value))
        self.calibrations += 1
        self.muted |= self.mute_after_calib

    def read(self, addr, n, clock_ms=0.0):
        self.tick(clock_ms)
        return bytes(self.r[addr:min(addr + n, TABLE_END)])


class SimSerial:
    """Fake serial port: write() Receive the command and generate a response according to the servo on the bus; read() spit out the response."""

    def __init__(self, ids, phys=None):
        self.timeout = 0.02
        self.servos = {i: SimServo(i, (phys or {}).get(i, 2048)) for i in ids}
        self.rx = bytearray()
        self.latency_ms = 0.0     # How many milliseconds each round trip; real machine URT-2 approx. 1~2
        self.clock = 0.0          # Bus virtual clock (ms): per packet +latency, plus caller sleep real time of fall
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
                continue                                         # Calibration error: the real servo is ignored
            self._handle(sid, instr, params)
        return len(data)

    # ---- servo ----
    def _by_id(self, sid):
        for s in self.servos.values():
            if s.id == sid:
                return s
        return None

    def _advance(self):
        """Advance the virtual clock: the delay of a bus round trip, plus the actual sleep time since the last time (in the code time.sleep To be counted as sagging)."""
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
                # alive() Give leave IMU For small board: simulation"The bus processor is not up yet"and"No answer at all"
                if s and addr not in getattr(s, "muted", ()) and getattr(s, "alive", lambda _: True)(self.clock):
                    self._reply(s, s.read(addr, ln, self.clock))
            return
        s = self._by_id(sid)
        if s is None:
            return
        if instr == feetech.PING:
            if sid == feetech.BROADCAST or not getattr(s, "alive", lambda _: True)(self.clock):
                return                                       # Manual: Broadcast cannot be used when multiple devices are on the bus PING
            self._reply(s)
        elif instr == feetech.READ:
            if p[0] in s.muted or not getattr(s, "alive", lambda _: True)(self.clock):
                return
            self._reply(s, s.read(p[0], p[1], self.clock))
        elif instr == feetech.WRITE:
            s.write(p[0], p[1:])
            self._reply(s)                                       # Change ID Always use something new ID Return
        elif instr == feetech.CALIBRATE:
            if s.support_0b:
                s.recalibrate(2048 if len(p) < 2 else feetech.sign15(p[0] | p[1] << 8))
            self._reply(s)
        elif instr == feetech.REBOOT:
            s.r[40] = 0                                          # No return, the torque will be off when returning.
