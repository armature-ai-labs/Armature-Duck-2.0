# Remote Debug Handoff: Servo Health Check, ID 21, and Fold Calibration

Runbook for a Claude Code session on another computer (also usable directly by a human operator). Start Claude Code in the repository root and say:

> First read `tools/servo-web/REMOTE_DEBUG_HANDOFF.md` and walk me through the procedure step by step.

## Role & Rules for the AI Assistant

**Scenario**: The test PC is at a colleague's desk with the duck (15 Feetech HD-1910 servos) connected. The project owner is logged in via remote desktop; the colleague is physically next to the duck and may not see the screen.

**Guide one step at a time.** For every step, state three things clearly:

1. What to ask the colleague to do (in plain words the owner can relay directly)
2. What command you will run
3. What indicates normal vs. abnormal results

Wait for the owner's reply before moving to the next step.

**Rules**:

1. Keep all explanations and the final summary in clear English (or match the owner's preferred language if requested).
2. Sections 1, 2.1, and 2.2 are read-only. **Before writing EEPROM, enabling torque, or moving any servo**, explain what will happen and how to undo it, and wait for explicit approval.
3. Do NOT use FD's "center calibration": it sets the current pose to 2048 regardless of posture, corrupting zero if the leg isn't straight.
4. Do NOT edit code, commit, or push. Record any code issues in the log for the owner to take back.
5. Append every action and reading to `tools/servo-web/logs/remote-debug-YYYY-MM-DD.md`. If an error occurs, record which step failed and include the raw traceback/output.
6. Only one program can hold the serial port at a time. Close `server.py` and FD before running `servo_report.py`.

## 0. Preparation

**AI checks:**

- Run `git pull` and verify two items:
  - `VERSION` in `tools/servo-web/server.py` is >= 0.15 (since 0.15.0, torque-on aligns goal to current position first; older versions jump to stale goals if posed while disabled).
  - `tools/servo-web/servo_report.py` exists.
- `pip install -r tools/servo-web/requirements.txt`
- List serial ports: `python -c "import serial.tools.list_ports as l; [print(p.device, p.description) for p in l.comports()]"`

**Ask the colleague to do:**

- **Plug URT-2 into USB before powering the servos.** Reversing the order can latch the bus at 2.1 V with zero ping replies.
- Confirm power source (battery vs. bench supply and voltage). If using a current-limited supply, set limit to 2 A.
- Close FD.

## 1. Full Health Report (Read-Only, All 15 Servos Connected)

```bash
cd tools/servo-web
python servo_report.py --port COMx
```

Summarize terminal output and red flags in `logs/report-*.md` for the owner. Focus on:

- How many servos are online and whether ID 21 responds
- Unloading condition (reg 19): whether OverTemp (4), OverCurrent (8), and Voltage (1) are enabled (factory default usually has only 4)
- Whether status register 65 has any active alarm bits
- Large offsets (>200 steps)

If servos fail to scan: check cabling and power first; if an ID mismatch is suspected, run with `--scan-all`.

## 2. Servo #21 (Left Hip Roll)

**Background**: During earlier FD testing, servo #21 seized so the horn would not turn even unpowered, raising suspicion of a burned driver. Factory defaults leave overcurrent protection off (only 80 °C over-temp is enabled), so a stall can draw high current and fail before thermal protection trips.

### 2.1 Manual Feel Check (Power OFF)

Ask the colleague to power off and apply equal gentle force to the horns of #21 and #20. HD-1910 has a 1:320 gearbox, so healthy servos also feel very stiff when unpowered.

- #20 is equally stiff: feel test is inconclusive; proceed to electrical check.
- #20 turns slightly while #21 is completely locked: likely stripped/jammed gears or mechanical binding in the joint.

### 2.2 Isolated Read Check

Ask the colleague to remove #21 from the leg (or unplug all other servos) so only #21 is on the bus, then power on.

```bash
python servo_report.py --port COMx --ids 21
```

- **No PING reply**: retry with `--scan-all` in case its ID changed. If still silent, the driver board is likely dead—stop testing #21 and record the finding.
- **Replies**: inspect status 65 alarm bits, reg 19, temperature, current, and voltage.

### 2.3 Small Jog Test (Requires Owner Approval)

Only run if Section 2.2 succeeds.

```bash
python server.py --port COMx --ids 21
```

Owner opens `http://127.0.0.1:8080`:

1. Under **Single-Servo Ops -> Write Reg**, select `48` (Torque Limit), value `300` (= 30%), **do NOT check Unlock** (reg 48 is SRAM and resets on power cycle).
2. Enable the torque checkbox (0.15.0+ aligns goal first so it will not jump).
3. Drag the slider ~50 steps (~4°) to one side and watch the yellow position tick and current draw.

Diagnosis:

| Observation | Conclusion |
|---|---|
| Follows slider | Servo is healthy; issue was mechanical binding or hitting a stop |
| Draws current without moving | Jammed gearbox |
| No current and no motion | Dead driver or motor |

Turn torque OFF and stop `server.py`. If #21 needs replacement, follow the replacement steps at the end of Section 4.

## 3. Protection Settings (Owner Decision)

For servos in the report missing OverCurrent or Voltage in reg 19, enable them per debug notes step 5:

- New value = current value + 8 + 1 (add whichever is missing; factory `4` becomes `13`).
- Ask the owner whether to also enable Overload (32) (`4 -> 45`).

Procedure: in the web console **Single-Servo Ops**, select the servo -> **Write Reg** `19` -> enter value -> **check Unlock (EEPROM write)** -> click **Write** (UI verifies readback). Repeat per servo (or set OverCurrent/Voltage in FD and save).

Stop `server.py` and re-run `servo_report.py` to confirm zero red flags remain.

## 4. Fold Calibration (Owner Decides Whether/When to Run)

**Prerequisites**: all 15 servos online, zero red flags in health report, `server.py` >= 0.15. See [README](README.md) for full details.

1. Turn all torque OFF and place the duck flat on a level table. Enable **3D Overlay -> Calib Fold (upright head/neck)** as a visual reference.
2. Pose joints in this order (knee contact angle depends on hip angle, so set hips first):
   1. Hip yaw & roll straight: legs neither splayed nor crossed.
   2. Hip pitch: use a right-angle square to set thighs perpendicular to the trunk.
   3. Ankle 0°: feet perpendicular to shins.
   4. Fold knees inward until ankles just touch the thigh servos, without forcing further.
   5. Re-check hip pitch with the square.
   6. Neck vertical, head level facing straight ahead, mouth closed.
3. Select reference **Official FOLD (head/neck upright)**, select all 15 IDs, and click **Calibrate Selected**.
   - Normal deltas are a few degrees per servo.
   - If any delta exceeds 30°, pause and verify cause: 180° horn offset from assembly (safe to proceed) vs. inverted `±` direction (cancel, turn torque OFF, move joint slightly by hand, verify 3D moves the same direction).
4. Expected readings after calibration: `22/23 = 1025`, `12/13 = 3071`, all others `2048`.
5. Unfold legs by hand, support the duck, and enable torque (no jump). Under **Official Poses**, click **Zero** with a 3 s transition while supporting the duck:
   - Legs should form straight lines, feet perpendicular to shins, symmetric left/right, head level.
   - If off by 1–2° (most likely ankles or hip roll, which had no stops in fold), fine-tune with sliders while torque is ON and click **Calibrate This Servo** against **Zero 2048**.
6. Click **Stand** and check symmetry and stability.
7. Power-cycle the duck and confirm readings stay unchanged (verifying EEPROM persistence).

**If replacing #21 with a new servo**, complete these steps before calibration:

1. Connect only the new servo on the bus and use **Change ID** to set its ID to `21`.
2. Command it to `2048`.
3. Install the horn aligned with the straight-leg direction (nearest spline tooth).
4. Enable OverCurrent and Voltage protection (Section 3).
5. After mounting on the leg, verify `±` direction (torque OFF, move by hand, check 3D direction).

## 5. Wrap-Up: Files to Collect

Remind the owner to copy back:

- `tools/servo-web/logs/report-*.md` and matching `.json`
- `tools/servo-web/logs/remote-debug-*.md` (your session log)
- `tools/servo-web/logs/servo-web-*.log` (console log with calibration and register-write traces)
- Any new backup files in `tools/servo-web/calib/` (needed for Undo)

End with a concise summary covering: #21 diagnosis, which servos had protections updated, calibration status, and any remaining open items.

## Appendix: Quick Reference

- **IDs**: `20–24` left leg (hip yaw/roll/pitch, knee, ankle), `30–34` neck pitch, head pitch/yaw/roll, mouth, `10–14` right leg. 1 Mbps, single-wire half-duplex, URT-2.
- **Directions**: all 15 are `-1` (verified on hardware 2026-09-20), stored in `directions.json`.
- **Zero**: official `2048` = standing straight (all MJCF joints = 0). Controller/policies apply no offset.
- **Registers**:

  | Addr | Meaning |
  |---|---|
  | 19 | Unloading condition: 1 Voltage, 2 MagEncoder, 4 OverTemp, 8 OverCurrent, 32 Overload |
  | 65 | Status bits (same bitmask as reg 19) |
  | 28–29 | Protection current (× 6.5 mA) |
  | 38 / 35 / 36 | Overcurrent protection time / protection time / overload torque (%) |
  | 13 | Max temperature limit |
  | 9–12 | Min / max angle limits |
  | 31 | Position offset (BIT15 = negative) |
  | 48 | Torque limit (`1000 = 100%`, SRAM) |
  | 63 / 69 | Present temperature / present current (× 6.5 mA) |

- HD-1910 (fw 3.46) ignores writing `128` to torque enable; the web console uses `0x0B`.
