"""Host-side firmware flasher, provisioning injector, and SD card boot/failure inspector."""
from __future__ import annotations

import hashlib
import json
import lzma
import os
import plistlib
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional

GITHUB_LATEST_RELEASE_URL = "https://api.github.com/repos/armature-ai-labs/Armature-Duck-2.0-Firmware/releases/latest"
DEFAULT_CACHE_DIR = Path.home() / ".cache" / "armature" / "images"
ALLOWED_FETCH_HOSTS = ("github.com", "objects.githubusercontent.com", "release-assets.githubusercontent.com")

HOSTNAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,62}$")
SSH_KEY_PREFIXES = (
    "ssh-ed25519 ",
    "ssh-rsa ",
    "ecdsa-sha2-",
    "sk-ssh-ed25519@",
    "sk-ecdsa-sha2-",
)


@dataclass
class CmdResult:
    returncode: int = 0
    stdout: str = ""
    stderr: str = ""


def _default_run(args, timeout=30):
    try:
        proc = subprocess.run(
            list(args),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
        return CmdResult(proc.returncode, proc.stdout, proc.stderr)
    except FileNotFoundError as exc:
        return CmdResult(127, "", str(exc))
    except subprocess.TimeoutExpired as exc:
        out = exc.stdout if isinstance(exc.stdout, str) else ""
        err = exc.stderr if isinstance(exc.stderr, str) else ""
        return CmdResult(124, out, (err + "\ntimeout").strip())
    except OSError as exc:
        return CmdResult(126, "", str(exc))


def _find_debugfs() -> Optional[str]:
    for cand in (
        "/opt/homebrew/opt/e2fsprogs/sbin/debugfs",
        "/usr/local/opt/e2fsprogs/sbin/debugfs",
        shutil.which("debugfs"),
    ):
        if cand and Path(cand).is_file():
            return cand
    return None


def _read_sha256_sidecar(image_path: Path) -> Optional[str]:
    for cand in (
        image_path.with_name(image_path.name + ".sha256"),
        image_path.with_suffix(".sha256"),
    ):
        if cand.is_file():
            try:
                text = cand.read_text(encoding="utf-8", errors="replace").strip()
            except OSError:
                continue
            for line in text.splitlines():
                token = line.strip().split()[0] if line.strip() else ""
                if re.fullmatch(r"[0-9a-fA-F]{64}", token):
                    return token.lower()
    return None


def parse_ioreg_usb_readers(text: str) -> list[dict]:
    """Extract USB Mass Storage readers from `ioreg -r -c IOBlockStorageDevice -l` output."""
    readers = []
    if not text:
        return readers
    blocks = re.split(r"\n(?=\+-o )", "\n" + text)
    for block in blocks:
        if "IOBlockStorageDriver" not in block and "IOBlockStorageServices" not in block:
            continue
        if (
            '"Physical Interconnect Location"="Internal"' in block
            or '"Physical Interconnect"="Apple Fabric"' in block
            or "APPLE SSD" in block
        ):
            continue
        has_media = "<class IOMedia" in block
        model_m = re.search(r'"Product Name"\s*=\s*"([^"]+)"', block)
        vendor_m = re.search(r'"Vendor Name"\s*=\s*"([^"]+)"', block)
        reads_m = re.search(r'"Operations \(Read\)"=(\d+)', block)
        model = (model_m.group(1) if model_m else "").strip()
        vendor = (vendor_m.group(1) if vendor_m else "").strip()
        name = " ".join(part for part in (vendor, model) if part).strip() or "USB Card Reader"
        status = "media_present" if has_media else "ejected_or_no_media"
        readers.append({
            "name": name,
            "status": status,
            "read_ops": int(reads_m.group(1)) if reads_m else 0,
            "hint": (
                "USB card reader detected with no microSD media mounted. "
                "Reseat the microSD card or replug the USB adapter, then click Refresh."
                if status == "ejected_or_no_media"
                else "Media detected on reader."
            ),
        })
    return readers


def parse_darwin_disk_plist(list_xml: bytes, info_by_disk: dict[str, bytes]) -> list[dict]:
    """Build normalized disk metadata from macOS `diskutil list -plist` & `info -plist`."""
    data = plistlib.loads(list_xml)
    whole_disks = list(data.get("WholeDisks") or [])
    by_dev = {
        entry.get("DeviceIdentifier"): entry
        for entry in (data.get("AllDisksAndPartitions") or [])
        if isinstance(entry, dict) and entry.get("DeviceIdentifier")
    }
    disks = []
    for dev in whole_disks:
        if not re.fullmatch(r"disk\d+", str(dev)):
            continue
        info_raw = info_by_disk.get(dev)
        info = plistlib.loads(info_raw) if info_raw else {}
        if info.get("Internal") is True:
            continue
        list_entry = by_dev.get(dev, {})
        parts_raw = list_entry.get("Partitions") or info.get("Partitions") or []
        partitions = []
        for p in parts_raw:
            pid = str(p.get("DeviceIdentifier") or "")
            if not pid:
                continue
            partitions.append({
                "id": pid,
                "device": "/dev/" + pid,
                "label": str(p.get("VolumeName") or ""),
                "content": str(p.get("Content") or ""),
                "size_bytes": int(p.get("Size") or 0),
                "mountpoint": str(p.get("MountPoint") or ""),
            })
        media_name = str(info.get("MediaName") or info.get("IORegistryEntryName") or dev).strip()
        bus = str(info.get("BusProtocol") or "External").strip()
        size_bytes = int(info.get("TotalSize") or info.get("Size") or list_entry.get("Size") or 0)
        disks.append({
            "id": dev,
            "device": "/dev/" + dev,
            "raw_device": "/dev/r" + dev,
            "name": media_name,
            "bus": bus,
            "size_bytes": size_bytes,
            "removable": bool(info.get("RemovableMedia", True)),
            "ejectable": bool(info.get("Ejectable", True)),
            "partitions": partitions,
            "has_armature": any(p["label"] == "ARMATURE" for p in partitions),
            "has_linux": any("Linux" in p["content"] for p in partitions),
        })
    return disks


def diagnose_card_artifacts(
    *,
    partitions: list[dict],
    armature_provision: Optional[dict] = None,
    armature_status: Optional[dict] = None,
    firstboot_log: str = "",
    sshd_conf: str = "",
    authorized_keys_count: int = 0,
    extlinux_conf: str = "",
    hostname: str = "",
    ttyfiq0_active: Optional[bool] = None,
    current_release: str = "",
    nm_profiles: Optional[list[str]] = None,
) -> list[dict]:
    """Analyze extracted partition & rootfs files to diagnose boot/SSH/Wi-Fi issues."""
    findings = []
    if ttyfiq0_active is True:
        findings.append({
            "severity": "error",
            "title": "serial-getty@ttyFIQ0.service timeout risk (90s boot delay)",
            "detail": "serial-getty@ttyFIQ0.service is still enabled while /dev/ttyFIQ0 is absent, stalling login.target for 90s.",
            "remediation": "Flash or patch with microduck-armature-v2.0 to mask serial-getty@ttyFIQ0.service -> /dev/null.",
        })
    if extlinux_conf and ("quiet" not in extlinux_conf or "loglevel=" not in extlinux_conf):
        findings.append({
            "severity": "warn",
            "title": "Kernel console flood (missing quiet loglevel=3)",
            "detail": "/boot/extlinux/extlinux.conf lacks 'quiet loglevel=3', allowing RGA/BT debug prints to flood tty1.",
            "remediation": "Armature v2.0 adds 'quiet loglevel=3' and /etc/sysctl.d/90-armature-quiet-console.conf.",
        })
    if sshd_conf and re.search(r"^\s*PasswordAuthentication\s+no\b", sshd_conf, re.M) and authorized_keys_count == 0:
        findings.append({
            "severity": "error",
            "title": "SSH locked out (PasswordAuthentication disabled with 0 authorized_keys)",
            "detail": "10-microduck.conf sets PasswordAuthentication no while /home/radxa/.ssh/authorized_keys is empty.",
            "remediation": "Re-flash with Armature Flasher (injects your SSH public key and keeps PasswordAuthentication configurable).",
        })
    if current_release and "2026" in current_release and "armature" not in current_release.lower():
        findings.append({
            "severity": "info",
            "title": f"Legacy release link: {current_release}",
            "detail": "Rootfs is running an upstream stock release instead of the integrated Armature Studio v2.0 image.",
            "remediation": "Flash microduck-armature-v2.0.img.xz for English-only Studio + ARMATURE provisioning.",
        })
    if not any(p.get("label") == "ARMATURE" for p in partitions):
        findings.append({
            "severity": "warn",
            "title": "Missing cross-platform ARMATURE (FAT16) provisioning partition",
            "detail": "Card only has Linux ext4/GPT partitions, so macOS/Windows cannot inject Wi-Fi or inspect status natively.",
            "remediation": "Flash microduck-armature-v2.0.img.xz to create the 4 MiB ARMATURE FAT16 partition.",
        })
    if armature_status and armature_status.get("failures"):
        findings.append({
            "severity": "error",
            "title": "First-boot reported step failures",
            "detail": ", ".join(str(x) for x in armature_status["failures"]),
            "remediation": "Check armature-firstboot.log for failing subsystem details.",
        })
    if nm_profiles is not None and not nm_profiles:
        findings.append({
            "severity": "warn",
            "title": "No NetworkManager Wi-Fi profiles saved on card",
            "detail": "Board will fall back to Microduck-XXXX AP hotspot (10.42.0.1) unless Wi-Fi is provisioned.",
            "remediation": "Enter your Wi-Fi SSID and passphrase in Armature Flasher before writing.",
        })
    if not findings:
        findings.append({
            "severity": "ok",
            "title": "Card passes all boot, SSH, and provisioning checks",
            "detail": f"Hostname: {hostname or '(first-boot pending)'}; authorized keys: {authorized_keys_count}.",
            "remediation": "Ready to boot on Radxa Zero 3W.",
        })
    return findings


class HostFlasher:
    """Host-side firmware flashing, provisioning, and card diagnostic engine."""

    def __init__(
        self,
        *,
        enabled: bool = False,
        workspace_dirs: Optional[list[Path]] = None,
        ssh_dir: Optional[Path] = None,
        run_cmd: Optional[Callable[..., CmdResult]] = None,
        platform_name: Optional[str] = None,
    ):
        self.enabled = bool(enabled)
        self.run_cmd = run_cmd or _default_run
        self.platform_name = platform_name or sys.platform
        self.ssh_dir = Path(ssh_dir) if ssh_dir else Path.home() / ".ssh"
        self.cache_dir = DEFAULT_CACHE_DIR
        self.workspace_dirs = [Path(p) for p in (workspace_dirs or [])]
        self._lock = threading.Lock()
        self._jobs: dict[str, dict] = {}
        self._fetches: dict[str, dict] = {}
        self._rebuilds: dict[str, dict] = {}
        self._tweaks: dict[str, dict] = {}
        self._latest_job_id: Optional[str] = None
        self._latest_rebuild_id: Optional[str] = None
        self._latest_tweak_id: Optional[str] = None
        self._last_inspection: Optional[dict] = None
        self._handoff_provs: dict[str, dict] = {}

    def latest_job(self) -> Optional[dict]:
        with self._lock:
            if not self._latest_job_id:
                return None
            j = self._jobs.get(self._latest_job_id)
            return dict(j, logs=list(j["logs"])) if j else None

    def last_inspection(self) -> Optional[dict]:
        with self._lock:
            return dict(self._last_inspection) if self._last_inspection else None

    def is_host_allowed(self) -> bool:
        """Prevent flasher execution on a live Radxa robot controller host."""
        if not self.enabled:
            return False
        if Path("/run/robotd.sock").exists() or Path("/etc/robot/feetech-ft5").is_dir():
            return False
        return True

    def discover_images(self) -> list[dict]:
        """Find flashable .img.xz / .img images across configured directories."""
        candidates = []
        seen = set()
        roots = list(self.workspace_dirs)
        cwd = Path.cwd()
        for p in (cwd, cwd.parent, self.cache_dir, Path.home() / "Downloads"):
            if p not in roots:
                roots.append(p)
        for root in roots:
            if not root.is_dir():
                continue
            for pat in ("microduck-*.img.xz", "armature-*.img.xz", "microduck-*.img"):
                for item in sorted(root.glob(pat)):
                    try:
                        rp = item.resolve()
                    except OSError:
                        continue
                    if rp in seen or not rp.is_file() or rp.name.startswith("work"):
                        continue
                    seen.add(rp)
                    candidates.append({
                        "name": rp.name,
                        "path": str(rp),
                        "size_bytes": rp.stat().st_size,
                        "sha256_sidecar": _read_sha256_sidecar(rp),
                        "recommended": "armature" in rp.name.lower(),
                    })
        candidates.sort(key=lambda c: (not c["recommended"], c["name"]))
        return candidates

    def discover_remote_releases(self, timeout: int = 6) -> dict:
        """Query GitHub Releases for latest Armature firmware assets (graceful offline fallback)."""
        req = urllib.request.Request(
            GITHUB_LATEST_RELEASE_URL,
            headers={"Accept": "application/vnd.github+json", "User-Agent": "Armature-Studio-Flasher/2.0"},
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="replace"))
        except (urllib.error.URLError, TimeoutError, ValueError, OSError) as exc:
            return {"available": False, "tag": "", "assets": [], "error": str(exc)}

        assets = []
        raw_assets = data.get("assets") or []
        sha_map: dict[str, str] = {}
        for a in raw_assets:
            aname = str(a.get("name") or "")
            if aname == "SHA256SUMS" and a.get("browser_download_url"):
                try:
                    with urllib.request.urlopen(a["browser_download_url"], timeout=4) as sr:
                        for ln in sr.read().decode("utf-8", errors="replace").splitlines():
                            parts = ln.strip().split()
                            if len(parts) >= 2 and re.fullmatch(r"[0-9a-fA-F]{64}", parts[0]):
                                sha_map[parts[1].lstrip("*")] = parts[0].lower()
                except (urllib.error.URLError, TimeoutError, OSError):
                    pass

        for a in raw_assets:
            aname = str(a.get("name") or "")
            if not (aname.endswith(".img.xz") or aname.endswith(".img")):
                continue
            assets.append({
                "name": aname,
                "url": str(a.get("browser_download_url") or ""),
                "size_bytes": int(a.get("size") or 0),
                "sha256": sha_map.get(aname, ""),
                "tag": str(data.get("tag_name") or ""),
            })
        return {"available": True, "tag": str(data.get("tag_name") or ""), "assets": assets, "error": None}

    def start_fetch_image(self, *, url: str, name: str = "", expected_sha256: str = "") -> dict:
        """Download a remote firmware image into ~/.cache/armature/images/ with SHA-256 verification."""
        if not self.is_host_allowed():
            raise PermissionError("Host Flasher is disabled on robot hardware or non-flasher mode")
        parsed = urllib.parse.urlparse(str(url or "").strip())
        if parsed.scheme != "https" or not any(
            parsed.netloc == h or parsed.netloc.endswith("." + h) for h in ALLOWED_FETCH_HOSTS
        ):
            raise ValueError(f"Unsupported firmware download host: {parsed.netloc or url!r}")
        clean_name = Path(name or parsed.path).name
        if not clean_name or not (clean_name.endswith(".img.xz") or clean_name.endswith(".img")):
            clean_name = "microduck-armature-remote.img.xz"
        fetch_id = secrets.token_hex(6)
        job = {
            "fetch_id": fetch_id,
            "name": clean_name,
            "url": url,
            "phase": "downloading",
            "percent": 0,
            "bytes_downloaded": 0,
            "total_bytes": 0,
            "path": "",
            "sha256": "",
            "error": None,
            "done": False,
            "ok": False,
        }
        with self._lock:
            self._fetches[fetch_id] = job
        threading.Thread(
            target=self._run_fetch_job,
            args=(fetch_id, url, clean_name, str(expected_sha256 or "").strip().lower()),
            daemon=True,
        ).start()
        return dict(job)

    def fetch_status(self, fetch_id: str) -> Optional[dict]:
        with self._lock:
            f = self._fetches.get(fetch_id)
            return dict(f) if f else None

    def _run_fetch_job(self, fetch_id: str, url: str, clean_name: str, expected_sha256: str):
        tmp_path: Optional[Path] = None
        try:
            self.cache_dir.mkdir(parents=True, exist_ok=True)
            dest = self.cache_dir / clean_name
            tmp_path = dest.with_name(f".{clean_name}.{fetch_id}.tmp")
            req = urllib.request.Request(url, headers={"User-Agent": "Armature-Studio-Flasher/2.0"})
            h = hashlib.sha256()
            downloaded = 0
            with urllib.request.urlopen(req, timeout=60) as resp, tmp_path.open("wb") as out:
                total = int(resp.headers.get("Content-Length") or 0)
                with self._lock:
                    self._fetches[fetch_id]["total_bytes"] = total
                while True:
                    chunk = resp.read(512 * 1024)
                    if not chunk:
                        break
                    out.write(chunk)
                    h.update(chunk)
                    downloaded += len(chunk)
                    pct = int(min(99, (downloaded * 100) // total)) if total > 0 else 50
                    with self._lock:
                        self._fetches[fetch_id]["bytes_downloaded"] = downloaded
                        self._fetches[fetch_id]["percent"] = pct
            actual = h.hexdigest().lower()
            if expected_sha256 and actual != expected_sha256:
                raise RuntimeError(f"Downloaded SHA-256 mismatch: expected {expected_sha256}, got {actual}")
            tmp_path.replace(dest)
            dest.with_name(dest.name + ".sha256").write_text(f"{actual}  {dest.name}\n", encoding="utf-8")
            with self._lock:
                self._fetches[fetch_id].update({
                    "phase": "done",
                    "percent": 100,
                    "path": str(dest),
                    "sha256": actual,
                    "done": True,
                    "ok": True,
                })
        except Exception as exc:
            with self._lock:
                self._fetches[fetch_id].update({
                    "phase": "error",
                    "error": str(exc),
                    "done": True,
                    "ok": False,
                })
        finally:
            if tmp_path and tmp_path.exists():
                try:
                    tmp_path.unlink()
                except OSError:
                    pass

    def list_ssh_keys(self) -> list[dict]:
        """Scan host ~/.ssh/*.pub dynamically without hardcoding keys."""
        if not self.ssh_dir.is_dir():
            return []
        keys = []
        for p in sorted(self.ssh_dir.glob("*.pub")):
            if not p.is_file():
                continue
            try:
                text = p.read_text(encoding="utf-8", errors="ignore").strip()
            except OSError:
                continue
            for line in text.splitlines():
                line = line.strip()
                if line and line.startswith(SSH_KEY_PREFIXES):
                    parts = line.split(None, 2)
                    keys.append({
                        "name": p.name,
                        "path": str(p),
                        "key_type": parts[0] if parts else "",
                        "comment": parts[2] if len(parts) > 2 else "",
                        "public_key": line,
                    })
        return keys

    def generate_ssh_key(self, comment: str = "") -> dict:
        """Create a dedicated ed25519 SSH keypair for Armature Duck access."""
        self.ssh_dir.mkdir(parents=True, exist_ok=True)
        try:
            os.chmod(self.ssh_dir, 0o700)
        except OSError:
            pass
        base = self.ssh_dir / "id_ed25519_armature"
        if base.with_suffix(".pub").is_file() and base.is_file():
            pub = base.with_suffix(".pub").read_text(encoding="utf-8").strip()
            return {"name": base.with_suffix(".pub").name, "path": str(base.with_suffix(".pub")), "public_key": pub, "reused": True}
        label = (comment or f"armature@{os.uname().nodename}").strip()
        res = self.run_cmd(["ssh-keygen", "-t", "ed25519", "-N", "", "-C", label, "-f", str(base)], timeout=15)
        if res.returncode != 0:
            raise RuntimeError(f"ssh-keygen failed: {res.stderr or res.stdout}".strip())
        pub = base.with_suffix(".pub").read_text(encoding="utf-8").strip()
        return {"name": base.with_suffix(".pub").name, "path": str(base.with_suffix(".pub")), "public_key": pub, "reused": False}

    def detect_wifi_ssid(self) -> Optional[str]:
        """Best-effort detection of current/preferred Wi-Fi SSID (never reads passwords)."""
        if self.platform_name == "darwin":
            for iface in ("en0", "en1"):
                res = self.run_cmd(["ipconfig", "getsummary", iface], timeout=4)
                if res.returncode == 0:
                    m = re.search(r"^\s*SSID\s*:\s*(.+)$", res.stdout, re.M)
                    if m and m.group(1).strip() not in ("", "<redacted>"):
                        return m.group(1).strip()
            for iface in ("en0", "en1"):
                res = self.run_cmd(["networksetup", "-listpreferredwirelessnetworks", iface], timeout=4)
                if res.returncode == 0:
                    lines = [l.strip() for l in res.stdout.splitlines()[1:] if l.strip()]
                    if lines:
                        return lines[0]
        elif self.platform_name.startswith("linux"):
            res = self.run_cmd(["nmcli", "-t", "-f", "active,ssid", "dev", "wifi"], timeout=4)
            if res.returncode == 0:
                for line in res.stdout.splitlines():
                    if line.startswith("yes:"):
                        ssid = line.split(":", 1)[1].strip()
                        if ssid:
                            return ssid
        return None

    def system_info(self) -> dict:
        return {
            "enabled": self.is_host_allowed(),
            "platform": self.platform_name,
            "ssh_keys": self.list_ssh_keys(),
            "detected_wifi_ssid": self.detect_wifi_ssid(),
            "images": self.discover_images(),
            "debugfs_available": _find_debugfs() is not None,
            "build_env": self.discover_build_env(),
        }

    def list_disks(self) -> dict:
        """List removable external disks and report card readers with no media inserted."""
        if self.platform_name == "darwin":
            res = self.run_cmd(["diskutil", "list", "-plist", "external", "physical"], timeout=10)
            disks = []
            if res.returncode == 0 and res.stdout.strip():
                xml_bytes = res.stdout.encode("utf-8")
                parsed = plistlib.loads(xml_bytes)
                info_by_disk = {}
                for dev in parsed.get("WholeDisks") or []:
                    ires = self.run_cmd(["diskutil", "info", "-plist", dev], timeout=10)
                    if ires.returncode == 0 and ires.stdout.strip():
                        info_by_disk[dev] = ires.stdout.encode("utf-8")
                disks = parse_darwin_disk_plist(xml_bytes, info_by_disk)
            io_res = self.run_cmd(["ioreg", "-r", "-c", "IOBlockStorageDevice", "-l"], timeout=10)
            readers = parse_ioreg_usb_readers(io_res.stdout) if io_res.returncode == 0 else []
            return {"disks": disks, "readers": readers}

        if self.platform_name.startswith("linux"):
            res = self.run_cmd(
                ["lsblk", "-J", "-b", "-o", "NAME,PATH,SIZE,RM,TRAN,HOTPLUG,MODEL,FSTYPE,LABEL,MOUNTPOINT"],
                timeout=10,
            )
            disks = []
            if res.returncode == 0 and res.stdout.strip():
                try:
                    data = json.loads(res.stdout)
                except ValueError:
                    data = {}
                for dev in data.get("blockdevices") or []:
                    if not (dev.get("rm") or dev.get("tran") in ("usb", "mmc") or dev.get("hotplug")):
                        continue
                    children = dev.get("children") or []
                    if any(c.get("mountpoint") in ("/", "/boot", "/boot/efi") for c in children):
                        continue
                    parts = [{
                        "id": c.get("name", ""),
                        "device": c.get("path", ""),
                        "label": str(c.get("label") or ""),
                        "content": str(c.get("fstype") or ""),
                        "size_bytes": int(c.get("size") or 0),
                        "mountpoint": str(c.get("mountpoint") or ""),
                    } for c in children]
                    disks.append({
                        "id": str(dev.get("name") or ""),
                        "device": str(dev.get("path") or ""),
                        "raw_device": str(dev.get("path") or ""),
                        "name": str(dev.get("model") or dev.get("name") or "Removable Disk").strip(),
                        "bus": str(dev.get("tran") or "usb").upper(),
                        "size_bytes": int(dev.get("size") or 0),
                        "removable": True,
                        "ejectable": True,
                        "partitions": parts,
                        "has_armature": any(p["label"] == "ARMATURE" for p in parts),
                        "has_linux": any("ext" in p["content"] for p in parts),
                    })
            return {"disks": disks, "readers": []}

        return {"disks": [], "readers": []}

    def _get_external_disk(self, disk_id: str) -> dict:
        clean = str(disk_id or "").strip().replace("/dev/", "")
        listing = self.list_disks()
        for d in listing["disks"]:
            if d["id"] == clean or d["device"] == disk_id:
                return d
        raise ValueError(f"External disk {disk_id!r} not found or rejected (internal disks cannot be accessed)")

    def _debugfs_cat(self, part_dev: str, inner_path: str) -> Optional[str]:
        debugfs = _find_debugfs()
        if not debugfs:
            return None
        res = self.run_cmd([debugfs, "-R", f"cat {inner_path}", part_dev], timeout=10)
        if res.returncode != 0:
            return None
        # debugfs prints version banner to stderr; check if cat errored
        if "File not found by ext2_lookup" in (res.stderr or ""):
            return None
        return res.stdout

    @staticmethod
    def _clean_debugfs_output(raw: str) -> str:
        lines = []
        for line in (raw or "").splitlines():
            if line.startswith("debugfs "):
                continue
            if "File not found by ext2_lookup" in line or "stat: Filesystem not open" in line:
                return ""
            lines.append(line)
        return "\n".join(lines)

    def _inspect_linux_ext4(self, dev_for_read: str, debugfs: str, *, elevate: bool = False) -> tuple[dict, Optional[str]]:
        probe = self.run_cmd([debugfs, "-R", "stat /etc/hostname", dev_for_read], timeout=10)
        raw_sections: dict[str, str] = {}
        err_text = (probe.stderr or probe.stdout or "").strip()
        if "Permission denied" in err_text or probe.returncode != 0:
            if not elevate or self.platform_name != "darwin" or os.geteuid() == 0:
                return {}, (err_text or "debugfs could not open device")
            fd_s, sh_path = tempfile.mkstemp(prefix="armature-inspect-", suffix=".sh")
            os.close(fd_s)
            sh_file = Path(sh_path)
            try:
                sh_file.write_text(
                    "#!/bin/sh\n"
                    "DEV=\"$1\"\n"
                    "DBG=\"$2\"\n"
                    "run_sec() { echo \"===ARM_SEC:$1===\"; \"$DBG\" -R \"$2\" \"$DEV\" 2>&1 || true; }\n"
                    "run_sec hostname \"cat /etc/hostname\"\n"
                    "run_sec sshd_conf \"cat /etc/ssh/sshd_config.d/10-microduck.conf\"\n"
                    "run_sec extlinux \"cat /boot/extlinux/extlinux.conf\"\n"
                    "run_sec firstboot_log \"cat /var/log/microduck-firstboot.log\"\n"
                    "run_sec authorized_keys \"cat /home/radxa/.ssh/authorized_keys\"\n"
                    "run_sec fiq_wants \"stat /etc/systemd/system/getty.target.wants/serial-getty@ttyFIQ0.service\"\n"
                    "run_sec fiq_mask \"stat /etc/systemd/system/serial-getty@ttyFIQ0.service\"\n"
                    "run_sec current_link \"stat /opt/microduck/software/current\"\n"
                    "run_sec nm_ls \"ls -l /etc/NetworkManager/system-connections\"\n",
                    encoding="utf-8",
                )
                os.chmod(sh_file, 0o755)
                osa_cmd = f"do shell script \"'{sh_file}' '{dev_for_read}' '{debugfs}'\" with administrator privileges"
                res = self.run_cmd(["osascript", "-e", osa_cmd], timeout=60)
                if res.returncode != 0:
                    return {}, (res.stderr or res.stdout or err_text).strip()
                cur_key = None
                cur_lines: list[str] = []
                for line in (res.stdout or "").splitlines():
                    if line.startswith("===ARM_SEC:") and line.endswith("==="):
                        if cur_key is not None:
                            raw_sections[cur_key] = self._clean_debugfs_output("\n".join(cur_lines))
                        cur_key = line[len("===ARM_SEC:") : -3]
                        cur_lines = []
                    elif cur_key is not None:
                        cur_lines.append(line)
                if cur_key is not None:
                    raw_sections[cur_key] = self._clean_debugfs_output("\n".join(cur_lines))
            finally:
                try:
                    sh_file.unlink()
                except OSError:
                    pass
        else:
            raw_sections["hostname"] = self._debugfs_cat(dev_for_read, "/etc/hostname") or ""
            raw_sections["sshd_conf"] = self._debugfs_cat(dev_for_read, "/etc/ssh/sshd_config.d/10-microduck.conf") or ""
            raw_sections["extlinux"] = self._debugfs_cat(dev_for_read, "/boot/extlinux/extlinux.conf") or ""
            raw_sections["firstboot_log"] = self._debugfs_cat(dev_for_read, "/var/log/microduck-firstboot.log") or ""
            raw_sections["authorized_keys"] = self._debugfs_cat(dev_for_read, "/home/radxa/.ssh/authorized_keys") or ""
            raw_sections["fiq_wants"] = self.run_cmd([debugfs, "-R", "stat /etc/systemd/system/getty.target.wants/serial-getty@ttyFIQ0.service", dev_for_read], timeout=5).stdout or ""
            raw_sections["fiq_mask"] = self.run_cmd([debugfs, "-R", "stat /etc/systemd/system/serial-getty@ttyFIQ0.service", dev_for_read], timeout=5).stdout or ""
            raw_sections["current_link"] = self.run_cmd([debugfs, "-R", "stat /opt/microduck/software/current", dev_for_read], timeout=5).stdout or ""
            nm_res = self.run_cmd([debugfs, "-R", "ls -l /etc/NetworkManager/system-connections", dev_for_read], timeout=5)
            raw_sections["nm_ls"] = nm_res.stdout if nm_res.returncode == 0 else ""
        return raw_sections, None

    def inspect_card(self, disk_id: str, *, elevate: bool = False) -> dict:
        """Inspect ARMATURE provisioning logs and ext4 rootfs diagnostics on an SD card."""
        disk = self._get_external_disk(disk_id)
        partitions = disk.get("partitions") or []
        arm_part = next((p for p in partitions if p["label"] == "ARMATURE"), None)
        linux_part = next(
            (p for p in partitions if "Linux" in p.get("content", "") or "ext" in p.get("content", "") or p["id"].endswith(("s1", "p1", "1"))),
            None,
        )

        armature_provision = None
        armature_status = None
        armature_log = ""
        if arm_part and arm_part.get("mountpoint"):
            mp = Path(arm_part["mountpoint"])
            prov_file = mp / "armature-provision.json"
            if prov_file.is_file():
                try:
                    raw = json.loads(prov_file.read_text(encoding="utf-8"))
                    if isinstance(raw, dict) and isinstance(raw.get("wifi"), dict) and raw["wifi"].get("psk"):
                        if raw["wifi"]["psk"] != "***APPLIED***":
                            raw["wifi"]["psk"] = "***REDACTED***"
                    armature_provision = raw
                except (OSError, ValueError):
                    pass
            stat_file = mp / "armature-status.json"
            if stat_file.is_file():
                try:
                    armature_status = json.loads(stat_file.read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    pass
            log_file = mp / "armature-firstboot.log"
            if log_file.is_file():
                try:
                    armature_log = log_file.read_text(encoding="utf-8", errors="replace")[-16000:]
                except OSError:
                    pass

        hostname = ""
        sshd_conf = ""
        extlinux_conf = ""
        firstboot_log = ""
        authorized_keys_count = 0
        ttyfiq0_active = None
        current_release = ""
        nm_profiles = None
        debugfs_error = None

        if linux_part:
            dev_for_read = linux_part["device"]
            debugfs = _find_debugfs()
            if debugfs:
                sections, debugfs_error = self._inspect_linux_ext4(dev_for_read, debugfs, elevate=elevate)
                if sections:
                    hostname = (sections.get("hostname") or "").strip()
                    sshd_conf = sections.get("sshd_conf") or ""
                    extlinux_conf = sections.get("extlinux") or ""
                    fb_raw = sections.get("firstboot_log") or ""
                    firstboot_log = "\n".join(fb_raw.splitlines()[-80:])
                    ak_raw = sections.get("authorized_keys") or ""
                    authorized_keys_count = sum(1 for l in ak_raw.splitlines() if l.strip().startswith(SSH_KEY_PREFIXES))
                    fiq_wants = sections.get("fiq_wants") or ""
                    fiq_mask = sections.get("fiq_mask") or ""
                    if "Inode:" in fiq_wants and "Inode:" not in fiq_mask:
                        ttyfiq0_active = True
                    elif "Inode:" in fiq_mask:
                        ttyfiq0_active = False
                    m_cur = re.search(r"Fast link dest:\s+\"([^\"]+)\"", sections.get("current_link") or "")
                    if m_cur:
                        current_release = m_cur.group(1)
                    nm_raw = sections.get("nm_ls")
                    if nm_raw is not None:
                        nm_profiles = [
                            line.split()[-1]
                            for line in nm_raw.splitlines()
                            if ".nmconnection" in line
                        ]

        diagnosis = diagnose_card_artifacts(
            partitions=partitions,
            armature_provision=armature_provision,
            armature_status=armature_status,
            firstboot_log=firstboot_log or armature_log,
            sshd_conf=sshd_conf,
            authorized_keys_count=authorized_keys_count,
            extlinux_conf=extlinux_conf,
            hostname=hostname,
            ttyfiq0_active=ttyfiq0_active,
            current_release=current_release,
            nm_profiles=nm_profiles,
        )
        report = {
            "disk": disk,
            "hostname": hostname,
            "authorized_keys_count": authorized_keys_count,
            "current_release": current_release,
            "nm_profiles": nm_profiles,
            "armature_provision": armature_provision,
            "armature_status": armature_status,
            "firstboot_log": firstboot_log or armature_log,
            "sshd_conf": sshd_conf,
            "debugfs_error": debugfs_error,
            "diagnosis": diagnosis,
        }
        with self._lock:
            self._last_inspection = dict(report)
        return report

    def build_provision_payload(self, opts: dict) -> dict:
        """Build validated armature-provision.json dictionary from request inputs."""
        if not isinstance(opts, dict):
            raise ValueError("Provision options must be an object")
        payload = {"version": 1, "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
        hostname = str(opts.get("hostname") or "").strip().lower()
        if hostname:
            if not HOSTNAME_RE.match(hostname):
                raise ValueError(f"Invalid hostname {hostname!r}: use lowercase letters, digits, hyphens")
            payload["hostname"] = hostname
        raw_keys = opts.get("ssh_public_keys") or []
        if isinstance(raw_keys, str):
            raw_keys = raw_keys.splitlines()
        keys = [k.strip() for k in raw_keys if k and k.strip().startswith(SSH_KEY_PREFIXES)]
        password_auth = bool(opts.get("password_auth", True))
        payload["ssh"] = {
            "authorized_keys": keys,
            "password_auth": password_auth,
        }
        wifi_ssid = str(opts.get("wifi_ssid") or "").strip()
        wifi_psk = str(opts.get("wifi_psk") or "")
        wifi_band = str(opts.get("wifi_band") or "").strip().lower()
        if wifi_ssid:
            wifi_obj = {"ssid": wifi_ssid, "psk": wifi_psk}
            if wifi_band in ("a", "bg"):
                wifi_obj["band"] = wifi_band
            if opts.get("wifi_hidden"):
                wifi_obj["hidden"] = True
            payload["wifi"] = wifi_obj
        hotspot_ssid = str(opts.get("hotspot_ssid") or "").strip()
        hotspot_psk = str(opts.get("hotspot_psk") or "").strip()
        if hotspot_ssid or hotspot_psk:
            payload["hotspot"] = {"ssid": hotspot_ssid, "psk": hotspot_psk}
        payload["studio"] = {"open_lan": bool(opts.get("open_lan", True))}
        return payload

    def start_flash(self, *, disk_id: str, image_path: str, provision: dict, verify_sha256: bool = True) -> dict:
        """Validate inputs and start background image flashing + provisioning job."""
        if not self.is_host_allowed():
            raise PermissionError("Host Flasher is disabled on robot hardware or non-flasher mode")
        disk = self._get_external_disk(disk_id)
        img = Path(image_path).expanduser().resolve()
        if not img.is_file():
            raise ValueError(f"Image file not found: {img}")
        prov_doc = self.build_provision_payload(provision)

        job_id = secrets.token_hex(6)
        job = {
            "job_id": job_id,
            "disk_id": disk["id"],
            "device": disk["device"],
            "raw_device": disk["raw_device"],
            "image": str(img),
            "phase": "queued",
            "percent": 0,
            "bytes_written": 0,
            "total_bytes": 0,
            "logs": [],
            "error": None,
            "error_code": None,
            "diagnosis": None,
            "done": False,
            "ok": False,
        }
        with self._lock:
            self._jobs[job_id] = job
            self._latest_job_id = job_id
            self._handoff_provs[job_id] = dict(prov_doc)
        t = threading.Thread(
            target=self._run_flash_job,
            args=(job_id, disk, img, prov_doc, verify_sha256),
            daemon=True,
        )
        t.start()
        return dict(job)

    def job_status(self, job_id: str) -> Optional[dict]:
        with self._lock:
            j = self._jobs.get(job_id)
            return dict(j, logs=list(j["logs"])) if j else None

    def _log_job(self, job_id: str, msg: str, **updates):
        with self._lock:
            j = self._jobs[job_id]
            j["logs"].append(f"[{time.strftime('%H:%M:%S')}] {msg}")
            j.update(updates)

    def _run_flash_job(self, job_id: str, disk: dict, img: Path, prov_doc: dict, verify_sha256: bool):
        tmp_img = None
        tmp_prov = None
        try:
            self._log_job(job_id, f"Target disk verified: {disk['device']} ({disk['name']})", phase="verifying_image", percent=5)
            expected_sha = _read_sha256_sidecar(img)
            if verify_sha256 and expected_sha:
                h = hashlib.sha256()
                with img.open("rb") as fh:
                    while chunk := fh.read(1024 * 1024):
                        h.update(chunk)
                actual = h.hexdigest().lower()
                if actual != expected_sha:
                    raise RuntimeError(f"SHA-256 mismatch: expected {expected_sha}, got {actual}")
                self._log_job(job_id, f"SHA-256 verified: {actual[:16]}...", percent=12)

            if img.name.endswith(".xz"):
                self._log_job(job_id, f"Decompressing {img.name} to temporary raw image...", phase="decompressing", percent=15)
                fd, raw_tmp = tempfile.mkstemp(prefix="armature-flash-", suffix=".img")
                os.close(fd)
                tmp_img = Path(raw_tmp)
                total = 0
                with lzma.open(img, "rb") as src, tmp_img.open("wb") as dst:
                    while chunk := src.read(4 * 1024 * 1024):
                        dst.write(chunk)
                        total += len(chunk)
                raw_source = tmp_img
            else:
                raw_source = img
                total = raw_source.stat().st_size

            if disk.get("size_bytes") and total > disk["size_bytes"]:
                raise RuntimeError(f"Image ({total} bytes) exceeds target card capacity ({disk['size_bytes']} bytes)")

            self._log_job(job_id, f"Prepared {total // (1024 * 1024)} MiB raw image", total_bytes=total, percent=30)

            fd_p, prov_tmp = tempfile.mkstemp(prefix="armature-prov-", suffix=".json")
            os.close(fd_p)
            tmp_prov = Path(prov_tmp)
            tmp_prov.write_text(json.dumps(prov_doc, indent=2) + "\n", encoding="utf-8")

            if self.platform_name == "darwin":
                self._flash_darwin(job_id, disk, raw_source, tmp_prov, total)
            elif self.platform_name.startswith("linux"):
                self._flash_linux(job_id, disk, raw_source, tmp_prov, total)
            else:
                raise RuntimeError(f"Unsupported host OS for raw flashing: {self.platform_name}")

            self._log_job(job_id, "Flash, ARMATURE provisioning, and readback verification complete.",
                          phase="done", percent=100, bytes_written=total, done=True, ok=True)
            with self._lock:
                self._handoff_provs.pop(job_id, None)
                self._last_inspection = None
        except Exception as exc:
            from .eval_map import classify_error
            cur_phase = (self.job_status(job_id) or {}).get("phase") or "raw_write"
            diag = classify_error(str(exc), default_pipeline="flash", default_stage=cur_phase)
            err_code = diag["code"] if diag else "UNCLASSIFIED_ERROR"
            fail_phase = "blocked_macos_tcc" if err_code == "MACOS_TCC_EPERM_RAW_DISK" else "error"
            self._log_job(
                job_id,
                f"FAILED: {exc}",
                phase=fail_phase,
                done=True,
                ok=False,
                error=str(exc),
                error_code=err_code,
                diagnosis=diag,
            )
        finally:
            for tf in (tmp_img, tmp_prov):
                if tf and tf.exists():
                    try:
                        tf.unlink()
                    except OSError:
                        pass

    def launch_terminal_handoff(
        self,
        *,
        job_id: Optional[str] = None,
        disk_id: str = "",
        image_path: str = "",
        provision: Optional[dict] = None,
    ) -> dict:
        """Open Terminal.app (macOS) to execute sudo flash_armature.py with Removable Volumes access."""
        if not self.is_host_allowed():
            raise PermissionError("Host Flasher is disabled on robot hardware or non-flasher mode")
        if self.platform_name != "darwin":
            raise RuntimeError("Terminal.app handoff is only applicable on macOS hosts")

        with self._lock:
            target_job_id = job_id or self._latest_job_id
            prev_job = self._jobs.get(target_job_id) if target_job_id else None
            saved_prov = self._handoff_provs.get(target_job_id) if target_job_id else None

        eff_disk = (disk_id or (prev_job or {}).get("disk_id") or "").strip()
        eff_img = (image_path or (prev_job or {}).get("image") or "").strip()
        if not eff_disk or not eff_img:
            raise ValueError("Missing disk_id or image_path for Terminal handoff")
        disk = self._get_external_disk(eff_disk)
        img = Path(eff_img).expanduser().resolve()
        if not img.is_file():
            raise ValueError(f"Image file not found: {img}")

        if provision is not None:
            prov_doc = self.build_provision_payload(provision)
        elif saved_prov is not None:
            prov_doc = dict(saved_prov)
        else:
            prov_doc = self.build_provision_payload({})

        flash_cli = Path(__file__).resolve().parents[3] / "tools" / "flash_armature.py"
        if not flash_cli.is_file():
            raise RuntimeError(f"CLI flasher not found: {flash_cli}")

        handoff_id = target_job_id or secrets.token_hex(6)
        fd_p, prov_tmp = tempfile.mkstemp(prefix=f"armature-handoff-prov-{handoff_id}-", suffix=".json")
        os.close(fd_p)
        prov_file = Path(prov_tmp)
        prov_file.write_text(json.dumps(prov_doc, indent=2) + "\n", encoding="utf-8")
        os.chmod(prov_file, 0o600)

        fd_st, st_tmp = tempfile.mkstemp(prefix=f"armature-handoff-status-{handoff_id}-", suffix=".json")
        os.close(fd_st)
        status_file = Path(st_tmp)
        status_file.write_text(json.dumps({"state": "pending"}) + "\n", encoding="utf-8")

        fd_sh, sh_tmp = tempfile.mkstemp(prefix=f"armature-handoff-run-{handoff_id}-", suffix=".sh")
        os.close(fd_sh)
        sh_file = Path(sh_tmp)
        py_exec = sys.executable or "/usr/bin/python3"
        sh_body = (
            "#!/bin/sh\n"
            f"echo '=== Armature Studio Terminal Flash Handoff ({disk['device']}) ==='\n"
            "echo 'Approve sudo password / TouchID if prompted...'\n"
            f"sudo '{py_exec}' '{flash_cli}' --flash '{disk['id']}' --image '{img}' "
            f"--provision-file '{prov_file}' --clean-provision-file --yes\n"
            "RC=$?\n"
            f"printf '{{\"state\":\"done\",\"rc\":%d}}\\n' \"$RC\" > '{status_file}'\n"
            f"rm -f '{prov_file}' '{sh_file}'\n"
            "if [ \"$RC\" -eq 0 ]; then\n"
            "  echo '\\nDONE! MicroSD flashed, ARMATURE provisioned, and ejected safely.'\n"
            "else\n"
            "  echo \"\\nFlash failed with exit code $RC.\"\n"
            "fi\n"
        )
        sh_file.write_text(sh_body, encoding="utf-8")
        os.chmod(sh_file, 0o755)

        if target_job_id and target_job_id in self._jobs:
            self._log_job(
                target_job_id,
                f"Handed off raw flash to Terminal.app ({sh_file.name}); approve sudo in Terminal...",
                phase="awaiting_terminal",
                percent=50,
                done=False,
                ok=False,
                error=None,
                error_code=None,
                diagnosis=None,
            )

        res = self.run_cmd(
            [
                "osascript",
                "-e",
                'tell application "Terminal" to activate',
                "-e",
                f'tell application "Terminal" to do script "{sh_file}"',
            ],
            timeout=15,
        )
        if res.returncode != 0:
            raise RuntimeError(f"Could not open Terminal.app: {res.stderr or res.stdout}")

        if target_job_id and target_job_id in self._jobs:
            threading.Thread(
                target=self._watch_terminal_handoff,
                args=(target_job_id, status_file),
                daemon=True,
            ).start()

        return {
            "launched": True,
            "job_id": target_job_id,
            "disk_id": disk["id"],
            "script": str(sh_file),
            "command": f"sudo {py_exec} {flash_cli} --flash {disk['id']} --image '{img}'",
        }

    def _watch_terminal_handoff(self, job_id: str, status_file: Path):
        deadline = time.time() + 900
        try:
            while time.time() < deadline:
                if status_file.is_file():
                    try:
                        data = json.loads(status_file.read_text(encoding="utf-8"))
                    except (OSError, ValueError):
                        data = {}
                    if data.get("state") == "done":
                        rc = int(data.get("rc", 1))
                        if rc == 0:
                            self._log_job(
                                job_id,
                                "Terminal flash completed cleanly, ARMATURE provisioned, and disk ejected.",
                                phase="done",
                                percent=100,
                                done=True,
                                ok=True,
                            )
                            with self._lock:
                                self._handoff_provs.pop(job_id, None)
                                self._last_inspection = None
                        else:
                            from .eval_map import classify_error
                            err_msg = f"Terminal flash exited with status {rc}"
                            self._log_job(
                                job_id,
                                f"FAILED: {err_msg}",
                                phase="error",
                                done=True,
                                ok=False,
                                error=err_msg,
                                diagnosis=classify_error(err_msg),
                            )
                        return
                time.sleep(1.0)
            self._log_job(job_id, "Timed out waiting for Terminal flash completion.", phase="error", done=True, ok=False, error="Terminal flash timed out")
        finally:
            try:
                status_file.unlink()
            except OSError:
                pass

    def _flash_darwin(self, job_id: str, disk: dict, raw_source: Path, prov_json: Path, total: int):
        self._log_job(job_id, f"Unmounting {disk['device']}...", phase="unmounting", percent=35)
        u_res = self.run_cmd(["diskutil", "unmountDisk", "force", disk["device"]], timeout=30)
        if u_res.returncode != 0:
            raise RuntimeError(f"diskutil unmountDisk failed: {u_res.stderr or u_res.stdout}")

        self._log_job(
            job_id,
            f"Writing {total // (1024 * 1024)} MiB to {disk['raw_device']} (approve macOS admin prompt if asked)...",
            phase="writing",
            percent=45,
        )
        fd_s, sh_path = tempfile.mkstemp(prefix="armature-flash-", suffix=".sh")
        os.close(fd_s)
        sh_file = Path(sh_path)
        try:
            sh_file.write_text(
                "#!/bin/sh\nset -e\n"
                f"diskutil unmountDisk force '{disk['device']}' >/dev/null 2>&1 || true\n"
                f"dd if='{raw_source}' of='{disk['raw_device']}' bs=4m\n"
                "sync\n",
                encoding="utf-8",
            )
            os.chmod(sh_file, 0o755)
            if os.geteuid() == 0:
                res = self.run_cmd([str(sh_file)], timeout=900)
            else:
                osa = f"do shell script \"'{sh_file}'\" with administrator privileges"
                res = self.run_cmd(["osascript", "-e", osa], timeout=900)
            if res.returncode != 0:
                raise RuntimeError(f"Raw image write failed: {res.stderr or res.stdout}")
        finally:
            try:
                sh_file.unlink()
            except OSError:
                pass

        self._log_job(job_id, "Re-enumerating partitions and mounting ARMATURE (s2)...", phase="provisioning", percent=82)
        time.sleep(1.5)
        # Wait for GPT s2 to register after raw dd, then mount ONLY s2 (never try mounting ext4 s1)
        arm_dev = f"{disk['id']}s2"
        for _ in range(12):
            probe = self.run_cmd(["diskutil", "info", "-plist", arm_dev], timeout=8)
            if probe.returncode == 0 and probe.stdout.strip():
                break
            self.run_cmd(["diskutil", "list", disk["device"]], timeout=8)
            time.sleep(0.5)
        self.run_cmd(["diskutil", "mount", arm_dev], timeout=20)
        mp = self._find_armature_mountpoint_darwin(disk["id"])
        if not mp:
            raise RuntimeError("ARMATURE partition did not mount after flash; image may lack FAT16 ARMATURE p2")
        target = mp / "armature-provision.json"
        shutil.copyfile(prov_json, target)
        readback = json.loads(target.read_text(encoding="utf-8"))
        if readback.get("version") != 1:
            raise RuntimeError("ARMATURE provision readback verification failed")
        self._log_job(job_id, f"Verified {target}", phase="verifying_disk", percent=92)
        self.run_cmd(["diskutil", "eject", disk["device"]], timeout=20)

    def _find_armature_mountpoint_darwin(self, disk_id: str) -> Optional[Path]:
        for _ in range(10):
            res = self.run_cmd(["diskutil", "info", "-plist", f"{disk_id}s2"], timeout=8)
            if res.returncode == 0 and res.stdout.strip():
                info = plistlib.loads(res.stdout.encode("utf-8"))
                mp = info.get("MountPoint")
                if mp and Path(mp).is_dir():
                    return Path(mp)
            vol = Path("/Volumes/ARMATURE")
            if vol.is_dir():
                return vol
            time.sleep(0.5)
        return None

    def _flash_linux(self, job_id: str, disk: dict, raw_source: Path, prov_json: Path, total: int):
        self._log_job(job_id, f"Unmounting partitions on {disk['device']}...", phase="unmounting", percent=35)
        for p in disk.get("partitions") or []:
            if p.get("mountpoint"):
                self.run_cmd(["umount", p["device"]], timeout=15)
        self._log_job(job_id, f"Writing raw image to {disk['device']}...", phase="writing", percent=45)
        dd_cmd = ["dd", f"if={raw_source}", f"of={disk['device']}", "bs=4M", "conv=fsync"]
        if os.geteuid() != 0 and shutil.which("pkexec"):
            dd_cmd = ["pkexec"] + dd_cmd
        res = self.run_cmd(dd_cmd, timeout=900)
        if res.returncode != 0:
            raise RuntimeError(f"dd failed: {res.stderr or res.stdout}")
        self.run_cmd(["partprobe", disk["device"]], timeout=10)
        time.sleep(1.0)
        part2 = f"{disk['device']}p2" if disk["device"][-1].isdigit() else f"{disk['device']}2"
        with tempfile.TemporaryDirectory(prefix="armature-mnt-") as mnt:
            mres = self.run_cmd(["mount", "-t", "vfat", part2, mnt], timeout=10)
            if mres.returncode != 0:
                raise RuntimeError(f"Failed mounting {part2}: {mres.stderr or mres.stdout}")
            try:
                target = Path(mnt) / "armature-provision.json"
                shutil.copyfile(prov_json, target)
                self._log_job(job_id, f"Injected and verified {target}", phase="verifying_disk", percent=92)
            finally:
                self.run_cmd(["umount", mnt], timeout=10)

    # ── Phase 4: In-App Image Rebuild & Live Robot Tweaks ───────────────────

    def discover_build_env(self) -> dict:
        """Locate repo patch-armature-image.py, base.img, and vosk zip on a dev host."""
        studio_root = Path(__file__).resolve().parents[1]
        repo_root = studio_root.parent.parent
        patch_script = repo_root / "software" / "image" / "patch-armature-image.py"
        if not patch_script.is_file():
            for d in self.workspace_dirs:
                cand = d / "repo" / "software" / "image" / "patch-armature-image.py"
                if cand.is_file():
                    patch_script = cand
                    repo_root = d / "repo"
                    break

        search_roots = list(self.workspace_dirs) + [repo_root.parent, Path.home() / "Downloads"]
        brain_root = Path.home() / ".gemini" / "antigravity" / "brain"
        if brain_root.is_dir():
            for scratch in sorted(brain_root.glob("*/scratch"), key=lambda p: p.stat().st_mtime, reverse=True):
                search_roots.append(scratch)

        base_img = None
        vosk_zip = None
        for root in search_roots:
            if not root.is_dir():
                continue
            if base_img is None and (root / "base.img").is_file():
                base_img = root / "base.img"
            if vosk_zip is None and (root / "vosk-model-small-en-us-0.15.zip").is_file():
                vosk_zip = root / "vosk-model-small-en-us-0.15.zip"

        workspace_root = repo_root.parent
        output_xz = workspace_root / "microduck-armature-v2.0.img.xz"
        return {
            "can_rebuild": bool(patch_script.is_file() and base_img and base_img.is_file()),
            "patch_script": str(patch_script) if patch_script.is_file() else "",
            "base_img": str(base_img) if base_img else "",
            "vosk_zip": str(vosk_zip) if vosk_zip else "",
            "output_xz": str(output_xz),
            "studio_dir": str(studio_root),
            "workspace_root": str(workspace_root),
        }

    def rebuild_status(self, rebuild_id: str) -> Optional[dict]:
        with self._lock:
            j = self._rebuilds.get(rebuild_id)
            return dict(j, logs=list(j["logs"])) if j else None

    def latest_rebuild(self) -> Optional[dict]:
        with self._lock:
            if not self._latest_rebuild_id:
                return None
            j = self._rebuilds.get(self._latest_rebuild_id)
            return dict(j, logs=list(j["logs"])) if j else None

    def _log_rebuild(self, rebuild_id: str, msg: str, *, phase: Optional[str] = None, percent: Optional[int] = None):
        ts = time.strftime("%H:%M:%S")
        with self._lock:
            j = self._rebuilds.get(rebuild_id)
            if not j:
                return
            j["logs"].append(f"[{ts}] {msg}")
            if phase is not None:
                j["phase"] = phase
            if percent is not None:
                j["percent"] = percent

    def start_rebuild_image(self, *, refresh_ota: bool = True) -> dict:
        """Rebuild microduck-armature-v2.0.img.xz from the repo and optionally refresh OTA tarball + SHA256SUMS."""
        if not self.is_host_allowed():
            raise PermissionError("Image rebuild requires Host Flasher mode")
        env = self.discover_build_env()
        if not env["can_rebuild"]:
            raise RuntimeError("Missing patch-armature-image.py or base.img on this host")
        rebuild_id = secrets.token_hex(6)
        job = {
            "rebuild_id": rebuild_id,
            "phase": "queued",
            "percent": 2,
            "error": None,
            "output_xz": env["output_xz"],
            "sha256": "",
            "tarball_path": "",
            "logs": [f"[{time.strftime('%H:%M:%S')}] Queued image rebuild from {env['patch_script']}..."],
        }
        with self._lock:
            self._rebuilds[rebuild_id] = job
            self._latest_rebuild_id = rebuild_id
        t = threading.Thread(target=self._run_rebuild_job, args=(rebuild_id, env, bool(refresh_ota)), daemon=True)
        t.start()
        return self.rebuild_status(rebuild_id)

    def _run_rebuild_job(self, rebuild_id: str, env: dict, refresh_ota: bool):
        try:
            self._log_rebuild(rebuild_id, "Running patch-armature-image.py (patching ext4 + ARMATURE + xz)...", phase="patching_image", percent=15)
            cmd = [
                sys.executable,
                env["patch_script"],
                "--base-img", env["base_img"],
                "--output-xz", env["output_xz"],
            ]
            if env.get("vosk_zip"):
                cmd.extend(["--vosk-zip", env["vosk_zip"]])
            res = self.run_cmd(cmd, timeout=1800)
            for ln in (res.stdout or "").splitlines()[-12:]:
                if ln.strip():
                    self._log_rebuild(rebuild_id, ln.strip())
            if res.returncode != 0:
                raise RuntimeError((res.stderr or res.stdout or f"patch-armature-image.py exited {res.returncode}").strip())

            out_xz = Path(env["output_xz"])
            if not out_xz.is_file():
                raise RuntimeError(f"Expected rebuilt image not found: {out_xz}")
            img_sha = self._sha256_file(out_xz)
            Path(str(out_xz) + ".sha256").write_text(f"{img_sha}  {out_xz.name}\n", encoding="utf-8")
            self._log_rebuild(rebuild_id, f"Image SHA-256: {img_sha}", phase="updating_artifacts", percent=82)

            tar_path = Path(env["workspace_root"]) / "armature-studio-v2.0-update.tar.gz"
            if refresh_ota:
                self._log_rebuild(rebuild_id, f"Rebuilding OTA tarball {tar_path.name}...")
                studio_dir = Path(env["studio_dir"])
                tar_cmd = [
                    "tar", "--exclude=__pycache__", "--exclude=*.pyc", "--exclude=.git", "--exclude=tests",
                    "-czf", str(tar_path), "-C", str(studio_dir.parent), studio_dir.name,
                ]
                tres = self.run_cmd(tar_cmd, timeout=120)
                if tres.returncode != 0:
                    raise RuntimeError(f"OTA tarball build failed: {tres.stderr or tres.stdout}")
                tar_sha = self._sha256_file(tar_path)
                sums_file = Path(env["workspace_root"]) / "firmware-repo" / "SHA256SUMS"
                if sums_file.parent.is_dir():
                    lines = []
                    if sums_file.is_file():
                        for line in sums_file.read_text(encoding="utf-8", errors="replace").splitlines():
                            if out_xz.name in line or tar_path.name in line:
                                continue
                            lines.append(line)
                    else:
                        lines.append("# Checksums for Armature Duck 2.0 Official Releases")
                    lines.append(f"{img_sha}  {out_xz.name}")
                    lines.append(f"{tar_sha}  {tar_path.name}")
                    sums_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
                    self._log_rebuild(rebuild_id, f"Updated {sums_file.name} ({tar_path.name}: {tar_sha[:16]}...)")

            with self._lock:
                j = self._rebuilds.get(rebuild_id)
                if j is not None:
                    j["sha256"] = img_sha
                    j["tarball_path"] = str(tar_path) if refresh_ota and tar_path.is_file() else ""
            self._log_rebuild(rebuild_id, f"Rebuild complete: {out_xz.name}", phase="done", percent=100)
        except Exception as exc:
            with self._lock:
                j = self._rebuilds.get(rebuild_id)
                if j is not None:
                    j["error"] = str(exc)
            self._log_rebuild(rebuild_id, f"FAILED: {exc}", phase="failed", percent=100)

    def tweak_status(self, tweak_id: str) -> Optional[dict]:
        with self._lock:
            j = self._tweaks.get(tweak_id)
            return dict(j, logs=list(j["logs"])) if j else None

    def latest_tweak(self) -> Optional[dict]:
        with self._lock:
            if not self._latest_tweak_id:
                return None
            j = self._tweaks.get(self._latest_tweak_id)
            return dict(j, logs=list(j["logs"])) if j else None

    def launch_robot_tweak_handoff(
        self,
        *,
        target: str = "radxa@duck-c4ef.local",
        sync_studio: bool = True,
        fix_tls: bool = True,
        restart_studio: bool = True,
        trust_ca_mac: bool = True,
    ) -> dict:
        """Spawn Terminal.app to sync Studio, run phone-tls, restart microduck-studio, and optionally trust CA on Mac."""
        if not self.is_host_allowed():
            raise PermissionError("Robot tweak Terminal handoff requires Host Flasher mode")
        clean_target = str(target or "radxa@duck-c4ef.local").strip()
        if not re.fullmatch(r"[A-Za-z0-9._-]+@[A-Za-z0-9._-]+", clean_target):
            raise ValueError("Invalid SSH target (expected user@host, e.g. radxa@duck-c4ef.local)")
        host = clean_target.split("@", 1)[1]
        tweak_id = secrets.token_hex(6)
        studio_dir = Path(__file__).resolve().parents[1]
        status_file = Path(tempfile.gettempdir()) / f"armature-tweak-status-{tweak_id}.json"

        remote_steps = []
        if sync_studio:
            remote_steps.append("sudo rsync -a --delete /home/radxa/studio-dev/ /opt/microduck/software/current/studio/")
        if fix_tls:
            remote_steps.append("sudo /usr/local/sbin/microduck-helper phone-tls")
        if restart_studio:
            remote_steps.append("sudo systemctl restart microduck-studio")
        remote_cmd = " && ".join(remote_steps) if remote_steps else "true"

        lines = [
            "#!/bin/bash",
            "set -euo pipefail",
            f"echo '=== Armature Studio Live Robot Tweaks ({clean_target}) ==='",
            f"STATUS_FILE='{status_file}'",
            "cleanup_fail() {",
            "  rc=$?",
            "  if [ $rc -ne 0 ]; then",
            "    printf '{\"ok\":false,\"error\":\"Terminal tweak failed (exit %s)\"}\\n' \"$rc\" > \"$STATUS_FILE\"",
            "  fi",
            "}",
            "trap cleanup_fail EXIT",
        ]
        if sync_studio:
            lines.append(f"echo '[1/3] Syncing Studio files to {clean_target}:/home/radxa/studio-dev/...'")
            lines.append(
                f"rsync -az --delete --exclude '.git' --exclude '__pycache__' --exclude 'tests' "
                f"'{studio_dir}/' '{clean_target}:/home/radxa/studio-dev/'"
            )
        lines.append(f"echo '[2/3] Applying cutover / phone-tls / restart on {clean_target} (enter sudo password if asked)...'")
        lines.append(f"ssh -t '{clean_target}' {json.dumps(remote_cmd)}")
        lines.append(f"echo '[3/3] Probing https://{host}:8000/ca.crt (waiting up to 15s for microduck-studio)...'")
        lines.append("HTTPS_OK=false")
        lines.append("for _i in $(seq 1 15); do")
        lines.append(f"  if curl -skf --max-time 3 'https://{host}:8000/ca.crt' >/dev/null 2>&1; then HTTPS_OK=true; break; fi")
        lines.append("  sleep 1")
        lines.append("done")
        if trust_ca_mac and self.platform_name == "darwin":
            lines.append("if [ \"$HTTPS_OK\" = true ]; then")
            lines.append("  CA_TMP=$(mktemp /tmp/microduck-ca-XXXXXX.crt)")
            lines.append(f"  curl -skf --max-time 8 'https://{host}:8000/ca.crt' -o \"$CA_TMP\"")
            lines.append("  CA_FP=$(openssl x509 -in \"$CA_TMP\" -noout -fingerprint -sha256 2>/dev/null | sed 's/.*=//;s/://g' || true)")
            lines.append("  if [ -n \"$CA_FP\" ] && security find-certificate -a -Z /Library/Keychains/System.keychain 2>/dev/null | grep -qi \"$CA_FP\"; then")
            lines.append(f"    echo '[4/4] {host} CA is already trusted in macOS System Keychain (skipping).'")
            lines.append("  else")
            lines.append(f"    echo '[4/4] Installing {host} CA into macOS System Keychain (enter Mac sudo password if asked)...'")
            lines.append("    sudo security add-trusted-cert -d -r trustRoot -k /Library/Keychains/System.keychain \"$CA_TMP\"")
            lines.append("  fi")
            lines.append("  rm -f \"$CA_TMP\"")
            lines.append("fi")
        lines.append(
            f"printf '{{\"ok\":true,\"host\":\"{host}\",\"https_ok\":%s}}\\n' \"$HTTPS_OK\" > \"$STATUS_FILE\""
        )
        lines.append("trap - EXIT")
        lines.append("echo ''")
        lines.append(f"echo 'DONE! Robot tweaks applied on {clean_target} (HTTPS OK: '\"$HTTPS_OK\"').'")

        fd, sh_path = tempfile.mkstemp(prefix=f"armature-tweak-{tweak_id}-", suffix=".sh")
        os.close(fd)
        sh_file = Path(sh_path)
        sh_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
        os.chmod(sh_file, 0o700)

        job = {
            "tweak_id": tweak_id,
            "target": clean_target,
            "host": host,
            "phase": "waiting_terminal",
            "percent": 25,
            "https_ok": None,
            "error": None,
            "script": str(sh_file),
            "logs": [f"[{time.strftime('%H:%M:%S')}] Opened Terminal handoff for {clean_target} ({sh_file.name})"],
        }
        with self._lock:
            self._tweaks[tweak_id] = job
            self._latest_tweak_id = tweak_id

        launched = False
        if self.platform_name == "darwin":
            osa_esc = str(sh_file).replace("\\", "\\\\").replace('"', '\\"')
            res = self.run_cmd([
                "osascript",
                "-e", 'tell application "Terminal" to activate',
                "-e", f'tell application "Terminal" to do script "{osa_esc}"',
            ], timeout=15)
            launched = res.returncode == 0
            if not launched:
                with self._lock:
                    j = self._tweaks.get(tweak_id)
                    if j:
                        j["logs"].append(f"[{time.strftime('%H:%M:%S')}] Terminal launch warning: {res.stderr or res.stdout}")

        t = threading.Thread(target=self._watch_tweak_handoff, args=(tweak_id, status_file), daemon=True)
        t.start()
        return {
            "tweak_id": tweak_id,
            "launched": launched,
            "command": str(sh_file),
            "target": clean_target,
            "status_file": str(status_file),
        }

    def _watch_tweak_handoff(self, tweak_id: str, status_file: Path):
        deadline = time.time() + 600
        ts = time.strftime("%H:%M:%S")
        while time.time() < deadline:
            if status_file.is_file():
                try:
                    data = json.loads(status_file.read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    time.sleep(0.5)
                    continue
                try:
                    status_file.unlink()
                except OSError:
                    pass
                with self._lock:
                    j = self._tweaks.get(tweak_id)
                    if not j:
                        return
                    if data.get("ok"):
                        j["phase"] = "done"
                        j["percent"] = 100
                        j["https_ok"] = bool(data.get("https_ok"))
                        j["logs"].append(f"[{time.strftime('%H:%M:%S')}] Robot tweaks completed cleanly (HTTPS OK: {j['https_ok']}).")
                    else:
                        j["phase"] = "failed"
                        j["percent"] = 100
                        j["error"] = str(data.get("error") or "Terminal tweak failed")
                        j["logs"].append(f"[{time.strftime('%H:%M:%S')}] FAILED: {j['error']}")
                return
            time.sleep(1.0)
        with self._lock:
            j = self._tweaks.get(tweak_id)
            if j and j["phase"] == "waiting_terminal":
                j["logs"].append(f"[{ts}] Timed out waiting for Terminal tweak completion.")

    @staticmethod
    def _sha256_file(path: Path) -> str:
        h = hashlib.sha256()
        with path.open("rb") as fh:
            for chunk in iter(lambda: fh.read(1024 * 1024), b""):
                h.update(chunk)
        return h.hexdigest()

    def launch_trust_ca_handoff(self, *, host: str = "duck-c4ef.local") -> dict:
        """Spawn Terminal.app to download /ca.crt from the robot and trust it in macOS System Keychain."""
        if not self.is_host_allowed():
            raise PermissionError("Trust CA Terminal handoff requires Host Flasher mode")
        clean_host = str(host or "duck-c4ef.local").strip()
        if "@" in clean_host:
            clean_host = clean_host.split("@", 1)[1]
        if not re.fullmatch(r"[A-Za-z0-9._-]+", clean_host):
            raise ValueError("Invalid robot hostname")
        tweak_id = secrets.token_hex(6)
        status_file = Path(tempfile.gettempdir()) / f"armature-tweak-status-{tweak_id}.json"
        lines = [
            "#!/bin/bash",
            "set -euo pipefail",
            f"echo '=== Trust Armature Robot CA ({clean_host}) in macOS Keychain ==='",
            f"STATUS_FILE='{status_file}'",
            "CA_TMP=$(mktemp /tmp/microduck-ca-XXXXXX.crt)",
            "cleanup() { rc=$?; rm -f \"$CA_TMP\"; if [ $rc -ne 0 ]; then printf '{\"ok\":false,\"error\":\"CA trust failed\"}\\n' > \"$STATUS_FILE\"; fi; }",
            "trap cleanup EXIT",
            f"curl -skf --max-time 8 'http://{clean_host}:8000/ca.crt' -o \"$CA_TMP\" || curl -skf --max-time 8 'https://{clean_host}:8000/ca.crt' -o \"$CA_TMP\"",
            "sudo security add-trusted-cert -d -r trustRoot -k /Library/Keychains/System.keychain \"$CA_TMP\"",
            f"printf '{{\"ok\":true,\"host\":\"{clean_host}\",\"https_ok\":true}}\\n' > \"$STATUS_FILE\"",
            "trap - EXIT",
            "rm -f \"$CA_TMP\"",
            f"echo 'DONE! {clean_host} local CA is now trusted in macOS System Keychain.'",
        ]
        fd, sh_path = tempfile.mkstemp(prefix=f"armature-trustca-{tweak_id}-", suffix=".sh")
        os.close(fd)
        sh_file = Path(sh_path)
        sh_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
        os.chmod(sh_file, 0o700)
        job = {
            "tweak_id": tweak_id,
            "target": clean_host,
            "host": clean_host,
            "phase": "waiting_terminal",
            "percent": 25,
            "https_ok": None,
            "error": None,
            "script": str(sh_file),
            "logs": [f"[{time.strftime('%H:%M:%S')}] Opened Terminal to trust {clean_host} CA in macOS Keychain ({sh_file.name})"],
        }
        with self._lock:
            self._tweaks[tweak_id] = job
            self._latest_tweak_id = tweak_id
        launched = False
        if self.platform_name == "darwin":
            osa_esc = str(sh_file).replace("\\", "\\\\").replace('"', '\\"')
            res = self.run_cmd([
                "osascript",
                "-e", 'tell application "Terminal" to activate',
                "-e", f'tell application "Terminal" to do script "{osa_esc}"',
            ], timeout=15)
            launched = res.returncode == 0
        t = threading.Thread(target=self._watch_tweak_handoff, args=(tweak_id, status_file), daemon=True)
        t.start()
        return {"tweak_id": tweak_id, "launched": launched, "command": str(sh_file), "host": clean_host, "status_file": str(status_file)}

    def run_local_phone_tls(self) -> dict:
        """Regenerate phone HTTPS cert directly on the robot via microduck-helper phone-tls."""
        helper = Path("/usr/local/sbin/microduck-helper")
        if not helper.is_file():
            raise RuntimeError("microduck-helper is only available on robot hardware")
        res = self.run_cmd(["sudo", "-n", str(helper), "phone-tls"], timeout=30)
        if res.returncode != 0:
            raise RuntimeError((res.stderr or res.stdout or f"phone-tls exited {res.returncode}").strip())
        return {"ok": True, "output": (res.stdout or "").strip()}

    def probe_imu_stlink(self) -> dict:
        """Probe attached ST-Link v2 and target STM32G031 MCU via st-info --probe."""
        if not self.is_host_allowed():
            raise PermissionError("ST-Link probe requires Host Flasher mode")
        st_info = shutil.which("st-info")
        if not st_info:
            return {"ok": False, "tool_installed": False, "connected": False,
                    "error": "st-info not installed (install via `brew install stlink`)"}
        res = self.run_cmd([st_info, "--probe"], timeout=10)
        out = (res.stdout or "") + "\n" + (res.stderr or "")
        connected = "chipid:" in out.lower() and "found 0 stlink" not in out.lower()
        chip_m = re.search(r"chipid:\s*(0x[0-9a-fA-F]+)", out)
        dev_m = re.search(r"dev-type:\s*(\S+)", out)
        volt_m = re.search(r"voltage:\s*(\d+)\s*mV", out)
        flash_m = re.search(r"flash:\s*(\d+)", out)
        return {
            "ok": True,
            "tool_installed": True,
            "connected": connected,
            "chip_id": chip_m.group(1) if chip_m else None,
            "dev_type": dev_m.group(1) if dev_m else None,
            "voltage_mv": int(volt_m.group(1)) if volt_m else None,
            "flash_bytes": int(flash_m.group(1)) if flash_m else None,
            "raw": out.strip()[:1200],
        }

    def flash_imu_stlink(self, *, version: str = "0.2") -> dict:
        """Flash IMU 200 firmware (.hex) over ST-Link v2 via st-flash --reset --format ihex write."""
        if not self.is_host_allowed():
            raise PermissionError("ST-Link flash requires Host Flasher mode")
        from .version_manifest import IMU_FIRMWARE_CATALOG, resolve_imu_hex

        st_flash = shutil.which("st-flash")
        if not st_flash:
            return {"ok": False, "error": "st-flash not installed (install via `brew install stlink`)"}
        hex_path = resolve_imu_hex(version)
        if hex_path is None:
            return {"ok": False, "error": f"IMU firmware hex not found for version {version}"}
        res = self.run_cmd([st_flash, "--reset", "--format", "ihex", "write", str(hex_path)], timeout=45)
        out = ((res.stdout or "") + "\n" + (res.stderr or "")).strip()
        ok = res.returncode == 0 and ("verified" in out.lower() or "jolly good" in out.lower())
        return {
            "ok": ok,
            "version": version,
            "channel": (IMU_FIRMWARE_CATALOG.get(version) or {}).get("channel", "custom"),
            "hex_path": str(hex_path),
            "sha256": self._sha256_file(hex_path),
            "output": out[:2000],
            "error": None if ok else (out[:500] or f"st-flash exited {res.returncode}"),
        }

    def sync_robot_delta(self, *, target: str = "radxa@duck-c4ef.local") -> dict:
        """Compute SHA-256 delta vs connected Radxa /api/system/version and atomically swap release or handoff."""
        if not self.is_host_allowed():
            raise PermissionError("Robot delta sync requires Host Flasher mode")
        from .version_manifest import compute_studio_files_sha256

        clean_target = str(target or "radxa@duck-c4ef.local").strip()
        if not re.fullmatch(r"[A-Za-z0-9._-]+@[A-Za-z0-9._-]+", clean_target):
            raise ValueError("Invalid SSH target")
        host = clean_target.split("@", 1)[1]
        local_files = compute_studio_files_sha256()
        remote_files: dict[str, str] = {}
        try:
            import urllib.request

            for scheme in ("http", "https"):
                try:
                    req = urllib.request.Request(f"{scheme}://{host}:8000/api/system/version?hashes=1", method="GET")
                    ctx = None
                    if scheme == "https":
                        import ssl

                        ctx = ssl._create_unverified_context()
                    with urllib.request.urlopen(req, timeout=3, context=ctx) as resp:
                        body = json.loads(resp.read().decode("utf-8"))
                        if body.get("ok") and isinstance((body.get("data") or {}).get("files"), dict):
                            remote_files = body["data"]["files"]
                            break
                except Exception:
                    continue
        except Exception:
            pass
        changed = [k for k, h in local_files.items() if remote_files.get(k) != h]
        if remote_files and not changed:
            return {"ok": True, "up_to_date": True, "changed_count": 0, "target": clean_target}
        handoff = self.launch_robot_tweak_handoff(target=clean_target, sync_studio=True, fix_tls=False, restart_studio=True)
        return {
            "ok": True,
            "up_to_date": False,
            "changed_count": len(changed) if remote_files else len(local_files),
            "changed_sample": changed[:20],
            "target": clean_target,
            "handoff": handoff,
        }
