# HD1910M Servo Test Tool - Rust Practical Teaching Manual

> This manual is read in conjunction with the source code. Goal: Through a project that “really controls hardware”,
> Learn the core concepts of Rust and master the Feetech FT-SCS serial port servo protocol.
>
> Hardware: HD1910M servo (6V 12kg·cm, 360° magnetic encoding, TTL half-duplex serial port, with force control)
> Software: Rust 1.98+ / Raspberry Pi / CH340 USB to serial port

---

## Directory

1. [Hardware connection](#1-hardware-connection)
2. [Get started in five minutes](#2-get-started-in-five-minutes)
3. [Detailed explanation of FT-SCS communication protocol](#3-detailed-explanation-of-ft-scs-communication-protocol)
4. [Detailed explanation of memory table](#4-detailed-explanation-of-memory-table)
5. [Project structure and layered design](#5-project-structure-and-hierarchical-design)
6. [A detailed introduction to Rust knowledge points](#6-concise-explanation-of-rust-knowledge-points)
7. [Complete reference of the command](#7-complete-reference-of-commands)
8. [Experimental tutorial (hands-on)](#8-experimental-tutorial-hands-on)
9. [Safety Precautions](#9-safety-precautions)
10. [Troubleshooting common problems](#10-troubleshooting-common-problems)

---

## 1. Hardware connection

Servo pinout (AMP2.0-3P connector):

| Pin | Thread color | Function | Where to receive |
|------|------|------|----------|
| 1 | black | Signal (TTL serial port signal) | TX and RX of CH340 (half-duplex, see below) |
| 2 | black | Vcc (4~8.4V, typical 6V/7.4V) | **Positive terminal of external power supply**(Cannot be powered by USB!) |
| 3 | black | GND | Negative pole of external power supply,**Must be common ground with GND of CH340** |

Key points:

- **Half duplex**: The servo has only one signal line, which is used for both sending and receiving. CH340 is full-duplex (TX/RX separated),
  The simple connection method is to short-circuit the TX and RX of CH340 and then connect them to the servo signal line together - the cost is to send it out yourself
  The data will be recovered ("echoed") by itself. At this time, the running program needs to add `--echo` Parameter discard echo.
  A more standardized approach is to use Feetech’s official half-duplex adapter board (URT-1, etc.), which is not required. `--echo`.
- **Common ground**: The servo GND, power supply GND, and CH340 GND must be connected together, otherwise the communication will not be reliable.
- **Power supply**: The locked-rotor current can reach 1.6A (at 6V), the USB port cannot be used, so an independent power supply must be used.
- CH340 on Raspberry Pi is usually identified as `/dev/ttyUSB0`(default value of this tool).

---

## 2. Get started in five minutes

```bash
# Build (dependencies will be downloaded and compiled for the first time, and the product will be target/debug/)
cargo build

# Run this way every time in the future(cargo run Will be compiled first and then executed., -- The following are the parameters for our program)
cargo run -- scan

# You can also run the compiled binary directly
./target/debug/feetech-HD1910M-tester scan

# 1. Scan the servos on the bus (with progress bar)
./target/debug/feetech-HD1910M-tester scan

# 2. Read the entire memory table
./target/debug/feetech-HD1910M-tester dump

# 3. Real-time monitoring (location/Speed/Voltage/Temperature/Current, Ctrl+C Stop)
./target/debug/feetech-HD1910M-tester monitor

# 4. Go to 90° Position(1024 ≈ 90°, The median is 2048)
./target/debug/feetech-HD1910M-tester goto 1024

# 5. View all commands
./target/debug/feetech-HD1910M-tester --help
./target/debug/feetech-HD1910M-tester pid --help   # View help for a subcommand
```

Global parameters (can be placed before or after subcommands):

```
-p / --port     Serial port path, default /dev/ttyUSB0
-b / --baud     baud rate, default 1000000
-i / --id       servo ID, Default 1
-t / --timeout  Timeout in milliseconds, default 50(Can be adjusted to 20 Acceleration)
-v / --verbose  Print the original messages sent and received (learning protocol artifact!)
    --echo      TX/RX Enabled during short-circuit connection, discarding the echo
```

---

## 3. Detailed explanation of FT-SCS communication protocol

Corresponding source code:`src/protocol.rs`

Servo factory serial port configuration:**1Mbps, 8 data bits, no parity, 1 stop bit**(Specification Section 7-2).
The protocol is a classic "master-slave question and answer": the host (Raspberry Pi) sends a command packet, and the servo returns a response packet.

### 3.1 Host delivers package

```
 Byte:    0     1     2      3         4         5..N+4     N+5
 Content:  0xFF  0xFF   ID   Length  Instruction   Parameters...   Checksum
```

- **Frame header** `0xFF 0xFF`: Fixed two bytes, which the receiver relies on to align the starting point of a frame;
- **ID**:Target servo station number 0~253;`0xFE` is the broadcast address (all servos execute, but none respond);
- **Length** = Number of parameters N + 2 (command 1 byte + check 1 byte);
- **Checksum** = `~(ID + Length + Instruction + All parameters)` Take the lower 8 bits.
  The receiver recalculates. Inconsistency indicates a transmission error and the entire packet is discarded.

### 3.2 Servo response packet

The format is almost the same as the delivered package, except that the 4th byte is replaced by "command"**Error status word**”:

```
 0xFF  0xFF   ID   Length   Error   Parameters...   Checksum
```

Error is 0, which means normal; when it is not 0, it is interpreted bit by bit (BIT0 voltage / BIT1 magnetic encoding / BIT2 temperature / BIT3 current).

### 3.3 Instruction Set

| Command | value | Purpose |
|------|-----|------|
| PING | 0x01 | Shake hands to determine whether the servo is online |
| READ | 0x02 | Read memory table, parameter = [starting address, number of bytes] |
| WRITE | 0x03 | Write memory table, parameter = [Starting address, data...], effective immediately |
| REG WRITE | 0x04 | Asynchronous writing: cache first, not executed |
| ACTION | 0x05 | Trigger asynchronous writes of all caches (the key to synchronized actions of multiple servos) |
| RESET | 0x06 | Restore factory settings |
| SYNC WRITE | 0x83 | One message writes the same address to multiple servos. |

### 3.4 A real example

use `-v` Parameters can see the actual messages sent and received, for example `goto 911 --speed 500`:

```
>> Send: [FF, FF, 01, 05, 03, 2E, F4, 01, D3]   # WRITE Address 46(Speed) = 0x01F4 = 500
<< Receive: [FF, FF, 01, 02, 00, FC]               # Answer: Error=0 normal
>> Send: [FF, FF, 01, 04, 03, 28, 01, CE]       # WRITE Address 40(Torque switch) = 1
>> Send: [FF, FF, 01, 05, 03, 2A, 8F, 03, 3A]   # WRITE Address 42(target position) = 0x038F = 911
```

Hands-on verification of checksum:`0x01+0x05 = 0x06, +0x03 = 0x09, +0x2E = 0x37, +0xF4 = 0x12B, +0x01 = 0x12C`;
Only keep the lower 8 bits `0x2C`, bitwise negation `!0x2C = 0xD3` —— Exactly the same as the last byte of the message ✔

> **Practice**:Open `src/protocol.rs` Unit tests at the bottom (`cargo test`),
> It contains the complete assertion of the PING message. Try to verify it by hand.

---

## 4. Detailed explanation of memory table

Corresponding source code:`src/registers.rs`

The memory table is the "parameter registration table" inside the servo. Each address stores a parameter.**Two-byte data with low byte first (little endian)**.

### 4.1 Five Partitions

| Address | Partition | Permissions | Description |
|------|------|------|------|
| 0~4 | version information | Read only | Firmware/servo version number, byte order flag |
| 5~39 | EPROM configuration | Read and write | ID, baud rate, PID, protection parameters...**Can be saved when power off** |
| 40~55 | SRAM control | Read and write | Torque switch, target position/current/speed... take effect in real time, lost after power failure |
| 56~75 | SRAM feedback | Read only | Current position/speed/load/voltage/temperature/current |
| 77~86 | Factory parameters | Read only | Factory calibration value, do not change |

### 4.2 Lock flag (address No. 55) - EPROM power-down saving mechanism

This is the easiest mechanism to get into trouble:

- lock = **1 (factory default)**: Writing to the EPROM area (addresses 5~39) only changes the value in the memory.**Restore original value after power failure**;
- lock = **0**: The value written to the EPROM area will actually be burned into the EPROM.**Save after power off**.

So the standard process for "persisting a configuration" is:**Unlock → Write → Relock**.
This tool’s `set <Register> <value> --save`, `set-id`, `set-baud` All will automatically follow this process
(See `src/servo.rs` of `save_reg` function).

> Why can’t it stay unlocked all the time? EPROM has a write and erase life (approximately 100,000 times),
> Locking can prevent the servo from being damaged by crazy writing caused by program bugs.

### 4.3 Sign-Magnitude Encoding - Negative numbers are not two's complement!

Quantities with direction in Feetech protocol (position, speed, current, load, position offset)**No**Common with computers
Two's complement represents negative numbers, instead use "**sign bit + absolute value**”:

- Most quantities:**BIT15 is the direction bit**, the lower 15 bits are absolute values. For example `-100` encoded as `0x8000 | 100 = 0x8064`;
- Current load (address No. 60) special:**BIT10 is the direction bit**, the lower 10 bits are absolute values.

If you use the complement code to decode `0x8064`, you'd get -32668 instead of -100 -- completely wrong.
This tool is `src/registers.rs` of `decode_value`/`encode_value` unified processing,
each register `sign_bit` The field declares which bit it uses as the sign bit.

### 4.4 operating mode (address No. 33)

| value | Mode | Description |
|----|------|------|
| 0 | Position servo mode | Position closed loop + target current force limit (force controllable) |
| 1 | Motor constant speed mode | Speed closed loop, the speed does not decrease as the load increases (for wheel drive) |
| 2 | Motor constant current mode | Current closed loop, output constant torque |
| 3 | PWM open loop speed regulation | Duty cycle voltage regulation, no closed loop, speed fluctuates with load |
| 4 | Pure position PD mode | Proportional-derivative position closed loop (Sim2Real,**Factory default of this machine**) |

### Two sets of addresses for 4.5 PID parameters

This is the most subtle point in the memory table design:

- **EPROM configuration area**(21/22/23 position loop P/D/I, 37/39 speed loop P/I, 34/35 current loop P/I):
  Save "factory default value",**When powering on**Copied to the running area;
- **SRAM running area**(50 Kp / 51 Kd / 52 Ki): **Really effective at runtime**The value will take effect immediately if changed and will be lost after power failure.

Correct posture for adjusting parameters: use first `pid position --kp 40 --ram` Try again in the running area,
Wait until you are satisfied `pid position --kp 40 --save` Write to EPROM and save permanently.

Pay attention to the "meaning switches with the mode" in the operating area 50/51/52: in the position servo mode, it is the position loop PID;
In constant speed mode (mode 1), it becomes speed loop PI (Kd is invalid).

### 4.6 Protection register

- No. 13 maximum temperature limit (default 80°C, over-temperature shutdown torque);
- No. 14/15 Maximum/minimum input voltage (0.1V unit);
- No. 28 protection current (6.5mA unit) + No. 38 overcurrent protection time (10ms unit):
  If the current exceeds the limit for such a long time, it enters overcurrent protection (can be cleared by re-sending the position command);
- No. 19 unloading condition / No. 20 LED alarm condition:**bit mask**,
  BIT0(1)=voltage BIT1(2)=magnetic encoding BIT2(4)=overheating BIT3(8)=overcurrent, set to 1 to turn on.
  For example, turning on voltage + overheating protection at the same time is `1+4=5`.

---

## 5. Project structure and hierarchical design

```
FT-HD1901M_Servo/
├── Cargo.toml          # Project list: package name, version, third-party dependencies
├── src/
│   ├── main.rs         # No. 4 Layer: Command Line Definition and Distribution(clap)
│   ├── servo.rs        # No. 3 Layer: Serial port driver (open serial port, send and receive, timeout processing)
│   ├── protocol.rs     # No. 2 Layer: Protocol Packet/Unpack (pure data, no hardware touches))
│   ├── registers.rs    # No. 2 Layer: Memory table definition (pure data, does not touch the hardware)
│   └── error.rs        # Across all layers: unified error types
└── TUTORIAL.md         # This manual
```

**The meaning of layering**: The bottom two layers (protocol, registers) are pure data conversion and do not contain any serial port operations.
So you can do unit testing without hardware (`cargo test`). If all the code is mixed together,
To test the protocol logic, you have to actually connect a servo - this is "separation of concerns".

One-way flow of dependencies:`main.rs → servo.rs → protocol.rs / registers.rs`,
`error.rs` Used by all layers. The lower level never references the upper level.

---

## 6. Concise explanation of Rust knowledge points

Explain them in the order you encounter them in the source code. Each knowledge point is marked with the corresponding source code location.

### 6.1 Cargo and module system —— `Cargo.toml`, `src/main.rs` Beginning

- `Cargo.toml` Declare dependencies, automatically download from crates.io during build, and write `Cargo.lock` locked version;
- `mod error;` declare module,`use crate::error::Result;` Name in the imported module;
- `crate::` means "search from the project root", similar to an absolute path.

### 6.2 Error handling: Result and `?` —— `src/error.rs`

Rust has no exceptions. Function returns that may fail `Result<T, E>`:

```rust
// Traditional writing (verbose)
let port = match serialport::new(path, baud).open() {
    Ok(p) => p,
    Err(e) => return Err(ServoError::Serial(e)),
};

// use ? operator (equivalent, one line)
let port = serialport::new(path, baud).open()?;
```

`?` Semantics:**If it fails, convert the error type and return in advance. If it succeeds, take out the value and continue.**.
`#[from]` Annotation (provided by thiserror) Let `serialport::Error` Automatically converted to our own
`ServoError`, so a `?` That's enough.

**Why customize error enumeration?** The upper layer only faces one error type, use `match` can distinguish
"Timeout" (maybe the ID just doesn't exist, it's normal during scanning) and "Checksum Error" (there's a problem with the line).
See `servo.rs` of `ping()`.

### 6.3 Enumerations: Rust’s “ace feature” —— `src/error.rs`, `src/protocol.rs`

```rust
pub enum ServoError {
    Timeout,                        // without data
    Checksum,
    Malformed(&'static str),        // with a string
    ServoStatus(u8, String),        // With two data
}
```

Each member can carry different types and amounts of data. cooperate `match` of**Exhaustive check**
(Compilation fails if one member is omitted), very safe when refactoring:

```rust
match self.transact(id, Instruction::Ping, &[], true) {
    Ok(_) => Ok(true),
    Err(ServoError::Timeout) => Ok(false),  // Timeout = None of this ID, Not considered a failure
    Err(e) => Err(e),                        // Other errors continue to be thrown
}
```

### 6.4 Option: Eliminate null pointer —— `src/registers.rs` of `find_register`

"Lookup may have failed" returned in Rust `Option<&Register>`(`Some(x)` or `None`),
instead of null. The caller must handle the None case explicitly, the compiler enforces this guarantee:

```rust
let reg = find_register(name).ok_or_else(|| {
    ServoError::InvalidParam(format!("Unknown register \"{name}\""))
})?;  // If you can’t find it, just None Convert to Err and return
```

"Optional parameters" in the command line (such as `goto --speed`) too `Option<i64>`:
Yes `Some(value)`, no yes `None`, use `if let Some(s) = speed { ... }` Process.

### 6.5 Ownership and Borrowing: Language-Level Guarantees of Serial Port Exclusivity - `src/servo.rs`

Rust’s core rules:

1. There is exactly one of each value**Owner**(owner), the owner leaves the scope and the value is automatically released;
2. There can be as many as you want**Immutable borrowing**(`&T`), or**one**Variable borrow (`&mut T`), choose one of the two;
3. Borrowing cannot exceed the owner's lifetime.

The serial port handle is `Servo` Structure**Own**;Required by all operation methods `&mut self`.
The compiler therefore guarantees that only one code can operate the serial port at the same time.
**"Multiple threads writing to the serial port at the same time leads to message interleaving", a common bug in C, cannot be compiled in Rust.**

### 6.6 Structure and impl —— `src/servo.rs`

```rust
pub struct Servo {          // Data
    port: Box<dyn SerialPort>,
    discard_echo: bool,     // Private field (no pub), Cannot be modified externally
    verbose: bool,
}

impl Servo {                // behavior(method)
    pub fn connect(...) -> Result<Self> { ... }  // Associated function (similar to static method/Constructor)
    pub fn ping(&mut self, id: u8) -> Result<bool> { ... }  // &mut self = Variable borrows itself
}
```

`&self`(read-only borrowing)/ `&mut self`(variable borrow)/ `self`(Take ownership away) Three types of recipients,
"Whether this method will modify the object" is written into the function signature, which is visible to the caller at a glance.

### 6.7 Traits and trait objects - `Box<dyn SerialPort>`

Trait-like Java/Go interface.`serialport` Library serial ports are of different types on Linux/Windows/macOS,
But it all came true `SerialPort` trait.`Box<dyn SerialPort>` indicates
"Heap a value that implements this trait", we only use it through the methods defined by the trait.
This makes the code cross-platform and independent of concrete types.

### 6.8 Iterators and Closures – Scattered Everywhere

```rust
// protocol.rs: Folding summation (closure |acc, &b| ... Capture environment)
let sum = bytes.iter().fold(0u8, |acc, &b| acc.wrapping_add(b));

// main.rs: map + collect put Vec<u8> become Vec<String> Again join
let list: Vec<String> = found.iter().map(|id| id.to_string()).collect();

// main.rs: Comma separated string parsed into Vec<u8>
let ids: Result<Vec<u8>, _> = ids.split(',').map(|s| s.trim().parse::<u8>()).collect();
```

The iterator is**Zero-cost abstraction**: After compilation, it is equivalent to a handwritten for loop, with no runtime overhead.

### 6.9 derive macros and clap —— `src/main.rs`

```rust
#[derive(Parser)]                    // Let clap Automatically implement parameter analysis
struct Cli {
    /// This line of documentation comment will automatically become --help Help text in!
    #[arg(short, long, default_value_t = 1)]
    id: u8,
}
```

`#[derive(...)]` It is a "derived macro": code is automatically generated by the macro during compilation.
In this project `Debug`(automatic debugging printing),`Clone/Copy`(automatic copying),
`Error`(thiserror automatically implements the error trait),`Parser/Subcommand/ValueEnum`(clap) all of it.

### 6.10 Unit Tests - Bottom of Each File `#[cfg(test)] mod tests`

```rust
#[cfg(test)]           // only in cargo test When compiling, the release version does not contain
mod tests {
    use super::*;      // super = Parent module
    #[test]
    fn test_build_ping_packet() {
        assert_eq!(build_packet(1, Instruction::Ping, &[]),
                   vec![0xFF, 0xFF, 0x01, 0x02, 0x01, 0xFB]);
    }
}
```

Run `cargo test` That’s it. Testing of purely logical layers (protocols, memory tables) requires no hardware.

### 6.11 Quick Check on Commonly Used Tips

| Writing method | Meaning | Provenance |
|------|------|------|
| `wrapping_add` | Addition with overflow wraparound (checksum requires modulo 256) | protocol.rs |
| `u16::from_le_bytes([a, b])` | Two bytes are spelled into u16 in little endian format. | servo.rs |
| `to_le_bytes()` | u16 split into little-endian byte array | servo.rs |
| `Vec::with_capacity(n)` | Pre-allocate capacity to avoid repeated expansion | protocol.rs |
| `format!` / `println!` Inline variables `{value}` | String interpolation in Rust 2021 | everywhere |
| `.expect("...")` | Unpack when it is determined that it will not fail. If it fails, it will panic with a message. | servo.rs |
| `matches!(x, Err(...))` | Determine whether the value matches a pattern | protocol.rs test |
| `&[u8]` vs `Vec<u8>` | Slice borrowing vs array ownership | Function parameter design |

---

## 7. Complete reference of commands

> Default for all write operations**Only change the memory (power-off recovery)**; Registers in the EPROM area are added `--save` Save after power off
> (Automatically execute unlock→write→lock). This is designed to protect the EPROM lifespan.

### Query class

```bash
feetech-HD1910M-tester scan                          # Scan ID 0~253(With progress bar)
feetech-HD1910M-tester scan --from 1 --to 10         # Scan only part of
feetech-HD1910M-tester dump                          # Print the entire memory table (minutes 5 District, including unit and description)
feetech-HD1910M-tester get pos-p                     # Read a single register (supports English name)
feetech-HD1910M-tester get 21                        # Decimal addresses are also supported
feetech-HD1910M-tester get 0x15                      # and hexadecimal address
feetech-HD1910M-tester get status                    # Status words are automatically translated into Chinese
feetech-HD1910M-tester monitor                       # Real-time monitoring(Ctrl+C Stop)
feetech-HD1910M-tester monitor --interval 50 --count 100
```

### General write (covers all writable registers in the memory table)

```bash
feetech-HD1910M-tester set <Register> <value>             # Write memory (effective immediately, restored after power failure)
feetech-HD1910M-tester set <Register> <value> --save      # Write EPROM And save after power off
feetech-HD1910M-tester set <Register> <value> --defer     # Asynchronous write (cache)
feetech-HD1910M-tester action                        # Broadcast triggers asynchronous writes to all caches
feetech-HD1910M-tester swrite 1,2,3 goal-pos 2048    # Synchronous writing: multiple servos in the same register
```

Example:`set deadband-cw 3`, `set integral-limit 10 --save`, `set min-start-force 20`.

### ID/Baud Rate/Lock/Factory Reset

```bash
feetech-HD1910M-tester set-id 2              # put ID Change from current value to 2(Automatically save, use after modification -i 2 Connect)
feetech-HD1910M-tester set-baud 4            # Baud rate index 0~7 → Change here to 115200(Save, restart to take effect)
feetech-HD1910M-tester lock on               # Locked: EPROM Writing is not saved when power off (default state)
feetech-HD1910M-tester lock off              # Unlock: EPROM Write to save when power off
feetech-HD1910M-tester factory-reset         # Restore factory settings (use with caution!ID Return 1, Baud rate return 1M)
```

### Motion Control

```bash
feetech-HD1910M-tester mode 0                        # Position servo mode(0~4, See the meaning 4.4 Festival)
feetech-HD1910M-tester goto 2048                     # Go to neutral position (automatic torque on)
feetech-HD1910M-tester goto 1024 --speed 500 --acc 50
feetech-HD1910M-tester torque on / off / damp        # Torque switch / loose shaft / Damping (for teaching)
feetech-HD1910M-tester speed 1000                    # Running speed (in constant speed mode BIT15 Decide the direction)
```

### Torque/Force Control

```bash
feetech-HD1910M-tester torque-limit 500      # Torque limit 50%(0~1000 = 0~100%)
feetech-HD1910M-tester goal-current 100      # Target current ≈ 650mA(Unit 6.5mA)
feetech-HD1910M-tester set max-torque 800 --save     # Maximum torque 80%(EPROM, Power on and copy to 48 No.)
feetech-HD1910M-tester set protect-current 300 --save # Protection current ≈ 1.95A(EPROM)
feetech-HD1910M-tester set min-start-force 20 --save  # Minimum starting force 2%
```

### PID parameter adjustment (three rings)

```bash
feetech-HD1910M-tester pid position --kp 40 --kd 8            # Position loop, write EPROM Configuration (valid this time)
feetech-HD1910M-tester pid position --kp 40 --kd 8 --ram      # Write to the running area, effective immediately (recommended for parameter adjustment))
feetech-HD1910M-tester pid position --kp 40 --kd 8 --save     # Write EPROM And save after power off (after adjustment))
feetech-HD1910M-tester pid velocity --kp 60 --ki 20           # Speed loop (for constant speed mode))
feetech-HD1910M-tester pid current --kp 200 --ki 50           # Current loop (force control core)
```

### Protection and Limitation

```bash
feetech-HD1910M-tester protect --max-temp 80                          # Overtemperature threshold 80°C
feetech-HD1910M-tester protect --min-voltage 40 --max-voltage 100     # Voltage window 4.0~10.0V
feetech-HD1910M-tester protect --overcur-time 200                     # Overcurrent continues 2 Second trigger protection
feetech-HD1910M-tester protect --unload 12 --led 12                   # Overheating+Unload and flash when overcurrent occurs
feetech-HD1910M-tester limits 0 4095 --save                           # Angle limit (multi-turn mode setting 0 0)
feetech-HD1910M-tester limits 90 270 --deg --save                     # You can also enter by angle(0~360°)
feetech-HD1910M-tester offset -100 --save                             # Position offset (manual correction of zero position)
feetech-HD1910M-tester zero                                           # Zero calibration: the current position is calibrated to the neutral position 2048
feetech-HD1910M-tester zero --to 1024                                 # Or calibrate to the specified reading (automatic readback confirmation)
```

---

## 8. Experimental tutorial (hands-on)

> Do it in order, with "observation points" for each experiment. It is recommended to add `-v` Read the message.

### Experiment 1: Communication handshake and protocol observation

```bash
feetech-HD1910M-tester -v get pos
```

Observation point: sending packet `FF FF 01 04 02 38 02 ...` Medium `02` is the READ command,`38` is the starting address 56.
`02` Read 2 bytes; the little-endian byte of the current position can be found in the response packet. Hand calculated checksum verification.

### Experiment 2: Reading the Memory Table

```bash
feetech-HD1910M-tester dump
feetech-HD1910M-tester get mode        # See the current operating mode (factory = 4 Pure position PD)
feetech-HD1910M-tester get status      # Chinese analysis of status words
```

### Experiment 3: Torque Switch and Manual Teaching

```bash
feetech-HD1910M-tester torque off      # Loosen the shaft and turn the servo by hand
feetech-HD1910M-tester monitor         # Open another terminal to observe: the position changes as you turn, and the load≈0
feetech-HD1910M-tester torque damp     # Damping mode: Turn it by hand again, there is obvious resistance
feetech-HD1910M-tester torque on       # Restoring torque
```

### Experiment 3.5: Zero calibration (set the current mechanical position to the neutral position)

After mechanical assembly, the zero position is often not aligned with the servo center position 2048. In this case, use zero position calibration (equivalent to "Set Zero Position" in Feetech FD software):

```bash
feetech-HD1910M-tester torque off      # 1. loose shaft
# 2. Use your hands to move the joint to the zero position you want (don’t wait in the middle, gravity will push the joint out of the way))
feetech-HD1910M-tester zero            # 3. Calibrate immediately: the current position is calibrated to 2048, Save after power off
feetech-HD1910M-tester torque on       # 4. Restore torque (the current reading after calibration is 2048, No jump)
```

Observation point: The command will automatically read back "current position + No. 31 position offset" to confirm that the calibration is effective.
Note HD-1910 (HLS series firmware)**Not supported**The old "torque switch writes 128" calibration method (it will be successful but not effective),
required `zero` 0x0B position calibration command corresponding to the command. Do not calibrate in multi-turn mode.

### Experiment 4: Positional Movement and Feedback

```bash
feetech-HD1910M-tester monitor --count 100 &          # Background monitoring (or open another terminal)
feetech-HD1910M-tester goto 1024 --speed 300
feetech-HD1910M-tester goto 3072 --speed 1000
```

Observation Point:`moving` The flag changes to 1 when moving; the speed first increases and then decreases (trapezoidal planning);
After reaching the position, the position is stable at the target ±1 (the effect of the insensitive zone).

### Experiment 5: PID parameter adjustment (running area, safe and reversible)

```bash
# Kp Turn down → The movement becomes soft and the position is slow.
feetech-HD1910M-tester pid position --kp 8 --ram
feetech-HD1910M-tester goto 1024

# Kp Turn it up → Fast response but may jitter/Buzzing
feetech-HD1910M-tester pid position --kp 80 --ram
feetech-HD1910M-tester goto 3072

# Restore factory values(dump What I saw in pos-p=32), Or power on again to automatically restore
feetech-HD1910M-tester pid position --kp 32 --kd 40 --ram
```

### Experiment 6: Force Control (Target Current Limit)

```bash
feetech-HD1910M-tester mode 0                 # Position servo mode (position+Current limiting)
feetech-HD1910M-tester goal-current 30        # Target current ≈ 195mA, Strength becomes very small
feetech-HD1910M-tester goto 2048
# Gently block the servo with your hand: it cannot push you and the current is clamped to the set value.(monitor Look inside the current)
feetech-HD1910M-tester goal-current 500       # Recovery(≈3.25A Upper limit)
```

### Experiment 7: Protection Function

```bash
feetech-HD1910M-tester protect --max-temp 40  # Temperature threshold lowered to 40°C
# Cover the servo with your hand or wait for it to heat up...over 40°C Rear torque off, get status Display overheating
feetech-HD1910M-tester protect --max-temp 80  # Remember to call back after playing
```

### Experiment 8: EPROM Lock Mechanism Verification

```bash
feetech-HD1910M-tester set resp-level 1       # No addition --save: Only change the memory
feetech-HD1910M-tester get lock               # See the current lock status (default 1)
feetech-HD1910M-tester set min-angle 10       # Change the value
# Cut off power to the servo and restart it, then dump: min-angle Restore to 0 —— Because of the lock=1 Not saved
feetech-HD1910M-tester set min-angle 10 --save
# Power off and restart again: this time the value is retained.
feetech-HD1910M-tester set min-angle 0 --save # Recover after experiment
```

### Experiment 9: Change ID (the first step in multi-server networking)

```bash
feetech-HD1910M-tester set-id 2               # The current servo becomes ID 2
feetech-HD1910M-tester -i 2 dump              # Use new ID Connect
feetech-HD1910M-tester -i 2 set-id 1          # Change back (during single servo exercise)
```

### Experiment 10: Asynchronous writing and synchronous writing (for synchronization of multiple servos, more than 2 servos are required)

```bash
feetech-HD1910M-tester -i 1 set goal-pos 1024 --defer   # Cache, not moving
feetech-HD1910M-tester -i 2 set goal-pos 3072 --defer   # Cache, not moving
feetech-HD1910M-tester action                            # Broadcast: Two stations start at the same time!
```

---

## 9. Safety Precautions

1. **Jam will cause heat**: The current can reach 1.6A when locked for a long time, and the temperature rises quickly. When doing force control experiments
   use `torque-limit` or `goal-current` Limit output, monitor focuses on temperature.
2. **EPROM life**: Approximately 100,000 erases. Always used during parameter adjustment stage `--ram` Or without `--save`,
   Confirm and save. Don't be in a loop `--save`!
3. **Phase register (No. 18)**: Control the underlying configuration such as motor direction/encoder direction, etc.
   Indiscriminate modification will cause the servo to rotate out of control. Don't touch it unless you fully understand section 3.1 of the documentation.
4. **Before changing ID/Baud rate**: Confirm that you can reconnect with the new parameters (note them down!).
   Use if you forget `factory-reset` Or scan and retrieve it baud rate by baud rate.
5. **Mechanical installation**: During the experiment, do not swing the servo with load in the air to avoid hitting your hands or throwing away parts.

---

## 10. Troubleshooting common problems

| Phenomenon | Troubleshooting |
|------|------|
| `Response timeout` | ① Is the servo powered? ②GND is the same ground? ③Is the baud rate correct (default 1M, change it to `-b`)? ④Is the ID correct? (`scan` Looking for)? ⑤TX/RX short circuit connection method should be added `--echo` |
| `Serial port error: Permission denied` | Add the user to the dialout group:`sudo usermod -aG dialout $USER`, log in again |
| `Checksum error` | Line interference/poor contact, check the Dupont line; or the baud rate does not match |
| Can't scan but sure online | use `-t 30` Extend timeout; baud rate test:`-b 115200 scan` Wait |
| The servo reports an error "overcurrent" | Re-send the position command to clear it; long-term countermeasure: lower protect-current or torque-limit |
| After changing the configuration, it disappeared after restarting. | EPROM writing needs to add `--save`(Lock mechanism, see Section 4.2) |
| Position reading is weirdly large negative number | Won't happen - but know why: sign-magnitude encoding mistaken for complement (see Section 4.3) |

---

## Attachment: Recommended learning path

1. First run through experiments 1~4 to establish intuition about the protocol and memory table;
2. Read through `src/protocol.rs`(shortest, 200 lines), understand packaging/unpacking;
3. Read `src/registers.rs`, understand the idea of "turning document tables into code";
4. Read `src/servo.rs`, focus on understanding `&mut self`, Result, `?` concatenation of;
5. Read `src/main.rs`, see clap declarative CLI and match distribution;
6. Modify the code and practice: give `dump` Add "only display registers different from factory values" function;
   Or add one `wave` Subcommand makes the servo swing sinusoidally and observe it with monitor.

Happy studying!
