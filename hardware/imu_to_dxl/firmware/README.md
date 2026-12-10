# imu_to_dxl firmware 0.2.0

Used for teammates’ homemade **STM32G031F8P6 + LSM6DSV16X** Board. The hardware baseline is
`fanhao375/microduck-replica` of `a1f4979c425bd9228622be89f2bfa4d1de7fbde3`
(2026-09-08, including J4/J5 and RX_EN). 2026-09-20 The first real board startup has been completed: J-Link SWD connection,
Firmware burning read back verification, Keil stops at `main`, 64MHz clock and IMU sampling verified.
The IMU identification during short test is `0x70`, ready=1, SPI/FIFO error is 0; the external bus and servo have not been tested yet.

**0.2.0 (2026-09-22) Change the bus protocol to Feetech SCS/STS**, press item by item[Bus protocol](../bus-protocol.md)Implementation: ID 200, 15-byte block at address 56, sync_read queued. IMU, board level and Keil engineering are unchanged. Host testing on the computer and acceptance of the "simulated bus on real protocol code" (`Tests/bus_sim_test.py`, use [`tools/imu200`](../../../tools/imu200) of `check` All criteria) passed; it has been burned into the original development board, and the IMU works as usual.**The real bus and servo have not been tested yet.**
The boundary between build, desktop testing and first board verification [VALIDATION.md](VALIDATION.md).

This directory is placed together with the schematic diagram and PCB, providing source code, Keil project and the only reserved pre-compiled product
[`Build/imu_to_dxl.hex`](Build/imu_to_dxl.hex). Serial debugging station [`tools/servo-web`](../../../tools/servo-web)The servo joint angle and IMU trunk posture can be superimposed on the same web page. Three reading methods:`--imu-bus`(Servo bus, the same sync_read as the main control),`--imu-swd`(ST-Link / DAPLink), `--imu-jlink`(J-Link).

SWD/J-Link observer decoded from HEX `0x08000000` Starting **10,724 bytes** Flash image, check SHA-256
`66bc7c532f5a1ad87e3dfff71a4b51f8c4f20840a8f62436874fa5b7c665938e`, and verify the on-board image.
Only this baseline can use the audited RAM layout:`sample=0x2000006C`(60 bytes),
`tick=0x20000A34`(4 bytes), checked against MAP 0.2.0. There is no need to recompile if you only use the posture webpage; you need to re-review after changing the firmware.
The Flash check value and the address and size of these two symbols cannot be used to read the new program using the old address.

Source code breakpoint debugging needs to be rebuilt in your own environment `.axf`;Build still generates `.map`, `.bin` For review during development,
These documents and test products are provided by `.gitignore` Exclude, do not submit to the repository.

Data flow: LSM6DSV16X → SPI1 → STM32 → USART2 + external buffer → single-wire half-duplex bus → Linux master.
Implementation**Feetech SCS/STS protocol, ID 200, 1Mbps**, pretending to be a servo on the servo bus (0.1.0 is Dynamixel Protocol 2.0).
The code does not drive the servo movement, does not write MCU Option Bytes, and does not write firmware configuration to Flash.

**True bus acceptance**: Connect the half-duplex adapter (URT-2) and run `python tools/imu200/imu200.py check --port COMx`, 13 criteria are written according to the main control source code, and only after passing them can the whole machine be installed. Electrical checks (DE release, levels, T_resp measured) still require a logic analyzer.

## 1. Start directly

### Keil

1. When using J-Link, turn on `MDK-ARM/imu_to_dxl_jlink.uvprojx`.
2. Select the legally installed Arm Compiler 6 in your own Keil (verified 6.24 and 6.22; MDK 5.24 and other old versions with 6.7 cannot be compiled, CMSIS 6 header file requirements ≥ 6.10, will report `cmsis_clang.h` not found) and `STM32G031F8Px` Device package.
3. Press **F7** compile;`Build/imu_to_dxl.hex` For burning files,`.axf` Used for source code breakpoint debugging.
4. Select your own J-Link in Debug → Settings, check SWD, STM32G0xx 64KB Flash algorithm and Run to main.
   `JLinkSettings.JLinkScript` Set transmission speed to **100kHz**;Keep this file.
   The first board has experienced data transmission failure when downloading at 4MHz. It is recommended to use the verified 100kHz for the first connection.
5. Press **Ctrl+F5** Enter debugging and stop at `main`; **F10** Single step skip,**F11** Single step entry,**F5** Running.
   Pausing changes sampling and bus timing, running at full speed during continuous communication testing.

original `MDK-ARM/imu_to_dxl.uvprojx` The ST-LINK configuration is retained. When replacing J-Link, go to Debug → Settings
Reselect probe.

### VS Code

Use VS Code to open this folder to edit the source code, and execute the following build command in the integrated terminal.
This route uses VS Code editing, Keil compilation and hardware debugging; there is no need to install CubeMX, CubeIDE or GCC to build.
The source code comes with the necessary CMSIS header files and ST IMU driver. There is no need to download dependencies online for the first build.

You can also execute it in the PowerShell terminal in this directory:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\Tools\build.ps1
```

Compiler default path `E:\Keil_v5\ARM\ARMCLANG` Example only. For other computers `-ToolchainRoot` Specifies a legally installed Arm Compiler.
The temporary directory for building is located in this project `Build` Down; the authorization cache of the operating system and existing tools is still managed by each software.
Build will replace `Build` Precompiled firmware in; to maintain the verified baseline of the web page, please retain the original product first.

## 2. Project content

| File | Content |
|---|---|
| `Core/Inc/board_config.h` | Centralized board level switches, clocks, baud rates, SPI rates |
| `Core/Src/board.c` | Clock, GPIO, SPI, USART, SWD reserved, millisecond/microsecond time base, watchdog |
| `Core/Src/imu.c` | Identity check, initialization readback, FIFO, raw accelerometer/gyro, SFLP, fault retry |
| `Core/Src/protocol.c` | Feetech SCS/STS slave: frame analysis (resynchronization according to checksum), response to each command, sync_read queuing, response timing |
| `Core/Src/control_table.c` | 15-byte block at address 56, status bits, diagnostic register |
| `Core/Src/main.c` | Main loop scheduling, serial port commands and status logs |
| `Drivers/` | Fixed version of ST/CMSIS source code and license |
| `MDK-ARM/` | Keil Project, Link Layout, and J-Link Low-Speed Connection Scripts |
| `Tests/` | Protocols, simulated sensors, and register tests that can be run without a board;`bus_sim_test.py` Compile the true protocol code into a DLL and hang it on the analog bus for acceptance. |

No dynamic memory, no RTOS, no HAL dependencies. The board-level code uses ST's official CMSIS register definition; the sensor uses the official platform-independent driver.
STM32's external bus reception uses an interrupt ring queue to save the reception time for each byte; protocol, sampling and log formatting run in the main loop.
A separate interrupt queue is used for log sending, which does not block bus reception.

## 3. Default hardware configuration

| Function | Chip Pin/Configuration |
|---|---|
| MCU | STM32G031F8P6, TSSOP20, 64KB Flash / 8KB RAM |
| System clock | HSI16 → PLL, M=1, N=8, R=2, 64MHz, Flash 2 wait states |
| External clock option | `BOARD_USE_HSE_BYPASS=1`, X1 16MHz active clock is connected to package pin 2; if startup fails, return to the HSI route and record the status |
| IMU SPI | SPI1 mode3, 8bit, software CS; 2MHz at 64MHz; PA4=CS, PA5=SCK, PA6=MISO, PA7=MOSI |
| IMU INT | The first version of polling FIFO, the PA0/package pin 15 interrupt signal is not used for the time being. |
| Bus serial port | USART2, PA2=TX, PA3=RX, AF1, 1Mbps, 8N1; USART single-pin HDSEL is not enabled |
| Bus DE | PA1 → U3.1 `1OE#`, **Low active**;GPIO control, released after USART TC |
| Bus RX_EN | PB7 → U3.7 `2OE`, **Highly effective**; turn off during transmission, PA3 pull-up; same package pin PB8 maintains analog input |
| Debug serial port | USART1, PA9/PA10 are remapped to package pins 16/17, 115200, 8N1 via SYSCFG;`BOARD_LOG_UART_SWAP=0` |
| SWD | PA13=SWDIO, PA14=SWCLK, retain the reset default debugging function |
| Watchdog | Enabled by default, about 2 seconds, LSI error affects the actual duration; the debugger freezes when paused |

When the PLL starts abnormally, HSI16 will be kept running, and the serial port BRR and timer are calculated according to the actual main frequency. At this time, SPI also drops to 0.5MHz,
The service delay will increase, which is a fault diagnosis mode. The clock status should be checked and is not used as a configuration to complete performance acceptance.

### J3 wiring must be[Schematic PDF](../imu_to_dxl-schematic.pdf)Subject to actual board network

| J3 pin number | Latest schematic signal | Connection method |
|---|---|---|
| 1 | GND | J-Link/ST-LINK/USB-TTL common ground |
| 2 | SWDCLK | J-Link/ST-LINK SWCLK |
| 3 | SWDIO | J-Link/ST-LINK SWDIO |
| 4 | UART_RX, U1 package pin 17 | USB-TTL TX, 3.3V level |
| 5 | UART_TX, U1 package pin 16 | USB-TTL RX, 3.3V level |
| 6 | 3.3V | Debugger voltage reference; do not connect 5V here |

J3’s SWD four wires are used **1, 2, 3, 6** pin; do not insert the old four-pin cable into the entire row to pins 1–4.
Pin 4 is a serial port input and cannot be used as a power supply or voltage reference. When powering on for the first time, check the pad/EDA network first.
J3 does not lead to NRST; if under-reset connection is required, another connection must be made at the actual NRST measuring point.
If the debugger has a power output, do not blindly connect it in parallel with another power supply; first confirm whether it is a VTref input or a power output.

J1/J2: 1=GND, 2=VDD_BUS, 3=DATA; J4/J5: 1=DATA, 2=VDD_BUS, 3=GND.
Bus testing requires a single-wire half-duplex USB adapter; normal USB-TTL is used for J3 logs only.

## 4. IMU behavior

- WHO_AM_I should be `0x70`. After software reset, configure according to the steps and read back ODR, range and SFLP enable.
- acceleration ±4g, 0.122mg/LSB; gyroscope ±500dps, 17.5mdps/LSB.
- Acceleration, gyroscope, SFLP and FIFO batch processing are all 120Hz for 50Hz master reading.
- FIFO distinguishes acceleration, gyroscope and quaternion by tag; up to 16 entries per round, it is not assumed that the three are in the same record.
- Initialization, SPI failure, FIFO overflow or data expiration `ready=0`; Automatically retry after about 1 second.
- Either gyro or quaternion will become invalid if it is not updated for more than 100ms. Even if the main loop is busy and no sample polling is performed, reading the snapshot will check the age again.
- The reading interface maintains a consistent snapshot and does not update the posture in the interrupt. The sensor installation rotation is left to the main control to avoid duplication with the official coordinate transformation.
- This version does not save the measured offset; SFLP starts estimation from the power-on default state. The six-axis attitude does not provide an absolute heading reference.

Legal unit stance `xyz=0,0,0` Coinciding with the upstream all-zero "not ready" sentinels. When a valid FIFO attitude has been received, only half precision of x
Encoding set to IEEE minus zero `0x8000`, the mathematical value is still 0; truly not ready always returns all zeros. See driver description and regression testing for details.

**Runtime fault handling boundaries:** The checked official master may retain the last attitude after receiving the all-zero attitude, and its `ready()` This will not be automatically revoked.
Before formal standing/motion joint debugging, the main control should additionally read this version of diagnosis `ready`, sample count and age, and perform invalidation processing.
This version of the PC acquisition script has already read these fields; "the board returns all zeros" cannot be regarded as the entire machine has automatic parking behavior.

## 5. Communication and registers

Frame format `FF FF ID LEN INSTR Parameters… CHK`, `CHK = ~(ID+LEN+INSTR+ΣParameters)`, no byte padding, so it will also appear in the payload `FF FF`: After receiving according to the length, check the checksum again. If the checksum is wrong, drop a byte and find the frame header again. It will not be biased by the false frame header in the payload. See the behavior item by item[Bus protocol §8](../bus-protocol.md#8-how-to-respond-to-other-commands):

| Command | Behavior |
|---|---|
| `SYNC_READ 0x82`(broadcast) | You are at the kth position in the list: k=0. After receiving the command, send it 50 µs later; k>0. Wait for the response frames of the previous k devices (ID is in front, length is correct, and the 5th byte is not a command code). If there is a device in front that does not make a sound for 1 ms, it will be skipped as if it is not online. |
| `PING` / `READ`(Unicast) | Return status frame/data, ERROR is always 0; broadcast PING is not answered |
| `WRITE` / `REG_WRITE`(Unicast) | Return ACK, ignore the content (the master never writes to this board) |
| `ACTION` `0x06` `0x09` `0x0A` `0x0B`(Unicast) | ACK, no action |
| `REBOOT 0x08` | No answer, really restart |
| `SYNC_WRITE`, other broadcasts | No answer |

Timing (all inferred values, to be measured, see bus protocol §5/§12; 50 µs is a number in the protocol logic, and the real value after adding the CPU time for parsing and packet assembly needs to be measured by a logic analyzer): T_resp 50 µs; if the intra-frame byte gap exceeds 500 µs, the residual frame is discarded; the bus is silent for 1 ms when queuing, the previous device is considered not online; it cannot wait for round 25 ms to give up; give up if it cannot be sent 2 ms after the point is reached to avoid grabbing the bus in the next transaction. Atomicly check newly arrived RX data, USART BUSY and fault flag again before sending; discard this response when busy.
There are only**Overflow (ORE)**Clear and receive packets when the bus fails; the noise/frame error flag is only counted, bytes are received as usual, and errors are discarded by the checksum - 0.1.0 is always cleared, and a byte with a noise flag will throw away the entire sync_read, and 15 servos will be lost in this tick (changed after 0.2.0 review).

**Put ID200 first in the Sync Read list**, with the official `bus.rs` Same; it can also be answered by placing it in the middle (queuing rule), but the analysis on the master side will be misaligned when the previous device is absent. See Bus Protocol §2.

Multi-byte fields are all little-endian.

| Address | number of bytes | Content/Permissions |
|---|---:|---|
| 0 / 1 | 1 each | Firmware version 0.2 (primary.minor), not pretending to be a servo 3.46 |
| 2 | 1 | END = 0 (little endian) |
| 3 | 2 | Custom model `0x4D44` |
| 5 / 6 / 8 | 1 each | ID 200 / Baud rate 0 (1Mbps) / Reply status level 1 |
| **56** | **15** | **Blocks read by the master every tick**:gyro XYZ (int16, 17.5 mdps/LSB), quaternion XYZ (binary16), sample count (u8), status bit, reserved 0. Original axis sequence, no coordinate transformation |
| 124 | 6 | gyro XYZ, three int16, ±500dps (diagnostics, the same as in the block) |
| 130 | 6 | quaternion XYZ, three IEEE binary16; W rebuilt by master |
| 136 | 6 | Original acceleration XYZ, three int16, ±4g |
| 142 | 1 | Low 8 bits of attitude sampling count |
| 143 | 1 | bit0=ready, bit1=configured, bit2=error |
| 144 / 145 | 1 each | WHO_AM_I / Error code |
| 146 / 147 | 1 each | Clock status/watchdog switch |
| 148 / 152 / 156 | 4 each | attitude/gyro/accel sample count |
| 160 / 164 / 168 | 4 each | uptime_ms / gyro age ms / posture age ms |
| 172 / 176 / 180 / 184 | 4 each | SPI error / FIFO overflow / illegal quaternion / number of recoveries |
| 188 / 192 / 196 / 200 | 4 each | RX queue overflow/UART error (noise/frame error/overflow are all included)/checksum error/illegal packet |
| 204 / 208 / 212 / 216 | 4 each | Packet receiving timeout/number of valid packets received/number of actual packets sent/number of canceled responses |
| 220 / 224 / 228 / 232 | 4 each | Original value of RCC reset reason / main frequency Hz / TX timeout / number of log discards |
| 236 | 1 | Diagnostic register table version 2 of this project (Feetech protocol, block at 56) |
| 240 | 4 | sync_read determines the number of times the previous device is not online and skips when queuing. |
| 244 | 4 | The number of times the bus is busy and the response is given up before sending. |

The remaining 0~255 addresses are read as 0; writing will always ACK but will not take effect (re-initialize the IMU and use the J3 log serial port instead `r` command). 56~70 is the main control interface; 124 and later are**Custom diagnostic extension for this project**, does not claim to be compatible with the voltage/temperature register of the servo.

Status bits in the block (byte 13): BIT0 fusion is not ready (quaternions are all 0); BIT1 fails to communicate with IMU (SPI/reset timeout/configuration/data expiration/FIFO); BIT2 self-test fails (WHO_AM_I is incorrect); BIT3 is refreshed more than 4 times between two block reads (120 Hz sampling, 50 Hz reading, normal 2~3 each time) times).
error code see `imu.h`:0 normal, 1 boot, 2 SPI, 3 identity, 4 reset timeout, 5 configuration, 6 expired, 7 FIFO, 8 quaternion.
Clock status: 0=HSI PLL, 1=HSE PLL, 2=HSE fails to fall back to HSI PLL, 3=PLL fails to fall back to HSI16, 4=Switching fails to fall back.

## 6. The order of board arrival

1. Verify the hardware version, J3 direction and power supply. First, power on the board with current limit and check 3.3V, short circuit, heat and reset.
2. SWD identifies STM32, downloads HEX, and confirms that main can be started with breakpoints, reset, and power-off restart.
3. Connect to J3 log serial port, 115200/8N1. Should have version information; output ready, id, error and data every second.
   `s`printing status,`l`Switch periodic log,`r`Reinitialize IMU,`?`View help.
4. Check WHO_AM_I=0x70, ready=1, sample count increase, check acceleration and attitude direction of flip/rotate three-axis.
5. Only connect the IMU bus (half-duplex adapter such as URT-2), run `python tools/imu200/imu200.py check --port COMx --only-imu`(only ask 200), then connect the servo to run the complete `check`.
6. Use a logic analyzer to check 1Mbps, DE polarity, release after last stop bit, RX recovery and worst-case recovery delay.
7. Connect a servo, and then connect the complete bus; ID200 is placed first. Records errors, packet loss, FIFO and sampling age.
8. After completing the main control failure processing and checking the installation direction, conduct joint debugging of the whole machine in the supported state.

### Computer Acceptance Tool

For bus acceptance [`tools/imu200/imu200.py`](../../../tools/imu200/imu200.py)(0.1.0 of `Tools/imu_probe.py` It is talking about the Dynamixel protocol, which has been deleted with the protocol replacement). Requires Python 3.10+ and pyserial:

```powershell
python tools/imu200/imu200.py check --port COM5   # 13 item by item PASS/FAIL, Criteria according to the main control source code
python tools/imu200/imu200.py demo                # Without connecting the hardware, how to answer the fake board?
```

Replace COM5 with**Half-duplex bus adapter**Port; J3 log port cannot respond to these protocol instructions. Log falls `tools/imu200/logs/`(raw transceiver hex + one line of JSONL per frame).
A executable Python installation is required, and the Windows Store entry placeholder cannot run these scripts; Python is not required to compile the firmware itself.

## 7. Validation and Known Limitations

The test code is run using an actual C compiler; the SPI/FIFO test uses simulated registers and time, which is not equivalent to the actual chip measurement.
After installing MSVC, in its **x64 Native Tools Command Prompt / Developer PowerShell** Medium operation `Tools/test.ps1` Repeat host test.
This entry requires `cl` Already in PATH; can be transferred `-PythonExe` Specify your own Python. Run two C tests separately `.cmd` hour,
You can also add your own `vcvars64.bat` Full path as first parameter. The test script does not install the compiler or connect the hardware.
See the current verification record `VALIDATION.md`, see third-party source version `DEPENDENCIES.md`.

To be confirmed by the actual board: power supply and assembly, HSI baud rate error, SPI mode/edge/chip select timing, TX enable timing, bus electrical level,
FIFO actual update rate, SFLP initial convergence and coordinate direction, temperature drift, watchdog recovery and long-term collinear operation.
Passing software testing does not replace these acceptances.

## 8. Information basis

- [Hardware of this board](https://github.com/fanhao375/microduck-replica/tree/a1f4979c425bd9228622be89f2bfa4d1de7fbde3/hardware/imu_to_dxl)
- [STM32G031 data sheet](https://www.st.com/resource/en/datasheet/stm32g031f8.pdf)
- [LSM6DSV16X data sheet](https://www.st.com/resource/en/datasheet/lsm6dsv16x.pdf)
- [ST IMU driver](https://github.com/STMicroelectronics/lsm6dsv16x-pid)
- Feetech "SCS Communication Protocol" and memory table: repository [`docs/feetech-reference/`](../../../docs/feetech-reference/)
- [This board bus protocol (interface contract)](../bus-protocol.md)
- [The upstream master interface being checked](https://github.com/pollen-robotics/microduck/blob/5984efb770855432b03dafd3d879e9929981e45b/duck-control/src/bus.rs)

The newly written code for this project is provided under the MIT license; third-party files retain their respective copyrights and licenses, see each Drivers directory.
