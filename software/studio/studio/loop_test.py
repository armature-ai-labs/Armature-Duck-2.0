"""Zero-conflict Dual-Mode Hardware Loop Test & 1-click Auto-Remediation."""

from __future__ import annotations

import asyncio
import time
from typing import Any, Awaitable, Callable, Optional

from .control_graph import build_control_graph, inspect_config_parity, online_servos_from_bus
from .profiles import active_profile
from .state import starting_secs, tilt_deg
from .version_manifest import read_imu_version_from_bus


def _check(cid: str, layer: str, label: str, status: str, summary: str, t0: float, detail: Any = None) -> dict[str, Any]:
    return {
        "id": cid,
        "layer": layer,
        "label": label,
        "status": status,
        "duration_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        "summary": summary,
        "detail": detail,
    }


def _overall(checks: list[dict[str, Any]]) -> str:
    if any(c["status"] == "failed" for c in checks):
        return "failed"
    if any(c["status"] == "warn" for c in checks):
        return "warn"
    return "ok"


def run_passive_loop_test(
    *,
    robotd=None,
    servo=None,
    sensors=None,
    log=None,
    state_dir: Optional[str] = None,
    parity_root: str = "/",
) -> dict[str, Any]:
    """Non-destructive control-system audit (never grabs the UART away from robotd)."""
    started = time.perf_counter()
    prof = active_profile(state_dir)
    min_v = (prof.get("voltage") or {}).get("min_v", 6.5)
    expected_joints = len(prof.get("joints") or []) or 15
    checks: list[dict[str, Any]] = []

    # 1. Config & Systemd Parity
    t0 = time.perf_counter()
    parity = inspect_config_parity(servo=servo, root=parity_root)
    drifts = parity.get("drifts") or []
    if any(d.get("severity") == "error" for d in drifts):
        checks.append(_check("config_parity", "Power & Bus", "Systemd / TOML / IMU Lock Parity", "failed",
                             "; ".join(d["summary"] for d in drifts), t0, parity))
    elif drifts:
        checks.append(_check("config_parity", "Power & Bus", "Systemd / TOML / IMU Lock Parity", "warn",
                             "; ".join(d["summary"] for d in drifts), t0, parity))
    else:
        tport = (parity.get("toml") or {}).get("port") or "n/a"
        checks.append(_check("config_parity", "Power & Bus", "Systemd / TOML / IMU Lock Parity", "ok",
                             f"Aligned on {tport} ({parity['calibration'].get('calibrated', 0)}/{expected_joints} calibrated)",
                             t0, parity))

    # 2. Power Rail & Transport
    t0 = time.perf_counter()
    now = time.monotonic()
    bus = getattr(getattr(robotd, "bus", None), "value", None) if robotd is not None else None
    health = getattr(getattr(robotd, "health", None), "value", None) if robotd is not None else None
    pol = getattr(getattr(robotd, "policies", None), "value", None) if robotd is not None else None
    st = getattr(getattr(robotd, "state", None), "value", None) if robotd is not None else None
    present = getattr(robotd, "present", None) if robotd is not None else None
    servo_open = servo is not None and getattr(servo, "state", None) == "open"
    sv_snap = servo.snapshot() if servo is not None else {}
    volts = sv_snap.get("avg_volts") if servo_open else ((health or {}).get("battery") or {}).get("volts")
    if isinstance(volts, (int, float)):
        v_st = "failed" if volts < min_v else "ok"
        checks.append(_check("power_rail", "Power & Bus", "Bus Supply Voltage", v_st,
                             f"{volts:.1f} V (min {min_v:.1f} V)", t0, {"volts": volts, "min_v": min_v}))
    else:
        checks.append(_check("power_rail", "Power & Bus", "Bus Supply Voltage", "warn",
                             "Voltage telemetry unavailable (bus offline or robotd waiting)", t0, None))

    # 3. robotd RT Loop & Startup State
    t0 = time.perf_counter()
    loop = (health or {}).get("control_loop") or {}
    starting_s = starting_secs(robotd, bus, now) if robotd is not None and bus else None
    if robotd is None or getattr(robotd, "addr", None) == "none":
        checks.append(_check("robotd_rt", "RT Loop", "robotd 50Hz Controller", "idle",
                             "Bench / Flasher mode (no robotd socket configured)", t0, None))
    elif servo_open:
        checks.append(_check("robotd_rt", "RT Loop", "robotd 50Hz Controller", "warn",
                             "Paused while Studio owns Servo Tuning bus", t0, None))
    elif present is not True:
        checks.append(_check("robotd_rt", "RT Loop", "robotd 50Hz Controller", "failed",
                             "robotd IPC disconnected (/run/robotd.sock)", t0, None))
    elif starting_s is not None and starting_s > 15.0:
        checks.append(_check("robotd_rt", "RT Loop", "robotd 50Hz Controller", "failed",
                             f"Stuck in startup phase ({(bus or {}).get('phase')}) for {starting_s:.0f}s", t0, bus))
    else:
        hz = loop.get("achieved_hz")
        tgt = loop.get("target_hz")
        missed = loop.get("missed")
        mode = (bus or {}).get("mode")
        phase = (bus or {}).get("phase")
        act_pol = (pol or {}).get("active") if isinstance(pol, dict) else None
        st_status = "warn" if phase in ("waiting_for_bus", "configuration_error") else "ok"
        checks.append(_check("robotd_rt", "RT Loop", "robotd 50Hz Controller", st_status,
                             f"{mode}/{phase} · {hz or '—'}/{tgt or '—'} Hz · missed={missed if missed is not None else '—'} · policy={act_pol or 'none'}",
                             t0, {"mode": mode, "phase": phase, "loop": loop, "active_policy": act_pol}))

    # 4. Actuators Feedback Check (from robotd or open servo snapshot)
    t0 = time.perf_counter()
    if servo_open:
        on = sv_snap.get("online", 0)
        st_act = "ok" if on >= expected_joints else ("warn" if on > 0 else "failed")
        checks.append(_check("actuators_ipc", "Actuators", f"{expected_joints}-DOF Actuator Bus", st_act,
                             f"{on}/{expected_joints} online @ Studio bus (drop {sv_snap.get('drop_pct', '—')}%)", t0, None))
    elif bus:
        bus_age = robotd.bus.age(now) if hasattr(robotd, "bus") else None
        on = online_servos_from_bus(bus, present=present, bus_age_s=bus_age)
        if on == expected_joints:
            checks.append(_check("actuators_ipc", "Actuators", f"{expected_joints}-DOF Actuator Bus", "ok",
                                 f"{on}/{expected_joints} online via robotd IPC", t0, {"online": on}))
        elif on is not None and on > 0:
            checks.append(_check("actuators_ipc", "Actuators", f"{expected_joints}-DOF Actuator Bus", "warn",
                                 f"Only {on}/{expected_joints} online via robotd IPC", t0, {"online": on}))
        else:
            checks.append(_check("actuators_ipc", "Actuators", f"{expected_joints}-DOF Actuator Bus", "failed",
                                 f"0/{expected_joints} servos responding in robotd IPC", t0, {"online": on}))
    else:
        checks.append(_check("actuators_ipc", "Actuators", f"{expected_joints}-DOF Actuator Bus", "warn",
                             "No live servo feedback from robotd yet", t0, None))

    # 5. Proprioception (IMU 200)
    t0 = time.perf_counter()
    native = (bus or {}).get("native") if isinstance((bus or {}).get("native"), dict) else {}
    imu_h = (health or {}).get("imu") or {}
    bus_err = str((bus or {}).get("error") or (health or {}).get("reason") or "")
    grav = ((st or {}).get("safety") or {}).get("gravity") if isinstance(st, dict) else None
    if grav is None and isinstance(bus, dict):
        s_imu = ((bus.get("last_sample") or {}).get("imu") or {})
        if s_imu.get("valid") is True:
            grav = s_imu.get("gravity")
    tilt = tilt_deg(grav)
    if (parity.get("imu_lock") or {}).get("stale"):
        checks.append(_check("imu_200", "Proprioception", "IMU 200 Stream & Mount", "failed",
                             f"Blocked by stale IMU lock ({parity['imu_lock'].get('reason')})", t0, parity["imu_lock"]))
    elif "imu200" in bus_err.lower() or "qinmo" in bus_err.lower():
        checks.append(_check("imu_200", "Proprioception", "IMU 200 Stream & Mount", "failed",
                             bus_err, t0, {"imu_health": imu_h, "error": bus_err}))
    elif imu_h.get("ready") is True:
        mount_ok = native.get("imu_mount_verified")
        imu_st = "ok" if mount_ok is not False else "warn"
        tilt_txt = f"{tilt:.1f}° tilt" if isinstance(tilt, (int, float)) else "no tilt"
        checks.append(_check("imu_200", "Proprioception", "IMU 200 Stream & Mount", imu_st,
                             f"Connected ({native.get('configured_imu_profile') or 'auto'}) · {tilt_txt} · verified={mount_ok}",
                             t0, {"ready": True, "mount_verified": mount_ok, "tilt_deg": tilt}))
    else:
        checks.append(_check("imu_200", "Proprioception", "IMU 200 Stream & Mount", "failed" if present else "warn",
                             bus_err or "IMU 200 not ready on bus", t0, {"imu_health": imu_h}))

    # 6. Exteroception (Camera + ToF)
    t0 = time.perf_counter()
    cam = sensors.camera_snapshot() if sensors is not None and hasattr(sensors, "camera_snapshot") else {}
    tof = sensors.tof_snapshot() if sensors is not None and hasattr(sensors, "tof_snapshot") else {}
    cam_ok = bool(cam.get("connected") or cam.get("reachable"))
    tof_ok = bool(tof.get("connected"))
    ext_st = "ok" if (cam_ok and tof_ok) else ("warn" if (cam_ok or tof_ok) else "warn")
    checks.append(_check("exteroception", "Exteroception", "Camera (mediad) & ToF (0x52)", ext_st,
                         f"Camera={'ready' if cam_ok else 'idle'} · ToF={'ready' if tof_ok else 'idle'}",
                         t0, {"camera": cam, "tof": tof}))

    graph = build_control_graph(robotd=robotd, servo=servo, sensors=sensors, state_dir=state_dir, parity=parity)
    act_node = next((n for n in graph.get("nodes") or [] if n.get("id") == "actuators"), {})
    act_metrics = act_node.get("metrics") or {}
    faults = act_metrics.get("faults") or []
    t0 = time.perf_counter()
    if faults:
        err_f = [f for f in faults if f.get("severity") == "error"]
        st_h = "failed" if err_f else "warn"
        top_txt = "; ".join(f["summary"] for f in faults[:3])
        checks.append(_check("servo_health_matrix", "Actuators", "Per-Servo Health & Calibration Safety", st_h,
                             f"{len(faults)} fault(s): {top_txt}", t0, {"faults": faults, "servos": act_metrics.get("servos")}))
    else:
        checks.append(_check("servo_health_matrix", "Actuators", "Per-Servo Health & Calibration Safety", "ok",
                             f"No latched alarms, limit traps, or drift across {len(act_metrics.get('servos') or [])} servos", t0, None))
    return {
        "schema": "armature-loop-test/1",
        "mode": "passive",
        "status": _overall(checks),
        "duration_ms": round((time.perf_counter() - started) * 1000.0, 2),
        "checks": checks,
        "config_parity": parity,
        "control_graph": graph,
    }


async def run_active_servo_loop_test(
    *,
    robotd=None,
    servo=None,
    sensors=None,
    log=None,
    state_dir: Optional[str] = None,
    parity_root: str = "/",
    confirm_active: bool = False,
    pulse_id: Optional[int] = None,
    timing_samples: int = 20,
    scan_all: bool = False,
    take_bus_fn: Optional[Callable[[str], Awaitable[tuple[bool, Optional[str]]]]] = None,
    hand_back_fn: Optional[Callable[[str], Awaitable[tuple[bool, Optional[str]]]]] = None,
) -> dict[str, Any]:
    """Run passive audit + safe bus-takeover -> find 0..253 -> timing RTT -> optional pulse -> handback."""
    if not confirm_active:
        raise ValueError("Active hardware loop test requires confirm_active=True (temporarily pauses robotd)")
    if servo is None:
        raise RuntimeError("Servo subsystem unavailable on this host")

    passive = run_passive_loop_test(
        robotd=robotd, servo=servo, sensors=sensors, log=log, state_dir=state_dir, parity_root=parity_root
    )
    checks = list(passive["checks"])
    started = time.perf_counter()
    prof = active_profile(state_dir)
    expected_ids = {int(j["id"]) for j in (prof.get("joints") or []) if "id" in j}
    was_open = getattr(servo, "state", None) == "open"
    took_here = False

    try:
        if not was_open:
            if take_bus_fn is None:
                raise RuntimeError("Bus takeover callback unavailable")
            t0 = time.perf_counter()
            ok_take, why_take = await take_bus_fn("Hardware Loop Test")
            if not ok_take:
                checks.append(_check("bus_takeover", "Actuators", "Bus Takeover (pause robotd)", "failed",
                                     str(why_take or "Failed taking over bus"), t0, None))
                return {
                    "schema": "armature-loop-test/1",
                    "mode": "active",
                    "status": "failed",
                    "duration_ms": round((time.perf_counter() - started) * 1000.0, 2),
                    "checks": checks,
                    "config_parity": passive["config_parity"],
                    "control_graph": passive["control_graph"],
                }
            took_here = True
            checks.append(_check("bus_takeover", "Actuators", "Bus Takeover (pause robotd)", "ok",
                                 "Paused robotd cleanly for direct bus audit", t0, None))

        ops = getattr(servo, "ops", None)
        if ops is None:
            raise RuntimeError("Servo operations handle unavailable after bus open")

        # Direct bus discovery (fast canonical + 0,1,200 by default, or full 0..253 if scan_all)
        t0 = time.perf_counter()
        tok = servo.op_begin("find" if scan_all else "scan")
        try:
            if scan_all:
                find_res = await asyncio.to_thread(ops.handle, {"op": "find"}, tok)
                rows = (find_res or {}).get("found") or []
                found_servos = [r for r in rows if r.get("kind") == "servo"]
                found_ids = {int(r["id"]) for r in found_servos}
                imu_row = next((r for r in rows if r.get("id") == 200), None)
            else:
                probe_ids = ",".join(str(x) for x in sorted(expected_ids | {0, 1, 200}))
                find_res = await asyncio.to_thread(ops.handle, {"op": "scan", "ids": probe_ids}, tok)
                all_ids = [int(i) for i in ((find_res or {}).get("found") or [])]
                found_ids = {i for i in all_ids if i != 200}
                imu_row = {"id": 200} if 200 in all_ids else None
        finally:
            servo.op_end(tok)
        unassigned = sorted(i for i in found_ids if i not in expected_ids)
        missing = sorted(expected_ids - found_ids)

        raw_bus = getattr(ops, "bus", None)
        imu_ver = await asyncio.to_thread(read_imu_version_from_bus, raw_bus)
        imu_layout = None
        if raw_bus is not None and (imu_ver.get("detected") or imu_row):
            def _probe_imu_layout():
                try:
                    qin = raw_bus.read(200, 24, 16)[1]
                    leg = raw_bus.read(200, 56, 16)[1]
                    return {
                        "qinmo_24_nonzero": any(b != 0 for b in qin),
                        "legacy_56_nonzero": any(b != 0 for b in leg),
                    }
                except Exception:
                    return None
            imu_layout = await asyncio.to_thread(_probe_imu_layout)
        if imu_ver.get("detected"):
            layout_hint = ""
            if imu_layout and imu_layout.get("legacy_56_nonzero") and not imu_layout.get("qinmo_24_nonzero"):
                layout_hint = " · Regs 56..71 active (Legacy/MD map)"
            elif imu_layout and imu_layout.get("qinmo_24_nonzero"):
                layout_hint = " · Regs 24..39 active (Qinmo map)"
            checks.append(_check("active_imu_regs", "Proprioception", "Active IMU 200 Register Probe", "ok",
                                 f"ID 200 fw {imu_ver.get('firmware') or 'ok'} model={imu_ver.get('model_number') or '—'} who_am_i={imu_ver.get('who_am_i') or '—'}{layout_hint}",
                                 t0, {**imu_ver, "layout": imu_layout}))
        elif imu_row:
            checks.append(_check("active_imu_regs", "Proprioception", "Active IMU 200 Register Probe", "ok",
                                 f"ID 200 responding (fw {imu_row.get('firmware') or '—'})", t0, imu_row))
        else:
            checks.append(_check("active_imu_regs", "Proprioception", "Active IMU 200 Register Probe", "failed",
                                 "IMU ID 200 did not respond on direct ping", t0, None))

        if missing or unassigned:
            st_f = "failed" if not found_ids else "warn"
            msg = f"Found {len(found_ids & expected_ids)}/{len(expected_ids)} canonical"
            if missing:
                msg += f"; missing={missing}"
            if unassigned:
                msg += f"; unassigned_ids={unassigned}"
            checks.append(_check("active_scan_253", "Actuators", "Direct Servo Bus Ping", st_f, msg, t0, find_res))
        else:
            checks.append(_check("active_scan_253", "Actuators", "Direct Servo Bus Ping", "ok",
                                 f"All {len(expected_ids)}/{len(expected_ids)} canonical servos responding", t0, find_res))

        # Half-duplex RTT & jitter timing test
        if found_ids:
            t0 = time.perf_counter()
            tok = servo.op_begin("timing")
            try:
                t_res = await asyncio.to_thread(ops.handle, {"op": "timing", "n": max(10, min(200, int(timing_samples)))}, tok)
            finally:
                servo.op_end(tok)
            fails = int((t_res or {}).get("fails", 0))
            avg_ms = (t_res or {}).get("avg_ms")
            p99_ms = (t_res or {}).get("p99_ms")
            t_st = "failed" if fails > 5 else ("warn" if fails > 0 or (isinstance(avg_ms, (int, float)) and avg_ms > 12.0) else "ok")
            checks.append(_check("bus_rtt_timing", "Power & Bus", "Half-Duplex Sync Read RTT", t_st,
                                 f"avg={avg_ms} ms · p99={p99_ms} ms · fails={fails}", t0, t_res))

            t0 = time.perf_counter()
            tok = servo.op_begin("health_audit")
            try:
                audit_res = await asyncio.to_thread(ops.handle, {"op": "health_audit"}, tok)
            finally:
                servo.op_end(tok)
            audit_faults = (audit_res or {}).get("faults") or []
            if audit_faults:
                top_a = "; ".join(f["summary"] for f in audit_faults[:3])
                checks.append(_check("active_servo_audit", "Actuators", "EEPROM Protection, Limits & Alarms Audit",
                                     (audit_res or {}).get("status", "warn"), f"{len(audit_faults)} issue(s): {top_a}", t0, audit_res))
            else:
                checks.append(_check("active_servo_audit", "Actuators", "EEPROM Protection, Limits & Alarms Audit", "ok",
                                     f"All {len((audit_res or {}).get('audited_ids') or [])} servos clean (protection regs & reg 65 OK)",
                                     t0, audit_res))

        # Optional gated single-joint micro-pulse
        if pulse_id is not None:
            t0 = time.perf_counter()
            tok = servo.op_begin("pulse")
            try:
                p_res = await asyncio.to_thread(ops.handle, {"op": "pulse", "id": int(pulse_id)}, tok)
                checks.append(_check("actuator_pulse", "Actuators", f"Micro-Pulse Servo ID {pulse_id}", "ok",
                                     f"Pulsed ID {pulse_id} ±55 ticks cleanly", t0, p_res))
            except Exception as exc:  # noqa: BLE001
                checks.append(_check("actuator_pulse", "Actuators", f"Micro-Pulse Servo ID {pulse_id}", "failed",
                                     str(exc), t0, None))
            finally:
                servo.op_end(tok)
    finally:
        if took_here and hand_back_fn is not None:
            t0 = time.perf_counter()
            ok_gb, why_gb = await hand_back_fn("Hardware Loop Test complete")
            checks.append(_check("bus_handback", "RT Loop", "Clean Bus Handback to robotd",
                                 "ok" if ok_gb else "warn",
                                 "Returned bus to robotd cleanly" if ok_gb else str(why_gb or "Handback warning"), t0, None))

    return {
        "schema": "armature-loop-test/1",
        "mode": "active",
        "status": _overall(checks),
        "duration_ms": round((time.perf_counter() - started) * 1000.0, 2),
        "checks": checks,
        "config_parity": passive["config_parity"],
        "control_graph": passive["control_graph"],
    }


async def run_servo_probe(
    *,
    servo=None,
    mode: str = "audit",
    servo_id: Optional[int] = None,
    allow_nudge: bool = False,
    confirm_probe: bool = False,
    take_bus_fn: Optional[Callable[[str], Awaitable[tuple[bool, Optional[str]]]]] = None,
    hand_back_fn: Optional[Callable[[str], Awaitable[tuple[bool, Optional[str]]]]] = None,
) -> dict[str, Any]:
    """Run passive servo EEPROM health audit, or confirmation-gated unjam reboot + 15% bounded nudge."""
    if servo is None:
        raise RuntimeError("Servo subsystem unavailable on this host")
    m = str(mode or "audit").strip().lower()
    if m == "unjam" and not confirm_probe:
        raise ValueError("Unjam / bounded nudge requires explicit confirm_probe=True")
    if m not in ("audit", "unjam"):
        raise ValueError(f"Unsupported servo probe mode: {m!r}")

    was_open = getattr(servo, "state", None) == "open"
    took_here = False
    try:
        if not was_open:
            if take_bus_fn is None:
                raise RuntimeError("Bus takeover callback unavailable")
            ok_take, why_take = await take_bus_fn("Servo Health Probe")
            if not ok_take:
                return {"ok": False, "error": str(why_take or "Failed taking over bus")}
            took_here = True
        ops = getattr(servo, "ops", None)
        if ops is None:
            raise RuntimeError("Servo operations handle unavailable after bus open")
        if m == "audit":
            tok = servo.op_begin("health_audit")
            try:
                ids = [int(servo_id)] if servo_id is not None else None
                res = await asyncio.to_thread(ops.handle, {"op": "health_audit", "ids": ids}, tok)
                return {"ok": True, "mode": "audit", "data": res}
            finally:
                servo.op_end(tok)
        if servo_id is None:
            raise ValueError("servo_id is required for unjam/nudge probe")
        tok = servo.op_begin("unjam_probe")
        try:
            res = await asyncio.to_thread(
                ops.handle,
                {"op": "unjam_probe", "id": int(servo_id), "allow_nudge": bool(allow_nudge), "confirm": True},
                tok,
            )
            return {"ok": True, "mode": "unjam", "data": res}
        finally:
            servo.op_end(tok)
    finally:
        if took_here and hand_back_fn is not None:
            await hand_back_fn("Servo Health Probe complete")


def run_remediation(action: str, *, helper_mod=None, flasher=None, by: str = "Studio Eval") -> dict[str, Any]:
    """Execute one deterministic 1-click Auto-Fix action."""
    act = str(action or "").strip()
    if act == "eval.fix_sync_bus_port":
        if helper_mod is None or not helper_mod.available():
            return {"ok": False, "error": "microduck-helper is only available on robot hardware"}
        ok, msg, detail = helper_mod.sync_bus_port(by=by)
        return {"ok": bool(ok), "action": act, "message": msg, "detail": detail, **({} if ok else {"error": msg})}
    if act == "eval.fix_clear_imu_lock":
        if helper_mod is None or not helper_mod.available():
            return {"ok": False, "error": "microduck-helper is only available on robot hardware"}
        ok, msg, detail = helper_mod.clear_stale_imu_lock(by=by)
        return {"ok": bool(ok), "action": act, "message": msg, "detail": detail, **({} if ok else {"error": msg})}
    if act == "eval.fix_restart_robotd":
        if helper_mod is None or not helper_mod.available():
            return {"ok": False, "error": "microduck-helper is only available on robot hardware"}
        ok, msg, detail = helper_mod.robotd_restart(by=by)
        return {"ok": bool(ok), "action": act, "message": msg, "detail": detail, **({} if ok else {"error": msg})}
    if act == "eval.fix_phone_tls":
        if flasher is None or not hasattr(flasher, "run_local_phone_tls"):
            return {"ok": False, "error": "Phone TLS helper unavailable"}
        data = flasher.run_local_phone_tls()
        return {"ok": True, "action": act, "message": "Phone HTTPS certificate regenerated", "detail": data}
    return {"ok": False, "error": f"Unknown remediation action: {act}"}
