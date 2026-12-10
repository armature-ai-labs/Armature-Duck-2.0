#!/usr/bin/env python3
"""Patch base Rockchip/Armbian Microduck raw disk image into Armature Duck 2.0 (English-only).

Runs cleanly on macOS using e2fsprogs (`e2fsck`, `debugfs`), `/sbin/newfs_msdos`, `hdiutil`,
and `xz` without needing Linux root or ext4 loopback mounts.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import shutil
import struct
import subprocess
import tempfile
import uuid
import zipfile
import zlib
from pathlib import Path

IMAGE_DIR = Path(__file__).resolve().parent
REPO_DIR = IMAGE_DIR.parent.parent
WORKSPACE_DIR = REPO_DIR.parent
DEFAULT_BASE_IMG = Path(os.environ.get(
    "ARMATURE_BASE_IMG",
    "/Users/inspire/.gemini/antigravity/brain/6448f38f-b90c-4aef-bfe8-c1ffb6dfd9ed/scratch/base.img",
))
DEFAULT_VOSK_ZIP = Path(os.environ.get(
    "ARMATURE_VOSK_ZIP",
    "/Users/inspire/.gemini/antigravity/brain/6448f38f-b90c-4aef-bfe8-c1ffb6dfd9ed/scratch/vosk-model-small-en-us-0.15.zip",
))
DEFAULT_WORK_IMG = Path(os.environ.get(
    "ARMATURE_WORK_IMG",
    "/Users/inspire/.gemini/antigravity/brain/6448f38f-b90c-4aef-bfe8-c1ffb6dfd9ed/scratch/armature-v2.1.img",
))
DEFAULT_OUTPUT_XZ = WORKSPACE_DIR / "microduck-armature-v2.1.img.xz"

VOSK_MODEL_NAME = "vosk-model-small-en-us-0.15"
VOSK_MODEL_SHA256 = "30f26242c4eb449f948e42cb302dd7a686cb29a3423a8367f99ff41780942498"

P2_START_LBA = 22528
P2_END_LBA = 30719  # 8192 sectors = 4 MiB, safely before p1 @ LBA 32768
SECTOR_SIZE = 512
P2_TYPE_GUID = uuid.UUID("EBD0A0A2-B9E5-4433-87C0-68B6B72699C7").bytes_le
P2_PART_GUID = uuid.uuid5(uuid.NAMESPACE_DNS, "armature-microduck-v2.0-provision-p2").bytes_le

DEBUGFS = "/opt/homebrew/opt/e2fsprogs/sbin/debugfs"
E2FSCK = "/opt/homebrew/opt/e2fsprogs/sbin/e2fsck"
NEWFS_MSDOS = "/sbin/newfs_msdos"

STUDIO_EXCLUDES = {"tests", "dev", "__pycache__", ".git", ".pytest_cache"}
BINARY_EXCLUDES = {".DS_Store"}


def run(cmd: list[str], *, check: bool = True, capture: bool = True) -> subprocess.CompletedProcess[str]:
    proc = subprocess.run(cmd, text=True, capture_output=capture)
    if check and proc.returncode != 0:
        raise RuntimeError(
            f"Command failed ({proc.returncode}): {' '.join(cmd)}\n"
            f"stdout: {proc.stdout}\nstderr: {proc.stderr}"
        )
    return proc


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def install_armature_fat16_partition(img_path: Path) -> None:
    """Format LBA 22528..30719 as FAT16 labeled ARMATURE and add GPT Partition 2 + update CRCs."""
    p2_sectors = P2_END_LBA - P2_START_LBA + 1
    p2_bytes = p2_sectors * SECTOR_SIZE
    p2_offset = P2_START_LBA * SECTOR_SIZE

    with tempfile.TemporaryDirectory(prefix="armature_p2_") as tmp:
        fat_file = Path(tmp) / "armature_p2.fat"
        with fat_file.open("wb") as f:
            f.truncate(p2_bytes)
        run([NEWFS_MSDOS, "-F", "16", "-v", "ARMATURE", "-b", str(SECTOR_SIZE), str(fat_file)])
        fat_data = fat_file.read_bytes()
        if len(fat_data) != p2_bytes:
            raise RuntimeError(f"FAT16 size mismatch: {len(fat_data)} != {p2_bytes}")

    with img_path.open("r+b") as f:
        f.seek(0, os.SEEK_END)
        img_size = f.tell()
        total_sectors = img_size // SECTOR_SIZE
        if img_size % SECTOR_SIZE != 0:
            raise RuntimeError(f"Image size {img_size} is not a multiple of {SECTOR_SIZE}")

        # Verify LBA 1 primary GPT header
        f.seek(SECTOR_SIZE)
        hdr = bytearray(f.read(SECTOR_SIZE))
        if hdr[0:8] != b"EFI PART":
            raise RuntimeError("Missing primary GPT signature")
        hdr_size = struct.unpack_from("<I", hdr, 12)[0]
        part_entry_lba = struct.unpack_from("<Q", hdr, 72)[0]
        num_entries = struct.unpack_from("<I", hdr, 80)[0]
        entry_size = struct.unpack_from("<I", hdr, 84)[0]
        p1_start_offset = 32768 * SECTOR_SIZE
        if p2_offset + p2_bytes > p1_start_offset:
            raise RuntimeError("p2 overlaps p1")

        # Confirm target gap is zeroed before overwriting
        f.seek(p2_offset)
        existing_gap = f.read(p2_bytes)
        if any(existing_gap):
            # Allow re-patching only if already FAT/ARMATURE from a previous run
            if b"ARMATURE" not in existing_gap[:1024] and b"FAT16" not in existing_gap[:1024]:
                raise RuntimeError("Target LBA 22528..30719 is non-empty and not an existing ARMATURE partition")

        # Write FAT16 payload
        f.seek(p2_offset)
        f.write(fat_data)

        # Read GPT entries table
        entries_offset = part_entry_lba * SECTOR_SIZE
        entries_len = num_entries * entry_size
        f.seek(entries_offset)
        entries = bytearray(f.read(entries_len))

        # Check partition 1 is active and slot 2 is either empty or already ARMATURE
        slot1_type = entries[0:16]
        if slot1_type == b"\x00" * 16:
            raise RuntimeError("GPT Partition 1 slot is empty")
        slot2 = entries[entry_size : 2 * entry_size]
        slot2_type = slot2[0:16]
        if slot2_type not in (b"\x00" * 16, P2_TYPE_GUID):
            raise RuntimeError(f"GPT Partition 2 slot unexpectedly occupied: {slot2_type.hex()}")

        # Build Partition 2 GPT entry
        new_entry = bytearray(entry_size)
        new_entry[0:16] = P2_TYPE_GUID
        new_entry[16:32] = P2_PART_GUID
        struct.pack_into("<Q", new_entry, 32, P2_START_LBA)
        struct.pack_into("<Q", new_entry, 40, P2_END_LBA)
        struct.pack_into("<Q", new_entry, 48, 0)
        name_utf16 = "ARMATURE".encode("utf-16-le")
        new_entry[56 : 56 + len(name_utf16)] = name_utf16
        entries[entry_size : 2 * entry_size] = new_entry

        entries_crc = zlib.crc32(entries) & 0xFFFFFFFF

        # Update Primary GPT header + entries
        struct.pack_into("<I", hdr, 88, entries_crc)
        struct.pack_into("<I", hdr, 16, 0)
        hdr_crc = zlib.crc32(hdr[:hdr_size]) & 0xFFFFFFFF
        struct.pack_into("<I", hdr, 16, hdr_crc)

        f.seek(entries_offset)
        f.write(entries)
        f.seek(SECTOR_SIZE)
        f.write(hdr)

        # Update Backup GPT header + entries
        backup_hdr_lba = struct.unpack_from("<Q", hdr, 32)[0]
        if backup_hdr_lba != total_sectors - 1:
            raise RuntimeError(f"Unexpected backup GPT LBA {backup_hdr_lba} vs {total_sectors - 1}")
        f.seek(backup_hdr_lba * SECTOR_SIZE)
        bhdr = bytearray(f.read(SECTOR_SIZE))
        if bhdr[0:8] != b"EFI PART":
            raise RuntimeError("Missing backup GPT signature")
        b_entry_lba = struct.unpack_from("<Q", bhdr, 72)[0]
        bhdr_size = struct.unpack_from("<I", bhdr, 12)[0]
        struct.pack_into("<I", bhdr, 88, entries_crc)
        struct.pack_into("<I", bhdr, 16, 0)
        bhdr_crc = zlib.crc32(bhdr[:bhdr_size]) & 0xFFFFFFFF
        struct.pack_into("<I", bhdr, 16, bhdr_crc)

        f.seek(b_entry_lba * SECTOR_SIZE)
        f.write(entries)
        f.seek(backup_hdr_lba * SECTOR_SIZE)
        f.write(bhdr)


class Ext4Inspector:
    """Read-only directory cache via debugfs for clean delete/overwrite planning."""

    LINE_RE = re.compile(
        r"^\s*\d+\s+([0-7]+)\s+\(\d+\)\s+\d+\s+\d+\s+\d+\s+.*?\s(\S.*)$"
    )

    def __init__(self, part_dev: str):
        self.part_dev = part_dev

    def cat(self, remote_path: str) -> str:
        proc = subprocess.run(
            [DEBUGFS, "-R", f"cat {remote_path}", self.part_dev],
            text=True,
            capture_output=True,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"debugfs cat failed for {remote_path}: {proc.stderr}")
        return proc.stdout

    def exists(self, remote_path: str) -> str | None:
        proc = subprocess.run(
            [DEBUGFS, "-R", f"stat {remote_path}", self.part_dev],
            text=True,
            capture_output=True,
        )
        if "File not found" in proc.stderr or "Type:" not in proc.stdout:
            return None
        for line in proc.stdout.splitlines():
            if "Type:" in line:
                if "directory" in line:
                    return "dir"
                if "symlink" in line:
                    return "link"
                if "regular" in line:
                    return "reg"
        return "other"

    def list_dir(self, remote_dir: str) -> list[tuple[str, str]]:
        proc = subprocess.run(
            [DEBUGFS, "-R", f"ls -l {remote_dir}", self.part_dev],
            text=True,
            capture_output=True,
        )
        if proc.returncode != 0 or "File not found" in proc.stderr or "not a directory" in proc.stderr:
            return []
        entries: list[tuple[str, str]] = []
        for line in proc.stdout.splitlines():
            # e.g. "  72929   40755 (2)      0      0    4096 25-Nov-2026 08:53 ."
            parts = line.split(None, 8)
            if len(parts) < 9:
                continue
            mode_str = parts[1]
            name = parts[8].strip()
            if name in (".", "..") or not name:
                continue
            if mode_str.startswith("4"):
                kind = "dir"
            elif mode_str.startswith("12"):
                kind = "link"
            else:
                kind = "reg"
            entries.append((name, kind))
        return entries

    def walk(self, remote_root: str) -> tuple[list[str], list[str]]:
        """Return (files_and_links, dirs_bottom_up) inside remote_root."""
        files: list[str] = []
        dirs: list[str] = []

        def _visit(cur: str) -> None:
            for name, kind in self.list_dir(cur):
                child = f"{cur.rstrip('/')}/{name}"
                if kind == "dir":
                    _visit(child)
                    dirs.append(child)
                else:
                    files.append(child)

        if self.exists(remote_root) == "dir":
            _visit(remote_root)
        return files, dirs


def copy_clean_tree(src: Path, dst: Path, excludes: set[str]) -> None:
    dst.mkdir(parents=True, exist_ok=True)
    for item in src.iterdir():
        if item.name in excludes or item.name in BINARY_EXCLUDES or item.name.endswith(".pyc"):
            continue
        target = dst / item.name
        if item.is_dir():
            copy_clean_tree(item, target, excludes)
        elif item.is_file():
            shutil.copy2(item, target)


def stage_tree_commands(
    local_root: Path,
    remote_root: str,
    inspector: Ext4Inspector,
    cmds: list[str],
    *,
    preserve_existing_dirs: set[str] | None = None,
    file_mode_override: dict[str, int] | None = None,
) -> None:
    """Generate debugfs commands to sync local_root -> remote_root cleanly."""
    preserve = preserve_existing_dirs or set()
    overrides = file_mode_override or {}

    existing_dirs_cache: dict[str, str | None] = {}
    root_kind = inspector.exists(remote_root)
    if root_kind is None:
        cmds.append(f"mkdir {remote_root}")
        cmds.append(f"set_inode_field {remote_root} mode 040755")
        cmds.append(f"set_inode_field {remote_root} uid 0")
        cmds.append(f"set_inode_field {remote_root} gid 0")
        existing_dirs_cache[remote_root] = "dir"
    else:
        existing_dirs_cache[remote_root] = root_kind

    # Compute desired files and dirs
    desired_dirs: set[str] = set()
    desired_files: dict[str, tuple[Path, int]] = {}
    for dp, _, filenames in os.walk(local_root):
        dp_path = Path(dp)
        rel_dir = dp_path.relative_to(local_root)
        r_dir = remote_root if str(rel_dir) == "." else f"{remote_root}/{rel_dir.as_posix()}"
        if r_dir != remote_root:
            desired_dirs.add(r_dir)
        for fn in sorted(filenames):
            lp = dp_path / fn
            r_file = f"{r_dir}/{fn}"
            mode = overrides.get(r_file)
            if mode is None:
                mode = 0o755 if os.access(lp, os.X_OK) else 0o644
            desired_files[r_file] = (lp, mode)

    # Remove stale files/dirs that are not in preserve
    old_files, old_dirs = inspector.walk(remote_root)
    for rf in old_files:
        top_rel = rf[len(remote_root) :].lstrip("/").split("/", 1)[0]
        if top_rel in preserve:
            continue
        if rf not in desired_files:
            cmds.append(f"rm {rf}")
        elif inspector.exists(rf) is not None:
            cmds.append(f"rm {rf}")
    for rd in old_dirs:
        top_rel = rd[len(remote_root) :].lstrip("/").split("/", 1)[0]
        if top_rel in preserve:
            continue
        if rd not in desired_dirs:
            cmds.append(f"rmdir {rd}")

    # Create missing directories in parent-first order
    for rd in sorted(desired_dirs, key=lambda s: s.count("/")):
        kind = inspector.exists(rd)
        if kind == "dir":
            continue
        if kind is not None:
            cmds.append(f"rm {rd}")
        cmds.append(f"mkdir {rd}")
        cmds.append(f"set_inode_field {rd} mode 040755")
        cmds.append(f"set_inode_field {rd} uid 0")
        cmds.append(f"set_inode_field {rd} gid 0")

    # Write files and apply mode/uid/gid
    for rf in sorted(desired_files):
        lp, mode = desired_files[rf]
        # If file exists under preserve dir or wasn't removed yet, ensure removed before write
        top_rel = rf[len(remote_root) :].lstrip("/").split("/", 1)[0]
        if top_rel in preserve and inspector.exists(rf) is not None:
            cmds.append(f"rm {rf}")
        cmds.append(f"write {lp.as_posix()} {rf}")
        oct_mode = f"0{0o100000 | mode:o}"
        cmds.append(f"set_inode_field {rf} mode {oct_mode}")
        cmds.append(f"set_inode_field {rf} uid 0")
        cmds.append(f"set_inode_field {rf} gid 0")


def remove_tree_commands(remote_root: str, inspector: Ext4Inspector, cmds: list[str]) -> None:
    kind = inspector.exists(remote_root)
    if kind is None:
        return
    if kind != "dir":
        cmds.append(f"rm {remote_root}")
        return
    files, dirs = inspector.walk(remote_root)
    for rf in files:
        cmds.append(f"rm {rf}")
    for rd in dirs:
        cmds.append(f"rmdir {rd}")
    cmds.append(f"rmdir {remote_root}")


def write_single_file(
    cmds: list[str], inspector: Ext4Inspector, local_file: Path, remote_path: str, mode: int = 0o644, created_dirs: set[str] | None = None
) -> None:
    # Ensure parent directory exists
    parts = [p for p in remote_path.split("/") if p][:-1]
    cur = ""
    for part in parts:
        cur = f"{cur}/{part}"
        if (created_dirs is None or cur not in created_dirs) and inspector.exists(cur) is None:
            cmds.append(f'mkdir "{cur}"')
            cmds.append(f'set_inode_field "{cur}" mode 040755')
            cmds.append(f'set_inode_field "{cur}" uid 0')
            cmds.append(f'set_inode_field "{cur}" gid 0')
            if created_dirs is not None:
                created_dirs.add(cur)
    if inspector.exists(remote_path) is not None:
        cmds.append(f'rm "{remote_path}"')
    cmds.append(f'write "{local_file.as_posix()}" "{remote_path}"')
    cmds.append(f'set_inode_field "{remote_path}" mode 0{0o100000 | mode:o}')
    cmds.append(f'set_inode_field "{remote_path}" uid 0')
    cmds.append(f'set_inode_field "{remote_path}" gid 0')


def patch_p1_ext4(part_dev: str, vosk_zip: Path) -> None:
    """Apply all Armature v2.0 + English-only patches to ext4 Partition 1."""
    if sha256_file(vosk_zip) != VOSK_MODEL_SHA256:
        raise RuntimeError(f"Vosk zip SHA256 mismatch for {vosk_zip}")

    run([E2FSCK, "-f", "-y", part_dev], check=False)
    inspector = Ext4Inspector(part_dev)

    with tempfile.TemporaryDirectory(prefix="armature_stage_") as tmp_str:
        tmp = Path(tmp_str)
        cmds: list[str] = []

        # 1. Stage cleaned Studio runtime (preserve existing /deps in base image)
        studio_stage = tmp / "studio"
        studio_src = REPO_DIR / "software" / "studio"
        studio_stage.mkdir(parents=True, exist_ok=True)
        for item_name in ("run.py", "README.md", "LICENSE"):
            src_f = studio_src / item_name
            if src_f.is_file():
                shutil.copy2(src_f, studio_stage / item_name)
        for sub_name in ("studio", "web", "deploy"):
            if (studio_src / sub_name).is_dir():
                copy_clean_tree(studio_src / sub_name, studio_stage / sub_name, STUDIO_EXCLUDES)

        stage_tree_commands(
            studio_stage,
            "/opt/microduck/software/releases/2026.11.25/studio",
            inspector,
            cmds,
            preserve_existing_dirs={"deps", "run.py"},
            file_mode_override={
                "/opt/microduck/software/releases/2026.11.25/studio/run.py": 0o644,
            },
        )

        # 2. Stage cleaned duck-echo runtime Python files
        echo_stage = tmp / "duck-echo"
        echo_stage.mkdir(parents=True, exist_ok=True)
        echo_src = REPO_DIR / "software" / "duck-echo"
        for py_file in echo_src.glob("*.py"):
            if py_file.name.startswith("test_"):
                continue
            shutil.copy2(py_file, echo_stage / py_file.name)
        if (echo_src / "duck-echo.service").is_file():
            shutil.copy2(echo_src / "duck-echo.service", echo_stage / "duck-echo.service")
        stage_tree_commands(echo_stage, "/opt/microduck/software/releases/2026.11.25/duck-echo", inspector, cmds)

        # 2b. Update suite-version.json SHA-256 digests so voice-guard.py passes on duck-echo.service
        suite_remote = "/opt/microduck/software/releases/2026.11.25/suite-version.json"
        try:
            suite_raw = inspector.cat(suite_remote)
            suite_doc = __import__("json").loads(suite_raw)
        except Exception:
            suite_doc = {"contracts": {"padd_mapping": 1}, "files": {}}
        files_map = suite_doc.setdefault("files", {})
        for prefix, local_dir in (("duck-echo", echo_stage), ("studio", studio_stage)):
            for p in sorted(local_dir.rglob("*")):
                if p.is_file():
                    rel = f"{prefix}/{p.relative_to(local_dir).as_posix()}"
                    if rel in files_map or prefix == "duck-echo":
                        files_map[rel] = sha256_file(p)
        suite_local = tmp / "suite-version.json"
        suite_local.write_text(__import__("json").dumps(suite_doc, indent=2) + "\n", encoding="utf-8")
        write_single_file(cmds, inspector, suite_local, suite_remote, 0o644)

        # 3. Extract English Vosk model and remove Chinese Vosk model
        vosk_stage = tmp / "vosk"
        vosk_stage.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(vosk_zip, "r") as zf:
            zf.extractall(vosk_stage)
        extracted_model = vosk_stage / VOSK_MODEL_NAME
        if not extracted_model.is_dir():
            raise RuntimeError(f"Expected {VOSK_MODEL_NAME} inside {vosk_zip}")
        remove_tree_commands("/opt/microduck/resources/models/vosk-model-small-cn-0.22", inspector, cmds)
        stage_tree_commands(
            extracted_model,
            f"/opt/microduck/resources/models/{VOSK_MODEL_NAME}",
            inspector,
            cmds,
        )

        # 4. Sync translated updater runtime modules into /usr/local/lib/microduck-updater
        upd_src = REPO_DIR / "software" / "updater"
        for fname in ("package.py", "control.py", "service.py", "health.py", "run_control.py", "engine_systemctl.py"):
            src_f = upd_src / fname
            if src_f.is_file():
                staged = tmp / f"upd_{fname}"
                shutil.copy2(src_f, staged)
                write_single_file(cmds, inspector, staged, f"/usr/local/lib/microduck-updater/{fname}", 0o644)

        # 5. Apply /etc + /usr overlay files from software/image/overlay
        overlay_root = IMAGE_DIR / "overlay"
        overlay_stage = tmp / "overlay"
        copy_clean_tree(overlay_root, overlay_stage, set())
        for sub_top in ("etc", "usr"):
            top_local = overlay_stage / sub_top
            if not top_local.is_dir():
                continue
            for dp, _, filenames in os.walk(top_local):
                dp_p = Path(dp)
                for fn in sorted(filenames):
                    lp = dp_p / fn
                    rel = lp.relative_to(overlay_stage).as_posix()
                    remote_path = f"/{rel}"
                    mode = 0o755 if remote_path.startswith("/usr/local/sbin/") else 0o644
                    write_single_file(cmds, inspector, lp, remote_path, mode)

        # Remove old Chinese docs under /usr/share/doc/microduck
        doc_dir = "/usr/share/doc/microduck"
        for name, _ in inspector.list_dir(doc_dir):
            if "\\x" in name or any(ord(ch) > 127 for ch in name):
                decoded = bytes(name, "ascii").decode("unicode_escape").encode("latin1").decode("utf-8", errors="replace")
                cmds.append(f'rm "{doc_dir}/{decoded}"')

        # 6. Update /etc/systemd/system/duck-echo.service for English Vosk model
        duck_echo_unit = inspector.cat("/etc/systemd/system/duck-echo.service")
        duck_echo_unit = duck_echo_unit.replace("vosk-model-small-cn-0.22", VOSK_MODEL_NAME)
        unit_file = tmp / "duck-echo.service"
        unit_file.write_text(duck_echo_unit, encoding="utf-8")
        write_single_file(cmds, inspector, unit_file, "/etc/systemd/system/duck-echo.service", 0o644)

        # 7. Silence boot console & add quiet loglevel=3 to extlinux.conf
        extlinux_path = "/boot/extlinux/extlinux.conf"
        extlinux_txt = inspector.cat(extlinux_path)
        new_lines = []
        for line in extlinux_txt.splitlines():
            stripped = line.lstrip()
            if stripped.startswith("append "):
                tokens = line.split()
                if "quiet" not in tokens:
                    line = line + " quiet"
                if not any(t.startswith("loglevel=") for t in tokens):
                    line = line + " loglevel=3"
            new_lines.append(line)
        extlinux_file = tmp / "extlinux.conf"
        extlinux_file.write_text("\n".join(new_lines) + "\n", encoding="utf-8")
        write_single_file(cmds, inspector, extlinux_file, extlinux_path, 0o644)

        # 8. Mask serial-getty@ttyFIQ0.service (fixes 90s boot timeout), enable bus autodetect, & remove stock1104 override
        if inspector.exists("/etc/systemd/system/getty.target.wants/serial-getty@ttyFIQ0.service") is not None:
            cmds.append("rm /etc/systemd/system/getty.target.wants/serial-getty@ttyFIQ0.service")
        if inspector.exists("/etc/systemd/system/serial-getty@ttyFIQ0.service") is not None:
            cmds.append("rm /etc/systemd/system/serial-getty@ttyFIQ0.service")
        cmds.append("symlink /etc/systemd/system/serial-getty@ttyFIQ0.service /dev/null")
        if inspector.exists("/etc/systemd/system/multi-user.target.wants/microduck-bus-autodetect.service") is None:
            cmds.append("symlink /etc/systemd/system/multi-user.target.wants/microduck-bus-autodetect.service /etc/systemd/system/microduck-bus-autodetect.service")

        # 8b. Install radxa_cli.py, IMU 200 firmware hex catalog, and optional compiled ch343.ko
        created_dirs: set[str] = set()
        radxa_cli_src = REPO_DIR / "tools" / "radxa_cli.py"
        if radxa_cli_src.is_file():
            write_single_file(cmds, inspector, radxa_cli_src, "/opt/microduck/tools/radxa_cli.py", 0o755, created_dirs)
        for fw_src, fw_dst in (
            (REPO_DIR / "hardware" / "imu_to_dxl" / "firmware" / "Build" / "imu_to_dxl.hex", "/opt/microduck/resources/firmware/imu_to_dxl.hex"),
            (REPO_DIR / "hardware" / "imu_to_dxl" / "firmware-1.0.0" / "Build" / "imu_to_dxl.hex", "/opt/microduck/resources/firmware/imu_to_dxl-1.0.0.hex"),
        ):
            if fw_src.is_file():
                write_single_file(cmds, inspector, fw_src, fw_dst, 0o644, created_dirs)
        ch343_ko = IMAGE_DIR / "payload" / "ch343.ko"
        if ch343_ko.is_file():
            write_single_file(cmds, inspector, ch343_ko, "/lib/modules/6.1.115-vendor-rk35xx/extra/ch343.ko", 0o644, created_dirs)

        stock_studio_override = "/etc/systemd/system/microduck-studio.service.d/99-stock1104-software-preparation.conf"
        if inspector.exists(stock_studio_override) is not None:
            cmds.append(f"rm {stock_studio_override}")

        # 9. Clean per-device firstboot state so next boot provisions freshly
        if inspector.exists("/var/lib/microduck/firstboot.done") is not None:
            cmds.append("rm /var/lib/microduck/firstboot.done")
        for fn, _ in inspector.list_dir("/etc/ssh"):
            if fn.startswith("ssh_host_"):
                cmds.append(f"rm /etc/ssh/{fn}")
        for fn, _ in inspector.list_dir("/etc/microduck/tls"):
            if fn in ("ca.crt", "ca.key", "duck.crt", "duck.key"):
                cmds.append(f"rm /etc/microduck/tls/{fn}")
        for fn, _ in inspector.list_dir("/var/lib/NetworkManager"):
            if fn.endswith((".lease", ".state")):
                cmds.append(f"rm /var/lib/NetworkManager/{fn}")
        empty_mid = tmp / "machine-id"
        empty_mid.write_bytes(b"")
        write_single_file(cmds, inspector, empty_mid, "/etc/machine-id", 0o444)

        # Write command batch and apply via debugfs -w -f
        cmd_file = tmp / "debugfs.cmds"
        cmd_file.write_text("\n".join(cmds) + "\n", encoding="utf-8")
        print(f"Applying {len(cmds)} debugfs operations to {part_dev}...")
        proc = subprocess.run([DEBUGFS, "-w", "-f", str(cmd_file), part_dev], text=True, capture_output=True)
        # Filter expected non-fatal noise, surface any real errors
        err_lines = [
            ln
            for ln in (proc.stderr or "").splitlines()
            if ln.strip()
            and not ln.startswith("debugfs ")
        ]
        if proc.returncode != 0 or err_lines:
            raise RuntimeError(
                f"debugfs exited {proc.returncode}; errors:\n" + "\n".join(err_lines[:40])
            )

    # Final filesystem integrity verification
    print(f"Verifying ext4 integrity on {part_dev}...")
    run([E2FSCK, "-f", "-n", part_dev])


def compress_xz(src_img: Path, out_xz: Path) -> None:
    print(f"Compressing {src_img} -> {out_xz} (this may take a few minutes)...")
    xz_bin = shutil.which("xz") or "/opt/homebrew/bin/xz"
    out_tmp = out_xz.with_suffix(".xz.tmp")
    if out_tmp.exists():
        out_tmp.unlink()
    with out_tmp.open("wb") as out_f:
        proc = subprocess.run(
            [xz_bin, "-T0", "-6", "-c", str(src_img)],
            stdout=out_f,
            stderr=subprocess.PIPE,
            text=False,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"xz failed: {proc.stderr.decode(errors='replace')}")
    out_tmp.replace(out_xz)
    digest = sha256_file(out_xz)
    sha_file = out_xz.with_name(out_xz.name + ".sha256")
    sha_file.write_text(f"{digest}  {out_xz.name}\n", encoding="utf-8")
    print(f"Created {out_xz.name} (sha256: {digest})")


def main() -> int:
    parser = argparse.ArgumentParser(description="Build patched Armature Duck 2.0 OS image (.img.xz).")
    parser.add_argument("--base-img", type=Path, default=DEFAULT_BASE_IMG)
    parser.add_argument("--vosk-zip", type=Path, default=DEFAULT_VOSK_ZIP)
    parser.add_argument("--work-img", type=Path, default=DEFAULT_WORK_IMG)
    parser.add_argument("--output-xz", type=Path, default=DEFAULT_OUTPUT_XZ)
    parser.add_argument("--skip-compress", action="store_true", help="Patch work-img only, skip .img.xz creation")
    args = parser.parse_args()

    if not args.base_img.is_file():
        raise FileNotFoundError(f"Base image not found: {args.base_img}")
    if not args.vosk_zip.is_file():
        raise FileNotFoundError(f"Vosk zip not found: {args.vosk_zip}")

    print(f"Copying {args.base_img} -> {args.work_img}...")
    args.work_img.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(args.base_img, args.work_img)

    print("Formatting LBA 22528..30719 as ARMATURE FAT16 (p2) and updating GPT CRCs...")
    install_armature_fat16_partition(args.work_img)

    print(f"Attaching {args.work_img} via hdiutil (nomount)...")
    attach = run([
        "hdiutil",
        "attach",
        "-imagekey",
        "diskimage-class=CRawDiskImage",
        "-nomount",
        str(args.work_img),
    ])
    dev_node = ""
    for line in attach.stdout.splitlines():
        tok = line.strip().split()
        if tok and tok[0].startswith("/dev/disk"):
            dev_node = tok[0]
            break
    if not dev_node:
        raise RuntimeError(f"Could not determine attached disk device:\n{attach.stdout}")

    try:
        print(f"Attached at {dev_node}; checking partitions...")
        part1 = f"{dev_node}s1"
        part2 = f"{dev_node}s2"
        if not Path(part1).exists():
            raise RuntimeError(f"Partition 1 node missing: {part1}")
        if not Path(part2).exists():
            raise RuntimeError(f"Partition 2 (ARMATURE) node missing: {part2}")
        patch_p1_ext4(part1, args.vosk_zip)
    finally:
        run(["hdiutil", "detach", dev_node], check=False)

    if not args.skip_compress:
        compress_xz(args.work_img, args.output_xz)
    print("Done.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
