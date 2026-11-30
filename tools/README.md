# Tool Navigation

[Return to homepage](../README.md#documentation) · [Full documentation](../docs/README.md) · [English](README.en.md)

Daily network distribution, calibration and remote control use [Studio](../software/studio/README.md). Here are the tools for card burning, serial port debugging, Feetech data and development analysis.

## 1. Burning Cards and Windows Tools

| What to do | Download or entrance | Description |
|---|---|---|
| Burn duck image | **[Rufus 4.15 Portable EXE](rufus/rufus-4.15p.exe)** · [Usage steps](rufus/README.md) | Windows x64, no installation required; original source code, license and verification values included |
| Debugging Feetech servos | **[FD 1.9.8.5 compressed package](feetech/FD1.9.8.5%28250729%29.7z)** · [Instructions for use](feetech/README.md) | Run FD after decompression, configure ID, parameters and read back the status |
| Send and receive original serial port data | [UartAssist.zip from Feetech official repository](https://gitee.com/ftservo/fddebug/blob/master/UartAssist.zip) | Universal serial port assistant; data needs to be sent according to the device protocol |
| Abnormal recognition of serial port adapter board | [CH343 / CH340 drive entrance](feetech/README.md#driver-and-serial-port-assistant) | First confirm the adapter chip model in the device manager |

### How to choose serial port parameters

| Scene | Common settings | Operating Instructions |
|---|---|---|
| Motherboard USB serial port login | 115200, 8N1 | [Motherboard connection instructions](radxa/image-usage.md); used for system terminal |
| Feetech servo bus configured in this project | 1000000, 8N1 | [Servo debugging instructions](feetech/README.md); The servo is powered separately and uses the corresponding TTL adapter board. |

8N1 refers to 8 data bits, no parity, and 1 stop bit; if the device has changed the baud rate, the actual configuration shall prevail.

## 2. Feetech official information and SDK

**[Feetech data index](../docs/feetech-reference/README.md)**: A unified entrance to the current manual on the official website, offline copies of the repository, model specifications and SDK.

- Protocol and memory table:[SCS communication protocol](http://doc.feetech.cn/#/f?q=2506ba160b93) · [STS memory table](http://doc.feetech.cn/#/f?q=2506abfb1cb0) · [SMS memory table](http://doc.feetech.cn/#/f?q=2602a06ca658). The official website version verification date is 2026-10-25, and the offline copy date is marked separately.
- Official SDK:[Python](https://gitee.com/ftservo/FTServo_Python) · [Linux](https://gitee.com/ftservo/FTServo_Linux) · [Arduino](https://gitee.com/ftservo/FTServo_Arduino) · [STM32 HAL](https://gitee.com/ftservo/FTServo_stm32HAL).

## 3. This repository debugging tool

| Tools | Repository location | Purpose |
|---|---|---|
| Web page servo debugging bench | [tools/servo-web/](servo-web/README.md) | Serial port debugging, readback status, attitude and sequence, 3D display; support simulation mode |
| HD1910M test tool | [tools/FeeTech_HD1910M_Servo/](FeeTech_HD1910M_Servo/README.md) | Rust command line: scanning, register reading and configuration, monitoring; use according to this model of memory table |
| STS3215 test tool | [tools/sts3215Servo_testtool/](sts3215Servo_testtool/README.md) | Rust command line: scanning, reading status, single and batch testing; for STS3215 |
| Bus IMU protocol check | [tools/imu200/](imu200/) | [imu200.py](imu200/imu200.py): Simulation, test vector and real board check; for the 15-byte block of Feetech address 56, see the protocol[Bus description](../hardware/imu_to_dxl/bus-protocol.md) |

## 4. Recording and Analysis

| Tools | Repository location | Purpose |
|---|---|---|
| Gait Analysis | [tools/gait-analysis/](gait-analysis/README.md) | Analyzing JSONL records for tracking error, jitter, and foot movements on a PC |
| Mainboard collection and analysis | [tools/radxa/onboard-analysis/](radxa/onboard-analysis/README.md) | Collect records of joints, IMU, instructions, etc., and cooperate with real machine debugging |
| Folding Contact Analysis | [tools/fold_contact/](fold_contact/README.md) | Analyze part contact based on upstream simulation geometry as reference for calibration studies |
| Assembly drawing and hole location analysis script | [scripts/](../scripts/) | Generate assembly drawings, export analysis grids and scan hole locations;[Steps to reproduce](../docs/project-research-archive.md#reappearance) |

## 5. History blocking script

[tools/radxa/](radxa/README.md) Keep the early stuck, boot and network debugging scripts. The current building entry point for the entire set of images is [software/image/](../software/image/README.md), please see the first time to burn the card[User Guide](../docs/first-use-guide/README.md).
