"""Armature System Junior Operator runtime (pstack skill router + bounded tool loop)."""

from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Any

SKILLS_DIR = Path(__file__).resolve().parent / "skills"

DOGFOOD_PROBLEM_STATEMENT = (
    "First Real Dogfood Project: Audit the connected robot profile, inspect Semantic DOM & Eval Map, "
    "check CH343 USB vs Pi HAT serial state, verify dynamic suite & IMU 200 (0.2) firmware readiness, "
    "diagnose any voltage/bus/service errors, record every step in decisions.tsv, and propose any Tier-2 actions cleanly."
)

PLAYBOOK_SKILLS = {
    "orchestrate": ("poteto-mode", "sharpen", "reframe", "how", "why", "interrogate", "verify", "show-me-your-work", "unslop", "browser-operate"),
    "commissioning": ("poteto-mode", "sharpen", "browser-operate", "reframe", "interrogate", "verify", "show-me-your-work"),
    "configure-hardware": ("poteto-mode", "sharpen", "browser-operate", "interrogate", "verify", "show-me-your-work"),
    "firmware-update": ("poteto-mode", "reframe", "why", "interrogate", "tdd", "verify", "show-me-your-work"),
    "investigation": ("poteto-mode", "reframe", "how", "why", "teach", "unslop", "show-me-your-work"),
    "bug-fix": ("poteto-mode", "sharpen", "how", "why", "tdd", "interrogate", "correct", "verify", "show-me-your-work"),
}


def list_skills() -> list[dict[str, str]]:
    out = []
    if SKILLS_DIR.is_dir():
        for p in sorted(SKILLS_DIR.glob("*.md")):
            first = next((ln.lstrip("# ").strip() for ln in p.read_text(encoding="utf-8").splitlines() if ln.strip()), p.stem)
            out.append({"id": p.stem, "title": first, "path": str(p)})
    return out


def load_skill(skill_id: str) -> str:
    p = SKILLS_DIR / f"{skill_id}.md"
    if not p.is_file():
        return ""
    return p.read_text(encoding="utf-8")


def select_playbook(goal: str, explicit: str | None = None) -> tuple[str, tuple[str, ...]]:
    if explicit and explicit in PLAYBOOK_SKILLS:
        return explicit, PLAYBOOK_SKILLS[explicit]
    g = (goal or "").lower()
    if any(k in g for k in ("dogfood", "commission", "servo", "stand", "calibrat", "port")):
        return "commissioning", PLAYBOOK_SKILLS["commissioning"]
    if any(k in g for k in ("flash", "firmware", "ota", "version", "imu 200", "sync")):
        return "firmware-update", PLAYBOOK_SKILLS["firmware-update"]
    if any(k in g for k in ("configure", "browser", "dom", "setting")):
        return "configure-hardware", PLAYBOOK_SKILLS["configure-hardware"]
    if any(k in g for k in ("orchestrat", "pipeline", "stage", "mcp", "diagnos", "evidence")):
        return "orchestrate", PLAYBOOK_SKILLS["orchestrate"]
    if any(k in g for k in ("fix", "bug", "regress", "guard", "error", "fault")):
        return "bug-fix", PLAYBOOK_SKILLS["bug-fix"]
    return "investigation", PLAYBOOK_SKILLS["investigation"]


def _eval_summary_fields(eval_map: dict[str, Any] | None) -> tuple[str, list[dict[str, Any]]]:
    emap = eval_map or {}
    summary = emap.get("summary") or {}
    status = summary.get("overall_status") or emap.get("overall_status") or "unknown"
    errs = emap.get("detected_errors")
    if errs is None:
        errs = emap.get("errors") or []
    return str(status), list(errs)


class AgentRuntime:
    """Orchestrates System Junior runs using pstack skills, Semantic DOM, and decisions.tsv."""

    def __init__(self, *, ai_service, toolchain, ledger):
        self.ai_service = ai_service
        self.toolchain = toolchain
        self.ledger = ledger
        self._sessions: dict[str, list[dict[str, str]]] = {}

    def _build_system_prompt(self, playbook: str, skill_ids: tuple[str, ...]) -> str:
        # Inject poteto-mode + up to 3 matched skill bodies cleanly.
        chosen = [s for s in skill_ids if s != "poteto-mode"][:3]
        parts = [load_skill("poteto-mode")]
        for sid in chosen:
            body = load_skill(sid)
            if body:
                parts.append(body)
        parts.append(
            f"Active Playbook: `{playbook}` | Enabled Skills: {', '.join(skill_ids)}.\n"
            "Always inspect Semantic DOM (`dom_describe`), `get_observability_bundle` / `get_pipeline_status`, "
            "`inspect_eval_map`, and `servo_evidence_map` first, log findings via `ledger_append`, "
            "and respect Tier-2 confirmation gates."
        )
        parts.append(
            "Studio computer use: you operate the live Studio web UI through `dom_navigate` (open a route such as "
            "/servos, /imu, /eval), `dom_describe` (read the page's alerts, telemetry and controls with their "
            "data-armature-id) and `dom_act` (click or set one control by data-armature-id). Always `dom_describe` "
            "before acting and again after, to verify the result. Work in short numbered steps and say what each "
            "step will do. Anything that writes servo memory, moves a servo, flashes, or hands the bus back pauses "
            "for the user's Approve: when a tool returns needs_confirmation, stop, explain exactly what the pending "
            "action does and its risk, and never claim it happened. If a tool returns blocked, do not retry it. "
            "Keep replies short and concrete; never print API keys or passwords."
        )
        return "\n\n---\n\n".join(p for p in parts if p)

    async def run(
        self,
        *,
        goal: str,
        playbook: str | None = None,
        harness: str = "studio",
        use_browser: bool = True,
        max_steps: int = 6,
    ) -> dict[str, Any]:
        run_id = f"run-{uuid.uuid4().hex[:8]}"
        pb_name, skills = select_playbook(goal, playbook)
        self.ledger.append(
            run_id=run_id,
            phase="start",
            skill="poteto-mode",
            decision=f"Started playbook={pb_name} harness={harness} use_browser={use_browser}",
            evidence=goal[:240],
            status="active",
        )

        # Gather deterministic baseline telemetry + Pipeline + Observability Bundle first (Tier-0)
        from .pstack_engine import evaluate_pipeline

        profile_res = await self.toolchain.call(run_id, "get_robot_profile", {})
        manifest_res = await self.toolchain.call(run_id, "get_version_manifest", {})
        eval_res = await self.toolchain.call(run_id, "inspect_eval_map", {"route": "/"})
        dom_res = await self.toolchain.call(run_id, "dom_describe", {"route": "/"}) if use_browser else {"ok": True, "skipped": True}

        eval_map = eval_res.get("eval_map") or {}
        eval_status, eval_errs = _eval_summary_fields(eval_map)
        pipeline = evaluate_pipeline(
            profile=profile_res.get("profile"),
            manifest=manifest_res.get("manifest"),
            eval_map=eval_map,
            pending_confirmations=self.toolchain.list_pending_confirmations(),
        )

        self.ledger.append(
            run_id=run_id,
            phase="investigate",
            skill="reframe",
            decision=f"Baseline captured for profile={(profile_res.get('profile') or {}).get('id')} stage={pipeline['current_stage_id']}",
            evidence=f"eval_status={eval_status} errors={len(eval_errs)} dom_via={dom_res.get('via')}",
            status="ok",
        )

        steps: list[dict[str, Any]] = [
            {"tool": "get_robot_profile", "result": profile_res},
            {"tool": "get_version_manifest", "result": manifest_res},
            {"tool": "inspect_eval_map", "result": eval_res},
            {"tool": "dom_describe", "result": dom_res},
        ]
        pending_confirmations: list[dict[str, Any]] = []

        # Use configured AI connection if available; otherwise complete cleanly with deterministic System Junior audit.
        ai_view = await self.ai_service.view() if self.ai_service is not None else {"current_id": None}
        current_id = ai_view.get("current_id")
        if current_id and hasattr(self.ai_service, "complete_agent"):
            sys_prompt = self._build_system_prompt(pb_name, skills)
            messages: list[dict[str, Any]] = [
                {"role": "system", "content": sys_prompt},
                {
                    "role": "user",
                    "content": json.dumps(
                        {
                            "goal": goal,
                            "profile": profile_res.get("profile"),
                            "pipeline": pipeline,
                            "manifest": manifest_res.get("manifest"),
                            "eval_summary": {
                                "status": eval_status,
                                "errors": [e.get("code") for e in eval_errs],
                                "control_graph_nodes": [
                                    {"id": n.get("id"), "status": n.get("status"), "summary": n.get("summary")}
                                    for n in ((eval_map.get("control_graph") or {}).get("nodes") or [])
                                ],
                                "evidence_summary": (eval_map.get("actuator_evidence_map") or {}).get("summary") or {},
                            },
                            "dom": dom_res.get("dom"),
                        },
                        ensure_ascii=False,
                    )[:11000],
                },
            ]
            summary_text = ""
            tools = self.toolchain.tool_schemas()
            for _ in range(max(1, min(8, int(max_steps)))):
                try:
                    reply = await self.ai_service.complete_agent(messages, tools=tools)
                except Exception as exc:
                    summary_text = f"AI provider call stopped ({type(exc).__name__}: {exc}); deterministic audit preserved."
                    self.ledger.append(
                        run_id=run_id,
                        phase="llm",
                        skill="poteto-mode",
                        decision="Fallback to deterministic System Junior summary",
                        evidence=summary_text,
                        status="warn",
                    )
                    break
                tool_calls = reply.get("tool_calls") or []
                if reply.get("text"):
                    summary_text = reply["text"]
                if not tool_calls:
                    break
                messages.append({"role": "assistant", "content": reply.get("text") or "", "tool_calls": tool_calls})
                for tc in tool_calls:
                    fn = (tc.get("function") or {}).get("name") or ""
                    raw_args = (tc.get("function") or {}).get("arguments") or "{}"
                    try:
                        parsed_args = json.loads(raw_args) if isinstance(raw_args, str) else dict(raw_args)
                    except ValueError:
                        parsed_args = {}
                    out = await self.toolchain.call(run_id, fn, parsed_args)
                    steps.append({"tool": fn, "args": parsed_args, "result": out})
                    if out.get("needs_confirmation") and out.get("pending"):
                        pending_confirmations.append(out["pending"])
                    messages.append({
                        "role": "tool",
                        "tool_call_id": tc.get("id") or fn,
                        "content": json.dumps(out, ensure_ascii=False)[:3000],
                    })
        else:
            ev_sum = (eval_map.get("actuator_evidence_map") or {}).get("summary") or {}
            manifest = manifest_res.get("manifest") or {}
            ch343 = manifest.get("ch343") or {}
            summary_text = (
                f"System Junior ({pb_name}) at Stage {pipeline['current_stage_index']} ({pipeline['current_stage_title']}) "
                f"for {(profile_res.get('profile') or {}).get('name')}: "
                f"Eval={eval_status}, Errors={len(eval_errs)}, "
                f"Seized={ev_sum.get('seized_or_faulted_ids') or []}, "
                f"WeakUnload={len(ev_sum.get('unprotected_unload_ids') or [])}, "
                f"CH343={ch343.get('ch343_nodes') or []}. "
                f"Next safe action: {pipeline['next_safe_action']}"
            )

        audit = self.ledger.audit(run_id=run_id)
        self.ledger.append(
            run_id=run_id,
            phase="verify",
            skill="show-me-your-work",
            decision=f"Completed run {run_id} ({len(steps)} tool calls, {len(pending_confirmations)} pending Tier-2)",
            evidence=summary_text[:240],
            status="ok",
        )
        return {
            "ok": True,
            "run_id": run_id,
            "playbook": pb_name,
            "skills": list(skills),
            "pipeline": pipeline,
            "summary": summary_text,
            "steps": steps,
            "pending_confirmations": pending_confirmations,
            "ledger_audit": audit,
            "ledger_rows": self.ledger.read(run_id=run_id, limit=50),
        }

    async def converse(self, *, tab_id: str | None = None, **kwargs) -> dict[str, Any]:
        """Run a conversation bound to one Studio tab / desktop window for DOM tools."""
        from .browser_skill import DOM_TARGET, TAB_ID_RE
        token = DOM_TARGET.set(tab_id if isinstance(tab_id, str) and TAB_ID_RE.match(tab_id) else None)
        try:
            return await self._converse(**kwargs)
        finally:
            DOM_TARGET.reset(token)

    async def _converse(
        self,
        *,
        message: str,
        session_id: str | None = None,
        context_route: str = "/",
        playbook: str | None = None,
        harness: str = "orchestrator",
        use_browser: bool = False,
        max_steps: int = 6,
        control_mode: str = "auto",
    ) -> dict[str, Any]:
        """Multi-turn conversational interface for external orchestrators & Studio Co-Pilot Drawer."""
        sid = (session_id or "").strip() or f"sess-{uuid.uuid4().hex[:8]}"
        control_mode = control_mode if control_mode in ("watch", "ask", "auto") else "ask"
        stops = self.__dict__.setdefault("_stops", set())
        stops.discard(sid)
        stopped = False
        history = self._sessions.setdefault(sid, [])
        history.append({"role": "user", "content": message[:2000]})
        if len(history) > 12:
            history[:] = history[-12:]

        run_id = f"ask-{uuid.uuid4().hex[:8]}"
        pb_name, skills = select_playbook(message, playbook)
        bundle_res = await self.toolchain.call(run_id, "get_observability_bundle", {"route": context_route})
        bundle = bundle_res.get("bundle") or {}
        pipeline = bundle.get("pipeline") or {}
        ev_sum = (bundle.get("actuator_evidence_map") or {}).get("summary") or {}
        errs = bundle.get("detected_errors") or []
        logs = bundle.get("recent_logs") or []

        self.ledger.append(
            run_id=run_id,
            phase="ask",
            skill="sharpen",
            decision=f"Session {sid} ({harness}) asked: {message[:180]}",
            evidence=f"stage={pipeline.get('current_stage_id')} eval={(bundle.get('eval_summary') or {}).get('overall_status')} blockers={len(pipeline.get('blockers') or [])}",
            status="ok",
        )

        steps: list[dict[str, Any]] = [{"tool": "get_observability_bundle", "route": context_route}]
        pending_confirmations = list(bundle.get("pending_confirmations") or [])
        reply_text = ""

        ai_view = await self.ai_service.view() if self.ai_service is not None else {"current_id": None}
        if ai_view.get("current_id") and hasattr(self.ai_service, "complete_agent"):
            sys_prompt = self._build_system_prompt(pb_name, skills)
            messages: list[dict[str, Any]] = [{"role": "system", "content": sys_prompt}]
            for h in history[:-1]:
                messages.append(h)
            messages.append({
                "role": "user",
                "content": json.dumps({
                    "question": message,
                    "context_route": context_route,
                    "control_mode": control_mode,
                    "observability_bundle": bundle,
                }, ensure_ascii=False)[:11000],
            })
            tools = self.toolchain.tool_schemas()
            for _ in range(max(1, min(10, int(max_steps)))):
                if sid in stops:
                    stopped = True
                    break
                try:
                    reply = await self.ai_service.complete_agent(messages, tools=tools)
                except Exception as exc:  # noqa: BLE001
                    reply_text = f"AI provider call stopped ({type(exc).__name__}: {exc}); returning verified pipeline diagnosis."
                    break
                tcs = reply.get("tool_calls") or []
                if reply.get("text"):
                    reply_text = reply["text"]
                if not tcs:
                    break
                messages.append({"role": "assistant", "content": reply.get("text") or "", "tool_calls": tcs})
                for tc in tcs:
                    fn = (tc.get("function") or {}).get("name") or ""
                    raw_args = (tc.get("function") or {}).get("arguments") or "{}"
                    try:
                        parsed_args = json.loads(raw_args) if isinstance(raw_args, str) else dict(raw_args)
                    except ValueError:
                        parsed_args = {}
                    if sid in stops:
                        stopped = True
                        out = {"ok": False, "blocked": True, "error": "Stopped by the user"}
                    else:
                        out = await self.toolchain.call(run_id, fn, parsed_args, mode=control_mode)
                    steps.append({"tool": fn, "args": parsed_args, "result": out})
                    if out.get("needs_confirmation") and out.get("pending"):
                        pending_confirmations.append(out["pending"])
                    messages.append({"role": "tool", "tool_call_id": tc.get("id") or fn, "content": json.dumps(out, ensure_ascii=False)[:3000]})
                if stopped or any(s.get("result", {}).get("needs_confirmation") for s in steps[-len(tcs):]):
                    break

        if stopped:
            reply_text = (reply_text + "\n\n" if reply_text else "") + "Stopped. Nothing further will run until you ask again."
            stops.discard(sid)
        if pending_confirmations and not reply_text:
            reply_text = "This step needs your Approve before it runs: " + "; ".join(
                str(p.get("summary") or p.get("tool")) for p in pending_confirmations[-3:])
        if not reply_text:
            # Grounded, pstack `unslop` deterministic synthesis from live Studio telemetry
            blockers = pipeline.get("blockers") or []
            top_blockers = "; ".join(f"[{b['code']}] {b['summary']}" for b in blockers[:3]) or "None"
            warn_logs = [lg for lg in logs if lg.get("level") in ("warn", "error")][-3:]
            log_note = "; ".join(f"[{lg.get('cat')}] {lg.get('msg')}" for lg in warn_logs) or "None recent"
            reply_text = (
                f"**Pipeline Stage {pipeline.get('current_stage_index', '?')}: {pipeline.get('current_stage_title', '?')}** "
                f"(`{pipeline.get('overall_status', 'unknown')}`, {pipeline.get('ok_stages', 0)}/{pipeline.get('total_stages', 7)} stages OK)\n"
                f"- **Top Blockers ({len(blockers)})**: {top_blockers}\n"
                f"- **Evidence Map**: seized={ev_sum.get('seized_or_faulted_ids') or []}, "
                f"weak_unload={ev_sum.get('unprotected_unload_ids') or []}, "
                f"offset_near_limit={ev_sum.get('offset_saturation_ids') or []}, "
                f"toml_mismatch={len(ev_sum.get('calib_commit_mismatch_ids') or [])}\n"
                f"- **Detected Eval Errors ({len(errs)}) · Recent Warn/Err Logs**: {log_note}\n"
                f"- **Next Safe Action**: {pipeline.get('next_safe_action')}"
            )

        history.append({"role": "assistant", "content": reply_text[:2000]})
        self.ledger.append(
            run_id=run_id,
            phase="verify",
            skill="verify",
            decision=f"Answered session {sid} ({pb_name})",
            evidence=reply_text[:240],
            status="ok",
        )
        return {
            "ok": True,
            "session_id": sid,
            "run_id": run_id,
            "playbook": pb_name,
            "skills": list(skills),
            "reply": reply_text,
            "pipeline": pipeline,
            "observability": {
                "profile": bundle.get("profile"),
                "eval_summary": bundle.get("eval_summary"),
                "control_graph": bundle.get("control_graph"),
                "evidence_summary": ev_sum,
            },
            "steps": steps,
            "pending_confirmations": pending_confirmations,
            "control_mode": control_mode,
            "stopped": stopped,
            "ai_connected": bool(ai_view.get("current_id")),
            "ledger_audit": self.ledger.audit(),
            "ledger_rows": self.ledger.read(limit=40),
        }

    def request_stop(self, session_id: str) -> bool:
        """Ask a running conversation to stop before its next model call or tool step."""
        sid = (session_id or "").strip()
        if not sid:
            return False
        self.__dict__.setdefault("_stops", set()).add(sid)
        return True
