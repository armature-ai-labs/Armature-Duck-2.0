# sts3215Servo_testtool - Rust Test Tool for STS3215 Servos

A Rust learning and testing utility for controlling FEETECH STS3215 bus servos over a USB-to-TTL adapter.
Implements a minimal STS/SCS serial protocol from scratch across two source files:

- `src/sts.rs` - Protocol library: packet framing/checksum, ping, register read/write, status decoding (`ServoStatus`)
- `src/main.rs` - CLI tool: bus scan, status inspection, motion control, single-servo test, batch test

## Hardware Wiring

```
USB-to-TTL Adapter (e.g., FEETECH URT-1 / Waveshare Bus Servo Adapter) --TTL--> STS3215 Servo
Servos require external power (7.4V for the 7.4V version, 12V for the 12V version) -- do NOT power from USB!
```

Default serial port: `/dev/ttyUSB0`, default baud rate: `1,000,000` (STS3215 factory default).

## Common Commands

```bash
source ~/.cargo/env          # Load cargo environment on first use
cargo build --release        # Build
cargo run -- scan                       # Scan bus for servos (with progress bar)
cargo run -- info 1                     # Read position/voltage/temperature/current/load of ID=1
cargo run -- read 1 42 2                # Read arbitrary registers: ID=1, 2 bytes from addr 42 (hex)
cargo run -- move 1 2048                # Move ID=1 to center position 2048
cargo run -- move 1 3072 --speed 800    # Move at specified speed
cargo run -- test 1                     # Full test on ID=1: position sweep + current/load sampling
cargo run -- test-all                   # Scan and batch-test all servos with a summary table
cargo run -- raw 1                      # Low-level diagnostics: dump raw TX/RX bytes
cargo run -- set-id 1 2                 # Change ID=1 to ID=2 (ONLY this servo may be connected!)
cargo run -- --port /dev/ttyUSB1 scan   # Specify serial port
cargo run -- --baud 115200 scan         # Specify baud rate
```

## Command Examples & Observed Output

All outputs below were measured on Raspberry Pi 5 + official FEETECH adapter (CH340) + STS3215 (7.4V version, ID=1).

### scan - Scan the Bus

```bash
$ cargo run -- scan
Scanning [##############################] 254/254  Found 1
  ID   1  Online  Model=777  Volt=7.4V (range 4.0~8.0V)  TempLimit=70°C
Found 1 servo(s) total.
```

If supply voltage exceeds the configured range (e.g., accidentally applying 9V), the over/under-voltage alarm triggers and the servo LED flashes.

### info - Read Live Status

```bash
$ cargo run -- info 1
Servo ID 1:
  Position : 2049 / 4095   (180.1°)
  Speed    :    0 steps/s
  Load     :  0.0 %
  Voltage  :  7.4 V
  Temp     :   30 °C
  Current  :    0 mA
  Moving   : No
```

When an alarm is active, an extra line `⚠ Alarm  : status 0x01` is shown (`bit0` = voltage fault). Position conversion: 4096 steps = 360 deg.

### move - Move to Target Position

```bash
$ cargo run -- move 1 2048 --speed 1000
Servo 1 -> target 2048, waiting for arrival...
Arrived: current position 2049 (180.1°)
```

- `pos`: target position 0~4095 (2048 is center)
- `--speed`: steps/s (higher = faster); `--time ms`: desired duration, 0 = unlimited
- Measured positioning accuracy: error <= 1 step (~0.09 deg)

### test - Full Single-Servo Test

```bash
$ cargo run -- test 1
== Testing Servo ID 1 ==
  Model=777  Volt=7.4V  Temp=30°C  Pos=2049
  Target 2048 -> Actual 2049  Err   1  OK
  Target 1024 -> Actual 1025  Err   1  OK
  Target 3072 -> Actual 3072  Err   0  OK
  Target 2048 -> Actual 2049  Err   1  OK
-- Report: Servo 1 --
  Model=777  Volt=7.4V  Temp=30°C
  PeakCurrent=84mA  PeakLoad=38.8%  MaxPosErr=1
  Result: PASS
```

### test-all - Batch Test (Multiple Servos)

Sample output with multiple servos connected (each servo prints its own full report first, followed by a summary):

```bash
$ cargo run -- test-all
Scanning [##############################] 254/254  Found 2
Found 2 servo(s): [1, 2]
... (individual test report for each servo) ...
==== Batch Test Summary ====
ID   Model    Volt(V)  Temp(C) PeakCurr(mA) PeakLoad(%) PosErr  Result
1    777      7.4      30      84           38.8        1       PASS
2    777      7.4      29      79           35.2        1       PASS
```

> Note: The ID=2 row above is illustrative; actual values depend on your servos.

### read - Read Arbitrary Registers (Explore Memory Map)

```bash
$ cargo run -- read 1 14 2
Servo 1 addr 14 (2 bytes): 50 28      # Max voltage 0x50=80->8.0V, min voltage 0x28=40->4.0V
$ cargo run -- read 1 3 2
Servo 1 addr 3 (2 bytes): 09 03       # Model = 0x0309 = 777 (little-endian)
```

### raw - Low-Level Diagnostics (Debug Communication)

```bash
$ cargo run -- raw 1
PING:
  TX: FF FF 01 02 01 FB
  RX: FF FF 01 02 01 FB               # Valid reply (error=01 indicates voltage alarm)
READ status block (addr 56, 15 bytes):
  TX: FF FF 01 04 02 38 0F B1
  RX: FF FF 01 11 01 EB 0F 00 00 ...  # 15 bytes of raw status data
```

Empty `RX` = servo did not reply (check power/wiring/baud rate); identical to `TX` with no second packet = adapter loopback echo.

### set-id - Change Servo ID

```bash
$ cargo run -- set-id 1 2    # ⚠ Only this servo may be on the bus
ID 1 online, changing ID to 2 ...
ID changed: 1 -> 2 (persists across power cycles)
```

## Multi-Servo Setup: Assign Unique IDs Before Connecting Together

New servos ship with factory ID=1. Connecting multiple servos with the same ID on one bus causes **simultaneous replies and bus collisions** (scanning may find only 1 or none at all). Correct procedure:

1. Connect **only one** servo to the bus
2. Run `cargo run -- set-id 1 2` to assign a new ID (EEPROM write: unlock -> write -> lock, persists across power loss)
3. Power off, connect the next servo, and repeat for IDs 3, 4, ...
4. Once all are connected, `cargo run -- scan` should list every servo with its distinct ID

> ⚠ Warning: If multiple servos share the old ID when running `set-id`, **all** of them will be changed to the new ID simultaneously.

## Bench Notes

- Factory defaults: ID=1, 1M baud, model number 777
- Match supply voltage to variant: 7.4V version (C001) has ~8.0V upper limit, and 9V triggers **over-voltage alarm** (blinking LED, status `0x01`); use 12V for the 12V version (C018)
- Measured positioning accuracy: target/actual error of just 1 step (~0.09 deg)

## What `test` / `test-all` Checks

1. Ping response + model number read
2. Baseline readings: voltage, temperature, position
3. Position sweep: center 2048 -> 1024 -> 3072 -> 2048, polling every 20 ms while moving
4. Peak current (mA), peak load (%), and max position error
5. PASS/FAIL evaluation (flags voltage anomalies, alarm bits, excessive position error, or excessive temperature rise)

## Writing Custom Test Scripts

Follow `test_one()` in `main.rs`; core API:

```rust
let mut bus = StsBus::open("/dev/ttyUSB0", 1_000_000)?;
bus.ping(1)?;                      // Check if online
bus.move_to(1, 2048, 1000, 0)?;    // Move: id, position, speed, time
let s = bus.read_status(1)?;       // Read full status in one transaction
println!("{}V {}mA {}°C", s.voltage, s.current_ma, s.temperature);
bus.set_torque(1, false)?;         // Disable torque (free to move by hand)
```

Register addresses are defined in the `reg` module in `sts.rs`; see the FEETECH *STS3215 Serial Protocol Manual* for full details.

## Troubleshooting

- **Permission denied**: Run `sudo usermod -aG dialout $USER` and log out/in again
- **No servos found**: Check power supply (servo LED lit?), baud rate (try `--baud 115200`), and TX/RX wiring
- **Checksum errors**: Bus noise or overly long cables; shorten wiring and check ground connections
