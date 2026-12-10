# 2026-09-28: DHCP Fix and Read-Only HAT Servo Test

Dates in this log follow the debugging PC; the board's system clock has not been verified for sync, so its log timestamps are not used to infer wall-clock date.

## Networking Results

The 2026-09-20 image configured `wpa_supplicant` for wireless auth, but the default netplan matched wired interfaces only and omitted DHCP for `wlan0`. The fix adds `/etc/systemd/network/25-wlan0.network`:

```ini
[Match]
Name=wlan0

[Network]
DHCP=ipv4
```

Measured on our local personal image:

- Successfully logged in over Wi-Fi SSH; hostname `radxa-zero3`.
- OS: Armbian 26.2.1 Trixie, kernel `6.1.115-vendor-rk35xx`.
- `networkctl status wlan0` showed `Network File: /etc/systemd/network/25-wlan0.network`, state `routable (configured)` / `online`, with a DHCPv4 lease and default route.
- Both `systemd-networkd` and `wpa_supplicant@wlan0` were active; NetworkManager was not enabled; `systemctl --failed` reported zero failed units.
- At initial check (~6 minutes uptime), CPU temperature was ~56 C. Kernel logs still showed warnings for display/GPU, Ethernet, and boot-time SD tuning -- SSH login alone does not mean all hardware has zero issues.

This confirms the fix works on the current board and Wi-Fi environment. Repeated cold boots and other routers were not tested, so it cannot be claimed that all networking issues are solved. The old public Release `.img.xz` and checksums were not replaced; users still need to add the config per [the image guide](IMAGE_USAGE.md#4-connect-to-wi-fi).

## HAT UART Test

`/dev/ttyS2` exists on the board with no process holding it; `serial-getty@ttyS2` and `serial-getty@ttyFIQ0` are both masked. Tested through the HAT at **1,000,000 baud** using protocol `PING` / `READ` only -- no register writes, torque-on, calibration, or motion commands were sent.

Initial read: 13 servos replied; IDs 23 and 34 did not. A full ID scan and follow-up checks showed:

- All 14 joint IDs `10-14`, `20-24`, `30-33` responded.
- User confirmed the mouth servo was reassigned from 34 to 29, so no response on 34 is expected; ID 29 was only checked for firmware/model fields and excluded from further tests.
- ID 23 (left knee) showed intermittent timeouts; a failed first scan alone does not prove hardware damage or disconnected wiring.

Ran 20 consecutive rounds of individual reads on feedback registers `56-70` across those 14 joint servos:

| Target | Success / Attempts | Observation |
|---|---|---|
| ID 23 (left knee) | 18 / 20 | 2 attempts received no frame header; successful replies had status code 0 |
| Remaining 13 joint servos | 20 / 20 each | Status code 0 on all replies, no checksum or ID errors |

Supply voltage during reads was ~7.4-7.5 V and servo temperatures were ~30-33 C. In the register snapshot, all 14 joint servos had torque enable = 0, status = 0, operating mode = 4. This is a short read-only bus check, not a loaded or motion stability test.

## Pending Items Before Motion

1. **Intermittent communication on ID 23.** Shut down cleanly and disconnect HAT power before inspecting that servo's plug, harness, and power leads, then retest; swap with a known-good cable/port if needed. Current data alone cannot isolate cable, contact, servo, or bus-timing causes.
2. **Unloading protection settings.** Register 19 read `4` on all 14 joint servos. Per the repo's Feetech memory table, that enables only the overheat protection bit and leaves voltage, overcurrent, and overload unloading bits disabled; this run only read registers without modifying them. Thresholds must also be checked per model -- flipping bits alone does not constitute protection acceptance.
3. **Zero pose and mechanical range.** Whether `2048` corresponds to a safe assembled zero for every joint must be verified joint by joint; a large calibration offset alone does not prove misassembly. Once protection and comms are verified, perform low-speed, small-range motion tests with the robot supported.
4. **Other subsystems.** `/dev/video*` did not appear on this Armbian boot; camera configuration and retesting remain pending. No policy model or robot motion was executed in this session.

## Wi-Fi Web Console on Board

`servo-web` 0.15.2 was then deployed to `/home/duck/servo-web` on the board, started via manual service `microduck-servo-web`, and accessed in a browser at `http://<board-IP>:8080/`. Verified index page, model assets, `/api/info`, and live WebSocket telemetry with `fake=false` on `/dev/ttyS2`. That startup scan found 13 servos; ID 23 did not reply at startup and was omitted from auto-polling, so healthy polling of the other 13 does not imply ID 23 recovered.

Startup arguments managed `20-24`, `30-33`, `10-14`, excluding mouth ID 29 per user request. Auto-start on boot is disabled; this is a standalone board deployment not packaged in the public base image. Service commands:

```bash
sudo systemctl status microduck-servo-web --no-pager
sudo systemctl stop microduck-servo-web   # stop before running other bus test tools
sudo systemctl start microduck-servo-web  # start manually after board reboot if needed
```

Before deployment, `servo-web` was fixed to stop automatically unlocking speed/acceleration limits on serial connect; 0.15.2 only scans and reads present state at startup without writing motion settings. Protocol simulator regression tests and self-tests passed. The web UI still exposes live motion and calibration buttons (it is not a strictly read-only UI); this check only opened the page and read state without triggering those buttons.

Raw read-only register snapshots and consecutive read stats are saved on the debugging PC under `Radxa-Zero3W/<debug-logs>/`. Results cover only the devices and operations listed here.

## Follow-Up: Head-Bus Test and Sync-Read Fix

The user then moved HAT DATA to head servo ID 33 to continue isolating intermittent timeouts. We found and independently reproduced a cascading misattribution bug where `sync_read` matched replies sequentially against expected IDs; fixed it to bucket replies by actual returned ID and updated the board's web console to 0.15.3. Over 200 frames on the fixed web UI, all 14 servos read cleanly; raw packet-capture runs still showed occasional missed replies on IDs 31/33, so physical bus issues cannot be ruled out. See [detailed debug log](HAT_SERVO_TIMEOUT_DEBUG-20260928.md) for power, grounding, interface circuit analysis, and follow-up single-variable tests.
