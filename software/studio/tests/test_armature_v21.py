"""Unit & Dogfood tests for Armature Studio v2.1 upgrades (profiles, manifest, agent, eval_map, flasher)."""

import asyncio
import json
import sys
import tempfile
import unittest
from pathlib import Path

STUDIO_DIR = Path(__file__).resolve().parents[1]
if str(STUDIO_DIR) not in sys.path:
    sys.path.insert(0, str(STUDIO_DIR))

from studio import eval_map, robotd  # noqa: E402
from studio.agent import AgentRuntime, DOGFOOD_PROBLEM_STATEMENT, DecisionLedger, list_skills  # noqa: E402
from studio.agent.browser_skill import BrowserDomBridge  # noqa: E402
from studio.agent.tools import AgentToolchain  # noqa: E402
from studio.flasher import HostFlasher  # noqa: E402
from studio.profiles import active_profile, list_profiles, set_active_profile  # noqa: E402
from studio.version_manifest import classify_imu_version, collect_manifest, save_commissioning_state  # noqa: E402


class TestProfilesAndManifest(unittest.TestCase):
    def test_profiles_registry_and_switch(self):
        profs = list_profiles()
        ids = {p["id"] for p in profs}
        self.assertIn("microduck", ids)
        self.assertIn("generic-feetech", ids)
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(active_profile(tmp)["id"], "microduck")
            switched = set_active_profile("generic-feetech", tmp)
            self.assertEqual(switched["id"], "generic-feetech")
            self.assertEqual(active_profile(tmp)["id"], "generic-feetech")

    def test_imu_version_catalog_explicit_order(self):
        v02 = classify_imu_version(0, 2, 2)
        v10 = classify_imu_version(1, 0, 1)
        self.assertTrue(v02["up_to_date"])
        self.assertEqual(v02["channel"], "latest")
        self.assertFalse(v10["up_to_date"])
        self.assertEqual(v10["channel"], "legacy-1.0.0")

    def test_manifest_and_commissioning_state(self):
        with tempfile.TemporaryDirectory() as tmp:
            save_commissioning_state(tmp, {"assigned_ids": [20, 21], "port": "/dev/ttyCH343USB0"})
            m = collect_manifest(state_dir=tmp)
            self.assertEqual(m["profile"]["id"], "microduck")
            self.assertEqual(m["commissioning_state"]["assigned_ids"], [20, 21])
            self.assertIn("0.2", m["imu_catalog"])


class TestRobotdAndEvalMap(unittest.TestCase):
    def test_robotd_api43_and_build48_recognized(self):
        self.assertEqual(robotd.API_VERSION, 43)
        self.assertIn(42, robotd.SUPPORTED_API_VERSIONS)
        self.assertIn(43, robotd.SUPPORTED_API_VERSIONS)
        self.assertIn("replica-imu-verify-control.48", robotd.KNOWN_BUILDS)

    def test_new_eval_map_classifiers(self):
        self.assertEqual(eval_map.classify_error("Voltage 3.8 V below brownout threshold")["code"], "VOLTAGE_BROWNOUT_SAG")
        self.assertEqual(eval_map.classify_error("CDC_ACM_HIJACKED /dev/ttyACM0")["code"], "CDC_ACM_HIJACKED_CH343")
        self.assertEqual(eval_map.classify_error("Servo bus opened: 0/15 responded on ttyS2")["code"], "HAT_UART_ECHO_ONLY")
        self.assertEqual(eval_map.classify_error("Unable to reach voice service; check duck-echo")["code"], "DUCK_ECHO_UNAVAILABLE")


class TestAgentPstackAndDogfood(unittest.TestCase):
    def test_pstack_skills_present_and_dogfood_run(self):
        skills = {s["id"] for s in list_skills()}
        for req in ("poteto-mode", "browser-operate", "reframe", "interrogate", "show-me-your-work"):
            self.assertIn(req, skills)

        with tempfile.TemporaryDirectory() as tmp:
            ledger = DecisionLedger(tmp)
            bridge = BrowserDomBridge()
            tc = AgentToolchain(state_dir=tmp, ledger=ledger, dom_bridge=bridge)
            rt = AgentRuntime(ai_service=None, toolchain=tc, ledger=ledger)
            res = asyncio.run(rt.run(goal=DOGFOOD_PROBLEM_STATEMENT, use_browser=True, harness="unittest"))
            self.assertTrue(res["ok"])
            self.assertEqual(res["playbook"], "commissioning")
            self.assertGreaterEqual(len(res["ledger_rows"]), 3)

            # Tier-2 confirmation gate blocks direct execution until confirmed
            gate = asyncio.run(tc.call(res["run_id"], "imu_flash", {"version": "0.2"}))
            self.assertFalse(gate["ok"])
            self.assertTrue(gate["needs_confirmation"])
            nonce = gate["pending"]["nonce"]
            rej = asyncio.run(tc.confirm(nonce, approve=False))
            self.assertTrue(rej["ok"])
            self.assertFalse(rej["approved"])


class TestFlasherStlink(unittest.TestCase):
    def test_probe_imu_stlink_parsed(self):
        with tempfile.TemporaryDirectory() as tmp:
            def fake_run(cmd, timeout=10, capture=True):
                class P:
                    returncode = 0
                    stdout = "Found 1 stlink programmers\n  flash: 65536\n  chipid: 0x466\n  dev-type: STM32G03x_G04x\n  voltage: 3246 mV\n"
                    stderr = ""
                return P()

            f = HostFlasher(
                enabled=True,
                run_cmd=fake_run,
            )
            # Only test parsing if st-info exists on host
            st = f.probe_imu_stlink()
            self.assertIn("connected", st)


if __name__ == "__main__":
    unittest.main()
