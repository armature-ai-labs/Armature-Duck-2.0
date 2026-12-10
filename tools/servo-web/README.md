# servo-web · Feetech Servo Web Console

> The 3D model in the web UI is based on upstream simulation geometry for debugging display only and **must not be exported for printing the latest Feetech parts**. Structural CAD and assembly files are maintained in [microduck-replica-cad](https://github.com/fanhao375/microduck-replica-cad).

Connect the serial bus, drag sliders in a browser to move servos, and watch the 3D duck track in real time. Built for assembly, zero calibration, and bench verification (items 0–8 of the Feetech adaptation checklist).

![UI](../../assets/servo-web.png)

- 15 sliders grouped by Left Leg / Head & Neck / Right Leg; yellow ticks show actual servo positions and each servo has a torque toggle. **Goals are aligned to current position before enabling torque**: if joints were moved by hand, posed while disabled, or calibrated, aligning prevents jumping to stale goals; servos whose position cannot be read remain off.
- Live readback: position, voltage, temperature, load, current, and status flags (over-current / over-temp / overload highlighted in red).
- 3D viewer tracks actual positions (using the [microduck_rl](https://github.com/apirrone/microduck_rl) MuJoCo model, Apache-2.0). Per-joint `±` buttons set display/conversion sign in `directions.json` (shared across 3D view, stand pose, sequences, and idle gestures without modifying servos); **Copy robotd directions** formats the array for `robotd.toml`. Verified per servo on hardware: all 15 are `-1` (HD-1910 counts opposite to XL330 while the Feetech build mirrors XL330 mounting).
- Poses: save current actual positions to `poses/` and recall them smoothly over the configured transition time; JSONs with `steps` define sequences. Any move can be halted with **Stop**.
- One-Click Calibration (Feetech-specific; XL330 lacks this): pose the duck into a reference posture and remap current readings to the reference targets (`0x0B` stored in servo EEPROM). Three reference options:
  - **Zero 2048**: with torque ON, adjust sliders to straight legs, flat feet, level head, and closed mouth; support the duck and calibrate. Saved poses automatically shift to the new zero frame.
  - **Official FOLD (head/neck upright)** (recommended): fold the duck flat on a table without needing to hold it up. Bend knees until ankles just touch the thigh servos (consistent mechanical stop), use a right-angle square to set hip pitch perpendicular to the trunk, align hip yaw/roll and ankles straight, and keep neck vertical, head level, and mouth closed. Targets come from official FOLD angles × `±` (with all `-1`: 22/23 = 1025, 12/13 = 3071, rest = 2048); zeros end at official 2048 and saved poses shift automatically for all 15 servos. Head/neck use upright 0° instead of official FOLD's 57° because 57° is not a mechanical stop (see [`tools/fold_contact`](../fold_contact/)). Knee targets use official 1.57 rad (90.0°); actual contact at 89.6° introduces ~0.36° (4 steps) negligible error. Pose by hand with torque OFF; torque stays OFF afterward, and 3D automatically overlays **Calib Fold** as a guide.
  - **Saved Pose** (e.g. `Crouch`): duck rests stably on mechanical stops without hand support. Keeps official 2048 zero (so controller/policies need no offset) and leaves other saved poses unshifted.

  Clicking calibrate shows a confirmation listing `current -> target, delta` per servo (computed on the server identically to execution). **Deltas over 30° prompt a second confirmation without blocking**: a 180° horn offset from assembly is harmless and fixed by calibration, whereas an inverted `±` direction on `±90°` fold joints also appears as ~180° and must be corrected first (turn torque OFF, move the joint slightly by hand, verify 3D moves the same direction). Per-servo calibration logs highlight large deltas.

  Uses instruction `0x0B` (HD-1910 ignores writing 128 to torque enable; see Notes). Per servo: unlock -> read pos -> torque off -> `0x0B` -> verify offset changed -> align goal -> restore torque -> lock. Torque is off for only a few milliseconds (with gravity droop compensation), preventing droop or jumps; errors re-lock in `finally`. Pre-calibration offsets are backed up in `calib/` for **Undo** (which also reverts poses shifted by that calibration). Speed/accel cleanup (`release_speed`) writes only regs 41 and 46 and never touches goal reg 42.
- Single-Servo Ops: select servo (with joint name and offline indicator), dump regs 0–86 (JSON / Markdown table), reboot `0x08`, single-servo calibration, change ID (`oldId` lists online servos, `newId` lists the 15 standard IDs and marks occupied ones), and write register (auto-checks EEPROM unlock and verifies readback).
- Raw serial TX/RX wire trace logged to file (hex + register names + status replies) to diagnose Feetech ops that reply OK as no-ops.
- Categorized logs (`System` / `Bus` / `Motion` / `Calibration` / `Register` / `Pose` / `Direction` / `IMU` / `Page`) with warning/error badges, filtering, copy, and full persistent files in `logs/servo-web-YYYY-MM-DD.log` (including tracebacks).
- `sync_read` timing test: reads all 15 servos 200 times and reports min / avg / p99 / max and failures.
- Servo health report (CLI, **read-only**): `python servo_report.py --port COM5` inspects unloading condition 19, status 65, temperature, voltage, current, offset, and angle limits, saving `logs/report-YYYYMMDD-HHMMSS.md` and `.json` (raw regs 0–86). Use `--ids 21` for a single servo or `--scan-all` for unknown IDs. Close `server.py` or FD first so the serial port is free.
- Remote debug handoff: [`REMOTE_DEBUG_HANDOFF.md`](REMOTE_DEBUG_HANDOFF.md) documents the step-by-step triage/calibration runbook (health report -> single-servo test -> enable protections -> fold calibration) for remote Claude Code sessions.
- Self-test: `python selftest.py` (no hardware). [`sim_bus.py`](sim_bus.py) is a protocol-level HD-1910 simulator (wire packets, EEPROM lock, torque, `0x0B`, HD-1910 ignoring 128, offset signs, droop, disconnects) exercising real `feetech.py` + `server.py`. Run it before hardware tests whenever servo code changes.
- Zero Feetech SDK dependency: [`feetech.py`](feetech.py) implements the 2026 SCS protocol directly in ~300 lines.

## Getting Started

```bash
pip install -r requirements.txt
python server.py --port COM5                 # Windows + URT-2 (check Device Manager)
python server.py --port /dev/ttyUSB0         # SBC, URT-2 on USB
python server.py --port /dev/ttyS2           # SBC, 40-pin UART2 with half-duplex adapter (see below)
python server.py --fake                      # No hardware: simulation mode with virtual servos
```

**Simulation mode** (no serial port): virtual servos follow trapezoidal velocity/accel profiles matching real registers, so poses, sliders, sequences, idle gestures, and official poses animate at realistic speeds; torque defaults ON with no gravity. The top-right **Simulation** panel lets you attach/detach a virtual IMU board (ID 200 on FakeBus via `--imu-bus`) or simulate board drop (testing exclusion and standalone PING). Plugging in USB and clicking **Connect** switches to real hardware and detaches the virtual IMU board.

Simulation mode supports dry-run calibration and undo: only virtual servos change, and backups use a system temp directory without touching `calib/` or `poses/`. Saving poses and flipping `±` directions still write files normally.

If a serial port fails to open on startup, the server falls back to FakeBus instead of crashing; plug in USB, select the port in the top bar, and click **Connect**.

Open `http://127.0.0.1:8080` (or the SBC's LAN IP). Default managed IDs are `20-24,30-34,10-14` (override with `--ids`). Prebuilt 3D assets live in `model/`; to regenerate:

```bash
python build_model.py --src <microduck_rl>/src/mjlab_microduck/robot/microduck
```

### SBC + HAT Debugging over Wi-Fi

Ensure the SBC has a Wi-Fi IP and SSH access, and confirm `robotd` or other services are not holding `/dev/ttyS2`, then run:

```bash
python server.py --port /dev/ttyS2 --ids 20-24,30-33,10-14 --host 0.0.0.0 --http-port 8080
```

Open `http://<SBC-IP>:8080` from a PC or phone on the same trusted LAN (this example omits the mouth servo; adjust `--ids` as needed). Since 0.15.2, startup/connect only scans and reads phase without overwriting speed or accel registers; UI action buttons still send real servo commands.

Since 0.15.4, real servo state polling and WebSocket broadcast target **50 Hz** (previously 10 Hz); simulation mode stays at 30 Hz. The header **Rate** reflects actual browser receipt rate (affected by serial latency, timeouts, scheduling, and network). Higher polling frequency does not imply a full 50 Hz IMU + policy + command control loop has been validated.

Sliders write goal position only, reusing existing speed/accel registers; if the current phase defines speed `0 = stop` and speed is 0, dragging sliders will not move the servo. Verify protections, support, and mechanical clearance before using profiled moves.

To compare against a direct PC USB-to-serial connection, stop the SBC console, shut down and power off before re-cabling, then run `python server.py --port COMx --ids 23` on the PC (never let the HAT and USB adapter drive the same bus simultaneously). Read-only checks also work via `python servo_report.py --port COMx --ids 23`.

## Official Poses: Command & 3D Overlay

The **Official Poses** section uses four keyframes from microduck_rl `scene.xml`: **Zero** (all 2048), **Stand**, **Sit**, and **Fold**.

- **Go**: converts official angles using per-servo `±` and current zero, moving over the configured Transition time. **Fold commands 88° at the knee**: exact mesh checks show that at 90° hip and 0° ankle, the ankle touches the thigh servo at 89.6° knee bend, so 90° presses by 0.36° (see [`tools/fold_contact`](../fold_contact/)).
- **3D Overlay**: renders a translucent blue duck in the official pose alongside the live model and lists per-joint `Actual - Official` angle deltas (>2° yellow, >5° red).

## Optional: IMU Trunk Attitude (Servo Bus / ST-Link / DAPLink / J-Link)

The console can combine servo joint angles with an IMU trunk quaternion on the **same 3D model** over the existing `/ws` stream. When no IMU flag is given, the IMU panel stays hidden.

Supports validated **STM32G031F8P6 + LSM6DSV16X** boards. J-Link mode requires Windows x64, Python 3.11+, installed SEGGER J-Link USB drivers, and `JLink_x64.dll`. See [`hardware/imu_to_dxl/firmware/`](../../hardware/imu_to_dxl/firmware/) and [hardware docs](../../hardware/imu_to_dxl/) for firmware flashing and schematics. Wiring: J3.1 GND, J3.2 SWCLK, J3.3 SWDIO, **J3.6 VTref** (do not use UART pins J3.4/5 as voltage reference).

1. Copy `imu-jlink.example.json` to `imu-jlink.json` (gitignored) and set `dll` and `probe_serial`.
2. Exit Keil / J-Link Commander so the probe is free; board must be running the matching HEX.
3. Run from `tools/servo-web/` and open `http://127.0.0.1:8080`:

```bash
python server.py --port COM5 --imu-jlink imu-jlink.json  # Servo serial + real IMU
python server.py --fake --imu-jlink imu-jlink.json       # IMU board only, demo servos
python server.py --fake --imu-demo                       # Both synthetic, no hardware
```

Config paths are relative to the config JSON; `firmware` defaults to `hardware/imu_to_dxl/firmware/Build/imu_to_dxl.hex`, `hz` is 1–20, and `resume` defaults to `false` (only set `resume: true` when intentionally resuming a halted CPU after flash verification; probe serial has no default).

The first valid attitude sample auto-zeros the display; use **Zero Display Attitude** after leveling the board or adjust **Mount** (defaults to `+90°` about Y, `DEFAULT_MOUNT`). Display controls affect only the browser view and never write to the IMU, servos, or Flash.

### Simplest Option: `--imu-bus` over the Servo Bus

With firmware 0.2.0+ (Feetech protocol), the IMU board sits directly on the servo bus as ID 200 and shares one URT-2 wire with **no debug probe needed**:

```bash
python server.py --port COM5 --imu-bus      # Real bus: 15 servos + ID 200
python server.py --fake --imu-bus           # No hardware: virtual ID 200 on FakeBus
```

- Uses the exact same `sync_read` as the controller: addr 56, length 15, **ID 200 first**, followed by servos. Decodes ID 200 with the controller's rules (all-zero quat = unready; `norm^2 > 1.02` rejected; 25 identical 12-byte frames = frozen; reserved byte must be 0; BIT1/BIT2 board faults), matching `tools/imu200`.
- Because a silent board blocks subsequent servos in a `sync_read`, ID 200 is **excluded after 5 consecutive misses** and probed via standalone `PING` every 2 s, restoring automatically once it replies.
- Legacy DXL 2.0 `imu_to_dxl` firmware compatibility: switchable in the web UI or via `--imu-bus-protocol dxl2` (reads ID 200, addr 124, len 12). Feetech remains the default.
- Polled only while web clients are connected and paused during calibration; still polls ID 200 on bench setups where no servos are connected.
- At 50 Hz polling, the 120 Hz firmware refreshes ~2–3 times per read; BIT3 ("polling too slow") may still appear if intervals stretch, and is kept in `status_bits` without flagging a fault.
- Firmware 0.1.0 (DXL2) does not reply in default Feetech mode; switch to DXL2 compat mode or flash 0.2.0 from [`firmware/`](../../hardware/imu_to_dxl/firmware/). DXL2 mode splits IMU and Feetech servos into separate transactions.

### Without J-Link: `--imu-swd` (ST-Link / DAPLink via pyOCD)

Checks target voltage, verifies Flash byte-for-byte against HEX, and reads the same RAM snapshot using [pyOCD](https://pyocd.io/) (**ST-Link and CMSIS-DAP / DAPLink**; no config file needed). **For J-Link, use `--imu-jlink`**: pyOCD supplies 5 V on J-Link pin 19 by default, may silently update probe firmware, and may resume on close, so `--imu-swd` explicitly refuses J-Link probes.

```bash
pip install pyocd
python server.py --fake --imu-swd                           # Single probe attached: auto-select
python server.py --fake --imu-swd 301612179216303030303032  # Multiple probes: specify UID (pyocd list)
python server.py --port COM5 --imu-swd                      # Servo serial + real IMU
```

- Same wiring: J3.1 GND, J3.2 SWCLK, J3.3 SWDIO, J3.6 to probe **VTref / TVCC** (sense only, never power). Board is powered from the bus; do not connect a probe's 3.3 V output pin simultaneously with bus power.
- On 20-pin ST-LINK/V2 headers, pinouts vary across clones: **use pins 12, 18, or 20 for GND** (pins 4/6/8/10 may be UART/BOOT0/SWIM).
- Connects in `attach` mode (no reset, no halt, `resume_on_disconnect=False`, `no_config=True`). Note `DHCSR.C_DEBUGEN` remains set after disconnect, so it is not zero-perturbation. Verified on ST-LINK/V2 V2J43S7 at 100 kHz: 3 consecutive connects did not reset the board (~20 Hz refresh, 6–11 ms age).
- Checks target voltage before attaching the MCU: ST-Link requires 3.0–3.5 V; DAPLink lacks voltage readback and displays `—`. Errors distinguish probe-busy/outdated-firmware from target-wiring failures.
- Stop `server.py` to release the probe before returning to Keil or CubeProgrammer (closing the browser tab alone does not release it).

### Firmware Verification & Scope

- Only `.hex` is committed; no `.bin` or `.map` required. SWD / J-Link backends validate Intel HEX records into a contiguous **10724-byte** image (fw 0.2.0), SHA-256 `66bc7c532f5a1ad87e3dfff71a4b51f8c4f20840a8f62436874fa5b7c665938e`, RAM layout `sample=0x2000006C`, `tick=0x20000A34`, and compare board Flash byte-for-byte before reading RAM or resuming.
- After modifying firmware, inspect the new `.map` for symbol addresses/sizes and update the verified SHA-256 and layout together rather than disabling verification. This tool never flashes firmware.
- Firmware 0.2.0 uses Feetech protocol (ID 200, addr 56, 15 bytes) and passed simulated bus checks in `imu200.py check`; **verify on full physical hardware with `imu200.py check --port` before deployment**.
- 6-axis IMU yaw drifts, and the web UI does not measure translation or physical foot contact; CoM and support boxes are geometric estimates only.

### Hardware-Free Regression Checks

```bash
pip install -r requirements-test.txt
python selftest.py
python -m pytest test_feetech_sync.py test_imu_bridge.py test_imu_server.py test_imu_swd.py test_imu_bus.py test_dxl2.py test_sim.py test_servo_report.py
node --test test_imu_attitude.cjs
```

Node.js is only needed for frontend math tests, not for running the console. See [VALIDATION.md](../../hardware/imu_to_dxl/firmware/VALIDATION.md) for firmware host tests and hardware logs.

## Notes

- **Plug URT-2 into USB before powering servos.** Reversing the order can latch the bus at ~2.1 V with zero ping replies.
- **Run `sudo systemctl stop robotd` before using `/dev/ttyS2` on the SBC** so `robotd` does not collide with console traffic (USB `/dev/ttyUSB0` via URT-2 has no conflict).
- **Direct jumper wires from `ttyS2` to the servo bus will not receive replies** because Radxa UART is full-duplex 3.3 V while Feetech uses single-wire half-duplex (requires a tri-state buffer like the official HAT or a URT-2 adapter).
- Center calibration and ID changes write EEPROM and prompt for confirmation; connect only one servo when changing IDs.
- **HD-1910 (fw 3.46) ignores writing 128 to torque enable (reg 40)**—it replies OK as a no-op (verified across 4 rounds on 15 servos; protocol manual 4.9 also lists HLS >=3.43 as unsupported). Calibration always uses `0x0B`.
- **Center All (2048)** executes immediately on torque-enabled servos; disable torque or test one joint at a time when assembled.
- The frontend loads `three.js` from jsDelivr CDN (browser needs internet access; backend does not).
- Mouth (ID 34) uses a synthetic hinge in the viewer for visualization.

## Changelog

The header displays the version; mismatches between `PAGE_VERSION` (`index.html`) and `VERSION` (`server.py`) appear in red, prompting a server restart and `Ctrl+F5`.

| Version | Date | Changes |
|---|---|---|
| 0.15.6 | 2026-10-23 | Fixed DXL 2.0 IMU normal polling flooding raw trace logs; shares `trace_skip` while retaining failed requests and manual diagnostics |
| 0.15.5 | 2026-10-17 | Added legacy DXL 2.0 `imu_to_dxl` compatibility mode and UI protocol switcher (default remains Feetech) |
| 0.15.4 | 2026-09-28 | Increased real-servo polling and WebSocket broadcast target from 10 Hz to 50 Hz; sim mode remains 30 Hz |
| 0.15.3 | 2026-09-28 | `sync_read` indexes replies by actual packet ID so one dropped packet no longer discards subsequent valid replies; added wire-stream regression tests |
| 0.15.2 | 2026-09-28 | Startup/connect only scans and reads phase without writing speed/accel registers; documented SBC + HAT Wi-Fi debugging and USB-serial comparison |
| 0.15.1 | 2026-09-22 | Added read-only `servo_report.py` health checker (verified zero writes on simulator); added `REMOTE_DEBUG_HANDOFF.md`; clarified ankle alignment wording |
| 0.15.0 | 2026-09-22 | Review fixes: align goals before torque-on; `release_speed` no longer overwrites reg 42; sim calibration/undo isolated from `calib/` and `poses/`; sign-magnitude offset in FakeBus; unplug virtual IMU on real serial connect; calibration preview table with >30° re-confirmation and 3D Calib Fold overlay |
| 0.14.0 | 2026-09-22 | Sim mode trapezoidal motion profiles (30 Hz, torque ON by default) and UI virtual IMU attach/drop; render-on-demand 3D loop; added Official FOLD calibration target |
| 0.13.0 | 2026-09-22 | Added Official Poses panel (Zero/Stand/Sit/Fold, 88° knee fold cap) and translucent 3D overlay with per-joint angle delta table |
| 0.12.0 | 2026-09-22 | Added `--imu-bus` to read IMU ID 200 on the servo bus (shared `sync_read`, controller validation rules, 5-miss exclusion + 2 s PING recovery, `--fake --imu-bus` support); updated fw 0.2.0 HEX digest and RAM addresses |
| 0.11.0 | 2026-09-22 | Added `--imu-swd` (pyOCD ST-Link / DAPLink) with voltage check, Flash verification, attach mode, and J-Link refusal |
| 0.10.0 | 2026-09-21 | Added `--imu-jlink` and `--imu-demo` integrating IMU trunk attitude onto the existing `/ws` and 3D model |
| 0.9.1 | 2026-09-20 | Added raw serial TX/RX wire trace logging (hex + register names + status replies) |
| 0.9.0 | 2026-09-20 | Rewrote calibration: judge success by offset reg change; gravity droop compensation; verify torque-off readback; always write current pos as goal; cleanup lock/torque/goal in `finally`; exclusive `CALIB_LOCK`; one-time offset sign probe; sign-magnitude encoding for regs 31/42/46; `±2047` offset guard; atomic JSON writes; added droop and latency simulation |
| 0.8.1 | 2026-09-20 | Graceful fallback to FakeBus when serial port fails to open; added port dropdown and Connect button in header |
| 0.8.0 | 2026-09-20 | Switched calibration from torque=128 to `0x0B`; added saved-pose calibration reference; minimized torque-off window; scoped undo pose shifting; millisecond backup filenames |
| 0.7.3 | 2026-09-20 | Fixed `self.lock` shadowing `lock(sid)` method; capped dump to addr 86; re-lock on calibration error without restoring torque; added categorized file logging, protocol simulator, and `selftest.py` |
| 0.7.2 | 2026-09-20 | Added pose soft-delete (`poses/.trash/`) and date suffixes for duplicate pose names |
| 0.7.1 | 2026-09-20 | Fixed calibration ordering (unlock -> torque off -> calibrate -> readback -> torque restore -> lock) |
| 0.7.0 | 2026-09-20 | Added one-click zero calibration + undo, header online/rate/voltage stats, per-servo degree readout, and all-`-1` directions |
| 0.6.0 | 2026-09-20 | Persisted joint directions in `directions.json`; verified 23, 13, 30–34 inverted; added Copy robotd directions, no-store cache headers, and versioning |
| 0.5.0 | 2026-09-19 | Added Idle head gestures, non-blocking profiled moves, and fixed speed=0 behavior when phase BIT3=0 |
| 0.4.0 | 2026-09-18 | Added 3D CoM projection and sole support boxes, profiled moves, and goal readback verification |
| 0.3.0 | 2026-09-18 | Added pose save/recall, Stand/Crouch buttons, sequences, and transition time |
| 0.2.0 | 2026-09-17 | Added synthetic mouth hinge, disabled-torque hint, official Stand pose, default port 8080 |
| 0.1.0 | 2026-09-17 | Initial release: sliders, live readback, 3D tracking, register dump, timing test, ID change, center calibration |

## Files

| File | Description |
|---|---|
| `server.py` | HTTP + WebSocket server (`starlette` + `uvicorn`) |
| `feetech.py` | Feetech protocol client: PING / READ / WRITE / SYNC_READ / SYNC_WRITE / REBOOT and register table |
| `sim_bus.py` / `selftest.py` | Protocol-level servo simulator / backend self-test |
| `servo_report.py` / `test_servo_report.py` | Read-only servo health report / simulator tests |
| `REMOTE_DEBUG_HANDOFF.md` | Remote triage and calibration runbook for AI assistants |
| `logs/` `calib/` | Local runtime logs and pre-calibration EEPROM backups (gitignored) |
| `index.html` | Single-file frontend (`three.js` loaded from CDN) |
| `imu_bridge.py` / `test_imu_bridge.py` | J-Link / pyOCD reader, firmware verification, snapshot decoding, and hardware-free tests |
| `test_imu_swd.py` | `--imu-swd` (pyOCD) tests using a fake `pyocd` module |
| `imu_bus.py` / `dxl2.py` | `--imu-bus` reader and DXL2 compatibility adapter |
| `imu_attitude.js` / `test_imu_attitude.cjs` | IMU quaternion, mount, and display zero transforms + Node regression tests |
| `imu-jlink.example.json` / `test_imu_server.py` | Local config template / server IMU integration tests |
| `build_model.py` | MuJoCo XML + STL -> `model/model.json` + `model/meshes.bin` (int16 quantized vertices, 21 MB -> 2.9 MB) |
| `model/` | Generated 3D model (14 servo-driven joints) |
