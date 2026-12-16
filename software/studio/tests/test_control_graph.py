"""Unit tests for Closed-Loop Control Graph, Config Parity Audits, Loop Tests, and Remediation."""

import asyncio
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from studio.agent.ledger import DecisionLedger
from studio.agent.tools import TIER0_TOOLS, TIER1_TOOLS, AgentToolchain
from studio.control_graph import build_control_graph, inspect_config_parity
from studio.eval_map import build_eval_map, classify_error
from studio.loop_test import run_active_servo_loop_test, run_passive_loop_test, run_remediation
from tests.test_helper_bus import load_helper


def _make_fake_root(tmp: Path, *, toml_port="/dev/ttyCH343USB0", cli_port="/dev/ttyCH343USB0", allow_port=None, stale_lock=False):
    etc_robot = tmp / "etc/robot/feetech-ft5"
    etc_robot.mkdir(parents=True)
    (etc_robot / "robotd.toml").write_text(
        f'["bus"]\n"port" = "{toml_port}"\n"protocol" = "feetech"\n"imu_profile" = "qinmo"\n'
        '"feetech_calibration" = "/etc/robot/feetech-ft5/hd1910-calibration.toml"\n',
        encoding="utf-8",
    )
    (etc_robot / "hd1910-calibration.toml").write_text(
        'imu_mount_verified = true\n[[joints]]\nname = "neck_pitch"\nid = 30\ncalibrated = true\n',
        encoding="utf-8",
    )
    dropins = tmp / "etc/systemd/system/robotd.service.d"
    dropins.mkdir(parents=True)
    dev_allow = allow_port or cli_port
    (dropins / "zzzz-r17-0151.conf").write_text(
        f"[Service]\nExecStart=/opt/robot/feetech-ft5-r5/robotd --socket /run/robotd.sock --params /etc/robot/feetech-ft5/robotd.toml --port {cli_port}\nDeviceAllow={dev_allow} rw\n",
        encoding="utf-8",
    )
    if stale_lock:
        (dropins / "zzzzzz-studio-imu-recalibrate.conf").write_text("[Service]\nExecStart=/bin/true\n", encoding="utf-8")
        lock_dir = tmp / "var/lib/microduck-helper/imu-recalibrate"
        lock_dir.mkdir(parents=True)
        (lock_dir / "manifest.json").write_text(
            json.dumps({"active": True, "override_sha256": hashlib.sha256(b"different").hexdigest()}),
            encoding="utf-8",
        )


class ControlGraphAndLoopTest(unittest.TestCase):
    def test_helper_verbs_and_port_rewriter(self):
        h = load_helper()
        self.assertIn("sync-bus-port", h.VERBS)
        self.assertIn("clear-stale-imu-lock", h.VERBS)
        src = (
            "[Service]\n"
            "ExecStart=/opt/robot/robotd --port /dev/ttyS2 --commissioning\n"
            "DeviceAllow=/dev/ttyS2 rw\n"
        )
        dst = h._rewrite_dropin_port(src, "/dev/ttyCH343USB0")
        self.assertIn("--port /dev/ttyCH343USB0", dst)
        self.assertIn("DeviceAllow=/dev/ttyCH343USB0 rw", dst)

    def test_parity_detects_port_drift_and_stale_imu_lock(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            _make_fake_root(root, toml_port="/dev/ttyCH343USB0", cli_port="/dev/ttyS2", stale_lock=True)
            par = inspect_config_parity(root=root)
            self.assertFalse(par["ok"])
            kinds = {dr["kind"] for dr in par["drifts"]}
            self.assertIn("port_drift", kinds)
            self.assertIn("stale_imu_lock", kinds)

            emap = build_eval_map(parity_root=str(root), state_dir=d)
            codes = {e["code"] for e in emap["detected_errors"]}
            self.assertIn("SYSTEMD_BUS_PORT_DRIFT", codes)
            self.assertIn("STALE_IMU_LOCK", codes)
            self.assertEqual(len(emap["control_graph"]["nodes"]), 5)

    def test_classify_servo_fault_and_robotd_waiting(self):
        e1 = classify_error("Feetech ID 30 Sync Read status error 0x08")
        self.assertEqual(e1["code"], "FEETECH_SERVO_STATUS_FAULT")
        e2 = classify_error("Commissioning · Waiting for servo bus response")
        self.assertEqual(e2["code"], "ROBOTD_STUCK_WAITING")
        e3 = classify_error("IMU200: bus transaction failed: unsupported Qinmo IMU status/reserved byte")
        self.assertEqual(e3["code"], "IMU_PROFILE_REGISTER_MISMATCH")

    def test_passive_and_active_loop_test_and_remediation(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            _make_fake_root(root, toml_port="/dev/ttyCH343USB0", cli_port="/dev/ttyCH343USB0", stale_lock=False)
            ts = 1_000_000.0
            bus_val = {
                "ok": True,
                "mode": "motion",
                "phase": "control",
                "native": {
                    "configured_imu_profile": "qinmo",
                    "imu_mount_verified": True,
                    "joints": [{"name": j, "feedback_fresh": True, "responding": True} for j in [
                        "left_hip_yaw", "left_hip_roll", "left_hip_pitch", "left_knee", "left_ankle",
                        "neck_pitch", "head_pitch", "head_yaw", "head_roll", "mouth",
                        "right_hip_yaw", "right_hip_roll", "right_hip_pitch", "right_knee", "right_ankle",
                    ]],
                },
            }
            fake_robotd = SimpleNamespace(
                addr="/run/robotd.sock",
                present=True,
                starting_since=None,
                hello=SimpleNamespace(value={"daemon_version": "0.15.1"}, at=ts, age=lambda now=None: 0.1),
                bus=SimpleNamespace(value=bus_val, at=ts, age=lambda now=None: 0.1),
                health=SimpleNamespace(value={
                    "battery": {"volts": 8.1},
                    "control_loop": {"achieved_hz": 50.0, "target_hz": 50.0, "missed": 0},
                    "imu": {"ready": True, "consecutive_stale_blocks": 0},
                    "motors": {"max_c": 32.0},
                }, at=ts, age=lambda now=None: 0.1),
                policies=SimpleNamespace(value={"active": "walk"}, at=ts, age=lambda now=None: 0.1),
                state=SimpleNamespace(value={"safety": {"gravity": [0.0, 0.0, -1.0]}}, at=ts, age=lambda now=None: 0.1),
            )
            fake_sensors = SimpleNamespace(
                camera_snapshot=lambda: {"connected": True, "reachable": True},
                tof_snapshot=lambda: {"connected": True, "nearest_mm": 420},
            )
            passive = run_passive_loop_test(
                robotd=fake_robotd, sensors=fake_sensors, parity_root=str(root), state_dir=d
            )
            self.assertEqual(passive["mode"], "passive")
            self.assertEqual(passive["status"], "ok")
            self.assertGreaterEqual(len(passive["checks"]), 5)
            self.assertEqual(passive["checks"][0]["id"], "config_parity")
            self.assertEqual(passive["checks"][0]["status"], "ok")

            class FakeOps:
                def handle(self, args, tok):
                    op = args["op"]
                    if op == "find":
                        joints = [{"id": i, "kind": "servo", "firmware": "3.10"} for i in [10, 11, 12, 13, 14, 20, 21, 22, 23, 24, 30, 31, 32, 33, 34]]
                        joints.append({"id": 200, "kind": "imu", "firmware": "0.2.0"})
                        return {"found": joints}
                    if op == "scan":
                        return {"found": [10, 11, 12, 13, 14, 20, 21, 22, 23, 24, 30, 31, 32, 33, 34, 200], "lost": [0, 1]}
                    if op == "timing":
                        return {"avg_ms": 2.4, "p99_ms": 4.1, "fails": 0}
                    if op == "pulse":
                        return {"ok": True, "id": args["id"], "pos": 2048}
                    return {}

            events = []

            class FakeServo:
                state = "closed"
                sim = False
                ops = FakeOps()

                def snapshot(self):
                    return {"online": 15, "total": 15, "avg_volts": 8.1, "drop_pct": 0.0}

                def op_begin(self, name):
                    events.append(f"begin:{name}")
                    return f"tok-{name}"

                def op_end(self, tok):
                    events.append(f"end:{tok}")

            fake_servo = FakeServo()

            async def take_bus(by):
                fake_servo.state = "open"
                events.append("take")
                return True, None

            async def give_back(why):
                fake_servo.state = "closed"
                events.append("give_back")
                return True, None

            with self.assertRaises(ValueError):
                asyncio.run(run_active_servo_loop_test(servo=fake_servo, confirm_active=False))

            active = asyncio.run(
                run_active_servo_loop_test(
                    robotd=fake_robotd,
                    servo=fake_servo,
                    sensors=fake_sensors,
                    state_dir=d,
                    parity_root=str(root),
                    confirm_active=True,
                    pulse_id=30,
                    take_bus_fn=take_bus,
                    hand_back_fn=give_back,
                )
            )
            self.assertEqual(active["mode"], "active")
            self.assertEqual(active["status"], "ok")
            self.assertIn("take", events)
            self.assertIn("give_back", events)
            check_ids = {c["id"] for c in active["checks"]}
            self.assertIn("active_scan_253", check_ids)
            self.assertIn("bus_rtt_timing", check_ids)
            self.assertIn("actuator_pulse", check_ids)
            self.assertIn("bus_handback", check_ids)

            fake_helper = SimpleNamespace(
                available=lambda: True,
                sync_bus_port=lambda by="": (True, "Synced", {"port": "/dev/ttyCH343USB0"}),
                clear_stale_imu_lock=lambda by="": (True, "Cleared", {"removed": []}),
                robotd_restart=lambda by="": (True, "Restarted", {"restarted": True}),
            )
            # Verify commissioning/ready last_sample.servos is also counted as 15/15 online
            comm_bus = {
                "mode": "commissioning",
                "phase": "ready",
                "imu_mount_verified": False,
                "configured_imu_profile": "legacy",
                "last_sample": {
                    "imu": {"ready": True, "valid": True, "gravity": [0.0, 0.0, -1.0]},
                    "servos": [{"id": i, "temperature_c": 30, "voltage_v": 8.0} for i in range(15)],
                },
            }
            fake_comm_rd = SimpleNamespace(
                addr="/run/robotd.sock", present=True, starting_since=None,
                hello=fake_robotd.hello, bus=SimpleNamespace(value=comm_bus, at=ts, age=lambda now=None: 0.1),
                health=fake_robotd.health, policies=fake_robotd.policies, state=fake_robotd.state,
            )
            comm_passive = run_passive_loop_test(robotd=fake_comm_rd, sensors=fake_sensors, parity_root=str(root), state_dir=d)
            act_chk = next(c for c in comm_passive["checks"] if c["id"] == "actuators_ipc")
            self.assertEqual(act_chk["status"], "ok")
            self.assertIn("15/15", act_chk["summary"])

            self.assertTrue(run_remediation("eval.fix_sync_bus_port", helper_mod=fake_helper)["ok"])
            self.assertTrue(run_remediation("eval.fix_clear_imu_lock", helper_mod=fake_helper)["ok"])
            self.assertTrue(run_remediation("eval.fix_restart_robotd", helper_mod=fake_helper)["ok"])

    def test_agent_toolchain_exposes_loop_and_remediation(self):
        self.assertIn("run_passive_loop_test", TIER0_TOOLS)
        self.assertIn("remediate_control_drift", TIER1_TOOLS)
        tc = AgentToolchain(
            state_dir="/tmp",
            ledger=DecisionLedger("/tmp/test_cg_decisions.tsv"),
            dom_bridge=SimpleNamespace(navigate=lambda r: {}, describe=lambda r=None: {}, act=lambda i, v=None: {}),
        )
        names = {s["function"]["name"] for s in tc.tool_schemas()}
        self.assertIn("run_passive_loop_test", names)
        self.assertIn("remediate_control_drift", names)


if __name__ == "__main__":
    unittest.main()
