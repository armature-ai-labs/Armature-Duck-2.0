# 2026-10-11: Use your own runner to run kissqy’s walk model

**one sentence**：The HD1910 walking model that comes with kissqy repository is placed on our duck**Able to move legs**, provided that it is placed on the ground and does not support the body with hands. The reasons for stopping several times that night and unloading all the strength were due to our own operating system and hardware conditions (protection threshold, power supply margin, motherboard overheating and frequency reduction), not his model. After excluding the rhythm, power supply, direction, and servo parameters one by one, we still have not walked out of the continuous gait, so**Decided to use his Rust runner instead**, the IMU continues to use off-the-shelf modules to connect to the mainboard I²C, see Section 9.

This document is written for both humans and AI: "Why" is written on each conclusion, and the numbers can be found in the record file.

---

## 1. Why not just install his whole set?

kissqy’s deployment package (R17 upgrade package, robotd v1.0.146) is**An upgrade stacked on the official Microduck 0.15.1 system**, and only recognizes one hardware configuration:

| His program requirements | The state of our station at that time |
|---|---|
| Install official 0.15.1 on the card first, then install R17 | The card has its own Armbian image + servo-web + Python runner, and there is no official running program. |
| IMU hangs on**Servo bus**Up, ID 200, read address 0 and up 5 bytes must be `06 00 00 00 F2` | IMU Yes **BNO085, connected to the motherboard I²C**(`/dev/i2c-4`, address 0x4B) |
| If the IMU cannot be read, no force will be applied to the servo (`Feetech torque-on requires a fresh converged IMU`) | — |
| The first installation writes the calibration of his prototype and marks it as calibrated. | Each unit has different assembly and must be relabeled. |

In his code**No path to I²C IMU**, so BNO085 has no IMU for his program. Our own imu_to_dxl board (scheme A) identity byte is `0.2 / 0x4D44`, just change it to the value he wants. `protocol.h` Three macros, but the small board has not been connected to the real bus.

**So what we did that night**: Use his model, and use our 10-04 Luwu running program to run the program (`tools/servo-web/run_luwu_trial.py`), added one `kissqy_walk` Configuration. The observation (61 dimensions), joint sequence, and stance HOME are all consistent with his deployment contract and have been verified item by item.

The overall policy of the two sets of IMUs is shown in [Feetech Adaptation Architecture](../software/feetech-adaptation-architecture.md): A bus small board, B BNO085 directly connected to the main board, choose one of the two configurations.

## 2. Model

- File:`Microduck-kissqy/microduck-hd1910/firmware/policies/walk/policy.onnx`, SHA-256 `1cbf8730eadd75a5704332c9f3c10f60bfa9412135b907831c9dbd731ce1795f`
- Mission `Mjlab-VelStand-Rough-Backlash-MicroDuck`(Walking + Zero Speed Standing + Down Recovery Combined), 9600 rounds, official microduck_rl `8d0db749`
- Input 61, output 14, 50 Hz; training command range advance ±0.4 m/s; training BAM actuator `kp_fw = 5`
- In his bag `deployment_verified: false`;README has actual video

## 3. Operating parameters: What does each one do and why are there two sets?

The model outputs 14 numbers every 20 ms: each joint**How many arcs should you turn based on the standing posture?**. Several processes can be added before sending to the servo:

| Parameters | Function (vernacular) | During training | kissqy runtime | Our switch |
|---|---|---|---|---|
| Action scaling | The output is multiplied by the coefficient before sending; 0.9 = 10% discount on the action | 1.0 | 0.9 | default 0.9;`--training-mapping` Use 1.0 |
| Target filtering (head 0.5 / legs 0.7) | The new target only takes 70%, and 30% is used from the previous frame; smoother, but half a beat slower | No addition | Add | added by default;`--training-mapping` No addition |
| Voltage compensation 7.4/V | The higher the voltage, the more powerful the servo will be, so the action will be scaled down; at 8.0 V, it is about ×0.93 | Don’t do it | do | Do it by default;`--training-mapping` Don’t do it |
| Gain P/D | Servo "hardness", write SRAM address 50/51, restore to original value 32/40 after completion | P5 | P5 / D20 | Default P5/D20;`--kp N` Change to P (5–16) |

**Why are there two sets?**: kissqy’s R17 description states that 0.9 / 0.5 / 0.7 is him**Copy the default values of the official duck running program**(Officially adjusted for the Dynamixel servo), the actual value of this model is 1 / 1 / 1 during training. Both sets are worth trying, the actual results will prevail.

We implement what his running end (R17 robotd) does every frame:

```
Target = HOME + Zoom × Raw output × (7.4 / Average voltage of servo)
Target = α × Target + (1−α) × Previous frame target      # α: Head 0.5, Legs 0.7; The first frame is not filtered
”Previous frame action” in next frame observation’= Raw output (unscaled, unfiltered)
Write servo: address 42 Starting 6 Byte [Low position, High position, 0, 0, 0, 0], It is the same as his writing method byte by byte.
```

In addition, he added an insurance policy that he did not have: the target was limited to the joint range during training (such as hip roll ±22°), and it was not triggered even once that night.

## 4. Passing by that night

Prerequisite: Adjustable power supply, the duck is in the "standing" posture on the web page, and the torque is on; before each run, the program will check that the 14 joints are within 12° of the standing posture.

| # | Method | vx (m/s) | P | Starting voltage | Result | Phenomenon and Cause |
|---|---|---|---|---|---|---|
| 1 | Read only | 0 | — | 7.1 V | Complete | Do not write the servo. Period 20 ms, tilt < 4.3°, IMU direction correct |
| 2 | Hand rest | 0 | 5 | 7.2 V | Completed, normal return to site | Change the position once within 0.5 s and then stay still.**Speed 0 = Stand still, normal** |
| 3 | Hand rest | 0.05 | 5 | 7.1 V | Completed, normal return to site | Same as above, just change the posture |
| 4 | Hand rest | 0.15 | 5 | 7.1 V | Stop at frame 2, unload the whole body | No. 20 reads 4.0 V. I only remembered this one, the reason is unknown |
| 5 | Hand rest | 0.15 | 5 | 7.2 V | 10 seconds to finish running, release force at the end | The right knee is bent 13° and the right ankle is 9° and does not move; when returning to the station, P5 sank more than 1° and was judged to have "failed to maintain" and was forced to unload. |
| 6 | **No support on the ground** | 0.15 | 5 | 7.1 V | 0.46 s stop, release all force from the whole body | **Within 0.4 s, the two legs begin to alternately flex and extend.**; The voltage of 14 cells dropped to 6.5–6.6 V together, lower than the 6.6 V protection line; after stopping, it remained in place and was rejected due to voltage, so it relieved the force |
| 7 | No support on the ground | 0.15 | 5 | **7.7 V**(turn up power) | **After 10 seconds of running, return to the station is normal.** | Swinging back and forth in the first 3 seconds (the user described it as "shaking a few times like polio"), then squatting still; minimum 7.6 V |
| 8 | No support on the ground | 0.15 | **10** | 7.7 V | 0.24 s stop, release all force from the whole body | The current readings add up to about 26 A, and the voltage drops to 5.4–5.8 V; the duck is still moving after stopping, and the deviation exceeds 1°. It is judged that it has not been maintained, so the force is removed. |
| 9 | No support on the ground, just follow the training | 0.15 | 5 | 7.7 V | 0.28 s stop,**Stay where you are**(The modified protection takes effect) | No filtering, the first movement is loud and violent, the voltage of 14 cells drops to 4.6–5.2 V together. |
| 10 | Same as above + **Soft start 1 s** | 0.15 | 5 | 7.7 V | After 10 seconds of running, return to the station is normal. | Minimum 7.5 V, soft start suppresses the starting current; the right knee basically does not move after bending 14°.**Control period midpoint 25 ms**(Mainboard overheating and frequency reduction, see below) |
| 11 | Same as above + joint speed is one frame later, web service has stopped | 0.15 | 5 | 7.6 V | 2.3 s stop, stay in place | The period returns to exactly 20 ms. After enough movement, the current readings add up to about 26 A, and the voltage drops to 4.6–5.5 V. |
| 12 | — | — | — | — | Rejected startup twice, no movement | Stop in half squat with left knee 12.7° from stance, above the 12° threshold. Use new tools `stand_home.py` Slowly return to standing position (error ≤ 0.9°) |
| 13 | No support on the ground, his operating parameters + soft start + speed one frame later | 0.15 | 5 | 7.7 V | After 10 seconds of running, return to the station is normal. | **Best conditions of the night**: Period 20.2 ms, CPU 1.8 GHz, 7.6 V minimum. Still half squatting after changing position (right knee 12.8°, left knee 6°), no continuous gait |

Record file on the motherboard `/home/duck/policy-trial/kissqy-trial-*.json`, each frame has observations, raw output, targets, and the position/voltage/current of 14 servos. The current is the self-reported reading of the servo. The sum does not equal the actual output of the power supply. We can only look at the relative magnitude.

## 5. Understand (why this happens)

1. **The walking policy cannot be determined by holding the body with the hand.** There is no "beat" in the input of this model. The steps rely on body shaking and weight shift, which are then brought out by IMU and joint feedback. The fuselage is supported, the body does not sway, and the output quickly converges to a static posture. This is the case for the 2nd to 5th times; as soon as you let go of the 6th time, the alternation starts within 0.4 s.**The walking test model should be placed on the ground with only hands to protect it.**
2. **"The force is released as soon as it moves" is caused by the protection of our running machine.**
   - The low-voltage protection line 6.6 V is set for small movements of the platform; when walking, the current is large, and the 7.4 V power supply is triggered when the servo end drops to 6.5 V.
   - After keeping in place, you need to check that the position deviation is ≤ 1°, but the duck that is moving or sinking in P5 cannot do it, so it walks to the whole body to relieve the pressure.
   - Changed: The hold and recovery phases are no longer unloaded due to low voltage; the hold judgment is relaxed to 5°. Whether the return station is in place is still judged by 1°.
3. **Leave a margin for power supply.** After adjusting to about 8.0 V, the lowest value is 7.6 V in the seventh 10 seconds. The upper limit of HD-1910 is 8.4 V, and the power supply range for kissqy training is 7.4–8.0 V.
4. **Increasing the gain will pull the current up.** The current reading increased several times at P10, the adjustable power supply could not handle it, and the voltage collapsed to 5.4 V. P cannot be added casually; if you want to add it, try 6–8 first.
5. **P5 lower leg cannot keep up.** There is always a difference of 6–7° between the target and the actual position when holding the hand; there is swinging in the first 3 seconds of the 7th time on the ground, and then squatting. This is currently the biggest unanswered question. Possible reasons: The force of P5 is not enough to overcome the load, there is a gap between the actual object and the servo model in the BAM simulation, the set of operating parameters of 0.9/0.5/0.7, or the delay and noise between BNO085 and its LSM6DSV16X are different. Not yet differentiated.

6. **The motherboard is overheated and the frequency is reduced, and the control rhythm is slowed down.** That night the motherboard CPU was 84–87°C (underclocking threshold 75 / 85°C, shutdown at 115°C), and the frequency was locked at the lowest setting of 408 MHz (maximum 1800). The main reason is web services `server.py` One core is permanently occupied (top shows 100%), and the motherboard is installed in the fuselage. Consequences: When running on the ground, the control period is median 25 ms (about 40 Hz), the sensor reading is the slowest 20 ms, and the model is trained at 50 Hz. After stopping the web service, the cycle returns to 20.2 ms. The crash when you first turned it on may also be related to overheating.
7. **The rhythm is right, the movements are sufficient, and the adjustable power supply has become a bottleneck again.** When trained as is (no scaling, no filtering) and the period is accurate, the current readings add up to 26 A in about 2 seconds, and the voltage drops together to 4.6 V. Using his 0.9 / 0.5 / 0.7, the whole process is above 7.6 V. Soft start only solves the starting point.
8. **Still not moving even after the direction, servo parameters, rhythm, and power supply are all eliminated.** The remaining differences are all in the runtime layer: Python runner vs his Rust robotd, BNO085 that reads asynchronously on I²C vs LSM6DSV16X that reads from the same bus as the servo. The user decided to use his Rust program directly, removing the variable "whether our runner is written correctly".

### 5.1 Doubts eliminated

- **Joint direction**: 8 joints with a stance angle close to 0 (left and right hip rotation, left and right hip side swing, left and right knees, head rotation, and head side swing). If the direction is reversed, the stance angle cannot be seen. Use new tools `joint_direction_check.py` Rotate +8° one by one, and the user can visually see that all 8 are consistent with the MJCF axis. The stance angles of the remaining joints are not 0. A correct stance means the direction is correct.
- **Servo parameters**(`servo_report.py` Read-only physical examination, online on 15/15, report exists `software/training/artifacts/hd1910_bench_20261011/kissqy-walk/Physical examination-20261011-130324.md`): 15 settings are exactly the same - firmware 3.46, mode 4, P/D/I of EEPROM and SRAM are 32/40/0, maximum torque and torque limit 1000, insensitive zone ±1, minimum starting torque 12, acceleration 0, operating speed 3000, angle limit fully open 0–4095, voltage protection 4.0–10.0 V. None of the balls are limited in power or speed, so "the legs can't keep up" is not a parameter setting error on one of the balls.
- The two items marked red in the physical examination do not affect tonight's test, but they need to be dealt with: the unloading condition only turns on overheating (19 = 4), and the overcurrent and voltage protection are not turned on (this is how No. 21 burned); the large offset is due to the tooth position difference when the steering wheel is installed, and the calibration has absorbed it, so it is not a fault.

## 6. How to run by yourself

Prerequisites: The power supply is about 8.0 V; the webpage is "station"; the duck is placed on the ground and the hands are protected. Log in to the mainboard:

```sh
sudo python3 /home/duck/policy-trial/run_luwu_trial.py --profile kissqy_walk --execute --supported --vx 0.15 --seconds 10
```

| What to add | Function |
|---|---|
| `--vx 0.1` | Forward speed 0–0.15 (Luwu configuration is still limited to 0.05) |
| `--seconds 10` | Duration, up to 10 |
| `--training-mapping` | As trained: scaling 1.0, no filtering, no voltage compensation |
| `--kp 8` | Temporary P, 5–16; P10 has brought down the adjustable power supply |
| No addition `--execute --supported` | Read only, do not write to the servo |
| `--inspect-model` | Only check the model, do not touch the hardware |

Note: When the computer is in Clash’s TUN mode,`ssh` Neither the motherboard nor the web page can connect to the motherboard. See[Trampling on pit records](../TROUBLESHOOTING.md#software).

## 7. Next step (decided: switch to his Rust runner)

- **Add the connection method "IMU to motherboard I²C" to his robotd**(Plan B, make BNO085 first, then add LSM6DSV16X module), choose one of the two configurations; its native bus board (Plan A) remains the default. Both are written into the document and divided into categories. The replicator can use whichever one he has on hand.
- Cross-compile his robotd in WSL (`cargo board`), first edit the original version, and then edit the version with I²C IMU
- New card installation official 0.15.1 → His central controller was upgraded to R17 → Replaced with robotd with I²C IMU → Use his process to calibrate 15 joints and IMU directions → Start
- Hardware: Mainboard heat dissipation (open case or fan); replace the servo power supply with a 2S lithium battery, or increase the capacitance of the thick and short power cord.
- This card (servo-web + Python runner) is reserved as a backup; after testing, turn on the overcurrent and voltage protection of the servo.

## 8. This code change (local, not pushed)

Everybody is here `tools/servo-web/`, 60 offline tests passed, the motherboard has been uploaded and the checksum has been verified:

- `run_luwu_trial.py`：New `kissqy_walk` Configuration (model hash, HOME, execution parameters, joint range),`--kp`, `--training-mapping`; The speed limit of kissqy is set to 0.15; Record file name `kissqy-trial-*.json`
- `luwu_policy_trial.py`: Zoom, head/leg separation filtering, first frame pass-through, voltage compensation, joint limiting, and temporary gain are all changed according to configuration; when the voltage is abnormal, the readings of 14 servos are recorded; during the hold/recovery stage, there is no unloading due to low voltage, and the judgment is maintained at 5°
- `joint_direction_check.py`(New): Rotate +N° (default 8°) and back in the model coordinate system one by one. The direction that should be seen is written in the log; only the target position is written, and the gain/EEPROM/torque is not moved.
- `luwu_policy_trial.py` Added: soft start (`ramp_seconds`, kissqy defaults to 1 s,`--ramp` can be changed), joint speed is one frame later (according to his robotd `delay_velocity`)
- `stand_home.py`(New): Press 20°/s from the current posture to slowly return to the strategic stance HOME. This is used when the program refuses to start due to "too far from the stance"; the web service must be stopped first
- All running records and physical examination reports that night:`software/training/artifacts/hd1910_bench_20261011/kissqy-walk/`(about 22 MB, kept locally, not uploaded to the repository yet)
- Boarding package:`Microduck/Boarding package-kissqy-walk/`(not in the repository)
