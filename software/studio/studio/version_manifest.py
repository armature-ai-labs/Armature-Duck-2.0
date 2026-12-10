"""Dynamic suite & firmware version manifest, IMU 200 catalog, and durable commissioning state."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
from pathlib import Path
from typing import Any

from .profiles import active_profile, profile_summary

STUDIO_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = STUDIO_ROOT.parent.parent
COMMISSIONING_FILE = "commissioning-state.json"
SUITE_VERSION_DEFAULT = "2.1.0-armature"

# Explicit IMU 200 firmware catalog: latest firmware reports (0, 2) while legacy reports (1, 0).
# Never compare (major, minor) numerically as newer > older.
IMU_FIRMWARE_CATALOG: dict[str, dict[str, Any]] = {
    "0.2": {
        "version": "0.2",
        "channel": "latest",
        "name": "imu_to_dxl 0.2.0 (Feetech block@56, diag rev 2)",
        "diag_rev": 2,
        "rel_hex": "hardware/imu_to_dxl/firmware/Build/imu_to_dxl.hex",
        "opt_hex": "/opt/microduck/resources/firmware/imu_to_dxl.hex",
    },
    "1.0": {
        "version": "1.0",
        "channel": "legacy-1.0.0",
        "name": "imu_to_dxl 1.0.0 (diag rev 1)",
        "diag_rev": 1,
        "rel_hex": "hardware/imu_to_dxl/firmware-1.0.0/Build/imu_to_dxl.hex",
        "opt_hex": "/opt/microduck/resources/firmware/imu_to_dxl-1.0.0.hex",
    },
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            chunk = f.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def resolve_imu_hex(version: str = "0.2") -> Path | None:
    """Resolve the .hex path for a cataloged IMU firmware version."""
    entry = IMU_FIRMWARE_CATALOG.get(version) or IMU_FIRMWARE_CATALOG["0.2"]
    candidates = [
        REPO_ROOT / entry["rel_hex"],
        Path(entry["opt_hex"]),
    ]
    for p in candidates:
        if p.is_file():
            return p
    return None


def classify_imu_version(fw_major: int | None, fw_minor: int | None, diag_rev: int | None = None) -> dict[str, Any]:
    """Map raw register (0, 1) and diagnostic revision (236) to explicit IMU catalog info."""
    if fw_major is None or fw_minor is None:
        return {"detected": False, "version": None, "channel": "unknown", "up_to_date": False}
    key = f"{fw_major}.{fw_minor}"
    entry = IMU_FIRMWARE_CATALOG.get(key)
    if entry is None:
        return {
            "detected": True,
            "version": key,
            "channel": "custom",
            "diag_rev": diag_rev,
            "up_to_date": False,
        }
    return {
        "detected": True,
        "version": key,
        "channel": entry["channel"],
        "name": entry["name"],
        "diag_rev": diag_rev if diag_rev is not None else entry["diag_rev"],
        "up_to_date": entry["channel"] == "latest",
    }


def read_imu_version_from_bus(bus: Any, imu_id: int = 200) -> dict[str, Any]:
    """Safely read IMU 200 registers 0..4 and diagnostic regs 144, 145, 236 from an open FeetechBus."""
    if bus is None:
        return {"detected": False, "reason": "bus_closed"}
    try:
        bus.ping(imu_id)
        hdr = bus.read(imu_id, 0, 5)[1]
        fw_major, fw_minor = int(hdr[0]), int(hdr[1])
        model = int(hdr[3]) | (int(hdr[4]) << 8)
        info = classify_imu_version(fw_major, fw_minor)
        info["model_number"] = f"0x{model:04X}"
        try:
            diag = bus.read(imu_id, 144, 2)[1]
            info["who_am_i"] = f"0x{int(diag[0]):02X}"
            info["imu_error"] = int(diag[1])
            info["diag_rev"] = int(bus.read_u8(imu_id, 236))
        except Exception:
            pass
        return info
    except Exception as exc:
        return {"detected": False, "reason": f"{type(exc).__name__}: {exc}"}


def detect_ch343_status(servo: Any = None) -> dict[str, Any]:
    """Inspect Linux/macOS USB serial nodes and cdc_acm hijack state."""
    dev_dir = Path("/dev")
    ch343_nodes: list[str] = []
    acm_nodes: list[str] = []
    usb_nodes: list[str] = []
    if dev_dir.is_dir():
        for name in sorted(os.listdir(dev_dir)):
            if name.startswith("ttyCH343USB"):
                ch343_nodes.append(f"/dev/{name}")
            elif name.startswith("ttyACM"):
                acm_nodes.append(f"/dev/{name}")
            elif name.startswith(("ttyUSB", "cu.usbmodem")):
                usb_nodes.append(f"/dev/{name}")
    driver_loaded = Path("/sys/bus/usb/drivers/usb_ch343").is_dir()
    hijacked = bool(acm_nodes and not ch343_nodes)
    return {
        "driver_loaded": driver_loaded,
        "ch343_nodes": ch343_nodes,
        "acm_nodes": acm_nodes,
        "usb_nodes": usb_nodes,
        "cdc_acm_hijacked": hijacked,
        "active_port": getattr(servo, "port", None) if servo is not None else None,
    }


def load_commissioning_state(state_dir: str | Path | None) -> dict[str, Any]:
    """Load durable commissioning & update resume state from state_dir."""
    if not state_dir:
        return {}
    path = Path(state_dir) / COMMISSIONING_FILE
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_commissioning_state(state_dir: str | Path | None, patch: dict[str, Any]) -> dict[str, Any]:
    """Atomically merge and persist commissioning-state.json."""
    if not state_dir:
        return dict(patch)
    sd = Path(state_dir)
    sd.mkdir(parents=True, exist_ok=True)
    cur = load_commissioning_state(sd)
    cur.update(patch)
    path = sd / COMMISSIONING_FILE
    tmp = sd / f".{COMMISSIONING_FILE}.tmp"
    tmp.write_text(json.dumps(cur, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(tmp, path)
    return cur


def _git_rev(root: Path) -> str | None:
    try:
        out = subprocess.check_output(
            ["git", "-C", str(root), "rev-parse", "--short", "HEAD"],
            text=True,
            stderr=subprocess.DEVNULL,
            timeout=1.5,
        ).strip()
        return out or None
    except Exception:
        return None


def compute_studio_files_sha256(studio_root: Path = STUDIO_ROOT) -> dict[str, str]:
    """Hash runtime studio/ and web/ files (excluding tests, dev, __pycache__, deps) for delta OTA."""
    hashes: dict[str, str] = {}
    for sub in ("studio", "web", "deploy"):
        base = studio_root / sub
        if not base.is_dir():
            continue
        for p in sorted(base.rglob("*")):
            if not p.is_file():
                continue
            if any(part in ("__pycache__", ".pytest_cache", "tests", "dev") for part in p.parts):
                continue
            if p.suffix in (".pyc", ".pyo", ".gz", ".key", ".pem", ".log"):
                continue
            rel = f"studio/{p.relative_to(studio_root).as_posix()}"
            hashes[rel] = sha256_file(p)
    run_py = studio_root / "run.py"
    if run_py.is_file():
        hashes["studio/run.py"] = sha256_file(run_py)
    return hashes


def collect_manifest(
    *,
    state_dir: str | Path | None = None,
    robotd: Any = None,
    servo: Any = None,
    include_hashes: bool = False,
) -> dict[str, Any]:
    """Build live system, firmware, driver, and profile manifest."""
    suite_ver = SUITE_VERSION_DEFAULT
    suite_file = STUDIO_ROOT.parent / "suite-version.json"
    if suite_file.is_file():
        try:
            suite_ver = str(json.loads(suite_file.read_text(encoding="utf-8")).get("version") or suite_ver)
        except (OSError, ValueError):
            pass

    imu_catalog = {}
    for ver, meta in IMU_FIRMWARE_CATALOG.items():
        hp = resolve_imu_hex(ver)
        imu_catalog[ver] = {
            "version": ver,
            "channel": meta["channel"],
            "name": meta["name"],
            "available": hp is not None,
            "sha256": sha256_file(hp) if hp is not None else None,
        }

    hello = getattr(getattr(robotd, "hello", None), "value", None) or {}
    bus_val = getattr(getattr(robotd, "bus", None), "value", None) or {}
    prof = active_profile(state_dir)

    manifest: dict[str, Any] = {
        "suite_version": suite_ver,
        "git_rev": _git_rev(REPO_ROOT if (REPO_ROOT / ".git").exists() else STUDIO_ROOT),
        "profile": profile_summary(prof),
        "robotd": {
            "present": getattr(robotd, "present", None),
            "build": bus_val.get("build"),
            "api_version": hello.get("api_version"),
            "imu_chip": hello.get("imu_chip"),
        },
        "ch343": detect_ch343_status(servo),
        "imu_catalog": imu_catalog,
        "commissioning_state": load_commissioning_state(state_dir),
    }
    if include_hashes:
        manifest["files"] = compute_studio_files_sha256()
    return manifest
