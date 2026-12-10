# HAT posture status readback: 3000 rounds

Test start time: 2026-09-28 23:49:17 (debugging computer record). Motherboard Armbian + HAT,`/dev/ttyS2`, web debugging platform 0.15.4, readback target 50 Hz; joint ID is `10–14`, `20–24`, `30–33`, 14 in total, the mouth is not involved.

| Indicator | Result |
|---|---:|
| Every valid sample | 3000 / 3000 |
| Total valid status | 42000 |
| Start and end time span | 63.9904 seconds |
| Actual frequency calculated in 2999 intervals | 46.8664 Hz |
| timeout / bad_checksum / bad_id increment within window | 0 / 0 / 0 |

The 14 torque registers are all 1 before and after the test. The target position, torque limit, speed, acceleration, mode and phase remain unchanged. The robot maintains its existing posture. This time there is no requirement to return to 2048, and no movement, calibration or configuration writing is performed.

0.15.3 fixed the problem of synchronous reading consuming returned packets in the order of expected IDs, and instead archived them according to the actual ID of the returned packets to avoid a missing packet from affecting subsequent valid returned packets; 0.15.4 changed the web page status readback target to 50 Hz. The 38 native tests and protocol simulation self-tests related to this fix passed. It corrects data analysis and does not prove that wiring harness, electrical or servo response problems have all disappeared.

This result only covers the ~64 second window mentioned above. There was still a single missing response in the subsequent operation log, so it cannot be written as "zero missed reads in the entire operation" or "all communication root causes were resolved." There is no IMU acquisition, policy inference or target location writing in this round,**Does not constitute a complete 50 Hz robot control loop, loaded motion or gait acceptance**.

The camera is currently only confirmed to produce images in the official B1; Armbian retest, IMU hybrid bus, Rust runtime full machine access, protection configuration and gait still need to be verified separately. The debugbench is a separate deployment on the motherboard and is not included in the public Armbian base image.

The original data is saved in the debugging computer `Radxa-Zero3W/debug log/50Hz Enable to remain read-only 3000 wheel-20260928-234917.json`, this page only publishes the summary and does not upload the original log of about 13 MB. 2026-09-29 The original record has been rechecked.
