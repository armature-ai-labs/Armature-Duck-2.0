//! registers.rs —— HD1910M The complete ”data-based” definition of the servo memory table
//!
//! The memory table is a ”parameter registration table” inside the servo: each address stores a functional parameter.
//! This table comes from Feetech official documentation(doc.feetech.cn of HLS_2 memory table), divided into 5 area:
//!
//!   Address 0 ~ 4    Version information    (Read only: firmware version number, etc.)
//!   Address 5 ~ 39   EPROM Configuration  (Readable and writable, can be saved when powered down with the ”lock mark”)
//!   Address 40 ~ 55  SRAM Control   (Readable and writable, real-time control area, lost after power failure)
//!   Address 56 ~ 75  SRAM Feedback   (Read only: current location/Speed/Voltage/Temperature/Current…)
//!   Address 77 ~ 86  Factory parameters    (Read only: factory calibration value)
//!
//! [Rust Knowledge point: Turn ”document table” into ”compile-time constant””]
//! We write the entire table as one `&'static [Register]` constant array.
//! 'static Life cycle means that these data exist from the start to the end of the program.,
//! Does not occupy heap memory and has zero access overhead. The command line tool checks this table to verify parameters and print instructions.,
//! To add a new register, you only need to add a row to the table.

/// Register read and write permissions
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Access {
    /// Read only (feedback amount, version number, factory calibration value)
    ReadOnly,
    /// Readable and writable (configuration items, control items)
    ReadWrite,
}

impl Access {
    pub fn as_str(&self) -> &'static str {
        match self {
            Access::ReadOnly => "Read-only",
            Access::ReadWrite => "Read/write",
        }
    }
}

/// Memory table partition
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Area {
    Version,      // Version information
    Eprom,        // EPROM Configuration (can be saved after power off))
    SramControl,  // SRAM Real-time control
    SramFeedback, // SRAM Real-time feedback
    Factory,      // Factory calibration parameters
}

impl Area {
    pub fn as_str(&self) -> &'static str {
        match self {
            Area::Version => "Version information",
            Area::Eprom => "EPROM Configuration",
            Area::SramControl => "SRAM Control",
            Area::SramFeedback => "SRAM Feedback",
            Area::Factory => "Factory parameters",
        }
    }
}

/// A register definition (corresponding to a row in the official memory table).
///
/// [Rust Knowledge points: &'static str]
/// String literal (such as "target position")Compile directly into executable file,
/// The life cycle is 'static(Same life as the program), storing the structure does not require heap allocation.
pub struct Register {
    /// Starting address (decimal, consistent with official documentation)
    pub addr: u8,
    /// English key name used in the command line (such as "pos-p"), all lowercase
    pub key: &'static str,
    /// Chinese name (consistent with official documentation)
    pub cn: &'static str,
    /// Number of bytes occupied: 1 or 2(2 Byte data low byte first = little endian storage)
    pub size: u8,
    pub access: Access,
    pub area: Area,
    /// Physical unit (each LSB represents how much), such as "0.1V", "6.5mA"
    pub unit: &'static str,
    /// Legal value range (verify before writing to prevent bad servo configuration from being written))
    pub min: i64,
    pub max: i64,
    /// Symbol-Sign bit position of amplitude encoding:
    ///   None     —— unsigned number
    ///   Some(15) —— BIT15 It is the direction bit (position/Speed/Current, etc.)
    ///   Some(10) —— BIT10 It is the direction bit (current load)
    /// Feetech protocol uses ”sign bit” + ”Absolute value” represents negative numbers instead of the common two’s complement!
    pub sign_bit: Option<u8>,
    /// Remarks
    pub desc: &'static str,
}

impl Register {
    /// Value range verification before writing: out-of-bounds return Err, Intercept errors before sending.
    /// write_reg / sync_write / set --defer Wait for all write paths to share this verification.
    pub fn check_value(&self, value: i64) -> crate::error::Result<()> {
        if value < self.min || value > self.max {
            return Err(crate::error::ServoError::InvalidParam(format!(
                "value {value} Exceeded {}({})The legal range of {} ~ {}",
                self.key, self.cn, self.min, self.max
            )));
        }
        Ok(())
    }
}

/// The entire memory table (with the official HLS_2 Document line-by-line correspondence).
///
/// [Rust Knowledge point: constant array]
/// use const Statement, all contents are determined at compile time. When traversing, it is ordinary array iteration..
pub const REGISTERS: &[Register] = &[
    // ---------------- 2.1 Version information (read-only) ----------------
    Register { addr: 0,  key: "fw-major",    cn: "Firmware major version number", size: 1, access: Access::ReadOnly,  area: Area::Version, unit: "",      min: 0, max: 255,   sign_bit: None, desc: "Firmware major version number" },
    Register { addr: 1,  key: "fw-minor",    cn: "Firmware minor version number", size: 1, access: Access::ReadOnly,  area: Area::Version, unit: "",      min: 0, max: 255,   sign_bit: None, desc: "Firmware minor version number" },
    Register { addr: 2,  key: "endian",      cn: "END",         size: 1, access: Access::ReadOnly,  area: Area::Version, unit: "",      min: 0, max: 255,   sign_bit: None, desc: "0 Represents little-endian storage structure" },
    Register { addr: 3,  key: "servo-major", cn: "Servo main version number", size: 1, access: Access::ReadOnly,  area: Area::Version, unit: "",      min: 0, max: 255,   sign_bit: None, desc: "Servo main version number" },
    Register { addr: 4,  key: "servo-minor", cn: "Servo minor version number", size: 1, access: Access::ReadOnly,  area: Area::Version, unit: "",      min: 0, max: 255,   sign_bit: None, desc: "Servo minor version number" },

    // ---------------- 2.2 EPROM Configuration (read and write, can be saved after power off)) ----------------
    Register { addr: 5,  key: "id",              cn: "Lord ID",           size: 1, access: Access::ReadWrite, area: Area::Eprom, unit: "No.",     min: 0, max: 253,   sign_bit: None, desc: "The only master on the bus ID(Factory default 1), To the Lord ID Writing will modify the copy synchronously ID" },
    Register { addr: 6,  key: "baud",            cn: "Baud rate",         size: 1, access: Access::ReadWrite, area: Area::Eprom, unit: "",      min: 0, max: 7,     sign_bit: None, desc: "0~7 = 1000000/500000/250000/128000/115200/76800/57600/38400" },
    Register { addr: 7,  key: "id2",             cn: "Deputy ID",           size: 1, access: Access::ReadWrite, area: Area::Eprom, unit: "No.",     min: 0, max: 253,   sign_bit: None, desc: "Second identifier, suitable for writing/Asynchronous writing/Asynchronous execution/Synchronous write command" },
    Register { addr: 8,  key: "resp-level",      cn: "Answer status level",   size: 1, access: Access::ReadWrite, area: Area::Eprom, unit: "",      min: 0, max: 1,     sign_bit: None, desc: "0: Except read and PING No response from outside; 1: All commands answered" },
    Register { addr: 9,  key: "min-angle",       cn: "Minimum angle limit",   size: 2, access: Access::ReadWrite, area: Area::Eprom, unit: "0.087 Degree", min: 0, max: 4094,  sign_bit: None, desc: "In multi-turn absolute position control, this value is 0" },
    Register { addr: 11, key: "max-angle",       cn: "Maximum angle limit",   size: 2, access: Access::ReadWrite, area: Area::Eprom, unit: "0.087 Degree", min: 1, max: 4095,  sign_bit: None, desc: "In multi-turn absolute position control, this value is 0" },
    Register { addr: 13, key: "max-temp",        cn: "Maximum temperature limit",   size: 1, access: Access::ReadWrite, area: Area::Eprom, unit: "°C",    min: 0, max: 100,   sign_bit: None, desc: "Turn off the torque output when this temperature is exceeded (factory default 70°C Turn on protection)" },
    Register { addr: 14, key: "max-voltage",     cn: "Maximum input voltage",   size: 1, access: Access::ReadWrite, area: Area::Eprom, unit: "0.1V",  min: 0, max: 254,   sign_bit: None, desc: "When the voltage exceeds this value, it enters overvoltage protection." },
    Register { addr: 15, key: "min-voltage",     cn: "Minimum input voltage",   size: 1, access: Access::ReadWrite, area: Area::Eprom, unit: "0.1V",  min: 0, max: 254,   sign_bit: None, desc: "Enter under-voltage protection when the voltage is lower than this (factory default 4.0V)" },
    Register { addr: 16, key: "max-torque",      cn: "Maximum torque",       size: 2, access: Access::ReadWrite, area: Area::Eprom, unit: "0.1%",  min: 0, max: 1000,  sign_bit: None, desc: "assigned to 48 Address torque limit" },
    Register { addr: 18, key: "phase",           cn: "Phase",           size: 1, access: Access::ReadWrite, area: Area::Eprom, unit: "",      min: 0, max: 254,   sign_bit: None, desc: "Special function byte (direction/Encoder/PWM frequency, etc.), cannot be modified without special requirements!" },
    Register { addr: 19, key: "unload-cond",     cn: "Uninstall conditions",       size: 1, access: Access::ReadWrite, area: Area::Eprom, unit: "",      min: 0, max: 254,   sign_bit: None, desc: "Bit setting: BIT0 Voltage BIT1 Magnetic encoding BIT2 Overheating BIT3 Overcurrent, 1=Turn on protection" },
    Register { addr: 20, key: "led-alarm",       cn: "LED Alarm condition",    size: 1, access: Access::ReadWrite, area: Area::Eprom, unit: "",      min: 0, max: 254,   sign_bit: None, desc: "Bit setting: BIT0 Voltage BIT1 Magnetic encoding BIT2 Overheating BIT3 Overcurrent, 1=Turn on flashing light alarm" },
    Register { addr: 21, key: "pos-p",           cn: "Position loop P Proportional coefficient", size: 1, access: Access::ReadWrite, area: Area::Eprom, unit: "",      min: 0, max: 254,   sign_bit: None, desc: "Assign value to 50 Address No. Kp(Position loop ratio, 1/8)" },
    Register { addr: 22, key: "pos-d",           cn: "Position loop D Differential coefficient", size: 1, access: Access::ReadWrite, area: Area::Eprom, unit: "",      min: 0, max: 254,   sign_bit: None, desc: "Assign value to 51 Address No. Kd(Position loop differential, 1/4)" },
    Register { addr: 23, key: "pos-i",           cn: "Position loop I Integral coefficient", size: 1, access: Access::ReadWrite, area: Area::Eprom, unit: "",      min: 0, max: 254,   sign_bit: None, desc: "Assign value to 52 Address No. Ki" },
    Register { addr: 24, key: "min-start-force", cn: "Minimum starting force",     size: 1, access: Access::ReadWrite, area: Area::Eprom, unit: "0.1%",  min: 0, max: 254,   sign_bit: None, desc: "The minimum output starting torque of the servo" },
    Register { addr: 25, key: "integral-limit",  cn: "Points limit value",     size: 1, access: Access::ReadWrite, area: Area::Eprom, unit: "",      min: 0, max: 254,   sign_bit: None, desc: "Maximum integral value=The value*4, 0=Turn off points limit, mode 0 AND MODE 4 Effective" },
    Register { addr: 26, key: "deadband-cw",     cn: "Forward insensitive area",   size: 1, access: Access::ReadWrite, area: Area::Eprom, unit: "0.087 Degree", min: 0, max: 16,    sign_bit: None, desc: "The smallest unit is a minimum resolution angle" },
    Register { addr: 27, key: "deadband-ccw",    cn: "Negative insensitive area",   size: 1, access: Access::ReadWrite, area: Area::Eprom, unit: "0.087 Degree", min: 0, max: 16,    sign_bit: None, desc: "The smallest unit is a minimum resolution angle" },
    Register { addr: 28, key: "protect-current", cn: "Protection current",       size: 2, access: Access::ReadWrite, area: Area::Eprom, unit: "6.5mA", min: 0, max: 2047,  sign_bit: None, desc: "Assign value to 44 No. address target current" },
    Register { addr: 30, key: "angle-resolution",cn: "Angular resolution",     size: 1, access: Access::ReadWrite, area: Area::Eprom, unit: "",      min: 1, max: 128,   sign_bit: None, desc: "Amplification factor for the sensor’s minimum resolution angle" },
    Register { addr: 31, key: "pos-offset",      cn: "Position offset",       size: 2, access: Access::ReadWrite, area: Area::Eprom, unit: "0.087 Degree", min: -4095, max: 4095, sign_bit: Some(15), desc: "BIT15 is the direction bit, used to correct the mechanical zero position" },
    Register { addr: 33, key: "mode",            cn: "Operation mode",       size: 1, access: Access::ReadWrite, area: Area::Eprom, unit: "",      min: 0, max: 4,     sign_bit: None, desc: "0 Position servo(Position+Current limiting) 1 Motor constant speed 2 Motor constant current 3PWM Open loop speed regulation 4 Pure position PD(Sim2Real)" },
    Register { addr: 34, key: "cur-p",           cn: "Current Loop P Proportional coefficient", size: 1, access: Access::ReadWrite, area: Area::Eprom, unit: "",      min: 0, max: 254,   sign_bit: None, desc: "Current loop proportional coefficient (core parameter of force control)" },
    Register { addr: 35, key: "cur-i",           cn: "Current Loop I Integral coefficient", size: 1, access: Access::ReadWrite, area: Area::Eprom, unit: "",      min: 0, max: 254,   sign_bit: None, desc: "Current loop integral coefficient (core parameter of force control)" },
    Register { addr: 36, key: "reserved-36",     cn: "No definition(36)",     size: 1, access: Access::ReadWrite, area: Area::Eprom, unit: "",      min: 0, max: 255,   sign_bit: None, desc: "Undefined in official documents, modify with caution" },
    Register { addr: 37, key: "vel-p",           cn: "Speed closed loop P Proportional coefficient", size: 1, access: Access::ReadWrite, area: Area::Eprom, unit: "",   min: 0, max: 254,   sign_bit: None, desc: "Motor constant speed mode(Mode 1)Lower speed loop proportional coefficient, assigned to 50 No. Kp" },
    Register { addr: 38, key: "overcur-time",    cn: "Overcurrent protection time",   size: 1, access: Access::ReadWrite, area: Area::Eprom, unit: "10ms",  min: 0, max: 254,   sign_bit: None, desc: "The current exceeds the limit and then enters overcurrent protection." },
    Register { addr: 39, key: "vel-i",           cn: "Speed closed loop I Integral coefficient", size: 1, access: Access::ReadWrite, area: Area::Eprom, unit: "",   min: 0, max: 254,   sign_bit: None, desc: "Motor constant speed mode(Mode 1)Lower speed loop integral coefficient, assigned to 52 No. Ki" },

    // ---------------- 2.3 SRAM Control (read and write, lost when power off)) ----------------
    Register { addr: 40, key: "torque-switch", cn: "Torque switch",   size: 1, access: Access::ReadWrite, area: Area::SramControl, unit: "",     min: 0, max: 2,     sign_bit: None, desc: "0:Turn off torque output 1:Turn on torque output 2:Damping output" },
    Register { addr: 41, key: "acc",           cn: "Acceleration",     size: 1, access: Access::ReadWrite, area: Area::SramControl, unit: "8.7 Degree/seconds²", min: 0, max: 254, sign_bit: None, desc: "Run plus/Deceleration, 0 Indicates maximum acceleration" },
    Register { addr: 42, key: "goal-pos",      cn: "target position",   size: 2, access: Access::ReadWrite, area: Area::SramControl, unit: "0.087 Degree", min: -32767, max: 32767, sign_bit: Some(15), desc: "Absolute position control, BIT15 is the direction bit; multi-turn mode can exceed 4095" },
    Register { addr: 44, key: "goal-current",  cn: "Target current",   size: 2, access: Access::ReadWrite, area: Area::SramControl, unit: "6.5mA", min: -2047, max: 2047, sign_bit: Some(15), desc: "Delete mode 3 Maximum operating current of externally controlled motor; constant current mode BIT15 is the current direction bit; PWM Mode range-1000~1000 And BIT10 is the direction bit" },
    Register { addr: 46, key: "speed",         cn: "Running speed",   size: 2, access: Access::ReadWrite, area: Area::SramControl, unit: "0.732RPM", min: -32767, max: 32767, sign_bit: Some(15), desc: "Maximum operating speed of motor, 0=Stop; constant speed mode BIT15 is the speed direction bit" },
    Register { addr: 48, key: "torque-limit",  cn: "Torque limit",   size: 2, access: Access::ReadWrite, area: Area::SramControl, unit: "0.1%",  min: 0, max: 1000,  sign_bit: None, desc: "Control stall torque output (when powering on=16 Maximum torque)" },
    Register { addr: 50, key: "kp",            cn: "Running Kp",     size: 1, access: Access::ReadWrite, area: Area::SramControl, unit: "",     min: 0, max: 254,   sign_bit: None, desc: "Position servo:Position loop P(1/8); Constant speed mode:Speed Loop P(Effective in real time when running)" },
    Register { addr: 51, key: "kd",            cn: "Running Kd",     size: 1, access: Access::ReadWrite, area: Area::SramControl, unit: "",     min: 0, max: 254,   sign_bit: None, desc: "Position servo:Position loop D(1/4); Constant speed mode:Invalid" },
    Register { addr: 52, key: "ki",            cn: "Running Ki",     size: 1, access: Access::ReadWrite, area: Area::SramControl, unit: "",     min: 0, max: 254,   sign_bit: None, desc: "Position servo:Invalid; constant speed mode:Speed Loop I" },
    Register { addr: 53, key: "reserved-53",   cn: "No definition(53)", size: 1, access: Access::ReadWrite, area: Area::SramControl, unit: "",     min: 0, max: 255,   sign_bit: None, desc: "Undefined in official documents, modify with caution" },
    Register { addr: 54, key: "reserved-54",   cn: "No definition(54)", size: 1, access: Access::ReadWrite, area: Area::SramControl, unit: "",     min: 0, max: 255,   sign_bit: None, desc: "Undefined in official documents, modify with caution" },
    Register { addr: 55, key: "lock",          cn: "Lock symbol",     size: 1, access: Access::ReadWrite, area: Area::SramControl, unit: "",     min: 0, max: 1,     sign_bit: None, desc: "0:Close write lock(EPROM Write value and save when power off) 1:Open write lock(No saving when power off, default)" },

    // ---------------- 2.4 SRAM Feedback (read only) ----------------
    Register { addr: 56, key: "pos",            cn: "Current location",   size: 2, access: Access::ReadOnly, area: Area::SramFeedback, unit: "0.087 Degree",  min: -32767, max: 32767, sign_bit: Some(15), desc: "Current absolute position, BIT15 is the direction bit (multi-turn mode includes the number of turns)" },
    Register { addr: 58, key: "vel",            cn: "Current speed",   size: 2, access: Access::ReadOnly, area: Area::SramFeedback, unit: "0.732RPM", min: -32767, max: 32767, sign_bit: Some(15), desc: "Current motor rotation speed, BIT15 is the direction bit" },
    Register { addr: 60, key: "load",           cn: "Current load",   size: 2, access: Access::ReadOnly, area: Area::SramFeedback, unit: "0.1%",     min: -1000, max: 1000,   sign_bit: Some(10), desc: "Voltage duty cycle of the drive motor, BIT10 is the direction bit" },
    Register { addr: 62, key: "voltage",        cn: "Current voltage",   size: 1, access: Access::ReadOnly, area: Area::SramFeedback, unit: "0.1V",    min: 0, max: 255,   sign_bit: None, desc: "Current servo operating voltage" },
    Register { addr: 63, key: "temp",           cn: "Current temperature",   size: 1, access: Access::ReadOnly, area: Area::SramFeedback, unit: "°C",     min: 0, max: 255,   sign_bit: None, desc: "Current internal operating temperature of the servo" },
    Register { addr: 64, key: "async-flag",     cn: "Asynchronous write flag", size: 1, access: Access::ReadOnly, area: Area::SramFeedback, unit: "",       min: 0, max: 255,   sign_bit: None, desc: "Flag bit when using asynchronous write instructions" },
    Register { addr: 65, key: "status",         cn: "Servo status",   size: 1, access: Access::ReadOnly, area: Area::SramFeedback, unit: "",       min: 0, max: 255,   sign_bit: None, desc: "BIT0 Voltage BIT1 Magnetic encoding BIT2 Temperature BIT3 Current, set 1=Abnormal" },
    Register { addr: 66, key: "moving",         cn: "Moving logo",   size: 1, access: Access::ReadOnly, area: Area::SramFeedback, unit: "",       min: 0, max: 255,   sign_bit: None, desc: "BIT0:in motion 1; BIT1:in motion 1/Stop in place is 0" },
    Register { addr: 67, key: "goal-pos-fb",    cn: "Target position feedback", size: 2, access: Access::ReadOnly, area: Area::SramFeedback, unit: "0.087 Degree", min: 0, max: 65535, sign_bit: None, desc: "Current target position" },
    Register { addr: 69, key: "current",        cn: "Current current",   size: 2, access: Access::ReadOnly, area: Area::SramFeedback, unit: "6.5mA",   min: -32767, max: 32767, sign_bit: Some(15), desc: "Current motor phase current, BIT15 is the direction bit" },
    Register { addr: 71, key: "reserved-71",    cn: "No definition(71)", size: 2, access: Access::ReadOnly, area: Area::SramFeedback, unit: "",       min: 0, max: 65535, sign_bit: None, desc: "Not defined in official documentation" },
    Register { addr: 73, key: "current-offset", cn: "Current Bias",   size: 2, access: Access::ReadOnly, area: Area::SramFeedback, unit: "",       min: 0, max: 65535, sign_bit: None, desc: "Current 0 Point offset value" },

    // ---------------- 2.5 Factory parameters (read-only, factory calibrated) ----------------
    Register { addr: 77, key: "v-fk",            cn: "vFk(*10)",     size: 1, access: Access::ReadOnly, area: Area::Factory, unit: "", min: 0, max: 255, sign_bit: None, desc: "Factory calibration parameters" },
    Register { addr: 78, key: "v-kgi",           cn: "vKgI",         size: 1, access: Access::ReadOnly, area: Area::Factory, unit: "", min: 0, max: 255, sign_bit: None, desc: "Factory calibration parameters" },
    Register { addr: 79, key: "p-fk",            cn: "pFk(*10)",     size: 1, access: Access::ReadOnly, area: Area::Factory, unit: "", min: 0, max: 255, sign_bit: None, desc: "Factory calibration parameters" },
    Register { addr: 80, key: "move-speed-th",   cn: "Movement speed threshold", size: 1, access: Access::ReadOnly, area: Area::Factory, unit: "", min: 0, max: 255, sign_bit: None, desc: "Speed threshold to determine ”whether it is moving”" },
    Register { addr: 81, key: "dts",             cn: "DTs(ms)",      size: 1, access: Access::ReadOnly, area: Area::Factory, unit: "", min: 0, max: 255, sign_bit: None, desc: "Factory calibration parameters" },
    Register { addr: 82, key: "e-fk",            cn: "eFk(*10)",     size: 1, access: Access::ReadOnly, area: Area::Factory, unit: "", min: 0, max: 255, sign_bit: None, desc: "Factory calibration parameters" },
    Register { addr: 83, key: "vk",              cn: "Vk(ms)",       size: 1, access: Access::ReadOnly, area: Area::Factory, unit: "", min: 0, max: 255, sign_bit: None, desc: "Factory calibration parameters" },
    Register { addr: 84, key: "max-speed-limit", cn: "Maximum speed limit", size: 1, access: Access::ReadOnly, area: Area::Factory, unit: "", min: 0, max: 255, sign_bit: None, desc: "Factory calibration parameters" },
    Register { addr: 85, key: "acc-limit",       cn: "Acceleration limit",   size: 1, access: Access::ReadOnly, area: Area::Factory, unit: "", min: 0, max: 255, sign_bit: None, desc: "Factory calibration parameters" },
    Register { addr: 86, key: "acc-multi",       cn: "Acceleration multiple",   size: 1, access: Access::ReadOnly, area: Area::Factory, unit: "", min: 0, max: 255, sign_bit: None, desc: "Factory calibration parameters" },
];

/// Baud rate index table: memory table 6 value of address number 0~7 Corresponding actual baud rate.
pub const BAUD_RATES: [u32; 8] = [
    1_000_000, 500_000, 250_000, 128_000, 115_200, 76_800, 57_600, 38_400,
];

/// Search the register by ”English key name” or ”address”.
///
/// Supported writing methods (command line friendly):
///   - Key name:  "pos-p", "id", "torque-limit"(Case insensitive)
///   - Decimal address: "21"
///   - Hexadecimal address: "0x15"
///
/// [Rust Knowledge points: Option<T>]
/// “May not be found. `Option` Expression: Some(Register) or None.
/// This is Rust Substitution null Plan —— The compiler forces you to handle ”not found” situations,
/// Eliminate the null pointer exception from the source.
///
/// [Rust Knowledge point: Iterator chain calling]
/// `.iter().find(...)` It is a functional style: traverse the array and return the first element that meets the condition.
pub fn find_register(name_or_addr: &str) -> Option<&'static Register> {
    let key = name_or_addr.to_lowercase();

    // Try resolution by address first: "0x15"(hexadecimal) or "21"(decimal)
    let addr: Option<u8> = if let Some(hex) = key.strip_prefix("0x") {
        u8::from_str_radix(hex, 16).ok() // .ok() put Result Convert to Option
    } else {
        key.parse::<u8>().ok()
    };
    if let Some(a) = addr {
        return REGISTERS.iter().find(|r| r.addr == a);
    }

    // Press the key name again to match
    REGISTERS.iter().find(|r| r.key == key)
}

/// Symbol-Amplitude decoding: convert the original u16 Restore to signed integer.
///
/// The negative number of Feetech protocol is not the complement! But the ”sign bit + Absolute value”:
///   sign_bit Position 1 means negative, the remaining bits are absolute values.
///   e.g. location -100 encoded as 0x8000 | 100 = 0x8064.
pub fn decode_value(raw: u16, sign_bit: Option<u8>) -> i64 {
    match sign_bit {
        Some(bit) => {
            let sign_mask = 1u16 << bit;        // sign bit mask, such as 0x8000
            let mag_mask = sign_mask - 1;       // Absolute value mask, such as 0x7FFF
            let mag = (raw & mag_mask) as i64;
            if raw & sign_mask != 0 { -mag } else { mag }
        }
        None => raw as i64,
    }
}

/// Symbol-Amplitude encoding: Pack signed integers into protocol requirements u16.
pub fn encode_value(value: i64, sign_bit: Option<u8>) -> u16 {
    match sign_bit {
        Some(bit) => {
            let sign_mask = 1u16 << bit;
            let mag = value.unsigned_abs() as u16; // unsigned_abs: |v| Get unsigned number directly
            if value < 0 { mag | sign_mask } else { mag }
        }
        None => value as u16,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_find_by_key_and_addr() {
        assert_eq!(find_register("pos-p").unwrap().addr, 21);
        assert_eq!(find_register("POS-P").unwrap().addr, 21); // Case insensitive
        assert_eq!(find_register("21").unwrap().key, "pos-p");
        assert_eq!(find_register("0x15").unwrap().key, "pos-p");
        assert!(find_register("not-exist").is_none());
    }

    #[test]
    fn test_sign_magnitude_roundtrip() {
        // Position -100 should be encoded as 0x8064, Decoding should be restored
        let raw = encode_value(-100, Some(15));
        assert_eq!(raw, 0x8064);
        assert_eq!(decode_value(raw, Some(15)), -100);
        // Unsigned registers are not affected
        assert_eq!(decode_value(1000, None), 1000);
        // For load BIT10 Make sign bit: -500 → 0x0400 | 500
        let raw = encode_value(-500, Some(10));
        assert_eq!(decode_value(raw, Some(10)), -500);
    }

    #[test]
    fn test_check_value() {
        let reg = find_register("pos-p").unwrap(); // Range 0~254
        assert!(reg.check_value(254).is_ok());
        assert!(reg.check_value(255).is_err());
        assert!(reg.check_value(-1).is_err());
        let offset = find_register("pos-offset").unwrap(); // Range -4095~4095
        assert!(offset.check_value(-4095).is_ok());
        assert!(offset.check_value(-4096).is_err());
    }
}
