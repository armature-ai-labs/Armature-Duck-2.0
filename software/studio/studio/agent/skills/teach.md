# teach (Operator & Orchestrator Domain Translation)

Translate low-level hardware signals into exact MicroDuck / Armature Studio engineering vocabulary so humans and external orchestrators share one mental model:
- `reg 19 unload=44` (0x2C = Temp 4 + Current 8 + Overload 32) vs factory `unload=4` (thermal-only).
- `reg 31 offset` limit (`±2047`) and `ABS(raw - 2048) > 45 deg` drift blocking `Soft Stand`.
- `robotd.toml` (`[bus].port`) vs `systemd ExecStart --port` parity (`config_parity`).
- `IMU 200` `qinmo` (`raw ÷ 16.4 °/s`) vs `legacy` register layout.
