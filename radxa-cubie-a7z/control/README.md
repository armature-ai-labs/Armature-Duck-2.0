# Cubie A7Z control adaptation

2026-11-06: The original program is `97d981c2…`, commissioning; the user has installed it manually
`1e465420…` / `a7z-sync3.1-readonly`.**It passed the five-minute stability window once, but there are still subsequent failures and it has not been reliably resolved. The user later explicitly requested to cancel the read-only IMU calibration and enter the motion mode after submitting it through the central control; mode switching does not mean passing the bus or walking acceptance.** The readonly in the build name is the history tag. The actual mode is based on the startup parameters and busStatus.
The original running source code is located in a project adjacent to this machine `10fanhao_duck/runtime/`, is not the original network distribution program of this repository.

## Current evidence

- Original program 30 second baseline: 1 failure in 1514 reads, UART overrun increased by 1 at the same time.
- Adjusting the governor, moving IRQ, lowering the RX FIFO threshold, and limiting the wake-up delay have not met the continuous stability requirements, and the temporary settings have been restored.
- Grouped read-only probes: Maximum 3 units per group, maximum 63-byte reply, IMU 200 Finally, 20 ms shared by all groups.
- One minute: 3000/3000 success, 49.9997 Hz, slowest 8.97 ms, UART error increment 0.
- Five minutes: 2 out of 14998 times exceeded 20 ms (slowest 20.48 ms), UART error increment is still 0;**This time does not count as passing**.
- The above are independent probe results in the stationary state, not final acceptance of the new robotd, nor verification of standing, walking or forward rolling.
- The official read-only program after user installation, monitoring 15,000 reads in five minutes with 788 failures; missing IDs are concentrated in the third group `[31,32,33]` 32, 33 in, UART error increment is 0.
- Subsequent new windows had 1502 read failures and 398 read failures. Therefore, "zero UART overflow" cannot be regarded as repair completion, nor can it be concluded that 32 and 33 are damaged.
- Test ID32 and ID33 separately: PING 100/100, READ 56/15 100/100, no verification errors; both torques are 0 before and after the test, and the original read-only process has been restored after the test.
- The subsequent independent C probe performed 9 comparisons on the third group of sequences, 0/100/300/1000 microsecond intervals between groups, and group positions, each with 300 cycles, for a total of 2700 cycles, all of which were successful; it cannot be concluded that increasing the interval is a repair, because the control without additional intervals also passed.
- Independent probes using the same Rust Bus, 600 cycles each of blocking and non-blocking reads, all successful. The original read-only service is then started normally; the binary is not replaced and its configuration is not modified.
- Full window after restarting original read-only service: 300.001 seconds, 15000 reads all successful, 49.9998 Hz, all device timeouts/missing and UART error increments of 0,`passed = true`. session `6141-1793936800693682651`, original record `/var/lib/robot/cubie-native-after-io-probe-20261106.jsonl`, native result `evidence/stable-window-after-restart-20261106.json`. Previous error counts have not been cleared or hidden; passing through this new window does not mean that the root cause has been fixed or the motion has been verified.
- The user requested to retest again: keep the same sync3.1/PID6141/group 3/read-only configuration and do not restart. 15000 reads in 300.002 seconds, 14999 successes, 1 failure, 49.9996 Hz,`passed = false`. This time it is ID13 returning status error `0x02`, not no response at all; the receiving checksum and UART error increment is 0, and there is no new timeout in 32/33. original record `/var/lib/robot/cubie-sync31-retest-20261106-01.jsonl`, local record `evidence/sync31-retest-20261106-01.jsonl` and correspondence `.summary.json`. The meaning of the error bit has not been confirmed according to the HD-1910 corresponding manual, and it is not deemed that the servo is damaged accordingly.
- After the user calibrates and returns the Studio, he again requests a five-minute retest: sync3.1, group 3, read-only, PID4411, and the same session will not be restarted. 300.004530 seconds / 15000 cycles / 49.999245 Hz, 12950 success, 2050 failure,`passed = false`. The failure was that ID33 timed out 44 times and ID34 timed out 2006 times; ID13 did not add missing/timeout or 0x02 evidence, and the UART hardware error increment was all 0. ID13 was not requested when the former group failed, so its actual coverage is 12950 complete successful reads and another 2050 cycles skipped, and a complete repair cannot be declared based on this. TX918516/RX4821978 bytes match these grouping results exactly. evidence `evidence/postcal-50hz-20261106-01.jsonl` and correspondence `.summary.json`.
- The user completed the calibration at 13:33 in the same round: Studio recorded 15 calibrations to 2048; the main program file originally retained the packaged zero position (ID13 is 1908, ID34 is 1372). According to user requirements, only `/etc/robot/feetech-ft5/hd1910-calibration.toml` 15 of `zero_raw` Synchronization is 2048, atomic writing and reading back item by item; all directions, limits and other configurations retain their original values.`motion_enabled` / `imu_mount_verified` / `units_verified` Still false. Backups and sources are logged in `evidence/postcal-zero-sync.applied.json` Pointing to the board end directory, the main control PID4411 has not changed, and no write command has been sent to the servo. The current read-only run does not load motion calibration and does not describe disk updates as motion mode acceptance passes.

Raw results on board `/var/lib/robot/cubie-sync50-*.jsonl`; Native rollup is ignored by Git `evidence/`.
Grouping will change the relative sampling time of each joint and the IMU. The model, position command and control frequency have not been changed, and the motion effect still needs to be verified on site.

## File

- `runtime-a7z-sync3.patch`: The default behavior of the original runtime library is retained; set `CUBIE_A7Z_SYNC_GROUP_SIZE=3` After, enable grouping for 56/15 telemetry. Share a 20 ms deadline, do not retry, do not accept incomplete samples, and do not count devices that have not yet requested as timeouts. Reading and writing other registers are not grouped.
- `prepare_runtime.py`:from `d1a2c62efdfb8c7a446ac99f562849e5a3a9587f` Export a clean copy and apply the patch without modifying the uncommitted source code of other projects.
- `cubie-servo-uart.py`: Set PB9/PB10 function value 2, 32 MHz clock and ttyS2 alias before startup, check model, console conflicts and register readback;`--check` Do not write register. Will not read UART RBR or drivers that consume RX bytes `status` Node.
- `bus_monitor.py`: only call `robot.busStatus` and read UART statistics. Acceptance requires at least 300 seconds, 50 Hz, 16 devices, same process session, neither failure nor UART error count increment; any intermediate failure fails the entire window.
- `sync_probe.py`: Only encoding fixed 0x82/56/15 requested experimental tools. The outer supervisory program must suspend and ensure the original process is resumed; do not use UART concurrently with a running robotd.
- `sync_matrix.c`: Independent read-only timing comparison tool, only encoding 0x82/56/15; compares three orders of the header group, different intervals and group positions of the entire group. It does not replace the formal process and the suspension/resumption of the original process must still be overseen.
- `diagnostics/a7z-read-probe.rs`: Use the official Bus library to perform independent read-only detection and compare blocking/non-blocking file modes. Relying on the serial port exclusive lock, the confirmed read-only service needs to be stopped normally through the supervision script, and the original read-only service must be restarted after the end or failure.
- `install_readonly.py`: Verify candidate packages and back up programs, configurations, and units; only replace the old service if it has confirmed shedding and is inactive. New service fixed `--read-only`, reject all servo writes at message boundaries. Clear the package `motion_enabled`, `imu_mount_verified`, disable policy, do not forge `units_verified`.

Normal exit from old commissioning will send a torque off message. After the installer confirms that the original service has been unloaded, it will temporarily prohibit startup and send SIGKILL through the systemd stop task to avoid downtime writing and automatic restart. After replacement, the effective startup command will be checked and the running master will be waited for confirmation of read-only protection.
If the replacement fails, check the stop status and backup before deciding how to restore. The backup location will be printed as
`/var/lib/robot/cubie-before-sync3-Time/`.**Do not resume and activate sport mode without checking.**

Auto-approval had denied the agent direct execution of the deployment; the user then completed the replacement themselves using the following command.

## Manual replacement by user

Before switching from commissioning, exit Studio and stop other clients that can write to the master. The installer reviews the unload and idle status before stopping, and the preview run still allows other clients to issue commands after the review.

Execute from the root directory of the repository on the computer terminal; `BOARD_IP` Replace with the actual LAN address of the board:

```sh
cd radxa-cubie-a7z/control/artifacts
scp cubie-a7z-sync3-readonly.tar.gz cubie-a7z-sync3-readonly.tar.gz.sha256 ../install_readonly.py radxa@BOARD_IP:/tmp/
ssh -t radxa@BOARD_IP
```

Executed in A7Z terminal after login. After verifying and unpacking the runtime, use the installer uploaded with the current source code.`runtime-build.json` The installer digest in corresponds to an old script in the history archive. sudo Enter password interactively.

```sh
cd /tmp &&
sha256sum -c cubie-a7z-sync3-readonly.tar.gz.sha256 &&
mkdir -p cubie-a7z-sync3-readonly &&
tar -xzf cubie-a7z-sync3-readonly.tar.gz -C cubie-a7z-sync3-readonly &&
cp /tmp/install_readonly.py /tmp/cubie-a7z-sync3-readonly/install_readonly.py &&
sudo python3 /tmp/cubie-a7z-sync3-readonly/install_readonly.py /tmp/cubie-a7z-sync3-readonly
```

After successful installation, only read-only acceptance is performed:

```sh
sleep 5
sudo python3 /usr/local/lib/cubie-control/bus_monitor.py --seconds 300 \
  --output "/var/lib/robot/cubie-native-$(date +%Y%m%d-%H%M%S).jsonl"
```

Exit code 0 and last result `passed: true` This window is considered passed; exit code 2 means failed.
It is not possible to use the package calibration for direct movement: it is necessary to confirm the zero position of the machine and the IMU installation, deal with the abnormality of the mouth range, and then connect to padd/GameSir to verify standing, walking, sitting up and forward rolling in sequence.
The startup settings have been prepared for persistent configuration, but have not yet been verified on reboot after replacement.

## Known differences from Zero 3W

Upstream running source code `packaging/uart-service.py` does not just set the baud rate: it identifies
`fe660000.serial/ttyS2`, after the serial port is opened, `rx_trig_bytes` Set to 1 and set/read back
CPU3 affinity of IRQ, passed only after successful verification `robot.uartConfigured` Release for collection.
A7Z currently in use `uart-ng`, UART0/ttyAS0 alias and 32 MHz host clock adaptation, this script cannot be copied directly.
There is no A/B log of the same duck changing master. It cannot be concluded that all windows of Zero 3W have zero errors, nor can it be concluded that its DMA is turned on or the FIFO is larger.

## Build and test

```sh
python3 prepare_runtime.py /path/to/Microduck-kissqy /tmp/cubie-runtime
cd /tmp/cubie-runtime/microduck-hd1910/firmware
cargo test --locked -p duck-control a7z_ -- --test-threads=1
cargo board --locked -p robotd
```

Requires Rust 1.99+, cargo-zigbuild, zig, and aarch64 Linux targets; fixed target glibc 2.31.
Candidate product checksum and patch checksum at `runtime-build.json`, native binaries and installation packages are ignored in `artifacts/`.
The model file inherits the existing file on the board end and is not included in the installation package.

Completed: 20 tool tests on this machine and 12 original distribution network tests; 4 grouping tests, 3 read-only mode tests and 1 20 ms boundary test on the A7Z virtual serial port all passed.
When running the full set of Freetech tests on macOS, a 16 ms artificial delay test exceeded the deadline. The test passed the retest on A7Z Linux; the deadline was not relaxed.

## Inspection of left foot stepping in (2026-11-06)

Users reported that after walking for a while, the left foot stepped on the right foot and fell, and the ID11 has not been replaced. According to the left and right sides of the model itself, the left leg ID20–24,
Right leg ID10–14; the current ID, direction and limit are consistent with the package configuration, which does not mean that the physical assembly, zero position or load capacity are correct.
The external fan is currently blowing the bare board and there is no heat sink installed. Static unloading window 305.615 seconds / 15281 times read once
ID11 status error 0x02, maximum 43.71°C, no underclocking and UART hardware error growth, this error cannot be attributed to high temperature.

- `diagnostics/record_motion.py`: Only send robot.subscribe / busStatus / health, record the target angle,
  Actual angle, stance, command and health. After 5 seconds of physical unloading, 98 frames (approximately 19.4Hz) were received, and there was no movement command;
  This check is not considered a gait verification. Subsequent dynamic testing must separately confirm actual support and operator preparation.
- `diagnostics/hip_roll_probe.py`: After the user confirms that the stand is stable and both feet are off the ground, the ID21 and ID11 are processed one by one at a low speed of ±57 steps.
  (about 5.01°), return to their respective starting points and release force. Only used when the main control and Studio have stopped; P32/D40/I0,
  Both speed and force limit are retained. The contract access control rejects other servo write, overshoot target, EEPROM, broadcast, reset and other commands.
  Only write two RAM torque switches 40 and target position 42, without changing the zero position/direction/limit or main program configuration.
- The stopping error of left ID21 is 0.09–0.44°, and that of right ID11 is 0.26–0.53°. Both statuses are 0 and the maximum is 31°C.
  This is not a loaded test when using P5/D0 while walking. It cannot be used to rule out mechanical looseness, insufficient load following, or model/attitude problems.
  There is no evidence that the left servo is damaged.
- Experiment using systemd for limited-time supervision, independently confirm the unloading when exiting, and then restore the original main control and Studio. End main control PID9094,
  Policy is closed, all efforts are relieved, and the program/configuration/calibration hash remains unchanged. Original transcript and summary:
  `evidence/crossfeet-hip-roll-20261106-01.jsonl`, corresponding`.summary.json`.

The previous independent read-only comparison of group3 was interrupted because the user was preparing to change the servo, and was finally saved to cycle 3450, without a complete result;
It cannot be counted as passing in five minutes, group1 control is not executed. The supervisor initially mistakenly compared systemd ExecStart metadata containing PID/time,
Changed to check stable argv and keep program/config/calibration hash checking; recovery unloading revalidated.
