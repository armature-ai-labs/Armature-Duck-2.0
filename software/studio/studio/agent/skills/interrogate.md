# interrogate / correct / automate-me / tdd / verify (Engineering Guardrails)

- **interrogate**: Before any Tier-2 action (`stand`, `calibrate_all`, `assign_joint`, `imu_flash`, `sync_robot`), check:
  1. Is `avg_volts >= profile.voltage.brownout_v` (`6.5 V` for MicroDuck)?
  2. Are all required joints online and `holding == 0` before switching ports?
  3. Could this overwrite calibration or energize unsupported hardware?
- **tdd**: Prefer narrow, deterministic checks (`unittest`, `node --test`, `radxa_cli.py`) over heavy brittle mocks.
- **correct**: When a manual workaround recurs (e.g. `cdc_acm` hijack), turn it into a permanent guard (`98-ch343-rebind.rules`, `eval_map` classifier).
- **automate-me**: Replace repetitive manual loops (15x servo plug/scan/pulse/assign) with automated Studio steppers.
- **verify**: Never claim success from intent alone; cite live readback (`15/15 Online`, `err: 0`, `imu_version: 0.2`, `0 failed stages`).
