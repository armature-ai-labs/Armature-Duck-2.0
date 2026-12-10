//! Minimal implementation of the FEETECH STS3215 bus servo protocol (FEETECH STS/SCS serial protocol).
//!
//! Packet format (bytes sent over UART, default 1,000,000 baud 8N1):
//!   [0xFF, 0xFF, ID, LENGTH, INSTRUCTION, PARAM1..PARAMn, CHECKSUM]
//!   - LENGTH    = param_count + 2 (instruction byte + checksum byte)
//!   - CHECKSUM  = low 8 bits of ~(ID + LENGTH + INSTRUCTION + all params)
//!
//! Servo response frames have the same layout, with ERROR status byte in place of INSTRUCTION.

use serialport::SerialPort;
use std::io::{self, ErrorKind};
use std::time::{Duration, Instant};

// ---- Instruction opcodes ----
pub const INST_PING: u8 = 0x01;
pub const INST_READ: u8 = 0x02;
pub const INST_WRITE: u8 = 0x03;

/// STS3215 memory map (common register addresses).
/// Cross-checked against the official FEETECH SDK `sms_sts.py` (FTServo_Python).
#[allow(dead_code)] // Full register table retained for reference
pub mod reg {
    // ---- EPROM read-only ----
    pub const FIRMWARE: u8 = 0; // 3 bytes, firmware version
    pub const MODEL_NUMBER: u8 = 3; // u16, model number
    // ---- EPROM read/write (write LOCK=0 before modifying) ----
    pub const ID: u8 = 5; // u8, servo ID
    pub const BAUD_RATE: u8 = 6; // u8, baud rate index: 0=1M, 4=115200, ...
    pub const MIN_POSITION: u8 = 9; // u16, minimum angle limit
    pub const MAX_POSITION: u8 = 11; // u16, maximum angle limit
    pub const MAX_TEMPERATURE: u8 = 13; // u8, max temperature protection
    pub const MAX_VOLTAGE: u8 = 14; // u8, max voltage, unit 0.1V
    pub const MIN_VOLTAGE: u8 = 15; // u8, min voltage, unit 0.1V
    pub const MODE: u8 = 33; // u8, 0=position mode, 1=wheel mode
    // ---- SRAM read/write ----
    pub const TORQUE_ENABLE: u8 = 40; // u8, torque enable: 1=on, 0=off
    pub const ACCELERATION: u8 = 41; // u8, acceleration
    pub const GOAL_POSITION: u8 = 42; // u16, goal position 0~4095
    pub const GOAL_TIME: u8 = 44; // u16, travel time in ms
    pub const GOAL_SPEED: u8 = 46; // u16, travel speed in steps/s
    pub const TORQUE_LIMIT: u8 = 48; // u16, torque limit
    pub const LOCK: u8 = 55; // u8, EEPROM lock: 0=unlocked, 1=locked
    // ---- SRAM read-only ----
    pub const PRESENT_POSITION: u8 = 56; // u16, present position 0~4095
    pub const PRESENT_SPEED: u8 = 58; // u16, present speed
    pub const PRESENT_LOAD: u8 = 60; // u16, present load: bit0~9=magnitude, bit10=direction, unit 0.1%
    pub const PRESENT_VOLTAGE: u8 = 62; // u8, present voltage, unit 0.1V
    pub const PRESENT_TEMPERATURE: u8 = 63; // u8, present temperature in deg C
    pub const SERVO_STATUS: u8 = 65; // u8, servo status (alarm bits)
    pub const MOVING: u8 = 66; // u8, moving flag
    pub const PRESENT_CURRENT: u8 = 69; // u16, present current, unit ~6.5mA
}

/// Live servo status read in one 15-byte burst starting at address 56.
#[derive(Debug, Clone)]
pub struct ServoStatus {
    pub position: u16,    // 0~4095
    pub speed: i16,       // steps/s (signed)
    pub load: i16,        // 0.1%, signed
    pub voltage: f32,     // V
    pub temperature: u8,  // deg C
    pub servo_status: u8, // non-zero indicates alarm (over-voltage/over-current/over-temp/etc.)
    pub moving: bool,
    pub current_ma: f32, // mA
}

impl ServoStatus {
    /// Convert position (0~4095) to angle in degrees.
    pub fn angle_deg(&self) -> f32 {
        self.position as f32 * 360.0 / 4096.0
    }
}

/// Opened serial bus handle used for all servo communication.
pub struct StsBus {
    port: Box<dyn SerialPort>,
    /// Maximum wait time for a single response packet
    timeout: Duration,
}

impl StsBus {
    /// Open a serial port, e.g. StsBus::open("/dev/ttyUSB0", 1_000_000)
    pub fn open(path: &str, baud: u32) -> io::Result<Self> {
        let port = serialport::new(path, baud)
            .data_bits(serialport::DataBits::Eight)
            .stop_bits(serialport::StopBits::One)
            .parity(serialport::Parity::None)
            .flow_control(serialport::FlowControl::None)
            .timeout(Duration::from_millis(20))
            .open()?;
        Ok(Self {
            port,
            timeout: Duration::from_millis(150),
        })
    }

    fn checksum(bytes: &[u8]) -> u8 {
        !bytes.iter().fold(0u8, |acc, b| acc.wrapping_add(*b))
    }

    /// Send one instruction packet.
    fn send_packet(&mut self, id: u8, inst: u8, params: &[u8]) -> io::Result<()> {
        let len = params.len() as u8 + 2;
        let mut pkt = Vec::with_capacity(6 + params.len());
        pkt.extend_from_slice(&[0xFF, 0xFF, id, len, inst]);
        pkt.extend_from_slice(params);
        pkt.push(Self::checksum(&pkt[2..]));
        self.port.write_all(&pkt)?;
        self.port.flush()
    }

    /// Read exactly n bytes before deadline.
    fn read_n(&mut self, n: usize, deadline: Instant) -> io::Result<Vec<u8>> {
        let mut buf = vec![0u8; n];
        let mut got = 0;
        while got < n {
            match self.port.read(&mut buf[got..]) {
                Ok(0) => {}
                Ok(k) => got += k,
                Err(e) if e.kind() == ErrorKind::TimedOut => {
                    if Instant::now() >= deadline {
                        return Err(io::Error::new(
                            ErrorKind::TimedOut,
                            "Timed out waiting for servo reply",
                        ));
                    }
                }
                Err(e) => return Err(e),
            }
        }
        Ok(buf)
    }

    /// Receive one response packet, returning (id, error, params).
    fn recv_packet(&mut self) -> io::Result<(u8, u8, Vec<u8>)> {
        let deadline = Instant::now() + self.timeout;
        // 1. Slide byte-by-byte until 0xFF 0xFF frame header
        let mut prev = self.read_n(1, deadline)?[0];
        loop {
            let cur = self.read_n(1, deadline)?[0];
            if prev == 0xFF && cur == 0xFF {
                break;
            }
            prev = cur;
        }
        // 2. id + length
        let head = self.read_n(2, deadline)?;
        let (id, len) = (head[0], head[1] as usize);
        // 3. error + params + checksum (length includes error and checksum)
        let body = self.read_n(len, deadline)?;
        let mut all = vec![id, len as u8];
        all.extend_from_slice(&body);
        if Self::checksum(&all) != 0x00 {
            let hex: Vec<String> = all.iter().map(|b| format!("{b:02X}")).collect();
            return Err(io::Error::new(
                ErrorKind::InvalidData,
                format!("Checksum error, received bytes: {}", hex.join(" ")),
            ));
        }
        let error = body[0];
        let params = body[1..body.len() - 1].to_vec();
        Ok((id, error, params))
    }

    /// Receive one response packet. Some half-duplex adapters echo TX bytes onto RX: an echo packet
    /// has identical bytes to TX (so the "error slot" equals the instruction byte). However, a ping
    /// reply with an active alarm (error=0x01) is byte-identical to a ping echo - so if the first
    /// packet looks like an echo, wait for a second packet; if that times out, treat the first as the real reply.
    fn recv_non_echo(&mut self, sent_id: u8, sent_inst: u8, sent_params: &[u8]) -> io::Result<(u8, u8, Vec<u8>)> {
        let first = self.recv_packet()?;
        let looks_like_echo = first.0 == sent_id && first.1 == sent_inst && first.2 == sent_params;
        if !looks_like_echo {
            return Ok(first);
        }
        match self.recv_packet() {
            Ok(second) => Ok(second), // second packet arrived: first was TX echo
            Err(e) if e.kind() == ErrorKind::TimedOut => Ok(first), // no second packet: first was the reply
            Err(e) => Err(e),
        }
    }

    /// Set RTS / DTR control lines (used by some adapters for TX/RX direction or enable).
    pub fn set_rts(&mut self, on: bool) -> io::Result<()> {
        self.port
            .write_request_to_send(on)
            .map_err(|e| io::Error::new(ErrorKind::Other, e.to_string()))
    }
    pub fn set_dtr(&mut self, on: bool) -> io::Result<()> {
        self.port
            .write_data_terminal_ready(on)
            .map_err(|e| io::Error::new(ErrorKind::Other, e.to_string()))
    }

    /// Scan ID range and return responding servo IDs.
    #[allow(dead_code)] // Retained as library API; CLI uses the progress-bar version
    pub fn scan(&mut self, from: u8, to: u8) -> Vec<u8> {
        let mut found = Vec::new();
        for id in from..=to {
            if self.ping(id).unwrap_or(false) {
                found.push(id);
            }
        }
        found
    }

    /// Diagnostics: send an arbitrary instruction packet and return all raw bytes received within 500 ms.
    /// Returns (sent_bytes, received_bytes).
    pub fn raw_exchange(&mut self, id: u8, inst: u8, params: &[u8]) -> io::Result<(Vec<u8>, Vec<u8>)> {
        self.port.clear(serialport::ClearBuffer::Input)?;
        // Rebuild TX packet for display
        let len = params.len() as u8 + 2;
        let mut sent = vec![0xFF, 0xFF, id, len, inst];
        sent.extend_from_slice(params);
        sent.push(Self::checksum(&sent[2..]));

        self.port.write_all(&sent)?;
        self.port.flush()?;

        let deadline = Instant::now() + Duration::from_millis(500);
        let mut out = Vec::new();
        let mut buf = [0u8; 64];
        while Instant::now() < deadline {
            match self.port.read(&mut buf) {
                Ok(n) if n > 0 => out.extend_from_slice(&buf[..n]),
                Ok(_) => {}
                Err(e) if e.kind() == ErrorKind::TimedOut => {}
                Err(e) => return Err(e),
            }
        }
        Ok((sent, out))
    }

    /// Probe whether a servo ID is online.
    /// Note: the response error byte carries alarm flags (e.g. bit0 = voltage fault);
    /// a servo with an active alarm still counts as "online".
    pub fn ping(&mut self, id: u8) -> io::Result<bool> {
        self.port.clear(serialport::ClearBuffer::Input)?;
        self.send_packet(id, INST_PING, &[])?;
        match self.recv_non_echo(id, INST_PING, &[]) {
            Ok((rid, _err, _)) => Ok(rid == id),
            Err(e) if e.kind() == ErrorKind::TimedOut => Ok(false),
            Err(e) => Err(e),
        }
    }

    /// Read len bytes from servo (len <= 250).
    /// Non-zero error byte (alarm status) is not treated as an error; payload is still returned.
    pub fn read(&mut self, id: u8, addr: u8, len: u8) -> io::Result<Vec<u8>> {
        self.port.clear(serialport::ClearBuffer::Input)?;
        self.send_packet(id, INST_READ, &[addr, len])?;
        let (rid, _err, params) = self.recv_non_echo(id, INST_READ, &[addr, len])?;
        if rid != id {
            return Err(io::Error::new(
                ErrorKind::InvalidData,
                format!("Reply ID mismatch: expected {id}, got {rid}"),
            ));
        }
        Ok(params)
    }

    pub fn read_u8(&mut self, id: u8, addr: u8) -> io::Result<u8> {
        Ok(self.read(id, addr, 1)?[0])
    }

    /// u16 values are little-endian (low byte first).
    pub fn read_u16(&mut self, id: u8, addr: u8) -> io::Result<u16> {
        let b = self.read(id, addr, 2)?;
        Ok(u16::from_le_bytes([b[0], b[1]]))
    }

    /// Write bytes (writing SRAM registers without servo reply is normal).
    pub fn write(&mut self, id: u8, addr: u8, data: &[u8]) -> io::Result<()> {
        let mut params = vec![addr];
        params.extend_from_slice(data);
        self.send_packet(id, INST_WRITE, &params)?;
        // Discard write ACK (if enabled) without failing on timeout
        let _ = self.recv_packet();
        Ok(())
    }

    pub fn write_u8(&mut self, id: u8, addr: u8, v: u8) -> io::Result<()> {
        self.write(id, addr, &[v])
    }

    #[allow(dead_code)] // Retained as library API
    pub fn write_u16(&mut self, id: u8, addr: u8, v: u16) -> io::Result<()> {
        self.write(id, addr, &v.to_le_bytes())
    }

    /// Torque enable: true = locked (controllable), false = released (free by hand).
    pub fn set_torque(&mut self, id: u8, enable: bool) -> io::Result<()> {
        self.write_u8(id, reg::TORQUE_ENABLE, enable as u8)
    }

    /// Move servo to target position (0~4095) with speed (steps/s) and time_ms (duration).
    /// Matches official SDK WritePosEx: writes 7 bytes starting at ACCELERATION (41).
    pub fn move_to(&mut self, id: u8, pos: u16, speed: u16, time_ms: u16) -> io::Result<()> {
        self.set_torque(id, true)?;
        let pos = pos.min(4095);
        let mut data = Vec::with_capacity(7);
        data.push(50); // acceleration
        data.extend_from_slice(&pos.to_le_bytes());
        data.extend_from_slice(&time_ms.to_le_bytes());
        data.extend_from_slice(&speed.to_le_bytes());
        self.write(id, reg::ACCELERATION, &data)
    }

    /// Burst-read 15 bytes from address 56 and parse into ServoStatus.
    pub fn read_status(&mut self, id: u8) -> io::Result<ServoStatus> {
        let b = self.read(id, reg::PRESENT_POSITION, 15)?;
        // b[0..2]  position  b[2..4] speed  b[4..6] load
        // b[6] voltage  b[7] temperature  b[8] write flag  b[9] status
        // b[10] moving  b[11..13] reserved  b[13..15] current
        let position = u16::from_le_bytes([b[0], b[1]]);
        let speed = sts_signed(i16::from_le_bytes([b[2], b[3]]));
        let load_raw = u16::from_le_bytes([b[4], b[5]]);
        // Load: bit0~9 = magnitude (0.1%), bit10 = direction
        let load = if load_raw & 0x0400 != 0 {
            -((load_raw & 0x03FF) as i16)
        } else {
            (load_raw & 0x03FF) as i16
        };
        let current_raw = i16::from_le_bytes([b[13], b[14]]);
        let current_ma = sts_signed(current_raw) as f32 * 6.5;
        Ok(ServoStatus {
            position,
            speed,
            load,
            voltage: b[6] as f32 * 0.1,
            temperature: b[7],
            servo_status: b[9],
            moving: b[10] != 0,
            current_ma,
        })
    }
}

/// 2-byte signed value in FEETECH protocol: bit15 is sign bit, low 15 bits are magnitude.
fn sts_signed(v: i16) -> i16 {
    if v & (1 << 15) != 0 {
        -(v & !(1 << 15))
    } else {
        v
    }
}
