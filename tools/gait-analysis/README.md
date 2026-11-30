# Gait analysis script (run on computer)

2026-10-13 night ~ 10-14 early morning script used to analyze "trembling while walking" and "scratching on the ground". All**Read only**: Only read the video file, not the duck.
How to use them to draw conclusions step by step, see [2026-10-13 Night flight record](../../docs/HD1910-20261013-night-power-loss-servo-D-and-foot-drag.md).

**Input**：On the motherboard [`duck_rec.py`](../radxa/onboard-analysis/duck_rec.py) Recorded 50 Hz JSONL (joint angles, target, IMU gravity and gyro, joystick commands, policy status). Copy it to your computer and run it again.
**Environment**: Python 3.10+, `numpy`, `scipy`; with `MJCF` The script of parameters is still needed `mujoco` and official `microduck_rl` In the repository `src/mjlab_microduck/robot/microduck/scene_backlash.xml`(for forward kinematics).
`foot_clear.py`, `toe_decomp.py`, `stance_*.py`, `roll_pitch_coupling.py` **Only count the frames where the "model takes over and pushes the joystick"**(`policy=walk` and the command speed is > 0.02 m/s), the frame of station HOME is used for self-test;`gait_quality.py` It is divided into three stages: "Standing HOME/Standing/Walking";`walk_transfer.py` Use all ≥3 seconds of continuous `policy=walk` segment. In the video, when robotd is restarted, these scripts will be broken there.`home_roll.py` Use "Keep HOME" (`policy=held`, no unloading) consecutive segments, each segment takes the last 150 frames.

| Script | What question to answer? | Usage |
|---|---|---|
| `gait_quality.py` | Walk without trembling or shaking: target jitter and >4 Hz ratio, tracking error and lag, body gyro RMS and main frequency, cadence | `python gait_quality.py Video.jsonl` |
| `walk_transfer.py` | Whether the servo can keep up: the amplitude ratio, lag, and coherence (Welch cross-spectrum) of each joint "target → actual" can be compared side by side with the simulation video | `python walk_transfer.py Name=Video.jsonl ...` |
| `foot_clear.py` | How high is the stepping foot off the ground: After the IMU is turned to the right position, the lowest point of the stepping foot is reduced to the lowest point of the ground foot; at the highest point, is the lowest point on the foot the toe or the heel; remove the "original intention of the model / the stepping leg keeps up / the ground leg does not collapse" | `python foot_clear.py MJCF Name=Video.jsonl[@Start wall[@End wall]] ...` |
| `toe_decomp.py` | Whether the toes point down or up at the highest point of the step, it is divided according to the joints and body pitch. | `python toe_decomp.py MJCF Name=Video.jsonl ...` |
| `stance_pitch.py` | How much does the body lean forward when standing on the floor? Where are the hips, knees, and ankles of the supporting leg actually located? Where do the models want them to be? | Same as above |
| `stance_height.py` | How high does the ground support leg support the fuselage, and how much does it collapse compared to the model? | Same as above |
| `home_roll.py` | What is the difference between the left and right directions of the two soles of the feet when standing on HOME, which joint is causing it, and which side of the torso is lower (relative to simulated HOME; the reading and the target are at the same zero point, and the zero deviation cannot be seen) | `python home_roll.py MJCF Name=Video.jsonl ...` |
| `roll_pitch_coupling.py` | Are roll and pitch tied together: tied in all frequency bands = the IMU is installed offset around the vertical axis; tied only near the cadence = the fuselage is really nodding. | `python roll_pitch_coupling.py Name=Video.jsonl ...` |

**Attention**:
- with `@` The writing method is as in the video `wall`(Unix time) intercept a section, used when parameters are changed in a video;
- `foot_clear.py` Wait to use the gravity direction of the IMU to turn the fuselage straight. If the IMU zero point is offset by 1°, the difference between the two feet in the calculation will be about 2 mm (the distance between the feet is about 98 mm). Press first [IMU Calibration](../radxa/onboard-analysis/README.md#imu-calibration-manual-process-tonight) Calibrate the zero point, and then compare the left and right; the "self-test" line on the HOME station should be within ±1 mm;
- Simulation videos can also be fed in directly (the fields are the same) for comparison.
