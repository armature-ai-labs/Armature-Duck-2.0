# HD-1910 pre-training data list · Filled-in version

**Translated reference**

> Collection list provided by the algorithm (2026-09-11, single servo version) - This is**Fill in all the numbers already in the repository and indicate the source.**, the remaining marks that really want to be put on the shelf **To be tested**.
> The algorithm should not get an empty table: geometry, mass, inertia, joints, servo specifications, IMU installation, the repository already has it.

**Mark**：[MJCF] upstream `robot_walk.xml` · [Specification Book] Feetech "HD-1910-C001 String Type Specification Book" A/0 · [Source Code] Upstream `duck-control/src/model.rs` ·【Reverse】[Hardware Solution Reverse](hardware-teardown.md) · [STL] Repository STL actual quantity · **To be tested**

> ⚠️ **Geometry, mass, and inertia are all simulation values of the XL330 version.** At least four things are different after changing to Feetech:
>
> | | XL330 | HD-1910 | Impact |
> |---|---|---|---|
> | Single quality | 18 g | **21 g** | 15 +45 g, the center of mass of each rigid body moves |
> | Appearance | 20 × 34 × 26 | **34 × 20 × 23** | 3 mm thin, the structural parts of the presser leg have been modified |
> | Stalled rotor torque @7.4V | 0.6 N·m | **1.47 N·m** | BAM model re-identification |
> | Reduction ratio/hysteresis | Undisclosed | **320:1 / ≤0.5°** | Retest friction and hysteresis model |
>
> **After installation, the actual weight will cover the number here.** —— Any difference is a reason for retraining.

---

## 1. Static data

### 1. Robot geometry - zero attitude, trunk coordinate system (X front · Y left · Z top), mm

| item | value | Provenance |
|---|---|---|
| **Center distance between two hips** | Hip **yaw** Wheelbase **35.0**; hip **pitch** Wheelbase **85.0**(Use this for leg kinematics) | 【MJCF】Forward Kinematics |
| **Left/right thigh**(hip pitch → knee) | **42.2** / **42.2** | [MJCF] |
| **Left/right calf**(knee → ankle) | **49.4** / **49.4** | [MJCF] |
| hip yaw → roll / roll → pitch | 20.7 / 31.1 | [MJCF] |
| **Sole size**(`sole_left`, print bounding box) | long **54.0** × width **41.1** × thick **12.9** | [STL] Left and right symmetry; the actual contact surface is the bottom surface after foot + sole assembly |
| **Torso size**(`01_ Torso body` Assembly bounding box) | long **86.1** × width **81.3** × high **64.0** | 【STL】Including shell and hip servo |
| Battery (NP-F550) location | X −55.3 … −16.7, Y ±10.3, Z −39.3 … +31.6 → center **(−36, 0, −4)**, 39 × 21 × 71 | [Reverse] Actual measurement after MJCF transformation |
| `imu_to_dxl` Board position | Lock `banana_pcb_locker` at, X −32.3 … −28.5, Y ±27, Z +31.5 … +38.1,**vertical installation** | 【Reverse】 |
| Main control Radxa + adapter board | *Amount to be installed* ——The position is customized when HAT is not used. | **To be tested** |

**Joint axis position and direction**(zero posture, torso system):

| Joint | Center X / Y / Z | Axial | Joint | Center X / Y / Z | Axial |
|---|---|---|---|---|---|
| `left_hip_yaw` | 6.0 / 17.5 / −5.0 | −Z | `right_hip_yaw` | 6.0 / −17.5 / −5.0 | −Z |
| `left_hip_roll` | 22.5 / 17.5 / −17.5 | +X | `right_hip_roll` | 22.5 / −17.5 / −17.5 | +X |
| `left_hip_pitch` | 4.0 / 42.5 / −17.5 | +Y | `right_hip_pitch` | 4.0 / −42.5 / −17.5 | −Y |
| `left_knee` | −31.8 / 38.5 / −39.5 | −Y | `right_knee` | −31.8 / −38.5 / −39.5 | +Y |
| `left_ankle` | −31.8 / 64.5 / −81.5 | +Y | `right_ankle` | −31.8 / −64.5 / −81.5 | −Y |
| `neck_pitch` | 26.0 / 14.5 / 32.4 | −Y | `head_yaw` | 26.0 / 0.0 / 101.1 | +Z |
| `head_pitch` | 26.0 / 14.5 / 82.4 | +Y | `head_roll` | 8.1 / 0.0 / 115.6 | −X |

Axial direction of pitch/knee/ankle of left and right legs**opposite sign** ——Mirror assembly, as defined in MJCF. Real object +5° Face this table when checking direction.

### 2. Mass, center of gravity and inertia - [MJCF] XL330 version simulation values

| Rigid body | Mass g | Center of mass (trunk mm) | Corresponding to the algorithm list |
|---|---|---|---|
| `trunk_base` | **199.2** | −22.6 / 0.0 / 2.8 | Torso |
| `yaw2roll` ×2 | 23.0 | 7.0 / ±17.5 / −21.9 | Hip yaw parts (including servo) |
| `hip_l` ×2 | 6.2 | 14.2 / ±32.3 / −17.5 | hip roll piece |
| `upper_leg_left/right` | **48.2** | −18.9 / ±56.0 / −24.3 | **Thigh** |
| `leg` / `leg_2` | **21.6** | −31.8 / ±48.0 / −71.4 | **calf** |
| `ankle_left/right` | **30.0** | −25.6 / ±48.8 / −95.2 | **feet** |
| `neck` | 36.8 | 26.0 / 0.3 / 57.4 | Head and neck ┐ |
| `neck_pitch` | 5.7 | 26.0 / 0.0 / 94.1 | Head and Neck │ Total **279.9** |
| `yaw_roll_motion` | 48.6 | 25.8 / −5.0 / 118.9 | Head and neck │ |
| `jaw_soft` | 188.8 | 40.6 / 1.2 / 120.2 | Head and neck ┘ (including head shell, camera, HAT, BMI088) |
| **Complete machine** | **737.1** | | with [Actuator selection](actuator-selection.md) of 737 g consistent |
| Battery NP-F550 | *To be weighed*(Typical ~100 g; whether it is included in trunk_base**To be verified**) | | |

**Moment of inertia**(kg·m², the center of mass system of each rigid body, MJCF `fullinertia` Sequence Ixx Iyy Izz Ixy Ixz Iyz):

```
trunk_base       1.240e-4  1.459e-4  1.154e-4   7.2e-8  -2.07e-5   1.3e-7
upper_leg_left   1.688e-5  1.037e-5  1.983e-5  -4.42e-6  2.28e-7   3.89e-7
leg              5.251e-6  2.155e-6  4.339e-6   0        0         7.65e-7
ankle_left       5.915e-6  1.115e-5  7.740e-6  -2.05e-7  8.2e-8    5.7e-8
yaw2roll         4.196e-6  3.418e-6  2.327e-6   0        0        -5.1e-8
hip_l            8.606e-7  1.158e-6  6.516e-7   0        3.90e-7   0
neck             1.729e-5  3.127e-6  1.637e-5   0        0         0
neck_pitch       1.092e-6  9.669e-7  5.121e-7   0        0         0
yaw_roll_motion  6.979e-6  8.103e-6  9.579e-6   3.22e-7 -3.5e-8    3.43e-7
jaw_soft         3.208e-4  2.541e-4  1.499e-4  -6.3e-7   6.57e-6   4.18e-6
```

Rigid body symmetry on the right side (Ixy, Iyz change signs).**HD-1910 after installation**: Scale by actual mass, or use a colleague’s SolidWorks assembly ([microduck-replica-cad](https://github.com/fanhao375/microduck-replica-cad)) Recalculate quality attributes.

### 3. 14 strategic joint calibrations

Action number = subscript of policy 14-dimensional output ([source code]`JOINT_NAMES` sequence, mouth not included). Default standing angle = [source code]`DEFAULT_POSITION`. Safety limit = [MJCF]`range`.

| serial number | Joint | Servo ID | Positive direction | Encoder zero position | Software bias | Default standing angle | Mechanical minimum | Mechanical Max | Safe minimum | Maximum safety |
|---:|---|---|---|---|---|---|---|---|---|---|
| 0 | `left_hip_yaw` | **20** | *Awaiting Bid (+5° Verification)* | 2048 (after median calibration) | 0 (after calibration) / official `motor.rs` To be read | **+0.0°** | *To be tested* | *To be tested* | -25° | 30° |
| 1 | `left_hip_roll` | **21** | *Awaiting Bid (+5° Verification)* | 2048 (after median calibration) | 0 (after calibration) / official `motor.rs` To be read | **-5.0°** | *To be tested* | *To be tested* | -22° | 22° |
| 2 | `left_hip_pitch` | **22** | *Awaiting Bid (+5° Verification)* | 2048 (after median calibration) | 0 (after calibration) / official `motor.rs` To be read | **-26.2°** | *To be tested* | *To be tested* | -90° | 90° |
| 3 | `left_knee` | **23** | *Awaiting Bid (+5° Verification)* | 2048 (after median calibration) | 0 (after calibration) / official `motor.rs` To be read | **-0.3°** | *To be tested* | *To be tested* | -90° | 90° |
| 4 | `left_ankle` | **24** | *Awaiting Bid (+5° Verification)* | 2048 (after median calibration) | 0 (after calibration) / official `motor.rs` To be read | **+26.0°** | *To be tested* | *To be tested* | -90° | 90° |
| 5 | `neck_pitch` | **30** | *Awaiting Bid (+5° Verification)* | 2048 (after median calibration) | 0 (after calibration) / official `motor.rs` To be read | **+20.0°** | *To be tested* | *To be tested* | -90° | 60° |
| 6 | `head_pitch` | **31** | *Awaiting Bid (+5° Verification)* | 2048 (after median calibration) | 0 (after calibration) / official `motor.rs` To be read | **+20.0°** | *To be tested* | *To be tested* | -90° | 90° |
| 7 | `head_yaw` | **32** | *Awaiting Bid (+5° Verification)* | 2048 (after median calibration) | 0 (after calibration) / official `motor.rs` To be read | **+0.0°** | *To be tested* | *To be tested* | -170° | 170° |
| 8 | `head_roll` | **33** | *Awaiting Bid (+5° Verification)* | 2048 (after median calibration) | 0 (after calibration) / official `motor.rs` To be read | **+0.0°** | *To be tested* | *To be tested* | -25° | 25° |
| 9 | `right_hip_yaw` | **10** | *Awaiting Bid (+5° Verification)* | 2048 (after median calibration) | 0 (after calibration) / official `motor.rs` To be read | **+0.0°** | *To be tested* | *To be tested* | -30° | 25° |
| 10 | `right_hip_roll` | **11** | *Awaiting Bid (+5° Verification)* | 2048 (after median calibration) | 0 (after calibration) / official `motor.rs` To be read | **+5.0°** | *To be tested* | *To be tested* | -22° | 22° |
| 11 | `right_hip_pitch` | **12** | *Awaiting Bid (+5° Verification)* | 2048 (after median calibration) | 0 (after calibration) / official `motor.rs` To be read | **+26.2°** | *To be tested* | *To be tested* | -90° | 90° |
| 12 | `right_knee` | **13** | *Awaiting Bid (+5° Verification)* | 2048 (after median calibration) | 0 (after calibration) / official `motor.rs` To be read | **+0.3°** | *To be tested* | *To be tested* | -90° | 90° |
| 13 | `right_ankle` | **14** | *Awaiting Bid (+5° Verification)* | 2048 (after median calibration) | 0 (after calibration) / official `motor.rs` To be read | **-26.0°** | *To be tested* | *To be tested* | -90° | 90° |

**Zero position definition**: The robot stands upright (legs are straight, feet are flat, neck is vertical, head is looking straight) = all joints 0 = servo 2048. The standing angle is the offset added from the zero position,**Not zero**. For calibration steps, see [Debug Logging · Step 9](../DEBUG-LOG.md).

Mouth (ID 34) is not in the policy: closed −5° / open +30° ([source code]`MOUTH_CLOSED / MOUTH_OPEN`).

### 4. HD-1910 basic parameters - [Specification] A/0, 7.4 V range (6 V in brackets)

| item | value |
|---|---|
| Exact model | **HD-1910-C001**(Mechanical drawing label HD-1910M-C001, 2026-09-02) |
| Operating voltage | **4 – 8.4 V** ⚠️ NP-F550 is fully charged at 8.4 V, which is exactly the top level |
| Encoder resolution | **4096** counts/rev (12 bit magnetic encoding, 0.088°/step) |
| Reduction ratio | **320 : 1** |
| Gear empty position | ≤ 0.5° (manufacturer value; see 2.5 for actual measured hysteresis) |
| Communication protocol | Feetech SCS/STS serial bus, half-duplex TTL single line, 8N1, frame header `FF FF` |
| baud rate | **1,000,000** bps (factory default; range 38400 – 1M) |
| Control mode | **Mode 4 "Pure position PD (Sim2Real)"**(factory default); there is also 0 angle servo / 1 constant speed / 2 constant current / 3 PWM (specification writing method; the general STS memory table is 2 PWM / 3 steps, subject to the bottom line read out by the actual machine) |
| P / I / D gain | Register **21 / 23 / 22**(STS common). Default value **Servo to be read**;Official XL330 firmware kp = 200, for benchmarking |
| Maximum speed | No load **113 RPM = 11.8 rad/s** @7.4V (92 RPM @6V); Firmware speed limit register 46 (target speed)**To be read** |
| Maximum PWM / Output | Register 16 "Maximum torque", 0.1% unit, default 1000 = 100% **To be read** |
| Maximum current | Overcurrent protection**Off by default**, the threshold defaults to 0.5 A / 2 s and can be set; stalled **2.0 A** @7.4V (1.6 A @6V); rated 900 mA (690 mA) |
| Kt | 7.5 kg·cm/A(0.74 N·m/A) |
| Stalled rotor torque | **15 kg·cm = 1.47 N·m** @7.4V (12 kg·cm @6V); rated 3.7 kg·cm = 0.363 N·m |

**Conversion relationship**(STS series memory table convention;**HD-1910 item-by-item specification to be checked 7-x or actual reading**):

| Quantity | Register | Conversion |
|---|---|---|
| Location | 56 (current) / 42 (target) | rad = (raw − 2048) × 2π / 4096 |
| Speed | 58 (current) / 46 (target) | raw is steps/s, bit 15 is direction → rad/s = raw × 2π / 4096 |
| Load | 60 | **Dimensionless**, 0.1% full torque, bit 10 is the direction (0–1000 → 0–100%) |
| Current | 69 | STS3215 is **6.5 mA/unit**; **HD-1910 To be verified** |
| Voltage | 62 | **0.1 V** /unit |
| Temperature | 63 | **1 ℃** /unit |
| enable | 40 | 1 on 0 off. The memory table says "write 128 = median calibration", but **HD-1910 (firmware 3.46) is not recognized in actual testing.**: 2026-09-20 Four wheels with 15 pieces, unlocked and torque turned off, write 128, the offset has not changed, and the servo still returns successfully. The protocol manual 4.9 table HLS ≥3.43 also "does not support writing 128". School zero departure **0x0B position calibration command**(can have set value), see [servo-web](../tools/servo-web/) |

### 5. IMU and plantar

| item | value | Provenance |
|---|---|---|
| IMU model | **LSM6DSV16X**(Homemade `imu_to_dxl` Board, bus ID 200, SFLP hardware fused quaternion) | 【Reverse】 |
| Installation direction | Chip **+Z → Torso +X**, chip +Y → trunk +Y, chip −X → trunk +Z (around Y +90°); the board is installed vertically, with components facing forward | [Reverse] Upstream `SflpDecoder` mount |
| Installation location | MJCF `imu` site trunk system **(−21.0, 0.1, −14.7)**;The actual object is at the lock X ≈ −30,**Quantity after installation** | 【MJCF】【Reverse】 |
| Sole material | Printout `sole_left/right`, **Material press print settings**(Not officially specified; jaw / mouth is TPU) | [BOM] |

---

## 2. Dynamic data - all **To be tested**, below is the stand and front

### 1. BAM single servo pendulum identification

four tracks (`sin_time_square` / `lift_and_drop` / `up_and_down` / `sin_sin`) Yes [BAM](https://github.com/Rhoban/bam) Standard incentives for tools. Official XL330 with BAM **M6** Model, parameters ([Reverse]`microduck_constants.py`): `kp_fw=200`, `vin_range=(6.5, 8.2)`, `vin_min=6.0`, `delay 3–6 step`.

**Recommended combination**(according to 2S battery working range and official caliber):

| | value | Reason |
|---|---|---|
| Voltage ×3 | **6.6 / 7.4 / 8.2 V** | Battery empty / nominal / fully charged (avoid 8.4 top grid) |
| P ×4 | Servo default / 100 / **200** / 300 | 200 against official XL330 firmware |
| Pendulum length ×2 | 0.10 / 0.15 m | Same magnitude as leg length (42 + 49 mm) |
| Load ×3 | 0 / 0.05 / 0.10 kg | Single leg ~100 g |
| Sampling | **50 Hz**(consistent with the control cycle), 20 s per segment | |

**Stand**: URT-2 + adjustable power supply (7.4 V limited to 2 A) + pendulum + recording script. Record each sampling point `timestamp / goal_position / position / speed / load / input_volts / torque_enable / temperature` —— Register 42 / 56 / 58 / 60 / 62 / 40 / 63, read 56–63 at a time and read 8 bytes continuously.

### 2. Step response · 3. Voltage response · 4. Low speed · 5. Hysteresis · 6. Repeatability

Same stand.**Return difference**An external angle reference is required - the mobile phone level app is attached to the pendulum rod or a protractor. The encoder is on the output side of the gear and cannot measure its own gap.

**Do these two first, the cost is the lowest**:
- Step ±10° repeated 5 times → command delay, rise time, overshoot
- Hysteresis ±1° / ±2° repeated 5 times → check with the manufacturer ≤0.5°

### 7. Control and communication sequence

Let’s take control and run——Official `robotd` Summary (achievement frequency, jitter, bus occupancy, error count) every 5 minutes,`bench_dynamixel_bus` Test the bus alone.**This is the first number to look at when using a third-party adapter board without HAT.**: The error rate is not 0, which means that the direction switching of the adapter board cannot keep up with 1 Mbps.

### 8. Power Supply and Voltage Drop

Five operating conditions meter, requires a shunt or clamp meter at the positive terminal of the battery.**Remember the battery terminal and servo bus terminal at the same time**, the difference is the voltage drop of the wiring + fuse + connector.

### 9. IMU data

Yes `imu_to_dxl` The board is back and the firmware is written. Rest 60 s Read ID 200 registers 124–136 (gyro 3 × i16 + quaternion 3 × fp16). Check the direction according to the mount quaternion in Section 5, tilt 10° to the front, back, left and right to see the sign of the projected gravity.

### 10. Plantar friction

**Can do it now** ——The printed foot is already in hand: inclined plane method, place the foot on the floor and slowly lift it, measure the angle at the moment of sliding, μ ≈ tan θ. 5 times each for wood floors/tiles/carpets.

---

**Change record**: First version on 2026-09-12, starting from the empty table on the algorithm side. After the actual installation test, cover each item one by one. When covering, change [MJCF] to [Actual Measurement] and record the date.
