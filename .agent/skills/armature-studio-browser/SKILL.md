---
name: armature-studio-browser
description: Semantic Browser-Use Enabler for Armature Studio. Discover active RobotProfile, read compact Semantic DOM trees via window.__ARMATURE_DOM__ or /.well-known/armature-dom.json, drive UI controls semantically, or trigger the Native System Junior Operator.
---

# Armature Studio Semantic Browser Skill

Use this skill whenever an AI agent or automated harness interacts with **Armature Studio** (`http://<duck-host>:8000`, default `http://duck-c4ef.local:8000`, or `http://127.0.0.1:18090`).

## 0. Workstation MCP & Bootstrap (`Pull & Resume Anywhere`)
- On a freshly cloned workstation, run `python3 scripts/bootstrap.py` first to verify Python `>= 3.10`, create `.venv`, and generate `.mcp.json` pointing Antigravity/Cursor/Claude Code to `tools/studio_mcp.py`.
- Read [AGENTS.md](../../../AGENTS.md) and [HANDOFF.md](../../../HANDOFF.md) for the canonical Feetech ID map (`10-14` Right Leg, `20-24` Left Leg, `30-34` Neck/Head, `200` Bus IMU).

## 1. Discovery & Native Agent Orchestrator Endpoints
- `GET /.well-known/armature-dom.json`: Returns active `RobotProfile` (`microduck`, `generic-feetech`, or custom), routes, and MCP/A2A endpoints.
- `POST /mcp` (`GET /mcp` card): Embedded Streamable JSON-RPC 2.0 MCP Server (`tools/list`, `tools/call`, `resources/list`, `resources/read`, `prompts/list`).
- `GET /api/agent/context`: Unified `armature-context/1` bundle (profile, version, 7-stage pipeline, Eval Map, Control Graph, Evidence Map, recent logs, pending Tier-2 nonces, Semantic DOM).
- `GET /api/agent/pipeline`: 7-stage Studio Robotics Engineering Pipeline (`stage_0_provisioning` .. `stage_6_exteroception_ai`) with blockers and next safe action.
- `POST /api/agent/ask`: Multi-turn conversation with Studio's Native System Junior Operator (grounded in 14 native `pstack` skills).
- `GET /api/system/profile` & `GET /api/system/version`: Active hardware profile, CH343 driver state, IMU 200 firmware catalog (`0.2` vs `1.0`), and `commissioning_state`.
- `GET /api/eval-map` & `GET /api/agent/report?format=markdown`: Deterministic 8-pipeline diagnostic map, Control Graph, and Servo Failure Evidence Map.

## 2. Semantic DOM Interaction (Never Guess Brittle Selectors)
In any browser session, inspect and act through `window.__ARMATURE_DOM__` or `window.__ARMATURE_AGENT__`:
- **Read compact UI state**: `window.__ARMATURE_DOM__.describe({ compact: true })` (plus `window.__ARMATURE_AGENT__.askOperator()`, `.getPipelineStatus()`, `.getContextBundle()`).
  - Returns `{ route, alerts, telemetry, controls, hash }` across `Overview`, `Servos`, `IMU`, `Eval Map`, `Logs`, `Camera`, `ToF`, `Actions`, `Flasher`, `Settings`, `Agent`, and the global `PipelineRail` + `AgentCoPilotDrawer`.
- **Navigate**: `window.__ARMATURE_DOM__.navigate('/eval')`
- **Act on any control**: `window.__ARMATURE_DOM__.act('<data-armature-id>', value)`
  - Examples: `global.copilot.toggle`, `logs.ask_agent`, `eval.ask_agent`, `servos.port.select`, `servos.calib.all`, `imu.bus_profile.select`, `imu.stance.enable`, `agent.ask.send`, `agent.dogfood.start`.
- **Headless / Server-Side Access**: Call `GET /api/agent/dom` or trigger `POST /api/agent/run` (`{ goal, use_browser: true }`) so the Native System Junior Operator executes through its internal `browser-operate` skill and logs every step to `decisions.tsv`.

## 3. Safety & Confirmation Boundaries
- **Brownout Guard**: Do not energize or pulse servos if `avg_volts < profile.voltage.brownout_v` (`6.5 V` on MicroDuck).
- **Tier-2 Controls**: `stand`, `torque_all_on`, `calib.all`, `assign.write`, `imu.flash`, `sync_robot` require human confirmation.
- **Emergency Stop**: `robot.relax` (`POST /api/agent/act` with `action: "robot.relax"` or WebSocket `relax`) bypasses all gates immediately.
