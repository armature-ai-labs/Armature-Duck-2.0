# tdd (Narrow Evidence-First Testing)

Verify assumptions with fast, isolated checks before declaring work done:
1. Run `run_passive_loop_test` and `inspect_servo_health` / `servo_evidence_map` to establish ground truth without moving joints.
2. When changing Studio code, add deterministic unit tests (`tests/test_*.py`, `node --check`) using fake buses/ASGI clients alongside live read-only verification.
3. Require concrete command output or telemetry deltas — never treat static code reading as proof of hardware state.
