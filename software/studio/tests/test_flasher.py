"""Unit tests for HostFlasher disk discovery, reader media warnings, card diagnostics, and HTTP endpoints."""
from __future__ import annotations

import asyncio
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

STUDIO_ROOT = Path(__file__).resolve().parents[1]
DEPS_ROOT = STUDIO_ROOT / "deps"
for _p in (str(DEPS_ROOT), str(STUDIO_ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from studio.flasher import (  # noqa: E402
    CmdResult,
    HostFlasher,
    diagnose_card_artifacts,
    parse_darwin_disk_plist,
    parse_ioreg_usb_readers,
)


DARWIN_LIST_PLIST = b"""<?xml version="1.0" encoding="UTF-8"?>
<plist version="1.0">
<dict>
  <key>AllDisksAndPartitions</key>
  <array>
    <dict>
      <key>DeviceIdentifier</key><string>disk4</string>
      <key>Size</key><integer>31914983424</integer>
      <key>Partitions</key>
      <array>
        <dict>
          <key>DeviceIdentifier</key><string>disk4s1</string>
          <key>Content</key><string>0FC63DAF-8483-4772-8E79-3D69D8477DE4</string>
          <key>Size</key><integer>3000000000</integer>
        </dict>
        <dict>
          <key>DeviceIdentifier</key><string>disk4s2</string>
          <key>VolumeName</key><string>ARMATURE</string>
          <key>Content</key><string>Microsoft Basic Data</string>
          <key>Size</key><integer>4194304</integer>
          <key>MountPoint</key><string>/Volumes/ARMATURE</string>
        </dict>
      </array>
    </dict>
  </array>
  <key>WholeDisks</key>
  <array><string>disk4</string><string>disk0</string></array>
</dict>
</plist>
"""

DARWIN_INFO_DISK4 = b"""<?xml version="1.0" encoding="UTF-8"?>
<plist version="1.0">
<dict>
  <key>DeviceIdentifier</key><string>disk4</string>
  <key>Internal</key><false/>
  <key>BusProtocol</key><string>USB</string>
  <key>MediaName</key><string>STORAGE DEVICE</string>
  <key>TotalSize</key><integer>31914983424</integer>
  <key>RemovableMedia</key><true/>
  <key>Ejectable</key><true/>
</dict>
</plist>
"""

DARWIN_INFO_DISK0 = b"""<?xml version="1.0" encoding="UTF-8"?>
<plist version="1.0">
<dict>
  <key>DeviceIdentifier</key><string>disk0</string>
  <key>Internal</key><true/>
  <key>BusProtocol</key><string>Apple Fabric</string>
  <key>MediaName</key><string>APPLE SSD</string>
</dict>
</plist>
"""

IOREG_NO_MEDIA = """
+-o IOBlockStorageDriver  <class IOBlockStorageDriver, id 0x1000012a8, registered>
    {
      "Device Characteristics" = {"Vendor Name"="Generic","Product Name"="STORAGE DEVICE","Product Revision Level"="1532"}
      "Statistics" = {"Operations (Read)"=11,"Bytes (Read)"=38400}
    }
"""


class FlasherUnitTests(unittest.TestCase):
    def test_parses_darwin_external_disks_and_excludes_internal(self):
        disks = parse_darwin_disk_plist(
            DARWIN_LIST_PLIST,
            {"disk4": DARWIN_INFO_DISK4, "disk0": DARWIN_INFO_DISK0},
        )
        self.assertEqual(len(disks), 1)
        d = disks[0]
        self.assertEqual(d["id"], "disk4")
        self.assertEqual(d["raw_device"], "/dev/rdisk4")
        self.assertTrue(d["has_armature"])
        self.assertEqual(len(d["partitions"]), 2)

    def test_ioreg_empty_usb_reader_is_surfaced(self):
        readers = parse_ioreg_usb_readers(IOREG_NO_MEDIA)
        self.assertEqual(len(readers), 1)
        self.assertEqual(readers[0]["status"], "ejected_or_no_media")
        self.assertIn("Generic STORAGE DEVICE", readers[0]["name"])
        self.assertEqual(readers[0]["read_ops"], 11)
        self.assertIn("Reseat", readers[0]["hint"])

    def test_diagnose_identifies_boot_ttyfiq0_and_ssh_lockout(self):
        findings = diagnose_card_artifacts(
            partitions=[{"id": "disk4s1", "label": "", "content": "Linux"}],
            sshd_conf="PasswordAuthentication no\nPermitRootLogin no\n",
            authorized_keys_count=0,
            extlinux_conf="append root=UUID=123 console=tty1\n",
            ttyfiq0_active=True,
            current_release="releases/2026.11.25",
            nm_profiles=[],
        )
        titles = [f["title"] for f in findings]
        self.assertTrue(any("ttyFIQ0" in t for t in titles))
        self.assertTrue(any("quiet loglevel=3" in t for t in titles))
        self.assertTrue(any("SSH locked out" in t for t in titles))
        self.assertTrue(any("ARMATURE" in t for t in titles))

    def test_provision_payload_validation_and_ssh_key_scan(self):
        with tempfile.TemporaryDirectory() as tmp:
            ssh_dir = Path(tmp) / ".ssh"
            ssh_dir.mkdir()
            key_line = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIUnitFlashTest flash@host"
            (ssh_dir / "id_ed25519.pub").write_text(key_line + "\n", encoding="utf-8")

            flasher = HostFlasher(enabled=True, ssh_dir=ssh_dir, platform_name="darwin", run_cmd=lambda *a, **kw: CmdResult())
            keys = flasher.list_ssh_keys()
            self.assertEqual(len(keys), 1)
            self.assertEqual(keys[0]["public_key"], key_line)

            doc = flasher.build_provision_payload({
                "hostname": "Duck-C4EF",
                "ssh_public_keys": [key_line],
                "password_auth": True,
                "wifi_ssid": "MyWiFi",
                "wifi_psk": "pass1234",
            })
            self.assertEqual(doc["hostname"], "duck-c4ef")
            self.assertTrue(doc["ssh"]["password_auth"])
            self.assertEqual(doc["wifi"]["ssid"], "MyWiFi")
            with self.assertRaises(ValueError):
                flasher.build_provision_payload({"hostname": "bad host!"})

    def test_rejects_internal_or_missing_disk_on_start(self):
        def fake_run(args, timeout=10):
            if args[:3] == ["diskutil", "list", "-plist"]:
                return CmdResult(0, DARWIN_LIST_PLIST.decode("utf-8"), "")
            if args[:3] == ["diskutil", "info", "-plist"]:
                dev = args[3]
                raw = DARWIN_INFO_DISK0 if dev == "disk0" else DARWIN_INFO_DISK4
                return CmdResult(0, raw.decode("utf-8"), "")
            return CmdResult(0, "", "")

        flasher = HostFlasher(enabled=True, platform_name="darwin", run_cmd=fake_run)
        with tempfile.NamedTemporaryFile(suffix=".img") as img:
            with self.assertRaises(ValueError):
                flasher.start_flash(disk_id="disk0", image_path=img.name, provision={})

    def test_http_flash_routes_guard_and_serve(self):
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
                "client": ("127.0.0.1", 55000), "server": ("127.0.0.1", 18090),
            }
            sent_body = False
            status, out = 500, []

            async def receive():
                nonlocal sent_body
                if not sent_body:
                    sent_body = True
                    return {"type": "http.request", "body": body, "more_body": False}
                return {"type": "http.disconnect"}

            async def send(msg):
                nonlocal status
                if msg["type"] == "http.response.start":
                    status = msg["status"]
                elif msg["type"] == "http.response.body":
                    out.append(msg.get("body", b""))

            await app(scope, receive, send)
            return status, json.loads(b"".join(out).decode("utf-8"))

        with tempfile.TemporaryDirectory() as tmp:
            tpath = Path(tmp)
            web_dir = STUDIO_ROOT / "web"
            log = setup(str(tpath / "logs"))
            auth = Auth(str(tpath / "state"), log)
            rd = Robotd("none", "none", log)

            def fake_run(args, timeout=10):
                if args[:3] == ["diskutil", "list", "-plist"]:
                    return CmdResult(0, DARWIN_LIST_PLIST.decode("utf-8"), "")
                if args[:3] == ["diskutil", "info", "-plist"]:
                    dev = args[3]
                    raw = DARWIN_INFO_DISK0 if dev == "disk0" else DARWIN_INFO_DISK4
                    return CmdResult(0, raw.decode("utf-8"), "")
                if args[:1] == ["ioreg"]:
                    return CmdResult(0, IOREG_NO_MEDIA, "")
                return CmdResult(0, "", "")

            flasher = HostFlasher(enabled=True, platform_name="darwin", ssh_dir=tpath / ".ssh", run_cmd=fake_run)
            app = build_app(
                auth=auth, robotd=rd, log=log, web_dir=web_dir,
                duck={"id": "host", "label": "Host Flasher"},
                state_dir=str(tpath / "state"), dev_autologin=True, flasher=flasher,
            )

            async def exercise():
                s, sess = await asgi_call(app, "GET", "/api/session")
                self.assertEqual(s, 200)
                self.assertTrue(sess["flasher_enabled"])
                csrf = sess["csrf"]
                s, info = await asgi_call(app, "GET", "/api/flash/info")
                self.assertEqual(s, 200)
                self.assertEqual(len(info["data"]["disks"]), 1)
                self.assertEqual(info["data"]["readers"][0]["status"], "ejected_or_no_media")
                s, _ = await asgi_call(app, "POST", "/api/flash/inspect", json.dumps({"disk_id": "disk4"}).encode())
                self.assertEqual(s, 403)
                s, ok = await asgi_call(
                    app, "POST", "/api/flash/inspect",
                    json.dumps({"disk_id": "disk4", "elevate": False}).encode(),
                    {"x-csrf": csrf},
                )
                self.assertEqual(s, 200)
                self.assertTrue(ok["ok"])

            asyncio.run(exercise())

    def test_inspect_darwin_elevated_fallback_parses_sections(self):
        batched = "\n".join([
            "===ARM_SEC:hostname===",
            "duck-57f3",
            "===ARM_SEC:sshd_conf===",
            "PasswordAuthentication no",
            "===ARM_SEC:extlinux===",
            "append root=UUID=123 console=tty1",
            "===ARM_SEC:firstboot_log===",
            "debugfs 1.47.4 (6-Mar-2025)",
            "/var/log/microduck-firstboot.log: File not found by ext2_lookup",
            "===ARM_SEC:authorized_keys===",
            "",
            "===ARM_SEC:fiq_wants===",
            "Inode: 3845   Type: symlink",
            "===ARM_SEC:fiq_mask===",
            "/etc/systemd/system/serial-getty@ttyFIQ0.service: File not found by ext2_lookup",
            "===ARM_SEC:current_link===",
            'Fast link dest: "releases/2026.11.25"',
            "===ARM_SEC:nm_ls===",
            "  123 40755 (2) 0 0 4096 .",
        ])

        def fake_run(args, timeout=10):
            if args[:3] == ["diskutil", "list", "-plist"]:
                return CmdResult(0, DARWIN_LIST_PLIST.decode("utf-8"), "")
            if args[:3] == ["diskutil", "info", "-plist"]:
                dev = args[3]
                raw = DARWIN_INFO_DISK0 if dev == "disk0" else DARWIN_INFO_DISK4
                return CmdResult(0, raw.decode("utf-8"), "")
            if args[:1] == ["ioreg"]:
                return CmdResult(0, "", "")
            if Path(args[0]).name == "debugfs":
                return CmdResult(0, "", "debugfs: Permission denied while trying to open /dev/disk4s1")
            if args[0] == "osascript":
                return CmdResult(0, batched, "")
            return CmdResult(0, "", "")

        flasher = HostFlasher(enabled=True, platform_name="darwin", run_cmd=fake_run)
        report = flasher.inspect_card("disk4", elevate=True)
        self.assertIsNone(report["debugfs_error"])
        self.assertEqual(report["hostname"], "duck-57f3")
        self.assertEqual(report["current_release"], "releases/2026.11.25")
        titles = [f["title"] for f in report["diagnosis"]]
        self.assertTrue(any("ttyFIQ0" in t for t in titles))
        self.assertTrue(any("SSH locked out" in t for t in titles))

    def test_fetch_image_rejects_untrusted_host(self):
        flasher = HostFlasher(enabled=True, platform_name="darwin")
        with self.assertRaises(ValueError):
            flasher.start_fetch_image(url="http://evil.example.com/bad.img.xz")
        with self.assertRaises(ValueError):
            flasher.start_fetch_image(url="https://evil.example.com/bad.img.xz")

    def test_robot_tweak_handoff_validates_target_and_watches_status(self):
        osa_calls = []

        def fake_run(args, timeout=10):
            osa_calls.append(args)
            return CmdResult(0, "", "")

        flasher = HostFlasher(enabled=True, platform_name="darwin", run_cmd=fake_run)
        with self.assertRaises(ValueError):
            flasher.launch_robot_tweak_handoff(target="radxa@bad host!;rm -rf /")

        res = flasher.launch_robot_tweak_handoff(target="radxa@duck-c4ef.local")
        self.assertTrue(res["launched"])
        self.assertEqual(res["target"], "radxa@duck-c4ef.local")
        self.assertTrue(any("osascript" == c[0] for c in osa_calls))
        sh_text = Path(res["command"]).read_text(encoding="utf-8")
        self.assertIn("microduck-helper phone-tls", sh_text)
        self.assertIn("systemctl restart microduck-studio", sh_text)

        Path(res["status_file"]).write_text(json.dumps({"ok": True, "https_ok": True}), encoding="utf-8")
        import time
        for _ in range(30):
            st = flasher.tweak_status(res["tweak_id"])
            if st and st["phase"] == "done":
                break
            time.sleep(0.05)
        st = flasher.tweak_status(res["tweak_id"])
        self.assertEqual(st["phase"], "done")
        self.assertTrue(st["https_ok"])
        try:
            Path(res["command"]).unlink()
        except OSError:
            pass

    def test_rebuild_image_runs_patcher_and_refreshes_artifacts(self):
        with tempfile.TemporaryDirectory() as tmp:
            tpath = Path(tmp)
            ws = tpath / "ws"
            repo = ws / "repo"
            studio_dir = repo / "software" / "studio"
            img_dir = repo / "software" / "image"
            fw_dir = ws / "firmware-repo"
            studio_dir.mkdir(parents=True)
            img_dir.mkdir(parents=True)
            fw_dir.mkdir(parents=True)
            patch_script = img_dir / "patch-armature-image.py"
            patch_script.write_text("#!/usr/bin/env python3\n", encoding="utf-8")
            base_img = ws / "base.img"
            base_img.write_bytes(b"BASE")
            out_xz = ws / "microduck-armature-v2.0.img.xz"
            tar_out = ws / "armature-studio-v2.0-update.tar.gz"
            cmds = []

            def fake_run(args, timeout=10):
                cmds.append(args)
                if len(args) >= 2 and str(patch_script) in args[1]:
                    out_xz.write_bytes(b"XZ_IMAGE_DATA")
                    return CmdResult(0, "Patched ok", "")
                if args[0] == "tar":
                    tar_out.write_bytes(b"TAR_DATA")
                    return CmdResult(0, "", "")
                return CmdResult(0, "", "")

            flasher = HostFlasher(enabled=True, workspace_dirs=[ws], platform_name="darwin", run_cmd=fake_run)
            flasher.discover_build_env = lambda: {
                "can_rebuild": True,
                "patch_script": str(patch_script),
                "base_img": str(base_img),
                "vosk_zip": "",
                "output_xz": str(out_xz),
                "studio_dir": str(studio_dir),
                "workspace_root": str(ws),
            }
            job = flasher.start_rebuild_image(refresh_ota=True)
            import time
            for _ in range(40):
                st = flasher.rebuild_status(job["rebuild_id"])
                if st and st["phase"] in ("done", "failed"):
                    break
                time.sleep(0.05)
            st = flasher.rebuild_status(job["rebuild_id"])
            self.assertEqual(st["phase"], "done")
            self.assertTrue(out_xz.is_file())
            self.assertTrue((ws / "firmware-repo" / "SHA256SUMS").is_file())
            sums = (ws / "firmware-repo" / "SHA256SUMS").read_text(encoding="utf-8")
            self.assertIn("microduck-armature-v2.0.img.xz", sums)
            self.assertIn("armature-studio-v2.0-update.tar.gz", sums)


if __name__ == "__main__":
    unittest.main(verbosity=2)
