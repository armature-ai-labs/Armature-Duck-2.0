# Radxa Zero 3W · Bootable Armbian Card (Mirror Instructions)

> **2026-10-21: The two base package images (20260920, 20260929) in September have been removed from Releases**, too old. If you want a ready-made card, please use it[Replicate image](https://github.com/fanhao375/microduck-replica/releases/latest): Ready to use after burning, comes with main program, walking model and Studio. The card making script in this directory is retained, and you can still use it to make cards yourself; the two Releases mentioned below are just historical records.

This image solves a problem that this machine encountered before:**The official Armbian image tested failed to start on Radxa Zero 3W V1.12**(Unable to log in, cannot be found in the LAN),
It can be started after replacing it with Renesas' own boot program. Preserve the official Armbian kernel and system packages, adjust boot and necessary startup, login and network configuration.

Public image**Without WiFi name and password**, wait for about 2~3 minutes before starting for the first time, then log in and configure the network through the USB serial port. Wait times and green light status are not a substitute for actual login verification.

- Applicable:**Radxa Zero 3W V1.12**(the batch shipped after 2024-11, AIC8800D80 WiFi), see Section 6 below for other batches
- Base package: Armbian 26.2.1 Trixie vendor kernel 6.1.115 minimal (official original version)
- Why is this happening and how to position it:[Trampling on pit records](../../TROUBLESHOOTING.md#software)

> 2026-09-28 Camera progress: After adjusting the cable direction/contact, Renesas official B1 has recognized IMX219 and completed a 40-frame 1920×1080 short test; it is ready to switch back to the image of this project for retest. The results of the official system cannot yet be regarded as the camera acceptance of the cost image. see[Wiring Diagrams and Complete Records](camera-debug-log-20260928.md). Double flashing green light indicates normal `heartbeat`, cannot be used alone to determine startup failure.

> **2026-09-28 Internet errata:** The card making script on September 20 is missing `wlan0` DHCP configuration. Saving the WiFi name and password only completes the authentication configuration, and the default netplan only covers the wired network card. The script has been added; the old card can be configured according to Section 4, and there is no need to re-burn it just for this purpose. Release accessories `armbian-26.2.1-zero3w-v1.12-bootfix-20260920.img.xz` Still the original file, SHA256 remains unchanged,**This DHCP fix is not included**; inside card `/root/connect first WiFi.txt` This is also an old description, please refer to this article. The repaired personal image of this machine has been tested to obtain the DHCP address and log in through SSH.`networkctl` Confirm the use of the new configuration; this does not mean that the public image has been replaced, nor does it mean that all disconnection issues have been resolved. see[Networking and HAT actual measurement records](network-and-HAT-debug-log-20260928.md).

> **2026-09-29 Update:** First login should be `root / 1234`, see Section 3. An independent DHCP repair candidate image is also provided, retaining the old version; the candidate version has been offline verified for DHCP, first login mechanism, file differences and privacy items.**This new product has not yet been tested for burn-in.**. It's still a base system, with no bot runtime, web debugger, or policies installed.

## 1. Differences from the official Armbian image

The main changes are as follows (DHCP is a script repair on 2026-09-28, and the old Release image needs to be added manually):

| What was changed? | Why |
|---|---|
| Replace the boot program with Ressa `u-boot-rk2410`(`idbloader.img` @sector 64,`u-boot.itb` @sector 16384) | The previous boot compatibility problem of this machine was solved through replacement; the specific package version and verification value are locked in the card production script. |
| write `/boot/extlinux/extlinux.conf` | Raisa U-Boot uses extlinux and does not read Armbian `boot.scr` |
| hang `uart2-m0` and `dwc3-peripheral` Two overlays, kernel console put `tty1` | The former comes out `/dev/ttyS2`(Serial port on pin 40, used to connect to the servo), the latter allows the OTG port to be plugged into the computer to become a serial port; the kernel log is no longer written to the servo bus. |
| On `g_serial` + `ttyGS0` Log in to the console and turn off `ttyS2` / `ttyFIQ0` Login console on | You can log in just by plugging it into your computer, even if you don’t have an internet connection;`agetty` occupy `ttyS2` The servo is not working. |
| Configure wireless authentication and `wlan0` DHCP | With Wi-Fi version preset authentication information; written in both card printing modes `25-wlan0.network`, to make up for the problem that the default netplan does not cover the wireless network card. Older versions of images need to be manually replenished. |

## 2. Burn card

| version | Difference |
|---|---|
| 20260920 original public version | The original file and SHA256 are retained; DHCP needs to be filled manually, the old description in the card is inaccurate, and the SSH host key needs to be rebuilt. |
| 20260929 candidate version | Preset DHCP, correct the first login instructions in the card, and remove the pre-generated SSH host key; only offline verification, actual test without burning the card |

Use any of Rufus, balenaEtcher, Armbian Imager, 8 GB or more card. First check whether the download is correct:

```powershell
# Windows PowerShell
Get-FileHash .\armbian-26.2.1-zero3w-v1.12-dhcpfix-20260929.img.xz -Algorithm SHA256
```

```bash
# Linux / macOS
sha256sum armbian-26.2.1-zero3w-*.img.xz
```

Follow the release page `SHA256` Burn if it suits you. Rufus can be burned directly `.img.xz`, no need to decompress it yourself.

If using the old version, replace the file name in the command with `armbian-26.2.1-zero3w-v1.12-bootfix-20260920.img.xz`, and check**Old version** Release check value, do not mix two versions of check files.

## 3. First boot

1. card plug-in board,**`5V IN / USB_OTG`(USB 2.0) port**Plug into the computer with a data cable and powered by the computer USB. another **USB 3.0 Host** The port is used to connect URT-2, U disk and other peripherals, and cannot be used to allow the computer to recognize the USB serial port of this machine.
2. Wait for about 2~3 minutes. After normal startup and loading of the USB gadget, the computer device manager should appear. **COM port**(USB serial device). Open with PuTTY / MobaXterm / serial port assistant,**115200 8N1**, press Enter. If there is no COM port, first check the interface, data cable and power supply. Do not judge that the system or image is damaged just by the green light.
3. **For first time login `root` / `1234`.** Then follow the Armbian wizard to complete initialization; if a shell option appears, optional `bash`. The wizard reads the defaults in the image and then changes the root password to `duck1234`, and create `duck` / `duck1234`. see `duck` Switch to normal users after the created prompt; do not use it during first authentication `duck`.
4. **Change your password immediately after completing the wizard**. Execute while still in the root terminal:

```bash
passwd            # Change root of
passwd duck       # Change duck of
```

Use later `duck` Log in. If already in `duck` Terminal, used to change your own password `passwd`, used to change root password `sudo passwd root`. Made the card myself and modified it `card.conf` For users, their own defaults shall prevail.

**Why can’t I log in with the old instructions?** 2026-09-29 Read-only verification of the public image on September 20: original `/etc/passwd` No `duck`, root’s password matches `1234`; `PRESET_ROOT_PASSWORD` and `PRESET_USER_NAME` By login `/etc/profile.d/armbian-check-first-login.sh` The credentials are only applied after calling the first login wizard, not the first authentication credentials. Previously wrote "For the first time `duck / duck1234`, the root password is the same" is incorrect. If the wizard exits halfway, the root password may have changed, and `duck` Not created yet; log in again with the root password that has been set to complete the wizard, or execute it in an existing root terminal first `id duck` Check, don't blindly reflashing for this.

It is normal not to see the startup log in the serial port: the kernel log is placed `tty1` No, the serial port is only for login.

### Legacy Cards: Regenerate SSH host keys

The September 20 public image carries pre-generated SSH host keys; cloned cards will share them. The candidate image on September 29 has removed these files and left them empty. `machine-id`, and confirm the original system `sshd-keygen.service` Enabled, will be executed on first startup `ssh-keygen -A`. This is a static mechanism verification, and new candidate products have not yet been verified by burning the card.

The old version of the card has been burned and can be **USB serial port or local terminal**After completing the first login, execute the following command to regenerate the local key. No need to refresh:

```bash
sudo rm -f /etc/ssh/ssh_host_{rsa,ecdsa,ed25519}_key{,.pub}
sudo ssh-keygen -A
sudo systemctl restart ssh
sudo ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
```

Host fingerprint will change. Next time the computer SSH prompts that the old fingerprint is inconsistent, first check it with the fingerprint displayed locally on the motherboard, and then use it on the computer. `ssh-keygen -R Motherboard IP` Delete old records for this address and reconnect.

**When power is already supplied via HAT / 40-pin:** The ordinary USB data cable connection methods in this section should not be used directly.
In the official schematic diagram of Radxa Zero 3W V1.12 on pages 20 and 22, the 40-pin 2/4 pin and the OTG port
VBUS are all connected `+5V_INPUT` On the same network, an ordinary USB data cable will connect the computer's 5V and the HAT's
5V outputs tied together. When debugging HAT power supply, use WiFi + SSH to log in first; when a USB serial port is required,
First shut down normally and disconnect HAT input, then switch to USB power supply alone.

Errata (2026-09-28): Previously, this section wrote "USB 3.0 port" as a computer connection port. Now it is
[Renesas official interface description](https://docs.radxa.com/en/zero/zero3)and V1.12 schematic correction.

## 4. Connect to WiFi

The following Armbian base image applies to this project, use `wpa_supplicant` + `systemd-networkd`. If you have subsequently migrated to NetworkManager, please modify the connection through it and do not enable another set of wireless management services at the same time. The base image does not have NetworkManager installed/ `nmtui`.

The wireless credentials of this image are not in netplan and cannot be copied directly from the upstream `migrate-network.sh` Network migration steps; before migration, credential import, old service exit and lost connection recovery need to be processed, see[Directory Description](README.md).

### WiFi has been filled in, only DHCP has been filled in

After confirming that the WiFi name and password are correct, log in through the USB serial port or local terminal and execute:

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

This step retains the original WiFi authentication configuration. Then press "Check Connection" below to verify the results; simply patching DHCP will not fix password errors, wireless driver or power issues.

### Connecting to the Internet for the first time, or changing WiFi

Operation via USB serial port or local terminal. The following will replace the existing WiFi configuration; restarting the wireless service will disconnect the current wireless SSH. Replace the WiFi name and password in the example with your own.`country` Fill in the two-letter country code of the actual location (China is `CN`):

```bash
sudo mkdir -p /etc/wpa_supplicant /etc/systemd/network
sudo tee /etc/wpa_supplicant/wpa_supplicant-wlan0.conf >/dev/null <<'CONF'
ctrl_interface=DIR=/run/wpa_supplicant GROUP=netdev
update_config=1
country=CN

network={
    ssid="your WiFi name"
    psk="your WiFi Password"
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

Restart the wireless service explicitly here to make the changed WiFi name and password take effect; run alone `enable --now` Will not let already running services reread configuration.

### Check connection

Wait about 30 seconds before executing:

```bash
sudo wpa_cli -i wlan0 status   # Successful authentication should wpa_state=COMPLETED
ip -4 a show wlan0            # See if you got it IPv4 Address
ip -4 route                   # Check if there is a default route
networkctl status wlan0       # See matching network configuration and DHCP Status
```

`wpa_supplicant` Responsible for connecting to the wireless network,`systemd-networkd` According to `25-wlan0.network` Apply for an IPv4 address.
This image comes with `/etc/netplan/10-dhcp-all-interfaces.yaml` Match only `e*`, `lan[0-9]*` and `wan[0-9]*`, **Will not get address for wlan0**.

above `WPA-PSK` / `CCMP` / `ieee80211w=0` Following the WPA2-compatible configuration used in previous AIC8800 debugging, the router is required to allow WPA2-PSK / AES and cannot be used on networks that only allow WPA3 or force PMF. When a mixed-mode handshake fails, you can first test against the WPA2 network; do not attribute all authentication failures to the same encryption algorithm.

Checking order: not found `wlan0` Check the device/driver first; authentication is not `COMPLETED` First check the WiFi name, password, signal and router mode; after authentication is completed but no IPv4, then check the DHCP configuration, network management service and router address allocation. If you need further troubleshooting, check out:

```bash
sudo journalctl -b -u wpa_supplicant@wlan0 -u systemd-networkd --no-pager -n 80
```

Cover up your WiFi name and other personal information before sharing logs, and do not upload authentication configuration files containing passwords.

After connecting, search in the router `radxa-zero3`, after `ssh duck@Board IP` That’s it, no need to plug in the serial port.

**Changing computers does not require reflashing the system:** The computer and motherboard only need to be on the same interoperable LAN; guest network/AP isolation may prevent mutual access.**Change the connection configuration when changing WiFi:** The motherboard will not automatically know the new password. Just follow this section to reset it, and there is no need to refresh it. The IP assigned by DHCP may change. You need to recheck the address and cannot keep using the old IP.

I find it troublesome and don’t want to connect manually every time: use the card creation script in the repository and write the WiFi into it before burning the card——
[`build-armbian-card.sh`](build-armbian-card.sh), `card.conf` Fill in the WiFi name and password and generate a card with network by yourself (this public image is made using the same script and leaving WiFi blank).

## 5. Servo serial port

`/dev/ttyS2` Ready (40-pin TX No. 8, RX No. 10), login console and kernel logs removed from above.

Note:**The UART of RK3566 is full-duplex 3.3 V with two wires, and the Feetech / Dynamixel bus is single-wire half-duplex**, a three-state buffer or a transfer board must be added in the middle, and no response can be received by flying the line directly. see[Trampling on pit records](../../TROUBLESHOOTING.md#flying-line-when-not-using-hat).

## 6. If your board is not from this batch

Zero 3W has been released in several batches, and the WiFi module and device tree on the board have been changed. Judgment method: This card cannot be burned into the system, but**The official image of Raisa is available**.

### V1.12J (2026-09 batch, AIC8800DS2) - Someone has already run through it

Group friends report usage on their board **B1's boot + B1's DTB + Armbian 6.1.115 kernel + Trixie system** Run through, just changing the boot is not enough. This is the experience of a specific board and image combination. It cannot be concluded that DTB can be used universally just because both sides are 6.1 vendor kernels; this project has not independently verified this combination. Troubleshoot networking configuration and wiring issues first, then consider the boot/device tree comparison below.

Three steps (`/dev/sdX` = Burn the card with the official image of Raisa B1,`/dev/sdY` = Burn the card of this Armbian card,**Don’t get the wrong disk**):

```bash
# 1) Steak B1 boot, write in Armbian card
sudo dd if=/dev/sdX of=idbloader.img bs=512 skip=64    count=16320
sudo dd if=/dev/sdX of=u-boot.itb    bs=512 skip=16384 count=16384
sudo dd if=idbloader.img of=/dev/sdY bs=512 seek=64    conv=notrunc
sudo dd if=u-boot.itb    of=/dev/sdY bs=512 seek=16384 conv=notrunc

# 2) put B1 of DTB Copy to Armbian Card (file name ends with B1 The one in the mirror shall prevail. Find Zero 3W That share)
sudo mount /dev/sdX1 /mnt/b1 ; sudo mount /dev/sdY1 /mnt/armbian
ls /mnt/b1/boot/dtbs/*/rockchip/ | grep -i zero3
sudo cp /mnt/b1/boot/dtbs/*/rockchip/rk3566-radxa-zero3.dtb /mnt/armbian/boot/dtb/rockchip/rk3566-radxa-zero3-b1.dtb

# 3) extlinux of fdt point to it
sudo sed -i 's|^  fdt .*|  fdt /boot/dtb/rockchip/rk3566-radxa-zero3-b1.dtb|' /mnt/armbian/boot/extlinux/extlinux.conf
sync; sudo umount /mnt/b1 /mnt/armbian
```

After changing to the DTB of Raisa**Check two things**, because the overlay is from Armbian, it depends on whether the nodes are correct:

- `ls /dev/ttyS2` Is it present (40-pin servo serial port,`uart2-m0` overlay does not work)
- Is there a COM port when the board is plugged into the computer? (`dwc3-peripheral` overlay)

If you can’t get it right, just `fdtoverlays` Remove that line and use Raisa's own overlay (B1 mirrored one) instead. `/boot/dtbo/` inside), or change it directly on the DTB of Raisa.

### Other batches

You can use the official image that you can start for comparison, but you must check the board and kernel compatibility before transplanting the boot, DTB and overlay, and it cannot be guaranteed to be available across batches.
If it still doesn’t work, connect the 40-pin debugging serial port (3.3 V USB-TTL, 1500000) to see the U-Boot output, or
[issue](https://github.com/fanhao375/microduck-replica/issues) Clearly state the board version, WiFi module, and which step the card is in.

### Known issues

- **V1.12J cannot get up after cold boot with HDMI plugged in**(Group feedback, follow the above three steps to change the previous status). If you encounter: cold start without plugging in HDMI first,
  Plug it in after getting up; or in extlinux `append` Add at the end `video=HDMI-A-1:d` Turn off HDMI output.
  The kernel console of our image is `console=tty1`(walk display), related to this.

## 7. Sources and Licenses

- Bottom bag:[Armbian official Radxa Zero 3 image](https://www.armbian.com/radxa-zero-3/), 26.2.1 Trixie vendor 6.1.115 minimal, used as is, GPL and respective licenses
- Guidance: Raisa [`u-boot-rk2410`](https://radxa-repo.github.io/bookworm/pool/main/u/u-boot-rk2410/) `2017.09-64-39cd993`, take `idbloader.img` and `u-boot.itb`, GPL-2.0
- Card production changes in [`build-armbian-card.sh`](build-armbian-card.sh) Here, you can reproduce the card production process yourself; the current script includes modifications to DHCP, first login prompts, and SSH host key handling, and the product will not be byte-for-byte identical to the old Release attachment. The candidate version 20260929 adopts the method of offline patching of the original public image. For details, see[Verification records](image-offline-verification-20260929.md)

This image is self-made by the community.**It has nothing to do with Armbian or Raisa officials.**, if there is a problem, don’t go to them, come to this repository to open an issue.
