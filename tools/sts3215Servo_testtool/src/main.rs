//! sts3215Servo_testtool - STS3215 Servo Test Tool
//!
//! Usage:
//!   sts3215Servo_testtool scan [--from 0 --to 253]     Scan bus for servos (with progress bar)
//!   sts3215Servo_testtool info <id>                    Read servo status (position/voltage/temp/current/load)
//!   sts3215Servo_testtool read <id> <addr> <len>       Read arbitrary registers (hex output)
//!   sts3215Servo_testtool set-id <old_id> <new_id>     Change servo ID (connect only one servo!)
//!   sts3215Servo_testtool move <id> <pos> [--speed N] [--time ms]   Move to target position (0~4095)
//!   sts3215Servo_testtool test <id>                    Run full test on a single servo
//!   sts3215Servo_testtool test-all                     Scan and batch-test all servos
//!   sts3215Servo_testtool raw [id]                     Low-level diagnostics: print raw TX/RX bytes
//!   Global options: --port <path> (default /dev/ttyUSB0)  --baud <rate> (default 1000000)

mod sts;

use std::io;
use std::thread;
use std::time::{Duration, Instant};
use sts::{reg, StsBus};

const TEST_POSITIONS: [u16; 4] = [2048, 1024, 3072, 2048]; // center -> low -> high -> center
const POS_TOLERANCE: u16 = 20; // position tolerance (steps)

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let cfg = match parse_args(&args) {
        Ok(c) => c,
        Err(msg) => {
            eprintln!("Argument error: {msg}\n");
            print_usage();
            std::process::exit(2);
        }
    };

    let mut bus = match StsBus::open(&cfg.port, cfg.baud) {
        Ok(b) => b,
        Err(e) => {
            eprintln!("Failed to open serial port {}: {e}", cfg.port);
            eprintln!("Check that the servo adapter is plugged in, the device path is correct, and your user is in the dialout group.");
            std::process::exit(1);
        }
    };

    // Some adapters use RTS/DTR for TX/RX direction or enable; adjust if needed
    if let Some(on) = cfg.rts {
        let _ = bus.set_rts(on);
    }
    if let Some(on) = cfg.dtr {
        let _ = bus.set_dtr(on);
    }

    let code = match cfg.cmd.as_str() {
        "scan" => cmd_scan(&mut bus, cfg.from, cfg.to),
        "raw" => cmd_raw(&mut bus, cfg.id.unwrap_or(1)),
        "read" => cmd_read(&mut bus, cfg.id.expect("read requires id"), cfg.pos.expect("read requires addr") as u8, cfg.len.unwrap_or(1)),
        "info" => cmd_info(&mut bus, cfg.id.expect("info requires id")),
        "set-id" => cmd_set_id(&mut bus, cfg.id.expect("set-id requires old id"), cfg.pos.expect("set-id requires new id") as u8),
        "move" => cmd_move(&mut bus, cfg.id.expect("move requires id"), cfg.pos.unwrap_or(2048), cfg.speed, cfg.time_ms),
        "test" => cmd_test(&mut bus, cfg.id.expect("test requires id")),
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
                .ok_or_else(|| format!("Option {} missing value", args[*i - 1]))
        };
        let onoff = |s: &str| -> Result<bool, String> {
            match s {
                "on" | "1" => Ok(true),
                "off" | "0" => Ok(false),
                _ => Err("must be on/off".into()),
            }
        };
        match args[i].as_str() {
            "--port" | "-p" => cfg.port = take(&mut i)?.to_string(),
            "--baud" | "-b" => cfg.baud = take(&mut i)?.parse().map_err(|_| "baud must be a number")?,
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
        cfg.id = Some(v.parse().map_err(|_| "id must be a number in 0~253")?);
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

/// Diagnostics: ping the servo and print raw TX/RX bytes in hex.
///   No bytes       -> servo did not reply (power/wiring/mode issue)
///   Matches TX     -> adapter loopback echo, servo did not reply
///   Garbled bytes  -> baud rate mismatch
///   FF FF id 02 00 CS -> normal servo reply!
fn cmd_raw(bus: &mut StsBus, id: u8) -> i32 {
    let show = |label: &str, r: io::Result<(Vec<u8>, Vec<u8>)>| match r {
        Ok((sent, recv)) => {
            let h = |v: &[u8]| v.iter().map(|b| format!("{b:02X}")).collect::<Vec<_>>().join(" ");
            println!("{label}");
            println!("  TX: {}", h(&sent));
            println!("  RX: {}", if recv.is_empty() { "(no bytes)".into() } else { h(&recv) });
            0
        }
        Err(e) => {
            eprintln!("{label} failed: {e}");
            1
        }
    };
    let mut code = 0;
    code |= show("PING:", bus.raw_exchange(id, sts::INST_PING, &[]));
    code |= show("READ model (addr 3, 2 bytes):", bus.raw_exchange(id, sts::INST_READ, &[3, 2]));
    code |= show("READ status block (addr 56, 15 bytes):", bus.raw_exchange(id, sts::INST_READ, &[56, 15]));
    code
}

/// Generic register read: read <id> <addr> <len>, printed in hex.
fn cmd_read(bus: &mut StsBus, id: u8, addr: u8, len: u8) -> i32 {
    match bus.read(id, addr, len) {
        Ok(data) => {
            let hex: Vec<String> = data.iter().map(|b| format!("{b:02X}")).collect();
            println!("Servo {id} addr {addr} ({} bytes): {}", data.len(), hex.join(" "));
            0
        }
        Err(e) => {
            eprintln!("Read failed: {e}");
            1
        }
    }
}

/// Bus scan with progress bar.
fn scan_with_progress(bus: &mut StsBus, from: u8, to: u8) -> Vec<u8> {
    use std::io::Write as _;
    let total = (to - from + 1) as usize;
    let mut found = Vec::new();
    for (i, id) in (from..=to).enumerate() {
        const WIDTH: usize = 30;
        let done = (i + 1) * WIDTH / total;
        eprint!(
            "\rScanning [{}{}] {:>3}/{total}  Found {}",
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
    eprintln!(); // newline after progress bar
    found
}

/// Scan the bus and print discovered servos with model and limits.
fn cmd_scan(bus: &mut StsBus, from: u8, to: u8) -> i32 {
    let ids = scan_with_progress(bus, from, to);
    if ids.is_empty() {
        println!("No servos found. Check wiring, power (7.4V/12V), and baud rate (--baud).");
        return 1;
    }
    for id in &ids {
        let model = bus.read_u16(*id, reg::MODEL_NUMBER).unwrap_or(0);
        let t_max = bus.read_u8(*id, reg::MAX_TEMPERATURE).unwrap_or(0);
        let v_max = bus.read_u8(*id, reg::MAX_VOLTAGE).map(|v| v as f32 * 0.1).unwrap_or(0.0);
        let v_min = bus.read_u8(*id, reg::MIN_VOLTAGE).map(|v| v as f32 * 0.1).unwrap_or(0.0);
        let volt = bus.read_u8(*id, reg::PRESENT_VOLTAGE).map(|v| v as f32 * 0.1).unwrap_or(0.0);
        println!("  ID {id:>3}  Online  Model={model}  Volt={volt:.1}V (range {v_min:.1}~{v_max:.1}V)  TempLimit={t_max}°C");
    }
    println!("Found {} servo(s) total.", ids.len());
    0
}

/// Print full status for a single servo.
fn cmd_info(bus: &mut StsBus, id: u8) -> i32 {
    match bus.read_status(id) {
        Ok(s) => {
            println!("Servo ID {id}:");
            println!("  Position : {:>4} / 4095   ({:.1}°)", s.position, s.angle_deg());
            println!("  Speed    : {:>4} steps/s", s.speed);
            println!("  Load     : {:>4.1} %", s.load as f32 * 0.1);
            println!("  Voltage  : {:>4.1} V", s.voltage);
            println!("  Temp     : {:>4} °C", s.temperature);
            println!("  Current  : {:>4.0} mA", s.current_ma);
            println!("  Moving   : {}", if s.moving { "Yes" } else { "No" });
            if s.servo_status != 0 {
                println!("  ⚠ Alarm  : status 0x{:02X}", s.servo_status);
            }
            0
        }
        Err(e) => {
            eprintln!("Failed to read servo {id}: {e}");
            1
        }
    }
}

/// Change servo ID (EEPROM write): unlock (LOCK=0) -> write ID -> lock (LOCK=1).
/// ⚠ Only the target servo may be connected on the bus; otherwise every servo sharing old_id gets overwritten!
fn cmd_set_id(bus: &mut StsBus, old_id: u8, new_id: u8) -> i32 {
    if new_id > 253 {
        eprintln!("New ID must be in 0~253 (254 is broadcast)");
        return 2;
    }
    match bus.ping(old_id) {
        Ok(true) => println!("ID {old_id} online, changing ID to {new_id} ..."),
        Ok(false) => {
            eprintln!("ID {old_id} did not reply; no changes made.");
            return 1;
        }
        Err(e) => {
            eprintln!("ping failed: {e}");
            return 1;
        }
    }
    // The final re-lock MUST be addressed to **new_id**: as soon as the ID register is written,
    // the servo only responds to new_id. Sending lock to old_id would go unanswered and leave
    // EEPROM unlocked (reg 55 = 0), causing any later accidental write to persist permanently.
    // The official Feetech SDK likewise calls LockEprom(new_id).
    let steps = [
        (old_id, reg::LOCK, 0u8),  // unlock EEPROM
        (old_id, reg::ID, new_id), // write new ID (servo immediately switches to new_id)
        (new_id, reg::LOCK, 1),    // re-lock EEPROM using new_id
    ];
    for (id, addr, val) in steps {
        if let Err(e) = bus.write_u8(id, addr, val) {
            eprintln!("Write to reg {addr} failed: {e}");
            return 1;
        }
        thread::sleep(Duration::from_millis(50)); // wait for EEPROM write cycle
    }
    // Verify with new ID and read back lock flag to confirm EEPROM is locked
    match bus.ping(new_id) {
        Ok(true) => {
            let locked = bus.read_u8(new_id, reg::LOCK).unwrap_or(0);
            println!("ID changed: {old_id} -> {new_id} (persists across power cycles)");
            if locked != 1 {
                eprintln!("⚠ Lock flag read back as {locked}; EEPROM is still unlocked - please verify after set-id");
                return 1;
            }
            0
        }
        _ => {
            eprintln!("New ID {new_id} did not respond; change may have failed - rescan to verify.");
            1
        }
    }
}

/// Command servo to move to target position and verify arrival.
fn cmd_move(bus: &mut StsBus, id: u8, pos: u16, speed: u16, time_ms: u16) -> i32 {
    if pos > 4095 {
        eprintln!("pos out of range 0~4095");
        return 2;
    }
    if let Err(e) = bus.move_to(id, pos, speed, time_ms) {
        eprintln!("Failed to send move command: {e}");
        return 1;
    }
    println!("Servo {id} -> target {pos}, waiting for arrival...");
    match wait_until_arrived(bus, id, pos, Duration::from_secs(5)) {
        Ok((final_pos, _elapsed)) => {
            println!("Arrived: current position {final_pos} ({:.1}°)", final_pos as f32 * 360.0 / 4096.0);
            0
        }
        Err(e) => {
            eprintln!("Arrival timeout/error: {e}");
            1
        }
    }
}

/// Poll until the servo reaches target position (or times out), returning final position and elapsed time.
fn wait_until_arrived(bus: &mut StsBus, id: u8, target: u16, timeout: Duration) -> io::Result<(u16, Duration)> {
    let start = Instant::now();
    thread::sleep(Duration::from_millis(50)); // wait for motion to start
    loop {
        let s = bus.read_status(id)?;
        let err = s.position.abs_diff(target);
        if !s.moving && err <= POS_TOLERANCE {
            return Ok((s.position, start.elapsed()));
        }
        if start.elapsed() > timeout {
            return Err(io::Error::new(
                io::ErrorKind::TimedOut,
                format!("Timed out before arrival: target {target}, actual {}, err {err}", s.position),
            ));
        }
        thread::sleep(Duration::from_millis(20));
    }
}

/// Full test report for a single servo.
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

/// Run full test on one servo: baseline read -> position sweep -> sample current/load -> return to center.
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
            eprintln!("Servo {id} test failed: {e}");
            1
        }
    }
}

fn test_one(bus: &mut StsBus, id: u8) -> io::Result<TestReport> {
    println!("== Testing Servo ID {id} ==");
    if !bus.ping(id)? {
        return Err(io::Error::new(io::ErrorKind::NotConnected, "Servo did not respond"));
    }
    let model = bus.read_u16(id, reg::MODEL_NUMBER)?;
    let mut notes = Vec::new();

    // Baseline status
    let base = bus.read_status(id)?;
    println!("  Model={model}  Volt={:.1}V  Temp={}°C  Pos={}", base.voltage, base.temperature, base.position);
    if base.voltage < 6.0 {
        notes.push(format!("Low voltage {:.1}V, check power supply", base.voltage));
    }
    if base.servo_status != 0 {
        notes.push(format!("Alarm status active: 0x{:02X}", base.servo_status));
    }

    // Position sweep + in-motion sampling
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
        println!("  Target {target:>4} -> Actual {:>4}  Err {err:>3}  {}", s.position, if arrived { "OK" } else { "TIMEOUT" });
    }

    // Final reading
    let end = bus.read_status(id)?;
    if end.temperature > base.temperature + 15 {
        notes.push(format!("Excessive temperature rise: {}°C -> {}°C", base.temperature, end.temperature));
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
    println!("-- Report: Servo {} --", r.id);
    println!("  Model={}  Volt={:.1}V  Temp={}°C", r.model, r.voltage, r.temperature);
    println!("  PeakCurrent={:.0}mA  PeakLoad={:.1}%  MaxPosErr={}", r.max_current_ma, r.max_load_pct, r.max_pos_err);
    for n in &r.notes {
        println!("  ⚠ {n}");
    }
    println!("  Result: {}", if r.pass { "PASS" } else { "FAIL" });
}

/// Scan all servos, test each one, and print a summary table.
fn cmd_test_all(bus: &mut StsBus, from: u8, to: u8) -> i32 {
    let ids = scan_with_progress(bus, from, to);
    if ids.is_empty() {
        println!("No servos found.");
        return 1;
    }
    println!("Found {} servo(s): {:?}\n", ids.len(), ids);

    let mut reports = Vec::new();
    for &id in &ids {
        match test_one(bus, id) {
            Ok(r) => {
                print_report(&r);
                reports.push(r);
            }
            Err(e) => {
                eprintln!("Servo {id} test error: {e}");
                reports.push(TestReport {
                    id, model: 0, voltage: 0.0, temperature: 0,
                    max_current_ma: 0.0, max_load_pct: 0.0, max_pos_err: u16::MAX,
                    pass: false, notes: vec![format!("Test error: {e}")],
                });
            }
        }
        println!();
    }

    // Summary table
    println!("==== Batch Test Summary ====");
    println!("{:<4} {:<8} {:<8} {:<7} {:<12} {:<11} {:<7} Result", "ID", "Model", "Volt(V)", "Temp(C)", "PeakCurr(mA)", "PeakLoad(%)", "PosErr");
    for r in &reports {
        println!(
            "{:<4} {:<8} {:<8.1} {:<7} {:<12.0} {:<11.1} {:<7} {}",
            r.id, r.model, r.voltage, r.temperature, r.max_current_ma, r.max_load_pct, r.max_pos_err,
            if r.pass { "PASS" } else { "FAIL" }
        );
    }
    if reports.iter().all(|r| r.pass) { 0 } else { 1 }
}
