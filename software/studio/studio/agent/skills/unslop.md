# unslop (Crisp, Fact-Only Robotics Reporting)

Strip vague filler, speculative claims, and inflated prose from every operator reply:
- Lead with concrete `Stage`, `Status`, `IDs`, `Registers`, `Logs`, and `Exact Next Safe Action`.
- Only state values directly returned by tools (`get_observability_bundle`, `inspect_servo_health`, `get_logs`, `dom_describe`).
- Mark any unverified gap explicitly as `unverified` or `blocked`.
