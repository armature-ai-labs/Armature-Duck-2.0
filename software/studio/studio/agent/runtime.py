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
    "commissioning": ("poteto-mode", "browser-operate", "reframe", "interrogate", "show-me-your-work"),
    "configure-hardware": ("poteto-mode", "browser-operate", "interrogate", "show-me-your-work"),
    "firmware-update": ("poteto-mode", "reframe", "interrogate", "show-me-your-work"),
    "investigation": ("poteto-mode", "reframe", "show-me-your-work"),
    "bug-fix": ("poteto-mode", "reframe", "interrogate", "show-me-your-work"),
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
    if any(k in g for k in ("commission", "servo", "stand", "calibrat", "port", "dogfood")):
        return "commissioning", PLAYBOOK_SKILLS["commissioning"]
    if any(k in g for k in ("flash", "firmware", "ota", "version", "imu 200", "sync")):
        return "firmware-update", PLAYBOOK_SKILLS["firmware-update"]
    if any(k in g for k in ("configure", "browser", "dom", "setting")):
        return "configure-hardware", PLAYBOOK_SKILLS["configure-hardware"]
    return "investigation", PLAYBOOK_SKILLS["investigation"]


class AgentRuntime:
    """Orchestrates System Junior runs using pstack skills, Semantic DOM, and decisions.tsv."""

    def __init__(self, *, ai_service, toolchain, ledger):
        self.ai_service = ai_service
        self.toolchain = toolchain
        self.ledger = ledger

    def _build_system_prompt(self, playbook: str, skill_ids: tuple[str, ...]) -> str:
        # Inject poteto-mode + up to 2 matched skill bodies to keep context tight (< 1800 tokens).
        chosen = [s for s in skill_ids if s != "poteto-mode"][:2]
        parts = [load_skill("poteto-mode")]
        for sid in chosen:
            body = load_skill(sid)
            if body:
                parts.append(body)
        parts.append(
            f"Active Playbook: `{playbook}` | Enabled Skills: {', '.join(skill_ids)}.\n"
            "Always inspect Semantic DOM (`dom_describe`) and `get_version_manifest` / `inspect_eval_map` first, "
            "log findings via `ledger_append`, and respect Tier-2 confirmation gates."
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

        # Gather deterministic baseline telemetry + Semantic DOM first (Tier-0)
        profile_res = await self.toolchain.call(run_id, "get_robot_profile", {})
        manifest_res = await self.toolchain.call(run_id, "get_version_manifest", {})
        eval_res = await self.toolchain.call(run_id, "inspect_eval_map", {"route": "/"})
        dom_res = await self.toolchain.call(run_id, "dom_describe", {"route": "/"}) if use_browser else {"ok": True, "skipped": True}

        self.ledger.append(
            run_id=run_id,
            phase="investigate",
            skill="reframe",
            decision=f"Baseline captured for profile={(profile_res.get('profile') or {}).get('id')}",
            evidence=f"eval_status={(eval_res.get('eval_map') or {}).get('overall_status')} dom_via={dom_res.get('via')}",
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
                            "manifest": manifest_res.get("manifest"),
                            "eval_summary": {
                                "status": (eval_res.get("eval_map") or {}).get("overall_status"),
                                "errors": [e.get("code") for e in (eval_res.get("eval_map") or {}).get("errors", [])],
                            },
                            "dom": dom_res.get("dom"),
                        },
                        ensure_ascii=False,
                    )[:9000],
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
            eval_map = eval_res.get("eval_map") or {}
            errs = eval_map.get("errors") or []
            manifest = manifest_res.get("manifest") or {}
            ch343 = manifest.get("ch343") or {}
            summary_text = (
                f"System Junior ({pb_name}) completed baseline audit for {(profile_res.get('profile') or {}).get('name')}: "
                f"Eval={eval_map.get('overall_status', 'unknown')}, errors={len(errs)}, "
                f"CH343 nodes={ch343.get('ch343_nodes') or []}, hijacked={ch343.get('cdc_acm_hijacked')}. "
                "Configure an active AI connection in Settings -> AI Chat for autonomous multi-turn LLM planning."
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
            "summary": summary_text,
            "steps": steps,
            "pending_confirmations": pending_confirmations,
            "ledger_audit": audit,
            "ledger_rows": self.ledger.read(run_id=run_id, limit=50),
        }
