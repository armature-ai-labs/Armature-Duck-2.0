# servo-web web page host computer usage instructions

Through the servo-web web host computer on RK3566, you can view the IMU attitude and servo status in real time in the computer browser.

---

## 1. Prerequisites

| Project | Request |
|---|---|
| IMU board firmware | Feetech FT-SCS protocol firmware v1.0.0 has been burned (ID=200, 1Mbps) |
| RK3566 | servo-web has been cloned to `/gitclone/microduck-replica/tools/servo-web/` |
| Bus serial port | `/dev/ttyS2`(RK3566 onboard serial port, directly connected to the IMU bus) |
| Network | RK3566 is in the same LAN as the computer (wlan0 IP such as `<duck IP>`) |
| Browser | Chrome / Edge / Firefox (requires support for WebSocket and ES Module) |

## 2. Start the service

### 2.1 SSH or serial port login RK3566

```bash
# Passed SSH(Need to be configured SSH)
ssh root@<duck IP>

# or pass USB Serial console(COM8 @ 1500000 baud)
# Use serial port assistant or Python pyserial Connect, log in root
```

### 2.2 Stop conflicting services

servo-web and robotd will grab `/dev/ttyS2` Bus, robotd must be stopped before starting:

```bash
systemctl stop robotd
```

### 2.3 Start server.py

```bash
cd /gitclone/microduck-replica/tools/servo-web
nohup python3 server.py \
  --port /dev/ttyS2 \
  --imu-bus \
  --host 0.0.0.0 \
  --http-port 8080 \
  > /tmp/servo-web.log 2>&1 &
```

Parameter description:

| Parameters | Meaning |
|---|---|
| `--port /dev/ttyS2` | Bus serial device |
| `--imu-bus` | Enable IMU bus mode (ID 200 is read in the same sync_read as the servo) |
| `--host 0.0.0.0` | Listen on all network cards (allow external access) |
| `--http-port 8080` | HTTP/WebSocket port |
| `> /tmp/servo-web.log 2>&1 &` | Running in the background, the log is written to /tmp/servo-web.log |

### 2.4 Confirm that the service has started

```bash
# View progress
ps aux | grep server.py

# Check the log (should show the bus is open, IMU Enabled)
tail -20 /tmp/servo-web.log
```

Normal log example:

```
[Bus] Open /dev/ttyS2 @ 1000000 8N1
[IMU] Bus IMU Enabled: ID 200 On the same line as the servo sync_read Reading inside (polling only when there is a web page connected to it))
```

## 3. Web access

### 3.1 Open the web page

Visit in your computer browser:

```
http://<duck IP>:8080/
```

> The IP address is based on the actual wlan0 IP of RK3566 and is available. `ip addr show wlan0` View.

### 3.2 Page structure

The page title is "Duck Servo Debugging Bench", from top to bottom:

1. **Connection status**: Green dot in the upper left corner = WebSocket is connected
2. **Servo scanning area**: Click the "Scan" button to scan the bus device
3. **Servo control area**:Torque switch, target position/speed slider
4. **IMU Attitude Panel**(`Torso Posture · IMU`):
   - Mode tag:`Bus · ID 200`
   - Status tag:`Waiting for data` → `Follow in real time`(turns green after receiving valid data)
   - Roll/Pitch/Yaw angle (degrees)
   - Number of samples, reading frequency (Hz), reference voltage (V)
   - Acceleration g (three-axis), angular velocity °/s (three-axis)
   - Error count: IMU/SPI/FIFO
   - Operation button: "Reset current posture display to zero" "Original posture"
   - Installation direction drop-down box (different installation directions are optional)
5. **Posture management area**：Save/load/send preset posture
6. **3D visualization area**: Trunk posture (rotate according to IMU quaternion) + joint posture (rotate according to servo position)
7. **Log area**: Bottom real-time log

### 3.3 Start viewing IMU data

**After the web page is connected, it will automatically start reading IMU data, no additional settings are required.**

After the WebSocket connection is established, the polling cycle of server.py starts automatically, and each frame of sync_read will carry ID 200.
The IMU panel status changes from "waiting for data" to "real-time following", and the angle and sampling data start to be refreshed in real time.

### 3.4 Verify whether the IMU data is normal

In the IMU panel check:

| field | normal value | Exception troubleshooting |
|---|---|---|
| Status label | `Follow in real time`(green) | If "Waiting for data"/"Invalid data" is displayed: Check the power supply of the IMU board and whether the firmware has been burned. |
| Mode tag | `Bus · ID 200` | If the IMU panel is not displayed: confirm that server.py is used `--imu-bus` Parameters |
| Roll/Pitch/Yaw | Changes as the board rotates | The number does not move: check the bus wiring and whether /dev/ttyS2 is occupied |
| Number of samples | Continuously increasing | No increment: No response from the bus, check whether the IMU board is powered on |
| Read Hz | 30~60 Hz | 0 or very low: check if there are other processes occupying the bus |
| Acceleration / Angular Velocity | Three axes have numerical values | Full `—`:validPacket failed, check ready/configured field |

### 3.5 Servo operation (optional)

1. Click the "Scan" button and wait for the scan to complete (about 2 seconds)
2. The online servo list will be displayed in the scanning area
3. Click "Torque On" to enable servo torque
4. Drag the slider to set the target position, or click the preset posture button
5. Click "Torque Off" after the operation is completed

> **Safety Tips**: The servo has retaining force after the torque is turned on. Please first confirm that there is no interference within the steering wheel's range of motion.

## 4. Test steps

### 4.1 Basic connection test

1. Confirm that the IMU board is powered on and the bus is connected to `/dev/ttyS2`
2. Stop robotd:`systemctl stop robotd`
3. Start server.py (see Section 2.3)
4. No error reported when viewing the log:`tail -20 /tmp/servo-web.log`
5. Computer browser opens `http://<duck IP>:8080/`
6. Green light in the upper left corner = WebSocket connection successful
7. The IMU panel appears, and the status shows "real-time following"

### 4.2 IMU data verification

1. Leave the IMU board stationary, and the observation angle value is stable (roll/pitch is close to 0°)
2. Tilt the board slowly, and the roll/pitch angles should follow.
3. Rotate the board horizontally, and the yaw angle should change (note: the six-axis yaw will drift, which is normal)
4. The number of samples continues to increase, and the reading frequency is in the range of 30~60 Hz.
5. Error count (IMU/SPI/FIFO) remains 0

### 4.3 Zeroing and original attitude operation

1. Place the board to the desired "zero" position
2. Click "Reset Current Attitude Display to Zero" - the current attitude is set to 0° (only affects page display, does not write hardware)
3. Rotate the board, and the angle is displayed relative to zero.
4. Click "Original Attitude" - switch back to the original attitude display including the installation direction.

### 4.4 Servo joint test

1. Click "Scan" to confirm that the servo is online
2. Click "Torque On"
3. Drag the position slider and the servo should follow the movement
4. Observing the IMU panel data at the same time is not affected (the IMU and the servo are read in the same frame)
5. After testing, click "Torque Off"

### 4.5 Multi-device same frame reading verification

1. Connect IMU board + 1~2 Feetech servos to the bus
2. Start server.py and open the web page
3. Scan to IMU (ID 200) + servo
4. IMU panel "real-time following" + servo position data refreshed at the same time
5. Reading frequency is stable (not significantly reduced due to multiple devices)
6. There is no ck_err / timeout error in the log

## 5. Stop service

```bash
# Find process ID
ps aux | grep server.py

# Stop
kill <PID>

# Or one command to do it
pkill -f 'python3 server.py'

# Recovery robotd(If necessary)
systemctl start robotd
```

## 6. Frequently Asked Questions

| Phenomenon | Investigation direction |
|---|---|
| The browser cannot open the page | Is RK3566 powered on, is the IP correct, and is the firewall allowing port 8080? |
| Gray dot in the upper left corner (unable to connect) | Whether server.py is running;`ps aux \| grep server.py` Confirm process |
| IMU panel does not display | Is server.py added? `--imu-bus` Parameter; whether the log shows "IMU is enabled" |
| Status display "Waiting for data" | Is the IMU board powered on and bus wiring correct?`/dev/ttyS2` Whether occupied by robotd |
| full angle display `—` | validPacket failed: confirm that imu_bus.py live frame contains `ready=1, configured=1` |
| The number of samples does not increase | No response from the bus: Check whether the IMU board firmware has been burned with the Feetech protocol version and whether the power supply is normal. |
| Reading frequency is 0 | No web page is connected (polling is only started when there is a WebSocket client); or calibration is in progress |
| Unable to scan servo | Whether the servo power supply is normal (VDD_BUS), whether the ID is within the scanning range, and the bus wiring |
| The servo does not move. | Check whether "Torque On" is clicked after scanning, and whether the mode/speed register is correct |
| Log report ck_err / timeout | Bus interference, lead wire is too long, terminal resistor is missing; SYNC READ list ID 200 is the last one |
| `/dev/ttyS2` occupied | `fuser /dev/ttyS2` To view occupied processes, kill or `systemctl stop robotd` |

## 7. FT-SCS protocol

### 7.1 Frame Format

The IMU board uses Feetech FT-SCS (Feetech Servo Communication Serial) half-duplex bus protocol,
Run in line with Feetech SCS/STS servo. All frames use the same format:

```
Request frame:   FF FF  ID  LEN  INST  P1..Pn  CK
Reply frame:   FF FF  ID  LEN  ERR   D1..Dd  CK
```

| field | Description |
|---|---|
| `FF FF` | Frame header (2 bytes, fixed 0xFF 0xFF) |
| `ID` | Device address (1 byte; 0xFE=broadcast, 1~252=unicast) |
| `LEN` | Length (1 byte; = 2 + number of parameters/data bytes) |
| `INST`/`ERR` | Command code (requester)/error code (responder) |
| `P1..Pn`/`D1..Dd` | Parameters (requester)/data (responder) |
| `CK` | Checksum (1 byte) |

Total frame length = 4 + LEN bytes.

### 7.2 Checksum Algorithm

```
CK = ~(ID + LEN + INST/ERR + sum(P1..Pn/D1..Dd)) & 0xFF
```

- Accumulate all bytes from ID to the last data byte and take the lower 8 bits
- Negate and then take the lower 8 bits
- FF FF frame header does not participate in checksum calculation

Firmware implementation (`protocol.c`):

```c
uint8_t proto_checksum(const uint8_t *bytes, uint16_t length) {
    uint16_t sum = 0;
    for (uint16_t i = 0; i < length; ++i)
        sum += bytes[i];
    return ~(uint8_t)(sum & 0xFF);
}
```

### 7.3 Instruction Set

| command code | Name | Description |
|---|---|---|
| 0x01 | PING | Unicast response to empty status frame; broadcast PING not response |
| 0x02 | READ | Read register (addr u8, count u8); unicast |
| 0x03 | WRITE | Write register (addr u8, data...); unicast ACK, broadcast silence |
| 0x82 | SYNC READ | Broadcast reading (addr, count, id...); each ID responds in sequence in the order of the list |
| 0x83 | SYNC WRITE | Broadcast write (addr, dlen, [id, data]...); silent |

The IMU board’s identity register (address 0~9) is read-only, and WRITE will be rejected and return ERR_ACCESS(7).
Address 85 (user_marker) can write 1 byte, and writing 0xA5 to address 240 triggers IMU reinitialization.

### 7.4 error code

| code value | Name | Meaning |
|---|---|---|
| 0 | OK | Success |
| 1 | RESULT | Wrong result |
| 2 | INSTRUCTION | Command error |
| 3 | CRC | Checksum error |
| 4 | RANGE | Wrong address range |
| 5 | LENGTH | Wrong length |
| 6 | LIMIT | Limit error |
| 7 | ACCESS | Access error (write in read-only area, write in identity area, etc.) |

### 7.5 SYNC READ ordered response rules

SYNC READ is a broadcast command, and multiple devices respond in sequence in the order of the ID list. IMU board (ID=200)
Response rules (`protocol.c`):

1. **ID 200 is at the top of the list**(`i == 2`): Respond directly, but the Feetech servo will speak in advance, causing conflicts
   (Only 3/30 of the actual tests were successful),**This arrangement is prohibited**
2. **ID 200 is in the middle/last position of the list**: Wait for the response frame of the previous ID to pass through the bus before sending its own response.
   (Actual test 30/30 successful)
3. **No response from the precursor/verification error**: The IMU board skips this round to avoid bus conflicts.
4. **Timeout protection**: Waiting for the precursor for more than 25ms (`PROTO_TRANSACTION_TIMEOUT_US`) Automatically cancel

> **The host must place ID 200 after the servo.**(`[servo ID..., 200]`) or individually in groups (`[200]`).

---

## 8. Register definition

### 8.1 Identity area (address 0~9, read-only)

| Address | field | value | Description |
|---|---|---|---|
| 0 | Firmware version Major | 1 | |
| 1 | Firmware version Minor | 0 | |
| 2 | Endianness | 0 | 0=little endian |
| 3-4 | Model | 0x4D44 | Low byte first (3=0x44, 4=0x4D) |
| 5 | Device ID | 200 | Fixed, not writable |
| 6 | Baud rate code | 0 | 0 = 1,000,000 bit/s |
| 7 | Reserved | 0 | |
| 8 | Status level | 1 | Return error code (when not 0) |
| 9 | Reserved | 0 | |

### 8.2 Fast block (address 56~70, 15 bytes)

The same address (56) as the Feetech servo status block, a SYNC READ 56/15 reads the IMU board and all servos at the same time.

| Offset | Address | field | Type | Description |
|---|---|---|---|---|
| 0-1 | 56-57 | Gyro X | i16 LE | Range ±500 dps, 17.5 mdps/LSB |
| 2-3 | 58-59 | Gyroscope Y | i16 LE | Same as above |
| 4-5 | 60-61 | Gyroscope Z | i16 LE | Same as above |
| 6-7 | 62-63 | Quaternion X | fp16 (binary16) | SFLP format, x component |
| 8-9 | 64-65 | Quaternion Y | fp16 | SFLP format, y component |
| 10-11 | 66-67 | Quaternion Z | fp16 | SFLP format, z component |
| 12 | 68 | Sample count | u8 | SFLP record count low 8 bits, +1~4 per frame |
| 13 | 69 | Status bit | u8 bitfield | See 8.3 |
| 14 | 70 | Reserved | u8 | Fixed to 0, server.py verification |

Quaternion w component not transmitted on bus, host rebuilds:

```python
norm2 = x*x + y*y + z*z
w = sqrt(max(0, 1 - norm2))    # If norm2 > 1 Then normalize xyz
```

Gyroscope conversion:

```python
gyro_dps = raw_i16 * 0.0175    # 17.5 mdps/LSB → dps
```

### 8.3 Status bit definition (address 69)

| Bit | Name | value | Meaning |
|---|---|---|---|
| BIT0 | FUSION_NOT_READY | 0x01 | Fusion is not ready (quaternions are all 0 or just powered on) |
| BIT1 | IMU_COMM_FAIL | 0x02 | IMU communication failure (SPI/Reset/Configuration/FIFO/Data Expiration/Quaternion) |
| BIT2 | SELF_TEST_FAIL | 0x04 | Self-test failed (WHO_AM_I does not match = 0x70) |
| BIT3 | READER_TOO_SLOW | 0x08 | The host reads too slowly (SFLP refreshes ≥5 times between two reads) |

Firmware setting logic (`control_table.c`):

```c
if (!s->ready || quat_fp16 Full 0)      bits |= BIT0;  // Fusion is not completed
if (error Yes SPI/RESET/CONFIG/STALE/FIFO/QUAT) bits |= BIT1;  // Communication failed
if (error Yes ID)                      bits |= BIT2;  // Self-test failed
if (sample_count Increment >= 5)           bits |= BIT3;  // Reading too slow
```

server.py's processing of status bits:

| Status | server.py behavior |
|---|---|
| BIT0 set | Frame status="stale" (the fusion has not been completed yet, it will be normal within about 0.5 seconds after powering on) |
| BIT1 set | Frame status="error" (communication failed, check welding/wiring) |
| BIT2 set | Frame status="error" (self-test failed, check IMU chip welding) |
| BIT3 set | A slow reading prompt is added to the live frame, which does not affect the validity of the data. |
| byte 14 ≠ 0 | Frame status="error" (reserved byte is non-0, firmware does not comply with the protocol) |

### 8.4 expansion area (address 71~85)

| Address | field | Type | Description |
|---|---|---|---|
| 71-76 | Acceleration X/Y/Z | i16 × 3 LE | Range ±4 g, 0.122 mg/LSB |
| 77 | WHO_AM_I | u8 | LSM6DSV16X = 0x70 (112) |
| 78 | Error code | u8 | imu_error_t enumeration value |
| 79 | Clock status | u8 | |
| 80 | Watchdog enabled | u8 | |
| 81-84 | Sample count | u32 LE | Total number of SFLP records (all 32 bits) |
| 85 | User tag | u8 | Writable, RAM (lost when power is off) |

### 8.5 Diagnostic area (address 90~185, 96 bytes)

24 little-endian u32 words, in order:

| Offset | Address | Name | Description |
|---|---|---|---|
| 0 | 90 | gyro_count | Total number of gyroscope samples |
| 1 | 94 | accel_count | Total number of acceleration samples |
| 2 | 98 | uptime_ms | Run time (milliseconds) |
| 3 | 102 | gyro_age_ms | Number of milliseconds since the last gyroscope data |
| 4 | 106 | quat_age_ms | Number of milliseconds since the last quaternion |
| 5 | 110 | spi_errors | Number of SPI communication errors |
| 6 | 114 | fifo_overflows | Number of FIFO overflows |
| 7 | 118 | invalid_quaternions | Invalid quaternion degree |
| 8 | 122 | recovery_count | IMU recovery times |
| 9 | 126 | rx_overflows | UART RX overflow |
| 10 | 130 | uart_errors | UART error |
| 11 | 134 | checksum_errors | Protocol verification error |
| 12 | 138 | malformed_packets | Number of malformed packages |
| 13 | 142 | receive_timeouts | Receive timeout |
| 14 | 146 | rx_packets | Number of packets received |
| 15 | 150 | tx_packets | Number of packets sent |
| 16 | 154 | cancelled_replies | Number of canceled responses |
| 17 | 158 | reset_flags | Reset flag |
| 18 | 162 | clock_hz | Clock frequency |
| 19 | 166 | tx_timeouts | Send timeout |
| 20 | 170 | log_dropped | Number of log discards |
| 21 | 174 | diag_revision | Diagnostic table version (=1) |
| 22 | 178 | tx_busy_drops | Bus busy discard count |
| 23 | 182 | reserved | Reserved |

---

## 9. Verification logic

### 9.1 Firmware side verification (receiving request frame)

`protocol.c` of `proto_feed()` Receive byte by byte, verification process:

1. **Frame header search**: Wait for 2 0xFF; additional 0xFF tolerated; non-0xFF reset
2. **ID verification**:0x00 and 0xFF are invalid, reset
3. **LEN verification**: LEN < 2 or > 132(`PROTO_MAX_FRAME_LEN`) discard
4. **Checksum verification**: `complete_packet()` Checksum of ID~penultimate byte,
   Compare with the last byte; does not match → `checksum_errors++`, instruction not executed
5. **Command verification**: Number of parameters, address range, uniqueness of SYNC READ ID list, etc.

### 9.2 server.py side check (parse 15 byte chunks)

`imu_bus.py` of `feed()` Check the 15-byte block returned by ID 200 item by item:

| Check item | failed behavior | Corresponding status |
|---|---|---|
| block length = 15 | Will not happen (sync_read fixed length) | — |
| reserved bytes (offset 14) == 0 | status="error" | Firmware does not comply with protocol |
| BIT2 (self-test failed) set | status="error" | WHO_AM_I does not match |
| BIT1 (communication failure) set | status="error" | SPI/Reset/Configuration/FIFO |
| BIT0 (not ready) is set or the quaternion is all 0 | status="stale" | The number of fusions has not been calculated yet |
| The first 12 bytes are consecutive and ≥8 frames are identical | status="stale" | Data frozen |
| Quaternion fp16 decoding exception | status="error" | Invalid quaternion |
| All the above passed | status="live" | Normal data |

### 9.3 Front-end verification (display data)

`imu_attitude.js` of `validPacket()` Requires all conditions to be met simultaneously:

| Condition | Description |
|---|---|
| `live === true` | Frame marked live |
| `status === "live"` | Status string match |
| `ready === 1` | IMU ready (firmware ready flag) |
| `configured === 1` | IMU configured (firmware configured flag) |
| `connected === true` | Bus connection is normal |
| `quaternion_xyzw` Array(4) | Quaternions are 4-element arrays |
| All 4 elements are finite numbers | Not NaN/Infinity |
| Die length > 0.5 and < 1.5 | Quaternion plausibility check |
| `sample_count` is a non-negative safe integer | Sampling count is valid |

If any condition is not met, all angles/samplings/Hz are displayed on the web page. `—`, the status label turns yellow.

> Note:`ready` and `configured` by server.py `imu_bus.py` Set to 1 in live frames.
> If it is missing (such as the old version of imu_bus.py), the data is being broadcast but the web page is displayed. `—`.

---

## 10. Data flow and polling mechanism

### 10.1 Polling trigger conditions

server.py `stream_should_poll()` Logic:

```
Yes WebSocket Client && (There is a servo online || imu_backend=="bus") && Non-calibration locked
```

That is:**Poll only when the web page is connected**. IMU data passes through an independent `imu_stream` Coroutine broadcast, without blocking the servo flow.

### 10.2 sync_read list order

`read_states_with_imu()` ID list order in sync_read:

```python
ids_sent = servo_ids + ([imu_bus.IMU_ID] if with_imu else [])
#          ^^^^^^^^^^                          ^^^^^^^^^^^^^^^^
#          Steering gear in front                            IMU Ranked last
```

**IMU must be ranked last**, cannot be ranked first:
- First in line: IMU responds directly and opens at the same time as the Feetech servo → Bus conflict → Frame misalignment (0xFF appears in the data area) → Check error
- Last in line: IMU waits for the last servo to respond before speaking → No conflict (30/30 success)
- separate into groups `[200]`: No other devices → No conflict

> **Attention**:when `PRESENT` When it is empty (the servo is not scanned),`ids_sent = [200]`, there is no conflict when IMU reads alone.
> After the servo comes online `[200] + servo_ids` Will cause a conflict - this is why IMU data was sporadic in the past.

### 10.3 Data flow

```
Feetech servo (ID=2..) ──┐
                   ├──> /dev/ttyS2 ──> server.py sync_read ──> WebSocket ──> Browser
IMU Board (ID=200) ──┘    (Last response)                        ↓                ↓
                                                    imu_bus.py      imu_attitude.js
                                                        ↓                ↓
                                                     feed()          IMU Panel refresh
                                                   (Verification+Decoding)
```

### 10.4 Timing Parameters

| Parameters | value | Description |
|---|---|---|
| Bus baud rate | 1,000,000 bit/s | 8N1 |
| IMU sampling rate | 120 Hz | On-chip SFLP fusion frequency |
| Host polling frequency | ~30~60 Hz | Depends on the number of bus devices and web page refresh |
| Byte timeout | 1500 µs | The intra-frame byte interval exceeds this value and is discarded. |
| Transaction timeout | 25,000 µs | SYNC READ is canceled when the precursor exceeds this value. |
| Response validity period | 2,000 µs | If the prepared response exceeds this value and is not sent, it will be canceled. |
| Host data expired | 1,000 ms | Frame release exceeded this value mark stale |
| Data freezing threshold | 8 frames | The first 12 bytes of 8 consecutive frames are identical and marked frozen |
| Slow read threshold | 5 times | SFLP refresh ≥5 times mark BIT3 between two reads |
