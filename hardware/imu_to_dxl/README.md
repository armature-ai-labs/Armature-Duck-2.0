# imu_to_dxl schematic + PCB · Requesting review

> ⚠️ **This is a third-party replica, not an official design.**
> The official has never disclosed the schematic, Gerber or appearance of this board (zero hits on the entire network, see
> [Hardware Solution Reverse](../../docs/hardware-teardown.md)). This directory is based on the MJCF model and official runtime source code
> Back-reduction with the open source HAT project + the result of self-selection,**No proofing, no physical verification**.
> If you find a problem, please open it [issue](https://github.com/fanhao375/microduck-replica/issues).

![imu_to_dxl schematic](../../assets/hw/imu_to_dxl-schematic.png)

| File | Description |
|---|---|
| [`imu_to_dxl-schematic.pdf`](imu_to_dxl-schematic.pdf) | Vector PDF, zoom in to see details |
| [**`imu_to_dxl-interactive-bom.html`**](imu_to_dxl-interactive-bom.html) | **For welding**: The interactive BOM exported by Jialichuang EDA can be opened directly in the browser after downloading (available offline). Click the material number, highlight the corresponding part number on the board diagram, and check one type for welding. Just click on the GitHub page to display only the source code. |
| [**`firmware/`**](firmware/) | STM32G031 + LSM6DSV16X firmware, Keil project, host test and a precompiled HEX; starting from 0.2.0 is Feetech SCS/STS protocol (ID 200), the real bus has not yet been tested |
| [**`firmware-1.0.0/`**](firmware-1.0.0/) | Another version of Feetech protocol firmware 1.0.0: modified from 0.1.0 (Dynamixel version),**Connected to the real Feetech servo and conducted collinear actual measurement**(ranking, reading and writing), with scanning/bus monitoring/IMU curve and other host computer tools and Chinese instructions for use. Like the 15-byte block and model number (0x4D44) of 0.2.0, both versions of the main program from the re-engraved image 20261021b recognize |
| [**`bus-protocol.md`**](bus-protocol.md) | **To the person who writes the firmware**:15-byte block byte-by-byte definition, timing requirements, queuing rules, master control criteria, test vectors, acceptance methods |
| [`imu_to_dxl-wiring.md`](imu_to_dxl-wiring.md) | List each pin network-by-network, which can be directed to the core |
| [`imu_to_dxl.eprj2`](imu_to_dxl.eprj2) | Jiali creates EDA professional version project, which can be directly opened and modified. |
| [`../../BOM.md`](../../BOM.md) | Complete BOM, including Litron number and selection reason for each device |

**Firmware and attitude viewing entrance:** [`firmware/README.md`](firmware/README.md) Record board startup, IMU sampling and verification range.

**How to choose between two versions of firmware**: Connected to the duck and used together with the fork main program, both versions will work. The main program (from the replica image 20261021b) recognizes this board and ranks it when reading the whole body at once.**Behind the servo**: 1.0.0 When ranked first in the actual measurement, the answer was only answered 3 times out of 30 times (the servo behind is rushing to open the door according to the timing and suppressing its check byte), ranking in the middle or last 30/30. To use servo-web to view the posture via SWD / J-Link, you can only use `firmware/` The HEX of 0.2.0: the observer checks against its hash and memory address. If it is changed to 1.0.0, it will refuse to read. Neither version has been run on the entire machine for a long time.
Passed [`tools/servo-web`](../../tools/servo-web) 3D duck that can superimpose the board attitude to the servo debugging station: the joint angles come from the servo, and the torso quaternions come from the IMU.
Three ways of reading:`--imu-bus`(Servo bus, the same sync_read as the main control, read the 15-byte block of ID 200 address 56),`--imu-swd`(ST-Link / DAPLink), `--imu-jlink`(J-Link).
True bus `imu200.py check` Acceptance has not been done yet.

---

## What is this board for?

Official Microduck's 15 servos hooked up to a Dynamixel half-duplex bus. This little board
**Hangs on the same bus as the 16th device**, create a Dynamixel slave (ID 200) for the external interface,
The master asks it for attitude data by reading the register.

The IMU on the board uses **LSM6DSV16X**, it contains **SFLP Hardware Fusion Block**,
Directly output the game rotation quaternion - attitude calculation does not occupy the main control computing power nor the bus bandwidth.

```
Master (Raspberry Pi/Taishan School)
      │  1 Mbps Half-duplex single line
      ├── servo ×15
      └── imu_to_dxl(This board, ID 200)
             ├── LSM6DSV16X   SPI Fourth line + Two-way interruption
             ├── STM32G031F8P6 Receive package / Group package / Read IMU
             └── SN74LVC2G241 Half-duplex transceiver buffer
```

## Core Selection and Reasons

| bit number | Device | Why choose it |
|---|---|---|
| **U1** | STM32G031F8P6 | ① USART Yes**Hardware DE**(RS485 Driver Enable) - 1 Mbps The next bit is only 1 µs, and the jitter of the software flip-flop is at this level. Contrast:**There is no "Driver Enable" in the full text of the STM32F401 manual**, can only be cut by software<br>② Same factory as IMU, ST’s `lsm6dsv16x-pid` Drivers and SFLP routines readily available |
| **U2** | LSM6DSV16XTR | On-chip SFLP fusion, directly output quaternions |
| **U3** | SN74LVC2G241DCUR | Double buffering for single line half duplex. Channel 1 enters from the left and exits from the right, Channel 2 enters from the right and exits from the left, just facing the wiring. When powered by 3.3 V**Input tolerant to 5.5 V**, can withstand the 5 V signal of the servo |
| **U4** | HT7533-1 | **Withstand voltage 30 V** ——It is still alive when the first two protections fail. |
| **F1** | PPTC MF-NSMF020X-2 | **24 V / 200 mA hold**. When this board fails, it will cut off itself first to avoid bringing down the entire servo bus. |
| **D1** | TVS SMF12A | Cutoff 12 V > Full power 8.4 V, Clamp 19.9 V < 25 V withstand voltage of C6 |
| **C6** | 10 µF / **25 V** | Hang on the 8.4 V bus. MLCC has DC bias attenuation, and the margin of 6.3 V/10 V is not enough |
| **C5** | 4.7 µF | Combined with 100 nF of C4 to form ST requirement - **DS12992 Rev 3, Figure 13** Yes `VDD/VDDA` Clearly marked `1 × 100 nF + 1 × 4.7 μF` |

## Several potentially controversial decisions

### 1. `2OE` The connection is always high, and you will hear your own echo when sending.

`U3.1 (1OE#)` Connect to DE to control the sending buffer,`U3.7 (2OE)` **Directly connected to 3.3 V, the receiving buffer is always open**.

- Cost: When sending, the MCU will receive the bytes it sends on RX, and the firmware will discard them according to the sent length.
- Benefits: PA3 is always driven by someone,**Will not be left floating**

Alternative is `2OE` Also connect to DE (turn off reception when sending), but then RX will float during sending.
A false start bit may be generated on re-enable. I chose the former,**Refutations welcome**.

### 2. No crystal oscillator, only the pad

TSSOP-20 package**Not elicited `OSC_OUT`**(DS12992 Rev 3, Table 12: 2 pins `PC14` Additional features are
`OSC_IN`, 3 feet `PC15` only `OSC32_OUT`), so**Passive crystal oscillator cannot be connected at all**.

HSI16 Accuracy (Table 41): Factory −0.75%/+0.5%, 0–85 °C temperature drift ±1% → Worst case approx. **−1.85%/+1.55%**.
1 Mbps asynchronous UART typical tolerance ±3%, adequate but not much margin.

On the board **X1 (16 MHz active crystal, HSE bypass) + C9 + R3**, initially not posted by default, changed to 2026-09-08**Default patch**(The firmware still starts with HSI16, and if there is a bit error at 1 Mbps, switch to HSE bypass). The enable pin of X1 is fixedly connected to 3.3 V. PC15 is not connected to it, and the MCU cannot turn off the crystal oscillator. See "Review Record · 2026-09-16".
In addition, the firmware can use the timer input to capture the bit period from the test host and reverse the `HSITRIM`(step 0.2–0.4%/step),
The error can be reduced to within 0.3% at no cost.

### 3. Keep two J1 / J2, rely on copper to solve overcurrent

The three wires J1 and J2 are connected in parallel.**If this board is in the middle of the chain, all the downstream servo current will flow through the connector and copper foil of this board.**

Feetech HD-1910-C001 official parameters: rated **500 mA** / stalled **1.8 A**.

But this constraint**Not unique to this board** - The servos are already daisy-chained, and their own connectors carry the same current.
HAT Yes **4 servo interfaces**, 15 servos are divided into 4 branches, each with a maximum of 4, and one branch is rated about **2 A**,
Within 3 A. The official design is acceptable, and using the same seat on this board will not make it worse.

**So keep two seats**: If you want to hang it at the end, don’t install J2. If you want to hang it in the middle, just install it. The flexibility is almost zero cost.
PCB top `VDD_BUS` with `GND` Go from J1 to J2**Large Copper Skin**(≥ 2 mm or directly paving copper).

> Some reviewers suggested “leaving only one 3P seat”. That is true when this board is determined to be a leaf node.
> But**If it is the first node in the chain**(HAT comes out first to the board, and then goes out to give the servo), two are required.
> The official topology cannot be confirmed. It is more stable to keep two.

### 4. The protocol is automatically recognized by the software, and no jumpers/dial codes are required.

The physical layer of Feit and Dynamixel are exactly the same (half-duplex single wire / 1 Mbps / 3 wires / GND-VCC-DATA),
The difference is only in the packet format:

| | Baotou | Follow-up | Verification |
|---|---|---|---|
| Dynamixel V2 | `FF FF` | **`FD 00`** | CRC-16 |
| Fit SCS | `FF FF` | `ID` + `LENGTH` | `~(ID+LEN+INST+Parameters)` |

Feetech official agreement document states **Length = number of parameters N + 2**, so the minimum is 2,**Never 0**;
ID range 0–253. → `FF FF FD 00` Can only be V2,**No ambiguity in judgment**.

When the firmware receives the first packet verification and passes the verification, it locks the protocol, and then presses the locked transmission and reception.**Does not automatically unlock during operation**(Originally thought of "re-judgment after 100 consecutive packet failures", the 2026-09-17 review pointed out that the bus noise will make the small board mute for 2 s, and the main control will hold if there is no reading for 3 ticks, change it; see [`software/feetech-adaptation-architecture.md` §3.5](../../software/feetech-adaptation-architecture.md)).
More reliable than the DIP switch (in a walking robot, the DIP switch is the vibration failure point).

### 5. J3 uses 6P to bring out the serial port printf.

According to the 2026-09-08 schematic PDF, the sequence is
`1=GND 2=SWDCLK 3=SWDIO 4=UART_RX 5=UART_TX 6=+3V3`.
For SWD **1, 2, 3, 6** Pin; Pin 6 is for the debugger voltage reference.**The old four-pin cable cannot be plugged into pins 1–4 in the entire row.**,
Pin 4 is the serial port input and cannot be regarded as 3.3V. Before wiring, check the pin markings on the real board and the debugger pin definitions.

UART from U1 pin 16/17 (`PA11[PA9]` / `PA12[PA10]`), by `SYSCFG_CFGR1` Remap to
`USART1_TX/RX`.

**Not USB**: G031 does not have USB peripherals (the manual Development support only writes "serial wire debug (SWD)"),
Adding USB requires one more CH340/CP2102, and the 45 × 22 mm board is not cost-effective.
Debug SWD + RTT (`probe-rs` Support running RTT on CMSIS-DAP without stopping the CPU).

> Cortex-M0+ **No SWO/ITM**, don't expect SWO printf.

---

## Board frame and mounting holes

| item | value |
|---|---|
| Board and frame | **45 × 22 mm**, 2-layer board |
| four corners | **R2 fillet** |
| Mounting hole | **2 × M2 non-metalized hole φ2.2 mm**, go diagonally |
| Hole position (the lower left corner of the board is the origin) | MH1 (2.667, 2.413), MH2 (42.672, 19.685) mm |
| Hole spacing | X direction 40.00 mm / Y direction 17.27 mm / diagonal 43.57 mm |
| Hole to edge of board | MH1 **1.31 mm** ／ MH2 **1.22 mm**(Jialichuang requires ≥0.4 mm) |

The difference between the midpoint of the two holes (22.67, 11.05) and the center of the plate (22.50, 11.00) is 0.17 mm.**Rotate 180° and the outfit can basically still match.**(deviation 0.34 mm).

> ⚠️ **The hole position was changed on 2026-09-08.** The original design is MH1 (5.5, 3.5) / MH2 (39.5, 18.5), X direction 34 mm,
> Deliberately align the original `banana_pcb_locker` The distance between the two positioning ears of the printout.
> **Add `J4`/`J5` At that time, the clearance circle of MH2 happened to block the only blank strip on the right that can accommodate the plug-in.**,
> Then move both holes to the corners, so that the X direction becomes 40 mm.
> **The price is that it is no longer compatible with the original lock - the pressure strip on the mechanical side is changed simultaneously.**
> Anyway, in the reverse document, "the lock is pressed `imu_to_dxl`"Originally it was just an inference.
> (See [Hardware Solution Reverse](../../docs/hardware-teardown.md)), the hard constraint is only "the IMU is rigidly connected to `trunk_base` Go to this one.

Board and frame file:`imu_to_dxl-outline-45x22-R2.dxf`(unit: mm, 8 closed segments: 4 straight edges + 4 90° arc segments).

> **Why give DXF separately?**: The primitive interface of this version of Lichuang EDA Professional Edition only accepts copper layers.
> When building lines/arcs on the frame layer (layer 11), "Incorrect parameters" will always be reported, and changing layers and document sources will be blocked.
> So the board and frame are imported via DXF (`File → Import → DXF`, target layer selection**Board and frame layer**, unit mm, origin aligned 0,0).
> The two M2 holes are not in the DXF - they are already built into the PCB as real NPTH pads.

## PCB: Layout and Routing

![imu_to_dxl PCB top-level assembly drawing](../../assets/hw/imu_to_dxl-PCB.png)

*Wiring diagram, rendered by actual engineering data (top layer red / bottom layer blue / pad yellow / GND via green / signal via purple, the blue bottom is the bottom GND copper, and the purple frame is `J4`/`J5`).*
*Status 2026-09-08: 29 devices · 227 trace segments · 31 vias · 172 teardrops, incl. `R7`, `J4`, `J5`, `X1`/`R3`/`C9` Has been changed to real post.*
*of this directory `.eprj2` / PCB PDF / Schematic PDF / STEP with `assets/` The next two pictures,**All have been updated to the final version on 2026-09-08**.*

**45 × 22 mm, 2-layer board, 1 oz copper**, four corners R2 rounded corners, two diagonal M2 non-metalized holes.
The patch parts are all on the front; 3 plug-in connectors are divided into two sides:`J1` `J2`(servo bus) at the bottom,
`J3`(SWD + serial port) at the top.

### Partition

| District | Content | Why |
|---|---|---|
| Bottom | `J1` `J2` Bus connector (JST EH 2.5 mm) | The wiring harness is routed from the trunk to the nearest outlet |
| lower right | **`J5` Feetech bus out**(2.0 mm) | with `J1`/`J2` Same side, four seats `VDD_BUS` Connect the copper skin into one line |
| Right edge | **`J4` Feetech bus enters**(2.0 mm) | The only blank strip on the board that can accommodate plug-ins; the MH2 was moved to make way for it. |
| Right | `F1` → `D1` → `C6`/`C8` → `U4` → `C7` | The power chain goes all the way to the end, separated from the digital area |
| Central | `U3` Buffer + `D2` Clamp + `R6` Series resistance | Sandwiched between MCU and bus connector, the shortest transmission and reception path |
| Upper middle | `U1` master control,`U2` IMU and respective decoupling | |
| Left | `X1` / `R3` / `C9` clock bit | It has been changed to a real sticker, and it does not occupy a good position when placed in the corner. |
| Top | `J3` Debugging pin header | Insertion and extraction direction facing outward |

### Wiring

| item | value |
|---|---|
| Component | **29**(including new ones added in 09-07 `R7`, 09-08 new `J4`/`J5`) |
| Routing | **227 segments**(Top 197 / Bottom 30) |
| line width | Signal 0.25 mm mainly;**Bus Thru 0.76 mm** |
| Via | **31 pieces, φ0.6 / hole 0.3 mm** |
| Teardrop | 172 |
| Copper laying | **Bottom whole GND**, the top layer is not paved |

30 segments of traces on the bottom layer,**The ground plane is basically complete**- This is the return path for SPI and 1 Mbps half-duplex bus.
The GND pads on the top layer are drilled through holes nearby to reach the ground plane.

### Review results · 2026-09-08

In addition to Lichuang's own DRC, use another script button**Real pad shape**(Circle/Runway/Rectangle) Re-rasterization,
Independent review:

| Check items | Result |
|---|---|
| Lichuang DRC | **0 violation** |
| **Connector sequence** | **Four all pairs**: `J1`/`J2` = `GND`/`VDD_BUS`/`DXL_BUS`; `J4`/`J5` = `DXL_BUS`/`VDD_BUS`/`GND`(**reverse order**, see the foot sequence section below) |
| Network Connectivity | **All 23 networks are connected**(Grid connected domain + via/plug-in hole cross-layer, including bottom layer copper) |
| Minimum distance between different networks | **0.152 mm ＝ 5.98 mil**(Exact geometry, not raster). The lower limit of Jialichuang's double-sided panels is 0.127 mm, with a margin of 20% |
| Copper to the edge of the board | minimum **0.37 mm** |
| Hole to hole (between hole walls) | minimum **0.751 mm**,required ≥0.4 mm |
| Hole to edge of board | MH1 **1.31 mm** / MH2 **1.22 mm** |
| M2 gives way | There is only one MH1 relief circle within 2.5 mm. **GND** Via (1.81 mm) - screw pressed to ground or ground, harmless; MH2 nearest 4.59 mm |
| Via specifications | φ0.6 / hole 0.3 mm, in line with the lower limit of Jialichuang double-sided panels |
| Decoupling distance | `U1.4`→`C4` 2.27, `U2.8`→`C1` 2.00, `U2.5`→`C2` 2.01, `U3.8`→`C3` 1.96, `X1.1`→`C9` 2.39 mm, both <2.4 mm;`U4.3`→`C7` 2.94 mm.⚠️ `U4.2` 100nF on input side of LDO `C8` for **6.64 mm**(Loose, but 10µF transient `C6` at 4.29 mm and the LDO is linear without switching) |

**Current carrying calculation**: between four seats `VDD_BUS` Direct chain
`J1.2 → J2.2 → J5.2 → J4.2` **0.76 mm throughout**, ΔT=10K is about 2.0 A, ΔT=30K is about 3.2 A under 1 oz copper.
JST EH single contact rated 3 A,**Traces and connectors are basically of the same order of magnitude**, widening does not raise the upper limit of the entire link.
There is another 4.7 mm of 0.51 mm segment in `J1.2 → F1.1` this**Only feed myself**On the branch road of
The front is PPTC maintained at 200 mA, which is enough.

> **2026-09-08 Caught and repaired one area**:cloth `DXL_BUS` Go `J4`/`J5` When, there is a φ0.3 via hole
> fell `J2.3` Directly above the φ1.0 plug-in hole (hole center distance 0.001 mm). Lichuang DRC newspaper
> `Hole to Hole (DXL_BUS): J2_3 ↔ e75` ——Drilling is a mechanical process, and the same network is not allowed to overlap.
> `J2.3` It is a through hole, and the top and bottom are already connected. This via is purely redundant. After deletion, the connectivity remains unchanged and the DRC is reset to zero.

**Still not verified**: **No proofing, no actual product**. All of the above are checks at the geometric and rule level.
Cannot replace actual measurement.

### To-do

- Run once before placing an order**Device standardization**(Schematic DRC reported "component attributes do not match supplier number")
- Screen printing review: Whether the bit number presses the pad,`U1` kick / `D1` `D2` cathode / `J1` Is the kick mark complete?
- **Connector height**: `J1`/`J2`/`J3` It is JST EH / 2.54 pin header, the main body is about **8 mm**. If the trunk cavity
  It is indeed only 6.65 mm, it needs to be changed to horizontal type `S3B-EH-A`, the package and BOM must be changed accordingly - use the exported STEP in
  Just compare it in the assembly to make a conclusion.
  **`J4`/`J5` But don’t worry**: `B3B-PH-K-S` Ontology **6.0 mm**, fits into 6.65 mm inner cavity
- **Board end seat model to be confirmed**: Feetech specification only states that the line end is `AMP2.0-3P`, **The board end model is not given.**.
  This board is temporarily used `B3B-PH-K-S`(JST PH, 2.0 mm vertical). The pad array is a three-hole 2.0 mm pitch,
  Common with other 2.0 mm series,**When changing series in the future, only the package will be changed, the pads will not be moved, and the wiring will not be re-wired.**
- **Redirect production files before placing order** ——The device changes from 27 to 29, and the Gerber / BOM / patch coordinates on Lichuang must be retransmitted.

## I want you to focus on these few points

1. **`2OE` Always open this trade-off**(No. 1 above) - Echo vs RX floating, which one is worse?
2. **J1/J2 overcurrent and copper width**(Article 3) - Is 2 mm sufficient?
3. **HSI16 running 1 Mbps headroom**(Article 2) - Anyone with actual testing experience can tell me
4. **Are three lines of overvoltage defense enough?** —— 8.4 V bus + servo back electromotive force
5. **Connector**: See below "⚠️ The Feetech foot sequences vary by model and are reversed."`J4`/`J5` Two 2.0 mm seats
   Already installed on the schematic and PCB (2026-09-08), but**The exact series of plate end seats has not been compared with the real thing.**
   —— Feetech specifications only mention the wire end `AMP2.0-3P`, the board end model is to be confirmed by the manufacturer

## ⚠️ The foot sequence of Feetech is different according to the model, and it is reversed

**This is the most fatal aspect of this board. The two manufacturers' specifications are both correct - the two models are really opposite.**

| | Connector | Feet 1 | Feet 2 | Feet 3 |
|---|---|---|---|---|
| **`HD-1910-C001`**(selected by this repository) | **`AMP2.0-3P`**(2.0 mm) | **Signal/TTL** | Vcc | **GND** |
| `HL-2915-C002`(Another model, do not copy) | `AMP-3` | **GND** | Vcc | **Signal/TTL** |
| This board `J1`/`J2`(JST EH 2.5 mm, same as official HAT) | `B3B-EH-A` | GND | VDD_BUS | DXL_BUS |
| This board `J4`/`J5`(2.0 mm, counterpart to Feetech) | `B3B-PH-K-S` | **DXL_BUS** | VDD_BUS | **GND** |

The sequence of the four sockets has been read and rechecked from the PCB netlist, and all are correct (2026-09-08).
**The two spacings cannot be inserted into each other (2.0 vs 2.5 mm). Wrong insertion is physically eliminated, leaving only the possibility of "wrong drawing".**

Source: Feetech "HD-1910-C001 String Type Specification"**A/0, 2026-09-07** Page 3/7 Items 6-7;
Feetech's "HL-2915-C002 String Type Specification" A/0, 2026-02-27, page 4/8, items 6-7.
Both are specifications issued by the manufacturer to the customer for confirmation.**This repository does not reprint PDFs as a rule**, please ask Feetech if needed.

> This repository has only recorded `HL-2915` That line of work is recommended `HD-1910` As an alternative model,**It’s a trap**,
> 2026-09-08 Corrected by A/0 new specification.
>
> ⚠️ **`HL-2915-C002` It is a 9–14 V (typical 12 V) servo and cannot be connected to the 2S busbar (6.6–8.2 V) of this solution.**
> - It starts working at 9 V. It was an expedient measure to use it as a sample of "Fit Interface Conventions". Don't choose based on it.
>
> ⚠️ **The spacing doesn’t match either**: `AMP2.0` is 2.0 mm,`JST EH` is 2.5 mm,**Can’t penetrate the other party**.
> Fortunately, this is actually an insurance policy - it physically eliminates the possibility of incorrect insertion, leaving only the possibility of "wrong drawing".

## Confirmed/Unverified

**Confirmed (first-hand information)**

- **HD-1910-C001** Interface `1=Signal/TTL · 2=Vcc · 3=GND`, connector `AMP2.0-3P`, wire length 15±0.5 cm
  —— Feetech "HD-1910-C001 String Type Specification" A/0 (2026-09-07) Page 3/7 Items 6-7
- HD-1910-C001 Go **TTL three-pin bus**, **4–8.4 V**, stalled 9/12/15 kg·cm @4.8/6/7.4 V,
  Rated current **500/690/900 mA**, stall current **1.2/1.6/2.0 A**, static 20 mA, 12 bit magnetic encoding,
  Reduction ratio 1/320 - Same as page 2/7, 3/7 of the specification sheet
- **The motor comes with three electronic protections**(ibid. page 4/7 7-11):
  **Overcurrent**(>0.5 A for 2 s to turn off the output, the threshold and duration can be customized,**Factory default off**)·
  **Overvoltage**(>10 V or <4 V protection, range can be customized,**Factory default off**)·
  **Overheating**(>80 ℃ off torque output,**Factory default enabled**).
  **The first two items should be opened before installation.** —— Abnormality detection is done in the motor, the host does not need to poll
- Six complete feedback items: input voltage/load/operating current/operating speed/operating temperature/position (same as above 7-10).
  The official runtime is indeed in use:`present_current` Read along with the position every tick, voltage + temperature about once per second,
  and**Voltage is the only battery measurement method for the whole machine.**(`duck-control/src/{bus,model}.rs`)
- The factory default operating mode is**Mode 4 "Pure position PD (Sim2Real)"**, facing the implementation of reinforcement learning (ibid. 7-12)
- Packet format,`Length = N+2`, verification algorithm, synchronous reading `0x82` —— Feetech official "Servo SCS Communication Protocol"
- Packet format,`Length = N+2`, verification algorithm, synchronous reading `0x82` —— Feetech official "Servo SCS Communication Protocol"
- STM32G031 no HSE pin, HSI16 accuracy,`100 nF + 4.7 µF` Decoupling requirements - ST DS12992 Rev 3
- Schematic connectivity - script has been used to check network by network, no floating pins, no short circuits, no double-named networks

**Not verified**

- **The entire board has not been proofed.**, no physical object
- Plate frame 45 × 22 mm with M2 hole X 34 mm spacing is from the print `banana_pcb_locker` Reverse, unofficial size
- MCU model is the selection suggestion of this repository.**Not reverse income** ——What MCU is used for the official board? It cannot be restored.

---

## Review record

### 2026-09-16 · Eight external review points + self-examination found that the X1 enable pin was not connected

The board has been produced at Lichuang. These are considered "what to check when the first board comes back."

| Review comments | Conclusion | Basis |
|---|---|---|
| ① It is wrong to connect X1 to PC14/OSC32_IN, PC14 is just the LSE pin | **Not accepted, the reviewer is wrong** | DS12992 Rev 3 Table 12 (p.36): The additional functions of TSSOP20 pin 2 are `OSC32_IN, OSC_IN`, both; p.60: In HSE bypass mode, the oscillator is turned off, and the input pin receives the external clock at the normal GPIO level. The small package does not lead to PF0/PF1, and the HSE external clock input is arranged on pin 2. The passive crystal oscillator cannot be connected (missing OSC_OUT). This directory always says |
| ② OCS_Aux / SDO_Aux of U2 is left floating and is missing. | **Not adopted**, document wording is consistent | DS13510 p.10 / p.48: Both pins are "connected to Vdd_IO or left floating", and the default is internal pull-up (PIN_CTRL.OIS_PU_DIS = 0). Leaving it floating is manual standard practice. v2 can leave 0 Ω bit |
| ③ 2OE is always on and has an echo. It is recommended to turn off reception when sending by default. | The hardware supports two types, the firmware decides | September 7th `2OE` Change to `RX_EN` The network is connected to PB7, see the record below |
| ④ Logical branch protection is not equal to overall machine overvoltage protection | Agree, that’s what it was written | TVS tube spikes, PPTC slow, LDO only protects logical branches, see "Review against official HAT" |
| ⑤ J1/J2 shoot-through current is system level limit | Agree, stated | This board is used as a chain tail, EH seat 3 A |
| ⑥ J4/J5 board terminals have not been physically verified | **Agreed, this should be done before the first board.** | Feetech only confirms the line end AMP2.0-3P,`B3B-PH-K-S` Can it be inserted, lock direction, foot sequence, buy a few seats and test the servo cable. |
| ⑦ Layout suggestions (IMU in the center, LDO far away, test points, J3 plus NRST) | v2 adopted | — |
| ⑧ 8 items in the first board verification list | Accept, for acceptance | Bus high resistance during reset, 1 Mbps transceiver 00/FF/55/AA, 30 000 communication statistics CRC/timeout/overrun, IMU bias with temperature, pin-by-pin polarity measurement, PC14 is not driven when X1 is not installed |

**Self-examination (2026-09-16)**: Check the vector segments of the schematic PDF pin by pin. There are only four pins that should be empty without wiring: U1.3 (PC15), U1.20 (PB3–PB6), U2.10 (OCS_Aux), and U2.11 (SDO_Aux). X1 1st pin `Tri-state` The 3.3 V normal enable is connected (the small red circle on the symbol is the pin 1 mark of EasyEDA, not unconnected). "Pin 3 (PC15)" written in the wiring table can be used as `OSC_EN`’**Not drawn into the picture**: PC15 is empty, X1 cannot be turned off. If the first board requires the MCU to control the crystal oscillator, connect a wire to PC15 → X1.1 and remove the 3.3 V wire, or use HSI16 without attaching X1.

### 2026-09-17 · First board arrival actual measurement

- 5 boards arrived, powered on **3.3 V output normal**(F1 → D1 → U4, this chain is fine).
- **J4/J5(`B3B-PH-K-S`) The outer casing does not match the Feetech cable plug.**: The spacing of 2.0 mm is correct. The shape of the plug cannot fit into the shell of the PH socket. The review point ⑥ is right. The first plate cuts off the shell of the seat, leaving only the pin, which can be inserted and used.**v2 seat change**: Get the actual Feetech cable (ask for the model of the Feetech board end socket, or buy several 2.0 mm 3P horizontal sockets for trial plugging).
- The X1 clock, NRST, IMU power supply, and SWD on/off have not yet been measured; what the firmware should do and all the requirements of the main control are [`software/feetech-adaptation-architecture.md` §4](../../software/feetech-adaptation-architecture.md#4-small-board-firmware-option-a--imu_to_dxl).

### 2026-09-22 · The firmware is running (ST-LINK/V2)

- Firmware in [`firmware/`](firmware/)(Basic work written by a classmate, PR #32; starting from 0.2.0, it is Feetech protocol). ST-LINK/V2 has been programmed and read back through pins 1/2/3/6 of J3 and passed the verification. IMU actual measurement: WHO_AM_I=0x70, about 121 Hz, acceleration synthesis at rest 1.007 g, error count 0.
- **G0 empty chip pit**: The software is reset after the first burning, the program does not run, and stops at ST. The built-in Bootloader (PC=0x1FFF...)—— `FLASH_ACR.EMPTY` Only updated on power-up.**Power off and restart once**Just fine. Pressing the reset button (NRST) without rechecking will not solve this.
- **v2 needs to be added**(missing during first board debugging):
  - **Reset Button + NRST to J3**: Do it together with the review item ⑦. When the program runs out of time and the SWD fails to connect, you can press and hold reset and reconnect (under-reset) to save the brick. It is also convenient for the firmware to run again.
  - **Running indicator light**:Receive **U1.20**(PB3–PB6, the only fully idle GPIOs now) + current limiting resistors. Firmware adds heartbeat: normal flashing slowly, IMU error flashing fast, you can see at a glance whether the board is running without connecting to a debugger.

### 2026-09-07 · Three layout/selection suggestions (neither adopted, write down the reasons)

The reviewer looked at the drawings and mentioned three things: 0402 replacement of resistance and capacitance, placing the IMU at the center of the board, and keeping the LDO away from the IMU. The data was measured one by one.
**The conclusion is to maintain the status quo**, but the reasons for each are worth writing down - especially the second and third ones actually point to the same thing.

**① Replace resistance and capacitance 0402 - If not, the reason is not "can it be hand-soldered?"**

The other party added, "Don't bother yourself with welding, just put a bandage on it and save your worries." This suggestion itself is correct, but should it be changed? 0402
The criterion is not here: the first sentence of the record in this directory 2026-09-06 reads "**The reason is not 0402 Hand welding is not possible**’
—— There is LGA-14 LSM6DSV16X on the board (bottom pad 3×2.5 mm), which must have hot air.

The real reason is**Repair during commissioning period**: `R6` The series resistance should be tested from 150 Ω to 33 Ω, the pull-up may need to be removed, and the decoupling may need to be supplemented.
**A board that has not been verified in the first version must be revised several times.**, this will not change because of finding Lichuang patches - the patch factory is only responsible for
For the first time, I still had to use the soldering iron myself.

Price: 16 resistors and capacitors for 0402 provinces **12.5 mm², 1.3% of board area**, and this board**Only 36% used
area of**, there is no shortage of space at all. The 10k/100nF of 0402 is also a basic library in Lichuang, and the material cost saving is true for both sides.
Does not constitute a reason.

**② IMU is placed in the center of the board · ③ LDO is far away from the IMU - the directions are correct, but the magnitude is different**

First measure:

```
Heart of the board (22.5, 11.0) = two M2 The midpoint of the hole (this is how it was originally designed))
U2 (IMU)  Off center 7.47 mm, Connect the two screws 3.00 mm
U3 (Buffer) Off center 0.41 mm      ← The most recent position is occupied by the logic chip
U2 ↔ U4 (LDO) Center distance 6.37 mm
```

**Magnitude of heat**: Total on-board current approx. 5–10 mA (G031 approx. 3 mA + LSM6DSV16X approx. 0.65 mA + buffer approx. 1 mA
+ pull-up), LDO voltage drop 8.4 − 3.3 = 5.1 V → **Dissipates approximately 51 mW**(Fully charged is the worst). SOT-89 on small copper foil
θJA approximately 100–160 °C/W → junction temperature rise **5–7 °C**; 6.4 mm apart, with a whole piece of bottom ground copper in the middle to dissipate heat and transmit it to the IMU
at**Temperature difference approx. 1–3 °C**. LSM6DSV16X gyro zero bias temperature drift is about 0.05 °/s/°C → **Approximately 0.1 °/s offset**.
When walking, the gyro is on the order of tens of °/s, and the 15 servos in the trunk draw ampere-level current, and the heat source is two or three orders of magnitude larger than 51 mW.
**The direction is right, but it is not the dominant term.**

**What’s really worth moving is the other side of Article ②**: The center of the board is exactly the midpoint of the two screws, and is the least likely to deform in the entire board.
And the one sitting there now doesn’t care about the position. `U3`. put `U2`/`U3` Swapping can kill three birds with one stone——
The IMU is 7.47 → 0.4 mm away from the plate center and 6.37 → away from the LDO. **11.3 mm**(double).

**Why didn’t it move this time?**: The board has DRC 0 violations and all are cleared; swapping means rearrangement + redistribution of the middle area
SPI×4, 2 interrupts, buffered DE/TX/RX/DXL_DATA. According to the above magnitude estimation, the income is "more stable" rather than
"Fixing known issues".**Leave it to the actual measurement data after proofing before making a decision.** ——If the measured gyro zero bias drifts significantly with the LDO load,
Or the vibration and noise are too loud, change v2 together.

**A more important reminder**:IMU is on**In the robot**The position and orientation are determined by the training model and are biased compared to the one on the board.
7 mm is much more important. That depends on how the board is installed into the torso. It has been verified and recorded in
[`docs/hardware-teardown.md`](../../docs/hardware-teardown.md): `trunk = [+raw_z, +raw_y, −raw_x]`,
+90° around Y axis. Moving the board position does not affect this.

### 2026-09-07 · Give `2OE` Leave a control line (R7 + RX_EN)

Someone suggested reserving a line from "the EN pin" to the MCU. refers to `U3.7 (2OE)` ——Receive buffer output enable,
Previously hard-wired +3V3, receiving normally open.**Accepted.**

**Change**

| | |
|---|---|
| Disconnect | `U3.7 (2OE)` with `+3V3` direct connection |
| New | **R7 = 10 kΩ 0603**(`C25804`, the same material as R1/R2/R4/R5, no new material number is added) |
| New Network | **`RX_EN` = `U1.1 (PB7/PB8)` · `U3.7 (2OE)` · `R7.1`** |
| Reserved | `R7.2 → +3V3`(pull up) |

**Why choose U1.1**: The idle pins of U1 are pin 1 (PB7/PB8), pin 3 (PC15), and pin 20 (PB3/PB4/PB5/PB6).
Pin 3 is PC15, which is shared with LSE on G0 and has limited driving capability; pin 20 is combined with four ports for the most flexibility, so keep it.
Pin 1 is an ordinary GPIO and is connected to `DE`/`MCU_TX`/`MCU_RX` Both in the lower row, taking the same aisle.

**The default behavior is completely unchanged** —— During MCU reset, PB7 is high impedance, R7 is `2OE` Pull high, the receive buffer is still open.
The firmware does not write a single line, it is exactly the same as before the change. This is**Reserved**: When you want to eliminate the echo during sending, configure PB7 as push-pull.
Just pull the output low and open it at the same time `MCU_RX` Internal pull-up of the foot to avoid `2Y` RX floats when high impedance ——
This is exactly what was denied before`2OE` The concern about connecting to the "DE" solution can be solved by using independent GPIO + internal pull-up.

**Review after modification**: Component 26→27, Network 23→24,`RX_EN` = 3 feet,`+3V3` inside `U3.7` Moved out,
`R7.2` Top. Lichuang DRC **0 violation**, the minimum distance between different networks **0.160 mm**(changed from 0.153),
The remaining items are consistent with the first review on 2026-09-07.

**Correction by the way**:This directory `imu_to_dxl-wiring.md` The list of "hanging feet" previously listed feet 2, 16, and 17 by mistake.
(They are connected respectively `OSC_IN`, `UART_TX`, `UART_RX`), changed. Now only 3 feet and 20 feet are really free.

### 2026-09-07 · Three questions about the U3 buffer (two are not adopted, one is changed)

The reviewer checked the SN74LVC2G241 manual and made three points about the connection of U3. Checked one by one - the netlist is from
What is currently read in the PCB (the PCB network is derived from the schematic diagram, which is equivalent to the schematic diagram connection):

```
U3 feet 1  1OE#  → DE          feet 5  2A   → DXL_DATA
U3 feet 2  1A    → MCU_TX      feet 6  1Y   → DXL_DATA
U3 feet 3  2Y    → MCU_RX      feet 7  2OE  → 3.3V
U3 feet 4  GND   → GND         feet 8  VCC  → 3.3V

DXL_DATA  4 feet: R5.2 R6.1 U3.5 U3.6     ← Not included U3.7
DE        3 feet: R4.2 U1.8 U3.1
MCU_TX    2 feet: U1.9 U3.2
MCU_RX    2 feet: U1.10 U3.3
```

**① "A is input and Y is output, so pin 3 should be connected to DXL_DATA and pin 5 should be connected to MCU_RX" - The premise is correct, but the conclusion is wrong**

The original text of the manual is correct: the device is two independently enabled 1-bit line drivers, and the data direction is always **A → Y**.
But it would be wrong to change the line based on this:

- `MCU_RX` Yes**To be buffer driven**Network (sent into the receiving pin of MCU), must fall on**Output pin Y**
  → Now on foot 3 (2Y)✅
- `DXL_DATA` Yes**To be read in**Network (sent by the servo on the bus) must be in**Input pin A**
  → Now at foot 5 (2A)✅

After swapping as recommended, channel 2 becomes `MCU_RX(2A) → DXL_DATA(2Y)`, equal to the receiving pin of the slave MCU
Send data to the bus - RX is an input pin and does not output level; and `1Y` with `2Y` Will drive simultaneously
`DXL_DATA`, two drives fighting directly.

The current division of labor is standard half-duplex connection:**Channel 1 = Send**(`MCU_TX → Bus`, controlled by DE),
**Channel 2 = Close**(`Bus → MCU_RX`, normally open).**Not accepted.**

**② "2OE should have a pull-up resistor in series, otherwise the pull-up is too strong" - This is not true electrically, but the drawing method needs to be changed.**

`2OE` It is a CMOS logic input. The input current level is ±1 µA. Directly connecting to VCC is the standard usage in the manual.
The series resistor has no gain, but introduces interference coupling to the high-impedance input.

The worry about "pull-up is too strong" only occurs when the node is**Data cable**is true only when - it is not:
`DXL_DATA` The network has only 4 pins (`R5.2` `R6.1` `U3.5` `U3.6`), **Not included `U3.7`**.
Bus pull-up is `R5 = 10 kΩ`, the value is also appropriate.

**But this reminder has value**: This misunderstanding occurs because the "3.3V symbol of 2OE" in the picture happens to be on
`DXL_DATA` Directly above the node, it looks like it is connected visually.**Already listed as an item to be modified: move the 3.3V symbol,
Trace bypass**, to eliminate ambiguity. It's a matter of drawing method and the electrical connection is not changed.

**③ "If you want it to be conductive by default, 1OE# should be connected to low level" - The default of not conductive is intentional and should not be adopted.**

`1OE#` Low active,`R4` put it**Pull up to high**, means channel 1 (`MCU_TX → Bus`)
**Off by default**. This is intentional:

- From power on to before the firmware starts running, and during MCU crash/reset, this board**Bus must not be driven**.
  The bus is shared by 15 servos. Once it is pinned, the entire link communication will be lost.
- If the `1OE#` Always connected to low,`MCU_TX` It will keep pouring into the bus, and the idle high level will pull the bus to death.
  The servo can never return the packet - half duplex is not established.

When sending, the MCU `DE` pull**Low**. STM32's USART hardware Driver Enable supports this polarity.
`CR3.DEP = 1` It’s done in one bit, no need to add an inverter outside.

> This is in the same direction as 2026-09-06 Article ① (community feedback requires DE pull-up) ——
> The purpose of adding R4 that time is to ensure that "the bus is not driven by default", and the reverse cannot be done here.

**To-do**:Schematic diagram top `U3.7` Move the 3.3V symbol away to avoid contact with `DXL_DATA` Nodes are visually connected.

### 2026-09-06 · Community feedback (three items, two items have been changed)

**① The DE foot needs to be pulled up - changed, this is a missing item**

`U3.1 (1OE#)` It is low level to enable transmission. MCU’s **PA1 is high resistance**, this foot is floating;
**If it floats to low level, the sending buffer will be opened, and the board will flood the bus with data and collide with all 15 servos.**

Added **R4 10 kΩ, DE → 3.3 V**.

Previously in `SPI_CS` The same principle applies to adding R1 and pulling up.**But not generalized to DE**, it is an omission.

**② Two `DXL_DATA` Connect together and pull up - changed**

Electrically it is the same network (`U3.5 2A` / `U3.6 1Y` / `J1.3` / `J2.3`),
But the picture is drawn as two short lines with labels respectively.**Looks like it’s not connected**, the drawing method is not intuitive enough. Changed to connecting nodes explicitly.

Pull-up is also correct: when the bus is idle and no one is driving it,`2A` There will be penetration current when this CMOS input is left floating.
The UART may also use noise as a start bit - the board should define the idle level itself and should not rely on the host.
Added **R5 10 kΩ, DXL_DATA → 3.3 V**.

**③ Only one 3P connector is left - not adopted, the reason is shown in item 3 above**

This suggestion is valid when this board is determined to be a leaf node; but if this board is the first node of the chain, it must have two seats.
The official topology cannot be confirmed. Keep two and rely on the copper width to solve the overcurrent problem.

Review after modification:`DE` From 2 feet to 3 feet,`DXL_DATA` From 4 feet to 5 feet,
There are no floating pins, no short circuits, and no duplicate-named networks in the entire image.

### 2026-09-06 · Review against the official HAT (two additional protections added)

put [`pollen-robotics/elec_RPI_Robot_HAT`](https://github.com/pollen-robotics/elec_RPI_Robot_HAT)
of `dynamixel.kicad_sch` Read it device by device and compare it with this board.

**TTL half-duplex circuit for HAT**

```
                        ┌── R31 10k ── +3V3
   IO_15 (RX) ◄── U6 ───┘                    ┌── R32 10k ── +3V3
              (1G125, OE# Low active)             │
                        ▲                     ▼
   IO_14 (TX) ──┬── U7 ──────────────────────► ● ── R33 150R ──┬── TH1 100R ── J13.3 / J14.3
                │  (1G126, OE Highly effective)                       D4 5V1
                └── R27 10k ── Q1 (PNP) ── Dynamixel_dir        ⏚
```

**Item-by-item comparison**

| | Official HAT | This board | |
|---|---|---|---|
| Transceiver buffer | 1G125 + 1G126 two | SN74LVC2G241 one | Same logic |
| Direction control | Automatically derived from TX (Q1 + RC) | **USART2 Hardware DE** | This board is better, see below |
| Bus pull-up | R32 10 kΩ | R5 10 kΩ | consistent |
| **Data line resistance** | R33 150 Ω + TH1 100 Ω | ❌ None → **R6 150 Ω compensated** | |
| **Data line clamp** | D4 5V1 | ❌ None → **D2 5V1 has been added (same material number `C151348`)** | |
| Power protection | None (`+BATT` Straight-through connector) | F1 PPTC + D1 TVS | This board is better |

**Directional Control Why This Board Is Better**: HAT derives direction from TX and returns to receiving state by RC timing.
**Release too early will truncate the last stop bit.**- This is a common problem with TX derived schemes.
For this board `USART2` Hardware DE,`DEAT`/`DEDT` Can be fine-tuned according to 1/16 bit, this problem does not exist.

**Data line topology after completion**(Isomorphic to HAT):

```
U3.6 (1Y) ──┬─ DXL_DATA ─┬── R5 10k → 3.3V
U3.5 (2A) ──┘            │
                         └── R6 150Ω ──┬── DXL_BUS ── J1.3 / J2.3
                                       │
                                    D2 5V1
                                       ⏚
```

Pull-up stays**Buffer side**(R5 before R6), consistent with the position of R32 of HAT——
In this way, even if the bus is not plugged in,`2A` This CMOS input also has a certain level.

This board only connects 150 Ω (HAT is 250 Ω), because the HAT side already has 250 Ω,
Too many strings on the bus will slow down the edges.

Review:`DXL_DATA`(buffer side) 4 feet,`DXL_BUS`(Connector side) 4 pins,
There are no floating pins, no short circuits, and no duplicate-named networks in the entire image.

**Incidentally correct a previous error in this document**:HAT's `TH1 100R Thermal`string in**Data cable**Up,
Not on the power cord.`+BATT` The 2nd pin to J13/J14 is**Thick line straight through, unlimited flow**.

### 2026-09-06 · Unified change of resistance and capacitance packaging 0603

All 0402 resistance and capacitance changed to **0603**, D2 changed from SOD-323 to **SOD-123**.

The reason is not "0402 cannot be hand soldered" - it is on the board **LSM6DSV16X for LGA-14**(bottom pad 3 × 2.5 mm),
It is necessary to use hot air or reflow, and it is not difficult with that set of tools 0402.

**The real reason is repair during commissioning period**: The series resistance should be tested from 150 Ω to 33 Ω, and a certain pull-up should be removed.
The decoupling needs to be replaced - these can be done in a few seconds with a soldering iron on 0603, but on 0402 you need to apply hot air again.
For a board that has not been proofed and verified, the first version must be revised several times.

It’s a small price to pay: 11 more devices occupy about 16 mm², less than 2% of the 45 × 22 mm board area.
And these values 0603**It’s all in the Lichuang basic library**(10 kΩ `C25804` · 150 Ω `C22808` ·
33 Ω `C23140` · 100 nF `C14663`), which saves loading fees compared to the original 0402 expansion library.

> C6 (10 µF/25 V) remains 0805; C5 (4.7 µF), C7 (10 µF) are originally 0603.

Playback at the same coordinates and angles when changing packages, actual measurement**The pin coordinates remain unchanged and the connection is not broken.**.
A pitfall:`SOD-123` The symbol pin order is the same as `SOD-323` On the contrary, replace **D2 polarity reversed**
(The cathode runs to the ground side, normal operation will clamp the bus to 0.7 V), checked and corrected according to the pin name.
`create()` of `rotation` The parameters have opposite signs in this API - passing 90 results in 270.
