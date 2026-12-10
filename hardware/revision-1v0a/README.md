# New version of hardware (2026-10)

The three boards are all Jialichuang EDA professional version projects (`.eprj2`, schematic and PCB are in the same file). One board and one folder:

| Folder | What is | Status (2026-10-20) |
|---|---|---|
| [`imu_to_dxl_1V0A/`](imu_to_dxl_1V0A/) | Bus IMU board v2. The old version and firmware are in [`../imu_to_dxl/`](../imu_to_dxl/) | The wiring is completed, and only 12 mounting holes are left in the DRC (which does not affect the board making); actual measurement has not yet arrived. |
| [`wire_hub_1V0A/`](wire_hub_1V0A/) | Servo bus HUB: battery incoming line + bus branch line | No proofing yet; CN1 height needs to be changed |
| [`POGO_PIN_1V0A/`](POGO_PIN_1V0A/) | Connecting the battery board: two banana holders + soldering wire tray | The holes, pads, and traces have all been modified according to the reference board; no proofing has been done yet. |

In each folder:

- `<Board name>.eprj2`: Engineering
- `<Board name>-PCB.step`：The whole board is 3D, giving the mechanical structure
- `<Board name>-Schematic.pdf`: Currently only the IMU board has

The Gerber, BOM, and wiring tables are not out yet, but the old version will look like it. [`../imu_to_dxl/`](../imu_to_dxl/).

## imu_to_dxl_1V0A: bus IMU board v2

The function is the same as the old version: LSM6DSV16X is hung on STM32G031. The MCU regards itself as a slave on the bus and uses the same single-wire half-duplex bus as the servo. See protocol and firmware [`../imu_to_dxl/`](../imu_to_dxl/). The circuit is the same as the old version, with the layout re-arranged and the connectors changed.

| bit number | Model | Function |
|---|---|---|
| U1 | STM32G031F8P6 | Master control |
| U2 | LSM6DSV16XTR | IMU |
| U3 | SN74LVC2G241DCUR | Half-duplex bus transceiver |
| U4 | HT7533-1 | 3.3 V LDO |
| F1 / D1 | MF-NSMF020X-2 / SMF12A | Resettable Fuse / TVS |
| D2 | BZT52C5V1 | Bus data line 5.1 V clamp |
| R6 | 0 Ω(C21189) | Bus series resistance, the first board is 150 Ω |
| J1 | A2007WR-3P | Servo bus, 2.0 mm 3P elbow plug. 1 = DXL_BUS, 2 = VDD_BUS, 3 = GND |
| J2 | BM03B-ACHSS-GAN-ETF | 1.2 mm ACH 3P horizontal patch. 1 = GND, 2 = VDD_BUS, 3 = DXL_BUS |
| J3 | PZ254V-11-06P | 2.54 mm 6P debug port: 1 = GND, 2 = SWDCLK, 3 = SWDIO, 4 = UART_RX, 5 = UART_TX, 6 = 3.3V |

There are also 0402/0603 resistors and capacitors, a total of 24 components.

Compared with the old version:

- Old version of servo base `B3B-PH-K-S` The plug of the Feetech cable cannot be inserted (recorded in the old version of README), this version is replaced with A2007WR-3P
- The external crystal oscillator X1 is removed (the firmware originally uses the internal HSI16), and the firmware 0.2.0 can be burned without modification.
- R6 is changed from 150 Ω to 0 Ω: Each servo on the bus has a pull-up, and when connected together, the series resistor will raise the low level. When the goods arrive, first measure the low level of the bus when returning the package.
- U2 has rotated 180° and the shape of the board has changed. After installing the duck, the mapping of the IMU axis needs to be reset. The original posture of the firmware output chip does not rotate, so only the installation rotation of the host computer is changed, and the three postures are left for acceptance.
- v2 recorded in the old version of README is in the to-do list.**The reset button and running indicator light are not available in this version.**
- J3 does not have a 3D model in the PCB, and this pin header is missing in the exported STEP.

## wire_hub_1V0A：Bus HUB

No active components, only connectors. All connectors are only go `Battery`, `DXL_BUS`, `GND` Three networks.

| bit number | Model | Specifications |
|---|---|---|
| J1 | HC-1.2-3PWT | 1.2 mm 3P horizontal patch (Pico-EZmate compatible), 1.5 A |
| J2 | BM03B-ACHSS-GAN-ETF | 1.2 mm ACH 3P horizontal patch, 2 A |
| J3, J4 | A2007WR-3P | 2.0 mm 3P elbow, 4 A |
| J5, J6 | A2007WV-3P | 2.0 mm 3P direct plug, 4 A |
| CN1 | DB125-2.54-2P-GN-S | Battery entry, green screw terminal, 7 A,**Board height 8.4 mm** |

The pin sequence matches the IMU board: J1, J2 of the HUB and J2 of the IMU board are all 1 = GND, 2 = power supply, 3 = DXL_BUS, and are directly connected with the same direction line; J3–J6 of the HUB and IMU board J1 are all 1 = DXL_BUS, 2 = power supply, 3 = GND.

To-do:

- CN1 is too high and interferes with the structure. Only things about 5 mm high can be placed at that position. Candidates: 4 mm pitch SMD press terminals (WAGO 2060 type, 4.5 mm high), or direct soldering without terminals

## POGO_PIN_1V0A: Connect to the battery board

The shape and hole photo reference board banana_pcb (KiCad project, only Gerber) were modified. Board 39.19 × 6.79 mm.

| Location | Network | Dimensions |
|---|---|---|
| U2 (left) | GND | Banana mount hole Ø1.7 mm metallization, pad Ø3.2 mm |
| U1 (right) | Battery | Same as above, the center distance between the two holes is 33.8 mm |
| The two middle pads | Left GND, right Battery | Top surface mount pad 2.4 × 4.4 mm, pitch 4.0 mm, no holes, for wire bonding |

The positions of the two solder pads are also based on the reference board: the GND pad is 10.98 mm away from the left hole, and the Battery pad is 14.98 mm away from the left hole, both of which are 0.59 mm lower than the connection between the two holes. The 4.0 mm pitch is just right and a 4 mm pitch press terminal can be directly attached.

The project name is POGO_PIN, but there are no spring pins on the board, just solder pads.
