# `imu_to_dxl` Bus protocol · Firmware implementation specification

This is for**The person who writes the firmware**Look at the interface contract. One sentence about the board’s responsibilities:

> **Pretend to be a servo with ID 200 on the servo bus, and the master reads it and returns IMU data.**

The master sends one message every tick (50 Hz) `sync_read`, read back all ID 200 and 15 servos at once. The board cannot answer the question.
**This tick is lost together with the data of 15 servos.**(A sync_read is a transaction).

- Executable version:[`tools/imu200/imu200.py`](../../tools/imu200/imu200.py) ——Fake board, test vector, acceptance check, three in one
- Acceptance: Run the firmware after writing it `python imu200.py check --port COMx`, what it sends is the packet that the master will send, and what it judges is what the master will judge.
- The real code on the master side is in the fork [`duck-control/src/imu.rs`](https://github.com/fanhao375/microduck/blob/feetech/duck-control/src/imu.rs)
  and `bus.rs`, the source of each criterion in this article is indicated
- See the background of the overall plan[Feetech Adaptation Architecture §4](../../software/feetech-adaptation-architecture.md)
- **Firmware implementation**: [`firmware/`](firmware/) 0.2.0 (2026-09-22). Host test + real protocol code on simulated bus `check` All inspections passed,**Real bus to be tested**. The items marked "0.2.0 Implementation" below are refinements or modifications to the original specifications when writing firmware. The reasons are written next to them.

> **Labeling convention**: [Manual] = the original text of Feetech official document; [Source code] = the facts that can be read in the main control code;
> [Inference] = This article is derived based on bandwidth and time budget,**Requires bench measurement coverage**.

---

## 1. Link

| item | value | Provenance |
|---|---|---|
| Physical layer | Single wire half-duplex TTL, 3.3 V | [Manual] |
| baud rate | **1 Mbps**, 8N1 | [Manual] Factory value; register 6 = 0 |
| Byte time | 10 µs (10 bit/byte) | Extrapolation |
| Device ID | **200**(`0xC8`) | [Source code]`bus.rs: IMU_DXL_ID` |
| Endianness | little endian | [Manual] Magnetic Encoding Series |
| Frame format | `FF FF ID LEN INSTR/ERR ...params... CHK`, `LEN = Number of parameters + 2`, `CHK = ~(ID+LEN+INSTR+Σparams)` | [Manual]`SCS Communication protocol` §3 |

**STS series does not have configurable acknowledge delay register**——Address 7 is a "reserved address" in the STS memory table, not Dynamixel's
return delay time (only for SMS series). Therefore, the timing can only be controlled by the firmware itself, see §5.

---

## 2. What will the master send?

Runtime**Only send one**:

```
sync_read(0x82)  Address 56, Length 15, ID List [200, 20..24, 30..34, 10..14]
ff ff fe 14 82 38 0f c8 14 15 16 17 18 1e 1f 20 21 22 0a 0b 0c 0d 0e 12
```

The debugging bench and FD software will also issue `PING`, `READ`, Occasionally slippery hands and hair `WRITE`.**The main control never writes to this board or assigns parameters to it when it is running.**
〔Source code〕——The behavior can be hard-coded into the firmware.

---

## 3. 15 byte block

15 bytes from address 56.**The master only reads the first 12 bytes**[Source code]`imu.rs: IMU_BLOCK_LEN = 12`, the last 3 bytes are to make up the same block length as the servo.

| Offset | Byte | Content | Format |
|---|---|---|---|
| 0–1 | 2 | Top X | i16 little endian,**17.5 mdps/LSB**(±500 dps range) |
| 2–3 | 2 | Gyro Y | Same as above |
| 4–5 | 2 | Gyro Z | Same as above |
| 6–7 | 2 | Quaternion x | IEEE 754 **binary16**(half precision), little endian |
| 8–9 | 2 | Quaternion y | Same as above |
| 10–11 | 2 | Quaternion z | Same as above |
| 12 | 1 | **Sample count**, +1 for each new piece of data, 255→0 wraparound | u8 |
| 13 | 1 | **Status bit**, see §4 | u8 |
| 14 | 1 | Reserved,**Firmware must be filled in with 0** | u8 |

**Quaternion w is calculated by the master**(`w = √(1 − x² − y² − z²)`) [source code], do not send w on the board.

### Coordinate system: do not do any transformation

put in block**Naked data of the original axis sequence of the chip**. The rotation of the installation direction is done by the main control (`DEFAULT_MOUNT` = +90° around Y,
Torso = `[+raw_z, +raw_y, −raw_x]`) [source code].

> **The firmware must not rearrange axes, flip symbols, or perform any coordinate transformation.** If you guess wrong, the duck will fall in the wrong direction.
> And all electrical checks will pass. The installation orientation of the board must be consistent with the original version; if the installation method is different, change the mount quaternion of the main control and do not change the firmware.

---

## 4. Status byte (byte 13)

| Bit | Meaning |
|---|---|
| BIT0 | IMU Fusion (SFLP) is not ready yet |
| BIT1 | Communication failure with IMU chip (SPI/I²C error) |
| BIT2 | Self-test failed |
| BIT3 | The block has been refreshed since it was last read.**More than 4 times**(≥ 5 times, indicating that the main control reads too slowly, < about 30 Hz). 0.2.0 Implementation: Originally written as "more than 2 times" - 120 Hz sampling, 50 Hz reading is originally refreshed 2 to 3 times each time, so half of the frames will be reported, which is meaningless. |
| BIT4–7 | Reserved, fill in 0 |

The master currently does not parse this byte, it is for humans and debugging tools to see. [Inference] The bit definition is set by this article, and the firmware and tools should be based on this.

Mapping implemented in 0.2.0: BIT0 = snapshot is not ready or quaternions are all 0; BIT1 = IMU error code is SPI/reset timeout/configuration/data expiration/FIFO; BIT2 = error code is identity mismatch (WHO_AM_I ≠ 0x70).

---

## 5. Timing

**No Freetech document gives a numerical value for response delay.**, the manual only says that "the servo returns response packets in the order of the ID in the command packet."
So in addition to the baud rate and frame length, the following table**The rest are recommended based on 1 Mbps and tick budget, and must be covered by bench testing.**.

| item | value | Provenance |
|---|---|---|
| Command frame (sync_read for 16 IDs) = 24 bytes | **240 µs** | Extrapolation |
| Single reply frame = 21 bytes | **210 µs** | Extrapolation |
| Pure online time for 16 devices | 240 + 16×210 = **3.6 ms** | Extrapolation |
| Total budget for a tick | **< 6 ms** | [Source Code] Architecture Document §5 Acceptance Criteria for Item 4 |
| ⇒ Allowance for 16 bus turns | 2.4 ms ÷ 16 = **Average ≤ 150 µs** | Extrapolation |
| **T_resp**: The last stop bit of the command frame received → the first start bit of the board | **50 µs nominal, jitter < 10 µs, hard upper limit 100 µs** | [Inference] |
| Half-duplex DE assertion | Use hardware DE (`CR3.DEM=1`), `DEAT`/`DEDT` 16 units each recommended (≈ 1 µs at 1 Mbps OVER16) | [Inference], bit field pair RM0444 core |
| When software controls DE | **TC (transmission complete) must be used to pull it low, TXE cannot be used** | Half-duplex Pit No. 1: TXE changes direction as soon as it is set, the stop bit of the last byte is truncated, and the main control side displays "occasional check errors" |
| Bus free criterion | USART **IDLE** Flag (1 idle frame = 10 bit = 10 µs), IDLE + DMA packet cutting | [Manual] STM32 USART |
| residual frame discarded | Half of the frame received, if there is a byte gap **> 500 µs** The entire frame is discarded and searched again. `FF FF` | [Inference] If this is not done, the truncated frame will be stuck to the next frame, an extra packet will appear on the bus out of thin air, and the entire sync_read master will be misaligned. 0.2.0 implementation: originally written as 100 µs, relaxed to 500 µs - frames are separated by at least 20 ms of ticks from the main control, and broken frames will still be discarded. However, when the USB-to-serial port occasionally inserts a gap of several hundred microseconds in the middle of the packet, good frames will not be discarded; in addition, if there is a check error, 1 byte will be lost and the frame header must be re-found, and the adhesion can be recovered without relying on timeout. |

**Timeout is not a constraint.** The whole rustypot on the main control side takes 30 ms, and the debugging station takes 60 ms to find the frame header - even if the answer is as slow as 1 ms, it will not time out.
But the tick budget will be eaten. The specifications are written according to the 6 ms budget, not the timeout.

> **The first thing on the board**: First measure the T_resp of Feetech servo (put an ID at the front of the ID list to observe),**The board takes the same number**.
> The rhythm of both sides is inconsistent, and the response order will drift.

### Queuing rules

Board**Only answer when your own ID appears in the ID list, and you must answer at your own position**.

When running, 200 is always at the first place in the list [source code]`bus.rs`, so it degenerates into "wait for T_resp to be sent directly after receiving the command frame".
**But the firmware cannot only implement this situation**——During debugging, 200 will be moved to the middle. At that time, sending it directly will hit the response of the servo.

Universal implementation (it is recommended to write like this):

```
Received sync_read, own ID Subscript in list k:
  k == 0  → Wait T_resp Later
  k > 0   → Keep receiving before sending, see the previous j Response frame of device(ID in front, length = Read long + 2, No. 5 Byte is not a command code)
            Just remember ”before j+1 Finished answering’,
            front k All answered → Wait T_resp Later;
            bus silent 1 ms → It is assumed that there is a device in front that is not online, and a gap is recorded (it cannot be sent forever when it is not online).)
  Any other frames appear while waiting (the master sends a new command)→ This transaction is void; 25 ms It’s not your turn yet → Give up
```

0.2.0 Implementation: Originally written as "k Change to press "Bus Silence" to judge absence.

---

## 6. Power-on sequence

| item | Request | Provenance |
|---|---|---|
| Bus processor | After VCC is valid **Within 50 ms**Must be able to answer | [Inference] |
| When IMU is not ready | **Return to all 0 quaternions, never be silent** | [Source code] The board does not answer = the 15 servo data of this tick are lost together. |
| The meaning of quaternion all 0 | The main control uses the previous frame and is not included in ready | [Source code]`imu.rs` |
| to ready | Master control**Accumulated**(not continuous) 25 frames of valid quaternions are considered ready, ≥ 0.5 s at 50 Hz | [Source code]`imu.rs: quat_samples` |

---

## 7. How does the main control determine that a frame is valid (the firmware must meet the requirements)

[Source code]`imu.rs`, each frame must be passed, otherwise this frame will not count:

1. Quaternion three components**Not all 0**
2. All three components**Finite number**(cannot be inf / NaN)
3. **norm² = x²+y²+z² ≤ 1.02**
4. After multiplying the conjugate of mount **norm > 0.5**

> If any of these four conditions fails, the master will treat it as if the frame has not come.**Tools `imu200.py` The same set of criteria is used**,
> So don’t expect “the tools are passable but the controller is picky” or the other way around.

### Freeze Detection: Two Bans on Firmware

Master control `bus.rs: StaleImuTracker` **Compare the first 12 bytes byte by byte**, report if 25 consecutive frames are exactly the same
`orientation is frozen`. This leads to two hard constraints:

1. **Do not smooth or quantize the gyro**To the extent that the low bit does not jump when it is resting - the low bit of a real chip is shaking when it is resting, so the block changes byte by byte.
   After smoothing, the duck will freeze as soon as it stops for 0.5 seconds.
2. **Don’t pretend to be alive by byte 12/13** - Sample count and status bits at 12, 13,**Falling outside the master's 12-byte window**,
   Their changes do not make the block "look fresh".

---

## 8. How to respond to other commands

| Command | Behavior |
|---|---|
| `SYNC_READ 0x82` Address 56 long 15 | Reply with 15 byte block as per §5 |
| `PING 0x01`(Unicast) | Return status frame, ERROR = 0 |
| `PING`(Broadcast `0xFE`) | **No answer** [Manual] §4.1: Broadcast PING cannot be used when there are multiple devices on the bus |
| `READ 0x02` | Return the corresponding byte by address (at least 0–8 and 56–70 are supported) |
| `WRITE 0x03`(Unicast) | **Return a status frame with ERROR=0, and ignore the content.**. If you don’t reply, the debugging station will be stuck for 60 ms every time it writes. |
| Any broadcast instruction (except sync_read) | No response [Manual] |
| `REBOOT 0x08` | True restart,**No answer**, return within 800 ms (same as the servo rhythm) [Manual] §4.12. Note: If the blank chip has not been powered off and restarted after the first burning, the soft reset will enter ST's built-in Bootloader, and the USART2 it monitors is the servo bus - after burning, power off and restart once (see "Travel Record") |
| `0x06` / `0x09` / `0x0A` / `0x0B`, `REG_WRITE 0x04`, `ACTION 0x05`(Unicast) | ACK, no action |
| Unrecognized command (unicast) | No response, counted in diagnostic bad packet count (0.2.0 implementation) |

**The ERROR byte of the response frame is always `0x00`.** The debugging platform and FD will interpret it as the servo status bit. If it is not 0, an inexplicable overvoltage/overtemperature alarm will be reported.

---

## 9. Register area (read for debugging tools)

| Address | Content |
|---|---|
| 0–1 | Firmware version (primary.minor),**Use your own version number, don’t pretend to be a servo 3.46**; 0.2.0 is `0, 2` |
| 2 | END byte order = **0**(little endian), the debugger will assert |
| 3–4 | Model (custom); 0.2.0 is `0x4D44` |
| 5 | ID = 200 |
| 6 | Baud rate = 0 (1 Mbps) |
| 8 | Answer status level = 1 |
| 56–70 | §3 block (15 bytes) |

---

## 10. Test vector

All by [`imu200.py vectors`](../../tools/imu200/imu200.py) Generated, the checksum has been calculated, you can directly use the serial port assistant to send:

```
Master control every tick Completely sent sync_read(16 Only the servo with number 0001: can completely receive this command and return the response message. ID, 200 at the front)
  ff ff fe 14 82 38 0f c8 14 15 16 17 18 1e 1f 20 21 22 0a 0b 0c 0d 0e 12

Just ask 200(For debugging)
  ff ff fe 05 82 38 0f c8 6b

PING 200
  ff ff c8 02 01 34

Answer · The fusion has not been completed yet (the quaternions are all 0, Status BIT0=1, Count 0)
  ff ff c8 11 00 00 00 00 00 00 00 00 00 00 00 00 00 00 01 00 25

Answer · Count (gyro +1.75 / −0.875 / +0.0525 dps, Quaternion z = 0.3827, Count 7)
  ff ff c8 11 00 64 00 ce ff 03 00 00 00 00 00 20 36 07 00 00 95
  Data segment     64 00 ce ff 03 00 00 00 00 00 20 36 07 00 00
```

Gyro +1.75 dps → `1.75 / 0.0175 = 100` → `64 00`; quaternion z = 0.3827 → half precision `0x3620` → `20 36`.

---

## 11. Acceptance

```bash
cd tools/imu200
python imu200.py demo                 # Let’s first see how the fake board answers (no hardware required))
python imu200.py check --port COM6    # Connect to the real board, 13 item by item PASS/FAIL
```

`check` Check these (all based on the real criteria of the main control):

- PING is answered, how long does it take to answer after powering on?
- Unicast READ can read blocks, reserved bytes are 0, END = 0
- **sync_read of full 16 IDs**: Both IMU and 15 servos answer,`bad_id = 0`(misplaced once, then all will be lost), no verification error
- Sampling count +1~4 per frame (constant 0 = IMU has not counted but the bus processor is still alive)
- The longest continuous period of the 12-byte window is < 25 frames (freezing criterion)
- The number of frames the master will accept and how long it will take to be ready.
- **Transaction time p99 < 6 ms**(tick budget, not 60 ms timeout)
- Broadcast PING does not respond. Writing registers will not damage the board.

The log falls in `tools/imu200/logs/`：Original sending and receiving hexadecimal + one line of JSONL per frame (frame number, time consumption, count, original value of gyro,
quaternion, 12-byte window). Problems such as "occasional frame loss" and "data not moving" can be located by flipping through this file.

It is also necessary to manually confirm a tool that cannot be measured:**When the board is placed horizontally, the solved gravity should be ≈ `[0, 0, −1]`**
(`imu200.py` of `decode_block` Will give `gravity`). A board installed 90° backwards will pass every check above, but then the duck will fall in the wrong direction.

---

## 12. Not yet decided / to be tested

| item | Current situation |
|---|---|
| The true value of T_resp | To measure the response delay of Feetech servo, the board takes the same number (firmware `PROTO_RESPONSE_DELAY_US`, now 50 µs) |
| SFLP from power on to the first non-zero quaternion | To be tested, an upper limit must be written in this article. |
| Are the status bits enough? | BIT4–7 is retained. During actual measurement, it was found that it needs to be added. |
| `DEAT`/`DEDT` Specific bit field | Press RM0444 to verify and then write it down |

---

> This board is a third-party replica, and its schematics, firmware, or protocol have never been officially disclosed. This article is reversed from the official runtime source code +
> self-defined result,**Not physically verified**. If you find a problem, please open it [issue](https://github.com/fanhao375/microduck-replica/issues).
