# why (Constraints & Historical Failure Rationale)

Respect every safety invariant derived from hardware incidents on MicroDuck (`duck-c4ef`):
1. **EEPROM Protection (`unload=44`)**: Factory `unload=4` disables Current (`8`) and Overload (`32`) auto-unload; stalled joints push against hard stops until gearboxes bind physically (`#23 left_knee`).
2. **Calibration Probe Guard**: Never calibrate under torque (`prev_torque=ON`) or when offset probing fails to move `pos` (`#34 mouth` at `1586`).
3. **Blind Stand Interlock**: Never run `Soft Stand` / `Enable Stance` when `calibrated == false` and raw > 45 deg off 2048 (`hd1910-calibration.toml` vs EEPROM drift).
4. **Serial Ownership**: `robotd` and `studio/servo.py` must never open the same TTY simultaneously (`_diag_take_bus` / `microduck-helper`).
