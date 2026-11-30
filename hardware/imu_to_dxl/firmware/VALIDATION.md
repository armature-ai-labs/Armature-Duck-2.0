# Firmware verification record

Object: imu_to_dxl 0.2.0 (Freetech protocol), STM32G031F8P6 + LSM6DSV16X. Records for 0.1.0 (Dynamixel 2.0) remain behind.
This page distinguishes between desktop testing and real hardware results.

## 0.2.0 · Feetech Protocol (2026-09-22)

Only the protocol layer has been changed (`protocol.c/.h`, `control_table.c/.h`, `main.c` interface,`board_reboot`, version number); the IMU, board-level initialization, startup file and Keil project have not been changed.

| Project | Result |
|---|---|
| Keil MDK 5.41 + Arm Compiler 6.22 rebuild | 0 errors, 0 warnings (`-Wall -Wextra`) |
| Flash | 10,724 / 65,536 bytes (11,612 for 0.1.0: CRC16 and byte padding no longer needed) |
| RAM, including 2 KiB stack | 4,664 / 8,192 bytes |
| HEX decoding image SHA-256 | `66bc7c532f5a1ad87e3dfff71a4b51f8c4f20840a8f62436874fa5b7c665938e` |
| MAP check | `sample=0x2000006C`(60 bytes, imu.o),`tick_ms=0x20000A34`(4 bytes, board.o);`tools/servo-web/imu_bridge.py` Updated as per this and reviewed with its own MAP verification logic |

| Desktop test (MSVC, no hardware) | Result | Cover |
|---|---|---|
| Protocol C Test `Tests/protocol_test.c`(rewrite) | 104 checks, 0 failures | Bus protocol §10 test vector byte-by-byte comparison, response to each command, sync_read queuing (waiting for pre-order response / skipping offline equipment / canceled by other traffic / transaction timeout), list verification, checksum resynchronization, false frame header in the payload, byte gap, response yield and expiration, timestamp wraparound |
| Mutation Test | 9/9 human-implanted bugs were caught | ERROR byte, queuing, resynchronization, broadcast PING, giving way, length identification, T_resp, skipping gaps, treating master control instructions as pre-order responses |
| Register C test `Tests/control_table_test.c`(rewrite) | 32 checks passed | Block layout, not ready all 0s, status bits BIT0–3, BIT3 across read count and IMU reinitialization, diagnostic area, out of bounds |
| IMU C simulation test | 16 scenes passed | unchanged |
| **True protocol code on analog bus** `Tests/bus_sim_test.py` | **24/24** | protocol.c + control_table.c compiled into DLL, linked to `sim_bus` In the middle of the 15 analog servos,`tools/imu200/imu200.py check` The master control criteria have all passed (the count per frame is +2~3, the maximum length of the 12-byte window is the same 3~4 frames, and about 75/80 frames will be accepted by the master, with slight differences each time); other devices poll the firmware microseconds when talking and the bus is empty,**0 times of chatter**; The sync_read of 16 devices on the virtual bus p99 is about 3.9 ms (the simulated servo T_resp takes 30 µs; the check's own "transaction time" is measured by the Python wall clock, which is not included in the simulation); the T_resp of the protocol logic is 50 µs (the CPU time is not counted); 200 is in the middle and the response sequence is correct when the device in front is not online; debugging platform `--imu-bus` Poll live |

**Review (subagent, 2026-09-22)**: protocol.c No questions were found that would be sent at the wrong time or should be answered or not. Modified according to the review: ① When queuing, the 5th byte is the frame of the command code, which is not counted as a pre-sequence response (when the main control sends the same length command to the previous servo without waiting for the board, it will cause a packet collision, which only occurs during debugging); ②`board.c` The receive interrupt is cleared only when it overflows, and the noise/frame error is only counted (originally a noise flag will lose the entire tick) - this is a register-level change,**The host test cannot cover it, so it needs to be tested on the real bus.**; ③ The analog bus test adds call grabbing detection and switches to virtual bus time.

**Real board (original development board, ST-LINK/V2, 2026-09-22)**: CubeProgrammer is programmed and read back and the verification is passed; after power off and restart, pyOCD reads RAM: WHO_AM_I=0x70, ready=1, about 121 Hz, SPI/FIFO/quaternion error 0; the protocol context is idle, and the transceiver count is all 0 (the bus is not connected).**The real bus, servo, T_resp actual measurement, and DE release timing have not been tested yet.** Note: The board is currently version 0.2.0 before the review. To use the SWD/J-Link observer, you must first re-burn the HEX in the repository (the observer only recognizes this version according to the hash).

Note: After the G0 blank chip is burned for the first time, the software reset will enter ST’s own Bootloader (`FLASH_ACR.EMPTY` Only updated when power is on), the user program will not run until the power is turned off and restarted. See the "Travel Record" in the repository.

---

The following is the record for 0.1.0 (Dynamixel Protocol 2.0).

## Precompiled baseline (2026-09-15)

| Project | Result |
|---|---|
| Keil µVision 5.43.1 + Arm Compiler 6.24 Rebuild | 0 errors, 0 warnings |
| `Tools/build.ps1` CLI build | Success; with project BIN/HEX from this entry |
| Flash | 11,612 / 65,536 bytes |
| RAM, including 2KiB stack | 5,096 / 8,192 bytes |
| Static data | 3,048 bytes |
| Initial stack pointer | `0x20002000` |
| SysTick / USART1 / USART2 vector | Valid Flash Thumb entry |

This directory retains the corresponding source code and a `Build/imu_to_dxl.hex`. Decode from HEX `0x08000000` Starting from 11,612 bytes
Flash image, its SHA-256 (same as original BIN):

`69bdaea7224900addd6eb5bd28001e26e07073c129383d9c1ece380d2bfce19a`

Original MAP review obtained `sample=0x20000064`, size 60 bytes;`tick=0x20000BE0`, size 4 bytes.
This layout only applies to the above image.`tools/servo-web` The J-Link observer gets the Flash baseline from HEX and strictly verifies it,
Do not rely on submitted BIN/MAP, nor accept arbitrary recompilation products.
Can still be generated during development `.axf` Breakpoint debugging and use local `.map` Check symbols; read layout and check values should be re-examined after modifying the firmware.

## Desktop test (2026-09-15)

| Test | Result | Cover |
|---|---|---|
| Protocol C Test | 106 checks, 0 failures | CRC, byte stuffing, damaged packets, acknowledgment sequence, read-only fields, timeout/wraparound, boundary/noise recovery |
| IMU C simulation test | 16 scenes passed | Identity error, missing parts, configuration readback failure, FIFO, floating point boundaries, data freeze, automatic recovery, snapshot expiration |
| Register C test | 14 items passed | little endian, signed boundaries, diagnostic mapping, out of bounds, read-only protection, limited commands |
| Python collection tool test | 4 passed | Known Ping Frames, Padding, Diagnostic Decodes, Illegal Gestures |

Available `Tools/test.ps1` Repeat host test; requires own MSVC and Python. SPI/FIFO testing uses simulated registers and timing and does not represent electrical acceptance of the bus and sensors.

After the release and consolidation on 2026-09-21, the above four sets of tests were re-run using the explicitly passed in MSVC environment. The results still showed that 106 protocol checks, 16 IMU scenarios, 14 register checks, and 4 Python tests all passed. Also check the PowerShell/Python script syntax and errors when a compiler is missing; the firmware is not recompiled and the hardware is not connected. The HEX check value is consistent with the original shared package.

Review moved to PR #32 on the same day `hardware/imu_to_dxl/firmware/` After that, run again from the new path
`Tools/test.ps1`, all the above four sets of tests passed; two PowerShell script syntax and two Keil project relative path checks passed.
Migration did not change Core, Drivers, Startup, tests, build tools, and HEX; no recompiling or connecting to the real board was done.

## Merged into serial port debugging station (2026-09-21)

- Move the firmware to this directory and re-run it. `Tools/test.ps1`: 106 protocol checks, 16 IMU scenes, 14 register checks, and 4 Python tests all passed; no firmware was recompiled or burned.
- `tools/servo-web/selftest.py`: All passed, the original protocol-level servo simulation test is retained.
- `python -m pytest test_imu_bridge.py test_imu_server.py`: 45 tests and 59 sub-scenarios passed, including HEX parsing/verification, RAM and probe protection, the same WebSocket sending the servo and IMU at the same time, IMU not enabled, life cycle and unified logs.
- `node --test test_imu_attitude.cjs`: 13 items passed, covering the default Y+90° installation direction, quaternion zeroing/original attitude, data expiration and disconnection.
- The browser starts with `--fake --imu-demo` Verify the same model: the simulated No. 30 joint is adjusted from 2048 to 2300, and the IMU trunk posture continues to update when it is read back to 2297; the installation direction, original posture, zeroing, and IMU classification logs are normal. After stopping the service, the disconnection and frozen attitude are displayed; when restarting without IMU parameters, the panel is hidden and the original debugging station shows that the 15/15 analog servo is online. No real servos or real boards are used.
- J-Link DLL calling, SWD speed and sensor sample decoding follow the previous implementation; under the new path, the Flash is decoded from the unique HEX, the fixed hash is bound to the RAM layout of the original MAP review, and the real board Flash is still compared after connection.
- The above is a non-hardware regression check, and it has not been verified that the real servo and the real IMU are running at the same time, the axial installation on site or the balance of the whole machine has not been verified.

## Original development board verification (2026-09-20)

- J-Link 100kHz SWD connection, firmware burning and readback verification passed; Keil can stop at `main`.
- 64MHz system clock and IMU sampling verified; WHO_AM_I=`0x70`, ready=1, SPI/FIFO error count is 0.
- The browser can read the real posture through J-Link and refresh at about 20Hz. The reference voltage is about 3.29V; this is not an input current, ripple or temperature rise measurement.
- It has been observed that J-Link 9.78 will restart the on-board program; resetting the web page only changes the display reference and does not write the calibration parameters.

The above results only belong to the original development board. Other boards still require their own wiring and first power-on inspection.

## Acceptance not completed yet

- The external single-wire half-duplex bus and servo have not been tested yet: USART baud rate error, DE release timing, level, collinear anti-interference and worst-case response delay all need to be verified on site.
- 0.2.0 Implemented 15-byte Feetech protocol contract at address 56, on the analog bus `tools/imu200` Acceptance passed; still need to run on the real board `imu200.py check --port`, and first measure the T_resp of the Feetech servo (bus protocol §5).
- Installation coordinates, temperature drift, long-term convergence of SFLP, stack high water level, watchdog recovery and long-term stability still require special testing.
- Before formal movement, the main control needs to read the diagnostic status and process data expiration; returning the single board to the all-zero attitude does not mean that the entire machine has the ability to automatically stop.

Does not claim to have completed stand-up, motion, or Flying True bus acceptance.
