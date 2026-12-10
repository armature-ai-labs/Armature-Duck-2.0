# Introduction to hardware: explain it clearly board by board

> This document answers a question:**How many boards are there in the Microduck and what is each one used for?**
>
> Division of labor with the other two:
> [Hardware Solution Reverse](hardware-teardown.md) Yes**Derivation process and evidence sources**(Show it to those who want to verify it),
> [Quick Hardware Specs Check](hardware-specifications.md) Yes**One page specification sheet**(Check for those who already know).
> This article is**Getting Started**, assuming you are new to this project.
>
> All conclusions can be reviewed by yourself - the last section [How to check yourself](#9-how-to-check-yourself-five-things-you-must-do-before-replication)
> It’s about how to core.

---

## 1. Let’s look at the overall situation first: there are five modules, only two of which need to be done by yourself

```
                    ┌─────────────────────────────────────────┐
                    │  Head(MJCF Inside jaw_soft Rigid body)            │
                    │                                          │
   MIPI CSI ────────┤  ④ IMX219 Camera + M12 Lens              │
   (approx. 13mm,        │        ↕ The same rigid body with no joints in the middle           │
    But the neck)       │  ① Radxa Zero 3W    Master control                 │
                    │        ↕ Stack spacing 7.3mm, 40 Pin header         │
                    │  ② RPI Robot HAT    Power Distribution / Audio / Bus    │
                    │        └─ Stemma Mouth ──► ⑤ ToF Module        │
                    │  Speaker                                     │
                    └──────────────┬──────────────────────────┘
                                   │
                    ═══════════════╪══════ Passing through the neck with three degrees of freedom ══════
                     Servo bus(1 Yes) │ Battery supply cable(+BATT)
                                   │
                    ┌──────────────┴──────────────────────────┐
                    │  Torso(trunk_base)                       │
                    │   Two hip_yaw XL330 —— The inner cavity is basically full.     │
                    │   ③ imu_to_dxl Board (hung on the servo bus)        │
                    └──────────────┬──────────────────────────┘
                                   │
                     NP-F550 Battery ─┘ Plug-in at the rear and lower part of the fuselage
                     71mm Long-term appointment 40mm Suspended outside the shell,
                     Made of two pieces power_support Clamped from the outside
```

| # | Module | one sentence | How come |
|---|---|---|---|
| ① | **Radxa Zero 3W** | Brain. Running Linux, neural network policy, vision | 🛒 Buy |
| ② | **RPI Robot HAT** | Power strip + audio card + servo bus interface | 🏭 **Official open source, proof by yourself** |
| ③ | **imu_to_dxl** | Disguise the IMU as a fake servo | ✏️ **Draw it yourself** |
| ④ | **IMX219 camera** | Eyes | 🛒 Buy |
| ⑤ | **ToF module** | 8×8 area ranging, not lidar | 🛒 Buy |

> ⚠️ **Three common misunderstandings**
> 1. **No lidar.** ToF is a multi-zone ranging module (4×4 or 8×8 zones), not a radar.
> 2. **Audio is not a standalone module.** The codec, amplifier, and microphone are all on the HAT.
> 3. **The main control is not in the torso, but in the head.** This is the easiest to get wrong, and it directly affects the length of cable you buy.

---

## 2. ① Main control · Radxa Zero 3W

**What to do**: Run Armbian Linux, run Rust runtime `robotd`, run ONNX policy reasoning, run vision.
One sentence—— **In addition to driving the motor, it does everything else**.

| item | value |
|---|---|
| SoC | Rockchip **RK3566**, Quad-core Cortex-A55 @1.6GHz |
| NPU | 0.8–1 TOPS INT8, node `npu@fde40000`, **Armbian is turned off by default**, go to overlay |
| Form | **65 × 30 mm**, Raspberry Pi Zero form, 40-pin header |
| System | Armbian **headless** Mirror |

**Why this board, not the Raspberry Pi?**:It is**Commercially available modules**, not a customized carrier board - this is very important,
It means that the main control board is not required for replication. Hardcoded in the device tree `compatible = "radxa,zero-3w"`.

**Which 40-pin pins does it use?**(Extracted from official HAT schematic):

| Pin | Purpose | Linux device |
|---|---|---|
| **GPIO14 / GPIO15** | **Dynamixel UART Tx / Rx** | `/dev/ttyS2` @ 1 Mbps |
| **GPIO02 / GPIO03** | I²C - IMU + Audio + Stemma | `i2c3` @ 400 kHz |
| GPIO18 / 19 / 20 / 21 | Audio PCM Clk / FS / Din / Dout | `i2s3_2ch` |
| GPIO06 | Switch off detection | |
| GPIO22 | Interrupt pin of BMI088 on HAT (**Software not used**) | |
| GPIO00 / 01 | HAT Identification I²C (reserved) | ⚠️ See the HAT section |
| GPIO04/05, 08/09, 10/11 | Additional Stemma/QT I²C | |
| MIPI CSI | Camera | |

**Which configuration to buy?**：1G or 2G**No eMMC** Bare board, with a 32 GB microSD card, official channels only. See the actual measurement and reasons [Electronic control purchase list](electronics-shopping-list.md#which-configuration-should-i-buy).
The official information says 1 GB of memory and 32 GB of storage (it doesn’t say eMMC). (Correction on 2026-10-12: The previously written "2G / 16G eMMC" is not necessary.)

---

## 3. ② RPI Robot HAT - one board does four things

**This is the only official and completely open source board**([`pollen-robotics/elec_RPI_Robot_HAT`](https://github.com/pollen-robotics/elec_RPI_Robot_HAT),
Apache-2.0, including KiCad project + Gerber + BOM + patch coordinates).

**Specifications**(Gerber actual measurement): 4-layer board,**65.0 × 30.9 mm**, fillet R3.5, BOM 47 lines / 123 pieces,
5 rows of 9 DNPs, actual placement **113 positions**.

### Function block 1: Power distribution

```
NP-F550 Battery ──► +BATT ──┬──► Steering gear (direct supply, no voltage reduction)
  2S, 6.6–8.2V           │
                         └──► U9 AP63205 + L4 6.8µH ──► Q2 / U10 LM5050-1 ──► +5V
                                buck, 2A, Fsw 1.1MHz      Ideal Diode + Shutdown detection      │
                                                                                     ├─► Master control 40 Needle
                                                                                     ├─► PAM8406D Amplifier
                                                                                     └─► U3 XC6206P182 → +1V8(codec)
```

**Here is a counter-intuitive fact: the servo draws the original voltage of the battery, not 5V.**

The XL330 is officially rated **3.7–6.0 V, 5.0 V recommended**, and here gives it **6.6–8.2 V**.
The evidence is not speculation. It is directly written on the schematic diagram: J13/J14/J3/J11. The power pins of the four Dynamixel interfaces are all connected. `+BATT`,
Side note "3A max". And**The entire board has only one buck (U9) and one inductor (L4)**, that 5V is for the main control
——The 2A AP63205 cannot drive 15 XL330s (single locked rotor is about 1.5A).

See details [The truth about voltage](actuator-selection.md#-voltage-truth-xl330-is-running-overvoltage).

> `+3V3` conversely**Main control via 40 pins supply HAT** Yes, it is not generated by HAT itself.

### Function block 2: Servo bus (half-duplex TTL)

Bus servos such as Dynamixel/Feetech are all**Single wire half duplex** - One line can send and receive both, and switch by direction control.

| Device | Function |
|---|---|
| **U6 `SN74LVC1G125`** | Three-state buffer, sending direction |
| **U7 `SN74LVC1G126`** | Three-state buffer, receiving direction |
| **U5 `74LVC1G08`** | AND gate, participating in directional logic |
| **U8 `SIT3088E`** | RS-485 transceiver (for the two ports of 4P) |
| **TH1 100R** | Thermistor, overcurrent protection |

Direction by `Dynamixel_dir` Control, the official note reads **‘Dynamixel_dir is based on Tx’** - Automatically derive direction from transmitted signal.

**Four connectors, two types**:

| bit number | Type | Who uses |
|---|---|---|
| **J13 / J14** | **JST EH 3P**(TTL) | **Microduck’s XL330 takes both**, via TH1 to `+BATT` |
| J3 / J11 | JST EH 4P(RS-485) | Driven by U8, directly `+BATT` |

> 💡 **JST EH is 2.5 mm pitch**, and the Feetech servo wire is marked **5264 terminal**, also 2.5 mm.
> "5264" in the domestic market is basically the general name for 2.5mm 3P - it is most likely to be plugged in directly, but the details of the housing buckle
> It is recommended to get the actual product for confirmation.

### Function block 3: Audio

| Device | Function | Address |
|---|---|---|
| **U2 `TLV320AIC3104`** | Audio codec, I²S data + I²C control | i2c3 `0x18` |
| **U1 `PAM8406D`** | Class D amplifier | |
| **MK1** | Onboard MEMS microphone (LCSC `C7587901`, the official model has not been given) | |
| J1 | Wago screwless terminals, connect **5W speaker** | |
| J2 / J9 | Wago terminal, connect to external microphone | |

Audio clock: MCLK 12 MHz fixed crystal oscillator, I²S sysclk 12.288 MHz (256 × 48 kHz).

> **If you don’t want recording and speakers, this whole part can be omitted.**

### Function block 4: Sensor expansion

- **J5–J8**: JST SH 1.0 mm 4P (Qwiic / Stemma QT) - ToF hangs here
- **U11 `BMI088`**: ⚠️ **The patch is attached, but the software is not used at all**. The original text of the device tree comment is `dormant`,
  `unused but still connected`. Outsiders say that Microduck "has two IMUs" refers to it
- **U4 `CAT24C32`** EEPROM: ⚠️ **DNP, not posted** —— So this board**Not self-identifying HAT**,
  Although the schematic says "HAT Identification: I2C add. 0x50 / Standard Class HAT+"

### I can’t buy this board, what should I do?

**Pollen doesn’t just sell**, only sell complete machines. Two paths:

1. **Faithful proofing** ——Take the official Gerber + BOM + patch coordinates to Jiali to place an order. 4-layer board + SMT, starting from a few hundred yuan, with minimum order quantity.
2. **Use ready-made modules to top it off** —— A ¥22 ST/SC half-duplex adapter board + a UBEC, which removes the "servo bus" and
   Two necessary functions of "power distribution", ToF directly links to i2c3. The trade-off is losing onboard audio. see [Electronic control purchase list](electronics-shopping-list.md#six-or-two-pcbs).

---

## 4. ③ imu_to_dxl - the smartest stroke in the entire electronic control

**This board does one thing: disguise the IMU as a fake servo.**

it is **STM32G031F8P6 + LSM6DSV16X**(ST six-axis IMU) + half-duplex buffer,
A slave machine is connected to the servo bus.**ID = 200**.

### Why is it so roundabout?

The intuitive approach is for the IMU to connect directly to the master through I²C or SPI. But there's a problem with that:

**IMU data and servo data are two different paths, and the sampling time is not aligned.**

The policy is run at 50 Hz. Each tick must know the "body posture" and "15 joint angles" at the same time.
If the IMU uses I²C and the servo uses UART, there will be a few milliseconds of jitter between the two - and the jitter will directly pollute the policy input.

Pollen's approach is**Let the IMU also speak the language of the servo**, so that the host only sends one tick**once `sync_read`**,
Get back the IMU attitude + 15 servo positions at the same time,**Timestamps are naturally aligned**.

### Protocol and register

| item | value |
|---|---|
| Agreement | Dynamixel **Protocol V2** |
| ID | **200** |
| baud rate | **1 Mbps**(EEPROM register `baud_rate = 3`) |
| Start register | **124** |
| Length | **12 bytes** |

12-byte layout:

| Offset | Content |
|---|---|
| `0..6` | gyro x/y/z, `i16` Little-endian raw count, range **±500 dps**, **17.5 mdps/LSB** |
| `6..12` | SFLP quaternion x/y/z,**IEEE half precision fp16**; `w = √(1 − x² − y² − z²)` |

**Attention `w` No transmission** —— Calculated on the host side based on the unit quaternion constraint, saving 2 bytes.

**SFLP** It is in the LSM6DSV16X chip**Hardware sensor fusion block**, directly output the game rotation quaternion
——The host does not need to run posture fusion by itself.

### 16 devices in total on the bus

```
ID  10 11 12 13 14   Right leg
ID  20 21 22 23 24   Left leg
ID  30 31 32 33 34   Neck / Head / Mouth
ID  200              imu_to_dxl Board
```

15 servos + 1 IMU board = **16 devices at once `sync_read` Read back all**.

### Be careful when replication

- **The protocol and register layout have been completely restored**, just implement it ([Hardware Solution Reverse](hardware-teardown.md))
- **Connector for 2.5 mm pitch 3P**(JST EH / 5264)
- **Input capacitor withstand voltage ≥25 V** —— The bus is fully charged at 8.4 V, and the 10 V specification margin is not enough (MLCC also has DC bias attenuation)
- **CS feet need to be pulled** ——See real case in next section
- **DATA line plus TVS** —— It is normal to plug and unplug the servo while the power is on

---

## 5. ④ IMX219 camera

MIPI CSI interface, 8 megapixels. The device tree overlay uses `radxa-zero3-rpi-camera-v2`,
ISP configuration `SENSOR = imx219`.

**Two pitfalls:**

1. **It is a 90° rotation, not a 180° flip.** It says in the code
   `/// 90, because the head camera is mounted a quarter turn off, and this is the one place
   that fact is written down.` Some early sources write 180, that is **alpha machine**data.
2. **Buy the shortest cable.** Camera and main control**In the same rigid body, about 13 mm apart, no joints in the middle** ——
   MIPI wire does not pass through the neck. 4–15 cm is enough, don’t buy 30 cm.

> ⚠️ The official Radxa document only says "1x4-lane MIPI CSI".**No pin number and spacing given**.
> But the board is in Pi Zero form, and the CSI socket is on the same side as the Micro HDMI.**Most likely narrow mouth 22 pin 0.5 mm**,
> The universal IMX219 module is equipped with a standard 15-pin - prepare an adapter cable (a few dollars).

---

## 6. ⑤ ToF module

**Not lidar.** It is the multi-zone ranging chip of ST FlightSense and outputs a **8×8 distance matrix**.

| item | value |
|---|---|
| Model | **VL53L5CX or VL53L8CX**, the firmware is automatically identified by revision ID (`0x02` = L5cx, `0x0C` = L8cx) |
| Interface | I²C, hung on **i2c3 @ 400 kHz** |
| Address | **`0x29` or `0x52`**(Try both candidates) |
| Physical connection | on HAT **JST SH 1.0 mm 4P**(Qwiic / Stemma QT) |
| Frame rate | 15 Hz |

> ⚠️ **Don’t buy VL53L0X** ——That’s**single point**Ranging, the firmware does not recognize it.
> **VL53L7CX is not L8CX either**(L7 is another one with 90° field of view).

---

## 7. What happens in a tick

Policy 50 Hz run, that is **One round every 20 ms**:

```
   ① once sync_read                 ttyS2 @ 1 Mbps
      ├─ ID 200  → gyro + Quaternion     ┐
      ├─ ID 10~14 → Right leg 5 angles     ├ 12 Byte × 16 Equipment
      ├─ ID 20~24 → Left leg 5 angles     │  Timestamps are naturally aligned
      └─ ID 30~34 → Neck/Head/Mouth 5 Only the servo with number 0001: can completely receive this command and return the response message.     ┘

   ② Assembly 61 dimensional observation vector

   ③ ONNX Strategic Reasoning(775 KiB Small network of)→ 14 dimension action

   ④ Voltage Adaptation: scale × (7.4 / Actual measured battery voltage EMA)
      —— Battery from 8.4V fell to 6.5V, Same PWM The torque difference is very large, and the policy without compensation will drift.

   ⑤ once sync_write, put 14 Send to a target location
```

Still running on the side road:**i2c3** ToF (15 Hz) and audio codec,**MIPI CSI** Camera on.

> ⚠️ **20 ms Budgets are tight, and it's not just a FIT problem.**
> The official source code says: XL330 leaves the factory `return_delay_time = 250`, that is **500 µs steering delay per device**,
> ‘Across 16 devices that is **8 ms per tick — 40% of a 20 ms budget**’.
> The official solution is to change this register**Write 0**.
> When replacing any servo, this step must be redone and tested.

---

## 8. What will change if you take the Feetech route?

Many people (including this repo) are evaluating Feit servos as a replacement for the XL330. Impact ranked by severity:

| Impact | Description |
|---|---|
| 🔴 **The 9 official ONNX strategies are likely to fail** | The servo has been changed, and the torque curve, mass, and maybe even the reduction ratio are different.**Must retrain**(requires CUDA GPU or HF jobs) |
| 🟡 **Bus timing must be measured** | Freetech STS/SCS own instruction set (including `0x82 SYNC READ`), the packet format is different.**But don’t assume it’s necessarily slower** - The official Dynamixel path also has per-device redirection delays (see above). The first thing to do when it arrives is to run a benchmark test and get a piece of **FE-URT-1 debug board** |
| 🟡 **`imu_to_dxl` To reposition** | The bus protocol has changed. This board should either be changed to simulate a Feetech slave, or the "hanging bus" design should be abandoned and the IMU should be directly connected via SPI.**Recommendation: unchanged hardware, dual firmware protocols** ——The physical layers of the two are exactly the same (half-duplex single-wire TTL / 1 Mbps / 3 wires), the difference is**Packet format**with**Factory default value**, see [Hardware Solution Reverse](hardware-teardown.md) "Feetech STS/SCS protocol comparison" |
| 🟢 **The voltage is more suitable** | Fit HD-1910 native 5–8.4 V, no overvoltage operation like the XL330 |

---

## 9. How to check yourself: Five things you must do before replication

**This section is more important than all the above.**

The information of open source projects will be outdated and wrong, especially the schematic diagrams generated by AI. The following is this repository in practice
Summarized verification actions - each one corresponds to a real rollover.

### 1. Pin definition: Look through the pin table in the data sheet and match them one by one.

**Real case:** This repository has received one `imu_to_dxl` Schematic PR for . The picture is very complete, but the
The pins of LSM6DSV16X are connected wrong - check **ST DS13510 Rev 1 Table 1**(page 10) Found:

| feet | Manual Definition | Drawn in PR |
|---|---|---|
| **12** | **CS**(film selection) | ❌ Dislocation |
| **13** | **SCL**(SPI clock) | ❌ Dislocation |
| **14** | **SDA**(SPI data) | ❌ Dislocation |
| **2 / 3** | **SDx / SCx auxiliary interface**, manual requirements when not in use**Connect to GND** | ❌ as the main interface |

This board is made**Not working**Of. And discovering it only requires one thing:**Open the manual, turn to the pin table, and read it line by line.**.

> **Drawing a schematic diagram without reading the manual is equivalent to not drawing at all.** There are no exceptions to this statement.

### 2. Voltage margin: withstand voltage of each capacitor vs actual bus voltage

In the same PR, the input capacitor is marked **10 V**, while the bus is fully charged **8.4 V**. There seems to be a margin, but:
- MLCC Yes**DC bias effect**, 8.4 V is added to a 10 V specification MLCC, and the actual capacity may be reduced by more than half.
- There will be a peak in the back electromotive force of the battery and motor.

**Rule: The withstand voltage is at least 2 times the operating voltage.** 8.4 V bus, use 25 V.

### 3. Power-on status: What level is the mode selection pin at the moment of power-on?

CS pin level of LSM6DSV16X**Decide whether to use SPI or I²C at power-up**. If CS is left floating,
The moment of power-on is uncertain - sometimes it can run, sometimes it can't. This is the most difficult bug to find.

**Add a 10 kΩ pull-up to 3V3**, lock SPI mode.

### 4. Run ERC, and run to 0 Error 0 Warning

KiCad can be run from the command line:

```bash
kicad-cli sch erc --output erc.rpt your.kicad_sch
```

Common real problem: The power pin has no driving source (missing `PWR_FLAG`), two Power outputs collide together,
The pin coordinates are not on the connection grid (it looks like it is connected, but it is not).

### 5. Cross-validation: addresses and registers in software source code vs hardware

Microduck’s software is open source,**Code is specification**. Every address on the hardware can be found in the code:

| Hardware | Evidence in software |
|---|---|
| audio codec `0x18` | `deploy/audio/i2c3-pihat.dts` |
| ToF `0x29` / `0x52` | `tof/src/main.rs` of `ADDRESS_CANDIDATES` |
| IMU board ID 200 | `duck-control/src/model.rs` of `IMU_DXL_ID` |
| Servo ID assignment | Same as above,`JOINT_IDS` |
| i2c3 400 kHz | `i2c3-pihat.dts` of `clock-frequency` |
| BMI088 useless | `i2c3-pihat.dts` Note:`dormant`, `unused but still connected` |

**If it’s not right, one side is wrong.**

---

## Attached: The sources of all conclusions in this article

| Conclusion | Provenance |
|---|---|
| Where is the board installed? | `robot_walk.xml:235`(HAT), `:247`(master control), all are there `jaw_soft` body |
| 40 pin allocation | `ASE01187-C1_elec_RPI_Robot_HAT_SCH.pdf` GPIO table |
| HAT board specifications | Gerber `Edge_Cuts.gm1` Actual measurement; BOM.csv 47 lines / POS.csv 117 lines |
| Servo connection `+BATT` | Schematic Dynamixel page (4/6), marginally noted "3A max" |
| Only one buck | BOM.csv has only one inductor L4 in the whole table (FB1/2/3 are magnetic beads) |
| 12-byte register layout | `robotd` Source code, see [Hardware Solution Reverse](hardware-teardown.md) |
| Camera rotates 90° | `mediad/src/main.rs:82` |
| 8 ms steering delay | `duck-control/src/model.rs:84-86` |
| LSM6DSV16X pin | **ST DS13510 Rev 1, Table 1, Page 10** |

> This document is based on the officially disclosed MJCF model, STL grid, open source hardware engineering and runtime source code derivation.
> **Not physically verified**. If you find an error, please raise an issue.
