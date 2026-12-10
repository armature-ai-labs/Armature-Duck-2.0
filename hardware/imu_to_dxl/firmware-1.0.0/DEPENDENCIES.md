# Firmware dependencies and build tools

This project will save the chip and sensor driver source code required for compilation in the project directory. Daily compilation does not require downloading STM32CubeMX, HAL or getting the driver online.

| Component | Fixed source | Licenses and local changes |
| --- | --- | --- |
| CMSIS Core 6.2.0 | Installed `C:\Keil_v5\ARM\PACK\ARM\CMSIS\6.2.0`, corresponding to [ARM-software/CMSIS_6 v6.2.0](https://github.com/ARM-software/CMSIS_6/tree/v6.2.0) | Apache-2.0; only the header files required by Cortex-M0+ and Arm Compiler 6 are copied, the content is not modified; license `Drivers/CMSIS/LICENSE` |
| STM32G0 CMSIS Device v1.4.5 | [STMicroelectronics/cmsis-device-g0](https://github.com/STMicroelectronics/cmsis-device-g0/tree/f576c24e123edf3332988ecd49512c0f35f85186), commit `f576c24e123edf3332988ecd49512c0f35f85186`, 2026-03-05 | Apache-2.0; device header and system source files unmodified; license `Drivers/CMSIS/Device/ST/STM32G0xx/LICENSE.md` |
| STM32G031 startup code | of the same ST commit `Source/Templates/arm/startup_stm32g031xx.s` | The stack is changed from 1024 to 2048 bytes; the heap is changed from 512 to 0 bytes, and dynamic memory is not used. Vector tables, Reset_Handler and weak IRQ names all retain the ST implementation |
| LSM6DSV16X PID driver | [STMicroelectronics/lsm6dsv16x-pid](https://github.com/STMicroelectronics/lsm6dsv16x-pid/tree/2808e5cd6b85f91b66758e1dd0faab5f043aba07), commit `2808e5cd6b85f91b66758e1dd0faab5f043aba07` | ST BSD-3-Clause; `Drivers/LSM6DSV16X/LICENSE`;The original driver file and the source record are placed in the same directory |
| Keil Device Support Package | local machine `Keil.STM32G0xx_DFP.2.1.0` | Provide device description, SVD and `CMSIS/Flash/STM32G0xx_64.FLM` Burning algorithm. This version no longer contains Device:Startup/HAL, so this project includes the official CMSIS startup file by itself to avoid repeated addition of RTE |
| Arm Compiler for Embedded 6.24 | `C:\Keil_v5\ARM\ARMCLANG` | local machine `Keil MDK STMicroelectronics Edition - Cortex-M0/M0+/M23` Authorization. The project uses Arm Compiler 6, old syntax armasm and MicroLIB; only the old assembler deprecation notice A1950W is hidden, and code warnings are not hidden. |

## Build entrance

After opening the firmware directory, execute in PowerShell:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\Tools\build.ps1 `
  -ToolchainRoot 'C:\Keil_v5\ARM\ARMCLANG'
```

Or press in VS Code `Ctrl+Shift+B`. The tool installation path can be transferred if the path is different. `-ToolchainRoot '<Installation directory>\ARMCLANG'`.

Keil opens directly `MDK-ARM/imu_to_dxl_dap.uvprojx`(The repository only retains this set of DAP projects), output after Build `Build/imu_to_dxl.axf`, `.hex`, `.bin` and `.map`. Both entrances use Cortex-M0+, C11,`-Oz`, software floating point, short enumeration, MicroLIB,`STM32G031xx`, `HSE_VALUE=16000000`. The build script also generates detailed logs and product SHA-256 listings (`Build/imu_to_dxl.build.json`).

The link file limits Flash to `0x08000000..0x0800FFFF`, data RAM is `0x20000000..0x200017FF`, last 2 KiB `0x20001800..0x20001FFF` Dedicated to stack, initial SP is `0x20002000`. If you adjust the stack size, you must modify the startup file and scatter file at the same time.

Keil project configuration CMSIS-DAP (DAP-Link), SWD, STM32G0 64 KiB Flash algorithm.**Please use OpenOCD for command line burning.**(`interface/cmsis-dap.cfg` + `target/stm32g0x.cfg`, 4MHz), the UV4 command line has a false success problem of "exit code 0 but no actual erasure". Real machine programming and collinear communication have been verified, see the record `VALIDATION.md`.

Hardware-less host testing using gcc (WinLibs `mingw64`, it can be installed anywhere, MinGW-w64) compiles C use cases; the host computer tool depends on Python 3.8+, pyserial (curve function requires matplotlib in addition), see the list `Tools/requirements.txt`.

Arm license check reports "assigned to another user" when using a different user identity in the native Codex sandbox; the license check succeeds under the actual user identity. The difference does not require regular users to change activated licenses, nor does it involve cracking or replacing tools.

## File integrity

`Drivers/CMSIS/dependency-hashes.json` Record the SHA-256 of the currently included CMSIS, startup code and sensor driver files to facilitate identification of changes during subsequent upgrades. ST source commit metadata see `Drivers/CMSIS/Device/ST/STM32G0xx/source-commit.json`.
