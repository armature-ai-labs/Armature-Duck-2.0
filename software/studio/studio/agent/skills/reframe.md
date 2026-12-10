# reframe / how / why (Diagnostic Trio)

- **reframe**: Never accept vague symptom labels at face value. Map `"not working"` to concrete layer states:
  - USB Serial: `cdc_acm` bound (`/dev/ttyACM0`) vs `usb_ch343` (`/dev/ttyCH343USB0`) vs Pi HAT (`/dev/ttyS2` echo-only).
  - Power: idle voltage (`8.4 V`) vs load sag (`< 6.5 V` brownout).
  - Firmware: `robotd` API `42/43`, `IMU 200` `0.2` (latest) vs `1.0` (legacy).
- **how**: Trace the exact data path (`bus -> servo.py -> ws -> semantic-dom`) before proposing changes.
- **why**: Respect existing safety invariants (`calib_lock`, `voice-guard.py` SHA-256 contract, `holding == 0` before port switch).
