"""Per-servo hardware health classifier, calibration/stand pre-flight interlocks, and 20Hz live stall guard."""

from __future__ import annotations

import time
from typing import Any, Optional

from .bus import feetech
from .servo import NAMES

TICKS_PER_REV = 4096
DEG_PER_TICK = 360.0 / TICKS_PER_REV
OFFSET_LIMIT = 2047
UNCAL_STAND_MAX_DEG = 45.0
UNVERIFIED_DRIFT_DEG = 90.0
STALL_GAP_TICKS = 40          # ~3.5 deg target gap
STALL_PROGRESS_TICKS = 3
STALL_HOLD_S = 0.20
STALL_LOAD_ABS = 600
STALL_CURRENT_MA = 1100.0
EXTREME_CURRENT_MA = 1400.0
EXTREME_HOLD_S = 0.15
NUDGE_TORQUE_LIMIT = 150      # 15% of 1000 max
NUDGE_CURRENT_ABORT_MA = 700.0
OPEN_DRIVE_CURRENT_MA = 25.0
SAFE_UNLOAD_MASK = 0x2C       # Temp (4) + Current (8) + Overload (32) = 44
RECOMMENDED_OVERLOAD_TORQUE = 120
OVERLOAD_TORQUE_HIGH = 250
OFFSET_SATURATION_WARN = 1800
CALIB_DELTA_WARN_DEG = 30.0

# Static EEPROM/RAM protection and gain registers: addr -> (key, size_bytes)
PROTECTION_REGS = {
    8: ("resp_level", 1),
    9: ("min_angle", 2),
    11: ("max_angle", 2),
    13: ("temp_limit", 1),
    16: ("max_torque", 2),
    19: ("unload", 1),
    21: ("p", 1),
    22: ("d", 1),
    28: ("prot_current", 2),
    31: ("offset", 2),
    33: ("mode", 1),
    35: ("prot_time", 1),
    36: ("overload_torque", 1),
    38: ("overcurrent_time", 1),
    48: ("torque_limit", 2),
    50: ("p_run", 1),
    51: ("d_run", 1),
}


def _num(v: Any) -> Optional[float]:
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _normalize_row(row: dict[str, Any], calib_entry: Optional[bool], errors_count: int) -> dict[str, Any]:
    sid = int(row["id"])
    joint = row.get("en") or row.get("joint") or NAMES.get(sid, ("", f"ID {sid}"))[1]
    raw = row.get("raw") if row.get("raw") is not None else row.get("position_raw")
    volt = _num(row.get("volt") if row.get("volt") is not None else row.get("voltage_v"))
    temp = _num(row.get("temp") if row.get("temp") is not None else row.get("temperature_c"))
    temp_limit = _num(row.get("temp_limit"))
    load = _num(row.get("load") if row.get("load") is not None else row.get("load_raw"))
    cur_ma = _num(row.get("current_ma"))
    if cur_ma is None and _num(row.get("current_raw")) is not None:
        cur_ma = _num(row.get("current_raw")) * 6.5
    goal = _num(row.get("goal"))
    moving = row.get("moving")
    status_txt = str(row.get("status") or row.get("status_text") or "").strip()
    calibrated = row.get("calibrated")
    if calib_entry is not None:
        calibrated = bool(calib_entry)
    return {
        "id": sid,
        "joint": str(joint),
        "raw": int(raw) if isinstance(raw, (int, float)) else None,
        "volt": round(volt, 2) if volt is not None else None,
        "temp": round(temp, 1) if temp is not None else None,
        "temp_limit": temp_limit,
        "load": int(load) if load is not None else None,
        "current_ma": round(cur_ma, 1) if cur_ma is not None else None,
        "goal": int(goal) if goal is not None else None,
        "moving": moving,
        "torque": row.get("torque"),
        "status_text": status_txt,
        "calibrated": calibrated,
        "min_angle": row.get("min_angle"),
        "max_angle": row.get("max_angle"),
        "max_torque": row.get("max_torque"),
        "unload": row.get("unload"),
        "offset": row.get("offset"),
        "prot_current": row.get("prot_current"),
        "prot_time": row.get("prot_time"),
        "overload_torque": row.get("overload_torque"),
        "overcurrent_time": row.get("overcurrent_time"),
        "errors_count": int(errors_count or 0),
    }


def read_protection_regs(bus, sid: int) -> dict[str, Any]:
    """Read EEPROM/RAM safety & protection registers for one servo (non-destructive)."""
    out: dict[str, Any] = {}
    for addr, (key, size) in PROTECTION_REGS.items():
        try:
            val = bus.read_u8(sid, addr) if size == 1 else bus.read_u16(sid, addr)
            if addr == 31:
                val = feetech.sign15(val)
            out[key] = val
        except Exception:
            pass
    return out


def classify_servo_row(
    row: dict[str, Any],
    *,
    calib_entry: Optional[bool] = None,
    min_v: float = 6.5,
    nudge_result: Optional[dict[str, Any]] = None,
    errors_count: int = 0,
) -> dict[str, Any]:
    """Classify per-servo health into deterministic stuck/protection/calibration fault codes."""
    n = _normalize_row(row, calib_entry, errors_count)
    sid = n["id"]
    joint = n["joint"]
    faults: list[dict[str, str]] = []

    def add_fault(code: str, severity: str, summary: str) -> None:
        if any(f["code"] == code for f in faults):
            return
        faults.append({"code": code, "severity": severity, "summary": summary})

    # 1. Latched reg-65 alarms (Voltage, Encoder, Temp, Current, Load) & protection offload check
    bits = {b.strip() for b in n["status_text"].split(",") if b.strip()}
    if bits & {"Load", "Current"}:
        add_fault(
            "OVERLOAD_OR_CURRENT_LATCH",
            "error",
            f"#{sid} {joint} latched reg-65 protection alarm ({','.join(sorted(bits & {'Load', 'Current'}))})",
        )
    if bits & {"Temp", "Voltage", "Encoder"}:
        add_fault(
            "THERMAL_OR_VOLTAGE_ALARM",
            "error",
            f"#{sid} {joint} hardware alarm ({','.join(sorted(bits & {'Temp', 'Voltage', 'Encoder'}))})",
        )
    if n["unload"] == 0:
        add_fault(
            "OVERLOAD_OR_CURRENT_LATCH",
            "warn",
            f"#{sid} {joint} has EEPROM Unload Condition disabled (reg 19 = 0; thermal/overcurrent protection off)",
        )
    if n["temp"] is not None and n["temp_limit"] is not None and n["temp"] >= n["temp_limit"] - 10:
        add_fault(
            "THERMAL_OR_VOLTAGE_ALARM",
            "error" if n["temp"] >= n["temp_limit"] - 3 else "warn",
            f"#{sid} {joint} temp {n['temp']}C near limit {n['temp_limit']}C",
        )
    if n["volt"] is not None and n["volt"] < min_v:
        add_fault(
            "THERMAL_OR_VOLTAGE_ALARM",
            "error",
            f"#{sid} {joint} supply {n['volt']} V < min {min_v} V",
        )

    # 2. EEPROM Angle Limit / Offset Saturation trap
    raw = n["raw"]
    lo, hi = n["min_angle"], n["max_angle"]
    if raw is not None and isinstance(lo, int) and isinstance(hi, int) and 0 < hi <= 4095 and (lo > 0 or hi < 4095):
        if raw <= lo + 25 or raw >= hi - 25:
            add_fault(
                "ANGLE_LIMIT_TRAP",
                "error",
                f"#{sid} {joint} raw={raw} pinned against EEPROM angle limits [{lo}..{hi}]",
            )
    if isinstance(n["offset"], int) and abs(n["offset"]) >= OFFSET_LIMIT - 25:
        add_fault(
            "ANGLE_LIMIT_TRAP",
            "warn",
            f"#{sid} {joint} calibration offset={n['offset']} saturated near +/-{OFFSET_LIMIT}",
        )

    # 3. Live mechanical bind / stall detection
    goal, load, cur_ma = n["goal"], n["load"], n["current_ma"]
    if (n["torque"] == 1 or n["moving"] == 1) and raw is not None and goal is not None:
        gap = abs(goal - raw)
        if gap > STALL_GAP_TICKS and ((load is not None and abs(load) >= STALL_LOAD_ABS)
                                     or (cur_ma is not None and abs(cur_ma) >= STALL_CURRENT_MA)):
            add_fault(
                "MECHANICAL_BIND_OR_STALL",
                "error",
                f"#{sid} {joint} stalled: gap={gap} ticks, load={load}, cur={cur_ma} mA",
            )

    # 4. Nudge-test outcome classification
    if isinstance(nudge_result, dict):
        verdict = nudge_result.get("verdict")
        if verdict == "DEAD_MOTOR_OR_OPEN_DRIVE":
            add_fault(
                "DEAD_MOTOR_OR_OPEN_DRIVE",
                "error",
                f"#{sid} {joint} responded to ping/encoder but drew {nudge_result.get('max_current_ma', 0)} mA with {nudge_result.get('delta_ticks', 0)} tick motion (open motor/H-bridge fault)",
            )
        elif verdict == "MECHANICAL_BIND_OR_STALL":
            add_fault(
                "MECHANICAL_BIND_OR_STALL",
                "error",
                f"#{sid} {joint} stalled during bounded 15% torque nudge (max_cur={nudge_result.get('max_current_ma')} mA, delta={nudge_result.get('delta_ticks')} ticks)",
            )
        elif verdict == "ANGLE_LIMIT_TRAP":
            add_fault(
                "ANGLE_LIMIT_TRAP",
                "error",
                f"#{sid} {joint} blocked by angle limits during bounded nudge",
            )

    # 5. Uncalibrated / large-drift risk before Soft Stand / Enable Stance
    deg_from_zero = round((raw - 2048) * DEG_PER_TICK, 1) if raw is not None else None
    if n["calibrated"] is False and deg_from_zero is not None and abs(deg_from_zero) > UNCAL_STAND_MAX_DEG:
        add_fault(
            "UNCALIBRATED_JOINT_DRIFT",
            "warn",
            f"#{sid} {joint} uncalibrated and {deg_from_zero:+.1f} deg off Zero (2048) — unsafe for blind Stand",
        )
    elif deg_from_zero is not None and abs(deg_from_zero) > UNVERIFIED_DRIFT_DEG and n["calibrated"] is not True:
        add_fault(
            "UNCALIBRATED_JOINT_DRIFT",
            "warn",
            f"#{sid} {joint} extreme raw offset ({deg_from_zero:+.1f} deg from 2048)",
        )

    if any(f["severity"] == "error" for f in faults):
        status = "failed"
    elif faults:
        status = "warn"
    else:
        status = "ok"

    return {
        "id": sid,
        "joint": joint,
        "status": status,
        "raw": raw,
        "deg_from_zero": deg_from_zero,
        "volt": n["volt"],
        "temp": n["temp"],
        "load": load,
        "current_ma": cur_ma,
        "calibrated": n["calibrated"],
        "status_text": n["status_text"],
        "errors_count": n["errors_count"],
        "min_angle": lo,
        "max_angle": hi,
        "unload": n["unload"],
        "prot_current": n["prot_current"],
        "overload_torque": n["overload_torque"],
        "faults": faults,
    }


def classify_all_servos(
    rows: list[dict[str, Any]],
    *,
    cal_map: Optional[dict[int, bool]] = None,
    errors_by_id: Optional[dict[str, int]] = None,
    min_v: float = 6.5,
    nudge_results: Optional[dict[int, dict[str, Any]]] = None,
) -> dict[str, Any]:
    """Classify all servo rows and summarize per-joint faults and worst severity."""
    out_rows = []
    all_faults = []
    cmap = cal_map or {}
    ebid = errors_by_id or {}
    nres = nudge_results or {}
    for r in rows:
        if not isinstance(r, dict) or "id" not in r:
            continue
        sid = int(r["id"])
        ec = int(ebid.get(str(sid)) or ebid.get(sid) or 0)
        item = classify_servo_row(
            r,
            calib_entry=cmap.get(sid),
            min_v=min_v,
            nudge_result=nres.get(sid),
            errors_count=ec,
        )
        out_rows.append(item)
        for f in item["faults"]:
            all_faults.append({"id": sid, "joint": item["joint"], **f})
    if any(f["severity"] == "error" for f in all_faults):
        overall = "failed"
    elif all_faults:
        overall = "warn"
    elif out_rows:
        overall = "ok"
    else:
        overall = "idle"
    return {
        "status": overall,
        "rows": out_rows,
        "faults": all_faults,
        "error_count": sum(1 for f in all_faults if f["severity"] == "error"),
        "warn_count": sum(1 for f in all_faults if f["severity"] == "warn"),
    }


def preflight_stand_check(
    rows: list[dict[str, Any]],
    goals: Optional[dict[int, int]] = None,
    *,
    cal_map: Optional[dict[int, bool]] = None,
    min_v: float = 6.5,
    force: bool = False,
) -> dict[str, Any]:
    """Validate hardware & calibration safety before Soft Stand / Enable Stance."""
    classified = classify_all_servos(rows, cal_map=cal_map, min_v=min_v)
    reasons: list[str] = []
    blocked_ids: list[int] = []
    for item in classified["rows"]:
        sid = item["id"]
        hard = [f for f in item["faults"] if f["severity"] == "error"]
        if hard:
            reasons.append(hard[0]["summary"])
            blocked_ids.append(sid)
            continue
        if goals and sid in goals and item["raw"] is not None:
            delta_deg = abs(int(goals[sid]) - int(item["raw"])) * DEG_PER_TICK
            if item["calibrated"] is False and delta_deg > UNCAL_STAND_MAX_DEG and not force:
                reasons.append(
                    f"#{sid} {item['joint']} uncalibrated with {delta_deg:.1f} deg planned move (max {UNCAL_STAND_MAX_DEG:.0f} deg) — calibrate Zero Pose first"
                )
                blocked_ids.append(sid)
        elif not goals and item["calibrated"] is False and item["deg_from_zero"] is not None and not force:
            if abs(item["deg_from_zero"]) > UNCAL_STAND_MAX_DEG:
                reasons.append(
                    f"#{sid} {item['joint']} uncalibrated ({item['deg_from_zero']:+.1f} deg off 2048) — calibrate Zero Pose first"
                )
                blocked_ids.append(sid)
    return {
        "ok": len(reasons) == 0,
        "reasons": reasons,
        "blocked_ids": sorted(set(blocked_ids)),
    }


class MotionStallGuard:
    """20 Hz live safety monitor during move()/soft_stand(); trips Auto-Relax on stall or alarm."""

    def __init__(self, goals: dict[int, int], joint_names: Optional[dict[int, str]] = None):
        self.goals = {int(k): int(v) for k, v in goals.items()}
        self.names = joint_names or {i: NAMES[i][1] for i in NAMES}
        self._stall_since: dict[int, tuple[float, int]] = {}
        self._high_cur_since: dict[int, float] = {}

    def step(self, states: dict[int, Optional[dict[str, Any]]], now: Optional[float] = None) -> tuple[bool, Optional[dict[str, Any]]]:
        t = time.monotonic() if now is None else now
        for sid, goal in self.goals.items():
            st = states.get(sid)
            if not isinstance(st, dict):
                continue
            status_txt = str(st.get("status_text") or "").strip()
            if status_txt:
                bits = {b.strip() for b in status_txt.split(",") if b.strip()}
                code = "FEETECH_SERVO_STATUS_FAULT"
                if bits & {"Load", "Current"}:
                    code = "OVERLOAD_OR_CURRENT_LATCH"
                return True, {
                    "code": code,
                    "id": sid,
                    "joint": self.names.get(sid, f"ID {sid}"),
                    "status_text": status_txt,
                    "pos": st.get("pos"),
                    "goal": goal,
                    "load": st.get("load"),
                    "current_ma": st.get("current_ma"),
                    "summary": f"#{sid} {self.names.get(sid, sid)} reported live alarm ({status_txt}); auto-relaxed",
                }
            pos = st.get("pos")
            load = abs(float(st.get("load") or 0.0))
            cur_ma = abs(float(st.get("current_ma") or 0.0))
            if cur_ma >= EXTREME_CURRENT_MA:
                t0 = self._high_cur_since.setdefault(sid, t)
                if t - t0 >= EXTREME_HOLD_S:
                    return True, {
                        "code": "SERVO_STALL_OR_JAM",
                        "id": sid,
                        "joint": self.names.get(sid, f"ID {sid}"),
                        "status_text": status_txt,
                        "pos": pos,
                        "goal": goal,
                        "load": st.get("load"),
                        "current_ma": st.get("current_ma"),
                        "summary": f"#{sid} {self.names.get(sid, sid)} sustained extreme current {cur_ma:.0f} mA; auto-relaxed",
                    }
            else:
                self._high_cur_since.pop(sid, None)

            if pos is not None and abs(goal - pos) > STALL_GAP_TICKS and (load >= STALL_LOAD_ABS or cur_ma >= STALL_CURRENT_MA):
                prev = self._stall_since.get(sid)
                if prev is None or abs(pos - prev[1]) >= STALL_PROGRESS_TICKS:
                    self._stall_since[sid] = (t, int(pos))
                elif t - prev[0] >= STALL_HOLD_S:
                    return True, {
                        "code": "SERVO_STALL_OR_JAM",
                        "id": sid,
                        "joint": self.names.get(sid, f"ID {sid}"),
                        "status_text": status_txt,
                        "pos": pos,
                        "goal": goal,
                        "load": st.get("load"),
                        "current_ma": st.get("current_ma"),
                        "summary": f"#{sid} {self.names.get(sid, sid)} stalled (pos={pos}, goal={goal}, load={st.get('load')}, cur={st.get('current_ma')} mA); auto-relaxed",
                    }
            else:
                self._stall_since.pop(sid, None)
        return False, None


def audit_eeprom_protection(row: dict[str, Any]) -> list[dict[str, Any]]:
    """Audit EEPROM protection & offset margin registers for a single servo row."""
    findings: list[dict[str, Any]] = []
    sid = int(row["id"])
    joint = str(row.get("en") or row.get("joint") or NAMES.get(sid, ("", f"ID {sid}"))[1])
    unload = row.get("unload")
    if isinstance(unload, (int, float)) and not isinstance(unload, bool):
        u_int = int(unload)
        if (u_int & SAFE_UNLOAD_MASK) != SAFE_UNLOAD_MASK:
            missing = []
            if not (u_int & 4):
                missing.append("Temp(4)")
            if not (u_int & 8):
                missing.append("Current(8)")
            if not (u_int & 32):
                missing.append("Overload(32)")
            findings.append({
                "code": "UNLOAD_PROTECTION_WEAK",
                "severity": "warn",
                "summary": f"#{sid} {joint} unload={u_int} (missing {'+'.join(missing)}; recommend {SAFE_UNLOAD_MASK})",
            })
    ov_tq = row.get("overload_torque")
    unload_hardened = isinstance(unload, (int, float)) and not isinstance(unload, bool) and (int(unload) & SAFE_UNLOAD_MASK) == SAFE_UNLOAD_MASK
    if isinstance(ov_tq, (int, float)) and not isinstance(ov_tq, bool) and int(ov_tq) >= OVERLOAD_TORQUE_HIGH:
        # HD1910M fw 3.46 leaves reg 36 at 255 even after hardening; skip warning once unload=44 is active
        if not (unload_hardened and int(ov_tq) == 255):
            findings.append({
                "code": "OVERLOAD_TORQUE_MAXED",
                "severity": "warn",
                "summary": f"#{sid} {joint} overload_torque={int(ov_tq)} (>= {OVERLOAD_TORQUE_HIGH}; recommend <= {RECOMMENDED_OVERLOAD_TORQUE})",
            })
    offset = row.get("offset")
    if isinstance(offset, (int, float)) and not isinstance(offset, bool) and abs(int(offset)) >= OFFSET_SATURATION_WARN:
        findings.append({
            "code": "OFFSET_NEAR_SATURATION",
            "severity": "warn",
            "summary": f"#{sid} {joint} EEPROM offset={int(offset)} is within {OFFSET_LIMIT - abs(int(offset))} ticks of +/-{OFFSET_LIMIT} limit",
        })
    return findings


def check_calibrate_preconditions(
    rows: list[dict[str, Any]],
    ids: list[int],
    prev_torque_map: Optional[dict[int, Any]] = None,
) -> dict[str, Any]:
    """Check safety preconditions before running Zero Pose calibration."""
    target_set = {int(i) for i in ids}
    blocked: list[str] = []
    blocked_ids: list[int] = []
    warnings: list[str] = []
    ptq = prev_torque_map or {}
    for r in rows:
        if not isinstance(r, dict) or "id" not in r:
            continue
        sid = int(r["id"])
        if sid not in target_set:
            continue
        item = classify_servo_row(r)
        hard_codes = {"OVERLOAD_OR_CURRENT_LATCH", "CURRENT_SPIKE", "UNEXPECTED_TORQUE_DROP", "MECHANICAL_BIND_OR_STALL"}
        for f in item["faults"]:
            if f["code"] in hard_codes:
                blocked.append(f["summary"])
                blocked_ids.append(sid)
                break
        tq = ptq.get(sid, r.get("torque"))
        if tq in (1, True, "1", "on", "ON"):
            warnings.append(f"#{sid} {item['joint']} had torque ON before calibration — verify mechanical freedom before re-enabling")
        raw = item.get("raw")
        if raw is not None:
            delta_deg = abs(int(raw) - 2048) * DEG_PER_TICK
            if delta_deg >= CALIB_DELTA_WARN_DEG:
                warnings.append(f"#{sid} {item['joint']} is {delta_deg:.1f} deg off 2048 (>= {CALIB_DELTA_WARN_DEG:.0f} deg)")
    return {
        "ok": len(blocked) == 0,
        "blocked": blocked,
        "blocked_ids": sorted(set(blocked_ids)),
        "warnings": warnings,
    }


def build_evidence_map(
    servo_rows: list[dict[str, Any]],
    *,
    cal_map: Optional[dict[int, bool]] = None,
    calib_backups: Optional[list[dict[str, Any]]] = None,
    incidents: Optional[list[dict[str, Any]]] = None,
    errors_by_id: Optional[dict[str, int]] = None,
    nudge_results: Optional[dict[int, dict[str, Any]]] = None,
) -> dict[str, Any]:
    """Correlate live EEPROM registers, calibration backups, incidents, and bus errors into an Evidence Map."""
    cmap = cal_map or {}
    backups = calib_backups or []
    inc_list = incidents or []
    ebid = errors_by_id or {}
    nres = nudge_results or {}

    history_by_id: dict[int, list[dict[str, Any]]] = {}
    for b in backups:
        if not isinstance(b, dict):
            continue
        b_time = b.get("time") or ""
        b_file = b.get("file") or ""
        servos_dict = b.get("servos") if isinstance(b.get("servos"), dict) else {}
        for k, entry in servos_dict.items():
            if not isinstance(entry, dict) or not str(k).lstrip("-").isdigit():
                continue
            sid = int(k)
            history_by_id.setdefault(sid, []).append({
                "time": b_time,
                "file": b_file,
                "offset": entry.get("offset"),
                "pos": entry.get("pos"),
                "torque": entry.get("torque"),
                "error": entry.get("error"),
            })

    incidents_by_id: dict[int, list[dict[str, Any]]] = {}
    for inc in inc_list:
        if not isinstance(inc, dict):
            continue
        sid = inc.get("id")
        if sid is not None:
            incidents_by_id.setdefault(int(sid), []).append(inc)

    items: list[dict[str, Any]] = []
    unprotected_unload_ids: list[int] = []
    maxed_overload_torque_ids: list[int] = []
    offset_saturation_ids: list[int] = []
    calib_commit_mismatch_ids: list[int] = []
    calibrated_under_torque_ids: list[int] = []
    seized_or_faulted_ids: list[int] = []

    for r in servo_rows:
        if not isinstance(r, dict) or "id" not in r:
            continue
        sid = int(r["id"])
        ec = int(ebid.get(str(sid)) or ebid.get(sid) or 0)
        cls = classify_servo_row(
            r,
            calib_entry=cmap.get(sid),
            nudge_result=nres.get(sid),
            errors_count=ec,
        )
        eeprom_findings = audit_eeprom_protection(r)
        causes: list[str] = [f["code"] for f in cls["faults"]]
        evidence: list[str] = [f["summary"] for f in cls["faults"]]

        for ef in eeprom_findings:
            causes.append(ef["code"])
            evidence.append(ef["summary"])
            if ef["code"] == "UNLOAD_PROTECTION_WEAK":
                unprotected_unload_ids.append(sid)
            elif ef["code"] == "OVERLOAD_TORQUE_MAXED":
                maxed_overload_torque_ids.append(sid)
            elif ef["code"] == "OFFSET_NEAR_SATURATION":
                offset_saturation_ids.append(sid)

        hist = sorted(history_by_id.get(sid, []), key=lambda x: str(x.get("time") or ""))
        if any(h.get("torque") in (1, True) for h in hist):
            causes.append("CALIBRATED_UNDER_TORQUE")
            calibrated_under_torque_ids.append(sid)
            tq_snaps = [f"{h.get('time')} (pos={h.get('pos')}, offset={h.get('offset')})" for h in hist if h.get("torque") in (1, True)]
            evidence.append(f"#{sid} {cls['joint']} calibrated while torque=1: {'; '.join(tq_snaps[-2:])}")

        offsets = [int(h["offset"]) for h in hist if isinstance(h.get("offset"), (int, float))]
        live_off = r.get("offset")
        if isinstance(live_off, (int, float)) and not isinstance(live_off, bool):
            offsets.append(int(live_off))
        if len(offsets) >= 2 and (max(offsets) - min(offsets)) >= 341:
            shift_note = f"#{sid} {cls['joint']} offset history across backups: {' -> '.join(str(x) for x in offsets)}"
            evidence.append(shift_note)
            if any(c in {"CALIBRATED_UNDER_TORQUE", "OFFSET_NEAR_SATURATION", "MECHANICAL_BIND_OR_STALL", "CALIB_PROBE_STALL", "UNCALIBRATED_JOINT_DRIFT"} for c in causes):
                causes.append("LARGE_OFFSET_SHIFT")

        if cmap.get(sid) is False and (isinstance(live_off, (int, float)) and int(live_off) != 0 or hist):
            causes.append("CALIB_COMMIT_MISMATCH")
            calib_commit_mismatch_ids.append(sid)
            evidence.append(f"#{sid} {cls['joint']} has EEPROM offset={live_off} but hd1910-calibration.toml has calibrated=false")

        for inc in incidents_by_id.get(sid, []):
            code = str(inc.get("code") or "INCIDENT")
            if code not in causes:
                causes.append(code)
            evidence.append(f"Incident {code} ({inc.get('time', '')}): {inc.get('summary', '')}")

        if cls["status"] == "failed" or any(c in {"MECHANICAL_BIND_OR_STALL", "DEAD_MOTOR_OR_OPEN_DRIVE", "OVERLOAD_OR_CURRENT_LATCH", "CALIB_PROBE_STALL"} for c in causes):
            seized_or_faulted_ids.append(sid)

        # Deduplicate causes while preserving order
        uniq_causes = list(dict.fromkeys(causes))
        status = "failed" if sid in seized_or_faulted_ids else ("warn" if uniq_causes else "ok")
        if status == "failed":
            action = "Inspect linkage/gearbox mechanically (if locked w/o 7.4V power, replace or free horn/gears); run unjam_probe before torque."
        elif "UNLOAD_PROTECTION_WEAK" in uniq_causes or "OVERLOAD_TORQUE_MAXED" in uniq_causes:
            action = f"Run Harden Servo Protection (unload={SAFE_UNLOAD_MASK}, overload_torque={RECOMMENDED_OVERLOAD_TORQUE})."
        elif "CALIB_COMMIT_MISMATCH" in uniq_causes:
            action = "Run calib-commit / sync Zero Pose to robotd TOML after verifying Zero Pose."
        else:
            action = "Healthy"

        items.append({
            "id": sid,
            "joint": cls["joint"],
            "status": status,
            "raw": cls["raw"],
            "deg_from_zero": cls["deg_from_zero"],
            "offset": live_off,
            "unload": cls["unload"],
            "overload_torque": cls["overload_torque"],
            "calibrated": cls["calibrated"],
            "causes": uniq_causes,
            "evidence": evidence,
            "timeline": hist[-5:],
            "recommended_action": action,
        })

    rank = {"failed": 0, "warn": 1, "ok": 2}
    items.sort(key=lambda x: (rank.get(x["status"], 3), x["id"]))

    return {
        "status": "failed" if seized_or_faulted_ids else ("warn" if (unprotected_unload_ids or offset_saturation_ids or calib_commit_mismatch_ids) else "ok"),
        "summary": {
            "total_servos": len(items),
            "seized_or_faulted_ids": sorted(set(seized_or_faulted_ids)),
            "unprotected_unload_ids": sorted(set(unprotected_unload_ids)),
            "maxed_overload_torque_ids": sorted(set(maxed_overload_torque_ids)),
            "offset_saturation_ids": sorted(set(offset_saturation_ids)),
            "calib_commit_mismatch_ids": sorted(set(calib_commit_mismatch_ids)),
            "calibrated_under_torque_ids": sorted(set(calibrated_under_torque_ids)),
        },
        "items": items,
    }
