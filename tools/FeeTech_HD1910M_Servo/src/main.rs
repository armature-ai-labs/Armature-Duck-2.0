//! main.rs —— Command line entry: parse parameters and call the servo driver to complete the test
//!
//! [Rust Knowledge point: Binary targets use the library targets of this package]
//! Ben crate both at the same time src/lib.rs(Library, named feetech_servo)and this file (binary).
//! Binary like ”external consumer” `use feetech_servo::...` Reference module in the library,
//! The implementation of the protocol layer, memory table, and driver are all converged into the library, CLI Only keep command line interaction logic.

use std::thread;
use std::time::Duration;

use clap::{Parser, Subcommand, ValueEnum};
use indicatif::{ProgressBar, ProgressStyle};

use feetech_servo::error::{Result, ServoError};
use feetech_servo::protocol;
use feetech_servo::registers::{self, find_register, Access, Area, REGISTERS, BAUD_RATES};
use feetech_servo::servo::Servo;

// =============================================================================
// Command line definition
// =============================================================================

/// Top-level command line: global parameters + a subcommand.
///
/// global = true Indicates that these parameters can be placed before or after the subcommand.,
/// Example `feetech-HD1910M-tester dump -i 2` and `feetech-HD1910M-tester -i 2 dump` All OK.
#[derive(Parser)]
#[command(
    name = "feetech-HD1910M-tester",
    version,
    about = "Feetech HD1910M Serial servo test tool(FT-SCS Agreement)",
    long_about = "Test tool covering all readable and writable registers in the official memory table.\n\
                  Factory default: ID=1, Baud rate=1000000, Serial port=/dev/ttyUSB0.\n\
                  The register can have an English name (such as pos-p), Decimal address(21)or hexadecimal(0x15)Specify."
)]
struct Cli {
    /// Serial device path
    #[arg(short, long, default_value = "/dev/ttyUSB0", global = true)]
    port: String,

    /// Communication baud rate (factory default 1000000)
    #[arg(short, long, default_value_t = 1_000_000, global = true)]
    baud: u32,

    /// servo ID(Factory default 1)
    #[arg(short, long, default_value_t = 1, global = true)]
    id: u8,

    /// Serial port transceiver timeout (milliseconds). It is recommended to turn down the speed when scanning
    #[arg(short = 't', long, default_value_t = 50, global = true)]
    timeout: u64,

    /// Print the original messages sent and received (learning FT-SCS Open it during protocol)
    #[arg(short, long, global = true)]
    verbose: bool,

    /// TX/RX The simple connection method of short circuit needs to be turned on: discard the echo of self-receiver and self-receiver.
    #[arg(long, global = true)]
    echo: bool,

    #[command(subcommand)]
    cmd: Cmd,
}

/// All subcommands.
///
/// [Rust Knowledge point: Enumeration with data + Subcommand]
/// Each member carries its own parameter structure, clap Map them into subcommands;
/// below run() Use one in match All commands can be distributed —— Rust of match
/// Will check ”whether all enumeration members are covered”. If one is missing, the compilation will fail. It is extremely safe when refactoring..
#[derive(Subcommand)]
enum Cmd {
    /// Scan bus: one by one PING ID 0~253, List online servos
    Scan {
        /// Start ID
        #[arg(long, default_value_t = 0)]
        from: u8,
        /// End ID
        #[arg(long, default_value_t = 253)]
        to: u8,
    },

    /// Read and print the entire memory table (partition display, including Chinese instructions and units))
    Dump,

    /// Read a register: get pos-p / get 21 / get 0x15
    Get {
        /// Register: English name / Decimal address / 0x Hexadecimal address
        reg: String,
    },

    /// Write a register (default only changes memory; EPROM Area plus --save Save after power off)
    Set {
        /// Register: English name / Address
        reg: String,
        /// The value to be written (negative numbers are also acceptable, such as pos-offset Allowed -4095)
        value: i64,
        /// Save after power off (unlock first EPROM → Write → Relock)
        #[arg(long)]
        save: bool,
        /// Asynchronous writing: cache first, then use action Commands are triggered uniformly (for synchronization of multiple servos))
        #[arg(long)]
        defer: bool,
    },

    /// Trigger execution of all asynchronous writes(REG WRITE)Cached content (broadcast)
    Action,

    /// Synchronous writing: one message writes to the same register of multiple servos (such as "1,2,3" goal-pos 2048)
    Swrite {
        /// Target ID List, comma separated
        ids: String,
        /// Register: English name / Address
        reg: String,
        /// Value to be written
        value: i64,
    },

    /// Set servo ID(Automatically unlock→Write→Locking process, saved when power off)
    SetId {
        /// new ID(0~253)
        new_id: u8,
    },

    /// Set the communication baud rate (saved after power failure; after changing, you need to reconnect with the new baud rate))
    SetBaud {
        /// Baud rate index 0~7: 0=1M 1=500k 2=250k 3=128k 4=115200 5=76800 6=57600 7=38400
        index: u8,
    },

    /// EPROM Write lock: on=Locked(No saving after power off,Default) / off=Unlock(Write to save when power off)
    Lock {
        #[arg(value_enum)]
        state: LockState,
    },

    /// Restore factory settings(EPROM Restore all areas to default values, use with caution!)
    FactoryReset,

    /// Restart the servo(0x08, Equivalent to power off and on again: SRAM from EPROM Reload, verifiable EPROM Write)
    Reboot,

    /// Set operating mode: 0 Position servo 1 Motor constant speed 2 Motor constant current 3PWM Open loop speed regulation 4 Pure position PD
    Mode { mode: u8 },

    /// Position mode: rotate to target position (automatically turns on the torque switch)
    Goto {
        /// target position: 0~4095 corresponding 0~360°(Median 2048; Multiturn mode can be negative or over 4095)
        target: i64,
        /// Optional: set the running speed at the same time(0.732RPM/Unit)
        #[arg(long)]
        speed: Option<i64>,
        /// Optional: set acceleration at the same time(8.7 Degree/seconds²per unit, 0=Max)
        #[arg(long)]
        acc: Option<i64>,
    },

    /// Angle control: input the angle and go directly to the corresponding position, 0°=Median(2048), Support multiple servos synchronization
    Angle {
        /// Target angle (default unit: degrees; add --rad then parsed in radians), range ±180°
        angle: f64,
        /// The input unit is radians (e.g. 0.1745 ≈ 10°)
        #[arg(long)]
        rad: bool,
        /// Target ID List, comma separated (default right leg 11,12)
        #[arg(long, default_value = "11,12")]
        ids: String,
        /// Optional: set the running speed at the same time(0.732RPM/Unit)
        #[arg(long)]
        speed: Option<i64>,
    },

    /// Right leg oscillation test: multiple servos swing sinusoidally around the neutral position several times, and then return to the neutral position.
    Swing {
        /// Target ID List, comma separated (default right leg 11,12)
        #[arg(long, default_value = "11,12")]
        ids: String,
        /// Swing amplitude (degrees, which is the upper limit of anti-interference 30°)
        #[arg(long, default_value_t = 10.0)]
        amplitude: f64,
        /// Complete number of round trips
        #[arg(long, default_value_t = 3)]
        cycles: u32,
        /// The duration of each round trip (milliseconds), the larger the value, the softer it is.
        #[arg(long, default_value_t = 2000)]
        period: u64,
        /// Optional: limit running speed(0.732RPM/Unit)
        #[arg(long)]
        speed: Option<i64>,
    },

    /// Torque switch: on=Turn on output off=Turn off output(loose shaft) damp=Damping mode
    Torque {
        #[arg(value_enum)]
        state: TorqueState,
    },

    /// Set torque limit(48 Address No., 0~1000, Unit 0.1%): Limit stall torque output
    TorqueLimit { value: i64 },

    /// Set target current(44 Address No., -2047~2047, Unit 6.5mA): Control the core
    GoalCurrent { value: i64 },

    /// Set running speed(46 No. address; constant speed mode BIT15 is the direction bit)
    Speed { value: i64 },

    /// Settings PID Parameter: position loop / Speed Loop / Current Loop
    Pid {
        /// Which ring: position(Position loop PDI) velocity(Speed Loop PI) current(Current Loop PI)
        #[arg(value_enum)]
        pid_loop: PidLoop,
        #[arg(long)]
        kp: Option<i64>,
        #[arg(long)]
        kd: Option<i64>,
        #[arg(long)]
        ki: Option<i64>,
        /// Write running area(50~52 Address No.,Effective immediately and lost due to power failure.), Default write EPROM Configuration area
        #[arg(long)]
        ram: bool,
        /// Write EPROM Save when power off
        #[arg(long)]
        save: bool,
    },

    /// Real-time monitoring: continuous printing position/Speed/Load/Voltage/Temperature/Current(Ctrl+C Stop)
    Monitor {
        /// Refresh interval (milliseconds)
        #[arg(long, default_value_t = 100)]
        interval: u64,
        /// Number of times to print (will always print if not specified))
        #[arg(long)]
        count: Option<u32>,
    },

    /// Protection parameter: over temperature/Overvoltage/Undervoltage/Overcurrent/Uninstall conditions/LED Alarm
    Protect {
        /// Maximum temperature limit °C(13 Address No.)
        #[arg(long)]
        max_temp: Option<i64>,
        /// Maximum input voltage, unit 0.1V(14 address, such as 100 = 10.0V)
        #[arg(long)]
        max_voltage: Option<i64>,
        /// Minimum input voltage, unit 0.1V(15 address, such as 40 = 4.0V)
        #[arg(long)]
        min_voltage: Option<i64>,
        /// Overcurrent protection time, unit 10ms(38 address, such as 200 = 2 seconds)
        #[arg(long)]
        overcur_time: Option<i64>,
        /// Unload condition bit mask(19 Address No.): BIT0 Voltage BIT1 Magnetic encoding BIT2 Overheating BIT3 Overcurrent
        #[arg(long)]
        unload: Option<i64>,
        /// LED Alarm bit mask(20 address): Bit definition is the same as above
        #[arg(long)]
        led: Option<i64>,
        /// Save after power off
        #[arg(long)]
        save: bool,
    },

    /// Set angle limit(9/11 Address number, need to be added to save when power off. --save; Multiturn mode should be both 0)
    Limits {
        /// Minimum angle limit (default original unit 0~4094; Add --deg Enter according to angle)
        min: f64,
        /// Maximum angle limit (default original unit 1~4095; Add --deg Enter according to angle)
        max: f64,
        /// min/max Enter in angle (degrees): 0~360° Corresponds to the original value 0~4095
        #[arg(long)]
        deg: bool,
        /// Save after power-off (one unlocking process writes two registers)
        #[arg(long)]
        save: bool,
    },

    /// Zero calibration(0x0B Command): Calibrate the current mechanical position to the neutral position 2048, Same as Feit FD Software’s ”Set Zero Position””
    ///
    /// Usage: torque off loose shaft → Use your hands to move the joint to the zero position → Execute this command immediately → torque on.
    /// Automatic modification of servo 31 No. position offset register and saved when power off. Automatically read back for confirmation after calibration..
    Zero {
        /// Calibration target reading (default 2048 = median; range 0~4095).Only single lap position mode is meaningful
        #[arg(long)]
        to: Option<i64>,
    },

    /// Set position offset(31 Address No., -4095~4095, Manual zero correction; recommended zero Command automatic calibration)
    Offset {
        value: i64,
        /// Save after power off
        #[arg(long)]
        save: bool,
    },
}

/// Lock switch value(clap Automatic restrictions can only be filled in on/off)
#[derive(Clone, Copy, ValueEnum)]
enum LockState {
    /// Locked: EPROM Writing will not be saved when power off (factory default)
    On,
    /// Unlock: EPROM Write to save when power off
    Off,
}

/// Torque switch value
#[derive(Clone, Copy, ValueEnum)]
enum TorqueState {
    /// Turn on torque output
    On,
    /// Turn off torque output (you can turn the servo by hand)
    Off,
    /// Damping output (hand rotation has resistance, often used for teaching)
    Damp,
}

/// PID Ring selection
#[derive(Clone, Copy, ValueEnum)]
enum PidLoop {
    /// Position loop: P=21 No. D=22 No. I=23 No. (operation area 50/51/52)
    Position,
    /// Speed Loop: P=37 No. I=39 No. (operation area 50/52)
    Velocity,
    /// Current Loop: P=34 No. I=35 No. (only EPROM District)
    Current,
}

// =============================================================================
// Program entry
// =============================================================================

/// [Rust Knowledge points: fn main() -> Result]
/// main You can also return Result: Back Err When the program is not 0 Status code exit and print error,
/// like this main Can be used happily in `?`.
fn main() -> Result<()> {
    let cli = Cli::parse();

    // The scan command does not require connecting to the specified servo first, but the serial port is also required.
    let mut servo = Servo::connect(&cli.port, cli.baud, cli.timeout, cli.echo, cli.verbose)?;
    if cli.verbose {
        eprintln!("Opened {} @ {} bps, Target ID = {}", cli.port, cli.baud, cli.id);
    }

    // [Rust Knowledge points: match Exhaustive check]
    // The compiler forces us to handle Cmd For every variant of , if you forget to handle the new subcommand, the compilation will fail..
    match cli.cmd {
        Cmd::Scan { from, to } => cmd_scan(&mut servo, from, to),
        Cmd::Dump => cmd_dump(&mut servo, cli.id),
        Cmd::Get { reg } => cmd_get(&mut servo, cli.id, &reg),
        Cmd::Set { reg, value, save, defer } => cmd_set(&mut servo, cli.id, &reg, value, save, defer),
        Cmd::Action => {
            servo.action()?;
            println!("Broadcast ACTION, All cached asynchronous writes have triggered execution");
            Ok(())
        }
        Cmd::Swrite { ids, reg, value } => {
            let reg = find_register(&reg).ok_or_else(|| {
                ServoError::InvalidParam(format!("Unknown register \"{reg}\""))
            })?;
            // Parse comma separated ID List: "1,2,3" → vec![1, 2, 3]
            let ids: std::result::Result<Vec<u8>, _> =
                ids.split(',').map(|s| s.trim().parse::<u8>()).collect();
            let ids = ids.map_err(|_| ServoError::InvalidParam("ID The list format should be 1,2,3".into()))?;
            servo.sync_write(&ids, reg, value)?;
            println!("Synchronized writing {:?} of {}({})= {value}", ids, reg.key, reg.cn);
            Ok(())
        }
        Cmd::SetId { new_id } => cmd_set_id(&mut servo, cli.id, new_id),
        Cmd::SetBaud { index } => cmd_set_baud(&mut servo, cli.id, index),
        Cmd::Lock { state } => {
            let v = match state {
                LockState::On => 1,
                LockState::Off => 0,
            };
            servo.write_reg(cli.id, find_register("lock").unwrap(), v)?;
            println!("The lock flag has been written as {v}({})", if v == 0 { "Unlocked: EPROM Writing will be saved after power off." } else { "Locked: EPROM Writing is not saved when power is off." });
            Ok(())
        }
        Cmd::FactoryReset => {
            servo.factory_reset(cli.id)?;
            println!("A factory reset command has been sent, please power on the servo again.(ID Revert to 1, The baud rate returns to 1Mbps)");
            Ok(())
        }
        Cmd::Reboot => {
            // Some firmware does not respond before restarting, and timeout is not considered a failure.
            match servo.reboot(cli.id) {
                Ok(()) => println!("Restart command sent and response received"),
                Err(ServoError::Timeout) => println!("A restart command has been sent (the servo has not responded and may have been restarted directly)"),
                Err(e) => return Err(e),
            }
            println!("Please wait for approx. 1 Seconds for the servo to complete restarting before communicating.");
            Ok(())
        }
        Cmd::Mode { mode } => {
            let reg = find_register("mode").unwrap();
            servo.write_reg(cli.id, reg, mode as i64)?;
            const MODES: [&str; 5] = [
                "0:Position servo mode (position+Current limiting)",
                "1:Motor constant speed mode (constant speed+Current limiting)",
                "2:Motor constant current mode (current limiting)",
                "3:PWM Open loop speed regulation mode",
                "4:Pure position PD Mode(Sim2Real, Factory default)",
            ];
            println!("The operating mode has been set to {mode} = {}", MODES[mode as usize]);
            println!("Tip: Pattern exists EPROM, Add --verbose Observable message; please use if you need to save it after power failure. set mode {mode} --save");
            Ok(())
        }
        Cmd::Goto { target, speed, acc } => cmd_goto(&mut servo, cli.id, target, speed, acc),
        Cmd::Angle { angle, rad, ids, speed } => {
            cmd_angle(&mut servo, &ids, angle, rad, speed)
        }
        Cmd::Swing { ids, amplitude, cycles, period, speed } => {
            cmd_swing(&mut servo, &ids, amplitude, cycles, period, speed)
        }
        Cmd::Torque { state } => {
            let v = match state {
                TorqueState::On => 1,
                TorqueState::Off => 0,
                TorqueState::Damp => 2,
            };
            servo.write_reg(cli.id, find_register("torque-switch").unwrap(), v)?;
            let desc = match state {
                TorqueState::On => "Torque output turned on",
                TorqueState::Off => "Torque output has been turned off (the servo shaft is loose and can be rotated manually)",
                TorqueState::Damp => "Damping output has been switched to (manual rotation has resistance and can be used for teaching))",
            };
            println!("{desc}");
            Ok(())
        }
        Cmd::TorqueLimit { value } => {
            servo.write_reg(cli.id, find_register("torque-limit").unwrap(), value)?;
            println!("Torque limit has been set to {value}(= {:.1}%)", value as f64 / 10.0);
            Ok(())
        }
        Cmd::GoalCurrent { value } => {
            servo.write_reg(cli.id, find_register("goal-current").unwrap(), value)?;
            println!("Target current has been set to {value}(≈ {:.0} mA)", value as f64 * 6.5);
            Ok(())
        }
        Cmd::Speed { value } => {
            servo.write_reg(cli.id, find_register("speed").unwrap(), value)?;
            println!("The operating speed has been set to {value}(≈ {:.1} RPM)", value as f64 * 0.732);
            Ok(())
        }
        Cmd::Pid { pid_loop, kp, kd, ki, ram, save } => {
            cmd_pid(&mut servo, cli.id, pid_loop, kp, kd, ki, ram, save)
        }
        Cmd::Monitor { interval, count } => cmd_monitor(&mut servo, cli.id, interval, count),
        Cmd::Protect { max_temp, max_voltage, min_voltage, overcur_time, unload, led, save } => cmd_protect(
            &mut servo, cli.id, max_temp, max_voltage, min_voltage, overcur_time, unload, led, save,
        ),
        Cmd::Limits { min, max, deg, save } => cmd_limits(&mut servo, cli.id, min, max, deg, save),
        Cmd::Zero { to } => cmd_zero(&mut servo, cli.id, to),
        Cmd::Offset { value, save } => {
            cmd_write_eprom(&mut servo, cli.id, "pos-offset", value, save)?;
            println!("Position offset has been set to {value}{}", if save { "(Saved after power off)" } else { "" });
            Ok(())
        }
    }
}

// =============================================================================
// Implementation of each subcommand
// =============================================================================

/// Scan bus (with progress bar)
///
/// [Rust Knowledge point: using third parties crate indicatif]
/// in Cargo.toml After adding a line of dependencies, `use indicatif::...` Ready to use.
/// ProgressBar A line of progress bar will be refreshed in the terminal in real time:
///   - ProgressStyle::with_template Define display template({bar} {pos} {msg} Wait for placeholder)
///   - progress_chars Customize the fill character of the progress bar (use Unicode Block characters are more delicate)
///   - enable_steady_tick Let the small rotation animation continue to rotate during the waiting period
///   - pb.println Print a line above the progress bar without cluttering the progress bar.
fn cmd_scan(servo: &mut Servo, from: u8, to: u8) -> Result<()> {
    let total = (to - from + 1) as u64;
    let pb = ProgressBar::new(total);
    pb.set_style(
        ProgressStyle::with_template(
            "{spinner:.green} [{elapsed_precise}] [{bar:40.cyan/blue}] {pos}/{len} ({percent}%) {msg}",
        )
        .unwrap() // The template is the correct string hard-coded at compile time, here unwrap is safe
        .progress_chars("█▉▊▋▌▍▎▏  "),
    );
    // Every 100ms Let spinner Turn one frame, otherwise the screen will be still when waiting for timeout.
    pb.enable_steady_tick(Duration::from_millis(100));

    let mut found = Vec::new();
    for id in from..=to {
        pb.set_message(format!("PING ID {id}"));
        if servo.ping(id)? {
            found.push(id);
            pb.println(format!("  ✔ Servo found, ID = {id}"));
        }
        pb.inc(1); // Progress +1
    }

    // End of progress bar: print the final result after clearing
    pb.finish_and_clear();
    if found.is_empty() {
        println!("Scan completed(ID {from} ~ {to}): No servos found. Please check: Wiring / Power supply / Baud rate(-b)/ Serial port(-p)");
    } else {
        // [Rust Knowledge point: iterator map + collect spell string]
        let list: Vec<String> = found.iter().map(|id| id.to_string()).collect();
        println!("Scan completed: Found {} A servo, ID: {}", found.len(), list.join(", "));
    }
    Ok(())
}

/// Read and print the entire memory table.
///
/// [Performance Tips: Block Reading] Some addresses in the memory table are empty (such as 10, 12, 29 No.),
/// Dozens of instructions are required to read registers one by one; read continuously by area instead 5 A big piece,
/// Then get the value from the buffer by address, which is much faster..
fn cmd_dump(servo: &mut Servo, id: u8) -> Result<()> {
    // (starting address, Read length): Coverage 0~4, 5~39, 40~55, 56~75, 77~86
    let blocks = [(0u8, 5u8), (5, 35), (40, 16), (56, 20), (77, 10)];
    let mut image = [0u8; 128]; // Memory table image, the subscript is the address
    for (start, len) in blocks {
        let data = servo.read(id, start, len)?;
        if data.len() < len as usize {
            return Err(ServoError::Malformed("Insufficient block read length".into()));
        }
        // Copy into mirror buffer
        image[start as usize..(start + len) as usize].copy_from_slice(&data[..len as usize]);
    }

    println!("====== HD1910M Memory table(ID={id})======");
    let mut last_area: Option<Area> = None;
    for reg in REGISTERS {
        // Print the partition title when changing partitions
        if last_area != Some(reg.area) {
            println!("\n----- {} -----", reg.area.as_str());
            last_area = Some(reg.area);
        }
        let raw = if reg.size == 1 {
            image[reg.addr as usize] as u16
        } else {
            u16::from_le_bytes([image[reg.addr as usize], image[reg.addr as usize + 1]])
        };
        let val = registers::decode_value(raw, reg.sign_bit);
        println!(
            "  [{:>2}/0x{:02X}] {:<12} {:<10} = {:>6} {:<8} [{}] {}",
            reg.addr, reg.addr, reg.key, reg.cn, val, reg.unit,
            reg.access.as_str(), reg.desc
        );
    }
    Ok(())
}

/// Read a register and print friendly
fn cmd_get(servo: &mut Servo, id: u8, name: &str) -> Result<()> {
    let reg = find_register(name).ok_or_else(|| {
        ServoError::InvalidParam(format!("Unknown register \"{name}\", use dump Command to view all register names"))
    })?;
    let val = servo.read_reg(id, reg)?;
    println!(
        "[{}/0x{:02X}] {}({})= {} {}",
        reg.addr, reg.addr, reg.key, reg.cn, val, reg.unit
    );
    // A bit-by-bit explanation is provided for the bitmask register to help with understanding.
    match reg.key {
        "status" => println!("  Status analysis: {}", protocol::describe_status(val as u8)),
        "unload-cond" | "led-alarm" => println!("  Bit meaning: {}", describe_protect_bits(val as u8)),
        _ => {}
    }
    Ok(())
}

/// Write a register
fn cmd_set(servo: &mut Servo, id: u8, name: &str, value: i64, save: bool, defer: bool) -> Result<()> {
    let reg = find_register(name).ok_or_else(|| {
        ServoError::InvalidParam(format!("Unknown register \"{name}\", use dump Command to view all register names"))
    })?;
    if reg.access == Access::ReadOnly {
        return Err(ServoError::InvalidParam(format!(
            "{}({})It is a read-only register and cannot be written to", reg.key, reg.cn
        )));
    }
    if defer {
        // Asynchronous writing: Range verification is also performed before writing (it was missed before, and out-of-bounds values will be directly encoded and sent out.)
        reg.check_value(value)?;
        let val = registers::encode_value(value, reg.sign_bit);
        let bytes = if reg.size == 1 { vec![val as u8] } else { val.to_le_bytes().to_vec() };
        servo.reg_write(id, reg.addr, &bytes)?;
        println!("Cached asynchronous write {}({})= {value}, Execute action Effective after command", reg.key, reg.cn);
        return Ok(());
    }
    if save {
        servo.save_reg(id, reg, value)?;
        println!("{}({})= {value}(Written EPROM, Save after power off)", reg.key, reg.cn);
    } else {
        servo.write_reg(id, reg, value)?;
        let tip = if reg.area == Area::Eprom { "(Only valid this time, power failure recovery; add --save Can be saved)" } else { "" };
        println!("{}({})= {value}{tip}", reg.key, reg.cn);
    }
    Ok(())
}

/// Write EPROM Auxiliary functions for registers(offset For commands)
fn cmd_write_eprom(servo: &mut Servo, id: u8, key: &str, value: i64, save: bool) -> Result<()> {
    let reg = find_register(key).unwrap();
    if save {
        servo.save_reg(id, reg, value)
    } else {
        servo.write_reg(id, reg, value)
    }
}

/// Set the activity range (angle limit): 9 Minimum angle + 11 Maximum angle of number.
///
/// With Fit FD Corresponding to the angle limit of the software, supporting original value or angle(--deg)input.
/// --save Unlocked once/Locking process (than one by one save_reg Less than half EPROM Round trip),
/// Read back confirmation after writing —— Feetech does not support/Invalid writing may also return ”success”, subject to readback..
fn cmd_limits(servo: &mut Servo, id: u8, min: f64, max: f64, deg: bool, save: bool) -> Result<()> {
    // Angle (degrees)→ Original position value; the original input is directly rounded
    let (min, max) = if deg {
        ((min / DEG_PER_COUNT).round() as i64, (max / DEG_PER_COUNT).round() as i64)
    } else {
        (min as i64, max as i64)
    };

    // Range verification. NOTE: Multi-turn mode requires both 0, And max-angle The nominal lower limit of is 1,
    // So 0/0 The combination requires special judgment and release (original words from the official document: ”When using multi-turn absolute position control, this value is 0”)
    let multico = min == 0 && max == 0;
    if !(0..=4094).contains(&min) {
        return Err(ServoError::InvalidParam(format!("Minimum angle limit {min} Exceeded 0~4094")));
    }
    if !multico && !(1..=4095).contains(&max) {
        return Err(ServoError::InvalidParam(format!("Maximum angle limit {max} Exceeded 1~4095")));
    }
    if !multico && min >= max {
        return Err(ServoError::InvalidParam(format!(
            "Minimum angle limit {min} Must be less than the maximum angle limit {max}(Please set multi-turn mode 0 0)"
        )));
    }

    let min_reg = find_register("min-angle").unwrap();
    let max_reg = find_register("max-angle").unwrap();
    if save {
        // Write two registers in one unlocking process; if any step fails, ensure re-locking
        let lock = find_register("lock").unwrap();
        servo.write_reg(id, lock, 0)?;
        let r1 = servo.write_reg(id, min_reg, min);
        let r2 = servo.write_reg(id, max_reg, max);
        let relock = servo.write_reg(id, lock, 1);
        r1.and(r2).and(relock)?;
    } else {
        servo.write_reg(id, min_reg, min)?;
        servo.write_reg(id, max_reg, max)?;
    }

    // Read back confirmation
    let rb_min = servo.read_reg(id, min_reg)?;
    let rb_max = servo.read_reg(id, max_reg)?;
    println!(
        "Angle limit readback = {rb_min} ~ {rb_max}(approx. {:.1}° ~ {:.1}°){}",
        rb_min as f64 * DEG_PER_COUNT,
        rb_max as f64 * DEG_PER_COUNT,
        if save { ", Saved after power off" } else { "(Only valid this time, add --save Can be saved when power off)" }
    );
    Ok(())
}

/// Zero calibration(0x0B Command): Calibrate the current mechanical position to target(Default median 2048).
///
/// [Process points]Unlock first EPROM Recalibrate to ensure offset writing is saved after power-off;
/// Read back “current position” after calibration + ”Position offset” double confirmation (Feetech’s response ”success” is not credible,
/// Actual measurement HD-1910 Write to unsupported 128 Calibration is also successful).
fn cmd_zero(servo: &mut Servo, id: u8, to: Option<i64>) -> Result<()> {
    let target = to.unwrap_or(CENTER_POS);
    if !(0..=4095).contains(&target) {
        return Err(ServoError::InvalidParam(format!(
            "Calibration target {target} Exceeded 0~4095(Only single lap position mode is meaningful)"
        )));
    }

    // Read once before calibration so that the user can see ”What was the original reading at this position?””
    let before = servo.read_reg(id, find_register("pos").unwrap())?;
    println!(
        "Before calibration: current position = {before}(Relative median {:+.1}°), Set the calibration to {target}",
        (before - CENTER_POS) as f64 * DEG_PER_COUNT
    );

    // Unlock → Calibration → Locked: Guaranteed 31 No. position offset writing EPROM Save after power off
    let lock = find_register("lock").unwrap();
    servo.write_reg(id, lock, 0)?;
    let result = servo.calibrate(id, Some(target as u16));
    let relock = servo.write_reg(id, lock, 1);
    result.and(relock)?;

    // It takes a while for the servo to internally calculate the offset and write it.
    thread::sleep(Duration::from_millis(100));

    // Readback confirmation: The position should be target, The offset register should be automatically modified by the servo
    let after = servo.read_reg(id, find_register("pos").unwrap())?;
    let offset = servo.read_reg(id, find_register("pos-offset").unwrap())?;
    println!("After calibration: current position = {after}, Position offset(31 No.) = {offset}(Saved after power off)");
    if (after - target).abs() > 4 {
        return Err(ServoError::Malformed(format!(
            "Calibration is suspected not to be effective: read back position {after} with target {target} Deviation exceeds 4 units, \
             Please use -v Retry and check if the firmware supports it 0x0B Command"
        )));
    }
    println!("Zero calibration completed: the current mechanical position is the reading {target}(Relative median {:+.1}°)",
        (target - CENTER_POS) as f64 * DEG_PER_COUNT);
    println!("Tip: If just torque off Set the position with your hands, please first goto {target} Again torque on, Prevent the joint from being pulled back to the old zero position");
    Ok(())
}

/// Set servo ID —— The most important configuration operation must be saved after power off.
///
/// [Easy to make mistakes]Write ID After the register is successful, the servo**Immediately**Switch to new ID Answer,
/// So the last step of ”re-locking” must be issued to the new ID —— If it is still sent to the old ID,
/// You will get a timeout error(ID In fact, the change has been successful, which is a false alarm.).
fn cmd_set_id(servo: &mut Servo, old_id: u8, new_id: u8) -> Result<()> {
    if new_id > 253 {
        return Err(ServoError::InvalidParam("ID Must be in 0~253 between".into()));
    }
    if new_id == old_id {
        println!("new ID with current ID Same({old_id}), No modification required");
        return Ok(());
    }
    println!("turning the servo ID from {old_id} Change to {new_id}(Unlock → Write → Locked)...");
    let lock = find_register("lock").unwrap();
    let id_reg = find_register("id").unwrap();

    // 1) Unlock: Let EPROM Write to power-off save (sent to old ID)
    servo.write_reg(old_id, lock, 0)?;
    // 2) Write new ID(Send to old ID; As soon as the response arrives, the servo will only recognize the new one. ID)
    servo.write_reg(old_id, id_reg, new_id as i64)?;
    // 3) Relock: Must be issued**new ID**
    servo.write_reg(new_id, lock, 1)?;

    println!("Done! Please use it in the future -i {new_id} Connect the servo. For example: feetech-HD1910M-tester -i {new_id} dump");
    println!("NOTE: If there are other ID={new_id} The servos may conflict. Please connect them separately before changing..");
    Ok(())
}

/// Set baud rate
fn cmd_set_baud(servo: &mut Servo, id: u8, index: u8) -> Result<()> {
    if index > 7 {
        return Err(ServoError::InvalidParam("The baud rate index must be in 0~7 between".into()));
    }
    let baud = BAUD_RATES[index as usize];
    let reg = find_register("baud").unwrap();
    servo.save_reg(id, reg, index as i64)?;
    println!("Baud rate has been set to index {index}({baud} bps)And save after power off.");
    println!("The servo will take effect after powering on again. Please use it after that. -b {baud} Connect.");
    Ok(())
}

/// Position mode motion
fn cmd_goto(servo: &mut Servo, id: u8, target: i64, speed: Option<i64>, acc: Option<i64>) -> Result<()> {
    // optional parameter: Option<i64>, Write only if you give it. If you don’t give it, the original configuration of the servo will not change.
    if let Some(a) = acc {
        servo.write_reg(id, find_register("acc").unwrap(), a)?;
    }
    if let Some(s) = speed {
        servo.write_reg(id, find_register("speed").unwrap(), s)?;
    }
    // Turn on the torque switch, otherwise the servo will not maintain position
    servo.write_reg(id, find_register("torque-switch").unwrap(), 1)?;
    servo.write_reg(id, find_register("goal-pos").unwrap(), target)?;
    let deg = target as f64 * 0.0879; // 0.087 Degree/Unit (document nominal value, 360°/4096≈0.0879)
    println!("target position = {target}(approx. {deg:.1}°), The servo is moving... Available monitor Command observation");
    Ok(())
}

// =============================================================================
// Right leg test (angle / Oscillation): in the neutral position 2048 for 0°, Control by angle instead of original position value
// =============================================================================

/// The original value corresponding to the middle position(0~4095 Mapping 0~360°)
const CENTER_POS: i64 = 2048;
/// The angle corresponding to each position unit (degrees): 360° / 4096
const DEG_PER_COUNT: f64 = 360.0 / 4096.0;
/// Maximum amplitude (degrees) allowed for oscillation testing. The structural parts of the right leg are densely packed, and if the amplitude is too large, it will interfere.
const MAX_SWING_AMPLITUDE_DEG: f64 = 30.0;

/// Angle (degree, relative median)→ Servo original position value
fn deg_to_pos(deg: f64) -> i64 {
    CENTER_POS + (deg / DEG_PER_COUNT).round() as i64
}

/// Parse comma separated ID List: "11,12" → vec![11, 12]
fn parse_ids(ids: &str) -> Result<Vec<u8>> {
    let ids: std::result::Result<Vec<u8>, _> =
        ids.split(',').map(|s| s.trim().parse::<u8>()).collect();
    ids.map_err(|_| ServoError::InvalidParam("ID The list format should be 11,12".into()))
}

/// Angle control: Enter how many degrees (or radians) the servo will turn to the relative neutral position..
/// Multiple ID Write with synchronization(SYNC WRITE)A message is sent at the same time, and the two servos move in the same way..
fn cmd_angle(servo: &mut Servo, ids: &str, angle: f64, rad: bool, speed: Option<i64>) -> Result<()> {
    let ids = parse_ids(ids)?;
    // Uniform conversion into ”degrees” and radians × 180/π
    let deg = if rad { angle.to_degrees() } else { angle };
    // In single lap position mode, the target value is only ±180° It is definitely meaningful and will be rejected directly if it exceeds
    if !(-180.0..=180.0).contains(&deg) {
        return Err(ServoError::InvalidParam(format!(
            "angle {deg}° Exceeded ±180° Range (relative to median)"
        )));
    }
    let target = deg_to_pos(deg);
    // Open torque + Optional speed limit + Synchronously deliver the target location
    servo.sync_write(&ids, find_register("torque-switch").unwrap(), 1)?;
    if let Some(s) = speed {
        servo.sync_write(&ids, find_register("speed").unwrap(), s)?;
    }
    servo.sync_write(&ids, find_register("goal-pos").unwrap(), target)?;
    println!(
        "Target angle = {:.2}°(Original position {target}, Median {CENTER_POS}), Has been synchronized and sent to {:?}",
        deg, ids
    );
    Ok(())
}

/// Oscillation test: Make a smooth sinusoidal swing around the center with small amplitude and slow speed to avoid interference with the leg structure..
///
/// [Implementation idea]Cut each round trip into several small steps (each step 50ms),
/// Press each step pos = Median + Amplitude × sin(Phase) Calculate target position and write with sync,
/// In this way, the two servos follow the same smooth curve, and the movements are consistent and soft..
fn cmd_swing(
    servo: &mut Servo,
    ids: &str,
    amplitude: f64,
    cycles: u32,
    period: u64,
    speed: Option<i64>,
) -> Result<()> {
    let ids = parse_ids(ids)?;
    if amplitude <= 0.0 || amplitude > MAX_SWING_AMPLITUDE_DEG {
        return Err(ServoError::InvalidParam(format!(
            "The amplitude must be within 0 ~ {MAX_SWING_AMPLITUDE_DEG}° between (protect the leg structure to avoid interference)"
        )));
    }
    if period < 400 {
        return Err(ServoError::InvalidParam("Cycle too short(<400ms)The movement will be too fast, please increase the speed. --period".into()));
    }

    let goal_pos = find_register("goal-pos").unwrap();
    // Open torque, optional speed limit (small speed = Softer)
    servo.sync_write(&ids, find_register("torque-switch").unwrap(), 1)?;
    if let Some(s) = speed {
        servo.sync_write(&ids, find_register("speed").unwrap(), s)?;
    }

    // Return to the neutral position first, then stop and start again
    println!("Back to neutral {CENTER_POS}(0°)...");
    servo.sync_write(&ids, goal_pos, CENTER_POS)?;
    thread::sleep(Duration::from_millis(800));

    println!(
        "Start oscillation: amplitude ±{amplitude}°, {cycles} times, per cycle {period}ms(Ctrl+C Can be terminated at any time)"
    );
    const STEP_MS: u64 = 50; // each step 50ms, Enough to draw smooth sine
    let steps_per_cycle = (period / STEP_MS).max(1);
    for cycle in 1..=cycles {
        for step in 0..steps_per_cycle {
            // Phase from 0 Go to 2π, Exactly one complete round trip
            let phase = 2.0 * std::f64::consts::PI * step as f64 / steps_per_cycle as f64;
            let target = deg_to_pos(amplitude * phase.sin());
            servo.sync_write(&ids, goal_pos, target)?;
            thread::sleep(Duration::from_millis(STEP_MS));
        }
        println!("  No. {cycle}/{cycles} times completed");
    }

    // Ending: Return to the neutral position and read back the actual position for easy verification
    servo.sync_write(&ids, goal_pos, CENTER_POS)?;
    thread::sleep(Duration::from_millis(500));
    println!("The oscillation ends and returns to the neutral position. actual feedback: ");
    for &id in &ids {
        let fb = servo.read_feedback(id)?;
        let deg = (fb.pos - CENTER_POS) as f64 * DEG_PER_COUNT;
        println!("  ID {id}: Position {}(Relative median {deg:+.2}°), Voltage {:.1}V, Temperature {}°C", fb.pos, fb.voltage, fb.temp);
    }
    Ok(())
}

/// Settings PID: Press ”ring” to select which registers to write to
fn cmd_pid(
    servo: &mut Servo,
    id: u8,
    pid_loop: PidLoop,
    kp: Option<i64>,
    kd: Option<i64>,
    ki: Option<i64>,
    ram: bool,
    save: bool,
) -> Result<()> {
    // Determine the register key name based on the ring and write area
    // (Documentation: 50/51/52 The operating area No. is position loop in position mode. PID, Constant speed mode is speed loop PI)
    let (k_p, k_d, k_i): (&str, Option<&str>, Option<&str>) = match (pid_loop, ram) {
        (PidLoop::Position, false) => ("pos-p", Some("pos-d"), Some("pos-i")),
        (PidLoop::Position, true) => ("kp", Some("kd"), Some("ki")),
        (PidLoop::Velocity, false) => ("vel-p", None, Some("vel-i")),
        (PidLoop::Velocity, true) => ("kp", None, Some("ki")),
        (PidLoop::Current, false) => ("cur-p", None, Some("cur-i")),
        (PidLoop::Current, true) => {
            return Err(ServoError::InvalidParam("The current loop does not have operating area mapping, please remove it. --ram".into()))
        }
    };

    // put (parameter value, Register key name) Pair up and write one by one
    let pairs: [(Option<i64>, &str); 3] = [
        (kp, k_p),
        (kd, k_d.unwrap_or("")),
        (ki, k_i.unwrap_or("")),
    ];
    let mut wrote_any = false;
    for (value, key) in pairs {
        if let (Some(v), false) = (value, key.is_empty()) {
            let reg = find_register(key).unwrap();
            if save { servo.save_reg(id, reg, v)?; } else { servo.write_reg(id, reg, v)?; }
            println!("  {}({})= {v}", reg.key, reg.cn);
            wrote_any = true;
        }
    }
    if !wrote_any {
        return Err(ServoError::InvalidParam(
            "Give at least one parameter, such as: pid position --kp 40 --kd 8".into(),
        ));
    }
    match (ram, save) {
        (true, _) => println!("has been written to the running area (effective immediately, lost after power failure)—— Try again when it is suitable to adjust parameters."),
        (false, true) => println!("Written EPROM And save after power off"),
        (false, false) => println!("Written EPROM Configuration (valid this time; add after adjustment) --save Save)"),
    }
    Ok(())
}

/// Real-time monitoring feedback
fn cmd_monitor(servo: &mut Servo, id: u8, interval: u64, count: Option<u32>) -> Result<()> {
    println!("Position      Speed      Load%    Voltage V   Temperature°C  Current mA   Move  Status");
    let mut n = 0u32;
    loop {
        let fb = servo.read_feedback(id)?;
        println!(
            "{:<9} {:<9} {:<8.1} {:<7.1} {:<7} {:<8.0} {:<5} {}",
            fb.pos, fb.vel, fb.load as f64 / 10.0, fb.voltage, fb.temp,
            fb.current, fb.moving, protocol::describe_status(fb.status),
        );
        n += 1;
        // [Rust Knowledge points: Option Pattern matching of]
        // count Yes Option<u32>: Some(n) Indicates that the user has specified the number of times
        if let Some(max) = count {
            if n >= max {
                break;
            }
        }
        thread::sleep(Duration::from_millis(interval));
    }
    Ok(())
}

/// Protection parameter settings
#[allow(clippy::too_many_arguments)]
fn cmd_protect(
    servo: &mut Servo,
    id: u8,
    max_temp: Option<i64>,
    max_voltage: Option<i64>,
    min_voltage: Option<i64>,
    overcur_time: Option<i64>,
    unload: Option<i64>,
    led: Option<i64>,
    save: bool,
) -> Result<()> {
    let pairs: [(Option<i64>, &str); 6] = [
        (max_temp, "max-temp"),
        (max_voltage, "max-voltage"),
        (min_voltage, "min-voltage"),
        (overcur_time, "overcur-time"),
        (unload, "unload-cond"),
        (led, "led-alarm"),
    ];
    let mut wrote_any = false;
    for (value, key) in pairs {
        if let Some(v) = value {
            let reg = find_register(key).unwrap();
            if save { servo.save_reg(id, reg, v)?; } else { servo.write_reg(id, reg, v)?; }
            println!("  {}({})= {v}", reg.key, reg.cn);
            wrote_any = true;
        }
    }
    if !wrote_any {
        return Err(ServoError::InvalidParam(
            "Give at least one parameter, such as: protect --max-temp 80 --unload 12 --led 12".into(),
        ));
    }
    if save {
        println!("All have been saved after power off.");
    } else {
        println!("(Only valid this time, add --save Can be saved when power off)");
    }
    Ok(())
}

/// Set uninstall conditions/LED The bit mask of the alarm is translated into Chinese (see the documentation for bit definitions 3.3/3.4 Festival)
fn describe_protect_bits(v: u8) -> String {
    if v == 0 {
        return "Close all".to_string();
    }
    let bits = [
        (1u8, "Voltage"),
        (2, "Magnetic encoding"),
        (4, "Overheating"),
        (8, "Overcurrent"),
    ];
    let mut names = Vec::new();
    for (bit, name) in bits {
        if v & bit != 0 {
            names.push(name);
        }
    }
    names.join("+")
}
