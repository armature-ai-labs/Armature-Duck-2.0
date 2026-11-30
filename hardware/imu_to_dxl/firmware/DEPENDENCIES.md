# Firmware dependencies and build tools

The chip and sensor driver source code required for compilation has been saved in this directory. The driver does not need to be downloaded online during build; Keil, Arm Compiler, device support packages and debugger tools need to be legally installed by the user. Temporary products are located in the project `Build` Directory.

| Component | Fixed source | Licenses and local changes |
| --- | --- | --- |
| CMSIS Core 6.2.0 | [ARM-software/CMSIS_6 v6.2.0](https://github.com/ARM-software/CMSIS_6/tree/v6.2.0) | Apache-2.0; only includes the header files required by Cortex-M0+ and Arm Compiler 6, the content has not been modified; license `Drivers/CMSIS/LICENSE` |
| STM32G0 CMSIS Device v1.4.5 | [STMicroelectronics/cmsis-device-g0](https://github.com/STMicroelectronics/cmsis-device-g0/tree/f576c24e123edf3332988ecd49512c0f35f85186), commit `f576c24e123edf3332988ecd49512c0f35f85186` | Apache-2.0; device header and system source files unmodified; license `Drivers/CMSIS/Device/ST/STM32G0xx/LICENSE.md` |
| STM32G031 startup code | of the same ST commit `Source/Templates/arm/startup_stm32g031xx.s` | The stack is changed from 1024 to 2048 bytes; the heap is changed from 512 to 0 bytes. Vector table, Reset_Handler and weak IRQ name preserving ST implementation |
| LSM6DSV16X PID driver | [STMicroelectronics/lsm6dsv16x-pid](https://github.com/STMicroelectronics/lsm6dsv16x-pid/tree/2808e5cd6b85f91b66758e1dd0faab5f043aba07), commit `2808e5cd6b85f91b66758e1dd0faab5f043aba07` | ST BSD-3-Clause; license, driver original file and source are recorded in `Drivers/LSM6DSV16X/` |
| Keil Device Support Package | Verified version `Keil.STM32G0xx_DFP.2.1.0` | Provide device description, SVD and `CMSIS/Flash/STM32G0xx_64.FLM`; This project also includes the official CMSIS startup file to avoid repeated addition of RTE |
| Arm Compiler for Embedded | Verify version 6.24 (0.1.0), 6.22 (0.2.0, Keil MDK 5.41); ≥ 6.10 to compile CMSIS 6 | Valid tool license required; using Arm Compiler 6, old syntax armasm and MicroLIB, only hiding old assembler deprecation notice A1950W |

## Build entrance

You can use VS Code to edit the source code and execute it in the PowerShell terminal of the firmware directory:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\Tools\build.ps1 -ToolchainRoot 'E:\Keil_v5\ARM\ARMCLANG'
```

Replace the example path with your own Arm Compiler installation directory. The repository does not come with VS Code task configuration.
Build will replace `Build` Firmware in; when only using the posture web page, the firmware provided with the project should be retained. `Build/imu_to_dxl.hex`, no need to recompile.
The repository only retains this precompiled HEX;`.bin/.map/.axf`, build logs and test products are all kept locally and are maintained by `.gitignore` Excluded.

Keil can be opened `MDK-ARM/imu_to_dxl_jlink.uvprojx`(J-Link) or `imu_to_dxl.uvprojx`(ST-LINK), first use to check your own compiler, device package, probe and programming algorithm. The J-Link script sets the SWD speed to the proven 100kHz. Build output `.axf/.hex/.bin/.map`; The CLI script also generates build logs and product SHA-256 manifests.

Two entrances use Cortex-M0+, C11,`-Oz`, software floating point, short enumeration, MicroLIB,`STM32G031xx` and `HSE_VALUE=16000000`.
Link layout: Flash `0x08000000..0x0800FFFF`, data RAM `0x20000000..0x200017FF`, the last 2KiB `0x20001800..0x20001FFF` is the stack, initial SP `0x20002000`. To modify the stack size, you must modify the startup file and scatter file at the same time.

`tools/servo-web` SWD/J-Link observer decodes 10,724-byte image (0.2.0) from HEX, using SHA-256
`66bc7c532f5a1ad87e3dfff71a4b51f8c4f20840a8f62436874fa5b7c665938e`
Bind verified `sample=0x2000006C`(60 bytes) and `tick=0x20000A34`(4 bytes), does not rely on repository submission MAP.
After recompiling, please use local MAP to check the symbols and sizes, and review the new image hash before updating the observer.

## Host Testing and File Integrity

Host C test requires MSVC; please start it first **x64 Native Tools Command Prompt / Developer PowerShell**, run again `Tools/test.ps1 -PythonExe 'own Python path'`. The test portal does not install software or connect hardware.

`Drivers/CMSIS/dependency-hashes.json` Record the SHA-256 of the included driver file; see ST source commit metadata `Drivers/CMSIS/Device/ST/STM32G0xx/source-commit.json`. For construction and real board verification scope, see [VALIDATION.md](VALIDATION.md).
