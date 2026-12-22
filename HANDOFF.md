# Try Microduck — AI Agent & Developer Handoff Document

> **FOR ANY CLOUD LLM / AI AGENT (Claude, ChatGPT, Gemini, Antigravity, Cursor, etc.):**
> Read this document first! It provides the complete context, architectural ground truth, hardware inventory, network coordinates, and immediate next tasks for the **Try Microduck** project. You can immediately continue development and testing without asking introductory questions.

---

## 1. Project Overview & Attribution

- **Project Name**: Try Microduck
- **GitHub Repository**: [`https://github.com/armature-ai-labs/try-microduck`](https://github.com/armature-ai-labs/try-microduck)
- **Official Firmware Repository**: [`https://github.com/armature-ai-labs/try-microduck-firmware`](https://github.com/armature-ai-labs/try-microduck-firmware)
- **Official Release (v2.0.0)**: [`v2.0.0 Release with 795MB Image`](https://github.com/armature-ai-labs/try-microduck-firmware/releases/tag/v2.0.0)
- **Lead maintainer of this copy**: **Ronie Joseph** ([@roniejosephv-star](https://github.com/roniejosephv-star))
  Email: `roniejosephv@gmail.com`
- **Publishing Organization**: **[Armature AI Labs](https://github.com/armature-ai-labs)** (`armature-ai-labs`)
  Website: [https://armatureailabs.com](https://armatureailabs.com)
- **Where it comes from**: a learning copy of [fanhao375/microduck-replica](https://github.com/fanhao375/microduck-replica), a replica of [Pollen Robotics' Microduck](https://pollen-robotics.com/microduck/). See [CREDITS.md](CREDITS.md).

---

## 2. Hardware Architecture & Inventory Ground Truth

The hardware components are purchased, custom PCBs assembled, and verified in hand:

```
                                  [2S Li-ion Battery 7.4V (BAK 3350mAh)]
                                                    │
                                      (CBL-01 to CBL-04, 18 AWG)
                                                    ▼
                                  [KCD1-11 Switch + 5A Blade Fuse]
                                                    │
                                         (Amass XT30U Disconnect)
                                                    ▼
                                  [Pi Robot HAT Main Power Terminal]
                                                    │
                    ┌───────────────────────────────┴───────────────────────────────┐
                    ▼                                                               ▼
        [AP63205 5V 2A Buck Regulator]                                  [Direct 7.4V Bus Feed]
                    │                                                               │
          (40-Pin GPIO Stacking Header)                                     (JST-EH 3P, CBL-07)
                    ▼                                                               ▼
           [Radxa Zero 3W SBC]                                              [wire_hub_1V0A]
      (Pins 2 & 4: 5V power, Pin 6: GND)                                            │
      (UART2 /dev/ttyS2: Pins 8 & 10)                               ┌───────────────┼───────────────┐
      (I2C3: Pins 3 & 5, I2S Audio Codec)                           ▼               ▼               ▼
                    │                                          [Left Leg]      [Right Leg]     [Head/Neck]
       ┌────────────┴────────────┐                             (5x Servos)     (5x Servos)     (5x Servos)
       ▼                         ▼                              (IDs 20..24)    (IDs 10..14)   (IDs 30..34)
[Sony IMX219 Cam]      [SparkFun ToF VL53L5CX]                                      │
(22-Pin FPC CSI)       (Qwiic J5..J8 JST-SH 4P)                             (CBL-08, 1.2mm ACH)
                                                                                    ▼
                                                                           [IMU_TO_DXL V1.0A]
                                                                         (Slave ID 200 Bus IMU)
```

### Component Details
1. **Compute**: Radxa Zero 3W (`RS107-D2E0H1W15`, Rockchip RK3566, 2GB LPDDR4 RAM, Wi-Fi 5 / BLE).
2. **Carrier HAT**: Pollen Robotics Official 4-Layer Pi Robot HAT (`pollen-robotics/elec_RPI_Robot_HAT`).
   - Integrated AP63205 buck: powers Radxa directly through GPIO Pins 2 & 4 (No external UBEC needed).
   - Integrated 74LVC single-wire TTL half-duplex transceiver: bridges Radxa UART2 (`/dev/ttyS2`) to servo ports J13 and J14.
   - Integrated TI TLV320AIC3104 audio codec + PAM8406 amplifier: drives 4Ω 3W micro speaker and onboard Knowles MEMS microphone over I2S.
   - Dedicated Qwiic ports (J5–J8, JST-SH 4-pin) on hardware I2C3.
3. **Actuators**: 15× Feetech HD-1910 smart digital bus servos (1000000 baud TTL, 2048 center tick).
4. **Custom Assembled PCBs**:
   - `IMU_TO_DXL V1.0A`: Bus IMU combining STM32G031 MCU + LSM6DSV16X 6-axis IMU, emulating Feetech slave ID 200 on the bus.
   - `wire_hub_1V0A`: 4-way power and serial bus splitter board.
   - `POGO_PIN_1V0A`: Battery dock/pogo interface.
5. **Sensors**: Sony IMX219 8MP CSI camera module, SparkFun Qwiic VL53L5CX 8×8 multizone ToF.
6. **Battery**: BAK NMC 18650 2S1P 3350 mAh 10A Li-ion pack (7.4 V nominal, XT30 connector).
7. **Complete 17-Cable Matrix**: Fully documented in [`docs/HARDWARE_WIRING_GUIDE.md`](docs/HARDWARE_WIRING_GUIDE.md) and [`BOM/Microduck_Replica_Electronics_BOM.xlsx`](BOM/Microduck_Replica_Electronics_BOM.xlsx).

---

## 3. Robot Network & Connection Ground Truth

- **Duck Hostname**: `duck-c4ef.local`
- **Known Lab Static IP**: `192.168.100.245`
- **Fallback Hotspot**: SSID `Microduck-Hotspot` (Duck IP: `10.42.0.1`, default password: `microduck`)
- **SSH Credentials**:
  ```bash
  ssh radxa@duck-c4ef.local
  # Password: radxa
  ```
- **Microduck Studio Web UI**:
  - HTTP: `http://duck-c4ef.local:8000/` (or `http://192.168.100.245:8000/`)
  - HTTPS (Mobile mic audio): `https://duck-c4ef.local:8000/m`
- **Service Paths on Robot**:
  - Live Production Studio: `/opt/microduck/software/current/studio`
  - Dev Staging Directory: `/home/radxa/studio-dev`
  - Systemd Service: `microduck-studio.service`
  - Fast Cutover Script on Robot: `sudo /home/radxa/deploy_armature_studio.sh`

---

## 4. Software Stack & What Was Accomplished

1. **100% English Localization & CJK Removal**:
   - Every file across `software/studio` (Python backend and Web UI) has been translated to clean English.
   - Enforced by automated gate test: `python3 software/studio/tests/test_no_cjk.py` (passes 100%).
2. **Armature AI Labs Visual Redesign**:
   - Dark obsidian paper theme (`#111110`, `#171716`) with warm cream typography and amber accents in `web/tokens.css`.
   - SVG 8-segment commutator animated mark: `web/armature-mark.js`.
   - Three.js 8×8 volumetric depth frustum visualizer: `web/tof3d.js`.
   - Vendored offline typography in `web/vendor/fonts/` (Instrument Serif, Space Grotesk, Space Mono) for standalone AP operation.
3. **New Production Modules Added**:
   - `web/actions.js` & `web/actions.css`: Action drawer (Roll & rise, sit/stand, tabletop walk, kicks).
   - `web/communication-health.js` & `.css`: Real-time serial bus packet loss, latency, and error counter.
   - `web/maintenance.js` & `deploy/microduck-maintenance`: Safe maintenance mode, config backup/restore, safe shutdown.
   - `web/runtime-diagnostics.js`: Live CPU, thermals, voltage, and system metrics.
   - `deploy/phone_tls.py` & `web/certificate-download.js`: Local CA and self-signed HTTPS certificate generator allowing mobile browsers to stream microphone audio to `duck-echo`.
   - `studio/dual_listen.py` & `studio/microphone_settings.py`: Dual-microphone audio routing.
4. **Cross-Platform Deployment Tool**:
   - `tools/deploy_to_duck.py` (and `tools/deploy_to_duck.sh`): Allows syncing local studio changes to `duck-c4ef.local` over SSH/rsync from Windows, macOS, or Linux, executing selfcheck, and restarting the service.

---

## 5. Repository Directory Map

```
try-microduck/
├── AGENTS.md                                     # Primary AI agent onboarding & MCP map
├── HANDOFF.md                                    # THIS FILE (Comprehensive AI & dev handoff)
├── RESUME_GUIDE.md                               # Step-by-step cross-machine resume checklist
├── GETTING_STARTED.md                            # End-to-end builder quickstart
├── AUTHORS.md                                    # People behind this copy
├── CREDITS.md                                    # Pollen Robotics, microduck-replica and contributors
├── README.md                                     # English repository overview
├── README.reference.md                               # Translated reference
├── BOM.md                                        # English Bill of Materials
├── .mcp.json.example                             # Zero-config MCP template (run scripts/bootstrap.py)
├── run_cjk_check.py                              # Repo-wide CJK check (studio/image/updater/duck-echo/tools)
├── .github/workflows/ci.yml                      # GitHub Actions CI (CJK, selfcheck, JS/CSS, full tests)
├── .agent/skills/armature-studio-browser/SKILL.md # Semantic DOM & MCP skill for Antigravity
├── BOM/
│   └── Microduck_Replica_Electronics_BOM.xlsx    # Full 4-sheet Excel engineering BOM (incl. bench PSU & C_BULK)
├── docs/
│   ├── HARDWARE_WIRING_GUIDE.md                  # Complete 17-cable wiring matrix & pinouts
│   ├── HARDWARE_BENCH_BRINGUP_AND_LA_GUIDE.md    # Bench bring-up & 24MHz 8CH Logic Analyzer guide
│   └── SYSTEM_ARCHITECTURE.md                    # Deep hardware & software technical spec
├── scripts/
│   └── bootstrap.py                              # Zero-dependency Mac/Linux/Win workstation bootstrapper
├── tools/
│   ├── deploy_to_duck.py                         # Cross-platform Python sync tool (Win/Mac/Linux)
│   ├── deploy_to_duck.sh                         # Bash sync tool for Unix
│   ├── gate_deploy.sh                            # Gated single-file Studio web hot-deploy + rollback
│   ├── flash_armature.py                         # CLI SD card flasher + ARMATURE provisioning
│   ├── radxa_cli.py                              # Radxa Zero 3W CLI helper
│   ├── studio_mcp.py                             # MCP stdio bridge for Antigravity / Cursor / Claude
│   └── imu200/bench_la.py                        # sigrok-cli 24MHz Logic Analyzer capture/decode
└── software/
    ├── duck-echo/                                # Local voice/audio service (English-cleaned)
    ├── image/                                    # SD card image builder, CH343 payload & bus autodetect
    │   ├── FLASHING_AND_FIRST_BOOT.md            # English flashing & first-boot guide
    │   ├── patch-armature-image.py               # Image patcher for Armature v2.x releases
    │   └── payload/ch343.ko                      # USB-TTL CH343 kernel module payload
    ├── updater/                                  # Signed OTA updater (English-cleaned)
    └── studio/                                   # Armature Studio v2.2 (100% CJK-free)
        ├── run.py                                # Studio entrypoint (--selfcheck, --flasher, :8000)
        ├── run_tests.py                          # Full Python unittest runner (no pip install needed)
        ├── studio/                               # Backend (Starlette, servo_safety, control_graph, eval_map, loop_test, mcp_server, pstack_engine, 14 skills)
        ├── web/                                  # Preact + HTM frontend (pipeline-rail.js, agent-drawer.js, eval-map.js, semantic-dom.js)
        ├── deploy/                               # Deployment configs, systemd units, microduck-helper
        └── tests/                                # Full regression + safety + MCP + pipeline test suites
```

---

## 6. Immediate Next Tasks (Where to Resume)

When continuing work on this repository, focus on these physical and software acceptance tasks in sequence:

### [ ] Task 1: Servo Bus ID Scan & Horn Alignment
- **Objective**: Verify that all 15 Feetech HD-1910 servos communicate over `/dev/ttyS2` (1,000,000 baud) without faults.
- **Procedure**:
  1. Boot the duck and open `http://duck-c4ef.local:8000/` (check **Eval Map** `#/eval` and the global **PipelineRail** first).
  2. Navigate to **Servos** tab and verify IDs:
     - Right Leg (`10–14`), Left Leg (`20–24`), Neck & Head (`30–34`).
  3. Confirm 0 packet drops and inspect the **Servo Failure Evidence Map** (`studio/servo_safety.py`) so `overload_torque <= 120`, `unload == 44`, and `calibrated` offsets match `hd1910-calibration.toml`.
  4. Before commanding motion on repaired joints (e.g., `#23` Left Knee, `#34` Mouth), verify horns are mechanically unjammed and free near neutral tick `2048`.

### [ ] Task 2: Bus IMU (`IMU_TO_DXL`) Verification
- **Objective**: Verify the STM32G031 + LSM6DSV16X board is responding as slave ID 200 on the Feetech bus.
- **Procedure**:
  1. In Studio, check **Eval Map** `#/eval` (Control Graph node `IMU 200`) and the **IMU** tab.
  2. Confirm firmware catalog status (`0.2.0` block@56 vs `1.0.0` legacy@24) and confirm attitude quaternion updates smoothly when tilted.
  3. When physical standing posture is confirmed safe, run the **IMU Calibration Wizard** to commit `hd1910-calibration.toml`.

### [ ] Task 3: Zero-Point Calibration Commitment
- **Objective**: Commit factory zero positions for the full kinematic tree.
- **Procedure**:
  1. Place the robot in the zero-calibration jig (legs vertical, feet square).
  2. In Studio, click **Calibrate All to Center (2048)** (all servos stay protected by pre-flight `calibration_preflight_check` and 20 Hz `MotionStallGuard`).
  3. Commit the calibration file via `calib-commit`.

### [ ] Task 4: Camera & Vision Pipeline Acceptance
- **Objective**: Verify Sony IMX219 MIPI CSI video feed.
- **Procedure**:
  1. In Studio, open the **Camera** tab.
  2. Verify WebRTC stream from `mediad` (:8443) renders live video.

### [ ] Task 5: Dynamic Motion & Gait Acceptance
- **Objective**: Transition to Motion Mode and execute dynamic gaits.
- **Procedure**:
  1. In Studio, switch to **Motion Mode**.
  2. Test **Sit / Stand**: verify smooth posture interpolation without servo oscillation or stall current.
  3. Test **Tabletop Walk**: verify 50 Hz closed-loop RL walking gait with active balance.
  4. Test **E-Stop**: verify spacebar or UI button immediately de-energizes servo torque.

---

## 7. Instructions for Any LLM Resuming Work

1. **First-Step Bootstrap**: On a fresh Mac/Linux/Windows workstation, read [AGENTS.md](AGENTS.md) and run `python3 scripts/bootstrap.py --verify` so Python `3.12`, `.venv`, and `.mcp.json` (`tools/studio_mcp.py`) are ready immediately.
2. **Commit Attribution**: Always ensure commits use:
   - `Author: Ronie Joseph <roniejosephv@gmail.com>`
   - `Committer: Ronie Joseph <roniejosephv@gmail.com>`
3. **Language Invariant**: Do NOT introduce Chinese characters into `software/studio/`, `software/image/`, `software/updater/`, `software/duck-echo/`, or `tools/`. Always run `python3 run_cjk_check.py && python3.12 -I software/studio/tests/test_no_cjk.py` before committing.
4. **v2.1 & v2.2 Additions (Dec 2026)**:
   - Full English translation/cleanup across `software/duck-echo`, `software/image`, `software/updater`, `tools/radxa`, and `tools/servo-web`.
   - Built-in SD card flasher (`studio/flasher.py`, `web/flash.js`, `tools/flash_armature.py`), `Version Manifest` (`studio/version_manifest.py`), and `CH343` + `microduck-bus-autodetect`.
   - **Servo Safety & Failure Evidence Map** (`studio/servo_safety.py`, `servo_ops.py`, `imu.py`): register auditing, overload hardening (`unload=44, overload_torque=120`), stand/calib pre-flight gates, and 20 Hz `MotionStallGuard`.
   - **5-Node Control Graph & Zero-Conflict Loop Test** (`studio/control_graph.py`, `studio/loop_test.py`, `studio/eval_map.py`, passwordless `microduck-helper` verbs).
   - **Native 7-Stage `pstack` Engine, 14 Skills & `/mcp` Server** (`studio/agent/pstack_engine.py`, `studio/mcp_server.py`, `tools/studio_mcp.py`, `web/pipeline-rail.js`, `web/agent-drawer.js`, `web/semantic-dom.js`).
5. **Deployment Workflow**:
   - Edit files locally in `software/studio/`.
   - Test locally: `python3 run_cjk_check.py && (cd software/studio && python3.12 -I run_tests.py)`.
   - Deploy to robot: `python3 tools/deploy_to_duck.py --host duck-c4ef.local` (or `tools/gate_deploy.sh <gate> web/<file>` for fast rollback-safe web edits).
6. **No Destructive Overwrites**: Protect `BOM/Microduck_Replica_Electronics_BOM.xlsx` and `docs/HARDWARE_WIRING_GUIDE.md` as hardware source of truth.
