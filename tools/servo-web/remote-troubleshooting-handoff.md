# Remote inspection and handover: servo physical examination, No. 21, folding calibration

Show it to Claude Code on another computer, and people can follow it. Start Claude Code in the project directory. The first sentence says:

> Read first tools/servo-web/remote-troubleshooting-handoff.md, Walk me through the process inside.

## Your (AI) role and rules

**Scene**: This computer is at a colleague's place, and the duck (15 Feetech HD-1910) is connected to this computer. The person sitting in front of the computer is the project owner, and the remote desktop is connected; the person working next to the duck is the colleague, who may not necessarily be able to see the screen.

**You lead the process and take it one step at a time.** Explain three things clearly at each step:

1. What to ask colleagues to do: use words that the host can directly explain
2. What command did you run yourself?
3. See what is normal and what is not normal

Wait for the owner’s reply before continuing.

**Rules**:

1. The entire process is in Chinese, including summary.
2. Sections 1, 2.1, and 2.2 are read-only.**Before writing EEPROM, turning on torque, and letting the rudder move**, first explain clearly what will happen and how to withdraw, and wait for the owner to clearly say "yes".
3. Don’t use FD’s “Midpoint Calibration”: it will only treat the current position as 2048, and clicking the zero point in a non-stretched posture will be wrong.
4. No code changes, no commits, no push. Any code problems found will be recorded in the record and the owner will take them back for processing.
5. What is done and read at each step is appended to `tools/servo-web/logs/Remote troubleshooting-Date.md`. If there is an error, please indicate which step it is stuck at and post the original error report.
6. The serial port can only be used by one program at the same time. run `servo_report.py` Turn off the debugging station before (`server.py`) and FD.

## 0. Prepare

**AI does it itself:**

- `git pull`, confirm two things:
  - `tools/servo-web/server.py` inside `VERSION` is from 0.15. 0.15.0 Before turning on the torque, the target will be aimed at the current position; in the old version, if the torque is turned off and then turned on, the servo will rush over.
  - Yes `tools/servo-web/servo_report.py`.
- `pip install -r tools/servo-web/requirements.txt`
- List serial port:`python -c "import serial.tools.list_ports as l; [print(p.device, p.description) for p in l.comports()]"`

**Ask colleagues to do:**

- **URT-2 plug in USB first, and then power on the servo.** If reversed, the bus level will be stuck at 2.1 V, and no one can be scanned.
- Tell me about the power supply: battery or power supply, how many volts. If the power supply can limit the current, it is limited to 2 A.
- Turn off FD.

## 1. Physical examination of the whole machine (read only, all 15 pills are connected)

```bash
cd tools/servo-web
python servo_report.py --port COMx
```

Sum the terminal output and `logs/Physical examination-*.md` The red item inside tells the owner. Highlights:

- How many are online? Are you here on the 21st?
- Unloading condition 19: Overheat (4), overcurrent (8), overvoltage (1) are turned on or not. Generally, there are only 4 before leaving the factory.
- Is status bit 65 on?
- Extremely large offset (more than 200 steps)

Unable to scan: Check the wiring and power supply first; if you suspect the ID is wrong, add it `--scan-all`.

## 2. No. 21 (left hip roll)

**Background**: When a colleague was debugging with FD, something happened on the 21st. The steering wheel could not be turned after the power was cut off. It was suspected that it was burned. The factory overcurrent protection is turned off by default, and only overheating (80 °C) is turned on. When the rotor is blocked, it will always draw high current, and it may break before the overheating protection is activated.

### 2.1 Compare the feel first (without powering on)

Ask your colleagues to cut off the power and use the same force to tighten the steering wheels of No. 21 and No. 20. HD-1910 has a reduction ratio of 1:320, and even a good servo cannot be turned even if the power is turned off.

- No. 20 can’t be tightened: the feel cannot explain the problem, so continue to test.
- No. 20 can be twisted, but No. 21 will not move: there is a high probability that the gear is broken and stuck, or the joint is pinned.

### 2.2 Read alone

Ask a colleague to remove No. 21 from the leg (at least unplug the wires of other servos), connect only one of it to the bus, and then power on.

```bash
python servo_report.py --port COMx --ids 21
```

- **PING failed**:Run again `--scan-all`, the ID may have changed. If it still doesn't work, the driver is probably burned out. That's it for now. Make a note of it.
- **OK**: See which bit of status bit 65 is on, 19, temperature, current, voltage.

### 2.3 Move slightly (the owner’s consent is required)

Only those who can read 2.2 can do it.

```bash
python server.py --port COMx --ids 21
```

The owner opens it in the browser http://127.0.0.1:8080：

1. "Single operation → Write register" select 48 (torque limit), value 300 (= 30%),**Uncheck "Unlock Write"**. 48 In SRAM, power is restored upon power outage.
2. Hook up torque. 0.15.0 will first aim the target at the current position and will not move.
3. Drag the slider to one side about 50 degrees (about 4°) to see the yellow wire and current.

How to judge:

| Phenomenon | Conclusion |
|---|---|
| Can follow | The servo itself is good, but the problem lies in the joint mechanism (assembly is stuck, hitting the limit) |
| There is current but no rotation | Gear stuck |
| No rotation even if there is no current. | The drive or motor is broken |

After turning off the torque, turn off the debugging platform. To get a new one on the 21st, see the end of section 4.

## 3. Protection settings (the owner’s approval is required)

If 19 is missing overcurrent and overvoltage in the physical examination, press step 5 of "Debugging Record" to open:

- Value = original value + 8 + 1 (add whatever is missing). The factory setting is 4 written as 13.
- Overload (32) should also be turned on (factory 4 → 45), ask the owner.

Method: "Single Operation" on the debugging station → Select the servo → "Write Register" select 19 and fill in the value.**Check "Unlock Write"**(EEPROM), click to write. The page will be read back for verification. Write one by one. You can also check the overcurrent and overvoltage protection on the FD programming page and save it.

After finishing writing, turn off the debugging platform and run the physical examination again to confirm that there are no red items.

## 4. Folding calibration (the owner decides whether to do it or not, and whether to do it today)

**Premise**: 15 are all online, there are no red items in the physical examination, and the debugging station starts at 0.15. See details [README](README.md) One-click calibration and "Can shrinkage be used as calibration reference" section of "Debugging Record".

1. All torque off, duck on the flat table. For 3D overlay, select "Fold for Calibration" and follow the instructions.
2. Put it in this order. Where the knees meet is related to the angle of the hips, so determine the hips first:
   1. hip yaw, roll, straighten: legs not splayed out, not spread out
   2. Hip pitch: Use a square ruler to swing the thigh perpendicular to the torso
   3. Ankle 0°: The sole of the foot is at right angles to the calf
   4. Fold your knees inward until your ankles just touch the servo on your thighs and stop. Don’t push hard.
   5. Check the hip again with a square ruler
   6. Neck erect, head straight forward, not tilted, mouth closed
3. Select "Official folding (head and neck straightening)" as a benchmark, select all 15, and click "One-click calibration".
   - The normal difference in the confirmation box is a few degrees.
   - If the difference is more than 30°, stop first and identify the reason: the steering wheel was turned half a turn when installing (calibration as usual), or the ± setting is reversed (check first: turn off the torque and use your hand to see if the 3D is turning to the same side).
4. After calibration, the readings should be 22/23 = 1025, 12/13 = 3071, and the remaining 2048.
5. Spread the legs with your hands, support the duck, and turn on the torque (it won’t jump). The official posture point is "zero", transition for 3 seconds, hold it and look at it:
   - The legs are in a straight line, the soles of the feet are perpendicular to the calves, the left and right sides are symmetrical, and the head is looking straight.
   - One or two degrees off: Adjust the torque with the slider, click "Calibrate this one", and select "Zero 2048" as the reference. The most likely areas to adjust are the ankle and hip rolls, which are set by eye when folded.
6. Click "Stand" to see if the stand is stable and the left and right pairs are asymmetrical.
7. After powering off and on again, the same posture reading remains unchanged, indicating that the offset is written into the EEPROM.

**If the servo is replaced on the 21st**, complete the following steps before calibration:

1. Only new servos are connected to the bus, and the "Change ID" of the debugging station is changed to 21
2. Go to 2048
3. The steering wheel should be installed in the direction of the joint straightening. If the teeth are not aligned, take the closest one.
4. Turn on overcurrent and overvoltage protection (Section 3)
5. Reinstall the rear core on the leg ±: Turn off the torque and break it with your hands to see the 3D steering

## 5. Closing: What to take home?

Tell the master to copy these back:

- `tools/servo-web/logs/Physical examination-*.md` Same name as `.json`
- `tools/servo-web/logs/Remote troubleshooting-*.md`: The process of your memorization
- `tools/servo-web/logs/servo-web-*.log`: Debug bench log, every step of calibration and register writing is in it
- `tools/servo-web/calib/` Newly added files in: Calibration backup, use for undoing

Finally summarized in Chinese: Conclusion on the 21st, which chips have been modified for protection, whether calibration has been done, and what is left that has not been done.

## Attached: Quick background check

- **ID**:20–24 left leg (hip yaw/roll/pitch, knee, ankle), 30–34 neck pitch, head pitch/yaw/roll, mouth, 10–14 right leg. 1 Mbps, single wire half duplex, URT-2.
- **Direction**: 15 all −1, verified by real machine on 2026-09-20, exists `directions.json`.
- **zero point**:Official 2048 = Standing with legs straight (MJCF joints all 0). Official code and strategies without compensation.
- **Register**:

  | Address | Content |
  |---|---|
  | 19 | Unloading conditions: 1 voltage, 2 magnetic encoding, 4 overheating, 8 overcurrent, 32 overload |
  | 65 | Status bit, the same set as 19 |
  | 28–29 | Protection current, ×6.5 mA |
  | 38 / 35 / 36 | Overcurrent protection time/protection time/overload torque (%) |
  | 13 | upper temperature limit |
  | 9–12 | Min/Max angle limits |
  | 31 | Position offset, BIT15 = negative |
  | 48 | Torque limit, 1000 = 100%, SRAM |
  | 63 / 69 | Current temperature / current current (×6.5 mA) |

- HD-1910 (firmware 3.46) does not recognize the neutral calibration of "Torque switch writes 128", and the debugger uses 0x0B.
