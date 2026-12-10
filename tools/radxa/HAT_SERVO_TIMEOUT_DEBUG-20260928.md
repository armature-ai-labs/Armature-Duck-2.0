# HAT Servo Intermittent Timeouts: Head-Bus Comparison and Circuit Check

Dates follow the debugging host PC. The board's system clock is not used as an absolute field timestamp.

## Confirmed Field Wiring

Confirmed by user: the bench power supply's **single pair of +/- output terminals** splits into two branches -- one directly powering the HAT, and the other powering the servos via a Feetech debug board (USB unplugged from PC). From the HAT to ID 33 (head roll / left-right tilt), only DATA is currently connected. Mouth servo ID 29 is excluded per user request.

The two negative supply leads provide a shared ground reference, so it is not "completely ungrounded". However, signal return current routes via the supply negative leads and debug board; local ground bounce, loop area, and common impedance remain to be compared. Leaving USB unplugged on the debug board does not guarantee its DATA transceiver is disconnected or high-impedance; the debug board's model, internal power rail, and DATA connection state remain to be verified.

## Software Misdiagnosis and Measurements

After reboot, the web service was initially inactive; after confirming the serial port was idle, standalone tests sent only PING / READ / SYNC_READ without parameter writes, torque enable, or motion commands. The web service was then restored, still without sending motion commands.

| Head-Bus Test | Result |
|---|---|
| Individual read per servo, 20 rounds each | ID 33: 19/20; remaining 13 servos: 20/20 each |
| Old sync-read implementation, 200 rounds at 10 Hz | App reported 43 servo read failures; underneath, 6 parse timeouts and 37 complete, checksum-valid packets rejected for not matching expected sequential ID |
| Raw responses bucketed by actual returned ID, normal order, 200 rounds | ID 31 missed 1; remaining 13 servos: 200/200 each |
| Raw responses bucketed by actual returned ID, reverse order, 200 rounds | ID 33 missed 3; remaining 13 servos: 200/200 each |
| Fixed web console 0.15.3, 200 frames, ~20 s | All 14 servos 200/200; zero timeouts, checksum errors, or ID errors in window |

"Missing reply" only means no valid reply packet was received for that ID within the test window; it does not prove physical packet loss on the wire. Changing read order does not alter physical wiring.

In earlier individual tests connected via the foot bus, ID 23 scored 18/20 while the other 13 scored 20/20. Because timestamps, pose, timeouts, and conditions differed between the two runs, this small sample cannot prove which side is faulty or establish quantitatively that head-side wiring is more reliable.

An independent agent reproduced the issue with a protocol byte stream: dropping a single packet for ID 23 caused the old `sync_read` implementation to report failures for ID 23 and all 10 subsequent servos. It was calling `_read_status(expected_id)` sequentially and discarding valid packets from subsequent IDs as ID mismatches. Version 0.15.3 buckets replies by each packet's actual ID and leaves `None` only for missing IDs without masking drops via retries, while single-servo reads still enforce exact ID checks. On receive timeout, the batch ends early instead of waiting repeatedly per servo.

Verification: new protocol regression test failed before fix and passed after; 38 related tests and simulation self-tests passed; byte-stream replay of 4 real fault transactions reported only the genuinely missing IDs. Independent review passed. Existing simulation tests emit an unclosed-temp-file `ResourceWarning`, which does not affect test results. The implementation still caps reads at the requested frame count and does not attempt full recovery from arbitrary noise, duplicate packets, or unsolicited IDs.

Board `/home/duck/servo-web` was updated to 0.15.3 and `microduck-servo-web` restored, detecting 14 servos on startup scan. The previous 3 runtime files were backed up under `/home/duck/servo-web-backups/` on the board. The service remains manually started; test logs do not represent the published repository or image.

## Schematic, PCB, and Datasheet Cross-Check

Based on the official HAT schematic pages 4/6, actual PCB pad nets, production BOM, and the HD-1910-C001 datasheet (2026-09-07 A/0):

- The two 3-pin connectors J13/J14 are wired completely in parallel, sharing one TTL transceiver circuit: pin 1 GND, pin 2 +BATT, pin 3 DATA. There are no separate drivers for left/right limbs.
- U7 is SN74LVC1G126 and U6 is SN74LVC1G125, both powered at 3.3 V; Q1 is MMBT3906, with R27 (10k) and R28 (20k) driving automatic direction control.
- In steady state, TX low turns on Q1, pulls DIR high, and enables U7 to drive the bus low; TX high pulls DIR low, puts U7 into high-Z, and lets R32 (10k) plus any external pull-ups pull the bus high. Switching transients and Q1 turn-off delay have not been measured; stop-bit truncation cannot be concluded from the schematic alone.
- The DATA path is transceiver node -> R33 (150 ohm) -> D4 clamp node -> TH1 -> J13.3/J14.3. TH1's BOM part is Murata PRG18BB101MB1RB, nominal 100-ohm thermistor; actual resistance varies with conditions and must not be treated as a fixed resistor. **TH1 is not in the +BATT power path** -- contradicting earlier inaccurate notes.
- The HD-1910 datasheet specifies operating voltage 4-8.4 V, default baud 1 Mbps (~1 us/bit), logic high 2-5 V, logic low 0-0.45 V. Nominal 3.3 V high level matches the spec, which does not guarantee waveform integrity at the end of a harness.
- The schematic's `3A max` annotation sits next to the 4-pin J11 connector and is not evidence of constant-current or fuse protection on the 3-pin servo power rails.

An independent agent re-parsed the PCB pin nets against the schematic and confirmed this topology. Edges, ringing, ground offset, and supply transients have not yet been measured on a scope, so **one cannot conclude that a HAT IC is damaged, pull-up resistance is wrong, a servo is bad, or ferrite beads are needed**.

## Next Step: Change One Variable at a Time

Follow-up progress is recorded in [3000-Round Hold-Pose Status Readback Summary](HOLD_POSE_50HZ_STATE-20260928.md): the web console was updated to 0.15.4 targeting 50 Hz, with 0 missed replies across 14 servos over a ~64 s window (~46.87 Hz actual). The single-variable test plan drafted at the time is kept below (which does not imply every step remains unexecuted, nor does that 64 s window prove any single wiring change was the root fix):

1. Power down cleanly and cut power; keeping the reliable +/- power leads unchanged, add one short GND wire routed tightly alongside DATA from HAT GND to servo GND. Retest with the same IDs, 1 Mbps, 10 Hz, 200 rounds and a longer window. This thin ground reference wire does not replace the high-current servo negative power lead.
2. If drops persist, isolate the Feetech debug board's DATA line while keeping its verified power and ground; use the HAT as the sole bus interface and repeat the same statistics. Even with USB unplugged, the debug board may load the bus via its transceiver, pull-up, or protection network, though bus contention is not yet proven.
3. If drops still persist, test with a short known-good cable or disconnect power and test the same servo chain solely via a Feetech USB adapter to compare against the HAT. Disconnect DATA from the unused controller when switching so two topologies are not mixed.
4. With an oscilloscope, probe DATA vs local GND at the HAT connector and at ID 33, plus ground offset between ends, servo VCC, TX, and DIR switching. Check whether logic low falls within spec, whether logic high crosses 2 V promptly, rise time, ringing, and request-end / reply-start turn-around timing. Readback voltages of 7.4-7.5 V do not rule out brief supply droops.

Pin numbering conventions differ between the HAT and Feetech servo datasheets; always verify **DATA / VCC / GND function and physical plug orientation**, never copy pin numbers blindly.

Ferrite beads are only useful as a comparison test after observing high-frequency common-mode noise; they cannot substitute for a ground reference or fix software mismatches, driver contention, slow rise times, or voltage droop. If tested later, prefer clipping a ferrite core around the entire cable bundle rather than adding series inductive impedance on DATA alone without measurements. Modifying R32, shorting TH1, or adding termination resistors is not recommended yet, as these alter current, edges, and protection behavior.

## Sources and Raw Records

- [Official HAT project](https://github.com/pollen-robotics/elec_RPI_Robot_HAT), checked against local `dynamixel.kicad_sch`, `elec_RPI_Robot_HAT.kicad_pcb`, and production PDF page 4 (marked Rev B1, 2026-05-06).
- [HD-1910-C001 Datasheet](../FeeTech_HD1910M_Servo/HD-1910-C001%E4%B8%B2%E5%9E%8B%E8%A7%84%E6%A0%BC%E4%B9%A620260907.pdf), PDF pages 3, 4, 8.
- [TI SN74LVC1G126](https://www.ti.com/lit/ds/symlink/sn74lvc1g126.pdf), [TI SN74LVC1G125](https://www.ti.com/lit/ds/symlink/sn74lvc1g125.pdf): enable polarity, tri-state, and logic levels.
- Private logs on debugging PC under `Radxa-Zero3W/<debug-logs>/` (not uploaded publicly): `HAT-head-readonly-compare-20260928.json`, `HAT-head-actual-reply-order-20260928.json`, `HAT-head-fixed-web-200frames-20260928.json`, `sync-read-fix-deploy-20260928.json`.
