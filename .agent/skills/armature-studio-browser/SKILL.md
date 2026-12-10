---
name: armature-studio-browser
description: Semantic Browser-Use Enabler for Armature Studio. Discover active RobotProfile, read compact Semantic DOM trees via window.__ARMATURE_DOM__ or /.well-known/armature-dom.json, drive UI controls semantically, or trigger the Native System Junior Operator.
---

# Armature Studio Semantic Browser Skill

Use this skill whenever an AI agent or automated harness interacts with **Armature Studio** (`http://<duck-host>:8000` or `http://127.0.0.1:18090`).

## 1. Discovery Endpoints
- `GET /.well-known/armature-dom.json`: Returns active `RobotProfile` (`microduck`, `generic-feetech`, or custom), semantic DOM schema, and safety tiers.
- `GET /api/system/profile`: Active hardware profile (`joints`, `voltage.brownout_v`, `preferred_ports`, `sensors`).
- `GET /api/system/version`: Suite SemVer, CH343 driver state, IMU 200 firmware catalog (`0.2` latest vs `1.0` legacy), and `commissioning_state`.
- `GET /api/eval-map` & `GET /api/agent/report?format=markdown`: Deterministic 8-pipeline diagnostic map and classified errors.

## 2. Semantic DOM Interaction (Never Guess Brittle Selectors)
In any browser session, inspect and act through `window.__ARMATURE_DOM__` or `window.__ARMATURE_AGENT__`:
- **Read compact UI state**: `window.__ARMATURE_DOM__.describe({ compact: true })`
  - Returns `{ route, alerts, telemetry, controls, hash }`.
  - Large `<select>` lists (`> 20` options) and hidden routes are automatically compacted.
- **Navigate**: `window.__ARMATURE_DOM__.navigate('/servos')`
- **Act on any control**: `window.__ARMATURE_DOM__.act('<data-armature-id>', value)`
  - Examples: `servos.port.select`, `servos.port.switch`, `servos.auto_commission.toggle`, `servos.calib.all`, `servos.action.stand`, `flash.imu.probe`, `agent.dogfood.start`.
- **Headless / Server-Side Access**: Call `GET /api/agent/dom` or trigger `POST /api/agent/run` (`{ goal, use_browser: true }`) so the Native System Junior Operator executes through its internal `browser-operate` skill and logs every step to `decisions.tsv`.

## 3. Safety & Confirmation Boundaries
- **Brownout Guard**: Do not energize or pulse servos if `avg_volts < profile.voltage.brownout_v` (`6.5 V` on MicroDuck).
- **Tier-2 Controls**: `stand`, `torque_all_on`, `calib.all`, `assign.write`, `imu.flash`, `sync_robot` require human confirmation.
- **Emergency Stop**: `robot.relax` (`POST /api/agent/act` with `action: "robot.relax"` or WebSocket `relax`) bypasses all gates immediately.
