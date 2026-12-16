"""Closed-loop control-system mapping and systemd/TOML/calibration parity audits."""

from __future__ import annotations

import glob
import hashlib
import json
import os
import re
import sys
import time
import tomllib
from pathlib import Path
from typing import Any, Optional

from .profiles import active_profile
from .servo_safety import classify_all_servos
from .state import servo_observations, starting_secs, tilt_deg
from .version_manifest import detect_ch343_status

ROBOTD_TOML = "/etc/robot/feetech-ft5/robotd.toml"
CALIB_TOML = "/etc/robot/feetech-ft5/hd1910-calibration.toml"
SYSTEMD_DROPIN_DIR = "/etc/systemd/system/robotd.service.d"
IMU_REDO_DROPIN_NAME = "zzzzzz-studio-imu-recalibrate.conf"
IMU_REDO_MANIFEST = "/var/lib/microduck-helper/imu-recalibrate/manifest.json"
STUDIO_BUS_DROPIN_NAME = "zzzz-studio-bus.conf"


def _root_path(root: str | Path, abs_path: str) -> Path:
    if not root or str(root) == "/":
        return Path(abs_path)
    return Path(root) / abs_path.lstrip("/")


def _extract_cli_port(text: str) -> Optional[str]:
    matches = re.findall(r'--port(?:=|\s+)"?(/dev/tty[^\s"\']+)"?', text)
    return matches[-1] if matches else None


def _extract_device_allow(text: str) -> list[str]:
    return re.findall(r"(?m)^DeviceAllow=(/dev/[^\s]+)\s+rw\s*$", text)


def inspect_config_parity(
    *,
    servo=None,
    root: str | Path = "/",
    platform: Optional[str] = None,
) -> dict[str, Any]:
    """Read-only audit of robotd.toml, systemd drop-ins, calibration, and IMU lock parity."""
    plat = platform or sys.platform
    root_p = Path(root) if root and str(root) != "/" else None
    is_linux = plat.startswith("linux") or root_p is not None
    ch343 = detect_ch343_status(servo)
    out: dict[str, Any] = {
        "supported": is_linux,
        "ok": True,
        "drifts": [],
        "toml": {},
        "systemd": {"dropins": [], "effective_port": None, "device_allows": [], "commissioning": False},
        "calibration": {"present": False, "total": 0, "calibrated": 0, "imu_mount_verified": None},
        "imu_lock": {"active": False, "stale": False, "reason": "none"},
        "ch343": ch343,
    }
    if ch343.get("cdc_acm_hijacked"):
        out["drifts"].append({
            "kind": "cdc_acm_hijack",
            "severity": "error",
            "summary": "Kernel cdc_acm hijacked WCH USB Bus Adapter (/dev/ttyACM0 instead of /dev/ttyCH343USB*)",
            "fix_action": None,
        })
    if not is_linux:
        return out

    toml_path = _root_path(root, ROBOTD_TOML)
    if toml_path.is_file():
        try:
            tdata = tomllib.loads(toml_path.read_text("utf-8"))
            tbus = tdata.get("bus") or {}
            out["toml"] = {
                "port": tbus.get("port"),
                "protocol": tbus.get("protocol"),
                "imu_protocol": tbus.get("imu_protocol", "auto"),
                "imu_profile": tbus.get("imu_profile", "legacy"),
                "feetech_calibration": tdata.get("feetech_calibration") or tbus.get("feetech_calibration"),
                "control_hz": (tdata.get("control") or {}).get("hz"),
                "policy_mode": (tdata.get("policy") or {}).get("mode"),
            }
        except (OSError, ValueError) as exc:
            out["drifts"].append({
                "kind": "robotd_toml_unreadable",
                "severity": "error",
                "summary": f"Failed parsing {ROBOTD_TOML}: {exc}",
                "fix_action": None,
            })

    dropin_dir = _root_path(root, SYSTEMD_DROPIN_DIR)
    effective_port: Optional[str] = None
    allows: list[str] = []
    commissioning = False
    dropin_files: list[str] = []
    if dropin_dir.is_dir():
        for fname in sorted(os.listdir(dropin_dir)):
            if not fname.endswith(".conf"):
                continue
            fpath = dropin_dir / fname
            dropin_files.append(fname)
            if fname == STUDIO_BUS_DROPIN_NAME:
                continue
            try:
                content = fpath.read_text("utf-8")
            except OSError:
                continue
            cli_port = _extract_cli_port(content)
            if cli_port:
                effective_port = cli_port
            allows.extend(_extract_device_allow(content))
            if "--commissioning" in content:
                commissioning = True
    out["systemd"] = {
        "dropins": dropin_files,
        "effective_port": effective_port,
        "device_allows": sorted(set(allows)),
        "commissioning": commissioning,
    }

    toml_port = out["toml"].get("port")
    if toml_port and effective_port and toml_port != effective_port:
        out["drifts"].append({
            "kind": "port_drift",
            "severity": "error",
            "summary": f"systemd ExecStart forces --port {effective_port}, overriding robotd.toml [bus].port = {toml_port}",
            "expected": toml_port,
            "actual": effective_port,
            "fix_action": "eval.fix_sync_bus_port",
        })
    target_port = toml_port or effective_port
    if target_port and allows and target_port not in allows:
        out["drifts"].append({
            "kind": "device_allow_missing",
            "severity": "warn",
            "summary": f"systemd DeviceAllow ({', '.join(sorted(set(allows)))}) excludes {target_port} rw",
            "expected": f"{target_port} rw",
            "actual": ", ".join(sorted(set(allows))),
            "fix_action": "eval.fix_sync_bus_port",
        })

    cal_path = _root_path(root, CALIB_TOML)
    if cal_path.is_file():
        try:
            cdata = tomllib.loads(cal_path.read_text("utf-8"))
            joints = cdata.get("joints") if isinstance(cdata.get("joints"), list) else []
            cal_cnt = sum(1 for j in joints if isinstance(j, dict) and j.get("calibrated") is True)
            cal_map = {int(j["id"]): bool(j.get("calibrated") is True)
                       for j in joints if isinstance(j, dict) and "id" in j}
            out["calibration"] = {
                "present": True,
                "total": len(joints),
                "calibrated": cal_cnt,
                "cal_map": cal_map,
                "imu_mount_verified": cdata.get("imu_mount_verified"),
            }
        except (OSError, ValueError):
            pass

    redo_dropin = dropin_dir / IMU_REDO_DROPIN_NAME
    redo_manifest = _root_path(root, IMU_REDO_MANIFEST)
    has_dropin = redo_dropin.is_file()
    has_manifest = redo_manifest.is_file()
    if has_dropin or has_manifest:
        stale = False
        reason = "valid_active_session"
        active = False
        if has_dropin and not has_manifest:
            stale, reason = True, "orphan_dropin"
        elif has_manifest and not has_dropin:
            try:
                m = json.loads(redo_manifest.read_text("utf-8"))
                active = bool(m.get("active"))
                if active:
                    stale, reason = True, "active_manifest_missing_dropin"
                else:
                    reason = "inactive_manifest"
            except (OSError, ValueError):
                stale, reason = True, "corrupt_manifest"
        else:
            try:
                m = json.loads(redo_manifest.read_text("utf-8"))
                active = bool(m.get("active"))
                digest = hashlib.sha256(redo_dropin.read_bytes()).hexdigest()
                if m.get("override_sha256") != digest:
                    stale, reason = True, "dropin_sha256_mismatch"
                elif not active:
                    stale, reason = True, "dropin_present_inactive_manifest"
            except (OSError, ValueError):
                stale, reason = True, "corrupt_manifest"
        out["imu_lock"] = {"active": active, "stale": stale, "reason": reason}
        if stale:
            out["drifts"].append({
                "kind": "stale_imu_lock",
                "severity": "error",
                "summary": f"Stale IMU recalibration lock ({reason}) blocks bus takeover and IMU cancel",
                "fix_action": "eval.fix_clear_imu_lock",
            })

    out["ok"] = len(out["drifts"]) == 0
    return out


def online_servos_from_bus(
    bus: Optional[dict[str, Any]],
    *,
    present: Optional[bool],
    bus_age_s: Optional[float],
) -> Optional[int]:
    """Compute responding servo count across both startup phases and steady motion/commissioning."""
    if not isinstance(bus, dict):
        return None
    obs = servo_observations(bus, present=present, bus_age_s=bus_age_s)
    if obs is not None and obs.get("online") is not None:
        return obs.get("online")
    native = bus.get("native") if isinstance(bus.get("native"), dict) else {}
    raw_rows = ((native.get("servo_observations") or {}).get("rows")
                if isinstance(native.get("servo_observations"), dict) else None)
    if isinstance(raw_rows, list) and raw_rows:
        known = [r for r in raw_rows if isinstance(r, dict) and isinstance(r.get("responding"), bool)]
        if known:
            return sum(1 for r in known if r.get("responding") is True)
    joints = native.get("joints") if isinstance(native.get("joints"), list) else []
    if joints:
        return sum(1 for j in joints if isinstance(j, dict) and j.get("feedback_fresh") is True)
    ls = bus.get("last_sample") if isinstance(bus.get("last_sample"), dict) else {}
    ls_servos = ls.get("servos") if isinstance(ls.get("servos"), list) else []
    if ls_servos:
        return len(ls_servos)
    return None


def _status_from_bool(ok: Optional[bool], *, warn_on_false: bool = False) -> str:
    if ok is True:
        return "ok"
    if ok is False:
        return "warn" if warn_on_false else "failed"
    return "idle"


def build_control_graph(
    *,
    robotd=None,
    servo=None,
    sensors=None,
    state_dir: Optional[str] = None,
    parity: Optional[dict[str, Any]] = None,
    eval_errors: Optional[list[dict[str, Any]]] = None,
) -> dict[str, Any]:
    """Build the 5-node Closed-Loop Control Graph across Power/Bus, Actuators, IMU, robotd RT, and I/O."""
    now = time.monotonic()
    prof = active_profile(state_dir)
    par = parity if parity is not None else inspect_config_parity(servo=servo)
    expected_joints = len(prof.get("joints") or []) or 15
    min_v = (prof.get("voltage") or {}).get("min_v", 6.5)

    bus = getattr(getattr(robotd, "bus", None), "value", None) if robotd is not None else None
    health = getattr(getattr(robotd, "health", None), "value", None) if robotd is not None else None
    hello = getattr(getattr(robotd, "hello", None), "value", None) if robotd is not None else None
    pol = getattr(getattr(robotd, "policies", None), "value", None) if robotd is not None else None
    st = getattr(getattr(robotd, "state", None), "value", None) if robotd is not None else None
    present = getattr(robotd, "present", None) if robotd is not None else None
    bus_age = robotd.bus.age(now) if robotd is not None and hasattr(robotd, "bus") else None

    servo_open = servo is not None and getattr(servo, "state", None) == "open"
    sv_snap = servo.snapshot() if servo is not None else {}

    # 1. Power & Bus node
    toml_port = (par.get("toml") or {}).get("port")
    eff_port = (par.get("systemd") or {}).get("effective_port")
    active_port = (sv_snap.get("port") if servo_open else None) or toml_port or eff_port or "/dev/ttyS2"
    volts = sv_snap.get("avg_volts") if servo_open else ((health or {}).get("battery") or {}).get("volts")
    usb_nodes = (par.get("ch343") or {}).get("tty_nodes") or []
    port_drifts = [d for d in par.get("drifts", []) if d.get("kind") in ("port_drift", "device_allow_missing", "cdc_acm_hijack")]
    brownout = isinstance(volts, (int, float)) and volts < min_v
    if port_drifts or brownout:
        pwr_status = "failed"
    elif "ttyCH343" in str(active_port) and not usb_nodes and not par.get("ch343", {}).get("cdc_acm_hijacked") and par.get("supported"):
        pwr_status = "warn"
    elif isinstance(volts, (int, float)) or bus or servo_open:
        pwr_status = "ok"
    else:
        pwr_status = "idle"

    # 2. Actuators node + per-servo health matrix
    online = None
    hottest_c = None
    drop_pct = None
    cal_info = par.get("calibration") or {}
    cal_cnt = cal_info.get("calibrated")
    cal_map = cal_info.get("cal_map") or None
    errors_by_id = (bus or {}).get("errors_by_id") if isinstance((bus or {}).get("errors_by_id"), dict) else {}
    incidents = list(sv_snap.get("incidents") or [])
    raw_servo_rows = []
    if servo_open:
        online = sv_snap.get("online")
        drop_pct = sv_snap.get("drop_pct")
        raw_servo_rows = sv_snap.get("rows") or []
    elif bus:
        online = online_servos_from_bus(bus, present=present, bus_age_s=bus_age)
        motors = (health or {}).get("motors") or {}
        hottest_c = motors.get("max_c")
        ls = bus.get("last_sample") if isinstance(bus.get("last_sample"), dict) else {}
        if isinstance(ls.get("servos"), list) and ls["servos"]:
            raw_servo_rows = ls["servos"]
        else:
            raw_servo_rows = (bus.get("native") or {}).get("joints") or []
    servo_health = classify_all_servos(raw_servo_rows, cal_map=cal_map, errors_by_id=errors_by_id, min_v=min_v)
    if hottest_c is None and servo_health["rows"]:
        temps = [r["temp"] for r in servo_health["rows"] if isinstance(r.get("temp"), (int, float))]
        if temps:
            hottest_c = max(temps)
    servo_faults = [e for e in (eval_errors or []) if e.get("code") in (
        "FEETECH_SERVO_STATUS_FAULT", "SERVO_STALL_OR_JAM", "OVERLOAD_OR_CURRENT_LATCH",
        "DEAD_MOTOR_OR_OPEN_DRIVE", "ANGLE_LIMIT_TRAP",
    )]
    if servo_faults or servo_health["error_count"] > 0 or incidents or (online is not None and online == 0):
        act_status = "failed"
    elif (online is not None and online < expected_joints) or servo_health["warn_count"] > 0 or errors_by_id:
        act_status = "warn"
    elif online == expected_joints:
        act_status = "ok"
    else:
        act_status = "idle"

    # 3. IMU node
    native = (bus or {}).get("native") if isinstance((bus or {}).get("native"), dict) else {}
    imu_h = (health or {}).get("imu") or {}
    bus_err = str((bus or {}).get("error") or (health or {}).get("reason") or "")
    imu_prof = ((par.get("toml") or {}).get("imu_profile")
                or (bus or {}).get("configured_imu_profile")
                or native.get("configured_imu_profile"))
    imu_ready = imu_h.get("ready")
    mount_ok = native.get("imu_mount_verified")
    if mount_ok is None and isinstance(bus, dict):
        mount_ok = bus.get("imu_mount_verified")
    if mount_ok is None:
        mount_ok = (par.get("calibration") or {}).get("imu_mount_verified")
    grav = ((st or {}).get("safety") or {}).get("gravity") if isinstance(st, dict) else None
    if grav is None and isinstance(bus, dict):
        s_imu = ((bus.get("last_sample") or {}).get("imu") or {})
        if s_imu.get("valid") is True:
            grav = s_imu.get("gravity")
    tilt = tilt_deg(grav)
    if (par.get("imu_lock") or {}).get("stale"):
        imu_status = "failed"
    elif imu_ready is False or "imu200" in bus_err.lower() or ((imu_h.get("consecutive_stale_blocks") or 0) >= 25):
        imu_status = "failed"
    elif imu_ready is True and mount_ok is False:
        imu_status = "warn"
    elif imu_ready is True:
        imu_status = "ok"
    else:
        imu_status = "idle"

    # 4. RT Control Loop (robotd 50Hz)
    loop = (health or {}).get("control_loop") or {}
    mode = (bus or {}).get("mode")
    phase = (bus or {}).get("phase")
    starting_s = starting_secs(robotd, bus, now) if robotd is not None and bus else None
    active_policy = (pol or {}).get("active") if isinstance(pol, dict) else None
    if servo_open:
        rt_status = "warn"
    elif present is False or (starting_s is not None and starting_s > 15.0):
        rt_status = "failed"
    elif phase in ("waiting_for_bus", "configuration_error", "configuring_bus"):
        rt_status = "warn"
    elif present is True and health:
        rt_status = "ok"
    else:
        rt_status = "idle"

    # 5. Exteroception & Operator I/O node
    cam_snap = sensors.camera_snapshot() if sensors is not None and hasattr(sensors, "camera_snapshot") else {}
    tof_snap = sensors.tof_snapshot() if sensors is not None and hasattr(sensors, "tof_snapshot") else {}
    tls_errs = [e for e in (eval_errors or []) if e.get("code") == "PHONE_TLS_CERT_UNUSABLE"]
    tof_ok = tof_snap.get("connected")
    cam_ok = cam_snap.get("connected") or cam_snap.get("reachable")
    if tls_errs:
        io_status = "warn"
    elif tof_ok or cam_ok:
        io_status = "ok"
    else:
        io_status = "idle"

    nodes = [
        {
            "id": "power_bus",
            "layer": 1,
            "title": "1. Power & Serial Bus",
            "route": "/servos",
            "status": pwr_status,
            "summary": f"{volts:.1f} V · {active_port}" if isinstance(volts, (int, float)) else str(active_port),
            "metrics": {
                "volts": volts,
                "min_v": min_v,
                "port": active_port,
                "toml_port": toml_port,
                "systemd_port": eff_port,
                "usb_nodes": usb_nodes,
                "parity_ok": len(port_drifts) == 0,
            },
        },
        {
            "id": "actuators",
            "layer": 2,
            "title": f"2. Actuators ({expected_joints}-DOF)",
            "route": "/servos",
            "status": act_status,
            "summary": (
                f"{online if online is not None else '—'}/{expected_joints} online · "
                + (
                    f"{len(servo_health['faults'])} fault(s): " + ", ".join(f"#{f['id']}" for f in servo_health["faults"][:4])
                    if servo_health["faults"]
                    else f"cal {cal_cnt if cal_cnt is not None else '—'}/{expected_joints}"
                )
            ),
            "metrics": {
                "online": online,
                "total": expected_joints,
                "calibrated": cal_cnt,
                "hottest_c": hottest_c,
                "drop_pct": drop_pct,
                "source": "studio_bus" if servo_open else "robotd_ipc",
                "fault_count": len(servo_health["faults"]),
                "faults": servo_health["faults"],
                "servos": servo_health["rows"],
                "errors_by_id": errors_by_id,
                "incidents": incidents,
            },
        },
        {
            "id": "imu",
            "layer": 2,
            "title": "3. Proprioception (IMU 200)",
            "route": "/imu",
            "status": imu_status,
            "summary": (
                bus_err[:90]
                if ("imu200" in bus_err.lower() or "qinmo" in bus_err.lower()) and not imu_ready
                else (
                    f"{imu_prof or 'auto'} · tilt {tilt:.1f}° · verified={'yes' if mount_ok else 'no'}"
                    if isinstance(tilt, (int, float))
                    else f"{imu_prof or 'auto'} · {'ready' if imu_ready else 'offline'}"
                )
            ),
            "metrics": {
                "profile": imu_prof,
                "ready": imu_ready,
                "mount_verified": mount_ok,
                "tilt_deg": round(tilt, 1) if isinstance(tilt, (int, float)) else None,
                "lock_stale": (par.get("imu_lock") or {}).get("stale", False),
                "bus_error": bus_err or None,
            },
        },
        {
            "id": "rt_loop",
            "layer": 3,
            "title": "4. RT Loop (robotd 50Hz)",
            "route": "/",
            "status": rt_status,
            "summary": (
                "paused (Servo Tuning)"
                if servo_open
                else f"{mode or 'offline'}/{phase or '—'} · {loop.get('achieved_hz') or '—'} Hz"
            ),
            "metrics": {
                "present": present,
                "daemon_version": (hello or {}).get("daemon_version") if isinstance(hello, dict) else None,
                "mode": mode,
                "phase": phase,
                "achieved_hz": loop.get("achieved_hz"),
                "target_hz": loop.get("target_hz"),
                "missed": loop.get("missed"),
                "active_policy": active_policy,
                "starting_s": round(starting_s, 1) if isinstance(starting_s, (int, float)) else None,
            },
        },
        {
            "id": "io_peripherals",
            "layer": 4,
            "title": "5. Exteroception & I/O",
            "route": "/camera",
            "status": io_status,
            "summary": f"Cam={'up' if cam_ok else 'idle'} · ToF={'up' if tof_ok else 'idle'} · TLS={'warn' if tls_errs else 'ok'}",
            "metrics": {
                "camera_ok": bool(cam_ok),
                "tof_ok": bool(tof_ok),
                "tof_nearest_mm": tof_snap.get("nearest_mm"),
                "tls_warn": bool(tls_errs),
            },
        },
    ]
    edges = [
        {"from": "power_bus", "to": "actuators", "signal": "7.4V + 1Mbps half-duplex"},
        {"from": "power_bus", "to": "imu", "signal": "Bus ID 200 (120Hz IMU)"},
        {"from": "actuators", "to": "rt_loop", "signal": "Encoders · Temp · Err"},
        {"from": "imu", "to": "rt_loop", "signal": "Gravity · Gyro · Mount"},
        {"from": "io_peripherals", "to": "rt_loop", "signal": "Camera · ToF · Gamepad · Cmd"},
        {"from": "rt_loop", "to": "actuators", "signal": "50Hz Goal Pos & Gains"},
    ]
    return {
        "schema": "armature-control-graph/1",
        "profile_id": prof.get("id"),
        "profile_name": prof.get("name"),
        "nodes": nodes,
        "edges": edges,
    }
