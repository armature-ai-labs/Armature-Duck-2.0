//! servo.rs —— Servo driver layer: actually send the protocol packet to the serial port and parse the response
//!
//! [Hierarchical review]
//!   protocol.rs  Pure data: package / Unpacking (does not touch the hardware, can be unit tested))
//!   registers.rs Pure data: memory table definition (does not touch hardware, can be unit tested)
//!   servo.rs     This layer: open the serial port, send and receive bytes, handle timeouts and errors
//!   main.rs      Outermost layer: parse the command line and call this layer to complete the test required by the user
//!
//! [Rust Knowledge points: trait Object Box<dyn SerialPort>]
//! serialport The serial port implementation of the library on different operating systems is of different types..
//! `Box<dyn SerialPort>` means ”A certain implementation on the heap SerialPort trait Type of”,
//! We don’t care what it is, as long as it does read/write Just fine —— This is it
//! Rust ”Dynamic Distribution”, similar to Java Interface reference, but locally selected on demand with zero extra abstraction cost.

use std::io::{Read, Write};
use std::time::Duration;

use serialport::SerialPort;

use crate::error::{Result, ServoError};
use crate::protocol::{self, Instruction, StatusPacket, BROADCAST_ID};
use crate::registers::{self, Register};

/// Servo drive object. Have an exclusive serial port handle.
///
/// [Rust Knowledge point: Ownership guarantees ”exclusive access””]
/// The serial port is an exclusive resource, and there can only be one place sending and receiving at the same time..
/// Rust The ownership mechanism ensures this at compile time: the serial port handle is Servo Own,
/// If you want to operate the servo, you must go through `&mut self`(variable borrow), and only one variable borrow can exist at the same time,
/// Therefore, the problem of ”two threads reading and writing the serial port at the same time causing message confusion” is eliminated from the language level..
pub struct Servo {
    port: Box<dyn SerialPort>,
    /// If your hardware is TX/RX Simple connection method of direct short circuit, the data sent will be recovered by itself.,
    /// Set true After each transmission, the ”echo” is discarded and then the response is read..
    discard_echo: bool,
    /// Whether to print the original sent and received messages (useful when learning protocols)
    verbose: bool,
}

/// Servo real-time feedback data (memory table 56~69 Read back the address at one time).
///
/// [Rust Knowledge point: Structure derivation Debug]
/// #[derive(Debug)] Let us use `println!("{fb:?}")` Print the entire structure directly,
/// Very convenient when debugging.
#[derive(Debug)]
pub struct Feedback {
    /// Current location(0.087 Degree/unit, including direction bit; multi-turn mode includes number of turns)
    pub pos: i64,
    /// Current speed(0.732RPM/unit, including direction bit)
    pub vel: i64,
    /// Current load/Duty cycle(0.1%/Unit, BIT10 Direction bit)
    pub load: i64,
    /// Current voltage (unit V, converted to floating point)
    pub voltage: f64,
    /// Current temperature(°C)
    pub temp: i64,
    /// Servo status word(0=normal, bitwise indicates abnormality)
    pub status: u8,
    /// Moving logo
    pub moving: u8,
    /// Current current(mA, converted to floating point, including direction)
    pub current: f64,
}

impl Servo {
    /// Open the serial port and create the driver object.
    ///
    /// [Rust Knowledge points: ? Operator]
    /// `serialport::new(...).open()?` means: on failure, convert the error into
    /// ServoError and immediately return(Damn error.rs Inside #[from] Automatic conversion),
    /// Unpack and continue if successful. This makes error handling both strict and less verbose.
    pub fn connect(path: &str, baud: u32, timeout_ms: u64, discard_echo: bool, verbose: bool) -> Result<Self> {
        let port = serialport::new(path, baud)
            .timeout(Duration::from_millis(timeout_ms)) // every time read The longest wait for
            .data_bits(serialport::DataBits::Eight)     // 8 Data bit
            .parity(serialport::Parity::None)           // No verification
            .stop_bits(serialport::StopBits::One)       // 1 Stop bit —— Specification 7-2: 8bit, 1stop, No Parity
            .open()?;
        Ok(Servo { port, discard_echo, verbose })
    }

    // =========================================================================
    // Bottom layer sending and receiving
    // =========================================================================

    /// Send a command and wait for a response, returning the parsed response packet.
    /// This is a common channel for all instructions.
    fn transact(&mut self, id: u8, inst: Instruction, params: &[u8], expect_reply: bool) -> Result<StatusPacket> {
        let pkt = protocol::build_packet(id, inst, params);

        // Clear the remaining bytes in the receive buffer (the tail of the last communication, interference noise, etc.)),
        // Otherwise, the old data may be mistaken for this response..
        let _ = self.port.clear(serialport::ClearBuffer::Input);

        if self.verbose {
            eprintln!("  >> Send: {:02X?}", pkt);
        }

        // [Rust Knowledge points: &mut self transfer of]
        // write_all A variable borrowed serial port is required. because transact Borrowed by itself &mut self,
        // The compiler ensures that no one else can touch the serial port during this period.
        self.port.write_all(&pkt)?;
        self.port.flush()?;

        // Simple connection method(TX/RX short circuit) will receive the content it just sent first and discard the bytes of the same length.
        if self.discard_echo {
            let mut echo = vec![0u8; pkt.len()];
            let _ = self.port.read_exact(&mut echo);
        }

        // Broadcast address not responded; response level is 0 No response even when writing commands
        if !expect_reply || id == BROADCAST_ID {
            return Ok(StatusPacket { id, error: 0, params: Vec::new() });
        }

        let raw = self.recv_packet()?;
        if self.verbose {
            eprintln!("  << Receive: {:02X?}", raw);
        }
        let status = protocol::parse_status(&raw)?;
        // Verify the servo of the response ID Is it the object of our request?
        // (There may be multiple servos on the bus. Receiving responses from others indicates that there is a problem with the timing.)
        if status.id != id {
            return Err(ServoError::Malformed("Response packet ID Does not match request".into()));
        }
        if status.error != 0 {
            return Err(ServoError::ServoStatus(
                status.error,
                protocol::describe_status(status.error),
            ));
        }
        Ok(status)
    }

    /// Read a complete response packet from the serial port (find the frame header byte by byte → Read ID/Length → Read the rest).
    ///
    /// [Rust Knowledge point: Change the ”timeout” IO ”Error” translates to ”Business Error””]
    /// Serial port read timeout behaves as io::ErrorKind::TimedOut, We map it to
    /// ServoError::Timeout, Let upper management see more meaningful errors.
    fn recv_packet(&mut self) -> Result<Vec<u8>> {
        // Step 1: Scan byte by byte until the frame header is found 0xFF 0xFF
        // (There may be noise bytes on the bus. It cannot be assumed that the first byte is the frame header.)
        let mut window = [0u8; 2]; // Sliding window: save the last two bytes received
        let mut found = false;
        for _ in 0..64 {
            // Scan most 64 Byte, give up if not found
            let mut b = [0u8; 1];
            self.port.read_exact(&mut b).map_err(|e| match e.kind() {
                std::io::ErrorKind::TimedOut => ServoError::Timeout,
                _ => ServoError::Io(e),
            })?;
            window[0] = window[1];
            window[1] = b[0];
            if window == protocol::HEADER {
                found = true;
                break;
            }
        }
        if !found {
            return Err(ServoError::Malformed("Frame header not found 0xFF 0xFF".into()));
        }

        // Step 2: Read ID and Length
        let mut head = [0u8; 2];
        self.port.read_exact(&mut head).map_err(|e| match e.kind() {
            std::io::ErrorKind::TimedOut => ServoError::Timeout,
            _ => ServoError::Io(e),
        })?;
        let length = head[1] as usize;

        // Step 3: Press Length Read remaining bytes(Error + Parameters + Verification)
        let mut rest = vec![0u8; length];
        self.port.read_exact(&mut rest).map_err(|e| match e.kind() {
            std::io::ErrorKind::TimedOut => ServoError::Timeout,
            _ => ServoError::Io(e),
        })?;

        // Assemble a complete frame and hand it over to the protocol layer for analysis
        let mut full = Vec::with_capacity(4 + length);
        full.extend_from_slice(&protocol::HEADER);
        full.extend_from_slice(&head);
        full.extend_from_slice(&rest);
        Ok(full)
    }

    // =========================================================================
    // Command level API(One-to-one correspondence with the protocol instructions)
    // =========================================================================

    /// PING Handshake: Servo returns online Ok(true), Timeout return Ok(false), Other errors are thrown unchanged.
    ///
    /// [Rust Knowledge points: match Error types are handled separately]
    /// Timeout is just ”this ID ”No servo” is not considered a failure; other errors are real failures..
    pub fn ping(&mut self, id: u8) -> Result<bool> {
        match self.transact(id, Instruction::Ping, &[], true) {
            Ok(_) => Ok(true),
            Err(ServoError::Timeout) => Ok(false),
            Err(e) => Err(e),
        }
    }

    /// Read memory: from addr Start reading len bytes.
    pub fn read(&mut self, id: u8, addr: u8, len: u8) -> Result<Vec<u8>> {
        let resp = self.transact(id, Instruction::Read, &[addr, len], true)?;
        Ok(resp.params)
    }

    /// Write memory (effective immediately): from addr Start writing data.
    pub fn write(&mut self, id: u8, addr: u8, data: &[u8]) -> Result<()> {
        // Parameters = [starting address, Data...], Spell it out using iterators
        let mut params = Vec::with_capacity(data.len() + 1);
        params.push(addr);
        params.extend_from_slice(data);
        self.transact(id, Instruction::Write, &params, true)?;
        Ok(())
    }

    /// Asynchronous writing(REG WRITE): Cache first, wait action() Actual execution after broadcast.
    /// Typical use: separate multiple servos REG_WRITE target position, then a broadcast ACTION
    /// Let all servos start at the same time —— Basics of multi-axis synchronization.
    pub fn reg_write(&mut self, id: u8, addr: u8, data: &[u8]) -> Result<()> {
        let mut params = Vec::with_capacity(data.len() + 1);
        params.push(addr);
        params.extend_from_slice(data);
        self.transact(id, Instruction::RegWrite, &params, true)?;
        Ok(())
    }

    /// Broadcast ACTION: cached before triggering all servos execution REG_WRITE Content.
    pub fn action(&mut self) -> Result<()> {
        self.transact(BROADCAST_ID, Instruction::Action, &[], false)?;
        Ok(())
    }

    /// Synchronous write(SYNC WRITE 0x83): One message writes the same register to multiple servos..
    ///
    /// Message structure (broadcast ID, No response):
    ///   FF FF FE Length 0x83 starting address Data length [ID1 Data...] [ID2 Data...]... Checksum
    ///
    /// Typical scene: robotic arm 6 Each joint must receive the target position ”at the same time”,
    /// Writing roll calls one by one will be staggered by tens of milliseconds, and writing a message simultaneously will be all in place..
    pub fn sync_write(&mut self, ids: &[u8], reg: &Register, value: i64) -> Result<()> {
        if ids.is_empty() {
            return Err(ServoError::InvalidParam("Synchronous writing requires at least one target ID".into()));
        }
        reg.check_value(value)?;
        let val = registers::encode_value(value, reg.sign_bit);
        let data: Vec<u8> = if reg.size == 1 {
            vec![val as u8]
        } else {
            val.to_le_bytes().to_vec()
        };

        // Assembly parameters: starting address + Data length of each servo + for each servo [ID, Data...]
        let mut params = Vec::with_capacity(2 + ids.len() * (1 + data.len()));
        params.push(reg.addr);
        params.push(data.len() as u8);
        for &id in ids {
            params.push(id);
            params.extend_from_slice(&data);
        }
        // Synchronous writing is a broadcast command, and the servo will not respond after receiving it.
        self.transact(BROADCAST_ID, Instruction::SyncWrite, &params, false)?;
        Ok(())
    }

    /// Restore factory settings (address 5~39 of EPROM Return all to default values).
    pub fn factory_reset(&mut self, id: u8) -> Result<()> {
        self.transact(id, Instruction::Reset, &[], true)?;
        Ok(())
    }

    /// Restart the servo(0x08): Equivalent to power off and on again, SRAM from EPROM Reload.
    /// used for verification EPROM Whether the write is actually written to disk(robotd It is also used in the servo replacement process.).
    pub fn reboot(&mut self, id: u8) -> Result<()> {
        self.transact(id, Instruction::Reboot, &[], true)?;
        Ok(())
    }

    /// Position calibration(0x0B): Recalibrate the ”current position” of the servo to target Reading
    /// (None = Median 2048, With Fit FD The ”Set Zero” button of the debugging software is consistent).
    ///
    /// The servo is automatically calculated and modified after receiving it. 31 No. position offset register.
    /// [Attention]HD-1910(HLS System firmware ≥3.43)Old ”torque switch write” is not supported 128”Calibration,
    /// This command must be used. In addition, Feetech may also reply ”Success” for unsupported operations.”,
    /// So the caller should read back the position and offset registers after calibration to confirm (see zero Command).
    pub fn calibrate(&mut self, id: u8, target: Option<u16>) -> Result<()> {
        let params = match target {
            Some(t) => t.to_le_bytes().to_vec(), // Little endian: low byte first
            None => Vec::new(),
        };
        self.transact(id, Instruction::Calibrate, &params, true)?;
        Ok(())
    }

    // =========================================================================
    // Register level API(Combined with the memory table, automatically handle multi-byte, sign bit, and range checks)
    // =========================================================================

    /// Read a register and decode to a signed integer (automatically handles little endian and signed-Amplitude encoding).
    pub fn read_reg(&mut self, id: u8, reg: &Register) -> Result<i64> {
        let raw = self.read(id, reg.addr, reg.size)?;
        if raw.len() < reg.size as usize {
            return Err(ServoError::Malformed("The length of data read is insufficient.".into()));
        }
        // Little-endian splicing: the low address is the low byte (document page 2 Section: ”The low-order byte is at the previous address”)
        let val = if reg.size == 1 {
            raw[0] as u16
        } else {
            u16::from_le_bytes([raw[0], raw[1]])
        };
        Ok(registers::decode_value(val, reg.sign_bit))
    }

    /// Write a register (automatic range check, signed-Amplitude encoding, little-endian unpacking).
    ///
    /// Note: This function is written directly. If it is written EPROM Area and need to be saved after power off,
    /// Please use save_reg().
    pub fn write_reg(&mut self, id: u8, reg: &Register, value: i64) -> Result<()> {
        // [Defensive programming] Verify before writing: read-only registers refuse to write, out-of-range refuses to write.
        // The memory table is ours“schema”, It’s much better to intercept errors before sending than to have the servo misbehave.
        if reg.access == registers::Access::ReadOnly {
            return Err(ServoError::InvalidParam(format!(
                "Register {}({})It is read-only and cannot be written to.",
                reg.key, reg.cn
            )));
        }
        reg.check_value(value)?;
        let val = registers::encode_value(value, reg.sign_bit);
        let bytes = if reg.size == 1 {
            vec![val as u8]
        } else {
            val.to_le_bytes().to_vec() // Little endian: low byte first
        };
        self.write(id, reg.addr, &bytes)
    }

    /// Write EPROM Register and save when power off.
    ///
    /// [Important mechanism: lock flag(55 Address No.)]
    ///   Lock=1(Default): write EPROM The value of the area is only changed in the memory and will not be saved when the power is turned off.;
    ///   Lock=0: Write EPROM The value of the area will actually be written EPROM, Save after power off.
    /// So the persistence process is: unlocking(Write 0) → Write target register → Relock(Write 1).
    ///
    /// [Why can’t it stay unlocked all the time??]EPROM Has erasing and writing life (approx. 10 10,000 times),
    /// Keeping it locked prevents the program from bug The resulting crazy erasure damaged the servo..
    pub fn save_reg(&mut self, id: u8, reg: &Register, value: i64) -> Result<()> {
        if reg.area != registers::Area::Eprom {
            // SRAM The area takes effect in real time and will be lost in case of power failure. No unlocking process is required.
            return self.write_reg(id, reg, value);
        }
        let lock = registers::find_register("lock").expect("lock The register must exist");
        self.write_reg(id, lock, 0)?; // Unlock
        let result = self.write_reg(id, reg, value);
        // Re-lock regardless of whether the write is successful or not; `?` Get the result first to avoid mistakes and forget to lock
        let relock = self.write_reg(id, lock, 1);
        result.and(relock)
    }

    // =========================================================================
    // Advanced semantics API(Convenient methods for test scenarios)
    // =========================================================================

    /// Read back all real-time feedback at once(56~70 Total address number 15 Bytes, one read is much faster than multiple reads).
    pub fn read_feedback(&mut self, id: u8) -> Result<Feedback> {
        let raw = self.read(id, 56, 15)?;
        if raw.len() < 15 {
            return Err(ServoError::Malformed("Insufficient feedback data length".into()));
        }
        // Auxiliary closure: take 2 byte little endian value
        let u16le = |i: usize| u16::from_le_bytes([raw[i], raw[i + 1]]);
        Ok(Feedback {
            pos: registers::decode_value(u16le(0), Some(15)),        // 56 Current location
            vel: registers::decode_value(u16le(2), Some(15)),        // 58 Current speed
            load: registers::decode_value(u16le(4), Some(10)),       // 60 Current load BIT10 Direction bit
            voltage: raw[6] as f64 / 10.0,                           // 62 Voltage 0.1V
            temp: raw[7] as i64,                                     // 63 Temperature °C
            status: raw[9],                                          // 65 Servo status
            moving: raw[10],                                         // 66 Moving logo
            current: registers::decode_value(u16le(13), Some(15)) as f64 * 6.5, // 69 Current 6.5mA
        })
    }
}
