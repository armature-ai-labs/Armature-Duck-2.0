# Early morning of 2026-10-12: The first unit was replaced with kissqy complete set (official 0.15.1 + R17 + I²C IMU)

**one sentence**: The first one without reburning the card. The official 0.15.1 and kissqy R17 were remotely installed on the original card. We replaced it with the robotd that we added "IMU connected to the motherboard I²C". The BNO085 was read through on the real machine, and the 15 servos responded at 50 Hz. Duck uses his program **HOME stands in the official stance, and the model remains in place for 10 seconds after taking over.**, the fuselage tilt decreased from 6.6° to 3.3°. The web joystick did not move. The reason was that the motherboard was overheated and the CPU was pushed to 408 MHz. The Python path of the web joystick had no time to respond. The user shut down the computer to cool down and left walking until the heat dissipation was resolved.

This document is written for both humans and AI: each step is written with reasons for doing so, and the numbers come from that night’s log. See you last night (running the same model with your own Python runner) [10-11 actual measurement on computer](HD1910-20261011-kissqy-walk-hardware-test.md).

---

## 1. Why change to his complete set?

10-11 I used the Python runner I wrote to run the kissqy model. Even after the rhythm, power supply, direction, and servo parameters were all eliminated, it still couldn’t produce a continuous gait. The remaining difference was all in the running layer. kissqy demonstrated his whole set in the group and it went very smoothly, so I decided:**I no longer install my own set on the robot, but directly use kissqy’s complete set to only make up for what it lacks.**.

He lacks the same thing: his program only recognizes hanging in**Servo bus**The IMU board (ID 200) on our machine is **BNO085 module connected to mainboard I²C**(`/dev/i2c-4`, address 0x4B). This part of the code is in the local branch `hd1910-trunk-imu-i2c` It’s written down, and after two rounds of review, this is the first time it’s been put on a real phone.

## 2. What was originally on the card and why was it not reset?

The original plan was to replace the card with a new one, but after looking at it remotely, I found it was unnecessary:

| Project | Actual situation |
|---|---|
| System | Armbian 26.2.1 trixie, the 64 GB card only uses 2.2 GB, and no error is reported when reading the card. |
| Official operating program | None installed (neither robotd nor updaterd) |
| extra | `microduck-servo-web.service`(Automatically start at power on) and `/home/duck` servo-web, Python runner, records under |
| Startup configuration | Rysa U-Boot + `extlinux.conf`, overlay already exists `uart2-m0`(servo serial port),`dwc3-peripheral`, `i2c4-m0`(IMU) |

`i2c4-m0` It was added for BNO085 at the end of September, but it had to be added again if the fever was severe. So just install it on this card. Before taking action `/home/duck` and `/etc`, `/boot/extlinux` Package and backup to computer (`home-duck.tar.gz` 91.6 MB, `etc-boot.tar.gz` 0.4 MB), if there is a problem, you can put it back as it is.

## 3. Installation process (in order)

### 3.1 Stop servo-web

`systemctl disable --now microduck-servo-web`. It occupies the servo serial port, and only one of robotd can be used. The service file is still there, it’s time to use it `systemctl start` That’s it, it just won’t start automatically at boot.

### 3.2 official 0.15.1: fixed version, installed with local files

- **Why fix 0.15.1**: kissqy’s R17 is official `daemon-v0.15.1`(Submit `1fa8438`) modified from above. The official version had been released to 0.16.1 (10-07) at that time, and the official `install.sh` Can only pretend**Latest version**.
- **How to fix**: used on the computer `gh release download daemon-v0.15.1` Download 6 release files and transfer them to the mainboard; `install.sh` Copy to `install-local.sh`, only change two things: write the release label as `daemon-v0.15.1`, `updaterd install` Add `--from <local directory>`. Signature verification is performed as usual, and after installation, the updaterd used for startup and the file in the release package are compared to see if they are the same. Specific changes:

  ```sh
  # 1. put updaterd install Change that line to load from local directory
  GITHUB_TOKEN="$TOKEN" "${tmp}/updaterd" install --from "${DUCK_LOCAL_RELEASE}" \
      --config "${CONFIG_DIR}/updater.toml" $force_flag
  # 2. End of file main "$@" Added before: Release label is hard-coded and used for startup. updaterd Copy from local
  resolve_bootstrap_asset() {
      RELEASE_TAG="daemon-v0.15.1"
      BOOTSTRAP_URL="${DUCK_LOCAL_RELEASE}/updaterd-bootstrap-aarch64"
  }
  fetch_asset() { cp "$1" "$2"; }
  ```

  Run:`sudo env DUCK_REF=daemon-v0.15.1 DUCK_LOCAL_RELEASE=<Directory for publishing files> sh install-local.sh`.
- **First failure**: The preparatory steps before installation are to download ONNX Runtime 1.28.0 (the inference library for running models, produced by Microsoft) from GitHub. The direct connection to the motherboard will time out in 90 seconds. Temporarily add a computer proxy to root's curl (`/root/.curlrc` write `proxy = "http://192.168.0.100:7890"`), 8.1 MB downloaded in two seconds; deleted after installation.
- **Where is the slowness?**: The preparation step also uses apt to install system packages such as GStreamer and camera library, which takes up 8 and a half minutes.
- **Result**: updaterd, robotd, configd, btd, padd, mediad are all 0.15.1 and running. robotd reports "There is no robot on the servo bus" because the official original version only recognizes Dynamixel servos and cannot read Feetech. This is expected.
- **Turn off automatic upgrade**: `/etc/robot/updater.toml` Inside `auto_apply` from `"mandatory"` Change to `"off"`, lest it one day raise 0.15.1 to 0.16 and replace the foundation that kissqy relies on.

**Two official scripts that were intentionally not run:**

- `setup-board.sh`: Its audio step will apt install Armbian's vendor kernel package and put `/boot/Image`, `dtb`, `uInitrd` Point to new kernel. This board requires Resa's U-Boot to boot (see [Trampling records · Motherboard](../TROUBLESHOOTING.md#motherboardhatcamera)), changing the kernel remotely may cause the computer to fail to boot. Although there is an audio chip on this HAT, to use it you need to replace the vendor kernel and compile the driver. Since you don’t need sound when walking, you can’t turn it on yet. Several other things it needs to do (server serial port overlay, serial port console give way) have already been done on the card.
- `migrate-network.sh`: Switch the network from netplan to NetworkManager, only available for Bluetooth configuration. If the WiFi is disconnected and the network cannot be connected remotely, don't switch it off yet.

### 3.3 kissqy original version R17: Install the original version first and confirm the baseline

Do not install the modified version directly, install its original version first. `Microduck-Robotd-FT6-R17.tar.gz`(from `Microduck-Firmware-R17-v1.0.146-Public.zip` Unwrapped, inside the bag `SHA256SUMS` All verifications passed), so that if there is a problem, we can tell whether it is his or ours. The installation method is the same as "System Maintenance → Upgrade" in his central control: unzip and execute `sudo bash Microduck-Robotd-FT6-R17/service.sh upgrade`.

1. **Stuck in audio settings**: `alsactl store aic3104` Exit code 19. There is no aic3104 sound card in the system: the audio chip on the HAT depends on the official `setup-board.sh` The audio step (vendor kernel + driver) can be enabled. We did not run it, so we only have HDMI sound cards; the same is true for boards without HAT installed. His installation script defaults to this sound card. Fixed in branch (submit `790b45d`): If this sound card is not available, the audio settings will be skipped, nothing else will be left, and the test will be added.
2. **After installation, it gets stuck at "Feetech ID 200 No Response"**: His program must first read the IMU board on the bus before going down. The first one didn’t have this small board, and this was exactly what needed to be made up for.
3. **He copied the calibration of his prototype into this machine**: When the machine does not have a calibration file, the installation script will**The zero position of his prototype**Write the calibration of the local machine, mark it as "Calibrated", and also display "Movement Ready". The zero position of his prototype ranges from 1372 to 2176, with positive and negative directions (for example, the zero position of head ID 33 is 1599); ours has been calibrated with servo-web, and the zero positions are all 2048, and the directions are all −1. Apply force according to its value, and the joint will rotate to the wrong angle.

### 3.4 replaced with our version + equipped with IMU

**Installation package**: Unpack his original package in WSL, replace 6 files and recalculate `SHA256SUMS`, then package (`Microduck-Robotd-FT6-R17-imu.tar.gz`, sha256 `6c4de6db…`). Replaced by robotd (`618028ac…`), robotctl(`f1bfc8e4…`), and `calibration-config.py`, `rebuild-config.py`, `runtime.py`, `voice-setup.py`. The remaining files, models, and ONNX Runtime are byte-for-byte identical to the original.

**Configuration**:at `/etc/robot/feetech-ft5/robotd.toml` Add the following paragraph at the end and use the same `service.sh upgrade` Installation:

```toml
[trunk_imu]
source = "bno08x"
i2c_device = "/dev/i2c-4"
i2c_address = 0x4B
```

**Result**(Debug mode, no power):

- `trunk IMU: BNO08x identified part=10003676 version=(2, 6, 6) build=193`:BNO085 is read through on a real machine. This is the first time that the reading code we wrote has touched a real chip;
- All 15 servos respond, control cycle 49.99 Hz;
- About 1.7% of the cycle IMU data is "out of date" (48 out of 2878 frames exceed 50 ms). They are all single frames. When the official control loop encounters a read failure, the previous frame will be used, up to 3 frames (60 ms). According to the design, it will not affect walking. The reason has not been investigated yet, but it may also be related to frequency reduction.

**Calibration**：kissqy The formula for calculating joint angle is `angle = (Reading − Zero position) × Direction × 2π/4096`, exactly the same as servo-web. So change all 15 joints to zero position 2048, direction −1, and use his `calibration-config.py copy` Write (his prototype file is backed up on the motherboard `/home/duck/r17/`). After writing, convert the joint angles according to the new calibration: the left and right sides are symmetrical, most joints are near HOME, and the two knees are bent at about 83°, which is consistent with the appearance of a duck sitting down after unloading force.

### 3.5 Confirm IMU installation direction

His program does not allow upforce or HOME before the IMU direction is confirmed. This level was set according to his rules when we wrote I²C support. There are two steps to confirm: when the fuselage is upright, the distance from vertical is no more than 5°; then lower your head 15-30° forward, and the tilt direction should be toward the front.

- **You can’t do it with your hands on a soft duck**: The first reading is 15.2° from vertical (about 13° forward and about 8° left). The legs of a weak duck are weak and difficult to straighten and stabilize.
- **Change to stand up first and then take the test**: Click "Standing" on the servo-web page. This set of angles is exactly the same as the official HOME (hip ±26.2°, ankle ±26°, neck and head 20°, converted to servo readings one by one). After the duck stands on its own, read the acceleration of BNO085 from servo-web and follow the default installation direction (`[0.5, 0.5, 0.5, 0.5]`, the sensor X is facing left, Y is facing up, and Z is facing forward) Calculate:

| Posture | away from vertical | Bow forward | Around | Description |
|---|---:|---:|---:|---|
| HOME Stand by yourself | 4.95° | 4.81° | 1.15° to the right | 46 frames, jitter 0.41°, acceleration module length 1.017 g |
| The user tilts the whole duck forward | 21.07° | 20.94° | 2.22° to the right | Relative standing change 16.2°, direction forward 3.9° |

Both items meet his criteria (standing ≤5°; leaning forward ≥12°, and the direction is within 20° straight ahead), indicating that the module is installed correctly according to the default direction.**Because robotd was not running at the time, this time it was manually `[imu_mounts.bno08x] quat = [0.5,0.5,0.5,0.5], verified = true` Written into the calibration file, without using robotd `verify-imu` Command.** The judgment criteria are the same as verify-imu, but this step is completed by bypassing the program, so it is recorded here. In the future, verify-imu will be required to support "confirm in HOME stance" (see Section 6).

### 3.6 Switch to motion mode, HOME, hold

1. `service.sh enable`: Switch to motion mode (his script will mark the calibration as movable and change robotd to motion mode to start). robotd got up, but its readiness check failed because it requires the servo to be unloaded when starting, and the servo still maintains the force on the servo-web stance.**There will be no force loss when the sport mode is activated**(Debug mode startup meeting).
2. `service.sh init` Unable to send HOME: This subcommand wants to exclusively occupy the robotd lock. Robotd will only report when it is running. `another robotd owns this socket`. Its central control is via IPC socket (`/run/robotd.sock`, one JSON-RPC per line) `robot.init` Yes, just use the same method.
3. **HOME rejected**: The first time is the upper force readback timeout; the next 4 times are `ID 20: temporary P/D readback mismatch; torque-on refused`. Reason: If his program finds the servo**Already working hard**, treat it as the one you uploaded before, only check whether P/D is P5/D20, and will not rewrite it. But that's the force on the servo-web, the P/D is still 32/40, and the verification certainly fails.
4. **Release force first and then HOME**: The user holds the duck and sends `robot.relax`, sent in 1.5 seconds `robot.init`. The log shows writing to P5/D20 and reading back confirmation, upper force, and 2 seconds to go to HOME (`at the home pose`).
5. **Hold for 10 seconds**: fuselage 6.6° `robot.enable on=true`, the model takes over and stands at zero speed. The tilt of the fuselage dropped to 3.2–3.6° and remained stable. The joints were at most 6.2° from HOME (the model was adjusting its posture by itself), and no errors were reported. Send in 10 seconds `on=false`, return to HOME stance.

### 3.7 central control and web joystick

- Central control starts with the source code in the branch (`microduck-hd1910/firmware/console/`, `py -3 console.py --dashboard --feetech --open`, browser opens `http://127.0.0.1:8090`），SSH Fill in `duck@192.168.0.102`. This modification with the IMU panel is matched with the program on the motherboard. With Clash TUN turned on on the computer, the system's built-in ssh can still be connected.
- After connecting, everything is correct: 50.0 Hz stable, joint 15/15, calibrated 15/15, motion mode, torque ON, IMU online and installation confirmed, voltage 7.60 V.
- **No response when pressing Start**: The path of the web controller on the motherboard is "central control → webpad (Python, start only when used) → virtual Xbox controller → padd → robotd". The webpad has to wait for the padd to confirm that it is connected to the virtual controller before sending a button, which can take up to 0.6 seconds; when the CPU is at 408 MHz, it takes 1.7 seconds for the webpad to start. Without waiting for confirmation, this time the button is invalidated, the virtual controller is removed, and when padd is opened later, the device is gone (`Failed to open "/dev/input/event4"`). robotd has not received the activation request. kissqy's motherboard runs at 1.8 GHz and will not encounter this time difference.

## 4. Motherboard overheating (the biggest problem of the night)

| Moment | CPU temperature | Frequency | Running at the time |
|---|---:|---:|---|
| Official installed + R17 | 89–90°C | 408 MHz | medial `gst-plugin-scanner` One core is occupied (99.5%), robotd 35% |
| Stop mediad and tofd after 2 minutes | 85°C | 408 MHz | robotd |
| Central control connected, duck standing | 86.9°C | 408 MHz | robotd, central control channel |
| When checking the web page joystick | 92.5°C | 408 MHz | Same as above |

- **Why does mediad consume so much CPU?**: The camera service mediad crashed when it started and kept restarting when the camera was not connected. Every time it restarted, it had to run a GStreamer plug-in scan. The ranging service tofd does not have a sensor installed and is restarting repeatedly. Both `systemctl disable --now` Yes, connect the camera or ToF and open it again later. Netizens in the group also said that turning off unused services will lower the temperature.
- **Still hot after turning off**: The motherboard is installed in the fuselage, there is no heat sink and no wind, robotd keeps running, and the temperature slowly returns to 92°C. 408 MHz is the lowest gear, and everything slows down: the upper force readback times out, the web controller has no time to respond, and the IMU occasionally stalls may also be related to it.
- **Servo**: After powering from standing to HOME for about an hour, the maximum servo temperature rises from 40°C to 63°C.

The user shuts down the computer to cool down that night. The heat dissipation should be solved before using the machine next time. The user's thinking: The simplest thing is to open a few holes in the head shell or body, and part of it can be loosened; if it really wants to be loosened, the key is**Wind channel**, there must be an air inlet and an air outlet, and the fan does not have to be attached to the motherboard. In the future, if the camera, ToF and other functions are turned on, the heat will be increased, and the heat dissipation will be upgraded together at that time.

## 5. Others follow suit (IMU uses BNO085 module, HAT audio is not enabled or HAT is not installed)

1. There is a bootable Armbian on the card (this V1.12 board requires Renesas U-Boot, see[No HAT](hatless-build.md)), `/dev/ttyS2`(servo) and `/dev/i2c-4`(IMU) are all here.
2. Stop things occupying the serial port (such as servo-web).
3. Use local files to install official `daemon-v0.15.1`(Section 3.2), ONNX Runtime temporarily hangs the proxy for root's curl if it cannot be downloaded;`auto_apply` Change to `"off"`. Don't run `setup-board.sh` The audio part of `migrate-network.sh`.
4. `systemctl disable --now mediad tofd`(without camera and ToF).
5. in `/etc/robot/feetech-ft5/robotd.toml` Add `[trunk_imu]`, equipped with R17 package with I²C IMU support (`service.sh upgrade`).
6. **Change the calibration immediately**: The installation will regard the zero position of the kissqy prototype as the calibration of the local machine. Write according to your own zero position and direction `hd1910-calibration.toml`, calculate the joint angles once and make sure they match the real thing before moving on.
7. Let the duck stand at HOME (you can use the servo-web stance) and confirm the IMU direction: stand ≤5° from vertical, lean forward 15–30° and then change direction to face forward.
8. `service.sh enable` Switch to sport mode. If the servo is still receiving force from other programs, first `robot.relax` Again `robot.init`(HOME), when in HOME, the body should be within 10° vertically.
9. After the central control is connected, press Start to enable the policy (hold), and then use the joystick to move.**Don’t overheat the motherboard**, the web joystick will malfunction when overheated.

## 6. Not solved yet / Next step

1. **Heat dissipation**: Solve it first (open holes, then make air ducts for air inlet and outlet), and then test the web rocker and walking. After the temperature drops, see if the CPU can stay above 1 GHz.
2. **Web joystick**: Retest after the heat dissipation is resolved; if it still doesn’t work, consider letting the webpad be permanent, or switch to a physical controller (GameSir Nova 2 Lite). The physical controller does not use this Python path.
3. **IMU 1.7% expired frames**: Check the BNO085 reading thread to see if it is caused by frequency reduction or a problem with the reading method itself.
4. **verify-imu needs to be able to be done while standing**: Now the debug mode is unloaded as soon as it is started, and the direction cannot be confirmed when the duck is standing. Either make verify-imu available when HOME is maintained in sports mode, or add a "maintain force" option in debug mode. This time it is written manually (Section 3.5).
5. **`service.sh init/enable-policy` Not available when running robotd**(It’s different from the path taken by his central controller), I need to confirm with kissqy whether this is intentional.
6. **walking**: Not leaving yet.
7. Wait for the second unit to run through before installing it. Let the users decide whether to send the branch to our repository and submit a PR to kissqy.

## 7. Current status of the motherboard (next time the computer is powered on)

- robotd is R17 + I²C IMU version, press**Sport mode**Start, the servo is unloading; the calibration is ours (2048 / −1), the BNO085 installation direction has been confirmed,`motion_enabled = true`.
- servo-web, mediad, and tofd do not start automatically at boot; the official automatic upgrade is turned off.
- The order next time: power on → connect the central control → hold the duck, the body is upright → HOME → Start (hold) → joystick.

The original transcript of the night is on Motherboard `/home/duck/r17/`:Two installation logs,`status-*.json`, `report-*.json`, `imu-samples.jsonl`, `hold-*.jsonl`, backup before and after calibration. The official installation log is at `/home/duck/official-0.15.1/`. Copy it back to your computer the next time you boot it up and put it in `software/training/artifacts/hd1910_bench_20261012/`.

## 8. How to connect the IMU module in the future and how to dissipate heat (idea, not tested on the machine yet)

### 8.1 Don’t fly the IMU module: the ready-made port on the HAT

The first BNO085 is now connected from the motherboard’s 40-pin 1/6/27/28 pin flying wire (I2C4,`/dev/i2c-4`). There is actually a ready-made 4-pin port on the HAT (JST-SH 1.0 mm, in order 1 GND, 2 3V3, 3 SDA, 4 SCL, the same as Qwiic). The following table is based on the official KiCad project (`hardware-official/elec_RPI_Robot_HAT`, `4478fdf`) Checked with the C1 version BOM we use for board making:

| Interface | Connected to the 40-pin motherboard | Can it be used as I²C? |
|---|---|---|
| J5 | 3 / 5(I2C3) | Yes, hardware I²C. The official intention is to connect ToF (0x29). There are also onboard chips on the same line: audio aic3104 (0x18); the C1 version (the one we have) also has BMI088 (0x19 / 0x68), and the D1 version is replaced by LSM6DSV16X (0x6A). There is no conflict between the two versions of BNO085 (0x4A/0x4B); external LSM6DSV16X needs to use 0x6B on D1. To enable the official `i2c3-pihat` overlay, the price is that USB-C no longer negotiates PD (see pitfall record), in robotd `i2c_device` Change to actual `/dev/i2c-N`. |
| J6 | By default, it is connected to 7 / 29 via R18/R19 (0Ω); R16/R17 (0Ω, not attached by default) is reserved on the board and can be changed to 27 / 28 | Yes. 27/28 is the I2C4 currently used by BNO085.**Remove R18 and R19, and put 0Ω (or short circuit) on R16 and R17**, J6 will directly become `/dev/i2c-4`, there is already a 10k pull-up (R20/R21) on the board, and there is no need to change a word of the software. It is said on the Internet that "short-circuiting a few devices can be used as I²C", which should be this port. |
| J7 | 24 / 21 | This is the SPI pin with 10k pull-up, not hardware I²C. can only be used `i2c-gpio` overlay simulates I²C, and the CPU overhead and timing are not as good as the previous two. |
| J8 | 19 / 23 | Same as J7. |

The first J5 is actually empty (ToF is not connected). Suggestions:

- **Change J6**(Remove 2 0402 resistors and short-circuit 2 0402 resistors): The software does not need to be touched, just plug in the IMU and it will be as it is now. `/dev/i2c-4`, J5 can still be left to ToF in the future.
- **If you don’t want to use the soldering iron, use J5**: To change the overlay, accept USB-C without negotiating PD; in the future, ToF and IMU can be connected on the same line.

Both connection methods are just derived from the schematic diagram. You must use them first when making changes. `i2cdetect -y 4`(or corresponding bus number) Make sure you can see 0x4B, and then start robotd.

A pad-by-pad comparison of the C1 and D1 versions (onboard chip address, J6 jumper resistor, and IMU module to be installed on the torso) see [kissqy mirror R1 analysis §9](HD1910-20261012-kissqy-image-R1-analysis.md#9-connect-imu-module-to-hat-c1-old-version-we-have-this-one-and-d1-latest-official-version-comparison).

### 8.2 Heat dissipation: opening + air duct, the fan does not have to be placed on the motherboard

The HAT and the motherboard are stacked together, and the board is so full that the fan cannot be placed. User thoughts:

1. **Make holes first**: Several holes are opened on the top of the head shell and the lower part of the fuselage. The hot air goes upwards. The air enters from the bottom and comes out from the top. It can take away part of the heat without adding a fan.
2. **Make the air duct again**: The fan can be placed at any convenient location in the air duct (such as the air outlet of the head case), as long as the airflow can pass by the motherboard and can enter and exit, it does not need to be attached to the board.
3. A small heat sink is attached to the main chip to match the air duct for better effect.
4. Use 5 V for the fan power supply (pins 2, 4 and GND of the 40-pin). Do not use the 3V3 of the JST port on the HAT: that 3.3 V comes from the motherboard, has limited current, and is shared with the sensor, so the fan noise will flow through.

Reading in the same state (robotd running, duck standing) before and after the change `/sys/class/thermal/thermal_zone0/temp` and `/sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq`, see if the temperature can be stabilized below 80°C and the frequency can leave 408 MHz.
