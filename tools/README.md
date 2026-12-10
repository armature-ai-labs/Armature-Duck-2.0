# Tool Index

[Home](../README.md#%E8%B5%84%E6%96%99%E5%AF%BC%E8%88%AA) | [Full Documentation](../docs/README.md) | [English](README.en.md)

Use [Studio](../software/studio/README.md) for routine Wi-Fi setup, calibration, and remote control. This directory organizes tools by card flashing, serial debugging, Feetech documentation, and development analysis.

## 1. Card Flashing and Windows Tools

| Task | Download or Entry | Notes |
|---|---|---|
| Flash duck OS image | **[Rufus 4.15 Portable EXE](rufus/rufus-4.15p.exe)** / [Usage steps](rufus/README.md) | Windows x64, portable; original source, license, and checksums included |
| Debug Feetech servos | **[FD 1.9.8.5 Archive](%E9%A3%9E%E7%89%B9/FD1.9.8.5%28250729%29.7z)** / [Instructions](%E9%A3%9E%E7%89%B9/README.md) | Extract and run FD to configure IDs, parameters, and read back state |
| Send/receive raw serial data | [UartAssist.zip in Feetech official repo](https://gitee.com/ftservo/fddebug/blob/master/UartAssist.zip) | General-purpose serial terminal; send data according to the device protocol |
| Fix serial adapter recognition | [CH343 / CH340 driver links](%E9%A3%9E%E7%89%B9/README.md#drivers-and-serial-helper) | Check the USB-to-serial chip model in Device Manager first |

### Choosing Serial Parameters

| Scenario | Typical Settings | Instructions |
|---|---|---|
| Main-board USB serial login | 115200, 8N1 | [Board connection guide](radxa/IMAGE_USAGE.md); for OS console access |
| Feetech servo bus configured for this project | 1000000, 8N1 | [Servo debugging guide](%E9%A3%9E%E7%89%B9/README.md); power servos separately and use the matching TTL adapter |

8N1 means 8 data bits, no parity, and 1 stop bit; if the device baud rate has been changed, use its actual configured rate.

## 2. Feetech Official Documentation and SDKs

**[Feetech Reference Index](../docs/%E9%A3%9E%E7%89%B9%E8%B5%84%E6%96%99/README.md)**: unified entry to current official manuals, repository offline snapshots, model datasheets, and SDKs.

- Protocols and register maps: [SCS Communication Protocol](http://doc.feetech.cn/#/f?q=2506ba160b93) | [STS Memory Table](http://doc.feetech.cn/#/f?q=2506abfb1cb0) | [SMS Memory Table](http://doc.feetech.cn/#/f?q=2602a06ca658). Official versions verified on 2026-10-25; offline copies retain their individual snapshot dates.
- Official SDKs: [Python](https://gitee.com/ftservo/FTServo_Python) | [Linux](https://gitee.com/ftservo/FTServo_Linux) | [Arduino](https://gitee.com/ftservo/FTServo_Arduino) | [STM32 HAL](https://gitee.com/ftservo/FTServo_stm32HAL).

## 3. Repository Debugging Tools

| Tool | Location | Purpose |
|---|---|---|
| Web Servo Console | [tools/servo-web/](servo-web/README.md) | Serial debugging, state readback, poses & sequences, 3D viewer; supports simulation mode |
| HD1910M Test Tool | [tools/FeeTech_HD1910M_Servo/](FeeTech_HD1910M_Servo/README.md) | Rust CLI: scanning, register reads/config, monitoring; follows this model's register map |
| STS3215 Test Tool | [tools/sts3215Servo_testtool/](sts3215Servo_testtool/README.md) | Rust CLI: scanning, state reads, single/batch tests; targets STS3215 |
| Bus IMU Protocol Check | [tools/imu200/](imu200/) | [imu200.py](imu200/imu200.py): simulation, test vectors, and physical board checks for the 15-byte block at Feetech address 56; protocol in [bus spec](../hardware/imu_to_dxl/%E6%80%BB%E7%BA%BF%E5%8D%8F%E8%AE%AE.md) |

## 4. Recording and Analysis

| Tool | Location | Purpose |
|---|---|---|
| Gait Analysis | [tools/gait-analysis/](gait-analysis/README.md) | Analyze JSONL logs on a PC for tracking error, oscillation, and foot motion |
| Onboard Capture & Analysis | [tools/radxa/onboard-analysis/](radxa/onboard-analysis/README.md) | Record joints, IMU, commands, etc. for hardware-in-the-loop debugging |
| Fold Contact Analysis | [tools/fold_contact/](fold_contact/README.md) | Analyze part contact using upstream simulation geometry as a calibration reference |
| Assembly & Hole Analysis Scripts | [scripts/](../scripts/) | Generate assembly drawings, export analysis meshes, and scan hole features; [reproduction steps](../docs/%E9%A1%B9%E7%9B%AE%E7%A0%94%E7%A9%B6%E5%BD%92%E6%A1%A3.md#%E9%87%8D%E7%8E%B0) |

## 5. Legacy Card-Building Scripts

[tools/radxa/](radxa/README.md) preserves early card-building, bootloader, and network debugging scripts. The current full image build entry point is [software/image/](../software/image/README.md); for first-time card flashing see the [getting started guide](../docs/%E4%B8%8A%E6%89%8B%E6%8C%87%E5%8D%97/README.md).

## 6. Armature Flasher CLI & Stdio MCP Bridge

- **Cross-Platform Flasher & Card Inspector**: `python3 repo/tools/flash_armature.py --list` / `--inspect diskN --elevate` / `--flash diskN`
- **Antigravity / AI Agent MCP Bridge**: `python3 repo/tools/studio_mcp.py` (connects over HTTP/JSON to `ARMATURE_STUDIO_URL`, default `http://127.0.0.1:18090`, exposing `studio_get_eval_map`, `studio_get_error_report`, `studio_list_flash_targets`, `studio_inspect_card`, `studio_prepare_terminal_flash`, and `studio_act`).
