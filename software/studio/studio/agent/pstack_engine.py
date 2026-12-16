"""Reticulated 7-Stage Studio Engineering Pipeline & Native pstack Orchestration Engine."""

from __future__ import annotations

import time
from typing import Any

PIPELINE_STAGES: tuple[dict[str, Any], ...] = (
    {
        "id": "stage_0_provisioning",
        "index": 0,
        "title": "0. Flash & Provisioning",
        "short": "Flash",
        "route": "/flash",
        "graph_nodes": (),
    },
    {
        "id": "stage_1_os_parity",
        "index": 1,
        "title": "1. OS & Config Parity",
        "short": "Parity",
        "route": "/eval",
        "graph_nodes": ("rt_loop",),
    },
    {
        "id": "stage_2_bus_power",
        "index": 2,
        "title": "2. Bus & Power Rail",
        "short": "Bus/V",
        "route": "/servos",
        "graph_nodes": ("power_bus",),
    },
    {
        "id": "stage_3_actuator_safety",
        "index": 3,
        "title": "3. Servo Safety & EEPROM",
        "short": "Safety",
        "route": "/eval",
        "graph_nodes": ("actuators",),
    },
    {
        "id": "stage_4_kinematic_zero_imu",
        "index": 4,
        "title": "4. Zero Pose & IMU",
        "short": "Zero/IMU",
        "route": "/imu",
        "graph_nodes": ("imu",),
    },
    {
        "id": "stage_5_control_stance",
        "index": 5,
        "title": "5. 50Hz RT & Stance",
        "short": "Stance",
        "route": "/",
        "graph_nodes": ("rt_loop",),
    },
    {
        "id": "stage_6_exteroception_ai",
        "index": 6,
        "title": "6. Sensors & AI",
        "short": "Sensors",
        "route": "/camera",
        "graph_nodes": ("exteroception",),
    },
)


def _worst(statuses: list[str]) -> str:
    if any(s in ("failed", "blocked") for s in statuses):
        return "failed"
    if any(s == "warn" for s in statuses):
        return "warn"
    if statuses and all(s == "ok" for s in statuses):
        return "ok"
    if any(s == "active" for s in statuses):
        return "active"
    return "idle"


def evaluate_pipeline(
    *,
    profile: dict[str, Any] | None = None,
    manifest: dict[str, Any] | None = None,
    eval_map: dict[str, Any] | None = None,
    pending_confirmations: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Evaluate all 7 Studio commissioning & operational stages into one deterministic state machine."""
    emap = eval_map or {}
    prof = profile or {}
    man = manifest or {}
    pending = pending_confirmations or []

    cgraph = emap.get("control_graph") or {}
    nodes_by_id = {n.get("id"): n for n in (cgraph.get("nodes") or []) if isinstance(n, dict) and n.get("id")}
    parity = emap.get("config_parity") or {}
    ev_map = emap.get("actuator_evidence_map") or {}
    ev_sum = ev_map.get("summary") or {}
    pipes_by_id = {p.get("id"): p for p in (emap.get("pipelines") or []) if isinstance(p, dict) and p.get("id")}
    detected = emap.get("detected_errors") or []

    flasher = emap.get("flasher") or {}
    ch343 = man.get("ch343") or {}
    imu_cat = man.get("imu_catalog") or {}

    pb = nodes_by_id.get("power_bus") or {}
    act = nodes_by_id.get("actuators") or {}
    imu_node = nodes_by_id.get("imu") or {}
    rt_node = nodes_by_id.get("rt_loop") or {}
    ext_node = nodes_by_id.get("exteroception") or {}

    stages_out: list[dict[str, Any]] = []
    blockers: list[dict[str, Any]] = []

    def push_stage(
        spec: dict[str, Any],
        status: str,
        summary: str,
        stage_blockers: list[dict[str, Any]],
        fix_actions: list[dict[str, str]],
        metrics: dict[str, Any],
    ) -> None:
        stages_out.append({
            "id": spec["id"],
            "index": spec["index"],
            "title": spec["title"],
            "short": spec["short"],
            "route": spec["route"],
            "status": status,
            "summary": summary,
            "blockers": stage_blockers,
            "fix_actions": fix_actions,
            "metrics": metrics,
        })
        for b in stage_blockers:
            blockers.append({"stage_id": spec["id"], "stage_title": spec["title"], **b})

    # Stage 0: Flash & Provisioning
    flash_pipe = pipes_by_id.get("flash") or {}
    s0_blockers: list[dict[str, Any]] = []
    s0_fixes: list[dict[str, str]] = []
    latest_job = flasher.get("latest_job") or {}
    if flash_pipe.get("status") == "failed":
        s0_blockers.append({"code": "FLASH_OR_PROVISION_FAIL", "severity": "error", "summary": "Host flash/provisioning pipeline reported an error."})
        s0_fixes.append({"id": "open_route:/flash", "label": "Inspect Flasher"})
    s0_status = "failed" if s0_blockers else ("ok" if not flasher.get("enabled") or latest_job.get("ok") else "ok")
    s0_sum = f"Suite {man.get('suite_version', 'dev')} · IMU catalog {', '.join(imu_cat.get('versions') or ['0.2'])}"
    push_stage(PIPELINE_STAGES[0], s0_status, s0_sum, s0_blockers, s0_fixes, {
        "suite_version": man.get("suite_version"),
        "flasher_enabled": bool(flasher.get("enabled")),
    })

    # Stage 1: OS & Config Parity
    s1_blockers: list[dict[str, Any]] = []
    s1_fixes: list[dict[str, str]] = []
    if ch343.get("cdc_acm_hijacked"):
        s1_blockers.append({"code": "CH343_CDC_ACM_HIJACK", "severity": "error", "summary": "CH343 serial captured by cdc_acm instead of usb_ch343."})
        s1_fixes.append({"id": "eval.fix_sync_bus_port", "label": "Sync Bus Port & Rules"})
    if parity.get("ok") is False:
        for dr in parity.get("drifts") or []:
            kind = str(dr.get("kind") or "PARITY_DRIFT")
            s1_blockers.append({"code": kind, "severity": "error", "summary": str(dr.get("detail") or dr.get("summary") or kind)})
            if "BUS_PORT" in kind:
                s1_fixes.append({"id": "eval.fix_sync_bus_port", "label": "Fix Bus Port Drift"})
            elif "IMU_LOCK" in kind:
                s1_fixes.append({"id": "eval.fix_clear_imu_lock", "label": "Clear Stale IMU Lock"})
    s1_status = "failed" if any(b["severity"] == "error" for b in s1_blockers) else ("warn" if s1_blockers else ("ok" if parity else "idle"))
    s1_sum = "Parity aligned" if s1_status == "ok" else f"{len(s1_blockers)} OS/config drift(s)"
    push_stage(PIPELINE_STAGES[1], s1_status, s1_sum, s1_blockers, s1_fixes, {
        "parity_ok": parity.get("ok"),
        "toml_port": (parity.get("toml") or {}).get("port"),
        "systemd_port": (parity.get("systemd") or {}).get("effective_port"),
        "ch343_nodes": ch343.get("ch343_nodes") or [],
    })

    # Stage 2: Bus & Power Rail
    s2_blockers: list[dict[str, Any]] = []
    s2_fixes: list[dict[str, str]] = []
    pb_metrics = pb.get("metrics") or {}
    act_metrics = act.get("metrics") or {}
    online = act_metrics.get("online")
    expected_joints = len(prof.get("joints") or []) or 15
    avg_v = pb_metrics.get("volts")
    brownout_v = float(((prof.get("voltage") or {}).get("brownout_v")) or 6.5)
    if pb.get("status") == "failed":
        s2_blockers.append({"code": "POWER_OR_BUS_FAULT", "severity": "error", "summary": str(pb.get("summary") or "Power/bus fault")})
        s2_fixes.append({"id": "open_route:/servos", "label": "Open Servos"})
    if isinstance(avg_v, (int, float)) and avg_v < brownout_v:
        s2_blockers.append({"code": "BROWNOUT_RISK", "severity": "error", "summary": f"Bus voltage {avg_v}V < brownout floor {brownout_v}V"})
    if isinstance(online, int) and online < expected_joints:
        s2_blockers.append({"code": "SERVO_BUS_INCOMPLETE", "severity": "warn" if online > 0 else "error", "summary": f"Only {online}/{expected_joints} servos responding on bus"})
        s2_fixes.append({"id": "open_route:/servos", "label": "Scan Servo Bus"})
    s2_status = _worst([pb.get("status") or "idle", *[("failed" if b["severity"] == "error" else "warn") for b in s2_blockers]])
    s2_sum = f"{avg_v if avg_v is not None else '—'}V · {online if online is not None else '—'}/{expected_joints} servos"
    push_stage(PIPELINE_STAGES[2], s2_status, s2_sum, s2_blockers, s2_fixes, {
        "volts": avg_v,
        "brownout_v": brownout_v,
        "online": online,
        "expected": expected_joints,
        "port": pb_metrics.get("port"),
    })

    # Stage 3: Servo Safety & EEPROM Evidence Map
    s3_blockers: list[dict[str, Any]] = []
    s3_fixes: list[dict[str, str]] = []
    seized_ids = ev_sum.get("seized_or_faulted_ids") or []
    weak_unload_ids = ev_sum.get("unprotected_unload_ids") or []
    sat_ids = ev_sum.get("offset_saturation_ids") or []
    if seized_ids:
        s3_blockers.append({"code": "SEIZED_OR_FAULTED_SERVOS", "severity": "error", "summary": f"Faulted/seized servo IDs: {seized_ids} (inspect linkage or run bounded unjam probe)"})
        s3_fixes.append({"id": "eval.servo.audit", "label": "Audit Servo Registers"})
    if weak_unload_ids:
        s3_blockers.append({"code": "UNLOAD_PROTECTION_WEAK", "severity": "warn", "summary": f"{len(weak_unload_ids)} servos have unload=4 {weak_unload_ids}"})
        s3_fixes.append({"id": "eval.evidence.harden_btn", "label": "Harden Protection (unload=44)"})
    if sat_ids:
        s3_blockers.append({"code": "OFFSET_NEAR_SATURATION", "severity": "warn", "summary": f"Offsets near +/-2047 limit: {sat_ids}"})
    # Include severe actuator faults not already summarized
    for f in (act_metrics.get("faults") or [])[:4]:
        code = str(f.get("code") or "")
        if code in ("OVERLOAD_OR_CURRENT_LATCH", "ANGLE_LIMIT_TRAP", "MECHANICAL_BIND_OR_STALL", "DEAD_MOTOR_OR_OPEN_DRIVE"):
            s3_blockers.append({"code": code, "severity": "error", "summary": str(f.get("summary") or code)})
    s3_status = "failed" if any(b["severity"] == "error" for b in s3_blockers) else ("warn" if s3_blockers else ("ok" if online else "idle"))
    s3_sum = (
        f"Seized: {len(seized_ids)} · Weak unload: {len(weak_unload_ids)} · Offset warn: {len(sat_ids)}"
        if (seized_ids or weak_unload_ids or sat_ids)
        else "EEPROM & health clean"
    )
    push_stage(PIPELINE_STAGES[3], s3_status, s3_sum, s3_blockers, s3_fixes, {
        "seized_ids": seized_ids,
        "unprotected_unload_ids": weak_unload_ids,
        "offset_saturation_ids": sat_ids,
    })

    # Stage 4: Kinematic Zero Pose & IMU Orientation
    s4_blockers: list[dict[str, Any]] = []
    s4_fixes: list[dict[str, str]] = []
    mismatch_ids = ev_sum.get("calib_commit_mismatch_ids") or []
    if mismatch_ids:
        s4_blockers.append({"code": "CALIB_COMMIT_MISMATCH", "severity": "warn", "summary": f"{len(mismatch_ids)} joints have EEPROM offsets while robotd TOML is calibrated=false"})
        s4_fixes.append({"id": "open_route:/servos", "label": "Zero & Commit"})
    if imu_node.get("status") in ("failed", "warn"):
        s4_blockers.append({"code": "IMU_NOT_READY", "severity": "error" if imu_node.get("status") == "failed" else "warn", "summary": str(imu_node.get("summary") or "IMU requires calibration/profile check")})
        s4_fixes.append({"id": "open_route:/imu", "label": "Open IMU"})
    for f in (act_metrics.get("faults") or []):
        if f.get("code") == "UNCALIBRATED_JOINT_DRIFT":
            s4_blockers.append({"code": "UNCALIBRATED_JOINT_DRIFT", "severity": "warn", "summary": "Uncalibrated joints sit >45 deg off 2048; Soft Stand blocked without verify"})
            break
    s4_status = "failed" if any(b["severity"] == "error" for b in s4_blockers) else ("warn" if s4_blockers else ("ok" if imu_node.get("status") == "ok" else "idle"))
    s4_sum = str(imu_node.get("summary") or ("Zero/IMU ready" if s4_status == "ok" else "Calibration incomplete"))
    push_stage(PIPELINE_STAGES[4], s4_status, s4_sum, s4_blockers, s4_fixes, {
        "imu_status": imu_node.get("status"),
        "calib_commit_mismatch_ids": mismatch_ids,
    })

    # Stage 5: 50Hz RT Loop & Stance
    s5_blockers: list[dict[str, Any]] = []
    s5_fixes: list[dict[str, str]] = []
    rt_status = rt_node.get("status") or "idle"
    rt_metrics = rt_node.get("metrics") or {}
    if rt_status in ("failed", "warn"):
        s5_blockers.append({"code": "ROBOTD_RT_ISSUE", "severity": "error" if rt_status == "failed" else "warn", "summary": str(rt_node.get("summary") or "robotd RT issue")})
        s5_fixes.append({"id": "eval.fix_restart_robotd", "label": "Restart robotd"})
    elif s4_status == "failed" or seized_ids:
        s5_blockers.append({"code": "STAND_GATED_BY_SAFETY", "severity": "warn", "summary": "Standing/walking safely gated until Stage 3/4 faults clear."})
    s5_status = "failed" if any(b["severity"] == "error" for b in s5_blockers) else ("warn" if s5_blockers else ("ok" if rt_status == "ok" else "idle"))
    s5_sum = str(rt_node.get("summary") or f"robotd {rt_metrics.get('hz', '—')} Hz")
    push_stage(PIPELINE_STAGES[5], s5_status, s5_sum, s5_blockers, s5_fixes, rt_metrics)

    # Stage 6: Exteroception, Gamepad & AI
    s6_blockers: list[dict[str, Any]] = []
    s6_fixes: list[dict[str, str]] = []
    ext_status = ext_node.get("status") or "idle"
    if ext_status in ("failed", "warn"):
        s6_blockers.append({"code": "SENSOR_OR_IO_ISSUE", "severity": "error" if ext_status == "failed" else "warn", "summary": str(ext_node.get("summary") or "Exteroception check")})
    s6_status = ext_status if ext_status != "idle" else ("ok" if not s6_blockers else "warn")
    s6_sum = str(ext_node.get("summary") or "Camera / ToF / Gamepad")
    push_stage(PIPELINE_STAGES[6], s6_status, s6_sum, s6_blockers, s6_fixes, ext_node.get("metrics") or {})

    current = next((s for s in stages_out if s["status"] in ("failed", "blocked")), None)
    if current is None:
        current = next((s for s in stages_out if s["status"] == "warn"), None)
    if current is None:
        current = stages_out[-1]

    ok_count = sum(1 for s in stages_out if s["status"] == "ok")
    overall = "failed" if any(s["status"] == "failed" for s in stages_out) else ("warn" if any(s["status"] == "warn" for s in stages_out) else "ok")
    top_blocker = blockers[0] if blockers else None

    return {
        "schema": "armature-pipeline/1",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "profile_id": prof.get("id") or "microduck",
        "profile_name": prof.get("name") or "Armature MicroDuck",
        "overall_status": overall,
        "current_stage_id": current["id"],
        "current_stage_index": current["index"],
        "current_stage_title": current["title"],
        "completion_pct": round(100.0 * ok_count / len(stages_out), 1),
        "ok_stages": ok_count,
        "total_stages": len(stages_out),
        "stages": stages_out,
        "blockers": blockers,
        "pending_confirmations_count": len(pending),
        "next_safe_action": (
            f"[{current['title']}] {top_blocker['summary']}"
            if top_blocker
            else "All 7 Studio engineering pipeline stages healthy."
        ),
        "pstack_gates": {
            "interrogate": "blocked" if any(b["severity"] == "error" for b in blockers) else "clear",
            "verify": "ok" if overall == "ok" and not detected else "attention_needed",
            "show_me_your_work": "active",
        },
    }


def build_context_bundle(
    *,
    profile: dict[str, Any] | None = None,
    manifest: dict[str, Any] | None = None,
    eval_map: dict[str, Any] | None = None,
    recent_logs: list[dict[str, Any]] | None = None,
    pending_confirmations: list[dict[str, Any]] | None = None,
    ledger_audit: dict[str, Any] | None = None,
    dom_snapshot: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Assemble the single canonical observability & agent context packet shared across UI, Native Agent, and MCP."""
    pipeline = evaluate_pipeline(
        profile=profile,
        manifest=manifest,
        eval_map=eval_map,
        pending_confirmations=pending_confirmations,
    )
    emap = eval_map or {}
    cgraph = emap.get("control_graph") or {}
    return {
        "schema": "armature-context/1",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "profile": profile or {},
        "manifest": manifest or {},
        "pipeline": pipeline,
        "eval_summary": emap.get("summary") or {},
        "config_parity": emap.get("config_parity") or {},
        "control_graph": {
            "status": cgraph.get("status"),
            "nodes": [
                {"id": n.get("id"), "title": n.get("title"), "status": n.get("status"), "summary": n.get("summary")}
                for n in (cgraph.get("nodes") or [])
            ],
        },
        "actuator_evidence_map": emap.get("actuator_evidence_map") or {},
        "detected_errors": (emap.get("detected_errors") or [])[:20],
        "recent_logs": list(recent_logs or [])[-25:],
        "pending_confirmations": list(pending_confirmations or []),
        "ledger_audit": ledger_audit or {},
        "dom_snapshot": dom_snapshot,
    }
