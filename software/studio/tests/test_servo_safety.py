"""Unit tests for servo health classification, calibration/stand interlocks, MotionStallGuard, and 15% safe nudge."""

import asyncio
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from studio.agent.ledger import DecisionLedger
from studio.agent.tools import TIER0_TOOLS, TIER2_TOOLS, AgentToolchain
from studio.control_graph import build_control_graph
from studio.eval_map import build_eval_map
from studio.loop_test import run_servo_probe
from studio.servo import Refused
from studio.servo_ops import ServoOps
from studio.servo_safety import (
    MotionStallGuard,
    classify_all_servos,
    classify_servo_row,
    preflight_stand_check,
)


class _FakeBus:
    def __init__(self, states_seq=None, regs=None):
        self.per_id = {}
        self.writes = []
        self._seq = list(states_seq or [])
        self._regs = dict(regs or {})

    def ping(self, sid):
        return 0

    def read_u8(self, sid, addr):
        return int(self._regs.get((sid, addr), 0))

    def read_u16(self, sid, addr):
        return int(self._regs.get((sid, addr), 0))

    def write_u8(self, sid, addr, val):
        self.writes.append((sid, addr, val))
        self._regs[(sid, addr)] = val
        return 0

    def write_u16(self, sid, addr, val):
        self.writes.append((sid, addr, val))
        self._regs[(sid, addr)] = val
        return 0

    def state(self, sid):
        if self._seq:
            return self._seq.pop(0)
        return {"err": 0, "pos": 2048, "speed": 0, "load": 0, "volt": 8.0, "temp": 30,
                "status": 0, "moving": 0, "goal": 2048, "current_ma": 0.0, "status_text": ""}

    def states(self, ids):
        return {sid: self.state(sid) for sid in ids}

    def sync_read(self, ids, addr, n):
        out = {}
        for sid in ids:
            if addr == 48 and n == 4:
                lim = self._regs.get((sid, 48), 1000)
                kp = self._regs.get((sid, 50), 5)
                kd = self._regs.get((sid, 51), 0)
                out[sid] = (0, bytes([lim & 0xFF, (lim >> 8) & 0xFF, kp & 0xFF, kd & 0xFF]))
            else:
                out[sid] = (0, bytes([self._regs.get((sid, addr + k), 0) & 0xFF for k in range(n)]))
        return out

    def sync_write(self, addr, size, items):
        self.writes.append(("sync", addr, size, items))
        for sid, data in items:
            raw = bytes(data)
            if addr == 48 and len(raw) == 4:
                self._regs[(sid, 48)] = raw[0] | (raw[1] << 8)
                self._regs[(sid, 50)] = raw[2]
                self._regs[(sid, 51)] = raw[3]
            else:
                for idx in range(0, len(raw), max(1, size)):
                    self._regs[(sid, addr + idx)] = raw[idx]

    def reboot(self, sid):
        self.writes.append(("reboot", sid))


class ServoSafetyTests(unittest.TestCase):
    def test_classify_all_six_fault_categories(self):
        c1 = classify_servo_row({"id": 23, "en": "Left Knee", "status": "Load", "raw": 2048})
        self.assertEqual(c1["status"], "failed")
        self.assertEqual(c1["faults"][0]["code"], "OVERLOAD_OR_CURRENT_LATCH")

        c2 = classify_servo_row({"id": 34, "en": "Mouth", "raw": 1900, "min_angle": 1890, "max_angle": 2400})
        self.assertEqual(c2["status"], "failed")
        self.assertEqual(c2["faults"][0]["code"], "ANGLE_LIMIT_TRAP")

        c3 = classify_servo_row({"id": 23, "en": "Left Knee", "raw": 2048, "goal": 2300, "torque": 1, "load": 700, "current_ma": 950.0})
        self.assertEqual(c3["status"], "failed")
        self.assertEqual(c3["faults"][0]["code"], "MECHANICAL_BIND_OR_STALL")

        c4 = classify_servo_row({"id": 34, "en": "Mouth", "raw": 2048}, nudge_result={"verdict": "DEAD_MOTOR_OR_OPEN_DRIVE", "max_current_ma": 0.0, "delta_ticks": 0})
        self.assertEqual(c4["status"], "failed")
        self.assertEqual(c4["faults"][0]["code"], "DEAD_MOTOR_OR_OPEN_DRIVE")

        c5 = classify_servo_row({"id": 10, "en": "Right Hip Yaw", "raw": 2048, "volt": 5.9, "temp": 78, "temp_limit": 80})
        self.assertEqual(c5["status"], "failed")
        self.assertEqual(c5["faults"][0]["code"], "THERMAL_OR_VOLTAGE_ALARM")

        c6 = classify_servo_row({"id": 23, "en": "Left Knee", "raw": 3307}, calib_entry=False)
        self.assertEqual(c6["status"], "warn")
        self.assertEqual(c6["faults"][0]["code"], "UNCALIBRATED_JOINT_DRIFT")

    def test_preflight_blocks_unsafe_stand_and_allows_force(self):
        rows = [
            {"id": 23, "position_raw": 3307, "calibrated": False, "voltage_v": 7.9, "temperature_c": 29},
            {"id": 34, "position_raw": 2047, "calibrated": False, "voltage_v": 7.9, "temperature_c": 29},
        ]
        res = preflight_stand_check(rows, goals={23: 2048, 34: 2048}, force=False)
        self.assertFalse(res["ok"])
        self.assertIn(23, res["blocked_ids"])

        res_force = preflight_stand_check(rows, goals={23: 2048, 34: 2048}, force=True)
        self.assertTrue(res_force["ok"])

        alarm_rows = [{"id": 34, "raw": 2048, "status": "Overload,Load", "calibrated": True}]
        res_alarm = preflight_stand_check(alarm_rows, force=True)
        self.assertFalse(res_alarm["ok"])
        self.assertIn(34, res_alarm["blocked_ids"])

    def test_motion_stall_guard_trips_on_stall_and_alarm(self):
        g1 = MotionStallGuard({23: 2500})
        tripped, inc = g1.step({23: {"pos": 2048, "status_text": "Load", "load": 800, "current_ma": 1200.0}})
        self.assertTrue(tripped)
        self.assertEqual(inc["code"], "OVERLOAD_OR_CURRENT_LATCH")

        g2 = MotionStallGuard({23: 2500})
        t0 = 100.0
        self.assertFalse(g2.step({23: {"pos": 2050, "status_text": "", "load": 650, "current_ma": 1150.0}}, now=t0)[0])
        tripped2, inc2 = g2.step({23: {"pos": 2051, "status_text": "", "load": 660, "current_ma": 1180.0}}, now=t0 + 0.25)
        self.assertTrue(tripped2)
        self.assertEqual(inc2["code"], "SERVO_STALL_OR_JAM")
        self.assertEqual(inc2["id"], 23)

    def test_safe_nudge_classifies_dead_motor_bind_and_freed(self):
        regs = {(34, 9): 0, (34, 11): 4095, (34, 19): 37, (34, 48): 1000, (34, 13): 75, (34, 36): 80}
        # Dead motor: draws 0 mA and 0 ticks motion
        bus_dead = _FakeBus(states_seq=[{"pos": 2047, "current_ma": 0.0, "load": 0, "status_text": "", "volt": 7.9, "temp": 29}] * 12, regs=dict(regs))
        with tempfile.TemporaryDirectory() as d:
            fake_log = SimpleNamespace(write=lambda *a, **k: None, warn=lambda *a, **k: None, info=lambda *a, **k: None)
            sess = SimpleNamespace(bus=bus_dead, directions={34: -1}, sim=False, state="open", halted=False, latched=False,
                                   closing=False, error=None, last_incidents=[], static={},
                                   record_incident=lambda x: sess.last_incidents.append(x),
                                   refresh_static=lambda ids: None, log=fake_log)
            ops = ServoOps(sess, d)
            res_dead = ops.safe_nudge(34, confirm=True)
            self.assertEqual(res_dead["verdict"], "DEAD_MOTOR_OR_OPEN_DRIVE")
            self.assertEqual(res_dead["torque_cap"], 150)
            self.assertEqual(bus_dead._regs[(34, 48)], 1000)

            # Mechanical bind: current spikes above NUDGE_CURRENT_ABORT_MA with 0 ticks movement
            seq_bind = [{"pos": 2048, "current_ma": 780.0, "load": 680, "status_text": "", "volt": 7.9, "temp": 29}] * 10
            bus_bind = _FakeBus(states_seq=seq_bind, regs={**regs, (23, 9): 0, (23, 11): 4095, (23, 19): 37, (23, 48): 1000})
            sess.bus = bus_bind
            sess.directions[23] = -1
            res_bind = ops.safe_nudge(23, confirm=True)
            self.assertEqual(res_bind["verdict"], "MECHANICAL_BIND_OR_STALL")
            self.assertEqual(bus_bind._regs[(23, 40)], 0)

            # Freed servo: moves >= 30 ticks with moderate current
            seq_ok = [
                {"pos": 2048, "current_ma": 45.0, "load": 30, "status_text": "", "volt": 7.9, "temp": 29},
                {"pos": 2060, "current_ma": 90.0, "load": 60, "status_text": "", "volt": 7.9, "temp": 29},
                {"pos": 2082, "current_ma": 80.0, "load": 40, "status_text": "", "volt": 7.9, "temp": 29},
            ] + [{"pos": 2082, "current_ma": 40.0, "load": 10, "status_text": "", "volt": 7.9, "temp": 29}] * 10
            bus_ok = _FakeBus(states_seq=seq_ok, regs={**regs, (23, 9): 0, (23, 11): 4095, (23, 19): 37, (23, 48): 1000})
            sess.bus = bus_ok
            res_ok = ops.safe_nudge(23, confirm=True)
            self.assertEqual(res_ok["verdict"], "FREED_OK")

            # Require confirm=True
            with self.assertRaises(Refused):
                ops.safe_nudge(23, confirm=False)

    def test_eval_map_and_agent_toolchain_surface_servo_faults(self):
        with tempfile.TemporaryDirectory() as d:
            bus_val = {
                "mode": "commissioning",
                "phase": "ready",
                "errors_by_id": {"23": 2},
                "last_sample": {
                    "imu": {"ready": True, "valid": True, "gravity": [0.0, 0.0, -1.0]},
                    "servos": [
                        {"id": 23, "joint": "left_knee", "position_raw": 3307, "calibrated": False, "voltage_v": 7.9, "temperature_c": 29},
                        {"id": 34, "joint": "mouth", "position_raw": 2047, "calibrated": False, "voltage_v": 7.9, "temperature_c": 29},
                    ],
                },
            }
            fake_rd = SimpleNamespace(
                addr="/run/robotd.sock", present=True, starting_since=None,
                hello=SimpleNamespace(value={"daemon_version": "0.15.1"}, at=1.0, age=lambda now=None: 0.1),
                bus=SimpleNamespace(value=bus_val, at=1.0, age=lambda now=None: 0.1),
                health=SimpleNamespace(value={"battery": {"volts": 7.9}, "control_loop": {"achieved_hz": 50.0, "target_hz": 50.0, "missed": 0}, "imu": {"ready": True}}, at=1.0, age=lambda now=None: 0.1),
                policies=SimpleNamespace(value={}, at=1.0, age=lambda now=None: 0.1),
                state=SimpleNamespace(value={"safety": {"gravity": [0.0, 0.0, -1.0]}}, at=1.0, age=lambda now=None: 0.1),
            )
            cg = build_control_graph(robotd=fake_rd, state_dir=d)
            act = next(n for n in cg["nodes"] if n["id"] == "actuators")
            self.assertEqual(act["status"], "warn")
            self.assertTrue(any(f["id"] == 23 and f["code"] == "UNCALIBRATED_JOINT_DRIFT" for f in act["metrics"]["faults"]))

            emap = build_eval_map(robotd=fake_rd, state_dir=d, parity_root=d)
            self.assertTrue(any(e["code"] == "UNCALIBRATED_JOINT_DRIFT" for e in emap["detected_errors"]))

            self.assertIn("inspect_servo_health", TIER0_TOOLS)
            self.assertIn("servo_unjam_probe", TIER2_TOOLS)
            tc = AgentToolchain(
                state_dir=d,
                ledger=DecisionLedger(str(Path(d) / "decisions.tsv")),
                dom_bridge=SimpleNamespace(navigate=lambda r: {}, describe=lambda r=None: {}, act=lambda i, v=None: {}),
                robotd=fake_rd,
            )
            out = asyncio.run(tc.call("run-1", "inspect_servo_health", {"servo_id": 23}))
            self.assertTrue(out["ok"])
            self.assertEqual(out["rows"][0]["id"], 23)


if __name__ == "__main__":
    unittest.main()
