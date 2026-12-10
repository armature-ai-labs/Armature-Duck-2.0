import sys
import unittest
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parents[3] / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import studio_mcp  # noqa: E402


class FakeClient:
    def call_tool(self, name, args):
        return {"tool": name, "args": args, "ok": True}


class StudioMcpTests(unittest.TestCase):
    def test_mcp_initialize_list_and_call(self):
        client = FakeClient()
        init_res = studio_mcp.handle_rpc({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}, client)
        self.assertEqual(init_res["id"], 1)
        self.assertEqual(init_res["result"]["serverInfo"]["name"], "armature-studio-mcp")

        list_res = studio_mcp.handle_rpc({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}, client)
        names = [t["name"] for t in list_res["result"]["tools"]]
        self.assertIn("studio_get_eval_map", names)
        self.assertIn("studio_get_error_report", names)
        self.assertIn("studio_prepare_terminal_flash", names)
        self.assertIn("radxa_preflight", names)
        self.assertIn("radxa_bus_scan", names)
        self.assertIn("radxa_servo_pulse", names)
        self.assertIn("radxa_servo_set_id", names)

        call_res = studio_mcp.handle_rpc(
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "studio_get_eval_map", "arguments": {"route": "/eval"}}},
            client,
        )
        self.assertIn("studio_get_eval_map", call_res["result"]["content"][0]["text"])

    def test_radxa_cli_scan_and_collision_swap(self):
        import contextlib
        import radxa_cli  # noqa: E402

        class FakeBus:
            def __init__(self):
                self.ids = {1: 2048, 20: 2010, 200: 0}

            def ping(self, sid):
                return 0 if sid in self.ids else None

            def read_u16(self, sid, addr):
                return self.ids.get(sid)

            def read_u8(self, sid, addr):
                return 74

            def set_id(self, old, new):
                if old not in self.ids:
                    return False
                self.ids[new] = self.ids.pop(old)
                return True

        fake = FakeBus()

        @contextlib.contextmanager
        def fake_factory(port, timeout_ms):
            yield fake

        scan = radxa_cli.cmd_bus_scan("/dev/ttyS2", 0, 253, 15, bus_factory=fake_factory)
        self.assertEqual(scan["data"]["servo_count"], 2)
        self.assertTrue(scan["data"]["imu_200"])

        swap = radxa_cli.cmd_servo_set_id(1, 20, "/dev/ttyS2", bus_factory=fake_factory)
        self.assertTrue(swap["ok"])
        self.assertEqual(swap["data"]["swapped_occupant_to"], 240)
        self.assertIn(20, fake.ids)
        self.assertIn(240, fake.ids)

    def test_mcp_radxa_rejects_bad_host(self):
        real_client = studio_mcp.StudioClient("http://127.0.0.1:18090")
        with self.assertRaises(ValueError):
            real_client.call_tool("radxa_preflight", {"host": "192.168.100.188; rm -rf /"})


if __name__ == "__main__":
    unittest.main(verbosity=2)
