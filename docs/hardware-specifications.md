# Quick Microduck Hardware Specs

> **There are four lists and one printing instruction in the repository, each of which has its own business:**
>
> | Documentation | No matter what | No matter what |
> |---|---|---|
> | [BOM](../BOM.md) | **Summary list**: All materials, quantities (counted from MJCF's geom reference), cost magnitude, and unresolved gaps | Which one to buy and how to print? |
> | [Electronic control purchase list](electronics-shopping-list.md) | Electrical controls**Which one to buy?**: Main control / camera / ToF / power supply / two PCBs / wires, Taobao real chain + pit avoidance | Quantity basis, mechanical parts |
> | [Machinery Procurement List](mechanical-shopping-list.md) | Mechanical parts**Which one to buy?**: Bearings/fasteners/consumables, Taobao real chain | Electrical controls |
> | **Quick Hardware Specs Check**(This is it) | **Parameters**: Values that must be aligned on the interface, voltage, protocol, and software sides | Prices and stores |
> | [print/README](../print/README.md) | **Print entry**: Select version, material and quantity in CAD repository | Procurement |
>
> The assembly part number corresponds to the screw in [CAD Repository](https://github.com/fanhao375/microduck-replica-cad#%E8%A3%85%E9%85%8D-bom).


> 📘 Newbies should read first [Getting Started with Hardware](hardware-getting-started.md)(Telling it one board at a time); see the complete derivation [Hardware Solution Reverse](hardware-teardown.md).

> One-page version. For the complete derivation process and evidence, see [hardware-teardown.md](hardware-teardown.md).
> All data from `pollen-robotics/microduck` Source code, device tree and configuration files —— **Code is specification**.

**one sentence**: Radxa Zero 3W (RK3566) running Armbian + a 1 Mbps TTL serial bus with 15
Dynamixel XL330 + two homemade boards.

---

## System Block Diagram

```
                ┌──────────────────────────────┐
                │   Radxa Zero 3W (RK3566)     │  65 × 30 mm
                │   Armbian · Kernel 6.1.115      │  Pi Zero Form
                └──┬────────┬─────────┬────────┘
      /dev/ttyS2   │        │ 40-pin  │ MIPI CSI
      1 Mbps TTL   │        │  I2C3   │
    ┌──────────────┘        │ 400kHz  └── IMX219 Camera (reverse 90°)
    │                       │
    │              ┌────────▼─────────────────┐
    │              │  Pollen RPI Robot HAT    │  65×30mm Homemade board(Open source)
    │              │   ├ TLV320AIC3104  0x18  │  Audio codec
    │              │   ├ BMI088   0x19/0x68   │  Welded but useless
    │              │   └ Stemma J5 → ToF 0x29 │  VL53L5CX/L8CX
    │              │  The battery is powered via this board            │
    │              └──────────────────────────┘
    │
════╪══════════ Dynamixel Bus · Protocol V2 · 1 Mbps ══════════
    │
    ├── 15 × XL330   ID Left leg 20-24 / neck and mouth 30-34 / Right leg 10-14
    └── imu_to_dxl v2 Board   ID 200   ← LSM6DSV16X
```

**Core Design**: One bus handles everything. The IMU does not use I2C, but is made into a Dynamixel slave and hung on the servo bus.
and 15 servos in**Same time `sync_read`** read out. The battery voltage does not require a fuel gauge either.
Directly read the self-supply voltage reported by the servo.

---

## Master control

| Project | value |
|---|---|
| Module | **Radxa Zero 3W** —— Commercially available module,**Not a custom carrier board** |
| SoC | **RK3566**(4× Cortex-A55 + Mali-G52 + NPU) |
| Dimensions | 65 × 30 mm, Pi Zero form factor, 40-pin Raspberry Pi compatible header |
| System | **Armbian**(Debian system), vendor kernel 6.1.115 |
| Strategic Reasoning | ONNX Runtime ≥1.23 (1.28.0 installed),`dlopen` Loading |
| NPU inference | rknn-toolkit2 —— **Armbian is turned off by default**, need to brush overlay and restart |

> Basis: device tree `compatible = "radxa,zero-3w", "rockchip,rk3566"`;
> "radxa" appears 182 times in the entire repository.

### Why is it rumored to be Raspberry Pi?

1. Homemade board name**Just call it "RPI Robot HAT"**
2. Pi Zero form + 40-pin Raspberry Pi compatible pin header
3. The camera is**Raspberry Pi Camera v2**(IMX219)
4. **The Raspberry Pi Zero 2W actually used in the prototype stage** —— `robotd.toml` Note: 50 Hz control loop
   *"is inherited from the prototype, where it was chosen on a Raspberry Pi Zero 2W"*

Predecessor Open Duck Mini v2 **Still using Raspberry Pi Zero 2W**, because it does not do visual and WebRTC streaming.

### Why you need a Linux SoC instead of an MCU

To run at the same time: ONNX policy inference @50Hz, 720p30 H.264 hardware encoding + WebRTC streaming,
NPU target detection, GStreamer congestion control (accounting for 7.6% of one core), Bluetooth controller + mobile App + WiFi.
**STM32/ESP32 can't do it.**

---

## Actuators and Buses

| Project | value |
|---|---|
| Motor | **Dynamixel XL330 × 15**(approximately 18 g each) |
| Electrical layer | **Single Wire Half Duplex TTL**(3 wires: Data + VDD + GND), 3.3V |
| Agreement | **Dynamixel Protocol V2** |
| Rate | **1 Mbps**(EEPROM `baud_rate = 3`) |
| port | `/dev/ttyS2` = RK3566 **UART2, M0 pinmux** |
| Mount device | **16**:15 servos + 1 IMU board |
| Control loop | **50 Hz**, once `sync_read` Covers all 16, registers 124–136 |
| Rust libraries | [`rustypot`](https://github.com/pollen-robotics/rustypot) |

> ❗ **Not RS232, not RS485.** RS485 is a differential two-wire, only used by Dynamixel’s XM/XH series.
> XL330 is TTL single wire half duplex. Search all repositorys `rs485|rs232|direction pin` **Zero hits** ——
> There is no direction control GPIO in the code, the direction switching is completed by the hardware automatic direction circuit (on the HAT board).

### Servo ID assignment

```
Left leg   20 21 22 23 24    hip_yaw / hip_roll / hip_pitch / knee / ankle
neck and mouth 30 31 32 33 34    neck_pitch / head_pitch / head_yaw / head_roll / mouth
Right leg   10 11 12 13 14    (Mirror image of left leg)
IMU Board 200
```

**The 15th servo is the mouth (ID 34, index 9).** All strategies are `obs[1,61] → act[1,14]`,
Action vector**Skip this index** ——The mouth is controlled by upper-level logic, not by policy.

### Bus reliability (official actual measurement)

| Indicator | value | Provenance |
|---|---|---|
| Packet loss rate | **About 8 times/minute ≈ 0.27%** | *"Measured on a bench robot at ~8 drops a minute"* |
| Official identification | *"One dropped Dynamixel transaction is **ordinary**"* | `robotd/src/main.rs` |
| Symptoms | Random twitching (a lost read causes the policy to stop for a beat and return to the hold posture) | Same as above |
| Fault tolerance | `COAST_TICKS = 3` Glide for 60ms with a good sample | Same as above |
| Tolerance upper limit | `max_consecutive_errors = 10` | `robotd.toml` |
| Cycling stability | `missed=3` / 15022 ticks, maintain 50.0 Hz | `roadmap.md` |
| IMU data deteriorated | There are special `StaleImuTracker`, comment write *"Known to happen"* | `bus.rs` |

Bus utilization estimate **about 25%**(approximately 500 bytes/tick ÷ 1 Mbps ÷ 20ms)——
**The bottleneck is not bandwidth, it’s signal integrity and single points of failure**：Single-ended 3.3V signal, 15 servos daisy chain,
The wire harness passes through the dynamically bent neck, next to the source of motor PWM noise.

---

## Two Pollen self-developed boards (one is open source and one needs to be self-painted)

### ① `imu_to_dxl` v2 - Few components, easiest to make yourself

| Project | value |
|---|---|
| IMU chip | **LSM6DSV16X**(ST 6-axis with SFLP hardware attitude fusion block) |
| Interface | **Dynamixel bus**(not I2C) |
| Bus ID | **200** |
| Register address | **124** |
| Control loop read | 12 bytes |
| Complete diagnostic block | 20 bytes (including raw acceleration, sample count, status flag) |

**12-byte block layout**

| Byte | Content |
|---|---|
| `0..6` | gyro x/y/z, `i16` little endian, ±500 dps,**17.5 mdps/LSB** |
| `6..12` | SFLP quaternion x/y/z,**IEEE fp16**; `w = √(1 − x² − y² − z²)` |

**Do what you need**：LSM6DSV16X + a small MCU as a Dynamixel V2 slave
(STM32G0/G4, CH32V203, ESP32 are all acceptable) + half-duplex TTL transceiver, power supply is taken from the bus.

### ② Pollen RPI Robot HAT - Official open source, direct proofing

**65.0 × 30.9 mm, board thickness 1.0 mm, 4-layer board**(Taken from official KiCad and Gerber, see [BOM](../BOM.md)). The 65.02 × 30.02 × 0.84 measured by the STL grid is a simulation approximation,**Do not use when placing an order**. Insert the 40-pin header.

| Device | I2C address | Description |
|---|---|---|
| **TLV320AIC3104** | `0x18` | TI audio codec, I2S data + I2C control |
| **BMI088** | `0x19` / `0x68` | **Welded but useless**(note the original text "dormant") |
| **ToF** | `0x29` | Not on the board, by **Stemma J5** External |

- I2C: 40 pins **pin 3 / pin 5**(`GPIO1_A0`=SDA, `GPIO1_A1`=SCL), **400 kHz**
- Pull up:**Single pair 10k, R12/R13**
- Audio clock: MCLK **12 MHz**, I2S sysclk **12.288 MHz**(256×48kHz)
- Microphone connection **Mic3R**(mono right PGA), all other inputs are off
- **The internal power supply of the robot passes through this board**

---

## Sensor

| Type | Model | Interface | Remarks |
|---|---|---|---|
| IMU | **LSM6DSV16X** | Dynamixel bus ID 200 | SFLP in the chip outputs quaternions, and the host does not run fusion. |
| ToF | **VL53L5CX / VL53L8CX** | I2C `0x29` @ i2c3 | 15 Hz, multi-zone ranging |
| Camera | **IMX219**(Raspberry Pi Camera v2) | MIPI CSI, I2C `0x10` | **Turn 90°**, see [Hardware Solution Reverse](hardware-teardown.md#7-sensor) |

- The camera sensor is nailed to 1920×1080@30 mode (avoiding the 21 fps upper limit of the boot default mode),
  ISP scaled output, default 720p30 @ 2 Mb/s
- Code go **Rockchip MPP Hardware Encoder** → WebRTC
- HFOV about 62°

---

## Power supply and battery

| Project | value |
|---|---|
| Battery | **Sony NP-F550**(L series camera battery). ⚠️ Upstream grid name `np_f970` Misleading, the actual measured size is F550 |
| Configuration | **2S lithium ion**, nominal 7.2 V |
| Fully charged (loaded) | **8.2 V** |
| Empty (loaded) | **6.6 V** |
| Fuel gauge | **None** |
| ADC | **None** |

> Original annotation:*"There is no fuel gauge and no ADC. The only measurement available is
> what the servos report as their own supply."*

**The voltage directly reads the self-supply voltage reported by the servo through the Dynamixel protocol.** —— that is, "battery as seen from the bus",
It will sink with the load and rise when it is stationary. So 6.6–8.2 V is**Available load range**, not the cell chemical range.

Battery EMA (approximately 10 second time constant) drops to 6.6 V → **Automatically sit down gracefully and shut down**.

> 💡 Replica friendly:**No need to design any battery monitoring circuit.**

---

## List of all interfaces

| Interface | Purpose | Parameters |
|---|---|---|
| **UART2** (`ttyS2`) | 15 servos + IMU board | 1 Mbps, TTL half duplex |
| **I2C3** (pin 3/5, M0) | audio codec / ToF / (unused BMI088) | 400 kHz |
| **I2S3** | Audio data | MCLK 12 MHz, sysclk 12.288 MHz |
| **MIPI CSI** | IMX219 camera | I2C control `0x10` |
| Bluetooth | handle (`padd`), mobile App (`btd`) | Onboard |
| WiFi | WebRTC streaming and network distribution (`configd`) | Onboard |
| USB-C | Power supply + maskrom flashing | **PD negotiation is sacrificed by overlay** |

---

## Parameters that must be aligned on the software side

| Parameters | value | Description |
|---|---|---|
| Control loop | **50 Hz** | Inherited from Raspberry Pi prototype,**Never revalidated on Radxa** |
| Policy interface | `obs[1,61] → act[1,14]` | Verification when loading, the 51-dimensional old version was rejected |
| `action_scale` | 0.9 (walking) / 0.8 (roller skating) | |
| Position P gain | **200** | When standing ×0.8 |
| Action low pass | head **0.5** / legs **0.7** | **Must be consistent with training**, otherwise the migration will degrade |
| Voltage Adaptation | Off by default | `scale × (7.4 / Actual measurement EMA)`, clamp 6.0–9.5 V |

---

## Replica list: what you can buy vs what you have to make yourself

| Parts | Status | Remarks |
|---|---|---|
| Radxa Zero 3W | ✅Buy directly | Commercially available modules |
| Dynamixel XL330 × 15 | ✅Buy directly | **Top cost, $359–€629**(Channel price difference is huge, see [BOM](../BOM.md)) |
| **NP-F550** Battery + card holder | ✅Buy directly | Universal camera accessories.**Don’t buy F970** |
| Raspberry Pi Camera v2 (IMX219) | ✅Buy directly | |
| VL53L8CX module | ✅Buy directly | Stemma/Qwiic in stock |
| **`imu_to_dxl` Board** | 🔧 **Draw it yourself** | The protocol has been completely restored, with only 3 components. |
| **HAT board** | ✅ Download official Gerber proofing | 4-layer board. The speaker that is not used for recording can be omitted entirely, but**Half-duplex direction circuit must be equipped with an additional adapter board**, see [Electronic control purchase list](electronics-shopping-list.md#six-or-two-pcbs) |
| Control software | ✅ Official Apache-2.0 | Master the same rule**Can be run directly** |
| Policy | ✅ Official 9 ONNX | The hardware remains unchanged and can be used. |

> 💰 **Cost reminder**: Just 15 XL330s are needed **$359–€629**(ROBOTIS international station starts from $23.90, Europe includes tax and tops out at €41.95),
> Far beyond the complete machine **$399** selling price. $399 is the scale price.

---

## Three must-step pitfalls

1. **Armbian runs the login console on UART2 by default** —— `serial-getty@ttyS2` of `agetty`
   Will occupy the serial port. Must `systemctl mask serial-getty@ttyS2`.
   Officially used `fuser -v /dev/ttyS2` Detected.

2. **i2c3 and FUSB302 compete for pins** —— RK3566’s i2c3 runs M1 pinmux in the original DTB
   Serving USB-C PD controller; using M0 on pin 3/5 requires disabling fusb302.**Lost PD negotiation**.
   Fortunately, when FUSB302 is powered on, the default CC is Rd, and ordinary 5V charging is still available.

3. **NPU is off by default** —— Armbian cannot be opened before leaving the factory. To run the rknn model, you need to refresh the overlay and restart.

---

## Conclusion

**There is no irreproducible part of this set of hardware.** The main control is a commercially available module; among the two Pollen self-developed boards,
**The HAT board is officially open source**(KiCad + Gerber + BOM + patch coordinates, download to proof),
The only thing you really need to draw yourself is `imu_to_dxl` One piece - it has very few components and the protocol has been completely restored.

The real threshold is**Cost**(15 XL330s are more expensive than the whole machine), not technology.

> Data source:`duck-control/src/{model,imu,bus}.rs`, `robotd/src/main.rs`,
> `deploy/robotd.toml`, `deploy/audio/*.dts`, `deploy/overlays/*.dts`,
> `tof/src/*.rs`, `mediad/src/*.rs`, `docs/design/robotd-design.md`,
> `docs/project/{media-bringup,roadmap}.md`

---

## Official specifications vs this repository reverse engineering (cross-validation)

Officially released on 2026-08-27, announcing some specifications. The table below**Official announcement**with**This repository is obtained by reverse engineering the source code**
Item-by-item comparison - both parties corroborate each other, and each completes the information that the other does not have.

| Project | Official announcement | Reverse income from this repository | Conclusion |
|---|---|---|---|
| SoC | RK3566, Quad-core A55 @1.8GHz, Mali-G52, NPU **0.8 TOPS** | RK3566 (device tree `compatible`) | ✅ Consistent |
| **Main control module** | **Not announced** | **Radxa Zero 3W** | 🔍 **Reverse exclusive** |
| RAM/Storage | **1 GB RAM / 32 GB Storage**(didn’t say eMMC) | No supporting evidence in source code | 🆕 **Official only**.<br>For reproduction, just buy 1G or 2G eMMC-less version + 32 GB microSD, see [Electronic control purchase list](electronics-shopping-list.md#which-configuration-should-i-buy)(Corrected on 2026-10-12) |
| Battery | **NP-F550, 2600 mAh, about 1 hour of battery life** | NP-F550, 2S, 8.2 V full / 6.6 V empty | ✅ Consistent |
| ToF | **8 × 8** LiDAR | VL53L5CX / VL53L8CX @ `0x29` | ✅ This series is exactly 8×8 |
| Camera | Front camera with indicator light | **IMX219**(Pi Cam v2), I2C `0x10`, **Turn 90°** | 🔍 Reverse and more detailed |
| **IMU** | **2 (body + head)** | LSM6DSV16X **In use**;BMI088 source code annotation **dormant / unused** | ⚠️ **Contradiction, see below** |
| Motor | 15 DOF, articulated prehensile beak | 15 × Dynamixel XL330 with full ID table | ✅ Consistent |
| Dimensions and weight | Height 25 cm, Width **14 cm**, < 800 g | Actual measurement **144 × 141 × 264 mm**, **737.2 g** | ✅ Consistent |
| **NFC** | **Dual antenna** | In source code**No mention** | 🆕 **Official only** |
| Audio | Microphone + Speaker | TLV320AIC3104 @ `0x18`, microphone goes Mic3R | 🔍 Reverse and more detailed |
| **Main bus** | **Not announced** | TTL half duplex 1 Mbps,`/dev/ttyS2`, Protocol V2 | 🔍 **Reverse exclusive** |
| Connect | Wi-Fi, Bluetooth | Same as above (Radxa onboard) | ✅ Consistent |

### ⚠️ That contradiction: the official said 2 IMUs, but the software only uses 1

Written in official specifications **"2× IMUs (body and head)"**, but in the source code:

- **There is only one LSM6DSV16X in use** —— `imu.rs` Write at the beginning *"One IMU, one code path"*
- on HAT board **BMI088** Marked as **"dormant"**,
  **"(unused but still connected)"**

**Conclusion: The second IMU is physically soldered to the board, but the factory software doesn't use it.** It can be omitted directly when replication.

---

## Open Source Status: Official Position (Updated 2026-08)

> CNX Software original report:
> *"While the Microduck's software stack is open source, nothing was said about the
> mechanical and hardware design files, and **Pollen Robotics told the press not to
> refer to the robot as 'open-source hardware' (for now)**."*

**This should be interpreted with caution.** What the official rejects is calling the whole machine "open source hardware"**Label**,
It doesn’t mean that not a single board has been made public – in fact **The RPI Robot HAT board is fully open source**
([`elec_RPI_Robot_HAT`](https://github.com/pollen-robotics/elec_RPI_Robot_HAT), Apache-2.0,
Contains KiCad project, Gerber, BOM, patch coordinates). What is really not made public is `imu_to_dxl` board,
Editable mechanical CAD, complete machine BOM and assembly documents.

That **"(for now)"** Leaving a hole but not giving a timetable.

> Corrigendum 2026-09-03: This article previously wrote that "Hardware not open source is a line drawn by the official initiative." This statement was too strong and has been corrected.

### External verification: Someone independently came to the same master conclusion

2026-08-31, on X [@tspy](https://x.com/tspy/status/2094249218735300630) Published a copy
"Microduck physical architecture disassembly" (169 likes), listed independently:

> Actuator 15 × Dynamixel XL330 · Master **Radxa ZERO 3W / Rockchip RK3566** ·
> 1 GB RAM + 32 GB · Dual 6-axis IMU · 8×8 ToF · Front facing camera · 2× NFC antenna ·
> Battery NP-F550 · Control frequency 50 Hz

**Completely consistent with the reverse conclusion of this repository**, including the most critical **Radxa Zero 3W** This one——
Two independent paths lead to the same answer, greatly increasing the credibility.

> 📌 **Note: As of 2026-08-31, there are no physical items on the market**(Not shipped until Christmas).
> So currently all "teardowns" are**Reasoning based on publicly available software and specifications**, not physical disassembly.
> Depth of this repository (I2C address, register layout, 12-byte data block, bus protocol)
> One level beyond the specification list, the source is reading the Rust source code as a specification book.

In the same discussion, @tspy’s answer when asked about the cost was also consistent with this repository:**"The cost seems to be higher than purchasing directly"**.

### Three issues that the community is asking about (no official reply as of 2026-08-31)

| Issue | Appeal |
|---|---|
| [#175](https://github.com/pollen-robotics/microduck/issues/175) | Yes **STEP file** —— STL has no normal information, the surface is rendered into polygon blocks |
| [#173](https://github.com/pollen-robotics/microduck/issues/173) | Yes **3D printing source file** |
| [#174](https://github.com/pollen-robotics/microduck/issues/174) | Ask if the battery can be charged in situ and ask directly**Is the power board schematic included in the open source plan?** |

Checked nearly 10 issues,**None of the Pollen members replied.**, but the repository is still updated daily.

> This also shows that what this repository does is valuable: no one in the community currently deduces assembly drawings from MJCF.
> No one has systematically extracted the electronic control scheme from the Rust source code.
