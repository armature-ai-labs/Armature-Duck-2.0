# Gait Analysis Scripts (Run on Host PC)

Read-only analysis scripts created overnight 2026-10-13 to 10-14 to diagnose "walking jitter" and "foot scuffing". All scripts are **read-only**: they only read log files and never connect to the robot.
For the step-by-step investigation and conclusions, see [2026-10-13 Night On-Robot Log](../../docs/HD1910-20261013-%E5%A4%9C-%E6%8E%89%E7%94%B5-%E8%88%B5%E6%9C%BAD%E4%B8%8E%E8%B9%AD%E5%9C%B0.md).

**Input**: 50 Hz JSONL logs recorded on the SBC by [`duck_rec.py`](../radxa/onboard-analysis/duck_rec.py) (joint angles, targets, IMU gravity and gyro, joystick commands, policy state). Copy to a PC before running.
**Environment**: Python 3.10+, `numpy`, `scipy`; scripts taking an `MJCF` argument also require `mujoco` and `src/mjlab_microduck/robot/microduck/scene_backlash.xml` from the official `microduck_rl` repository (for forward kinematics).
`foot_clear.py`, `toe_decomp.py`, `stance_*.py`, and `roll_pitch_coupling.py` **only analyze frames where the policy is active and the stick is pushed** (`policy=walk` and commanded speed > 0.02 m/s), using HOME-held frames for self-checks; `gait_quality.py` splits recordings into three regimes ("HOME held / in-place / walking"); `walk_transfer.py` uses all continuous `policy=walk` segments >= 3 s. If `robotd` restarted during a recording, these scripts split segments at the restart boundary. `home_roll.py` uses continuous "hold HOME" (`policy=held`, not limp) segments and takes the last 150 frames of each segment.

| Script | Question Answered | Usage |
|---|---|---|
| `gait_quality.py` | Is the walk jittery or swaying? Target jitter & >4 Hz energy share, tracking error & lag, body gyro RMS & dominant frequency, step frequency | `python gait_quality.py recording.jsonl` |
| `walk_transfer.py` | Can the servos keep up? Per-joint "target -> actual" gain, lag, and coherence (Welch cross-spectrum), comparable side-by-side with simulation logs | `python walk_transfer.py label=recording.jsonl ...` |
| `foot_clear.py` | How high does the swing foot clear the ground? After IMU leveling, swing-foot lowest point minus stance-foot lowest point; whether toe or heel is lowest at peak; breakdown into "policy intent / swing tracking / stance stiffness" | `python foot_clear.py MJCF label=recording.jsonl[@start_wall[@end_wall]] ...` |
| `toe_decomp.py` | At peak swing clearance, is the toe pitched down or up? Decomposed by joint and body pitch | `python toe_decomp.py MJCF label=recording.jsonl ...` |
| `stance_pitch.py` | How much does the body pitch forward during stance, and where are the stance hip, knee, and ankle vs. policy targets? | Same as above |
| `stance_height.py` | How high does the stance leg support the torso, and how much does it sag compared to target? | Same as above |
| `home_roll.py` | In HOME stance, how much do the two soles differ in roll, which joint causes it, and which edge is lower when the torso is leveled (relative to sim HOME; readings and targets share the same zero, so zero-offset errors do not show up here) | `python home_roll.py MJCF label=recording.jsonl ...` |
| `roll_pitch_coupling.py` | Are roll and pitch coupled? Coupled across all bands = IMU yaw misalignment; coupled only near step frequency = genuine torso pitching | `python roll_pitch_coupling.py label=recording.jsonl ...` |

**Notes**:
- The `@` syntax slices a time window using `wall` (Unix timestamp) in the recording, useful when parameters changed mid-recording.
- `foot_clear.py` and related scripts level the torso using the IMU gravity vector. A 1 deg IMU zero offset introduces ~2 mm of height difference between the two feet (foot spacing ~98 mm). Calibrate the IMU zero first following [IMU calibration](../radxa/onboard-analysis/README.md#imu-%E6%A0%A1%E5%87%86%E4%BB%8A%E6%99%9A%E6%89%8B%E5%8A%A8%E5%81%9A%E7%9A%84%E6%B5%81%E7%A8%8B) before comparing left vs. right; the HOME self-check line should be within +/-1 mm.
- Simulation logs can also be fed directly (identical schema) as a baseline reference.
