# Where the software comes from, what we changed, and problems encountered in the upstream repository

As of 2026-10-14. Most of the software running on Duck is official from Pollen and kissqy. We patched it, changed the configuration, and added some of our own tools. This page makes three things clear:**Whose is used?**, **What did we change, where did we put the changes, and whether we pushed them or not.**, **Have you solved the problems you encountered in other people’s repositorys?**. Show it to the person taking over and their AI. The details of each item are linked to the day's boarding record or[Trampling on pit records](../TROUBLESHOOTING.md).

---

## 1. What is running on the first duck now?

| Layer | Used | Source | Have we changed it? |
|---|---|---|---|
| Motherboard system | Old card: Armbian card made by ourselves; new card: kissqy one-click mirroring R1 | Make card script [`tools/radxa/`](../tools/radxa/); Mirror [kissqy/Microduck-kissqy](https://github.com/kissqy/Microduck-kissqy) | V1.12 motherboard needs to be replaced with Renesas boot before booting (`kissqy-r1-v112.sh`) |
| Onboard runtime (robotd, padd) | kissqy’s R17 (old card) / V164 (new card), basically official 0.15.1 | Official [pollen-robotics/microduck](https://github.com/pollen-robotics/microduck) → kissqy Jiafeite HD-1910 adapter | **Added I²C IMU support**(BNO085 module), see §3 |
| Servo parameters | P3 / D0 / Torque limit 700 | R17 `servo-test-parameters.json` | is the value we measured (R17 defaults to P5 / D20), see [10-13 Night §5](HD1910-20261013-night-power-loss-servo-D-and-foot-drag.md#5-trembling-when-walking-related-to-the-d-of-the-servo) |
| Joint calibration, IMU installation quaternion | Our own target | — | Zero position is all 2048, direction is all −1; IMU 10-12 compensates forward tilt of 8.54°, right tilt of 1.78°, and 10-14 rolls back to 1.14° |
| Walking model | kissqy's "Walking + Falling Combined 9600 Rounds" | kissqy training | The model has not been changed, only the servo parameters have been changed. |
| Central control on the computer | Use kissqy central control 1.0.146 for old cards; use 1.0.164 for new cards (V164 supporting) | kissqy (personal non-commercial license) | Local patch, not released, see §3; the adjustable version on 1.0.164 has not yet been launched. |
| handle | Thor G50 Pro, S mode (Switch Pro mode) | — | See the pairing process [10-13 Night §1.2](HD1910-20261013-night-power-loss-servo-D-and-foot-drag.md#12-g50-pro-was-disconnected-from-pairing-again) |
| Training | Official [microduck_rl](https://github.com/pollen-robotics/microduck_rl); kissqy’s training control | — | HD-1910 training project is placed in this repository [`software/training/`](../software/training/)(formerly `fanhao375/microduck_rl` of `codex/hd1910-m6` Branch reserved for historical sources, see `UPSTREAM.md`) |
| Debugging and analysis tools | Written by myself | This repository [`tools/`](../tools/) | servo-web, on-camera video, gait analysis, duck-quiet |

---

## 2. Upstream repository and licensing

| Repository | Permission | What do we do with it? |
|---|---|---|
| [pollen-robotics/microduck](https://github.com/pollen-robotics/microduck) | Apache-2.0 | The source of the onboard runtime. 9-18 We are in our own fork (`fanhao375/microduck`, `feetech` branch, 1 commit, pushed), I worked on Feetech bus backend, and later switched to kissqy for more complete adaptation. |
| [pollen-robotics/microduck_rl](https://github.com/pollen-robotics/microduck_rl) | Code Apache-2.0;**3D model CC BY-NC-SA**(See [NOTICE](../NOTICE.md)) | Training environment and MJCF. we use it `scene_backlash.xml` Do simulation comparison and forward kinematics (IMU zero point calibration and ground clearance all rely on it) |
| [pollen-robotics/elec_RPI_Robot_HAT](https://github.com/pollen-robotics/elec_RPI_Robot_HAT) | Apache-2.0 | HAT board, we are using the C1 version |
| `duckctl`(Official,`uvx duckctl@0.17.1`) | Apache-2.0 | PC UDP handle |
| [LuwuDynamics/xgoduck_rl](https://github.com/LuwuDynamics/xgoduck_rl) of `1910_m6.json` | Apache-2.0 | 1910 BAM parameters of the servo (borrowed from STS3215 control model). kissqy's walking model and our training baseline use it, see the source [HD-1910 M6 parameter source](HD-1910-M6-parameter-origins.md) |
| Feetech Official [ftservo/ftservo-bam](https://gitee.com/ftservo/ftservo-bam)(Gitee) | Apache-2.0 | HD-1910 BAM parameters and specialized control model identified by Feetech itself (7.4 V, P 4～64).**Not yet connected to the training project**, the next step is to compare with Lu Wu in the simulation (see comparison and precautions)[Parameter source description](HD-1910-M6-parameter-origins.md#feetech-official-hd-1910-bam);See you in the plan [10-13 Night §7.5](HD1910-20261013-night-power-loss-servo-D-and-foot-drag.md#75-next-step-only-change-one-thing-at-a-time)) |
| [kissqy/Microduck-kissqy](https://github.com/kissqy/Microduck-kissqy) | **Source-available, sub-licensed**: `firmware/` The Rust workspace and upstream code (robotd, padd, etc.) under are Apache-2.0; central control `firmware/console/`, `firmware/policies/` His self-trained model, training control, and newly written documents and tools are**Personal non-commercial license**——Company or organization purposes, product sales, and paid services must obtain his written permission in advance | Deployment contract for R17/V164 runtime, central control, joint walking model, one-click mirroring R1, HD-1910 |

**Our agreement with kissqy (we made it between October and December)**:
- No PR for kissqy. We put our patches on our own side: use his latest version as the base, stack our patches on top, and update with him;
- Keep his permission and signature, indicate what we have changed, and do not change the name or use it for commercial purposes;
- His control is subject to non-commercial terms,**Changes in central control will not be put into this repository**. In the future, we will make "fool-style" pages and write our own guide pages to adjust its programs and interfaces without changing its central control. From 10-14, we will maintain robotd and other Apache licensing changes through fork, while leaving the upstream central control as it is. For the build information of the replica version, see[Public release page](https://github.com/fanhao375/microduck-replica/releases);
- If you find a problem with him, you can raise an issue.**Organize the data before submitting it, and send it after both people have read it.**.

---

## 3. Our changes

### 3.1 code (all on the local branch of kissqy repository, not pushed anywhere yet)

| Change | Why | local branch | Status |
|---|---|---|---|
| robotd supports I²C IMU (BNO085 / LSM6DSV16X), in the configuration `[trunk_imu] source` One line switching; background thread reading, bad packet discarding, disconnection and reconnection; the installation direction of each model is stored separately, and no effort is given if the direction is not confirmed. | kissqy's robotd only recognizes its bus IMU small board. We use the BNO085 module | `hd1910-trunk-imu-i2c`(Based on R17, 36 commits relative to kissqy main, including the central control patch on the next line); merged into V164 is `hd1910-v164-trunk-imu-i2c` | **Both old and new cards are running**. New card image `R1-V112-imu` It’s kissqy R1 + this patch. 10-14 adapted to his V167, the historical branch is `hd1910-v167-trunk-imu-i2c`. For wiring and IMU confirmation of the replica image, see[Getting Started Guide](../software/image/flashing-and-first-use.md);V167 version has not yet been released on real devices. |
| Central control test patch: web handle time limit 0.4 s → 3 s, warm up before connecting,`--tofd-socket ""` Not connected to ToF | There is no response when pressing the web handle, and SSH reconnects every 5 seconds when ToF is not connected ([10-12 Night §1](HD1910-20261012-night-IMU-calibration-and-first-steps.md#1-there-is-no-response-when-pressing-the-web-handle-four-reasons-are-stacked-together)) | Same as above, submit `881c810` | For local use; later switched to Bluetooth controller, this road is basically gone. |
| padd adds UDP handle, and the handle will automatically sit down after 1 second when offline (official port 0.17) | Follow up the official new features without upgrading the whole (official 0.17 has changed more than 20,000 lines, and the interface version number does not match) | `hd1910-v164-udp-pad`(42 commits = 36 IMU patches + 6 UDP handles) | Passed 6 rounds of review,**Not on board yet**([10-13 record](HD1910-20261013-upstream-update-and-UDP-gamepad.md)) |
| Central control "advanced parameters" plus three boxes of joint scaling and head and leg filtering | These three numbers of the joint model are in the model package and cannot be changed by the central control; each duck needs to be fine-tuned. | `hd1910-trunk-imu-i2c` work area,**Not submitted** | **Replaced by next line**, no more continuing (nothing that needs to be repaired has been changed) ([10-13 Night §8](HD1910-20261013-night-power-loss-servo-D-and-foot-drag.md#8-central-control-local-test-joint-scaling-and-head-and-leg-filtering-are-made-adjustable-not-released)) |
| V164 releases the servo P / D / torque limit and head and leg filtering: the robotd on the board retrieves the parameter file (write RAM on the force, restore the unloading force),`service.sh` Add three commands, and add two pieces to the "Advanced Parameters" of Central Control 1.0.164 | V164 only writes P, D is left at factory 40, and cannot be changed in the central control; each duck must be adjusted. | `hd1910-v164-tunable`(in `hd1910-v164-trunk-imu-i2c` plus 2 commits) | Tested and reviewed,**Not on board yet**([10-14 daytime §8](HD1910-20261014-daytime-simulation-diagnosis-and-relaxed-parameters.md#8-new-version-v164-releases-p--d--torque-limit-and-head-and-leg-filtering-local-not-on-the-machine)) |

### 3.2 Configuration on the board (not code, backup is kept every time)

Where each item is changed, what the backup is called, and how to change it back are all recorded in the last section of the day’s computer recording:
- [10-12 Night §9](HD1910-20261012-night-IMU-calibration-and-first-steps.md#9-what-was-changed-on-the-motherboard-tonight-and-how-to-change-it-back): SSH welcome script, IMU installation quaternion, video recording service, Bluetooth controller;
- [10-13 Night §9](HD1910-20261013-night-power-loss-servo-D-and-foot-drag.md#9-what-has-been-changed-on-the-motherboard-and-how-to-change-it-back): Servo parameters, IMU roll compensation, video service revision; new card’s Bluetooth, WiFi, watchdog, and black box.

### 3.3 Our own tools in this repository

| Directory | What is |
|---|---|
| [`tools/servo-web/`](../tools/servo-web/) | Web page servo debugging platform: slider, attitude, sequence, 3D following, register export |
| [`tools/radxa/`](../tools/radxa/) | Stuck script, V1.12 boot repair (`kissqy-r1-v112.sh`), `duck-quiet.sh`(Turn off unused services) |
| [`tools/radxa/onboard-analysis/`](../tools/radxa/onboard-analysis/) | Recording service on the motherboard (disk writing per second), system log copy, power failure troubleshooting, IMU zero point calibration |
| [`tools/gait-analysis/`](../tools/gait-analysis/) | Gait analysis on the computer: tremor, following, ground clearance, toe orientation, ground posture |
| [`software/training/`](../software/training/) | HD-1910 training project (mjlab + BAM), which can be directly cloned for training; see parameter source [HD-1910 M6 parameter source](HD-1910-M6-parameter-origins.md) |

---

## 4. Problems encountered in the upstream repository

"Feedback" column: As of 10-14, these are**Haven’t mentioned it to upstream yet**.

### 4.1 kissqy

| Question | Impact | How do we deal with it? | See details |
|---|---|---|---|
| **V164 intentionally does not write servo D (No. 51) and torque limit (No. 48)**(His design document: 48/51 retains the current value of the equipment), the servo uses factory D=40, 1000; there is no D in the training servo model | Shaking when walking, and more likely to pull down the power supply; the central control 1.0.164 supporting V164 does not have a P/D/torque frame (the old central control 1.0.146 has a frame, but it does not take effect on V164), one-click mirroring users**Unable to adjust** | Use R17 to set P3/D0/700; manually write the servo RAM on the new card; local adjustable version (10-14, not on the machine) | [10-13 Night §4.2, §5](HD1910-20261013-night-power-loss-servo-D-and-foot-drag.md#42-servo-p--d--torque-limit-r17-can-be-set-v164-cannot); **~~Ready to submit an Issue~~**: He sent V167 on the night of 10-14, and changed it to write D=0 and torque 1000 (fixed value) on the top, no need to mention it. |
| There is no local calibration when installing R17, so use the calibration of other prototypes and mark it as "Calibrated" | The zero position is all wrong. Directly pressing HOME will cause the joints to move to the wrong position. | After installation, change to your own calibration. | Pitfall recording "Servo/Calibration" |
| One-click mirroring R1 pre-installed prototype calibration, IMU marked "Confirmed" | Same as above, the IMU direction may not be correct either. | After brushing, change the calibration and re-confirm the IMU. | Same as above |
| One-click mirroring R1 uses the original Armbian to boot, but the V1.12 motherboard cannot be booted. | Can’t turn on the machine | Change to Raisa guide (`tools/radxa/kissqy-r1-v112.sh`) | [R1 Analysis](HD1910-20261012-kissqy-image-R1-analysis.md) |
| robotd only recognizes his bus IMU board | IMU module cannot be used | Our I²C IMU patch (§3.1) | Trampling on pit recording "software" |
| The R17 web controller has several timeouts of 0.4 to 0.6 seconds along the way, and buttons are often lost. | There is no response when pressing the web handle | Switch to Bluetooth controller; V164 has been changed to use robotd directly | [10-12 Night §1](HD1910-20261012-night-IMU-calibration-and-first-steps.md#1-there-is-no-response-when-pressing-the-web-handle-four-reasons-are-stacked-together) |
| When the central controller is not connected to ToF, SSH reconnects every 5 seconds. | The motherboard is occupying the CPU and generating heat. | `--tofd-socket ""`(local patch) | Trampling on pit recording "software" |
| There are two copies in the source code `padd.service`, the installation package uses `packaging/` That share | The corrected file does not take effect | Modify both copies together and then synchronize `packaging/SHA256SUMS` | Trampling on pit recording "software" |
| `service.sh init` Cannot issue HOME when robotd is running | Returning HOME from the command line is invalid | Take central control or `robot.init` | Trampling on pit recording "software" |
| Joint model scaling and filtering are in the model package,`robotd.toml` The setting with the same name does not take effect on it | The design is like this, but it is easy to change the toml by mistake and make comparisons in vain. | Look `runtime_execution_profile` Confirm actual value | [10-13 Night §4.1](HD1910-20261013-night-power-loss-servo-D-and-foot-drag.md#41-joint-model-scaling-and-filtering-in-the-model-package-not-in-robotdtoml) |
| He once wrote "ZERO will restart after taking a few steps. It is suspected that the LM5050 has insufficient reserve." | Not a problem:**Him 10-12 deleted**(Correction by author) | Stop quoting | [10-13 Night §2](HD1910-20261013-night-power-loss-servo-D-and-foot-drag.md#2-the-whole-machine-loses-power-its-the-power-supply-not-the-software) |

### 4.2 Official

| Question | Impact | How do we deal with it? | See details |
|---|---|---|---|
| `install.sh` Only install the latest version, kissqy’s R17 requires 0.15.1 | Pretending that the version is not correct | Fixed with kissqy installation process 0.15.1 | Trampling on pit recording "software" |
| When the camera and ToF are not connected, mediad and tofd keep restarting | The motherboard is hot | Turn off these two services (`duck-quiet.sh`) | Trampling on the pit record "Motherboard/HAT" |
| setup-board intentionally sets `UserspaceHID=false`(Save CPU, no problem on the official board) | On the card that we turned on as "unbindable", the Pro Controller was disconnected when paired. | Before pairing `btmgmt bondable on`;We also changed it `input.conf`, which item must not be disassembled and tested? | [10-13 Night §1.2](HD1910-20261013-night-power-loss-servo-D-and-foot-drag.md#12-g50-pro-was-disconnected-from-pairing-again) |
| The interface version numbers of the new official version and kissqy are increased respectively. The same number has different meanings. | When new and old components are mixed, the judgment based on the version number will be wrong. | No overall upgrade, only required functions are transplanted | Trampling on pit recording "software" |

---

## 5. What to do next

The latest official version, development branch and PR status are recorded in[Official update tracking](upstream-update-tracker.md), used with the following adaptation principles.

- **Use whatever is available from upstream.**, make up for whatever is missing. Write another set of running programs yourself, and every detail is an invisible variable (the first entry in the pit record "Policy Training and Real Machine Migration");
- **Make the patch small and have clear branches.**: Each patch has a branch, and the submission description is written as follows. It is convenient to follow upstream updates, and you can also directly attach it if you want to submit an issue in the future;
- **First confirm where the parameters take effect before changing them.**: There may be several places with the same name (toml, model package, servo EEPROM, RAM). Before changing it, first find where to read the "value actually used during runtime";
- **When there is an update from the upstream**: First check what has been changed and whether it conflicts with our patch, and then decide whether to upgrade as a whole or just transplant ([10-13 official 0.17 processing](HD1910-20261013-upstream-update-and-UDP-gamepad.md)).
