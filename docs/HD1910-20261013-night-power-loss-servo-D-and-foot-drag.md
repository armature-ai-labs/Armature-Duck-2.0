# Night of 2026-10-13 ~ Early morning of 10-14 · New card on the machine, complete machine power outage, servo D and trembling, ground rubbing analysis

**Machine**: The first one (Feetech HD-1910 ×15, Radxa Zero 3W 2G without eMMC + microSD, official HAT C1 version, BNO085 uses I²C). Power supply is an 8.2 V adjustable power supply.
**Two cards**:
- **Old card**: We made our own Armbian, ran kissqy’s R17 (v146) and added our I²C IMU patch, and we were able to walk on it from 10 to 12 nights;
- **New card**: kissqy’s one-click image R1 (V164) plus our IMU patch (`microduck-zero3w-0.15.1-R1-V112-imu.img`).

**Walking model**：kissqy's "Walking + Falling Combined 9600 Rounds" (the data in §5~§7 are all based on the old card).
**Previous Affair**: [10-12 night flight record](HD1910-20261012-night-IMU-calibration-and-first-steps.md)After IMU calibration, I can stand and step alternately, but I am trembling and rubbing on the ground when I walk.

**One sentence conclusion**:
1. **The power outage of the whole machine is due to the power supply problem, not the software.**: Both the new card and the old card have failed, the video and log are interrupted at the same time, and there is no shutdown process; the servo end of the new card finally read about 3.9 V.
2. **Trembling while walking is related to the D (hardware damping) of the servo.**: There is no D in the training servo model, but the real machine has D=20 or D=40. After D is changed to 0, the high-frequency vibration in the body shaking is reduced from 51% to 4~8%. What we are using now is **P3 / D0 / Torque limit 700**.
3. **When rubbing on the ground, both feet are only raised half of the simulated part.**: The knee supporting the ground cannot be straightened. The model has to be stretched, but the real machine is always bent. The left foot looks more sloppy because the toes point down when it steps; this is the same as "the body leans forward more when the right leg is on the ground." **It only appears after D is changed to 0.**(Not available when D=20). The IMU roll zero point has been compensated; the joint zero position is consistent in the front and rear directions, left and right, and the difference between the two feet in the left and right directions (roll) is about 1.6° to 2.6°. The reason has not been found yet (§6).**Supplementary (10-14 daytime)**: Checked that the left and right are not coplanar. The difference comes from the two hips rolling outwards. They are different every time, as if they are pressed by the weight (speculation); the simulation is aligned with the movement scaling and filtering of the real machine. After the weight is estimated according to the kissqy training model, the knees on the ground are close to the real machine (that group of simulations will tremble). see [10-14 daytime recording](HD1910-20261014-daytime-simulation-diagnosis-and-relaxed-parameters.md).

| | Current status |
|---|---|
| Which card to use | Old card (R17 can set P/D/torque); keep the new card until the power supply is resolved before using it |
| Servo parameters | P3 / D0 / Torque limit 700 (set in the "Advanced Parameters" of the central control, effective next time in HOME) |
| IMU | 10-12 compensates for forward tilt by 8.54° and right tilt by 1.78°; 10-14 compensates for roll by 1.14° (§6) |
| walking | Step frequency 2.8~2.9 Hz (simulated 3.2 Hz); body roll and shake 30~36°/s, the same as simulated 31°/s; no high-frequency vibration |
| Not solved yet | Rubbing the ground (feet 3~6 mm off the ground, simulation 11~12 mm); power supply (10 A power supply 10-16 to) |

---

## 0. List of questions

| # | Phenomenon | root cause | Process | See details |
|---|---|---|---|---|
| 1 | The new card G50 Pro was paired successfully, but was disconnected after a few seconds. | Bluetooth "cannot be bonded" when this card is turned on, pairing returns to No Bonding, BlueZ default `ClassicBondedOnly=true` Reject unbound HID devices; set by official setup-board `UserspaceHID=false` Participation or not, not verified | Before pairing `btmgmt bondable on`, connect immediately after configuration; it was also changed at that time `UserspaceHID=true`, `ClassicBondedOnly=false`. I changed several items at the same time and only succeeded once. | §1.2 |
| 2 | Both old and new cards will lose power when walking or standing up. | The power supply cannot withstand the current impact of the servo (the servo end of the new card finally read about 3.9 V) | Battery or 10 A power supply, thick short wires, input terminals and large capacitors | §2 |
| 3 | in `robotd.toml` Change the scaling and filtering, and compare before and after in vain | The joint model uses its own package `deployment-execution.json`, these values ​​in toml are not effective for it | Change the execution parameters of the joint model (§4.1) | §4 |
| 4 | Changing the P/D/torque limit in the central control of the new card has no effect. | V164 only writes P (P=5 agreed in the model package, kissqy calls it "deployment contract"), D and torque limits remain at the factory settings of the servo (D=40, 1000), and the test parameter function of R17 has been deleted. | Use an old card; or write the servo RAM after each power-on (§4.2); 10-14 made up for V164 locally (not on the machine,[10-14 §8](HD1910-20261014-daytime-simulation-diagnosis-and-relaxed-parameters.md#8-new-version-v164-releases-p--d--torque-limit-and-head-and-leg-filtering-local-not-on-the-machine)) | §4 |
| 5 | Trembling when walking, 4 Hz short steps, chaotic rhythm | It is related to the servo hardware D (there is no D in the servo model for training); D=0, the back tremor is significantly reduced, and the mechanism has not been confirmed. | D=0, P3 (see §7 for cost) | §5 |
| 6 | The fuselage is tilted to the left about 2° | Part of it is that the P3 is too soft and the legs are pressed when standing; the other part is that the IMU roll zero point is offset by about 1.1° | IMU roll back 1.14° | §6 |
| 7 | Rubbing the ground when walking, especially the left foot. | The knees cannot be straightened when standing on the ground, and both feet are only raised halfway through the simulation; D=0, the toes will point downward when stepping with the left foot. | To be checked, try the middle D first (§7.5); see the simulation comparison of 10-14 [10-14 §2](HD1910-20261014-daytime-simulation-diagnosis-and-relaxed-parameters.md#2-after-the-alignment-conditions-the-knee-on-the-ground-is-close-but-the-simulation-has-more-shaking) | §7 |

---

## 1. New card on board

### 1.1 Power on and configure network

- After V1.12 motherboard is replaced with Renesas boot,**The real machine is booted successfully**(see how to do it) [kissqy mirror R1 analysis](HD1910-20261012-kissqy-image-R1-analysis.md)).
- When you turn it on for the first time, the duck turns on the hotspot by itself. Use your computer's wireless network card to connect to the hotspot, open the configuration webpage and fill in your home WiFi.**The web page requires a login password of at least 12 digits**, if it is short, it will be rejected.
- The new card uses NetworkManager to manage WiFi (the old card is wpa_supplicant), and the logged-in user is `radxa`.

### 1.2 G50 Pro was disconnected from pairing again

**Phenomenon**: Turn the handle to S position,`bluetoothctl pair` Successfully displayed, disconnected after a few seconds, padd cannot read the handle. The same controller on the old card is fine.

**Reason**(without disassembling and verifying each item):
1. When our card is turned on, the Bluetooth is "bondable off" (why I didn't find out why), and the controller pairing response is **No Bonding**, the key cannot be saved; BlueZ’s `ClassicBondedOnly=true`(default value) only accepts bound HID devices, so the connection is rejected;
2. Official `scripts/setup-board.sh` **Intentional**put `/etc/bluetooth/input.conf` Inside `UserspaceHID` Set to `false`: Pro Controller sends about 200 packets per second, which consumes about 16% of the CPU of one core through bluetoothd (Bluetooth background service). After changing the core, it is 0 (official actual measurement, pairing and reconnection are not affected). The kissqy image follows this step. Was it involved in this issue?**Not verified**.

**Practice**:
- `/etc/bluetooth/input.conf`: `UserspaceHID=true`, `ClassicBondedOnly=false`(The original is backed up into `.bak-20261013`), restart bluetooth.**These two items are changed together with bondable. Which one is necessary has not been disassembled and tested.**. According to official measurements,`UserspaceHID=true` It will cause bluetoothd to consume about 16% more CPU. The motherboard is already hot. Next time you should try "Only bondable and keep the official one" `UserspaceHID=false`’;
- Pairing order:`btmgmt bondable on` → `bluetoothctl pair <MAC>` → `trust <MAC>` → **Immediately** `connect <MAC>`. You can see it after success `Nintendo Switch Pro Controller` and `hid_nintendo` driver;
- We use duck-quiet to kissqy `configd` Off, before re-pairing `systemctl start configd`.

The new card has been paired once according to this process (and then encountered WiFi disconnection in §1.3 and power outage in §2). Later, it was reprovisioned twice and failed to match. The reason was not investigated and the old card was replaced.**This process needs to be completed again on the new card.**.

### 1.3 Other changes (all can be undone)

| What was changed? | Why |
|---|---|
| WiFi is changed to 5G, both WiFi connection configurations in NetworkManager turn off PMF (Protected Management Frame) | WiFi disconnected about 10 seconds after the controller was connected to the new card (`ssid-not-found`, signal −19 dBm, not a weak signal). The WiFi setting of the old card is to turn off PMF. There was no separate retest after the revision. |
| Watchdog 15 seconds,`kernel.panic=5`, `panic_on_oops=1` | In case the system freezes, it will restart itself in about 15 seconds without unplugging the power; check after restarting `/sys/fs/pstore` Is there any kernel crash log? |
| Black box:`duck-rec`(50 Hz status + voltage temperature every 0.5 seconds),`duck-journal`(System logs are copied to the card in real time) | The Armbian log is in memory and will be lost when the power is turned off. Change it to write to the disk once per second, and the file name contains the boot number (the motherboard does not have RTC, the clock will be dialed back every time it is booted, and the file cannot be found according to the time). See the script [`tools/radxa/onboard-analysis/`](../tools/radxa/onboard-analysis/) |

---

## 2. The whole machine loses power: it’s the power supply, not the software

**Phenomenon**: When walking or standing up, the whole duck suddenly powered off and restarted. Video recording, system logs, and health records are interrupted at the same time.**No shutdown process**. Both new and old cards have appeared:
- New card (P5 / D40 / Torque 1000, V164, sound on, joint zoom 1.0): The model went 13 seconds after taking over and lost power, the last moment the servo read approx. **3.9 V**;
- Old card (P5 / D20 / Torque 1000): The model took over for 42 seconds, falling down and getting up once (log `LB recovery started`), the power will be cut off about 11 seconds after standing up, and the joystick will be 0 when the power is cut off. The last point in the health record is 7.33 V (only one point every 0.5 seconds, the drop was not recorded).

**Reason**: The current impact occurs when the servos exert force at the same time. The power supply and wires cannot hold up, and the voltage collapses. The 5 V of the motherboard is stepped down from the same power supply by the HAT, and then the power is lost. The larger D is, the more frequent the model is corrected and the more current surges may occur; new cards will fall faster**possible**It is related to D=40, but this is only a one-time comparison. The new card also turns on the sound at the same time (the amplifier also consumes this power), so we cannot draw a conclusion.

**Several other numbers for voltage**: 10-13 afternoon power on (`bc840bb`), the upper power level was 7.45 V when standing and 7.39 V when walking. Even while standing, it was only 7.45 V (the power supply was set to 8.2 V). The reason was not found out. After several times of power-on, the power was between 7.9 and 8.1 V when standing and walking. On October 14, when walking, the median level was 8.00 V and the lowest was 7.93 V. The voltage reported by robotd is only one point every 0.5 to 1 second, and it is smoothed so that the instantaneous drop of tens of milliseconds is not visible.

**What to do**:
- Use a battery (a model aircraft battery with sufficient discharge rate, fully charged), or a high-current power supply (our 10 A power supply 10-16 to);
- Use 16~18 AWG silicone wire, keep it as short as possible, use XT30/XT60 connector, no alligator clips required;
- The duck power input terminal is connected to an electrolytic capacitor of 1000~2200 µF;
- I want to distinguish whether it is "the main power supply has collapsed" or "the path of the HAT that supplies power to the motherboard is too weak": Connect the motherboard's USB-C to a separate power bank for power supply (the HAT has an LM5050 ideal diode, which is allowed by the design). If you have an oscilloscope, trigger on the falling edge and look at the three points of BATT_IN, 5V_PRE_IDEAL, and motherboard 5V at the same time.

**Correct one thing**: There was a section in the kissqy repository where "ZERO will restart after a few steps. It is suspected that the VS power supply margin of the LM5050 on the HAT is insufficient."**He 10-12 has been deleted**, the submission description is "Correction by the author, earlier testing was inaccurate." Don't take this as a conclusion to kissqy. The BOM of our C1 version of the HAT is indeed the same set (R8 100Ω, U10 LM5050-1, U9 AP63205), but our evidence this time points to the main power supply.

---

## 3. Compare old and new cards

After the new card is powered off, we use the read-only ext4 reader (run by the administrator on the computer,`wsl --mount` The USB card reader cannot be connected) Read out the old card and compare it item by item:

| | Old card | New card |
|---|---|---|
| Kernel, device tree, aic8800 WiFi/Bluetooth driver and firmware | 99 files are identical | ← |
| bluez, wpa_supplicant version | Same | ← |
| WiFi Management | wpa_supplicant, 2.4G priority, PMF off,`country=CN`, static IP | NetworkManager |
| Device tree overlay | — | More i2c3-pihat, aic3104 (sound card), camera, and NPU than the old card |
| robotd / padd | kissqy R17 | kissqy V164 |
| Servo parameters | Central control can set P / D / torque limit | Write only P=5 (§4.2) |
| Sound | Off | On (`[audio] enabled = true`), the power amplifier and servo on the HAT use the same circuit |

So the power outage has nothing to do with the card (both cards are out). G50 Pro only remembers the last paired card.**Re-pairing is required when changing cards.**. The walking performance is different, mainly due to different robotd versions and different servo D.

---

## 4. Where do the parameters take effect (the biggest pitfall tonight)

### 4.1 Joint model scaling and filtering: in the model package, not in robotd.toml

**Phenomenon**:We are `robotd.toml` Lip handle `action_scale` Changed it to 1.0, 0.8, changed the head and leg filtering to 0.5, 1.0, and ran several sets of comparisons. Later I discovered that these groups of comparisons**All in vain**, the conclusion reached at that time was also wrong and has been corrected.

**Reason**: kissqy’s joint model (`scale_use = joint_uniform`) bring your own `deployment-execution.json`. The version installed in R17 is scaling 0.9, head filtering 0.5, and leg filtering 0.7 (in V164 released after kissqy 10-12, the same model is written as scaling 1.0, head 0.5, and legs 0.7), and robotd multiplies it by a voltage compensation (about 7.4 / voltage, about 0.92 at 8 V).**in toml `action_scale` sum filtering does not take effect on the joint model**, only effective for other models.

**How to confirm the validity**: Look at robotd `robot.busStatus` → `loaded_models.walk.runtime_execution_profile`, where is the value actually used by robotd. The "Joint Basic Scaling 0.90" box on the "Advanced Parameters" page of the central control is also read from here.

**If you want to change**:Change the one in the model directory `deployment-execution.json` The three numbers, restart robotd after unloading. We have added three input boxes of "joint scaling/head filtering/leg filtering" locally to the kissqy central control, which can do this (§8), but they have not been released yet. Supplement (10-14): Later it was changed to V164, see [10-14 Day Record §8](HD1910-20261014-daytime-simulation-diagnosis-and-relaxed-parameters.md#8-new-version-v164-releases-p--d--torque-limit-and-head-and-leg-filtering-local-not-on-the-machine).

### 4.2 Servo P / D / torque limit: R17 can be set, V164 cannot

Let’s look at the servo itself first. HD-1910 factory EEPROM contains **P=32, D=40, I=0**, torque limit 1000, acceleration 0. Pronunciation: robotd `robot.busStatus` → `native.hd1910.registers_before_arm`.

| | What to write when using force | P / D / torque box of central control "advanced parameters" |
|---|---|---|
| R17 (old card) | Default is P=5, D=20;`/etc/robot/feetech-ft5/servo-test-parameters.json` If there is value in it, use it. | **Effective**, written next time HOME is powered on |
| V164 (new card) | Just write P (in the model contract `kp_fw=5`), **D and torque limit are not written**, leave the factory D=40, 1000 | **Not effective**. Kissqy's description states "No. 48-49 torque limit, No. 51 D is not written explicitly", and the test parameter branch of R17 has also been deleted. |

**Supplementary (10-14 nights)**：kissqy released V167/control.43 (central control 1.0.167) on 10-14. The description is to "fix the duck body jitter": every time HOME is applied, write D in the RAM of the 15 servos as 0, write the torque limit as 1000, and still use P in the model. 5; these two values are fixed and cannot be adjusted in the central control; when unloading, only P is restored, and D remains at 0 until the servo is powered off. This is consistent with the conclusion in §5 of this page.

**Temporary solution on new card**:robotd stops, and after 15 robots are unloaded, write the servo directly. **RAM** D (No. 51) and torque limit (No. 48). RAM recovers when power is off, but EEPROM does not move. We wrote D=0, torque 681 using a small script. Note:**Pressing the joystick right (restarting the servo) will also restore the RAM to factory settings.**. In the long term, either restore this setting to V164, or change the D in the EEPROM of the 15 servos to 0 (only valid for V164 that does not write D; R17 will write its own D when the force is applied, and it must match the kd in the test parameters).**Supplement (10-14)**: The code to replenish V164 has been written locally (P / D / torque limit and head and leg filter can be set in the central control, not on the machine, not public), see [10-14 Day Record §8](HD1910-20261014-daytime-simulation-diagnosis-and-relaxed-parameters.md#8-new-version-v164-releases-p--d--torque-limit-and-head-and-leg-filtering-local-not-on-the-machine).

---

## 5. Trembling when walking: related to the D of the servo

### 5.1 How to find it

1. Servo model for training (BAM: physical model of the servo, including motor and various frictions; the parameters are the 1910 M6 disclosed by Lu Wu, which is this servo;`kp_fw=5` refers to P=5 in the servo firmware)**No hardware D item**(kissqy’s audit document also says this); the real machine is D=20 (R17) or D=40 (V164). D is the differential term in the servo, which acts as a damping. The faster it moves, the harder it will be damped;
2. Use walking data to calculate "target → actual" following (Welch cross-spectrum: use the target given by the model in each shot as input, the actual angle of the servo as output, and calculate how much tracking can be achieved at each frequency). P5 / D20 video (`run-20261013-135146-b3409a0`) Around the stride frequency of 3 to 4 Hz: the hip and knee heels are 0.33 to 0.46, which is similar to the simulated 0.41 to 0.48; the only significant difference is the ankle (0.36 to 0.39, simulated 0.69). Another video of only 21 seconds (`132505-b70520d`) calculated to be 0.26~0.45;
3. **Hypothesis**: The model thought the legs were flexible, and the damping of the real machine ate up part of the corrective movements. The model had to correct repeatedly faster and harder, resulting in small steps and tremors of 4 Hz. But after D was changed to 0 (P5 / D0 / 850), the hip roll followed 0.27~0.28 and the knee 0.35~0.36. It did not get better, and only the ankle rose to 0.53.**This mechanism is not confirmed by data**.

What is certain is the actual measurement result in the table below: when D is changed to 0, the tremor is significantly reduced.

### 5.2 Comparison of several groups of parameters (8 to 42 seconds for each group)

Same duck, old card, joint model, joint scaling 0.9 unchanged. script [`tools/gait-analysis/`](../tools/gait-analysis/) of `gait_quality.py`(cadence, shake) and `foot_clear.py`(Ground clearance, §7):

| Group | Gone | Cadence | The fuselage rolls and shakes | where >4 Hz (tremor) | Average left and right tilt | Stride ground clearance left/right |
|---|---|---|---|---|---|---|
| Simulation (servo model for training, P5) | 19.8 s | 3.22 Hz | 31°/s | 14% | −1.1° | 11.4 / 11.8 mm |
| P5 / D20 / 1000 | 42.3 s | 2.89 Hz, chaotic rhythm | 33°/s | **51%** | −1.9° | 6.9 / 6.5 mm\* |
| P5 / D0 / 850 | 13.0 s | 3.47 Hz | **56°/s** | 6% | −1.5° | 5.5 / 8.5 mm\* |
| P3 / D0 / 681 | 22.8 s | 2.91 Hz | **30°/s** | 8% | −2.4° | 2.2 / 6.5 mm\* |
| P3/D0/681 (second time) | 8.2 s | 2.80 Hz | 36°/s | 4% | −1.8° | 3.1 / 5.9 mm\* |
| P4 / D0 / 681, IMU has been added to the left and right | 12.0 s | 3.01 Hz | 44°/s | 6% | −0.8° | 4.8 / 5.8 mm |

\* IMU roll compensation (§6) recorded previously. At that time, the IMU read about 1.1° more left tilt, and when converted to the ground, the left foot was calculated to be about 2 mm lower: the number of the left foot was smaller, and the number of the right foot was larger, about 2 mm each; there was also a deviation in the left and right segments (it was calculated that the left leg spent more time on the ground). The P4 group is the cleanest.

**Note that this is not strictly "change one thing at a time"**: P5 / D20 / 1000 → P5 / D0 / 850. D and torque limits are changed at the same time; the torque of P5 group is 850, P3 and P4 are 681; the P4 group also adds IMU at the same time.

**pronunciation**:
- When D=20, half of the body shaking is vibration above 4 Hz;**D is changed to 0 (at the same time, the torque is 1000 → 850), and the chattering is reduced from 51% to 4~8%**;
- After D=0, the larger P, the more severe the shaking: P5 shakes at 56°/s, P4 shakes at 44°/s, and P3 shakes at 30°/s, the same as the simulation (the torque limit and the IMU are not exactly the same, see above);
- Our hand feel is also the most stable among P3. The default value of kissqy central control is also exactly P3 / D0 / 681;
- The price is that the smaller P is, the lower it is to the ground (§7);
- **D=20 also has advantages**: When standing on the ground, the right knee can be extended to +1.6° (−2.6°～−5.3° when D=0), and the body does not nod forward or backward (§7.3, §7.4). Therefore, D=0 is not necessarily the best. The intermediate value D=5~10 is worth trying.

**Will torque limit 681 cut off the movement?**: When walking in the simulation, the two knees produce more than 68.1% of the force (peak value 76~81%) 3.4% and 11% of the time respectively, and other joints are below 50%. So 681 mainly reduces the peak of the knee. We later changed it to 700.

---

## 6. IMU roll zero point is compensated by 1.14°

**Phenomenon**: When station HOME on P3, the IMU read that the left tilt was 2.6°, and the average left tilt was 1.8°~2.4° when walking.

**Check the law**: Just like the night of 10-12, when standing in HOME, take the joint angle of the real machine, put it into the simulation to calculate how much the body "should" tilt, and compare it with the IMU reading. I stopped HOME 5 times tonight, and the IMU was more valuable than it should have been every time.**The maximum reading is 0.65° to 1.69° to the left, with an average of 1.14°**, the direction is always the same. On the night of 10-12, the forward tilt was 8.54° and the right tilt was 1.78°. This time, the roll was compensated for 1.14° (the direction is opposite to that of 10-12). The "should value" is the average of the two algorithms of stepping flat with the left foot and stepping flat with the right foot. The two calculations themselves differ by 0.4° to 2.6° (see the end of this section), so the uncertainty of 1.14° is almost as large as itself.

**Practice**: duck unloads its force,`imu_mount_fix.py 0 -1.14 <Current quaternion>` Calculate new quaternions and write them into two calibration files (`hd1910-calibration.toml` and `hd1910-calibration.saved.toml`, backup `.bak-20261014-imuroll`), restart robotd in unloaded state. new value `[0.459554518, 0.539556409, 0.532044137, 0.463268349]`.

**Result**: The left-right deviation in the retest dropped from −1.31° to −0.47°; the average left-right tilt when walking returned from −2.4° to −0.8°.

**left**: The deviation in the front-to-back direction jumped between −0.2° and −1.8° several times, which was unstable and did not move.

In addition, at P3, the left knee was bent 7.6° and the right knee was bent 2.8°; at P4, it was 2.2° and 1.2°. The smaller the P, the easier it is for the legs to be pressed down by the weight when standing, and the left-right difference will also be enlarged.

**The two feet are not coplanar in the rolling direction (not checked)**: Station HOME for 6 times, perform forward kinematics according to the servo readings, and the fuselage roll difference obtained by "pressing the left foot flat" and "pressing the right foot flat" is 0.4°~2.6°, of which 5 times are between 1.6°~2.6°, with the same direction. That is to say, according to the servo reading, the soles of the two feet are not on the same plane in the left and right directions, but both feet are clearly on flat ground. It may be that the hip roll zero position is 1 to 2° different, one foot is not touching the ground, or there is a mechanical gap that cannot be measured by the servo. The two feet are consistent in the anteroposterior direction (foot pitch left −3.0°, right −2.9°).**Supplementary (10-14 daytime)**: After disassembling each joint and checking, the difference is all due to the fact that the two hip rolls did not follow the HOME target. Every time they are left +, right - (the legs are split outward), and the size is different every time, as if they were pressed by the weight (speculation). The zero position itself is not biased, which cannot be seen using this method. see [10-14 Day Record §7](HD1910-20261014-daytime-simulation-diagnosis-and-relaxed-parameters.md#7-stand-home-the-left-and-right-directions-of-the-two-feet-are-not-coplanar-the-two-hips-roll-outward-and-are-different-every-time).

---

## 7. Rubbing the ground: both feet are only raised half of the simulation

### 7.1 First, calculate "how high it is from the ground" correctly

The previous foot-lifting algorithm was calculated relative to the fuselage, and did not take into account the left and right shaking of the fuselage (it was not put into the repository). new [`foot_clear.py`](../tools/gait-analysis/foot_clear.py): Perform forward kinematics according to the servo readings in each frame, calculate the 8-angle positions of the two feet, and then use the posture of the fuselage measured by the IMU to correct; the lower foot counts as supporting the ground, and the other counts as stepping.**The lowest point of the stepping foot minus the lowest point of the supporting foot**It’s the ground clearance. Self-check: Stand HOME When both feet are on the ground, the lowest points of the two feet should be the same height, and the difference is 0.8 mm after IMU compensation.

See the table in §5.2 for the results:**Simulation 11~12 mm, the best set of real machines is only 6~7 mm, P3 is only 3~6 mm**. During the stride, 18% to 82% are less than 2 mm off the ground (simulation 9% to 14%).

### 7.2 Why do you see the left foot rubbing: the toes point down when the left foot steps

When you reach the highest point of your step, how many degrees have the soles of your feet turned compared to when they were on the ground (positive number = toes point down), and where is the lowest point on your feet at this time (script `toe_decomp.py`, `foot_clear.py`):

| | Left foot | Right foot |
|---|---|---|
| Simulation | −7.8° (toes turned up), the lowest point is the heel | −6.0°, the lowest is the heel |
| P3 / D0 / 681 | **+2.0°**, the lowest is**Toes**(16 out of 27 steps) | −1.5°, the lowest is the heel |
| P3/D0/681 (second time) | **+2.4°**, tiptoe (14 out of 17 steps) | −1.3°, heel |
| P4/D0, IMU compensated | **+2.9°**, tiptoe (20 out of 31 steps) | −0.1°, heel |
| P5 / D0 / 850 | **+2.5°**, tiptoe (18 out of 35 steps) | +0.3°, heel |
| P5 / D20 / 1000 | +0.5°, heel (36 out of 56 steps) | +0.1°, heel |

When stepping in the simulation, the toes will be raised by 6 to 8 degrees. The right foot of the real machine is basically flat; the left foot is **Each group of D=0**All with toes pointed down.**D=20 group does not have**. The two sets of D=20 and D=0 were recorded at the same time when the machine was turned on, and the mechanical state is the same, so this has something to do with D and has nothing to do with the tuning of P. If you swing your toes downward and forward, they will hook onto the ground; the heel is the lowest part of your right foot and is dragging behind, making it hard to see.

### 7.3 The common cause of both feet: the knee supporting the ground cannot be straightened

The angle of the knee relative to HOME when supporting the ground (positive number = straight direction), what the model requires in parentheses:

| | Left leg on the ground | Right leg on the ground | How high can the ground support legs support the fuselage? |
|---|---|---|---|
| Simulation | +5.4° (requires +18.5°) | +9.4° (requires +26.4°) | 124 mm |
| P3 / D0 / 681 | −6.2° (requires +4.3°) | −5.3° (requires +30.5°) | 117～120 mm |
| P4/D0, IMU compensated | −4.5° (requires +15.4°) | −2.6° (requires +23.1°) | 119 mm |
| P5 / D0 / 850 | −2.8° (requires +10.5°) | −3.4° (to +22.0°) | 119～121 mm |
| P5 / D20 / 1000 | −4.1° (requires −1.6°) | +1.6° (requires +13.7°) | 121 mm |

The model always wants to straighten its knees when supporting the ground, and the servo in the simulation can partially extend.**The knees of the real machine are always bent**: The groups with D=0 are at −2.6°～−6.2°, and when D=20, the right leg can reach +1.6°, which is slightly better. Result:
- The body is about 5 mm shorter than the simulation, so there is less space for the feet to leave the ground;
- The knees are already bent when standing on the ground, and they are no longer bent when taking steps. In the simulation, the item "the knees bend more when stepping than when standing on the ground" causes the soles of the feet to turn −14° to −16° (the toes are raised); in the real machine, this item is almost 0, and the toes cannot be raised.

**Voltage excluded**:10-14 When walking in the early morning, the servo voltage had a median value of 8.00 V and a minimum of 7.93 V, and did not drop.
**The difference lies in "same type of servo, different conditions"**: The servo parameters used for training are the 1910 M6 disclosed by Lu Wu. This is the servo. The parameters themselves are fine. There may be differences between the simulation and the real machine in:
1. We run P3, training is P5 (P3 is inherently softer);
2. Our torque limit is 681~850. There is no such a low upper limit in the simulation (but P5 / D20 / 1000 cannot be straightened, indicating that it is not just a torque limit);
3. The weight and center of gravity of the whole duck are different from the simulation (we have not weighed it);
4. Lu Wu’s identification conditions (P, D, voltage, load) are different from ours; we have not checked whether the STS control algorithm used in BAM is exactly the same as the HD-1910 firmware;
5. Individual differences in servo and mechanical friction of joints.

P5 / D0 / 850 The knees cannot be straightened when standing on the ground (−2.8° / −3.4°), indicating that it is not just a problem with P. To separate these items: run one group first**P5 / D0 / 1000 closest to training conditions**, walk for 10 seconds to see if the knee can be stretched out while supporting the ground. If it cannot be stretched out, it is because of the difference in weight or identification conditions. Weigh again and compare the single-joint step response with the simulation.

**Supplementary (10-14 daytime)**: Supplementary check in simulation. The second torque limit: whether the 70% upper limit is set in the simulation, the results are almost the same (the Luwu parameter only cuts the peak value, and the Feit parameter is not triggered once; it has only been compared at P5 and 737 g, and has not been verified on the real machine). Article 3 Weight: The model used for kissqy training is 820 g, and our simulation is 737 g. There is also a bigger thing missing: the action scaling of the real machine joint model is about 0.83 with filtering, while in the simulation it is 1.0 without filtering. After estimating the scaling, filter alignment, and weight at 820 g, the simulated ground-supporting knees are −3.4° / −3.5°, which is close to the real machine (but the simulation will tremble). See [10-14 Day Record §2](HD1910-20261014-daytime-simulation-diagnosis-and-relaxed-parameters.md#2-after-the-alignment-conditions-the-knee-on-the-ground-is-close-but-the-simulation-has-more-shaking).

### The reason why 7.4 only has the left foot: the fuselage nods front and back.

The forward tilt of the fuselage (IMU) and the angle of the supporting feet relative to the fuselage when supporting the ground:

| | Place your left leg on the ground and lean your body forward | Place your right leg on the ground and lean your body forward | Supporting feet relative to the fuselage left/right |
|---|---|---|---|
| Simulation | +0.5° | +0.7° | — |
| P3 / D0 / 681 | +2.8° | **+4.7°** | −3.9° / −3.9° |
| P4/D0, IMU compensated | +1.1° | **+2.4°** | −2.9° / −2.2° |
| P5 / D0 / 850 | +0.3° | **+1.9°** | −2.4° / −2.4° |
| P5 / D20 / 1000 | +0.2° | +0.3° | −2.5° / −2.0° |

When the right leg is on the ground (just when the left foot is stepping), the body is higher than when the left leg is on the ground.**Plant further forward 1.3°～1.9°**; **There is no such difference when D=20**, the same goes for both sides in the simulation. The fuselage fell forward, and the toes of the left foot were pressed down.

- **It’s not that the IMU is installed at an angle.**: If the IMU is mounted offset about the vertical axis, roll and pitch will be tied together in the same ratio at all frequencies. The actual measurement shows almost no coupling between 6 and 20 Hz (slope −0.04~+0.15), only around the step frequency (slope between 2 and 4.5 Hz +0.10~+0.16, correlation 0.4~0.5). So the fuselage is really nodding (script `roll_pitch_coupling.py`).
- **Not the zero position in the front and rear direction**: The pitch angles of the two supporting feet relative to the fuselage are almost the same (the last column in the above table). When standing on HOME, the pitch angles of the two feet are −3.0° to the left and −2.9° to the right. The two feet are not coplanar in the left and right direction (rolling), see §6 Finally (10-14) I checked: the two hips rolled outwards, as if they were pressed by the weight (speculation), see [10-14 Day Record §7](HD1910-20261014-daytime-simulation-diagnosis-and-relaxed-parameters.md#7-stand-home-the-left-and-right-directions-of-the-two-feet-are-not-coplanar-the-two-hips-roll-outward-and-are-different-every-time)).
- **Where does the extra 1.5° come from?**: The pitch of the supporting feet relative to the fuselage is the same on the left and right, but the fuselage is more planted; and it is not available when D=20, but is available when D=0.**Speculation**(not confirmed yet):
  1. When D=0, there is no damping when the right leg rests on the ground, and the body rocks forward (dynamic, related to D);
  2. The right foot is not flat when supporting the ground: the heel is raised, the forefoot is used to support, or the foot pad is uneven or slippery;
  3. The right leg has mechanical gaps or deformations that cannot be detected by the servo (rudder screws, brackets, prints). The servo only measures the angle of its own output shaft, which it cannot see.

  Article 1 is most consistent with "only occurs when D=0", which can be verified with a set of intermediate Ds (§7.5).

### 7.5 Next step (only change one thing at a time)

1. **Try a set of middle D's**:P3 or P4, D=5～10, torque 700, running for 20 seconds. See if the tremors will come back, if the left toe pointing down and nodding of the fuselage will disappear, if the knees on the ground will stretch out further;
2. **Read first, don’t change**: Mobile phone slow motion (240 frames) shot from the side while sticking to the ground: one section to capture whether the heel is raised when the right foot is on the ground, and one section to capture whether the toes of the left foot are touching the ground. When standing on HOME, look from the front to see if one of the soles of your feet is tilted up (use a flashlight from behind to check for cracks), which corresponds to the last item in §6. When standing in the HOME position, gently push the two feet (front and back, up and down) with your hands to see which side has the slack; check the screws of the right leg steering wheel;
3. **joint scaling 0.9 → 1.0**(The version on R17 is 0.9, V164 defaults to 1.0): The model’s movements are uniformly 11% larger, the knees can extend and bend more, both feet benefit, and can be changed back at any time;
4. **The fundamental solution is self-training**: Measure the servo response under our own conditions (P, D, torque limit, voltage, whole duck weight), and then train after aligning with the simulation; the foot lift target is set at 25~30 mm. Now this model is only 11 to 12 mm above the ground in the simulation (the foot lift target during training is 20 mm, the weight is −2, and the flight time is 0.125 to 0.3 s). In addition, the servo of the real machine is softer, and only half of it is left in the real machine;
5. **Feetech official HD-1910 BAM**: [gitee.com/ftservo/ftservo-bam](https://gitee.com/ftservo/ftservo-bam)(Apache-2.0, released on 2026-09), which contains `feetech_hd1910_7_4V/m1～m6.json` With dedicated HD-1910 control model, swing arm mounted load, P measured from 4 to 64, 7.4 V. This model of kissqy uses Lu Wu’s version (borrowing the STS3215 control model and fitting a gain coefficient of 1.32). The two parameters are quite different: resistance 2.97 Ω vs. 4.91 Ω, load-related friction 0.35 vs. 0.07, and command delay 1 ms vs. 6 ms. The next step is to change the servo parameters to the official ones in the simulation to see if "the knees cannot be straightened while on the ground" will also appear in the simulation. Note that when the official data is recorded, only P is written and D is not written. The servo is likely to have factory D=40. The effect of D will be calculated into the friction parameter. When using it for training, the D of the real machine must be confirmed accordingly.**Supplementary (10-14 daytime)**: has been replaced by Feetech parameters in the simulation (approximate access). Compared with: when zooming to 1.0, Feetech's is more like the real machine. After alignment scaling and filtering, the two are almost the same. Which one is more like our servo, cannot be distinguished in the simulation. see [10-14 Day Record §3](HD1910-20261014-daytime-simulation-diagnosis-and-relaxed-parameters.md#3-two-sets-of-servo-parameters-luwus-and-feetechs-official-ones).

---

## 8. Central control local test: joint scaling and head and leg filtering are made adjustable (not released)

Every duck is a little different and always requires fine-tuning. We have locally added three input boxes of "Joint Zoom/Head Filter/Leg Filter" and an "Apply Joint Parameters" button to kissqy's central control (1.0.146 + R17 installation package):
- Range: scaling 0.10~1.20, filtering 0.10~1.00, two decimal places; when importing the model with kissqy, use the same validator to verify it first. If it is illegal, it will not unload and robotd;
- Application: Verification → Unload → Stop robotd → Only change `deployment-execution.json` three numbers of → restart → from `runtime_execution_profile` Read back and confirm; save the original when modifying for the first time `.orig`;
- Test: 4 new and original 32 related tests passed; independent review (open another AI session for read-only review) Conclusion:**There is 1 area that must be repaired**(robotd does not report model information in calibration mode, the readback must fail, and the web page falsely reports), and the rest of the checks pass. The repair plan has been listed and will be modified after confirmation; use in sports mode will not be affected by this article.

The central control of kissqy is a personal non-commercial license. These changes are only used locally and will not be put into this repository.

**Supplement (10-14)**: This test on 1.0.146 was not continued (the parts that must be repaired were not changed). It was redone on the new version of kissqy V164, and P / D / torque limit was added. See [10-14 Day Record §8](HD1910-20261014-daytime-simulation-diagnosis-and-relaxed-parameters.md#8-new-version-v164-releases-p--d--torque-limit-and-head-and-leg-filtering-local-not-on-the-machine).

---

## 9. What has been changed on the motherboard and how to change it back?

**Old card**(`duck` User):

| What was changed? | Backup / How to go back |
|---|---|
| `servo-test-parameters.json` = P3 / D0 / 700 | Change back in the "Advanced Parameters" of the central control |
| IMU installed quaternion roll back to 1.14° | `hd1910-calibration*.toml.bak-20261014-imuroll` |
| `robotd.toml` of `action_scale`, head and leg filtering (invalid for joint model) | `robotd.toml.bak-20261013-lowpass`, should be changed back to the original 0.7, and the two filtering lines should be removed. |
| `duck-rec.service` Remove `PartOf=robotd.service`, the video runs independently | `.bak-20261013-partof` |
| The recording script is replaced with a new version that writes to disk every second, added `duck-journal` | Just delete the service |
| Installation package `runtime.py`, `service.sh`(for central control testing) | `.bak-20261014-joint` |

**New card**(`radxa` User): Bluetooth `input.conf`(`.bak-20261013`), two controller related services btd and gamesir-xboxd in kissqy mirror are disabled, duck-quiet, WiFi 5G and PMF, watchdog and panic, black box, sports mode (`/home/radxa/backup-20261013-*`). D=0 / 681 in the servo RAM will be lost when the power is turned off.

---

## 10. Next step

1. Power supply: 10-16 Replace with a 10 A power supply (thick short wire + large capacitor), or use a battery; connect the motherboard to a power bank separately for comparison;
2. Rub the ground: first try the D in the middle, then shoot slow motion, touch the distance, and then try joint zoom 1.0 (§7.5);
3. New card: Replace the P/D/Torque setting to V164 (or change D in the EEPROM of the servo), and then install the new card; for G50 Pro, press §1.2 on the new card to configure it completely (10-14: The corrected code has been written locally and has not been used on the machine);
4. ~~Send an Issue to kissqy~~ (10-14 night: He has changed it to writing D=0 and torque 1000 in V167, no need to mention it): V164 **Intentional**If D and torque limit are not written (his design document states that No. 48/51 retains the current value of the device), the servo uses factory D=40, which is inconsistent with the training servo model (without D). Request to add an option to allow users of one-click mirroring to set D. Attached are the data from §5 of this page. We read it ourselves before posting;
5. Self-training: HD-1910 measured servo parameters, foot lift target 25~30 mm, cadence constraints.
