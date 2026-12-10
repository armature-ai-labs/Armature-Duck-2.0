"""3-Tier Safety-Gated Tools for the Armature System Junior Operator Agent."""

from __future__ import annotations

import asyncio
import secrets
import time
from typing import Any

from ..profiles import active_profile, profile_summary
from ..version_manifest import collect_manifest, read_imu_version_from_bus
from .browser_skill import TIER2_CONTROL_IDS

CONFIRM_TTL_S = 300.0

TIER0_TOOLS = frozenset({
    "get_robot_profile",
    "get_version_manifest",
    "inspect_eval_map",
    "get_logs",
    "preflight_check",
    "servo_bus_scan",
    "imu_read_version",
    "dom_navigate",
    "dom_describe",
    "ledger_audit",
})

TIER1_TOOLS = frozenset({
    "servo_pulse",
    "ledger_append",
    "dom_act",
    "robotd_restart",
})

TIER2_TOOLS = frozenset({
    "torque_on",
    "soft_stand",
    "calibrate_all",
    "servo_assign_joint",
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
            ("inspect_eval_map", "Evaluate all 8 Studio/hardware pipelines and deterministic errors.", {"route": {"type": "string"}}),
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

    def requires_confirmation(self, name: str, args: dict[str, Any]) -> bool:
        if name in TIER2_TOOLS:
            return True
        if name == "dom_act" and str(args.get("id") or "") in TIER2_CONTROL_IDS:
            return True
        return False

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
        res = await self._execute_unlocked(entry["run_id"], entry["tool"], entry["args"])
        self.ledger.append(
            run_id=entry["run_id"],
            phase="gate",
            skill="verify",
            decision=f"Executed confirmed Tier-2 {entry['tool']}",
            evidence=str(res)[:240],
            status="ok" if res.get("ok") else "failed",
        )
        return {"ok": True, "approved": True, "tool": entry["tool"], "result": res}

    async def call(self, run_id: str, name: str, args: dict[str, Any] | None = None) -> dict[str, Any]:
        args = dict(args or {})
        if self.requires_confirmation(name, args):
            pending = self.create_confirmation(
                run_id,
                name,
                args,
                f"Approve Tier-2 action `{name}` with {args}",
            )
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
                active_route=route,
            )
            return {"ok": True, "eval_map": data}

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

        return {"ok": False, "error": f"Unknown tool: {name}"}
