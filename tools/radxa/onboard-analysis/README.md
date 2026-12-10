# Onboard Analysis Scripts

Diagnostic scripts used on the night of 2026-10-12 during initial bring-up on the first robot (recording services updated 2026-10-13). Gait analysis runs on a PC; see [`tools/gait-analysis/`](../../gait-analysis/). All scripts here are **read-only**: they only subscribe to `robotd` state or read logs without sending control commands (except `webpad_probe.py`, which sends neutral zeroed-stick, no-button frames only).
For how they were used step by step to trace the "lunges immediately upon takeover" root cause, see [2026-10-12 Night Bring-Up Log](../../../docs/HD1910-20261012-%E5%A4%9C-IMU%E6%A0%A1%E5%87%86%E4%B8%8E%E9%A6%96%E6%AC%A1%E8%BF%88%E6%AD%A5.md).

Assumed environment: kissqy R17 running on the board (`robotd` socket at `/run/robotd.sock`), recordings stored in `/home/duck/r17/rec/`, scripts placed in `/home/duck/tools/`.

## Record Data First

| File | Runs on | Purpose |
|---|---|---|
| `duck_rec.py` | Board | Subscribes to `robotd` `robot.subscribe`, logs joint angles, targets, joint velocities, IMU, safety state, stick commands, and policy state at 50 Hz to JSONL. `python3 duck_rec.py <seconds> <output_file>`. Appends and **fsyncs once per second**; logs a `rec_error` line and reconnects if `robotd` restarts |
| `duck_health_log.py` | Board | Polls `robotctl health --json` every 0.5 s: servo voltage, hottest servo, CPU temp & frequency, Wi-Fi and Bluetooth state, saved to CSV |
| `duck-rec.service` | Board | Systemd unit auto-starting both recorders above independently (survives `robotd` stops), filenames tagged with boot ID. Copy to `/etc/systemd/system/`, `systemctl enable --now duck-rec` |
| `duck_journal.py`, `duck-journal.service` | Board | Streams current-boot systemd journal to SD card in real time with 1 s fsync (Armbian keeps logs in RAM, lost on power cut). Filters out `robotd` startup IMU settling spam |

Both `.service` files hardcode user `duck` and `/home/duck/...` paths (for our custom card); kissqy's one-click image uses user `radxa` -- update to `/home/radxa/...` before using there.

Recordings are ~3 MB/min. Filenames are `run-YYYYMMDD-HHMMSS-b<6-char-boot-id>.jsonl`: the board has no RTC, so clock jumps back on every boot -- **match files by boot ID** (`cut -c1-6 /proc/sys/kernel/random/boot_id`). With 1 s fsync, a sudden power cut loses at most the last 1 s; scripts below skip truncated lines.

## Diagnosing Issues

| File | Question Answered |
|---|---|
| `walk_now.py` | In the latest policy takeover (`policy=walk`), how much did body tilt, angular rate, leg target deviation from HOME, tracking error, and stick commands change |
| `walk_report.py` | Over the last N minutes, how many stick pushes occurred, whether legs alternated strides (left/right knee difference swing & zero-crossings), and whether it fell |
| `failure_onset.py` | Inflection point from stable to runaway: prints frame-by-frame tilt, gravity, gyro rate, and most-deviated joint around the first leg target >15 deg from HOME |
| `imu_consistency.py` | Checks whether IMU gyro and gravity direction are self-consistent (`dg/dt = -omega x g`). Correlation near +1 confirms axes/signs; near -1 or another axis permutation indicates inverted/swapped axes |
| `vel_consistency.py` | Per joint: compares finite-difference angle rate (actual speed) against `robotd` reported velocity to verify sign and scale |
| `imu_fault_ctx.py` | Correlates every IMU disconnect timestamp with robot state (idle / homing / walking) and voltage to separate loose wiring, brownout, and driver timing |
| `webpad_probe.py` | Tests the web gamepad path locally on the board: `webpad` cold-start latency and whether `padd` detects the virtual gamepad |
| `crash_scan.py` | Per recording: state-transition timeline, stick commands, final frames' safety state; pass matching health CSV to inspect voltage and temperature for diagnosing sudden power-offs |
| `judge_block.py` | **Runs on PC.** Stop-rule evaluator for BNO085 gyro-fusion on-robot trials: checks whether policy-seen attitude jumped >5 deg while gyro reported near-zero rotation during upright walking, classifying by fusion verdict as hard / soft / exempt; also checks fusion vs chip error during static HOME. In `chip` mode, also reports chip-path step count as baseline. Stdlib only. Background in [10-15 Log](../../../docs/HD1910-20261015-IMU%E4%B9%B1%E8%B7%B3%E6%A0%B9%E5%9B%A0%E4%B8%8E%E9%99%80%E8%9E%BA%E8%9E%8D%E5%90%88%E4%B8%8A%E6%9C%BA.md) §5.5 |
| `ab_blocks.py` | **Runs on PC.** Counts falls (`safety.fallen` rising edges, merging bounces within 3 s), stick-active time, falls per stick-minute, chip steps, and body shake across multiple recordings; aggregates `chip*` vs `gyro*` blocks with rate ratio, 95% CI, and p-value. Auto-detects each block's actual mode and errors on label mismatch |

## IMU Calibration (Manual Procedure Used Tonight)

**Step 1: Axis/Sign Check** (after first IMU mount or re-mounting)

Hold the duck upright, tilt ~20 deg forward, backward, left (duck's left), and right, holding 3 s each and returning upright. Then run:

```
python3 imu_tilt_check.py 120        # Last 120 s, 0.5 s interval, marks >8 deg deviation with <-
```

The four phases should read in order: `pitch +`, `pitch - (back)`, `roll - (left)`, `roll + (right)`, with matching gyro rotation signs. If any phase has the wrong sign, the mounting axes are misconfigured.

**Step 2: Zero-Point Calibration** (after a hard fall, bumping the IMU, or replacing wiring)

During policy training, when the duck stands in the official HOME pose with feet flat on the ground, **the trunk is level** (MJCF `STAND` keyframe has identity trunk quaternion; IMU reads 0 deg). Thus on the real robot at HOME, the IMU should also read near 0 deg; any offset equals the IMU mounting tilt error. Even if the knees sag slightly, the steps below account for actual joint angles:

1. Place the duck on a flat surface, press Start to stand at HOME, let go, and keep still for 3 s;
2. On board: `python3 capture_home.py home-capture.json` (averages joint angles and gravity over the last 100 frames);
3. Copy the JSON to a PC with `mujoco` and official `microduck_rl`:
   `python sim_home_tilt.py <microduck_rl>/src/mjlab_microduck/robot/microduck/scene_backlash.xml home-capture.json`
   Prints "expected trunk pitch/roll given real joint angles" and "IMU mount offset (measured - expected)";
4. Run `python imu_mount_fix.py <pitch_offset_deg> <roll_offset_deg> <current_mount_quat w x y z>` to compute the updated mount quaternion;
5. After putting the duck in **limp/unpowered** state, back up `/etc/robot/feetech-ft5/hd1910-calibration.toml`, update `"quat"` under `["imu_mounts"."bno08x"]`, and run `sudo systemctl restart robotd`;
6. Stand at HOME again and repeat steps 2-3; residual offset should be within 1 deg.

2026-10-12 first robot: two stance captures gave offsets of pitch 8.2 deg / 8.9 deg, roll 1.7 deg / 1.8 deg; compensating by 8.54 deg / 1.78 deg reduced residual error to -0.55 deg / -0.47 deg. Written quaternion: `[0.454164155, 0.544101455, 0.527409117, 0.468538313]` (least-squares fit across two captures; `imu_mount_fix.py 8.54 1.78` differs by <0.01 deg).

Future work will turn this into a button-triggered manual calibration tool (never auto-modifying, logging every calibration) -- see "Next Steps" in the bring-up log.
