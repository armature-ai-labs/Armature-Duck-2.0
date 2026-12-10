# Microduck hardware solution reverse engineering

**Translated reference** · [English](hardware-teardown.en.md)

**Method**: The official open source Rust runtime, and to drive real hardware during the runtime, the device path must be hard-coded.
I2C address, register offset, baud rate and protocol.**Code is specification**.
All conclusions in this article come from `pollen-robotics/microduck` The source code, device tree and configuration files of the repository.

---

## 1. Overall structure

> 📍 **Let’s talk about the most common mistake first.**: **The main control board, HAT, and camera are all in the head**(MJCF’s `jaw_soft` Rigid body,`robot_walk.xml:235` with `:247`), the camera is about 13 mm away from the center of the main control board and there is no joint in the middle. The inner cavity of the torso is basically occupied by the two hip yaw servos, and the battery is externally hung at the rear and lower part of the fuselage.
> There are only two wire bundles passing through the three-degree-of-freedom neck: the servo bus and `+BATT` Power supply.
> See details [Electronic control purchasing list · Where are the boards installed?](electronics-shopping-list.md#first-figure-out-where-are-the-boards-installed).

```
                    ┌──────────────────────────────┐
                    │   Radxa Zero 3W (RK3566)     │  65 × 30 mm
                    │   Armbian / Kernel 6.1.115      │  Pi Zero Form
                    └──┬────────┬─────────┬────────┘
          /dev/ttyS2   │        │ 40-pin  │ MIPI CSI
          1 Mbps UART  │        │         │
        ┌──────────────┘        │         └── IMX219 Camera (reverse 90°)
        │                       │
        │              ┌────────▼─────────────────┐
        │              │  Pollen RPI Robot HAT    │  65×30mm Homemade board(Open source)
        │              │  i2c3 @ 400kHz           │
        │              │   ├ TLV320AIC3104  0x18  │ Audio codec
        │              │   ├ BMI088   0x19/0x68   │ Welded but useless
        │              │   └ Stemma J5 → ToF 0x29 │
        │              │  The battery is powered via this board            │
        │              └──────────────────────────┘
        │
   ═════╪═══════════ Dynamixel Bus (Protocol V2, 1 Mbps) ═══════════
        │
        ├── 15 × Dynamixel XL330    ID: Left leg 20-24 / neck and mouth 30-34 / Right leg 10-14
        └── imu_to_dxl v2 Board         ID: 200      ← The second homemade board
              └ LSM6DSV16X
```

**Core design ideas**: **One Dynamixel bus does it all**. IMU does not use I2C, but is made into Dynamixel
The slave machine is hung on the servo bus and connected to the servo**Same time `sync_read` Transaction**is read out.
The battery voltage does not require a fuel gauge - directly read the self-supply voltage reported by the servo.

---

## 2. Main control: Radxa Zero 3W

| Project | value | Source |
|---|---|---|
| SoC | **RK3566** | `compatible = "radxa,zero-3w", "rockchip,rk3566"` |
| Form | Pi Zero, 65×30mm, 40-pin header | with `pcb__raspberry_pi_zero_2_w.stl` Same size |
| System | **Armbian**(Debian system), vendor kernel 6.1.115 | `armbianEnv.txt`,overlay comments |
| Servo serial port | **`/dev/ttyS2`** | `deploy/robotd.toml` |
| NPU | **0.8 TOPS / INT8 / single core**, node `npu@fde40000`, **Armbian is turned off by default** | `npu-bringup.md`; overlay + `setup-npu.sh` + Restart, see details [§Seven-two](#part-2-of-7-npu-and-onboard-visual-reasoning) |
| Reasoning | ONNX Runtime ≥1.23 (1.28.0 installed),`dlopen` Loading | `Cargo.toml` workspace metadata |
| NPU inference | rknn-toolkit2 runtime | Same as above |

> 💡 **This is the most important one**: The main control is not a customized carrier board, it is**Commercially available Radxa Zero 3W**.
> My previous judgment that "RK3566 custom carrier board cannot be purchased" was wrong - it is an off-the-shelf module.

---

## 3.`imu_to_dxl` v2 - the only board you need to draw yourself

**The most ingenious design and the easiest one to copy yourself.**

| Project | value |
|---|---|
| IMU chip | **LSM6DSV16X**(ST 6-axis with SFLP hardware sensor fusion block) |
| Interface | **Dynamixel bus**(not I2C!) |
| Bus ID | **200** |
| Register address | **124** |
| Control loop read | 12 bytes |
| Complete diagnostic block | 20 bytes (including raw acceleration, sample count, status flag) |

### 12-byte block layout

| Byte | Content |
|---|---|
| `0..6` | gyro x/y/z, `i16` Little-endian raw count, range **±500 dps**, **17.5 mdps/LSB** |
| `6..12` | SFLP quaternion x/y/z,**IEEE half precision (fp16)**; `w = √(1 − x² − y² − z²)` |

### Why is it designed like this?

1. **Does not occupy additional bus** —— and 15 servos at the same time `sync_read` Read back, zero overhead
2. **The host does not need to run posture fusion** ——The SFLP block of LSM6DSV16X directly outputs the game rotation quaternion in the chip,
   Also estimate the gyro zero bias yourself
3. **Only pass the three components of w** ——The unit quaternion saves one byte pair, and 12 bytes can be squeezed into one transaction

### 📍 This board is installed on the torso, not in the head - and the orientation is programmed

**This is the easiest thing to get wrong**, because the main control board and HAT are both in the head, it is easy to think that the three boards are all in the head. Four pieces of evidence:

**① The official runtime source code clearly states**

`duck-control/src/imu.rs` The first line at the beginning is `//! The imu_to_dxl v2 board (LSM6DSV16X), decoded.`,
And the three quantities it outputs are all labeled in the body coordinate system:

```rust
pub struct ImuData {
    /// Angular velocity in the trunk frame, rad/s.
    pub gyro: [f64; 3],
    /// Projected gravity in the trunk frame, unit vector. Upright is `[0, 0, -1]`.
    pub gravity: [f64; 3],
    /// Orientation, trunk→world, scalar-first `[w, x, y, z]`.
    pub quat: [f64; 4],
}
```

**② The installation orientation is a constant and cannot be installed casually.**

```rust
/// The board is mounted so that trunk = `[+raw_z, +raw_y, −raw_x]`, a +90° rotation about Y.
pub const DEFAULT_MOUNT: [f64; 4] = [FRAC_1_SQRT_2, 0.0, FRAC_1_SQRT_2, 0.0];
```

that is **Torso X = Chip +Z, Torso Y = Chip +Y, Torso Z = Chip −X**(+90° around Y axis).
When decoding `rotate(self.mount, gyro_sensor)` Transfer sensor readings to the torso system.

**③ All strategic sensors in MJCF are tied to the torso**

| Site | The body chain it belongs to | Is there any sensor binding? |
|---|---|---|
| **`imu`** | **`trunk_base`** | ✅ `framequat` / `gyro` / `accelerometer` Tie it all up |
| `head_imu` | `trunk_base > neck > neck_pitch > yaw_roll_motion > jaw_soft` | ❌ None |

`banana_pcb_locker` In full text**Appears only once**, also there `trunk_base`(`robot_walk.xml:92`).

**④ The IMU in the head is HAT’s BMI088, and the software does not use it.**

The original text of the device tree comment is "**dormant** BMI088’‘(**unused** but still connected) BMI088’
(`deploy/audio/i2c3-pihat.dts:11,31`), corresponding to no sensor binding in the above table `head_imu` site.

#### Why physically it has to be on the torso too

Of the 61-dimensional observations of the policy, only those from the IMU **Angular velocity** and **Projected Gravity** Two items,
**They only depend on the attitude of the rigid body to which the IMU is attached, and have nothing to do with which point on the rigid body the IMU is installed on.**.

And the head hangs on `neck → neck_pitch → yaw_roll_motion` **Three series joints**After.
What is read in the head installation is the posture of the head, which is three joints different from the torso, but there is no neck angle compensation item in the observation——
The simulation is tied to the torso and the real thing is attached to the head. There is a direct mismatch between sim-to-real.

→ **The position can be freely selected within the torso, and the orientation must be determined and known.**
If the orientation is different from the official one, change it. `SflpDecoder::new(mount)` Just pass in your own quaternion, this constructor is reserved for this purpose.

#### The lock is on the back of the torso, not in the inner cavity

put `robot_walk.xml` inside `trunk_base` of various parts `pos`/`quat` Actual measurement after applying to the corresponding STL (trunk coordinate system, mm):

| Parts | X | Y | Z | Dimensions |
|---|---|---|---|---|
| **`banana_pcb_locker`** | **−32.3 … −28.5** | −27.0 … +27.0 | +31.5 … +38.1 | 4 × 54 × 7 |
| `right_shell` trailing edge | **−27.8** | | | |
| `np_f970` Battery | −55.3 … −16.7 | ±10.3 | −39.3 … +31.6 | 39 × 21 × 71 |
| `xl330` ×2 hip yaw | −8.5 … +20.5 | ±(7.5…27.5) | −13.0 … +21.0 | 29 × 20 × 34 |
| `imu` Site | −21.0 | +0.07 | −14.7 | — |

**The entire X range of the lock falls outside the rear edge of the right shell**(−32.3 < −27.8), 0.7～4.5 mm backward ——
It is attached to**Back of case, top of battery**A horizontal bar of**Not in the trunk cavity**.
It is normal not to find it in the lumen.

> ⚠️ "The lock is pressed `imu_to_dxl`"Still inference - MJCF doesn't have any geometry for the plate itself.
> There is only one hard constraint:**The IMU must be rigidly attached to `trunk_base` on**.
>
> ⚠️ The name of the grid file `np_f970.stl`, but the measured 39 × 21 × 71 mm is **NP-F550** size,
> The real F970 is about 60 mm thick. see [Battery model errata in BOM](../BOM.md).

### What do you need to make this board yourself?

- LSM6DSV16X (or pin-compatible ST 6-axis)
- A small MCU as a Dynamixel Protocol V2 slave (STM32G0 / CH32V is enough)
- Half-duplex TTL transceiver (Dynamixel bus is single-wire half-duplex)
- Power is taken from the bus

**This is the most worthwhile board to draw in the entire project.**, fewer components, clear logic, and open protocol.

---

## 4. Pollen RPI Robot HAT—— **Officially open source, no need to draw it yourself**

> 📌 **Errata (2026-09-03)**: This section was previously treated as "not open source, needs to be reversed".**This is wrong.**
> This board is [`pollen-robotics/elec_RPI_Robot_HAT`](https://github.com/pollen-robotics/elec_RPI_Robot_HAT)
> There is a complete open source project (**Apache-2.0**): KiCad 9 schematic diagram and PCB, Gerber, BOM, patch coordinates, STEP,
> and all device manuals. At that time, I only searched `microduck` Main repository, missing the same organization `elec_` Prefixed hardware repository.

**Conclusion: You can directly download the official Gerber proofing for this board. This section is reserved as a comparison record of "reverse vs. real thing".**

### ⚠️ Four warnings you must read before proofing

**1. This board has no charging circuitry and no USB-C input.**

There is one in the repository `pwr_supply_charge.kicad_sch`, it is easy for people to think that there is charging on the board.**It is an orphan drawing** ——
`main.kicad_sch` Only instantiated `audio / dynamixel / power / sensors` Four sub-pictures, without hanging it;
The title bar of the drawing says something else (`Chromapi's Power Supply & Charge`).

Production BOM actual measurement verification:`CN3302`(lithium battery charging IC),`HY2120`(protection), USB-C female socket,
Power switch, indicator LED,`AO4435`/`FDS6630A` —— **None**.

There are only two power devices on the board:

| bit number | Device | Function |
|---|---|---|
| `U10` | **LM5050-1** | Ideal diode OR-ing + shutdown detection (IO_06). ⚠️ it’s on the buck **After**of `+5V` That path is not the anti-reverse connection of the battery input terminal. See the errata of the power tree below. |
| `U9` | **AP63205** | Buck Converter |

> **Conclusion: The battery must be charged with an external charger.** Plugging in USB-C will not charge the robot.

### Power tree for HAT (Schematic page 4/6 `dynamixel.kicad_sch` Check)

```
NP-F550 Battery ──► +BATT ──┬──► J13 / J14  Dynamixel-3(TTL 3P, JST EH 2.5mm)
  2S, 6.6–8.2V           │      Sutra TH1 100R Thermal, schematic notes‘3A max’
                         │
                         ├──► J3 / J11   Dynamixel-4(RS-485 4P, JST EH 2.5mm)
                         │      Direct +BATT, by U8 SIT3088E driver
                         │
                         └──► C19 10µF/63V ──► U9 AP63205 + L4 6.8µH ──► Q2 / U10 LM5050-1 ──► +5V
                                                 2A / Fsw 1.1MHz         Ideal Diode ORing         │
                                                                         + Shutdown detection (IO_06)       │
                                                                                                  ├─► Raspberry Pi 40 Needle J4
                                                                                                  ├─► Audio amplifier PAM8406D
                                                                                                  └─► U3 XC6206P182 → +1V8(codec)
```

> `+3V3` In turn, the main control side supplies HAT via pin 40, which is not generated by HAT itself.
>
> ⚠️ **Errata (2026-09-04)**: This article previously drew U10 LM5050-1 as `+BATT` of**Preamplifier**, **Wrong position by one level**.
> Sort by the actual X coordinate of each symbol on the schematic Power page:
> `+BATT(153) → C19(219) → U9 AP63205(302) → L4(392) → Q2(558) → U10 LM5050-1(568) → +5V(635)`
> —— **U10 and Q2 after buck `+5V` That way**(In conjunction with "Switch off detection" of IO_06),
> It is not the anti-reverse connection of the battery input terminal.**"The servo eats `+BATT` Battery original pressure" This conclusion is not affected.**

**Key points: The servo eats `+BATT`, no `+5V`.** There is only one buck (U9) and one inductor (L4) on the board.
5 V that way is for the Raspberry Pi, and 2 A can’t carry 15 XL330s. this is
[XL330 is operating under overpressure](actuator-selection.md#-voltage-truth-xl330-is-running-overvoltage)Schematic-level evidence of.

By the way: The input side of the HAT is designed for high voltage (`C19 10µF/63V`, `C20 100nF/50V`, the comment reads
`Power 24V 5A i.e. 7s/25c, from 21V to 29V`)——because it is Pollen to
Made by "small/medium size robots"**Universal HAT**, ​​not Microduck specific.
So the servo bus voltage depends entirely on what battery you plug in; Microduck plugs in 2S.

**2. Opening the KiCad project requires another repository.**

In the HAT repository**No** `sym-lib-table`, `fp-lib-table` or any `.pretty` Directory,
But the schematic refers to `Library_Pollen`, `LCSC_parts_lib`, `Lib_Pollen`. These are in
[`pollen-robotics/lib_KiCAD`](https://github.com/pollen-robotics/lib_KiCAD) inside
(`Symbols/Library_Pollen.kicad_sym`, `Footprints/Lib_Pollen.pretty`, `LCSC_parts/`).

If you open it directly without installing it, there will be a bunch of unresolved symbols.
**No need if you just want to make a sample** ——Use directly `production/` Gerber in.

**3. Four-layer board, 118 patch positions, must use SMT service.**

`kicad_pcb` The layer definition of is `F.Cu / In1.Cu / In2.Cu / B.Cu`. BOM 47 rows 123 components,
Including **codec for VQFN-32** and **BMI088 for LGA-16** ——Hand welding is not practical, just choose SMT when placing an order.

DNP (not posted) 5 lines in total:`C25`, `R10/R11`, `R16/R17/R41`, `R36/R37`, and **`U4`**.

**4. `U4 = CAT24C32` Not posted → This is not a self-identifying HAT.**

The EEPROM location is empty, so it does not match `hat-plus-specification` Automatic detection process,
The system does not automatically recognize this board. Device tree overlay must be configured manually.

### Supplement: The Dynamixel side is actually dual-system

| bit number | Interface | Description |
|---|---|---|
| `J13 / J14` | **TTL 3P**(JST EH 2.5mm) | Microduck’s XL330 goes this way |
| `J3 / J11` | **RS-485 4P**(JST EH 2.5mm) | by `U8 = SIT3088E` driver |
| `TH1` | 100R thermistor | Overcurrent protection |

In other words, this board**Can drive both TTL and 485 Dynamixels, as well as Feetech servos**(Just change the line).

### Supplement: It is not a Microduck specific board

This is a "universal HAT for small/medium-sized robots" with three known users:

- **Microduck**(this project)
- Pollen's own **Grabette / Casquette**(running on Pi 4)
- Third party **[`Rhoban/microban`](https://github.com/Rhoban/microban)** —— 19×XL330 + Pi Zero 2W + 2×18650 bipedal robot,
  **There is a fully disclosed BOM + assembly + printing guide**(The whole machine is about $567), worth comparing when purchasing

> `Rhoban/microban` The description of this board in the BOM is worth remembering:
> *"Unlike other components, the RPI Robot Hat is not off-the-shelf: it is an open source board that you need to send to a factory to build yourself."*
> —— **Open source ≠ available**, still have to proof.

### Comparison of reverse conclusion and official BOM

| Reverse introduction of this article | Official BOM Actual | Result |
|---|---|---|
| audio codec @ `0x18` | `U2 = TLV320AIC3104IRHBR` | ✅ |
| BMI088 @ `0x19/0x68`, welding is useless | `U11 = BMI088` | ✅ |
| Pull up "Single pair 10k,**R12/R13**’ | `R12, R13 = 10k` | ✅ **The bit number is completely hit** |
| ‘Stemma **J5** Interface" | `J5–J8 = JST SH 1mm 4P` | ✅ |
| Pi Zero form 40 pins | `J4 = 2x20 rasp HAT zero SMD` | ✅ |

### In reverse direction**Didn’t see it**part (not reflected in the source code)

| Device | Function |
|---|---|
| `U1 = PAM8406D` | Class D Audio Amplifier |
| `MK1` | **Onboard MEMS microphone**(LCSC `C7587901`). ⚠️ The Value of the official BOM is write-only `Microphone_MEMS`, there is only "Onboard Mic." next to the schematic diagram.**No model given**;The previously written LMA2718 has no source and has been withdrawn |
| `U10 = LM5050-1` | Ideal diode controller (anti-reverse connection / OR-ing) |
| `AP63205` | Buck Converter |
| `CAT24C32` | EEPROM - Identification required by Raspberry Pi HAT+ specification |
| `J1/J2/J9 = Wago-2` | Screwless terminals: external speakers, second microphone |
| `J3/J11`, `J13/J14` | Dynamixel 4P / 3P connector (JST EH 2.5mm) |

The official README also gives two pieces of information that cannot be read in the source code:

- **Supply range 5–28 V**, the design is**Take power from the motor interface**
- Dynamixel **Both TTL and RS485 are supported**(Just change the line, it can also drive the Feetech servo)

### Onboard devices

| Device | I2C address | Description |
|---|---|---|
| **TLV320AIC3104** | `0x18` | TI audio codec, I2S data + I2C control |
| **BMI088** | `0x19` / `0x68` | **The film is really attached but the software is not used**(BOM `U11`; Note the original text "dormant", "unused but still connected"). Outsiders say that Microduck "has two IMUs" refers to it |
| **ToF** | `0x29` or `0x52` | Not on board, passed **Stemma/Qwiic J5** External. Firmware**Supports both VL53L5CX and VL53L8CX**, automatically identified by revision ID |

- I2C bus: 40-pin **pin 3 / pin 5**(`GPIO1_A0` = SDA, `GPIO1_A1` = SCL)
- Bus speed **400 kHz**(limited by codec and BMI088; VL53L5CX could run 1 MHz)
- Pull up:**Single pair 10k, R12/R13**
- Audio clock: MCLK **12 MHz** Fixed crystal oscillator, I2S sysclk **12.288 MHz**(256 × 48kHz)
- **The internal power supply of the robot passes through this board**(Battery → HAT → Master)

### ⚠️ A pit they have stepped on themselves (it is clearly written in the comments)

RK3566 `i2c3` The controller is running in the original DTB **M1 pinmux**(`GPIO3_B5/B6`, near the USB-C port),
Service **FUSB302 USB-C PD Controller**. And the pin 3/5 used by HAT happens to be `i2c3` of **M0 pinmux**.

Their overlay re-muxes the controller to M0 and disables the fusb302 node. Consequences:

- **USB-C PD negotiation lost**
- However, when FUSB302 is powered on, Rd appears on the two CC lines by default (`SWITCHES0 = PDWN1|PDWN2`),
  So USB-C charger (either PD or regular)**Still giving 5V** ——The board originally only needs 5V
- The internal power supply of the robot is powered by the battery and passes through HAT, which has nothing to do with this.
- maskrom flashing is ROM code, not affected

> Earlier versions used **bit-bang I2C**(`i2c-gpio-pihat`), high CPU usage.
> After changing to hardware I2C, **15 Hz ToF stream**Becoming affordable.
> The two modes are mutually exclusive.`install.sh` Passed `MICRODUCK_I2C_MODE=hw|bitbang` Select.

### Stable device node

`/dev/i2c-3` The soft link through udev rules is **`/dev/i2c-pihat`**, the consumer code does not need to be changed in the two modes.

---

## 5. Servo bus

| Project | value |
|---|---|
| Motor | **Dynamixel XL330 × 15** |
| Agreement | **Dynamixel Protocol V2** |
| baud rate | **1 Mbps**(Register `baud_rate = 3`) |
| Serial port | `/dev/ttyS2` |
| Rust libraries | [`rustypot`](https://github.com/pollen-robotics/rustypot)(Pollen’s own) |
| Control loop | **50 Hz** |

### ID assignment

```
Left leg   20  21  22  23  24     hip_yaw / hip_roll / hip_pitch / knee / ankle
neck and mouth 30  31  32  33  34     neck_pitch / head_pitch / head_yaw / head_roll / mouth
Right leg   10  11  12  13  14     (Mirror image of left leg)
IMU Board 200                    imu_to_dxl v2
```

> **The 15th servo is the mouth (ID 34, index 9).** All alpha strategies are
> `obs[1,61] → actions[1,14]`, action vector**Skip this index**——The mouth is controlled by the upper logic,
> Not controlled by policy.
>
> This set of ID assignments and **Open Duck Mini v2 exactly the same**(20-24 / 30-33 / 10-14),
> Just one more 34. Proven lineage.

---

## Five-two, communication plan (confirm item by item)

### Main bus: single-wire half-duplex TTL UART —— **Not RS232, not RS485**

| Project | value | Basis |
|---|---|---|
| Electrical layer | **3-wire TTL half-duplex**(data line + VDD + GND) | XL330 product specifications: 3-pin JST, TTL |
| logic level | **3.3 V** | RK3566 IO level |
| Agreement | **Dynamixel Protocol V2** | `.with_protocol_v2()` |
| Rate | **1 Mbps** | `BAUD_RATE = 1_000_000`,EEPROM register `baud_rate = 3` |
| port | `/dev/ttyS2` = RK3566 **UART2, M0 pinmux** | `robotd.toml`, `uart2-m0` overlay |
| Mount device | **16**:15 servos + 1 IMU board | `ids = [200, 20..24, 30..34, 10..14]` |
| Single transaction | one `sync_read` Covers all 16 devices, registers **124–136** | `bus.rs` |

> ❗ **Not RS485**. RS485 is a differential two-wire, only used by Dynamixel’s XM/XH series (4-pin).
> XL330 Yes **TTL single wire half duplex**(3-pin). Search all repositorys `rs485|rs232|half-duplex|direction pin`
> **Zero hits** —— There is no direction control GPIO in the code, please explain**Direction switching is completed by hardware automatic direction circuit**,
> This part of the circuit is on the HAT board.

### ⚠️ Armbian pitfall: UART2 runs to log in to the console by default

> `robotd-design.md` §Original text: Armbian runs on UART2 by default `serial-getty@ttyS2`,
> `agetty` Will occupy the serial port. Must `systemctl mask serial-getty@ttyS2`.
> Officially used `fuser -v /dev/ttyS2` It was found that `agetty` Do it.

### List of other interfaces

| Interface | Purpose | Parameters |
|---|---|---|
| **UART2 (ttyS2)** | Servo + IMU board | 1 Mbps TTL half duplex |
| **I2C3 (M0, pin 3/5)** | audio codec / ToF / (unused BMI088) | 400 kHz |
| **I2S3 (i2s3_2ch)** | Audio data | MCLK 12 MHz, sysclk 12.288 MHz |
| **MIPI CSI** | IMX219 camera | I2C control address 0x10 |
| **Bluetooth** | handle (`padd`), mobile App (`btd`) | Radxa Zero 3W Onboard |
| **WiFi** | WebRTC video, distribution network (`configd`) | Onboard |
| **USB-C** | Power supply + maskrom flashing | PD negotiation is sacrificed by overlay |
| **Unix socket** | JSON-RPC between daemons | Not hardware |

---

### Feetech STS/SCS protocol comparison

Many people ask:**After switching to Feetech servos, is the idea of "making the IMU the 16th device on the bus" still valid?**

**Established.** Feetech STS/SCS has its own batch read command `SYNC READ`(`0x82`), usage is consistent with Dynamixel.
The only difference is**How to get the response back?**.

| | Dynamixel V2(XL330) | FIT STS/SCS |
|---|---|---|
| Physical layer | Half-duplex single-wire TTL, 3-wire, 1 Mbps | **identical** |
| Connector | JST EH 2.5 mm | 5264, both are 2.5 mm (⚠️ the spacing is the same, it is recommended to confirm the buckle details of the shell with the actual object) |
| Baotou | `FF FF FD 00` | `FF FF` |
| Verification | CRC-16 | `~sum`(Negative sum) |
| Batch read | `sync read`(**Officially used**)<br>Also `fast sync read` 0x8A, but**Not used** | **`sync read` 0x82** |
| Response mode | per device**an independent package** | per device**an independent package** |
| Bus turn/cycle | 17 times ⚠️ | 17 times ⚠️ |
| ID range | 0–252 | 0–253 (Register 5) |
| Baud rate setting | Register `baud_rate = 3` | Register 6,`0 = 1M` |

**Evidence**: `scservo_sdk/group_sync_read.py` —— `syncReadTx()` Send a command packet,
`syncReadRx()` Recover a buffer, and then `readRx()` Press `[0xFF, 0xFF, scs_id]` Match the headers one by one and segment them:

```python
result, rxpacket = self.ph.syncReadRx(self.data_length, len(self.data_dict.keys()))
while (rx_index + 6 + data_length) <= rx_length:
    if (headpacket[2] == 0xFF) and (headpacket[1] == 0xFF) and headpacket[0] == scs_id:
        break
```

> ⚠️ **"17 times" is protocol inference (1 command + 16 devices each returns one packet), not actual measurement.**
> Conversion to milliseconds depends on tri-state buffer switching speed, packet gap and actual read register length - measured with FE-URT-1 upon delivery.

#### Critical Correction: Official**No**use `fast sync read`

Protocol V2 `fast sync read`(`0x8A`) can indeed put all responses into one packet and push the bus direction to 2 times.
**But Microduck's runtime doesn't use it** ——Full database search `fast_sync_read` / `0x8A` **Zero hits**,
`duck-control/src/bus.rs:236` Adjusted to normal `sync_read_raw_data`:

```rust
.sync_read_raw_data(&self.ids, READ_ADDR, READ_LEN)
.map_err(|e| IoError::Bus(format!("combined imu+motor sync_read: {e}")))?;
```

This is also the same as `model.rs:84-86` That phrase “500 µs **per device** × 16 devices = 8 ms" Self-consistent ——
**The per-device redirection delay is not multiplied by 16 if the reply is scrambled into one packet.**

**So the response mechanism on both sides is the same**: A command packet is sent out, and each device returns an independent status packet.
Feetech is not "without batch reading", and Dynamixel is not using its faster variant.
There are only two real differences:**Packet format**, and the factory default value below.

#### ⚠️ A counter-intuitive discovery: Feetech has an advantage in factory delay

STS memory table number `7 (0x07)` No. **Return Delay Time**: **Default 0**, remarks **"Not functional on STS"**.

The XL330 is shipped from the factory `250`, that is **500 µs/device** —— `duck-control/src/model.rs:84-86` Original text:

> `return_delay_time` … the XL330 ships at 250, which is 500 µs of turnaround **per device**.
> Across **16 devices** that is **8 ms per tick — 40% of a 20 ms budget**

The official must write 0 to this register to eliminate it.**Feetech naturally does not have this expense**, its extra steering cost is largely offset by this one.

#### Another register on the Feetech side that should be adjusted

STS memory table number `8 (0x08)` No. **Response Level**, default **1**(all commands answered).
Change to **0** After that, only read and ping packets are returned, and ordinary write instructions no longer occupy the bus time——
Write with the official XL330 `return_delay_time = 0` It’s the same type of action.

> **The factory default value is for general scenarios, and the high-frequency control loop must be adjusted by yourself.**

---

### Alternative model: Feetech HD-1910-C001

> 📄 **The data source has been upgraded (2026-09-08)**: Previously, the single value on the product page during the pre-sale period was used, but now the manufacturer's official specification is used.
> **"HD-1910-C001 String Type Specification" A/0, first issued on 2026-09-07**(Documents sent by the manufacturer to the customer for confirmation,
> This repository does not reprint PDF as a rule). Many values ​​are inconsistent with the old records. Please correct them one by one as follows.

Free button **4.8 / 6 / 7.4 V** The third gear gives parameters. The 2S bus in this scheme is **6.6–8.2 V**,
**The column closest to 7.4 V**, the following table is based on it, 6 V is given in brackets:

| item | XL330-M288-T | **HD-1910-C001** | Judgment |
|---|---|---|---|
| **Voltage range** | 3.7 – **6.0** V (recommended 5.0) | **4 – 8.4 V** | ✅ Bus 6.6–8.2 V **completely within the rated range**<br>⚠️ Old records are written starting from 5 V, which is actually **4 V** Starting |
| **Dimensions** | 20 × 34 × 26 mm | **34 × 20 × 23 mm** | ✅ The first two dimensions are in the same group, and the third dimension**Thin 3 mm** |
| **Weight** | 18 g | **21 ± 2 g** | ⚠️ Single +3 g,**15 pieces = +45 g**(old record 22.5 g is wrong) |
| **Stalled rotor torque** | 0.52 N·m @5V／0.60 @6V | **15 kg·cm ＝ 1.47 N·m** @7.4V<br>(12 kg·cm ＝ 1.18 N·m @6V) | ✅ About 2.5 times. The old record "10 kg·cm" is a conservative value on the product page |
| No-load speed | ~103 RPM @5V | **113 RPM**(0.088 s/60°)@7.4V<br>(92 RPM @6V) | Quite |
| Rated load | — | **3.7 kg·cm ＝ 0.363 N·m** @7.4V<br>(3.0 kg·cm @6V) | |
| **Stalled rotor current** | ~1.5 A @5V | **2.0 A** @7.4V(1.6 A @6V) | ⚠️ The old record "1.8 A" does not have this gear, see the current calculation below |
| **Rated current** | — | **900 mA** @7.4V(690 mA @6V) | ⚠️ The old record "500 mA" is **4.8 V** that column |
| No-load current | — | ≤210 mA @7.4V(≤180 mA @6V) | |
| Quiescent current | — | **20 mA** | |
| Kt constant | — | 7.5 kg·cm/A | |
| Angle sensor | — | **12 bit magnetic encoding**(0.088°/step) | |
| Reduction ratio/gear virtual position | — | 1/320 ／ ≤0.5° | |
| Lifespan | — | >100000 times | |
| Housing/Gear | — | **PA66+GF43%** / metal teeth | The old record "PA + Fiber" is not specific enough |

#### The motor comes with three electronic protections (Specification Book 7-11)

**Abnormality detection is done in the motor firmware, and the host does not need to poll.** However, the factory default state requires attention:

| Protection | Action | Factory status |
|---|---|---|
| **Overcurrent** | Current >0.5 A for 2 s → turn off the output; resend the position command to clear the flag;**Threshold and duration can be customized** | ❗ **Off by default** |
| **Overvoltage** | >10 V or <4 V → Protection; automatically released when the voltage returns to normal;**The range can be customized** | ❗ **Off by default** |
| **Overheating** | >80 ℃ → Turn off torque output | ✅ Enabled by default |

→ **Overcurrent and overvoltage should be opened before installation.** 8.4 V full power falls within the 4–10 V window and will not trigger falsely.

All six items of feedback (7-10):**Input voltage/load/operating current/operating speed/operating temperature/position**,
Isomorphic to Dynamixel, all items used in the official runtime can be read (see [§ 6 · Officials are indeed reading the servo telemetry](#feetech-stsscs-protocol-comparison)).

The factory default operating mode is**Mode 4 "Pure position PD (Sim2Real)"**(7-12)——Exactly the one used for reinforcement learning implementation,
XL330 has no corresponding mode. There are also modes 0 angle servo / 1 constant speed / 2 constant current / 3 PWM open loop.

> ⚠️ **Don’t take it `HL-2915-C002` As a reference.** This specification was quoted earlier in this repository (for "Feetech Interface Conventions"),
> But it is **9–14 V (12 V typical)** servo,**Unable to connect to the 2S bus of this solution** ——9V does not start working.
> And it's**Connector pinout is completely opposite to HD-1910**(`1=GND / 2=Vcc / 3=Signal`, connector `AMP-3`),
> Copying will lead to wrong wiring. See details
> [`hardware/imu_to_dxl/README.md` · Feetech foot sequences vary by model](../hardware/imu_to_dxl/README.md).

**The voltage one reverses the characterization of the two routes.** The same set of 2S power supply:

- **XL330 is operating at overpressure**(Rated upper limit 6.0 V, actual operation 6.6–8.2 V, approximately 37% exceeded)——
  Pollen exchanges heat and life for torque. This is a compromise. See [Actuator Selection · Voltage Truth](actuator-selection.md#-voltage-truth-xl330-is-running-overvoltage)
- **HD-1910 is rated to match** ——The load range 6.6–8.2 V completely falls within 5–8.4 V, and there is no overvoltage.
  ⚠️ **But pay attention to the margin**:Battery**Fully charged 8.4 V** Exactly equal to the upper voltage limit of HD-1910, that is**Zero margin**.
  This repository's requirement for self-made boards is to "withstand a voltage of at least 2 times the working voltage." This is obviously not possible for servos.
  But at least it works within the manufacturer's ratings, while the XL330 is outside the ratings

> ⚠️ here**Not associated with MJCF `forcerange` Compare** ——That is the simulation limit of MuJoCo, not the manufacturer’s value.
> It is wrong to compare it side by side with the manufacturer's nominal stall value, see [Actuator selection](actuator-selection.md) Caliber description below the table.
>
> Also pay attention to the distinction: HD-1910 **0.98 N·m is stalled**, **The rated load is 3.0 kg·cm = 0.294 N·m**.

#### ✅ Electrical interface: Confirmed to be isomorphic with Dynamixel

| Conclusion | Basis |
|---|---|
| **TTL serial bus, three-pin interface** | On the official Feetech product page (pre-sale), the servo body is marked "Three-pin interface · TTL serial bus", and the feature column lists "TTL bus". The title of this page is "**Open source duck servo** ——Specially customized and developed for the duck AI doll” |
| Connector **`AMP-3P`** | `HD-1910-C001.stp` Assembly parts list |
| Foot sequence **`1=GND / 2=Vcc / 3=Signal/TTL`** | Feetech's "HL-2915-C002 String Type Specification" A/0 (2026-02-27) Page 4, Items 6-7, Connector Type `AMP-3`. This assembly also appears in the STEP of the HD-1910, both platforms share the same |
| Half-duplex asynchronous,**8 bit / 1 stop / no check** | Same as specification 7-2 |
| Baud rate 38400 ~ 1 Mbps,**Factory default 1 Mbps** | Same as specification 7-4 |
| ID 0–253, **Factory default ID 1** | Same as specification 7-3 |
| **Signal high level 2–5 V**, low level 0–0.45 V | Same as page 8, item 12 of the specification sheet |

→ **Completely isomorphic with Dynamixel TTL physical layer**(Half Duplex Single Wire / 1 Mbps / 3 Wire / GND-VCC-DATA),
`imu_to_dxl` The hardware does not need to be modified for Feetech, the difference is only in the packet format.

> ⚠️ "Feetech = TTL single line"**Only established for STS / SCS / HL branch**.
> Official Memory Table Manual (<http://doc.feetech.cn>) indicate **SMS series uses RS485, default 115200**,
> SHC series uses CANopen. You must check its own manual before changing series.

#### ⚠️ Four items are missing from the specification (must be confirmed in writing by the manufacturer)

| What’s missing | Why it matters |
|---|---|
| **At what volts is 10 kg·cm measured?** | The most important thing. If it is @8.4 V, the battery drops to approximately 0.7 N·m when it drops to 6.6 V.**Moment model that directly determines policy retraining**(BAM’s `vin_range` The torque curve depends entirely on it) |
| **Reduction ratio** | XL330 is 288.4:1. Reduction ratio is the key item in the BAM actuator identification model |
| **Encoder resolution** | Verbally called 12-bit, not listed in the specification, written confirmation is required |
| **Backlash** | MJCF has a dedicated `*_backlash` Modeling variant, this parameter affects the migration from simulation to real machine |

#### ⚠️ Current calculation: an calculation that should be done but has not been done before

**This is not a new problem on the Feetech route.** stalled **1.8 A × 15 ＝ 27 A**,
And the XL330’s **~1.5 A × 15 ＝ 22.5 A** Again well over four interfaces × 3 A = 12 A.
And the side note of HAT’s Dynamixel interface is **‘3A max’**, J13/J14 is also connected with TH1 100R thermal sensor.

In actual walking, they will not all stall at the same time - the official battery life is about 1 hour, the NP-F550 capacity is about 2200–2900 mAh,
The average current is about 2.5 A. But**Actions such as getting up, recovering from a fall, and kicking a ball will cause large currents in multiple joints at the same time.**.

**15 servos are divided into four connectors, and the current distribution and wire diameter of each port need to be recalculated.**

---

## Part 3 of 5: Why must I use Linux SoC and not STM32/ESP32?

The master controller should do these things at the same time:

| Mission | Load |
|---|---|
| ONNX Runtime running policy | `obs[1,61] → act[1,14]` @ **50 Hz** |
| WebRTC video streaming | 720p30 H.264, **Rockchip MPP hardware encoding** |
| RKNN NPU target detection | `duck_detect.rknn`, 2 Hz(**Thermal limit**, full speed 95°C) |
| GStreamer pipeline + congestion control | `rtpgccbwe` 7.6% of one core |
| Bluetooth controller + mobile app + WiFi | BlueZ protocol stack |
| Signed Firmware Update/Rollback | `updaterd` |

**The MCU can't do this** —— WebRTC + H.264 hardcoding + ONNX inference alone requires Linux + hardware encoder + NPU.

So the selection is:**RK3566 Quad-core Cortex-A55 + Mali-G52 + NPU, running Armbian**.

> 📌 But note:**Raspberry Pi Zero 2W used in the prototype stage**.
> `robotd.toml` Original annotation: 50 Hz control loop *"is inherited from the prototype, where it was
> chosen on a Raspberry Pi Zero 2W. It has never been re-derived on the Radxa."*
> Open Duck Mini v2 is still using Raspberry Pi Zero 2W - because it doesn't do vision and WebRTC.

### That `imu_to_dxl` What MCU is on the board?

**Not in the repository** ——That is the board's own firmware, not in this open source repository.
But the requirements can be deduced from the work it needs to do:

- do **Dynamixel Protocol V2 slave**(response `sync_read`, ID 200, register 124)
- Read **LSM6DSV16X**(SPI or I2C)
- **1 Mbps UART** + Half-duplex direction switching
- Pack SFLP quaternions into fp16

**STM32G0 / STM32G4 / CH32V203 / ESP32 are all sufficient.** This is the place where you can choose freely——
The master doesn't care what chip is inside as long as it behaves like a Dynamixel slave on the bus.

---

## 6. Power supply and battery

| Project | value |
|---|---|
| Battery | **Sony NP-F550**(L series camera battery),**2S lithium ion** |

> ⚠️ **It's NP-F550, not F970.** The upstream grid file is named `np_f970`, but its bounding box is actually measured
> **70.8 × 38.6 × 20.6 mm**, exactly the size of NP-F550/F570; only NP-F550 appears in the source code.
> True NP-F970 is about 60 mm thick and weighs about 300 g,**Can’t fit in and is seriously overweight**. See details [BOM](../BOM.md).
| Nominal | 7.2 V |
| Fully charged (under load) | **8.2 V** |
| Empty (under load) | **6.6 V** |
| Fuel gauge | **None** |
| ADC | **None** |

### How to measure voltage?

> Original annotation:*"There is no fuel gauge and no ADC. The only measurement available is
> what the servos report as their own supply."*

**Read the self-supply voltage reported by the servo directly through the Dynamixel protocol**, i.e. "battery as seen from the bus".
So this value**Will sink with the load and rise when stationary.** —— 6.6~8.2V This range is
**"Available load range"**, not the cell chemical range.

Battery EMA (~10 second time constant) drops to 6.6V → **Automatically sit down gracefully and shut down**.

> This design is very friendly to reproduction:**You don’t need to design any battery monitoring circuit**.

---

## 7. Sensor

### ToF depth

| Project | value |
|---|---|
| Chip | **VL53L5CX** or **VL53L8CX**(ST multi-zone ranging, two generations of the same set of interfaces) |
| Address | `0x29` |
| bus | i2c3 for HAT |
| Frame rate | 15 Hz |

Purpose:`theremin` Features - The distance of the hand in front of the beak is mapped to the pitch, and the mouth opens and closes according to the pitch.
Available with 0.10–0.70 m.

### Camera

| Project | value |
|---|---|
| Sensor | **IMX219**(= Raspberry Pi Camera v2) |
| I2C address | `0x10` |
| Device tree overlay | `radxa-zero3-rpi-camera-v2` |
| Installation | **Turn 90°** —— `mediad/src/main.rs:82` of `--rotate` Default 90, comment original text<br>‘the head camera is mounted **a quarter turn off**, and this is the one place that fact is written down’.<br>⚠️ `docs/project/media-bringup.md:472` Inside **180° is alpha machine**Outdated data for |
| Sensor mode | Nailed at 1920×1080@30 (avoiding the 21 fps upper limit in boot default mode) |
| Default output | 720p30, 2 Mb/s |
| Encoding | GStreamer + **Rockchip MPP Hardware Encoder** → WebRTC |
| HFOV | ~62° |

### Audio

| Project | value |
|---|---|
| Codec | TLV320AIC3104 |
| ALSA card name | `aic3104` |
| Microphone | Accept **Mic3R**(mono, right PGA), all other inputs are off |
| Output | Line out, volume 9/9 |

---

## Part 2 of 7, NPU and onboard visual reasoning

> This section is based on the upstream `docs/project/npu-bringup.md` with `duck-detect/` Organize.
> This is currently the only material that realistically describes "what the NPU of RK3566 can do."

### NPU specifications

| Project | value | Source |
|---|---|---|
| computing power | **0.8 TOPS, INT8, single core** | `npu-bringup.md` Beginning |
| Device tree node | `npu@fde40000` | Armbian factory `status = "disabled"` |
| Runtime | rknn-toolkit2 runtime `librknnrt.so` | Driver 0.9.8 / Runtime 2.3.2 (tested) |

### ⚠️ Two hard constraints that will block the reproduction

**1. The driver only exists in the manufacturer's kernel, not mainline.**

> Original text:*"The driver is the gate: it is part of the vendor kernel, mainline has none,
> and nothing in userspace can work around its absence."*

This is much more serious than "NPU is turned off by default". Change to the mainline kernel distribution (most Debian/Ubuntu official images),
**There is no NPU directly, and there is no solution in user mode.**. The system image cannot be changed casually during restoration.

**2. Armbian turns off the NPU nodes on every Radxa Zero 3.**

So an "original" board has: hardware, kernel, and drivers.**But no NPU**.

```bash
# Upstream approach: whatever robotctl update of preinstall hook Automatically run, failure is not fatal
sudo sh /opt/robot/daemon/current/scripts/setup-npu.sh
# Write overlay → Must restart → Confirm:
dmesg | grep rknpu
```

Script to run**The copy in the release package**, cannot run `/usr/local/sbin/robot-setup-npu` ——
The overlay source file and the script are put together, and there is nothing next to the separate copy when it is first run.

### Duck Detector

The model is trained in another repository `pollen-robotics/duck_detector`, it is already quantified when we get here. `.rknn`.

> ⚠️ **This repository is not public**(2026-09-04 actual measurement 404). The official document quotes it, but the training code is not available externally.
> Only the finished product can be obtained `.rknn`. If you want to train yourself, you have to build the YOLO training process from scratch.

| Project | value |
|---|---|
| Network | `yolo11n` @ **320×320** |
| Category | **Class 1**(It’s a duck) |
| Training set | **3 sessions, 150 frames in total** |
| mAP50 | **0.976**(leave on session) |
| INT8 quantized volume | **3.9 MB** |
| Quantified loss | Desktop measured 2/2 detection, frame overlap 95% (compared to float model) |

> 150 frames can reach 0.976 - single category, fixed target, limited scene, data requirements of this magnitude
> Good news for replicators.

### Measured performance (Radxa Zero 3, 2 Hz throttling, 30 frames × 3 rounds)

| Project | Actual measurement | Description |
|---|---|---|
| Delay p50 / p95 | **25.7 ms / 58.4 ms** | Inference + decoding, excluding JPEG decoding |
| CPU per frame | 20.7 ms | **NOTE: This is not an NPU overhead**, see below |
| SoC temperature | **63 °C** | When throttling is completed |

**That CPU number is easy to misread.** Delayed calculation is `infer` + `decode`;
The CPU column is the process CPU divided by the number of frames for the entire loop, so**also contains `letterbox_rgb`**——
A 1280×720 → 320×320 resampling, running on the CPU and not in the delay column at all.
Is the remaining part `rknn_run` Busy waiting (count NPU waiting on the CPU), the upstream itself has not measured it clearly yet.

> At 2 Hz it is just**4% of single core**. But before citing the “perceived cost,” these two pieces need to be tested separately.

On why 2 Hz is 2 Hz, see [§8 Two project details worth copying](#two-project-details-worth-copying)——
That's**Thermal limiting is not a preference**, full speed will reach 95 °C.

### Three engineering decisions worth copying

**1. `dlopen` Instead of a link.** `librknnrt.so` It is a vendor blob, not in any Debian repository;
Once you link it, there is no way to cross-compile it in CI. The price is to write one more `duck-detect/src/rknn.rs`,
The advantage is `cargo board --bins` It can still run on a laptop.`robotd` The same method is used to load ONNX Runtime.

**2. Let the runtime do the inverse quantization.** The output tensor of the quantized model is int8 + scale + zero point.
`rknn_outputs_get` It can be converted directly to float, and the upstream chooses to let it be converted——
Another way is to bring scale into the decoder,**One day I will quietly make a miscalculation.**.

**3. The order of investigation is "can it run → can it be recognized → how much does it cost".**
`duck-bench` Reported in this order. A model that runs but detects nothing,
Looks exactly like normal.

> ⚠️ **Quantifying the model's score is another set of scales.** The float model's 0.5 is not this model's 0.5.
> When something cannot be detected, first `--threshold` Tune in **0.2** I again suspect that the conversion is broken.

### What is still missing?

**Nothing on the robot can get a frame.** `mediad` There is a line just for this
raw NV12 tee branch, but**No IPC exposes it** ——This is why collecting the data set must be stopped first `mediad`
Only then can we grab the camera.

The upstream has given two paths (not mutually exclusive): one is to add `media.frame` Call, return a single frame;
The second is to move the detector into `mediad`, subscribe to the raw branch, run it every few Hz, and send the detection results to the status stream.

> The second one is the final form:**Perception is placed next to the sensor and outputs features instead of moving pixels**.

### Conclusion to the Replicator

1. **The system image cannot be changed casually** —— Must be with Rockchip manufacturer kernel (Armbian series)
2. The first thing to do when you get the board is**Turn on the NPU node and restart**, otherwise all reasoning is on the CPU
3. Want to train the model yourself,**Starting from 150 frames**There is available accuracy, and the threshold is lower than imagined.
4. Don’t expect to be able to take frames from the robot for secondary development now—— **The upstream link has not been opened yet.**

---

## 8. Key parameters on the software side (must be aligned when replication)

| Parameters | value | Description |
|---|---|---|
| Control loop | **50 Hz** | Inherited from prototype (specified on Raspberry Pi Zero 2W), on Radxa**Never revalidated** |
| Policy interface | `obs[1,61] → actions[1,14]` | Verification when loading, 51-dimensional old version will be rejected |
| `action_scale` | 0.9 (walking) / 0.8 (roller skating) | |
| Position P gain | **200** | When standing ×0.8 |
| Action low pass | head **0.5** / legs **0.7** | **Must be consistent with training**, otherwise the migration performance will decrease |
| Voltage Adaptation | Off by default | After opening `scale × (7.4 / Actual measurement EMA)`, clamp 6.0–9.5 V |

### Two project details worth copying

**1. Predictive soft landing (`limp_fall`)**

Don’t wait until you fall before reacting;**Extrapolation**: The projected gravity rotates with the torso, and its change rate is exactly
`-(ω × g)`, extrapolated using gyro data in the same 12-byte IMU block **300 ms**.
Be a robot**Already**Tilt exceeds approximately 26°,**And still continues to fall**, and the extrapolated landing point crosses the threshold →
Immediately reduce the gain from 200 to **50**, let the joints follow the external force,**Soft landing**.
After stopping (use the gyroscope to judge the stillness, not timing), use 600ms to return to the standing position.
Finally, it’s back to the standing policy.

> The reason is well written: the standing policy is "very good at standing up, very good at not falling down"——
> Can get up cleanly from a stationary prone/supine position, but from a dynamic fall it will repeatedly try and fail,
> Fight the floor with the gain of walking, and the motor pays for every attempt.

**2. The 2 Hz detected by the NPU is the thermal limit**

> Original annotation:*"2 is a thermal limit, not a preference"* ——Running at full speed will arrive **95°C**,
> CPU downclocked to **408 MHz**, then it becomes a robot that "cannot walk well in order to see clearly".

---

## 9. What should I do to reproduce this set of electronic controls myself?

### ✅Buy ready-made directly

| Parts | Model | Remarks |
|---|---|---|
| Master control | **Radxa Zero 3W** | Commercially available module,**Not a custom board** |
| Servo | Dynamixel XL330 × 15 | |
| Battery | **Sony NP-F550** + deck | Universal camera battery, accessories everywhere.**Don’t buy an F970, it won’t fit in it.** |
| Camera | Raspberry Pi Camera v2 (IMX219) | |
| ToF | VL53L8CX module (Stemma/Qwiic) | |

### 📥 Directly download a board from the official project

**RPI Robot HAT – No need to draw.**
[`pollen-robotics/elec_RPI_Robot_HAT`](https://github.com/pollen-robotics/elec_RPI_Robot_HAT)(Apache-2.0)
There is `production/` The catalog, Gerber, BOM, and patch coordinates are complete, and you can directly place an order for proofing patches.

If you want to simplify it (without recording and speakers), you can also not do it entirely—— **But you can’t just save and not make up for it.**:

- **A half-duplex direction circuit for the servo bus is required**(U5/U6/U7 set of three-state buffers, §5-2 of this article has demonstrated that "there is no direction control GPIO in the code, this part of the circuit is on the HAT board") → An additional ST/SC series bus adapter board is required
- Power Distribution → Off-the-shelf 5V UBEC
- ToF → directly connect to i2c3

The trade-off is losing onboard audio and Pi HAT+ identification. See purchasing [Electronic Control Procurement List § 6](electronics-shopping-list.md#six-or-two-pcbs).

### 🔧 The only board you need to draw yourself

**`imu_to_dxl`** —— There are no public projects in the entire network. This is**The only thing you have to rebuild yourself**A piece of.
LSM6DSV16X + small MCU (Dynamixel V2 slave) + half-duplex TTL transceiver.
The protocol and 12-byte register layout have been completely given in this article, just follow it for implementation.

### ⚠️ Pitfalls that must be paid attention to

1. **i2c3 conflicts with FUSB302** - Using pin 3/5 hardware I2C will lose USB-C PD negotiation
   (but normal 5V charging is still available). See Section 4.
2. **NPU is off by default** —— Armbian is not enabled before leaving the factory. To run the rknn model, you must refresh the overlay and restart.
3. **The camera is installed a quarter of a turn.** ——Required in software `rotate=90`, use hardware encoder to do it, don’t use it
   `videoflip`(That's doing a full CPU pass for every frame).
4. **Control loop 50 Hz not verified on Radxa** —— Officially admitted that it is from Raspberry Pi Zero 2W
   Inherited number.

---

## 10. Conclusion: This set of electronic controls can be reproduced

I previously judged that "the RK3566 custom carrier board cannot be purchased, and the PCB is a hard wall"——**This judgment needs to be corrected**:

- The master control is**Commercially available Radxa Zero 3W**, not a custom carrier board
- **The HAT board is officially open source**(KiCad + Gerber + BOM), no need to draw at all
- The rest `imu_to_dxl` There are very few components and the protocol has been completely restored. It is the only piece that needs to be made by yourself.

**The only remaining threshold is software**: Although the Rust runtime is open source (Apache-2.0), it is bound
The specific wiring of Radxa Zero 3W; if you follow the same master control,**You can run it directly when running**.

> Data source:`pollen-robotics/microduck` of `duck-control/src/{model,imu,bus}.rs`,
> `deploy/robotd.toml`, `deploy/audio/*.dts`, `deploy/overlays/*.dts`,
> `tof/src/*.rs`, `mediad/src/*.rs`, `docs/project/media-bringup.md`.
