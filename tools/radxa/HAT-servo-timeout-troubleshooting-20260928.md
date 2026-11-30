# Occasional timeout of HAT servo: head access control and circuit check

The date is based on the debugging computer. The motherboard log clock is not used as an absolute time basis on site.

## Confirmed on-site connection

User Confirmation: Adjustable Power Supply**The same pair of positive and negative output terminals**Divided into two channels, one channel directly supplies the HAT, and the other channel supplies power to the servo through the Feetech debugging board; the USB of the debugging board is not connected to the computer. HAT to No. 33 (tilt head left and right / head_roll) currently only accepts DATA. Mouth ID 29 will not participate in the test at the request of the user.

The two power supply negative lines have provided a common reference ground and cannot be called "completely non-common ground". However, the signal returns around the negative power line and the debugging board, and the local ground offset, loop area and common impedance still need to be compared. Just because the USB of the debugging board is not plugged in does not mean that its DATA circuit is necessarily disconnected or has high impedance; the model of the debugging board, internal power supply and whether DATA is connected have yet to be verified.

## Software misjudgment and actual measurement

After restarting, the web service was originally inactive. After confirming that the serial port is not occupied, the independent test only sends PING / READ / SYNC_READ. No writing parameters, opening torque or motion commands are sent. Web services were subsequently restored; motion commands were still not sent.

| Head access test | Result |
|---|---|
| Read one by one, 20 times each | No. 33 19/20, the remaining 13 20/20 each |
| Old program reads 200 rounds synchronously, 10Hz | The application reported 43 servo read failures; 6 underlying parsing timeouts, and 37 complete and correctly verified return packets were rejected because they did not match the sequence expected ID. |
| The original return packet is saved according to the actual ID, and the normal sequence is 200 rounds. | No. 31 is missing once, the rest are 200/200 each |
| The original return packet is saved according to the actual ID, in reverse order for 200 rounds | No. 33 missing 3 times, the rest are 200/200 each |
| Repaired web page 0.15.3, 200 frames, about 20 seconds | 14 pcs 200/200 each, no timeout, verification error or ID error within the window |

"Lack of response" only means that no valid reply packet with this ID was obtained within the test window, which does not mean that the physical cable frame has been lost. Changing the read order does not change the physical wiring.

In previous foot-to-foot testing, No. 23 was 18/20, and the rest were 20/20. However, the time, posture, timeout settings, etc. of the two tests are not exactly the same. It cannot be determined by a small sample "which side is connected and which side must be broken" or quantitatively declare that the head connection is more reliable.

Recurrence of independent agent using protocol byte stream: only one packet of 23 is omitted, but the old synchronous read implementation reports that 23 and subsequent 10 packets failed together. The reason is that calling `_read_status(expected_id)`, when the subsequent valid packet is actually received, it will be discarded due to ID mismatch. 0.15.3 Instead, archive the response packet by its own ID, and only keep None for those that are actually missing; do not rely on retries to cover up missed reads, and still strictly check the ID for single reads. The group will be terminated when receiving timeout is encountered to avoid repeated waiting one by one.

Verification: The new protocol regression test failed first, was repaired and then passed; 38 related tests and simulated self-test passed; the byte stream playback of the 4 actual abnormal transactions only reported the real missing ID. Passed independent review. The existing simulation test has a ResourceWarning that does not close the temporary read file, which does not affect the results of this round of testing. The implementation is still limited to a maximum read request number of frames and does not implement full recovery of any noise, duplicate packets, or non-requested IDs.

Motherboard `/home/duck/servo-web` Updated to 0.15.3 and reverted `microduck-servo-web`, start scanning and identifying 14 pieces. The old three running files are saved on the motherboard `/home/duck/servo-web-backups/` Download the backup directory. The service is still started manually, and the test record does not mean that the repository or image has been released.

## Cross-check schematic, PCB and specifications

Based on official HAT schematic page 4/6, actual PCB pad network, production BOM, and HD-1910-C001 spec sheet 2026-09-07 A/0:

- The two three-pin ports J13/J14 are completely connected in parallel and share a set of TTL transceiver circuits: pin1 GND, pin2 +BATT, and pin3 DATA. There are no separate drives for left and right limbs.
- U7 is SN74LVC1G126, U6 is SN74LVC1G125, both powered by 3.3V; Q1 is MMBT3906, R27 10k, R28 20k participate in automatic direction control.
- In steady state, TX low turns on Q1, DIR is high, U7 is enabled and driven low; when TX is high, DIR is pulled low, U7 outputs high impedance, and the bus is restored to high level by R32 10k and possible pull-ups of external devices. Switching transients and Q1 delays are not measured; stop bit truncation cannot be asserted from the drawing alone.
- The DATA path is the transceiver node → R33 150Ω → D4 clamp node → TH1 → J13.3/J14.3. The BOM model of TH1 is Murata PRG18BB101MB1RB, with a nominal 100Ω thermistor; the actual resistance changes with conditions and cannot be regarded as a constant resistance.**TH1 is not on the +BATT power path**, the old documentation's statement to the contrary has been corrected.
- The HD-1910 specification sheet lists an operating voltage of 4–8.4V, a default baud rate of 1Mbps (approximately 1µs per bit), a high signal level of 2–5V, and a low level of 0–0.45V. The nominal 3.3V high-level matching cannot guarantee that the endpoint waveform is qualified when equipped with a wiring harness.
- Schematic `3A max` A side note is located on the four-pin J11. It or TH1 cannot be taken as evidence that the three-pin servo power supply has constant current/fuse protection.

The independent agent analyzes the PCB pin network again and checks the original image to confirm the above topology. No edges, ringing, ground excursions or supply transients have been measured,**It cannot be determined that the HAT chip is damaged, the pull-up resistance value is inappropriate, a certain servo is broken, or a magnetic ring is required.**.

## Next item: Change only one condition at a time

See you in the future.[3000 rounds of hold posture status readback summary](50Hz-pose-hold-status-20260928.md): The debugging platform has been updated to 0.15.4, target 50 Hz, 14 pixels responded flawlessly within a window of about 64 seconds, actual about 46.87 Hz. The following is the single-variable troubleshooting plan drawn up at that time, which does not mean that each item has not been carried out so far; this window has not independently proved that a certain wiring adjustment is the cause of the repair.

1. Shut down normally and cut off the power supply. On the premise of maintaining the existing reliable power supply positive and negative lines, add a short GND, follow the same path as DATA, and connect it from HAT GND to servo GND. Just add this local reference/return path and retest with the same ID, 1Mbps, 10Hz, 200 rounds and longer window. The newly added thin ground wire cannot replace the high current power supply negative wire of the servo.
2. If the reading is still missed, isolate the DATA of the Feetech debugging board separately, and only retain its confirmed power supply and ground; HAT is the only communication interface, and the same statistics will be used for retesting. Even if USB is not plugged in, the debug board may still change the bus loading through transceivers, pull-ups, or guard structures, but there is currently no evidence of contention.
3. If it still exists, use a short known good cable for comparison, or use a Feetech adapter to connect the same set of servos separately after powering off and reconnecting, and compare the adapter with the HAT. Disconnect the DATA of the other end when switching the control end to avoid mixing the two topologies into one result.
4. When you have an oscilloscope, measure the DATA on the HAT connector side to the local GND, the DATA on the 33rd side to the local GND, and observe the ground offset at both ends, and the switching of the servo VCC, TX and DIR. Focus on whether the low level falls within the specification range, whether the high level crosses 2V in time, rise time, ringing, and request end/response start. The 7.4–7.5V read back does not exclude very short power drops.

HAT and Feetech servo specifications have different interface pin number markings. They should be **DATA / VCC / GND function and actual connector direction**Check, the needle number cannot be copied directly.

Magnetic rings are only suitable as a control measure after high-frequency common-mode interference is discovered, and cannot be used as a substitute reference, nor can they repair software mismatches, driver contention, slow rising edges, or supply voltage drops. If the magnetic ring is tested later, give priority to evaluating the entire bundle of wires passing through the clip magnetic ring together; do not just add magnetic series impedance to DATA without measurement. It is not recommended to change R32, short-circuit TH1 or add terminal resistance: these will change the current, edge or protection conditions.

## Sources and original records

- [Official HAT project](https://github.com/pollen-robotics/elec_RPI_Robot_HAT), check local `dynamixel.kicad_sch`, `elec_RPI_Robot_HAT.kicad_pcb` and production PDF page 4, drawing annotation Rev B1, 2026-05-06.
- [HD-1910-C001 Specification](../FeeTech_HD1910M_Servo/HD-1910-C001-serial-specification-20260907.pdf), PDF pages 3, 4, 8.
- [TI SN74LVC1G126](https://www.ti.com/lit/ds/symlink/sn74lvc1g126.pdf), [TI SN74LVC1G125](https://www.ti.com/lit/ds/symlink/sn74lvc1g125.pdf): Enable polarity, tri-state and logic level.
- Debugging computer private record directory `Radxa-Zero3W/debug log/`: `HAT Header access read-only comparison-20260928.json`, `HAT The actual packet return sequence of the header-20260928.json`, `HAT Web page after head repair 200 Frame-20260928.json`, `Synchronous read repair deployment-20260928.json`. The record was not uploaded as a public attachment.
