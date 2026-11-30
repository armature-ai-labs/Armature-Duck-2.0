//! protocol.rs —— FT-SCS Customized serial port protocol (Feetech servo private protocol)
//!
//! [Protocol frame format —— Host sends package]
//! ```text
//!   byte sequence number:   0     1     2      3         4          5..N+4    N+5
//!   Content:     0xFF  0xFF   ID   Length   Instruction   Parameters...   Checksum
//! ```
//!   - Frame header: fixed two 0xFF, Used to allow the receiver to find the starting point of a frame;
//!   - ID: Target servo station number 0~253, 0xFE(254) is the broadcast address (all servos receive but do not respond));
//!   - Length = Number of parameters N + 2(Command byte 1 Only the servo with number 0001: can completely receive this command and return the response message. + Check byte 1 Only the servo with number 0001: can completely receive this command and return the response message.);
//!   - Checksum = Yes ID + Length + Instruction + All parameters Sum,
//!     Negation(~)Only keep low after 8 Bit. The receiver will recalculate it and discard it if it is inconsistent..
//!
//! [The format of the servo response packet is almost the same, except that the 4 Bytes are changed from ”command” to ”error status word””:
//! ```text
//!   0xFF  0xFF   ID   Length   Error   Parameters...   Checksum
//! ```
//!
//! [Rust Knowledge point: Why does this layer not touch the serial port??]
//! This layer only does ”byte array <-> Pure data conversion of ”structure”, without knowing the existence of the serial port.
//! The advantage is: you can do unit testing without hardware (see the bottom of the file #[cfg(test)] Module),
//! This is a typical approach to ”layered design”.

use crate::error::{Result, ServoError};

/// Frame header: FT-SCS The protocol uses two fixed 0xFF As the start mark of a frame.
pub const HEADER: [u8; 2] = [0xFF, 0xFF];

/// Broadcast ID: All servos on the bus will be executed, but no response packet will be returned..
/// Commonly used to write multiple servos simultaneously. Never use it to determine whether the servo is present when scanning.
pub const BROADCAST_ID: u8 = 0xFE;

/// Protocol Instruction Set (memory table document page 7, 19 The instructions mentioned in the line are all here).
///
/// [Rust Knowledge points: #[repr(u8)]]
/// By default Rust The memory layout of the enumeration is not guaranteed; plus #[repr(u8)]
/// Just force every member to use 1 Represented by bytes, the value is the number we specified,
/// like this `Instruction::Ping as u8` You can safely get the protocol bytes 0x01.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
#[repr(u8)]
pub enum Instruction {
    /// 0x01 Check whether the servo is online (handshake), and the servo responds to the response packet when it is working normally.
    Ping = 0x01,
    /// 0x02 Read memory table: parameters = [starting address, Number of bytes read]
    Read = 0x02,
    /// 0x03 Write memory table: parameters = [starting address, Data...], Effective immediately
    Write = 0x03,
    /// 0x04 Asynchronous writing(REG WRITE): The parameters are the same as the write command, but ”write them down” first and not execute them.,
    /// Waiting for receipt ACTION The instructions are executed uniformly (used for synchronized action of multiple servos))
    RegWrite = 0x04,
    /// 0x05 Before triggering execution REG WRITE Cached content
    Action = 0x05,
    /// 0x06 Restore factory settings(EPROM Return all to default values)
    Reset = 0x06,
    /// 0x08 Restart the servo: equivalent to power off and on again, SRAM from EPROM Reload.
    /// Can be used to verify without physically removing power EPROM Whether the write is actually written to disk
    Reboot = 0x08,
    /// 0x0A Status reset (reset lap count for multi-lap mode)
    ResetTurns = 0x0A,
    /// 0x0B Position calibration: no parameters = Calibrate the current position as the median 2048;
    /// belt 2 Byte parameter (little endian)= Calibrated to specified reading.
    /// The servo is automatically calculated and modified after receiving it. 31 No. position offset register,
    /// This is Feetech FD Command corresponding to the ”Set Zero” button of the debugging software.
    /// Attention: HD-1910(HLS System firmware ≥3.43)Old ”torque switch write” is not supported 128”Calibration,
    /// This command must be used; and the response ”success” does not mean it is effective. It must be read back to confirm after calibration..
    Calibrate = 0x0B,
    /// 0x83 Synchronous writing: one command writes the same address to multiple servos at the same time
    SyncWrite = 0x83,
}

/// Calculation FT-SCS Checksum: Add all bytes and negate them bitwise, leaving only the low 8 Bit.
///
/// [Rust Knowledge points: `impl IntoIterator` with generics]
/// Use generics for parameters + trait bound, Let this function receive both `&[u8]` Can also receive `Vec<u8>`,
/// The caller is more free.`.iter()` Generate iterator, `.fold(0u8, ...)` Is ”folded” accumulation.
/// wrapping_add It is the addition of ”wrap around when overflowing” —— The checksum must be modulo 256,
/// If you use normal `+`, Overflow in debug mode will directly panic(Program crash),
/// This is Rust Help you discover the protection mechanism for arithmetic errors. Here we explicitly state ”I just want to wrap around”.
pub fn checksum(bytes: &[u8]) -> u8 {
    let sum = bytes
        .iter()
        .fold(0u8, |acc, &b| acc.wrapping_add(b));
    !sum // `!` Bitwise negation of integers(NOT), Yes bool is logical negation
}

/// Assemble a complete delivery package.
///
/// [Rust Knowledge points: Vec With Ownership]
/// Created inside the function Vec<u8> and ”return” it to the caller —— Ownership is transferred,
/// No malloc/free, There is no garbage collection. The compiler determines who is responsible for release at compile time..
pub fn build_packet(id: u8, inst: Instruction, params: &[u8]) -> Vec<u8> {
    // Length = Command(1) + Number of parameters + Verification(1)
    let length = (params.len() + 2) as u8;

    // with_capacity Pre-allocate just enough memory to avoid push Repeated expansion when
    let mut pkt = Vec::with_capacity(params.len() + 6);
    pkt.extend_from_slice(&HEADER);
    pkt.push(id);
    pkt.push(length);
    pkt.push(inst as u8);
    pkt.extend_from_slice(params);
    // Checksum coverage ID..=The last parameter (excluding frame header)
    pkt.push(checksum(&pkt[2..]));
    pkt
}

/// Parsed servo response packet.
pub struct StatusPacket {
    /// Answering servo ID
    pub id: u8,
    /// Error status word: 0 means normal; not 0 Each bit represents an anomaly
    /// (BIT0 Voltage / BIT1 Magnetic encoding / BIT2 Temperature / BIT3 Current)
    pub error: u8,
    /// The data carried in the response (the return value of the read command is placed here)
    pub params: Vec<u8>,
}

/// Parse the received string of raw bytes into StatusPacket, And do complete verification.
///
/// [Rust Knowledge point: use Result Make a ”combinable verification pipeline””]
/// Advance every time the check fails. return Err(...), The path to success is written down smoothly.,
/// Avoid nesting layers if/else(The so-called ”defensive statement” style).
pub fn parse_status(buf: &[u8]) -> Result<StatusPacket> {
    // Minimum one frame 6 Byte: Frame header 2 + ID + Length + Error + Checksum
    if buf.len() < 6 {
        return Err(ServoError::Malformed("The response packet is too short and insufficient. 6 Byte".into()));
    }
    if buf[0] != HEADER[0] || buf[1] != HEADER[1] {
        return Err(ServoError::Malformed("The frame header is not 0xFF 0xFF".into()));
    }
    let id = buf[2];
    let length = buf[3] as usize;
    // Length The total length claimed by the field = Frame header 2 + ID + Length + Length value of
    if buf.len() != length + 4 {
        return Err(ServoError::Malformed("Packet length and Length Field does not match".into()));
    }
    // Recalculate checksum (the range is also ID before check byte)
    let expect = checksum(&buf[2..buf.len() - 1]);
    if expect != buf[buf.len() - 1] {
        return Err(ServoError::Checksum);
    }
    Ok(StatusPacket {
        id,
        error: buf[4],
        // Parameter area = after the error byte and before the check byte; may be empty (such as PING Answer)
        params: buf[5..buf.len() - 1].to_vec(),
    })
}

/// Send the servo status word (response packet Error Byte / Memory table 65 address) translated into Chinese description.
///
/// [Rust Knowledge point: bit operations + Vec<String> + join]
/// Status word is bitwise encoded: BIT0(1)=Voltage BIT1(2)=Magnetic encoding BIT2(4)=Temperature BIT3(8)=Current.
/// When multiple exceptions exist at the same time, the value is the sum of all the exceptions, so use `&` Bit-by-bit test.
pub fn describe_status(status: u8) -> String {
    if status == 0 {
        return "normal".to_string();
    }
    let mut problems: Vec<&str> = Vec::new();
    // [Rust Knowledge point: iterator-type bit check]Here we use ordinary array loop, simple and straightforward
    let bits = [
        (1 << 0, "Abnormal voltage"),
        (1 << 1, "Magnetic encoder abnormality"),
        (1 << 2, "Overheating"),
        (1 << 3, "Overcurrent"),
    ];
    for (bit, name) in bits {
        if status & bit != 0 {
            problems.push(name);
        }
    }
    problems.join(" + ")
}

// =============================================================================
// [Rust Knowledge point: unit testing]
// `#[cfg(test)]` Indicates that this module is only available in `cargo test` Compiled only when it is released, it will not be included in the official release..
// The protocol layer is a pure function and does not rely on hardware. It is most suitable to use unit testing to ensure correctness..
// =============================================================================
#[cfg(test)]
mod tests {
    use super::*; // Import the entire content of the parent module(super = Previous module)

    #[test]
    fn test_build_ping_packet() {
        // PING ID=1 Classic message of: FF FF 01 02 01 FB
        let pkt = build_packet(1, Instruction::Ping, &[]);
        assert_eq!(pkt, vec![0xFF, 0xFF, 0x01, 0x02, 0x01, 0xFB]);
    }

    #[test]
    fn test_checksum_wraps() {
        // 0xFF + 0xFF Will overflow u8, wrapping_add Should wrap around instead of panic
        assert_eq!(checksum(&[0xFF, 0xFF]), !0xFEu8);
    }

    #[test]
    fn test_parse_status_roundtrip() {
        // Create a legal response packet yourself (read address 56 Back 2 bytes), and then parse it back
        let raw = [0xFF, 0xFF, 0x01, 0x04, 0x00, 0x00, 0x08, 0xF2];
        let pkt = parse_status(&raw).expect("The legal package should be parsed successfully");
        assert_eq!(pkt.id, 1);
        assert_eq!(pkt.error, 0);
        assert_eq!(pkt.params, vec![0x00, 0x08]); // little endian: position = 0x0800 = 2048
    }

    #[test]
    fn test_parse_bad_checksum() {
        let raw = [0xFF, 0xFF, 0x01, 0x04, 0x00, 0x00, 0x08, 0x00]; // Check byte intentionally written incorrectly
        assert!(matches!(parse_status(&raw), Err(ServoError::Checksum)));
    }

    #[test]
    fn test_build_calibrate_packet() {
        // Position calibration ID=1 Calibrated to 2048(0x0800): FF FF 01 04 0B 00 08 E7
        let pkt = build_packet(1, Instruction::Calibrate, &2048u16.to_le_bytes());
        assert_eq!(pkt, vec![0xFF, 0xFF, 0x01, 0x04, 0x0B, 0x00, 0x08, 0xE7]);
        // no parameters = Calibrated to median 2048: FF FF 01 02 0B F1
        let pkt = build_packet(1, Instruction::Calibrate, &[]);
        assert_eq!(pkt, vec![0xFF, 0xFF, 0x01, 0x02, 0x0B, 0xF1]);
    }
}
