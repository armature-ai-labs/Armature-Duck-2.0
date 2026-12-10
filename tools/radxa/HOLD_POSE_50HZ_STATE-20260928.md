# HAT Hold-Pose Status Readback: 3000 Rounds

Test start time: 2026-09-28 23:49:17 (debugging PC clock). Board: Armbian + HAT, `/dev/ttyS2`, web servo console 0.15.4, target readback rate 50 Hz; joint IDs `10-14`, `20-24`, `30-33` (14 servos total; mouth excluded).

| Metric | Result |
|---|---:|
| Valid samples per servo | 3000 / 3000 |
| Total valid status packets | 42000 |
| First-to-last elapsed span | 63.9904 s |
| Effective frequency over 2999 intervals | 46.8664 Hz |
| Timeout / bad_checksum / bad_id deltas in window | 0 / 0 / 0 |

Torque enable register was 1 on all 14 servos before and after the run. Goal position, torque limit, velocity, acceleration, operating mode, and phase offsets were unchanged before and after. The robot held its existing pose; no move-to-2048 command, motion, calibration, or config writes were issued.

Version 0.15.3 fixed `sync_read` consuming replies in expected-ID order by bucketing replies by their actual packet ID so a single dropped packet no longer cascades onto subsequent valid replies; 0.15.4 raised the web status readback target to 50 Hz. All 38 related local tests and protocol simulator self-tests passed. That fix addresses packet parsing only and does not prove wiring, electrical, or servo response issues are completely gone.

These numbers cover only the ~64 s window above. Subsequent runtime logs still showed occasional single-servo missed replies, so this cannot be described as "zero drops over the entire session" or "root communication cause fully resolved". This run had no IMU sampling, policy inference, or goal-position writes, and **does not constitute acceptance of a full 50 Hz robot control loop, loaded motion, or gait**.

Camera output has so far only been confirmed on official B1; Armbian camera retesting, mixed IMU bus, Rust runtime full-system integration, protection settings, and gait still require separate verification. The web console was deployed separately on the board and is not included in the public Armbian base image.

Raw data (~13 MB, not uploaded) is archived on the debugging PC under `Radxa-Zero3W/<debug-logs>/50Hz-enabled-hold-readonly-3000rounds-20260928-234917.json`; this page publishes the summary only. Raw logs were re-verified on 2026-09-29.
