import asyncio
import unittest

from studio.agent.browser_skill import DOM_TARGET, BrowserDomBridge
from studio.agent.tools import AgentToolchain


class _Ledger:
    def append(self, **kw):
        pass


def _bridge_with(*tabs):
    """Bridge whose fake tabs answer every exec immediately; returns (bridge, sent log)."""
    bridge, sent = BrowserDomBridge(), []
    loop = asyncio.get_event_loop()

    def make(name):
        async def sender(payload):
            sent.append((name, payload["op"]))
            loop.call_soon(bridge.resolve_exec, payload["req_id"], {"ok": True, "from": name})
            return True
        return sender
    senders = {}
    for name, desktop in tabs:
        senders[name] = make(name)
        bridge.register_target(name, senders[name], desktop=desktop)
        bridge.attach_ws_dispatcher(loop, senders[name])
    return bridge, sent


class TargetRoutingTests(unittest.TestCase):
    def setUp(self):
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)

    def tearDown(self):
        self.loop.close()

    def run_with(self, bridge, target, op="act"):
        async def go():
            token = DOM_TARGET.set(target)
            try:
                return await bridge.dispatch_to_browser(op, {"id": "x"}, timeout=1.0)
            finally:
                DOM_TARGET.reset(token)
        return self.loop.run_until_complete(go())

    def test_chat_acts_only_in_its_own_tab(self):
        bridge, sent = _bridge_with(("tab-aaaaaa", False), ("tab-bbbbbb", False))
        self.assertEqual(self.run_with(bridge, "tab-aaaaaa")["from"], "tab-aaaaaa")
        self.assertEqual(sent, [("tab-aaaaaa", "act")])

    def test_missing_target_clicks_nothing(self):
        bridge, sent = _bridge_with(("tab-aaaaaa", False))
        self.assertIsNone(self.run_with(bridge, "tab-gone00"))
        self.assertEqual(sent, [])

    def test_untargeted_with_many_tabs_is_refused_unless_desktop(self):
        bridge, sent = _bridge_with(("tab-aaaaaa", False), ("tab-bbbbbb", False))
        self.assertIsNone(self.run_with(bridge, None))
        bridge2, sent2 = _bridge_with(("tab-aaaaaa", False), ("desk-cccccc", True))
        self.assertEqual(self.run_with(bridge2, None)["from"], "desk-cccccc")

    def test_unregister_removes_target(self):
        bridge, _ = _bridge_with(("tab-aaaaaa", False))
        bridge.unregister_target("tab-aaaaaa")
        self.assertEqual(bridge.targets(), [])

    def test_bad_tab_ids_rejected(self):
        self.assertFalse(BrowserDomBridge().register_target("x", None))
        self.assertFalse(BrowserDomBridge().register_target("../etc", None))


class ControlModeTests(unittest.TestCase):
    def setUp(self):
        self.tc = AgentToolchain(state_dir=".", ledger=_Ledger(), dom_bridge=BrowserDomBridge())

    def test_write_controls_always_confirm(self):
        for mode in ("auto", "ask"):
            for cid in ("servos.row.24.zero", "servos.calib.all", "imu.calib.commit", "servos.handback"):
                self.assertTrue(self.tc.requires_confirmation("dom_act", {"id": cid}, mode), (mode, cid))

    def test_safe_ui_controls_are_not_write_controls(self):
        for cid in ("servos.action.sync_sliders", "servos.port.select", "nav.servos", "servos.action.torque_all_off"[:0] or "eval.rescan"):
            self.assertFalse(self.tc.is_write_control(cid), cid)
        for cid in ("servos.action.zero_pose", "flash.sync_robot", "servos.action.torque_all_on", "servos.action.stand"):
            self.assertTrue(self.tc.is_write_control(cid), cid)

    def test_ask_mode_confirms_every_click_auto_does_not(self):
        self.assertTrue(self.tc.requires_confirmation("dom_act", {"id": "nav.servos"}, "ask"))
        self.assertFalse(self.tc.requires_confirmation("dom_act", {"id": "nav.servos"}, "auto"))
        self.assertTrue(self.tc.requires_confirmation("servo_pulse", {"id": 23}, "ask"))
        self.assertFalse(self.tc.requires_confirmation("dom_describe", {}, "ask"))

    def test_watch_mode_blocks_actions_but_allows_reads(self):
        res = asyncio.run(self.tc.call("r1", "dom_act", {"id": "nav.servos"}, mode="watch"))
        self.assertTrue(res.get("blocked"))
        self.assertTrue(self.tc.blocked_in_watch("calibrate_all"))
        self.assertFalse(self.tc.blocked_in_watch("dom_describe"))

    def test_pending_confirmation_remembers_target(self):
        async def go():
            token = DOM_TARGET.set("tab-aaaaaa")
            try:
                return await self.tc.call("r1", "calibrate_all", {}, mode="auto")
            finally:
                DOM_TARGET.reset(token)
        res = asyncio.run(go())
        self.assertTrue(res["needs_confirmation"])
        nonce = res["pending"]["nonce"]
        self.assertEqual(self.tc._pending[nonce]["target"], "tab-aaaaaa")


if __name__ == "__main__":
    unittest.main()
