#!/usr/bin/env python3
"""Armature CLI Firmware Flasher, ARMATURE Provisioner & Card Failure Inspector."""
from __future__ import annotations

import argparse
import getpass
import json
import sys
import time
from pathlib import Path

STUDIO_ROOT = Path(__file__).resolve().parents[1] / "software" / "studio"
sys.path.insert(0, str(STUDIO_ROOT))

from studio.flasher import HostFlasher  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser(description="Flash & provision Armature OS onto an external microSD card")
    ap.add_argument("--list", action="store_true", help="List external disks, empty USB readers, SSH keys, and images")
    ap.add_argument("--inspect", metavar="DISK", help="Run read-only boot/SSH failure diagnosis on external disk (e.g. disk4)")
    ap.add_argument("--elevate", action="store_true", help="Prompt via macOS admin dialog if ext4 inspection needs root privileges")
    ap.add_argument("--flash", metavar="DISK", help="Format & flash an external disk (e.g. disk4 or /dev/disk4)")
    ap.add_argument("--image", default="", help="Path to .img.xz or .img file (defaults to newest workspace image)")
    ap.add_argument("--hostname", default="", help="Optional custom hostname override (e.g. duck-c4ef)")
    ap.add_argument("--wifi-ssid", default="", help="Wi-Fi SSID to inject into ARMATURE:/armature-provision.json")
    ap.add_argument("--wifi-psk", default=None, help="Wi-Fi PSK (prompts interactively if --wifi-ssid set without --wifi-psk)")
    ap.add_argument("--wifi-band", default="", choices=["", "a", "bg"], help="Optional Wi-Fi band lock")
    ap.add_argument("--no-password-auth", action="store_true", help="Disable SSH PasswordAuthentication (requires SSH key)")
    ap.add_argument("--ssh-key", action="append", default=[], help="SSH public key file path(s) (defaults to all ~/.ssh/*.pub)")
    ap.add_argument("--no-verify", action="store_true", help="Skip SHA-256 verification before flashing")
    ap.add_argument("--provision-file", default="", help="Read provisioning payload JSON from a local 0600 file")
    ap.add_argument("--clean-provision-file", action="store_true", help="Delete --provision-file immediately after loading")
    ap.add_argument("--yes", action="store_true", help="Confirm destructive write without prompt")
    args = ap.parse_args(argv)

    repo_root = Path(__file__).resolve().parents[1]
    flasher = HostFlasher(enabled=True, workspace_dirs=[repo_root, repo_root.parent])

    if args.inspect:
        report = flasher.inspect_card(args.inspect, elevate=args.elevate)
        print(json.dumps(report, indent=2))
        return 0

    if args.list or not args.flash:
        data = {**flasher.system_info(), **flasher.list_disks()}
        print(json.dumps(data, indent=2))
        if not args.flash:
            return 0

    if not flasher.is_host_allowed():
        print("Error: flashing is blocked when running on robot hardware.", file=sys.stderr)
        return 1

    img = args.image
    if not img:
        imgs = flasher.discover_images()
        if not imgs:
            print("Error: no microduck/armature image found; pass --image PATH.", file=sys.stderr)
            return 1
        img = imgs[0]["path"]

    if args.provision_file:
        pfile = Path(args.provision_file).expanduser()
        raw_prov = json.loads(pfile.read_text(encoding="utf-8"))
        if args.clean_provision_file:
            try:
                pfile.unlink()
            except OSError:
                pass
        wifi_obj = raw_prov.get("wifi") or {}
        ssh_obj = raw_prov.get("ssh") or {}
        studio_obj = raw_prov.get("studio") or {}
        prov_dict = {
            "hostname": raw_prov.get("hostname", ""),
            "ssh_public_keys": ssh_obj.get("authorized_keys") or [],
            "password_auth": ssh_obj.get("password_auth", True),
            "wifi_ssid": wifi_obj.get("ssid", ""),
            "wifi_psk": wifi_obj.get("psk", ""),
            "wifi_band": wifi_obj.get("band", ""),
            "open_lan": studio_obj.get("open_lan", True),
        }
    else:
        keys = []
        if args.ssh_key:
            for p in args.ssh_key:
                keys.append(Path(p).expanduser().read_text(encoding="utf-8").strip())
        else:
            keys = [k["public_key"] for k in flasher.list_ssh_keys()]

        wifi_psk = args.wifi_psk or ""
        if args.wifi_ssid and args.wifi_psk is None:
            wifi_psk = getpass.getpass(f"Enter passphrase for Wi-Fi '{args.wifi_ssid}' (empty for open): ")
        prov_dict = {
            "hostname": args.hostname,
            "ssh_public_keys": keys,
            "password_auth": not args.no_password_auth,
            "wifi_ssid": args.wifi_ssid,
            "wifi_psk": wifi_psk,
            "wifi_band": args.wifi_band,
            "open_lan": True,
        }

    if not args.yes:
        ans = input(f"Erase ALL data on {args.flash} and flash {img}? [y/N]: ").strip().lower()
        if ans not in ("y", "yes"):
            print("Cancelled.")
            return 1

    job = flasher.start_flash(
        disk_id=args.flash,
        image_path=img,
        verify_sha256=not args.no_verify,
        provision=prov_dict,
    )
    seen = 0
    while True:
        st = flasher.job_status(job["job_id"])
        assert st is not None
        for line in st["logs"][seen:]:
            print(line, flush=True)
        seen = len(st["logs"])
        if st["done"]:
            return 0 if st["ok"] else 1
        time.sleep(0.5)


if __name__ == "__main__":
    sys.exit(main())
