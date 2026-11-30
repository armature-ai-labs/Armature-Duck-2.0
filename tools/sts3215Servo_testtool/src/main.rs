//! sts3215Servo_testtool — STS3215 Servo test tool
//!
//! Usage:
//!   sts3215Servo_testtool scan [--from 0 --to 253]     Scan the servos on the bus (with progress bar)
//!   sts3215Servo_testtool info <id>                    Read the servo status (position/Voltage/Temperature/Current/Load)
//!   sts3215Servo_testtool read <id> <addr> <len>       Read any register (hex output)
//!   sts3215Servo_testtool set-id <old id> <new id>         Modify the servo ID(Only one can be connected to the bus!)
//!   sts3215Servo_testtool move <id> <pos> [--speed N] [--time ms]   Go to the specified location(0~4095)
//!   sts3215Servo_testtool test <id>                    Complete test of a single servo
//!   sts3215Servo_testtool test-all                     Scan and batch test all servos
//!   sts3215Servo_testtool raw [id]                     Low-level diagnostics: print raw sent and received bytes
//!   Global options: --port <path>(Default /dev/ttyUSB0)  --baud <Baud rate>(Default 1000000)

mod sts;

use std::io;
use std::thread;
use std::time::{Duration, Instant};
use sts::{reg, StsBus};

const TEST_POSITIONS: [u16; 4] = [2048, 1024, 3072, 2048]; // Median -> Low -> High -> Return to center
const POS_TOLERANCE: u16 = 20; // Position tolerance (step)

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let cfg = match parse_args(&args) {
        Ok(c) => c,
        Err(msg) => {
            eprintln!("Parameter error: {msg}\n");
            print_usage();
            std::process::exit(2);
        }
    };

    let mut bus = match StsBus::open(&cfg.port, cfg.baud) {
        Ok(b) => b,
        Err(e) => {
            eprintln!("Unable to open serial port {}: {e}", cfg.port);
            eprintln!("Please check: whether the servo adapter board is inserted, whether the device path is correct, and whether the current user is in dialout Group.");
            std::process::exit(1);
        }
    };

    // For some adapter boards RTS/DTR Control the sending and receiving direction or enable, can be adjusted as needed
    if let Some(on) = cfg.rts {
        let _ = bus.set_rts(on);
    }
    if let Some(on) = cfg.dtr {
        let _ = bus.set_dtr(on);
    }

    let code = match cfg.cmd.as_str() {
        "scan" => cmd_scan(&mut bus, cfg.from, cfg.to),
        "raw" => cmd_raw(&mut bus, cfg.id.unwrap_or(1)),
        "read" => cmd_read(&mut bus, cfg.id.expect("read Required id"), cfg.pos.expect("read Required addr") as u8, cfg.len.unwrap_or(1)),
        "info" => cmd_info(&mut bus, cfg.id.expect("info Required id")),
        "set-id" => cmd_set_id(&mut bus, cfg.id.expect("set-id Need old id"), cfg.pos.expect("set-id Need new id") as u8),
        "move" => cmd_move(&mut bus, cfg.id.expect("move Required id"), cfg.pos.unwrap_or(2048), cfg.speed, cfg.time_ms),
        "test" => cmd_test(&mut bus, cfg.id.expect("test Required id")),
        "test-all" => cmd_test_all(&mut bus, cfg.from, cfg.to),
        _ => {
            print_usage();
            2
        }
    };
    std::process::exit(code);
}

struct Config {
    port: String,
    baud: u32,
    cmd: String,
    id: Option<u8>,
    pos: Option<u16>,
    speed: u16,
    time_ms: u16,
    from: u8,
    to: u8,
    rts: Option<bool>,
    dtr: Option<bool>,
    len: Option<u8>,
}

fn parse_args(args: &[String]) -> Result<Config, String> {
    let mut cfg = Config {
        port: "/dev/ttyUSB0".into(),
        baud: 1_000_000,
        cmd: String::new(),
        id: None,
        pos: None,
        speed: 1000,
        time_ms: 0,
        from: 0,
        to: 253,
        rts: None,
        dtr: None,
        len: None,
    };
    let mut positional: Vec<&str> = Vec::new();
    let mut i = 0;
    while i < args.len() {
        let take = |i: &mut usize| -> Result<&str, String> {
            *i += 1;
            args.get(*i)
                .map(|s| s.as_str())
                .ok_or_else(|| format!("Options {} Missing parameter", args[*i - 1]))
        };
        let onoff = |s: &str| -> Result<bool, String> {
            match s {
                "on" | "1" => Ok(true),
                "off" | "0" => Ok(false),
                _ => Err("Must be on/off".into()),
            }
        };
        match args[i].as_str() {
            "--port" | "-p" => cfg.port = take(&mut i)?.to_string(),
            "--baud" | "-b" => cfg.baud = take(&mut i)?.parse().map_err(|_| "baud rate must be numeric")?,
            "--speed" => cfg.speed = take(&mut i)?.parse().map_err(|_| "speed must be a number")?,
            "--time" => cfg.time_ms = take(&mut i)?.parse().map_err(|_| "time must be a number")?,
            "--from" => cfg.from = take(&mut i)?.parse().map_err(|_| "from must be a number")?,
            "--to" => cfg.to = take(&mut i)?.parse().map_err(|_| "to must be a number")?,
            "--rts" => cfg.rts = Some(onoff(take(&mut i)?)?),
            "--dtr" => cfg.dtr = Some(onoff(take(&mut i)?)?),
            "-h" | "--help" => return Err("".into()),
            s if s.starts_with('-') => return Err(format!("Unknown option {s}")),
            s => positional.push(s),
        }
        i += 1;
    }
    cfg.cmd = positional.first().copied().unwrap_or("").to_string();
    if let Some(v) = positional.get(1) {
        cfg.id = Some(v.parse().map_err(|_| "id Must be 0~253 the number of")?);
    }
    if let Some(v) = positional.get(2) {
        cfg.pos = Some(v.parse().map_err(|_| "pos/addr must be a number")?);
    }
    if let Some(v) = positional.get(3) {
        cfg.len = Some(v.parse().map_err(|_| "len must be a number")?);
    }
    Ok(cfg)
}

fn print_usage() {
    let doc: Vec<&str> = include_str!("main.rs")
        .lines()
        .take_while(|l| l.starts_with("//!"))
        .map(|l| l.trim_start_matches("//!").trim_start())
        .collect();
    eprintln!("{}", doc.join("\n"));
}

/// Diagnosis: Send to servo ping, Print the received raw bytes in hexadecimal.
///   No bytes     -> The servo does not respond (power supply/Wiring/Mode problem)
///   Consistent with the content sent -> The adapter board has a response, but the servo does not respond.
///   A bunch of gibberish       -> Baud rate mismatch
///   FF FF id 02 00 CS -> Servo responds normally!
fn cmd_raw(bus: &mut StsBus, id: u8) -> i32 {
    let show = |label: &str, r: io::Result<(Vec<u8>, Vec<u8>)>| match r {
        Ok((sent, recv)) => {
            let h = |v: &[u8]| v.iter().map(|b| format!("{b:02X}")).collect::<Vec<_>>().join(" ");
            println!("{label}");
            println!("  Send: {}", h(&sent));
            println!("  Received: {}", if recv.is_empty() { "(No bytes)".into() } else { h(&recv) });
            0
        }
        Err(e) => {
            eprintln!("{label} Failed: {e}");
            1
        }
    };
    let mut code = 0;
    code |= show("PING:", bus.raw_exchange(id, sts::INST_PING, &[]));
    code |= show("READ Model(Address 3,2 Byte):", bus.raw_exchange(id, sts::INST_READ, &[3, 2]));
    code |= show("READ Status area(Address 56,15 Byte):", bus.raw_exchange(id, sts::INST_READ, &[56, 15]));
    code
}

/// General register read: read <id> <addr> <len>, Print in hexadecimal.
fn cmd_read(bus: &mut StsBus, id: u8, addr: u8, len: u8) -> i32 {
    match bus.read(id, addr, len) {
        Ok(data) => {
            let hex: Vec<String> = data.iter().map(|b| format!("{b:02X}")).collect();
            println!("servo {id} Address {addr} Starting {} Byte: {}", data.len(), hex.join(" "));
            0
        }
        Err(e) => {
            eprintln!("Failed to read: {e}");
            1
        }
    }
}

/// Scan with progress bar.
fn scan_with_progress(bus: &mut StsBus, from: u8, to: u8) -> Vec<u8> {
    use std::io::Write as _;
    let total = (to - from + 1) as usize;
    let mut found = Vec::new();
    for (i, id) in (from..=to).enumerate() {
        const WIDTH: usize = 30;
        let done = (i + 1) * WIDTH / total;
        eprint!(
            "\r Scanning [{}{}] {:>3}/{total}  Found {} Only the servo with number 0001: can completely receive this command and return the response message.",
            "#".repeat(done),
            "-".repeat(WIDTH - done),
            i + 1,
            found.len()
        );
        let _ = std::io::stderr().flush();
        if bus.ping(id).unwrap_or(false) {
            found.push(id);
        }
    }
    eprintln!(); // Progress bar wraps
    found
}

/// Scan the bus and print the found servos and their models.
fn cmd_scan(bus: &mut StsBus, from: u8, to: u8) -> i32 {
    let ids = scan_with_progress(bus, from, to);
    if ids.is_empty() {
        println!("No servos found. Please check the wiring and power supply(7.4V/12V)and baud rate(--baud).");
        return 1;
    }
    for id in &ids {
        let model = bus.read_u16(*id, reg::MODEL_NUMBER).unwrap_or(0);
        let t_max = bus.read_u8(*id, reg::MAX_TEMPERATURE).unwrap_or(0);
        let v_max = bus.read_u8(*id, reg::MAX_VOLTAGE).map(|v| v as f32 * 0.1).unwrap_or(0.0);
        let v_min = bus.read_u8(*id, reg::MIN_VOLTAGE).map(|v| v as f32 * 0.1).unwrap_or(0.0);
        let volt = bus.read_u8(*id, reg::PRESENT_VOLTAGE).map(|v| v as f32 * 0.1).unwrap_or(0.0);
        println!("  ID {id:>3}  Online  Model={model}  Voltage={volt:.1}V (Range {v_min:.1}~{v_max:.1}V)  Temperature protection={t_max}°C");
    }
    println!("Found in total {} A servo.", ids.len());
    0
}

/// Print the complete status of a single servo.
fn cmd_info(bus: &mut StsBus, id: u8) -> i32 {
    match bus.read_status(id) {
        Ok(s) => {
            println!("servo ID {id}:");
            println!("  Position     : {:>4} / 4095   ({:.1}°)", s.position, s.angle_deg());
            println!("  Speed     : {:>4} step/seconds", s.speed);
            println!("  Load     : {:>4.1} %", s.load as f32 * 0.1);
            println!("  Voltage     : {:>4.1} V", s.voltage);
            println!("  Temperature     : {:>4} °C", s.temperature);
            println!("  Current     : {:>4.0} mA", s.current_ma);
            println!("  In motion   : {}", if s.moving { "Yes" } else { "No" });
            if s.servo_status != 0 {
                println!("  ⚠ Alarm   : status code 0x{:02X}", s.servo_status);
            }
            0
        }
        Err(e) => {
            eprintln!("Read servo {id} Failed: {e}");
            1
        }
    }
}

/// Modify the servo ID: Write EEPROM, The process is Unlock(LOCK=0) -> Write ID -> Lock(LOCK=1).
/// ⚠ Only the servo to be modified must be connected to the bus! Otherwise all the same ID The servo will be changed together.
fn cmd_set_id(bus: &mut StsBus, old_id: u8, new_id: u8) -> i32 {
    if new_id > 253 {
        eprintln!("new ID Must be in 0~253 between(254 is the broadcast address)");
        return 2;
    }
    match bus.ping(old_id) {
        Ok(true) => println!("ID {old_id} Online, ready to be modified to {new_id} ..."),
        Ok(false) => {
            eprintln!("ID {old_id} No response, no modifications made.");
            return 1;
        }
        Err(e) => {
            eprintln!("ping Failed: {e}");
            return 1;
        }
    }
    // The last step of ”re-locking” is to be sent to**new ID**: Finished ID At that moment, the servo will only recognize new ones. ID Got it,
    // Return to old ID If no one accepts this command, the servo will be left behind. EEPROM Unlocked status(55=0),
    // Any subsequent miswriting EEPROM The registers will be permanently valid. Feetech official SDK Yes too LockEprom(new ID).
    let steps = [
        (old_id, reg::LOCK, 0u8),  // Unlock EEPROM
        (old_id, reg::ID, new_id), // Write new ID —— This servo was renamed after it took effect.
        (new_id, reg::LOCK, 1),    // Re-lock and issue to new ID
    ];
    for (id, addr, val) in steps {
        if let Err(e) = bus.write_u8(id, addr, val) {
            eprintln!("Write register {addr} Failed: {e}");
            return 1;
        }
        thread::sleep(Duration::from_millis(50)); // Wait EEPROM Writing completed
    }
    // Use new ID Verify and read back the lock flag to confirm that it is really locked
    match bus.ping(new_id) {
        Ok(true) => {
            let locked = bus.read_u8(new_id, reg::LOCK).unwrap_or(0);
            println!("✅ Modification successful: ID {old_id} -> {new_id}(Still valid after power outage and restart)");
            if locked != 1 {
                eprintln!("⚠ The lock flag is read back as {locked}, EEPROM Still open, write it manually: set-id Please reconfirm after");
                return 1;
            }
            0
        }
        _ => {
            eprintln!("❌ new ID {new_id} No response, modification may fail, please rescan to confirm.");
            1
        }
    }
}

/// Control the servo to move to the specified position, and then read back to confirm.
fn cmd_move(bus: &mut StsBus, id: u8, pos: u16, speed: u16, time_ms: u16) -> i32 {
    if pos > 4095 {
        eprintln!("pos Out of range 0~4095");
        return 2;
    }
    if let Err(e) = bus.move_to(id, pos, speed, time_ms) {
        eprintln!("Failed to send motion command: {e}");
        return 1;
    }
    println!("servo {id} -> Target {pos}, Waiting in place...");
    match wait_until_arrived(bus, id, pos, Duration::from_secs(5)) {
        Ok((final_pos, _elapsed)) => {
            println!("In place: Current location {final_pos} ({:.1}°)", final_pos as f32 * 360.0 / 4096.0);
            0
        }
        Err(e) => {
            eprintln!("Timeout waiting for arrival/Failed: {e}");
            1
        }
    }
}

/// Poll until the servo reaches the target position (or times out), and return the final position and time.
fn wait_until_arrived(bus: &mut StsBus, id: u8, target: u16, timeout: Duration) -> io::Result<(u16, Duration)> {
    let start = Instant::now();
    thread::sleep(Duration::from_millis(50)); // Wait for the servo to start
    loop {
        let s = bus.read_status(id)?;
        let err = s.position.abs_diff(target);
        if !s.moving && err <= POS_TOLERANCE {
            return Ok((s.position, start.elapsed()));
        }
        if start.elapsed() > timeout {
            return Err(io::Error::new(
                io::ErrorKind::TimedOut,
                format!("Timeout not in place: Target {target}, current {}, Deviation {err}", s.position),
            ));
        }
        thread::sleep(Duration::from_millis(20));
    }
}

/// Complete test report for a single servo.
struct TestReport {
    id: u8,
    model: u16,
    voltage: f32,
    temperature: u8,
    max_current_ma: f32,
    max_load_pct: f32,
    max_pos_err: u16,
    pass: bool,
    notes: Vec<String>,
}

/// Perform a complete test on a single servo: baseline readings -> Location scan -> Sampling current/Load -> Return to center.
fn cmd_test(bus: &mut StsBus, id: u8) -> i32 {
    match test_one(bus, id) {
        Ok(r) => {
            print_report(&r);
            if r.pass {
                0
            } else {
                1
            }
        }
        Err(e) => {
            eprintln!("servo {id} Test failed: {e}");
            1
        }
    }
}

fn test_one(bus: &mut StsBus, id: u8) -> io::Result<TestReport> {
    println!("== Test servo ID {id} ==");
    if !bus.ping(id)? {
        return Err(io::Error::new(io::ErrorKind::NotConnected, "No response from servo"));
    }
    let model = bus.read_u16(id, reg::MODEL_NUMBER)?;
    let mut notes = Vec::new();

    // Baseline status
    let base = bus.read_status(id)?;
    println!("  Model={model}  Voltage={:.1}V  Temperature={}°C  Position={}", base.voltage, base.temperature, base.position);
    if base.voltage < 6.0 {
        notes.push(format!("Voltage is low {:.1}V, Please check the power supply", base.voltage));
    }
    if base.servo_status != 0 {
        notes.push(format!("Alarm status exists 0x{:02X}", base.servo_status));
    }

    // Location scan + Sampling in motion
    let mut max_current = 0f32;
    let mut max_load = 0f32;
    let mut max_pos_err = 0u16;
    for &target in &TEST_POSITIONS {
        bus.move_to(id, target, 1500, 0)?;
        let start = Instant::now();
        let mut arrived = false;
        while start.elapsed() < Duration::from_secs(4) {
            let s = bus.read_status(id)?;
            max_current = max_current.max(s.current_ma.abs());
            max_load = max_load.max((s.load as f32 * 0.1).abs());
            if !s.moving && s.position.abs_diff(target) <= POS_TOLERANCE {
                arrived = true;
                break;
            }
            thread::sleep(Duration::from_millis(20));
        }
        let s = bus.read_status(id)?;
        let err = s.position.abs_diff(target);
        max_pos_err = max_pos_err.max(err);
        println!("  Target {target:>4} -> Actual {:>4}  Deviation {err:>3}  {}", s.position, if arrived { "OK" } else { "Timeout" });
    }

    // End reading
    let end = bus.read_status(id)?;
    if end.temperature > base.temperature + 15 {
        notes.push(format!("Temperature rise is too large: {}°C -> {}°C", base.temperature, end.temperature));
    }
    let pass = notes.is_empty() && max_pos_err <= POS_TOLERANCE;

    Ok(TestReport {
        id,
        model,
        voltage: base.voltage,
        temperature: end.temperature,
        max_current_ma: max_current,
        max_load_pct: max_load,
        max_pos_err,
        pass,
        notes,
    })
}

fn print_report(r: &TestReport) {
    println!("-- Report: servo {} --", r.id);
    println!("  Model={}  Voltage={:.1}V  Temperature={}°C", r.model, r.voltage, r.temperature);
    println!("  Peak current={:.0}mA  Peak load={:.1}%  Maximum position deviation={}", r.max_current_ma, r.max_load_pct, r.max_pos_err);
    for n in &r.notes {
        println!("  ⚠ {n}");
    }
    println!("  Result: {}", if r.pass { "✅ PASS" } else { "❌ FAIL" });
}

/// Scan all servos and test them one by one, and finally output a summary.
fn cmd_test_all(bus: &mut StsBus, from: u8, to: u8) -> i32 {
    let ids = scan_with_progress(bus, from, to);
    if ids.is_empty() {
        println!("No servos found.");
        return 1;
    }
    println!("Discovery {} A servo: {:?}\n", ids.len(), ids);

    let mut reports = Vec::new();
    for &id in &ids {
        match test_one(bus, id) {
            Ok(r) => {
                print_report(&r);
                reports.push(r);
            }
            Err(e) => {
                eprintln!("servo {id} Test exception: {e}");
                reports.push(TestReport {
                    id, model: 0, voltage: 0.0, temperature: 0,
                    max_current_ma: 0.0, max_load_pct: 0.0, max_pos_err: u16::MAX,
                    pass: false, notes: vec![format!("Test exception: {e}")],
                });
            }
        }
        println!();
    }

    // Summary table
    println!("==== Batch test summary ====");
    println!("{:<4} {:<8} {:<8} {:<6} {:<10} {:<10} {:<8} Result", "ID", "Model", "Voltage V", "Temperature°C", "Peak current mA", "Peak load%", "Position deviation");
    for r in &reports {
        println!(
            "{:<4} {:<8} {:<8.1} {:<6} {:<10.0} {:<10.1} {:<8} {}",
            r.id, r.model, r.voltage, r.temperature, r.max_current_ma, r.max_load_pct, r.max_pos_err,
            if r.pass { "PASS" } else { "FAIL" }
        );
    }
    if reports.iter().all(|r| r.pass) { 0 } else { 1 }
}
