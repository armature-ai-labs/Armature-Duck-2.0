# Armature Duck 2.0 — AI Agent & Cross-Machine Guide

Read this file first when resuming **Armature Duck 2.0** (`Armature-Duck-2.0`) on any workstation or inside Antigravity / Cursor / Claude Code.

## 1. Workstation Bootstrap (Any New Mac / Linux)
1. macOS `/usr/bin/python3` is `3.9.x`, which cannot run Studio's Python `3.10+` syntax. Always run the zero-dependency bootstrapper first:
   ```bash
   python3 scripts/bootstrap.py
   ```
   This verifies Python `>= 3.10` (`3.12` via `uv` if needed), creates `.venv`, generates a local `.mcp.json` (gitignored) wired to `tools/studio_mcp.py`, and verifies the CJK/test gates. Pass `--install-antigravity` to merge `armature-studio` into `~/.gemini/antigravity/mcp_config.json`.
2. Studio pure-Python runtime dependencies (`starlette`, `uvicorn`, `pyserial`, `anyio`, `click`, `wsproto`, `h11`, `idna`, `sniffio`, `typing_extensions`) are vendored under `software/studio/deps/` — no PyPI network install is needed (`python3.12 -I software/studio/run.py`).

## 2. Canonical Hardware & Bus Layout (`Microduck` Profile)
- **Robot Host**: `http://duck-c4ef.local:8000` (Hotspot fallback: `http://10.42.0.1:8000`, SSH: `ssh radxa@duck-c4ef.local`).
- **Bus**: Feetech `HD-1910` @ `1,000,000` baud (`/dev/ttyS2` UART on Radxa Zero 3W; CH343 USB adapter auto-detected via `microduck-bus-autodetect`).
- **Servo IDs (15 DOF)** (`software/studio/studio/servo.py`):
  - Right Leg: `10` Right Hip Yaw, `11` Right Hip Roll, `12` Right Hip Pitch, `13` Right Knee, `14` Right Ankle
  - Left Leg: `20` Left Hip Yaw, `21` Left Hip Roll, `22` Left Hip Pitch, `23` Left Knee, `24` Left Ankle
  - Neck & Head: `30` Neck Pitch, `31` Head Pitch, `32` Head Yaw, `33` Head Roll, `34` Mouth
- **Bus IMU**: ID `200` (`IMU_TO_DXL`, STM32G031 + LSM6DSV16X; `0.2.0` block@56 vs `1.0.0` legacy@24).

## 3. Native Agent, MCP & Observability Contract
- **Primary Skill**: `.agent/skills/armature-studio-browser/SKILL.md`
- **Embedded Native `pstack` Engine & 14 Skills**: `software/studio/studio/agent/pstack_engine.py`, `software/studio/studio/agent/skills/*.md` (`7`-stage Robotics Engineering Pipeline + `decisions.tsv`).
- **Embedded MCP Server**: `POST /mcp` (`GET /mcp` card) in `software/studio/studio/mcp_server.py`, mirrored over stdio by `tools/studio_mcp.py`.
- **Observability & Safety**:
  - `GET /api/agent/context`, `GET /api/agent/pipeline`, `GET /api/eval-map` (`control_graph.py`, `eval_map.py`, `loop_test.py`)
  - `studio/servo_safety.py`: Servo Failure Evidence Map (`OVERLOAD_OR_CURRENT_LATCH`, `CALIBRATED_WHILE_TORQUED`, `EEPROM_OFFSET_DRIFT`, `UNPROTECTED_UNLOAD_POLICY`, `EEPROM_LIMIT_MISMATCH`), Stand/Calib Pre-Flight Gates, and `20 Hz` `MotionStallGuard`.
  - Frontend Semantic DOM: `window.__ARMATURE_DOM__` & `window.__ARMATURE_AGENT__` (`data-armature-id` across all views + `pipeline-rail.js` + `agent-drawer.js`).

## 4. Mandatory Verification & Deploy Commands
- **No-CJK Guard** (must remain `0` hits across active software/tools):
  ```bash
  python3 run_cjk_check.py && python3.12 -I software/studio/tests/test_no_cjk.py
  ```
- **Unit & Integration Tests**:
  ```bash
  cd software/studio && python3.12 -I run_tests.py
  ```
- **Deploy to Duck**:
  - Full sync + service restart: `python3 tools/deploy_to_duck.py --host duck-c4ef.local`
  - Single web file hot-deploy (no sudo, drift check + rollback): `tools/gate_deploy.sh <gate> web/styles.css`
- **Git Author & Commit Invariant**: Use `Ronie Joseph <roniejosephv@gmail.com>` and protect `BOM/Microduck_Replica_Electronics_BOM.xlsx` & `docs/HARDWARE_WIRING_GUIDE.md`.
