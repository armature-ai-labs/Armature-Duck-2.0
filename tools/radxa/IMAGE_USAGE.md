# Radxa Zero 3W: Bootable Armbian SD Card (Image Usage Guide)

> **2026-10-21: Both September base-pack images (20260920 and 20260929) have been removed from Releases** as obsolete. For a ready-to-flash card, use the [replica release image](https://github.com/fanhao375/microduck-replica/releases/latest): flash and boot directly, with the main daemon, walking policy, and Studio preinstalled. The card-building scripts in this directory are kept and still work if you want to build a card yourself; references below to those two Releases are kept as historical records.

This image addresses an issue encountered on our local board: **the tested official Armbian image failed to boot on Radxa Zero 3W V1.12** (no login prompt, unreachable on LAN). Replacing the bootloader with Radxa's own bootloader enables it to boot. The official Armbian kernel and OS packages are preserved, with adjustments limited to bootloader, startup, login, and network configuration.

The public image **does not include a Wi-Fi SSID or password**. On first boot, wait about 2-3 minutes, then log in over USB serial to configure the network. Wait time and green LED blinking alone do not substitute for verifying actual login.

- Target hardware: **Radxa Zero 3W V1.12** (batches manufactured after 2024-11 with AIC8800D80 Wi-Fi); see Section 6 below for other batches.
- Base image: Armbian 26.2.1 Trixie vendor kernel 6.1.115 minimal (stock upstream).
- Root cause and diagnosis: [Pitfalls Log](../../%E8%B8%A9%E5%9D%91%E8%AE%B0%E5%BD%95.md#%E8%BD%AF%E4%BB%B6).

> 2026-09-28 camera update: After adjusting the ribbon cable orientation/contact, official Radxa B1 detected the IMX219 sensor and completed a 40-frame 1920x1080 short capture test. Switching back to this project's Armbian image for retesting is next; results on the official OS cannot yet be treated as camera acceptance on this image. See [wiring diagram and full log](CAMERA_DEBUG-20260928.md). A double-blink green LED can be normal `heartbeat` and cannot alone indicate boot failure.

> **2026-09-28 networking erratum:** The 2026-09-20 card-building script omitted DHCP configuration for `wlan0`. Saving the Wi-Fi SSID and password only configures authentication; the default netplan covers wired interfaces only. The script is now fixed; existing cards can add the config per Section 4 without reflashing just for this. Release asset `armbian-26.2.1-zero3w-v1.12-bootfix-20260920.img.xz` remains unchanged with the same SHA256 and **does not contain this DHCP fix**; `/root/CONNECT_WIFI_FIRST.txt` on that card is also outdated -- follow this guide instead. Our locally fixed personal image has been tested on hardware to obtain a DHCP IP and accept SSH logins (`networkctl` confirmed the new config is active); this does not mean the public image was replaced or that all connectivity issues are solved. See [network & HAT test log](NETWORK_HAT_DEBUG-20260928.md).

> **2026-09-29 update:** First login must use `root / 1234` (see Section 3). A separate DHCP-fix candidate image is also provided while keeping the old version; the candidate passed offline checks for DHCP, first-login mechanism, file diffs, and privacy items, and **has not yet been flashed and tested on hardware**. It remains a base OS without robot runtime, web servo console, or policies.

## 1. Differences from the Official Armbian Image

Key changes (DHCP was added in the 2026-09-28 script fix; older Release images require manual setup):

| Change | Reason |
|---|---|
| Replaced bootloader with Radxa `u-boot-rk2410` (`idbloader.img` @ sector 64, `u-boot.itb` @ sector 16384) | Resolved the boot compatibility issue observed on our local board; exact package version and SHA256 are pinned in the card-building script |
| Added `/boot/extlinux/extlinux.conf` | Radxa U-Boot boots via extlinux and ignores Armbian's `boot.scr` |
| Enabled `uart2-m0` and `dwc3-peripheral` overlays; set kernel console to `tty1` | `uart2-m0` exposes `/dev/ttyS2` (40-pin header UART for servos), `dwc3-peripheral` turns the OTG port into a USB serial device, and kernel logs stop spamming the servo bus |
| Enabled `g_serial` + `serial-getty@ttyGS0` login console; disabled login consoles on `ttyS2` / `ttyFIQ0` | Allows rescue login over USB even without network; if `agetty` holds `ttyS2`, servos cannot communicate |
| Configured wireless auth and `wlan0` DHCP | Wi-Fi builds prefill credentials; both build modes write `25-wlan0.network` to cover wireless DHCP missing from default netplan. Older Release images need manual config |

## 2. Flashing the SD Card

| Version | Differences |
|---|---|
| 20260920 original public release | Original file and SHA256 preserved; requires manual DHCP setup, on-card instructions are inaccurate, SSH host keys should be regenerated |
| 20260929 candidate release | Preconfigured DHCP, updated on-card first-login notes, removed pregenerated SSH host keys; offline-verified only, not yet hardware-tested |

Use Rufus, balenaEtcher, or Armbian Imager with an 8 GB or larger SD card. Verify the download hash first:

```powershell
# Windows PowerShell
Get-FileHash .\armbian-26.2.1-zero3w-v1.12-dhcpfix-20260929.img.xz -Algorithm SHA256
```

```bash
# Linux / macOS
sha256sum armbian-26.2.1-zero3w-*.img.xz
```

Flash only after matching the `SHA256` on the release page. Rufus can flash `.img.xz` directly without manual extraction.

If using the older release, replace the filename with `armbian-26.2.1-zero3w-v1.12-bootfix-20260920.img.xz` and check against the **older** Release checksum -- do not mix checksum files between versions.

## 3. First Boot

1. Insert the SD card and connect the board's **`5V IN / USB_OTG` (USB 2.0) port** to your PC using a data-capable USB cable, powered via PC USB. The other **USB 3.0 Host** port is for peripherals such as URT-2 or USB drives and will not expose the board's USB serial gadget to a PC.
2. Wait about 2-3 minutes. Once booted and the USB gadget loads, a **COM port** (USB serial device) should appear in Device Manager. Open it in PuTTY / MobaXterm / a serial terminal at **115200 8N1** and press Enter. If no COM port appears, check the port, cable, and power supply first -- do not judge OS/image health from the green LED alone.
3. **Log in initially with `root` / `1234`.** Follow the Armbian first-boot wizard to initialize the system; when prompted for a shell, you may choose `bash`. Only after the wizard reads the presets inside the image does it change the root password to `duck1234` and create `duck` / `duck1234`. Switch to the regular user only after seeing confirmation that `duck` was created; do not use `duck` on the very first login prompt.
4. **Change default passwords immediately after completing the wizard.** While still in the root terminal, run:

```bash
passwd            # change root password
passwd duck       # change duck password
```

Use `duck` for subsequent logins. If already in a `duck` shell, use `passwd` for your own password and `sudo passwd root` for root. If you built your own card with modified `card.conf`, use your own presets.

**Why did the old instructions fail to log in?** A read-only inspection on 2026-09-29 of the 2026-09-20 public image confirmed that `/etc/passwd` did not contain `duck` yet and root's hash matched `1234`. `PRESET_ROOT_PASSWORD` and `PRESET_USER_NAME` are only consumed by `/etc/profile.d/armbian-check-first-login.sh` launching the first-login wizard after root logs in -- they are not initial auth credentials. Earlier notes stating "log in initially as `duck / duck1234`, same password for root" were incorrect. If the wizard exited midway, the root password may already have changed while `duck` has not yet been created; log back in with the updated root password to finish the wizard, or run `id duck` in an existing root shell before blindly reflashing.

Seeing no boot log over the USB serial port is expected: the kernel console is directed to `tty1`, reserving the USB serial port for login.

### Old Cards: Regenerate SSH Host Keys

The 2026-09-20 public image shipped with pregenerated SSH host keys, so cloned cards share identical keys. The 2026-09-29 candidate image removed those files, kept an empty `machine-id`, and verified that `sshd-keygen.service` is enabled to run `ssh-keygen -A` on first boot. That was a static check; first-boot execution on the new candidate remains to be tested on hardware.

For cards already flashed with the older image, run the following over **USB serial or a local console** after first login to regenerate unique host keys without reflashing:

```bash
sudo rm -f /etc/ssh/ssh_host_{rsa,ecdsa,ed25519}_key{,.pub}
sudo ssh-keygen -A
sudo systemctl restart ssh
sudo ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
```

The host fingerprint will change. If your PC's SSH client later warns of a host key mismatch, verify the fingerprint against the one printed locally on the board above, then remove the old entry on your PC with `ssh-keygen -R <board-IP>` and reconnect.

**When already powered via the HAT / 40-pin header:** Do not simultaneously connect a standard USB data cable using the method above.
Per pages 20 and 22 of the official Radxa Zero 3W V1.12 schematic, pins 2/4 of the 40-pin header and the OTG port's VBUS share the same `+5V_INPUT` net, so a normal USB data cable will parallel the PC's 5V supply with the HAT's 5V output. While debugging under HAT power, prefer Wi-Fi + SSH login; if USB serial is needed, shut down cleanly and disconnect HAT power before switching to USB-only power.

Erratum (2026-09-28): Earlier text in this section mistakenly named the "USB 3.0 port" as the PC connection port; corrected per [Radxa's official port documentation](https://docs.radxa.com/en/zero/zero3) and the V1.12 schematic.

## 4. Connect to Wi-Fi

The steps below apply to this project's Armbian base image using `wpa_supplicant` + `systemd-networkd`. If you later migrate to NetworkManager, manage connections through NetworkManager only -- do not run two wireless management stacks simultaneously. The base image does not include NetworkManager / `nmtui`.

Wireless credentials on this image are not stored in netplan, so do not blindly follow upstream `migrate-network.sh` migration steps; credential import, legacy service teardown, and recovery must be handled first (see [directory README](README.md)).

### Wi-Fi Already Configured, Adding DHCP Only

Once you have confirmed your Wi-Fi SSID and password are correct, log in via USB serial or local terminal and run:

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

This keeps your existing Wi-Fi auth config intact. Proceed to "Verify Connection" below; adding DHCP alone will not fix wrong passwords, driver issues, or power issues.

### First-Time Wi-Fi Setup or Changing Networks

Operate via USB serial or a local terminal. The commands below replace any existing Wi-Fi config; restarting the wireless service will drop an active Wi-Fi SSH session. Replace the example SSID and password with your own, and set `country` to your actual two-letter country code (e.g., `CN` for China):

```bash
sudo mkdir -p /etc/wpa_supplicant /etc/systemd/network
sudo tee /etc/wpa_supplicant/wpa_supplicant-wlan0.conf >/dev/null <<'CONF'
ctrl_interface=DIR=/run/wpa_supplicant GROUP=netdev
update_config=1
country=CN

network={
    ssid="YOUR_WIFI_SSID"
    psk="YOUR_WIFI_PASSWORD"
    key_mgmt=WPA-PSK
    pairwise=CCMP
    ieee80211w=0
    scan_ssid=1
    priority=10
}
CONF
sudo chmod 600 /etc/wpa_supplicant/wpa_supplicant-wlan0.conf
sudo tee /etc/systemd/network/25-wlan0.network >/dev/null <<'NETWORK'
[Match]
Name=wlan0

[Network]
DHCP=ipv4
NETWORK
sudo chmod 644 /etc/systemd/network/25-wlan0.network
sudo systemctl enable --now systemd-networkd
sudo systemctl enable wpa_supplicant@wlan0
sudo systemctl restart wpa_supplicant@wlan0
sudo networkctl reload
sudo networkctl reconfigure wlan0
```

Restarting `wpa_supplicant@wlan0` explicitly reloads the new SSID and password; `enable --now` alone does not make an already-running service reread its config.

### Verify Connection

Wait about 30 seconds, then run:

```bash
sudo wpa_cli -i wlan0 status   # Expect wpa_state=COMPLETED on auth success
ip -4 a show wlan0            # Check if an IPv4 address was assigned
ip -4 route                   # Check for default route
networkctl status wlan0       # Check matched network file and DHCP state
```

`wpa_supplicant` handles wireless association, while `systemd-networkd` requests an IPv4 lease per `25-wlan0.network`.
The image's stock `/etc/netplan/10-dhcp-all-interfaces.yaml` only matches `e*`, `lan[0-9]*`, and `wan[0-9]*`, and **will not obtain an address for wlan0**.

The `WPA-PSK` / `CCMP` / `ieee80211w=0` settings come from prior AIC8800 debugging for WPA2 compatibility; they require the router to allow WPA2-PSK / AES and will not work on WPA3-only or mandatory-PMF networks. If mixed-mode handshakes fail, test against a pure WPA2 network first rather than attributing all auth failures to a single cipher.

Troubleshooting order: if `wlan0` is missing, check hardware/driver; if auth is not `COMPLETED`, check SSID, password, signal, and router security mode; if auth completes with no IPv4, check DHCP config, network management services, and router DHCP leases. For deeper logs:

```bash
sudo journalctl -b -u wpa_supplicant@wlan0 -u systemd-networkd --no-pager -n 80
```

Redact your SSID and personal details before sharing logs, and never upload auth config files containing passwords.

Once connected, look for `radxa-zero3` in your router and use `ssh duck@<board-IP>` without needing the serial cable.

**Switching PCs does not require reflashing:** your PC and board only need to be on the same reachable LAN (guest Wi-Fi / AP isolation may block peer access). **Switching Wi-Fi networks requires updating the config** (the board cannot learn new passwords automatically); reconfigure per this section without reflashing. DHCP-assigned IPs may change, so always re-check the current IP instead of assuming the old one.

To bake Wi-Fi credentials into the image before flashing, use [`build-armbian-card.sh`](build-armbian-card.sh) with your SSID and password in `card.conf` (the public image was built by the same script with Wi-Fi fields left blank).

## 5. Servo UART

`/dev/ttyS2` is ready to use (40-pin header pin 8 TX, pin 10 RX), with both the login console and kernel console removed from it.

Note: **The RK3566 UART is full-duplex 3.3 V two-wire, whereas the Feetech / Dynamixel bus is single-wire half-duplex.** You must place a tri-state buffer or adapter board in between; direct flying wires will not receive replies. See [Pitfalls Log](../../%E8%B8%A9%E5%9D%91%E8%AE%B0%E5%BD%95.md#%E9%A3%9E%E7%BA%BF%E4%B8%8D%E6%89%93-hat-%E6%97%B6).

## 6. If Your Board Is from Another Batch

Several hardware revisions of Zero 3W exist with different Wi-Fi modules and device trees. Symptom: this card fails to boot, while **an official Radxa image boots normally**.

### V1.12J (2026-09 batch, AIC8800DS2) -- Confirmed Working by Community Member

A community member reported booting their board using **B1 bootloader + B1 DTB + Armbian 6.1.115 kernel + Trixie userland** (swapping only the bootloader was not enough). This is a hardware/image-specific recipe -- do not assume DTBs are universally interchangeable solely because both use a 6.1 vendor kernel; this project has not independently verified that combination. Rule out network config and wiring issues before swapping bootloader/DTB.

Three steps (`/dev/sdX` = card flashed with official Radxa B1 image, `/dev/sdY` = card flashed with this Armbian image; **double-check device names**):

```bash
# 1) Extract B1 bootloader and write it to the Armbian card
sudo dd if=/dev/sdX of=idbloader.img bs=512 skip=64    count=16320
sudo dd if=/dev/sdX of=u-boot.itb    bs=512 skip=16384 count=16384
sudo dd if=idbloader.img of=/dev/sdY bs=512 seek=64    conv=notrunc
sudo dd if=u-boot.itb    of=/dev/sdY bs=512 seek=16384 conv=notrunc

# 2) Copy the B1 DTB onto the Armbian card (use the exact Zero 3W filename from the B1 image)
sudo mount /dev/sdX1 /mnt/b1 ; sudo mount /dev/sdY1 /mnt/armbian
ls /mnt/b1/boot/dtbs/*/rockchip/ | grep -i zero3
sudo cp /mnt/b1/boot/dtbs/*/rockchip/rk3566-radxa-zero3.dtb /mnt/armbian/boot/dtb/rockchip/rk3566-radxa-zero3-b1.dtb

# 3) Point extlinux's fdt to it
sudo sed -i 's|^  fdt .*|  fdt /boot/dtb/rockchip/rk3566-radxa-zero3-b1.dtb|' /mnt/armbian/boot/extlinux/extlinux.conf
sync; sudo umount /mnt/b1 /mnt/armbian
```

After switching to Radxa's DTB, **verify two things**, because the overlays come from Armbian and node names may differ:

- `ls /dev/ttyS2` exists (40-pin servo UART, `uart2-m0` overlay active)
- Plugging the board into a PC still exposes a COM port (`dwc3-peripheral` overlay)

If either fails, remove the `fdtoverlays` line and use Radxa's own overlays (from `/boot/dtbo/` in the B1 image) or patch the Radxa DTB directly.

### Other Batches

You can compare against an official image that boots on your board, but check board and kernel compatibility before porting bootloaders, DTBs, or overlays -- cross-batch compatibility is not guaranteed.
If it still fails, attach a 3.3 V USB-TTL adapter (1500000 baud) to the 40-pin debug UART to capture U-Boot output, or open an [issue](https://github.com/fanhao375/microduck-replica/issues) specifying your board revision, Wi-Fi module, and where boot stalls.

### Known Issues

- **V1.12J fails to cold-boot with HDMI plugged in** (reported by a community member prior to applying the 3-step fix above). Workaround: cold-boot with HDMI unplugged and plug it in after boot, or append `video=HDMI-A-1:d` to the `append` line in `extlinux.conf` to disable HDMI output. This image uses `console=tty1` (display console), which interacts with this.

## 7. Sources and Licenses

- Base image: [Armbian Official Radxa Zero 3 Image](https://www.armbian.com/radxa-zero-3/), 26.2.1 Trixie vendor 6.1.115 minimal, used unmodified, GPL and respective component licenses.
- Bootloader: Radxa [`u-boot-rk2410`](https://radxa-repo.github.io/bookworm/pool/main/u/u-boot-rk2410/) `2017.09-64-39cd993`, `idbloader.img` and `u-boot.itb`, GPL-2.0.
- Card-building steps are in [`build-armbian-card.sh`](build-armbian-card.sh) for full reproducibility; the current script includes the DHCP, first-login prompt, and SSH host key fixes, so its output will not be byte-for-byte identical to the old Release asset. The 20260929 candidate was created by offline-patching the original public image; see [verification record](IMAGE_OFFLINE_VERIFY-20260929.md).

This is a community-built image **unaffiliated with Armbian or Radxa** -- please open issues in this repository rather than contacting upstream teams.
