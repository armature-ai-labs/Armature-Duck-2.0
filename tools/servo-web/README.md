# servo-web · Feetech servo web debugging station

> The 3D model in the page is used for debugging display and is still based on the upstream simulation geometry.**Cannot be exported and used as the latest Feetech printout**. Structural parts and assembly models are unified from [microduck-replica-cad](https://github.com/fanhao375/microduck-replica-cad) Get.

Connect the serial port, drag the slider in the browser to let the servo move, and the 3D duck will follow. It is also used for installation, zero calibration and bench acceptance.[Feetech Adaptation Architecture](../../software/feetech-adaptation-architecture.md)Tools for bench list items 0–8.

![Interface](../../assets/servo-web.png)

- 15 sliders are grouped according to left leg/head and neck/right leg. The yellow line is the actual position of the servo, and each slider has a torque switch.**Aim the target at the current position before turning on torque**: When the torque is turned off, the joints have been broken by hand, the posture has been adjusted, or the target register has the old value. If it is not aligned, it will rush over as soon as the torque is turned on; the one whose position cannot be read will not be turned on.
- Real-time readback: position, voltage, temperature, load, current, status bits (overcurrent/overheating/overload will be marked in red)
- The 3D model moves with the actual position (using [microduck_rl](https://github.com/apirrone/microduck_rl) MuJoCo model, Apache-2.0); ± next to each joint is the joint direction, there is `directions.json` Shared by all pages in it, 3D, stance, sequence, and agility are all converted according to it, without moving the servo; "Copy robotd direction table" is generated `robotd.toml` The line you want. Checked one by one on the actual machine: 15 of them are all reversed (the direction of HD-1910 reading increase is opposite to that of XL330, and the installation method is copied from XL330, so the whole thing is reversed)
- Attitude: Save the current actual position as an attitude and send it back with one click; with `steps` The JSON is a sequence (comes with three steps of "stand up"). All postures/stances/zero positions are linearly interpolated from the current position according to the "transition time". Click "Stop" at any time
- One-click calibration (only for Feetech, XL330 does not have this function): Place the duck in a "base" position, and change the "current position" reading of the selected servo to the base value with one click. Three benchmarks:
  - **Zero position 2048**When the torque is on, use the slider to adjust the position until the legs are straight, the feet are vertical, the head is looking straight, and the mouth is closed. Hold it and click again. The saved attitude is automatically converted to the new zero point
  - **Official folding (head and neck straightened)**(Recommended): The duck is folded and it lies down firmly, no need to hold it up in the air. Fold the knees to the ankles and just touch the thigh servo (the parts hold up, the same every time), use a square ruler to swing the hip pitch to be perpendicular to the torso, hip yaw/roll, ankles straight, neck upright, head level, and mouth closed. Target reading: The legs are calculated according to the official FOLD angle and ± (± 22/23 = 1025, 12/13 = 3071 when ±1 is all -1), and the remaining 2048; after the zero point is calibrated, it is the official 2048, the saved posture is automatically converted, and 15 are marked together. The head and neck are not at the 57° angle of the official FOLD: that is not the contact point and cannot be adjusted with the eyes (see [`tools/fold_contact`](../fold_contact/)). The knee target is calculated based on the official 1.57 rad (90.0°). The official geometry of the ankle-to-thigh servo is 89.6°, so the zero point difference is about 0.36° (4 steps). Just turn it off by hand to turn the torque off. After calibrating, the torque should still be off. When you select this benchmark, 3D automatically overlays the "folding for calibration" and follows the
  - **The posture of saving**(such as "shrink"): The duck shrinks and stabilizes itself, relying on mechanical contact for positioning without hand support. The zero position is still the official 2048, and there is no need to add an offset to the official code and policy; other postures are the same set of readings as the benchmark and do not need to be moved.

  Click the button and pop up the confirmation box first, listing "Now → written as, how many degrees difference" (calculated by the server, the same as the real calibration).**If the difference is more than 30°, confirm again, but do not stop.**: When installing the steering wheel, it turned half a turn and the difference was 180°. The calibration just corrected it; if the direction ± was reversed, the difference would be about 180° (±90° joint when folded). It is wrong to calibrate it in that way, so please check the ± first (with the torque off, use your hand to break it a little to see if the 3D is turning to the same side). After the correction is completed, the ones that are much worse will be listed separately in the diary.

  Use 0x0B position calibration command (HD-1910 does not recognize the torque switch and write 128, see below). Unlock one by one → read position → turn off torque → 0x0B → read back → change the target when aligned → torque recovery → lock; the torque is only turned off for a few milliseconds, and the joint will not be pressed down by gravity, nor will it jump; if it is not aligned, it will stay in place and report failure; if an error occurs midway, it will also be locked. The original offset is backed up in `calib/`, can be undone (only move back to the current posture). At the end, only speed and acceleration (41, 46) are released, and target 42 is no longer included.
- Single-piece operation: drop down to select the servo (with joint name, mark offline), export all registers 0–86 (JSON / Markdown table, do**Register account**Use), restart 0x08, mid-bit calibration, change ID (the old ID is only listed online, the new ID lists 15 standard bits, and the occupied ones are marked), write register (pull down with register name, EEPROM area is automatically checked and unlocked, read back for verification after writing)
- Serial port original sending and receiving full log file (hexadecimal + register name + servo response), rely on this to troubleshoot Feetech's "successful but not executed" operations
- Log is divided into System/Bus/Motion/Calibration/Register/Attitude/Direction/IMU/Page. Warnings and errors are colored and counted. You can filter by category, view only warning errors, and copy with one click. Write each item at the same time `logs/servo-web-Date.log`, error with traceback; calibrate one line for each chip: before and after reading, before and after offset, and response for each step. If there is a problem, please send this file and we can check it.
- `sync_read` Timing test: 15 pieces read 200 times at a time, min / avg / p99 / max and failure number reported
- Servo physical examination (command line,**Read only**): `python servo_report.py --port COM5`, read the protection switch (unloading condition 19), status bit, temperature, voltage, current, offset, angle limit of each chip, judge red and yellow according to step 5 of "Debugging Record", and save `logs/Physical examination-Time.md` Same name as `.json`(0–86 original value). Only use one `--ids 21`, don’t know the ID to use `--scan-all`. The serial port cannot be occupied by the debugging console or FD at the same time.
- Remote troubleshooting:[`remote-troubleshooting-handoff.md`](remote-troubleshooting-handoff.md) Written for another computer Claude Code The process (physical examination → Single chip inspection → Turn on protection → Folding Calibration), where it says ”Read first tools/servo-web/remote-troubleshooting-handoff.md, Walk me through the process inside’
- Self-test:`python selftest.py`, do not connect the servo.[`sim_bus.py`](sim_bus.py) It is a protocol-level HD-1910 simulator (sending and receiving free packets by bytes, simulating lock, torque, 0x0B, HD-1910 does not recognize 128, offset, and disconnection), allowing real `feetech.py` + `server.py` Run calibration, undo, change ID, write register, and export. I changed the code that deals with the servo. Run it first and then run it on the real machine.
- The backend does not depend on Feetech SDK.[`feetech.py`](feetech.py) Issue the contract directly according to the 2026 version of the agreement manual ([`docs/feetech-reference/`](../../docs/feetech-reference/)), more than a hundred lines

## Run

```bash
pip install -r requirements.txt
python server.py --port COM5                 # Windows + URT-2, See the device manager for the serial port number.
python server.py --port /dev/ttyUSB0         # On the board, URT-2 plug-in board USB Mouth
python server.py --port /dev/ttyS2           # Walk on the board 40 feet UART2(Half-duplex transfer is required first, see below)
python server.py --fake                      # No servo: simulation mode, the servo is virtual
```

**Simulation mode**(When not connected to the serial port): The virtual servo follows the trapezoidal curve according to the speed and acceleration register of the real servo. The posture, slider, sequence, agility, and official posture will all move in 3D, at the same speed as the real servo; the torque is on by default, and there is no gravity. In the "Simulation" column on the upper right, you can select IMU: not connected / connected to the virtual small board (ID 200 on the fake bus, followed by `--imu-bus` Same path)/The virtual small board is disconnected (see how the debugging station dequeues 200, PINGs it separately, and then connects it back). Plug in the USB, select the serial port in the top bar, and click "Connect" to switch to the real servo. This bar will be automatically hidden, and the virtual board will be unplugged.

One-click calibration and undo can also be rehearsed in the simulation: only the virtual servo is changed, and the backup is placed in the system temporary directory.**Do not touch `calib/` and `poses/`**(If the offset of the virtual servo is mixed in `calib/`, connect the real servo and click "Undo" to write the real servo). Saving the posture and changing ± are explicit operations, and the file is written as usual.

The serial port cannot be opened and it will not crash: the page is still open (fake bus), a serial port drop-down will appear on the top bar, plug in the USB, select "Connect" and it will take over, without restarting.

Browser open `http://127.0.0.1:8080`；%E5%9C%A8%E6%9D%BF%E5%AD%90%E4%B8%8A%E8%B7%91%E5%B0%B1%E7%94%A8%E6%9D%BF%E5%AD%90 IP, Can also be turned on by mobile phone. Managed by default ID Yes `20-24,30-34,10-14`, other uses `--ids`. The files for the 3D model are at `model/`, has been generated; to regenerate:

```bash
python build_model.py --src <microduck_rl>/src/mjlab_microduck/robot/microduck
```

### Motherboard + HAT, WiFi debugged

First confirm that the motherboard has obtained the WiFi address and can log in via SSH, press[Motherboard image description](../radxa/image-usage.md#4-connect-to-wifi)Configuration. Put this directory and dependencies on the motherboard and confirm `robotd` Waiting program is not occupied `/dev/ttyS2` After running:

```bash
python server.py --port /dev/ttyS2 --ids 20-24,30-33,10-14 --host 0.0.0.0 --http-port 8080
```

Connect the computer/mobile phone to the same interoperable LAN and open it in the browser `http://%E4%B8%BB%E6%9D%BFIP:8080`。%E8%BF%99%E4%B8%AA%E7%A4%BA%E4%BE%8B%E6%8E%92%E9%99%A4%E4%BA%86%E5%98%B4%E9%83%A8；%E5%A6%82%E8%A6%81%E5%8A%A0%E5%85%A5，%E6%8C%89%E5%AE%9E%E9%99%85 ID Adjustment. Physical servos can be operated on the web page and can only be used on trusted LAN.0.15.2 Start, start/Connecting to the serial port only does scanning and phase reading, and will no longer automatically release speed and acceleration limits; the movement, calibration and other buttons on the page will still actually issue control instructions.

Starting from 0.15.4, the target frequency of real servo status readback and web page push is **50 Hz**(originally 10 Hz); analog mode is still 30 Hz. "Refresh" in the top bar is the frequency at which the webpage actually receives status, which is affected by serial port time consumption, timeout, system scheduling and network. Increasing the readback frequency does not change the posture, enable state, or motion command tempo, nor does it verify that a complete 50 Hz control loop including the IMU, policy inference, and command writing has been verified.

The slider only writes the target position, and the original speed/acceleration setting of the servo will be used; if the phase definition is "speed 0 = stop" and the current speed is 0, dragging the slider may not move. When movement is required, you should confirm the protection, support and mechanical range, and then use the smooth transition function with clearly set speed.

When you need to compare "computer USB to serial port direct connection", first stop the debugging program on the motherboard, then shut down normally, cut off the power and change the cable. Run the computer after repowering the computer `python server.py --port COM actual number --ids 23`, use the same servo for comparison; do not let the HAT master control and USB-to-serial port send commands to the same bus at the same time. Read-only reports are also available `python servo_report.py --port COM actual number --ids 23`.

## Official pose: Go to that pose / 3D overlay comparison

The "Official Posture" column is microduck_rl `scene.xml` Four keyframes in:**Zero position**(all 2048),**Station**(STAND), **sit**(SIT), **Fold**(FOLD).

- "Go": Convert readings according to the official angle, the ± of each particle and the current zero point, and go according to the "transition time".**When folding the hair, the knees only fold 88°**: According to the accurate grid calculation, in the official geometry, when the hip is 90° and the ankle is 0°, when the knee is bent to 89.6°, the ankle will touch the servo on the thigh. The official 90° will cause the servo to push hard against the part (see [`tools/fold_contact`](../fold_contact/))
- "3D Superposition": Draw an additional translucent blue duck in 3D and put it in the official pose. The following is a joint-by-joint list of the "actual − official" differences (>2° yellow, >5° red). When the duck assumes that posture, the difference is how much the zero point is offset.

## Optional: IMU trunk attitude (servo bus/ST-Link/DAPLink/J-Link)

The debugging station can be**same model**Combine two readings: the servo joint angle continues to drive the original joint, and the IMU quaternion drives the trunk posture. Continue to use this service,`/ws`, model files and CDN, do not start the second web service. When no IMU parameters are given, this area is hidden, and the original serial port function remains as usual.

Applies to verified **STM32G031F8P6 + LSM6DSV16X same board**; J-Link mode requires Windows x64, Python 3.11+, self-installed SEGGER J-Link USB driver and `JLink_x64.dll`. For bare board firmware and burning steps, see [`hardware/imu_to_dxl/firmware/`](../../hardware/imu_to_dxl/firmware/), see schematic and wiring[Hardware Catalog](../../hardware/imu_to_dxl/). J3.1 is connected to GND, J3.2 is connected to SWCLK, J3.3 is connected to SWDIO,**J3.6 connected to VTref**; J3.4/5 is a serial port and cannot be connected as a power reference.

1. will `imu-jlink.example.json` Copy as `imu-jlink.json`, fill in your own `dll` and `probe_serial`. File ignored by Git.
2. Let Keil, J-Link Commander, etc. exit debugging and release the probe; the supporting HEX should be running on the board.
3. in `tools/servo-web/` Run the following command and the browser is still open `http://127.0.0.1:8080`：

```bash
python server.py --port COM5 --imu-jlink imu-jlink.json  # Servo serial port + True IMU
python server.py --fake --imu-jlink imu-jlink.json       # only IMU Bare board, joints are demonstration values
python server.py --fake --imu-demo                       # Both are demonstrations, no hardware is connected
```

Paths in JSON are relative to the configuration file; DLLs can be used `E:/SEGGER/JLink/JLink_x64.dll` This type of complete path must be changed to your actual installation location.`firmware` Can be omitted, the default is to use the repository `hardware/imu_to_dxl/firmware/Build/imu_to_dxl.hex`; `hz` is 1–20;`resume` Default is `false`. Only set when there is a clear need to resume a suspended CPU `resume: true`, it must also pass firmware verification first. The serial number has no default value and does not automatically select probes.

Automatically set the display to zero when receiving a valid attitude for the first time. You can also place the board flat and click "Reset to Zero". The installation direction defaults to Y +90° (`DEFAULT_MOUNT`), adjust it according to the actual installation direction and reset it to zero. These operations only affect the web page and do not write to the IMU, servo or Flash. The screen after zeroing shows the relative attitude; the "original attitude" is only the relative IMU startup reference.

### Easiest:`--imu-bus`, read directly from the servo bus

The small board is hung on the servo bus (firmware 0.2.0 and later is Feetech protocol),**Without any debugger**, URT-2 one-wire servo and IMU read together:

```bash
python server.py --port COM5 --imu-bus      # True bus: 15 Servo + ID 200
python server.py --fake --imu-bus           # No hardware: hang a fake small board on the fake bus and see the effect
```

- The message is sent to the master every tick **Same article** sync_read: address 56, length 15,**ID 200 ranked first**, followed by the servo. The status of the servo is still solved, and the block of 200 is solved according to the master's criteria (all 0 quaternions = no number from fusion; norm² > 1.02 rejected; 12 bytes continuous for 25 frames unchanged = frozen; reserved bytes must be 0; status bits BIT1/BIT2 are faults reported by the board itself), followed by `tools/imu200` Same set.
- It is written in the specifications: When the board does not respond, the subsequent servo data in the same sync_read will be lost. So 200 **Dequeue if no response for 5 consecutive frames**, read the servo separately, PING 200 separately every 2 seconds, and then put it back after responding - the debugging bench can still be used when the small board is not connected, and the IMU category in the log indicates where the card is.
- Compatible with the original DXL 2.0 protocol `imu_to_dxl` Board: The web page can switch the protocol, or use `--imu-bus-protocol dxl2`; The default is still Feetech protocol. DXL2 reads ID 200, address 124, length 12.
- Polling only when the web page is connected (same cycle as the servo status); stopped during calibration. Even if only a small board is connected to the stand and the servo is not found in the scan, it will still read 200.
- When the true bus is read at the target 50 Hz, the 120 Hz firmware is usually refreshed about 2–3 times between reads; BIT3 ("read too slow") may still occur when the actual cycle is stretched. 0.15.3 and before, read at 10 Hz, and refresh approximately 12 times between two times. The debugging station still does not regard BIT3 as an alarm alone, and the original status bit remains in the frame (`status_bits`).
- The board whose firmware is 0.1.0 (Dynamixel 2.0) will not respond in the default free mode: just switch to DXL2 compatibility mode while retaining the original firmware; you can also press [`firmware/`](../../hardware/imu_to_dxl/firmware/) Burn 0.2.0, using default freet mode. DXL2 mode divides the IMU and Freetech servo into two serial port transactions, and Freetech mode still uses the above synchronous reading.

### No J-Link:`--imu-swd`(ST-Link/DAPLink via pyOCD)

The reading method is the same as above: first check the target voltage, then compare the on-board Flash byte by byte, and then read the same RAM snapshot without programming or writing the memory. The difference is to go [pyOCD](https://pyocd.io/), **Both ST-Link and CMSIS-DAP (DAPLink) can be used**, no configuration file is required.**J-Link please use the above `--imu-jlink`**: Connecting to J-Link via pyOCD will supply 5 V from pin 19 by default, and may silently upgrade the probe firmware, bypassing the protection of that path, so `--imu-swd` J-Link will be rejected directly.

```bash
pip install pyocd
python server.py --fake --imu-swd                           # Only plug in one debugger: automatic selection
python server.py --fake --imu-swd 301612179216303030303032  # Multiple inserted: use UID Specify(pyocd list Check)
python server.py --port COM5 --imu-swd                      # Servo serial port + True IMU
```

- The wiring is the same as above: J3.1 GND, J3.2 SWCLK, J3.3 SWDIO, J3.6 connected to the debugger **VTref / TVCC**(only voltage measurement, no power supply). The board is powered by the bus port itself; if the debugger has a 3.3 V output pin (some ST-LINK/V2 has pin 19),**Do not connect it to bus power at the same time**.
- The 20-pin ST-LINK/V2 has different versions: some pins 4/6/8/10 are GND, some are UART, BOOT0, and SWIM.**GND only uses pin 12/18/20**.
- use `attach` Mode connection: no reset, no pause, no Go issued when disconnected; no loading of the current directory `pyocd.yaml` /User script. It still writes debug registers (DHCSR.C_DEBUGEN, etc.), and C_DEBUGEN remains set after disconnecting, so it cannot count as zero impact on the target. Actual measurement (2026-09-22, ST-LINK/V2 V2J43S7, 100 kHz): After connecting 3 times continuously, the chip timing is consistent with the wall clock.**Won’t let the board restart**; Refresh ~20 Hz, data age 6–11 ms.
- Check the target voltage before connecting the chip: only ST-Link can measure it. If it is not 3.0–3.5 V, it will be rejected (if it is close to 0 V, it will prompt that VTref/TVCC is not connected or the board is not powered on); DAPLink cannot read the voltage, and the web page will display "-", so it will not stop. If an error occurs, it will be determined whether it is "the debugger cannot be opened" (occupied by Keil/CubeProgrammer, ST-Link firmware is too old) or "cannot connect to the chip" (wiring, power supply).
- To return to Keil or CubeProgrammer, first stop the service and release the debugger.

Connections, exceptions, status changes, and display calibration are logged in the same `logs/servo-web-Date.log`, classified as **IMU**; Data is not written to the log frame by frame. Stopping the service will release the debugger (J-Link / ST-Link / DAPLink); to return to Keil debugging, please stop the service first. Closing the browser tab alone will not release the probe. There is currently no web-side probe reconnection or reset operation, and the service will be restarted after the connection exception is handled.

### Firmware verification and verification scope

- Submit only one copy `.hex`, no download required `.bin` or `.map`. SWD/J-Link backend verifies Intel HEX records and sequential Flash images, decoded to **10724 bytes**(firmware 0.2.0), SHA-256 is `66bc7c532f5a1ad87e3dfff71a4b51f8c4f20840a8f62436874fa5b7c665938e`, RAM layout `sample=0x2000006C`, `tick=0x20000A34`. Only this image uses an audited RAM layout and does a byte-by-byte comparison of the actual Flash after connection; different firmware refuses to read the gesture or restore the CPU.
- After modifying the firmware, first check the structure, address and size of the new MAP, and then update the corresponding verified hash and layout. You can't just cancel the hash check. This tool does not perform burning.
- Previously, J-Link 9.78, SWD 100 kHz real board reading was about 20 Hz; SDK connection establishment had caused the on-board program to restart, which cannot be regarded as undisturbed observation. The current integrated version also does no hardware self-test.**It has not been verified that the real servo and the real IMU are running at the same time.**, need to check the axial and long-term stability on the machine.
- **Comes with firmware 0.2.0 which is Freetech protocol**(15-byte block with ID 200, address 56), true protocol code passed on the analog bus `imu200.py check`;but**The real bus has not been tested yet**, the normal SWD picture does not mean the real bus,`FeetechIo` Acceptance passed. Run before getting on the machine `imu200.py check --port`.
- The six-axis IMU heading will drift, the web page will not translate unexpectedly, and the actual sole contact will not be determined. The center of gravity and support area are still model geometry estimates, which cannot be used to determine whether the whole machine can stand or walk stably; when the flow is cut off, the final posture is retained and marked as failure.

### No hardware regression check

```bash
pip install -r requirements-test.txt
python selftest.py
python -m pytest test_feetech_sync.py test_imu_bridge.py test_imu_server.py test_imu_swd.py test_imu_bus.py test_dxl2.py test_sim.py test_servo_report.py
node --test test_imu_attitude.cjs
```

Node.js is only used for front-end math testing and is not required for normal use of the debugging bench. For firmware host testing and historical real board records, see [VALIDATION.md](../../hardware/imu_to_dxl/firmware/VALIDATION.md).

## Attention

- **URT-2 plug in USB first, and then power on the servo.** If the bus level is reversed, the bus level will be stuck at 2.1 V. There will be no one in the scan and only a few 0s will be received in the broadcast. See[Trampling on pit records](../../TROUBLESHOOTING.md#tools).
- **Before using ttyS2 on the board `sudo systemctl stop robotd`**. The official daemon is opening this port every second to look for the servo. If both sides are sent at the same time, packet collision will occur. Using URT-2 to ttyUSB0 does not have this problem.
- **No response is received when ttyS2 is directly connected to the servo.**. Renesas' UART is a full-duplex 3.3 V two-wire line, and the Feetech bus is a single-line half-duplex bus, with either a three-state buffer (the official HAT approach) or a URT-2 chip solution in the middle. After the adapter board is completed, first use the timing test on the page to see if there is any response: if there is any response, it will show "no response".
- Neutral calibration and changing the ID to write to EEPROM, the page will pop up for confirmation. When changing the ID, only connect that one to the bus.
- **HD-1910 (firmware 3.46) does not recognize torque switch write 128**. The memory table says that it can be calibrated in the center, and the actual measurement is 15 in 4 wheels: unlocked, torque off, it says 128, the servo returns "success", and the offset has not changed at all. The table of protocol manual 4.9 also states that HLS ≥3.43 is not supported. Calibration always goes to 0x0B.
- "Return all to 2048" is executed immediately for the servos with torque turned on. For those mounted on the legs, the torque is turned off first or one by one.
- The page loads three.js from jsdelivr. The computer that opens the page must have access to the Internet; the backend itself is not required.
- The mouth (ID 34) does not have this joint in the model, the slider can move the servo, and the 3D is not displayed.

## version

The version number is displayed next to the page title. If the versions of the page and the service are inconsistent, they will be marked red and prompted to restart first. `server.py` Ctrl+F5 again; this usually means the browser is still using the old page. When changing code `server.py` of `VERSION` and `index.html` of `PAGE_VERSION` Add together.

| version | Date | What was changed? |
|---|---|---|
| 0.15.6 | 2026-10-23 | Fix DXL 2.0 IMU normal polling to continue writing to original log; use bus `trace_skip` Set, keep failed requests and manual diagnosis logs |
| 0.15.5 | 2026-10-17 | Added original DXL 2.0 `imu_to_dxl` Switch between compatibility mode and web protocol, the default Feetech protocol remains unchanged |
| 0.15.4 | 2026-09-28 | The target frequency of real servo status readback and web page push is increased from 10 Hz to 50 Hz; the simulation mode remains at 30 Hz, and the action and enable logic remain unchanged. |
| 0.15.3 | 2026-09-28 | Synchronously read and archive according to the actual ID of the response packet, fix the problem of subsequent normal responses being judged as failures after missing one packet; the real missed reads are still retained and are not hidden by adding retries; supplemented protocol byte stream regression test |
| 0.15.2 | 2026-09-28 | Only the phase is read when starting/connecting the serial port, and the speed and acceleration registers are no longer automatically written; supplemented the WiFi debugging and USB to serial port comparison method of the motherboard + HAT |
| 0.15.1 | 2026-09-22 | Servo physical examination `servo_report.py`(Read-only, it has been verified on the protocol simulator that no write command is issued);`remote-troubleshooting-handoff.md`;The word "ankle" in the calibration confirmation box is changed to "the foot is at right angles to the calf" (the original "alignment" is easy to understand) |
| 0.15.0 | 2026-09-22 | Repair according to review (reviewed by subagent): before turning on the torque, align the target to the current position (the torque is turned off after the calibration, unfolding it by hand and then turning on the torque will throw it back and fold); the calibration end no longer uses the readback 67 to rewrite the target 42; calibration/undoing in simulation does not touch `calib/`, `poses/`; The offset of the fake bus is encoded by sign-magnitude; when the real serial port is connected, unplug the simulated virtual IMU, and broadcast the connection/unplug to all pages. The calibration confirmation box lists "now → write, how many degrees difference", if the difference is more than 30°, confirm again without stopping; 3D can superimpose "fold for calibration"; do not click the "fold" reminder before the zero point is calibrated |
| 0.14.0 | 2026-09-22 | Simulation mode: The virtual servo follows a trapezoidal curve according to the speed/acceleration register (originally, it only follows the first order when the torque is on), the torque is on by default, and the 30 Hz push state; the "Simulation" column can connect/unplug the virtual IMU small board at any time. 3D was changed to draw only when there are changes (more than 400,000 triangles were drawn at 60 frames, and the confirmation box popped up after a long time after clicking the button). One-click calibration plus benchmark "official folding": the target is calculated according to the official FOLD angle × ±, the zero point after calibration is the official 2048, and the saved posture is converted accordingly; the legs are folded according to the official, the head and neck are straightened, and the 15 points are marked together |
| 0.13.0 | 2026-09-22 | "Official posture" column: four buttons for zero position / standing / sitting / folding (the official keyframe is converted by ±, the folded knee is folded 2° less and does not support the parts); 3D superimposed translucent official posture, and the "actual − official" angle difference is listed joint by joint, used to see how much the zero point is offset. |
| 0.12.0 | 2026-09-22 | optional `--imu-bus`: Read the IMU small board directly from the servo bus, the same sync_read as the main control (address 56, length 15, 200 ranked first), deblock according to the main control criteria (not ready, rejected, frozen, reserved bytes, board fault bit); 200 will be dequeued if there is no response for 5 consecutive frames, and PING separately every 2 seconds. The servo will still read when the small board is not connected;`--fake --imu-bus` There are fake small boards to see the effect. Companion firmware 0.2.0 (Feetech Protocol), HEX hash and RAM address of SWD/J-Link observer updated accordingly |
| 0.11.0 | 2026-09-22 | optional `--imu-swd`: Use ST-Link / DAPLink to read IMU posture via pyOCD without J-Link DLL and configuration files (J-Link still runs `--imu-jlink`, `--imu-swd` would reject it). The same set of protections as the J-Link path: check the voltage before connecting to the chip, compare the on-board Flash, read-only RAM, and CPU pauses without automatic recovery; connect in attach mode, and the actual test will not cause the board to restart. Automatically select when only one debugger is plugged in. UID must be written when multiple debuggers are plugged in. ST-Link incidentally displays the target voltage; pyOCD warnings are also recorded in the IMU log. Web page label showing actual debugger name |
| 0.10.0 | 2026-09-21 | optional `--imu-jlink`: The same WebSocket, log and 3D model combine the servo joint angle and IMU trunk posture; retain the installation direction/reset the display to zero, support no hardware `--imu-demo`, the original interface remains unchanged when IMU is not enabled. The supporting firmware and hardware information are kept together, and only HEX is kept in the repository. |
| 0.9.1 | 2026-09-20 | The original transmission and reception of the serial port is entered into the log file: what is sent in each packet, what is returned by the servo, hexadecimal + register name (`→ #32 Position calibration ff ff 20 02 0b f2` / `← #32 Status 0x00 …`). Operations not supported by Feetech will still return "success". Only by looking at the original bytes can we distinguish between "really done" and "pretended to be done". The 10 Hz status polling is not recorded, otherwise the log will be all about it. |
| 0.9.0 | 2026-09-20 | Rewrite the calibration according to the code review (subagent reviewed all the ones that "will pull the joint away"): the criterion is changed from "the reading is equal to the target" to "the offset register has not changed", because operations that are not supported by Feetech will still succeed;**Gravity sag compensation** ——The joint will fall off in the few milliseconds when the torque is turned off (the measured neck is 0.62 steps/ms, and the USB serial port goes back and forth 1~16 ms). The droop amount is calculated from the "pre-calibration readings, target, and offset changes" and then added back. The zero error under the slow bus drops from 99 steps to 0 in 16 ms; read back to confirm after turning off the torque (losing this packet will cause 0x0B Execute when the torque is on, and pull at full speed once the offset is changed); the target position always writes the current reading, never the target value; if there is an error, write the target in finally, restore the torque, and lock; during the calibration, the bus is exclusive and the acceleration and speed are suppressed; the offset sign direction is detected once (±1 step) at startup (±1 step), no more trial and error for each device; register 31/42/46 is switched to sign-magnitude encoding (originally, negative numbers written in complement will be understood as -32763 hit the limit); the offset range reaches ±2047; when canceling, the newly saved posture after calibration will also be moved back; backup atomic writing, first place the disk and then move the posture. The simulator has added gravity droop and bus delay, and such bugs can now be measured |
| 0.8.1 | 2026-09-20 | Even if the serial port cannot be opened, the page will be opened (the USB is not plugged in, the port number has been changed, and it will no longer crash if it is occupied), return to the fake bus and list the existing serial ports in the log; add a serial port drop-down and "Connect" button on the top bar, plug in the USB and click to take over without restarting the service. |
| 0.8.0 | 2026-09-20 | Calibration is changed from writing 128 to 0x0B command (HD-1910 does not recognize 128 in actual measurement, and the "success" of 0.7. 80 steps); undo only moves the current gesture (0.7.x undo moved the newly saved "station" and "shrink" in the reverse direction, and has been restored according to the log); the backup file name has milliseconds; the single-piece calibration is based on the baseline |
| 0.7.3 | 2026-09-20 | Repair 0.7.1 calibration and all 15 failed (`'_thread.lock' object is not callable`: Serial port mutex lock call `self.lock`, covering the EEPROM lock `lock()` method); export reads until 86 (originally reads 90, the real machine returns "short read"); if an error occurs during the calibration, it will be locked, and the torque will not be restored if an error occurs; log classification + writing file + filtering and copying; single-unit operation change drop-down; protocol level simulator and self-test |
| 0.7.2 | 2026-09-20 | The posture can be deleted (× button, move `poses/.trash/` can be retrieved); the posture button with the same name has the date |
| 0.7.1 | 2026-09-20 | Fix the center calibration: 0.7.0. Write 128 when the torque is on and locked. The servo returns "successful" but is not calibrated at all. Then writing the target as 2048 pulls the joint back to the old zero position. Change to one by one unlock → turn off torque → write 128 → read back and confirm → target → torque recovery → lock; if the calibration is not successful, it will stay put. |
| 0.7.0 | 2026-09-20 | One-click neutral calibration (all or specified ID) + undo; the top bar shows the number of lines, refresh rate, and average voltage; each unit displays the joint angle (referring to the debugging bench of group friends); the direction of 15 units is fully reversed |
| 0.6.0 | 2026-09-20 | Save joint direction `directions.json`, shared by all pages; actual machine verification 23, 13, 30–34 reverse; "Copy robotd direction table"; prohibit browser caching of the page; version number |
| 0.5.0 | 2026-09-19 | "Smart" head movement; the smooth movement is changed to not block the back end; when the phase modification BIT3=0, writing 0 to the speed register equals to stop. |
| 0.4.0 | 2026-09-18 | Center of gravity projection and support area in 3D; smooth movement (the servo follows a trapezoidal curve on its own); target position readback and verification, resending if it has not arrived |
| 0.3.0 | 2026-09-18 | Posture access, "Stand up" and "Stand up" buttons, stand up/retract back sequence, transition time |
| 0.2.0 | 2026-09-17 | Mouth hinge, prompt when torque is not turned on, official stance button, default port changed to 8080 |
| 0.1.0 | 2026-09-17 | First version: slider, real-time readback, 3D following, register export, timing test, ID change, median calibration |

## File

| File | What to do |
|---|---|
| `server.py` | HTTP + WebSocket service, starlette + uvicorn |
| `feetech.py` | Freete protocol: PING / READ / WRITE / SYNC_READ / SYNC_WRITE / REBOOT, register name table |
| `sim_bus.py` / `selftest.py` | Protocol-level servo simulator/backend self-test |
| `servo_report.py` / `test_servo_report.py` | Servo physical examination (read only) / facing `sim_bus` Test of |
| `remote-troubleshooting-handoff.md` | Troubleshooting and calibration process for AI on another computer |
| `logs/` `calib/` | Running log, offset backup before calibration, local, not in the repository |
| `index.html` | Single-file frontend, three.js from CDN |
| `imu_bridge.py` / `test_imu_bridge.py` | J-Link / pyOCD reading, firmware verification, sample decoding and hardware-free testing |
| `test_imu_swd.py` | `--imu-swd`(pyOCD) reader test: use fake pyocd module, no probe |
| `imu_bus.py` / `dxl2.py` | `--imu-bus`：IMU bus reading and DXL2 compatible adaptation |
| `imu_attitude.js` / `test_imu_attitude.cjs` | IMU quaternion, installation orientation and display reference conversion and regression testing |
| `imu-jlink.example.json` / `test_imu_server.py` | Personal Configuration Templates/IMU Integration Testing of Existing Services |
| `build_model.py` | MuJoCo XML + STL → `model/model.json` + `model/meshes.bin`(vertex int16 quantized, 21 MB becomes 2.9 MB) |
| `model/` | Generated model, 14 joints |
