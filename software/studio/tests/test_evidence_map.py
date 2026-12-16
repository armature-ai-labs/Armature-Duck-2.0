"""Unit tests for the Servo Failure Evidence Map, calibration stall guard, and EEPROM protection hardening."""

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from studio.agent.tools import TIER0_TOOLS, TIER2_TOOLS
from studio.eval_map import build_eval_map
from studio.log import setup as log_setup
from studio.servo_ops import ServoOps
from studio.servo_safety import (
    audit_eeprom_protection,
    build_evidence_map,
    check_calibrate_preconditions,
)


class _FakeCalibBus:
    def __init__(self, regs=None, pos_by_id=None, move_on_offset=True):
        self._regs = dict(regs or {})
        self._pos = dict(pos_by_id or {})
        self.move_on_offset = move_on_offset
        self.writes = []
        self.torque_on_calls = 0

    def ping(self, sid):
        return 0

    def read(self, sid, addr, n):
        return 0, [3, 46, 0, 0, 0][:n]

    def read_u8(self, sid, addr):
        return int(self._regs.get((sid, addr), 0))

    def read_u16(self, sid, addr):
        if addr == 56:
            return int(self._pos.get(sid, 2048))
        return int(self._regs.get((sid, addr), 0))

    def write_u8(self, sid, addr, val):
        self.writes.append((sid, addr, val))
        self._regs[(sid, addr)] = val
        if addr == 40 and val == 1:
            self.torque_on_calls += 1
        return 0

    def write_u16(self, sid, addr, val):
        self.writes.append((sid, addr, val))
        self._regs[(sid, addr)] = val
        return 0

    def unlock(self, sid):
        self._regs[(sid, 55)] = 0
        return 0

    def lock(self, sid):
        self._regs[(sid, 55)] = 1
        return 0

    def calibrate_to(self, sid, target=2048):
        self._pos[sid] = target
        self._regs[(sid, 31)] = 42
        return 0

    def state(self, sid):
        return {
            "err": 0,
            "pos": self._pos.get(sid, 2048),
            "load": self._regs.get((sid, 60), 0),
            "current_ma": self._regs.get((sid, 69), 0.0),
            "status_text": "",
        }

    def states(self, ids):
        return {i: {"pos": self._pos.get(i, 2048), "torque": self._regs.get((i, 40), 0)} for i in ids}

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
            elif addr == 40 and raw:
                if raw[0] == 1:
                    self.torque_on_calls += 1
                self._regs[(sid, 40)] = raw[0]


class _FakeSession:
    def __init__(self, bus, state_dir, rows=None):
        self.bus = bus
        self.state_dir = state_dir
        self.sim = False
        self.state = "open"
        self.halted = False
        self.latched = False
        self.closing = False
        self.by = "test"
        self.rows = list(rows or [])
        self.directions = {}
        self.incidents = []
        self.static = {}
        self.log = SimpleNamespace(write=lambda *a, **kw: None)
        self.calib_lock = __import__("threading").Lock()

    def ensure_open(self):
        return None

    def refresh_static(self, ids):
        return None

    def record_incident(self, incident):
        self.incidents.append(incident)


class EvidenceMapTests(unittest.TestCase):
    def test_audit_eeprom_protection_flags_weak_unload_and_saturated_offset(self):
        findings = audit_eeprom_protection({
            "id": 30, "en": "neck_pitch", "unload": 4, "overload_torque": 255, "offset": -1989,
        })
        codes = {f["code"] for f in findings}
        self.assertEqual(codes, {"UNLOAD_PROTECTION_WEAK", "OVERLOAD_TORQUE_MAXED", "OFFSET_NEAR_SATURATION"})

        clean = audit_eeprom_protection({
            "id": 24, "en": "left_ankle", "unload": 44, "overload_torque": 120, "offset": 210,
        })
        self.assertEqual(clean, [])

        # HD1910M fw 3.46 keeps overload_torque=255 even after hardening unload=44
        hd_fw = audit_eeprom_protection({
            "id": 24, "en": "left_ankle", "unload": 44, "overload_torque": 255, "offset": 210,
        })
        self.assertEqual(hd_fw, [])

        # Healthy hardened servo should not carry LARGE_OFFSET_SHIFT as an active warning cause
        ev_clean = build_evidence_map(
            [{"id": 24, "en": "left_ankle", "raw": 2048, "unload": 44, "overload_torque": 255, "offset": 210, "status": ""}],
            calib_backups=[
                {"time": "2026-12-05", "file": "b1.json", "servos": {"24": {"offset": 0, "pos": 2048, "torque": 0}}},
                {"time": "2026-12-12", "file": "b2.json", "servos": {"24": {"offset": 800, "pos": 2048, "torque": 0}}},
            ],
        )
        self.assertEqual(ev_clean["items"][0]["status"], "ok")
        self.assertEqual(ev_clean["items"][0]["causes"], [])

    def test_eval_map_suppresses_recovered_robotd_disconnect_warning(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = log_setup(tmp, background=False)
            log.warn("Cannot connect to robotd", cat="robotd", raw="Connection lost")
            log.info("Connected to robotd (API v43)", cat="robotd")
            fake_rd = SimpleNamespace(
                hello=SimpleNamespace(value={"api_version": 43, "build": "replica-imu-verify-control.48"}),
                health=SimpleNamespace(value={"ok": True, "control_loop": {"hz": 50.0, "missed": 0}}),
                bus=SimpleNamespace(value={"mode": "commissioning", "phase": "ready"}, age=lambda _n=None: 0.1),
                addr="unix:/run/robotd.sock",
            )
            em = build_eval_map(log=log, robotd=fake_rd, state_dir=tmp, parity_root=tmp)
            codes = [e["code"] for e in em["detected_errors"]]
            self.assertNotIn("ROBOTD_CONNECTION_LOST", codes)
            self.assertEqual([e for e in em["detected_errors"] if "Cannot connect to robotd" in e.get("raw_message", "")], [])

    def test_build_evidence_map_correlates_23_and_34(self):
        rows = [
            {"id": 23, "en": "left_knee", "raw": 3307, "volt": 7.9, "temp": 31, "load": 0, "current_ma": 32.5,
             "unload": 4, "overload_torque": 255, "offset": 1066, "status": ""},
            {"id": 34, "en": "mouth", "raw": 2046, "volt": 7.9, "temp": 31, "load": 0, "current_ma": 19.5,
             "unload": 44, "overload_torque": 255, "offset": 1375, "status": ""},
        ]
        backups = [
            {"time": "2026-12-05 23:22:29", "file": "eeprom-20261205.json",
             "servos": {"23": {"offset": 0, "pos": 2532, "torque": 0}, "34": {"offset": 0, "pos": 3886, "torque": 0}}},
            {"time": "2026-12-12 18:06:28", "file": "eeprom-20261212.json",
             "servos": {"34": {"offset": 1837, "pos": 1586, "torque": 1}}},
        ]
        ev = build_evidence_map(
            rows,
            cal_map={23: False, 34: False},
            calib_backups=backups,
            incidents=[{"code": "CALIB_PROBE_STALL", "id": 34, "time": "2026-12-12 18:06:28", "summary": "probe did not move"}],
            nudge_results={23: {"verdict": "MECHANICAL_BIND_OR_STALL", "max_current_ma": 91.0, "delta_ticks": 0}},
        )
        self.assertEqual(ev["status"], "failed")
        self.assertEqual(ev["summary"]["seized_or_faulted_ids"], [23, 34])
        self.assertEqual(ev["summary"]["unprotected_unload_ids"], [23])
        self.assertEqual(ev["summary"]["calibrated_under_torque_ids"], [34])
        self.assertEqual(ev["summary"]["calib_commit_mismatch_ids"], [23, 34])

    def test_calibrate_aborts_when_probe_sees_zero_movement(self):
        with tempfile.TemporaryDirectory() as tmp:
            bus = _FakeCalibBus(
                regs={(34, 31): 1837, (34, 40): 1, (34, 55): 1, (34, 60): 250, (34, 69): 180.0},
                pos_by_id={34: 1586},
                move_on_offset=False,
            )
            sess = _FakeSession(bus, tmp)
            ops = ServoOps(sess, tmp)
            ops.offset_sign = None
            res = ops.calibrate([34])
            self.assertEqual(res["ok"], [])
            self.assertIn("34", res["bad"])
            self.assertEqual(bus.torque_on_calls, 0)
            self.assertEqual(sess.incidents[0]["code"], "CALIB_PROBE_STALL")

    def test_calibrate_skips_auto_torque_after_large_delta(self):
        with tempfile.TemporaryDirectory() as tmp:
            bus = _FakeCalibBus(
                regs={(23, 31): 0, (23, 40): 0, (23, 55): 1},
                pos_by_id={23: 1500},
            )
            sess = _FakeSession(bus, tmp)
            ops = ServoOps(sess, tmp)
            ops.offset_sign = 1
            res = ops.calibrate([23])
            self.assertEqual(res["ok"], [23])
            self.assertEqual(res["skipped_hold"], [23])
            self.assertEqual(bus.torque_on_calls, 0)

    def test_harden_protection_writes_unload_44_and_skips_already_safe(self):
        with tempfile.TemporaryDirectory() as tmp:
            bus = _FakeCalibBus(
                regs={
                    (23, 19): 4, (23, 36): 255, (23, 40): 1,
                    (24, 19): 44, (24, 36): 120, (24, 40): 0,
                },
                pos_by_id={23: 2048, 24: 2048},
            )
            sess = _FakeSession(bus, tmp)
            ops = ServoOps(sess, tmp)
            res = ops.harden_protection([23, 24])
            self.assertEqual(res["ok"], [23])
            self.assertEqual(res["skipped"], [24])
            self.assertEqual(bus.read_u8(23, 19), 44)
            self.assertEqual(bus.read_u8(23, 36), 120)
            self.assertEqual(bus.read_u8(23, 40), 0)

    def test_agent_tools_registered(self):
        self.assertIn("servo_evidence_map", TIER0_TOOLS)
        self.assertIn("servo_harden_protection", TIER2_TOOLS)
        pre = check_calibrate_preconditions([{"id": 34, "raw": 1586, "torque": 1, "status": "Load"}], [34])
        self.assertFalse(pre["ok"])


if __name__ == "__main__":
    unittest.main()
