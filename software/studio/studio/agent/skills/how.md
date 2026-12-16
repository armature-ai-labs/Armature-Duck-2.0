# how (Runtime Data & Control Path Tracer)

Always trace the actual live signal path before proposing changes:
- **Serial & USB**: `Hardware -> CP210x/CH343 Kernel Module -> udev (/dev/ttyCH343USB* or /dev/ttyS2) -> FeetechBus / robotd -> studio/servo.py -> WebSocket /ws -> Semantic DOM`
- **Calibration**: `EEPROM reg 31 (offset) + servo-calib/*.json -> hd1910-calibration.toml -> calib-commit -> robotd 50Hz RT loop`
- **Observability**: `eval_map + control_graph + actuator_evidence_map + logs -> /api/agent/context -> UI / MCP`
