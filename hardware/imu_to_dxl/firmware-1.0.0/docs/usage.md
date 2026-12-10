# Instructions for use

Microduck IMU board (STM32G031F8P6 + LSM6DSV16X) PC operating manual for FT-SCS bus firmware.
IMU board fixing **ID=200, 1Mbps**, in line with the Feetech SCS/STS servo, and a single SYNC READ is read at the same time.

---

## 1. System composition and wiring

### 1.1 Bus Topology

```
   USB Half-duplex adapter(COM6)
        │ single line DATA + VDD_BUS + GND
        ├── J1/J2 or J4/J5 ── IMU Board (ID=200)
        ├── Feetech servo (ID=2)
        └── Feetech servo (ID=3) ...
```

- Bus is**Single wire half duplex**, all devices (IMU board + servo) are connected to the same DATA line, 1Mbps, 8N1.
- Bus power supply VDD_BUS is provided to the servo (actually measured 8.0V on this machine); the IMU board itself is powered on according to its hardware power supply method.
- same moment**There can only be one host**Command is being issued. Close other bus software such as FD.exe before running the tool.

### 1.1.1 J1/J2/J4/J5 bus interface

| Interface | Pin |
|---|---|
| J1/J2 | 1=GND, 2=VDD_BUS, 3=DATA |
| J4/J5 | 1=DATA, 2=VDD_BUS, 3=GND |

required**Single Wire Half Duplex USB Adapter**Connect here; ordinary USB-TTL serial port cannot directly drive a single-wire bus.

### 1.2 J3 debug log port (DAP-Link or USB-TTL)

| J3 pin number | Signal | Connection method |
|---|---|---|
| 1 | GND | Common ground |
| 2 | SWDCLK | Debugger SWCLK (only for programming) |
| 3 | SWDIO | Debugger SWDIO (only for programming) |
| 4 | UART_RX | USB-TTL TX, 3.3V (115200 logs) |
| 5 | UART_TX | USB-TTL RX, 3.3V (115200 logs) |
| 6 | 3.3V | Debugger voltage reference;**Do not connect to 5V** |

- Log serial port 115200, 8N1, it should print when booting:
  `imu_to_dxl 1.0.0 | STM32G031F8 | FT-SCS ID=200 1000000 8N1`
- Then output one line of status every second:`ready=1 id=0x70 ... gyro=... q16=... ck=0`.
- **DAP-Link’s CDC serial port must set DTR+RTS high to receive data**(The serial port assistant checks these two hardware handshake items).
- J3 log port**Not responding**Any bus protocol command; protocol operations must go through the COM6 bus adapter.

### 1.3 Native Port (Windows)

| port | Purpose | Parameters |
|---|---|---|
| COM6 | Half-duplex bus adapter (protocol operation) | 1000000 8N1 |
| COM5 | DAP-Link CDC log port | 115200 8N1, DTR/RTS required |

The port number is subject to actual enumeration by the device manager. The tool uses `--port` Specify.

---

## 2. Software environment

### 2.1 Python host computer tool

Requires Python 3.8+ (natively verified as 3.8.10 32-bit) and pyserial;`--plot` Also requires matplotlib.

```powershell
python -m pip install -r Tools\requirements.txt
```

Python 3.8 or above will work (`python --version` Take a look)
(Be careful not to use Windows App Store `python.exe` placeholder).

### 2.2 Firmware build (only required when modifying firmware)

- Keil MDK (native C:\Keil_v5, Arm Compiler 6), or use the build script directly.
- Host C test with gcc (WinLibs `mingw64\bin\gcc.exe`, add this directory to PATH when using it).

---

## 3. Firmware building and burning

### 3.1 Build

VS Code middle press **Ctrl+Shift+B**, or:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\Tools\build.ps1 `
  -ToolchainRoot 'C:\Keil_v5\ARM\ARMCLANG'
```

After success, the product is in `Build/`: `imu_to_dxl.hex`(for burning),`.bin`, `.axf`(for debugging),`.map`.
Current firmware is approximately 10.9 KB Flash / 5 KB RAM.

### 3.2 Burning (Important: use OpenOCD, do not use UV4 command line)

**UV4 command line burning will be "falsely successful"**: Exit code 0. The log is empty, but the chip is not actually erased (can be retrieved from the log uptime
Seen without reset). Please use OpenOCD (DAP-Link/CMSIS-DAP):

```powershell
& 'openocd.exe' `   # Change it to your computer OpenOCD path of
  -f interface/cmsis-dap.cfg `
  -f target/stm32g0x.cfg `
  -c 'adapter speed 4000' `
  -c 'program Build/imu_to_dxl.hex verify reset exit'
```

NOTE: The target configuration file name is **stm32g0x.cfg**(not stm32g0x0.cfg).
Turn off Keil µVision before programming (it will exclusively own the DAP-Link HID). If the SWD contact is poor, just re-insert the Dupont line.

### 3.3 Verification after burning

1. COM5 log appears `FT-SCS ID=200` Boot banner and `ready=1 ... ck=0`.
2. Run a scan (see 4.1) and should see ID 2, 3 (servos) and ID 200 (IMU board).

---

## 4. PC tools

All four tools are present `Tools/` directory, unification `--port COM6`, 1Mbps.

### 4.1 servo_tool.py - servo/bus scanning tool

```powershell
# Scan 1..253, List all answering devices (servos + IMU Board)
python Tools\servo_tool.py scan --port COM6

# Monitor a single servo status block (position/Speed/Load/Voltage/Temperature)
python Tools\servo_tool.py read 2 --port COM6 --watch

# Single servo round trip test (can rotate! Default 1024<->3072, 3 One round trip, end of automatic torque off)
python Tools\servo_tool.py test 2 --port COM6

# Raw register write (advanced operation; for IMU Writing on the board ID/Baud rate will be ignored by firmware)
python Tools\servo_tool.py write 200 84 90 --port COM6
```

ID 200 displayed in scan output `model=0x4d44 fw=1` That is the IMU board; the rest are servos.

### 4.2 imu_probe.py - IMU read-only acceptance probe

The most stringent acceptance tool: PING → Read Identity → Cyclic read from 56 40-byte data blocks + 90 from 96-byte diagnostic blocks,
Output JSON, can save CSV.**Only read commands are issued throughout the process, and no servo will be driven.**

```powershell
# Pick 30 seconds, 50Hz, Save CSV
python Tools\imu_probe.py --port COM6 --seconds 30 --csv Build\imu.csv

# Extra use"Single ID Broadcast SYNC READ"Path takes fast block (verification 0x82)
python Tools\imu_probe.py --port COM6 --seconds 30 --sync

# Custom sampling rate(1~100Hz)
python Tools\imu_probe.py --port COM6 --seconds 10 --hz 100
```

An exit code of 0 means: no communication error and all samples ready=1; if it is not 0, check the wiring/power supply/baud rate.
Output fields include gyro_*_dps, q_x/q_y/q_z/q_w, ready, who_am_i(=112=0x70),
sample_count and all 23 diagnostic counters.

### 4.3 imu_monitor.py - IMU real-time monitoring

Broadcast SYNC READ to ID 200 alone at a fixed frequency (default 50Hz) to read the 12-byte fast block at address 56,
The terminal refreshes gyroscopes and quaternions in real time, with optional matplotlib curves or CSV records.

```powershell
python Tools\imu_monitor.py --port COM6                 # Default 50Hz, Terminal refresh
python Tools\imu_monitor.py --port COM6 --seconds 10    # run 10 Exit after seconds
python Tools\imu_monitor.py --port COM6 --plot          # Real-time curve window
python Tools\imu_monitor.py --port COM6 --csv imu.csv   # Record valid samples
python Tools\imu_monitor.py --port COM6 --rate 100      # Change sampling rate
```

Print when finished `ok/ck_err/timeout/hw_err` Statistics; health status should be ck=0, timeout=0.

### 4.4 bus_monitor.py - IMU + multiple servos joint monitoring (main tool)

**A broadcast SYNC READ (address 56, 12 bytes) reads the IMU and all servos at the same time**, the ID list automatically presses
`[servo ID..., 200]` Sorting (IMU must be last, see Section 6). By default, the servo will also perform a soft demo back-and-forth swing.
Automatically switches off all torque enabled by it on exit.

```powershell
# Scan bus + Dashboard + demo Swing (default 1536<->2560, Period 3s)
python Tools\bus_monitor.py --port COM6

# Only monitor, no swing (safe observation mode, recommended for first time use))
python Tools\bus_monitor.py --port COM6 --no-demo

# Real-time curve(IMU Gyroscope/Quaternion)
python Tools\bus_monitor.py --port COM6 --plot

# Fixed running time
python Tools\bus_monitor.py --port COM6 --seconds 20

# Only poll the specified servo; --srv-id 0 Indicates that there are only IMU
python Tools\bus_monitor.py --port COM6 --srv-id 2,3 --no-demo
python Tools\bus_monitor.py --port COM6 --srv-id 0

# Adjustment demo Swing range/Speed/Period
python Tools\bus_monitor.py --port COM6 --demo-lo 1024 --demo-hi 3072 `
  --demo-speed 300 --demo-period 2
```

Each line of the terminal device displays:

- **IMU**: Gyroscope three-axis (dps), quaternion x/y/z/w, success/request count.
- **Servo**: Original position (0~4095), angle (0~360°), speed, load, voltage (0.1V), temperature, moving flag.

demo mechanism:
- When starting, write separately for each servo: torque enable (40) = 1, acceleration (41) = 30, target speed (46), and initial target position (42).
- Used every cycle thereafter**A broadcast SYNC WRITE (0x83, address 42, 2 bytes)**Unified delivery of target locations.
- If a servo does not respond to SYNC WRITE (does not move toward the new target), it will automatically fall back to a separate WRITE for the servo and prompt in the terminal.
- Ctrl+C to exit or `--seconds` When finished, automatically write torque=0 to all enabled servos.

> **Safety Tips**：Do not add `--no-demo` The servo will actually rotate. Please use the no-load, current-limited power supply before using it for the first time.
> And confirm that there is no interference within the movement range of the steering wheel.

---

## 5. First board inspection process

1. Check the hardware version and power supply, first**Single board current limiting power on**, check 3.3V, no short circuit, no heat.
2. SWD uses OpenOCD to burn hex (section 3.2), confirm verify OK, and reset to start.
3. Connect to J3 log (COM5, 115200, DTR+RTS): see boot banner,`ready=1`, WHO_AM_I=`0x70`.
   - Log command:`s` Print status immediately,`l` Switching cycle log,`r` Request to reinitialize IMU,`?` Help.
4. Rotate/tilt the board and observe the gyro and q16 data changing with the attitude.
5. Only connect the IMU board to the bus and run `imu_probe.py`: Exit code 0, ck/uart/spi/fifo error does not increase.
6. Connect a Feetech servo and run again `servo_tool.py scan` with `bus_monitor.py --no-demo`,
   Confirm that the IMU + servo read in the same frame is stable (success rate should be close to 100%).
7. Make sure there is no interference with the steering wheel before using it without load. `bus_monitor.py`(demo) Make a joint swing in the support state.

---

## 6. Hard rules for ID sorting of SYNC READ

**In the ID list of the host SYNC READ, ID 200 (IMU) is prohibited from being ranked first and must be placed after all servos.
(middle or last position), or individually in a group.**

- Actual measurement (Feetech servo firmware 3.46, 1Mbps, 30 rounds × multiple sequences):
  - `[200,2,3]`(IMU first): only 3/30 successful;
  - `[2,200,3]`(median): 30/30;`[2,3,200]`(last position): 30/30;`[200]`(alone): 30/30.
- Reason: The Feetech servo firmware will "predict" its own time slot and open it early about 180µs after the previous device's response start point;
  When the IMU is in the first position, the servo shot happens to hit the checksum byte at the end of the IMU response frame.
- This engineering tool has automatically complied with:`bus_monitor.py` Hengyong `[servo ID..., 200]`;
  `imu_monitor.py` List only `[200]`.**Self-developed hosts (including RK3566 side transplant) must be sorted according to this.**

---

## 7. Troubleshooting common problems

| Phenomenon | Investigation direction |
|---|---|
| scan cannot see any device | Whether the port is a bus adapter (COM6) instead of a log port; half-duplex direction; VDD_BUS/GND; 1Mbps; whether it is occupied by other bus software |
| Only the servo can be seen/Only the IMU can be seen | Power supply; loose wiring; baud rate; whether the IMU board has burned the Freete firmware (the old DXL2 firmware does not respond to Freete frames) |
| Joint read frame loss, verification error | Whether 200 is placed first in the SYNC READ list (must be last/middle); whether the lead is too long; add a terminal resistor |
| COM5 is open but no logs are received | DAP-Link CDC requires DTR+RTS to be pulled high; the baud rate is 115200; whether J3.4/3.5 TX/RX is connected reversely |
| Tool tip no response | There can only be one host on the bus; close FD.exe/other scripts; power on again |
| OpenOCD reports cannot read IDR | Turn off Keil µVision (exclusive DAP-Link); re-insert SWD Dupont line; slow down to 100kHz |
| UV4 behavior remains unchanged after burning | UV4 command line false success, use OpenOCD instead (Section 3.2) |
| The servo does not move in the demo. | See if the terminal prompts "fall back to write-by-write"; check the mode/torque/speed register; run first `servo_tool.py test` |
| Servo holding torque after exiting | Normal exit (Ctrl+C) will automatically turn off the torque; use it after an abnormal power outage. `servo_tool.py write <id> 40 0` Manual off |

---

## 8. Automated testing (no hardware)

```powershell
# gcc Path prepended(C For testing)
$env:Path = '<WinLibs Directory>\mingw64\bin;' + $env:Path
python Tools\test.ps1
```

Coverage: Feetech protocol C test (93 items, framing/checking/sequential response/timeout recovery), IMU simulation test (16 scenarios),
Register mapping test (18 items), Python probe offline test (9 items). No connecting hardware is required for these tests.
