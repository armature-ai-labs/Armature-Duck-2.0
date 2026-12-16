# browser-operate (Native Semantic Studio Browser Skill)

Configure and verify Armature Studio end-to-end through its Semantic DOM (`window.__ARMATURE_DOM__`).

## Workflow
1. **Navigate**: Call `dom_navigate(route)` (e.g. `/`, `/servos`, `/imu`, `/eval`, `/flash`, `/settings`, `/agent`).
2. **Describe**: Call `dom_describe(route)` to get the compact semantic tree:
   - `alerts`: active errors, brownout warnings, handback notes.
   - `telemetry`: online counts, voltage, rate, drop %, IMU state.
   - `controls`: stable `data-armature-id` controls with `role`, `state`, `value`, `disabled`.
3. **Act**: Call `dom_act(armature_id, value)` using exact `data-armature-id` (e.g. `servos.port.select`, `servos.port.switch`, `servos.auto_commission.toggle`, `servos.calib.all`, `servos.action.stand`, `flash.imu.probe`).
4. **Verify**: Re-read `dom_describe()` or tool telemetry to confirm the UI state actually transitioned.

## Auto-Recovery, Control Graph & IMU Stand/Balance Flow
- **Deep Control-System Diagnostics (`/eval`)**: Inspect `control_graph` (5 nodes: Power & Bus, Actuators, IMU 200, robotd 50Hz RT Loop, Exteroception & I/O), `config_parity`, and per-servo fault classes (`inspect_servo_health` / `eval.actuators.faults`) via `inspect_eval_map` or `run_passive_loop_test`.
- **Stuck Servo Diagnosis (`OVERLOAD_OR_CURRENT_LATCH`, `ANGLE_LIMIT_TRAP`, `MECHANICAL_BIND_OR_STALL`, `DEAD_MOTOR_OR_OPEN_DRIVE`, `UNCALIBRATED_JOINT_DRIFT`)**: Run passive register audit first (`Audit Servo Registers (Safe)` / `inspect_servo_health`); only execute `servo_unjam_probe` (`0x08` reboot + `<=15%` torque bounded nudge `<=3°`) after explicit Tier-2 human confirmation.
- **1-Click Control-System Fixes**: When `SYSTEMD_BUS_PORT_DRIFT`, `STALE_IMU_LOCK`, or `ROBOTD_STUCK_WAITING` appears, call `remediate_control_drift(action)` (`eval.fix_sync_bus_port`, `eval.fix_clear_imu_lock`, `eval.fix_restart_robotd`, `eval.fix_phone_tls`) or `robotd_restart` — all execute passwordlessly on Radxa via `microduck-helper`.
- **Feetech IMU 200 & Stance (`/imu`)**:
  1. Ensure `robotd` is connected (`15/15` servos + `IMU 200` on `/dev/ttyCH343USB0`).
  2. Select `qinmo` (`Qinmo · Feetech · raw ÷ 16.4 °/s`) -> **Save Profile & Reconnect**.
  3. Hold robot upright and click **Recalibrate Mount** to capture the upright reference.
  4. Click **Enable Stance** to stand and balance.
- **Host-side `sudo` fallback**: Only if a Mac host-side command genuinely requires interactive `sudo`, spawn `Terminal.app` via `osascript` so the user only enters their password.

## Safety
- Controls marked Tier-2 (`torque`, `stand`, `calibrate`, `assign`, `flash`, `sync`) require explicit human confirmation via nonce before execution.
- Emergency `relax` (E-Stop) executes immediately without confirmation.
