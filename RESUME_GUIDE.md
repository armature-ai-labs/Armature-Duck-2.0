# Armature Duck 2.0 — Resumption Guide

This guide enables you or any collaborator to immediately resume the Armature Duck 2.0 (Indie Duck) build on a new computer (macOS, Windows, or Linux) with zero lost context.

---

## 1. Quickstart on Your New Machine

### 1.1 Clone the Repository
```bash
git clone https://github.com/armature-ai-labs/Armature-Duck-2.0.git
cd Armature-Duck-2.0
```

### 1.2 Zero-Config Workstation Bootstrap (Mac / Linux / Windows)
macOS ships `/usr/bin/python3` (`3.9.x`), which cannot run Studio's Python `3.10+` type syntax. Always run the repo bootstrapper first (compatible with Python `3.9+` out of the box):
```bash
python3 scripts/bootstrap.py --verify
```
What this does automatically:
- Finds or provisions Python `>= 3.10` (`3.12` via `uv`) and creates `.venv` wired to the vendored runtime packages in `software/studio/deps/` (no PyPI install required).
- Generates a local gitignored `.mcp.json` connecting `tools/studio_mcp.py` to `http://duck-c4ef.local:8000` (pass `--install-antigravity` to also register `armature-studio` in `~/.gemini/antigravity/mcp_config.json`).
- Runs `run_cjk_check.py`, `test_no_cjk.py`, `run.py --selfcheck`, `node --check web/*.js`, and core Studio tests.

Read [AGENTS.md](AGENTS.md) and [HANDOFF.md](HANDOFF.md) when handing the cloned workspace to any AI coding assistant.

---

## 2. Current Project State & Inventory

All essential hardware has been sourced, assembled, and verified:

| Component | Status | Specifications & Notes |
| :--- | :--- | :--- |
| **SBC** | In Hand | Radxa Zero 3W (`RS107-D2E0H1W15`, RK3566, 2GB RAM, Wi-Fi 5) |
| **Carrier HAT** | Assembled | Pollen Robotics 4-layer Pi Robot HAT (AP63205 buck, UART2 on `/dev/ttyS2`, TLV320AIC3104 codec + PAM8406 amp) |
| **Actuators** | In Hand | 15× Feetech HD-1910 serial bus servos (1000000 baud TTL) |
| **Custom PCB 1** | Assembled | `IMU_TO_DXL V1.0A`: STM32G031 MCU + LSM6DSV16X 6-axis IMU (emulates Feetech slave ID 200 on bus) |
| **Custom PCB 2** | Assembled | `wire_hub_1V0A`: 4-way power & bus distribution board |
| **Custom PCB 3** | Assembled | `POGO_PIN_1V0A`: Battery dock interface board |
| **Battery** | In Hand | BAK NMC 18650 2S1P 3350 mAh 10A Li-ion pack (7.4 V nominal, XT30 connector) |
| **Sensors** | In Hand | Sony IMX219 8MP CSI camera & SparkFun Qwiic VL53L5CX 8×8 ToF |
| **Software** | Deployed | Armature Studio deployed and verified on the robot at `duck-c4ef.local` |

---

## 3. Robot Network & Access Details

When powered on, the duck connects to your local network or hosts its own hotspot:

- **Hostname**: `duck-c4ef.local`
- **Known Lab IP**: `192.168.100.245`
- **Fallback Hotspot**: `Microduck-Hotspot` (IP: `10.42.0.1`, default password: `microduck`)
- **SSH Access**:
  ```bash
  ssh radxa@duck-c4ef.local
  ```
  *(Default password: `radxa`)*
- **Microduck Studio Web Console**:
  - HTTP: `http://duck-c4ef.local:8000/` (or `http://192.168.100.245:8000/`)
  - HTTPS (for mobile mic audio): `https://duck-c4ef.local:8000/m`
- **Studio Deployment & Verification**:
  - Live Studio installation: `/opt/microduck/software/current/studio`
  - Dev staging area: `/home/radxa/studio-dev`
  - Systemd service: `microduck-studio.service` (`sudo systemctl restart microduck-studio`)
  - Full sync & restart: `python3 tools/deploy_to_duck.py --host duck-c4ef.local`
  - Gated single-file web hot-deploy (no sudo, drift check + rollback): `tools/gate_deploy.sh <gate> web/<file>`
  - Live Studio `/mcp` endpoint: `http://duck-c4ef.local:8000/mcp` (mirrored via stdio in `.mcp.json`)

---

## 4. Immediate Resumption Action Checklist

Follow this checklist to complete the remaining build and commissioning steps:

### [ ] Step 1: Mechanical Assembly & Horn Alignment
- 3D-print chassis parts in PETG or PLA-CF using Bambu Studio 3MF files from the [CAD Repository](https://github.com/fanhao375/microduck-replica-cad).
- Install brass heat-set inserts using a clean soldering iron tip.
- Mount the 15 Feetech servos with output shafts centered (raw tick 2048) before attaching joint linkages.
- Assemble leg linkages, checking for free, unbinding rotation.

### [ ] Step 2: Wiring Harness & Bench Protection
- Follow [`docs/HARDWARE_WIRING_GUIDE.md`](docs/HARDWARE_WIRING_GUIDE.md) to route the 17 cables (`CBL-01` to `CBL-17`).
- Connect `POGO_PIN_1V0A` -> Power Switch -> Inline Fuse (`5A` bench / `10A–15A` walking) -> XT30U -> Pi Robot HAT power terminals. When running off a `7.8V–8.0V 10A+` bench PSU, solder the `2200uF 25V` low-ESR bulk capacitor across the XT30U input (`C_BULK` in `BOM/`) to prevent brownout resets.
- Connect Pi Robot HAT J13/J14 headers to `wire_hub_1V0A`.
- Connect `wire_hub_1V0A` to Left Leg chain, Right Leg chain, Head chain, and `IMU_TO_DXL V1.0A`.
- Connect VL53L5CX ToF to Qwiic port (J5–J8) and IMX219 camera to Radxa CSI.

### [ ] Step 3: Servo Safety Audit, Bus Scan & Calibration
1. Open Armature Studio at `http://duck-c4ef.local:8000/#/eval` and check the **7-Stage PipelineRail**, **Closed-Loop Control Graph**, and **Servo Failure Evidence Map**.
2. Navigate to the **Servos** tab and click **Scan Bus**: confirm all 15 Feetech HD-1910 servos reply cleanly across Right Leg (`10–14`), Left Leg (`20–24`), and Neck & Head (`30–34`).
3. Confirm servo protection registers (`unload == 44`, `overload_torque <= 120`) using **Audit Servo Registers (Safe)** / **Harden Servo Protection** in `#/eval` and inspect any flagged joints before enabling torque.
4. Put the robot in the standard calibration jig posture (legs straight down, feet square), click **Calibrate All (2048)** (protected by pre-flight interlocks & `20 Hz` `MotionStallGuard`), and commit calibration to `hd1910-calibration.toml`.

### [ ] Step 4: Bus IMU Verification
1. In Microduck Studio, go to the **IMU** tab.
2. Confirm the bus IMU is responding as slave ID 200.
3. Tilt the robot chassis by hand; verify that the 3D model in Studio tracks physical roll and pitch in real time.
4. If the orientation is inverted or tilted, run the **IMU Calibration Wizard** to commit the mounting quaternion.

### [ ] Step 5: Live Gait Acceptance
1. In Studio, switch from Commissioning Mode to **Motion Mode**.
2. Click **Stand**: verify smooth transition from seated rest to upright balance.
3. Click **Tabletop Walk**: verify dynamic closed-loop bipedal stepping.
4. Test emergency stop (E-Stop button in Studio or spacebar) to confirm instant torque release.

---

## 5. Deploying Code Changes to the Duck

Whenever you edit Studio backend or frontend files on your local computer, use our deployment tool to push changes to the robot:

```bash
# Deploy changes and restart Studio service on duck
python3 tools/deploy_to_duck.py

# Or hot-deploy single web files cleanly (no sudo, drift check + rollback)
tools/gate_deploy.sh <gate-name> web/styles.css web/app.js

# Or specify a different IP / hostname if needed:
python3 tools/deploy_to_duck.py --host duck-c4ef.local
```

For full details on the wiring harness, bench bring-up, and architecture:
- 🤖 [AI Agent Onboarding Manifest](AGENTS.md)
- 🤖 [AI & Developer Handoff Document](HANDOFF.md)
- 📖 [Hardware Wiring Guide](docs/HARDWARE_WIRING_GUIDE.md)
- 🔬 [Hardware Bench Bring-Up & Logic Analyzer Guide](docs/HARDWARE_BENCH_BRINGUP_AND_LA_GUIDE.md)
- 📐 [System Architecture Documentation](docs/SYSTEM_ARCHITECTURE.md)
- 📊 [Full Electronics BOM Spreadsheet](BOM/Microduck_Replica_Electronics_BOM.xlsx)

---

## Author & Lead Maintainer

- **Ronie Joseph** ([@roniejosephv-star](https://github.com/roniejosephv-star))
  *Lead Developer & Creator* · [roniejosephv@gmail.com](mailto:roniejosephv@gmail.com)
- Published under **[Armature AI Labs](https://github.com/armature-ai-labs)** ([armature-ai-labs](https://github.com/armature-ai-labs))

