"""Tests for 7-Stage Pipeline Engine, Native pstack Skills, Embedded /mcp Gateway, and Multi-Turn Native Agent."""

import asyncio
import json
import sys
import tempfile
import unittest
from pathlib import Path

STUDIO_ROOT = Path(__file__).resolve().parents[1]
DEPS_ROOT = STUDIO_ROOT / "deps"
REPO_TOOLS = STUDIO_ROOT.parents[1] / "tools"
for _p in (str(DEPS_ROOT), str(STUDIO_ROOT), str(REPO_TOOLS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from studio.agent import list_skills
from studio.agent.pstack_engine import PIPELINE_STAGES, build_context_bundle, evaluate_pipeline
from studio.agent.runtime import _eval_summary_fields


class OrchestratorPipelineTests(unittest.TestCase):
    def test_all_14_pstack_skills_loaded(self):
        skills = {s["id"] for s in list_skills()}
        expected = {
            "poteto-mode", "browser-operate", "reframe", "interrogate", "show-me-your-work",
            "sharpen", "how", "why", "tdd", "correct", "automate-me", "verify", "unslop", "teach",
        }
        self.assertTrue(expected.issubset(skills), f"Missing skills: {expected - skills}")

    def test_evaluate_pipeline_maps_blockers_across_7_stages(self):
        self.assertEqual(len(PIPELINE_STAGES), 7)
        emap = {
            "summary": {"overall_status": "failed"},
            "config_parity": {"ok": False, "drifts": [{"kind": "SYSTEMD_BUS_PORT_DRIFT", "detail": "toml vs systemd"}]},
            "control_graph": {
                "status": "failed",
                "nodes": [
                    {"id": "power_bus", "status": "ok", "summary": "7.9V", "metrics": {"volts": 7.9, "port": "/dev/ttyCH343USB0"}},
                    {"id": "actuators", "status": "warn", "summary": "15/15", "metrics": {"online": 15, "faults": []}},
                    {"id": "imu", "status": "warn", "summary": "Needs mount verify", "metrics": {}},
                    {"id": "rt_loop", "status": "ok", "summary": "50Hz", "metrics": {"hz": 50.0}},
                    {"id": "exteroception", "status": "ok", "summary": "Camera+ToF OK", "metrics": {}},
                ],
            },
            "actuator_evidence_map": {
                "status": "failed",
                "summary": {
                    "seized_or_faulted_ids": [23, 34],
                    "unprotected_unload_ids": [],
                    "offset_saturation_ids": [13, 30],
                    "calib_commit_mismatch_ids": [23, 34],
                },
            },
            "detected_errors": [{"code": "SYSTEMD_BUS_PORT_DRIFT"}],
        }
        st, errs = _eval_summary_fields(emap)
        self.assertEqual(st, "failed")
        self.assertEqual(len(errs), 1)

        pipe = evaluate_pipeline(
            profile={"id": "microduck", "name": "MicroDuck", "voltage": {"brownout_v": 6.5}, "joints": [{} for _ in range(15)]},
            manifest={"suite_version": "2.2.0", "ch343": {"ch343_nodes": ["/dev/ttyCH343USB0"]}},
            eval_map=emap,
        )
        self.assertEqual(pipe["current_stage_id"], "stage_1_os_parity")
        self.assertEqual(pipe["pstack_gates"]["interrogate"], "blocked")
        codes = {b["code"] for b in pipe["blockers"]}
        self.assertIn("SYSTEMD_BUS_PORT_DRIFT", codes)
        self.assertIn("SEIZED_OR_FAULTED_SERVOS", codes)
        self.assertIn("OFFSET_NEAR_SATURATION", codes)
        self.assertIn("CALIB_COMMIT_MISMATCH", codes)

        bundle = build_context_bundle(profile={"id": "microduck"}, manifest={}, eval_map=emap, recent_logs=[])
        self.assertEqual(bundle["schema"], "armature-context/1")
        self.assertEqual(len(bundle["control_graph"]["nodes"]), 5)

    def test_embedded_mcp_and_agent_endpoints_asgi(self):
        from studio.app import build_app
        from studio.auth import Auth
        from studio.log import setup
        from studio.robotd import Robotd
        import studio_mcp

        async def asgi_call(app, method, path, body=b"", headers=None):
            raw_path, _, q = path.partition("?")
            hdrs = [(b"host", b"127.0.0.1:18090"), (b"origin", b"http://127.0.0.1:18090")]
            for k, v in (headers or {}).items():
                hdrs.append((k.lower().encode(), v.encode()))
            scope = {
                "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
                "method": method, "path": raw_path, "raw_path": raw_path.encode(),
                "query_string": q.encode(), "headers": hdrs,
                "client": ("127.0.0.1", 55002), "server": ("127.0.0.1", 18090),
            }
            sent = False
            status, out = 500, []

            async def receive():
                nonlocal sent
                if not sent:
                    sent = True
                    return {"type": "http.request", "body": body, "more_body": False}
                return {"type": "http.disconnect"}

            async def send(msg):
                nonlocal status
                if msg["type"] == "http.response.start":
                    status = msg["status"]
                elif msg["type"] == "http.response.body":
                    out.append(msg.get("body", b""))

            await app(scope, receive, send)
            raw = b"".join(out).decode("utf-8")
            try:
                return status, json.loads(raw)
            except ValueError:
                return status, raw

        with tempfile.TemporaryDirectory() as tmp:
            tpath = Path(tmp)
            log = setup(str(tpath / "logs"))
            auth = Auth(str(tpath / "state"), log)
            rd = Robotd("none", "none", log)
            app = build_app(
                auth=auth,
                robotd=rd,
                log=log,
                web_dir=STUDIO_ROOT / "web",
                duck={"id": "test", "label": "Test Duck"},
                state_dir=str(tpath / "state"),
                dev_autologin=True,
            )

            async def exercise():
                s, sess = await asgi_call(app, "GET", "/api/session")
                self.assertEqual(s, 200)
                csrf = sess["csrf"]

                s, wk = await asgi_call(app, "GET", "/.well-known/armature-dom.json")
                self.assertEqual(s, 200)
                self.assertEqual(wk["endpoints"]["mcp"], "/mcp")
                self.assertEqual(wk["endpoints"]["ask"], "/api/agent/ask")

                s, pipe = await asgi_call(app, "GET", "/api/agent/pipeline?route=/eval")
                self.assertEqual(s, 200)
                self.assertEqual(len(pipe["data"]["stages"]), 7)

                s, ctx = await asgi_call(app, "GET", "/api/agent/context?route=/eval")
                self.assertEqual(s, 200)
                self.assertEqual(ctx["data"]["schema"], "armature-context/1")

                s, ask = await asgi_call(
                    app,
                    "POST",
                    "/api/agent/ask",
                    body=json.dumps({"message": "Diagnose active pipeline blocker"}).encode(),
                    headers={"x-csrf": csrf, "content-type": "application/json"},
                )
                self.assertEqual(s, 200)
                self.assertTrue(ask["ok"])
                self.assertIn("Pipeline Stage", ask["data"]["reply"])
                self.assertTrue(ask["data"]["session_id"])

                # Test native /mcp JSON-RPC endpoint
                s, mcp_init = await asgi_call(
                    app, "POST", "/mcp",
                    body=json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize"}).encode(),
                    headers={"content-type": "application/json"},
                )
                self.assertEqual(s, 200)
                self.assertEqual(mcp_init["result"]["serverInfo"]["name"], "armature-studio-native-mcp")

                s, mcp_tools = await asgi_call(
                    app, "POST", "/mcp",
                    body=json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}).encode(),
                    headers={"content-type": "application/json"},
                )
                self.assertEqual(s, 200)
                tnames = {t["name"] for t in mcp_tools["result"]["tools"]}
                self.assertIn("studio_ask_native_agent", tnames)
                self.assertIn("studio_get_context_bundle", tnames)
                self.assertIn("studio_get_pipeline_status", tnames)

                s, mcp_ask = await asgi_call(
                    app, "POST", "/mcp",
                    body=json.dumps({
                        "jsonrpc": "2.0", "id": 3, "method": "tools/call",
                        "params": {"name": "studio_ask_native_agent", "arguments": {"message": "Audit pipeline"}},
                    }).encode(),
                    headers={"content-type": "application/json"},
                )
                self.assertEqual(s, 200)
                parsed_reply = json.loads(mcp_ask["result"]["content"][0]["text"])
                self.assertTrue(parsed_reply["ok"])
                self.assertIn("Pipeline Stage", parsed_reply["reply"])

                s, mcp_res = await asgi_call(
                    app, "POST", "/mcp",
                    body=json.dumps({
                        "jsonrpc": "2.0", "id": 4, "method": "resources/read",
                        "params": {"uri": "armature://pipeline/status"},
                    }).encode(),
                    headers={"content-type": "application/json"},
                )
                self.assertEqual(s, 200)
                res_json = json.loads(mcp_res["result"]["contents"][0]["text"])
                self.assertEqual(len(res_json["stages"]), 7)

            asyncio.run(exercise())

        # Check tools/studio_mcp.py parity
        proxy_names = {t["name"] for t in studio_mcp.TOOLS}
        self.assertIn("studio_ask_native_agent", proxy_names)
        self.assertIn("studio_get_context_bundle", proxy_names)
        self.assertIn("studio_get_pipeline_status", proxy_names)


if __name__ == "__main__":
    unittest.main()
