# Complete machine bill of materials (BOM)

**Translated reference** · [English](BOM.md)

> **Physical printouts, materials and assembly quantities [CAD Repository](https://github.com/fanhao375/microduck-replica-cad#%E8%A3%85%E9%85%8D-bom) The corresponding version shall prevail.** The MJCF citation numbers and geometric calculations in this article are upstream analyses, not the latest Feetech print list.

> **There are four lists and one printing instruction in the repository, each of which has its own business:**
>
> | Documentation | No matter what | No matter what |
> |---|---|---|
> | **BOM**(This is it) | **Summary list**: All materials, quantities (counted from MJCF's geom reference), cost magnitude, and unresolved gaps | Which one to buy and how to print? |
> | [Electronic control purchase list](docs/electronics-shopping-list.md) | Electrical controls**Which one to buy?**: Main control / camera / ToF / power supply / two PCBs / wires, Taobao real chain + pit avoidance | Quantity basis, mechanical parts |
> | [Machinery Procurement List](docs/mechanical-shopping-list.md) | Mechanical parts**Which one to buy?**: Bearings/fasteners/consumables, Taobao real chain | Electrical controls |
> | [Quick Hardware Specs Check](docs/hardware-specifications.md) | **Parameters**: Values that must be aligned on the interface, voltage, protocol, and software sides | Prices and stores |
> | [print/README](print/README.md) | **Print entry**: Select version, material and quantity in CAD repository | Procurement |
>
> The assembly part number corresponds to the screw in [CAD Repository](https://github.com/fanhao375/microduck-replica-cad#%E8%A3%85%E9%85%8D-bom).


**Translated reference** · [English](BOM.en.md)

Everything you need to build a Microduck. Quantity taken from upstream `robot_walk.xml` geom reference count
(**38 meshes / 75 instances**), not an estimate.

> ⚠️ **The BOM has never been officially announced.** This list is deduced from the public MJCF, STL, Rust source code and KiCad project.
> Each item is marked with a basis. Prices vary greatly by region and time,**For magnitude reference only**.
>
> Verification date:**2026-09-04**.⚠️ **Upstream baseline to be verified**: Previous position `print/` Old STL (now removed) vs. local
> `microduck_rl` The working copy is byte-for-byte identical, and the copy is a depth-1 shallow clone, HEAD = **`d424a0c`(2026-08-27)**.
> Previously recorded baseline `29e887e` /Reexport `8dfc08f` Does not exist in the local object library,**So "reexport before and after geom
> The count is the same. This sentence cannot be verified.**. All counts below are from `d424a0c`.

---

## 1. Cost overview

| Category | Quantity | Magnitude |
|---|---|---|
| **Servo** | 15 | **$359 – €629**(see below, regional differences are huge) |
| Main control and sensor | Category 4 | Approximately $80 – 120 |
| Batteries and Power Supply | 2 pieces | About $30 – 50 |
| Bearing | 14 | About $15 – 30 |
| Fasteners | Approx. 325 pieces | About $15 – 25 |
| **PCB proofing (2 pieces)** | 2 | About $60 – 150 (including SMT) |
| Printing supplies | — | About $15 – 30 |

**The servo accounts for the absolute majority**, and the channel price difference is huge: ROBOTIS International Station $23.90 × 15 ≈ **$359**(lower than the price of the whole machine),
US station $27.49 × 15 ≈ **$412**(approximately equal to the selling price), including tax in Europe **€603–629**(far beyond).

> $399 is the price of Sidel’s large-scale mass production + official supply chain.**Personal reproduction is impossible**.

---

## 2. Servo (cost core)

| Model | Quantity | Basis |
|---|---|---|
| **Dynamixel XL330-M288-T** | **15** | `robot_walk.xml` Medium `xl330` Grid referenced 15 times |

- 14 strategic action spaces,**The 15th is the mouth**(`JOINT_NAMES[9] = "mouth"`, `MOUTH_INDEX = 9`),
  Not entering the policy action space (all alpha policies are 61-dimensional observations/14-dimensional actions).
  ⚠️ **This joint does not exist in MJCF at all.** —— `robot_walk.xml` Only 14 hinge joints / 14 actuators,
  The mouth is rigid in all MJCFs `jaw_soft` body; `passive_*` default class has zero reference in walking model
- ID assignment: left leg 20–24 / neck and mouth 30–34 / right leg 10–14
- ⚠️ **The model number is inferred**: Source code only `motor_name="xl330"` No suffix. For the basis of M288-T see
  [Actuator selection](docs/actuator-selection.md#how-is-the-model-determined)

**Price reference**(2026-09-04):

| Channel | Unit price | 15 |
|---|---|---|
| Robotis US official website | **$27.49** | **$412** |
| Generation Robots (Europe, excluding tax) | €33.50 | €503 |
| Generation Robots (Europe, tax included) | €40.20 | €603 |
| MyBotShop | €41.95 | €629 |

> ⚠️ **Overpressure operation warning**: The XL330 is rated for 3.7–6.0 V, while the Microduck gives it 6.6–8.2 V.
> The Dynamixel interface in the official HAT schematic diagram is directly connected `+BATT`(battery raw voltage), the only 5 V drop on the board is for the Raspberry Pi.
> This is the official selection, not a clerical error. See details [The truth about voltage](docs/actuator-selection.md#-voltage-truth-xl330-is-running-overvoltage).

> 🛒 **Domestic procurement Taobao real chain**: [Electronic control purchase list](docs/electronics-shopping-list.md)(Main Control/Camera/ToF/Power Supply/PCB/Cable),
> [Machinery Procurement List](docs/mechanical-shopping-list.md)(bearings/fasteners/hot melt nuts/thread glue/consumables).

---

## 3. Electronic parts

| Parts | Model | Quantity | Basis/Remarks |
|---|---|---|---|
| Master control | **Radxa Zero 3W** | 1 | Device tree `compatible = "radxa,zero-3w"`. There are multiple levels of RAM/eMMC. The official information says **1 GB RAM, 32 GB storage**(didn’t say eMMC);**Just buy a 1G or 2G bare board without eMMC + 32 GB microSD card**, only go through official channels, see [Electronic control purchase list](docs/electronics-shopping-list.md#which-configuration-should-i-buy)(Corrected on 2026-10-12, it was previously recommended that 2G/16G eMMC is not necessary); the system image must have a Rockchip manufacturer kernel (Armbian series), otherwise the NPU does not exist |
| Camera | Raspberry Pi Camera v2 (**IMX219**) | 1 | `setup-board.sh` use `radxa-zero3-rpi-camera-v2` overlay.⚠️ **The installation is a quarter of a turn crooked, software compensation is required.**:Current code `mediad/src/main.rs:82` of `--rotate` Default **90**, the original annotation "the head camera is mounted **a quarter turn off**, and this is the one place that fact is written down’.`media-bringup.md:472` The 180° is **alpha machine**Data.**Based on code = 90°** |
| Depth | **VL53L5CX** Module (or L8CX) | 1 | The firmware only recognizes these two (revision `0x02` / `0x0C`), **L7CX will be rejected directly**; Recommended L5CX: board 15.8 × 10 mm, L8CX common board type 33.4 mm, the face case cannot fit ([Actual measurement](TROUBLESHOOTING.md#shopping)); address `0x29` or `0x52`;Stemma/Qwiic interface |
| Battery | **Sony NP-F550**(2S, 7.4 V) | 1 | ⚠️ See errata below |
| Battery holder | NP-F series universal card holder | 1 | Upstream only prints `power_support`, **No contact model** ——The power supply solution needs to be solved by yourself |
| Speaker | Small Speaker | 1 | `speaker` Grid ×1; PAM8406 amplifier and Wago terminals on HAT |

### ⚠️ Battery model errata: It is NP-F550, not F970

The name of the upstream grid file is `np_f970`, **But this is misleading**:

| | |
|---|---|
| Measured bounding box of grid | **70.8 × 38.6 × 20.6 mm** ← This is **NP-F550/F570** size of |
| True NP-F970 | A generous appointment **60 mm**, weight about 300 g |
| Model that appears in the source code | **NP-F550 only**(`model.rs`, `robotd-design.md`), F970 cannot be found in the entire database |

**If you buy the F970, it won’t fit in, and 300g will eat up more than a third of the budget for the 800g machine.**
This repository previously wrote "NP-F970" in many places, which has been corrected.

---

## 4. Circuit boards (2 pieces, all sent to the factory by yourself)

### Board 1: RPI Robot HAT - Officially open source, download and proof

| | |
|---|---|
| Source | [`pollen-robotics/elec_RPI_Robot_HAT`](https://github.com/pollen-robotics/elec_RPI_Robot_HAT)(Apache-2.0) |
| Production documents | `production/`: Gerber, BOM, patch coordinates, schematic PDF, STEP |
| **Number of layers** | **4th floor**(`F.Cu / In1.Cu / In2.Cu / B.Cu`) |
| **Plate thickness** | **1.0 mm**(KiCad `(thickness 1)`. The 0.84 mm measured by STL is the approximate value of the simulation grid, and the order is subject to KiCad) |
| Dimensions | **65.0 × 30.9 mm**(KiCad `Edge.Cuts` Actual measurement, rounded corner R3.5). 0.9mm wider than Pi Zero |

> ⚠️ **Don’t use STL or the STEP it exports for mechanical coordination.** Simulation grid actual measurement **65.025 × 30.025 × 0.840 mm**,
> Different from the real frame **Width 0.875 mm, Thickness 0.16 mm** ——The width is 3% on the side of 30 mm, for slots, pillars,
> The openings are not aligned.**The mechanical fit is always 65.0 × 30.9 × 1.0, and the plate and frame are in Gerber’s `Edge_Cuts` layer shall prevail.**
> STL/STEP is only suitable for 3D interference inspection and rough positioning.
>
> (Compare:`pcb__raspberry_pi_zero_2_w` That grid is 65.000 × 30.000 × 1.600 mm, which is the standard Pi Zero size, which is accurate - but it is just a placeholder, the actual machine uses Radxa Zero 3W. )
| BOM | 47 lines / **123 components**, among which **5 lines of DNP not posted** |
| SMD position | `POS.csv` **117 lines**, including 3 reference points FID1–3 and H3 → **113 actual components** |
| Feasibility of hand welding | ❌ **Impossible** —— Contains VQFN-32 codec and LGA-16 IMU, SMT service must be selected |

**Key components**(Can be used for valuation and substitution):

| bit number | Device | Function |
|---|---|---|
| U2 | TLV320AIC3104IRHBR | Audio codec (I²C `0x18`) |
| U1 | PAM8406D | Class D amplifier |
| MK1 | MEMS Microphone (LCSC **C7587901**) | Onboard. ⚠️ The Value of the official BOM is write-only `Microphone_MEMS`, there is only "Onboard Mic." next to the schematic diagram.**No specific model given**; The LMA2718 previously written by this repository has no source and has been withdrawn. |
| U11 | BMI088 | IMU —— **Posted but not used by the software**(the so-called "second IMU") |
| U8 | SIT3088E | RS-485 transceiver |
| U10 | LM5050-1 | Ideal diode OR-ing + shutdown detection. ⚠️ after buck `+5V` circuit, non-battery input end anti-reverse connection |
| U9 | AP63205 | Pressure reduction |
| U4 | CAT24C32 | EEPROM —— **DNP not posted**, so this is not a self-identifying HAT |
| J13/J14 | JST EH 3P | Dynamixel **TTL** |
| J3/J11 | JST EH 4P | Dynamixel **RS-485** |
| J5–J8 | JST SH 1mm 4P | Qwiic / Stemma (connected to ToF) |

⚠️ **Must read before proofing**:

1. **This board has no charging circuitry and no USB-C input**. in the repository `pwr_supply_charge.kicad_sch`
   Yes**Orphan Blueprint**(`main.kicad_sch` It is not attached, and there are other project names written in the title bar). The battery needs to be charged with an external charger.
2. **Opening the KiCad project requires installation first [`lib_KiCAD`](https://github.com/pollen-robotics/lib_KiCAD)**,
   Otherwise an unresolved symbol. If you are just making proofs, you don’t need to use Gerber directly.

### Board 2:`imu_to_dxl` —— There are no public projects on the entire network, you must draw them yourself

| | |
|---|---|
| Status | 🔧 **This repository is being rebuilt**, see [Hardware Solution Reverse §3](docs/hardware-teardown.md) |
| Function | Disguise the IMU as a Dynamixel slave (ID **200**) hung on the servo bus |

**Reference BOM**(Designed by this repository, unofficial):

| bit number | Device | Lichuang number | Description |
|---|---|---|---|
| U1 | **STM32G031F8P6** | `C529334` | MCU, TSSOP-20.⚠️ **This is the selection suggestion of this repository, not the reverse result.** ——The MCU model of the official board cannot be restored (see [Hardware Solution Reverse](docs/hardware-teardown.md#that-imu_to_dxl-what-mcu-is-on-the-board)). Selecting F8 (64 KB Flash) instead of F6 (32 KB) leaves room for dual-protocol firmware.<br>**The reason for choosing ST is not "good ecology", but two specific features**：① Same factory as IMU,[`lsm6dsv16x-pid`](https://github.com/STMicroelectronics/lsm6dsv16x-pid) Drive with [`lsm6dsv16x_sensor_fusion.c`](https://github.com/STMicroelectronics/STMems_Standard_C_drivers/blob/master/lsm6dsv16x_STdC/examples/lsm6dsv16x_sensor_fusion.c) SFLP routines are ready - SFLP initialization requires FIFO, fusion rate, and range, and the order is wrong; ② The USART of STM32G0 has**Hardware DE (Driver Enable)**, half-duplex direction is automatically switched, the next bit of 1 Mbps is only 1 µs, the jitter of software switching is at this level |
| U2 | **LSM6DSV16XTR** | `C5267406` | Six-axis IMU + SFLP hardware fusion, LGA-14 |
| U3 | **SN74LVC2G241DCUR** | `C10430` | Three-state buffering, single-line half-duplex |
| U4 | **HT7533-1** | `C14289` | 3.3V LDO, **Withstand voltage 30 V**(Basic library is exempt from loading fees) |
| J1/J2 | B3B-EH-A(LF)(SN) | `C160259` | Dynamixel 3P, **2.5 mm**, **Same material number as official HAT**, common wiring harness |
| **J4/J5** | **B3B-PH-K-S(LF)(SN)** | To be determined | **Fit 3P, 2.0 mm vertical**(Added on 2026-09-08). Fit `AMP2.0-3P` With JST EH **Different spacing, unable to insert into each other**, so two sets of seats coexist, which servo should be plugged into which set.<br>⚠️ **The sequence is completely opposite to J1/J2**: `1=DXL_BUS / 2=VDD_BUS / 3=GND`, see [Wiring table](hardware/imu_to_dxl/imu_to_dxl-wiring.md).<br>⚠️ **Material number to be determined** —— Feetech's specifications only give the wire end model, not the board end. The pad array is a three-hole 2.0 mm pitch, which is common to other 2.0 mm series. When changing series, only the package is changed but the pads are not moved.<br>The main body is about **6.0 mm**, more suitable for 6.65 mm torso lumen than EH vertical 8 mm |
| **J3** | **PZ254V-11-06P**(6P, 2.54 mm) | `C492405` | **SWD + serial port printf combined**. foot sequence `1=GND 2=SWDCLK 3=SWDIO 4=UART_TX 5=UART_RX 6=+3V3` ——The first 4 pins remain unchanged, and the original 4-pin SWD cable connectors 1–4 are still available.<br>UART from U1 pin 16/17 (`PA11[PA9]`/`PA12[PA10]`), by `SYSCFG_CFGR1` Remap to **PA9 = `USART1_TX` / PA10 = `USART1_RX`**(DS12992 Rev 3, Table 12 footnote 4).<br>**Not USB**:G031 does not have USB peripherals (the full text of the manual has zero hits, and Development support only has SWD). To add USB, one more CH340/CP2102 is needed, and the 45×22 mm board is not cost-effective. To debug go SWD + RTT (`probe-rs` Support running RTT on CMSIS-DAP without stopping the CPU); if you want ordinary printf, just plug in pin 4/5.<br>⚠️ Cortex-M0+ **No SWO/ITM**, don't expect SWO printf |
| C1–C4, C8 | **100 nF 0603** 50 V | `C14663` | Decoupling (same as official HAT part number). C1/C2 is attached to pin 8/5 of U2, C3 is attached to pin 8 of U3, and C4 is attached to pin 4 of U1. |
| **C5** | **4.7 µF / 16 V / 0603 / X5R**<br>Samsung `CL10A475KO8NNNC` | `C19666` | **MCU local energy storage**, together with C4 constitute the ST requirement `100 nF + 4.7 µF`.<br>Basis **DS12992 Rev 3, Figure 13‘Power supply scheme’(p.44)**: `VDD/VDDA` Clearly marked all the way `1 x 100 nF + 1 x 4.7 μF`, and Caution requires "as close to the pin as possible, or placed on the back of the PCB right against the pin".<br>Lichuang**Basic library**.<br>⚠️ This table previously wrote C5 as 100 nF - two identical 100 nF cells in parallel only double the capacity, the frequency response curve remains unchanged, and the low frequency band is still empty, which does not comply with the manual. |
| **C6** | **10 µF / 25 V / 0805 / X5R**<br>Samsung `CL21A106KAYNNNE` | `C15850` | **LDO input**, directly connected to the 8.4 V bus. Lichuang**Basic library**(No loading fee).<br>⚠️ X5R attenuation at 8.4 V DC bias is about 30–40%, actual about 6–7 µF – enough for LDO input |
| C7 | 10 µF 0603 10 V | `C19702` | LDO output (3.3 V), 10 V is enough |
| **R1/R2/R4/R5/R7** | **10 kΩ 0603** | `C25804` | Five pull-ups, all connected to 3.3 V:<br>**R1 = SPI_CS**(required) - PA4 is high impedance during power-on and reset, and CS floating may be misjudged by the IMU as I²C mode.<br>**R2 = NRST** —— There is already a ~40 kΩ weak pull-up inside the chip, and another one is added outside to improve anti-interference.<br>**R4 = DE**(required, added on 2026-09-06)—— `1OE#` Low level enables transmission. During reset, PA1 is high-impedance. If this pin floats to low level, the transmit buffer will be opened, and the board will flood the bus with data and crash with all 15 servos. Previously, only the pull-up was added to CS, and the DE was omitted, which was pointed out by the community reviewer.<br>**R5 = DXL_DATA**(2026-09-06 Supplement)——No one drives the bus when it is idle.`2A` There will be penetration current when this CMOS input is floating, and the UART may also use noise as the start bit. This board should define its own idle level and not rely on the host<br>**R7 = RX_EN**(Added on 2026-09-07)—— `2OE` Originally hardwired to 3.3 V (receiving normally open). Change it to pull up via R7, and at the same time lead a wire to `U1.1 (PB7/PB8)`: The default behavior remains completely unchanged, but the firmware has an additional option to "turn off reception and avoid echo when sending". During MCU reset, PB7 is high impedance, guaranteed by R7 `2OE` high |
| **R6** | **150 Ω 0603** | `C22808` | **Data line source end series resistance**(Added on 2026-09-06). Together with D2, it forms the same data line protection as HAT: limiting short-circuit current, softening edges and reducing EMI.<br>150 Ω at 1 Mbps The delay due to bus capacitance is about 3% of the bit time, which is acceptable.<br>Basis: Official HAT `dynamixel.kicad_sch` Used `R33 150R + TH1 100R` 250 Ω in series |
| **D2** | **BZT52C5V1-7-F**<br>5.1 V voltage regulator tube,**SOD-123** | `C151588` | **Data line clamp**(Added on 2026-09-06). with official HAT's `D4` **Same model but different package** ——For HAT `BZT52C5V1S`(SOD-323, `C151348`), this board uses **SOD-123**(`C151588`) for easy repair.<br>Cathode connection `DXL_BUS`, anode grounded. The high-level specification of Feetech signal is 2-5 V, and the 74LVC input can withstand 5.5 V. It will not be bad in itself, but before**There is no device to deal with the spikes on the line**; It is normal for the servo to be plugged in and out while powered on |
| **D1** | **TVS `SMF12A`**, SOD-123FL | `C2943870` | ⚠️ **Must be attached next to the 3P connector**. Deadline **12 V** > Fully charged 8.4 V (no leakage during normal operation); breakdown 13.3–14.7 V;**Clamp 19.9 V** < C6 of 25 V.Peak power 200 W.<br>Package 3.7 × 1.8 mm, half smaller than SMA. If you need more endurance, you can change to the SMA version. `SMAJ12A`(400 W): ST `C132952` / Littelfuse `C148213` |
| **F1** | **PPTC `MF-NSMF020X-2`**, BOURNS, 1206 | `C210358` | When this board fails, it will not bring down the entire servo bus (the official HAT uses TH1 100R thermal sensor based on the same idea).<br>**Rated 24 V**(bus 8.4 V, margin 2.9×)·Hold **200 mA** · Trip 460 mA · Trip time 0.6 s · AEC-Q200.<br>⚠️ **Do not choose the common model of 0805** —— Most of them only have **6 V** Rated (such as `0805L150SLYR`, and it is 1.5 A not 150 mA), it is directly unqualified when connected to the 8.4 V bus.**The voltage level of PPTC is a hard constraint** |
| J4 | 2×2 or 1×4 pin header (optional, DNP) | — | Lead out the SPI four wires of the IMU. If it is changed to SPI direct connection to the master in the future, the MCU will not need to be attached, just fly the wires, and there is no need to overthrow the entire board. |

#### Clock: This package cannot be connected to a passive crystal oscillator

Check **DS12992 Rev 3, Table 12‘Pin assignment and description’(p.36)**, TSSOP20 column:

| feet | name | Additional functions |
|---|---|---|
| 2 | `PC14-OSC32_IN` | `OSC32_IN`, **`OSC_IN`** |
| 3 | `PC15-OSC32_OUT` | `OSC32_OUT`(**No `OSC_OUT`**); in the alternate function `OSC_EN` |

`PF0-OSC_IN` / `PF1-OSC_OUT` In TSSOP20 this column is `-`, **Not drawn out**. Passive crystal oscillator
`OSC_IN` + `OSC_OUT` It takes two feet to start the vibration, so:

| Plan | Feasibility |
|---|---|
| Passive high-speed crystal oscillator (8/16 MHz + two capacitors) | ❌ No `OSC_OUT` |
| **Active crystal oscillator in HSE bypass**(Single-ended clock input into pin 2) | ✅ 3 feet can still be used as `OSC_EN` enable it |
| 32.768 kHz passive crystal oscillator (LSE) | ✅ 2/3 of the legs are present, but **LSE cannot clock the PLL**(Manual p.21: PLL can only eat HSE or HSI16), can only be used to calibrate HSI16 |

**HSI16 is used by default.** Manual **Table 41 (p.64)** Data:

| item | Condition | Range |
|---|---|---|
| Factory frequency | V<sub>DD</sub> = 3.0 V, T<sub>A</sub> = 30 °C | 15.88–16.08 MHz, that is **−0.75% / +0.5%** |
| Warm drift | 0 ~ 85 °C | **±1%** |
| Warm drift | −40 ~ 125 °C | −2% / +1.5% |
| Voltage drift | 1.62–3.6 V | ±0.1% (negligible) |

Worst-case value within 0–85 °C after superposition **−1.85% / +1.55%**. Typical tolerances for 1 Mbps asynchronous UARTs are on the order of ±3%,
The host side (Raspberry Pi) has crystal oscillator accuracy and basically does not occupy the budget—— **Can run, but eats about two-thirds of the remaining body**.

→ The original plan is**Leave the crystal oscillator position, not attached by default (DNP)**, if there is a problem, use a soldering iron to solder it.
**2026-09-07 changed to default patch**, see the reason below "Why change from DNP to patch".

##### Clock bit (from 2026-09-07**Default patch**)

| bit number | Device | Lichuang number | Description |
|---|---|---|---|
| **X1** | **F322516MUBCE2O**(Ya Jingxin)<br>16 MHz **Active crystal oscillator** · CMOS · 1.8–3.3 V · ±10 ppm at room temperature · **5 mA** · SMD3225-4P | `C5917307` | Go **HSE bypass**. foot position `1=OE / 2=GND / 3=OUT / 4=VDD`.<br>**Selected because 5 mA is the lowest among the candidates in the same package** ——See "Why choose the 5 mA one" below? |
| **C9** | 100 nF 0603 | `C14663` | VDD decoupling of X1,**Place it against the 4 feet of X1**(actual measurement 2.39 mm) |
| **R3** | 33 Ω 0603 | `C23140` | Clock output**Source-side series damping**. The 16 MHz square wave has steep edges, and a single trace is enough to generate ringing and EMI. To save money, replace it with 0 Ω |

> The original selection is `C387369`(Starcom clock S3D16.000000B20F30T, 10 mA). Found when placing order
> **This patch is not available in the Lichuang patch preparation library.**(Classified as "components using private inventory", private library 0), so replaced.

###### Why change from DNP to patch

The original rationale for DNP holds true: HSI16 worst −1.85%/+1.55%, 1 Mbps UART tolerance ±3%, adequate;
The firmware can also capture backlash using the timer input `HSITRIM`, the error is reduced to within 0.3%.

**But that `HSITRIM` Not a single line of self-calibration firmware has been written yet.** The first version of the board has never been powered on, and when a communication error occurs,
"Is HSI16 drifting or the firmware is written incorrectly?" This will be a fork that is a waste of time. A ¥1.9 crystal oscillator can cut off this fork directly.
—— **In the first edition, all the uncertainty that can be bought with money should be bought.**

###### Why choose the 5 mA one?

The accuracy of the candidates in the same package is far enough (the HSI16 to be replaced is ±18500 ppm, any one is a thousand times better),
**The only parameter that interacts with the design of this board is the operating current.**:

```
Original total current on the board 5–10 mA  →  LDO Pressure drop 5.1 V  →  Dissipation approx. 51 mW
Select 5 mA Crystal oscillator  → Total 11 mA → 56 mW → SOT-89 Junction temperature rise 6~9 °C
Select 10 mA Crystal oscillator → Total 16 mA → 82 mW → Junction temperature rise 8~13 °C
```

Both are safe (F1 is 200 mA hold, far less), but**Doubling the dissipation will be directly stacked on the review
"LDO heating affects IMU"**. The 5 mA one is only ¥0.4 more expensive, so there is no reason to choose the 10 mA one.

###### ⚠️ Trap when changing materials: four pins are in the same package, but the pin definitions are opposite

Lichuangso `3225` Coming out**Most are passive crystals**, among which `C13738`(YSX321SL, basic library,
No replacement fee, hundreds of thousands in stock) looks most similar - the same SMD3225-4P, the same four pads.
**But when it is attached, 3.3 V is short-circuited to ground as soon as it is powered on.**

| feet | Active crystal oscillator (click here to draw this board) | 4-pin passive crystal |
|---|---|---|
| 1 | Enable OE | Crystal terminal |
| 2 | GND | **Metal case (grounded)** |
| 3 | Output OUT | Crystal terminal |
| 4 | **VDD** | **Metal case (grounded)** |

Pins 2 and 4 of the passive crystal are covered by the same piece of metal and short-circuited internally. This board `X1.2 = GND`, `X1.4 = 3.3V`,
Attaching it is equivalent to using the cover to connect 3.3 V to ground.

**Only recognize the label "Active Crystal/Oscillator/OSC" when changing materials**, write `XTAL` / `Crystal Resonator` /
`Passive` None of them will work. And this is not optional - TSSOP-20 of G031 **Not elicited `OSC_OUT`**,
Passive crystal oscillator cannot be connected to this MCU.

Connection method:

```
                     3.3V
                       │
   3.3V ── 1 OE   VDD 4 ┴── C9 100nF ── GND
           ┌───────────┐
           │    X1     │
           └───────────┘
    GND ── 2 GND  OUT 3 ── R3 33Ω ── OSC_IN ── U1 feet 2 (PC14/OSC_IN)
```

`OE` You can also connect U1 pin 3 (`PC15` of `OSC_EN` Alternate function) is software enabled, but then the firmware has to take care of one more thing.
By default, it is directly connected to 3.3 V and is normally open.

> ⚠️ **These three do not go into the BOM, but they do go into the PCB.** —— Jiali will not give you a sticker or charge for materials when placing an order.
> The pads are still on the board. Clicked on the schematic `Add into BOM = no` / `Convert to PCB = yes` Set up.

#### Package size: resistance and capacitance are all 0603, no need to use 0402

**2026-09-06 decision**: All resistors and capacitors are changed from 0402 to **0603**, D2 changed from SOD-323 to **SOD-123**.

The reason is not that "0402 cannot be soldered by hand" - this board has **LSM6DSV16X for LGA-14**(Bottom pad,
3 × 2.5 mm), hot air or reflow must be used. It is not difficult with the set of tools 0402.

**The real reason is repair during commissioning period**: The series resistance should be tested from 150 Ω to 33 Ω, and a certain pull-up should be removed.
You need to add a decoupling - these changes can be done in a few seconds with a soldering iron on 0603, but on 0402 you have to reinstall hot air.
For a board that has not been proofed and verified, the first version must be revised several times.

The price is small: 11 0402s on the board are replaced by 0603, accounting for about 16 mm² more,
Less than 2% of the 45 × 22 mm board area. and **0603 These values are all in the Lichuang basic library**
(10 kΩ `C25804`, 150 Ω `C22808`, 33 Ω `C23140`, 100 nF `C14663`),
Compared with the original 0402 extended inventory material, the material loading fee is saved.

> C6 (10 µF/25 V) remains 0805, C5 (4.7 µF) and C7 (10 µF) are originally 0603.

#### Frame and installation

Official**No geometry of this board is exposed**(There is no grid for it in MJCF). The only physical evidence is the printout that secured it
`banana_pcb_locker`, actual measurement and inference:

| Quantity | value | Source |
|---|---|---|
| Total length of lock | **54.05 mm** | Grid actual measurement |
| **Center distance between two positioning ears** | **≈ 34 mm** | Press X slice to count ear position |
| Each lug | ≈ 4 × 2.3 × 2.0 mm | Same as above |
| Main body arc height | 6.7 mm(Z 48.97→55.63) | This is where the “banana shape” comes from |

→ Infer original plate:**The distance between two mounting points is 34 mm, the long side is ≤ 54 mm, and the shape is arc**.

> 💡 **But the lock itself is a printed piece**(For the latest files and quantities, see [CAD Repository](https://github.com/fanhao375/microduck-replica-cad))——So**The frame and lock can be redesigned together**,
> No need to accommodate the original arc. The original version is probably made into an arc to fit the inner wall of the torso to save space; you can reproduce it yourself.**Straight plate + modified lock**
> Much simpler, curved PCB routing and paneling are troublesome.

**Recommended board frame: 40 × 18 mm (45 × 22 if loose), 34 mm spacing between two M2 mounting holes, 2-layer board.**

- Net component area approx. 230 mm² (connector dominant: two JST EH 3P approx. 10 × 6 mm each),
  Two-layer board requires 2–3 times 460–700 mm² → 40 × 18 = 720 mm², just right
- The hole spacing remains 34 mm,**The lock can be printed directly with the original version**
- ⚠️ **Don’t worry about size to save money**: Jialichuang has the same price for 2-layer boards within 100 × 100 mm. Painting 25×20 costs the same as painting 50×50.
  Dimensions should only be determined by assembly constraints
- ⚠️ **Pay attention to component height**: The inner cavity of the lock is 6.65 mm high, while the JST EH push-in connector body is about 8 mm high ——
  Either it is packaged with side entry, or the board is not pressed by the lock at all.

#### Key points of layout (more effective than adding components and cost-free)

**Board type: 2-layer board, 45 × 22 mm, all patch parts are placed on the front.**

| Decision | Why |
|---|---|
| **2 layers are enough** | A dozen devices, 1 Mbps is not high speed.**What is most needed is a complete ground plane**, it can be done by paving the entire ground floor of 2 layers, which is much more important than two more layers. In terms of cost, 2-layer is several times cheaper than 4-layer |
| **All patch parts are on the front** | ① SMT proofing is only posted on one side.**The cost is directly halved**(Both sides need to go through two furnaces) ② The bottom layer is not interrupted by components and vias.**Ground plane complete** |
| **Connector THT, aligned on the same edge** | `B3B-EH-A` Both the SWD pin header and the SWD pin header are plug-ins. You can save a lot of plug-in fees by leaving it to hand-soldering (the feet are large and 2.5 mm apart, making them easy to solder).<br>⚠️ But vias will open holes in the underlying ground plane —— **All three connectors line up on the same side**, the holes are concentrated on one side and will not cut into pieces on the ground plane. |
| 45 × 22 instead of 40 × 18 | Single-sided layout requires 2–3 times net component area (approx. 230 mm²) → 460–700 mm². 45×22 = 990 mm² is plenty.<br>**Anyway, Jialichuang has the same price within 100 × 100, so there is no need to stress the size.** |

**Three tips for the IMU (data sheet requirements + common sense, no money required):**

1. **`VDD` with `VDDIO` 100 nF each for nearby decoupling** —— Manual clearly requires
2. **Complete ground plane, no high-speed lines directly below the IMU**
3. **The power traces of the IMU are separated from the UART transceiver part**

> **No electrical isolation.** The audio codec, BMI088, and ToF on the official HAT are all directly connected to the same power supply, with zero isolation.
> And the robot can walk. More importantly: True isolation requires an independent power supply, so this board cannot draw power from the bus——
> **The design premise of "the 16th device hanging on the bus" is gone.**
>
> 💡 Leave one power inlet **0 Ω jumper position**: Default is 0 Ω pass-through; future measurements will find that power supply noise affects gyro readings.
> Just replace it with magnetic beads. The cost is the same and the risk is zero - placing magnetic beads directly may form LC resonance with large capacitors and amplify a certain frequency band.

#### ⚠️ Overvoltage protection: it shares a bus with the servo

**This is the most overlooked risk on this board.** 15 servos are hung on the same line `+BATT` Up, when decelerating, reversing, or stalling is released
**The back electromotive force will raise the busbar**;This board is hung at the end of the bus, and the cable inductance coupled with fast commutation, the spike seen at the input end is more severe than the battery end.

> Note that the nature of the threat is**Forward overvoltage, not reverse connection** - So adding diodes in series does not solve this problem.

Three lines of defense, ranked by importance:

| Line of Defense | Device | Block what? | Status |
|---|---|---|---|
| **① Wide voltage LDO** | `HT7533-1`(Operating 30 V / Limit 33 V) | Continuous overvoltage. Even if the 8.4 V bus is lifted to 17 V, it will not move at all.**Margin 3.5×** | ✅ Selected |
| **② TVS** | `SMAJ12A`, **Stick next to the connector** | µs spike. Cutoff 12 V > Full 8.4 V (no leakage), Clamp 19.9 V < 25 V for C6 | ⚠️ This time added |
| **③ PPTC** | hold 100–200 mA | When this board is short-circuited, the entire bus will not be brought down - 15 servos will lose power and the robot will fall directly. | ⚠️ This time added |

> **TVS location is more important than model number**: To be attached next to the 3P connector, the closer to the entrance the better. It’s too late to put it next to LDO——
> The spike has run around the board.
>
> ⚠️ **The actual amplitude of the back electromotive force has not been measured in this repository.**, depends on the cable inductance and commutation speed. Get the oscilloscope after the servo arrives.
> Measure once on the bus and come back to check the selection here.

> ⚠️ **The other two pits will burn boards:**
>
> **1. LDO withstand voltage.** The bus is fully charged 8.4 V, not enough for all common models (the following are**Operating voltage upper limit/absolute maximum**):
> AP2112K **6.0 / 6.5 V**, ME6211 **6.0 / 6.5 V**, TLV75533 **5.5 / 6.0 V**.
> Must select HT7533-1 (operating 30 V, absolute maximum 33 V) or equivalent.
>
> **2. Input capacitor voltage resistance - the wrong choice was made in this table before.** `C19702` Yes **10 V** X5R, hanging on 8.4 V bus
> Only 1.2× headroom left and X5R at 8.4 V DC bias**Actual capacity is less than half of nominal**, and also needs to bear the servo
> Start and stop transients.**C6 must be replaced ≥25 V material number**(0805 is more reliable); C7 is on the 3.3 V output side, 10 V is enough.

---

## 5. Mechanical parts

### Bearings (14 in total)

| Specifications | Quantity | Basis |
|---|---|---|
| **Ø22 × 16 × 4** | **11** | `seeed_bearing__configuration__22x16x4` Cited 11 times |
| **Ø15 × 10 × 3** | **3** | `seeed_bearing__configuration_default` cited 3 times |

### Fasteners (mainly M2, about 325 pieces)

M2 grade hole of the whole machine (Ø1.9–2.5 mm, wrap angle ≥300°)**Total 237 weighted by assembly usage**,
among them **60 on the servo body**(15 × 4), 21 on standard parts such as bearings/PCB/battery,
**Approximately 156 on structural members**.

> ⚠️ **Caliber description**: The "213" written earlier in this repository could not be recalculated and has been corrected to 237.
> The difference comes from two things: early statistics**Not weighted by assembly usage**(`leg` Actual ×4,`hip_l` ×2 etc.),
> and**Unused meshes mixed in**. The pore size distribution table is different from this numerical aperture, see [Fastener pushback](docs/fastener-reconstruction.md).
>
> The following purchase quantity is based on 325 pieces, and there are still 237 holes. **1.37×** margin,**Does not affect order placement**.

| Specifications | Recommended quantity | Purpose |
|---|---|---|
| M2×4 hexagonal cylindrical head | 60 | Thin wall position |
| M2×6 hexagonal cylindrical head | **80**(main force) | |
| M2×8 inner hexagonal cylindrical head | 40 | Hole depth 3–5 mm |
| M2×12 hexagonal cylindrical head | 15 | A small number of deep holes |
| M2 nut | 50 | No tapping place |
| **M2 hot melt nut** | **60** | Printed parts recommended, much stronger than direct tapping |
| M2.5×6 | 20 | A small number of Ø2.7 holes |

See the derivation process [Fastener pushback](docs/fastener-reconstruction.md).

### Prints and Roller Skating Variations

**View models, quantities, materials and assembly instructions in one place [CAD Repository](https://github.com/fanhao375/microduck-replica-cad#%E8%A3%85%E9%85%8D-bom).** Choose Feetech HD-1910 or XL330 first, and then check the specific accessory version. This repository no longer provides a second print STL, and no longer regards the number of repeated grids in the upstream MJCF as the actual print number.

Freete v2.1 has changed the independent rims and tires of the roller skate variant to TPU composite tires; 09-15 old 3MF has not yet synchronized this. See details [Print entry and version prompt](print/README.md). Walking parts and roller skate replacement parts cannot be mixed.

---

## 6. Unresolved gaps

The reproduction will get stuck in these two places at the end, and the public information cannot give the answer:

1. **Battery power contact.** There are only prints in CAD `power_support`(×2), **Model without any contact PCB or reed**.
   Can’t tell whether the official metal reed or the commercially available NP-F adapter board is used. The easiest way is to buy a ready-made NP-F battery adapter board.
2. **Wiring harness.** There are no official drawings for the length of the Dynamixel 3P connection cable between the servos and the length of the camera MIPI cable.
   The servo generally comes with short wires, but the length of the internal wiring of the robot must be measured.

---

## Data source

| Data | Source |
|---|---|
| Part quantity | Upstream `robot_walk.xml` geom `mesh=` Reference counting |
| Number of roller skating variants | Upstream `robot_groundcontact_rollers.xml` |
| Number of screws | STL hole position geometry inversion, see [Fastener pushback](docs/fastener-reconstruction.md) |
| Electronic part model | Rust source code, device tree,`robotd.toml`, see [Hardware Solution Reverse](docs/hardware-teardown.md) |
| HAT board parameters | Official KiCad Project &amp; `production/` Production documents |
| Servo specifications | [Robotis e-manual](https://emanual.robotis.com/docs/en/dxl/x/xl330-m288/) |
| Lichuang number | Real-time query of Jialichuang EDA component library |
