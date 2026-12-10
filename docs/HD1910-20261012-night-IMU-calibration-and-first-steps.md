# Night of 2026-10-12 · The IMU is installed crooked by 8.5°, which is the root cause of "rushing as soon as it takes over": After calibration, stand still for 70 seconds and start taking alternate steps.

**Machine**: The first one (Feetech HD-1910 ×15, Radxa Zero 3W 2G without eMMC + microSD, official HAT C1 version), the software is kissqy complete set (official 0.15.1 + R17 v146), the IMU uses the BNO085 module to take I²C (40-pin 1/6/27/28 pins,`/dev/i2c-4`, 0x4B), the walking model is kissqy's "walking + falling to the ground combined 9600 rounds" (`Mjlab-VelStand-Rough-Backlash-MicroDuck`).
**Previous Affair**：I installed the whole kissqy set in the early morning of the same day. It can be HOME and maintained. See you. [10-12 computer record](HD1910-20261012-kissqy-full-hardware-test.md).

**One sentence conclusion**: The model falls back as soon as it takes over. It’s not a problem with the model, nor is it a delay in pressing the buttons. **The IMU module is installed crookedly by about 8.5°.**. The duck is clearly standing up straight, but the IMU says "lean forward 8.5°", and the model keeps trying to save the duck, and the more it saves, the harder it is. After calibrating the 8.5° angle according to the simulation, the model took over and stood steadily for 70 seconds, then pushed the joystick and began to alternately step rhythmically with its legs.

| | Before calibration | After calibration |
|---|---|---|
| How long can the model stand after taking over? | The fastest time is 0.6 seconds, the longest time is 21 seconds | If it doesn’t fall for 70 seconds, it ends artificially. |
| Body tilt | 2°～10°, swinging back and forth, all the way to 60°～90° before falling. | Average +0.2°, range −0.9°～+2.6° |
| Airframe angular velocity | 0.3～0.5 rad/s, reverse to 9 rad/s | 0.03～0.39 rad/s |
| Push the rocker 0.14～0.21 m/s | Move your legs and freeze them | Both knees swing alternately from 21° to 39°, changing legs about 26 times in 6 seconds at 0.21 m/s. |

Not yet confirmed: When taking alternate steps**How far have you gone?**(robotd's odometer item is always 0, not counting).

---

## 0. List of tonight’s questions

| # | Phenomenon | root cause | Process | See details |
|---|---|---|---|---|
| 1 | There is no response when pressing HOME or Start on the web handle | Level 4: The welcome script runs for 3.8 seconds for each SSH login; the central control is expired in 0.4 seconds; the virtual controller must be cold-started every time a key is pressed; padd opens the new device before the system has registered it, and will not try again if it fails. | Switch to a Bluetooth physical handle; the central control and the system have each been repaired. | §1 |
| 2 | The web page joystick is pushed and released before it starts to move. | A long link of one question and one answer (browser → computer → WiFi/SSH → motherboard Python → virtual controller → padd), and the WiFi card will queue up | Set the Raytheon G50 Pro to S mode and connect Bluetooth directly to the motherboard. | §2 |
| 3 | Voltage dropped to 5 V | The mobile power supply (PD deception) overcurrent returns 5 V; the adjustable power line is thin, and only 7 V remains from 8 V to the servo. | Change to an adjustable power supply of 8 V, with the current limit turned on to the maximum; the wire should be short and thick. | §3 |
| 4 | The model rushes backwards and falls as soon as it takes over. | **IMU installation deviation: 8.5° forward, 1.75° right** | Calculate the deviation according to simulation, change the IMU and install quaternion | §4 |
| 5 | The duck suddenly loses its strength and cannot get up even after pressing Start. | The line contact of BNO085 is poor, I²C does not respond, robotd determines that the IMU has expired and enters protection. | Re-weld and tie | §5 |
| 6 | Leaning forward when standing on HOME, Start is rejected | The knee is bent 5° to 9° by the body weight at P5 gain. | Press again after standing firm; see you soon §6 | §6 |

---

## 1. There is no response when pressing the web handle: Four reasons are stacked together.

**Phenomenon**: Kissqy central control (R17 v1.0.146) is connected, the data is normal, but there is no response when clicking HOME and Start on the web handle. The central control log writes "Input has expired and has not been sent" or "timed out", and the padd log occasionally has `Failed to open "/dev/input/event4"`. In the early morning, we thought it was just the motherboard that was overheating. We measured it section by section tonight and found that it was due to four reasons:

**How does this road go?**: Browser → Central control (Python on computer) → Each key press**Open a new SSH connection**Forward → on main board `webpad.py`(systemd starts on demand and exits after 2 seconds of idle time) → Create a virtual Xbox controller (uinput) → padd finds a new controller and opens it → padd converts the keys into robotd commands.

| Layer | Measured | Why is it stuck? |
|---|---|---|
| ① SSH login | You have to wait a little longer each time you log in. **3.8 seconds** | Armbian `pam_motd` Run it every time you log in via SSH `/etc/update-motd.d/` The welcome script, where `20-ip-info` 2.9 seconds each |
| ② Central control time limit | Open channel to exceed **0.4 seconds**Just cancel this button press | Just opening a new SSH connection takes 1 to 1.6 seconds, which will never pass. |
| ③ Virtual controller cold start | It takes 0.43~1.6 seconds for webpad to start, and it takes about 1 second for padd to recognize the new controller. | Press and release, the lease of the virtual controller expires in 0.6 seconds, padd has not recognized it yet, and the button is discarded |
| ④ padd opens new device | 80~280 milliseconds after the new controller appears, padd will open it, sometimes it fails. | The system (udev) has not finished registering this new device, and padd will not be retried after it fails to open.**Not a permission issue**: Let padd run as root and it still fails. |

Another side effect: we turned off tofd (did not connect to ToF), after the central control failed to subscribe to ToF**Reconnect every 5 seconds, each time is a complete SSH login**. In 10 minutes, the motherboard was logged in 112 times, and each time it ran a 3.8-second script. Most of the cores were occupied and were also a source of heat.

**What did**:
- Mainboard:`/etc/pam.d/sshd` Comment out `pam_motd.so motd=/run/motd.dynamic` That line (backup `sshd.bak-20261012`). The response time for sending a query via SSH dropped from 3.2 to 4.3 seconds to 0.65 to 0.73 seconds.
- Central control on the computer (local patch of our branch): The time limit is relaxed to 3 seconds; when connected, a frame of empty input is sent first, and the channel and virtual controller are built in advance; added `--tofd-socket ""` Not connected to ToF.
- I tried to make the virtual controller of webpad permanent (it will only return to neutral when the lease expires and will not be destroyed). The behavior was tested, but when I ran the original test of kissqy, I found that it would**Create a "release button" out of thin air**, and padd 's Select is**When released**The force-relief trigger is a safety hazard and has been withdrawn. The motherboard has been replaced with the original version. `webpad.py`.
- **Finally switched to Bluetooth physical controller**, the entire road is bypassed (§2). kissqy also changed the web handle to use robotd directly in V164.

**What you need to learn when building “fool-style web pages” in the future**: The browser is directly connected to the motherboard, without relaying through the computer; push the stream at a fixed frequency, do not ask and answer; the connection is permanent; do not simulate the handle, directly hand over the "speed and steering" to robotd.

## 2. Switch to Bluetooth physical controller (Thor G50 Pro)

Both the official and kissqy designs are**The Bluetooth controller is directly paired with the duck motherboard**(Zero 3W onboard Bluetooth), this is what padd reads. Controller → motherboard Bluetooth → kernel driver → padd → robotd, all on one machine, without going through WiFi and computer.

- It is unrealistic to plug the receiver into the motherboard: the motherboard is inside the head and there is no place to plug it in.
- On the back of Thor G50 Pro **X / S / T / D** The fourth level is to choose the platform, not wired or wireless.**Dial to S (Switch mode)**, the controller will be installed as the "Pro Controller" of Switch, and the motherboard kernel comes with its own driver (`hid-nintendo`), which is also explicitly supported by the official pairing tool.
- Unplug the 2.4G receiver on the computer (otherwise it will be connected to the receiver as soon as it is turned on), press and hold HOME to enter pairing when the computer is turned off, and the light will flash quickly.
- configd is required for pairing (we turned it off for cooling, before pairing `systemctl start configd`).`robotctl pad pair` Automatically search for devices such as "game controllers"; use this when not found `bluetoothctl` Scan and find `Pro Controller`(category 0x2508, icon `input-gaming`), then `robotctl pad pair <Address>`. Once paired, it becomes trusted, and the motherboard will automatically reconnect when the controller is turned on.
- Button: "≡" in the middle on the right = Start (**Return to HOME for the first time, take over the model for the second time**), "⧉" in the middle on the left = Select (relieve force, press it in emergency), left joystick to move.**The definition of 0058: is "low gain, the target position is nailed to the current position, and the posture is still maintained." The comment states that it cannot be loosened, otherwise the head will hit the ground and there will be no posture to ramp in the next stage. So**: The positions of the letter keys in Switch mode may be different from those printed on the controller.

## 3. Power supply: Do not use a mobile power supply. The adjustable power cord should be short and thick.

- **Power bank + PD deception line**: Every time you return to HOME from a paralyzed position, 15 servos exert force at the same time, and the voltage drops to 5 V. The PD mobile power supply will fall back to 5 V when overcurrent occurs, which is the protection of the protocol. The torque and speed of the servo dropped by 30 to 40% at 5 V, and the model could not stand in place; robotd requires the standing posture to be in place (joint error ≤5°, body tilt ≤10°) before the model can take over. If the model is not in place, it will not be allowed to take over. It will return to HOME again, and a large current will flow again, forming a cycle. 5 V has also reached the lower limit for the HAT to reduce the voltage of the motherboard, and the motherboard may restart (kissqy recorded "ZERO will restart after taking a few steps").
- **Adjustable power supply**: Adjust 8.0 V and open the current limit to the maximum. The actual measured static voltage at the servo end is 7.7 V, and the output voltage is 6.98~7.0 V. There is about 1 V off the line, which is too much. The wire should be short and thick (more than 0.75 mm²), and the connector should be tightened.
- Use NP-F550 batteries for the long term.

## 4. "Surge as soon as you take over": How to find the IMU deviation step by step

### 4.1 What does losing control look like?

Video (`duck_rec.py`, 50 Hz) as seen three times:

- The first run lasted for 20 seconds, and the model output reached the joint limit 813 times, almost every beat was full.
- Once**The first 21 seconds are smooth**: Tilt 2° to 4°, rock back and forth slightly, and the leg target is only 5° to 8°; but the left knee needs to be −5°, but actually only reaches −1°, and the servo has been unable to keep up. At 20.9 seconds, when the model wants to take a step, the left hip needs to be +19°, which is actually +5°; after 0.2 seconds, it needs to be +67°, but it is actually −6°; the target is to reach ±100° all the way, which is less than 1 second.**Next**Tilt to 61°.
- At the moment of takeover, the fuselage tilted forward 9.1° (just a little short of the upper limit of 10°). The model had to move its right knee +10° in the first shot and +17° in the next shot. The fuselage started to move after 0.08 seconds.**Next**Up, 0.44 seconds to 87°.

**Pattern: Every time it is "The model thinks it is falling forward → it rushes back to save → it falls back"**, and the more forward the fuselage reading before takeover is, the faster it will lose control.

### 4.2 A few things to rule out first

| What to check | How to check | Result |
|---|---|---|
| Filtering not taking effect? | Read robotd real-time status | Effective: action scaling 0.87~0.90, leg filtering 0.7, head 0.5 (kissqy’s running values). We are running his robotd, only with I²C IMU |
| IMU axis direction and sign are wrong? | 471 rotation samples to test whether the gyroscope and gravity changes satisfy dg/dt = −ω×g (`imu_consistency.py`) | The degree of agreement is 0.961. It is the most consistent combination as it is, and there is no inverse match. |
| The sign of joint speed is wrong? | Angle difference vs speed reported by robotd (`vel_consistency.py`) | 14 joint correlation coefficients +0.58~+0.76, all positive |
| IMU has four directions, right? | Hold the duck and tilt it 20° forward, backward, left and right (`imu_tilt_check.py`) | Front +33°, rear −20°, left −28°, right +36°, the gyroscope directions are also correct. |
| Wrong joint direction? | — | If it’s mismatched, the first 21 seconds won’t hold up at all. |

All correct. But "direction pair" is not equal to "zero point pair".

### 4.3 Key clue: What is zero point?

Official training code (`microduck_rl` of `microduck_velocity_env_cfg.py`) There is a line of comments:

> `IMU_ORIENTATION_RANDOMIZATION_ANGLE = 6.0` …… zero-centered (random axis) — trains tolerance to misalignment *magnitude*, NOT a pitch bias. **The real board's systematic ~5° pitch offset is corrected at the source in the runtime (imu-pitch-offset), not here.**

Meaning: training only practices “how many degrees of random deviation can be tolerated”,**The fixed pitch deviation needs to be calibrated on the real machine.**, the official duck itself has a systematic deviation of about 5°.

Another look at simulation: MJCF’s `STAND` The key frame is the HOME posture (hip ∓26.2°, knee ∓0.3°, ankle ±26°...). At this time, the body quaternion is the unit quaternion.**IMU reading is exactly 0°: During model training, "Station HOME" = "Flexible Horizontal"**.

When we installed the IMU in the early morning, the station HOME read 4.95° from vertical. At that time, we thought that was the original posture of the duck. We only verified the direction and marked the parameters as "verified".**Missed zero point**.

### 4.4 Use simulation to calculate the "should tilt" and deduct the IMU deviation

When the real phone is in HOME, the knees are often bent several degrees, and the body will**Really**Lean forward a little, don’t take the entire reading as a deviation. Method:

1. Get the 15 joints of the real machine station HOME when it is at rest**Actual angle**(`capture_home.py`);
2. Put in the official MJCF: with `STAND` The foot posture of the key frame is a reference for "flat to the ground". After replacing it with the joint angles of the real machine, it is required that the left and right soles of the feet are still flat to the ground, reverse the body posture, and read the gravity of the IMU site (`sim_home_tilt.py`, kinematics, counting in milliseconds);
3. The IMU reading minus "should" is the IMU installation deviation.

| Standing posture | According to the joint angle, the fuselage should | IMU read | Deviation |
|---|---|---|---|
| Knee in place (HOME < 1°) | forward +0.4°, right +0.2° | forward +8.6°, right +1.9° | **forward +8.2°, right +1.7°** |
| Knee collapse 6°～9° | forward +8.1°, right −0.2° | forward +16.9°, right +1.6° | **forward +8.9°, right +1.8°** |

The calculated deviation between the two stances is only 0.7°, indicating that the deviation is caused by the module itself being installed crookedly and not by the stance.

### 4.5 Change IMU installation parameters

robotd’s convention (`duck-control/src/imu.rs`): Install quaternion M Yes `[w,x,y,z]`, describing the rotation of "sensor → body", the gravity in the body = M acts on the gravity measured by the sensor. The compensation is to multiply the front by a small rotation:**M′ = C ⊗ M**, C pitch deviation around the fuselage +Y rotation, roll deviation around +X rotation (`imu_mount_fix.py`).

- Use two sets of data to do least squares: pitch 8.54°, roll 1.78°, residual 0.35°;
- It turns out `[0.5, 0.5, 0.5, 0.5]`(just change the axis) → new `[0.454164155, 0.544101455, 0.527409117, 0.468538313]`;
- Write in `/etc/robot/feetech-ft5/hd1910-calibration.toml` of `["imu_mounts"."bno08x"]`(Backup `.bak-20261012-imu8deg`), **In the unloading state**Restart robotd;
- Retest (standing HOME, left knee collapsed 3.3°): should have forward lean +2.0°, actual measurement +1.4°;**Residual deviation −0.55° / −0.47°**.

### 4.6 Why does the reading change?

The same station is HOME, the joint angles are almost the same, the IMU forward tilt reading is first 5.2°, then 8.6°, a change of 3.4°. The joints have not changed but the reading has changed, most likely**The IMU module itself has been touched**: I dropped it several times and pressed the IMU line once. The printed parts will bend due to force, the steering wheel will be loose, the ground will be uneven, and there will also be a difference of one or two degrees.

So **The IMU module must be fixed**. After a hard fall, touching the IMU, or changing the cable, take a minute to recheck according to §4.4. If the deviation exceeds 1° to 2°, recalibrate.

## 5. The IMU module has poor contact: robotd determines that the IMU has expired, and the duck directly unloads its force.

**Phenomenon**: The duck suddenly went soft, and the response when pressing Start was "Nothing to start" (status Limp),`robotctl health` Display `orientation frozen — N stale reads`. robotd log:`trunk IMU reader fault … SHTP header: No such device or address (os error 6)`.

**Reason**: `No such device or address`(ENXIO) is the I²C address not responding, BNO085 "disappeared" from the bus. robotd regards the IMU not updating as a read failure, and if it fails continuously, it will enter protection and offload force, which is correct in itself. Our driver can recognize itself again after IMU recovery (`BNO08x identified`), no need to restart robotd.

**How to determine if there is poor contact?**(`imu_fault_ctx.py` Reconcile each disconnection with the current state): The servo voltage was between 7.3 and 7.5 V when the disconnection occurred 77 times, which was not a power supply drop; most of them occurred when walking or shaking the body, and there were also a few times when it was completely stationary, indicating that a certain point had become loose; the disconnection occurred in waves, disconnected, restored, and disconnected again within ten seconds. The user checked that it was indeed a poor contact. After re-soldering and binding, the IMU expired in 1010 shots and 0 shots.

**What to do**: The wires of the IMU module should be soldered or used with plugs with locks, and hot melt glue should be used at both ends for stress relief. If the thread is going to pass through the neck, leave enough margin. Be close to the module when welding, and recheck the zero point according to §4.4 after welding.

## 6. Your knees collapse when you stand on HOME

**Phenomenon**: Press HOME again, sometimes the two knees are in place, and sometimes they are bent by 5° to 9° (left knee +8.3°, right knee -6.2°, the left and right signs are reversed, which is a mirror installation, and they actually collapse in the bending direction), and the body really leans forward, up to 17°. Robotd requires that the joint error before taking over is ≤5° and the body tilt is ≤10°. If this is exceeded, the model will not be allowed to take over and will only return to HOME.

**Reason**：HOME uses the P5 gain during training (BAM parameter in kissqy deployment contract), which is soft and has the highest knee load-bearing. The way you stand down is different (whether you hold your hands or not, whether your feet are flat or not), and the final stopping position is also different.

**What to do**: First place it on a flat ground, take your hands away, wait for it to stand firm on its own, and then press Start a second time. Changing the gain will deviate from the training conditions and is not recommended for this purpose.

## 7. The first alternating steps

After calibrating the IMU and soldering the wires, push the joystick three times (`walk_report.py`):

| Command | How long has it been pushed? | Alternate knee swings | Change legs | Body tilt | Falling to the ground |
|---|---|---|---|---|---|
| 0.14 m/s | 5.0 s | 24° | About 11 times | −0.7°～+1.6° | No |
| 0.14 m/s | 2.5 s | 21° | about 8 times | −1.1°～+1.6° | No |
| 0.21 m/s | 6.3 s | 39° | about 26 times | −1.0°～+3.4° | No |

The two legs alternate rhythmically, and the larger the command, the more obvious the swing. The user's feeling is that the effect is "so-so": it can't be seen in the video how far it has gone. reminder from kissqy:**The soles of the feet need TPU**, if the hard plastic soles slip on the ground, they will stand still. In the parts list in Episode 1 of Mechanical Walker Robo's assembly video, the foot component includes "foot plate/anti-slip pad".

## 8. Not yet resolved

- **Heat dissipation**: The services are all shut down and the SSH storm is removed. After running the model for about 10 minutes, the CPU still reaches 85°C and drops to 408~600 MHz. When robotd runs a model, it takes up 30% to 46% of a core, and the motherboard cannot dissipate heat in the head shell. Open holes and add air ducts.
- **The temperature of the mouth servo is 60~70°C when standing**, much higher than the average of other servos (41°C). It may be that the closed position has reached the mechanical limit. Check the zero position of the mouth.
- **Filter A/B**: No filtering is added during model training (deployment contract `action_filter.enabled = false`, 1/1/1), kissqy runs with 0.9 / 0.5 / 0.7. After the IMU calibration tonight, I still used the latter, and there was no comparison.
- **forward speed**: robotd's odometer is not counting. Mark the ground and take video.

## 9. What was changed on the motherboard tonight and how to change it back?

| What was changed? | Why | How to restore |
|---|---|---|
| `/etc/pam.d/sshd` Comment `pam_motd.so motd=/run/motd.dynamic` | SSH login no longer runs the 3.8 second welcome script | `cp /etc/pam.d/sshd.bak-20261012 /etc/pam.d/sshd` |
| `duck-quiet.sh quiet`: off btd, configd, gamesir-xboxd, updaterd, robot-boot-check.timer | Not needed for walking, cooling down | `sudo bash duck-quiet.sh restore`(Temporarily when pairing the controller `systemctl start configd`) |
| `hd1910-calibration.toml` of `["imu_mounts"."bno08x"].quat` | IMU zero point calibration (§4.5) | Backup `hd1910-calibration.toml.bak-20261012-imu8deg` |
| `/etc/systemd/system/duck-rec.service` | Automatically record 50 Hz status and voltage and temperature when starting up. `/home/duck/r17/rec/` | `systemctl disable --now duck-rec` |
| Bluetooth pairing `Pro Controller 98:B6:E9:04:1F:9E` | Solid handle | `robotctl pad forget <Address>` |
| `webpad.py` After trial modification, it has been replaced with the original version. | — | Original backup `webpad.py.orig-20261012` still |
| padd temporary configuration running as root | Tried, invalid | Deleted |

The central control patch on the computer is in the kissqy branch `hd1910-trunk-imu-i2c` Workspace (local).

## 10. Scripts used

Everybody is here [`tools/radxa/onboard-analysis/`](../tools/radxa/onboard-analysis/), read-only, see the README there for instructions. The complete steps for zero point calibration of the IMU are also written there.

## 11. Next step

1. **TPU sole**, mark the distance and speed on the ground (Supplement 10-14: Our soles are actually TPU 95A, which is a bit hard, see [10-14 Day Record §6](HD1910-20261014-daytime-simulation-diagnosis-and-relaxed-parameters.md#6-sole-friction-and-soles));
2. **Manual Calibration Tool**: Make §4.4 into a push-button process (direction check + stance zero point, calculate and give new parameters, write after confirmation, log every time). When stationing HOME, the background will calculate the deviation incidentally, and will prompt if it exceeds 2°.**Do not change automatically**: The duck may be supported by hands and standing on a slope;
3. **Filter A/B**: 1/1/1 and 0.9/0.5/0.7 run once each, shaking and stepping than standing;
4. Heat dissipation, mouth servo;
5. Kissqy's one-click mirroring R1: Our V1.12 needs to be replaced by the Raisa boot version ([`kissqy-r1-v112.sh`](../tools/radxa/kissqy-r1-v112.sh)). His image only recognizes the bus IMU small board, and the BNO085 module cannot be used. Either burn his IMU firmware to our imu_to_dxl small board, or move the I²C IMU patch to his public V164 source code;
6. Preparation for replacing LSM6DSV16X with HAT J5: J5 is I2C3 (40-pin 3/5 pin) and needs to be added `i2c3-m0` overlay, at the cost of USB-C no longer negotiating PD. C1 version HAT already has aic3104 (0x18) and BMI088 (0x19 / 0x68) on this line, LSM6DSV16X uses 0x6A / 0x6B, no conflict. robotd `lsm6dsv16x` Reading method only tested on analog bus.
