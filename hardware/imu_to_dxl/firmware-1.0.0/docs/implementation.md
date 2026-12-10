# Implementation Principle

This article explains the internal design of IMU Banfeite FT-SCS firmware (v1.0.0): protocol frame machine, SYNC READ ranking anti-collision,
Half-duplex physical layer, IMU data link and register map. Suitable for reading during transplantation, secondary development and troubleshooting.

---

## 1. System positioning and overall architecture

### 1.1 Positioning

- Hardware: STM32G031F8P6 (64MHz Cortex-M0+, 64KB Flash / 8KB RAM) + LSM6DSV16X 6-axis IMU.
- Role: One on the FT-SCS single-wire bus**Slave (ID=200)**, in line with Feetech servo (ID 2, 3...),
  1Mbps, 8N1, half-duplex.
- Data Contract Alignment GitHub `pollen-robotics/microduck` duck-control (RK3566 side):
  Gyroscope three-axis + SFLP floating point quaternion x/y/z (w restored by host), 50Hz SYNC READ read.
  This project does not run the Duck attitude algorithm, nor does it install rotation - the rotation is completed by the upstream duck-control.
- Bare metal (no RTOS), all protocol logic runs in the main loop; the ISR is only responsible for storing bytes with timestamps into the ring buffer.

### 1.2 Source file layering

| File | Responsibilities |
|---|---|
| `Core/Src/board.c` / `board_config.h` | Clock (HSI16→PLL 64MHz), USART2 bus, USART1 log, SPI1, timer microsecond time base, IWDG, half-duplex transmit and receive, receive ring buffer with timestamp |
| `Core/Src/protocol.c` / `.h` | FT-SCS frame parsing, verification, command distribution, SYNC READ sequential response state machine (~410 lines, no third-party code) |
| `Core/Src/control_table.c` | 256-byte register view: IMU snapshot packaging, diagnostic block, writable marker / IMU reinitialization command |
| `Core/Src/imu.c` | LSM6DSV16X configuration, FIFO emptying, SFLP attitude analysis, 120Hz sampling, failure detection and automatic recovery |
| `Core/Src/main.c` | Main loop scheduling: frame reception → protocol polling → IMU polling → log, protocol traffic priority |
| `Drivers/LSM6DSV16X/` | ST official register driver (only register definition layer) |

Data flow:

```
LSM6DSV16X ─SPI 2MHz─► imu.c FIFO/SFLP ─► imu_snapshot_t
                                              │ (Read in the main loop, no tearing)
USART2 ISR ─► 256B Ring buffer(belt µs timestamp) ─► protocol.c ─► control_table_read ─► Reply frame
                                              ▲
                                         proto_poll Emitted when there is no bus activity
```

---

## 2. FT-SCS protocol implementation

### 2.1 Frame Format

```
Request:  FF  FF  ID  LEN  INST  P_1 ... P_n        CK
Answer:  FF  FF  ID  LEN  ERR   D_1 ... D_d        CK
        └─Head─┘  └── LEN = 1(INST/ERR) + Parameters/Number of data bytes + 1(CK) = Chief-4 ──┘
```

- Total frame length = 4 + LEN bytes.
- Checksum (single-byte complement sum):

  `CK = ~( ID + LEN + INST/ERR + Σ(Parameters/Data) ) & 0xFF`

  Only the bytes starting from ID are covered, excluding two `0xFF` Frame header.
- Broadcast ID = 254 (0xFE); legal slave ID = 1..252.

Verification vector (can be used for transplant self-test):

| Frame | Byte |
|---|---|
| PING ID200 request | `FF FF C8 02 01 34` |
| PING response (ERR=0) | `FF FF C8 02 00 35`(note that the response CK is different from the request) |
| READ 56/12 request | `FF FF C8 04 02 38 0C ED` |
| READ 12-byte response | LEN = 12 + 2 = 14 |

### 2.2 Instruction Set

| INST | Name | Parameters | Answer |
|---|---|---|---|
| 0x01 | PING | None | Only unicast response empty status;**Broadcast PING Silence**(The servo on the bus will answer, and the IMU will not join in the fun) |
| 0x02 | READ | addr(u8), count(u8) | ERR + count bytes; count 1..128, addr+count ≤ 256; broadcast not accepted |
| 0x03 | WRITE | addr(u8), data… | Unicast back ERR; broadcast silence |
| 0x82 | SYNC READ | addr, count, id… (sent to broadcast) | Each slave responds in the order of the list |
| 0x83 | SYNC WRITE | addr, dlen, [id, dlen bytes]… | Silent execution, no response |
| Others | — | — | Always discard silently |

Reg Write/Action/Bulk, no Flash write, ID and baud rate are not implemented.**Fixed and cannot be changed**(Writing 5/6 returns an access error),
**No return delay**(Response to immediate scheduling). Error codes are compatible with Feetech semantics: 1 RESULT, 2 INSTRUCTION, 3 CRC,
4 RANGE, 5 LENGTH, 6 LIMIT, 7 ACCESS.

Frame size guardrails:`PROTO_MAX_READ=128`; Maximum acceptable LEN = 132 (128 data READ response LEN = 130,
128-byte single segment SYNC WRITE LEN=132). A larger LEN is immediately considered noise to avoid swallowing up the entire subsequent bus traffic.

### 2.3 Receive state machine (proto_feed, called per byte)

1. Search for two consecutive `0xFF`; Allow redundant leading FF; ID=0/255 determines malformation and restarts the search.
2. After receiving LEN, immediately calculate the length of the entire frame (4+LEN), and then collect it according to the length - do not look for the frame header in the data.
3. The checksum is correct after collecting everything → `rx_packets++` → `execute()`; Error → `checksum_errors++`,
   And sweep back from the end of this frame `0xFF`, try to rescue the next frame header nested in the error short frame (resynchronization).
4. The interval between bytes exceeds 1500µs (`PROTO_BYTE_TIMEOUT_US`) discard half frame, counting `receive_timeouts`.
5. **timestamp using ISR enqueuing time**(not the time taken out by the main loop) to ensure the time accuracy of ranking judgment.

### 2.4 Transmission and "Bus Idle" Principle

Answer first `tx[]` Assemble frames and mark schedule (`schedule_reply`), actually sent in `proto_poll()`:

- `pending=1`(can be sent at the point): only if `rx_length==0`(No frames currently being received) and
  Not more than 2000µs from the scheduled time (`PROTO_REPLY_EXPIRY_US`), otherwise give up this round (give way to avoid).
- `pending=1` Once any new bytes are received during the period, cancel immediately (`cancelled_replies++`)——
  Any other device opening means that the bus no longer belongs to you.
- The main loop is calling `proto_poll` **before**Empty the receiving ring buffer first, which is the prerequisite for the above judgment to be true.

---

## 3. SYNC READ sequence response and collision avoidance (core mechanism)

### 3.1 Problem: Shared bus without slot tokens

FT-SCS’s SYNC READ one frame with complete ID list (e.g. `[2,3,200]`), each slave can see all IDs,
The response requires "in order of the list, without collision." But the protocol doesn't have any explicit tokens: the hosts don't name them one by one,
The slave machine can only judge "it's my turn" by itself.

The method of Feetech servo firmware (actually measured 3.46) is**Predicted time slot**: It does not wait for the previous device to respond.
Instead, it starts sending its own response in advance "about +180µs from the beginning of the previous frame". The IMU board must coexist with this behavior.

### 3.2 Ranking state machine

The firmware traverses the ID list to find its own position i (`protocol.c` SYNC READ distribution, ca. L260-263):

- **i is the first one (i==2, 1st in the list)**: `schedule_reply(preceding=-1)` → `pending=1`,
  Schedule sending immediately.
- **Not first**: Remember "previous ID" = the ID in front of you in the list,`pending=2`.
  Later in `execute()` inside**Sniffing the bus**: Only frames from the preceding ID that are verified to be valid are seen.
  Just put it `pending=2 → pending=1`("The previous device has already sent, it's my turn").
  - 25ms(`PROTO_TRANSACTION_TIMEOUT_US`Did not wait for the legal frame of the previous device within ) → give up this round,
    Avoid looting.
  - During the waiting period, if you see a new host frame sent to yourself or broadcast → the current round is invalid (a new round of transactions begins).

Legal ID list requirements: at least 1 ID, all 1..252, no duplicates allowed; if the list is malformed, it will not respond even if it contains itself.

### 3.3 Measured collisions and hard sorting rules

| Host list | IMU success rate (30 rounds) | Description |
|---|---|---|
| `[200, 2, 3]`(IMU first) | **3/30** | The servo opens +180µs ahead of the start of the IMU frame, just hitting the IMU checksum byte. |
| `[2, 200, 3]`(median) | 30/30 | IMU hears the ID2 legal frame before sending it |
| `[2, 3, 200]`(last position) | 30/30 | Same as above, preceding=3 |
| `[200]`(alone) | 30/30 | No follow-up servo, no collision |

**Conclusion: The host must place ID 200 after all servos (middle/last position), or in a separate group; the first position is prohibited.**
This project `bus_monitor.py` Hengyong `[servo..., 200]`, `imu_monitor.py` List only `[200]`.
(In history, artificially adding 506µs slot delay was tried, but it was worse and has been removed.)

### 3.4 50Hz time budget (why not a time bottleneck)

1Mbps, 10 bits per word (1 start + 8 data + 1 stop):

- SYNC READ request (based on 3 devices, 11 bytes) ≈ 110µs;
- Each 12-byte data response (18 bytes) ≈ 180µs;
- Total occupied space of three devices in one round ≈ 110 + 3×180 ≈ **650µs**, the 20ms period relative to 50Hz only occupies **3.3%**.

Huge margin - the real constraint is not insufficient time, but the electrical collision caused by the "predictive sending" of the servo.
So the solution is to sort + sniff to give way, not to compress the slots.

---

## 4. Half-duplex physical layer

The board uses a transceiver buffer to connect a single-wire bus (see `board.c board_bus_send`):

- **PA1 = 1OE# (direction enable, active low)**: Pull the driver bus low before sending, and pull it high to release after sending.
- **PB7 = RX_EN**: pulled low during sending,**Suppress the local echo**(otherwise the frame sent by yourself will be received);
  PA3 receive pull-up hold.
- Transmission process (turn off USART2 interrupt protection critical section):
  1. Check again for no bus activity before sending (`BUSY/RXNE/ORE/FE/NE/PE` Full clear, ring buffer is empty),
     If there is any activity, the launch will be abandoned. `tx_busy_drops`(Never overwrite bytes being received);
  2. PB7 suppresses echo → clears TC flag → pulls PA1 low;
  3. Write TDR byte by byte, finally**Wait for TC (transmission completed, including the last stop bit)**instead of TXE;
  4. Release PA1 and resume reception; with timeout protection (upper limit calculated in bytes), timeout count `tx_timeouts`.
- Receive: USART2 interrupt is entered into the 256-byte ring buffer (power of 2) byte by byte, and the microsecond timestamp is recorded;
  Overflow meter `rx_overflows`(Do not overwrite old data); Hardware error calculation `uart_errors` and report `bus_fault`,
  The main loop is adjusted accordingly `proto_reset_receiver()` Reset frame machine.

This timing of "framing - waiting for idle - atomic transmission - waiting for TC - release" ensures that the response appears completely on the line.
And it will not pollute each other with incoming frames and local echo.

---

## 5. Register map (ID 200)

All multibyte integers**little endian**. 0..9 are owned by the protocol layer (read-only, fixed value); the rest are packaged on the fly by control_table.

### 5.1 Identity and configuration area (0..9)

| Address | Length | Content |
|---|---|---|
| 0..1 | 2 | Model 0x4D44 (little endian: 44 4D) |
| 2 | 1 | Firmware version = 1 |
| 5 | 1 | ID = 200 (fixed) |
| 6 | 1 | Baud rate code = 0 (Free code 0 = 1Mbps, fixed) |
| 9 | 1 | Return delay = 0 (immediate response) |
| 3,4,7,8 | — | Reserved, read 0; 0..9 whole area read-only |

### Fast block since 5.2 56 (co-located with servo status block, core of SYNC READ 56/12)

| Address | Length | Content | Range/Coding |
|---|---|---|---|
| 56,58,60 | 3×i16 | Gyroscope gx,gy,gz (sensor axis raw count) | ±500 dps, **17.5 mdps/LSB** |
| 62,64,66 | 3×u16 | Quaternion qx, qy, qz (**IEEE-754 fp16**, SFLP raw output) | w Host recovery |
| 68,70,72 | 3×i16 | acceleration ax,ay,az | ±4g, 0.122 mg/LSB |
| 74 | 1 | sample_count low byte | — |
| 75 | 1 | Status flags: bit0 ready, bit1 configured, bit2 error | — |
| 76 | 1 | WHO_AM_I = 0x70(112) | — |
| 77 | 1 | IMU error code (see imu.h enumeration) | — |
| 78 | 1 | Clock status | — |
| 79 | 1 | Watchdog enable = 1 | — |
| 80..83 | u32 | sample_count (number of SFLP records accepted, number of non-host reads) | — |
| 84 | 1 | **user_marker, the only freely readable and writable RAM byte**(No LED on board) | — |
| 240 | 1 | Write 0xA5 → Request to reinitialize IMU; other access denied | — |

**Why the fast block is placed at 56**: Feetech servo provides position/speed/load/voltage/temperature/motion status at the same address 56
(pos i16, spd i16 include direction bit, load i16, voltage at 62 is 0.1V, temperature 63, moving 66).
So the host**one `SYNC READ 56/12`** You can take away the IMU's gyro+quaternion and the status of each servo at the same time.
The device type is distinguished by ID (200 is IMU, the rest are decoded by servo). The content of the IMU block is inherited from the microduck
Old DXL2@124 data blocks (gyro + SFLP xyz), host data contract unchanged.

### 5.3 90..185 diagnostic block (24×u32, 96 bytes, revision 1)

imu_probe reads 90/96 on acceptance. Healthy system critical counters should be permanently 0 or simply reflect real events monotonically:

| Offset | Counter | Offset | Counter |
|---|---|---|---|
| 90 | gyro_count | 138 | malformed_packets |
| 94 | accel_count | 142 | rx_timeouts |
| 98 | uptime_ms | 146 | rx_packets (legal frames) |
| 102 | gyro data age ms | 150 | tx_packets |
| 106 | quaternion age ms | 154 | canceled_replies (number of give way) |
| 110 | spi_errors | 158 | reset_flags |
| 114 | fifo_overflows | 162 | clock_hz(64000000) |
| 118 | invalid_quaternions | 166 | tx_timeouts |
| 122 | recovery_count (number of IMU restarts) | 170 | log_dropped (log lost lines) |
| 126 | rx_overflows (ring buffer overflow) | 174 | Diagnostic table version = 1 |
| 130 | uart_errors | 178 | tx_busy_drops (abandon transmitting when busy) |
| 134 | checksum_errors | 182 | reserved(0) |

`control_table_read` Each call constructs a 256-byte all-zero table on the stack, takes an IMU snapshot and packages it as a whole.
Therefore, the data obtained by a READ will not be torn naturally (the collection and callback are in the same main loop, without concurrency).

---

## 6. IMU data link (imu.c)

1. **SPI1, mode 3, 2MHz**(PCLK/32); Configure LSM6DSV16X: Gyro/Acceleration ODR 120Hz,
   Gyro ±500dps, acceleration ±4g, turn on FIFO and SFLP (Sensor Fusion Low Power) attitude output.
2. **120Hz sampling, 50Hz consumption**: There are more than 2 sensor updates in each host cycle (20ms),
   `imu_poll` Empty the FIFO (budget 16 frames) at a time, take the latest valid record, and naturally resist jitter.
3. **Quaternion encoding**: Directly adopt the IEEE-754 half-precision (fp16) qx/qy/qz output by SFLP;
   Host side restores non-negative `qw = sqrt(max(0, 1 - qx² - qy² - qz²))`. The firmware only transmits 3 components to save bandwidth.
   Sign convention is held by upstream duck-control.
4. **Ready/failed semantics**:
   - gyro with quaternion bytes not ready**All zeros**(not-ready flag inherited from upstream),
     Acceleration and counters can still be read for diagnostic purposes;
   - gyro/quat data age exceeds 100ms, it is judged as stale; FIFO, SPI, WHO_AM_I, configuration, quaternion legality
     Each has its own error code(imu_error_t).
5. **Automatic recovery**: After failure, press 1000ms to back off and go through the reset → WHO_AM_I → configuration process again.
   Startup timeout 1500ms; recovery does not clear the life cycle counter,`recovery_count` Record number of times.
   It can also be written by the host 240=0xA5 or the log port press `r` Actively request reinitialization.
6. The main loop is only executed when "no instructions are being received and no response is pending" `imu_poll`, protocol traffic has absolute priority.

---

## 7. Main loop and engineering details

```c
board_init(); proto_init(..., control_table_read/write, send_packet); imu_init();
for (;;) {
    if (board_bus_take_fault()) proto_reset_receiver();      // UART Reset frame machine after failure
    while (board_bus_pop(&byte, &ts)) proto_feed(..., ts);   // Empty first RX(Use enqueue timestamp)
    proto_poll(now_us);                                      // Launch only when the point is reached and free.
    if (rx_length==0 && pending==0) {                        // Use the sensor only when the protocol is idle/Log
        imu_poll();
        Process log port command(s/l/r/?); Print status line every second;
    }
    board_watchdog_feed();                                   // IWDG
}
```

- The log goes to independent USART1 (115200), with a 512B send ring buffer; log congestion only counts `log_dropped`,
  Never block the protocol. DAP-Link CDC requires DTR/RTS to be pulled high to have output.
- IWDG normally open (`BOARD_ENABLE_WATCHDOG=1`); Clock HSI16→PLL 64MHz, does not rely on external crystal oscillator mounting.
- All build-time board-level options are concentrated in `board_config.h`(Baud rate, RX_EN pin, SPI rate, log exchange, etc.).
- Build:`Tools/build.ps1` Adjust ArmClang command line, the product and build.json are in `Build/`;
  Linker script `MDK-ARM/imu_to_dxl.sct`. Keil only retains a set of DAP projects (`imu_to_dxl_dap.uvprojx`).

---

## 8. How host tools reuse the same contract

`Tools/` The following Python tool is a reference implementation of the protocol and can be directly referenced by self-developed hosts:

- `imu_monitor.py` Export frame primitives `ft_frame() / checksum() / build_sync_read() / parse_reply()`;
  Parse slices `body = buf[2 : 4+len]`, step by 4+len, strictly corresponding to the firmware frame machine.
- `bus_monitor.py` A broadcast SYNC READ 56/12, list `[servo..., 200]`, 20ms period;
  The target location is sent uniformly with a broadcast SYNC WRITE 0x83 (addr 42, 2B).
  Automatic write-by-write fallback for servos that do not respond to SYNC WRITE; clear the parsing buffer and serial port input buffer before receiving each round of frames.
  Prevent late frames from polluting the next round.
- Host side data decoding: gyro×0.0175 to get dps; restore qw after fp16→float32;
  ready/whoami/age and diagnostic counters for health determination.

When porting to RK3566 or other controllers, two hard conventions must be followed at the same time:
**(1) SYNC READ list ID 200 is placed after the servo; (2) gyro 17.5mdps/LSB, quaternion fp16, qw host recovery.**

---

## 9. Testing and Validation Policy

No hardware host test (`Tools/test.ps1`, gcc compiled C use case):

- `Tests/protocol_test.c`: 93 assertions - framing/check vector, PING/READ/WRITE,
  SYNC READ first immediate response/non-first sniff response/first missing timeout skip/new frame invalidation, malformation and timeout recovery,
  Broadcast PING silently etc.;`proto_context` Only 1104 bytes.
- `Tests/control_table_test.c`: 18 register maps and bounds checks.
- `Tests/imu_test.c`:16 IMU scenes (with `Tests/imu_board/board.h` pile),
  Overwrite FIFO/SFLP/failure recovery.
- `Tests/probe_test.py`: Probe offline decoding 9 items.

Actual machine acceptance data (2026-09, Feetech firmware 3.46, 8.0V, 1Mbps): probe 249/250 (single instantaneous timeout),
imu_monitor 251/251 has zero errors, bus_monitor has no demo 598/598, demo 741/741 and no rollback.
