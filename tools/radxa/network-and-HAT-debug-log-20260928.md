# 2026-09-28: DHCP repair and HAT servo read-only actual test

The date of this record is based on the debugging computer; the motherboard system time has not yet been confirmed to be synchronized, and its log time is not used to infer the actual date.

## Networking conclusion

The previous image was configured on September 20 `wpa_supplicant` Wireless authentication, but the default netplan only matches wired interfaces and does not give `wlan0` Configure DHCP. Fixed as new `/etc/systemd/network/25-wlan0.network`:

```ini
[Match]
Name=wlan0

[Network]
DHCP=ipv4
```

Actual measurement on the local personal image:

- Successfully logged in via WiFi SSH with hostname `radxa-zero3`.
- System is Armbian 26.2.1 Trixie, kernel `6.1.115-vendor-rk35xx`.
- `networkctl status wlan0` Display `Network File: /etc/systemd/network/25-wlan0.network`, status `routable (configured)` / `online`, obtain the DHCPv4 address and default route.
- `systemd-networkd` and `wpa_supplicant@wlan0` is active; NetworkManager is not enabled;`systemctl --failed` No failed service.
- About 6 minutes after startup during the first check, the CPU temperature is about 56°C. The kernel log still shows alarms such as GPU, Ethernet, and SD tuning during the startup phase. "Being able to SSH" cannot be taken as saying that all hardware is fine.

This proves that this fix is ​​effective in the current motherboard and wireless environment. Without multiple cold starts and other router compatibility tests, we cannot claim that all networking issues have been resolved. Public Release's old `.img.xz` The sum check value is not replaced, the user still needs to press[Instructions for use](image-usage.md#4-connect-to-wifi)Supplementary configuration.

## HAT serial port test

Motherboard `/dev/ttyS2` Exists, no process occupied;`serial-getty@ttyS2` and `serial-getty@ttyFIQ0` All are masked. via HAT to **1,000,000 baud** Testing, only protocols allowed `PING` / `READ`, no write register, turn on torque, calibration or motion command was sent.

First reading: 13 servos responded successfully; No. 23 and No. 34 did not respond. A full ID scan and subsequent review revealed:

- Joint ID `10–14`, `20–24`, `30–33` All responded, 14 in total.
- User confirmed that the mouth has been changed from 34 to 29, so 34 not responding is expected; 29 stops further testing once only the firmware/model field is recognized.
- There is intermittent non-response in the left knee of No. 23, and it cannot be determined as damaged or disconnected based on the first scan results.

Read the feedback registers of the above 14 joint servos one by one for 20 consecutive wheels. `56–70`:

| Object | success/number of times | Observation |
|---|---|---|
| No. 23 Left Knee | 18 / 20 | No frame header received 2 times, status code of successful response is 0 |
| The remaining 13 joint servos | 20 / 20 each | Status codes are all 0, no verification error or ID error |

The voltage during reading is about 7.4–7.5V, and the temperature is about 30–33°C. In the register snapshot, the torque switches of the 14 joint servos are all 0, the status bits are 0, and the operating mode is 4. This is a short-term read-only communication check, not a load or motion stability test.

## Pending processing before exercise

1. **Intermittent communication problem on the 23rd.** Shut down the machine normally and disconnect the HAT input, then check the servo's plugs, cables and power supply connections, and then retest; if necessary, compare with the cables/interfaces that have communicated normally. The available data does not determine whether it is a cable, contact, device or bus timing issue alone.
2. **Uninstall protection configuration.** The 14 joint servo registers 19 read are all `4`. According to the repository Feetech memory table, it only sets the overheat protection bit, but does not set the voltage, overcurrent and overload unloading bits; this time it is only read and not modified. The threshold also needs to be checked based on the specific model. Just turning on the switch cannot be regarded as passing the protection acceptance.
3. **Zero return attitude and mechanical range.** Whether the value 2048 corresponds to the safe assembly zero position of each joint needs to be confirmed joint by joint; if the calibration offset is large, the assembly error cannot be determined based on the numerical value alone. After the protection and communication are confirmed, low-speed and small-scale verification is performed under the condition that the machine body is supported.
4. **Other functions.** Armbian startup does not appear this time `/dev/video*`, camera configuration/retest is still pending. No policy models or robot actions were run this time.

## WiFi debugging web page on the motherboard

Subsequently `servo-web` 0.15.2 Deployed to the motherboard `/home/duck/servo-web`, start manual service `microduck-servo-web`, the browser passes `http://%E4%B8%BB%E6%9D%BFIP:8080/` Visit. Verified home page, model resources,`/api/info` and WebSocket real-time data are normal,`fake=false`, the serial port is `/dev/ttyS2`. This time the scan was started and 13 were obtained; No. 23 did not respond at that time, so automatic polling was not included. The normal polling of the remaining 13 cannot be regarded as No. 23 having been restored.

Start parameter management `20–24`, `30–33`, `10–14`, ​​exclude mouth 29 according to user requirements. The service is not enabled to start automatically at boot; this is a separate deployment on the motherboard and is not packaged into a public base image. Operation command:

```bash
sudo systemctl status microduck-servo-web --no-pager
sudo systemctl stop microduck-servo-web   # Stop before switching to other bus test tools
sudo systemctl start microduck-servo-web  # Manually start when needed after the motherboard restarts
```

Before deployment, the behavior of automatically releasing the speed/acceleration limit when the debugging station is connected to the serial port has been corrected; 0.15.2 starts only scanning and reading phases, and does not write motion settings. The regression test and self-test of the protocol simulator passed. The web page still has physical movement and calibration buttons, and it is not a read-only page with limited functions; this acceptance only accesses the page and reads the status, and does not trigger these buttons.

Raw read-only register snapshot and continuous read statistics have been saved on the debugging computer `Radxa-Zero3W/debug log/`. Actual test results only cover the equipment and operations listed in this article.

## Follow-up: Header access and synchronous reading repair

Then the user changed the HAT DATA to the No. 33 head servo and continued to troubleshoot occasional timeouts. Found and independently reproduced the associated misjudgment caused by sequentially matching IDs in synchronous reads. This has been fixed to archive according to the actual response ID, and the mainboard debugging console has been updated to 0.15.3. After the repair, 14 out of 200 frames of the web page were successfully read; the original packet return experiment still had 31/33 occasional missing responses, so it cannot be judged that the physical problem has disappeared. See the power supply, common ground, interface circuit and subsequent single variable test.[Detailed investigation records](HAT-servo-timeout-troubleshooting-20260928.md).
