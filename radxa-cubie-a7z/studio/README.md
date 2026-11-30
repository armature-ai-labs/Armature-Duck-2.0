# Cubie A7Z Studio installation record

## After 2026-11-06 14:34: The web virtual handle is connected

The user has completed the calibration of the servo and IMU, explicitly requested to use the web virtual handle, confirmed to stabilize the duck, and allowed a brief force reduction to restart.

- Repair `--configd none` Still being `default_pad` Problem with constructing RPC addresses: it makes `pad-watch` Throw `ValueError`, displays "Cannot recognize whether there is a physical handle". patch in `a7z-disabled-configd-pad.patch`, only map disabled services to `None`;Normal configd and entity handle yield rules retained.
- Deployed and verified new `pad.py`, just restart Studio first, the main control PID5314 and calibration have not changed. Old files are saved in the board terminal `/var/lib/robot/before-vpad-configd-20261106T063223349819Z/pad.py`.
- The on-site master was in motion mode before, but `[policy] enabled=false` Causes all models not to load. The walking and sitting models each passed the official `robotd validate-policy` Inference verification; then confirm the force unloading first, change the configuration to true, and then restart the main control to PID9174. The model was loaded successfully. At the end of the restart, the policy was not started, the torque confirmation was turned off, and the calibration file was not modified. Configuration backup on the board side `/var/lib/robot/before-load-walking-20261106T063418908538Z`.
- The real browser executed "stand up" and received a return packet from the master control; then it was observed that the mobile phone was operated, the walking model was executed, and the page "stand up, ready to go". The forward speed is not sent by the agent; the user then confirms on-site that "it is already possible to step", and the link from the virtual controller to the physical step has been verified. Stable walking for a long time has not yet been accepted. The status of the physical handle and the physical Select emergency stop have not yet been checked, and the web page does not need to connect the physical handle.
- 13 adaptation regressions and 159 original handle tests passed. Among the 159 items in the sandbox for the first time, 5 items failed due to localhost binding permissions, and all passed after allowing the local machine to test the port.
- The sporadic bus failure has not been resolved: there was an ID33 status error after restarting. `0x02`;Board throttling at approximately 60–63°C after model execution. The two 10-second observation windows each have no new read failures and are not a substitute for five-minute stability or motion acceptance.

The history record of the first read-only installation is retained below and cannot be used as the current running mode.

2026-11-06, installed according to user requirements `cubie-XXXX` / `BOARD_IP`.

Entrance:<http://BOARD_IP:8000/#/servos>. Open the same LAN and manually calibrate it according to the servo page process. Studio is set to start automatically at boot.

Installation directory `/opt/microduck-studio/app`, standalone Python in `/opt/microduck-studio/python`; System Python 3.9 not replaced. The status and log are respectively in `/var/lib/microduck-studio`, `/var/log/microduck-studio`.

Source code comes from `fanhao375/microduck-replica` of `f682b7bd30d1ef4e6f931db16406b340d4d54fec`, only export `software/studio` After applying the patch in this directory, the adjacent project is not modified. Independent operating environment provided for uv `cpython-3.13.14-linux-aarch64-gnu`. Complete package and checksum locally `artifacts/` with `runtime-build.json`; The complete package cannot be entered into Git.

## A7Z compatibility range

- The root assistant uses Debian 11's fixed tool path and standalone Python, and recognizes write-protected `read_only` Master control.
- When the servo page is taken over, the master control is mutually exclusive; after the handover, the original read-only start command is restored, the handle is not pulled up, and the movement is not started.
- The current read-only phase rejects the assistant's motion calibration submission, IMU mode reset, main control update and hold handover; manual calibration of the servo page is executed by the user's explicit click.
- Studio synchronous reads are split into groups of three to avoid flooding the 64-byte UART FIFO with 15 responses at a time. This is an adaptation of the web page reading path and does not replace robotd's 50 Hz acceptance.
- The page displays true read-only snapshots and reception freshness, and does not treat cranking torque readings as real-time torque. IMU ready no longer appears as mounting orientation confirmed.
- Uninstalled configd does not create polling tasks; does not automatically send body mode reset notifications when a read-only master is connected.

## Verification

- 119 existing bus assistant and servo tests, 159 web controller tests, 6 A7Z compatibility regressions, 4 status tests passed. The controller test uses the local simulation service and does not operate the real thing.
- The reality of running Studio on a real machine `ServoSession`, read with the same additional group as radxa and the service. The sending outlet only allows PING / READ / SYNC_READ; 225 read requests, 15 servos are online, 15 torque readbacks are all 0, and the motor write command is 0. The test only turns off the serial port, the assistant is returned successfully, and the main control is restored. `--read-only`, padd/GameSir is not started.
- Actual browser inspection overview and log, desktop 1440×900, mobile phone 390×844 screenshots are local `evidence/`. The page shows read-only master and 15/15; the IMU installation direction is not confirmed. No calibration, force or movement is performed in the browser.
- Installation and fixes did not replace the robotd binary, rewrite the calibration files, or change the master startup mode. The handover verification normally stopped the read-only robotd once, and the PID was 25987 at the end of the verification.

## Operating boundaries during initial installation

At this time, the user can complete the hardware zero calibration on the servo page. main program `hd1910-calibration.toml` The zero position, direction, and limit of the included package still need to be checked later; the third step of the web page "write into the main program" is not open during the read-only stage, and the movement will not be automatically released.

ID13's 0x02 investigation has been suspended at the user's request, and the original evidence remains in `control/evidence/id13-status-20261106-01.jsonl`: Record 11310 independent sampling cycles before pausing, and catch an error byte and register 65 is a valid frame of 0x02 at the same time. There is no five-minute acceptance, nor is there a declaration that the fault has been fixed. Retest after user calibration.

## View services

```sh
sudo systemctl status microduck-studio --no-pager
sudo journalctl -u microduck-studio -n 40 --no-pager
```

There is no need to restart the main control to open the web page. After the servo page takes over, the bus should be released through the page "Return to the Main Program".

## Subsequent IMU calibration and overview display correction

The user then explicitly requested to cancel the read-only mode and complete the IMU calibration in the central control. Has been cut to the original binary `--commissioning`, confirm phase=ready, torque_state=off, policy_motion_enabled=false, IMU200 data is valid; no HOME or policy enabled by agent. The user then completes the IMU calibration through the web page, submits the calibration and operates the stance enablement, and currently has entered the sports mode.

Mode switch encountered legacy read-only override: after web page submission removed commissioning override,`zz-cubie-readonly.conf` It takes effect again, causing the submission to fail. The read-only overlay has been moved to the board-end backup, and the new `zz-cubie-base.conf` Provides normal basic startup commands, commissioning coverage is only responsible for temporary calibration. Fixed the problem of not restarting the master or changing the user's new calibration. After the user submits again, it enters normal mode and does not return to read_only.

The overview originally only adapted `native.joints`, the calibration snapshot is not fully accessed; read-only adaptation will also directly spread a single round of failure to all stale, and the sports mode will also show a round of strict collection failure as all offline. The display layer now uses recent readback with a time limit: the recent response will be displayed only when the total of the native time and IPC receiving age is less than 500ms; "Waiting for valid readback" will be displayed when expired, and real synchronous read exceptions will be prompted separately. original `feedback_fresh`Neither the main control synchronization reading criterion nor the motion safety logic will be modified.

11 A7Z adaptation regression and 43 related status/servo/startup diagnostic tests passed. The real central control desktop and mobile phone overview both show 15/15; the screenshot is `evidence/feedback-fixed-desktop.jpg`, `evidence/feedback-fixed-mobile.jpg`. This only verifies the display and interaction and does not indicate bus stability or that the walk has passed.

## Fix the refresh interval of continuous flashing of servo status

2026-11-06 Subsequent correction: Previously, only the 500 ms validity period of the display readback was adjusted, but the sports mode was omitted. `robot.busStatus` Still polling every 1 second, causing 15/15 to be displayed every time new data arrives, and "Waiting for valid readback" to be displayed after half a second. There is the same 1 second gap when first connecting.

Now all modes and the first connection query the main control cache status at 10 Hz, retaining 500 ms for expiration and RPC failure processing, without additional serial port operations, and no changes to the main control acquisition or motion criteria. The board end has been accurately updated `studio/robotd.py` And only restart Studio; the main control PID9094 has not changed during deployment, the policy is turned off, torque confirmation is turned off, and the calibration is not modified. Backup as `/opt/microduck-studio/before-feedback-poll-20261106T072136097847Z/robotd.py`.

14 fitness tests and 78 rear end/servo/startup state tests passed. Added return to actual running polling schedule, covering three modes, first connection and expiration after stopping readback. The original backend anti-busy loop test synchronization was adjusted to 10 Hz expected and continued to assert failed query backoff.

Of the 60 samples before the real browser was repaired, 35 were waiting for readback and 25 were 15/15; after the repair, all 200 samples of 1440×900 and 390×844 were all 15/15, and the wait for readback was all 0. Screenshots and original samples are saved in `evidence/feedback-poll-*-20261106.*`. This is a display layer acceptance and does not represent long-term bus stability or motion acceptance.

## Joint tracking debugging entrance (to be installed on the board end)

Added "joint tracking debugging" to the servo page. After Studio has taken over the serial port, all joints have confirmed unloading force, and the operator has stabilized the duck's torso, let the feet off the ground and cleared the range of motion, check the joints on the page, confirm the support, and click "Start Test". Default is ±3°, slow ramp and 0.25/0.5 Hz sine; optional anti-phase coordination of left and right joints of the same type. For basic testing, multiple objects can be selected at one time, and the program tests each object in sequence; when "Temporarily adjust P/D" is checked, only one object is selected in each round, and the blank parameters retain the current values. Please collect the original parameter baseline first, then change only one parameter and retest the same action. End automatic unloading and restore original RAM P/D. The page records the target angle and position, speed, load, temperature, voltage, error, bus TX/RX data and timestamp, displays the curve, error at each stage and historical comparison, and can download the original `.jsonl` and analysis `.json`. These are records of serial port registers and control commands, not the voltage waveforms on the servo line.

The debugging measurement is**No-load tracking**; It can locate obvious lag, oscillation, and bus abnormalities, but cannot prove the stable gait under load. For issues such as feet stepping on each other, it is still necessary to review the mechanical zero position, assembly, power supply and actual walking log. The program does not automatically select Kp/Kd, does not write EEPROM or calibration files, and does not change the robotd model. When you press stop, emergency stop, return, leave the page or the page connection is lost, the target writing will stop and try to unload and restore P/D; if the readback cannot be confirmed, the page will display failure, and the torque and parameters must be checked on site.

Local source code is provided by `a7z-leg-tracking.patch`, `tracking/studio/leg_tracking.py`, `tracking/web/leg-tracking.js` and `control/diagnostics/` Consists of two analysis/probe modules. The build script only accepts `tracking-baseline.json` The hashed A7Z Studio source files are reviewed and an update package of 8 files is output. The board end installation script is previewed by default.`--apply` Backup and Studio will only be restarted when the main control policy is turned off, torque confirmation is turned off and Studio does not take over the bus; it will be verified that the main control PID, binary and calibration files remain unchanged, and the Studio file will be automatically rolled back if it fails. The complete package is still not included in Git.

```sh
python3 radxa-cubie-a7z/studio/prepare_tracking.py /path/to/clean-A7Z-studio-source radxa-cubie-a7z/studio/artifacts/leg-tracking-bundle
```

In the existing A7Z terminal login session, put the generated `.tar.gz` and `.sha256` Transfer to the board end and verify it. After unpacking, run the preview first, and then use it according to the on-site status. `--apply`. Don't skip hash or torque checks of scripts.

```sh
sha256sum -c leg-tracking-bundle.tar.gz.sha256
mkdir -p /tmp/leg-tracking-bundle
tar -xzf leg-tracking-bundle.tar.gz -C /tmp/leg-tracking-bundle
python3 /tmp/leg-tracking-bundle/install_tracking.py /tmp/leg-tracking-bundle
sudo python3 /tmp/leg-tracking-bundle/install_tracking.py /tmp/leg-tracking-bundle --apply
```

The local computer has passed the probe, analyzer, Studio protocol level simulation servo and A7Z adaptation test; desktop and narrow screen pages can only be accepted on the local backend.**This set of debugging actions has not been installed on the board side or allowed to be performed physically.**
