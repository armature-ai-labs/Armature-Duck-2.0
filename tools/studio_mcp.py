#!/usr/bin/env python3
"""Zero-dependency stdio MCP server bridging Antigravity / Cursor / Claude to Armature Studio.

Configure in your MCP client with:
  command: python3
  args: ["/path/to/repo/tools/studio_mcp.py"]
  env: {"ARMATURE_STUDIO_URL": "http://127.0.0.1:18090"}
"""

from __future__ import annotations

import http.cookiejar
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

RADXA_CLI_PATH = Path(__file__).resolve().parent / "radxa_cli.py"
DEFAULT_RADXA_HOST = os.environ.get("ARMATURE_RADXA_HOST", "duck-c4ef.local")
DEFAULT_RADXA_USER = os.environ.get("ARMATURE_RADXA_USER", "radxa")

PROTOCOL_VERSION = "2024-11-05"

TOOLS = [
    {
        "name": "studio_ask_native_agent",
        "description": "Ask Armature Studio's Native System Junior Operator directly with live Eval Map, Control Graph, Evidence Map, Logs, and 7-stage Pipeline context.",
        "inputSchema": {
            "type": "object",
            "required": ["message"],
            "properties": {
                "message": {"type": "string"},
                "session_id": {"type": "string"},
                "context_route": {"type": "string"},
                "playbook": {"type": "string"},
            },
        },
    },
    {
        "name": "studio_get_context_bundle",
        "description": "Fetch unified armature-context/1 observability bundle (profile, version, 7-stage pipeline, Eval Map, Control Graph, Evidence Map, logs, DOM).",
        "inputSchema": {"type": "object", "properties": {"route": {"type": "string"}}},
    },
    {
        "name": "studio_get_pipeline_status",
        "description": "Inspect the 7-stage Robotics Engineering Pipeline (0 Flash..6 Sensors), blockers, and next safe action.",
        "inputSchema": {"type": "object", "properties": {"route": {"type": "string"}}},
    },
    {
        "name": "studio_run_operator",
        "description": "Execute a full pstack System Junior Operator playbook run and record to decisions.tsv.",
        "inputSchema": {
            "type": "object",
            "required": ["goal"],
            "properties": {"goal": {"type": "string"}, "playbook": {"type": "string"}, "use_browser": {"type": "boolean"}},
        },
    },
    {
        "name": "studio_confirm_tier2",
        "description": "Approve or reject a pending Tier-2 confirmation nonce from Studio's Native Agent.",
        "inputSchema": {
            "type": "object",
            "required": ["nonce", "approve"],
            "properties": {"nonce": {"type": "string"}, "approve": {"type": "boolean"}},
        },
    },
    {
        "name": "studio_get_ledger",
        "description": "Read Studio System Junior's append-only decisions.tsv audit ledger.",
        "inputSchema": {"type": "object", "properties": {"run_id": {"type": "string"}}},
    },
    {
        "name": "studio_run_passive_loop_test",
        "description": "Run zero-conflict passive hardware loop audit across parity, power, robotd 50Hz RT, actuators, IMU 200, Camera & ToF.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "studio_get_logs",
        "description": "Fetch recent Studio logs filtered by optional level or limit.",
        "inputSchema": {"type": "object", "properties": {"limit": {"type": "integer"}}},
    },
    {
        "name": "studio_dom_describe",
        "description": "Read compact Semantic DOM tree (alerts, telemetry, controls) of Studio UI.",
        "inputSchema": {"type": "object", "properties": {"route": {"type": "string"}}},
    },
    {
        "name": "studio_dom_act",
        "description": "Trigger a Studio UI control by data-armature-id.",
        "inputSchema": {
            "type": "object",
            "required": ["id"],
            "properties": {"id": {"type": "string"}, "value": {"type": "string"}},
        },
    },
    {
        "name": "studio_get_eval_map",
        "description": "Fetch Armature Studio's 8-pipeline live Eval Map, failed stages, and recovery context.",
        "inputSchema": {
            "type": "object",
            "properties": {"route": {"type": "string", "description": "Active route hint (default /eval)"}},
        },
    },
    {
        "name": "studio_get_error_report",
        "description": "Fetch pstack-style Markdown or JSON error report with root cause and recovery steps.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "format": {"type": "string", "enum": ["markdown", "json"], "default": "markdown"},
            },
        },
    },
    {
        "name": "studio_list_flash_targets",
        "description": "List external removable disks, USB card readers, SSH keys, and firmware images.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "studio_inspect_card",
        "description": "Run read-only boot/SSH failure diagnosis on an external microSD disk (e.g. disk4).",
        "inputSchema": {
            "type": "object",
            "required": ["disk_id"],
            "properties": {
                "disk_id": {"type": "string", "description": "External disk identifier (e.g. disk4)"},
                "elevate": {"type": "boolean", "default": False},
            },
        },
    },
    {
        "name": "studio_prepare_terminal_flash",
        "description": "Launch macOS Terminal.app handoff for raw microSD flashing when SecurityAgent hits EPERM.",
        "inputSchema": {
            "type": "object",
            "required": ["disk_id"],
            "properties": {
                "disk_id": {"type": "string"},
                "image_path": {"type": "string"},
                "job_id": {"type": "string"},
            },
        },
    },
    {
        "name": "studio_act",
        "description": "Execute an allowlisted Studio operator action (eval.rescan, flash.refresh, robot.ping, flash.terminal_handoff, flash.rebuild, robot.tweak_handoff, robot.fix_tls).",
        "inputSchema": {
            "type": "object",
            "required": ["action"],
            "properties": {
                "action": {"type": "string"},
                "params": {"type": "object"},
            },
        },
    },
    {
        "name": "studio_rebuild_image",
        "description": "Rebuild microduck-armature-v2.0.img.xz from the repo and refresh OTA tarball + SHA256SUMS.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "refresh_ota": {"type": "boolean"},
            },
        },
    },
    {
        "name": "studio_tweak_robot",
        "description": "Spawn Terminal.app handoff to sync Studio, run phone-tls, and restart microduck-studio on the robot.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "target": {"type": "string"},
                "sync_studio": {"type": "boolean"},
                "fix_tls": {"type": "boolean"},
                "restart_studio": {"type": "boolean"},
            },
        },
    },
    {
        "name": "radxa_preflight",
        "description": "Run Pi HAT & service pre-flight diagnostics directly on the Radxa over SSH.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "host": {"type": "string"},
                "port": {"type": "string"},
            },
        },
    },
    {
        "name": "radxa_bus_scan",
        "description": "Safely scan 0..253 on /dev/ttyS2 on the Radxa for Feetech motors and IMU 200.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "host": {"type": "string"},
                "start": {"type": "integer"},
                "end": {"type": "integer"},
                "timeout_ms": {"type": "integer"},
            },
        },
    },
    {
        "name": "radxa_servo_pulse",
        "description": "Gently pulse (+/-55 counts) a single servo ID on the Radxa to visually identify its joint.",
        "inputSchema": {
            "type": "object",
            "required": ["id"],
            "properties": {
                "id": {"type": "integer"},
                "host": {"type": "string"},
            },
        },
    },
    {
        "name": "radxa_servo_set_id",
        "description": "Reassign a servo ID on the Radxa (old_id -> new_id), swapping any occupant to temp ID 240..252.",
        "inputSchema": {
            "type": "object",
            "required": ["old_id", "new_id"],
            "properties": {
                "old_id": {"type": "integer"},
                "new_id": {"type": "integer"},
                "host": {"type": "string"},
            },
        },
    },
    {
        "name": "radxa_logs",
        "description": "Fetch recent journalctl logs for robotd, microduck-studio, tofd, duck-echo, or microduck-netcheck.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "unit": {"type": "string"},
                "lines": {"type": "integer"},
                "host": {"type": "string"},
            },
        },
    },
]


class StudioClient:
    def __init__(self, base_url: str, password: str = ""):
        self.base_url = base_url.rstrip("/")
        self.password = password
        self.jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar))
        self.csrf = ""

    def _request(self, method: str, path: str, body: dict | None = None) -> tuple[int, str]:
        url = f"{self.base_url}{path}"
        data = json.dumps(body).encode("utf-8") if body is not None else None
        headers = {"Origin": self.base_url}
        if body is not None:
            headers["Content-Type"] = "application/json"
        if self.csrf:
            headers["x-csrf"] = self.csrf
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with self.opener.open(req, timeout=30) as resp:
                return resp.status, resp.read().decode("utf-8", errors="replace")
        except urllib.error.HTTPError as exc:
            return exc.code, exc.read().decode("utf-8", errors="replace")

    def ensure_session(self) -> None:
        status, raw = self._request("GET", "/api/session")
        if status == 200:
            doc = json.loads(raw)
            self.csrf = doc.get("csrf", "")
            return
        if status == 401 and self.password:
            l_stat, _ = self._request("POST", "/api/login", {"password": self.password, "remember": True})
            if l_stat == 200:
                status2, raw2 = self._request("GET", "/api/session")
                if status2 == 200:
                    self.csrf = json.loads(raw2).get("csrf", "")
                    return
        raise RuntimeError(f"Studio session unavailable at {self.base_url} (HTTP {status})")

    def call_radxa(self, cli_args: list[str], *, host: str = "", user: str = "") -> dict[str, Any]:
        clean_host = str(host or DEFAULT_RADXA_HOST).strip()
        clean_user = str(user or DEFAULT_RADXA_USER).strip()
        if not re.fullmatch(r"[A-Za-z0-9._-]+", clean_host) or not re.fullmatch(r"[A-Za-z0-9._-]+", clean_user):
            raise ValueError("Invalid Radxa SSH host or user")
        cli_src = RADXA_CLI_PATH.read_text(encoding="utf-8")
        remote_cmd = ["python3", "-"] + [str(a) for a in cli_args]
        res = subprocess.run(
            ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=5", f"{clean_user}@{clean_host}"] + remote_cmd,
            input=cli_src,
            capture_output=True,
            text=True,
            timeout=25,
        )
        raw = (res.stdout or "").strip()
        if not raw:
            raise RuntimeError((res.stderr or f"Radxa SSH command exited {res.returncode}").strip())
        return json.loads(raw.splitlines()[-1])

    def call_tool(self, name: str, args: dict[str, Any]) -> Any:
        if name.startswith("radxa_"):
            host = str(args.get("host") or DEFAULT_RADXA_HOST)
            if name == "radxa_preflight":
                return self.call_radxa(["--port", str(args.get("port") or "/dev/ttyS2"), "preflight"], host=host)
            if name == "radxa_bus_scan":
                return self.call_radxa([
                    "bus-scan",
                    "--start", str(int(args.get("start", 0))),
                    "--end", str(int(args.get("end", 253))),
                    "--timeout-ms", str(int(args.get("timeout_ms", 15))),
                ], host=host)
            if name == "radxa_servo_pulse":
                return self.call_radxa(["servo-pulse", str(int(args["id"]))], host=host)
            if name == "radxa_servo_set_id":
                return self.call_radxa(["servo-set-id", str(int(args["old_id"])), str(int(args["new_id"]))], host=host)
            if name == "radxa_logs":
                return self.call_radxa([
                    "logs",
                    "--unit", str(args.get("unit") or "robotd"),
                    "--lines", str(int(args.get("lines", 30))),
                ], host=host)
        self.ensure_session()
        if name == "studio_ask_native_agent":
            _, raw = self._request("POST", "/api/agent/ask", {
                "message": str(args.get("message") or ""),
                "session_id": args.get("session_id"),
                "context_route": str(args.get("context_route") or "/"),
                "playbook": args.get("playbook"),
                "harness": "studio_mcp",
            })
            return json.loads(raw)
        if name == "studio_get_context_bundle":
            route = urllib.parse.quote(str(args.get("route") or "/"))
            _, raw = self._request("GET", f"/api/agent/context?route={route}")
            return json.loads(raw)
        if name == "studio_get_pipeline_status":
            route = urllib.parse.quote(str(args.get("route") or "/"))
            _, raw = self._request("GET", f"/api/agent/pipeline?route={route}")
            return json.loads(raw)
        if name == "studio_run_operator":
            _, raw = self._request("POST", "/api/agent/run", {
                "goal": str(args.get("goal") or ""),
                "playbook": args.get("playbook"),
                "use_browser": bool(args.get("use_browser", True)),
                "harness": "studio_mcp",
            })
            return json.loads(raw)
        if name == "studio_confirm_tier2":
            _, raw = self._request("POST", "/api/agent/confirm", {
                "nonce": str(args.get("nonce") or ""),
                "approve": bool(args.get("approve", False)),
            })
            return json.loads(raw)
        if name == "studio_get_ledger":
            q = f"?run_id={urllib.parse.quote(str(args['run_id']))}" if args.get("run_id") else ""
            _, raw = self._request("GET", f"/api/agent/ledger{q}")
            return json.loads(raw)
        if name == "studio_run_passive_loop_test":
            _, raw = self._request("POST", "/api/eval-map/loop-test", {"mode": "passive"})
            return json.loads(raw)
        if name == "studio_get_logs":
            lim = int(args.get("limit", 40))
            _, raw = self._request("GET", f"/api/logs?limit={lim}")
            return json.loads(raw)
        if name == "studio_dom_describe":
            route = urllib.parse.quote(str(args.get("route") or "/"))
            _, raw = self._request("GET", f"/api/agent/dom?route={route}")
            return json.loads(raw)
        if name == "studio_dom_act":
            _, raw = self._request("POST", "/api/agent/dom", {"op": "act", "id": args.get("id"), "value": args.get("value")})
            return json.loads(raw)
        if name == "studio_get_eval_map":
            route = urllib.parse.quote(str(args.get("route") or "/eval"))
            _, raw = self._request("GET", f"/api/eval-map?route={route}")
            return json.loads(raw)
        if name == "studio_get_error_report":
            fmt = "json" if args.get("format") == "json" else "markdown"
            _, raw = self._request("GET", f"/api/agent/report?format={fmt}")
            return json.loads(raw) if fmt == "json" else raw
        if name == "studio_list_flash_targets":
            _, raw = self._request("GET", "/api/flash/info")
            return json.loads(raw)
        if name == "studio_inspect_card":
            _, raw = self._request("POST", "/api/flash/inspect", {
                "disk_id": str(args.get("disk_id") or ""),
                "elevate": bool(args.get("elevate", False)),
            })
            return json.loads(raw)
        if name == "studio_prepare_terminal_flash":
            _, raw = self._request("POST", "/api/flash/terminal-handoff", {
                "disk_id": str(args.get("disk_id") or ""),
                "image_path": str(args.get("image_path") or ""),
                "job_id": args.get("job_id"),
            })
            return json.loads(raw)
        if name == "studio_act":
            _, raw = self._request("POST", "/api/agent/act", {
                "action": str(args.get("action") or ""),
                "params": args.get("params") or {},
            })
            return json.loads(raw)
        if name == "studio_rebuild_image":
            _, raw = self._request("POST", "/api/flash/rebuild", {
                "refresh_ota": bool(args.get("refresh_ota", True)),
            })
            return json.loads(raw)
        if name == "studio_tweak_robot":
            _, raw = self._request("POST", "/api/flash/robot-tweak", {
                "target": str(args.get("target") or "radxa@duck-c4ef.local"),
                "sync_studio": bool(args.get("sync_studio", True)),
                "fix_tls": bool(args.get("fix_tls", True)),
                "restart_studio": bool(args.get("restart_studio", True)),
            })
            return json.loads(raw)
        raise ValueError(f"Unknown tool: {name}")


def handle_rpc(msg: dict[str, Any], client: StudioClient) -> dict[str, Any] | None:
    req_id = msg.get("id")
    method = msg.get("method")
    params = msg.get("params") or {}

    if method == "notifications/initialized":
        return None
    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "armature-studio-mcp", "version": "1.0.0"},
            },
        }
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}
    if method == "tools/call":
        tname = str(params.get("name") or "")
        targs = params.get("arguments") or {}
        try:
            out = client.call_tool(tname, targs)
            txt = out if isinstance(out, str) else json.dumps(out, indent=2)
            return {"jsonrpc": "2.0", "id": req_id, "result": {"content": [{"type": "text", "text": txt}]}}
        except Exception as exc:  # noqa: BLE001
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {"isError": True, "content": [{"type": "text", "text": str(exc)}]},
            }
    if req_id is not None:
        return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Method not found: {method}"}}
    return None


def main() -> int:
    url = os.environ.get("ARMATURE_STUDIO_URL", "http://127.0.0.1:18090")
    pw = os.environ.get("ARMATURE_STUDIO_PASSWORD", "")
    client = StudioClient(url, pw)
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except ValueError:
            continue
        resp = handle_rpc(msg, client)
        if resp is not None:
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
