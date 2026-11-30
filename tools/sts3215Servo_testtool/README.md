# sts3215Servo_testtool — STS3215 servo Rust test tool

A learning/testing project using Rust to control the FEETECH STS3215 bus servo through a USB to TTL adapter board.
The protocol is the smallest version of the STS/SCS serial port protocol implemented by itself. The code is concentrated in two files:

- `src/sts.rs` — Protocol library: frame packaging/verification, ping, read and write registers, status analysis (`ServoStatus`)
- `src/main.rs` — Command line tools: scan, read information, motion, single test, batch test

## Hardware wiring

```
USB Adapter board(Rufeite URT-1 / Waveshare Bus Servo Adapter) --TTL--> STS3215 servo
The servo needs independent power supply(7.4V For version 7.4V, 12V For version 12V), Don’t follow USB Get power!
```

Default serial port `/dev/ttyUSB0`, the default baud rate is 1,000,000 (STS3215 factory value).

## Common commands

```bash
source ~/.cargo/env          # First use loading cargo Environment
cargo build --release        # Compile
cargo run -- scan                       # Scan the servos on the bus (with progress bar)
cargo run -- info 1                     # Read ID=1 Servo position/Voltage/Temperature/Current/Load
cargo run -- read 1 42 2                # Read any register: ID=1 Address 42 Starting 2 Byte(Hexadecimal)
cargo run -- move 1 2048                # ID=1 Go to neutral 2048
cargo run -- move 1 3072 --speed 800    # Specified speed rotation
cargo run -- test 1                     # Complete test ID=1: Location scan+Current/Load sampling
cargo run -- test-all                   # Scan and batch test all servos, output summary table
cargo run -- raw 1                      # Low-level diagnostics: print raw sent and received bytes
cargo run -- set-id 1 2                 # put ID=1 Change to ID=2(Only this one can be connected to the bus!)
cargo run -- --port /dev/ttyUSB1 scan   # Specify serial port
cargo run -- --baud 115200 scan         # Specify baud rate
```

## Command examples and actual effects

The following outputs are measured on Raspberry Pi 5 + Feetech official adapter board (CH340) + STS3215 (7.4V version, ID=1).

### scan - scan bus

```bash
$ cargo run -- scan
Scanning [##############################] 254/254  Found 1 Only the servo with number 0001: can completely receive this command and return the response message.
  ID   1  Online  Model=777  Voltage=7.4V (Range 4.0~8.0V)  Temperature protection=70°C
Found in total 1 A servo.
```

When the voltage exceeds the "range" (for example, mistakenly connected to 9V), it means that an overvoltage/undervoltage alarm is triggered, and the servo LED will flash.

### info - read real-time status

```bash
$ cargo run -- info 1
servo ID 1:
  Position     : 2049 / 4095   (180.1°)
  Speed     :    0 step/seconds
  Load     :  0.0 %
  Voltage     :  7.4 V
  Temperature     :   30 °C
  Current     :    0 mA
  In motion   : No
```

One more line will be added when there is an alarm. `⚠ Alarm : status code 0x01`(bit0=voltage abnormality). Position conversion: 4096 steps = 360°.

### move - go to the specified location

```bash
$ cargo run -- move 1 2048 --speed 1000
servo 1 -> Target 2048, Waiting in place...
In place: Current location 2049 (180.1°)
```

- `pos`:Target position 0~4095 (2048 is the median)
- `--speed`: steps/second, the larger the value, the faster;`--time ms`: Expected time consumption, 0 means no limit
- Actual positioning accuracy: deviation ≤1 step (about 0.09°)

### test - complete test of a single servo

```bash
$ cargo run -- test 1
== Test servo ID 1 ==
  Model=777  Voltage=7.4V  Temperature=30°C  Position=2049
  Target 2048 -> Actual 2049  Deviation   1  OK
  Target 1024 -> Actual 1025  Deviation   1  OK
  Target 3072 -> Actual 3072  Deviation   0  OK
  Target 2048 -> Actual 2049  Deviation   1  OK
-- Report: servo 1 --
  Model=777  Voltage=7.4V  Temperature=30°C
  Peak current=84mA  Peak load=38.8%  Maximum position deviation=1
  Result: ✅ PASS
```

### test-all - batch testing (multiple servos)

The effect when connecting multiple servos (each servo outputs a complete report first, and finally summarizes it):

```bash
$ cargo run -- test-all
Scanning [##############################] 254/254  Found 2 Only the servo with number 0001: can completely receive this command and return the response message.
Discovery 2 A servo: [1, 2]
... (Each servo outputs one copy test Report) ...
==== Batch test summary ====
ID   Model     Voltage V    Temperature°C  Peak current mA   Peak load%    Position deviation   Result
1    777      7.4      30      84          38.8        1        PASS
2    777      7.4      29      79          35.2        1        PASS
```

> Note: The ID=2 line above is schematic data. During actual measurement, the actual reading of your servo shall prevail.

### read - read any register (for learning memory tables)

```bash
$ cargo run -- read 1 14 2
servo 1 Address 14 Starting 2 Byte: 50 28      # Voltage upper limit 0x50=80→8.0V, lower limit 0x28=40→4.0V
$ cargo run -- read 1 3 2
servo 1 Address 3 Starting 2 Byte: 09 03       # Model = 0x0309 = 777 (little endian)
```

### raw - low-level diagnosis (troubleshooting communication problems)

```bash
$ cargo run -- raw 1
PING:
  Send: FF FF 01 02 01 FB
  Received: FF FF 01 02 01 FB               # Normal response(error=01 Indicates a voltage alarm)
READ Status area(Address 56,15 Byte):
  Send: FF FF 01 04 02 38 0F B1
  Received: FF FF 01 11 01 EB 0F 00 00 ...  # 15 Byte status raw data
```

"Received" is empty = the servo does not respond (check power supply/wiring/baud rate); it is exactly the same as sent and there is no second packet = the adapter board echoes.

### set-id - modify the servo ID

```bash
$ cargo run -- set-id 1 2    # ⚠ Only this one servo can be connected to the bus
ID 1 Online, ready to be modified to 2 ...
✅ Modification successful: ID 1 -> 2(Still valid after power outage and restart)
```

## Multiple servos: change the ID first and then connect to the bus

The factory ID of new servos is all 1. If multiple servos with the same ID are connected to the same bus, it will**Simultaneous response, conflict with each other**
(The scan may show only 1, or none may be scanned). Correct approach:

1. On the bus**Only pick up one**Servo
2. `cargo run -- set-id 1 2` Change to new ID (EEPROM operation: automatically unlock → write → lock, not lost when power is off)
3. Power off, connect the next one, repeat to 3, 4,...
4. After everything is connected `cargo run -- scan` You should be able to see all servos, each with a different ID.

> ⚠ Note:`set-id` If there are multiple servos with the same ID on the bus during execution, they will be**together**Change to the same new ID.

## Actual measurement record

- Factory default: ID=1, baud rate 1M, model reading 777
- The power supply must match the version: the upper voltage limit of the 7.4V version (C001) is about 8.0V, and it will trigger when connected to 9V**Overvoltage alarm**(LED flashing, status code 0x01); 12V version (C018) uses 12V
- Actual measurement of position accuracy: target/actual deviation is only 1 step (approximately 0.09°)

## Test content (test / test-all)

1. ping response + read model
2. Baseline readings: voltage, temperature, position
3. Position scan: median 2048 → 1024 → 3072 → 2048, sampled every 20ms during motion
4. Statistics of peak current (mA), peak load (%), maximum position deviation
5. Determine PASS/FAIL (voltage anomalies, alarm levels, deviation exceeding limits, and excessive temperature rise will all be marked)

## Write your own test script

in `main.rs` In the light `test_one()` Just write, core API:

```rust
let mut bus = StsBus::open("/dev/ttyUSB0", 1_000_000)?;
bus.ping(1)?;                      // Are you online?
bus.move_to(1, 2048, 1000, 0)?;    // Rotation: id, Position, Speed, Time
let s = bus.read_status(1)?;       // Read back all status at once
println!("{}V {}mA {}°C", s.voltage, s.current_ma, s.temperature);
bus.set_torque(1, false)?;         // Release torque (can be broken by hand)
```

Register address see `sts.rs` Inside `reg` Module, complete definition of Chafeite's "STS3215 Serial Port Protocol Manual".

## FAQ

- **Permission denied**: `sudo usermod -aG dialout $USER` Log in again
- **Unable to scan servo**: Check the power supply (whether the servo light is on), baud rate (`--baud 115200` Try), whether TX/RX are connected reversely
- **Checksum error**: There is interference on the bus or the line is too long. Shorten the cable and check the grounding.
