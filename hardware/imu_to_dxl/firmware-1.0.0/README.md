# imu_to_dxl firmware 1.0.0 (FT-SCS)

> This version is changed from 0.1.0 (Dynamixel 2.0) to Feetech protocol, which is similar to the one next to it. [`../firmware/`](../firmware/) 0.2.0 is two independent implementations: the 15-byte block, model 0x4D44 are the same, but the diagnostic area is different (this version is at 90..185, 0.2.0 is at 124..247). To use it on Microduck, if the main program is fork 4734cbb and above (fork image 20261021b and above), it will arrange the board behind the servo. How to choose between the two versions [`../README.md`](../README.md).

For Microduck **STM32G031F8P6 + LSM6DSV16X** Firmware for IMU board. Hardware baseline
`fanhao375/microduck-replica` @ `a1f4979c`(including J4/J5, RX_EN).

Firmware says **FT-SCS protocol**(migrated from Dynamixel 2.0): IMU board fixed **ID=200, 1Mbps, 8N1**,
Sharing the same single-wire half-duplex bus with Feetech SCS/STS servos, a SYNC READ reads the IMU and all servos at the same time.
Data content alignment GitHub `pollen-robotics/microduck` The duck-control contract
(gyro i16×3 + SFLP fp16 quaternion x/y/z, w host resume, 50Hz).

Data flow: LSM6DSV16X → SPI1 → STM32 → USART2 + external buffer → single-wire half-duplex bus → master.
Bare metal, no RTOS, no dynamic memory, no HAL; fixed ID/baud rate, no Option Bytes/Flash configuration written.

## Quick start

```powershell
# 1) Build firmware(Ctrl+Shift+B equivalent)
powershell -NoProfile -ExecutionPolicy Bypass -File .\Tools\build.ps1 `
  -ToolchainRoot 'C:\Keil_v5\ARM\ARMCLANG'

# 2) Burn (must use OpenOCD; UV4 The command line will falsely succeed.)
& 'openocd.exe' -f interface/cmsis-dap.cfg `   # Change it to your computer OpenOCD path of
  -f target/stm32g0x.cfg -c 'adapter speed 4000' `
  -c 'program Build/imu_to_dxl.hex verify reset exit'

# 3) Install the host computer dependencies and use them(COM6 = Half-duplex bus adapter)
python -m pip install -r Tools\requirements.txt
python Tools\servo_tool.py scan --port COM6       # Scan IMU(200)+servo
python Tools\bus_monitor.py --port COM6 --no-demo # IMU+Joint monitoring of servos (not rotating)
python Tools\imu_monitor.py --port COM6 --plot    # IMU 50Hz Curve
python Tools\imu_probe.py --port COM6 --seconds 30 # Read-only acceptance (exit code 0 = Passed)
```

**The only hard bus rule**: In the ID list of the host SYNC READ, 200 must be ranked after the servo (the last/middle position),
The first position is prohibited, and can also be grouped alone. See details [Instructions for use](docs/usage.md) Section 6.

## Document index

| Documentation | Content |
|---|---|
| [docs/usage.md](docs/usage.md) | Wiring (J1/J2/J4/J5/J3), environment, build and burn, complete usage of four Python tools, first boarding process, troubleshooting table, no hardware test |
| [docs/implementation.md](docs/implementation.md) | FT-SCS frame machine and check, register/diagnostic mapping, SYNC READ ranking anti-collision state machine, half-duplex DE timing, 50Hz time budget, IMU sampling chain and host contract |
| [VALIDATION.md](VALIDATION.md) | Host test and actual machine acceptance records |
| [DEPENDENCIES.md](DEPENDENCIES.md) | Third-party source code/toolchain version and license |

## Directory structure

```
Core/Inc, Core/Src   Firmware source code(board / imu / protocol / control_table / main)
Drivers/             Fixed version CMSIS with ST LSM6DSV16X Driver (including license)
MDK-ARM/             Keil Engineering (only DAP set: imu_to_dxl_dap.uvprojx + Linker script)
Tools/               build.ps1, test.ps1 with 4 Only the servo with number 0001: can completely receive this command and return the response message. Python Tools
Tests/               No hardware C/Python Test(protocol 93 Item, control_table 18 Item, imu 16 scene, probe 9 Item)
Build/               Build product(git ignore; hex/bin/axf/map)
.vscode/             VS Code Build task
```

## Quick Fact Check

- Frame:`FF FF ID LEN INST P... CK`; `LEN=Number of parameters+2`, chief `4+LEN`;Verification `~(ID+LEN+INST+ΣP)&0xFF`.
- Instruction: PING(0x01) / READ(0x02) / WRITE(0x03) / SYNC READ(0x82) / SYNC WRITE(0x83);
  Broadcast PING silent; no return delay.
- Fast block address 56 (same address as servo status block): 56..61 gyro i16×3 (±500dps, 17.5mdps/LSB),
  62..67 qx/qy/qz fp16; 68..73 acceleration; 75 flags; 76 WHO_AM_I=0x70;
  84 user_marker readable and writable; 90..185 diagnostic block 24×u32; write 240=0xA5 Reinitialize IMU.
- Sampling: IMU 120Hz (FIFO+SFLP), host 50Hz; gyro/quat returns all zeros when not ready,
  The host must combine ready/sampling count/age for invalidation processing.
- Local port: COM6 half-duplex bus 1Mbps; COM5 DAP-Link log 115200 (requires DTR/RTS to be pulled high).

## Information

- [Hardware of this board](https://github.com/fanhao375/microduck-replica/tree/a1f4979c425bd9228622be89f2bfa4d1de7fbde3/hardware/imu_to_dxl)
- [STM32G031 data sheet](https://www.st.com/resource/en/datasheet/stm32g031f8.pdf)
- [LSM6DSV16X Data Sheet](https://www.st.com/resource/en/datasheet/lsm6dsv16x.pdf)
- [upstream main control interface duck-control](https://github.com/pollen-robotics/microduck/blob/5984efb770855432b03dafd3d879e9929981e45b/duck-control/src/bus.rs)
- [FT-SCS protocol](https://www.feetechrc.com/)

Newly written code is provided under the MIT license; third-party files retain their respective copyrights and licenses (see Drivers directory).
