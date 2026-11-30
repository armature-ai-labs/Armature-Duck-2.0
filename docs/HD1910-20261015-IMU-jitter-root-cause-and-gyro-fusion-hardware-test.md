# 2026-10-15 · The root cause of "falling after taking two or three steps": BNO085 jumps randomly; the gyro can be stabilized after being integrated into the machine

**Machine**: The first one, a new card (kissqy V167 / control.43 + our forked I²C IMU), the BNO085 module is glued in the body, connected to the mainboard I2C4 (0x4B); the servo is all default (P = 5, D = 0, torque limit 1000, no parameter file); combined with Walk model action scaling 0.9, head filtering 0.5, leg filter 0.7; full silicone sole; whole duck with battery **806 g**(820 g for kissqy training).
**Previous Affair**: After the problem of the crooked IMU installation was fixed on the night of 10-12, the duck could stand and take steps. However, from 10-12 to 10-14, it always fell down after pushing the joystick for two or three steps. In the meantime, I tried changing the soles of my feet, adjusting the servo D, adjusting the filtering and scaling, and doing the simulation, but nothing worked (see [10-13 nights](HD1910-20261013-night-power-loss-servo-D-and-foot-drag.md), [10-14 daytime](HD1910-20261014-daytime-simulation-diagnosis-and-relaxed-parameters.md)).

**One sentence conclusion**:
1. **root cause**：BNO085 chip**Calculating attitude**(Game rotation vector) When walking (the starting point of the attack is about half before and after landing), it will jump 20 to 60° in 20 ms. At the same time, the chip's gyroscope says that the body is almost not turning. The direction of gravity seen by the model jumps, which is equivalent to being suddenly told "you are falling". As soon as it is corrected, it actually falls. The chip gyroscope itself is fine.
2. **Solved**(Pure software, no sensor changes): robotd uses the chip's gyroscope to integrate the posture by itself. Compare the postures of each chip. If the difference is small, follow slowly. If the difference is too much, you will not believe it. Configuration items `[trunk_imu] bno08x_fusion = "gyro"`.
3. **Computer test result**(10-15 nights, actual measurement):
   - Original mode (`chip`): Stand upright for 62 seconds in walk mode (including pushing the rocker for 9 seconds), and fall 3 times;
   - New mode (`gyro`): Standing upright for 634 s in walk mode (60 s of which are spent pushing the rocker, and the rest while standing and stepping), without falling once while pushing the rocker, and only falling once in the whole process (between two push sticks);
   - During the same period of time, the chip still jumped 745 times, and the model did not jump along with it. There is only one attitude seen by the model that exceeds 5° (7.2°). This is because the IMU data stopped for about 0.1 s and caught up in one frame when it recovered. It is not a fusion jump (§5.4).

   The user’s judgment at the scene was that “the chip fell like crazy, but the gyro basically didn’t fall and was very stable.”**Decided not to do rotation comparison and use gyro directly**. So here**No**Complete A/B statistics, only the above two videos and live observations.
4. **Not solved yet**: The steering is very weak (turning in place is only about a quarter of the command); at 19:31, the board restarted once (the phenomenon is the same as 10-13, there is no shutdown process; it is not determined whether it is a power outage or a crash); the fusion threshold has not been redefined using tonight's 100 Hz data.

| | Current status |
|---|---|
| Gyro Fusion (`gyro` mode) | In use on our duck. The build at that time came from `hd1910-v167-gyro-fusion` branch, the default is still `chip`, you have to cut it yourself |
| Official A/B statistics | Not done (user decides on site) |
| Raw 100 Hz log | A file, about 37 MB (about 13 MB in the shadow stage), no lines lost; only used to check the stop rules a few times, the threshold has not been reset yet |
| Turn | Weak, see §6.1 for the reason, not adjusted yet |
| Restart the whole machine | It happened again tonight, the cause is undetermined, wait for the 10 A power supply comparison |

---

## 0. List of questions

| # | Question | Conclusion | Evidence | See details |
|---|---|---|---|---|
| 1 | Why do I fall after taking two or three steps? | BNO085 The posture calculated by myself jumps randomly when landing, and the model is misled. | Actual measurement (video, about 600,000 frames) | §3 |
| 2 | The group of friends who have passed the test use the same servo, model, and parameters. Why can’t we? | Looking at the differences one by one, the IMU chip is the biggest one. | Group chat + actual test | §2 |
| 3 | How to fix | Use the chip's gyroscope to integrate the attitude by yourself. The chip attitude is only used to slowly correct it. | Code + Playback + Computer | §4, §5 |
| 4 | Will repairing it help? | Yes: push the joystick from "Push for 9 seconds and fall twice" to "Push for 60 seconds without falling once" | Actual measurement (two videos, no comparison in turns) | §5 |
| 5 | Why does the ruler for judging jumps give false alarms when falling? | The gyroscope in the video is past the three-point median, one frame later, and the extrapolation difference is 5° when it rotates faster. | Actual measurement + review | §5.5 |
| 6 | Why is the steering weak? | The joint only follows about half of the target and the foot cannot be lifted; it has nothing to do with the IMU. | Actual measurement | §6.1 |
| 7 | Restart the whole machine | Not sure | Black box log | §6.2 |

---

## 1. Phenomenon: Falling after taking two or three steps (10-12 ~ 10-14)

- The model is stable when taking over and standing; when you push the joystick, it will fall forward or sideways after taking two or three steps.
- I have changed to four types of soles: tape, TPU, rubber, and silicone: the more they grip the ground, the easier they are to fall. When the tape and TPU were used, they were actually slipping and did not really move; the problem was fully exposed after the silicone stopped slipping.
- The harder the servo is (the larger the D), the easier it is to fall.
- 10-14 We once thought it was "the knees only swung 1/3 and the servo couldn't keep up" and planned to retrain the model.

## 2. Troubleshooting policy

### 2.1 Discuss the differences point by point with experienced people

Someone in the group is using it**The same HD-1910 servo, the same kissqy model**Passed. We asked him about the servo parameters, and the answer was "P5 D0, others are default", which is the state of V167 without a parameter file. So there is no problem with the servo and the model itself. The problem lies in the difference between us and him. Let’s list the differences, one by one:

| Difference | How to arrange | Result |
|---|---|---|
| Servo parameters | Change it to the same as him: no parameter file (P5 / D0 / 1000), scale 0.9, head 0.5, legs 0.7 | This is the set tonight, chip mode still works |
| Weight | Weighing whole duck | 806 g, 820 g for training, 1.7% difference, excluded |
| **IMU chip** | We are BNO085; kissqy’s one-click mirroring only recognizes his bus IMU small board (ST’s LSM6DSV16X).**Inference**People who run through are using ST chips (I haven’t asked in person) | **Prime Suspect, see §3** |
| Power supply | 10 A adjustable power supply 10-16 to | Not scheduled yet |
| soles of feet | I didn’t ask what material his was made of. | Not scheduled yet |
| Machinery | — | Not scheduled yet |

### 2.2 First find “physically impossible” data, then adjust parameters

From 10-12 to 10-14, we adjusted a lot of parameters, but every time it was "it seems a little better, but it seems not". 10-15 Changed the approach: do not adjust parameters, check sensor data first**Are you compatible with yourself?**.

The criterion is very simple: the IMU provides attitude (gravity direction) and gyro (angular velocity) at the same time. Use the gyroscope of this frame to push the gravity direction of the previous frame forward for 20 ms, which should be similar to the gravity direction of this frame (`dg/dt = −ω × g`). If the difference is more than 5°, it means "the top says it doesn't spin very much, but its posture jumps." It's physically impossible, and someone must be lying.

### 2.3 The detours we have taken (corrected record)

- **"IMU is 54 / 64 ms later than joint" is a miscalculation**(Night 10-14): Wrong axes used in MJCF, withdrawn.
- **"Silicone soles can cause stumbling" is wrong**(Night 10-14): User corrected. The tape and TPU actually slip. After the silicone stops slipping, what is exposed is the IMU jumping around (the impact is harder).
- **"The servo is not working and needs to be retrained." Take it back**(10-15): The user pointed out that "many people have used his to get it through", and there is no problem with the servo and the model itself. "Knees only swing halfway" does exist (see §6.1), but it is not the main reason for "falling after taking only two or three steps".

## 3. Analysis: BNO085’s self-calculating posture jumps around when landing.

### 3.1 results (10-15 am, video recording of old and new cards, about 600,000 frames, 50 Hz)

- **The chip posture jumps in sections when walking.**: The tilt jumps from 20 to 60° in 20 ms. At the same time, the gyro only rotates 1 to 2°. About half of the 53 seizures started within 60 ms before and after changing feet.
- **The proportion of random jumping is related to the hardness of the soles of the feet and the servo.**(In the frame of pushing the joystick to walk):

  | Condition | Randomly jumping frame ratio |
  |---|---|
  | Tape feet | 1.9% |
  | Silicone, P3/D0 | 4.9% |
  | Rubber | 8.8% |
  | Silicone, P5/D4 | 23.2% |
  | Silicone, P5 / D0 (new card late 10-15, chip mode) | 31.7% (only 546 frames, small sample) |
  | HOME stand still | 0.05% |

- **First attack at a median of 1.8 s after starting**, which is exactly "take two or three steps".
- **Suitable for falling**: Approximately 80% of falls occur while walking, with random jumping within 1.5 s before the fall. 10-15 Night chip mode has 3 falls, all within 1.5 s before the 3 falls. There is no baseline for this one (jumping when pushing the joystick already accounts for 30%, and it is common even if you take 1.5 s at random), it is only for reference; the next one and §5.4 are more important.
- **The extent to which the policy is misguided**: Within 0.6 s of the attack, the gravity direction seen by the model deviates from the gyro integral, with a median maximum value of 31° (90% quantile 62°) in the segment; the walking comparison without attack is only 0.8°.

### 3.2 What is excluded

| Doubt | How to arrange | Conclusion |
|---|---|---|
| I²C read bad | For those skipped frames, the original quaternion value (Q14) is of normal length (median 16384) | It’s not a bad read, it’s caused by the chip itself. |
| The top is also untrustworthy | The angular velocity of the gyro and the quaternion derivative are related axis-by-axis by 0.97~0.99, and the ratio is 1.00~1.06; the forward kinematics of the leg is on the side of the gyro | Top is credible |
| Misaligned installation, coordinate system, and units | Tilt test: forward and backward tilt only changes in pitch, left and right tilt only changes in roll, and the yaw installation error is about −1.7° ± 2°. | No problem |
| Module loose | The user confirms that the glue is firmly adhered and does not move at all. | Not loose |
| Caused by linear acceleration | The correlation between deviation and linear acceleration is about 0 | Can’t explain |

### 3.3 Mechanism (speculation)

The chip uses an accelerometer internally to correct tilt. The impact of the foot landing was very hard, the accelerometer readings were messed up for a few milliseconds, and the chip's fusion algorithm pulled the posture away. The more grip the foot has on the ground and the harder the servo, the greater the impact and the more random jumps, which is consistent with the table in §3.1. We can't see what's going on inside the chip.**This is speculation**, but the practice does not rely on it: as long as the top is trustworthy, you don’t have to believe in the posture of the chip.

## 4. Solution: use the chip's gyroscope in robotd to integrate the posture by itself

### 4.1 Why only change the software?

The user requires that the sensor not be changed, but only the software. Also note the alternatives: If you want to compare with the ST chip, you can connect another LSM6DSV16X module to the torso (fork supports `source = "lsm6dsv16x"`, haven’t used it on a real machine yet). The LSM6DSV16X on the official HAT D1 version is on J5 (I2C3). The HAT is installed in the head and can only be used as a head IMU and cannot replace the trunk IMU; our BNO085 is connected to I2C4.

### 4.2 Algorithm (minimal version after review)

The implementation at that time is documented in `hd1910-v167-gyro-fusion` of `robotd-design.md` §2.6. The process is as follows.

- The chip reports a gyro every 10 ms, and robotd uses it to integrate its own posture;
- Every time the chip reports an attitude, it compares the inclination difference θ between the two attitudes:
  - **θ < 6°**: Trust the chip and follow it slowly with a time constant of 0.66 s;
  - **θ ≥ 6°**: If you don’t believe in the chip, this time it’s supported by a gyroscope;
  - **Continuous disbelief 0.5 s**: The chip itself is stable and the body is still (for example, lying down after falling) → Align to the chip in one step; still moving → Pull toward the chip at a speed of no more than 5° per second, and it will not jump suddenly;
- Just tilt, there is no threshold for heading;
- The time always uses the report serial number × 10 ms, and does not use the host time (the host reads a series of backlogged reports at a time, and there is still 10 ms between them);
- After the gyro is out of gear (the serial number jumps too much, or the host time interval is more than 100 ms), wait for the chip to be stable for 0.5 s before aligning in one step.

### 4.3 How to ensure that nothing happens?

- **Default `chip`**: Nothing will be changed after installation. The posture sent to the model is no different from the previous field (with random package differential testing to pin it). The fusion only runs and diagnoses in the background. This is called**Shadow Mode**.
- **`gyro` Cut it yourself**, use the command in section 4.4 of IMU-MODULE.md (kisqy’s own on the board `configure.py` write,**Don’t use nano or sed to add it manually**: If two rows of keys with the same name are written in the same section, all versions of robotd will not work).
- **Fusion internal error**: panic is caught, fusion is turned off (`disabled`), automatically returns to the chip sending posture.
- **Original log**: `bno08x_raw_log` Write each report of the chip into CSV, with a maximum limit of 64 MB. If the writing disk cannot keep up, the row count will be lost and the IMU will not be slowed down.
- **Stop rule**: There is a rule of "return the chip if you see anything" at every step of the computer (§5.5).
- **Withdraw**: Installation script automatically backs up,`rollback <Backup directory>` A command to go back to before installation.

### 4.4 Process (Every step should be planned and reviewed before taking action)

1. **Plan**: First, only the solution is proposed, using the Python reference implementation of 50 Hz video offline playback, and comparing several thresholds and chasing methods. Playback of an early prototype (threshold 4°): the divergence segment jumps dropped from 72 times to 0, and the median difference between stationary and chip was 0.08°.
2. **Plan review**: Independent review cut to the smallest version, see §4.2. The minimal version was played back on the same batch of videos: 0 steps while walking upright (4 times after falling to the ground), the median difference between HOME standing still and the chip was 0.011°.
3. **Implementation**: Rust pure core + access to BNO08x reading + configuration items + diagnostics + raw logs + installation scripts to retain new keys + documentation, 10 commits.
4. **Two rounds of code review**, two things that must be changed:
   - Running sed twice to write keys will produce duplicate keys. All versions of robotd will exit in the first step of startup → change to use `configure.py` Write and execute several times, the result is the same;
   - The 4 "steps" in the replay are all after falling to the ground → the stop rule only counts the frames of walking upright.
5. **Test**: Rust 673 passed / 17 failed, the failure list is exactly the same as the unmodified baseline; fake board installation test 73/73; 4 video playback tests, Rust and Python are equal one by one.

## 5. Boarding (10-15 nights)

### 5.1 Preparation

Read-only bottom-up → Backup (package on board, pull back to computer to check sha) → Upload 9 files, check sha one by one → Install the script first `check` Again `install`. The first time I ran this version of the installation script on a real board, it passed. Check: robotd startup log `bno08x_fusion="chip"`, count `mode=chip`, `disabled=false`.

### 5.2 chip shadow: standing still, leaning, walking

| | Result |
|---|---|
| Walk upright | 3382 frames (68 s; excluding 5.7 s with an inclination angle >30°, the timing is 62 s), push the joystick for 9 s, and fall 3 times |
| That side of the chip (as seen by the model) >5° jump | 330 times, maximum 65°; 31.7% of frames when the joystick is pushed |
| The path to shadow fusion | 0 times (calculated according to aligned caliber, see §5.5) |
| Fusion decision (upright walking frame) | Accept 2860, Reject 533, Chase 1 |
| Stationary, fusion and chip tilt difference | The median of all stationary frames is 0.009°, P90 0.031°; the median of the worst 10 s window is 0.043°, P90 0.271° |
| Gyro neutral, aligned after break | 0 times, so the conservative rule of "host time > 100 ms is regarded as a gap" does not need to be changed. |

### 5.3 gyro standing and leaning

Cut `gyro` Post-quiet 455 s (46 10 s windows): Worst window, median fusion-to-chip tilt difference 0.026°, P90 0.096° (stop rule 0.5°/1°); not a single rejection, alignment, or error. Tilt test: When leaning back, the attitude change is 16.7°, the gyro integration is 16.7°, and the return to normal is −18.0° versus −17.7°.

### 5.4 gyro walking

| | chip (shadow segment) | gyro |
|---|---|---|
| Upright time in walk mode | 62 s | 634 s (except pushing the joystick, standing and stepping) |
| Joystick push time | 9 s | 60 s (push forward 13 times, sometimes push at an angle, 1 to 8 s each time) |
| Fall | 3 times (2 times by pushing the joystick) | 1 time (not when putting) |
| >5° jump on that side of the chip | 330 times (this is what the model sees) | 745 times, all blocked by fusion |
| >5° jump seen by the model | 330 times | 1 time (7.2°): The IMU data stopped for about 0.1 s (the gyro and attitude were not updated for 3 to 4 consecutive frames), and caught up with one frame during recovery; the previous and later fusion judgments were all accepted, not a fusion jump, which is related to the known "IMU expired frame" |
| Fusion decision (upright walking frame) | — | Accept 29484, Reject 2228, Chase 13, Alignment and Error 0 |

In terms of putting time, the chip falls about 14 times per minute, and the gyro is 0. The two sections are not done in turn, and the chip section is also very short.**This is not the conclusion of A/B**(`ab_blocks.py` It will calculate p = 0.016, but its premise is that the two paragraphs are comparable, which is not true here and is not an appropriate conclusion). The user saw it on site and decided not to compare but to use gyro directly.

### 5.5 Stop Rule: The jump ruler will give false alarms when falling

**Phenomenon**:chip In the shadow section, based on the original caliber, the fusion path exceeded 5° 5 times: 4 times within 0.5 s before falling, and 1 time when the push rod just stopped and the fuselage shook violently. The release road simulation in gyro mode (the release value is also above the median value, equipped with this frame gyro, and delayed alignment) is 0 times, but the maximum is 3.75°, which is only 1.25° away from 5°, and it is all about falling. It turns out that the "chip is returned once" rule may be triggered by the fall itself at any time.

**Reason**(Independent review): in the video `imu.gyro` Passed the three-point median, one frame later than actual;`imu.fusion.fused` Didn’t pass the median. If the angular velocity of one frame later is used to extrapolate the posture without delay, the body will rotate quickly (130~640° per second when falling), which will result in a 5° difference. Five times all occurred in the fusion "rejected" frame. This kind of frame fusion only performs integration, and it is impossible to jump in whole steps; the angle between the two frames of the fused quaternion is consistent with the integral of the 100 Hz original gyroscope (within one reported alignment). The extrapolation uses the next frame's gyroscope instead, which is 0 times.

**Changed rules**(reviewed):
- Look at the fusion judgment of ±2 frames before and after each jump:
  - Yes `realign_long`, `realign_gap`, `fallback` or `follow`(These are the only four types of fusion that can jump in full steps) → **Return after 1 time**, not subject to any exemption;
  - only `accepted`, `rejected`, `slew` → Within 1 s before the fall, or if the tilt in the previous frame has been ≥30°, it will not be counted; for the remaining ≥3 times in each segment, write down 1 to 2 times and review them one by one.
- If the IMU reads the card for a while (a few frames are not updated, and one frame catches up during recovery), it will also be regarded as a soft step. This is the case when the gyro walks; if the block is long, it may be enough to make up for 3 times, and then check one by one to see if there is any lag.
- Criterion script:[`tools/radxa/onboard-analysis/judge_block.py`](../tools/radxa/onboard-analysis/judge_block.py); The number of falls in segments, counting the number of falls per minute:[`ab_blocks.py`](../tools/radxa/onboard-analysis/ab_blocks.py).

## 6. Not yet resolved

### 6.1 Weak steering: the joint only follows half of the way (it is inferred that it has nothing to do with the IMU)

| Action | given speed | Actual speed |
|---|---|---|
| Turn right in place | 58°/s | 15°/s |
| Turn left | 84°/s | 19°/s |
| Walk and turn (3 paragraphs) | 61～79°/s | −4～11°/s, once reversed |
| Backward with rotation (1.2 s) | −79°/s | −43°/s (small sample) |

The ratio between the target given by the model and the actual steering of the servo (the ratio of the standard deviation of the joint angles, only the upright frame where the rocker is non-zero): hip yaw 57~95%, hip roll 31~56%, knee 48~55%, hip pitch 45~67%. The legs are only halfway out, and the feet cannot be lifted up or turned around in the air; the silicone feet are firmly gripped and cannot be twisted even if they are placed on the ground (**Speculation**). It is inferred that this is the "knee swing only half way" mentioned before, which was covered up by the IMU jumping around. The steering was only tested in gyro mode and after restarting, but not in chip mode. According to the code, the angular velocity used for steering is the original value of the chip gyro in both modes, so**Inference**Has nothing to do with this change.

The next step is to change only one thing at a time: first ask the friends who have run through whether the steering is working well and what material the soles of the feet are made of; then try the action scaling 0.9 → 1.0; try the servo P 5 → 6, 7 again; and compare after the 10 A power supply is reached.

### 6.2 Restart the whole machine (19:31:42)

The duck is standing still in walk mode, the log is suddenly cut off, there is no shutdown process, and there is a string of null bytes at the end of the video file, indicating a power outage or crash. The battery at the moment was 7.59 V, the CPU was at 78°C, and the WiFi was normal. follow [10-13 nights](HD1910-20261013-night-power-loss-servo-D-and-foot-drag.md)"Complete machine restart" is the same category. robotd is an ordinary process. If it crashes, it will only restart itself and will not restart the entire board, so**Inference**It has nothing to do with this change. But at that time, the original log was continuously writing to the card and the CPU was 78°C. These two points were different from 10-13 and cannot be ruled out. The reason is not determined yet, so I got a 10 A power supply for comparison.

### 6.3 Others

- The thresholds 6°, 5°/s, and 0.5 s are all the initial values ​​set for 50 Hz recording. I recorded the 100 Hz original log tonight and haven’t used it to reset it yet. I haven’t checked the actual sequence of the gyroscope and attitude in the same package (whether to compensate in advance).
- LSM6DSV16X has never been used on a real machine.
- `gyro` It is not the default value yet, you have to change it yourself.

## 7. Follow the instructions (using BNO085 module)

1. Press[Getting Started Guide to Replica Images](../software/image/flashing-and-first-use.md)Wiring and confirming IMU orientation. To reproduce the experiments in this article, you need to use the current `hd1910-v167-gyro-fusion` Build.
2. First in the default `chip` Get off the station, walk, video ([`duck_rec.py`](../tools/radxa/onboard-analysis/duck_rec.py)), use `judge_block.py` See how much the chip jumps along the way.
3. Use the command in Section 4.4 to cut `gyro`, `reconnect`(Be able to release the force and hold on), stand still for 5 minutes and look at θ, and then walk.
4. Look at the count before and after each paragraph (command in Section 4.4), and judge whether to return according to the rules of §5.5 `chip`.

## 8. Key points for future generations of humans and AI

- **First check whether the data is correct, and then adjust the parameters.** The most critical step this time is to use "the attitude pushed by the gyroscope vs. the attitude given by the chip" to find a physically impossible jump. The previous three days of parameter adjustment were spent competing with a deceived model.
- **Discuss the differences point by point with people who have run through it.** Others can use the same servo, model, and parameters, but the problem lies in the difference.
- **Shadow mode goes first**: The new algorithm will only be used for running and will not be released. Use real machine data to confirm that there is no problem before switching.
- **Judgments can also be deceptive**: The ruler for judging jumps must be aligned with the delay of the data (the gyroscope in the video has passed the three-point median and is one frame late).
- **Record correction**: Wrong conclusions ("IMU is 54 ms late", "silicone tripper", "servo is not working and needs to be retrained") are kept in the correction record, do not delete them.

## 9. Data and scripts

- Video, original log, count: debugging computer private directory `Radxa-Zero3W/debug log/Gyro fusion on board-20261015/`(Not uploaded as a public attachment).
- Script:[`tools/radxa/onboard-analysis/`](../tools/radxa/onboard-analysis/) of `judge_block.py`, `ab_blocks.py`.
- The historical implementation branch is `hd1910-v167-gyro-fusion`, recorded in this branch `trunk-imu-i2c.zh-CN.md`. See the public entrance[Getting Started Guide to Replica Images](../software/image/flashing-and-first-use.md).
