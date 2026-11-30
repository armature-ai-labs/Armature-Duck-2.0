# Actuator selection and parameters

> 🔌 For protocol comparison of servo bus (including Feetech STS/SCS and HD-1910 specifications), see [Hardware Solution Reverse](hardware-teardown.md).

**Translated reference** · [English](actuator-selection.en.md)

## Motor: Dynamixel XL330, 15 pieces in the whole machine

| | |
|---|---|
| Model | **Dynamixel XL330-M288-T**(See evidence below) |
| Quantity | **15**(`xl330` The grid is referenced 15 times in the entire machine MJCF) |
| Controlled | **14**Enter strategic action space: left leg 5 + neck 4 + right leg 5 |
| 15th | Drive beak/mandible, walk `passive_*` connecting rod,**Not entering the action space** |
| Installation | M2 screw (body Ø2.0×4 via hole + Ø1.6×8 tapping hole) |
| Power supply | ⚠️ **Servo nominal 3.7–6.0 V, actual bus 6.6–8.2 V – overvoltage operation**, see next section |

## ⚠️ Voltage truth: XL330 is running overvoltage

> **Errata (2026-09-04)**: This article previously wrote XL330 as "nominal 7.4V-level servo".**This is wrong**,
> And it also affects the following reasons for rejection and torque comparison conclusion of Feetech STS3032.

**Robotis official specifications**([XL330-M288-T e-manual](https://emanual.robotis.com/docs/en/dxl/x/xl330-m288/), 2026-09-04 core):

| Project | official value |
|---|---|
| Input voltage | **3.7 – 6.0 V** |
| Recommended voltage | **5.0 V** |
| Stalled rotor torque | 0.42 N·m @3.7 V ／ **0.52 N·m @5.0 V** ／ 0.60 N·m @6.0 V |
| Reduction ratio | 288.4 : 1 |
| Dimensions/Weight | 20 × 34 × 26 mm ／ 18 g |

**The actual voltage supplied to the servo by Microduck is 6.6 – 8.2 V**, the three source codes confirm each other:

| Source | value |
|---|---|
| `microduck_constants.py` BAM configuration of | `vin_range=(6.5, 8.2)`, `vin_min=6.0` |
| `robotd` Voltage Adaptation | Clamp **6.0 – 9.5 V** |
| Battery | NP-F550 is a 2S lithium battery, nominal 7.4 V, fully charged 8.4 V |

#### Direct evidence: official HAT schematic

Some people may ask, "Isn't the XL330 a 5 V input? Where does the overvoltage come from?" 5 V Yes **Recommended value from ROBOTIS data sheet**,
Not the actual Microduck connection. The official HAT is open source (`pollen-robotics/elec_RPI_Robot_HAT`,
Apache-2.0), Schematic page 4/6 `dynamixel.kicad_sch` Write it clearly:

| Circuit | Actual connection |
|---|---|
| Three Dynamixel interfaces J11 / J13 / J14 | Power pin connection **`+BATT`**(battery original voltage), marked on the picture `3A max`, string TH1 100R thermal protection |
| `+BATT` Between the servos | **No pressure reduction** —— J13/J14 is directly connected via TH1 100R thermal, J3/J11.<br>(U10 LM5050-1 ideal diode at buck **After**of `+5V` That path is not the battery input terminal) |
| The only buck on the board | **U9 AP63205** + **L4 6.8 µH**(Fsw 1.1 MHz, 2 A) → Output `+5V` |
| `+5V` Where to go | **Raspberry Pi 40-pin header J4**, audio power amplifier PAM8406D, EEPROM - the Raspberry Pi power consumption table is attached next to the schematic diagram (Pi 5: 9–10 W/Pi 4B: 6–7.6 W/Pi Zero 2W: 1.5 W) |

**There is only one buck and one inductor in the entire HAT BOM (line 47).** No second step-down.
In other words, 5 V which way is**For Raspberry Pi**, the servo is hung directly on the battery - 2 A AP63205
Originally, it could not carry 15 XL330s (a single blocked rotor is about 1.5 A).

**Conclusion: Pollen kept the XL330 operating above its rated limit (6.0 V) for long periods of time, up to about 8.2 V.**

### What does it mean

- ✅ **Torque is greater than official rating** —— The locked-rotor torque increases approximately linearly with voltage, and will be significantly higher than 0.52 N·m at 8 V.
  This is probably one of the reasons why they dare to use an 18g servo to carry an 800g machine.
- ⚠️ **Lifespan and heat are the price** - Overvoltage operation places additional burden on both windings and MOSFETs. Officially never made public
  Data in this area,**The following is inference**: This may be related to the feedback from the community about the heating of the servo, and the official began to consider
  Related to selling repair kits (see [Community updates](community-updates.md)).
- ⚠️ **You have to make this decision yourself when replication**. Copy = same overvoltage; if you want to be safe, add a step to reduce the voltage to 5–6 V,
  The price is a decrease in torque,**May need to retrain the policy**(Official ONNX is trained under overpressure conditions).

> This also explains why there is "voltage adaptation" in the firmware:`scale × (7.4 / Actual measurement EMA)`.
> When the battery drops from 8.4 V to 6.5 V, the torque output by the same PWM is much different.
> Without compensation, the performance of the policy will fluctuate when the battery level is different.

---

## Joint travel

| Joint | Itinerary | radians |
|---|---|---|
| `hip_yaw` | -25° ~ +30° | -0.436 ~ 0.524 |
| `hip_roll` | ±22° | ±0.384 |
| `hip_pitch` / `knee` / `ankle` / `head_pitch` | ±90° | ±1.571 |
| `neck_pitch` | -90° ~ +60° | -1.571 ~ 1.047 |
| `head_yaw` | ±170° | ±2.967 |
| `head_roll` | ±25° | ±0.436 |

> Right leg `hip_yaw` It is the mirror image of the left leg: -30° ~ +25°.

## BAM M6 actuator configuration (currently in use)

from `robot/microduck_constants.py`:

```python
_BAM_ACTUATOR_KWARGS = dict(
    motor_name="xl330",
    model="m6",
    target_names_expr=(r"^(?!passive_).*",),   # Exclude passive joints
    kp_fw=200.0,             # Firmware position loop stiffness(microduck Reserved 200, microban use 125)
    vin_range=(6.5, 8.2),    # Battery voltage sampled at startup for each environment
    vin_drop_gain_range=(0.0, 0.2),   # Load voltage drop V_drop = gain * sum(|tau|)
    vin_min=6.0,             # Hard lower limit of voltage after voltage drop
    delay_min_lag=3,         # Instruction delay (control step)
    delay_max_lag=6,
)
```

BAM M6 Yes**Voltage level**Model: not a simple PD, but a complete link of simulated firmware PD → PWM → voltage → current → torque,
Add load-dependent friction (Coulomb + Stribeck + load term). This is the core of sim2real.

### Three Key Domain Randomization

| Project | Range | Physical meaning |
|---|---|---|
| `vin_range` | 6.5 – 8.2 V | The whole process of battery from fully charged to depleted |
| `vin_drop_gain_range` | 0.0 – 0.2 | **Load voltage drop** ——The bus voltage drops when multiple servos output power at the same time |
| `delay_min/max_lag` | 3 – 6 steps | Instruction-to-execution communication + firmware delay |

`actuator/friction_dr_bam.py` Extra added **per-env `friction_scale`**,
Zoom only**Regardless of speed**Friction budget (static friction/gearbox), viscosity term remains nominal -
Because static friction is the main source of uncertainty in sim2real.

### Gear Hysteresis Modeling

`BacklashEncoderBamActuator` A true but easily overlooked detail is reproduced:

> The magnetic encoder of the real servo is installed in the gear gap**Output side**, so the firmware position loop is closed at
> `Main joint angle + Backlash angle` On. When the servo is idling in the dead zone,**The measured position remains unchanged and the PD error remains unchanged.**.

Achieve the best `cmd.pos` Change to `qpos[main] + qpos[backlash]`.
Speed `cmd.vel` Motor side intentionally kept - it drives back EMF and friction, and those are rotor physics, not encoder signals.

See the backlash model `robot_allcollisions_backlash.xml`, one for each servo
`passive_<joint>_backlash` Passive hinge.

## Five sets of calibrated MuJoCo native PD parameters (spare)

`joints_properties.xml` There are 5 groups left in it, all of which are the results of BAM actual measurement calibration.
**If you don’t use BAM but use MuJoCo’s built-in PD, copy these numbers directly**:

| class | damping | frictionloss | armature | kp | forcerange (N·m) |
|---|---|---|---|---|---|
| `chosen_actuator` ⭐ | 0.053 | 0.0048 | 0.0018 | 0.55 | ±0.96 |
| `chosen_actuator_antoine` | 0.044 | 0.013 | 0.0017 | 0.43 | ±0.75 |
| `chosen_actuator_old` | 0.048 | 0.006 | 0.002 | 0.52 | ±0.91 |
| `chosen_actuator_new` | 0.041 | 0.032 | 0.002 | 0.386 | ±0.67 |
| `perfect_actuator` | 0.15 | 0.1 | 0.001 | 10.0 | ±20.0 |

⭐ = current default (annotation labeled "marc").`ctrlrange` Unity ±10.0.
`perfect_actuator` It is an ideal motor and is only used for comparison.**Don’t use it to train strategies that need to be used on real machines.**.

Passive joint:`passive_wheel` / `passive_joint` —— damping 0, frictionloss 0, armature 0.0001.

## Why XL330: It’s all about weight budget

XL330 was not selected because of its "power";**A whole bunch stuffed into 18 g**:

```
Motor + 288:1 Reduction box + Encoder + drive + Position loop + Bus interface  =  18 g
```

The whole machine is only 737 g, and the 15 servos account for 270 g (37%). There is no room for any other solution in this box.

### Where does the torque come from: reduction gearbox, not the motor

### How is the model determined?

The official has never specified the specific sub-model in any public materials - the source code only `motor_name="xl330"`, **No suffix**.
But there is an independent chain of evidence that can be determined **M288-T**:

1. `microduck_rl` For simulation purposes **BAM** Actuator model, configuration is
   `motor_name="xl330"`, `model="m6"`(`microduck_constants.py`),
   Loading `bam/params/xl330/m6.json`
2. BAM from [`Rhoban/bam`](https://github.com/Rhoban/bam), whose README
   ‘**Identified model library**"In the list, the entry for this servo is
   **`Dynamixel XL330-M288-T`**
3. In other words,**The friction model on which the training policy is based is identified on the bench of a physical XL330-M288-T**

Circumstantial evidence: 2026-09-03, Korean Robot Industry Observer [@Allyakutaku](https://x.com/Allyakutaku/status/2095331280233926948)
The motor model identified from the official video is said to be XL330-M288-T.

> ⚠️ Strictly speaking, the above evidence directly proves that**Servo used for simulation calibration**It's M288-T.
> It is a strong inference that the actual product uses the same model number, but**Not an official statement from Pollen**.

in the model number **288 is the reduction ratio 288.35:1**(The same series also includes M077, 77.9:1).

The coreless motor inside can only produce a few **millimeter**Niu·meter, rely on 288:1 Zoom to
Calibrated in MJCF **±0.96 N·m**(approximately 9.8 kg·cm).

**The cost is written directly in the model**: The larger the reduction ratio, the more obvious the hysteresis will be - so `robot_allcollisions_backlash.xml`
String each joint `passive_*_backlash` Passive hinge, modeling **±1.0°** Gear clearance.

---

## Why can’t we use closed-loop stepping?

This is a common idea, in**Static positioning**The scenario (CNC, 3D printer) is indeed reasonable,
But there are several flaws in the legged robot:

### 1. Weight - a direct death sentence

| | Individual weight | What does it contain? |
|---|---|---|
| **XL330** | **18 g** | Motor + reduction box + encoder + driver + control loop + bus,**It’s all inside** |
| NEMA 8 Step | ~60 g | **Bare motor**, excluding encoder, driver and reduction gearbox |

15 bare NEMA 8 for 900 g—— **The photoelectric motor exceeds the total weight of the machine (737 g)**, not counting the periphery.

### 2. Maintain power consumption

Step to maintain position**Rated current must be supplied continuously**. When standing on both feet, all 15 joints must continuously produce torque.
The battery is only 2600 mAh 2S and has a battery life of about 1 hour.

The servo is a position closed loop,**Small error, current is close to zero when the load is light**. It consumes almost no power while standing.

There is also heat by the way: 15 steps continuously pass the rated current in a 25 cm sealed plastic case, which cannot be dissipated.

### 3. ⭐ Repulsiveness - the most critical and easiest to ignore

Footed Robot**Must be able to absorb shock**. See official `robotd.toml` Inside `limp_fall`:

> When a fall is detected,**Reduce gain from 200 to `gain_limp = 50`**,
> Let the joints "follow the external force instead of competing with the floor", and then use 600 ms to pull back to the standing position after a soft landing.

**Stepper cannot do this.** It has only two states - locked when powered on and free-running when powered off (power off and cogging torque),
**No adjustable impedance in the middle**.

Closed-loop stepping can correct lost steps, but that’s**Recovery afterwards**, no**Real-time suppleness**.
The moment of impact requires compliance, not a moment of correction.

Complete set of sim2real recipes (BAM model,`kp_fw=200`, gain gradient, soft landing) based on
**"The servo is a spring with adjustable stiffness"** Based on this premise. The stepper is not a spring, it is a position lock.

### 4. Wiring

15 servos = **A 3-wire daisy chain**.
15 steps = 15×4 phase wires + 15 encoder wires + 15 driver boards.
In a body of 25 cm, the neck still has to turn - it can’t be stuffed in.

### 5. This specification is not available on the market

18 g, 288:1 reduction gearbox, integrated encoder and drive, bus daisy chain - **This thing does not exist**.

---

## What will happen if you switch to Feetech STS3215?

STS3215 (Shenzhen Feetech) unit price is approx. **¥60–70**, is XL330 (about ¥299)**one fifth**,
And **The torque is even greater**(1.86 N·m vs 0.96 N·m). Seems like an obvious cost reduction solution.

**But it’s 3 times heavier (about 55–60 g vs 18 g).** The following are the measured results.

### Hard data: same architecture, changing servos, changes in overall machine quality

A bipedal robotic duck with 15 rigid bodies on both sides. The total mass in MJCF is:

| | Servo | **Overall machine quality** | Height |
|---|---|---|---|
| **Microduck** | XL330 | **737.2 g** | 25 cm |
| **Open Duck Mini v2** | STS3215 | **2107.1 g** | 42 cm |

**2.86 times.**

> 💡 **Open Duck Mini v2 is “the STS3215 answer.”**
> Same engineer (Antoine Pirrone, Pollen R&D), same bipedal duck architecture -
> After replacing the servo, the entire robot can only be made 42 cm and 2.1 kg.

### Executor parameters: each item differs by an order of magnitude

| Parameters | XL330 (`chosen_actuator`) | STS3215 (`sts3215`) | Gap |
|---|---|---|---|
| **kp** | 0.55 | **17.8** | **32×** |
| **forcerange** | ±0.96 N·m | **±3.35 N·m** | **3.5×** |
| **damping** | 0.053 | **0.60** | **11×** |
| **frictionloss** | 0.0048 | **0.052** | **11×** |
| **armature** | 0.0018 | **0.028** | **15.5×** |
| Hysteresis modeling | **±1.0°** | ±0.5° | — |

> Data source:`microduck_rl/.../joints_properties.xml` with
> `Open_Duck_Playground/playground/open_duck_mini_v2/xmls/joints_properties.xml`
>
> 📌 Counter-intuitive point:**The return difference of XL330 modeling is even larger.**(±1° vs ±0.5°).
> It may be that the modeling calibers of the two projects are different, or it may be the price of the high reduction ratio of 288:1.

**These are not fine-tuning, these are two completely different actuators.**

### Can the mechanical parts be replaced without changing them: No

| Constraints | Description |
|---|---|
| **Dimensions** | XL330 actual measured appearance **29 × 20 × 34 mm**(measured from `xl330.stl`). The servo cavity of the mechanical part is dug out here. STS3215 is obviously a larger gear and cannot be inserted into it. |
| **Installation interface** | The indexing circle of the screw hole of the servo plate, the specifications of the output shaft, and the position of the housing fixing holes are completely different - the set of M2 hole positions (Ø2.2 via hole + Ø4.4 counterbore) in this repository are based on the XL330 |
| **Quality Budget** | 15 × (57−18) ≈ **585 g more**, not counting the structural parts thickened for load-bearing. Add 585 g to the 737 g robot, and the center of gravity, joint moment requirements, and structural strength are all overturned. |

**This is not "changing the servo", it is "changing the robot".**

### Will expire/can be retained

| Failure | Reserved |
|---|---|
| ❌ Official 9 ONNX Strategies | ✅ **61-dimensional observation contract + 14-dimensional action** |
| ❌ BAM M6 calibration (identification for XL330) | ✅ Training framework (microduck_rl/Playground) |
| ❌ Group 5 above `chosen_actuator` Parameters | ✅ sim2real methodology (BAM identification, domain randomization, hysteresis modeling) |
| ❌ Hysteresis model (retest required) | |
| ❌ MJCF mass inertia (all recalculated) | |
| ❌ Communication protocol (Fit SCS/STS, not Dynamixel V2) | |

> **This communication has good news**：Open Duck Mini uses `rustypot.feetech(port, 1000000)` ——
> **same `rustypot` Library, just change the protocol module**, the baud rate is also 1 Mbps.
> So replace it in the Rust runtime `Xl330Controller` It is feasible without having to rewrite the communication layer.

**What needs to be changed is the "robot model" and "actuator model", not the algorithm itself.**

---

## Horizontal comparison of servos of the same level: Why hasn’t that gap been filled yet?

"Is there a cheaper XL330" is the most frequently asked question. The answer is:**The same weight does exist,
But none can satisfy both torque and voltage.**

| Model | Weight | Dimensions (mm) | Stalled rotor torque | Voltage | Encoder | Reduction ratio |
|---|---|---|---|---|---|---|
| **Dynamixel XL330-M288-T** ⭐ | **18 g** | **20 × 34 × 26** | **0.52 N·m @5 V**<br>0.60 @6 V / 0.42 @3.7 V | **3.7–6.0 V**<br>5 V recommended | 12-bit | 288.4:1 |
| **Fit STS3032** | 20 g | **23.2 × 12.1 × 28.5** | 0.44 N·m<br>(4.5 kg·cm @6V) | **4.8–6 V** | 12-bit | — |
| **Fit SCS0009** | **11 g** | — | 0.23 N·m<br>(2.3 kg·cm) | 6 V | 10-bit | 1:416 Metal Gear |
| Feetech STS3215 | ~55–60 g | One level higher | 1.86 N·m<br>(19 kg·cm) | 7.4 V | 12-bit | — |
| Dynamixel XL330-M077 | 18 g | Same as M288 | Low (high speed version) | Same as M288 | 12-bit | 77.9:1 |
| **Yushu S288** ⭐ | **19.5 g** | **34 × 20 × 23** | **Doubtful (see below)** | **12.6 V** | **15-bit dual encoder<br>+ Output encoder** | **288.35:1** |
| Yushu J288 | 35 g | 34 × 20 × 23 | Doubtful (Metal Gear Version) | 25.2 V | Same as S288 | 288.35:1 |

> **This table uses the manufacturer’s trademark stall torque.**(2026-09-04 verified from each official website), can be compared horizontally.
>
> The one in this repository MJCF `forcerange = ±0.96` Yes **MuJoCo’s simulation power limit, not the manufacturer’s value**,
> has been removed from this table - it was wrong to compare it side by side with other manufacturers' stall values ​​in the previous version.
>
> XL330 size is based on Robotis official 20×34×26 mm; measure from `xl330.stl` of 29×20×34
> Includes steering wheel and cable seat, larger than the main body.
> Dimensions measured from `xl330.stl`.
> The rest are manufacturers’ public specifications.**Prices vary greatly by region and are not listed here.** ——
> The same STS3032 is imported and retails for about ₹3,451 in India, which is a completely different price in China.

### ⭐ Yushu S288: the only product that fully benchmarks against XL330

New options in 2026.**The mechanical parameters are almost identical to the XL330 one by one.**, even the "288" in the model number is the same:

| | XL330-M288 | Yushu S288 | |
|---|---|---|---|
| Weight | 18 g | **19.5 g** | ✅ |
| Dimensions | 20 × 34 × 26 mm | **34 × 20 × 23 mm** | ✅ |
| **Reduction ratio** | **288.35:1** | **288.35:1** | ✅ **identical** |
| Fixing screw | M2 | **M2** | ✅ |
| Bus physical layer | Single Wire Half Duplex TTL | **Single Wire Half-Duplex TTL (1-Wire)** | ✅ |
| baud rate | 1 Mbps | **6 Mbps** | ⬆️ 6× |
| Motor | Brush hollow cup | **Brushless FOC** | ⬆️ |
| Encoder | 12-bit, rotor side | **15-bit dual encoder + output encoder** | ⬆️⬆️ |
| Control mode | position loop + kp | **Moment feedforward + adjustable stiffness/damping** | ⬆️⬆️ |
| **Voltage** | ~7.4 V (2S) | **12.6 V (3S)** | ⚠️ **Incompatible** |
| **Bus capacity** | 253 addresses | **15 (0~14, 15 is broadcast)** | ⚠️ |
| Torque | **0.96 N·m** | **Doubtful** | ⚠️ |

> The dimensions, interfaces, protocols and control methods of S288 are all taken from the official
> ["Brushless Digital Servo J288/S288 User Manual"](https://www.unitree.com/images/%E6%97%A0%E5%88%B7%E6%95%B0%E5%AD%97%E8%88%B5%E6%9C%BAJ288S288%E4%BD%BF%E7%94%A8%E6%89%8B%E5%86%8C.pdf)(11 pages, read in full);
> Weight, voltage, encoder digits are taken from[Official website product page](https://www.unitree.com/cn/DigitalServo/).

#### Two substantial upgrades

**1. Impedance control, not position servo**

Mixed control law given in the manual:

```
τ = τ_ff + k_p × (p_des − p) + k_d × (ω_des − ω)
```

**Torque feedforward + adjustable stiffness + adjustable damping**, the bottom layer is FOC closed loop.

Microduck `limp_fall` Reducing kp from 200 to 50 in exchange for suppleness - can be done with S288**Directly provide torque feedforward**,
Much cleaner than adjusting the gain, and this is exactly the kind of joint force control a legged robot really needs.

**2. There is an output encoder - directly eliminating the backlash problem**

The returned data structure contains `uint16_t OutPos : 13`(Output sensor, 2^13 means 1 revolution).

The XL330 encoder is**Rotor side**, the gear clearance cannot be measured - so `microduck_rl` Only necessary
Build `passive_*_backlash` For passive hinges, "firmware position loop readings through hysteresis" must be reproduced in simulation.
This detail (see above `BacklashEncoderBamActuator`).

**S288 directly measures the real joint angle, and this entire set of complexity can be eliminated.**

Feedback also includes case temperature, winding temperature, servo terminal voltage, rotor torque/speed/position, and 22-bit fault code
(Overcurrent, overvoltage, undervoltage, chip/MOS/casing/winding overheating, three-way encoder error...). Much richer than the XL330.

#### Three hard constraints

**① Voltage 12.6 V vs 7.4 V**
Microduck is 2S (NP-F550), S288 is **3S**. The battery, power supply, and HAT all need to be redone.

**② The bus can only hold 15 servos.**
Address space **0~14**(15 is broadcast). Microduck has exactly 15 servos - **Just full**,
But it's still on the bus **IMU board (ID 200)**.
**Under the S288 scheme, the IMU must use SPI/I2C.**

> This is related to this repository. [Hardware Solution Reverse](hardware-teardown.md) Consistent with the advice given in:
> Moving the IMU from the servo bus to the main control SPI will improve reliability.

**③ ⚠️ The torque data is questionable - this is the decisive parameter and has not yet been resolved**

Official website label S288 stall torque "same direction" **0.07 N·m** / reverse **0.2 N·m**", but the manual clearly states:

> "All parameters in the protocol are**Rotor end**Data, the reduction ratio is 288.35,
> If you need to convert the rotor data to the output data, you need to multiply or divide by the reduction ratio. "

Neither interpretation makes sense:

| Interpretation | Output torque | Judgment |
|---|---|---|
| Those two numbers are**Rotor end** | 20 / 58 N·m | ❌ Not possible with 19.5 g servos |
| Those two numbers are**Output terminal** | 0.2 N·m | ❌ Only 1/5 of XL330 (0.96), does not constitute a replacement |

**Must be confirmed with Yushu or measured.** It is recommended to ask these four points:

1. The indicator of "locked rotor torque" is**Rotor end**Still**Output terminal**?
2. What does "same direction/reverse direction" specifically mean (forward and reverse? Or drive/reverse drive?)
3. **Output terminal**What are the rated continuous torque and peak torque?
4. Is 12.6 V the rating or the upper limit? Can the voltage be reduced to 7.4 V (how much torque will be lost)?

> Circumstantial speculation: J288 is a 35 g metal gear version, marked 0.5 / 1.5 N·m. If 1.5 is the output terminal,
> For 35g brushless + 288:1 is reasonable and better than the XL330. Extrapolating proportionally the S288 output may be at
> 0.5 N·m up and down —— **But this is just speculation and cannot be used to make decisions.**

#### Conclusion: Mechanical is like a replacement, electrical and protocol are not

| | |
|---|---|
| ✅ **Machinery** | The size, weight, reduction ratio, and M2 hole height correspond, and the mechanical parts may not need to be significantly modified. |
| ⚠️ **Electrical** | 12.6 V vs 7.4 V, battery and power supply system to be redone |
| ❌ **Agreement** | Yushu custom 20-byte command / 26-byte return + CRC32 @ 6 Mbps, completely different from Dynamixel Protocol V2;`rustypot` Not supported, the communication layer needs to be rewritten |
| ❌ **Policy** | Official 9 ONNX obsolete - torque characteristics and control modes have changed |
| ✅ **In exchange for** | Joint force control, output encoder, 6 Mbps bus, rich temperature and fault feedback |

**If the torque issue is confirmed, this is the only XL330 alternative currently worthy of serious evaluation.**

### STS3032: Dimensions qualified, torque and voltage unqualified

This is the closest candidate:**Smaller than XL330**(23.2×12.1×28.5 vs 29×20×34),
The weight is almost the same (20 g vs 18 g), the 12-bit encoder is the same level, and the half-duplex bus has the same architecture.

**But two questions - note that the previous articles in this article have overestimated these two items:**

1. **Torque is about 85%, not 46%** —— 0.44 N·m @6 V vs XL330 0.52 N·m @5 V under the same voltage caliber.
   The 46% I wrote before was 0.44 compared to the simulation force limit of 0.96. The two quantities are not comparable.
2. **Voltage upper limit 6 V – but the XL330 also has an upper limit of 6 V.**
   The difference is not in the servo specifications, but in **Pollen selected overpressure operation**(see previous section).
   To copy the STS3032, either overvoltage the same (at your own risk), or add a step to step down to 5 V.

### Can it be mixed and matched?

| Joint Group | Quantity | Torque demand | Is STS3032 enough? |
|---|---|---|---|
| Legs (hip yaw/roll/pitch, knee, ankle) | 10 | High - to support 737 g of the whole machine and absorb the impact of landing | ❌ **Not enough** |
| neck/head (pitch, yaw, roll) | 4 | Medium – drives 189 g head assembly | ⚠️ Maybe |
| Mouth | 1 | Low | ✅ Enough |

**Mixing and matching is theoretically possible, but replacing them all is not.** But the hybrid needs to solve the voltage drop from 7.4 V → 6 V,
Moreover, the BAM parameters, hysteresis, and response delays of the two servos are different - during training, modeling must be grouped by joints.
The complexity has increased a lot.

### A circumstantial evidence: Pollen himself is using Feetech

**SCS0009 used in Pollen [Amazing Hand](https://github.com/pollen-robotics/AmazingHand)
With HopeJR on.**

Explain them**It’s not that I don’t know the cheaper solution, it’s that Microduck’s legs really need that torque.** ——
Finger joint 0.23 N·m is enough, but the knee of a bipedal robot is not enough.

### Where is the gap?

```
Demand: 18–20 g · ≥0.5 N·m @Rated · Capability 2S Direct supply or self-contained voltage reduction · Bus Daisy Chain · Integrated encoder and driver
Current situation: Robotis XL330 All satisfied, but need to overpressure to 6.6–8.2 V use
      Yushu S288  Weight/Dimensions/Reduction ratio/Buses are satisfied, rated 12.6 V (3S) is the only obstacle
      Feetech STS3032 Weight/Dimensions are met, torque is approx. 85%, with XL330 Same as 6 V Upper limit
```

**The gap is being squeezed - Yushu S288 has already filled most of it.** The stuck is the voltage level (3S vs 2S)
and unclarified moment dimensioning. If Yushu releases a 2S version or the torque is confirmed to reach the 0.9 N·m level,
This position is filled.

Feetech’s product line is moving in this direction—— **SCS0009(11 g)→ STS3032(20 g)
It is a clear path of "miniaturization + busification"**, the shell is in place,
What is missing is to increase the reduction ratio or voltage level and increase the torque to 0.9 N·m level.

Superimpose two market signals:

- **LeRobot Ecology**(Hugging Face) has promoted STS3215 as the de facto standard for robotic arms
- **Microduck releases $1 million in sales in 7 hours**, demonstrating the real need for the 18–20 g class

> ⚠️ **This is a trend judgment, not a prediction.** As of 2026-08-31, there are no new product announcements from any manufacturers.
> But the gap is clear, the shell is ready, and the demand is verified - it is possible that this position can be filled.

**If it happens**, the value of this repository is magnified: mechanical geometry, assembly relationship, electrical control scheme,
The actuator parameters have been figured out, and adaptation takes a few days instead of starting from scratch.

---

## Conclusion: There is no middle way

| Route | Result |
|---|---|
| **Guaranteed XL330** | Mechanical parts arrive [CAD Repository](https://github.com/fanhao375/microduck-replica-cad) Select the version corresponding to XL330; run the official policy directly. The cost of the servo is approx. **¥4500** |
| **Change to STS3215** | The cost of the servo is reduced to approx. **¥1000**, but all mechanical parts have been redone + all strategies have been retrained—— **Actually just do it [Open Duck Mini v2](https://github.com/apirrone/Open_Duck_Mini)**(It’s fully open source: BOM, Onshape CAD, 36 STL, assembly guide, ready-made walking strategies) |
| **Changing Yushu S288** | The mechanics are almost the same (19.5 g / 34×20×23 / 288.35:1 / M2), and it comes with joint force control and output encoder. But we need to replace the 3S battery, rewrite the communication layer, and retrain the policy.**If there is any doubt about the torque marking, it must be confirmed first.** — see section above |
| **Wait** | The gap is being squeezed. If a 2S version appears or the torque is confirmed to be up to standard, the mechanical and electrical control data in this repository can be directly reused. |

**In the same weight class, Robotis is the only one with enough torque.** Feetech STS3032 is smaller in size and similar in weight,
But the torque is approx. **85%**(0.44 N·m @6 V vs.
See the horizontal comparison in the previous section for details.

## Cost reminder

The channel price difference of Dynamixel **$23.90**,
US Station **$27.49**, Generation Robots tax included **€40.20**, MyBotShop **€41.95**.
15 total **$359 / $412 / €603 / €629**;
Domestic price is about ¥299/piece, 15 pieces is about **¥4500** —— Both have exceeded the whole machine **$399** Selling price.
$399 is a large-scale price, not available for individual individual purchases.
