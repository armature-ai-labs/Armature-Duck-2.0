"""Native Semantic Browser Skill bridge for Armature Studio."""

from __future__ import annotations

import asyncio
import time
import uuid
from typing import Any

# Controls that mutate hardware or flash state require Tier-2 human confirmation.
TIER2_CONTROL_IDS = frozenset({
    "servos.action.torque_all_on",
    "servos.action.stand",
    "servos.action.tuck",
    "servos.calib.all",
    "servos.calib.single",
    "servos.assign.write",
    "servos.auto_commission.toggle",
    "flash.imu.flash",
    "flash.sync_robot",
    "flash.start",
})


class BrowserDomBridge:
    """Routes Semantic DOM queries and actions to connected Studio browsers, with headless fallback."""

    def __init__(self) -> None:
        self._latest_snapshot: dict[str, Any] | None = None
        self._latest_at: float = 0.0
        self._ws_sender = None
        self._pending: dict[str, asyncio.Future] = {}
        self._loop: asyncio.AbstractEventLoop | None = None

    def attach_ws_dispatcher(self, loop: asyncio.AbstractEventLoop, sender) -> None:
        self._loop = loop
        self._ws_sender = sender

    def update_snapshot(self, snapshot: dict[str, Any]) -> None:
        if isinstance(snapshot, dict):
            self._latest_snapshot = snapshot
            self._latest_at = time.monotonic()

    def resolve_exec(self, req_id: str, payload: dict[str, Any]) -> None:
        fut = self._pending.pop(req_id, None)
        if fut is not None and not fut.done():
            fut.set_result(payload)

    async def dispatch_to_browser(self, op: str, args: dict[str, Any], timeout: float = 4.0) -> dict[str, Any] | None:
        """Dispatch agent.dom.exec over WS to an active browser client if available."""
        if self._ws_sender is None or self._loop is None:
            return None
        req_id = uuid.uuid4().hex[:12]
        fut: asyncio.Future = self._loop.create_future()
        self._pending[req_id] = fut
        try:
            sent = await self._ws_sender({"t": "agent.dom.exec", "req_id": req_id, "op": op, "args": args})
            if not sent:
                self._pending.pop(req_id, None)
                return None
            return await asyncio.wait_for(fut, timeout=timeout)
        except asyncio.TimeoutError:
            self._pending.pop(req_id, None)
            return None

    def server_fallback_snapshot(
        self,
        *,
        route: str = "/",
        profile: dict[str, Any] | None = None,
        summary: dict[str, Any] | None = None,
        servo_view: dict[str, Any] | None = None,
        eval_map: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Synthesize a compact semantic descriptor when no browser client is connected."""
        alerts: list[dict[str, str]] = []
        if eval_map:
            for err in (eval_map.get("errors") or [])[:5]:
                alerts.append({
                    "code": str(err.get("code") or "ERR"),
                    "severity": str(err.get("severity") or "warn"),
                    "text": str(err.get("what_went_wrong") or ""),
                })
        telemetry: dict[str, Any] = {}
        if summary:
            telemetry["robotd_mode"] = summary.get("mode")
            telemetry["posture"] = summary.get("posture")
            telemetry["battery_v"] = (summary.get("battery") or {}).get("volts")
        if servo_view:
            telemetry["servo_state"] = servo_view.get("state")
            telemetry["servo_port"] = servo_view.get("port")
            telemetry["online"] = servo_view.get("online")
            telemetry["total"] = servo_view.get("total")
            telemetry["avg_volts"] = servo_view.get("avg_volts")
            telemetry["holding"] = servo_view.get("holding")
        return {
            "source": "server_fallback",
            "route": route,
            "profile_id": (profile or {}).get("id", "microduck"),
            "alerts": alerts,
            "telemetry": telemetry,
            "controls": [
                {"id": "nav.overview", "role": "nav", "route": "/"},
                {"id": "nav.servos", "role": "nav", "route": "/servos"},
                {"id": "nav.imu", "role": "nav", "route": "/imu"},
                {"id": "nav.eval", "role": "nav", "route": "/eval"},
                {"id": "nav.flash", "role": "nav", "route": "/flash"},
                {"id": "nav.settings", "role": "nav", "route": "/settings"},
                {"id": "nav.agent", "role": "nav", "route": "/agent"},
            ],
        }

    def cached_snapshot(self, max_age_s: float = 30.0) -> dict[str, Any] | None:
        if self._latest_snapshot is None:
            return None
        if (time.monotonic() - self._latest_at) > max_age_s:
            return None
        return self._latest_snapshot
