# Replace Feetech servo during official operation · Architecture analysis and adaptation plan

> Status:**The first version of the code has been written**(2026-09-18), in fork [`fanhao375/microduck`](https://github.com/fanhao375/microduck) of `feetech` branch, commit `b214486`, it has not been verified on the board yet. See §10 at end of article.
> Object: Pollen official runtime [`pollen-robotics/microduck`](https://github.com/pollen-robotics/microduck), the reading is 2026-09-16 `main`(`768e192`), local `../microduck/` Got one.
> Servo: Feetech HD-1910-C001, SMS/STS series memory table; the official one is Dynamixel XL330-M288-T.

One sentence conclusion:**The official runtime puts the matter of "talking to the servo" behind a Rust trait. To change the protocol, you only need to write a new implementation, control loop, policy, security, IPC,`robotctl` No movement. And it depends on `rustypot` The library already comes with the protocol and register table of Feetech STS, so you don’t need to write the packet format yourself.** There are two things that really require thinking: the gain unit does not match (and is in EEPROM), and the IMU is not on the bus. REBOOT Freetech new firmware has (0x08), see §3.4.

---

## 1. Existing architecture

### 1.1 Processes and crates

One Cargo workspace, 23 crates, one crate one service or tool (`docs/design/architecture.md` §1). There are only three things related to the servo:

| crate             | Number of rows   | What to do                                       | Relationship with servo                                   |
| ----------------- | ------ | -------------------------------------------- | ---------------------------------------------- |
| `duck-control`  | 4 224  | Control core: model, bus, observation, policy, security, simulation | **The deal is here**, `bus.rs` Line 708        |
| `robotd`        | 12 463 | Daemon: has serial port, 50 Hz control loop, IPC        | Turn on the bus, wait for the servo to power on, and initiate calibration                   |
| `robotd-params` | 5 435  | `/etc/robot/robotd.toml` Definition            | `[bus] port` Just one field                      |
| `robotctl`      | 15 560 | Command line tools                                   | `health` Check the bus status,`robot reboot-motors` |

Rest `btd`(Bluetooth),`configd`(WiFi), `mediad`(camera),`padd`(handle),`tof`, `updater` Do not touch the servo at all.

### 1.2 A seam:`RobotIo`

`duck-control/src/io.rs`. Between the control loop and the physical world**Only this interface**:

```rust
pub trait RobotIo {
    fn read(&mut self) -> Result<Sensors>;                 // A transaction: 15 Joint + IMU
    fn write(&mut self, targets: &JointTargets) -> Result<()>;   // 15 target location
    fn set_gain(&mut self, kp: u16) -> Result<()>;         // Write once per joint, not every tick
    fn set_torque(&mut self, on: bool) -> Result<()>;      // Same as above
    fn reboot(&mut self, id: u8) -> Result<()>;            // Protocol 2 of REBOOT, Clear hardware error
    fn slow_sensors(&mut self) -> Result<SlowSensors>;     // Voltage + Temperature of each joint, 1 Hz
    fn imu_stale(&self) -> ImuStale { .. }                 // There is a default implementation
    fn imu_ready(&self) -> bool { .. }                     // There is a default implementation
}
```

The data structure is all SI units and has nothing to do with the protocol:

```rust
Sensors { positions: [f64;15] /*rad*/, velocities: [f64;15] /*rad/s*/, currents_ma: [f64;15], imu: ImuData }
ImuData { gyro: [f64;3] /*rad/s Torso system*/, gravity: [f64;3] /*Unit vector, upright = [0,0,-1]*/, quat: [f64;4] }
JointTargets { positions: [f64;15] /*rad*/ }
SlowSensors { volts: f64 /*15 average*/, temps_c: [f64;15] }
```

There have been three implementations, proving that this seam can really be replaced:

| Implementation            | File       | When to use                                     |
| --------------- | ---------- | ---------------------------------------------- |
| `DynamixelIo` | `bus.rs` | Real machine, Linux                                    |
| `FakeIo`      | `io.rs`  | `robotd --fake`, run it for all tests                |
| `RemoteIo`    | `sim.rs` | `robotd --sim`, body in MuJoCo, TCP + JSON |

Original words of the design document (`docs/design/simulation.md`): "six methods, and the only place a simulator is allowed to exist".**Our Feetech backend is the fourth implementation.**

### 1.3 `DynamixelIo` What does each tick do?

```text
  tick (20 ms)
    read()   once sync_read: ID [200, 20..24, 30..34, 10..14], Address 124, Length 12
             ├ slot 0 = IMU Board(ID 200): gyro x/y/z i16 ×3 + SFLP Quaternion x/y/z half precision ×3 = 12 Byte
             └ slot 1..15 = servo: present_pwm(2) · present_current(2) · present_velocity(4) · present_position(4)
    decide   Observation → ONNX Strategy → Target
    write()  once sync_write: goal_position, 15 Only the servo with number 0001: can completely receive this command and return the response message.
  Every 1 s
    slow_sensors()  once sync_read: Address 144, Length 3 → present_input_voltage(2) + present_temperature(1)
```

Unit conversion (`bus.rs`, the value is from the prototype `microduck_runtime` Copied, the note says the measurement is for the hardware):

| Quantity   | XL330 register | Conversion                                                  |
| ---- | ------------ | ----------------------------------------------------- |
| Location | 132, i32     | `rad = 2π·raw/4096 − π`, **2048 = 0 rad** |
| Speed | 128, i32     | `rad/s = raw × 0.229 × 2π/60`                    |
| Current | 126, i16     | mA, absolute value                                          |
| Voltage | 144, u16     | 0.1 V                                                 |
| Temperature | 146, u8      | °C                                                   |

### 1.4 Start and End (`robotd/src/main.rs` `open_bus`)

```text
open_bus(port)
  ├ DynamixelIo::open           serialport 1 Mbps, Timeout 30 ms, rustypot Xl330Controller + Protocol 2
  ├ missing_servos              ping 15 Only the servo with number 0001: can completely receive this command and return the response message. ID
  │    └ Just missing 1 Only the servo with number 0001: can completely receive this command and return the response message. → adopt_replacement: Find the factory ID 1(First 1 Mbps, Again 57600),
  │                     Write ID, Write baud rate and run register check, REBOOT Clear hardware error
  ├ check_registers             EEPROM Assert and correct: return_delay_time=0, baud_rate=3, pwm_slope=255, shutdown=52
  └ Failed → Retry every second, `robotctl health` Display "no robot on the motor bus after N attempts"

robot.enable / init(It only moves when the person presses it, and the process never touches the torque when starting.)
  ├ set_torque(true)
  ├ set_gain(kp)                Write P, At the same time I, D Write 0(RAM Register, factory reset after power off)
  └ interpolate_to(DEFAULT_POSITION, 2 s)   linear interpolation, blocking
```

### 1.5 Constants tied to the protocol (`model.rs`)

```rust
JOINT_IDS = [20,21,22,23,24, 30,31,32,33,34, 10,11,12,13,14]   // Left leg, neck and mouth, right leg
IMU_DXL_ID = 200
BAUD_RATE = 1_000_000
FACTORY_ID = 1; FACTORY_BAUD_RATE = 57_600                       // XL330 Factory value
EXPECTED_REGISTERS = [("return_delay_time",0),("baud_rate",3),("pwm_slope",255),("shutdown",52)]
DEFAULT_POSITION = [...]                                         // Standing posture, rad, Training environment HOME_FRAME
```

`JOINT_IDS`, `DEFAULT_POSITION` It has nothing to do with the protocol and will be used directly (we configure the ID according to this table). The last four are from the XL330.

### 1.6 Dependencies:`rustypot`

`duck-control` The Dynamixel implementation is [`rustypot`](https://github.com/pollen-robotics/rustypot) 1.6.0 (Pollen's own library). Its structure:

```text
rustypot/src
  dynamixel_protocol/   v1.rs(FF FF Baotou, 8 Bit checksum)  v2.rs(FF FF FD 00, CRC16)
  servo/
    dynamixel/  xl330.rs  mx.rs ...
    feetech/    sts3215.rs  scs0009.rs  scs0043.rs      ← There is already a Feetech
    servo_macro.rs   generate_servo! Macro: generated for each register read_x / write_x / sync_read_x / sync_write_x
```

**Key facts**:

- `v1.rs` realized `SyncRead = 0x82`, `SyncWrite = 0x83`, which is the instruction code of Feetech (Dynamixel 1.0 itself does not have 0x82, this is added for Feetech). Also bring `Reboot = 0x08`, `FactoryReset = 0x06`, `Sts3215Controller::reboot(id)` Ready-made, returned if the servo does not return the package `Ok(false)`, no error is reported.
- `sts3215.rs` use `generate_servo!(STS3215, v1, ...)` The complete STS memory table is defined and generated `Sts3215Controller`, the usage is the same as `Xl330Controller` Exactly the same:`.with_protocol_v1().with_serial_port(port)`, then `sync_read_present_position(&ids)`, `sync_write_goal_position(&ids, &rads)`, `sync_read_raw_data(&ids, addr, len)`.
- Position conversion `AnglePosition` Shared by two families:`rad = 2π·raw/4096 − π`, **Feetech also has 4096 steps per circle, and 2048 is the median.**, the definition of the arc seen by the control loop remains unchanged.

In other words, packet format, verification, synchronous reading and writing, register naming,**All ready-made**. There is no official Rust SDK for Feetech (only C/C++, Python, and FD host computer). There is also a tokio asynchronous one in the community. [`DoraCN/feetech-servo-sdk`](https://github.com/DoraCN/feetech-servo-sdk)(MIT, 0.3.0), we don't use it: the master runtime already relies on rustypot, and the synchronous blocking model is more consistent with the 50 Hz control loop.

---

## 2. The differences between the two servos, item by item

Memory table compared to official SDK `FTServo_Linux/src/SMS_STS.h`(2025-09-27 version),`rustypot` of `sts3215.rs`, and Feetech official website doc.feetech.cn 2026 information: "SCS Communication Protocol" v1.0 (2026-06-09), "Magnetic Encoding STS Memory Table Manual" v1.1 (2026-08-27), copies are at [`docs/feetech-reference/`](../docs/feetech-reference/). The addresses of the three are consistent. The new manual has additional instructions 0x08/0x09 and the semantics of several fields.

| Matter          | XL330(Protocol 2.0)                                                            | Fit STS/SMS (HD-1910)                                                                                                                                                                                                                                                                                                                                                   | Impact on adaptation                                                                               |
| ------------- | -------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------ |
| Packet format        | `FF FF FD 00 ID LEN INSTR … CRC16`                                            | `FF FF ID LEN INSTR … CHK`, CHK = `~(ID+LEN+INSTR+Parameters)`                                                                                                                                                                                                                                                                                                             | rustypot v1 implemented                                                                         |
| Command          | PING 1 / READ 2 / WRITE 3 /**REBOOT 8** / SYNC_READ 0x82 / SYNC_WRITE 0x83 | PING 1 / READ 2 / WRITE 3 / REG_WRITE 4 / ACTION 5 /**0x06 parameter recovery**(Restore the parameters backed up by 0x09, except the ID, which must be unlocked first; this is "factory restoration" in the 2019 version of the manual)/ **0x08 Restart**(about 800 ms, no response, torque off first)/ **0x09 parameter backup** / **0x0A status reset**(clear multi-lap count)/ **0x0B position calibration**(can have set value, STS firmware ≥ 3.10) / SYNC_READ 0x82 / SYNC_WRITE 0x83 | **Yes REBOOT = 0x08**, the same code as Dynamixel 2.0, see §3.4; 0x06 / 0x09 / 0x0A are not touched when running |
| baud rate        | Register 8,`3` = 1 Mbps, factory 57600                                             | Register 6,`0` = 1 Mbps, **1 Mbps out of the factory**                                                                                                                                                                                                                                                                                                                       | There is no need to change the baud rate when replacing the servo.                                                                       |
| Factory ID       | 1                                                                                | 1                                                                                                                                                                                                                                                                                                                                                                         | Same, adopt logic can be reused                                                                     |
| Location          | 132 (read) / 116 (write), i32, 4096/circle                                               | 56 (read) / 42 (write), i16, 4096/circle,**Bit 15 is the sign bit**(0–4095 is not used in servo mode)                                                                                                                                                                                                                                                                                 | Same conversion                                                                                   |
| Speed          | 128, i32, 0.229 rpm/count                                                        | 58, u16, 15th bit symbol; the unit is determined by BIT2 of phase 18:**0.0146 RPM (= 1 step/second) or 0.732 RPM (= 50 steps/second)**, the manual says the accuracy is 0.732 RPM                                                                                                                                                                                                                                  | Conversion:`rad/s = raw·2π/4096`(1 step/second), the 5th actual measurement confirmation unit of the bench                     |
| Current          | 126, i16, mA                                                                     | 69, u16, **6.5 mA/unit**(STS manual); The sign bit manual is not written (the SDK is based on the 15th bit), and the bottom line is confirmed                                                                                                                                                                                                                                                                                    | No current is used for observation, only reporting                                                                     |
| Load          | None                                                                               | 60, u16, 0.1 %, 10th symbol                                                                                                                                                                                                                                                                                                                                              | Optional reporting                                                                                   |
| Voltage/Temperature   | 144 (0.1 V) / 146 (°C)                                                          | 62 (0.1 V) / 63 (°C)                                                                                                                                                                                                                                                                                                                                                     | Bring it back after the same reading,**No need for separate slow transactions**                                               |
| Torque switch      | 64                                                                               | 40: 0 off / 1 on /**2 damping**(resistance limited by 48 torque limit) / 128 neutral calibration                                                                                                                                                                                                                                                                                                   | Same; see §3.3 for damping mode selection.                                                               |
| Position loop gain    | P 84 / I 82 / D 80, **u16, 0–16383**, RAM                                 | P 21 / D 22 / I 23, **u8, 0–254**, **In EEPROM area (5–39)**, the factory P/D manual is marked "--" (common 32/32 for STS3215), I=0; when lock=1, write "not saved when power off" (2026-08 STS memory table 55 original text); P notes "proportional coefficient (1/4)", D notes "differential coefficient (1/8)"                                                                                                                                              | **The unit is different and it is EEPROM**, see §3.3                                                |
| Operation mode      | 11:3 = position                                                                     | 33: HD-1910**Factory 4 = Pure Position PD (Sim2Real)**([Pre-training data list](../docs/HD-1910-pretraining-data-checklist.md)); The general STS manual only lists 0 position / 1 constant speed / 2 PWM / 3 steps, but the 25 integral limit line says "Position mode 0 and mode 4 are in effect", and mode 4 is true; 2/3 of the HD-1910 specification sheet is "constant current / PWM", and the general table is "PWM / step", whichever is the bottom line.                                                                      | **Assertion = 4, don’t write 0**; The dimension of P/D in mode 4 needs to be calibrated separately.                                 |
| Acceleration/Deceleration/Speed | profile_velocity 112 / profile_acceleration 108, default 0 = no limit                   | goal_speed 46 / acc 41, **0 = maximum**                                                                                                                                                                                                                                                                                                                                | Write 0 at boot, the behavior is equivalent                                                                         |
| Packet return delay      | 9, factory 250 (=500 µs),**Must clear 0**                                      | STS Memory Table: 7 Yes**Reserved address**(SMS is the response return delay, 2 µs/unit, minimum 50)                                                                                                                                                                                                                                                                                           | Leave it alone                                                                                     |
| Hardware error      | 70 hardware_error_status, `shutdown`=52 is a mask                                 | 65 status: BIT0 voltage / BIT1 magnetic encoding / BIT2 temperature / BIT3 current / BIT5 load; 19 unloading condition parity definition = mask                                                                                                                                                                                                                                                                        | See §3.4                                                                                   |
| EEPROM write protection | None                                                                               | **55 lock: write 0 to unlock, 1 to lock**(Factory 1). Original text of the manual: "Write 1 to open the write lock, and the value written to the EPROM address will not be saved when the power is turned off."                                                                                                                                                                                                                                                                | adopt and register correction require one layer of coverage;**Locked write = RAM semantics**, §3.3 Use this                      |
| Protection parameters      | shutdown mask                                                                    | 19 unloading condition, 28 protection current, 34 protection torque, 35 protection time, 36 overload torque                                                                                                                                                                                                                                                                                                           | We have opened it in FD. When booting, it only asserts and does not rewrite.                                                       |
| Median offset      | homing_offset 20                                                                 | 31 offset (11th bit sign); or CAL instruction                                                                                                                                                                                                                                                                                                                                    | "Midrange calibration" of FD for machine calibration, followed by[Debug Record Step 9](../DEBUG-LOG.md)consistent                       |
| Direction agreement      | The value increases counterclockwise when viewed from the steering wheel.                                                           | **To be tested**, probably the opposite                                                                                                                                                                                                                                                                                                                                                | If reversed, press the joint table to turn the back end symbol                                                                 |
| Endianness/Version | None                                                                               | 2 END = 0 means little endian; 0/1 firmware version, 3/4 servo version                                                                                                                                                                                                                                                                                                                            | Read 0–4 logs at boot, assert END = 0                                                           |
| IMU           | `imu_to_dxl` Onboard bus ID 200, same sync_read                                 | **No IMU on bus**                                                                                                                                                                                                                                                                                                                                                  | See §3.5                                                                                   |

---

## 3. Adaptation plan

### 3.1 Overall: Add a rear end, do not change the seams

```text
                 robotd Control loop · Strategy · Safe · IPC · robotctl      ← motionless
                                    │
                            trait RobotIo(io.rs)
          ┌──────────────┬──────────┴─────────┬──────────────┐
      DynamixelIo     FeetechIo(new)        FakeIo        RemoteIo
      bus.rs          bus_feetech.rs        io.rs         sim.rs
      rustypot v2     rustypot v1 + STS3215
      XL330 + ID200   HD-1910 ×15 + ImuSource(new)
```

New file:

| File                                | Content                                                                                                                                                                                                                                                                                                                                                                   |
| ----------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `duck-control/src/bus_feetech.rs` | `FeetechIo`: `RobotIo` Implementation + `open` / `check_registers` / `missing_servos` / `adopt_replacement` / `present_positions` / `interpolate_to`(Follow `DynamixelIo` Same name and signature,`robotd` of `open_bus` Only the type can be changed without changing the logic)                                                                                                                           |
| `duck-control/src/imu_source.rs`  | `trait ImuSource { fn latest(&self) -> Option<ImuData>; fn ready(&self) -> bool }` + `Bno085I2c` Implementation (own thread reads I2C at 100 Hz, the control loop only takes the latest frame, without blocking)                                                                                                                                                                                                      |
| `duck-control/src/model.rs`       | Add`FEETECH_EXPECTED_REGISTERS`, `FEETECH_FACTORY_ID`; `JOINT_IDS`, `DEFAULT_POSITION` Not moving                                                                                                                                                                                                                                                                     |
| `robotd-params/src/lib.rs`        | `[bus]` Add `protocol = "dynamixel2" \| "feetech-sts"`(default dynamixel2, upstream behavior unchanged) and `[bus.feetech]`(`p_scale`, `direction` table,`imu = "bus" \| "bno085-i2c"`)                                                                                                                                                                                         |
| `robotd/src/main.rs`              | `open_bus` Press `protocol` Select `DynamixelIo` or `FeetechIo`; `type BusIo = DynamixelIo` Change to `enum BusIo { Dynamixel(..), Feetech(..) }` Handwritten commission.**Not available `Box<dyn RobotIo>`**: `open_bus` / adopt / `run_init` Adjusted `missing_servos`, `adopt_replacement`, `check_registers`, `interpolate_to` None of them are in the trait,`Safety<T>` Also generic |
| `robotctl`                        | `health` Display one more line of protocol name;`robot reboot-motors` No change (Feetech only 0x08, §3.4)                                                                                                                                                                                                                                                                                        |

Where to put: fork one copy `pollen-robotics/microduck`, branch `feetech`, all changes are collected in the above places, and the default configuration values remain unchanged.**Can be brought back upstream as a PR in the future**(The design document defines this seam as the only place where implementation changes are allowed).

### 3.2 Mapping of each tick

```text
DynamixelIo                                   FeetechIo
sync_read [200,15 ID] @124 len 12      →      sync_read [15 ID] @56 len 15
  IMU Block + pwm/current/vel/pos                  56 pos(2) 58 speed(2) 60 load(2) 62 volt(1) 63 temp(1)
                                                64 (1) 65 status(1) 66 moving(1) 67-68 (2) 69 current(2)
                                              + imu_source.latest()  →  Sensors.imu
sync_write goal_position @116 len 4    →      sync_write goal_position @42 len 2
slow_sensors: sync_read @144 len 3     →      No new transaction is issued, starting from the previous tick Take from the block 62/63(Cache)
```

One read brings back the position, speed, voltage, temperature, status, and current.`slow_sensors` Becomes zero cost. Bus time: 15 pieces × (6 + 15) bytes ≈ 315 bytes, about 3.2 ms plus response interval at 1 Mbps; write 15 × 3 + 8 ≈ 53 bytes ≈ 0.5 ms.**20 ms tick is more than enough**, more economical than the XL330 version (16 devices).

Conversion:

```rust
positions[j]  = 2π·(raw & 0x7FFF)/4096 − π        // Same AnglePosition; The sign bit will not appear in servo mode.
velocities[j] = sign15(raw) · 2π/4096              // step/seconds → rad/s
currents_ma[j]= sign15(raw) · CURRENT_MA_PER_UNIT   // HD-1910 The unit is to be checked, press first STS3215 of 6.5
volts         = 15 pellets 0.1 V Average of readings, 0 Value elimination (same as XL330 Edition)
temps_c[j]    = raw
```

### 3.3 gain: the only thing that needs to be calibrated, and the gain of the flyter is in the EEPROM

`set_gain(kp: u16)` of `kp` is the P of XL330.`robotd-params` inside `gain = 200` is the main parameter, multiplied by `standing_gain_ratio = 0.8` → 160, fall to the ground and soften until `gain_limp = 50`(`limp_fall_pose_gain = 160`).`Safety` Remember the last written value, the value remains unchanged and will not be rewritten; however, each time you switch between walking ↔ standing ↔ falling to the ground, one round of writing will be written, 15 pieces × 3 bytes.

Feetech's P is a byte from 0-254, and the physical meaning (how many PWMs per unit error) are different.**Cannot be written directly**; More troublesome is **21/22/23 in EEPROM area**According to the writing method of XL330, grind the EEPROM once every time you switch the state.

Solution:

- **Write while locked**. 2026-08 The original text of STS memory table 55: "Writing 1 opens the write lock, and the value written to the EPROM address is not saved when the power is turned off." That is, the write is accepted but is not dropped to the disk. This is exactly the RAM semantics of the XL330 → `set_gain` Write P directly without unlocking, zero wear, and return to EEPROM value after restarting. `reboot` Contract consistent. "Effective immediately" is not clearly stated in the manual.**Article 3 to be checked, take a look at the stand**.
- **Damping mode is not a replacement for Limp**. Torque switch 40 writes 2 = damping output, resistance is set by 48, looks like "softening", but upstream `LimpFall::Limp` The definition is "low gain, the target position is nailed to the current position, and the posture is still maintained." The comment states that it cannot be loosened, otherwise the head will hit the ground and there will be no posture to ramp in the next stage. so `gain_limp` Still go to P; the damping mode is only in "completely let go" (`robot disable` and the like) can be considered, and rustypot's `torque_enable` It is bool, write 2 to get `write_raw_data`, the SMS table does not have this value yet, does HD-1910 need to be tested on the bench?
- The fallback route if the verification is not established: P is set only once with FD during installation, and the "software release" during operation is changed to SRAM. `torque_limit`(48): `set_gain(50)` Maps to lower the torque limit to a ratio.
- Conversion:`p = clamp((kp × p_scale).round(), 1, 254)`, `p_scale` put `[bus.feetech]`, bench calibration: same joint, same step, adjust Feetech's P until the response is close to XL330 kP=200.
- **D is not cleared**. In the XL330 version, I and D are written as 0 because they are set to 0 before leaving the factory; D=32 from the factory is part of the manufacturer's setting. Removing D from the reduction ratio of 320:1 may cause oscillation. Keep the factory D/I first and only move P.
- The dimension of P/D in mode 4 (pure position PD) is not necessarily the same as that in mode 0. The calibration must be done in the mode we are actually running.

The consequence of not doing this item correctly is not that you cannot move;**Gait is different from training**, so it is placed in the bench acceptance, and the policy originally needs to be retrained according to HD-1910 ([Pre-training data list](../docs/HD-1910-pretraining-data-checklist.md)).

### 3.4 REBOOT: Feetech new firmware is available, 0x08

`RobotIo::reboot(id)` REBOOT of Protocol 2 on XL330, used to clear `shutdown` Masked hardware error (overload, overheating).`io.rs` Contract to it:**When the servo comes back, the torque is off, the RAM register returns to the EEPROM default value, and the gain is rewritten by the caller.**; `robotd` Received `reboot-motors` First `set_torque(false)`, set the state machine to `Limp`.

Feetech 2026-06 version of "SCS Communication Protocol" §4.12:**Restart command 0x08, "Restart servo", no response frame, restart time is about 800 ms, note "Turn off the torque switch before restarting"**. Same code and synonymous with REBOOT of Dynamixel 2.0. The previous document and the two rounds of reviews both said "Feetech does not have REBOOT", based on the 2019 version of the manual and SDK header files, which are out of date. A few other things that are easy to confuse:

| Command              | 2026-06 Manual                                                     | Conclusion                             |
| ----------------- | ---------------------------------------------------------------- | -------------------------------- |
| `0x06` Parameter recovery | Restore the parameters backed up by 0x09, except ID, unlock the EEPROM first                     | Do not touch when running                       |
| `0x09` Parameter backup | Back up current parameters                                                     | Use FD to back up the machine after installation and adjustment. It is worth doing. |
| `0x0A` Status reset | Reset servo revolutions                                                     | Do not touch when running                       |
| `0x0B` Position calibration | Without parameters = the current position is calibrated to the neutral position; with parameters = calibrated to the set value; STS firmware ≥ 3.10 | For installation and calibration purposes.**HD-1910 can only go this way**: The torque switch writes 128 and the actual measurement does not take effect (2026-09-20, unlocking and torque off will not work, the offset remains unchanged), the same as HLS ≥3.43 in the manual |

`FeetechIo::reboot(id)` Implemented as: Torque 0 → `controller.reboot(id)`(rustypot v1 ready-made 0x08, the servo does not return the package but only returns `Ok(false)`, no error reported)→ **Return immediately**. No waiting, no ping, no reading 65:`Safety::reboot_motors` It is called one by one in the tick of the control ring. One piece waits for 1 s, and the 15th piece is stuck in the control ring for 15 s; the 65th bit only records the error log, the same as the XL330 version. wait and ping to `adopt_replacement`(upstream `REBOOT_SETTLE` Yes 500 ms, Feetech is about 800 ms,**To be set individually ≥ 1 s**) and stand. The manual says that the torque is off when it comes back; "Lock the written P and return to the EEPROM value" is an inference (the manual only says "not saved when power is off", and does not mention soft restart). Please check Article 3 and verify it together. The contract will be considered satisfied after verification.`robotctl robot reboot-motors` Never change a word.`adopt_replacement` Retain the reboot step. The reason is not the alert bit of XL330 (Feetech does not have it), but**Verify that the newly written ID is still there after reset.**, if the lock is not unlocked, the secret will be revealed in this step.

The 8th test on the bench: a hand plug triggers overload (65 BIT5), pings pass 1 s after reboot, 65 is cleared, and the ID is retained. Write down the HD-1910 firmware version (address 0/1) first. Whether 0x08 is supported by all versions is not written in the manual.

### 3.5 IMU not on bus

XL330 version of IMU is `imu_to_dxl` The board is connected to bus ID 200 and read back once with the servo. It is not currently available on the Feetech line (the small board firmware has not been written yet), and the trunk IMU has two routes in parallel ([Debug log](../DEBUG-LOG.md)):

|                          | A ·`imu_to_dxl` Small board                                                                        | B · BNO085 direct flight motherboard I2C                                |
| ------------------------ | ---------------------------------------------------------------------------------------------- | ------------------------------------------------------- |
| Access`FeetechIo` way | The small board firmware responds to ID 200 according to the Feetech protocol, and reads a custom block at 56 → add back the same sync_read (insert 200 in front of the ID list) | `ImuSource` Thread 100 Hz read I2C,`read()` Get the latest frame |
| Can do it now                 | STM32 firmware needs to be written first                                                                              | Buy block module, i2c3`i2cdetect` Start as soon as you see 0x4A       |
| Code location                 | `bus_feetech.rs` Inner branch                                                                      | `imu_source.rs`                                       |

`ImuData` The definitions remain unchanged: gyro (trunk system rad/s), gravity (unit vector, upright The definition of 0009: is "low gain, the target position is nailed to the current position, and the posture is still maintained." The comment states that it cannot be loosened, otherwise the head will hit the ground and there will be no posture to ramp in the next stage. So `[0,0,-1]`), quat (torso → world). BNO085 directly gives the fused quaternion and gyro,`SflpDecoder` That set of mount rotation, median filtering,`ready()` Copy the threshold `Bno085Decoder`.**Plan B first**,A and other firmware.

`FeetechIo::read()` IMU part:`imu_source.latest()` If you can’t get it, use the previous frame and count. `imu_stale`, aligned with the semantics of the XL330 version of "Boards are returned to the same piece",`imu_ready()` Forward directly.

**Both paths are reserved, choose one for configuration**(`[bus.feetech] imu = "bus" | "bno085-i2c"`), the thread model is different:

```text
imu = "bus"          A · Small board connected to the bus ID 200
                     a thread.sync_read of ID Insert at the front of the list 200, IMU Block Heel 15 Read back each servo at once,
                     Shape and official XL330 The version is exactly the same, except that the package format is changed to Feetech’s..

imu = "bno085-i2c"   B · BNO085 The module flies directly to the motherboard pin 3/5
                     Two threads.
                       Control loop   50 Hz   sync_read servo → Take IMU latest frame → Strategy → sync_write
                       IMU      100 Hz  Read I2C(SH-2 Message)→ converted to ImuData → Write to shared slot(Mutex or ArcSwap)
                     read() Only take the latest frame in the slot, no waiting I2C; If unable to obtain, the previous frame will be used and counted. imu_stale.
```

B Reasons for opening a single thread: IMU 100 Hz and control loop 50 Hz have different rhythms; I2C stuck (wire loose, power outage) cannot hold back the servo's tick; SH-2 messages need to be unpacked and serial numbers managed, and should not be stuffed into the 20 ms tick. Same for the two upper roads,`Sensors.imu` All the same `ImuData`, no difference can be seen in the strategies.

**Supplement after review (2026-09-17)**

Option B (BNO085 direct flight):

- Decoding of quaternion-specific multiplexed SFLP:`SflpDecoder` only take x/y/z,`w = √(1−|v|²)` Default w ≥ 0; BNO085 directly gives the real component, which can be negative. The four components are used directly, and then according to the main control agreement (body→world, Z upward, gravity = R⁻¹·[0,0,−1]) conversion. The Game Rotation Vector is an agreement between ENU and Hamilton, which is consistent with the main control, but the mount quaternion must be re-pushed according to the module mounting direction, and the three postures of resting (upright/leaning forward 90°/lying sideways) are accepted for acceptance.
- `imu_stale` In the trait, null is returned by default, and the byte-by-byte comparison is `DynamixelIo` Inside `StaleImuTracker`, 25 frames is the alarm threshold; the B route IMU thread has its own frame sequence number, change it to "the sequence number has not changed" judgment;`imu_ready` You should also look at the accuracy field of the BNO085 report.
- 100 Hz sampling / 50 Hz control loop: The control loop takes the latest frame every tick. The IMU thread only does "write the latest" and does not average the quaternions of two frames.
- Game RV does not have a magnetometer and the heading will drift. In the main control `odometry.update` When quaternion is used, the drift will be entered into the odometer. The official SFLP is still the same, it’s not a new problem.
- I2C: The motherboard i2c3 also hangs ToF, audio codec, and header BMI088 on the official HAT,`tofd` Start up and load firmware. We don't hit the HAT, this bus is empty, but `tofd` Still going to explore. BNO085 severely pulls down SCL (clock stretching), and the I2C controller of RK3566 is not friendly to this:**After connecting, run 100 Hz reading for 10 minutes to record jitter and frame loss.**; It is not possible to change the UART-RVC mode of BNO085 (100 Hz fixed output, the motherboard occupies one more serial port).

Solution A (small board connected to bus):

- rustypot's sync_read strictly receives and verifies IDs one by one in the order of the ID list, and the entire tick out of order is invalid. In sync_read, whether Feetech servo "wait for the previous one to answer before answering" or timed answer, the manual does not say: the bench first puts a non-existent ID at the top of the list to see how 15 will respond, and then uses a logic analyzer to measure the response delay of the small board (< 100 µs in §4.2).
- Firmware protocol identification: The first packet is locked after passing the verification.**Does not automatically unlock during operation**. The original "100 consecutive failed packets and re-judgment" will make the small board mute for 2 seconds under bus noise, and the main control will hold without reading for 3 ticks.

### 3.6 Mapping of boot sequence

```text
FeetechIo::open(port)        Sts3215Controller::new().with_protocol_v1().with_serial_port(1 Mbps, 30 ms)
missing_servos()             ping 15 one, same XL330 Edition
adopt_replacement(id)        Factory ID 1, 1 Mbps, No need to change baud rate: Unlocked lock → Write ID → Lock → check_registers_of → 0x08 Restart → Wait ≥ 1 s → ping new ID(Verification ID Reset passed)
check_registers()            Read first 0–4(Firmware version, END byte order) and 18 Phase log, assertion END 2 = 0; Phased BIT2 Fixed speed unit, BIT3 fixed"Speed 0"meaning, BIT0/BIT7 Set direction
                             Assertion: baud 6 = 0 · mode 33 = 4 · Response level 8 = 1(Just as it leaves the factory 1)· Protection parameters(19/28/34/36)= FD The value set in
                             Inconsistent: baud Write back after unlocking (same as XL330 Edition"Correct and count");
                             The mode, response level, and protection parameters only alert and do not change: changing the wrong mode will 15 Let’s change things together, rather stop and let people see
                             The response level must be 1: Original manual"0: Except read command and PING No response packet returned", rustypot of write() Waiting for status packet, level 0 Timeout for each write 30 ms
init                         set_torque(true) → set_gain(§3.3, Write while locked P)→ interpolate_to Same as above
                             41 Acceleration / 46 The speed is SRAM, Just power on 0 / Maximum, do not write; "46 = 0 is the largest"also depends on phase BIT3, If you write it, it may become"Stop"
```

### 3.7 Direction and zero position

The XL330 version does not have a joint direction table, 2048 is zero, and the direction installed by the servo is the same as the original version. Feetech:

- Zero position: Use FD "neutral calibration" during installation to set the upright posture to 2048 ([Debug Record Step 9](../DEBUG-LOG.md)), which is equivalent to the homing of XL330.
- Direction:**Verification one by one on the bench**, pull it to +30° to see which way the joint goes. If the positive direction of STS is opposite to that of XL330,`[bus.feetech] direction = [±1; 15]`, multiplied by the backend when reading and writing; the default is all +1.

---

## 4. Small board firmware (Option A · `imu_to_dxl`)

Plan A board ([`hardware/imu_to_dxl/`](../hardware/imu_to_dxl/)) is now a bare board powered on,**Firmware written from scratch**. Its job is just one sentence:**Pretend to be a servo with ID 200 on the servo bus, and the master reads it and returns IMU data.** All official requirements for this board are here `duck-control/src/imu.rs` and `bus.rs` Here, copy it down:

> 📄 **Firmware implementation specifications are documented separately**: [`hardware/imu_to_dxl/bus-protocol.md`](../hardware/imu_to_dxl/bus-protocol.md)
> ——Byte-by-byte block definition, timing values (including which ones are manual and which ones are inferred), multi-slave queuing rules, power-on timing,
> Four validity criteria of the main control, two firmware bans caused by freeze detection, test vectors, and acceptance list.
> Supporting tools [`tools/imu200/`](../tools/imu200/): 13 checks for fake small board, vector generation, and real board.

### 4.1 Master’s full requirements for ID 200

| item               | Official XL330 version (Dynamixel 2.0)                                                                                                    | Our version of Feetech                                                                                                          |
| ---------------- | --------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------- |
| When asked     | once per tick`sync_read`, ID list `[200, 20..24, 30..34, 10..14]`, address 124, length 12                                           | Same article`sync_read`, insert 200 in front of the ID list,**address 56, length 15**(The same address as the servo, the board maps the IMU data to this section by itself) |
| What to reply           | 12 bytes:`gyro x/y/z` Each i16 LE, ±500 dps range, 17.5 mdps/LSB;`quat x/y/z` Each IEEE half precision, w is calculated by the master                       | The same 12 bytes are placed in the front, and the last 3 bytes are: sampling count + status bit, which makes up 15                                                           |
| Consequences of not answering       | `sync_read` If all IDs are not returned, the entire transaction fails.**There is no sensor data for this tick.**                                           | Same                                                                                                                    |
| Other commands         | Run on it**only sync_read**: `robotctl` Do not touch the bus,`missing_servos` / `check_registers` Only check the ID of 15 servos, not 200 | Same; PING / READ is for FD software and URT-2                                                                             |
| Meaning of zero value         | Quaternions are all 0 = SFLP has not counted yet, the main control uses the previous frame, not counting ready                                                                            | Same                                                                                                                    |
| Installation direction         | `SflpDecoder::DEFAULT_MOUNT` = +90° rotation around Y, torso = `[+raw_z, +raw_y, −raw_x]`                                              | The orientation of the board installation must be consistent with the original version, otherwise the mount quaternion of the main control must be changed.                                                                   |
| How long does it take to count after powering on? | The master control number is valid until 25 frames of quaternion.`ready`; `decode` Once per tick, that is **0.5 s @ 50 Hz**                                        | Same                                                                                                                    |

Key points:**The master never writes to this board or assigns parameters to it.**, the firmware just needs to write its behavior into death.

### 4.2 Firmware module

```text
imu_to_dxl firmware(STM32G031F8P6, 64 KB Flash / 8 KB RAM)
  ├ bus/        USART2 1 Mbps(PA2/PA3), Hardware DE(PA1, CR3.DEP=1 Low active), RX_EN(PB7)
  │   ├ rx      DMA Ring buffer + Idle interrupt packet cutting
  │   ├ parser  Automatic identification of two sets of protocols(README No. 4 Bar design):
  │   │           FF FF FD 00 … CRC16  → Dynamixel 2.0
  │   │           FF FF ID LEN … CHK   → Feetech(LEN forever ≥ 2, Unambiguous)
  │   │         The first package is locked after passing the verification and will not be automatically unlocked during operation (see §3.5 Supplement)
  │   ├ handler PING → Status package; READ / SYNC_READ → Get from register table; WRITE → Only recognize ID One item, the rest ACK No change
  │   └ tx      During sending PB7 Turn low to receive (or leave it on, and discard the echo according to the sending length), and then turn it back on after sending.
  ├ imu/        LSM6DSV16X, SPI Fourth line(PA4–PA7)+ INT1(PA0)
  │   ├ init    Acceleration ±4 g, Top ±500 dps, ODR 480 Hz; SFLP Game rotation vector 120 Hz On
  │   ├ isr     INT1 Data ready → Read FIFO / Direct reading, take gyro original value + SFLP Quaternion (the chip originally produces half precision)
  │   └ block   Group 12 Byte block: gyro i16×3 + quat half precision ×3, Atomic replacement (bus interrupt may come at any time to read)
  ├ regs/       Register table: one 128 Byte image
  │              Dynamixel View: 0 Model(=Custom), 6 Firmware version, 7 ID(200), 8 Baud rate, 124..135 IMU Block, 136..143 Diagnosis
  │              Freeter view:     3 Model, 5 ID(200), 6 Baud rate(0), 56..70 IMU Block + Count + Status
  │              Two views point to the same memory, but with different addresses.
  ├ clock/      Default HSI16; X1 Already installed, can be cut after testing communication errors. HSE Bypass; or use a timer to capture the host bit period inversion HSITRIM
  └ diag/       RTT Log(J3 of SWD), Count: Receive packets / Check error / Answer / Timeout
```

Timing requirements: 1 Mbps next byte 10 µs,`sync_read` The inner board is ranked first. After receiving the command and starting the response control, **< 100 µs**(Feetech servo itself is about 20–50 µs); response 15 bytes of data + 6 bytes of packet header and tail ≈ 210 µs. Do it in the interrupt, the main loop does not participate.

### 4.3 Toolchain and Verification

| item          | Select                                                                                                                   | Reason                                                       |
| ----------- | ---------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------- |
| Language        | Rust`embassy-stm32`(or C + STM32CubeG0 LL)                                                                         | Rust is the same language as the main control runtime,`rustypot` The package parsing code can be borrowed directly |
| Burn/Debug | SWD for J3,`probe-rs` + CMSIS-DAP / ST-Link; log via RTT, or USART1 printf on J3 4/5 pin                                | Neither method stops the CPU; semihosting printf stops the CPU every time, no need to       |
| Unit testing    | Packet parsing, two sets of verification, and register mapping are run on the computer`cargo test`                                                                   | No board required                                                   |
| Stand 1      | URT-2 + FD software, search for ID 200, "Programming" page reads 56–70. See the IMU number changing.                                                      | FD is a ready-made Feetech host                                      |
| Stand 2      | The board + 15 servos are connected to the main control together.`robotd.toml` inside `[bus] protocol = "feetech-sts"`, `robotctl health` imu item ready | Merged with §5 items 9 and 10                                     |

### 4.4 Which one to do first?

Option B (BNO085 direct flight) does not require firmware, and the module can be used within a few days; Option A requires one person to go from scratch to being able to use the firmware on the aircraft in two or three weeks.**B runs through first to let the duck stand up, A slowly does it as the official version**:A After completion, only one configuration item is changed on the main control side, and both route codes are retained.

---

## 5. Bench acceptance (the adaptation is completed only after completing these steps)

Tools:[`tools/servo-web/`](../tools/servo-web/), a web debugging platform connected to the serial port, operations 0–8 (scan, drag, guide register, timing test, restart) are all on the page; after 9 `robotd`.

| #  | What to test                                                                                                                                                               | How to check                                                            | passed the standard                                  |
| -- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------- | ----------------------------------------- |
| 0  | Register account                                                                                                                                                           | The FD "Programming" page exports all 0-90 of an HD-1910 and saves it into`docs/`       | The table is in the repository, §2 every row matches              |
| 1  | Physical layer communication                                                                                                                                                             | On-board Python using Feetech SDK ping ID 10–34                             | 15 all answered                               |
| 1b | Is there any response from the adapter board?                                                                                                                                                       | Logic analyzer or bare`cat /dev/ttyS2` Check whether the command sent out will be returned to RX as it is.  | No echo; if there is, the backend will discard it according to the sending length.          |
| 2  | rustypot v1 works                                                                                                                                                     | `Sts3215Controller` ping + `sync_read_present_position` 15 pieces | Read all at once, no verification errors                      |
| 3  | Read and write round trip                                                                                                                                                             | write 2048±200, read back                                                | Error ≤ 3 steps                              |
| 4  | tick timing                                                                                                                                                            | 30 000 times sync_read + sync_write                                  | Each time < 6 ms, timeout/check error count is 0        |
| 4b | sync_read response sequence                                                                                                                                                   | Put a non-existent ID at the beginning of the ID list                                    | Record 15 whether to wait for it to time out, answer, or crash.      |
| 5  | Unit                                                                                                                                                                 | The timing of one revolution at a constant speed versus the speed register; the multimeter versus the voltage; the temperature versus the feel              | Speed conversion error < 5 %                        |
| 6  | Direction                                                                                                                                                                 | +30° each, depending on the direction                                                | credit`direction` Table                      |
| 7  | Gain calibration                                                                                                                                                             | First verify that locked writing P takes effect; step response comparison XL330 kP=200                    | fixed`p_scale`, or change to torque_limit        |
| 8  | Overload recovery                                                                                                                                                             | One hand jam triggers protection (65 BIT5)                                       | 0x08 pings in 1 s after restarting, 65 cleared, ID retained |
| 9  | `[bus] protocol = "feetech-sts"`, IMU is used first `FakeIo` fake IMU;**Pre-installation: The self-programmed robotd can be installed on the board (§8.1), the bus voltage is ≥ 7 V or it must be turned off first `battery_empty_shutdown`** | `robotctl health`                                               | bus green, loop 50 Hz 0 missed               |
| 10 | IMU source                                                                                                                                                               | BNO085 connected                                                       | `imu ready`, flip the board and the gravity will change accordingly    |
| 11 | Crane stand                                                                                                                                                             | `robotctl robot init`                                           | 2 s to stand at DEFAULT_POSITION, no shaking           |

---

## 6. To-be-checked list (things to be confirmed before moving the code, sorted by decisiveness)

1. **Register account**: The FD "Programming" page exports all 0-90 of an HD-1910 into the repository. The table in §2 pairs row by row: 65 status bit definitions, 69 current units, 41 acceleration units, and 8 response level factory values.
2. **Operation mode**: Factory 4 is what we want to run; the difference in P/D response between mode 4 and mode 0.
3. **Lock and write P**:Write 21 when lock=1, whether the response changes immediately and whether it returns to the original value after restarting. Decide which path §3.3 to take.
4. **0x08 Restart**: After the backup servo is sent, the ping passes after 1 s, the ID and EEPROM are retained, 65 is cleared, the torque is off, and the written P is locked to return to the EEPROM value; the firmware version of HD-1910 (address 0/1) does not support it. 0x0A has been determined by the manual as the clear number of turns and does not need to be measured.
5. ~~Response level 8 Factory value~~ Manual: Initial value 1. All that remains is to confirm that HD-1910 has not been modified by FD.
6. **sync_read response sequence**: Behavior of 15 when a non-existent ID is ranked first.
7. Will bit 15 of the position register be set to 1 in the servo mode; the sign bit of the speed and current registers.
8. Directional convention (§3.7).
9. ~~Endianness~~ Manual: Magnetic encoding series little endian, address 2 END = 0 can be asserted online.
10. Case B: Jitter and frame drops at 100 Hz on i2c with BNO085.
11. **Half-duplex echo**：rustypot’s status packet is of fixed length. `read_exact`, do not scan the header and do not lose the echo. The official HAT is a three-state buffer automatic commutation. We use URT-2 or ST/SC adapter board. If RX is normally connected, the first packet of each transaction is its own instruction, and the entire bus is "blocked", which looks like a wiring error. Bench 1b a priori.
12. Bench power supply:`battery_empty_shutdown` On by default, sit down and shut down when the bus voltage is ≤ 6.6 V; HD-1910 has a 6 V level, when the bench power supply is ≥ 7 V, or turn off this first.
13. **Factory value of phase 18**: BIT2 (speed unit 1 step/second or 50 steps/second), BIT3 (speed 0 is stopping or fastest), BIT0/BIT7 (direction). The speed coefficient of §3.2 is selected according to it.

## 7. Effort Estimation

| Block                                   | Quantity                                         | Dependence          |
| ------------------------------------ | ------------------------------------------ | ------------- |
| `bus_feetech.rs`                   | About 500 lines, half from`bus.rs` Copy and replace register | rustypot already exists |
| `imu_source.rs` + BNO085 (Plan B) | About 300 lines, for I2C`i2cdev` crate          | Module arrives      |
| Small board firmware (Option A)                   | About 2,000 lines, two or three weeks, independent project              | ST-Link, small board |
| params / robotd selection / robotctl copywriting | About 100 lines                                  | —            |
| Bench acceptance 1–8                        | Two or three nights                                 | Connect the servo to the motherboard  |
| Gain Calibration + Standing                      | A night or two                                 | All of the above      |

Do 1–4 and 9 first to make `robotctl health` Turns green; IMU and standing behind.

---

## 8. A few things to add after the review

### 8.1 Build and deploy

How to put the compiled product of fork on the board: Officially `cargo board` / `xtask package` out `.deb`, `updater` Install only `/etc/robot/trusted_keys/` Package signed with the key in .`scripts/dev-push.sh` Take the development path, but it requires **Private key** `~/.duck-keys/team.dev.key`, only the public key is in the repository `deploy/dev-key/team.dev.pub`, we can’t get Pollen’s private key. Method: Generate a pair of keys yourself and put the public key on the board `/etc/robot/trusted_keys/` Parallel opening `allow_dev_keys = true`, `DUCK_DEV_SECRET_KEY` Point to your own private key. Before writing code, please check "Self-written robotd can be installed and replaced with 0.13.0", which is the prerequisite for item 9 of the platform.

### 8.2 Relationship to policy/training

- Observation vector 20..34 is the joint speed: the speed unit conversion is a wrong constant, the policy does not report an error, it will only "walk ugly". Rack item 5 must be passed first.
- `voltage_adapt` Scale the action according to the voltage-torque relationship of XL330. Turn off or re-label the Feetech first.
- The official ONNX is trained on XL330 (0.52 N·m); HD-1910 reduction ratio 320:1, 1.47 N·m, different dynamics,**There is a high probability that you cannot leave directly.**. Stands 0-9 only test communication, 11 tests standing, "walking" needs to be re-trained.

### 8.3 Failure mode in `robotctl health` What does it look like inside?

| Failure                | Performance                                      |
| ------------------- | ----------------------------------------- |
| Single chip not responding          | sync_read failed, bus red, missing N     |
| Overload/overheat lockout     | 65 status has a bit, the position is not followed, §3.4 recovery    |
| EEPROM lock correction failed | Corrected is reported every time the computer is turned on but does not take effect.             |
| Response level 0          | 30 ms timeout for each write, init takes more than 1 s and reports an error |
| Wrong mode              | Can communicate but the position command does not respond or behaves strangely            |
| IMU frozen            | 25 frames are the same → imu stale, fall detection stops        |
| I2C hangs (scheme B)  | IMU thread read timeout, serial number does not change → stale         |

### 8.4 Testing Policy

- `FakeIo` No movement, all upstream tests will run as usual.
- `bus_feetech.rs` Block decoding (three sign bits of position/speed/current),`p_scale`, Voltage average, use the recorded original frame for unit testing, without a board.
- Firmware packet parser and two sets of checksums on the computer `cargo test`.
- Before torqueing 15 pieces together for the first time: FD `torque_limit` drops to 30%, overcurrent protection is opened, and is done on the hanger.

### 8.5 Decisive Risk (Do these four things first, then write the code)

1. Mode 4 or 0 (to be checked 2)
2. The gain is in EEPROM, is it possible to lock the write (to be checked 3)
3. 0x08 reboot available on HD-1910 firmware (pending 4)
4. I2C jitter for scheme B (pending 10)

---

## 9. Review records

### 2026-09-17 · Second Model Independent Review

Compare with official source code `768e192`, rustypot 1.6.0, Feetech SDK 2025-09-27 (`INST.h` / `SCS.h` / `SMS_STS.h`), Protocol Manual V1.01 verified item by item. Mistakes corrected:`gain` It is 200, not 160; the running mode is 4 from the factory, not 0; 0x06 / 0x0A semantics are written in reverse; the gain register is in EEPROM;`ready` Yes 0.5 s @ 50 Hz; 23 crates;`Box<dyn RobotIo>` Can’t edit, change the enumeration;`imu` The configuration value is inconsistent in two places;`robotctl` Do not touch the bus. Added notes on two routes in §3.5, §6 to be checked, 5–10, and all of §8.

### 2026-09-17 · Second round of review

Open a new instance of the same model and only check whether the first round of changes is correct. Confirmed all the changes in the first round; also changed: 0x0A according to the 2024 version of the magnetic encoding manual is "resetting the number of servo turns", not REBOOT;`reboot` The implementation is changed to end with torque 0, followed by `io.rs` The contract is consistent; the semantics of lock=1 only quote the original text of the manual "No saving after power off";`--protocol` Unify the command line into `[bus] protocol` Configuration key; §8.1 Supplement the self-signed key; add half-duplex echo (11) and bench power shutdown (12) to be checked;`imu_stale` Wording, RK3566, §1.2 Original quote.

### 2026-09-17 · Compare with the latest information from Feetech official website

The user gave the data entry to doc.feetech.cn and pulled it to the Feetech official website doc.feetech.cn. The 2026 data: "SCS Communication Protocol" v1.0 (2026-06-09), "Magnetic Encoding STS Memory Table Manual" v1.1 (2026-08-27), copies are at [`docs/feetech-reference/`](../docs/feetech-reference/). Change:**Feetech has REBOOT (0x08, about 800 ms, turn off the torque first)**, §3.4 entire section rewritten,`reboot-motors` No need to change the text; 0x06 is "parameter recovery" (equipped with 0x09 backup), not factory reset; lock=1 "power off does not save" has the original text; response level factory 1, byte order little endian (END register), 65 status bit definition, 6.5 mA current unit, speed unit determined by phase BIT2, torque switch 2 = damping mode, all are implemented from the manual; STS 7 in the general table is a reserved address and is no longer asserted. To be checked and closed accordingly on 4/5/9.

### 2026-09-17 · Third round of review

Things that have not been changed after changing 0x08: §3.1 robotctl line, §3.6 adopt line. Corrected: 0x08 No need for "original delivery", rustypot v1 already has it `Reboot`; `reboot()` Can't wait for 1 s (calling one by one in the control loop tick will be stuck for 15 s), wait to move to adopt,`REBOOT_SETTLE` Feetech ≥ 1 s; "P locked for writing returns to EEPROM value after restart" is reduced to inference. Newly added: Phase 18 determines the speed unit/speed 0 semantics/direction, read at boot, 13 to be looked up; 41/46 is no longer written at boot; damping mode cannot replace Limp; EEPROM area is 5–39; P/D factory value manual is not given; current sign bit manual is not written.

---

## 10. Implementation progress

### 2026-09-18 · First edition:`FeetechIo` + Protocol Selection

in fork [`feetech` Branch](https://github.com/fanhao375/microduck/tree/feetech)(`8db8f00`, 2026-09-20 has been rebased to upstream 0.14.1), the changes are included in the several places listed in the plan §3.1, the default value remains unchanged, nothing is written `[bus] protocol` The machine behaves exactly as before.

| File | What did |
|---|---|
| `duck-control/src/bus_feetech.rs`(new) | `FeetechIo`: once per tick `sync_read` Address 56, length 15 (position, speed, load, voltage, temperature, status, current), voltage and temperature are cached incidentally,`slow_sensors` No more transactions; the target position is converted according to the joint direction and written as 42, limited to 0–4095;`set_gain` Only write P, the lock cannot be opened (it will take effect when written in, and will not be saved when power is off), D/I is retained at the factory;`reboot` Turn off the torque first and then send 0x08, not in the control loop, etc.; power-on check END=0, response level=1 (not 1 to report an error directly), mode is not 4, only alarm will not be changed, read phase and fixed speed unit; process of changing servo: unlock, write ID, lock, restart, ping new ID |
| `duck-control/src/bus_select.rs`(new) | `AnyBus` Enumeration, choose one of the two backends (said in the plan)`Box<dyn RobotIo>` Can't edit") |
| `robotd-params` | `[bus] protocol = "dynamixel2" \| "feetech-sts"`, `[bus.feetech] p_scale / directions`;Register into parameter table,`robotctl configure` can see |
| `robotd/src/main.rs` | `BusIo` Replace with `AnyBus`, with protocol when opening the bus; the parameters are illegal (the direction is not ±1, the number is incorrect) and an error will be reported directly without retrying. |
| `deploy/robotd.toml` | Two new keys, comment status |

**Not done**:IMU. This backend `imu_ready()` Always false, the daemon does not start the policy and does not perform fall detection, but `robot init`(2 seconds into standing position) can be used as usual, which is exactly the first step to test. BNO085 will be added after arrival `imu_source`.

**Verification**: All tests of three crates were run in WSL, control library 80, parameter library 150, daemon process 93, all passed; 11 new tests were added covering position conversion, direction mirroring, out-of-bounds clamping, 15th bit symbol, whole block decoding, speed unit, gain mapping, and parameter verification.`cargo fmt --check` and `cargo clippy -D warnings` Clean. The entire set of 11 programs has been cross-compiled with aarch64 and has been signed with your own development key (`0.13.0-dev.local.1789718569.gb214486`).

### 2026-09-20 · Aligned with upstream 0.14.1

Upstream released 0.14.0 and 0.14.1 on 9/16–9/17, and our branches were rebased.**Zero conflict**: Among the 55 upstream commits,
`duck-control/`, `robotd-params/`Not a single word in the protocol definition has been changed, only `robotd/src/main.rs` Added a `sitting` Status bit
(Because there are two types of "stand up": standing `robot.init`, those who are sitting in the seats should `robot.do sit_toggle`, the client must first know what kind it is),
Exchange with us `BusIo` Those lines don't fight.

The upstream group is mainly working on mobile apps (btd adds a route for init/enable from the mobile phone), playground (webpage for children, one trick and one card),
Policy specifications are typed and deleted. `fake_duck.py`("Simulation should not be about writing another fake duck", instead use the robot's own code as a digital twin).
These are outside our seams, but `sitting` This state will save trouble when working as a host computer in the future.

**Board loading steps**(after the board is powered on):

1. Our development public key is trusted on the board:`/etc/robot/trusted_keys/replica.dev.pub`, `/etc/robot/updater.toml` inside `allow_dev_keys = true`. This file update will not overwrite it, and the official machine is closed.
2. Updater installation on the board (`robotctl update apply daemon --from`), there is a health check, and it will automatically roll back to 0.13.0 if it cannot get up. this step `robotd.toml` Still `dynamixel2`, first prove the deployment of this path.
3. Change `robotd.toml`: `port = "/dev/ttyUSB0"`(URT-2 plug-in board),`protocol = "feetech-sts"`, `[bus.feetech] directions`(checked one by one on the web debugging platform: 15 are all −1, the direction of HD-1910 reading increase is opposite to that of XL330; "Copy robotd direction table" on the page directly generates this line), restart robotd, see `robotctl health` The bus item.
4. Duck hanging,`robotctl robot init`.
