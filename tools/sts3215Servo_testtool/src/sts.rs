//! Feetech STS3215 Bus servo communication protocol(FEETECH STS/SCS Minimal implementation of serial port protocol).
//!
//! Protocol frame format (each byte passes UART Send, default 1,000,000 Baud rate 8N1):
//!   [0xFF, 0xFF, ID, LENGTH, INSTRUCTION, PARAM1..PARAMn, CHECKSUM]
//!   - LENGTH    = Number of parameter bytes + 2(Command byte + Check byte)
//!   - CHECKSUM  = ~(ID + LENGTH + INSTRUCTION + All parameters) low 8 Bit
//!
//! The servo response frame format is the same, except that INSTRUCTION Replace with ERROR Status byte.

use serialport::SerialPort;
use std::io::{self, ErrorKind};
use std::time::{Duration, Instant};

// ---- command code ----
pub const INST_PING: u8 = 0x01;
pub const INST_READ: u8 = 0x02;
pub const INST_WRITE: u8 = 0x03;

/// STS3215 Memory table (commonly used register addresses).
/// Checked with Feetech official SDK `sms_sts.py`(FTServo_Python)Check.
#[allow(dead_code)] // The complete register table is retained as a lookup reference
pub mod reg {
    // ---- EPROM Read-only ----
    pub const FIRMWARE: u8 = 0; // 3 Byte, Firmware version
    pub const MODEL_NUMBER: u8 = 3; // u16, Model
    // ---- EPROM Read and write (write before modifying) LOCK=0 Unlock)----
    pub const ID: u8 = 5; // u8, servo ID
    pub const BAUD_RATE: u8 = 6; // u8, Baud rate index 0=1M 4=115200 ...
    pub const MIN_POSITION: u8 = 9; // u16, Minimum angle limit
    pub const MAX_POSITION: u8 = 11; // u16, Maximum angle limit
    pub const MAX_TEMPERATURE: u8 = 13; // u8, Maximum temperature protection
    pub const MAX_VOLTAGE: u8 = 14; // u8, Maximum voltage, Unit 0.1V
    pub const MIN_VOLTAGE: u8 = 15; // u8, Minimum voltage, Unit 0.1V
    pub const MODE: u8 = 33; // u8, 0=Position mode 1=Wheeled mode
    // ---- SRAM Read/write ----
    pub const TORQUE_ENABLE: u8 = 40; // u8, Torque switch 1=Lock 0=Release
    pub const ACCELERATION: u8 = 41; // u8, Acceleration
    pub const GOAL_POSITION: u8 = 42; // u16, target position 0~4095
    pub const GOAL_TIME: u8 = 44; // u16, Running time ms
    pub const GOAL_SPEED: u8 = 46; // u16, Running speed step/seconds
    pub const TORQUE_LIMIT: u8 = 48; // u16, Torque limit
    pub const LOCK: u8 = 55; // u8, EEPROM Lock: 0=Unlock 1=Lock
    // ---- SRAM Read-only ----
    pub const PRESENT_POSITION: u8 = 56; // u16, Current location 0~4095
    pub const PRESENT_SPEED: u8 = 58; // u16, Current speed
    pub const PRESENT_LOAD: u8 = 60; // u16, Current load bit0~9=Size bit10=Direction, Unit 0.1%
    pub const PRESENT_VOLTAGE: u8 = 62; // u8, Current voltage, Unit 0.1V
    pub const PRESENT_TEMPERATURE: u8 = 63; // u8, Current temperature °C
    pub const SERVO_STATUS: u8 = 65; // u8, Servo status (alarm bit)
    pub const MOVING: u8 = 66; // u8, Whether in motion
    pub const PRESENT_CURRENT: u8 = 69; // u16, Current current, Unit approx. 6.5mA
}

/// The real-time status of the servo read back once (slave address 56 Continuous reading 15 Parsed bytes).
#[derive(Debug, Clone)]
pub struct ServoStatus {
    pub position: u16,    // 0~4095
    pub speed: i16,       // step/Seconds (with direction)
    pub load: i16,        // 0.1%, With direction
    pub voltage: f32,     // V
    pub temperature: u8,  // °C
    pub servo_status: u8, // Not 0 Indicates an alarm (overvoltage/Overcurrent/Overheating, etc.)
    pub moving: bool,
    pub current_ma: f32, // mA
}

impl ServoStatus {
    /// Position 0~4095 Convert to angle (degrees).
    pub fn angle_deg(&self) -> f32 {
        self.position as f32 * 360.0 / 4096.0
    }
}

/// Bus after opening. All communication with the servo goes through it.
pub struct StsBus {
    port: Box<dyn SerialPort>,
    /// The maximum waiting time for a single read packet
    timeout: Duration,
}

impl StsBus {
    /// Open the serial port, for example StsBus::open("/dev/ttyUSB0", 1_000_000)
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

    /// Send a frame command packet.
    fn send_packet(&mut self, id: u8, inst: u8, params: &[u8]) -> io::Result<()> {
        let len = params.len() as u8 + 2;
        let mut pkt = Vec::with_capacity(6 + params.len());
        pkt.extend_from_slice(&[0xFF, 0xFF, id, len, inst]);
        pkt.extend_from_slice(params);
        pkt.push(Self::checksum(&pkt[2..]));
        self.port.write_all(&pkt)?;
        self.port.flush()
    }

    /// Read before deadline n bytes.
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
                            "Timeout waiting for servo response",
                        ));
                    }
                }
                Err(e) => return Err(e),
            }
        }
        Ok(buf)
    }

    /// Receive a frame response packet and return (id, error, Parameter area).
    fn recv_packet(&mut self) -> io::Result<(u8, u8, Vec<u8>)> {
        let deadline = Instant::now() + self.timeout;
        // 1. Slide byte by byte to find the frame header 0xFF 0xFF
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
        // 3. error + params + checksum(length Included error and checksum This 2 Byte)
        let body = self.read_n(len, deadline)?;
        let mut all = vec![id, len as u8];
        all.extend_from_slice(&body);
        if Self::checksum(&all) != 0x00 {
            let hex: Vec<String> = all.iter().map(|b| format!("{b:02X}")).collect();
            return Err(io::Error::new(
                ErrorKind::InvalidData,
                format!("Checksum error, Bytes received: {}", hex.join(" ")),
            ));
        }
        let error = body[0];
        let params = body[1..body.len() - 1].to_vec();
        Ok((id, error, params))
    }

    /// Receive a frame response packet. Some transfer boards will echo the sent content to RX: Echo package and send package
    /// The bytes are exactly the same("error Position"exactly equal to the instruction code). But note: when the servo is equipped with an alarm
    /// of ping Answer(error=0x01)with ping The echoes are indistinguishable in bytes - so the policy is:
    /// If the first packet is suspected of being echoed, wait for the second packet; if not, treat the first packet as a real response..
    fn recv_non_echo(&mut self, sent_id: u8, sent_inst: u8, sent_params: &[u8]) -> io::Result<(u8, u8, Vec<u8>)> {
        let first = self.recv_packet()?;
        let looks_like_echo = first.0 == sent_id && first.1 == sent_inst && first.2 == sent_params;
        if !looks_like_echo {
            return Ok(first);
        }
        match self.recv_packet() {
            Ok(second) => Ok(second), // There is a second packet: the first packet is echo
            Err(e) if e.kind() == ErrorKind::TimedOut => Ok(first), // No second packet: the first packet is the response
            Err(e) => Err(e),
        }
    }

    /// Settings RTS / DTR Control line (some adapter boards use it for sending and receiving direction or enabling).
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

    /// Broadcast scan: return the responding servo ID List.
    #[allow(dead_code)] // as library API Reserved; CLI Use version with progress bar
    pub fn scan(&mut self, from: u8, to: u8) -> Vec<u8> {
        let mut found = Vec::new();
        for id in from..=to {
            if self.ping(id).unwrap_or(false) {
                found.push(id);
            }
        }
        found
    }

    /// For diagnosis: send any command packet, followed by 500ms All raw bytes received within are returned unchanged.
    /// Back (Bytes sent, Bytes received).
    pub fn raw_exchange(&mut self, id: u8, inst: u8, params: &[u8]) -> io::Result<(Vec<u8>, Vec<u8>)> {
        self.port.clear(serialport::ClearBuffer::Input)?;
        // Re-spell the content to send for display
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

    /// Detect a ID Is the servo online?.
    /// Note: response packet error The byte is the alarm status of the servo (such as bit0=Abnormal voltage),
    /// Servo with alarm still counts"Online".
    pub fn ping(&mut self, id: u8) -> io::Result<bool> {
        self.port.clear(serialport::ClearBuffer::Input)?;
        self.send_packet(id, INST_PING, &[])?;
        match self.recv_non_echo(id, INST_PING, &[]) {
            Ok((rid, _err, _)) => Ok(rid == id),
            Err(e) if e.kind() == ErrorKind::TimedOut => Ok(false),
            Err(e) => Err(e),
        }
    }

    /// Read from servo len bytes(len <= 250).
    /// error Bytes (alarm status) are not considered failures and data is returned as usual.
    pub fn read(&mut self, id: u8, addr: u8, len: u8) -> io::Result<Vec<u8>> {
        self.port.clear(serialport::ClearBuffer::Input)?;
        self.send_packet(id, INST_READ, &[addr, len])?;
        let (rid, _err, params) = self.recv_non_echo(id, INST_READ, &[addr, len])?;
        if rid != id {
            return Err(io::Error::new(
                ErrorKind::InvalidData,
                format!("Answer ID No match: Expectation {id}, Received {rid}"),
            ));
        }
        Ok(params)
    }

    pub fn read_u8(&mut self, id: u8, addr: u8) -> io::Result<u8> {
        Ok(self.read(id, addr, 1)?[0])
    }

    /// u16 Little endian (low byte first)).
    pub fn read_u16(&mut self, id: u8, addr: u8) -> io::Result<u16> {
        let b = self.read(id, addr, 2)?;
        Ok(u16::from_le_bytes([b[0], b[1]]))
    }

    /// Write a number of bytes (write SRAM Register, it is normal when the servo does not respond).
    pub fn write(&mut self, id: u8, addr: u8, data: &[u8]) -> io::Result<()> {
        let mut params = vec![addr];
        params.extend_from_slice(data);
        self.send_packet(id, INST_WRITE, &params)?;
        // The response to the write command (if enabled) is discarded directly without blocking.
        let _ = self.recv_packet();
        Ok(())
    }

    pub fn write_u8(&mut self, id: u8, addr: u8, v: u8) -> io::Result<()> {
        self.write(id, addr, &[v])
    }

    #[allow(dead_code)] // Library API Reserved
    pub fn write_u16(&mut self, id: u8, addr: u8, v: u16) -> io::Result<()> {
        self.write(id, addr, &v.to_le_bytes())
    }

    /// Torque switch: true=Locking (controllable), false=Release (can be broken by hand)).
    pub fn set_torque(&mut self, id: u8, enable: bool) -> io::Result<()> {
        self.write_u8(id, reg::TORQUE_ENABLE, enable as u8)
    }

    /// Let the servo rotate to the target position(0~4095), speed for step/seconds, time_ms Time consuming for expectations.
    /// With the official SDK of WritePosEx Consistent: From ACCELERATION(41) Write once 7 Byte.
    pub fn move_to(&mut self, id: u8, pos: u16, speed: u16, time_ms: u16) -> io::Result<()> {
        self.set_torque(id, true)?;
        let pos = pos.min(4095);
        let mut data = Vec::with_capacity(7);
        data.push(50); // Acceleration
        data.extend_from_slice(&pos.to_le_bytes());
        data.extend_from_slice(&time_ms.to_le_bytes());
        data.extend_from_slice(&speed.to_le_bytes());
        self.write(id, reg::ACCELERATION, &data)
    }

    /// Read back the address once 56 Starting 15 Bytes and parsed into ServoStatus.
    pub fn read_status(&mut self, id: u8) -> io::Result<ServoStatus> {
        let b = self.read(id, reg::PRESENT_POSITION, 15)?;
        // b[0..2]  Position   b[2..4] Speed  b[4..6] Load
        // b[6] Voltage b[7] Temperature  b[8] Write logo  b[9] Status
        // b[10] In motion  b[11..13] Reserved  b[13..15] Current
        let position = u16::from_le_bytes([b[0], b[1]]);
        let speed = sts_signed(i16::from_le_bytes([b[2], b[3]]));
        let load_raw = u16::from_le_bytes([b[4], b[5]]);
        // Load: bit0~9 for size(0.1%), bit10 for direction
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

/// In Feetech Agreement 2 signed number of bytes: bit15 is the sign bit, low 15 The bit is a numerical value.
fn sts_signed(v: i16) -> i16 {
    if v & (1 << 15) != 0 {
        -(v & !(1 << 15))
    } else {
        v
    }
}
