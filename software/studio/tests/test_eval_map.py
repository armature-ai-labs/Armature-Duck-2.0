import asyncio
import json
import sys
import tempfile
import time
import unittest
from pathlib import Path

STUDIO_ROOT = Path(__file__).resolve().parents[1]
DEPS_ROOT = STUDIO_ROOT / "deps"
for _p in (str(DEPS_ROOT), str(STUDIO_ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from studio.eval_map import build_agent_report, build_eval_map, classify_error
from studio.flasher import CmdResult, HostFlasher


class EvalMapTests(unittest.TestCase):
    def test_classify_known_failure_signatures(self):
        c1 = classify_error("Raw image write failed: dd: /dev/rdisk4: Operation not permitted (1)")
        self.assertEqual(c1["code"], "MACOS_TCC_EPERM_RAW_DISK")
        self.assertEqual(c1["pipeline"], "flash")
        self.assertEqual(c1["stage"], "raw_write")
        self.assertTrue(any(a["id"] == "flash.terminal_handoff" for a in c1["actions"]))

        c2 = classify_error("debugfs: Permission denied while trying to open /dev/disk4s1")
        self.assertEqual(c2["code"], "MACOS_DEBUGFS_EACCES")

        c3 = classify_error("/run/robotd.sock missing (controller daemon not running)")
        self.assertEqual(c3["code"], "ROBOTD_SOCKET_MISSING")
        self.assertEqual(c3["pipeline"], "robotd")

        c4 = classify_error("HTTPS certificate unusable; starting in HTTP-only mode | phone-tls")
        self.assertEqual(c4["code"], "PHONE_TLS_CERT_UNUSABLE")
        self.assertEqual(c4["pipeline"], "network")
        self.assertTrue(any(a["id"] == "robot.tweak_handoff" for a in c4["actions"]))

        c5 = classify_error("robotd build replica-imu-verify-control.48 has not been verified with this Studio version")
        self.assertEqual(c5["code"], "ROBOTD_API_OR_BUILD_NOTICE")
        self.assertEqual(c5["pipeline"], "robotd")

        self.assertEqual(classify_error("Kernel console flood (missing quiet loglevel=3)")["code"], "KERNEL_CONSOLE_FLOOD")
        self.assertEqual(classify_error("Missing cross-platform ARMATURE (FAT16) provisioning partition")["code"], "MISSING_ARMATURE_PARTITION")
        self.assertEqual(classify_error("No NetworkManager Wi-Fi profiles saved on card")["code"], "NO_WIFI_PROFILE_SAVED")
        self.assertEqual(classify_error("VoskAPI:Model(): Folder '/opt/microduck/resources/models/vosk-model-small-cn-0.22' does not contain model files")["code"], "VOSK_MODEL_MISSING")

    def test_eval_map_and_agent_http_endpoints_and_terminal_handoff(self):
        from studio.app import build_app
        from studio.auth import Auth
        from studio.log import setup
        from studio.robotd import Robotd

        async def asgi_call(app, method, path, body=b"", headers=None):
            q = ""
            raw_path = path
            if "?" in path:
                raw_path, q = path.split("?", 1)
            hdrs = [(b"host", b"127.0.0.1:18090"), (b"origin", b"http://127.0.0.1:18090")]
            for k, v in (headers or {}).items():
                hdrs.append((k.lower().encode(), v.encode()))
            scope = {
                "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
                "method": method, "path": raw_path, "raw_path": raw_path.encode(),
                "query_string": q.encode(), "headers": hdrs,
                "client": ("127.0.0.1", 55001), "server": ("127.0.0.1", 18090),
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
            img = tpath / "microduck-armature-v2.0.img"
            img.write_bytes(b"\x00" * 4096)

            osa_calls = []

            def fake_run(args, timeout=10):
                if args[:3] == ["diskutil", "list", "-plist"]:
                    plist = (
                        b'<?xml version="1.0" encoding="UTF-8"?><plist version="1.0"><dict>'
                        b'<key>WholeDisks</key><array><string>disk4</string></array>'
                        b'<key>AllDisksAndPartitions</key><array><dict><key>DeviceIdentifier</key><string>disk4</string>'
                        b'<key>Size</key><integer>64000000000</integer><key>Partitions</key><array></array>'
                        b'</dict></array></dict></plist>'
                    )
                    return CmdResult(0, plist.decode("utf-8"), "")
                if args[:3] == ["diskutil", "info", "-plist"]:
                    plist = (
                        b'<?xml version="1.0" encoding="UTF-8"?><plist version="1.0"><dict>'
                        b'<key>DeviceIdentifier</key><string>disk4</string><key>Internal</key><false/>'
                        b'<key>BusProtocol</key><string>USB</string><key>MediaName</key><string>STORAGE DEVICE</string>'
                        b'<key>TotalSize</key><integer>64000000000</integer></dict></plist>'
                    )
                    return CmdResult(0, plist.decode("utf-8"), "")
                if args[:1] == ["osascript"]:
                    osa_calls.append(args)
                    if any("Terminal" in str(a) for a in args):
                        return CmdResult(0, "", "")
                    return CmdResult(1, "", "0:125: execution error: dd: /dev/rdisk4: Operation not permitted (1)")
                return CmdResult(0, "", "")

            flasher = HostFlasher(enabled=True, platform_name="darwin", workspace_dirs=[tpath], run_cmd=fake_run)
            job = flasher.start_flash(
                disk_id="disk4",
                image_path=str(img),
                provision={"wifi_ssid": "LabWiFi", "wifi_psk": "super-secret-pass", "password_auth": True},
                verify_sha256=False,
            )
            for _ in range(30):
                st = flasher.job_status(job["job_id"])
                if st and st["done"]:
                    break
                time.sleep(0.05)
            st = flasher.job_status(job["job_id"])
            self.assertEqual(st["phase"], "blocked_macos_tcc")
            self.assertEqual(st["error_code"], "MACOS_TCC_EPERM_RAW_DISK")

            app = build_app(
                auth=auth, robotd=rd, log=log, web_dir=STUDIO_ROOT / "web",
                duck={"id": "host", "label": "Host Flasher"},
                state_dir=str(tpath / "state"), dev_autologin=True, flasher=flasher,
            )

            async def exercise():
                s, sess = await asgi_call(app, "GET", "/api/session")
                self.assertEqual(s, 200)
                csrf = sess["csrf"]

                s, emap_res = await asgi_call(app, "GET", "/api/eval-map?route=/flash")
                self.assertEqual(s, 200)
                emap = emap_res["data"]
                self.assertEqual(emap["summary"]["overall_status"], "failed")
                self.assertTrue(any(e["code"] == "MACOS_TCC_EPERM_RAW_DISK" for e in emap["detected_errors"]))

                s, md = await asgi_call(app, "GET", "/api/agent/report?format=markdown")
                self.assertEqual(s, 200)
                self.assertIn("MACOS_TCC_EPERM_RAW_DISK", md)
                self.assertNotIn("super-secret-pass", md)

                # CSRF required for act
                s, _ = await asgi_call(app, "POST", "/api/agent/act", json.dumps({"action": "eval.rescan"}).encode())
                self.assertEqual(s, 403)

                s, bad_act = await asgi_call(
                    app, "POST", "/api/agent/act",
                    json.dumps({"action": "rm_rf"}).encode(),
                    {"x-csrf": csrf},
                )
                self.assertEqual(s, 400)
                self.assertFalse(bad_act["ok"])

                s, handoff = await asgi_call(
                    app, "POST", "/api/flash/terminal-handoff",
                    json.dumps({"job_id": job["job_id"]}).encode(),
                    {"x-csrf": csrf},
                )
                self.assertEqual(s, 200)
                self.assertTrue(handoff["data"]["launched"])
                self.assertTrue(any("Terminal" in str(c) for c in osa_calls))

            asyncio.run(exercise())


if __name__ == "__main__":
    unittest.main(verbosity=2)
