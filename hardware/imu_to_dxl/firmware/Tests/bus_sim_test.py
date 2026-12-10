# -*- coding: utf-8 -*-
"""True firmware protocol code on analog bus: put protocol.c + control_table.c compiled DLL(Tests/bus_sim_shim.c),
Hook it up to the protocol-level servo simulator and use the real tools on the main control side to test it:

- tools/imu200/imu200.py of check(): bus-protocol.md §11 The acceptance criteria shall be based on the main control source code.
- Debug Bench servo-web of --imu-bus Polling: the same as the main control sync_read, 200 Ranked first
- Queuing rules: 200 In the middle of the queue, there is a device in front that is not online.(§5)

The time on the bus is virtual microseconds: the master control packet and the responses of other servos are all pressed 1 Mbps(10 µs/Bytes) fed to firmware,
Whether and when the firmware answers the question is entirely up to you. C The code decides. The servo is still used sim_bus Simulation of . No hardware connected.

  python Tests/bus_sim_test.py            # cl.exe in PATH inside, or automatically used vswhere Find Visual Studio
"""
import ctypes
import math
import os
import shutil
import struct
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
FW = os.path.dirname(HERE)
REPO = os.path.abspath(os.path.join(FW, "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "tools", "servo-web"))
sys.path.insert(0, os.path.join(REPO, "tools", "imu200"))
import feetech          # noqa: E402
import imu200           # noqa: E402
from sim_bus import SimSerial   # noqa: E402

JOINTS = [20, 21, 22, 23, 24, 30, 31, 32, 33, 34, 10, 11, 12, 13, 14]
BYTE_US = 10            # 1 Mbps
SERVO_TRESP_US = 30     # Analog servo response delay (true value pending, §12)
SOURCES = ["Tests/bus_sim_shim.c", "Core/Src/protocol.c", "Core/Src/control_table.c"]


def build_dll():
    out_dir = os.path.join(FW, "Build", "host-tests")
    os.makedirs(out_dir, exist_ok=True)
    dll = os.path.join(out_dir, "bus_sim_shim.dll")
    srcs = [os.path.join(FW, s) for s in SOURCES] + [os.path.join(FW, "Core", "Inc", h)
                                                     for h in ("protocol.h", "control_table.h", "imu.h")]
    if os.path.exists(dll) and os.path.getmtime(dll) > max(os.path.getmtime(s) for s in srcs):
        return dll
    cmd = (f'cl /nologo /LD /std:c11 /W4 /WX /Od /I Core\\Inc /FoBuild\\host-tests\\ '
           f'/Fe:Build\\host-tests\\bus_sim_shim.dll ' + " ".join(s.replace("/", "\\") for s in SOURCES))
    if not shutil.which("cl"):
        vswhere = r"C:\Program Files (x86)\Microsoft Visual Studio\Installer\vswhere.exe"
        root = subprocess.run([vswhere, "-latest", "-products", "*", "-requires",
                               "Microsoft.VisualStudio.Component.VC.Tools.x86.x64", "-property",
                               "installationPath"], capture_output=True, text=True).stdout.strip()
        vcvars = os.path.join(root, "VC", "Auxiliary", "Build", "vcvars64.bat")
        cmd = f'call "{vcvars}" >nul 2>nul && {cmd}'
    # The entire command is passed as a string cmd /s /c: The list form will be Python Press C Runtime rules escape quotes, cmd Can’t understand
    r = subprocess.run(f'cmd /d /s /c "{cmd}"', cwd=FW, capture_output=True, text=True,
                       encoding="mbcs", errors="replace")
    if r.returncode:
        raise SystemExit("Compile DLL Failed: \n" + r.stdout + r.stderr)
    return dll


def f16(x):
    return struct.unpack("<H", struct.pack("<e", x))[0]


class FirmwareOnBus(SimSerial):
    """sim_bus Fake serial port, but ID 200 Answered by real firmware protocol code."""

    def __init__(self, dll, joints, ready_ms=100):
        super().__init__(joints)
        self.fw = dll
        self.fw.shim_init()
        self.us = 1000
        self.last_sync_us = -20000
        self.ready_ms = ready_ms
        self.fw_delays = []          # Firmware response relative"Its turn"Delay of(µs)
        self.collisions = []         # It spoke when it wasn’t supposed to.: (time, Byte)
        self.sync_bus_us = []        # each sync_read How long has it been occupied on the virtual bus (command starts → End of last response)

    # ---- Time sum on the firmware side IMU Data ----
    def _imu_now(self):
        t = self.us / 1e6
        ms = self.us // 1000
        self.fw.shim_set_millis(ms)
        samples = int(t * 120)
        if ms < self.ready_ms:
            self.fw.shim_set_snapshot(0, 1, 0, 0, 0, 0, 0, 0, samples)
            return
        jitter = samples % 7 - 3            # The low bit of the real chip is also jumping when it is resting.
        yaw = 0.3 * math.sin(t)
        self.fw.shim_set_snapshot(1, 0, int(100 * math.sin(t)) + jitter, -50 + jitter, 3 - jitter,
                                  f16(0.05), f16(0.0), f16(math.sin(yaw / 2)), samples)

    def _idle(self, duration_us):
        """The period during which the bus belongs to someone else (or is empty) is also microsecond-by-microsecond. poll Firmware: If it dares to send messages at this time, it is just grabbing the call. / Collision."""
        buf = (ctypes.c_uint8 * 300)()
        for _ in range(duration_us):
            self.us += 1
            self.fw.shim_poll(self.us)
            n = self.fw.shim_take_tx(buf, 300)
            if n > 0:
                self.collisions.append((self.us, bytes(buf[:n]).hex(" ")))

    def _heard(self, data, gap_us):
        """A string of bytes appears on the bus (the master’s packet or the response of other servos), and the firmware can hear it; the bytes are still the same poll."""
        self._idle(gap_us)
        for i, b in enumerate(data):
            if i:
                self._idle(BYTE_US - 1)
                self.us += 1
            self.fw.shim_feed(b, self.us)

    def _fw_turn(self, limit_us=6000):
        """It’s the firmware’s turn (or whether it should answer): microsecond by microsecond poll, See when and what it sends.."""
        start = self.us
        buf = (ctypes.c_uint8 * 300)()
        while self.us - start < limit_us:
            self.us += 1
            self.fw.shim_poll(self.us)
            n = self.fw.shim_take_tx(buf, 300)
            if n > 0:
                self.fw_delays.append(self.us - start)
                data = bytes(buf[:n])
                self.us += BYTE_US * n        # The string I sent occupied the bus, but I couldn’t hear it.(RX_EN Turn off echo)
                return data
            if self.fw.shim_pending() == 0 and self.us - start > 200:
                return None                   # Not planning to answer
        return None

    def _servo_reply(self, s, params):
        s.tick(self.clock)
        body = bytes([s.id, len(params) + 2, s.r[65]]) + bytes(params)
        return b"\xff\xff" + body + bytes([(~sum(body)) & 0xFF])

    def write(self, data):
        data = bytes(data)
        while len(data) >= 6:
            if data[0] != 0xFF or data[1] != 0xFF:
                data = data[1:]
                continue
            length = data[3]
            pkt, data = data[:4 + length], data[4 + length:]
            self._packet(pkt)
        return len(data)

    def _packet(self, pkt):
        sid, instr, params = pkt[2], pkt[4], pkt[5:-1]
        self._advance()
        # The rhythm of master control: sync_read Every 20 ms one(50 Hz), Between other bags 2 ms.Don’t follow the wall clock ——
        # Windows of sleep Granularity 15.6 ms, The wall clock will make the virtual time fluctuate, and the counting steps will not look like a real machine..
        if instr == feetech.SYNC_READ:
            self.us = max(self.us + 2000, self.last_sync_us + 20000)
            self.last_sync_us = self.us
        else:
            self.us += 2000
        self._imu_now()
        self._heard(pkt, 0)
        if instr == feetech.SYNC_READ and sid == feetech.BROADCAST:
            t0 = self.us - BYTE_US * (len(pkt) - 1)
            addr, ln, ids = params[0], params[1], params[2:]
            for i in ids:
                if i == 200:
                    r = self._fw_turn()
                    if r:
                        self.rx += r
                    continue
                s = self._by_id(i)
                if s and addr not in getattr(s, "muted", ()):
                    reply = self._servo_reply(s, s.read(addr, ln, self.clock))
                    self.rx += reply
                    self._heard(reply, SERVO_TRESP_US)
                else:
                    self._idle(300)               # Offline servo: bus empty
            self.sync_bus_us.append(self.us - t0)
            if 200 not in ids:
                self._idle(3000)                  # Did not ask it: it is not allowed to speak during this period
            return
        if sid == 200 or sid == feetech.BROADCAST:
            r = self._fw_turn()
            if r:
                self.rx += r
            if sid == 200:
                return
        before = len(self.rx)
        self._handle(sid, instr, params)          # Issued to the servo: sim_bus Process as usual
        reply = bytes(self.rx[before:])
        if reply:
            self._heard(reply, SERVO_TRESP_US)

    def counters(self):
        out = (ctypes.c_uint32 * 7)()
        self.fw.shim_counters(out)
        return dict(zip(("rx_packets", "tx_packets", "crc", "malformed", "timeouts", "cancelled", "skipped"), out))


def load():
    lib = ctypes.CDLL(build_dll())
    lib.shim_feed.argtypes = [ctypes.c_uint8, ctypes.c_uint32]
    lib.shim_poll.argtypes = [ctypes.c_uint32]
    lib.shim_set_millis.argtypes = [ctypes.c_uint32]
    lib.shim_take_tx.argtypes = [ctypes.POINTER(ctypes.c_uint8), ctypes.c_int]
    lib.shim_set_snapshot.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_int16, ctypes.c_int16, ctypes.c_int16,
                                      ctypes.c_uint16, ctypes.c_uint16, ctypes.c_uint16, ctypes.c_uint32]
    lib.shim_counters.argtypes = [ctypes.POINTER(ctypes.c_uint32)]
    return lib


def main():
    lib = load()
    results = []

    def ok(cond, what):
        results.append((bool(cond), what))
        print(("  ✓ " if cond else "  ✗ ") + what)

    print("== 1. imu200.py check: Acceptance of the master control criterion, the object is the real firmware protocol code ==")
    port = FirmwareOnBus(lib, JOINTS)
    bus = feetech.FeetechBus(None, ser=port)
    imu200.log = lambda *a, **k: None          # Just look at the results, don’t swipe the screen
    for good, what in imu200.check(bus, frames=80, hz=50):
        if what.startswith("Transaction time consuming"):
            # check The measurement is Python Wall clock; here it is adjusted every microsecond DLL, The wall clock does not represent the bus. Use virtual bus timing instead
            print(f"  · check: {what}(In the simulation it is Python Wall clock, not included)")
            continue
        ok(good, "check: " + what)
    c = port.counters()
    ok(c["crc"] == 0 and c["malformed"] == 0 and c["timeouts"] == 0, f"There is no verification error on the firmware side./Bad packet/residual frame: {c}")
    delays = sorted(port.fw_delays)
    ok(delays and delays[0] >= 50 and delays[-1] <= 52,
       f"T_resp(Protocol logic): After the turn of the firmware {delays[0]}–{delays[-1]} µs Start sending (specifications 50 µs; CPU It takes time to measure with a logic analyzer.)")
    ok(not port.collisions, f"The firmware never speaks when other devices are talking and the bus is empty (talking) {len(port.collisions)} times: {port.collisions[:2]})")
    full = sorted(t for t in port.sync_bus_us if t > 2000)   # 16 The one for each device
    p99 = full[max(0, int(len(full) * 0.99) - 1)] / 1000
    ok(full and p99 < 6.0, f"16 of a device sync_read On virtual bus p99 {p99:.2f} ms(Budget 6 ms; Analog servo T_resp Take {SERVO_TRESP_US} µs)")

    print("== 2. Version area(§9)==")
    _, head = bus.read(200, 0, 9)
    ok(list(head) == [0, 2, 0, 0x44, 0x4D, 200, 0, 0, 1], f"0–8 = {list(head)}(version 0.2, END 0, Model, ID 200, 1 Mbps, Level 1)")

    print("== 3. Queue(§5): 200 in the middle / The previous device is not online ==")
    port = FirmwareOnBus(lib, JOINTS, ready_ms=0)
    bus = feetech.FeetechBus(None, ser=port)
    got = bus.sync_read([20, 21, 200, 22], 56, 15)
    ok(all(got.get(i) for i in (20, 21, 200, 22)), "200 Ranking 3: Answered all four questions, there is no collision or positioning.")
    port.servos[21].muted.add(56)                 # 21 No answer for this address = There is a device in front that is not online.
    # Look directly at the original frame on the bus: feetech.py Read in order, if one is missing, ”the misalignment will cause all the remaining parts to be lost” (Specifications §2), That’s the reading on the main control side
    port.reset_input_buffer()
    bus._send(feetech.BROADCAST, feetech.SYNC_READ, bytes([56, 15, 20, 21, 200, 22]))
    raw, frames = bytes(port.rx), []
    while len(raw) >= 6 and raw[:2] == b"\xff\xff":
        frames.append(raw[2])
        raw = raw[4 + raw[3]:]
    ok(frames == [20, 200, 22], f"21 Not online: The response sequence on the bus is {frames}(200 Wait for a gap and then answer the same question, 22 Also answered)")
    ok(port.counters()["skipped"] == 1, f"Firmware remembered 1 skipping offline devices({port.counters()['skipped']})")
    got = bus.sync_read([20, 21, 22], 56, 15)
    ok(200 not in got and not port.collisions,
       f"Not in the list 200: During and after servo response 3 ms The firmware didn’t even say anything (grabbing the conversation) {len(port.collisions)} times)")

    print("== 4. Debug Bench --imu-bus: Same as the main control sync_read ==")
    import imu_bus
    import server
    port = FirmwareOnBus(lib, JOINTS, ready_ms=0)
    svc = imu_bus.BusImuService()
    server.BUS = feetech.FeetechBus(None, ser=port)
    server.log = lambda *a, **k: None
    for _ in range(5):
        st = server.read_states_with_imu(JOINTS, svc)
        time.sleep(0.02)
    status = svc.get_status()
    ok(status["live"] and all(st[i] for i in JOINTS), f"Posture live, 15 All servos are in status: {status['message']}")
    ok(not port.collisions, f"The firmware did not grab the call during debugging station polling.({len(port.collisions)} times)")

    bad = [w for g, w in results if not g]
    print(f"\n{len(results) - len(bad)}/{len(results)} Passed" + ("" if not bad else "; Failed: \n  " + "\n  ".join(bad)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
