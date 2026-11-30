> **This Release was removed on 2026-10-21**(Too old). Please use a ready-made card[Replicate image](https://github.com/fanhao375/microduck-replica/releases/latest). Below are the release notes from that time for your records.

> **2026-09-29 First login errata: use first `root` / `1234`.** There is no public image yet `duck`;Create after completing the Armbian first login wizard `duck` / `duck1234` and change the root password to `duck1234`. This is the result of read-only verification of the original public mirror account library and first login script. The previous description of "Log in directly with duck for the first time and use the same initial root password" was incorrect. Please change the two default passwords immediately after completing the wizard.
>
> **2026-09-28 Internet errata:** The old card making script is missing `wlan0` DHCP configuration. Even if the WiFi name and password are correct, the IPv4 address may not be obtained, causing SSH to fail to find the motherboard. The repository script has been added; the card that has been burned can be configured as follows, and there is no need to re-flash just for this purpose.
>
> **of this Release `.img.xz` Mirror sum `sha256.txt` Still the original file as of September 20, without this fix.** This update is the Release instructions, accompanying usage guide and repository card creation script. Kanai `/root/connect first WiFi.txt` This is an old prompt, please refer to the updated guide. The repaired personal image of this machine has been tested to obtain the DHCP address and log in through SSH.`networkctl` Confirm the use of the new configuration; this is verification of a single device and does not mean that the public image has been replaced or that all disconnection issues have been resolved.

This is a community image made in response to a previous native Radxa Zero 3W V1.12 (AIC8800 WiFi) boot compatibility issue: using kernel and system packages from Armbian 26.2.1 Trixie vendor 6.1.115 minimal, replacing the Radxa bootloader, and adjusting boot, login and network configuration. Different board batches need to be verified separately.

There is also an independent 20260929 DHCP repair candidate version, keep the old file on this page. The candidate version has only been checked offline, and there has been no actual test of the new product's flash card. Offline inspection also found that the older version carries pre-generated SSH host keys; for older cards, please press[Updated User Guide](https://github.com/fanhao375/microduck-replica/blob/master/tools/radxa/%E9%95%9C%E5%83%8F%E4%BD%BF%E7%94%A8%E8%AF%B4%E6%98%8E.md#%E6%97%A7%E7%89%88%E5%8D%A1%E9%87%8D%E6%96%B0%E7%94%9F%E6%88%90-ssh-%E4%B8%BB%E6%9C%BA%E5%AF%86%E9%92%A5)Regenerate through the local terminal, no need to re-flash.

**Double flashing green light indicates normal `heartbeat`, startup failure or image damage cannot be determined by flashing lights alone.** The basic image does not mean that the complete robot software has been installed; networking, camera and servo control must be accepted separately.

### Which one to download?

| File | Description |
|---|---|
| `armbian-26.2.1-zero3w-v1.12-bootfix-20260920.img.xz` | Original public image, without WiFi name/password; WiFi must be configured and DHCP added after burning. Can use Rufus / balenaEtcher / Armbian Imager to write cards |
| `sha256.txt` | SHA256 of the above original image, remains unchanged |
| `radxa-zero3w-image-guide-zh.md` | Updated on 2026-09-29: First root login, account after wizard completion, old card DHCP repair, WiFi replacement, USB interface and power supply instructions; content and[Repository instructions](https://github.com/fanhao375/microduck-replica/blob/master/tools/radxa/%E9%95%9C%E5%83%8F%E4%BD%BF%E7%94%A8%E8%AF%B4%E6%98%8E.md)Synchronization |

original `.img.xz` SHA256 of the file:

```text
4de8a355d3d9180e465af486c409e9b3e4ac82c0e241dc73d4fc0f0db7a67579
```

### First time burning and logging in

1. Burn a card of at least 8 GB after verifying the image.
2. use**USB cable that can transfer data**, connect to the motherboard **`5V IN / USB_OTG`(USB 2.0) port**and computer, powered solely by USB. another **USB 3.0 Host** The port is used for peripherals, not the computer's interface to connect to the onboard USB serial port.
3. Wait about 2~3 minutes for the first startup; after normal startup and loading of USB gadgets, the computer should have a COM port. Serial port tool set **115200 8N1**, press Enter, log in for the first time **`root` / `1234`**. Complete the Armbian wizard (shell option optional `bash`), only after `duck` / `duck1234`, the root password was changed to `duck1234`. Still running in the root terminal `passwd` and `passwd duck` Change both passwords, and then use duck to log in daily. If the wizard is interrupted, the account may be in an intermediate state; log in again with the set root password to complete the wizard without reloading. If there is no COM port, first check the interface, data cable and power supply. Don't just look at the green light.
4. The public image does not have default WiFi. press[Instructions for Use Section 4](https://github.com/fanhao375/microduck-replica/blob/master/tools/radxa/%E9%95%9C%E5%83%8F%E4%BD%BF%E7%94%A8%E8%AF%B4%E6%98%8E.md#4-%E8%BF%9E-wifi)Configure wireless authentication and DHCP in "Network for the first time, or change WiFi"; the base image does not have NetworkManager installed and cannot be used directly. `nmtui`.

**HAT power supply reminder:** The HAT / 40-pin 5V and USB_OTG VBUS are connected to the same power network. Do not connect the HAT power supply and the ordinary computer USB data cable to power supply at the same time. When you need to switch to the USB serial port, first shut down normally, disconnect the HAT input, and then switch to USB power supply alone; HAT power supply debugging is prioritized through WiFi + SSH.

### The old card has been filled in WiFi: only DHCP

The following are still used `wpa_supplicant` + `systemd-networkd` The base image of this project. If you have subsequently migrated to NetworkManager, please check the connection and IPv4 automatic acquisition through it, and do not enable two sets of wireless management services at the same time.

Log in through USB serial port or local terminal, keep the original WiFi name and password, and execute:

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

Wait about 30 seconds and check again:

```bash
sudo wpa_cli -i wlan0 status   # Should wpa_state=COMPLETED
ip -4 a show wlan0            # Should be assigned by the router IPv4 Address
ip -4 route                   # There should be a default route
networkctl status wlan0       # See the matching configuration and DHCP Status
```

The default netplan only matches wired network cards;`wpa_supplicant` Responsible for wireless certification, supplemented this time `25-wlan0.network` Let `systemd-networkd` Apply for an IPv4 address for the wireless interface.**Just filling in the WiFi password does not mean that DHCP has been configured.**

If there is still no connection, check in order: Is there any `wlan0` → Whether the wireless authentication is completed → Whether the IPv4 address and default route are obtained → Whether the computer and the motherboard are in the same interoperable LAN. Authentication is not completed before checking the name, password, signal, and router mode; this patch does not replace these checks. Detailed diagnostic commands are provided in the accompanying guide.

### Change computer/change WiFi. Do you need to re-flash?

- **No need to re-flash when changing computers.** The computer and motherboard are in the same interoperable LAN, use `ssh duck@Motherboard IP` Just log in; guest network or AP isolation may prevent mutual access.
- **When changing WiFi, you need to refill the name and password of the new network, and there is no need to refresh it.** Reconfigure from the USB serial port or local terminal according to section 4 of the guide; restarting the wireless service will disconnect the original wireless SSH.
- DHCP address may change, please contact the motherboard `ip -4 a show wlan0` Or search the router device list to find the IP again. Do not stick to the previous address.
- If you want to preset your own WiFi before burning the card, you can use the modified[Card production script and configuration instructions](https://github.com/fanhao375/microduck-replica/tree/master/tools/radxa). The password-generated image you generate is for personal use only and should not be uploaded to the public.

The wireless credentials for this image are not in netplan.**Don’t copy the upstream directly `migrate-network.sh` → Restart process**. First maintain the currently available connections, and adapt to credential import, old service exit, and lost connection recovery before migration; otherwise, the connection may be lost due to network management service contention or failure to import passwords.

### Boot, peripheral and board batches

Swap in original image `u-boot-rk2410` guide, use `extlinux.conf` Start; configure `uart2-m0` and `dwc3-peripheral` overlay and move the login console from the servo serial port to the USB gadget. They are used respectively `/dev/ttyS2` Logging in to the servo serial port and USB serial port does not mean that the robot control software has been installed or the hardware has been accepted.

2026-09-28 This machine completed the HAT read-only communication test, and then repaired the synchronous read-by-ID archive and deployed the web debugging platform 0.15.4; the existing posture was maintained for about 64 seconds, the 3000/3000 status of each of the 14 chips was valid, and there were zero errors in the window. The target was 50 Hz, and the actual was about 46.87 Hz. There are still occasional missing responses during other periods, and the protection, motion and complete control loops have not been accepted; this separately deployed debugging bench is not included in this image. see[3000 rounds of abstracts](https://github.com/fanhao375/microduck-replica/blob/master/tools/radxa/50Hz%E4%BF%9D%E6%8C%81%E5%A7%BF%E5%8A%BF%E8%AF%BB%E7%8A%B6%E6%80%81-20260928.md).

Group friends reported on their V1.12J / AIC8800DS2 board, passed **B1 boot + B1 DTB + Armbian 6.1.115 kernel + Trixie system** Run-through; this combination has not been independently verified by this project. DTB cannot be considered universal just because the kernels are both 6.1. After replacing DTB, you need to check the serial port and USB overlay. Relevant experience and operating precautions are provided in Section 6 of the Guidelines.

2026-09-28 The camera test is in**Raisa official B1** On, adjust the wiring direction/identify IMX219 after contact and complete the 40-frame short test; the retest on the Armbian mirror of this project has not yet been completed. see[Wiring diagram and debugging records](https://github.com/fanhao375/microduck-replica/blob/master/tools/radxa/%E6%91%84%E5%83%8F%E5%A4%B4%E8%B0%83%E8%AF%95%E8%AE%B0%E5%BD%95-20260928.md).

### Sources and Licenses

- Bottom bag:[Armbian official Radxa Zero 3 image](https://www.armbian.com/radxa-zero-3/), 26.2.1 Trixie vendor 6.1.115 minimal, GPL and each software's own license.
- Guidance: Raisa [`u-boot-rk2410`](https://radxa-repo.github.io/bookworm/pool/main/u/u-boot-rk2410/) `2017.09-64-39cd993`, GPL-2.0.
- See card making steps [`build-armbian-card.sh`](https://github.com/fanhao375/microduck-replica/blob/master/tools/radxa/build-armbian-card.sh);The current script contains fixes to DHCP, first login instructions, and SSH host key handling, and the output will not be byte-for-byte identical to the old image retained on this page.

A community-made image, not officially released by Armbian or Risa. Please attach the board version and the log with personal information masked to your question, and open it in this repository. [issue](https://github.com/fanhao375/microduck-replica/issues).
