"""3-Tier Safety-Gated Tools for the Armature System Junior Operator Agent."""

from __future__ import annotations

import asyncio
import secrets
import time
from typing import Any

from ..profiles import active_profile, profile_summary
from ..version_manifest import collect_manifest, read_imu_version_from_bus
from .browser_skill import DOM_TARGET, TIER2_CONTROL_IDS

CONFIRM_TTL_S = 300.0

CONTROL_MODES = ("watch", "ask", "auto")
# Words in a data-armature-id that mean the control writes servo memory, moves hardware,
# flashes, or hands the bus back. These always need a human Approve, in every mode.
WRITE_CONTROL_WORDS = (
    "zero", "calib", "torque", "assign", "harden", "handback", "hand_back", "stand", "tuck",
    "flash", "sync_robot", "commit", "write", "reboot", "set_id", "auto_commission", "move", "pose",
    "fold", "sit", "walk", "unjam", "restore", "undo", "import", "upload",
)
# Tools that only read; allowed in every mode (including watch).
READ_ONLY_TOOLS = frozenset({"ledger_append", "run_pstack_gate"})

TIER0_TOOLS = frozenset({
    "get_robot_profile",
    "get_version_manifest",
    "inspect_eval_map",
    "get_logs",
    "preflight_check",
    "servo_bus_scan",
    "imu_read_version",
    "run_passive_loop_test",
    "inspect_servo_health",
    "servo_evidence_map",
    "get_pipeline_status",
    "get_observability_bundle",
    "read_skill",
    "dom_navigate",
    "dom_describe",
    "ledger_audit",
})

TIER1_TOOLS = frozenset({
    "servo_pulse",
    "ledger_append",
    "dom_act",
    "robotd_restart",
    "remediate_control_drift",
    "run_pstack_gate",
})

TIER2_TOOLS = frozenset({
    "torque_on",
    "soft_stand",
    "calibrate_all",
    "servo_assign_joint",
    "servo_unjam_probe",
    "servo_harden_protection",
    "imu_flash",
    "sync_robot",
})


class AgentToolchain:
    """Executes typed Studio/hardware/DOM tools with Tier-2 confirmation nonces."""

    def __init__(
        self,
        *,
        state_dir: str,
        ledger,
        dom_bridge,
        log=None,
        robotd=None,
        servo=None,
        flasher=None,
        updates=None,
        sensors=None,
        summarize_fn=None,
    ):
        self.state_dir = state_dir
        self.ledger = ledger
        self.dom_bridge = dom_bridge
        self.log = log
        self.robotd = robotd
        self.servo = servo
        self.flasher = flasher
        self.updates = updates
        self.sensors = sensors
        self.summarize_fn = summarize_fn
        self._pending: dict[str, dict[str, Any]] = {}

    def tool_schemas(self) -> list[dict[str, Any]]:
        """OpenAI-compatible tool definitions for System Junior."""
        defs = [
            ("get_robot_profile", "Read active RobotProfile (joints, voltage limits, ports, sensors).", {}),
            ("get_version_manifest", "Read Studio/OS version, CH343 driver state, IMU 200 catalog, commissioning state.", {}),
            ("inspect_eval_map", "Evaluate all 8 Studio/hardware pipelines, Closed-Loop Control Graph, config parity, and deterministic errors.", {"route": {"type": "string"}}),
            ("run_passive_loop_test", "Run non-destructive hardware loop audit across parity, power rail, robotd 50Hz RT loop, actuators, IMU 200, Camera & ToF.", {}),
            ("inspect_servo_health", "Inspect per-servo health matrix, EEPROM limits/protection faults, calibration drift, and stuck-joint diagnostics.", {"servo_id": {"type": "integer"}}),
            ("servo_evidence_map", "Read correlated Servo Failure Evidence Map (EEPROM protection gaps, offset saturation, calib-commit parity, and backup history).", {}),
            ("get_pipeline_status", "Evaluate the 7-stage Studio Robotics Engineering Pipeline (0 Flash..6 Sensors/AI), blockers, and next safe action.", {}),
            ("get_observability_bundle", "Read full Studio observability bundle (profile, version, 7-stage pipeline, Eval Map, Control Graph, Evidence Map, logs, DOM).", {"route": {"type": "string"}}),
            ("read_skill", "Load a native pstack or Studio skill specification by ID (e.g. sharpen, interrogate, verify, browser-operate).", {"skill_id": {"type": "string"}}),
            ("run_pstack_gate", "Execute a pstack lifecycle gate (sharpen, interrogate, verify, correct) and record evidence in decisions.tsv.", {"gate": {"type": "string"}, "note": {"type": "string"}}),
            ("servo_unjam_probe", "Tier-2: Reboot a faulted servo (0x08) and optionally run <=15% torque bounded nudge (<=3 deg) when open.", {"servo_id": {"type": "integer"}, "allow_nudge": {"type": "boolean"}}),
            ("servo_harden_protection", "Tier-2: Write EEPROM protection (unload=44, overload_torque=120) with torque OFF on unprotected servos.", {}),
            ("remediate_control_drift", "Run 1-click Auto-Fix (eval.fix_sync_bus_port, eval.fix_clear_imu_lock, eval.fix_restart_robotd, eval.fix_phone_tls).", {"action": {"type": "string"}}),
            ("get_logs", "Read recent Studio logs filtered by level or category.", {"limit": {"type": "integer"}}),
            ("preflight_check", "Check Pi HAT UART/I2C, USB CH343 nodes, camera, ToF, IMU 200, and servos.", {}),
            ("servo_bus_scan", "Read live servo bus online status / IDs.", {}),
            ("imu_read_version", "Read live IMU 200 firmware registers (0..4, 144, 145, 236) if bus open.", {}),
            ("dom_navigate", "Navigate connected Studio browser tab to a route (e.g. /servos, /eval, /flash).", {"route": {"type": "string"}}),
            ("dom_describe", "Read compact Semantic DOM tree (alerts, telemetry, controls) of Studio UI.", {"route": {"type": "string"}}),
            ("dom_act", "Invoke a Semantic DOM control by data-armature-id (Tier-2 controls require human confirmation).", {"id": {"type": "string"}, "value": {"type": "string"}}),
            ("servo_pulse", "Safely pulse one servo ID briefly (Tier 1; requires avg_volts >= brownout_v).", {"id": {"type": "integer"}}),
            ("robotd_restart", "Passwordless restart of robotd via microduck-helper when stuck in Commissioning/waiting.", {}),
            ("ledger_append", "Record a decision/finding in decisions.tsv.", {"phase": {"type": "string"}, "skill": {"type": "string"}, "decision": {"type": "string"}, "evidence": {"type": "string"}, "status": {"type": "string"}}),
            ("ledger_audit", "Audit active decisions.tsv entries.", {}),
            ("soft_stand", "Tier-2: Execute Brownout-Safe Soft Stand on the robot.", {}),
            ("calibrate_all", "Tier-2: Calibrate all online servos to Zero Pose (2048).", {}),
            ("imu_flash", "Tier-2: Flash IMU 200 firmware via Host ST-Link v2.", {"version": {"type": "string"}}),
            ("sync_robot", "Tier-2: Run Atomic Delta Sync from Host Flasher to connected Radxa.", {"target": {"type": "string"}}),
        ]
        return [
            {
                "type": "function",
                "function": {
                    "name": name,
                    "description": desc,
                    "parameters": {"type": "object", "properties": props},
                },
            }
            for name, desc, props in defs
        ]

    def _prune_confirmations(self) -> None:
        now = time.monotonic()
        expired = [k for k, v in self._pending.items() if now - v["created_at"] > CONFIRM_TTL_S]
        for k in expired:
            self._pending.pop(k, None)

    def list_pending_confirmations(self) -> list[dict[str, Any]]:
        self._prune_confirmations()
        return [
            {k: v[k] for k in ("nonce", "run_id", "tool", "args", "summary")}
            for v in self._pending.values()
        ]

    @staticmethod
    def is_write_control(control_id: str) -> bool:
        cid = (control_id or "").lower()
        return cid in TIER2_CONTROL_IDS or any(w in cid for w in WRITE_CONTROL_WORDS)

    def requires_confirmation(self, name: str, args: dict[str, Any], mode: str = "auto") -> bool:
        if name in TIER2_TOOLS:
            return True
        if name == "dom_act" and self.is_write_control(str(args.get("id") or "")):
            return True
        if mode == "ask" and (name == "dom_act" or (name in TIER1_TOOLS and name not in READ_ONLY_TOOLS)):
            return True
        return False

    def describe_action(self, name: str, args: dict[str, Any]) -> str:
        """Plain-language summary shown on the Approve card."""
        if name == "dom_act":
            cid = str(args.get("id") or "?")
            val = args.get("value")
            risk = " (writes servo memory or moves hardware)" if self.is_write_control(cid) else ""
            return f"Click {cid} on the Studio page" + (f", set to {val}" if val not in (None, "") else "") + risk
        fixed = {
            "calibrate_all": "Calibrate all online servos so the current pose becomes zero (writes servo memory)",
            "soft_stand": "Stand the robot up (moves all 15 servos)",
            "torque_on": "Switch servo torque on (servos will hold and may move)",
            "servo_harden_protection": "Write servo protection settings (servo memory)",
            "servo_assign_joint": f"Change a servo ID {args}",
            "servo_unjam_probe": f"Reboot and nudge servo #{args.get('servo_id')}",
            "imu_flash": "Flash IMU firmware",
            "sync_robot": "Sync software to the robot",
            "servo_pulse": f"Pulse servo #{args.get('id')} briefly (small movement)",
            "robotd_restart": "Restart robotd (servos relax briefly)",
            "remediate_control_drift": f"Run auto-fix {args.get('action') or ''}".strip(),
        }
        return fixed.get(name, f"Run {name} {args}" if args else f"Run {name}")

    @staticmethod
    def blocked_in_watch(name: str) -> bool:
        return (name in TIER2_TOOLS or name in TIER1_TOOLS) and name not in READ_ONLY_TOOLS

    def create_confirmation(self, run_id: str, name: str, args: dict[str, Any], summary: str) -> dict[str, Any]:
        self._prune_confirmations()
        nonce = secrets.token_urlsafe(12)
        entry = {
            "nonce": nonce,
            "run_id": run_id,
            "tool": name,
            "args": dict(args),
            "summary": summary,
            "created_at": time.monotonic(),
            "target": DOM_TARGET.get(),
        }
        self._pending[nonce] = entry
        return {"nonce": nonce, "tool": name, "args": args, "summary": summary}

    async def confirm(self, nonce: str, approve: bool) -> dict[str, Any]:
        self._prune_confirmations()
        entry = self._pending.pop(nonce, None)
        if entry is None:
            return {"ok": False, "error": "Confirmation nonce expired or unknown"}
        if not approve:
            self.ledger.append(
                run_id=entry["run_id"],
                phase="gate",
                skill="interrogate",
                decision=f"Rejected Tier-2 action {entry['tool']}",
                evidence=str(entry["args"]),
                status="rejected",
            )
            return {"ok": True, "approved": False, "tool": entry["tool"]}
        token = DOM_TARGET.set(entry.get("target"))
        try:
            res = await self._execute_unlocked(entry["run_id"], entry["tool"], entry["args"])
        finally:
            DOM_TARGET.reset(token)
        self.ledger.append(
            run_id=entry["run_id"],
            phase="gate",
            skill="verify",
            decision=f"Executed confirmed Tier-2 {entry['tool']}",
            evidence=str(res)[:240],
            status="ok" if res.get("ok") else "failed",
        )
        return {"ok": True, "approved": True, "tool": entry["tool"], "result": res}

    async def call(self, run_id: str, name: str, args: dict[str, Any] | None = None, mode: str = "auto") -> dict[str, Any]:
        args = dict(args or {})
        mode = mode if mode in CONTROL_MODES else "ask"
        if mode == "watch" and self.blocked_in_watch(name):
            return {
                "ok": False,
                "blocked": True,
                "error": "Control is set to Watch only: Studio actions are disabled. "
                         "Describe the steps instead, or ask the user to switch Control to 'Ask before each action'.",
            }
        if self.requires_confirmation(name, args, mode):
            pending = self.create_confirmation(run_id, name, args, self.describe_action(name, args))
            return {"ok": False, "needs_confirmation": True, "pending": pending}
        return await self._execute_unlocked(run_id, name, args)

    async def _execute_unlocked(self, run_id: str, name: str, args: dict[str, Any]) -> dict[str, Any]:
        if name == "get_robot_profile":
            return {"ok": True, "profile": profile_summary(active_profile(self.state_dir))}

        if name == "get_version_manifest":
            return {
                "ok": True,
                "manifest": await asyncio.to_thread(
                    collect_manifest,
                    state_dir=self.state_dir,
                    robotd=self.robotd,
                    servo=self.servo,
                ),
            }

        if name == "inspect_eval_map":
            from ..eval_map import build_eval_map

            route = str(args.get("route") or "/")
            data = await asyncio.to_thread(
                build_eval_map,
                log=self.log,
                flasher=self.flasher,
                robotd=self.robotd,
                net=None,
                updates=self.updates,
                servo=self.servo,
                sensors=self.sensors,
                state_dir=self.state_dir,
                active_route=route,
            )
            return {"ok": True, "eval_map": data}

        if name == "run_passive_loop_test":
            from ..loop_test import run_passive_loop_test

            data = await asyncio.to_thread(
                run_passive_loop_test,
                robotd=self.robotd,
                servo=self.servo,
                sensors=self.sensors,
                log=self.log,
                state_dir=self.state_dir,
            )
            return {"ok": True, "loop_test": data}

        if name == "inspect_servo_health":
            from ..control_graph import build_control_graph, inspect_config_parity

            par = await asyncio.to_thread(inspect_config_parity, servo=self.servo)
            cg = await asyncio.to_thread(
                build_control_graph, robotd=self.robotd, servo=self.servo, sensors=self.sensors,
                state_dir=self.state_dir, parity=par,
            )
            act = next((n for n in cg.get("nodes") or [] if n.get("id") == "actuators"), {})
            metrics = act.get("metrics") or {}
            sid = args.get("servo_id")
            if sid is not None:
                sid = int(sid)
                rows = [r for r in (metrics.get("servos") or []) if r.get("id") == sid]
                faults = [f for f in (metrics.get("faults") or []) if f.get("id") == sid]
                return {"ok": True, "servo_id": sid, "rows": rows, "faults": faults, "incidents": metrics.get("incidents") or []}
            return {"ok": True, "status": act.get("status"), "faults": metrics.get("faults") or [],
                    "servos": metrics.get("servos") or [], "incidents": metrics.get("incidents") or [],
                    "errors_by_id": metrics.get("errors_by_id") or {}}

        if name == "servo_unjam_probe":
            if self.servo is None or getattr(self.servo, "state", None) != "open" or getattr(self.servo, "ops", None) is None:
                return {"ok": False, "error": "Servo bus must be open (#/servos took over) for Tier-2 unjam_probe"}
            sid = int(args["servo_id"])
            allow_nudge = bool(args.get("allow_nudge", False))
            tok = self.servo.op_begin("unjam_probe")
            try:
                res = await asyncio.to_thread(
                    self.servo.ops.handle,
                    {"op": "unjam_probe", "id": sid, "allow_nudge": allow_nudge, "confirm": True},
                    tok,
                )
                return {"ok": True, "probe": res}
            finally:
                self.servo.op_end(tok)

        if name == "servo_evidence_map":
            from ..eval_map import _build_actuator_evidence_map
            ev = await asyncio.to_thread(_build_actuator_evidence_map, servo=self.servo, state_dir=self.state_dir)
            return {"ok": True, "evidence_map": ev}

        if name == "servo_harden_protection":
            if self.servo is None or getattr(self.servo, "state", None) != "open" or getattr(self.servo, "ops", None) is None:
                return {"ok": False, "error": "Servo bus must be open (#/servos took over) for Tier-2 harden_protection"}
            tok = self.servo.op_begin("harden_protection")
            try:
                res = await asyncio.to_thread(
                    self.servo.ops.handle,
                    {"op": "harden_protection", "ids": args.get("ids"), "unload": int(args.get("unload", 44)), "overload_torque": int(args.get("overload_torque", 120))},
                    tok,
                )
                return {"ok": True, "result": res}
            finally:
                self.servo.op_end(tok)

        if name == "remediate_control_drift":
            from .. import helper
            from ..loop_test import run_remediation

            action = str(args.get("action") or "")
            return await asyncio.to_thread(
                run_remediation,
                action,
                helper_mod=helper,
                flasher=self.flasher,
                by="Native Agent",
            )

        if name == "get_logs":
            lim = max(1, min(100, int(args.get("limit") or 30)))
            rows = self.log.recent(limit=lim) if self.log is not None else []
            return {"ok": True, "logs": rows}

        if name == "robotd_restart":
            from .. import helper

            if not helper.available():
                return {"ok": False, "error": "microduck-helper is only available on robot hardware"}
            ok, msg, detail = await asyncio.to_thread(helper.robotd_restart, "Native Agent")
            return {"ok": bool(ok), "message": msg, "detail": detail}

        if name == "preflight_check":
            from ..servo_ops import pihat_preflight

            sv_snap = self.servo.snapshot() if self.servo is not None else None
            bus_servos = [r["id"] for r in (sv_snap or {}).get("rows", []) if r.get("fresh")]
            data = await asyncio.to_thread(
                pihat_preflight,
                bus_servos=bus_servos,
                active_port=(sv_snap or {}).get("port"),
                avg_volts=(sv_snap or {}).get("avg_volts"),
            )
            return {"ok": True, "preflight": data}

        if name == "servo_bus_scan":
            if self.servo is None:
                return {"ok": False, "error": "Servo subsystem unavailable"}
            snap = self.servo.snapshot()
            return {
                "ok": True,
                "state": snap.get("state"),
                "port": snap.get("port"),
                "online": snap.get("online"),
                "total": snap.get("total"),
                "avg_volts": snap.get("avg_volts"),
                "holding": snap.get("holding"),
            }

        if name == "imu_read_version":
            if self.servo is None or self.servo.bus is None:
                return {"ok": True, "imu": {"detected": False, "reason": "servo_bus_closed"}}
            imu_id = int((active_profile(self.state_dir).get("sensors") or {}).get("bus_imu_id") or 200)
            info = await asyncio.to_thread(read_imu_version_from_bus, self.servo.bus, imu_id)
            return {"ok": True, "imu": info}

        if name == "dom_navigate":
            route = str(args.get("route") or "/")
            res = await self.dom_bridge.dispatch_to_browser("navigate", {"route": route})
            if res is not None:
                return {"ok": True, "via": "browser", **res}
            if DOM_TARGET.get():
                return {"ok": False, "error": "The Studio window this chat belongs to is not connected; page not opened"}
            return {"ok": True, "via": "headless_fallback", "route": route}

        if name == "dom_describe":
            route = str(args.get("route") or "/")
            res = await self.dom_bridge.dispatch_to_browser("describe", {"compact": True})
            if res is not None:
                self.dom_bridge.update_snapshot(res.get("dom") or res)
                return {"ok": True, "via": "browser", "dom": res.get("dom") or res}
            cached = self.dom_bridge.cached_snapshot()
            if cached is not None:
                return {"ok": True, "via": "ws_cache", "dom": cached}
            summary = self.summarize_fn() if self.summarize_fn else None
            sv_snap = self.servo.snapshot() if self.servo is not None else None
            return {
                "ok": True,
                "via": "server_fallback",
                "dom": self.dom_bridge.server_fallback_snapshot(
                    route=route,
                    profile=active_profile(self.state_dir),
                    summary=summary,
                    servo_view=sv_snap,
                ),
            }

        if name == "dom_act":
            cid = str(args.get("id") or "")
            val = args.get("value")
            if not cid:
                return {"ok": False, "error": "Missing armature control id"}
            res = await self.dom_bridge.dispatch_to_browser("act", {"id": cid, "value": val})
            if res is not None:
                return {"ok": True, "via": "browser", **res}
            if DOM_TARGET.get():
                return {"ok": False, "error": "The Studio window this chat belongs to is not connected; nothing was clicked"}
            return {"ok": False, "error": "No active Studio browser tab connected to execute dom_act"}

        if name == "servo_pulse":
            if self.servo is None or self.servo.ops is None or self.servo.state != "open":
                return {"ok": False, "error": "Servo bus must be open first"}
            snap = self.servo.snapshot()
            brownout = float((active_profile(self.state_dir).get("voltage") or {}).get("brownout_v") or 6.5)
            volts = snap.get("avg_volts")
            if volts is not None and volts < brownout:
                return {"ok": False, "error": f"Voltage {volts} V < brownout floor {brownout} V; pulse blocked"}
            if self.servo.latched:
                return {"ok": False, "error": "E-Stop latched; unlatch before pulsing"}
            sid = int(args.get("id") or 0)
            data = await asyncio.to_thread(self.servo.ops.pulse, sid)
            return {"ok": True, "data": data}

        if name == "ledger_append":
            row = self.ledger.append(
                run_id=run_id,
                phase=str(args.get("phase") or "exec"),
                skill=str(args.get("skill") or "poteto-mode"),
                decision=str(args.get("decision") or ""),
                evidence=str(args.get("evidence") or ""),
                status=str(args.get("status") or "ok"),
            )
            return {"ok": True, "row": row}

        if name == "ledger_audit":
            return {"ok": True, "audit": self.ledger.audit(run_id=run_id)}

        if name == "soft_stand":
            if self.servo is None or self.servo.ops is None or self.servo.state != "open":
                return {"ok": False, "error": "Servo bus must be open"}
            data = await asyncio.to_thread(self.servo.ops.soft_stand)
            return {"ok": True, "data": data}

        if name == "calibrate_all":
            if self.servo is None or self.servo.ops is None or self.servo.state != "open":
                return {"ok": False, "error": "Servo bus must be open"}
            ids = list(active_profile(self.state_dir).get("joints") or [])
            id_list = [int(j["id"]) for j in ids] if ids else None
            data = await asyncio.to_thread(self.servo.ops.calibrate, id_list or [])
            return {"ok": True, "data": data}

        if name == "imu_flash":
            if self.flasher is None or not self.flasher.is_host_allowed():
                return {"ok": False, "error": "Host Flasher mode required for ST-Link flashing"}
            ver = str(args.get("version") or "0.2")
            data = await asyncio.to_thread(self.flasher.flash_imu_stlink, version=ver)
            return {"ok": bool(data.get("ok")), "data": data}

        if name == "sync_robot":
            if self.flasher is None or not self.flasher.is_host_allowed():
                return {"ok": False, "error": "Host Flasher mode required for robot sync"}
            target = str(args.get("target") or "radxa@duck-c4ef.local")
            data = await asyncio.to_thread(self.flasher.sync_robot_delta, target=target)
            return {"ok": bool(data.get("ok")), "data": data}

        if name == "get_pipeline_status":
            from ..eval_map import build_eval_map
            from .pstack_engine import evaluate_pipeline

            man = await asyncio.to_thread(collect_manifest, state_dir=self.state_dir, robotd=self.robotd, servo=self.servo)
            prof = profile_summary(active_profile(self.state_dir))
            emap = await asyncio.to_thread(
                build_eval_map,
                log=self.log, flasher=self.flasher, robotd=self.robotd,
                updates=self.updates, servo=self.servo, sensors=self.sensors,
                state_dir=self.state_dir, active_route=str(args.get("route") or "/"),
            )
            pipe = evaluate_pipeline(
                profile=prof,
                manifest=man,
                eval_map=emap,
                pending_confirmations=self.list_pending_confirmations(),
            )
            return {"ok": True, "pipeline": pipe}

        if name == "get_observability_bundle":
            from ..eval_map import build_eval_map
            from .pstack_engine import build_context_bundle

            route = str(args.get("route") or "/")
            prof = profile_summary(active_profile(self.state_dir))
            man = await asyncio.to_thread(collect_manifest, state_dir=self.state_dir, robotd=self.robotd, servo=self.servo)
            emap = await asyncio.to_thread(
                build_eval_map,
                log=self.log, flasher=self.flasher, robotd=self.robotd,
                updates=self.updates, servo=self.servo, sensors=self.sensors,
                state_dir=self.state_dir, active_route=route,
            )
            logs = self.log.recent(limit=25) if (self.log is not None and hasattr(self.log, "recent")) else []
            bundle = build_context_bundle(
                profile=prof,
                manifest=man,
                eval_map=emap,
                recent_logs=logs,
                pending_confirmations=self.list_pending_confirmations(),
                ledger_audit=self.ledger.audit(),
                dom_snapshot=self.dom_bridge.cached_snapshot(),
            )
            return {"ok": True, "bundle": bundle}

        if name == "read_skill":
            from .runtime import load_skill

            sid = str(args.get("skill_id") or "").strip()
            body = load_skill(sid)
            if not body:
                return {"ok": False, "error": f"Unknown pstack skill: {sid!r}"}
            return {"ok": True, "skill_id": sid, "content": body}

        if name == "run_pstack_gate":
            from ..eval_map import build_eval_map
            from .pstack_engine import evaluate_pipeline

            gate = str(args.get("gate") or "interrogate").strip().lower()
            note = str(args.get("note") or "").strip()
            prof = profile_summary(active_profile(self.state_dir))
            man = await asyncio.to_thread(collect_manifest, state_dir=self.state_dir, robotd=self.robotd, servo=self.servo)
            emap = await asyncio.to_thread(
                build_eval_map,
                log=self.log, flasher=self.flasher, robotd=self.robotd,
                updates=self.updates, servo=self.servo, sensors=self.sensors,
                state_dir=self.state_dir, active_route="/eval",
            )
            pipe = evaluate_pipeline(
                profile=prof, manifest=man, eval_map=emap,
                pending_confirmations=self.list_pending_confirmations(),
            )
            gate_status = pipe["pstack_gates"].get(gate, pipe["overall_status"])
            self.ledger.append(
                run_id=run_id,
                phase=f"pstack:{gate}",
                skill=gate,
                decision=f"Gate `{gate}` checked at stage {pipe['current_stage_index']} ({pipe['current_stage_title']})" + (f" · {note}" if note else ""),
                evidence=pipe["next_safe_action"],
                status="ok" if gate_status in ("ok", "clear", "active") else "warn",
            )
            return {"ok": True, "gate": gate, "gate_status": gate_status, "pipeline": pipe}

        return {"ok": False, "error": f"Unknown tool: {name}"}
