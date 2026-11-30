# imu_to_dxl wiring table

> For manual wiring. device tag and `microduck-replica/BOM.md` Consistent.
> Status: Draft plan, not physically verified.

## Device list (including Litron number)

| bit number | Device | Encapsulation | Lichuang number |
|---|---|---|---|
| U1 | STM32G031F8P6 | TSSOP-20 | C529334 |
| U2 | LSM6DSV16XTR | LGA-14 | C5267406 |
| U3 | SN74LVC2G241DCUR | VSSOP-8 | C10430 |
| U4 | HT7533-1 (30V input, 100mA) | SOT-89 | C14289 |
| F1 | PPTC MF-NSMF020X-2 (24V / 200mA maintained) | 1206 | C210358 |
| D1 | TVS SMF12A | SOD-123FL | C2943870 |
| R1, R2, R4, R5 | 10kΩ | **0603** | C25804 |
| R6 | 150Ω | **0603** | C22808 |
| D2 | BZT52C5V1 5.1V voltage regulator tube | **SOD-123** | C151588 |
| C1–C4, C8 | 100nF 50V | **0603** | C14663 |
| C5 | 4.7µF / 16V X5R | 0603 | C19666 |
| C6 | 10µF / 25V X5R | 0805 | C15850 |
| C7 | 10µF / 10V | 0603 | C19702 |
| J1, J2 | B3B-EH-A(3P **2.5mm**, Dynamixel / official HAT line) | Direct plug | C160259 |
| **J4, J5** | **B3B-PH-K-S (3P 2.0mm vertical, corresponding to Feetech `AMP2.0-3P`)** | Direct plug | To be determined |
| J3 | SWD+ serial port 6P pin header PZ254V-11-06P | Direct plug | C492405 |

## Netlist (23 nets)

### VDD_BUS ——Servo bus original voltage (2S lithium battery 6.0–8.4V)
J1.2 · J2.2 · **J4.2** · **J5.2** · F1.1

> Four seats `VDD_BUS` Go**Straight through copper skin**: `J1.2 → J2.2 → J5.2 → J4.2` 0.76 mm throughout.

### VDD_F - after fuse
F1.2 · D1 Cathode · C6.1 · C8.1 · U4.2 (Vin)

### +3V3
U4.3 (Vout) · C7.1 · U1.4 (VDD/VDDA) · C4.1 · C5.1 · R2.2 ·
U2.5 (Vdd_IO) · U2.8 (Vdd) · C1.1 · C2.1 · R1.2 ·
U3.8 (VCC) · C3.1 · J3.6 · **R7.2**

### GND
D1 Anode · C6.2 · C8.2 · U4.1 (GND) · C7.2 ·
U1.5 (VSS/VSSA) · C4.2 · C5.2 ·
U2.2 (SDx) · U2.3 (SCx) · U2.6 (GND) · U2.7 (GND) · C1.2 · C2.2 ·
U3.4 (GND) · C3.2 · J1.1 · J2.1 · J3.1 · **J4.3** · **J5.3** · C9.2 · X1.2

### Reset
| Network | Connection point |
|---|---|
| NRST | U1.6 (PF2-NRST) · R2.1 |

The other end of R2 (R2.2) is connected to +3V3 to form a 10k pull-up.

### Four pull-up resistors (R1/R2/R4/R5, the other end is all connected to +3V3)

| bit number | Who to hold? | Why |
|---|---|---|
| **R1** | `SPI_CS` | PA4 is high-impedance during power-on and reset, and CS floating may be misjudged by the IMU as I²C mode, or bus noise may be regarded as a command.**required** |
| **R2** | `NRST` | There is a ~40 kΩ weak pull-up inside the chip, plus an additional 10 kΩ to improve anti-interference. Strengthening items |
| **R4** | `DE` | `1OE#` **Low level enables transmission**. During reset, PA1 is high-impedance. If this pin floats to low level and the sending buffer is turned on, the board will flood the bus with data and collide with 15 servos.**required** |
| **R5** | `DXL_DATA` | When the bus is idle and no one is driving it,`2A` There will be penetration current when this CMOS input is left floating, and the UART may also use noise as the starting bit. This board defines its own idle level and does not depend on the host |

> R4 and R5 were added on 2026-09-06 based on community review opinions. I had only done pull-ups on CS before.
> **The same principle does not extend to DE, this is a missing term**.

### IMU (SPI four lines + two interrupts)
| Network | U1 (STM32) | U2 (LSM6DSV16X) | Other |
|---|---|---|---|
| SPI_CS   | 11 · PA4 | 12 · CS       | R1.1 (R1.2 is connected to +3V3 pull-up) |
| SPI_SCK  | 12 · PA5 | 13 · SCL      | |
| SPI_MISO | 13 · PA6 | 1 · SDO/SA0   | |
| SPI_MOSI | 14 · PA7 | 14 · SDA      | |
| IMU_INT1 | 7 · PA0  | 4 · INT1      | |
| IMU_INT2 | 15 · PB0/PA8 | 9 · INT2  | |

### Half-duplex bus (U3 = SN74LVC2G241 double buffered)
| Network | Connection point |
|---|---|
| MCU_TX   | U1.9 (PA2 · USART2_TX) · U3.2 (1A) |
| MCU_RX   | U1.10 (PA3 · USART2_RX) · U3.3 (2Y) |
| DE       | U1.8 (PA1 · USART2_DE) · U3.1 (1OE#) · **R4.1** |
| DXL_DATA | U3.6 (1Y) · U3.5 (2A) · **R5.1** · **R6.1** —— Buffer side |
| **DXL_BUS** | **R6.2** · **D2 cathode** · J1.3 · J2.3 · **J4.1** · **J5.1** ——Connector side |
| **RX_EN** | **U1.1 (PB7/PB8)** · **U3.7 (2OE)** · **R7.1** ——Receive buffer enable, added on 2026-09-07 |

`U3.7 (2OE)` Originally connected directly to +3V3, changed to **`RX_EN` Network**: via **R7 10 kΩ pull-up to
+3V3**, and lead a line to **U1.1 (PB7/PB8)**.

**The default behavior remains unchanged** —— During MCU reset, PB7 is high impedance, R7 `2OE` Pull high, the receive buffer is still open,
The firmware is exactly the same as before the change without writing a single line. This is**Reserved**: When you want to turn off the echo during sending, set PB7 to
Just pull the push-pull output low and open it at the same time `MCU_RX` Internal pull-up of the foot to avoid `2Y` RX floats when high impedance.

### Debug port J3 (6P,`PZ254V-11-06P` / `C492405`)

| feet | Network | Source |
|---|---|---|
| 1 | GND | |
| 2 | SWDCLK | U1.19 (PA14) |
| 3 | SWDIO | U1.18 (PA13) |
| 4 | **UART_RX** | **U1.17** `PA12[PA10]` → remap to **PA10** = `USART1_RX`; Connect to USB-TTL TX (3.3V level) |
| 5 | **UART_TX** | **U1.16** `PA11[PA9]` → remap to **PA9** = `USART1_TX`; Connect to USB-TTL RX (3.3V level) |
| 6 | +3V3 | Debugger VTref voltage reference; do not connect to 5V |

**2026-09-21 Errata:** According to this catalog 2026-09-08[Schematic PDF](imu_to_dxl-schematic.pdf)Review,
SWD connection **1, 2, 3, 6** Pin; pin 4/5 is the serial port. The old four-pin cable cannot be plugged into pins 1-4 in the entire row.
Pin 4 cannot be regarded as 3.3V or VTref. Before connecting, check the pin markings on the real board and the debugger interface definition.

Remapping of pin 16/17 `SYSCFG_CFGR1`(DS12992 Rev 3, Table 12 footnote 4).

**Why not USB**: STM32G031 **No USB peripheral**(Search the full text of the manual for USB zero hit, Development support
Just write "serial wire debug (SWD)"). Adding USB requires an extra CH340/CP2102, and the 45×22 mm board is not cost-effective.
SWD is sufficient for debugging:

| Method | What is needed | Description |
|---|---|---|
| **RTT**(recommended) | Pins 1, 2, 3, and 6 of J3 | `probe-rs` Support CMSIS-DAP to run RTT and read the target RAM directly.**Non-stop CPU**, has no effect on the 50 Hz control loop |
| serial port printf | J3 pin 4/5 + any USB-TTL | Go USART1 |
| semihosting | J3 only | Every time printf stops the CPU, the control loop will collapse.**Don’t use** |
| ~~SWO / ITM~~ | — | **Cortex-M0+ No**, only available for M3 and above |

### Servo interface - two sets coexist, ⚠️ **The sequence is reversed**

There are four servo bus seats on the board, arranged in pairs, with three wires connected in parallel (same electrical node).
**But the pin order of the two groups is completely opposite.** —— Because the line sequence of the two companies is originally different.

**`J1` / `J2` —— `B3B-EH-A`, 2.5 mm, with Dynamixel / official HAT harness**

| feet | Network |
|---|---|
| 1 | GND |
| 2 | VDD_BUS |
| 3 | **DXL_BUS** |

**`J4` / `J5` —— `B3B-PH-K-S`, 2.0 mm, with Fit HD-1910 harness**

| feet | Network |
|---|---|
| 1 | **DXL_BUS** |
| 2 | VDD_BUS |
| 3 | **GND** |

> ⚠️ **Don’t do it `J1` Copy network to `J4`.** Feetech "HD-1910-C001 String Type Specification" A/0
> Items 6-7 on page 3/7 indicate that the wire end is `1=Signal / 2=Vcc / 3=GND`, upside down with the Dynamixel side.
> Fortunately **2.0 mm and 2.5 mm cannot fit into each other**, physically eliminating insertion errors, leaving only the possibility of "drawing errors".
> The sequence of the four sockets was read back and reviewed from the PCB netlist on 2026-09-08, and all are correct.
>
> Also note **`AMP2.0` Yes 2.0 mm,`JST EH` Yes 2.5mm**, the Feetech cable cannot be inserted. `J1`/`J2`,
> ⚠️ First board actual measurement (2026-09-17):`B3B-PH-K-S` of**Shell**It does not match the Feetech plug and cannot be inserted; cut off the shell and only the needle can be used. v2 is replaced with a seat that actually matches the Feetech line.
> Vice versa - plug in whichever set of servos you are using.

> 📌 **Foot 3 was previously incorrectly recorded as `DXL_DATA`**. 2026-09-06 Supplementary `R6` After 150 Ω series resistance,
> Buffer side (`DXL_DATA`) and connector side (`DXL_BUS`) are already two networks, and the connector is `DXL_BUS`.
> Corrected on 2026-09-08.

## Hanging feet

- U1: **3 (PC15-OSC32_OUT), 20 (PB3/PB4/PB5/PB6)**
  - Pin 3 has been led to the pad, and together with pin 2, it forms the reserved position for the active crystal oscillator (not attached by default), see "Clock" below
  - Pin 20 is the only GPIO that is completely free (combined with the four ports PB3/PB4/PB5/PB6, the most flexible) and is reserved for later use
  - Pin 1 (PB7/PB8) was originally idle and will be used from 2026-09-07 `RX_EN`
  - 2 pin (PC14-OSC32_IN) connected `OSC_IN`, 16/17 pin (PA9/PA10) connected `UART_TX`/`UART_RX`
    —— This table was mistakenly listed as floating before., 2026-09-07 Correction
- U2: 10 (OCS_Aux), 11 (SDO_Aux) - Auxiliary SPI is not used, ST DS13510 is allowed to be left floating; the conservative approach is to connect OCS_Aux to Vdd_IO

**U2.2 (SDx) and U2.3 (SCx) must be connected to ground**, cannot be left floating - ST DS13510 Rev 1, Table 1.

## Clock: Use internal HSI16, the crystal oscillator bit is reserved and not posted

**This package cannot be connected to a passive crystal oscillator.** DS12992 Rev 3, Table 12 (p.36): Pin 2 of TSSOP20
(`PC14-OSC32_IN`) Additional features include `OSC_IN`, but 3 feet (`PC15-OSC32_OUT`) only `OSC32_OUT`,
**No `OSC_OUT`**; `PF0`/`PF1` It is not drawn out at all in this package. A passive crystal oscillator requires two legs to start oscillating.

| Plan | Feasibility |
|---|---|
| Passive high-speed crystal oscillator | ❌ missing `OSC_OUT` |
| The active crystal oscillator uses HSE bypass (pin 2 is inserted, and pin 3 can be used as `OSC_EN`) | ✅ |
| 32.768 kHz LSE Passive Crystal Oscillator | ✅ But it cannot provide clock to PLL and can only calibrate HSI16 |

HSI16 Accuracy (Table 41, p.64): Factory −0.75%/+0.5%, 0–85 °C temperature drift ±1%, voltage drift ±0.1%
→ Worst-case scenario **−1.85% / +1.55%**. 1 Mbps UART has a typical tolerance of ±3%, which is adequate but not much margin.

**Practice**: Lead pins 2 and 3 to the soldering pad, leaving a 3225 active crystal oscillator bit + decoupling bit. Initially, the default is not to attach, but from 2026-09-08, X1 / R3 / C9 will be patched by default;
The firmware first uses HSI16, and the measured 1 Mbps shows bit errors before enabling HSE bypass.
Note: Picture of X1 `Tri-state` The enable pin is**Fixed connection 3.3 V** Yes, the "3 pins (PC15) mentioned above can be used `OSC_EN`"No drawing is entered, PC15 is empty. If the first board requires MCU to control the crystal oscillator, just use PC15 → X1.1; see README "Review Record · 2026-09-16".

## Enable polarity description

`1OE#` Low level enables transmit buffering,`2OE` Connecting to high level makes the receiving buffer always open.

- PA1 is the hardware DE pin of USART2, configuration `CR3.DEP = 1`(DE low effective), the transceiver switching is completed by hardware
- Normally open reception means that when sending, it will receive its own echo on RX, and the firmware can discard it according to the sending length.
- The alternative is `2OE` Also connect to DE (turn off the receive buffer when sending), but then the RX pin of the MCU will be left floating during sending, and a false start bit may be generated when re-enabling, which is not recommended.
- **2026-09-07 Improvement**: `2OE` No longer hard-wired +3V3, but pulled up via R7 10 kΩ and simultaneously led to `U1.1 (PB7/PB8)`.
  The default is still normally open (the behavior remains unchanged), but the firmware has an additional option - pull PB7 low when you want to turn off reception, and turn on the MCU RX pin.
  Internal pull-up solves floating problem. More flexible than connecting to DE: whether to turn it off and when to turn it off are determined by the firmware itself.

## HD-1910-C001 actual parameters (Feetech official product page, pre-sale period)

One specially made by Feetech for little ducks. The page title is "**Open source duck servo** ——Serial bus servo, specially developed for the duck AI doll."
Marking on the servo body:**"Three-pin interface · TTL serial bus"**.

| item | value |
|---|---|
| Voltage range | **5 V – 8.4 V** |
| Stalled rotor torque | **10 kg·cm = 0.98 N·m** |
| Rated load | **3.0 kg·cm = 0.294 N·m** |
| No-load speed | 0.09 s/60°(110 RPM) |
| **Quiescent current** | **21 mA** |
| **No-load current** | **140 mA** |
| **Rated current** | **500 mA** |
| **Stalled rotor current** | **1.8 A** |
| Appearance size | 34 × 20 × 23 mm |
| Weight | 22.5 ± 2 g |
| Shell | PA + Fiber |

The size is the same as that of XL330 (20×34×26 mm), and it is almost mechanically replaceable; the torque is nearly twice as strong as XL330-M288 (0.52 N·m).

> ⚠️ Don’t `HL-2915-C002` The electrical parameters in the specification sheet apply to this one - it is a 12 V (9–14 V) model.
> Only the connector definition and protocol parts are universal.

### ⚠️ J1↔J2 overcurrent in straight path

The three wires J1 / J2 are connected in parallel one by one.**If this board is hung in the middle of the chain, all the downstream servo current will flow through the connector and copper foil of this board.**:

| Working conditions | single | ×15 |
|---|---|---|
| static | 21 mA | 0.3 A |
| No-load rotation | 140 mA | 2.1 A |
| **Rated load** | **500 mA** | **7.5 A** |
| stalled | 1.8 A | 27 A |

And **JST EH rated current only 3 A**.

> F1(200 mA PPTC)**Unaffected** ——It is only connected to the self-power supply circuit of this board.
> (`VDD_BUS → F1 → VDD_F → U4`), not on the J1→J2 direct path.

**Choose one of the two:**

1. **Hang this plate on the end of the chain**(leaf node), only use J1, J2 is empty or only connected to 1 servo - only about 12 mA flows through this board.**Recommended**
2. If it must be placed in the chain, on the PCB `VDD_BUS` with `GND` Go from J1 to J2**Large Copper Skin**(≥ 2 mm or direct copper paving),
   And calculate that the number of downstream servos does not exceed 3 A

## Feetech interface definition (confirmed by official specifications)

**Source**: Feetech's "HL-2915-C002 String Type Specification" A/0, 2026-02-27, page 4, items 6-7.

```
6-7  Connectors and Cables Connector and Cable
     Type Type        AMP-3
     Material Material    PP
     Line length Length      15CM / 25CM
     Pin definition         1  GND
     Pin Definition   2  Vcc
                      3  Signal/TTL
```

**`1=GND / 2=Vcc / 3=Signal`, exactly the same as Dynamixel → The existing connection method of J1/J2 is correct.**

Related evidence:`HD-1910-C001.stp` The name of the connector part in the assembly is **`AMP-3P`**, and the assembly contains
`HL-2915-C002-20260409_ASM` —— Both models share the same platform and have common interface definitions.

### Other available entries in the same specification sheet

| item | value | Meaning |
|---|---|---|
| 7-2 Protocol type | Half Duplex Asynchronous, **8bit / 1stop / No Parity** | Consistent with this board |
| 7-4 baud rate | 38400 ~ 1 Mbps, **Factory default 1 Mbps** | Same speed as Dynamixel |
| 7-3 ID range | 0–253, **Factory default ID 1** | The IDs of the 15 servos need to be changed one by one; there is no conflict with 200 for this board. |
| 12 **signal high level** | **2 V ~ 5 V** | See below |
| 12 signal low level | 0.0 V ~ 0.45 V | |
| 6-6 Angle Sensor | 12 Bits Magnetic Encoding | Magnetic encoding ⇒ **little endian byte order** |

**Signal levels should be viewed in both directions.**:

1. This board driver bus —— `SN74LVC2G241` Output about 3.3 V under 3.3 V power supply, falling within the 2–5 V high level window required by the servo ✅
2. Servo drive bus - it may be output to **5 V**; 74LVC at 3.3 V supply**Input tolerant to 5.5 V** ✅
   (Choose LVC instead of LV/HC and this is stuck)

> ⚠️ This specification is **HL-2915-C002(12 V, 9–14 V)**, not HD-1910 (5–8.4 V).
> **Electrical parameters cannot be mixed** ——The power supply range, stall current, and overvoltage protection threshold are all different.
> Universal just**Connector Definition and Protocol**Part.

### Background: The physical layers of different Feetech series are different.

Official memory table manual for each series (<http://doc.feetech.cn>, interface `getQr/{q}`) Original text:

| Series | Level | Default baud rate |
|---|---|---|
| **STS**(magnetic encoding) | **TTL single bus** | **1M** |
| SCS (potentiometer) | TTL single bus | 1M / 500k |
| SMS (magnetic encoding) | **RS485** | 115200 |
| HLS (magnetic encoding) | Not specified | 1M |
| SHC | CANopen | 125k |

"Feetech = TTL single line"**Only established for STS/SCS/HL branch**, SMS is RS485. Check its manual before changing series.

## Automatic protocol recognition (no jumpers or dialing required)

The two Baotou families can naturally be separated. The point of distinction is**Bytes 3 and 4**:

| | Baotou | Follow-up | Verification |
|---|---|---|---|
| Dynamixel V2 | `FF FF` | **`FD 00`** | CRC-16(poly 0x8005) |
| FIT STS/SCS | `FF FF` | `ID` + `LENGTH` | `~(ID+LENGTH+INST+Parameters)` |

Unambiguous: The third byte of the Freete packet is the ID (can be 0xFD), but**Byte 4 LENGTH will never be 0**
(minimum 2 = instructions + checksum). So `FF FF FD 00` Can only be V2.

```
Status: Unknown / locked V1 / locked V2

Unknown, received FF FF package at the beginning:
    if Byte[2]==0xFD && Byte[3]==0x00:
        Press V2 Split, calculate CRC-16 → One vote will be recorded if passed V2
    else:
        Press V1 Split, calculate ~sum   → One vote will be recorded if passed V1
    Continuous 3 unanimous votes → Lock

After locking: only parsed according to the locking protocol, and the same type is used for reply
Cover: Continuous 100 Full package parsing failed → Unlock and re-identify
```

The following are all**The original text of Feetech's official "Servo SCS Communication Protocol"**Subject to:

- Frame format:**1 start bit + 8 data bits + no parity + 1 stop bit**, 10 digits in total
- prefix: two consecutive `0xFF`
- ID range **0～253**(`0x00`～`0xFD`), **Broadcast ID = 254 (`0xFE`)**
- Data length **Length = number of parameters N + 2**, so**Minimum is 2, never 0** ← Basis for judging unambiguity
- Checksum = `~(ID + Length + Instruction + Param1 + … + ParamN)`, if it exceeds 255, take the low byte
- Synchronous read `0x82`, synchronous write `0x83`, PING `0x01`, read `0x02`, write `0x03`
- ⚠️ **The endianness of multi-byte parameters is divided according to the servo type.**: "The potentiometer type servo is**Big endian**(high byte first), the magnetic encoding type servo is**little endian**(low byte first)"

Three key points:

1. **Must be locked and cannot be judged on a package-by-package basis.** —— There is noise on the bus, and a certain packet is interfered with `FD 00` will cause it to jump back and forth
2. **Reply with the same protocol** —— Not only parsing requires branching, but also packaging.
3. **Unlock the secret** —— There is no need to re-burn the firmware when changing the servo brand.

Use both sides of the slave ID. **200**, does not conflict with 15 servos (usually numbered 1–15).

> FIT STS `Return Delay Time` Default is 0, and the manual indicates "Not functional on STS" ——
> The register is not valid and the reply delay is completely determined by the firmware.

## Package size: uniform resistance and capacitance 0603

For all resistors and capacitors **0603**, D2 is used **SOD-123**, do not use 0402/SOD-323.

The reason is not hand soldering - the LSM6DSV16X with LGA-14 on the board would have to have hot air.
**The real reason is repair during commissioning period**: Test the series resistance from 150 Ω to 33 Ω, remove a certain pull-up, and add a decoupling one.
0603 can be changed with a soldering iron in a few seconds. A board that has not been verified in the first version will inevitably need to be revised several times.

Cost: 11 devices occupy about 16 mm² more, less than 2% of the board area. Moreover, these values of 0603 are all in Lichuang**Basic library**
(10 kΩ `C25804` · 150 Ω `C22808` · 33 Ω `C23140` · 100 nF `C14663`), which saves loading fees compared to the 0402 expansion library.

> C6 (10 µF/25 V) remains 0805; C5 (4.7 µF), C7 (10 µF) are originally 0603.

## Data line protection (as HAT does)

```
U3.6 (1Y) ──┬─ DXL_DATA ─┬── R5 10k → 3.3V
U3.5 (2A) ──┘            │
                         └── R6 150Ω ──┬── DXL_BUS ── J1.3 / J2.3
                                       │
                                    D2 5V1
                                       ⏚
```

| Device | Function |
|---|---|
| **R6 150 Ω** | Source series resistance. Limit short circuit current, soften edges and reduce EMI. Latency is about 3% of bit time at 1 Mbps |
| **D2 5V1** | Clamp. Cathode connection `DXL_BUS`, anode grounded |

**Pull-up remains on buffer side**(R5 before R6): In this way, even if the bus is not connected,`U3.5 (2A)` This CMOS input
It also has a certain level and will not float. with HAT's `R32` The position is consistent.

> The official HAT uses `R33 150R + TH1 100R` 250 Ω in series, plus `D4 5V1` Clamp
> (`dynamixel.kicad_sch`).**D2 is the same model as HAT’s D4, but in different packages.** —— HAT is SOD-323 (`C151348`), this board uses SOD-123 (`C151588`) for easy repair.
> This board only uses 150 Ω because there is already 250 Ω on the HAT side, and having too many strings on the bus will slow down the edge.

## Three lines of overvoltage defense

1. **F1** PPTC 200mA hold / 24V - current limiting, short circuit prevention
2. **D1** TVS SMF12A - Clamp to prevent servo back EMF spikes
3. **U4** HT7533-1 withstand voltage 30V - even if the first two channels fail, the LDO itself can withstand it

## Key points of layout

- 2-layer board, 45 × 22mm, all SMD components on the front
- 3 connectors (J1/J2/J3) lined up on the same side, plug-in
- Two M2 mounting holes, 34mm apart (same as original `banana_pcb_locker` compatible)
- C1/C2 is close to the Vdd / Vdd_IO pin of U2, and the traces should be as short as possible
- C4 (100nF) and C5 (4.7µF) are close to the 4th pin of U1 - ST DS12992 Fig.13 requires "as close to the pin as possible, or placed on the back of the PCB facing the pin"
- Make the DXL_DATA trace thicker and away from SPI
