"""Embedded Streamable MCP (Model Context Protocol JSON-RPC 2.0) Server for Armature Studio."""

from __future__ import annotations

import asyncio
import json
from typing import Any

PROTOCOL_VERSION = "2024-11-05"


def _mcp_tools() -> list[dict[str, Any]]:
    return [
        {
            "name": "studio_ask_native_agent",
            "description": (
                "Converse multi-turn with Armature Studio's Native System Junior Operator (grounded in pstack skills, "
                "7-stage pipeline state, Eval Map, Control Graph, Evidence Map, Logs, and Semantic DOM)."
            ),
            "inputSchema": {
                "type": "object",
                "required": ["message"],
                "properties": {
                    "message": {"type": "string", "description": "Question, diagnostic prompt, or goal for Studio's Native Agent."},
                    "session_id": {"type": "string", "description": "Optional conversation ID to keep multi-turn continuity."},
                    "context_route": {"type": "string", "description": "Active UI route hint (e.g. /, /servos, /imu, /eval, /logs)."},
                    "playbook": {"type": "string", "description": "Optional pstack playbook override (orchestrate, commissioning, bug-fix, firmware-update, investigation)."},
                },
            },
        },
        {
            "name": "studio_run_operator",
            "description": "Execute a full pstack System Junior Operator playbook run and log results to decisions.tsv.",
            "inputSchema": {
                "type": "object",
                "required": ["goal"],
                "properties": {
                    "goal": {"type": "string"},
                    "playbook": {"type": "string"},
                    "use_browser": {"type": "boolean", "default": True},
                },
            },
        },
        {
            "name": "studio_get_context_bundle",
            "description": "Fetch the unified armature-context/1 observability bundle (profile, manifest, 7-stage pipeline, Eval Map, Control Graph, Evidence Map, recent logs, pending Tier-2 gates, and Semantic DOM).",
            "inputSchema": {"type": "object", "properties": {"route": {"type": "string", "default": "/"}}},
        },
        {
            "name": "studio_get_pipeline_status",
            "description": "Inspect the 7-stage Studio Robotics Engineering Pipeline (Stage 0 Flash .. Stage 6 Sensors/AI), active blockers, and next safe action.",
            "inputSchema": {"type": "object", "properties": {"route": {"type": "string", "default": "/"}}},
        },
        {
            "name": "studio_confirm_tier2",
            "description": "Approve or reject a pending Tier-2 confirmation nonce queued by System Junior.",
            "inputSchema": {
                "type": "object",
                "required": ["nonce", "approve"],
                "properties": {"nonce": {"type": "string"}, "approve": {"type": "boolean"}},
            },
        },
        {
            "name": "studio_get_eval_map",
            "description": "Fetch live 8-pipeline Studio Eval Map, Control Graph, config parity, and detected errors.",
            "inputSchema": {"type": "object", "properties": {"route": {"type": "string", "default": "/eval"}}},
        },
        {
            "name": "studio_get_error_report",
            "description": "Fetch formatted pstack error report (markdown or json) with Control Graph and Evidence Map.",
            "inputSchema": {"type": "object", "properties": {"format": {"type": "string", "enum": ["markdown", "json"], "default": "markdown"}}},
        },
        {
            "name": "studio_run_passive_loop_test",
            "description": "Run zero-conflict passive hardware loop audit across parity, power, robotd 50Hz RT loop, actuators, IMU 200, Camera, and ToF.",
            "inputSchema": {"type": "object", "properties": {}},
        },
        {
            "name": "studio_inspect_servo_health",
            "description": "Inspect per-servo health matrix, reg 65 alarms, angle limits, calibration drift, and fault classifications.",
            "inputSchema": {"type": "object", "properties": {"servo_id": {"type": "integer"}}},
        },
        {
            "name": "studio_get_evidence_map",
            "description": "Fetch correlated Servo Failure Evidence Map (EEPROM unload=4 gaps, offset saturation near +/-2047, calib-commit mismatches, and backup timeline).",
            "inputSchema": {"type": "object", "properties": {}},
        },
        {
            "name": "studio_get_logs",
            "description": "Read recent Studio logs.",
            "inputSchema": {"type": "object", "properties": {"limit": {"type": "integer", "default": 40}}},
        },
        {
            "name": "studio_get_ledger",
            "description": "Read System Junior's append-only decisions.tsv audit ledger and integrity summary.",
            "inputSchema": {"type": "object", "properties": {"run_id": {"type": "string"}}},
        },
        {
            "name": "studio_list_skills",
            "description": "List all native pstack & browser-operate skill modules loaded in Armature Studio.",
            "inputSchema": {"type": "object", "properties": {}},
        },
        {
            "name": "studio_read_skill",
            "description": "Read a specific native pstack skill specification (e.g. poteto-mode, sharpen, interrogate, verify).",
            "inputSchema": {"type": "object", "required": ["skill_id"], "properties": {"skill_id": {"type": "string"}}},
        },
        {
            "name": "studio_dom_describe",
            "description": "Read compact Semantic DOM tree (alerts, telemetry, controls) of the connected Studio browser session.",
            "inputSchema": {"type": "object", "properties": {"route": {"type": "string", "default": "/"}}},
        },
        {
            "name": "studio_dom_act",
            "description": "Trigger a Semantic DOM control by data-armature-id (Tier-2 controls queue human confirmation).",
            "inputSchema": {
                "type": "object",
                "required": ["id"],
                "properties": {"id": {"type": "string"}, "value": {"type": "string"}},
            },
        },
        {
            "name": "studio_remediate_drift",
            "description": "Execute passwordless 1-click remediation (eval.fix_sync_bus_port, eval.fix_clear_imu_lock, eval.fix_restart_robotd, eval.fix_phone_tls).",
            "inputSchema": {"type": "object", "required": ["action"], "properties": {"action": {"type": "string"}}},
        },
        {
            "name": "studio_run_pstack_gate",
            "description": "Run a pstack lifecycle gate (sharpen, interrogate, verify, correct) and record evidence in decisions.tsv.",
            "inputSchema": {
                "type": "object",
                "required": ["gate"],
                "properties": {"gate": {"type": "string"}, "note": {"type": "string"}},
            },
        },
    ]


def _mcp_resources() -> list[dict[str, Any]]:
    return [
        {"uri": "armature://context/bundle", "name": "Studio Observability Context Bundle", "mimeType": "application/json"},
        {"uri": "armature://pipeline/status", "name": "7-Stage Robotics Engineering Pipeline Status", "mimeType": "application/json"},
        {"uri": "armature://eval/map", "name": "Live 8-Pipeline Eval Map & Control Graph", "mimeType": "application/json"},
        {"uri": "armature://eval/evidence", "name": "Servo Failure Evidence Map", "mimeType": "application/json"},
        {"uri": "armature://agent/ledger", "name": "System Junior decisions.tsv Ledger", "mimeType": "application/json"},
        {"uri": "armature://agent/skills", "name": "Native pstack Skill Catalog", "mimeType": "application/json"},
    ]


async def handle_mcp_request(
    msg: dict[str, Any],
    *,
    runtime,
    toolchain,
    ledger,
    list_skills_fn,
    build_eval_map_fn,
    build_agent_report_fn,
    eval_kwargs: dict[str, Any],
) -> dict[str, Any] | None:
    """Process one JSON-RPC 2.0 MCP message against live Studio components."""
    req_id = msg.get("id")
    method = str(msg.get("method") or "")
    params = msg.get("params") if isinstance(msg.get("params"), dict) else {}

    if method == "notifications/initialized":
        return None

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {}, "resources": {}, "prompts": {}},
                "serverInfo": {"name": "armature-studio-native-mcp", "version": "2.2.0"},
            },
        }

    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": _mcp_tools()}}

    if method == "resources/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"resources": _mcp_resources()}}

    if method == "resources/read":
        uri = str(params.get("uri") or "")
        data: Any
        if uri == "armature://context/bundle":
            data = (await toolchain.call("mcp-res", "get_observability_bundle", {})).get("bundle")
        elif uri == "armature://pipeline/status":
            data = (await toolchain.call("mcp-res", "get_pipeline_status", {})).get("pipeline")
        elif uri == "armature://eval/map":
            data = await asyncio.to_thread(build_eval_map_fn, active_route="/eval", **eval_kwargs)
        elif uri == "armature://eval/evidence":
            data = (await toolchain.call("mcp-res", "servo_evidence_map", {})).get("evidence_map")
        elif uri == "armature://agent/ledger":
            data = {"rows": ledger.read(limit=100), "audit": ledger.audit()}
        elif uri == "armature://agent/skills":
            data = {"skills": list_skills_fn()}
        else:
            return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32602, "message": f"Unknown resource URI: {uri}"}}
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {"contents": [{"uri": uri, "mimeType": "application/json", "text": json.dumps(data, indent=2, ensure_ascii=False)}]},
        }

    if method == "prompts/list":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "prompts": [
                    {"name": "pstack-commissioning", "description": "Walk through 7-stage hardware bring-up using System Junior + Semantic DOM."},
                    {"name": "pstack-diagnose-blocker", "description": "Sharpen and root-cause the active pipeline blocker using Evidence Map & Logs."},
                ]
            },
        }

    if method == "prompts/get":
        pname = str(params.get("name") or "")
        if pname == "pstack-commissioning":
            txt = "Call studio_get_context_bundle, identify the lowest failing pipeline stage (0..6), consult System Junior via studio_ask_native_agent, and remediate with Tier-2 confirmation."
        elif pname == "pstack-diagnose-blocker":
            txt = "Call studio_get_pipeline_status and studio_get_evidence_map, then invoke studio_run_pstack_gate(gate='interrogate') before taking corrective action."
        else:
            return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32602, "message": f"Unknown prompt: {pname}"}}
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {"messages": [{"role": "user", "content": {"type": "text", "text": txt}}]},
        }

    if method == "tools/call":
        tname = str(params.get("name") or "")
        targs = params.get("arguments") if isinstance(params.get("arguments"), dict) else {}
        try:
            out: Any
            if tname == "studio_ask_native_agent":
                out = await runtime.converse(
                    message=str(targs.get("message") or ""),
                    session_id=targs.get("session_id"),
                    context_route=str(targs.get("context_route") or "/"),
                    playbook=targs.get("playbook"),
                    harness="mcp",
                )
            elif tname == "studio_run_operator":
                out = await runtime.run(
                    goal=str(targs.get("goal") or ""),
                    playbook=targs.get("playbook"),
                    harness="mcp",
                    use_browser=bool(targs.get("use_browser", True)),
                )
            elif tname == "studio_get_context_bundle":
                out = (await toolchain.call("mcp", "get_observability_bundle", {"route": targs.get("route") or "/"})).get("bundle")
            elif tname == "studio_get_pipeline_status":
                out = (await toolchain.call("mcp", "get_pipeline_status", {"route": targs.get("route") or "/"})).get("pipeline")
            elif tname == "studio_confirm_tier2":
                out = await toolchain.confirm(str(targs.get("nonce") or ""), bool(targs.get("approve")))
            elif tname == "studio_get_eval_map":
                out = await asyncio.to_thread(build_eval_map_fn, active_route=str(targs.get("route") or "/eval"), **eval_kwargs)
            elif tname == "studio_get_error_report":
                emap = await asyncio.to_thread(build_eval_map_fn, active_route="/eval", **eval_kwargs)
                fmt = "json" if targs.get("format") == "json" else "markdown"
                out = build_agent_report_fn(emap, recent_logs=eval_kwargs["log"].recent(limit=40) if eval_kwargs.get("log") else [], fmt=fmt)
            elif tname == "studio_run_passive_loop_test":
                out = await toolchain.call("mcp", "run_passive_loop_test", {})
            elif tname == "studio_inspect_servo_health":
                out = await toolchain.call("mcp", "inspect_servo_health", targs)
            elif tname == "studio_get_evidence_map":
                out = await toolchain.call("mcp", "servo_evidence_map", {})
            elif tname == "studio_get_logs":
                out = await toolchain.call("mcp", "get_logs", targs)
            elif tname == "studio_get_ledger":
                rid = targs.get("run_id")
                out = {"rows": ledger.read(run_id=rid, limit=100), "audit": ledger.audit(run_id=rid)}
            elif tname == "studio_list_skills":
                out = {"skills": list_skills_fn()}
            elif tname == "studio_read_skill":
                out = await toolchain.call("mcp", "read_skill", targs)
            elif tname == "studio_dom_describe":
                out = await toolchain.call("mcp", "dom_describe", targs)
            elif tname == "studio_dom_act":
                out = await toolchain.call("mcp", "dom_act", targs)
            elif tname == "studio_remediate_drift":
                out = await toolchain.call("mcp", "remediate_control_drift", targs)
            elif tname == "studio_run_pstack_gate":
                out = await toolchain.call("mcp", "run_pstack_gate", targs)
            else:
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {"isError": True, "content": [{"type": "text", "text": f"Unknown MCP tool: {tname}"}]},
                }
            txt = out if isinstance(out, str) else json.dumps(out, indent=2, ensure_ascii=False)
            return {"jsonrpc": "2.0", "id": req_id, "result": {"content": [{"type": "text", "text": txt}]}}
        except Exception as exc:  # noqa: BLE001
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {"isError": True, "content": [{"type": "text", "text": f"{type(exc).__name__}: {exc}"}]},
            }

    if req_id is not None:
        return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Method not found: {method}"}}
    return None
