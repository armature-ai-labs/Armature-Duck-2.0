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

## Auto-Recovery & IMU Stand/Balance Flow
- **Stuck `robotd` (`Commissioning · Waiting for servo bus response`)**: If `robotd` stays in `waiting` after bus handback (e.g., transient `Feetech Sync Read timeout`), call `robotd_restart` (uses passwordless `microduck-helper robotd-restart` — never prompt the user for a Radxa `sudo` password).
- **Feetech IMU 200 & Stance (`/imu`)**:
  1. Ensure `robotd` is connected (`15/15` servos + `IMU 200` on `/dev/ttyCH343USB0`).
  2. Select `qinmo` (`Qinmo · Feetech · raw ÷ 16.4 °/s`) -> **Save Profile & Reconnect**.
  3. Hold robot upright and click **Recalibrate Mount** to capture the upright reference.
  4. Click **Enable Stance** to stand and balance.
- **Host-side `sudo` fallback**: Only if a Mac host-side command genuinely requires interactive `sudo`, spawn `Terminal.app` via `osascript` so the user only enters their password.

## Safety
- Controls marked Tier-2 (`torque`, `stand`, `calibrate`, `assign`, `flash`, `sync`) require explicit human confirmation via nonce before execution.
- Emergency `relax` (E-Stop) executes immediately without confirmation.
