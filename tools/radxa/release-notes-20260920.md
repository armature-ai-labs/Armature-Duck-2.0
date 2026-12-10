> **This Release was withdrawn on 2026-10-21** (obsolete). For a ready-to-flash image, use the [replica release image](https://github.com/fanhao375/microduck-replica/releases/latest). The original release notes are preserved below for reference.

> **2026-09-29 First-login erratum: use `root` / `1234` first.** The public image does not have `duck` yet; `duck / duck1234` is only created and the root password changed to `duck1234` after completing the Armbian first-login wizard. This was verified read-only against the public image's account database and first-login scripts. Earlier notes saying "log in as `duck` directly with the same initial root password" were incorrect. Change both default passwords immediately after completing the wizard.
>
> **2026-09-28 Networking erratum:** The older card-building script omitted DHCP configuration for `wlan0`. Even with a valid Wi-Fi SSID and password, the board could fail to get an IPv4 address and remain unreachable via SSH. The repository script is now fixed; existing cards can add the config per the instructions below without reflashing.
>
> **The `.img.xz` image and `sha256.txt` in this Release remain the original 2026-09-20 files and do not include this fix.** Only the Release notes, accompanying user guide, and repo card-building script were updated. `/root/CONNECT_WIFI_FIRST.txt` (the on-card Wi-Fi note) inside that image is outdated -- follow the updated guide instead. Our locally fixed personal image has been verified on hardware to acquire a DHCP lease and accept SSH (`networkctl` confirmed the new config); that is a single-device check and does not mean the public image was replaced or all connectivity issues are resolved.

This is a community image addressing a boot compatibility issue encountered on our local Radxa Zero 3W V1.12 (AIC8800 Wi-Fi): it keeps Armbian 26.2.1 Trixie vendor 6.1.115 minimal's kernel and OS packages, replaces the bootloader with Radxa's, and adjusts boot, login, and network settings. Other board batches require separate verification.

A separate 20260929 DHCP-fix candidate is also published while preserving the old files here. The candidate passed offline checks only and has not been hardware-tested on an SD card. Offline checks also found that the older image carried pregenerated SSH host keys; on existing cards, regenerate unique host keys from a local terminal per the [updated usage guide](https://github.com/fanhao375/microduck-replica/blob/master/tools/radxa/IMAGE_USAGE.md#old-cards-regenerate-ssh-host-keys) without reflashing.

**A double-blink green LED can be normal `heartbeat` and cannot alone indicate boot failure or image corruption.** A base image also does not mean full robot software is installed; networking, camera, and servo control must be verified separately.

### Which File to Download

| File | Notes |
|---|---|
| `armbian-26.2.1-zero3w-v1.12-bootfix-20260920.img.xz` | Original public image without Wi-Fi credentials; Wi-Fi and DHCP must be configured after flashing. Flash with Rufus / balenaEtcher / Armbian Imager |
| `sha256.txt` | SHA256 for the original image above, unchanged |
| `radxa-zero3w-image-guide-zh.md` | Updated 2026-09-29: initial root login, post-wizard accounts, old-card DHCP fix, changing Wi-Fi, USB ports and power notes; synchronized with the [repo image usage guide](https://github.com/fanhao375/microduck-replica/blob/master/tools/radxa/IMAGE_USAGE.md) |

SHA256 of the original `.img.xz` file:

```text
4de8a355d3d9180e465af486c409e9b3e4ac82c0e241dc73d4fc0f0db7a67579
```

### First Flash and Login

1. Verify the checksum and flash to an SD card of at least 8 GB.
2. Connect the board's **`5V IN / USB_OTG` (USB 2.0) port** to your PC with a **data-capable USB cable**, powered solely via USB. The other **USB 3.0 Host** port is for peripherals, not for PC access to the board's USB serial gadget.
3. Wait about 2-3 minutes on first boot; once booted and the USB gadget loads, a COM port should appear on the PC. Open the serial terminal at **115200 8N1**, press Enter, and log in first as **`root` / `1234`**. Only after completing the Armbian wizard (choose `bash` when prompted for shell) are `duck` / `duck1234` created and the root password updated to `duck1234`. Still in the root shell, run `passwd` and `passwd duck` to change both passwords, then use `duck` for routine logins. If the wizard was interrupted, accounts may be in an intermediate state -- log back in with the already-updated root password to finish the wizard rather than reflashing. If no COM port appears, check the port, cable, and power supply first instead of judging solely by the green LED.
4. Public images have no preconfigured Wi-Fi. Configure wireless auth and DHCP per Section 4 ("First-Time Wi-Fi Setup or Changing Networks") of the [image usage guide](https://github.com/fanhao375/microduck-replica/blob/master/tools/radxa/IMAGE_USAGE.md#4-connect-to-wi-fi); the base image does not include NetworkManager, so `nmtui` is unavailable.

**HAT power warning:** The HAT / 40-pin 5V rail shares the same power net as `USB_OTG` VBUS; do not simultaneously power from the HAT and a normal PC USB data cable. To switch to USB serial, shut down cleanly, disconnect HAT power, then power via USB alone; when powered by the HAT, prefer Wi-Fi + SSH.

### Old Card Already Has Wi-Fi Configured: Adding DHCP Only

The steps below apply to this project's base image still using `wpa_supplicant` + `systemd-networkd`. If you have already migrated to NetworkManager, check connection and IPv4 DHCP through NetworkManager instead -- never run two wireless management stacks at once.

Log in via USB serial or a local terminal, keeping your existing Wi-Fi SSID and password, and run:

```bash
sudo mkdir -p /etc/systemd/network
sudo tee /etc/systemd/network/25-wlan0.network >/dev/null <<'NETWORK'
[Match]
Name=wlan0

[Network]
DHCP=ipv4
NETWORK
sudo chmod 644 /etc/systemd/network/25-wlan0.network
sudo systemctl enable --now systemd-networkd wpa_supplicant@wlan0
sudo networkctl reload
sudo networkctl reconfigure wlan0
```

Wait about 30 seconds, then check:

```bash
sudo wpa_cli -i wlan0 status   # expect wpa_state=COMPLETED
ip -4 a show wlan0            # expect router-assigned IPv4 address
ip -4 route                   # expect default route
networkctl status wlan0       # check matched config and DHCP state
```

Default netplan matches wired interfaces only; `wpa_supplicant` handles wireless auth, while `25-wlan0.network` lets `systemd-networkd` request an IPv4 address for `wlan0`. **Entering a Wi-Fi password alone does not configure DHCP.**

If still unreachable, check in order: `wlan0` exists -> wireless auth completed -> IPv4 address and default route obtained -> PC and board are on the same reachable LAN. If auth is incomplete, check SSID, password, signal, and router security mode; this patch cannot fix auth issues. See the accompanying guide for full diagnostic commands.

### Switching PCs or Switching Wi-Fi Without Reflashing

- **Switching PCs does not require reflashing.** As long as the PC and board are on the same reachable LAN, connect with `ssh duck@<board-IP>` (guest Wi-Fi or AP isolation can block peer access).
- **Switching Wi-Fi requires updating the network credentials, not reflashing.** Reconfigure from USB serial or a local terminal per Section 4 of the guide; restarting the wireless service drops the previous Wi-Fi SSH session.
- DHCP leases can change, so re-check the IP via `ip -4 a show wlan0` on the board or your router's client list instead of assuming an old address.
- To bake your own Wi-Fi into the card before flashing, use the fixed [card-building script and config](https://github.com/fanhao375/microduck-replica/tree/master/tools/radxa). Keep self-built images containing credentials private; never upload them publicly.

Because this image's wireless credentials are not in netplan, **do not follow upstream `migrate-network.sh` -> reboot directly**. Keep your working connection first and adapt credential import, old-service teardown, and recovery before migrating, or network managers may conflict / lose credentials and lock you out on reboot.

### Bootloader, Peripherals, and Board Batches

The base image uses `u-boot-rk2410` and boots via `extlinux.conf`, enables `uart2-m0` and `dwc3-peripheral` overlays, and moves the login console from the servo UART to the USB gadget. These enable `/dev/ttyS2` servo UART and USB serial login, and do not mean robot control software is installed or hardware is accepted.

On 2026-09-28 our local board completed read-only HAT bus tests, fixed `sync_read` ID bucketing, and deployed web console 0.15.4; while holding pose for ~64 s, all 14 servos returned 3000/3000 valid packets with zero errors in window (~46.87 Hz actual vs 50 Hz target). Occasional missed replies still occurred in other intervals, and protection, motion, and a full control loop remain unverified; that separately deployed web console is not in this image. See the [3000-round summary](https://github.com/fanhao375/microduck-replica/blob/master/tools/radxa/HOLD_POSE_50HZ_STATE-20260928.md).

A community member reported booting their V1.12J / AIC8800DS2 board using **B1 bootloader + B1 DTB + Armbian 6.1.115 kernel + Trixie userland**; this project has not independently verified that combination. Do not assume DTBs are universal solely because both kernels are 6.1; UART and USB overlays must still be checked after swapping DTBs. See Section 6 of the guide for notes and cautions.

On 2026-09-28 camera testing on **official Radxa B1** detected IMX219 and completed a 40-frame capture after adjusting ribbon orientation/contact; retesting on this project's Armbian image is pending. See [wiring diagram and debug log](https://github.com/fanhao375/microduck-replica/blob/master/tools/radxa/CAMERA_DEBUG-20260928.md).

### Sources and Licenses

- Base image: [Armbian Official Radxa Zero 3 Image](https://www.armbian.com/radxa-zero-3/), 26.2.1 Trixie vendor 6.1.115 minimal, GPL and respective component licenses.
- Bootloader: Radxa [`u-boot-rk2410`](https://radxa-repo.github.io/bookworm/pool/main/u/u-boot-rk2410/) `2017.09-64-39cd993`, GPL-2.0.
- Card-building steps: [`build-armbian-card.sh`](https://github.com/fanhao375/microduck-replica/blob/master/tools/radxa/build-armbian-card.sh); the current script includes the DHCP, first-login note, and SSH host key fixes, so its output will not match the older image preserved here byte-for-byte.

Community-built image, not an official Armbian or Radxa release. Open an [issue](https://github.com/fanhao375/microduck-replica/issues) in this repository with your board revision and redacted logs.
