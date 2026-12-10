"""Unit tests for [bus].feetech_calibration IMU profile support, robotd-restart, and agent tool."""

import unittest

from studio.agent.tools import TIER1_TOOLS, AgentToolchain
from studio.agent.ledger import DecisionLedger
from tests.test_helper_bus import load_helper


class FakeDomBridge:
    def navigate(self, route):
        return {"ok": True, "route": route}

    def describe(self, route=None):
        return {"ok": True}

    def act(self, aid, value=None):
        return {"ok": True}


class SmartRecoveryTest(unittest.TestCase):
    def test_robotd_restart_verb_registered(self):
        h = load_helper()
        self.assertIn("robotd-restart", h.VERBS)

    def test_imu_profile_config_accepts_bus_nested_feetech_calibration(self):
        h = load_helper()
        raw = (
            b'["bus"]\n'
            b'"imu_protocol" = "auto"\n'
            b'"port" = "/dev/ttyCH343USB0"\n'
            b'"protocol" = "feetech"\n'
            b'"feetech_calibration" = "/etc/robot/feetech-ft5/hd1910-calibration.toml"\n'
        )
        patched = h.imu_profile_text(raw, "qinmo")
        self.assertIn(b'imu_profile = "qinmo"', patched)
        self.assertIn(b'imu_protocol = "feetech"', patched)

    def test_agent_toolchain_exposes_robotd_restart(self):
        self.assertIn("robotd_restart", TIER1_TOOLS)
        tc = AgentToolchain(
            state_dir="/tmp",
            ledger=DecisionLedger("/tmp/test_decisions.tsv"),
            dom_bridge=FakeDomBridge(),
        )
        names = {s["function"]["name"] for s in tc.tool_schemas()}
        self.assertIn("robotd_restart", names)


if __name__ == "__main__":
    unittest.main()
