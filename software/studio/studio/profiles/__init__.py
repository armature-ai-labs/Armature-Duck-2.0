"""Declarative multi-robot hardware profile registry for Armature Studio."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

PROFILES_DIR = Path(__file__).resolve().parent
DEFAULT_PROFILE_ID = "microduck"
PROFILE_STATE_FILE = "robot-profile.json"


def _load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def list_profiles() -> list[dict[str, Any]]:
    """Return summary descriptors for all installed robot profiles."""
    out: list[dict[str, Any]] = []
    for p in sorted(PROFILES_DIR.glob("*.json")):
        try:
            doc = _load_json(p)
        except (OSError, ValueError):
            continue
        pid = str(doc.get("id") or p.stem)
        out.append({
            "id": pid,
            "name": str(doc.get("name") or pid),
            "family": str(doc.get("family") or "custom"),
            "bus_protocol": str(doc.get("bus_protocol") or "feetech-scs"),
            "joint_count": len(doc.get("joints") or []),
            "bus_imu_id": (doc.get("sensors") or {}).get("bus_imu_id"),
        })
    return out


def get_profile(profile_id: str | None = None) -> dict[str, Any]:
    """Load a specific robot profile JSON by id, falling back to microduck."""
    pid = (profile_id or DEFAULT_PROFILE_ID).strip() or DEFAULT_PROFILE_ID
    candidate = PROFILES_DIR / f"{pid}.json"
    if not candidate.is_file():
        candidate = PROFILES_DIR / f"{DEFAULT_PROFILE_ID}.json"
    doc = _load_json(candidate)
    doc.setdefault("id", candidate.stem)
    return doc


def active_profile(state_dir: str | Path | None = None) -> dict[str, Any]:
    """Resolve active robot profile from state_dir/robot-profile.json or ARMATURE_ROBOT_PROFILE."""
    pid = os.environ.get("ARMATURE_ROBOT_PROFILE", "").strip()
    if not pid and state_dir:
        cfg_path = Path(state_dir) / PROFILE_STATE_FILE
        if cfg_path.is_file():
            try:
                pid = str(_load_json(cfg_path).get("profile_id") or "").strip()
            except (OSError, ValueError):
                pid = ""
    return get_profile(pid or DEFAULT_PROFILE_ID)


def set_active_profile(profile_id: str, state_dir: str | Path) -> dict[str, Any]:
    """Persist active robot profile selection atomically under state_dir."""
    target = PROFILES_DIR / f"{profile_id}.json"
    if not target.is_file():
        raise ValueError(f"Unknown robot profile: {profile_id}")
    sd = Path(state_dir)
    sd.mkdir(parents=True, exist_ok=True)
    cfg_path = sd / PROFILE_STATE_FILE
    tmp = sd / f".{PROFILE_STATE_FILE}.tmp"
    tmp.write_text(json.dumps({"profile_id": profile_id}, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, cfg_path)
    return get_profile(profile_id)


def profile_summary(profile: dict[str, Any]) -> dict[str, Any]:
    """Compact profile summary safe for Semantic DOM, /.well-known, and LLM context."""
    joints = profile.get("joints") or []
    return {
        "id": profile.get("id"),
        "name": profile.get("name"),
        "family": profile.get("family"),
        "bus_protocol": profile.get("bus_protocol"),
        "baudrate": profile.get("baudrate", 1000000),
        "preferred_ports": profile.get("preferred_ports") or [],
        "voltage": profile.get("voltage") or {},
        "joint_ids": [int(j["id"]) for j in joints if "id" in j],
        "stagger_groups": profile.get("stagger_groups") or [],
        "sensors": profile.get("sensors") or {},
    }
