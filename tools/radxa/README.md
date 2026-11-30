# Radxa Zero 3W · Make an Armbian card that can boot directly

> **2026-10-21: The two base package images (20260920, 20260929) in September have been removed from Releases**, too old. If you want a ready-made card, please use it[Replicate image](https://github.com/fanhao375/microduck-replica/releases/latest): Ready to use after burning, comes with main program, walking model and Studio. The card making script in this directory is retained, and you can still use it to make cards yourself; the two Releases mentioned below are just historical records.

Cooperation [No HAT · Step 1](../../docs/hatless-build.md#step-1--the-main-control-is-on-dont-answer-anything) Use.
Previously, the local V1.12 board (AIC8800 Wi-Fi) failed to start using the tested Armbian original image. The problem was solved after comparing and replacing the boot program; see the image description for different batches.**Double flashing itself is not a fault code**, 2026-09-28 Official B1 is also used during normal networking and collection `heartbeat` Double flash.
The previous investigation pointed to the compatibility of the mainline U-Boot/memory initialization firmware used by Armbian with this machine. It can be started after switching to Renesas boot.
This directory stores boot changes, writes WiFi, configures DHCP, opens the serial port, and opens the USB console into the image for the first time to start networking.

2026-09-28 Fixed the omission of the card making script `wlan0` Issue with DHCP; the images and checksums for the September 20 Release are still old files and do not contain this fix. Users who have burned the old image press[Networking steps](image-usage.md#4-connect-to-wifi)Just make up the configuration, there is no need to re-flash just for this purpose; the old networking prompts in the card are also subject to this description. The repaired personal image of this machine has been tested to obtain a DHCP address and log in through SSH; this does not mean that all boards and routers have been verified, see[Actual measurement record](network-and-HAT-debug-log-20260928.md).

**Don’t want to make your own card?** use[Replicate image](https://github.com/fanhao375/microduck-replica/releases/latest)(can be used after burning, with main program and Studio). The following paragraph is the historical description of the package image at the end of September (without WiFi, plug in USB as a serial port to connect),
For differences in initial configuration and board batches, see[Mirror usage instructions](image-usage.md). Changing the computer will not affect the system; changing the WiFi requires refilling the connection information and does not need to be refreshed.

**First login errata (2026-09-29):`root / 1234`.** Create after completing the Armbian wizard `duck / duck1234` And change the root password;`card.conf` The username and password in are preset by the wizard and are not first-time authentication credentials. Please change the default password now. The new 20260929 candidate image presets DHCP, updates the card instructions and removes the pre-generated SSH host key. It has been checked offline and has not yet been burned into the card for actual testing. There is no need to re-flash the old card, just follow the guide to repair DHCP and rebuild the SSH host key.

| File | What to do |
|---|---|
| `card.conf` | Change WiFi name/password; first time `root / 1234` After logging in, the wizard is created by default `duck` / `duck1234`. When you want to install official software in China, you can fill in the HTTP proxy.**Leave both WiFi lines blank = public mirroring mode**, do not write WiFi authentication information, still preset DHCP |
| `image-usage.md` | For the image in the release: burn the card, log in via USB serial port, connect to WiFi, change the boot to save other batches of boards |
| [camera-debug-log-20260928.md](camera-debug-log-20260928.md) | Cable connection reference diagram, official B1 comparison results, IMX219 identification and limited frame capture command; original Armbian correct wiring retest to be completed |
| [network-and-HAT-debug-log-20260928.md](network-and-HAT-debug-log-20260928.md) | Mainboard login after DHCP repair, HAT servo read-only communication results and items to be checked |
| `1-flash-card.ps1` | Right-click on Windows "Run with PowerShell" and select the downloaded `.img.xz`, produce one `xxx-Duck Card.img`, Rufus burn it |
| `build-armbian-card.sh` | Script that actually does the work, in Linux/WSL `sudo bash build-armbian-card.sh xxx.img.xz card.conf` |
| `kissqy-r1-v112.sh` | Change the Renesas boot and write extlinux on kissqy's "One-click System Image R1" so that the V1.12 board can boot; its firmware, model, and first network configuration are retained as they are. Optional `--no-camera`, `--no-tof`, `--overlay i2c4-m0`.`sudo bash kissqy-r1-v112.sh microduck-zero3w-0.15.1-R1.img.xz [Options]`. Why should we change it? See the results of offline verification. [kissqy mirror R1 analysis](../../docs/HD1910-20261012-kissqy-image-R1-analysis.md); **Not on board yet** |

Both scripts will first look for the Renesas boot package in the same directory. `u-boot-rk2410_2017.09-64-39cd993_arm64.deb`, if not, go to radxa-repo.github.io to download. Occasionally the SSL of this site is interrupted when curling it under WSL. In this case, first download it on Windows and put it in the same directory as the script (the check value script will check it). Delete it after use, and do not submit this .deb to the repository.

For mirroring **Armbian 26.2.1 trixie vendor 6.1.115 minimal**(Officially designated by Pollen; only 26.8.1 is left in the domestic mirror site.
26.2.1 in `https://fi.mirror.armbian.de/archive/radxa-zero3/archive/`）。%E7%91%9E%E8%8E%8E%E5%BC%95%E5%AF%BC%E7%A8%8B%E5%BA%8F%E4%BB%8E
`radxa-repo.github.io` of `u-boot-rk2410` The package is automatically downloaded, and the version and sha256 are locked in the script.

Five things the script does:

1. Sector 64 Write `idbloader.img`, sector 16384 written `u-boot.itb`(Risa u-boot-rk2410 2017.09-64, DDR v1.25, BL31 v1.46)
2. `/boot/extlinux/extlinux.conf`：Risa U-Boot recognizes extlinux but not Armbian’s boot.scr; hangs `uart2-m0`(Servo serial port `/dev/ttyS2`) and `dwc3-peripheral`(OTG port is used as USB serial port) two overlays, the kernel console is placed on tty1
3. First time login wizard default `/root/.not_logged_in_yet`(user, password, time zone, locale), applied after authentication;`wpa_supplicant-wlan0.conf` Configure WiFi authentication,`/etc/systemd/network/25-wlan0.network` Configure wireless DHCP; remove the pre-generated SSH host key from the bottom package and retain the original system's first boot generation service
4. `g_serial` + `serial-getty@ttyGS0`：The board is plugged into the computer and there is an extra COM port, 115200, root can log in
5. mask off `serial-getty@ttyS2` / `ttyFIQ0`, logging into the console does not occupy the servo serial port

After completing the first login wizard and network configuration, search in the router `radxa-zero3`, use `ssh duck@IP` Log in. The basic image does not contain a complete robot control environment, so web pages or servo control cannot be considered available just by being connected to the Internet.

For subsequent installation, please refer to Pollen official website [install-dev.md](https://github.com/pollen-robotics/microduck/blob/main/docs/robot/install-dev.md), but**This image cannot be copied directly `migrate-network.sh` → Restart steps**. The currently checked upstream migration script imports wireless credentials from netplan and does not read this image's `wpa_supplicant-wlan0.conf`, will not automatically exit the independent `wpa_supplicant@wlan0` / `25-wlan0.network` Configuration. The existing networking method should be retained first, and then migrated after the adaptation credentials are imported, the old service is exited, and the connection is restored to avoid restarting and losing connection.

Installation script pair `armbianEnv.txt` The modification also needs to be checked to the actual startup used. `extlinux.conf`, ​​you cannot judge that the hardware has been configured based solely on the script's check results.

## Computer analysis script

[`onboard-analysis/`](onboard-analysis/): 2026-10-12 Ye used to check the script of "The model rushes as soon as it takes over", all of which are read-only. Including 50 Hz video recording (self-starting service at boot), voltage and temperature recording, IMU self-consistency inspection, four-way inspection,**IMU zero point calibration**(Station HOME → Simulation calculation should be tilted → Newly installed quaternion), out-of-control turning point, rocker push step statistics, IMU disconnection analysis.
