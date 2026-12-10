# CHANGELOG

This document documents all important changes to the HD1910M servo test tool.

## [0.2.0] - 2026-10-03

Author: Drift Bacteria

The main line of this update:**Complete the "zero calibration" and "activity range limit" capabilities of the Feetech FD debugging software.**,
And completed full verification on a real microduck machine (15 HD-1910, firmware 3.46).

### New features

#### 1. Zero calibration `zero`(0x0B position calibration command) - new core

Equivalent to the "Set zero/neutral calibration" button of the Feetech FD debugging software: turn the servo**Current mechanical position**Calibrated to specified reading
(default center position 2048), the servo automatically calculates and modifies the position offset register No. 31.

> Why can’t we use the old method: HD-1910 (HLS system firmware ≥3.43)**Not supported**Neutral Calibration of "Torque Switch Write 128"
> (Write back "success" but the offset register remains unchanged). 0x0B is the only correct calibration command for this model.

How to use (operate one by one during installation):

```bash
feetech-HD1910M-tester torque off      # 1. loose shaft
# 2. Move the joint to the mechanical zero position with your hands and hold it (don’t wait in the middle, gravity will bias it))
feetech-HD1910M-tester zero            # 3. Calibration: current position → 2048, Automatically save after power off
feetech-HD1910M-tester torque on       # 4. Restoring torque
feetech-HD1910M-tester zero --to 1024  # Can also be calibrated to any reading(0~4095)
```

Internal command flow: read pre-calibration position → unlock EPROM → send 0x0B → re-lock → delay →
**Read back "current position + position offset" double confirmation**(An error will be reported if the deviation is >4 units).
Because Feetech may return "success" to unsupported operations, everything is subject to readback.

#### 2. Restart command `reboot`(0x08)

Equivalent to power off and on again: SRAM is reloaded from EPROM. used for**No physical power outage**Verify whether the EPROM write is written to disk
(robotd also uses this command to replace the servo).

```bash
feetech-HD1910M-tester reboot          # Wait for appointment after restarting 1 Communicate again in seconds
```

Tips for verifying EPROM placement: first write a SRAM tag value (such as `torque-limit 300`)→ `reboot` →
Read back and find that it returns to the EPROM/power-on default value (1000), which proves that the restart actually occurs. At this time, whatever the EPROM item is read back is what it is.

#### 3. New instructions added to the protocol layer

`Instruction::Reboot = 0x08`, `Instruction::ResetTurns = 0x0A`(Multiple lap number reset),
`Instruction::Calibrate = 0x0B`, attached package unit test.

### Function enhancement

#### `limits` Activity range limit (minimum/maximum angle No. 9/11)

- New `--deg`: Input directly by angle, such as `limits 90 270 --deg --save`(0~360° corresponds to 0~4095)
- Added cross-check:`min >= max` Direct rejection; multi-turn mode `0 0` Special release
  (originally will be mistakenly rejected by the nominal lower limit of max-angle 1)
- `--save` Change to**Write two registers for unlocking/locking at one time**(EPROM round trip halved),
  And if any step fails, re-locking is guaranteed.
- After writing**Read back confirmation**And display by angle

```bash
feetech-HD1910M-tester limits 1024 3072 --save   # Original value: median ±90°
feetech-HD1910M-tester limits 90 270 --deg       # Angle value: only change the memory, for debugging
```

### Repair

- **`set --defer` Skip range check before asynchronous write**: Out-of-bounds values will be directly encoded and sent out. Now all write paths
  (`write_reg` / `sync_write` / `set --defer`) go together `Register::check_value()`.

### Internal improvements

- `Register::check_value()`: The range check converges from three repeated codes to one
- `ServoError::Malformed` Carry instead `String`, can report dynamic error information
- Simplify `pid` Redundant branch in command
- New unit tests: 0x0B group package, check_value boundary (a total of 8 tests passed)

### Real machine verification record (microduck, 15 HD-1910, firmware 3.46)

- **0x0B Calibration actual measurement**: Position 2958 (+80°) → accurate to 2048 after calibration, the offset register is automatically written to 910
  (= 2958−2048, actual measurement confirms that the offset semantics is "feedback value = original value − offset"), saved after power off
- **0x08 Restart actual measurement available**(The item "Bench to be verified" in the project document can be crossed out)
- **15 pieces fully accepted**:ID table (10-14/20-24/30-34), firmware 3.46, byte order 0, baud rate 1M,
  Response level 1, mode 4, voltage window 4.0~10.0V, unloading condition 13 (voltage + overheating + overcurrent) all meet the standards;
  The deviation between each joint reading and the stance target is ≤4 units

---

## [0.1.0] - Initial version

- Complete implementation of FT-SCS protocol: PING / READ / WRITE / REG WRITE / ACTION / SYNC WRITE / Factory reset
- Cover all registers of the official HLS_2 memory table `dump` / `get` / `set`(Supports key name/decimal/hexadecimal address)
- `scan` Bus scan,`monitor` Real-time monitoring (position/speed/load/voltage/temperature/current)
- `goto` / `angle` / `swing` Motion Control,`torque` / `torque-limit` / `goal-current` Force control
- Three-loop PID parameter adjustment (`pid`), protection parameters (`protect`), ID/Baud rate setting (`set-id` / `set-baud`)
- EPROM latch mechanism (`lock` / `--save`): unlock → write → lock, protect EPROM life
