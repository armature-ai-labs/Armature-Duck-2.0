# sharpen (Goal & Verification Criteria Refinement)

Rewrite ambiguous symptoms ("duck won't stand", "bus broken", "calibrate it") into crisp verification conditions before acting:

1. Identify the exact **Pipeline Stage** (`0..6`) and subsystem (`power_bus`, `actuators`, `imu`, `rt_loop`, `exteroception`).
2. State the **observable pass criteria** (e.g. `15/15 online`, `avg_volts >= 6.5V`, `unload == 44`, `abs(offset) < 1800`, `config_parity.ok == true`, `50Hz missed == 0`).
3. Bound blast radius: run passive Tier-0 inspection before any Tier-1/Tier-2 hardware mutation.
