# Debug log

**Translated reference**

> **Current status: The HAT has arrived and is plugged into the motherboard; currently running the official Renesas B1, Wi-Fi / SSH is normal, and 1920×1080 images have been captured after adjusting the camera cable.**
> Last updated: 2026-09-28. The current official system is used for camera comparison and has not yet resumed project operation; the original Armbian has not yet been retested with correct wiring.

[Build log](BUILD-LOG.md) Remember**Machinery**: Printing, trial assembly, tolerance.
This note is**Electrical and Software**：First**Step-by-step instruction manual**(How to assemble, receive, and test the goods after receiving them), the following is**Process by Date**(What you did, what you saw, what’s next).

The concluding pitfalls are sorted separately in [Trampling on pit records](TROUBLESHOOTING.md). What are boards and chips and why are they chosen? [Getting Started with Hardware](docs/hardware-getting-started.md).

---

## Progress

| Date | Stage | Status | Remarks |
|---|---|---|---|
| 2026-09-10 | Servo + debugging board arrived | ⚠️ Encountered a problem | The TTL port of the debugging board does not match the 2.0 mm line of the servo |
| 2026-09-12 | The main control, ToF, battery, battery compartment, SD card, pin header, and camera are all in place | ✅ Complete | The pin header is soldered to Radxa |
| 2026-09-12 | Servo mechanical parts | ✅ Complete | **There are structural differences between HD-1910 and XL330**, can be adapted after modification and reprinting |
| 2026-09-13 | 15 pieces with ID | ✅ Complete | Use the cut servo cable to fly to URT-2, match each one |
| 2026-09-13 | Rack pass bus (URT-2 ↔ Radxa) | 🔨 in progress | Power supply 7.4V goes into URT-2, USB goes into Radxa host port |
| 2026-09-16 | Power on the main control bare board | ✅ Complete | No exception |
| 2026-09-16 | Main control flash (2G board / microSD) | ❌→✅ | The Armbian official image cannot be started (bootloader) on the V1.12 board. It will be started on 09-17 after changing to Rysa to boot, see below. |
| 2026-09-17 | Official script setup-board / migrate-network / install | ✅ Complete | ttyS2, NetworkManager, ONNX Runtime, daemon 0.13.0 |
| 2026-09-17 | 15 pieces on the bus (URT-2 ↔ computer) | ✅ Complete | 0 timeout 0 verification error, 15 synchronous readings 4.8 ms; what stuck for an hour is URT-2 power-on sequence |
| 2026-09-17 | Web debugging station `tools/servo-web/` | ✅ Complete | Slider, posture, sequence, 3D following, center of gravity display, register export |
| 2026-09-18 | Zero calibration, standing posture, shrink up ↔ stand up sequence | 🔨 in progress | Able to stand up and sit down by oneself ([Video](assets/first-power-on-2026-09-18.mp4)); there are still 4 zero positions that need to be recalibrated, and the 4 in the opposite direction need to be turned with page ± |
| 2026-09-17 | `imu_to_dxl` Board arrival, power on | ✅ Complete | 3.3 V OK. J4/J5 seat spacing**Shell does not match Feetech wire**, cut off the shell to insert, v2 replacement seat |
| 2026-09-22 | `imu_to_dxl` Feetech protocol firmware 0.2.0 | ✅ Desktop verification / ⚠️ True bus to be tested | The development board has been burned into the development board and the IMU is working; see the acceptance boundary[Firmware Description](hardware/imu_to_dxl/firmware/) |
| 2026-09-28 | HAT arrives, plugged in and motherboard powered on for debugging | 🔨 in progress | Check the motherboard → camera item by item; not HAT audio, servo bus and load acceptance |
| 2026-09-28 | Corrupted replacement and alignment of ID 21 | ✅ User confirmation | The original nozzle ID 34 servo is changed to ID 21. The user uses FD to confirm 2048 the calibration is successful; the nozzle is temporarily missing. |
| 2026-09-28 | Official B1 image comparison | ✅ Complete | Wi-Fi / SSH tested, enable Radxa Camera 8M overlay |
| 2026-09-28 | Camera recognition and image extraction | ✅ Short-term collection passed | Read after adjusting the wiring `0x0219`, 40 frames 1920×1080; continuous frame rate and project integration to be tested |
| — | Do not use HAT, connect the flying line to the main control | 📋 Alternate plan | Currently, the HAT that has arrived is taken first, and the flying line file is retained. |

Legend: 📋 Planning · 🔨 In progress · ✅ Completed · ⚠️ Problem encountered · ❌ This road is blocked

---

## What you have on hand

| Stuff | Quantity | Status |
|---|---|---|
| Feetech HD-1910-C001 | Original purchase 15 | The original ID 21 is damaged, and the mouth ID 34 is moved to ID 21; the current mouth is temporarily missing, and "15 all online" cannot be used as the status quo. |
| FE-URT-2 debugging board | 1 | ✅ Arrival 2026-09-10 |
| Radxa Zero 3W 2 GB (bare board, no eMMC) | 1 | ✅ Arrival 2026-09-12,**Pin header has been soldered** |
| Radxa Zero 3W 8 GB + 64 GB eMMC | 1 | 📦 End of the month |
| NP-F550 battery + battery compartment | — | ✅ Arrival 2026-09-12 |
| VL53L8CX ToF | 1 | ✅ Arrival 2026-09-12 |
| Radxa Camera 8M219(IMX219) | 1 | ✅ Officially identified and mapped under B1, 2026-09-28 |
| RPI Robot HAT | 1 | ✅ Arrived and plugged in; each peripheral function is debugged one by one |
| High endurance microSD | — | ✅ Arrival 2026-09-12 |
| 2×20 pin header | — | ✅ Arrives and welded |
| `imu_to_dxl` PCB + SMT | 5 | ✅ Arrival 2026-09-17, ¥629.72; power on 3.3 V is normal, there is a problem with the connector packaging |
| Card reader, 5 V step-down module | — | ✅ Arrival 2026-09-16 |
| Adapter cable, half-duplex adapter board | — | 📋 Awaiting purchase (URT-2 will be installed on the bench first) |

---

## Where is the Feetech information?

Local `Feetech-HD1910/` Only specifications PDF, DWG, STP.**The software and manual are on Gitee, not on the official website**:

| What do you want? | where |
|---|---|
| **FD debugging software** + **CH340 driver** | **In the repository are:[`tools/feetech/`](tools/feetech/)**(FD 1.9.8.5 + driver, MIT, with sha256). original source [gitee.com/ftservo/fddebug](https://gitee.com/ftservo/fddebug) |
| Routine/Communication Protocol/Memory Table | [gitee.com/ftservo](https://gitee.com/ftservo) Each repository |
| Official website software page (standby) | [feetech.cn/software.html](https://www.feetech.cn/software.html) |
| Getting Started Tutorial PDF | [Look here first-starting tutorial](https://www.feetech.cn/Data/feetechrc/upload/file/20220618/%E5%85%88%E7%9C%8B%E8%BF%99%E9%87%8C-%E5%85%A5%E6%89%8B%E6%95%99%E7%A8%8B2-1.pdf) |

---

## Servo configuration · Step by step after receiving the goods

**target**: 15 pieces of HD-1910. Set the ID for each piece, turn on the protection, and label it. When you pick it up during installation, you will know which joint it is.

### What is needed

| Stuff | Description |
|---|---|
| HD-1910-C001 × 15 | Factory ID **All 1** |
| FE-URT-2 debug board + USB-C cable | Use the two white 3-pin ports on the left (silk screen `TTL-Bus`, `G V1 S`). The 4 pins on the right are RS485 and are not used. |
| A cut servo cable | The port of the debugging board and the servo 2.0 mm line**Unable to plug in**, must fly line. 15 sacrifice one |
| Power supply | Choose one of three, see step 3.**If only equipped with ID, USB is enough** |
| Software | [`tools/feetech/`](tools/feetech/):FD 1.9.8.5 + CH340 driver, Windows |
| Multimeter | Measure voltage and check line sequence |
| Label paper + pen | Used in step 7 |

### Step 1 · Install the software

```
1  Plug in URT-2 → Appears in ”Port” in Device Manager USB-Enhanced-SERIAL CH343 (COMx), Write down the number
   URT-2 Yes CH343, Win10/11 Comes with its own driver, no need to install it. Just pretending not to show up tools/feetech/CH340_URT.rar(Old style URT-1 use)
2  Unzip tools/feetech/FD1.9.8.5(250729).7z → Run directly without installation
```

### Step 2 · Fly Line

Cut a servo cable with a 2.0 plug on one end and three bare wires on the other end.**Know the foot number, not the color**:

```
Servo cable                       URT-2
feet 1  Signal / TTL    →    S     Solder to the white hole on the back of the board S On the solder joint of the foot (temporary: tin the wire end and insert it into the white hole S hole)
feet 2  Vcc             →    V1    Blue terminal block
feet 3  GND             →    G     Blue terminal block
```

- **The middle one must be V**, Feetech and Dynamixel are consistent on this point - V will burn if it is placed incorrectly
- S and G are connected reversely**Will not burn**, just can’t be found, just swap it
- Pin 1 has a small triangle or notch mark on the plug, or look at the silk screen next to the socket on the servo body.

### Step 3 · Power on

**The dial on URT-2 is for TTL signal level (3.3 / 5 V) selection, not power supply switching.** Dial 5 V (HD-1910 recognizes 2–5 V, large margin).
There is 5 V on the V1 terminal when USB is plugged in (actual measurement 2026-09-12). 2026-09-17 I checked the manufacturer’s information: URT-2 has two terminals.**V1 is the external power input for the TTL bus, nominal DC 4.8–12 V**;V2 is RS485, DC 12–24 V. The wiring photo in the URT-1 manual shows USB and external power connected at the same time. Since the specification allows 12 V to enter V1, there cannot be a direct connection between V1 and USB 5 V. It should be diode isolation, and the 5 V is sent to V1 only when USB is plugged in separately. So both ways of connection work:

| What to use | How to connect | When to use |
|---|---|---|
| **USB 5 V** | Connect nothing, V1 comes with 5 V | **Assign ID and change parameters**. HD-1910 operates from 4 V and is sufficient at no load |
| Adjustable switching power supply / battery → **V1 terminal** | + enters V1, − enters G, and the servo cable is directly plugged into the TTL-Bus port. Manufacturer's standard connection method | 15 pieces together, stand |
| Adjustable switching power supply/battery → servo | + is directly connected to the servo V, − is connected to the servo G **and** G (common ground) of URT-2, V1 is empty | When you don’t want the current to pass through the terminals and wiring of URT-2 (15 locked rotors can reach more than ten amps, the terminal is marked 6 A) |

⚠️ Don’t exceed 8.4 V, that’s the upper limit of HD-1910, not URT-2.

⚠️ **Power-on sequence: plug in USB first, then power on the servo.** If reversed, the bus will be pressed at 2.1 V and no one will respond. See[Trampling records · Tools](TROUBLESHOOTING.md#tools).

**Do not perform stall testing on a fully charged 8.4 V battery** - That's the HD-1910 voltage limit, zero margin.

### Step 4 · Search for servo

```
1  FD The first choice 1 Written down step by step COM Mouth
2  Baud rate 1000000
3  Click ”Open”’
4  Only connect one servo (the one with good flying line))
5  Click ”Search”’→ Appear in the list ID 1, Model HD-1910
```

Cannot be found, check in order: Is the driver installed → Is the COM port selected → Is the baud rate 1000000 → Is the S line contact good (temporary jack is the most suspicious) → Is S/G reversed.

### Step 5 · Change parameters

Switch to the "Programming" page (EPROM).**Change these items for each piece, but don’t touch anything else:**

| Parameters | Factory | Change to | Why |
|---|---|---|---|
| **ID** | 1 | **Press the table** | Press this ID to find the joint during official operation |
| **Overcurrent protection** | Off | **On** | It is common for the engine to stall after installation. If it does not turn on, it will burn the servo. |
| **Overvoltage protection** | Off | **On** | 8.4 V full power falls within the 4–10 V window and will not trigger falsely |
| Overheating protection | On (80℃) | Not moving | — |
| baud rate | 1 Mbps | Not moving | It is what the official wants when leaving the factory. |
| Operation mode | Mode 4 Pure Position PD | Not moving | Exactly what reinforcement learning needs |
| Return delay | 0 | Not moving | This does not work on STS series |
| Median | — | **Recalibrate during installation** | After the whole machine is installed, use the debugging bench to calibrate it according to the official folding method (see the section "Can the folded version be used as a calibration reference" before step 9). FD's "median calibration" will only treat the current position as 2048 and can only be used when the legs are straight. |

Click "Save" after making changes.

**ID comparison table** —— from upstream `duck-control/src/model.rs`, the comment says that the value is "measured against the hardware":

| ID | Joint | ID | Joint | ID | Joint |
|---|---|---|---|---|---|
| **10** | Right hip yaw | **20** | Left hip yaw | **30** | Neck pitch |
| **11** | Right hip roll | **21** | Left hip roll | **31** | Head pitch |
| **12** | Right hip pitch | **22** | Left hip pitch | **32** | head yaw |
| **13** | Right knee | **23** | Left knee | **33** | head roll |
| **14** | Right ankle | **24** | Left ankle | **34** | Mouth |

**Notation**: Tens place = part (1 right leg · 2 left leg · 3 neck), units place = counting from the trunk to the end (0 hip yaw → 4 ankle).
ID 200 Yes `imu_to_dxl` The board is programmed in the firmware and is not configured here.

> Temporary status of this machine (2026-09-28): The servo of the original nozzle ID 34 has been moved to ID 21. The user confirms that the FD center position is calibrated to 2048; the nozzle position is temporarily missing. The above table is still the design ID allocation. Please check the actual online ID before restoring the bus later. You cannot directly start the action based on the historical 15 all online IDs.

### Step 6 · Verification

```
1  Power off (unplug USB Or turn off the power)
2  Power on again
3  Click ”Search” again’→ new ID It’s only written in when it appears.
```

Don’t skip this step, the EPROM parameters need to be powered off and restarted to determine.

### Step 7 · Label, Next

Tag writing**joint name + ID**(eg "Left Knee 23"), don't just write numbers. 15 look exactly the same.
Pull it out, replace it with another one, and go back to step 4. One takes about two minutes.

### Step 8 · Watch it turn (optional)

After searching for the servo, click it on the home page and pull the position slider and it will rotate accordingly. USB 5 V can transfer without load but has no power; when connected to 7.4 V, it is the real working condition.

### 2026-09-17 · The first time the whole machine is connected to the bus, remember a "shrink up" posture

URT-2 + web debugging station (`tools/servo-web/`) Read all 15 installed ducks for the first time: 0 timeout 0 parity error, 7.2 V, 30–40 °C. After zero calibration, the torque is fully turned off, the duck lies down and its joints naturally hang to the bottom. What you read is its "shrunk up" posture. There is `tools/servo-web/poses/Shrink up-2026-09-17.json`:

| ID | Joint | Servo value | Relative zero position |
|---|---|---|---|
| 20 | left_hip_yaw | 2084 | +3.2° |
| 21 | left_hip_roll | 1997 | -4.5° |
| 22 | left_hip_pitch | 772 | -112.1° |
| 23 | left_knee | 1058 | -87.0° |
| 24 | left_ankle | 2247 | +17.5° |
| 30 | neck_pitch | 1473 | -50.5° |
| 31 | head_pitch | 1094 | -83.8° |
| 32 | head_yaw | 2059 | +1.0° |
| 33 | head_roll | 2012 | -3.2° |
| 34 | mouth | 2047 | -0.1° |
| 10 | right_hip_yaw | 2018 | -2.6° |
| 11 | right_hip_roll | 2109 | +5.4° |
| 12 | right_hip_pitch | 3195 | +100.8° |
| 13 | right_knee | 3032 | +86.5° |
| 14 | right_ankle | 1782 | -23.4° |

Two things can be seen: the hip pitch and knee pitch of the left and right legs are mirror images (left −112° / −87°, right +101° / +87°), which is consistent with the convention in MJCF that the left and right legs have opposite positive directions; the neck −50° and the head −84° mean the head hangs down to the chest. This set of numbers can be sent directly as a "storage posture" in the future.

### 2026-09-18 · How to move from shrinking to standing (correct answer to the official model)

use `tools/servo-web/model/model.json`(Finely adjusted official MJCF) For the correct answer, the conditions are: the soles of the feet are not tilted forward and backward, and the front and back positions of the sole points are the same as the official stance. The result is a straight line:**hip = −26° + knee/2, ankle = +26° + knee/2**(Left leg; right leg all have reverse numbers, model convention). The legs are too short (thigh 42 mm, calf 49 mm), the knees can be bent to +60° and the torso can only be lowered by 3 cm.

| Knee (model convention) | Hip | Ankle | Torso than standing posture |
|---|---|---|---|
| −60° | −56° | −4° | Height 10 mm |
| 0° | −26° | +26° | 0 (official stance) |
| +30° | −10° | +40° | 16 mm lower |
| +60° | +6° | +54° | Low 33 mm |

**Center of gravity (using quality of official robot_walk.xml)**：The whole machine weighs 744 g, the sole of the foot is 34 mm in front of the foot site and 20 mm in the rear. When standing, the center of gravity is projected 34 mm away from the toes and 20 mm away from the heels; the entire path from squatting (knee + 60) to the standing position is more than 17 mm; the head and neck center of gravity only moves 2.4 mm for every 10°; for every 5° forward tilt of the hip (the ankle is reversed 5° to keep the foot flat), the feet are moved forward, and the toe allowance is +5 mm. According to the model, stand slowly and do not fall forward. If the real machine falls over, first check the zero position deviation (right hip 27°, left ankle 28°) and whether the battery is installed. In the 3D page, the center of gravity projection (green dot + dotted line) and the two-leg support area are now drawn in real time. When the support area is outside, it turns red, and the margins in the four directions are reported in the lower right corner.

**If the direction of the joints of the real machine is different from that of the model, use the ± button on the page to turn it.**：2026-09-18 Looking at the shrunken photo core, the knees (23, 13), neck pitch (30), and head pitch (31) are reversed, and the ankles are to be tested. What is written in the sequence file is the relative angle agreed upon by the model, which is converted by ± before publishing the page.

From the sequence of standing up (hip −112 / knee −87 / ankle +17) to standing up, the sequence "stand up" on the page is made (`poses/stand up-Sequence.json`):

1. Raise head for 1 s: Pitch the neck and head to +20°. The head accounts for one-third of the weight of the entire machine, so it should be brought to a standing position while the body is still sitting on the table.
2. Stretch the legs and keep the feet flat for 3 seconds: Based on the standing posture of the real machine, knee +60 / hip +30 / ankle +30 (model agreement, left leg; right leg reverse number). Turn your feet from behind to under your body and step on the table, and your body will be lifted about 9 cm. This step is the most critical, and it is the first time you do it with support.
3. Stand straight 2 s: Follow the line between feet flat to the official stance. Three corners change linearly at the same time, the feet are flat throughout, and the height only increases by 10 mm.

A "transition time" is added to the page: all postures, stances, and return to zero positions are linearly interpolated from the current actual position, and are written synchronously at 20 Hz, no longer jumping at once. The premise is that the direction of the servo is consistent with the model (to be checked 8). First, test No. 22 in the negative direction to see if the thigh is lifted forward.

### 2026-09-22 · Can shrinking be used as a calibration benchmark (official model precise grid intersection)

Discussion in the group: The official zero position is to straighten the legs, and there is no reference point when holding the pendulum in the air, and it will fall after one or two degrees; can it be used as a benchmark when holding it in a pinched position? Use the official model to move each leg joint in the folding direction until the parts hit it (fcl precise mesh, no convex hull required,[`tools/fold_contact`](tools/fold_contact/)):

- against the joints**Both feet and ankles**, is not the limit of the joint itself, so where it stops is related to other joints: the knee touches the hip at 70.7° when the hip is 0°, and the hip touches 89.6° when the hip is 90°.
- **Ankle is not locked when retracted**, after the knees and hips are folded to the bottom, there is still about 20° of movement, and the ankle cannot be adjusted when it is retracted.
- The knee of the official FOLD (hip, knee ±90°) is almost the contact point. 1.57 rad (89.95°) will cause the ankle to push into the thigh servo by about 0.36° (the contact is at 89.59°); the "retracted" left knee saved in 9/20 is converted to about 88°, which matches this contact point.
- FOLD’s neck/head pitch is 57°,**Not a point of contact**: After the legs are folded, the back of the neck needs to be turned to 66.6° before the neck servo touches the torso shell. At 57°, both front and rear are free.
- This is the original geometry of XL330. Eight parts have been modified for the free version. You need to use the free version model to calculate or measure it in SolidWorks.

Analysis conclusion: The contraction can only be used as a reference for the hips and knees, and the swing method must be memorized. The zero point is still the official 2048, and the official code and policy do not need to be compensated - the shrinkage is just a reference point, not a new zero point.

**The final approach**(Basic "Official folding (head and neck straightening)" of the debugging bench since 0.14.0, revised according to review in 0.15.0):

- The legs are swung according to the official FOLD: the knees are folded to the ankles and just attached to the thigh servo (the parts are supported, the same every time), the hip pitch is swung to be perpendicular to the torso using a square ruler, the hips yaw / roll, ankles 0°
- The head and neck are not in the official FOLD position of 57° (not a contact point and cannot be positioned accurately with the eyes), but instead are straightened: the neck is upright, the head is looking straight, and the mouth is closed.
- **15 pieces marked together**, the torque is turned off by hand. Target: ±1 when all −1, 22 / 23 = 1025, 12 / 13 = 3071, and the rest 2048; write into the servo EEPROM (0x0B with target value = "The current position is this reading"), the zero point is still the official 2048
- Calculated by pressing the official 1.57 rad knee, the actual swing to the contact point is 89.59°, the zero point difference is about 0.36° (4 steps), ignore
- The confirmation box lists "Now → Write, how many degrees difference"; if the difference is more than 30°, confirm again.**Don’t stop**: When installing the steering wheel, the steering wheel will be off by 180° after half a turn, and the calibration will correct it. If the direction ± is reversed, it will be off by about 180°. It is wrong to calibrate it in that way. First, break it with your hands to see the 3D steering core ±
- After calibrating the torque, it is still off. If you open it by hand and then turn it on, the torque will not jump (0.15.0, before turning on the torque, aim the target at the current position)

### Step 9 · Installation, reset, and test trip

**What is zero point?**:Robot**Stand upright**Posture - legs are straight pillars, feet are flat, neck is straight, and head is looking straight. This is the position of all joints = 0 in MJCF, corresponding to the servo **2048**.

**The stance is not zero point.** Official standing pose (`DEFAULT_POSITION`) is the offset added from zero: hip pitch ±26°, ankle pitch ∓26°, neck and head pitch +20°. This is a matter of software,**Don’t correct your stance to 2048**.

**How to do each joint**:

```
1  servo FD Go to first 2048, Reinstall the steering wheel (the gear position of the steering wheel is not aligned correctly, the error will be returned to the next step))
2  Move the joint to the ”straight” position and support it with your hands
3  FD Programming page →‘Median calibration’→ The current position is defined as 2048(or `tools/servo-web/` The ”neutral calibration” button of the web debugging platform, after installation, hold it straight and click it again, the same command)
4  Locking screw
5  FD from 2048 Slowly pull it to the upper and lower limits of the table below to see if the structural parts touch or the wires are pulled.
6  Touch and note the actual angle of that one —— It is normal to be smaller than the software limit. That is the real stroke of this machine.
```

**Schedule** —— from MJCF `robot_walk.xml` of `range`, this is**Software limit**, we have to try to see if it can be done mechanically. HD-1910 is 4096 steps / 360°, 1° ≈ 11.4 steps:

| ID | Joint | Itinerary | Servo value (2048 is zero) |
|---|---|---|---|
| 10 / 20 | hip yaw | Right −30 ~ +25° Left −25 ~ +30° | Right 1707 ~ 2332 Left 1764 ~ 2389 |
| 11 / 21 | hip roll | ±22° | 1798 ~ 2298 |
| 12 / 22 | hip pitch | ±90° | 1024 ~ 3072 |
| 13 / 23 | Knee | ±90° | 1024 ~ 3072 |
| 14 / 24 | Ankle | ±90° | 1024 ~ 3072 |
| 30 | neck pitch | −90 ~ +60° | 1024 ~ 2731 |
| 31 | head pitch | ±90° | 1024 ~ 3072 |
| 32 | head yaw | ±170° | 114 ~ 3982 |
| 33 | head roll | ±25° | 1764 ~ 2332 |
| 34 | Mouth | −5° (closed) ~ +30° (open) | 1991 ~ 2389 |

Hip yaw left-right asymmetry is a mirror image - both legs turn outward 30° and turn inward 25°. The mouth is not in MJCF (the policy does not control it), the scope comes from `model.rs` of `MOUTH_CLOSED / MOUTH_OPEN`.

⚠️ **Which side is the positive and negative direction? It depends on the direction of the servo.**, each star has a direction and offset in the official runtime (`motor.rs`, the comment says it is "measured against the hardware"). When trying to interfere, just pull it all the way in both directions, regardless of the symbol.

---

---

## No HAT · Connect the flying line to the main control

**Written separately → [docs/hatless-build.md](docs/hatless-build.md)**. Many people think that HAT proofing is too expensive, so this is an alternative: a ¥70 module, step by step, and which step will burn things.
Just record what happened when doing it.

---

## 2026-09-10 · The servo and debugging board arrived

**What arrived?**: 15 HD-1910-C001, a FE-URT-2 debugging board (USB-C, TTL and RS485 ports are available).

**First question**：The original cable of the servo is **2.0 mm 3P**(AMP2.0-3P written in specifications), the two white TTL ports on the left side of the debugging board**It’s bigger than this and can’t be inserted.**. The board does not have a port for 2.0.

**What to do**：Buy "Servo Adapter Cable 2.0 to 2.5 3P". While waiting for the wires, you need to cut two wires butt-weld them.
`imu_to_dxl` J4/J5 of the board is PH 2.0 mm, which is matched with the servo cable.**Unaffected** ——It’s just that the interface of this debugging board is wrong.

**Next step**: The adapter cable has been assigned ID one by one.**Take one at a time**(Factory IDs are all 1), label after modification.
Conveniently turn on the over-current and over-voltage protection of each chip (factory default is off). The baud rate and operating mode are correct from the factory and do not change.
Steps and ID table see above [Servo configuration · Step by step after receiving the goods](#servo-configuration--step-by-step-after-receiving-the-goods).

---

## 2026-09-12 · The components are in place, the main control pins are soldered, and the mechanical parts of the servo have begun to be installed.

**What arrived?**: Radxa Zero 3W (2 GB bare board), ToF, battery, battery compartment, microSD, pin header, camera. Plus the 09-10 servo and debugging board,**Except `imu_to_dxl` The board (Lichuang is still making it) and the flying lead module (buck, adapter board, adapter cable) are all ready**.

**What did**:
- 2×20 pin header soldered to Radxa
- Start installing Feetech HD-1910 into the mechanical parts

**Problem found**: **There are structural differences between HD-1910 and the original XL330**(the place where you press your legs). A colleague changed the structural parts and reprinted them, and they were able to be installed after the changes.
Which specific part, where has been changed, and how much has been changed—— *To be replenished*(Take photos, measure and write in [Build log](BUILD-LOG.md), at the same time [Actuator selection](docs/actuator-selection.md) Add a line to the HD-1910 section "It is not a direct replacement mechanically, it needs to be modified").

**The algorithm sends a pre-training data collection list** → Fill in the [docs/HD-1910-pretraining-data-checklist.md](docs/HD-1910-pretraining-data-checklist.md), some repositorys are fully filled, and the bench items are marked, how to test them.

**Next step**:
- Continue to install the servo. After installing one leg, measure the range of motion first.
- Assign ID——The adapter cable has not arrived yet, please press [Step 2 above](#step-2--fly-line) Cut a servo cable and fly over.**Let’s do this first today**
  - ✅ The cable is connected, turn the dial to the USB side, and measure G–V1 to 5 V.
  - ✅ Plug it into the computer **COM5**, the chip is **CH343**(not CH340), Win’s own driver recognizes it directly - step 1 of the manual has been changed
- Main control flash—— **Can’t do it without a card reader**. The card is microSD, and the board itself cannot be used as a card reader; if your laptop does not have an SD slot, you must buy one (USB 3.0). When it arrives, press [No HAT · Step 1](docs/hatless-build.md#step-1--the-main-control-is-on-dont-answer-anything) light up

---

## 2026-09-13 · 15 pieces are fully equipped and installed, starting the bench

**What did**: 15 pieces of HD-1910 are all equipped with IDs, over-current and over-voltage protection is turned on, and installed in the body.

**Bench connection method**(without the voltage-reducing module, Radxa uses a charging head):
- Adjustable power supply 7.4 V limited to 2 A → **Directly connected to servo bus V/G**, G of URT-2 is also connected to the negative pole of the power supply and the common ground.**V1 terminal is empty**
- URT-2 dialing = signal level, dial 5 V (the "external side" written before is wrong, the board does not have power supply switching)
- URT-2 USB-C → Radxa **host** port (not power port)
- Radxa power port → 5V/2A charging head (**Don’t use computer USB, 500 mA is not enough**)

**Next step**: `dmesg` Watch CH343 come and go `ttyACM0` → Python scan ID 10–34 → All 15 answers → Official runtime.

---

## 2026-09-16 · Power on the motherboard and burn the card

**What did**:
- Radxa Zero 3W bare board is powered on, normal. The pin header is 2.54 mm, which matches the hole spacing in the DXF (two rows y = 25.41 / 27.95 mm).
- Card reader, 5 V step-down module arrives.
- Burning Armbian 26.8.1 trixie minimal (sha256 verified). Rufus portable version, recognized `.img.xz`, written in 2 minutes. Screenshot at [`assets/flash/`](assets/flash/), the steps are written in [No HAT · Step 1](docs/hatless-build.md#step-1--the-main-control-is-on-dont-answer-anything).

**A trap to step on**:Want to use `wsl --mount` put `.not_logged_in_yet` Write into the burned card and report `ERROR_FILE_NOT_FOUND`, WSL cannot connect to the USB card reader. Change to**First insert the preset into the image and then burn it**, the script is placed in [`tools/radxa/`](tools/radxa/), no administrator is needed. Remember [Trampling on pit records](TROUBLESHOOTING.md).

**Raissa information**: Schematic diagram / Product introduction / 2D DXF / 3D STP / Component location diagrams are downloaded, local `Radxa-Zero3W/`.**No PCB source file**, pin 1 is not marked in the location map and DXF. To identify pin 1, rely on the multimeter: the OTG port is powered, and the four corners of the measuring pins are measured. The 3.3 V one is pin 1, and the 5 V one next to it is pin 2.

**Next step**: Insert the card and boot → Search in the router `radxa-zero3` → `ssh duck@IP` → Plug in URT-2 and see `dmesg`.

---

## 2026-09-16 ~ 17 · The motherboard lights up, nine cards

**Result**: Armbian 26.2.1 vendor is running on the board, WiFi automatically connects, ssh can enter,`/dev/ttyS2` It comes out and plugs into the computer’s extra USB serial port. The three official Pollen scripts are run and daemon 0.13.0 is installed. Make a card with one click [`tools/radxa/`](tools/radxa/).

**Process**(by time):
- 09-16 Night: Rufus burns Armbian 26.8.1, WiFi default is plugged into the image. The power-on light flashes twice, but there is no such thing in the LAN. I thought it was WiFi: the router WPA3 hybrid, AIC8800 does not support GCMP-256, 5G frequency band, two sets of drivers are fighting, I changed the version and burned it four times, but nothing worked.
- The USB serial port path was also tried:`g_serial` + `dwc3-peripheral`, the computer cannot see the device.
- Read the card: Copy the root partition of the card and mount it to read.**Not one byte of the root partition has been written.**, the first boot mark is still there, and the partition has not been expanded. That is, the kernel starts a heartbeat but never mounts the system disk. The previous four versions of WiFi modification were all in vain, and the problem lies further ahead.
- Changing the base to 26.2.1 (officially designated version) or removing SDR104 will not work. I did a "black box" initramfs (the light goes off when the initramfs is entered, the disk is always on when found, the failure flashes quickly, and the kernel log is written to an area outside the card's partition). As a result, the light keeps flashing twice and the initramfs is not even entered.
- 09-17 Zero Point: The official image of Renesas (b1, 2025-07) is burned, the same card and the same board are connected to WiFi in two minutes. Ssh in and see: the SD card runs SDR104 normally, the WiFi is AIC8800D80/DS2, and the device tree is basically the same as Armbian's item-by-item comparison. Boards, cards, power supplies, and device trees are all excluded.
- Than bootloader: Armbian uses mainline U-Boot 2025.10 + DDR firmware v1.21 (2024-01), Rysa uses rk U-Boot 2017.09-51 + DDR v1.23 (2024-09) + BL31 v1.45. The board is V1.12 from 2024-11.
- Overwrite sectors 64~32767 (idbloader + u-boot.itb) of the Renesas image on the Armbian card, and add a `/boot/extlinux/extlinux.conf`, **The ninth card is up**. Light: double flash → off → steady on, in LAN `192.168.0.102`, there is more COM5 on the computer.
- Then press official `install-by-hand.md`: extlinux hangs `uart2-m0` + `dwc3-peripheral`, put tty1 in the console, mask the getty of ttyS2/ttyFIQ0; change WiFi to Armbian standard netplan writing method;`setup-board.sh`(aic3x codec DKMS, ONNX Runtime 1.28, ToF udev rules) → `migrate-network.sh`(NetworkManager) → Restart → Run each time → `install.sh`(daemon 0.13.0). The board goes to GitHub under the computer's Clash agent.

**A trap to step on**All in[Trampling on pit records](TROUBLESHOOTING.md): Bootloader, GCMP-256, dwc3-peripheral, GitHub agent, first boot default variables are missing.

**Next step**: Step 4. Connect the servo bus to the main control (URT-2 takes USB, or fly the wire to pin 8/10 for `/dev/ttyS2`), `robotctl health` Look at 15 servos.

**Trunk IMU Two Routes**(to be determined in parallel on 2026-09-17):

| | A · `imu_to_dxl` Small board | B · GY-BNO085 module flies directly to the motherboard |
|---|---|---|
| Hardware | Self-drawn board, has arrived, 3.3 V is normal, the connector package needs to be changed | ¥66 off-the-shelf module, I2C is connected to 40-pin pin 3/5 (the same i2c3 as ToF), 3.3 V takes pin 1 |
| What the software does | STM32 firmware: ID 200 register protocol + IMU fusion,**There is currently no public firmware, written from scratch** | Add an I2C IMU source (Rust) to robotd, and BNO085 on-chip fusion directly outputs quaternions. |
| For official runtime | Protocol compatible, robotd does not change | robotd changes IMU backend |
| Do it together | Feetech servo protocol transplantation (robotd is talking about Dynamixel) | Same as left |

In the prototype era (Raspberry Pi Zero 2 W version), I2C is connected to BNO055, and there is a precedent for route B. Buy one first,`i2cdetect -y 3` When you see 0x4A, Python reads the quaternion and it works.

---

## 2026-09-28 · HAT arrives, ID 21 is replaced, and the camera finally has pictures

**Servo**: The user moved the servo of the original nozzle ID 34 to ID 21, replaced the damaged original nozzle 21, and used FD to complete the 2048 center calibration. This item comes from user confirmation; this round of motherboard/camera check did not re-read the servo register, and no action was performed. The mouth is temporarily missing and the design ID table remains unchanged.

**Motherboard and power supply**: The HAT has been plugged into the motherboard. The user inputs 7.4V from the adjustable power supply to the HAT and starts checking each item. The HAT's buck output is 5V for the motherboard; after the motherboard is connected to the Internet, it can be debugged through Wi-Fi/SSH. motherboard `5V IN / USB_OTG` It has both power supply and gadget functions, USB 3.0 is the Host; when HAT is powering, do not use an ordinary USB data cable to connect the computer to introduce the second 5V. The connection method and debugging progress are recorded here, which does not mean that the load, voltage ripple, audio or servo bus has been accepted.

**Camera process**:

1. The camera does not respond under the original Armbian, an error is reported when reading the IMX219 register, and there is no sensor entity in the media topology.
2. Change to the official Bookworm KDE B1 from Renesa for comparison; the image only presets the local Wi-Fi/SSH, and the kernel, driver and system content remain original. After launch, pass the official `rsetup` enable `radxa-zero3-radxa-camera-8m.dtbo` and restart.
3. The official system still appears initially `Error -5`; cannot just rely on the presence of `/dev/video0` The camera is considered normal. The double flashing green light is the system's `heartbeat`, not evidence of startup failure.
4. The user checked and adjusted the front and back of the cable and then powered on again, successfully reading `Model ID 0x0219`, `imx219` Driver binding, media link complete.
5. GStreamer collects 40 frames in a limited amount, normal EOS, exit code 0 after about 4.05 seconds; actually viewing the last frame, the ceiling, lights and monitor are visible in the 1920×1080 JPEG.

Wiring reference diagram, complete retest command, version and evidence see **[Camera debugging record](tools/radxa/camera-debug-log-20260928.md)**;Simplified reminder see **[Trampling on pit records](TROUBLESHOOTING.md#motherboardhatcamera)**.

**Subsequent sequence**: The user has decided to switch back to the original project Armbian. To maintain the successful connection, first retest the identification and frame capture, then restore the project running environment, test the continuous video, and then verify the HAT peripherals and servo bus one by one. The previous 09-20 base image with Wi-Fi has been checked for read-only file system and passed; it has been shut down normally at the end of this round and is waiting for the power to be removed and the card to be burned. This image is not a complete running card backup before swiping the official card. The camera activation and project software need to be restored. The original Armbian was not retested with correct wiring; the picture of the camera does not mean that the whole machine, HAT power supply path or walking has been accepted. Whether the previously suggested "removing the HAT and powering the motherboard via USB alone" has actually been implemented has not been confirmed, and it will not be counted as completed testing.

## 2026-10-11 · Use your own runner to run kissqy’s walk model

**Why do this?**: Kissqy’s R17 deployment package is stacked on the official 0.15.1 system and only recognizes the IMU (ID 200, identity) hung on the servo bus. `06 00 00 00 F2`), there is no I²C path in the code; our machine uses BNO085 to connect to the motherboard I²C, and there is no official running program on the card. So the model uses his, and the program uses 10-04 to run Luwu's one, newly added `kissqy_walk` Configuration and execution parameters are implemented according to his robotd.

**Result**: When holding the fuselage with your hands, you only change postures without taking steps; put it on the ground without supporting it, and the legs begin to alternate within 0.4 seconds. Several shutdowns and unloading of the whole body were caused by the operator protection (6.6 V low-voltage line, 1° hold judgment after stopping), which has been corrected. After the power supply was adjusted to about 8.0 V, P5 ran at 0.15 m/s for 10 seconds and returned to the station normally: it swung back and forth for the first 3 seconds, then half-squat without moving, and it has not yet walked out of a continuous gait. P10 current is too large and the adjustable power supply voltage collapses to 5.4 V.

**second half**It was found that the motherboard was overheated and the frequency was reduced (84–87°C, the CPU was locked at 408 MHz, and the web service resident occupied one core), and the control cycle was dragged to 25 ms; after stopping the web service, it returned to 20 ms. After the rhythm is correct and the movements are sufficient, the adjustable power supply is pulled to 4.6 V and a soft start is added. The joint directions are checked one by one and all are correct, and the parameters of the 15 servos are consistent. The best condition (20 ms, 1.8 GHz, minimum 7.6 V) still only changes postures and does not take continuous steps.**Decided to switch to kissqy’s Rust runner**, add the connection method of "IMU connected to the mainboard I²C" (Plan B), and retain the native bus board (Plan A).

**We met again that night**: The computer cannot connect to the motherboard when Clash TUN is turned on; the motherboard crashes once (green light stays on) two minutes after booting, for an unknown reason.

Successive data, the meaning of each parameter, how to run it yourself, see **[2026-10-11 kissqy actual test on computer](docs/HD1910-20261011-kissqy-walk-hardware-test.md)**;Conclusion has been added[Trampling on pit records](TROUBLESHOOTING.md#policy-training-and-real-machine-migration).

## 2026-10-12 · The first one was replaced by kissqy Complete set: official 0.15.1 + R17 + I²C IMU

**Why do this?**:10-11 Use your own Python runner to check to the end. The remaining differences are all in the running layer. kissqy demonstrated his complete set in the group and it went very smoothly. It is decided that in the future, the robot will no longer install his own set, but will directly use his complete set, only filling in the missing "IMU connected to the motherboard I²C" (local branch) `hd1910-trunk-imu-i2c`).

**What did**: The original card has not been reburned (no official program has been installed, it is used by IMU) `i2c4-m0` overlay already exists), backup `/home/duck` Post remote installation. official `install.sh` Only install the latest version (0.16.1), change to fixed installation with local files `daemon-v0.15.1`, and turn off automatic upgrade. Didn't run `setup-board.sh` The audio part (will change the core) and `migrate-network.sh`. First install kissqy original version R17 to make baseline: stuck in `alsactl store aic3104`(The audio chip on the HAT is not enabled, the sound card is not in the system, and the branch has been repaired). After installing it, it reported "ID 200 No Response" (he only recognized the bus IMU), and copied the zero position of his prototype into the local calibration. Then change our bags and accessories `[trunk_imu] source = "bno08x"`.

**Result**: BNO085 is read through on the real machine (firmware 2.6.6), 15 servos respond fully at 50 Hz, and about 1.7% of the cycle IMU data expires (single frame, the control loop can continue to use the previous frame). The calibration is changed to our zero position 2048, direction −1. After using the servo-web to stand on HOME, the duck tested the IMU: standing 4.95° from vertical, 16.2° forward, 3.9° forward, and the default installation direction is correct. After switching to the sports mode, unload the force first and then HOME, and stand to the official stance in 2 seconds; the model takes over and remains in place for 10 seconds, and the body tilt increases from 6.6° to 3.3° without an error.

**Stuck place**: The motherboard is overheated. When the camera is not connected, mediad keeps crashing and restarting, GStreamer scanning takes up one core, and the motherboard is 89°C. After turning off mediad and tofd, it is still 85–92°C, and the CPU is always locked at 408 MHz. There is no response when pressing Start on the central control web joystick: it takes 1.7 seconds for the web handle service to start, which exceeds the 0.6 seconds it waits for padd confirmation. The user shuts down the computer to cool down. The next step is to add heat dissipation (opening holes and making air ducts), and then try the web rocker and walking.

See the commands, numbers and reasons for each step **[2026-10-12 kissqy complete set on the machine](docs/HD1910-20261012-kissqy-full-hardware-test.md)**;Conclusion has been added[Trampling on pit records](TROUBLESHOOTING.md).

## 2026-10-12 PM · Remove kissqy image R1 and change it to V1.12 bootable card

**Why**：kissqy 10-12 released the full card image "One-click system image R1" (official 0.15.1 + its firmware V164 / control.40, the first time to turn on the hotspot distribution network). There are three things to be clear about: whether our board can be powered on, whether the IMU module is recognized, and what pre-installed items will irritate novices. If something doesn't work, just modify it based on its image instead of reinventing the wheel.

**What did**:

- Download `microduck-zero3w-0.15.1-R1.img.xz`, sha256 announced to him `75da978b…a7bce5` Consistent.
- After disassembling the read-only mount in WSL, none of the programs were running: I checked the boot area, startup configuration, services that start automatically at boot, strings in the firmware, calibrations, accounts, and scanned tokens and private keys according to characteristics.
- Copy out the installation script and update instructions of V164, and compare them file by file with v146.
- Compare the two versions of HAT (C1 production Gerber and BOM, D1 KiCad project), check the J5 ~ J8 sequence and the chip address on the J5 line.
- Written [`tools/radxa/kissqy-r1-v112.sh`](tools/radxa/kissqy-r1-v112.sh): Change the Raisa boot and write extlinux on his image (move his overlay as it is), optionally turn off mediad / tofd and add overlay.

**Result**:

- Privacy is handled very cleanly: no tokens, private keys, and WiFi, the account is locked, and the SSH host key is generated only after the first boot.
- There are three things that don’t match our hardware: the boot is Armbian mainline U-Boot 2025.10 + DDR v1.21 (our V1.12 board cannot be run on this combination); it only recognizes the bus IMU small board (ID 200); the calibration of other prototypes is pre-installed, and the IMU is marked as "Confirmed". In addition, the camera and ranging services are enabled by default.
- V164 changed the web controller to directly use the IPC of robotd, no longer using the webpad. The path where the joystick did not respond in the early morning of 10-12 has been replaced; but the model import of the central control has also been removed.
- Made a picture using script `--no-tof --overlay i2c4-m0` Card and offline verification: the boot area is consistent with the official Renesas package byte by byte; sectors 0~63 (partition table) are not changed; comparing the root partition file by file with the original version, only the expected 5 changes (new additions) `extlinux.conf` and documentation, changed `armbianEnv.txt`, remove tofd autostart).
- The J5 line of the C1 version HAT already has audio (0x18) and BMI088 (0x19 / 0x68), and the D1 version is replaced by LSM6DSV16X (0x6A). J6 can be changed to I2C4 by removing R18/R19 and shorting R16/R17.

**Next step**: Take an empty card and burn the modified image, and try booting, hotspot network configuration, and SSH on the first machine (don’t touch the card now); ask kissqy when the V164 source code will be released so that the I²C IMU patch can be transplanted.

See all the basis **[kissqy mirror R1 analysis](docs/HD1910-20261012-kissqy-image-R1-analysis.md)**;Conclusion has been added[Trampling on pit records](TROUBLESHOOTING.md).

## Night of 2026-10-12 · IMU installed crookedly 8.5°: After calibration, stand still for 70 seconds and start taking alternate steps

**one sentence**: The model rushed backwards as soon as it was connected. The root cause is that the BNO085 module was installed crookedly, about 8.5° forward and 1.75° right. During the model training, the body of the HOME station was horizontal, but the IMU kept saying "Lean forward 8.5°", and the model tried its best to save it backwards. The joint angles of the real machine were put into the simulation to calculate the "should tilt", and the deviation was subtracted. After adding the quaternion to the IMU, the model did not fall over for 70 seconds (the average tilt was +0.2°). When the joystick was pushed 0.14 to 0.21 m/s, the legs began to step alternately in a rhythmic manner. How far we have gone has not yet been measured.

**Solved along the way**:
- There is no response when pressing the web controller: four reasons (SSH login runs in vain for 3.8 seconds, the welcome script expires in 0.4 seconds, the central control expires in 0.4 seconds, the virtual controller is cold started, and the padd opens the timing of a new device). Finally, the Thor G50 Pro Bluetooth direct connection was used (switch the S position on the back);
- The mobile power supply overcurrent returns to 5 V, the servo is weak and cannot stand in place; replace with an adjustable power supply of 8 V;
- The line contact of BNO085 is poor, I²C does not respond, robotd determines that the IMU is expired and unloads the force; it will no longer break after it is re-welded and tied.

**Changes on the motherboard**:SSH welcome script is turned off (with backup), IMU installation quaternion is changed to `[0.454164155, 0.544101455, 0.527409117, 0.468538313]`(with backup), installed with a recording service that starts automatically at boot `duck-rec`, Bluetooth controller has been paired. How to change it back is listed in the computer log §9.

**Not solved yet**: Heat dissipation (the CPU reaches 85°C after running the model for 10 minutes, and the frequency is reduced), the mouth servo reaches 60-70°C when standing, filtering 1/1/1 and 0.9/0.5/0.7 have not yet been compared, TPU soles and forward distance.

The data of each step, why, and how others do it:**[2026-10-12 Night flight record](docs/HD1910-20261012-night-IMU-calibration-and-first-steps.md)**; Analysis script and IMU zero point calibration steps:[`tools/radxa/onboard-analysis/`](tools/radxa/onboard-analysis/).

## 2026-10-13 · Follow up with official 0.17: UDP handle and handle automatically sit down when offline (code completed, not on the machine)

**one sentence**: Official 10-12 continuous release of robotd 0.16.2~0.17.1, mainly "UDP handle": plug the handle into the computer and use the LAN to control the duck. Our foundation is kissqy's 0.15.1. The official version has changed more than 20,000 lines to 0.17.1. The interface version numbers of both parties have also been increased separately and are inconsistent, so we do not upgrade the entire version. We only moved the UDP controller and "automatically sit down after 1 second when the controller is disconnected" into kissqy's padd. The method is to add a second input source to the padd, and the keys follow kissqy's mapping; the line protocol is consistent with the official one byte by byte, and the computer side directly uses the official one `uvx duckctl@0.17.1 udp-pad <IP>`.

**Review**: After the modification is completed, a subagent independent review is conducted. There are 6 rounds in total. There are no issues that need to be fixed in the last round. The problems that have been fixed include: the actual unit file used in the installation package is not released AF_INET; pressing Select during reconnection is regarded as an emergency stop (8 times out of 24 times); robotd's slow answer is misjudged as a disconnection of the handle; the old joystick and old long press will still take effect after the freeze (it will move for a short distance and accidentally shut down); releasing and pressing Select in the same shot will turn it into a shutdown. All have been reproduced using scripts, and the retest after repair is 0.

**Result**: padd unit test 79/79, all 14 items passed end-to-end, the official 0.17.1 decoder can decrypt every packet we send. The padd and deployment script for the board are ready (back up the original version first and roll back with one command).**Not on board yet**: On the computer, first use the Bluetooth controller to confirm that there is no regression, then manually try to sit down under the D-pad, then test the disconnection and sit down, and finally test the UDP controller.

Why do this, how to use it, review the phenomenon and reasons of each item:**[2026-10-13 Official update with UDP handle](docs/HD1910-20261013-upstream-update-and-UDP-gamepad.md)**.

## Night of 2026-10-13 ~ Early morning of 10-14 · New card on the machine, complete machine power outage, servo D and trembling, ground rubbing analysis

**one sentence**: After replacing the new card with kissqy one-click mirroring (V164 + our IMU patch), the power on, network configuration, and Bluetooth controller are all connected, but the old and new cards will all fail when walking.**The whole machine loses power**(The servo end of the new card finally read about 3.9 V), it is a power supply problem, not the software. Trembling when walking**D of servo (hardware damping)**Related: There is no D in the training servo model, and the real machine has D=20/40. After changing to D=0, the vibration dropped from 51% to 4~8%; the body shaking during P3 was the same as the simulation. Now using old card **P3 / D0 / Torque 700**.

**Solved along the way**:
- The new card G50 Pro was disconnected when it was paired: Bluetooth cannot be bound (No Bonding) when this card is turned on.`ClassicBondedOnly` Reject unbound HID (several items have been changed together and matched once, and need to be verified again);
- in `robotd.toml` The several sets of comparisons that change the scaling and filtering are in vain: the joint model uses the ones in its own package. `deployment-execution.json`;
- The P/D/torque box in the central control of the new card does not take effect: V164 only writes P, and D remains at the factory 40;
- The IMU roll zero point is still about 1.1°, and it has been compensated for 1.14°;
- The video recording service is changed to write to disk every second, the file name has a boot number, and real-time transcription of system logs is added. The last second can be seen after power failure.

**Not solved yet**:
- **Rub the ground**: The two feet are only 3~6 mm off the ground, and the simulation is 11~12 mm. My knees cannot be straightened when I stand on the ground. The model has to be stretched, but the real machine is always bent. The left foot looks more sloppy because the toes of the left foot are pointing down when stepping, and the body is pushed forward about 1.5° when the right leg is on the ground. These two points only appeared after D was changed to 0 (not when D=20). Next, try D=5~10. In addition, according to the servo readings, the difference between the two feet in the left and right directions (rolling) is about 1.6° to 2.6°, which was not checked (it was checked during the day on 10-14, see the next section);
- **Power supply**:10 A power supply 10-16 to.

The data of each step, why and how to change it back:**[2026-10-13 Night flight record](docs/HD1910-20261013-night-power-loss-servo-D-and-foot-drag.md)**;Gait analysis script:[`tools/gait-analysis/`](tools/gait-analysis/);Video service:[`tools/radxa/onboard-analysis/`](tools/radxa/onboard-analysis/).

## 2026-10-14 Daytime · Simulation comparison to find the cause of ground rubbing, soles, new version release P / D / torque (not on the machine)

**one sentence**:Duck is not online during the day and only does analysis and coding on the computer. Comparing kissqy's walking model with the real machine in simulation, we found that the simulation conditions in the morning were not aligned with the real machine: the actual motion scaling of the real machine joint model was about 0.83, with head and leg filtering, and the model used for kissqy training was 820 g; in the simulation, it was scaled 1.0, no filtering, 737 g. After alignment (the weight is estimated at 820 g of the kissqy training model), the simulated knee support is close to the real machine. Most of the "knee cannot be straightened" in the simulation can be explained by these conditions; but that group of simulations will have more high-frequency vibrations (96%) that are not found in the real machine. The reason has not been investigated. In addition, the P / D / torque limit and head and leg filtering are released on the new version of kissqy V164 (local, not on the machine, not public).

**Figured it out along the way**:
- For simulation comparison, you must first align scaling, filtering, weight, and speed; raising the scaling from 0.83 to 1.0 can lift about 3 mm more in the simulation; on the real machine, the joint scaling is changed to 1.0, and when multiplied by the voltage compensation, only 11% is added. According to linear estimation, the effect is only about half of the simulation, and it is still worth trying;
- Whether the 70% torque upper limit is set in the simulation, the results are almost the same; the speed is not the reason for the difference;
- If the sole of the foot is too slippery, it will cause shakiness and trembling in the simulation, but it cannot match the performance of the real D0; our sole is TPU 95A, it is worth trying to replace it with 85A or anti-slip sheets;
- Standing HOME, the left and right feet are not coplanar: the two hips roll outwards, and they are different every time, as if they are pressed by the weight (speculation); the zero position is biased, which cannot be seen with this method; the "outside edge is raised" that was spoken orally in the morning, 12 of the 14 paragraphs said it is wrong;
- The servo parameters are written to RAM when the force is applied and restored when the force is removed; robotd has been restarted when the force is applied, and the parameters will remain in the servo. Before switching back to the original behavior (only write P), the servo must be powered off (restarting robotd on V164 will cause the duck to collapse on the spot);
- kissqy’s new version of “Repair Controller Connection” only recognizes Nova 2 Lite and is useless for G50 Pro.

**Not done yet**: New card installed with adjustable version, see which side of the two feet is transparent, weigh, change soles, try scaling 1.0; power supply (10 A power supply 10-16).

Data for each step and why:**[2026-10-14 daytime record](docs/HD1910-20261014-daytime-simulation-diagnosis-and-relaxed-parameters.md)**;New script [`tools/gait-analysis/home_roll.py`](tools/gait-analysis/home_roll.py).
