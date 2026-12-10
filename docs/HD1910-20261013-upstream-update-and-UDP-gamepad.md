# 2026-10-13 · Follow up with official 0.17: Move "UDP handle" and "automatic sit down when handle is disconnected" to kissqy base

**Status**: The code is written, the computer joint debugging passed, and 6 rounds of independent audits have been completed (there are no issues that need to be fixed in the last round).**Not on board yet.**Patch only in local branch `hd1910-v164-udp-pad`, and then decide how to make it public after verification with a real machine.
**Foundation**: kissqy V164 (control.40, official 0.15.1 + his Fit HD-1910 adaptation), plus our I²C IMU patch, see [10-12 night flight record](HD1910-20261012-night-IMU-calibration-and-first-steps.md).

**One sentence conclusion**: Official robotd 0.16.2~0.17.1 was released on October 12. The main new function is "UDP handle": insert a handle on the computer and control the duck through the LAN. We did not upgrade the whole thing. We only singled out the UDP controller and "automatically sit down after 1 second when the controller is disconnected" and moved them into kissqy's padd. The line protocol is consistent with the official one byte by byte. The computer side directly uses the official one. `duckctl`.

---

## 1. What is the official update this time and does it have anything to do with us?

| Official update | Relationship with us | Process |
|---|---|---|
| robotd 0.17: **UDP handle**(`netpadd` + PC version `duckctl udp-pad`) | Can replace web handles with many problems ([10-12 Night §1](HD1910-20261012-night-IMU-calibration-and-first-steps.md)), people without Bluetooth controller can also use it | **Move here** |
| The handle is disconnected: it barks and sits down after 1 second of disconnection; no sound is made if the controller is disconnected for less than 1 second (PR #372, #398) | Safety item, Bluetooth controller also benefits | **Move here** |
| The rocker axis can be configured by yourself | Our controller can be used according to the default mapping | Don’t move |
| Beta board features since 0.16: NFC, head IMU, face light, ToF with SPI interface, new camera | Our hardware is no longer available | Don’t move |
| Pause model when picked up | Useful, but not urgent | Let’s talk about it later |
| Training repository: VelStand steering improvements; new VelStand walking model | The new model is trained according to the XL330 servo, HD-1910 cannot be used; the steering improvements will be used when we train the model ourselves. | note |

## 2. Why not upgrade to 0.17 overall?

- Officially changed from 0.15.1 to 0.17.1 **153 files, more than 20,000 lines**. The foundation of kissqy is 0.15.1, and his own padd has changed about 700 lines compared to the official one (wheel test, input settings, handle priority, web handle). The overall upgrade is equivalent to redoing his adaptation.
- **The interface version numbers on both sides are increased respectively, and the numbers do not match.**: kissqy increases from 37 to 40, and the official increases from 37 to 41. The same number has different meanings. Directly apply the official 0.17 handle code, and it will be adjusted to the interface that kissqy's robotd does not have.

## 3. What did you do?

### 3.1 UDP handle

**Practice**：Officially launches another service `netpadd`, and padd share a newly separated mapping library. kissqy's padd has its own key mapping, so instead of copying it, we **A second input source is added to padd**. The keys in the datagram are translated into the same key events as the Bluetooth controller, and the joystick and trigger are the same. The UDP controller can do everything the Bluetooth controller can do, and it uses the same code. The advantage is that there is no need to add new services, no need to change the central control, and no need to change the installation package.

**How to use**:
1. in `/etc/robot/feetech-ft5/robotd.toml` Riga:
   ```toml
   [netpad]
   enabled = true
   port = 4210       # Official default port, duckctl Send here by default
   timeout_ms = 250  # It will be considered disconnected if it is not received for a long time; it must be less than [safety] deadman_ms(Default 500)
   ```
2. `sudo systemctl restart padd`. Saw it in the log `netpad on — reading the pad from UDP` It’s just open.
3. Installed on computer [uv](https://docs.astral.sh/uv/), plug in the handle and run `uvx duckctl@0.17.1 udp-pad <duck IP>`. Windows, macOS, Linux all work.

**Be careful**:
- **When the UDP controller is turned on, neither the Bluetooth controller nor the central control web controller can be read.**, padd reads only one source. Change back `enabled = false` Restart padd and it will be restored.
- **No authentication in LAN**: Whoever can send to this port on the same network can open the duck, let it unload its power, and shut it down. Only turn it on when using it on a trusted network.
- `timeout_ms` written as 0, written no less than deadman, or `port` If written as 0, the newly compiled robotd will reject the entire configuration file and cannot be started, just like the official one.
- padd’s systemd sandbox originally only allowed `AF_UNIX AF_NETLINK`, to receive UDP, add `AF_INET`. Use drop-in to add the already installed board:`/etc/systemd/system/padd.service.d/zzzz-udp-pad.conf` write `[Service]` and `RestrictAddressFamilies=AF_INET`.

### 3.2 The handle automatically sits down when offline

The controller (Bluetooth or UDP) being opened disappears **1 second**Finally, the duck quacks (a questioning sound). First ask the robotd "Is it already sitting?", if not, send `sit_toggle` Sit down. If rejected, keep trying again within 5 seconds. Say hello when the handle comes back. The flashing of less than 1 second makes no sound and does not sit down.

- `sit_toggle` This is the action bound by default under D-pad.**Manually press D-pad down once before boarding the machine**, confirmed that the HD-1910 can sit on it.
- When the model is not open (standing in HOME and not pressing Start for the second time), robotd will reply "the policy is not driving", and padd will treat it as if there is nothing to do and the duck will not move.
- Will not post when already sitting `sit_toggle`, otherwise it will "stand up".

## 4. Problems found during the audit (phenomenon → cause → what to do)

After the modification, a subagent independent review was opened as agreed, with a total of 6 rounds. The following are the problems that were detected and fixed in each round. The audits have been reproduced using scripts:

| Phenomenon | Reason | What to do |
|---|---|---|
| As soon as the UDP controller is turned on on the real machine, the padd cannot be started, it restarts every 5 seconds, and the Bluetooth cannot be read. | The kissqy installation package actually contains `packaging/padd.service`, I only changed `padd/systemd/padd.service` | Add both `AF_INET`, synchronization `packaging/SHA256SUMS` |
| Wi-Fi stuck for a while while pressing Select. After recovering, let go and the duck collapsed (8 out of 24 times) | When reconnecting, the "key originally pressed" was used as the wrong benchmark: the state when the frame was fetched for the first time was used, not the packet of the reconnected packet. | Switch to the reconnection pack of buttons as a benchmark, now 0/24 |
| robotd responded slowly (more than 250 ms), padd thought the handle was broken, all modes were reset, and next time Start changed to "stand up" | When judging the disconnection, the packets queued during the jam were not read first. | Read empty first, then judge |
| During the jam, you let go and walked away. After the jam ended, the duck still pressed the joystick before the jam and walked away for about 0.7 seconds. | Queued old packets are treated as new data | The package read after lag is "untrustworthy": the joystick should be centered and will not be restored until the package is received in real time. |
| Every time it is disconnected normally, there is a false "main loop stuck" warning in the log. | The judgment basis for lagging is wrong (it depends on how long it has been since the client sent a packet, and it should be based on how long it has been since padd read the socket) | Changed to look at the time of "last time the socket was read empty", 0 false warnings |
| Press Select to leave during the lag, and the shutdown will be triggered after the lag is over; if you press X, the forward roll will continue. | The "pressed" state in the queue package is taken seriously, and the lag time is also included in the 2-second long press. | During the untrusted period, long press and re-send will only be timed but not triggered. |
| Release and press Select during lag. Two short presses will turn into one shutdown. | `SelectButton` The old logic: when "release + press" in the same beat, the release is swallowed. kissqy and the official Bluetooth path are also written like this | Calculate release (emergency stop) first, and then restart the time from the current time |

Also fixed: several files were written with Windows line breaks ([Trampling on pit records · Software](../TROUBLESHOOTING.md#software) This was already there, but I stepped on it again); the mismatch has been corrected in the document. `[netpad]` Consequences; requests made when automatically sitting down will no longer display "Your request is denied".

## 5. Test results (on computer)

- Unit test: padd 79/79 (new UDP, disconnection and sitting, lag, etc. tests), stable even after running for 8 rounds; robotd-params 106/106.
- End-to-end: Fake robotd plus simulated duckctl, covering 14 items (packet return, health report per second, Start to stand up, joystick movement, trigger, second computer cannot be snatched away, Select unloading, stop sending after disconnection, bark after 1 second and sit down, come back to say hello, keys pressed during reconnection will not be triggered accidentally, flash will not make a sound, and garbage packets will not be affected), 14/14.
- Compatibility with the official: Use the official 0.17.1 decoder (duckctl uses this code) to receive the return packets and health reports we send.**There is no package that cannot be opened**.
- Official `duckctl` The Windows version of 0.17.1 can run on a computer (`uvx duckctl@0.17.1 udp-pad --help`); it will send packets only when the controller is plugged in, so the section "Computer → Duck" cannot be tested until the computer is on.
- The padd used by the board: aarch64, the maximum requirement of glibc is 2.30 (2.41 on the board), the newly added dynamic library is only what the board already has `libudev.so.1`.

## 6. Known limitations

- **The robotd response is particularly slow.**: The joystick read before the freeze will be fired again, and robotd's deadman will release it for up to 0.5 seconds. Bluetooth controllers have always been like this, and kissqy and the official are the same, and they haven’t changed this time.
- The UDP handle does not have a joystick to press (L3/R3), so kissqy’s L3 pulley stand-up test can only use a Bluetooth handle.

## 7. Steps to use the computer (after turning on the new card)

1. Use the deployment script to install the new padd: first back up the original version, then change the release list and add `AF_INET` Release. If something goes wrong, a command will be rolled back.
2. **Use the Bluetooth controller first**Confirm that standing and walking are the same as before.
3. Press the D-pad manually to see if you can sit down.
4. Turn off the handle and see if it barks and sits down after 1 second.
5. Open the UDP handle and run it on the computer `uvx duckctl@0.17.1 udp-pad <duck IP>`. When the computer is in TUN mode such as Clash, packets sent to the LAN may be intercepted. If the connection cannot be made, turn off TUN first, or set the LAN to direct connection.

## 8. Next step

- Get on the computer and run through Section 7, and the results are here.
- After the real machine verification is passed, we will decide how to make the patch and deployment script public (our own fork, or submit an Issue with a link to kissqy).
