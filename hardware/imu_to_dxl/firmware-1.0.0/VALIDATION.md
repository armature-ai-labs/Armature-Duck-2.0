# Firmware verification record

Object:**imu_to_dxl 1.0.0 (FT-SCS version) / STM32G031F8P6 + LSM6DSV16X**.
Verification date: 2026-09. Including host test, actual compilation and burning and real machine collinear test.
This version has been fully migrated from Dynamixel 2.0 to FT-SCS, and old version records no longer apply.

## 1. Compile

| Project | Result |
|---|---|
| ArmClang (Keil MDK, C:\Keil_v5) CLI build `Tools/build.ps1` | Success, 0 errors |
| Keil Engineering | Only one set of DAP is reserved `MDK-ARM/imu_to_dxl_dap.uvprojx` |
| Flash(Code + RO + RW) | **10,920 / 65,536 bytes**(10.66 KB) |
| RAM (RW + ZI with 2 KiB stack) | **5,092 / 8,192 bytes**(4.97 KB) |
| Build product | `Build/imu_to_dxl.hex/.bin/.axf/.map` + `imu_to_dxl.build.json`(including SHA256) |
| Burn | OpenOCD + CMSIS-DAP, `program ... verify reset exit`, verify OK |

Note: UV4 command line burning will be falsely successful (exit code 0 but not actually erased), and burning is subject to OpenOCD.

## 2. Hardware-free host test

`Tools/test.ps1`(gcc, WinLibs mingw64) Actual execution and passing:

| Test | Result | Main coverage |
|---|---|---|
| `Tests/protocol_test.c` | **93 checks, 0 failures**(proto_context 1104 bytes) | Feetech framing/check vector (PING, READ 56/12), PING/READ/WRITE, broadcast PING silence, SYNC READ first answer immediately, non-first answer after sniffing the previous legal frame, first missing 25ms timeout skip, new host frame invalidation, malformation/byte timeout recovery, LEN boundary and noise resynchronization, read-only area protection |
| `Tests/control_table_test.c` | **18 passed** | little endian encoding, gyro/fp16/acceleration packaging, flags/whoami, diagnostic block 24-word mapping, out of bounds, 0..9 read-only, 84 marker, 240=0xA5 |
| `Tests/imu_test.c` | **16 scenes passed** | WHO_AM_I error, configuration readback failure, FIFO/SFLP, fp16 boundary (negative zero sentinel), data freeze judgment stale, automatic recovery, no poll snapshot expiration |
| `Tests/probe_test.py` | **9/9 passed** | Probe frame construction, 56/40 + 90/96 block decoding, 24 diagnostic field names, illegal gesture processing |

## 3. Real machine communication test

Environment: Half-duplex adapter COM6 (1Mbps); IMU ID=200; Feetech servo ID 2, 3 (firmware 3.46, 8.0V).

| Tools/Scenarios | Result |
|---|---|
| `imu_probe.py` Unicast polling (56/40 + 90/96 diagnostic block) | **249/250**(only 1 instant timeout, 0.4%), exit code 0 |
| `imu_probe.py --sync`(Single ID broadcast SYNC READ) | Normal, all ready=1 |
| `imu_monitor.py` 50Hz SYNC READ 56/12 (list [200]) | **251/251, zero parity error, zero timeout** |
| `bus_monitor.py --no-demo`(a SYNC READ read [2,3,200]) | **598/598 = 100%** |
| `bus_monitor.py` demo (SYNC READ + broadcast SYNC WRITE target location) | **741/741 = 100%, no write-by-write rollback** |
| `servo_tool.py scan/read/test/write` | The servo and ID200 are recognized normally (model=0x4D44, fw=1) |
| Exit automatic torque off | Normal (write 40=0 for the servo enabled by demo) |

## 4. SYNC READ ranking measurement (key conclusions)

30 rounds × multiple ID sorting (Fute servo firmware 3.46, 1Mbps):

| SYNC READ list | IMU response | Conclusion |
|---|---|---|
| `[200,2,3]`(IMU first) | **3/30** | The servo is predicted to send +180µs from the beginning of the previous frame, bumping the IMU checksum byte |
| `[2,200,3]`(median) | 30/30 | Reply after sniffing ID2 legitimate frame |
| `[2,3,200]`(last position) | 30/30 | Reply after sniffing ID3 legitimate frames |
| `[200]`(alone) | 30/30 | No collision |

The conclusion is solidified into hard rules:**The host must place 200 after the servo or in a separate group, and is prohibited from being the first.**
50Hz period 20ms, three-device bus taking ~650µs (request ~110µs + each reply ~180µs), margin 3.3%,
The bottleneck is electrical collisions rather than time budget.

## 5. Board level observation

- Boot log banner `imu_to_dxl 1.0.0 | STM32G031F8 | FT-SCS ID=200 1000000 8N1`;
  Cycle status line `ready=1 id=0x70 ... ck=0`, the gyro/quaternion changes with the rotation of the hand.
- DAP-Link CDC log (COM5, 115200) must have DTR+RTS pulled high to have output.
- Diagnostic counts such as spi/fifo/uart/checksum do not increase during long-term stable operation (see diagnostic blocks 90..185 for details).

## 6. Boundaries of testing

The host C test uses simulated registers/time piles, which is not equivalent to the actual chip test; the actual machine communication test covers
Collinear ranking, read-write and demo linkage, but not covered: long-term (hour-level) continuous operation, extreme temperature/voltage,
Attitude joint adjustment, SFLP bias and temperature drift under complete machine load. Before formal joint debugging, complete acceptance should still be carried out according to Section 5 of the Instructions for Use.
And the main control combines ready/sampling count/age to achieve failure parking.
