# Computer analysis script

Script used to locate the problem when the first computer went online on the night of 2026-10-12 (the recording service was updated on the night of 10-13). Walking gait analysis is run on the computer, see [`tools/gait-analysis/`](../../gait-analysis/). All**Read only**: Only subscribe to robotd status, read logs, and do not issue any control instructions (`webpad_probe.py` Exception, it only sends empty frames of "no button pressed, joystick returned to zero").
How to use them to find the root cause of "rushing as soon as you take over" step by step, see [2026-10-12 Night flight record](../../../docs/HD1910-20261012-night-IMU-calibration-and-first-steps.md).

The environment assumed by the script: R17 running kissqy on the motherboard (robotd socket `/run/robotd.sock`), the video is placed in `/home/duck/r17/rec/`, the script is placed in `/home/duck/tools/`.

## Record the data first

| File | Where to run | What to do |
|---|---|---|
| `duck_rec.py` | Motherboard | Subscribe to robotd `robot.subscribe`, 50 Hz. Remember the joint angle, target, joint speed, IMU, safety status, joystick command, policy status, and save it in JSONL.`python3 duck_rec.py seconds Output file`. Write additionally,**Write to disk once per second**;Remember a line when robotd restarts `rec_error` and reconnect yourself |
| `duck_health_log.py` | Motherboard | Count every 0.5 seconds `robotctl health --json`: Servo voltage, hottest servo, CPU temperature and frequency, WiFi and Bluetooth status, stored in CSV |
| `duck-rec.service` | Motherboard | Make the above two to start automatically at boot, run independently (not stop with robotd), and have a boot number in the file name. put in `/etc/systemd/system/`, `systemctl enable --now duck-rec` |
| `duck_journal.py`, `duck-journal.service` | Motherboard | Copy the system log of this startup to the card in real time and write to the disk every second (Armbian's log is in the memory and will be lost when the power is turned off). Skip the screen refresh during the IMU stabilization phase when robotd starts |

Users are written into the two service files. `duck` and `/home/duck/...` Path (card made by ourselves); the user of kissqy one-click mirroring is `radxa`, change to `/home/radxa/...`.

Video recording is about 3 MB/minute. The file name is `run-Date-Time-b Before the boot number 6 Bit.jsonl`: The motherboard does not have RTC, and the clock will be dialed back every time it is turned on.**Find files by boot number**(`cut -c1-6 /proc/sys/kernel/random/boot_id`). The disk is written every second. If there is a sudden power failure, at most the last 1 second will be lost. The scripts under the bad lines will be skipped.

## How to check if something goes wrong

| File | What question to answer? |
|---|---|
| `walk_now.py` | In the latest model takeover (policy=walk), the body tilt, angular velocity, deviation of the leg target from HOME, tracking error, and joystick commands |
| `walk_report.py` | I have pushed the joystick several times in the past N minutes. Each time, did the two legs take alternate steps (the swing amplitude of the left and right knee angle difference and the number of leg changes), but it did not fall down. |
| `failure_onset.py` | The turning point from stable to out of control: Before and after the leg target deviates from HOME for the first time by more than 15°, look at the tilt, gravity, angular velocity, and which joint reaches full capacity first frame by frame. |
| `imu_consistency.py` | Are the IMU gyroscope and gravity direction self-consistent (dg/dt = −ω×g). If the degree of agreement is close to 1, it means that the axial direction and the sign are correct; if it is close to −1 or other axis combinations are more consistent, it means that the matching is incorrect. |
| `vel_consistency.py` | Each joint: angle difference (real rotation speed) and speed ratio reported by robotd, check the sign and ratio of the speed |
| `imu_fault_ctx.py` | Every time the IMU is disconnected, what is the robot doing (stationary/returning to HOME/walking) and the voltage, used to distinguish poor contact, power supply drop, and drive timing |
| `webpad_probe.py` | Test the web controller path on the motherboard: how long does it take for the webpad to be cold-started, and whether padd can recognize the virtual controller? |
| `crash_scan.py` | The status switching timeline, joystick instructions, and safety status of the last few frames of each video segment; bring the health CSV of the same segment to view the voltage and temperature at the same time. Used to determine what was being done just before "the whole machine lost power" |
| `judge_block.py` | **Run on computer**. BNO085 gyro fusion on-machine stopping rules: Does the posture seen by the model have "the gyro says it has not turned, but the posture jumps more than 5°" when walking upright? It is divided into hard/soft/exempt according to the fusion judgment; HOME How different is the fusion compared to the chip when standing still? In chip mode, the number of transitions of the chip is given as the baseline. Only use the standard library. See you in context [10-15 records](../../../docs/HD1910-20261015-IMU-jitter-root-cause-and-gyro-fusion-hardware-test.md) §5.5 |
| `ab_blocks.py` | **Run on computer**. Several videos count the falls (`safety.fallen` rising edge (one jump back and forth within 3 s), rocker push time, number of stick drops per push minute, chip jump, body vibration; the two groups whose labels start with chip / gyro are summed to give the rate ratio, 95% interval and p value. It recognizes which mode is actually in the video. If the label is written incorrectly, an error will be reported. |

## IMU calibration (manual process tonight)

**Step 1: Direction Check**(First time installing IMU, disassembling and reinstalling it will be done later)

Hold the duck upright, tilt it forward, backward, left (the duck's own left), and right by about 20°, stop for 3 seconds in each direction, and then return to straight. Then:

```
python3 imu_tilt_check.py 120        # Recently 120 seconds, every 0.5 s One line, deviating from the starting point by more than 8° the mark ←
```

The four-segment readings should be "forward +", "forward − (back)", "right − (left)" and "right +", and the gyroscope rotation direction should also be aligned accordingly. There is a section where the symbols are reversed, which means the axis in the installation direction is mismatched.

**Step 2: Zero point calibration**(Do this after a hard fall, touching the IMU, and changing the cable)

During model training, the duck stands in the official HOME posture with its feet flat on the ground.**The fuselage is horizontal**(MJCF’s `STAND` Keyframe, the body quaternion is the unit quaternion, the IMU reads 0°). Therefore, the HOME and IMU of the real machine station should also read close to 0°; the difference is how much the IMU module is installed crookedly. It doesn't matter if the knee collapses a little, the calculation below is based on the real joint angle.

1. Place the duck on the ground, press Start to stand at HOME, take your hands away, and stay still for 3 seconds;
2. Mainboard:`python3 capture_home.py home-capture.json`(Take the average joint angle and gravity of the last 100 frames);
3. Copy JSON until mujoco and official are installed `microduck_rl` On the computer:
   `python sim_home_tilt.py <microduck_rl>/src/mjlab_microduck/robot/microduck/scene_backlash.xml home-capture.json`
   Output "how much the fuselage should tilt forward according to the real machine joint angle" and "IMU installation deviation (actual measurement − should be)";
4. `python imu_mount_fix.py <Forward deviation> <Right deviation> <Quaternion currently installed w x y z>` Calculate the new installation quaternion;
5. duck**Relief**Later, backup `/etc/robot/feetech-ft5/hd1910-calibration.toml`, put `["imu_mounts"."bno08x"]` Down `"quat"` Replace with new value,`sudo systemctl restart robotd`;
6. Stand HOME again and repeat 2 to 3. The deviation should be within 1°.

2026-10-12 First station: The calculated deviations of the two stances are 8.2° / 8.9° for forward tilt and 1.7° / 1.8° for right tilt. After adding 8.54° / 1.78°, the remaining deviation after re-measurement is −0.55° / −0.47°. The quaternion written in is `[0.454164155, 0.544101455, 0.527409117, 0.468538313]`(At that time, two sets of data were used for least squares,`imu_mount_fix.py 8.54 1.78` The calculated value is within 0.01°).

In the future, this set will be made into a push-button manual calibration tool (no automatic changes, and a log will be recorded for each calibration). See the "Next Step" of the computer record.
