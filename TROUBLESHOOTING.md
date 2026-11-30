# Trampling on pit records

The pitfalls I really stepped on during the reproduction process.**Three sentences for each item: phenomenon, cause, what to do**. Divide it into stages and scan it before getting started.

The analysis and evidence are in other documents, only the conclusion is recorded here. If new pitfalls are added to the corresponding stage, write more straightforwardly.

> Mechanical process in [Build log](BUILD-LOG.md), electrical and software processes in [Debug log](DEBUG-LOG.md). Recent additions: 2026-10-20~21, real machine acceptance of replica image: the fork calibration mode always reports "Starting" and Clash is turned on `.local` It cannot be opened, the mirror SSH host key is not generated, all points can be skipped to enter the sports mode, the calibration mode cannot stand up (hold-home is added), the hotspot comes out slowly, two GitHub release and homepage cards have been added to the tool; on the night of 2026-10-15, the root cause of "falling after taking two or three steps" is BNO085 My posture jumps randomly, use gyro integration to fix it; for troubleshooting, you must first check whether the data is correct; the ruler for judging jumps must be aligned with the delay; the steering is weak (not solved yet); restart the whole machine and G50 pairing to fix one each; on the night of 2026-10-14, kissqy V167 changed to write D=0 and torque 1000 on the upper force (using IMU Do not upgrade the module directly); 2026-10-14 During the day, the servo parameters are written in RAM (remaining after restarting robotd when applying force), the left and right sides of the feet are not coplanar and the two hips roll outwards (presumably pressed by the weight), the servo of the mouth is hot, the new version of "Repair Handle Connection" only recognizes the best chick, don't click "Install/Upgrade Firmware", the sole is TPU 95A On the hard side, the simulation comparison first aligns the scaling filter weight; from the night of 2026-10-13 to 10-14, the servo D makes walking tremble, V164 does not write D and torque limits, the whole machine loses power when walking because of the power supply, the new card G50 Pro is disconnected when paired, the controller needs to be reconfigured when changing cards, the fixed IP is occupied, the Armbian log disappears when the power is lost, and the scaling filter of the joint model is not there robotd.toml, calculate the ground carefully before adjusting; 2026-10-13, the kissqy installation package uses `packaging/padd.service`, cross-compile padd requires arm64 libudev, official and kissqy interface version numbers, respectively, Feetech AMP2.0 board terminal socket model; on the night of 2026-10-12, the IMU was installed skewed by 8.5°, which was the root cause of the model rushing as soon as it was taken over (with zero point calibration method), the reason for the fourth layer of the web controller, SSH welcome script, ToF reconnection, Bluetooth controller pairing, IMU Poor wire contact, knee collapse, mobile power supply returned to 5 V, TPU sole; 2026-10-12 afternoon, dismantling kissqy one-click image R1 (V1.12 cannot be started, only recognizes the bus IMU small board, pre-installed prototype calibration), changing armbianEnv under Renesas guidance does not take effect, HAT J5 is connected to the address of the IMU module, and Python changes files under Windows CRLF; 2026-10-12, replaced by kissqy complete set (official install.sh fixed 0.15.1, card audio settings when the sound card is not enabled, R17 prototype calibration, mediad/tofd to heat the motherboard, opening holes and air ducts, installing R17 will unload the force, stand in the IMU direction before testing, HOME is rejected after applying force in other programs,`service.sh init` Cannot send HOME, overheating causes the web page joystick to malfunction); 2026-10-11, kissqy walking model is put on the computer (the gait cannot be measured by the hand rest, low voltage protection and whole body unloading, power supply margin, soft start, motherboard overheating and frequency reduction, Clash TUN blocks the motherboard, and crashes after booting); 2026-09-28, HAT power supply, USB Port, camera cable and official image comparison.

---

## Shopping

**Don’t buy the NP-F970 battery, buy the NP-F550**
The name of the upstream grid file is `np_f970.stl`, but it measures 39 × 21 × 71 mm, which is the size of the F550. The real F970 is about 60 mm thick,**Can’t fit in**, and 300 g will eat up a third of the overall budget.
→ Buy NP-F550 (2S, 6.6–8.4 V). See details [BOM](BOM.md).

**The wire of Feetech HD-1910 is 2.0 mm, but the port of Feetech debugging board is not - flying cable is required to match the ID.**
HD-1910 original cable is AMP2.0-3P (2.0 mm pitch). The TTL port of the FE-URT-2 debugging board is larger than this.**Unable to plug in**, the board does not provide a port for 2.0.
→ If you need to get an ID on the same day,**Cut a servo cable**(15 wires sacrificed), three bare wires are connected like this:

```
Servo cable                  FE-URT-2
feet 1  Signal    →   S    Solder to the white hole on the back of the board S On the solder joint of the foot (temporarily, it can also be tinned and inserted directly S hole)
feet 2  Vcc       →   V1   Blue terminal block
feet 3  GND       →   G    Blue terminal block
```

**The middle one must be V**(Feetech and Dynamixel are consistent on this point), if S and G are connected in reverse, they will not burn, but they will not connect. Just swap them.
**V will burn if it is connected incorrectly.** Equipped with ID no-load, USB 5 V is enough (HD-1910 works from 4 V) - First use a multimeter to measure whether the blue terminal G–V1 has 5 V. If not, flip the switch.
→ The official method is to buy "PH2.0 3P terminal wire" + a few terminal wires of the same specifications as the board, and butt-weld them into an adapter wire. Check the servo packaging box before buying, sometimes it comes with one.
→ This is worth telling Feetech directly: whether the official version comes with an adapter cable.

**Freeter sequence is completely opposite to Dynamixel**
Feetech HD-1910:`1=Signal 2=Vcc 3=GND`.Dynamixel XL330: `1=GND 2=Vcc 3=Signal`.
→ Fortunately, the two spacings are different (2.0 vs 2.5 mm) and they cannot be inserted into each other. There is only one possibility left: "I pressed the line backwards when I pressed it" - use a multimeter to click again after pressing.

**Don’t use HL-2915 as a reference**
Fit HL-2915-C002 is a 9–14 V servo, 2S battery (up to 8.4 V)**Can't carry it**, and its sequence is opposite to HD-1910.
→ This program only recognizes HD-1910-C001.

**The battery is fully charged 8.4 V which is exactly equal to the upper voltage limit of HD-1910**
HD-1910 operating range 4–8.4 V. NP-F550 fully charged 8.4 V,**Zero margin**. The load voltage drops to 6.6–8.2 V before returning to the safe zone.
→ Do not stall the test directly after it is fully charged. For long-term storage, store at 3.8 V/cell. Turn on the overvoltage protection of the servo before installing the machine.

**Radxa Zero 3W low-end version is a bare board**
2 GB no eMMC version**No pin header soldered, no storage**, can only be booted from microSD.
→ Buy yourself 2×20 pin headers (2.54 mm, vertical, buy colored ones with good number of pins) and**High durability** microSD (SanDisk High Endurance / Hikvision PLUS, 32 or 64 GB, buy two for backup).

**Do not connect external power supply to the V1 terminal of URT-2**
The dial on the board is TTL level selection (3.3 / 5 V),**No**Power supply switching. When the USB is plugged into V1, there is 5 V. It is not clear how it is connected to the USB. It may be a direct connection. Sending 7.4 V into V1 risks back-feeding into the computer or Radxa.
→ The external power supply directly supplies the V and G of the servo. The G of URT-2 is connected to the negative pole and the common ground, and V1 is left empty. URT-2 only handles signals.

**The factory ID of Feetech servo is all 1**
15 were connected together, all responded, and it was impossible to tell who was who.
→ **When setting the ID, only pick up one piece at a time.** After changing the label (write joint name + ID), unplug it and replace it with another one. Step and ID table view [Debugging record · Servo configuration](DEBUG-LOG.md#servo-configuration--step-by-step-after-receiving-the-goods).

---

**ToF module: The L8CX board cannot be installed into the face case, and the L7CX firmware does not recognize it.**
Phenomenon: I bought VL53L8CX first, which is a common board in China. **33.4 × 10.2 mm**, face shell (`face_part`) can’t fit;
To save time, I bought L7CX (26 mm) instead, but when the firmware started, it reported an error and exited. Both were bought for free.
Reason: L7CX has a 90° wide field of view**Another chip**, the revision ID does not match. official `tof` The firmware only recognizes `0x02`(L5CX)
and `0x0C`(L8CX) two, others will be reported directly `neither a VL53L5CX nor a VL53L8CX` Then exit -
Only these two ULD drivers are programmed in the firmware, which cannot be bypassed by changing the ID.
→ Buy **VL53L5CX (VL53L5X V2 module)**: Firmware recognition,**The hole spacing is 20 mm, which exactly matches the printed part.**(Same as the measured hole position of the printed part is 20 mm,
The L8CX board is 28 mm and cannot be installed at all), and the board is also the smallest (**15.8 × 10 mm** Board / 24.7 mm including mounting ears),
Still 25 yuan cheaper.**The order of selection is to first check whether the chip firmware recognizes it (there are only two L5CX / L8CX), and then check whether the board can be inserted into it.**——
On the other hand, choosing the size first is the result this time. There is nothing wrong with the L8CX chip itself, but the board is too long;
If you can find a short-plate L8CX, it can also be used. The hole distance and lens position are based on the actual quantity.
See the comparison of the three plate sizes[Electronic control purchase list](docs/electronics-shopping-list.md#4-tof-ranging--vl53l5cx-or-vl53l8cx-88-multi-zone).

## Drawing board/making board

**Create a single page "replacement" without writing back project**
Click "Replace" on the order page to change the material number, which will only take effect for that order. The components in the EasyEDA project are still old material numbers.**The BOM will change back next time.**, report "private library 0" again.
→ Replace the component in the EasyEDA project (delete the same coordinates for replay), do not just replace it on the order page.

**Active crystal oscillator and passive crystal, 3225 has four legs that are exactly the same**
Pins 2 and 4 of the passive crystal are covered by the same piece of metal and short-circuited internally. On this board, X1 is drawn as active (2=GND, 4=VDD), and pasted on the passive**3.3 V is short-circuited to ground as soon as power is turned on.**. When Lichuang searched "3225", most of them were passive.`C13738`(Basic library is free of material replacement fees) It is easiest to click on the wrong one easily.
→ Only recognize those with the label "Active Crystal Oscillator/OSC". For this board `C5917307`.

**Starcom time frequency C387369 Lichuang patch preparation library is not available**
When placing the order, it was classified as "components using private inventory", private library 0.
→ Change `C5917307`(Ya Jingxin, 5 mA, same package).

**After adding the device, all Gerber/BOM/coordinates must be redirected**
After changing the schematic (such as adding J4/J5), all three files have changed. Use an old Gerber board and there are no holes for the two seats on the board.
→ Export the complete set after each modification, with a timestamp in the file name, and identify the latest one.

**The PH2.0 socket selected for J4/J5 has the correct spacing, but the shell does not match the plug of the Feetech cable and cannot be inserted.**
The cable of Feetech HD-1910 is an AMP2.0-3P plug, and the pitch of 2.0 mm is correct, but the shape of the plug is different from the socket shell of JST PH (`B3B-PH-K-S`) Not right. During the review, someone reminded me that "the board-end seat has not been physically verified." Sure enough, it was true.
→ First board: Cut off the shell of the seat, leaving only the needle, which can be inserted and used. v2: Use the actual Feetech cable to match the socket (ask Feetech for the board-end socket model, or buy several 2.0 mm 3P sockets to try out).**Insert it once before throwing it into the board.**.
→ Supplement (2026-10-13): Feetech specifications only write about the wire end `AMP2.0-3P`, the plate end model has not been disclosed, and the verified horizontal material number has not been found online; other replica projects are directly written as "PH2.0", which has also not been tested. But on the Feetech size chart**There are two seats of the same style at the bottom of the servo body.**, indicating that Feetech is using the matching plate end seat himself - the fastest way is to directly ask Feetech for the model number, whether it can be purchased separately, and whether there is a horizontal type.

**Chinese characters in GitHub Release attachment names will be cleared.**
Upload `SolidWorks Drawings.zip`, saved `SolidWorks.zip`. The download link written in the README does not match.
→ Release attachments use English names directly.

---

## Flying line (when not using HAT)

> Complete connection is in [No HAT](docs/hatless-build.md), only those that can bite are listed here.

**The logic power supply of the adapter board can only be 3.3 V**
There is a VCC on the MCU side of the half-duplex adapter board. If it is 5 V, its TX will use 5 V level to enter the RX pin of the main control 3.3 V.
→ Taken from 40-pin pin 1 (3.3 V). ToF taken from pin 17, two no grabs.

**5 V sinking into pin 40 is unprotected**
Feeding 5 V from pin 2/4 bypasses the board's own USB input protection.**If the connection is reversed, the board will be burned on the spot.**
→ Before plugging in, measure the polarity and voltage of the output of the buck module.

**Do not use Dupont wire for the main body of the servo.**
The peak of 15 amps is several amps, and the Dupont wire 24–28 AWG can only carry about 1 A, and it will get hot or even melt.
→ 18–20 AWG silicone wire for backbone.

**Fuses and switches must be connected from the battery to the servo.**
A short circuit in a lithium battery will cause it to burst into flames. There is a thermal + "3A max" mark on the official HAT path, and there is nothing if the flying lead solution is bare.
→ String 5 A fuse + power switch.

**No shutdown detection signal**
The LM5050-1 on the HAT gives a shutdown signal to the main control, but the flying line solution does not. Every time there is a power outage, it is forced out.**The most damaging microSD**.
→ first `make shutdown` Or use the controller shutdown gesture, wait until the system is completely shut down and then power off.


---

## Servo/Calibration

**Feetech FD debugging software: install the driver first, use the latest version, and select 1 Mbps for the baud rate**
Three consecutive phenomena: after plugging in URT-2, not a single servo can be scanned; after installing the driver, it can be connected, but the servo model read out is `unknown`; Or it can be connected but cannot be scanned out.
Reasons: ① The URT-2 USB to serial port chip needs to be installed with a driver. If there is no COM port in the device manager, it means it is not installed; ② The FD version is old and there is no customized model like HD-1910 in the model table. If it is not recognized, it will display unknown.**But register reading and writing are completely normal**; ③ The factory baud rate of HD-1910 is 1 Mbps (register 6 = 0). If the baud rate in FD is not 1000000, it will not be scanned.
→ Sequence: Install the driver → Confirm in the device manager that there is a COM port → Select 1000000 for the baud rate in FD → Use[Feetech official website](http://doc.feetech.cn/)Latest version of FD. If the model shows unknown, don’t worry. Don’t think that the servo is broken.

**The position counting direction of HD-1910 is opposite to that of the official XL330, 15 are all reversed**
Phenomenon: When dragging the slider, the 3D model moves in the opposite direction to the actual movement; according to the official stance, the legs bend in the opposite direction.
Reason: The direction of reading increase of HD-1910 is opposite to that of XL330, and the mechanical installation method is copied from the official one, so each joint is reversed as a whole - it is reversed as a whole, not a few individual ones.
→ Take −1 from all 15 directions:[`tools/servo-web/directions.json`](tools/servo-web/directions.json), robotd is `[bus.feetech] directions`. The ± button next to each one on the web page has been checked one by one.

**HD-1910 does not recognize the neutral calibration of "Torque switch writes 128"**
Phenomenon: The memory table clearly says "Write 128: any current position is corrected to 2048", and the servo returns "success" according to the instructions, but the offset register (31) has not changed. If the code then writes the target position as 2048, the joint will be pulled back to the old zero position. 2026-09-20 Actual test: 15 pieces on 4 wheels, the same when unlocked and torque is off.
Reason: Firmware 3.46 does not support this. The support table of protocol manual 4.9 says: SMS ≤2.54 and STS ≥3.10 support writing 128,**HLS ≥3.43 not supported**, only supports 0x0B - HD-1910 behaves in line with HLS.
→ use **0x0B position calibration command**(without parameters = calibrate to 2048, with parameters = calibrate to specified reading). After calibration, be sure to read back the position and offset to confirm. Don't believe the "success" in the response: many operations that are not supported by Feetech will still be successful.

**Do not turn off torque etc. during calibration**
Phenomenon: After turning off the torque, wait for tens of milliseconds before reading the position. The neck (30) reading is off by 80 steps (7°), and the calibrated zero position is skewed.
Reason: The joint is pressed down by gravity as soon as the torque is turned off. The longer you wait, the more it will fall.
→ Do not sleep between turning off the torque and completing the calibration. A few milliseconds are enough; write the target position as a new reading immediately after calibration and then turn on the torque.


**The D (differential, damping) of the servo is related to trembling when walking.**
Phenomenon: 2026-10-13 R17 defaults to P5/D20. When walking, half of the body shaking is tremor above 4 Hz (51%), and the pace is chaotic. The new card V164 uses factory D=40.
Reason: BAM servo model for training (the parameters are the 1910 M6 disclosed by Lu Wu,`kp_fw=5` That is, firmware P=5) does not have hardware D, but the real machine has D. After D is changed to 0 (at the same time, the torque is 1000→850), the chattering drops to 4~8%. Why does D cause tremor? "Damping eats up the corrective action" is just a hypothesis, and the following data has not confirmed it.
→ Set D to 0 first to remove dithering. However, when D=0, the knee cannot be straightened even more when the backrest is supported, and the body nods forward and backward, and the left toe points down (not when D=20). The middle value of D=5~10 is worth trying. When D=0, the larger P is, the more shaking it is: P5 shakes 56°/s, P4 shakes 44°/s, and P3 shakes 30°/s (simulation 31°/s). We now use P3/D0/Torque 700, at the expense of lower foot lift. Data see [10-13 Night flight record §5](docs/HD1910-20261013-night-power-loss-servo-D-and-foot-drag.md#5-trembling-when-walking-related-to-the-d-of-the-servo).

**kissqy V164 (one-click mirroring) does not write D and torque limits. It is useless even if the P/D/torque box in the central control is changed.**
Phenomenon: P, D, and torque limits are changed in the "Advanced Parameters" of the new card's central control, but the servo register does not change after applying force.
Reason: V164 only writes the P agreed in the model package (5, kissqy calls it "deployment contract"). No. 51 D and No. 48 torque limits are left at the factory values of the servo (D=40, 1000). This is his intentional design (his design document says "retain the current value of the device"); the "test parameters" path in R17 has been deleted. HD-1910 factory EEPROM is P32/D40/I0.
→ If you want to adjust, use R17; or write the servo RAM after robotd is stopped and 15 units are unloaded (restored after power outage, right "restart servo" on the controller's cross key will also restore); or change D in the EEPROM to 0 (change it once; only valid for V164 that does not write D, R17 will write its own D when applying force, and must match the kd in the test parameters). Check the original value in the upper servo `robot.busStatus` → `native.hd1910.registers_before_arm`.
**Supplement (10-14)**: There are no P/D/Torque boxes in the central control 1.0.164 of the V164 (the old central control 1.0.146 of the R17 that has these three boxes does not take effect even if the old central control is connected to the V164 board). We have released these aspects of V164 locally (not on the computer, not public), see [10-14 Day Record §8](docs/HD1910-20261014-daytime-simulation-diagnosis-and-relaxed-parameters.md#8-new-version-v164-releases-p--d--torque-limit-and-head-and-leg-filtering-local-not-on-the-machine).
**Supplementary (10-14 nights)**：kissqy released V167/control.43 (central control 1.0.167) on 10-14. The description is to "fix the jitter of the duck body": every time HOME is applied, write D in the RAM of the 15 servos as 0, write the torque limit as 1000, and still use P in the model. 5; these two values are fixed and cannot be adjusted in the central control; when unloading, only P is restored, and D remains at 0 until the servo is powered off. This is consistent with our conclusion from 10 to 13 nights (on the same desktop, tremor accounted for 51% at D20 and 4 to 8% after D0). Note: For ducks that use IMU modules (BNO085, etc.), do not directly click "Install/Upgrade Firmware" in his central control: his installation package comes with his own robotd, which does not recognize the IMU module. After the upgrade, he cannot read the IMU and cannot power on (see "Software" "Install your own modified robotd, do not click "Install/Upgrade Firmware" in kissqy central control").

**The P/D/torque limit of the servo is written in the RAM: each time the force is written, the force is restored, and the power is turned off to return to the factory value.**
Phenomenon: 2026-10-14 User asked: Is the P / D / torque set in the central control always valid, or does it need to be rewritten every time? After the servo is powered off once, or after pressing the right key on the handle (to restart the servo), the factory value D40 / 1000 is seen when reading the register.
Reason: R17 and the adjustable version we made on V164 write the torque limit, P, and D into the servo every time HOME is applied. **RAM**(Register No. 48~51), write down the original value before writing, and write it back when unloading; the original version of V164 only writes P (No. 50) to RAM. The EEPROM doesn't move. As soon as the servo is powered off, the RAM is reloaded from the EEPROM (HD-1910 factory P32/D40/I0, torque limit 1000). The set value is stored in a file on the board (`/etc/robot/feetech-ft5/servo-test-parameters.json`), it will be automatically written again next time, so setting it once will always be effective, and there is no need to reset it every time.
→ Confirm to take effect `robot.busStatus` → `native.hd1910.servo_parameters`(value loaded by robotd) and `temporary_gains_applied: true`(written and read back for verification);`registers_before_arm` It is the original value read before applying force, not the value set in. There is a pit:**robotd was restarted when working on it**(Crash, manual restart, and hard installation of the program), the original value recorded is lost. V164 and the adjustable version of robotd first unload all servos as soon as they are started (the duck is paralyzed on the spot, hold it up), and record the remaining test values ​​in the servos as the original values ​​the next time HOME is started; R17 does not unload the servos when starting, and only checks whether the values ​​are consistent with the file (reject HOME if they are inconsistent, see "Use another program to apply force before switching to kissqy" below). Both will keep the test value in RAM. Continuing to use this set of parameters has no effect; but after switching back to the original behavior of writing only P (delete the parameter file, or "restore default" in the central control), D and torque will stop at the test value. At this time, power off the servo. See details [10-14 Day Record §8.3, §8.4](docs/HD1910-20261014-daytime-simulation-diagnosis-and-relaxed-parameters.md#83-how-do-the-servo-parameters-take-effect-write-to-ram-not-to-eeprom).

**When standing on HOME, the left and right directions of the two feet are not coplanar: the two hips roll outward and are different every time (presumably they are pressed by the weight)**
Phenomenon: When performing forward kinematics based on the servo readings, when standing HOME (or stopping after walking), the two soles of the feet are not on the same plane in the left and right directions. 2026-10-14 After counting all 14 segments, the difference relative to HOME is 0.6°~13°, and each segment is different. At first, I suspected that the hip roll was out of position.
Reason: Remove to each joint ([`tools/gait-analysis/home_roll.py`](tools/gait-analysis/home_roll.py)), the difference is all due to the fact that the left and right hip rolls do not follow the HOME target. The directions are left + and right − (legs split outward) every time, and the size is different every time (0.2°~6.9°). According to the simulation geometry, the force of the foot support on the ground falls about 23 mm outside the hip roll axis, which just pushes the leg outward, as if it is pressed by the body weight (speculation; the relationship between the deviation and P cannot be seen in the data). The strategies in the simulation also have errors in the same direction when standing (left +1.6°, right −1.8°), and most real machines have the same magnitude.
→ The part that changes every time is not the zero position, so don’t change the zero position for it. But you need to know: this method compares "reading − target", and the two are the same zero point.**The zero position itself is not offset, it cannot be seen.**. When the simulation model is standing on HOME, the outer sides of the two scripts are originally about 2.3 mm lower. If you split it a little outward, it will become flat. If you split it too much, the inner side will be lower. Which side of the real duck is tilted? When standing on HOME, see the light from the front against the table. The actual object shall prevail. In the morning of 10-14, we said orally that "the outer edge is raised", and paragraph 12 of paragraph 14 happened to say the opposite. This paragraph shall prevail. See details [10-14 Day Record §7](docs/HD1910-20261014-daytime-simulation-diagnosis-and-relaxed-parameters.md#7-stand-home-the-left-and-right-directions-of-the-two-feet-are-not-coplanar-the-two-hips-roll-outward-and-are-different-every-time).

**The servo of the mouth is hot: it is always pressed against the closed position and next to the main board (kissqy’s explanation)**
Phenomenon: The servo on the mouth is hot to the touch. Our actual measurement on the night of 2026-10-12 showed that the duck’s mouth servo was 60 to 70°C when it was standing.
Reason: Kissqy explained in the group: The position of the mouth is set at −5° (closed position). After closing, it is still pushing hard and exerting force; the mouth is closest to the motherboard and is roasted by the heat of the motherboard. He said, "It's only about 40 degrees if it's always engaged." It's not that the servo is broken. The temperature he said was lower than what we measured, but we didn't find out why.
→ Don’t rush to change the servo yet. For motherboard heat dissipation, see "The motherboard has no air ducts in the fuselage" below. We haven't tried it yet on whether the closing position of the mouth should be moved back a little and not pushed too hard.

**The R17 installed with kissqy will regard the zero position of its prototype as your calibration.**
Phenomenon: When R17 was installed for the first time on 2026-10-12, the machine did not have calibration files. After installation `hd1910-calibration.toml` All 15 joints are "calibrated", and the status also shows "ready for motion". But the zero bits range from 1372 to 2176, and the directions are positive and negative (head ID 33, zero bit 1599), which does not match ours: we used servo-web to calibrate it, and the zero bits are all 2048, and the directions are all −1.
Reason: When his installation script does not have local calibration, it will use the calibration of the prototype in the package and mark it as calibrated. His instructions also stated that "the calibration in the package is a reference for the prototype, and each unit needs to be checked," but he did not stop it during installation.
→ Open first after installation `/etc/robot/feetech-ft5/hd1910-calibration.toml`, change to your own zero position and direction, and then press `angle = (Reading − Zero position) × Direction × 2π/4096`(Same formula as servo-web) Calculate the angles of each joint and match them with the real posture to apply force. Don’t click HOME until it’s correct.

**kissqy's one-click image R1 is also pre-installed with the calibration of his prototype, and the IMU is marked "Confirmed"**
Phenomenon: Remove his mirror image on 2026-10-12,`hd1910-calibration.toml` The zero bits in it belong to his duck (2281, 2176...), and the directions are all −1.`imu_mount_verified = true`; only `motion_enabled = false` Block.
Reason: The image was made from his prototype. The "confirmed" IMU is correct for the installation direction of his small bus board. Changing another duck or another type of IMU will not work.
→ After brushing, press the previous item to change to your own zero position and direction, re-confirm the IMU installation direction, and then touch the HOME and motion switches. See details [kissqy mirror R1 analysis](docs/HD1910-20261012-kissqy-image-R1-analysis.md).

---

## Motherboard/HAT/Camera

**Check the contact surfaces at both ends of the camera cable. Just plugging it in does not mean it is connected correctly.**
Phenomenon: Radxa Camera 8M219 (IMX219) cannot read the chip under Armbian or official B1, and reports `Reading register 100 from 10 failed`, `Error -5`; 2026-09-28 The user found that the front and back sides of the cable may be connected reversely. After adjustment, it read `Model ID 0x0219`, and successfully captured 40 frames of 1920×1080 images.
Reason: The fault disappeared after adjusting the wiring direction/contact this time; it is impossible to confirm that the contacts are connected based only on the plug being inserted or the color of the wiring.
→ **Shut down the power normally, cut off all power supply, and then check whether the exposed metal contacts at both ends are aligned with the metal spring pieces in the socket, insert them straight and lock them.** ZERO 3W for Radxa 8M219 **22 pin / 0.5 mm → 15 pin / 1.0 mm, same-surface contacts**Cable arrangement; "same surface" means that the exposed contact areas at both ends are on the same side when naturally laid flat, not the visible copper traces under the film.

<p align="center"><img src="assets/hw/radxa-camera-cable-reference-20260928.png" alt="The camera cable connection reference provided by the user: the left side is the lens surface, the right side is the back of the main board, and the cable layout is U Shape" width="380"></p>

*User-provided wiring reference diagram: lens visible on the left, Radxa / UKCA logo on the back of the motherboard visible on the right. After checking the relative orientation of the entire module, you should also check the contacts in the respective sockets; do not just plug in different modules based on the lens orientation or wiring diagram. This picture is for wiring reminder, not the collection picture.*

**see `/dev/video0`, does not mean that the camera has recognized**
Phenomenon: When the camera does not respond, there is still `/dev/media0` and `/dev/video0..9`.
Cause: These are probably just Rockchip ISP sink nodes and the sensors are not bound.
→ Confirm the chip ID,`imx219` Driver binding,`media-ctl -p` The sensor entity in , the final frame is actually captured;[This complete command and result](tools/radxa/camera-debug-log-20260928.md).

**The two Type-C ports cannot be guessed as "one for power supply and one for connecting to the computer"**
Phenomenon: Connect the computer to the USB 3.0 Host port and expect the motherboard’s USB serial port to appear.
Reason:`5V IN / USB_OTG` It is the power supply and USB 2.0 gadget port. The USB 3.0 Host is the port for connecting peripherals such as URT-2 and U disk. Whether COM appears also depends on whether the system has configured a gadget serial port.
→ **Debugging with Wi-Fi + SSH when HAT is powered**; The 40-pin 5V of V1.12 is on the same network as the OTG VBUS, and you can no longer use an ordinary USB data cable to introduce the second 5V of the computer. If you need to switch to USB power supply, first shut down and disconnect the HAT input. 7.4V can only enter the HAT corresponding input, and cannot directly enter the motherboard 5V or USB-C; see[Mirror usage instructions](tools/radxa/image-usage.md#3-first-boot).

**Double flashing green light can be a normal heartbeat, not a separate fault code**
Phenomenon: This time the official B1 green light flashes twice, but Wi-Fi, SSH and camera are all normal.
Reason: LED configuration is `heartbeat`; I have seen double flashes when booting failed before, so the accompanying phenomenon at that time cannot be regarded as a general diagnosis.
→ Combine the network, SSH, and startup logs to determine whether the system is up. Don't just rely on the light effect to re-swipe the card.

**When changing to the official image for comparison, the wiring has also changed, so you cannot just attribute it to the image.**
Phenomenon: The official B1 could not read the camera at first, and the picture was taken after adjusting the cable arrangement.
Reason: Mirroring and wiring were not all retested under the same conditions; this time it can only be confirmed that the camera recognition and short-term acquisition passed under the official configuration.
→ Keep the successful connection and retest the original Armbian as needed; do not directly declare that the original image is broken, and do not regard the 40-frame short test as 30 fps, long-term stability, or HAT full-function acceptance.


**Motherboard overheating and frequency reduction: the web service permanently occupies one core, and the control rhythm is slowed down.**
Phenomenon: When running the policy on 2026-10-11, the control cycle changed from 20 ms to 25 ms, and the sensor reading was the slowest 20 ms; the motherboard CPU is 84–87°C,`scaling_max_freq` Knocked down to 408 MHz (maximum 1800).
Reason:`servo-web/server.py` In normal mode, the top display occupies one core (100%), and the motherboard cannot dissipate heat when installed in the fuselage; RK3566 downclocks to 85°C.
→ Stop the web service before running the policy (`systemctl stop microduck-servo-web`), open the motherboard case or add a fan; take a look before running `/sys/class/thermal/thermal_zone0/temp` and `/sys/devices/system/cpu/cpufreq/policy0/scaling_max_freq`. I haven’t checked why the webpage is occupying the CPU.

**The motherboard freezes after a minute or two of powering on, and the green light stays on but does not flash.**
Phenomenon: SSH can be connected after powering on 2026-10-11, but disappears from the network after about 2 minutes, the router cannot be found, and the green light changes from flashing to solid. After powering off and restarting, it was normal, and then it didn't happen again overnight.
Cause: Undetermined. A steady green light indicates that the kernel heartbeat has stopped (crash), not that the WiFi is down. The log of that startup was not written into the card and cannot be found. A 7.4 V adjustable power supply was used.
→ When it reappears, first note the voltage and current on the power meter, then cut off the power and restart it; do not power on repeatedly.

**If the camera and ToF are not connected, the official mediad and tofd will keep restarting and heat up the motherboard.**
Phenomenon: After installing official 0.15.1 on 2026-10-12, the motherboard is 89–90°C, and the CPU is locked at the lowest setting of 408 MHz. mediated in top `gst-plugin-scanner` One core is occupied (99.5%), and tofd keeps restarting.
Reason: The camera service is not connected, and the camera service crashes as soon as it starts. Systemd keeps pulling it up, and the GStreamer plug-in must be scanned again every time; the same goes for tofd, which cannot find the ranging sensor. Netizens in the group also said that the temperature will drop after turning off unused services.
→ If you don’t pick up these two `sudo systemctl disable --now mediad tofd`, connect it later `enable --now`. It dropped to 85°C 2 minutes after turning it off, but it was still on the frequency reduction line, and heat dissipation had to be added (see next item).

**The motherboard has no air duct in the fuselage, and the temperature will reach 92°C when the service is turned off.**
Phenomenon: After turning off mediad and tofd, only running robotd, the duck is standing, the temperature slowly rises to 92.5°C, and the CPU is always 408 MHz. The force readback timeout is caused by the CPU being too slow; the unresponsiveness of the web page joystick is also caused by it (the root cause is not only overheating, see[Software](#software)). On October 12, 2026, after all night services were turned off and SSH reconnection was removed, the CPU still reached 85°C and dropped to 408-600 MHz after running the model for about 10 minutes (robotd running the model accounts for 30%-46% of a core).
Reason: The motherboard has no heat sink in the fuselage, and there is no way for air to enter or exit. RK3566 will reduce the frequency when it reaches 85°C. After reaching the lowest setting, all programs will slow down.
→ First make a few holes in the head shell or body, which is the easiest and can dissipate some of the heat. If you really want to let things go, the key is**Wind channel**: There is a place for the air to come in and a place for the air to come out. The fan does not have to be attached to the motherboard. Read before boarding the plane `/sys/class/thermal/thermal_zone0/temp` and `/sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq`, the frequency is at 408000, which is reducing the frequency.

**The whole machine loses power and restarts when walking or standing up: it is the power supply, not the software.**
Phenomenon: On 2026-10-13, both the new and old cards suddenly lost power and restarted when walking or standing up. Video recording and system logs were interrupted at the same time, and there was no shutdown process. The model with the new card (D=40) took over for 13 seconds and then dropped, and the servo read about 3.9 V at the last moment; the old card (D=20) took over for 42 seconds, fell down and got up once in the middle, and cut off the power about 11 seconds after getting up. When the power was cut off, the joystick was 0.
Reason: The power supply and cables cannot support the current impact of more than a dozen servos working at the same time. The 5 V of the motherboard is stepped down from the same power supply by the HAT, and then drops out. The larger D is, the more frequent the model is corrected, and the more impact there may be (the new card still has the sound turned on, so we can’t draw conclusions from one test after another). The voltage reported by robotd is one point every 0.5 to 1 second, and no drop of tens of milliseconds is seen.
→ Use battery or high current power supply (10 A), use 16~18 AWG wire, as short as possible, XT30/XT60 connector, and connect 1000~2200 µF capacitor at the input end. Want to distinguish whether the main power supply or the HAT is supplied to the motherboard: the motherboard USB-C is connected to a power bank for separate power supply. The kissqy repository once wrote "LM5050 restarted due to insufficient margin". He deleted it on 10-12 (corrected by the author), please do not quote it. See details [10-13 Night flight record §2](docs/HD1910-20261013-night-power-loss-servo-D-and-foot-drag.md#2-the-whole-machine-loses-power-its-the-power-supply-not-the-software).
**Supplementary (10-15 nights)**: The new card restarted the whole machine again (19:31:42). This time the duck was standing in place in walk mode without pushing the joystick. The battery at the previous moment was 7.59 V, the CPU was 78°C, and the end of the video file was a string of null bytes. It didn't fall off during a big movement, so "it's just a force impact" may not make sense, and the reason has not yet been determined; the 10 A power supply has arrived for comparison. see [10-15 Records §6.2](docs/HD1910-20261015-IMU-jitter-root-cause-and-gyro-fusion-hardware-test.md#62-restart-the-whole-machine-193142).

**J5 of HAT is connected to the external IMU module. First check which chips on the board already occupy the address.**
Phenomenon: J5 (40-pin 3/5-pin, I2C3) originally had an onboard chip hanging on this line: both versions have audio aic3104 (0x18); the C1 version (the one we have) also has BMI088, accelerometer 0x19, and gyroscope 0x68; the D1 version (the latest official one) has been replaced by LSM6DSV16X, 0x6A.
Reason: I²C distinguishes devices by address. If two chips have the same address, they will fight each other and no one can read it correctly. There is no conflict between the two versions of the external BNO085 (0x4A/0x4B); if the external LSM6DSV16X also uses 0x6A on D1, it will hit the onboard one.
→ Before picking up `i2cdetect -y 3` See the occupied address; the external LSM6DSV16X on D1 uses 0x6B (SA0 is connected to high), and is written explicitly in robotd `i2c_address = 0x6B`. The onboard IMU is in the head and can only be used as a head IMU. The external module must be installed on the torso. If you don’t want to occupy J5, you can change J6 to I2C4 (remove R18/R19, short-circuit R16/R17). C1/D1 pad by pad comparison see [kissqy mirror R1 analysis §9](docs/HD1910-20261012-kissqy-image-R1-analysis.md#9-connect-imu-module-to-hat-c1-old-version-we-have-this-one-and-d1-latest-official-version-comparison).

**The IMU module has poor contact: robotd determines that the IMU has expired, and the duck directly unloads the force.**
Phenomenon: 2026-10-12 Night duck suddenly softened, press Start to return `nothing to bring up state=Limp`, `robotctl health` Display `orientation frozen`, robotd log `trunk IMU reader fault … No such device or address (os error 6)`.
Reason: BNO085 did not respond on I²C (no one responded to the address). When the servo was disconnected 77 times, the voltage of the servo was between 7.3 and 7.5 V, indicating that it was not supplying power. Most of the time it was shaking when walking, and there were also a few times when it was completely stationary, indicating that a certain point had become loose. robotd regards the IMU not being updated as a read failure, and it takes off protection after continuous failures. This is correct in itself; after the IMU is restored, the driver will recognize it again.
→ Weld the wire firmly or use a plug with a lock, fix both ends with hot melt glue, and leave a margin where it passes the neck; after welding, recheck according to the zero point calibration below.[`imu_fault_ctx.py`](tools/radxa/onboard-analysis/) Each disconnection can be compared to what it was doing at the time and what the voltage was.


---

## Software

**The computer turns on Clash’s TUN mode, and ping, SSH, and web pages cannot connect to the motherboard.**
Phenomenon: On 2026-10-11, the motherboard was clearly online (port 22 was open when scanning), but the computer failed to ping, and SSH reported `Error reading SSH protocol banner`, browser opens `http://192.168.0.102:8080` Report 502.
Reason: Clash Verge’s TUN virtual network card (Meta) took over all routing including the LAN (`Find-NetRoute` The display goes to Meta), and the connection to the motherboard is intercepted by it.
→ Temporarily turn off TUN, or turn it on in Clash `192.168.0.0/16` Set to direct connection. When you don’t want to use Clash, the program binds the connection to the local address of the wired network card (Python `socket.bind(('192.168.0.100', 0))` It can be bypassed by reconnecting to the motherboard; the web page can be port forwarded on this machine or opened with a mobile phone.

**On kissqy one-click mirroring, the G50 Pro was disconnected within a few seconds of successful pairing.**
Phenomenon: 2026-10-13 new card (kissqy R1 image), turn the handle to S position,`bluetoothctl pair` It shows success, then disconnects, and padd cannot be read. The old card has the same handle, no problem.
Reason: Bluetooth cannot be bonded when this card is turned on (the reason has not been found out), pairing returns No Bonding, the key cannot be saved, and BlueZ defaults `ClassicBondedOnly=true` Only bound HIDs are accepted, so rejected. The official setup-board intentionally `/etc/bluetooth/input.conf` of `UserspaceHID` Set to false (the handle uses the kernel, saving about 16% of the CPU for one core, and there is no problem with the official board pairing). Whether it participates has not been verified.
→ before pairing `btmgmt bondable on`, then `pair` → `trust` → Immediately `connect`, can be seen after success `Nintendo Switch Pro Controller` and `hid_nintendo`. At that time we also `input.conf` Change to `UserspaceHID=true`, `ClassicBondedOnly=false`, several items were changed together,**Only succeeded once, then failed twice**; `UserspaceHID=true` It will consume more CPU. Next time, try to enable only bondable.
**Supplementary (10-15 nights, same card)**: `pair`, `trust`, `connect` Divided into three commands, the pairing was successful, but the connection was rejected by the controller (`control_connect_cb() … Permission denied (13)`); Press HOME on the controller to let it reconnect, but the connection was disconnected after 10 seconds, and the controller did not appear in the system. first `btmgmt bondable on`, `btmgmt connectable on`, `bluetoothctl remove <Controller address>` Delete old records and try again**same** `bluetoothctl` Complete the session in one go (`agent NoInputNoOutput` → `default-agent` → `scan on` → Wait for the handle to appear → `pair` → `trust` → Immediately `connect`) becomes, padd log `pad connected — driving pad=Nintendo Switch Pro Controller`, WiFi is not down either. this time `input.conf` Still the same as 10-13 (`UserspaceHID=true`, `ClassicBondedOnly=false`), which item is not separately verified is required.

**G50 Pro only remembers the last paired card. If you change the card, you need to re-pair it.**
Phenomenon: After the controller is paired with a new card, and the old card is replaced, the controller cannot connect to the old card.
Reason: The handle only stores the last pairing key, and the old card still stores the previous one, which does not match.
→ Each time the card is changed, the current card will be reconfigured (the process in the previous article).

**The fixed IP used by Duck is occupied by other devices in the LAN, and the computer is sometimes disconnected.**
Phenomenon: On 2026-10-13, the old card used static 192.168.0.102. At the same time, another device in the LAN (the network card address looked like a mobile phone) also got .102. The computer connection was good and bad.
Reason: The router's DHCP did not know that the duck had manually occupied this address and assigned it to others.
→ Perform "static address assignment" (binding by MAC) to the duck in the router, or set the duck's fixed IP outside the DHCP range. Temporary solution: first turn off the WiFi of the device occupying the address, or use the administrator on the computer to statically bind the IP to the duck's MAC (`netsh interface ip add neighbors`, computer restart fails).

**There are no logs after the whole machine is powered off: Armbian logs are in memory.**
Phenomenon: Restart after power failure `journalctl`, only this time it was turned on; the last few seconds of our own video were not written to the card. There is no RTC on the motherboard, so the clock goes back every time I turn on the computer, and I can’t find the file according to the time.
Reason: Armbian puts the log in zram (memory) by default, and does not write it to disk intentionally to protect the SD card; Python's file buffer takes several seconds to write once.
→ Open one service each for video recording and system log.**fsync once per second**, the file name contains the boot number (`/proc/sys/kernel/random/boot_id` top 6). script [`tools/radxa/onboard-analysis/`](tools/radxa/onboard-analysis/) of `duck_rec.py`, `duck_journal.py` and two services. Don't turn off zram (see "Don't turn off armbian-zram-config" below).

**Armbian factory `overlay_prefix=rk35xx`, the overlay of RK3566 is called `rk3568-*`**
Wrong prefix, the loader cannot find anything, fails silently, and the board starts normally.**But no `/dev/ttyS2`**. You would think the wiring is wrong.`apt upgrade` It may return to its original state after changing the kernel.
→ `/boot/armbianEnv.txt` changed to `overlay_prefix=rk3568`, add `overlays=uart2-m0`, restart. official `setup-board.sh` Just do this.

**The kernel console is also on ttyS2 by default**
UART2 is the debugging serial port of RK3566. Armbian sends the kernel log there - that is, to the servo bus.
→ `/boot/armbianEnv.txt` of `extraargs` removed `console=ttyS2,1500000`.

**Armbian runs the login console on UART2 by default**
`agetty` occupy `/dev/ttyS2`, the servo is not working. Even if the wires are connected correctly, it still doesn't work. It's probably the problem.
→ `systemctl mask serial-getty@ttyS2`, then `fuser -v /dev/ttyS2` Confirm that there are no other processes.

**Don't turn off armbian-zram-config**
Armbian stores logs in zram (memory) by default and does not write them to disk to protect the SD card. Someone turned it off for the convenience of reading logs, and the write volume doubled several times.
→ Keep. official `deploy/README.md` Original words: Not placing the order is an "intentional arrangement", and closing it is "each board's own decision, not a default."

**i2c3 using pin 3/5 will lose USB-C PD negotiation**
The original i2c3 of RK3566 runs on the M1 pinmux service FUSB302 (USB-C PD). The official overlay muxes it to M0 (pin 3/5) and disables fusb302.
→ Accept the price: USB-C still gives 5 V, just not negotiated. The robot is powered by a battery, which has nothing to do with this.

---

**`wsl --mount` The USB card reader cannot be connected. Don’t expect it to write files to the burned card.**
Want to use WSL2 to default Armbian on first boot `.not_logged_in_yet` Write to the ext4 root partition of the card,`wsl --mount \\.\PHYSICALDRIVE2 --partition 1` Report directly `Wsl/Service/AttachDisk/MountDisk/HCS/ERROR_FILE_NOT_FOUND`. This is a restriction imposed by WSL on USB removable disks and has nothing to do with whether the card is burned properly or not.
→ Do the opposite: first insert the file into the image and then burn it. Unzip in WSL `.img.xz` To the local disk (cannot put `/mnt/` Download, loop cannot be hung),`mount -o loop,offset=$((32768*512))` Hang the root partition to write files, and then burn the generated `.img`. The script is in [`tools/radxa/`](tools/radxa/).

**The previously tested Armbian image is stuck when starting on Zero 3W V1.12 (AIC8800 WiFi version): it needs to be judged based on the log and system disk.**
The Zero 3W shipped after 2024-11 is V1.12. The vendor image of Armbian 26.2.1 / 26.8.1 is burned, and the heartbeat light flashes twice (the kernel is activated), but the initramfs cannot be entered at all. Not a single byte of the system disk has been touched, and it can never be found on the LAN.
The official image of Raisa starts with the same card and the same board at once. After excluding items one by one (the card, SDR104 high-speed mode, power supply, and device tree are all the same), the only difference is the bootloader:
Armbian equips zero3 with the mainline U-Boot 2025.10 + 2024-01 memory initialization firmware v1.21; Renesa’s own is rk U-Boot 2017.09 + DDR v1.23 (2024-09) + BL31 v1.45.
→ Raisa `u-boot-rk2410` In the bag `idbloader.img` / `u-boot.itb` Write to sector 64 / 16384 of the card, then write another to Armbian `/boot/extlinux/extlinux.conf`(Risa U-Boot uses extlinux and does not read boot.scr). The kernel and system are unchanged and start immediately.
The script is in [`tools/radxa/`](tools/radxa/), make a card with one click. There are ways to locate this problem without a serial port: read the card to see if the root partition has been written, and insert LED signals and black box logs in initramfs.

**V1.12J (2026-09 batch) just changing the boot is not enough, the device tree must also be changed**
Phenomenon: After changing the Ryza boot according to the previous article, Armbian still cannot be started; the official Ryza B1 image can be started. Some people also encountered that the phone would not turn on when HDMI was plugged in during a cold boot.
Reason: The WiFi of this batch of boards was replaced by AIC8800DS2, which comes with Armbian. `rk3566-radxa-zero3.dtb` No recognition; recognition in the Raisa B1 image.
→ Boot and **DTB are taken from the B1 image**, extlinux `fdt` Points to the copied copy, leaving Armbian for the kernel and root file system.
(both sides are 6.1 vendor kernels, can be mixed). Group friends 2026-09-20 passed the actual test. Remember to verify after replacing DTB `/dev/ttyS2` The USB serial port is still there,
The overlay is Armbian, and the nodes may not match. order see[Mirror usage instructions](tools/radxa/image-usage.md#6-if-your-board-is-not-from-this-batch).

**After switching to Raisa boot, change `armbianEnv.txt` Not effective**
Phenomenon: in `/boot/armbianEnv.txt` of `overlays=` Added overlay (for example `i2c3-pihat`), after restarting `/dev/i2c-3` Still not; official `setup-board.sh` Even if I change it, the script's own check says it has been configured.
Reason: Raisa U-Boot read-only `/boot/extlinux/extlinux.conf`, does not run Armbian `boot.scr`, while reading `armbianEnv.txt` Exactly `boot.scr`.
→ overlay to be written `extlinux.conf` of `fdtoverlays` On that line, write the full path of dtbo (`/boot/dtb/rockchip/overlay/rk3568-xxx.dtbo`), first confirm that the file exists before restarting.

**AIC8800 does not support GCMP-256, and the router cannot connect when WPA3 mixed mode is enabled.**
Zero 3W V1.12 of AIC8800D80/DS2 only has CCMP-128. Home routers (TP-LINK and the like) default to WPA2/WPA3 mixed, the WPA3 half uses GCMP-256, and the handshake fails.
→ forced in wpa_supplicant `key_mgmt=WPA-PSK`, `pairwise=CCMP`, `ieee80211w=0`(The card making script is included), or the router can be changed to pure WPA2. Both 5 GHz and 2.4 GHz can be connected.

**There is no USB serial port when the board is plugged into the computer: Yes `dwc3-peripheral` overlay**
The OTG port device tree of Zero 3W is written as `dr_mode = otg`When the Armbian vendor kernel is plugged into the computer, it will not automatically switch to device mode.`g_serial` Even if it is loaded, the computer cannot see it.
→ Hang in extlinux `rk3568-dwc3-peripheral.dtbo`(included with Armbian), then `g_serial` + `serial-getty@ttyGS0`, plug it into the computer and you will have an extra COM port. You can log in directly with root. It is an emergency tool. The card making script is included.

**The official script is running on the board, but GitHub cannot download it.**
`setup-board.sh` / `install.sh` Everything is downloaded from raw.githubusercontent.com, api.github.com, and objects.githubusercontent.com, and domestic direct connections are basically stuck (IPv6 priority is even worse).
→ Open "Allow LAN" in Clash on the computer, the board `/etc/environment` write `http_proxy=http://%E7%94%B5%E8%84%91IP:7890`（%E5%81%9A%E5%8D%A1%E8%84%9A%E6%9C%AC `card.conf` inside `HTTP_PROXY=` Just fill it in). apt uses Debian source without proxy.
Note: The official installation is performed by updaterd to call the installation hook. The curl in the hook cannot be read. `/etc/environment`. 2026-10-12 When downloading ONNX Runtime, the direct connection times out in 90 seconds and writes to root `/root/.curlrc`(one line `proxy = "http://%E7%94%B5%E8%84%91IP:7890"`) will be downloaded in two seconds. Remember to delete it after installation.

**The official install.sh only installs the latest version, kissqy’s R17 requires 0.15.1**
Phenomenon: kissqy’s R17 is stacked on the official website `daemon-v0.15.1` Up, the official 10-07 has been released to 0.16.1,`install.sh` Always install the latest version, there is no switch to specify the version.
Reason: The script tells updaterd to go to GitHub to find latest.
→ first `daemon-v0.15.1` Download the release file locally and make a copy `install.sh`, write the release tag into `daemon-v0.15.1`, `updaterd install` Add `--from <local directory>`. Signature verification is done as usual. The modified script is here `Radxa-Zero3W/official-daemon-v0.15.1/scripts/install-local.sh`. Finished it `/etc/robot/updater.toml` of `auto_apply` Change to `"off"`, lest it upgrade itself.

**Don’t run the audio part of the official setup-board.sh if you don’t need sound, and don’t run migrate-network.sh remotely.**
Phenomenon:`setup-board.sh` The audio step will apt install the Armbian vendor kernel and put `/boot/Image`, `dtb`, `uInitrd` Points to the new kernel;`migrate-network.sh` Will switch WiFi from netplan to NetworkManager.
Reason: V1.12 This board depends on Raisa's U-Boot and `extlinux.conf` To start, changing the kernel remotely may cause the computer to fail to boot. This step is only to enable the audio chip on the HAT, so you won’t need the sound when walking; it won’t be used if the HAT is not installed. If the WiFi is disconnected, the remote connection will not come back.
→ When there is no sound, there is no need to run these two: the servo serial port overlay and the serial port console give way, which have been done when making the card. Walking only requires official `install.sh` The installed services.

**When kissqy is installed on R17, there is no aic3104 sound card in the system and it will be stuck in the audio settings.**
Phenomenon:`service.sh upgrade` stop at `alsactl store aic3104`, exit code 19, prompting "Installation not completed; stage: audio-setup".
Reason: His installation script defaults to this sound card. HAT is not installed, or HAT is installed but the official version is not installed. `setup-board.sh` In the audio step (the first one on 2026-10-12 is like this), the system only has an HDMI sound card.
→ Our branch has been repaired (if you don’t have this sound card, you will skip the audio settings and it will not affect walking). When using his original bag, you can first change the ones in his bag `voice-setup.py`, calculate again `SHA256SUMS`.

**kissqy’s one-click image R1 uses the original Armbian boot, and the V1.12 board may not boot.**
Phenomenon: Dismantled his image R1 on 2026-10-12, the boot area is Armbian mainline U-Boot 2025.10 + memory initialization firmware v1.21, go `boot.scr`;Our first unit (V1.12, AIC8800) was stuck on this combination in September.
Reason: His board can be opened, which means that his group is compatible with this set of guidance; it is impossible to generalize whether V1.12 will not work, but it is definitely not possible in our area.
→ use [`tools/radxa/kissqy-r1-v112.sh`](tools/radxa/kissqy-r1-v112.sh) Replace the Raisa boot and write extlinux on his image (move his overlay as it is), and leave the rest unchanged. Offline verification: the boot area is consistent with the Renesas package byte by byte, the partition table has not been changed, and the root partition has only changed in a few places as expected.**Not on board yet**, try with an empty card first, don’t burn the card you are using. V1.12J You may also need to click on the previous item to change the device tree.

**kissqy’s one-click mirroring R1 only recognizes the IMU board on the bus, and the IMU module cannot be used.**
Phenomenon: The robotd (control.40) in the image can only read the code of ID 200, and the board identity is required to be `06 00 00 00 F2`(His FT6 firmware), the I²C IMU code is not read; the startup configuration does not enable I2C4. If you use BNO085 and LSM6DSV16X module ducks to flash it, you will get stuck at "Feetech ID 200 No Response".
Reason: His entire set is made from his own hardware. The I²C IMU support we added to robotd (branch `hd1910-trunk-imu-i2c`) was written on the v146 source code, and its V164 source code has not been made public yet.
→ If you use an IMU module, continue to use the v146 + I²C IMU set you installed (see [10-12 computer record](docs/HD1910-20261012-kissqy-full-hardware-test.md)); Wait for him to disclose the V164 source code before transplanting the patch there, or ask him to merge it into the image.

**`service.sh init` Cannot issue HOME when robotd is running**
Phenomenon: In sports mode `sudo bash service.sh init` Report `cannot claim robot IPC socket … another robotd owns this socket`.
Reason:`robotd init` This subcommand requires exclusive robotd lock and is only suitable for use when robotd is not running. His central control is through `/run/robotd.sock` Send JSON-RPC (one per line,`{"jsonrpc":"2.0","id":1,"method":"robot.init","params":{}}`).
→ Use the HOME of the central control, or send it to the socket yourself `robot.init`. Used to enable and stop strategies `robot.enable`(`{"on":true}` / `{"on":false}`), used to relieve force `robot.relax`.

**There is no response when the web rocker is pressed: Four reasons are stacked together, not just overheating**
Phenomenon: On 2026-10-12, kissqy central control (R17 v1.0.146) was connected, the data was normal, and there was no response when clicking HOME and Start on the web handle. The central control log writes "The input has expired and has not been sent" or "timed out", and padd occasionally reports `Failed to open "/dev/input/event4"`.
Reason: Every time you press a key, you have to open a new SSH connection, start webpad on demand, create a virtual controller, and wait for padd to recognize it. All four levels are slow. ① Each SSH login to Armbian runs for 3.8 seconds in vain; ② The central control stipulates that if the channel cannot be opened in 0.4 seconds, it will be invalid; ③ It takes 1 to 2 seconds for webpad to cold start and add padd to recognize the handle. Once you click it, you let go and the button is lost; ④ padd is opened before the system has registered the new device, and if it fails, do not try again (the same is true for letting padd run as root, it is not a permissions issue). In the early morning we thought it was just overheating, which just made each layer slower.
→ Use the Bluetooth physical handle (next step) to bypass the entire path. If you still want to use the web controller, first turn off the SSH welcome script (see next article), press and hold the button for 1 to 2 seconds, and then release it. kissqy has changed the web handle to use robotd directly in V164. For layer-by-layer measurements, see [10-12 night flight record](docs/HD1910-20261012-night-IMU-calibration-and-first-steps.md#1-there-is-no-response-when-pressing-the-web-handle-four-reasons-are-stacked-together).

**Use the Thor G50 Pro as a physical handle: dial the S position on the back, and connect Bluetooth directly to the duck**
Phenomenon: The 2.4G receiver of the controller is plugged into the computer, which is of no use to the duck: the central control webpage does not read the controller on the computer; the receiver cannot be plugged into the motherboard in the head.
Reason: The official and kissqy designs both pair the Bluetooth controller directly with the motherboard, and padd reads it. The X / S / T / D on the back of the G50 Pro is for selecting the platform, not wired or wireless; the S position will be installed as the Switch's Pro controller. The motherboard kernel comes with its own driver, and the official pairing tool also supports it.
→ Unplug the receiver on the computer, dial S on the back, press and hold HOME in the shutdown state until the light flashes quickly; on the motherboard `sudo systemctl start configd`, again `sudo robotctl pad pair`. Use it if you can’t find it `bluetoothctl` Sweep out `Pro Controller` address,`robotctl pad pair <Address>`. It will automatically reconnect after configuration. "≡" means Start (the first click is HOME, the second click takes over the model), and "⧉" is Select (unloading). In the motherboard configuration, X is tied to forward roll, so don’t press the letter keys randomly.
**Supplement (10-21, replica image 20261021b, third duck): We need to set the X file on our image, but the S file is blocked.** S file is paired on the Studio controller page: assistant (official `robotctl pad pair`) has been reported, but the input device of the controller has not appeared in the kernel. Padd cannot wait for it, and the controller shuts down after dozens of seconds; it connects to the X position (Xbox) once, and emergency stops and walking are normal. The reason has not yet been found out: at that time, the duck’s Bluetooth was “unable to bind and cannot be connected”.`/var/lib/bluetooth` There is no pairing record left (but I clicked "Forget" twice in the middle, so the record is gone, which may be the reason). Use it next time you pair in S mode. `btmon` Capture the packet and check again.

**Armbian runs the 3.8-second welcome script in vain every SSH login.**
Phenomenon: SSH login is slow; tools that frequently open SSH (kissqy central control handle, ToF channel) time out as soon as they are used, and the motherboard CPU is always occupied.
Reason:`/etc/pam.d/sshd` Inside `pam_motd.so motd=/run/motd.dynamic` Run it every time you log in `/etc/update-motd.d/`, among which `20-ip-info` 2.9 seconds alone, 3.8 seconds total.
→ Back up first, then comment out this line (`pam_motd.so noupdate` Leave that line). After the modification, the SSH question and answer time has been reduced from 3 to 4 seconds to 0.7 seconds.

**When ToF is not connected, kissqy central control reconnects via SSH every 5 seconds.**
Phenomenon: The motherboard was logged in via SSH 112 times in 10 minutes, and the previous welcome script had to be run each time.
Reason: tofd is turned off (ToF is not connected), and the central control will retry infinitely after failing to subscribe to ToF. Each retry is a complete SSH login.
→ If you don’t accept ToF, don’t let the central control subscribe to it; the central control of our branch has added it `--tofd-socket ""`.

**You need to press the handle Start twice: the first press is HOME, and the second press is to take over the model.**
Phenomenon: There is no response when pushing the joystick after standing up, log `the policy is not driving — press Start on the pad`; Sometimes when you press it a second time, it returns to HOME again.
Reason: The first click only locks the joints to the standing position, and the model does not open; the second click only takes over the model and the joystick works. Before taking over, robotd also checks the stance: each joint is ≤5° from HOME and the body is tilted ≤10° for 3 consecutive frames. If it cannot pass, it will return to HOME again.
→ After standing up, take your hand away, wait for it to stand firmly before pressing it a second time. If you are rejected, it depends on which one you failed: the knee is collapsed, the IMU is deviated, or the body is crooked.

**When Armbian is started for the first time, two variables are missing by default and will stop at the prompt waiting for someone to type on the keyboard.**
`/root/.not_logged_in_yet` Not written in `PRESET_DEFAULT_REALNAME` Will stop at "Please provide your real name" without writing `PRESET_CONNECT_WIRELESS` If there is no network connection, it will stop at "Connect via wireless?" [Y/n]". The headless board is stuck, and the password is always the factory root/1234.
→ Write both (the card making script is included).

**There are two copies of kissqy’s source code. `padd.service`, the installation package is `packaging/` That share**
Change the systemd settings of padd (such as allowing the UDP handler to pass `AF_INET`) only changed `padd/systemd/padd.service`, does not take effect on real devices. kissqy installation script (`packaging/gamepad.py`) copied to `/etc/systemd/system/` yes `packaging/padd.service`, `padd/systemd/` That share is for upstream development.
→ Modify both copies together and then synchronize `packaging/SHA256SUMS` That line. The board that has been installed does not need to be reinstalled. Use drop-in to add:`/etc/systemd/system/padd.service.d/` Delegate one `.conf`.

**Cross-compile padd report `libudev-sys` Build failed**
padd reads the gilrs used by the handle to link to libudev,`cargo board` libudev of aarch64 cannot be found when cross-compiling (robotd and robotctl do not depend on it, so I have not encountered it before).
→ Use the one brought by the repository `scripts/cross-sysroot.sh` Pull the arm64 package from Debian and unpack it into sysroot. Domestic installation `DUCK_DEBIAN_MIRROR=https://mirrors.ustc.edu.cn/debian`；%E8%B7%91%E5%AE%8C%E6%8A%8A%E5%AE%83%E8%BE%93%E5%87%BA%E7%9A%84%E5%87%A0%E8%A1%8C `export` Copy into the current shell, then `cargo board -p padd`.

**The interface version numbers of the new official version and the kissqy version are increased upwards. The same number has different meanings.**
When trying to transfer functions from the official new version to kissqy, it is easy to mistakenly think that "the versions with similar version numbers are compatible." kissqy has increased itself from the official 37 in 0.15.1 to 40, and the official has increased it from 37 to 41 in 0.17.1. The newly added interfaces on both sides are different.
→ When moving functions, check one by one whether the interface to be adjusted is in kissqy’s robotd (the one used this time `sit_toggle`, `robot.policies.sitting`, both calls have been checked), do not copy the official client code.

**The new version of kissqy’s central controller “repairs the handle connection” only recognizes Nova 2 Lite and is useless for G50 Pro.**
Phenomenon: I changed to the new version of kissqy (central control R17 V164 1.0.164) at night on October 13, 2026, and the Thor G50 Pro could not connect; kissqy recommends clicking "Repair Controller Connection" in the central control.
Reason: This function (`console/gamepad_repair.py`) is specially written for GameSir Nova 2 Lite: the name of the controller is written in the code. When repairing, clear the connection, re-pair, and then use gamesir-xboxd to convert it into a virtual Xbox controller (kissqy's statement: The official set only recognizes Xbox controllers, other controllers are connected via Bluetooth and cannot authenticate, so they are stuck there). When encountering other controllers, it will directly reject them and will not delete the pairing of G50 Pro, so it is useless for G50 Pro. The G50 Pro cannot connect to the new card. We found another reason: Bluetooth "cannot be bound", and the pairing returns to No Bonding (see above "On kissqy one-click mirroring, the G50 Pro was disconnected within a few seconds after successful pairing").
→ G50 Pro Press [10-13 Night §1.2](docs/HD1910-20261013-night-power-loss-servo-D-and-foot-drag.md#12-g50-pro-was-disconnected-from-pairing-again) Manual pairing (`btmgmt bondable on` → `pair` → `trust` → Immediately `connect`), or use the new version of the web handle first (kissqy said it has been changed to SSH constant connection). If you want to use its "repair" function, buy its matching Nova 2 Lite.

**After installing the robotd you modified, don’t click “Install/Upgrade Firmware” in kissqy central control.**
Phenomenon: This button will replace robotd on the board. The I²C IMU support we added to robotd and the P/D/torque of the local adjustable version will all be washed away (I can tell from the code, I haven’t really checked it).
Reason: It installs the robotd that comes with the kissqy installation package; its installation script will also be deleted `servo-test-parameters.json`(Intentional, used to clear the old version of manual parameters).
→ When our local central controller is connected to our adjustable version of the board, it will block this button; use the original kissqy central controller to connect it, or use the old central controller with an old card (R17 plus I²C IMU patch) to connect it, and no one will stop it, so don’t click it. If you really want to go back to the original version, use the original kissqy central control to install it. After installation, power off the servo (see "The P/D/torque limit of the servo is written in RAM").

**In the calibration mode of fork, Studio always displays "Main program starting"**
Phenomenon: New card on 2026-10-20, the main program runs in calibration mode (`--commissioning`), the servo and IMU are all reading, but Studio keeps writing "Main program starting", there is no reading, and the first two steps of the getting started list cannot be done.
Reason:`robot.busStatus` During the startup phase, a startup report is returned (`phase: configuring_bus`). The movement mode will be cleared after it is read successfully for the first time. The calibration mode is never clear, so it always returns `configuring_bus`, real-time snapshot (`ready`, `last_sample`) was not given even once. It was not measured on the computer because our fake main program was written according to the "intended behavior" and returned to the snapshot as soon as the calibration mode was set.
→ fork `341b68f`: Cleared after the first successful reading of the calibration mode. The flag on the old fork is `phase` Always `configuring_bus`, `total_success` But it’s rising. The fake main program and test data must be written as they were recorded on the real machine.

**The computer has Clash (system agent) turned on.`http://duck-xxxx.local:8000` Report 502**
Phenomenon: 2026-10-21 The duck is connected to the home WiFi and the browser is opened `duck-0de6.local:8000` Report 502, open IP and `duck-0de6:8000` All normal.
Cause: The bypass list for the Clash system agent is `localhost;127.*;192.168.*;10.*;172.16-31.*;<local>`.`<local>` Just names without dots,`.local` With a dot, it was sent to the agent as an external domain name.
→ Windows with or without `.local` of `http://duck-xxxx:8000/`（%E8%B5%B0 LLMNR, in the bypass list), or directly use IP; For Apple devices `.local`; To enable TUN mode, set the LAN to direct connection in the agent software. Studio and manuals have been addressed by device.

**Self-made image, SSH port 22 refused to connect: no host key was generated.**
Phenomenon: In version 2 of the acceptance card on 2026-10-21, the duck can ping and the web page can be opened, but SSH port 22 directly refuses to connect.
Reason: Debian `sshd-keygen` Only run on "first boot" (`ConditionFirstBoot`). When doing mirroring `/etc/machine-id` Cleared to an empty file, systemd does not regard it as the first boot, and the key is not generated.`sshd -t` Failure, ssh cannot get up.
→ `ssh.service` Add drop-in and run before each start `ssh-keygen -A`(the existing one does not move) again `sshd -t`. When doing mirroring, don't expect it to do things automatically "on first boot". Write the things you want to do into the service yourself.

**Steps 1 and 2 of the Getting Started Checklist were clicked to skip. After writing into the main program, it is still in calibration mode.**
Phenomenon: 2026-10-21 new card, the servo zero position has been calibrated before, and the IMU does not want to recalibrate, so the first two steps are skipped. After the third step is written in, the main program still does not enter the motion mode.
Reason: Fork requires "the direction of the IMU being used has been confirmed" before entering sports mode. Skip step 2, the direction has not been confirmed.
→ Studio Step 3: If Step 2 is marked as completed or skipped, and the direction is not confirmed, just write it according to the default installation method and mark it as confirmed (official installation method of bus small board, BNO085 fork default, LSM6DSV16X module x facing down and z facing forward). If you pretend to be different, stand up and proofread once before writing.

**In the calibration mode, the duck cannot stand up and can only rotate individually. After the rotation, it will unload its force.**
Phenomenon: I want to calibrate the IMU standing up first, and then write it into the main program. Studio's "Stand Enable" is grayed out in calibration mode. You can only write an IMU calibration according to the default installation method, switch to motion mode, and then stand.
Reason: The calibration mode of fork only has single movement (unloading force when turning to position), return to center, and remembering zero position, and there is no "full body stand".
→ fork `f4bbe53` added `hold-home`: 15 pieces will be transferred to HOME in 3 seconds together, locked, IMU will read as usual, and emergency stop will proceed as usual. Adjust it directly by "Standing Enable" in Studio calibration mode. Just don't care about balance, just hold on. 10-21 Finished writing, but haven’t used it on a real machine yet.

**When the new card is powered on, it will take about 2 minutes for the duck’s hotspot to come out.**(20261021b changed)
Phenomenon: On 2026-10-21, when I turned on the phone for the first time after burning, I searched on my phone for two minutes before I saw it. `Microduck-xxxx`.
Reason: When starting up the computer for the first time, you need to expand the partition, name it, and identify the IMU; the network configuration process also requires confirming "cannot connect to any WiFi" for 45 seconds before turning on the hotspot. The new card doesn’t have any WiFi saved, so the 45 seconds of waiting were in vain.
→ Starting from 20261021b: There is no saved WiFi, and the hotspot will be turned on as soon as the network is disconnected; if no saved WiFi is found, wait 45 seconds as usual. Wait a little longer for the old image.

## Policy training and real machine migration

**Prioritize the modification of the existing program when running the program, do not write another one yourself.**
Phenomenon: I wrote a Python runner at the end of September to test the servo and IMU first, and later it grew into a policy runner; I used it to run kissqy's model on 10-11, but it still didn't work even after the rhythm, voltage, direction, and servo parameters were eliminated. The remaining differences were all in the running layer and could not be checked.
Reason: The policy is very sensitive to the running end. The control cycle, motion filtering, joint speed should not be one frame later, and whether the IMU and the servo are read at the same time must be consistent with the training and the original author's running end. Write another set, every detail is an invisible variable. The official robotd only supported Dynamixel at the time. We forked it on 9-18 for Feetech adaptation, but it got stuck in the IMU and was not connected, so we went around and wrote Python.
→ If there is a ready-made running terminal (official robotd, kissqy's R17), modify it, and make up for whatever is missing (such as adding I²C IMU to robotd). The small tool I wrote is only used to test the hardware (server physical examination, direction check, single joint movement), not to run strategies.

**When testing the walking model, do not support the body with your hands.**
Phenomenon: 2026-10-11 kissqy's walk model, when holding the fuselage with the hand, it only changes posture at 0 / 0.05 / 0.15 m/s, and then does not move for a few seconds; when it is placed on the ground without support, the legs begin to alternately flex and extend within 0.4 seconds.
Reason: There is no "beat" in the input of this type of model. The steps rely on body shaking and weight shift, which are then brought out by IMU and joint feedback. The fuselage is supported, the body does not sway, and the output quickly stops in a static position.
→ Place it on the ground, cover it 2–3 cm with both hands on both sides, and then pick it up again if it falls. Speed 0 is originally "standing still" and cannot be used to judge whether it can walk.

**I lose all my strength as soon as I walk away: first check whether it is the protection of the runner, not the model.**
Phenomenon: The duck just started to move its legs and then stopped. Then all the servos released their force at the same time, and the duck collapsed.
Reason: The operator has two protections which are determined according to the small movements of the platform. The first is to stop when the voltage of any servo is lower than 6.6 V. The current is large when walking, and the 7.4 V power supply is triggered when the 7.4 V power supply drops to 6.5 V at the servo end. The second is to stay in place after stopping and check that the position deviation is ≤ 1°. The duck that is moving or sinking in P5 cannot do this, so it goes to "all unloading".
→ Changed: The force is no longer unloaded due to low voltage during the hold and recovery stages, the hold judgment is relaxed to 5°, and the return to position is still 1°. The power supply was adjusted to about 8.0 V to leave a headroom (the upper limit of HD-1910 is 8.4 V), and the lowest 7.6 V was reached after the seventh 10-second run.

**Don’t increase the gain too much at once, as the current will bring down the power supply.**
Phenomenon: The legs cannot keep up with the target (6–7° difference) at P5. After changing to P10, the servo current readings add up to about 26 A within 0.24 seconds. The voltage of 14 units drops to 5.4–5.8 V together, and the protection shuts down.
Reason: The larger P is, the greater the output of the servo will be under the same error. If more than a dozen of them work together, the adjustable power supply will not be able to handle it. In addition, P5 is used to train BAM, and adding P itself also deviates from the training conditions.
→ You need to add 6-8 first and keep an eye on the voltage; if you really want to make a big move, use a 2S lithium battery that can produce more than ten amps in an instant.

**The voltage collapses as soon as it starts: add a soft start to the action**
Phenomenon: When running as trained (no scaling, no filtering), the voltage of 14 servos dropped to 4.6–5.2 V simultaneously within 0.3 seconds, causing a protective shutdown.
Reason: The first frame jumps directly to the desired posture of the model. More than a dozen servos exert force at the same time. The current peak is the largest at the start, and the adjustable power supply and power cord cannot keep up.
→ A soft start is added to the runner: the movement range increases linearly from 0 to 100% in the first 1 second (kissqy configuration is enabled by default.`--ramp` can be changed). After adding it, the same parameters can be run in 10 seconds, with a minimum of 7.5 V. Just start with soft start; after enough movement, the adjustable power supply may still be pulled down, and the battery will still need to be replaced in the long run.

**kissqy’s 0.9 / 0.5 / 0.7 are not training parameters**
Phenomenon: There are two sets of numbers in his deployment package:`deployment-profile.toml` Write scaling 1.0, no filtering;`deployment-execution.json` Write scale 0.9, head filter 0.5, legs filter 0.7.
Reason: 1 / 1 / 1 is used during model training; 0.9 / 0.5 / 0.7 is the default value that he copied from the official duck running program (adjusted for Dynamixel). His robotd preferentially uses the latter, and will also multiply the voltage compensation by 7.4/V.
→ Try both sets: the runner defaults to its running value, add `--training-mapping` As trained. See the function of each parameter in [2026-10-11 kissqy actual test on computer](docs/HD1910-20261011-kissqy-walk-hardware-test.md#3-operating-parameters-what-does-each-one-do-and-why-are-there-two-sets).

**When installing R17 and switching to debugging mode, the servo will release force first and the duck will collapse.**
Phenomenon: When installing R17 on 2026-10-12, the duck that was originally focused on suddenly became soft; robotd in debugging mode (commissioning) will also unload all 15 servos every time it is started.
Reason: Its design is "boot-up unloading": the first step of installation is to let the old service unload the power, and the debugging mode is also started to unload the power first. There will be no active force relief when the sport mode is activated.
→ Before installing R17, clicking "Switch to calibration mode" and restarting debugging mode, hold the duck or let it lie down.

**Don’t hold the soft duck when confirming IMU direction: let it stand at HOME first and then test again.**
Phenomenon: When confirming the installation direction of the IMU, the fuselage is required to be vertical and no more than 5° from vertical. The legs of the weak duck are weak, and the first reading with hands is 15.2°, which is impossible to pass.
Reason: The posture of the hand support itself is crooked (this time, it is about 13° forward and about 8° left), and the soft duck changes in a blink of an eye.
→ First, let the duck stand up to HOME (the "standing posture" of servo-web is the same set of angles as the official HOME), and read 4.95° when standing; then tilt the whole duck forward 15-30° to see if the direction of change is facing directly forward. Now robotd's `verify-imu` can only be used in debugging mode, and debugging mode will unload power as soon as it is started, so 2026-10-12 is read manually using servo-web and written according to the same standard. For details, see[Record of the night](docs/HD1910-20261012-kissqy-full-hardware-test.md).
**Correction (Night of 2026-10-12)**: The 4.95° I read that time was mostly the deviation of the IMU, not the original posture of the duck. If the direction is correct, you still need to calibrate the zero point. See "IMU installed skewed by 8.5°" below.

**If you use other programs to apply force and then switch to kissqy, HOME will be rejected.**
Phenomenon: The duck is standing with servo-web, switches to R17 sports mode and sends HOME, and it reports 4 times. `ID 20: temporary P/D readback mismatch; torque-on refused`.
Reason: His program found that the servo had been applied, so it treated it as if it had been applied before. It only checked whether P/D was the P5/D20 it wanted, and would not rewrite it. The force on servo-web uses P32/D40, which of course fails the verification.
→ Unload the force first (`robot.relax`, hold the duck), then HOME (`robot.init`). It will write P5/D20, readback confirmation, upper force, and go to HOME in 2 seconds. When HOME, the body should be within 10° of the vertical position.

**IMU is installed crookedly 8.5°: the model rushes backwards as soon as it takes over**
Phenomenon: After the night model took over on October 12, 2026, it fell back in 0.6 seconds or 21 seconds, with the leg target reaching ±90° to ±100°; the more forward the fuselage reading before takeover was, the faster it lost control. I have checked the positive and negative signs of the IMU axis, gyroscope, and joint speed, and they are all correct.
Reason: During model training, the duck stands HOME, feet flat on the ground, and the body is horizontal (official MJCF `STAND` keyframe, IMU reads 0°). Our BNO085 module is installed crookedly, leaning forward by about 8.5° and rightward by 1.75°: when the duck stands upright, the IMU says "lean forward 8.5°" and the model keeps moving backwards. The comments of the official training code are also written. The fixed pitch deviation of the real machine IMU must be corrected at runtime and ignored during training.
→ Station HOME, put the joint angles of the real machine at the moment into the simulation, calculate how much the fuselage "should" tilt, subtract it from the IMU reading, which is the deviation; add the IMU installation quaternion (M′ = C ⊗ M). See steps and scripts [`tools/radxa/onboard-analysis/`](tools/radxa/onboard-analysis/). After calibration, the model took over and stayed still for 70 seconds, with an average tilt of 0.2°. Push the joystick and start taking alternate steps. See the complete walkthrough [10-12 night flight record](docs/HD1910-20261012-night-IMU-calibration-and-first-steps.md#4-surge-as-soon-as-you-take-over-how-to-find-the-imu-deviation-step-by-step).

**The IMU reading will drift: If you drop or touch the IMU, you need to check the zero point again.**
Phenomenon: In the same station HOME, the joint angles are almost the same, and the IMU forward tilt reading is first 5.2°, and then 8.6°.
Reason: The IMU module was bumped (it fell several times, and the IMU wire was pressed); the printed part was bent due to force, and the steering wheel looseness was also different by one or two degrees.
→ The module is fixed (we discussed with our partners to use screws to fix it, and then recalibrate the zero point after fixing it). After a hard fall, touching the IMU, or changing the cable, follow the previous step to recheck. If the deviation exceeds 1° to 2°, recalibrate.

**When standing on HOME, your knees will be bent and your body will really lean forward.**
Phenomenon: Press HOME again, sometimes both knees are in place, sometimes they are bent 5° to 9°, the body tilts forward to 17°, and the second press of Start is rejected.
Reason: HOME uses the P5 gain during training, which is softer and has the greatest weight bearing on the knees; the way of standing down is different, and the position of stopping is also different.
→ Place it on a flat ground, take your hand away, and wait for it to stand firm before pressing it a second time. Don't add gain to this: If it deviates from the training conditions, the current will also pull down the power supply (see "Don't add too much gain at once" above).

**The mobile power supply cannot drive the servo: when the current is high, it returns to 5 V.**
Phenomenon: Every time you return to HOME from a paralyzed position, the voltage drops to 5 V; you cannot stand in place, the second Start is rejected, and you return to HOME again, and the cycle continues.
Reason: The PD fast charging mobile power supply is equipped with a decoy line, and the protocol protection will return to 5 V when overcurrent occurs. The torque and speed of the servo drop by 30 to 40% at 5 V; 5 V is also low enough for the HAT to depressurize the motherboard, and the motherboard may restart.
→ Use NP-F550 battery, or adjustable power supply (8.0 V, current limit to maximum). The wire of the adjustable power supply should be short and thick: at 8 V, the servo output still drops to about 7.0 V, and the wire drop of 1 V is too much.

**The sole TPU is also divided into soft and hard: 95A is on the hard side; if the sole is too slippery, the model will become small steps (this is the case in the simulation, the real machine needs to be verified)**
Phenomenon: From 10-13 on 2026-10-12, the duck pushed the joystick on the desktop and stepped alternately with his legs, but the steps were broken and he did not move forward much; the user felt that it was better to put it on the mouse pad (feel, no data).
Reason: kissqy reminded us that TPU is required for the soles of our shoes, but our soles are originally made of TPU. **95A**, a bit hard. kissqy said that his 90A became hard and started to slip after two days, so he changed it to 85A. When training this model, the sole friction is only randomly between 0.7 and 1.3, and I have never seen a slipperier ground. In the simulation, only the friction is changed, and 0.5 has almost no effect. 0.3 becomes 4.5 Hz broken steps, almost all high-frequency tremors, and the foot is only raised 7 mm, and 0.2 cannot walk. But after changing D to 0, the real machine stopped shaking on the same desktop. The simulation cannot explain this, so "too slippery" is just a suspicion that has not been ruled out. We haven’t tested the friction of the real machine yet.
→ Replacement of soft soles is very cheap, worth trying: 85A TPU, or PLA foot plate with 1~2 mm silicone/rubber anti-slip sheet (the same thickness as both feet, flat and full, toes chamfered, do not exceed the foot plate; in the parts list in the first episode of the Mechanical Walker Robo assembly video, the foot component has "foot plate/anti-slip pad"); do not use thick sponges or EVA. Use an inclined plate to measure friction: friction coefficient = tan (the angle at which the slide begins), 35° ≈ 0.7 is the lower limit for training; the whole duck will fall over first if it stands on it, so use a short block of the same material. The most trouble-free verification: the same parameters, the same tabletop, walk one group before and after changing the soles, and compare the vibration and ground lift. See details [10-14 Day Record §6](docs/HD1910-20261014-daytime-simulation-diagnosis-and-relaxed-parameters.md#6-sole-friction-and-soles).

**Before comparing the simulation with the real machine, first align the conditions: motion scaling, filtering, weight, speed**
Phenomenon: In the morning of 2026-10-14, I compared the simulation with the real machine. The simulated knee can be straightened and the feet can be lifted 12 mm while the real machine cannot be straightened and can only be lifted 5 mm. So I doubted the servo parameters, weight, and soles.
Reason: The conditions of the simulation and the real machine are different, and they were not aligned in the morning. On the old card of the real machine, the actual action scaling of the joint model is about 0.83 (0.9 × voltage compensation 7.4 / voltage), the leg filtering is 0.7, the head is 0.5, in the simulation it is 1.0, no filtering; the model used for kissqy training is 820g (model package `deployment-contract.json` the total mass of each component), the official model we use for simulation is 737 g. After alignment (the weight is estimated at 820 g of the kissqy training model), the simulated ground-supporting knees change from +3.5° / +6.5° to −3.4° / −3.5°, which is close to the real machine’s −4.5° / −2.6°. The light motion scaling of 0.83 accounts for the majority.
→ Before simulation comparison, list the values actually used by the real machine and compare them one by one: action scaling (see `robot.busStatus` → `loaded_models.walk.runtime_execution_profile`, then multiplied by voltage compensation), head and leg filtering, whole duck weight (weighing), P / D / torque, servo voltage, rocker speed (full push). After alignment, the simulation will still show high-frequency vibrations that are not found in the real machine. The reason has not been investigated, so the simulated numbers can only be viewed as directions. See details [10-14 Day Record §1, §2](docs/HD1910-20261014-daytime-simulation-diagnosis-and-relaxed-parameters.md#1-how-is-the-simulation-done-what-is-the-difference-between-it-and-the-real-machine).

**Joint model scaling and filtering are not available `robotd.toml` inside, changing toml is useless**
Phenomenon: on 2026-10-13 `robotd.toml` Change `action_scale`Several sets of comparisons were made between (1.0, 0.8) and head and leg filtering, and all conclusions were later invalidated.
Reason: kissqy’s joint model (`scale_use = joint_uniform`) Use your own in the model package `deployment-execution.json`(The version installed in R17 is scaling 0.9, head 0.5, and legs 0.7; the same model in V164 is written as scaling 1.0), robotd then multiplies the voltage compensation (about 7.4/voltage); those values in toml are only effective for other models.
→ Before changing, confirm where the parameters take effect: see `robot.busStatus` → `loaded_models.walk.runtime_execution_profile`, that is the value actually used by robotd. If you want to change the joint model, change it in the package. `deployment-execution.json`, restart robotd after unloading.

**Before rubbing on the ground, first figure out which foot and which part is lower. Don’t rush to adjust the zero position or adjust the left and right legs separately.**
Phenomenon: 2026-10-14 The duck rubs the ground when walking, especially the left foot. At first I thought it was because the fuselage was tilted to the left, the IMU was inaccurate, or the zero position was inaccurate, so I wanted to adjust the left and right legs separately.
Reason: Press the IMU to straighten the fuselage and calculate the ground clearance (`tools/gait-analysis/foot_clear.py`), **Both feet are only raised half of the simulation**(3~6 mm vs. 11~12 mm): The model should have its knees straight when supporting the ground, while the real machine should always be bent (the servo parameters are the same as the 1910, and the difference lies in P, torque limit, weight and other conditions). The left foot appears to be more sloppy because its toes point down when stepping (the heel of both the right foot and the simulation is the lowest), and when the right leg rests on the ground, the body falls forward 1.5° more; both of these points are only available after D is changed to 0. The IMU roll has been compensated; the joint zero position is consistent in the front and rear directions, left and right, and the difference between the two feet in the left and right directions is about 1.6°~2.6°, which has not been checked yet.
→ Use a script to figure out "which foot, toe or heel, which joint, how the body moves" first, and then change the parameters. If it is related to D, try another set of D first; if the servo reading cannot be seen (the foot is not flat, the machine is loose), use side slow motion and hand touch to check. Note that a 1° offset of the IMU zero point will cause a difference of about 2 mm between the two feet in the calculation. Calibrate the IMU first and then compare the left and right. See details [10-13 Night flight record §7](docs/HD1910-20261013-night-power-loss-servo-D-and-foot-drag.md#7-rubbing-the-ground-both-feet-are-only-raised-half-of-the-simulation).
**Supplementary (10-14 daytime)**: After the simulation is aligned with the real machine's motion scaling (about 0.83), head and leg filtering, and kissqy's training weight (820 g), the knees on the ground are close to the real machine. Most of the "knee cannot be straightened" seen in the simulation can be explained by these conditions (see "Align the conditions before comparing the simulation with the real machine" above); in the simulation, scaling from 0.83 to 1.0 can lift about 3 more points. mm, the joint scaling on the real machine is changed to 1.0, and when multiplied by the voltage compensation, it only adds 11% (the simulation adds 20%). According to linear estimation, the effect is only about half of the simulation, and it is still worth trying. I also checked that the two feet in the left and right directions are not coplanar: the two hips roll outward and are different every time, as if they are being pressed by the body weight (speculation; see "Servo/Calibration"). See details [10-14 daytime recording](docs/HD1910-20261014-daytime-simulation-diagnosis-and-relaxed-parameters.md).

**BNO085 My posture jumps randomly when walking: the root cause of "falling after taking two or three steps"**
Phenomenon: From 2026-10-12 to 10-14, the model stood firm after taking over, but fell down as soon as it pushed the joystick and took two or three steps; changing the soles of the feet, adjusting the servo D, adjusting the filter and zoom were all useless. The more grip your feet have on the ground (tape → silicone) and the harder the servo, the faster you will fall.
Reason: The posture (game rotation vector) fused by the BNO085 chip itself jumps 20 to 60° in 20 ms when walking (the starting point of the attack is about half before and after landing), and the chip's gyro only rotates 1 to 2° at the same time. The model saw the direction of gravity jump and thought it was falling. As soon as it was corrected, it actually fell. Jumps account for 1.9% (tape) to 23-32% (silica gel, P5) of the frames when pushing the joystick to walk; the first attack occurs at a median of 1.8 s after starting, which happens to be "walking two or three steps"; about 80% of falls occur while walking, and jumps occur within 1.5 s before falling (there is no baseline, only for reference). The gyroscope itself is believable: the angular velocity related to the quaternion derivation is 0.97 to 0.99, and the forward kinematics of the legs are also on the side of the gyroscope. The length of the quaternion raw value is normal and it is not a bad read by I²C. We can't see why the chip jumps internally. We speculate that the impact of the footfall messed up the accelerometer calibration.
→ If you don’t believe the attitude of the chip, use the chip’s gyroscope to score points yourself: robotd’s `[trunk_imu] bno08x_fusion = "gyro"`(The build at that time was from `hd1910-v167-gyro-fusion` branch, the default is still `chip`. See the switching and on-boarding process.[Gyro Fusion Record](docs/HD1910-20261015-IMU-jitter-root-cause-and-gyro-fusion-hardware-test.md), **Don’t use nano or sed to press keys by hand**). Actual measurement on the night of 10-15: push the joystick for 9 seconds in chip mode and it fell twice; push the joystick for 60 seconds in gyro mode and not fall once; stay in walk mode for more than 10 minutes (60 seconds of pushing the joystick) and fall only once. The chip still jumped 745 times, and the model did not jump along the way. I didn’t do a complete rotation comparison. The user saw it on site and decided to use gyro directly. See the complete process [10-15 records](docs/HD1910-20261015-IMU-jitter-root-cause-and-gyro-fusion-hardware-test.md).

**After adjusting the parameters for three days in a row, it is better to first check whether the data is correct; check the differences one by one with people who have experienced it.**
Phenomenon: From 10-12 to 10-14, we adjusted the soles of the feet, the servo D, filtering, and scaling. For the simulation, every time it seemed to be "a little better, but not as good", and we were ready to retrain the model.
Cause: The problem is not with these parameters. Someone in the group used the same servo, the same kissqy model, and "P5 D0, everything else is the default" and it ran smoothly. This means that there is no problem with the servo and the model itself. The problem lies in the differences between us and him (IMU chip, power supply, weight, soles, machinery). The real clue is a "physically impossible" phenomenon: the top does not spin very much, but its posture jumps dozens of degrees.
→ First list the differences with the runner, one by one (weight 806 g vs. training 820 g, excluded; change the parameters to the same as him, still fall; the remaining IMU is the most suspect). Then use the self-consistent check of "the gravity of the previous frame + the gyro extrapolation of this frame for 20 ms, and the gravity difference from this frame > 5°" to find out which sensor is lying. The new algorithm will be run in shadow first (only accompanied by running, not released), and the real machine data will be confirmed to be OK before switching. Criterion and segmentation statistics script:[`tools/radxa/onboard-analysis/`](tools/radxa/onboard-analysis/) of `judge_block.py`, `ab_blocks.py`.

**The ruler used to judge jumps can also be deceptive: the gyroscope in the video passed the three-point median, one frame later than the posture.**
Phenomenon: In the chip shadow section at night 10-15, the gyro fusion section "jumped more than 5°" 5 times according to the original caliber, 4 times within half a second before falling, and 1 time when the push rod just stopped and the body shook violently. According to the gyro mode, the release path simulation is 0 times, but the maximum is 3.75°, and the margin is only 1.25°. The original rule "return the chip after 1 occurrence" may be triggered by the fall itself at any time.
Reason: in the video `imu.gyro` Passed the three-point median, one frame later than actual;`imu.fusion.fused` Didn’t pass the median. Extrapolating the angular velocity one frame later, when the body rotates 130 to 640° per second, there is a difference of 5°. Those 5 frames of fusion are all "rejecting" the chip (only gyro integration is done, it is impossible to jump in a full step), and the angle between the two frames of the fused quaternion is consistent with the 100 Hz original gyro integral (within one reported alignment). The extrapolation uses the next frame's gyroscope instead, which is 0 times.
→ The extrapolated angular velocity should be aligned with the attitude delay: the path seen by the model (`safety.gravity`, also exceeds the median value) is matched with the gyroscope of this frame, and the original value is merged with the gyroscope of the next frame. The stopping rule is divided according to the fusion judgment: ±2 frames before and after the jump. `realign_long`, `realign_gap`, `fallback`, `follow`, will be returned after 1 time; only acceptance, rejection, speed limit pursuit, tilt ≥30° within 1 s before the fall or the previous frame will not be counted, and the remaining ≥3 times for each segment will be returned. The IMU reads the card for a while (a few frames are not updated, and one frame catches up during recovery), which will also be regarded as a soft step, so you need to look at it one by one. see [10-15 Records §5.5](docs/HD1910-20261015-IMU-jitter-root-cause-and-gyro-fusion-hardware-test.md#55-stop-rule-the-jump-ruler-will-give-false-alarms-when-falling).

**After the IMU is repaired, the steering is very weak: the joints only follow half of the target.**(not yet resolved)
Phenomenon: After the gyro mode can walk stably at night 10-15, the right joystick turns: turning in place is only about a quarter of the command (58°/s, only turning 15°/s), and turning while walking basically does not turn (61~79°/s, only turning −4~11°/s, and once turning reversely).
Reason: Comparing the model target and the actual servo: hip yaw to 57~95%, hip roll 31~56%, knee 48~55%, hip pitch 45~67%. The legs are only halfway swung out, and the feet cannot be lifted up or turned in the air; the full silicone soles cannot be twisted even if they are placed on the ground (presumption). The steering has only been measured in gyro mode; according to the code, the angular velocity used for steering in both modes is the original value of the chip gyro, so it is inferred that it has nothing to do with the changes in the IMU; it is also inferred that this is the previously mentioned "knee only swings half way", which was previously covered by the IMU jump.
→ Only change one thing at a time: first ask the person who has passed the test whether the steering works well and what material the soles of the feet are made of; then try the action scaling 0.9 → 1.0; try the servo P 5 → 6, 7 again; change the 10 A power supply and compare again. Use the same method to measure each time: turn left and right in place for 3 seconds each, turn several times while walking, and compare the actual rotation speed and joint following ratio.

## Tools

**After the STM32G0 blank chip is burned for the first time, the program does not run and stops at the Bootloader that comes with ST.**
Phenomenon: The CubeProgrammer programming and readback verification have all passed, but there is no movement in the program after reset: there is still a power-on random value in the RAM, stop the CPU and look at the PC = `0x1FFF…`(Bootloader in the system storage area, register R6/R7 is USART1/I²C1, scanning the interface and waiting for someone to flash the machine). Reason: Check whether the first word of Flash is empty when G0 is powered on, and the result exists `FLASH_ACR.EMPTY`, **Only updated on power-up (option byte loaded)**; Power on an empty chip with EMPTY=1. The software reset after burning does not recheck, and the chip is thought to be empty.
→ **The empty chip is burned out for the first time, and the power is turned off and restarted.**. Pressing the reset button (NRST) does not recheck, it is useless. If you burn it again in the future (Flash is not empty), you will not have this problem (2026-09-22, imu_to_dxl first board).

**The 20-pin port of ST-LINK/V2 is not the same for every manufacturer. GND only recognizes pins 12/18/20.**
In the official definition of ST, pins 4/6/8/10 are also GND, but in some versions (such as those with UART/SWIM), pins 4/6/8/10/14 are UART-RX, UART-TX, BOOT0, SWIM, and SWIM-RST on the debugger side. According to the official table, connect GND to pin 4, which is equivalent to connecting the target board ground to the serial port of the debugger. In addition **Pin 1 TVCC only measures voltage and does not supply power**;some versions **Pin 19 VDD will go out to 3.3 V**.
→ SWD only connects four wires:**1 TVCC, 7 SWDIO, 9 SWCLK, 20 GND**; When the board is powered by the bus, pin 19 should not be connected, and the two circuits should be paralleled. After connecting, the ST-Link repeatedly disconnected ("Device descriptor request failed" in the device manager). It is probably because the wiring has pulled down its power: first plug in the ST-Link separately to confirm that it is good, and then connect the board.

**Keil is too old to program CMSIS 6 projects:`cmsis_clang.h` Not found**
MDK 5.24 comes with Arm Compiler 6.7; CMSIS 6 `cmsis_compiler.h` Request `__ARMCC_VERSION >= 6100100`(6.10.1), if the version is not enough, just treat it as a normal clang and find one that does not exist at all. `cmsis_clang.h`.
→ Install MDK 5.4x (5.41 with 6.22; without a license, it is the 32 KB limited Lite version, 10 KB of this firmware is enough). Device package `Keil.STM32G0xx_DFP` You have to install it yourself in the old version of Keil.

**URT-2 If you power on the servo first and then plug in the USB, the bus will not work.**
Phenomenon: All 15 do not respond, only the broadcast ping can receive a few bytes of all 0s; the multimeter bus S-G is only 2.1 V (normally around 4.5 V); when the USB is not plugged in, there is an inexplicable 2.1 V on the 5 V pin header of the board. Board unplugged and servo unloaded S–G is good 4.5 V again. The reason is that the logic power of the board only comes from USB. The servo first pulls the bus to 5 V, and the board is not powered yet. The current pours from the S pin into the 5 V rail of the board. When the USB is plugged in again, the level conversion part is already stuck in a semi-dead state, pressing the bus at 2.1 V.
→ **Sequence: Plug in USB first, then power on the servo**. If it's reversed, disconnect both sides and start again. Don’t rush to suspect that the S/G is plugged in backwards or the board is broken (I spent an hour on this on 2026-09-17).

**VS Code’s Markdown Editor extension does not display HTML images**
README for `<table><img>` For the two-column card, the extension does not parse the relative path in the bare HTML, and the image is completely empty. GitHub is good.
→ Use VS Code to preview (`Ctrl+Shift+V`).

**on Windows `core.autocrlf=true` Will destroy the binary file**
Most of the PDF headers are ASCII, and git automatically detects and misjudges them as text. During checkout, LF→CRLF conversion is performed, and the file is directly damaged.
→ `.gitattributes` Lip handle `*.pdf *.stl *.step *.png` Wait for all statements `binary`.

**When GitHub issues a Release `--target` Short submission number will fail; attachment name should be in Chinese**
Phenomenon: 2026-10-20 `gh release create … --target 36854c7` Report `Release.target_commitish is invalid`; The name of attachments with Chinese file names will be changed after uploading.
Reason: API only recognizes the complete 40-digit commit number or branch name; attachment names only retain ASCII.
→ `--target $(git rev-parse HEAD)`; English name for attachment (`microduck-replica-Date-licenses.txt`), the Chinese description is written in the main text of the release page.

**If Markdown tables are placed in two columns of cards on the home page, the entire column will be damaged.**
Phenomenon: On 2026-10-20, a board comparison table was added to the README electrical card. After pushing it up, the mechanical and algorithm columns disappeared.
Reason: The card is `<table><td>` Forget it, put a Markdown table inside. When GitHub renders, the nested table will mess up the outer layer.
→ Only use the list in the card; use it first when changing the homepage `gh api markdown` Please review the rendering and browser screenshot before pushing.

**When using Python to modify text on Windows, line breaks will quietly become CRLF.**
Phenomenon: 2026-10-12 using Python on Windows `Path.write_text` For kissqy branch `voice-setup.py` Changed 3 lines of comments, after submission `git diff --stat` Display the entire file with more than 150 lines changed.
Reason:`write_text` By default on Windows `\n` written as `\r\n`; of that repository `.gitattributes` Yes `-text`, git does not perform newline conversion, and CRLF is submitted as it is. open `core.autocrlf=true` The repository will be converted back to LF when submitted. It cannot be seen, but the workspace file has changed.
→ Write when modifying files in Python `open(p, 'w', newline='')`, or read and write by bytes; take a look before submitting `git diff --stat` Does the number of lines match the actual changes?`file file name` Can tell if it is CRLF. Submit was used that time `d1dcfa6` Change back to LF.
