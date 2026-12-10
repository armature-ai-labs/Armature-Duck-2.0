# Radxa Zero 3W: Build a Ready-to-Boot Armbian SD Card

> **2026-10-21: Both September base-pack images (20260920 and 20260929) have been removed from Releases** as obsolete. For a ready-to-flash image, use the [replica release image](https://github.com/fanhao375/microduck-replica/releases/latest): flash and boot directly, with the main daemon, walking policy, and Studio preinstalled. The card-building scripts in this directory are kept and still work if you want to build a card yourself; references below to those two September Releases are kept as historical records.

Use together with [No-HAT Setup - Step 1](../../docs/%E4%B8%8D%E6%89%93HAT.md#%E7%AC%AC-1-%E6%AD%A5--%E4%B8%BB%E6%8E%A7%E7%82%B9%E4%BA%AE%E4%BB%80%E4%B9%88%E9%83%BD%E5%88%AB%E6%8E%A5).
Previously, our local V1.12 board (AIC8800 Wi-Fi) failed to boot with the tested stock Armbian image; comparing and replacing the bootloader resolved the issue. See the image guide for other hardware batches. **A double-blink green LED by itself is not a fault code** -- on 2026-09-28 the official B1 image also used the `heartbeat` double-blink pattern while connected to Wi-Fi and capturing data normally.
Prior troubleshooting pointed to compatibility between Armbian's mainline U-Boot / DRAM init firmware and this board; switching to Radxa's bootloader allows it to boot.
This directory packages bootloader replacement, Wi-Fi config, DHCP setup, UART setup, and the USB gadget serial console into the image so it can connect to the network on first boot.

On 2026-09-28 the card script was fixed for omitting DHCP on `wlan0`; the 2026-09-20 Release image and checksum remain the original files and do not include this fix. Users who already flashed the old image can add the config per [Wi-Fi setup steps](IMAGE_USAGE.md#4-connect-to-wi-fi) without reflashing just for this; any older Wi-Fi notes inside the card are superseded by that guide. Our locally fixed private image has been verified on hardware to obtain a DHCP address and accept SSH logins; that does not mean the public Release was replaced or that all connectivity issues are resolved. See [network & HAT test log](NETWORK_HAT_DEBUG-20260928.md).

**Don't want to build a card yourself?** Use the [replica release image](https://github.com/fanhao375/microduck-replica/releases/latest) (flash and boot with main software and Studio). The notes below describe the historical September base-pack image (without Wi-Fi preconfigured; plug USB in as a serial console to connect).
See [IMAGE_USAGE.md](IMAGE_USAGE.md) for initial setup and board batch differences. Switching computers does not affect the OS; switching Wi-Fi networks only requires updating the connection config without reflashing.

**First-login erratum (2026-09-29): `root / 1234`.** `duck / duck1234` is only created and the root password updated after completing the Armbian first-boot wizard; the username/password in `card.conf` are wizard presets, not initial login credentials. Change the default passwords immediately after setup. The 20260929 candidate image preconfigures DHCP, updates the on-card instructions, and removes pregenerated SSH host keys; it passed offline verification and has not yet been flashed and tested on hardware. Existing cards do not need reflashing -- just fix DHCP and regenerate SSH host keys per the guide.

| File | Purpose |
|---|---|
| `card.conf` | Edit Wi-Fi SSID / password; after first login with `root / 1234`, the wizard defaults to creating `duck` / `duck1234`. Optionally set an HTTP proxy for outbound setup. **Leaving Wi-Fi fields blank = public image mode**: omits Wi-Fi credentials while still preconfiguring DHCP |
| `IMAGE_USAGE.md` | Guide for the Release image: flashing, USB serial login, Wi-Fi setup, swapping bootloader/DTB for other board batches |
| [CAMERA_DEBUG-20260928.md](CAMERA_DEBUG-20260928.md) | Ribbon cable wiring reference, official B1 comparison results, IMX219 detection and bounded frame-capture commands; retesting stock Armbian with corrected wiring is pending |
| [NETWORK_HAT_DEBUG-20260928.md](NETWORK_HAT_DEBUG-20260928.md) | Board login after DHCP fix, read-only HAT servo communication results, and pending items |
| `1-prepare-card.ps1` | Windows right-click -> "Run with PowerShell", select the downloaded `.img.xz`, outputs `xxx-duck-card.img` to flash with Rufus |
| `build-armbian-card.sh` | Main build script; in Linux / WSL run `sudo bash build-armbian-card.sh xxx.img.xz card.conf` |
| `kissqy-r1-v112.sh` | Patches kissqy's "One-Click System Image R1" with Radxa's bootloader and `extlinux.conf` so V1.12 boards can boot; keeps his firmware, policy model, and initial hotspot provisioning untouched. Optional `--no-camera`, `--no-tof`, `--overlay i2c4-m0`. `sudo bash kissqy-r1-v112.sh microduck-zero3w-0.15.1-R1.img.xz [options]`. See [kissqy R1 image analysis](../../docs/HD1910-20261012-kissqy%E9%95%9C%E5%83%8FR1%E5%88%86%E6%9E%90.md) for why and offline verification; **not yet tested on hardware** |

Both scripts check the current directory first for Radxa's bootloader package `u-boot-rk2410_2017.09-64-39cd993_arm64.deb`, downloading from `radxa-repo.github.io` only if absent. Under WSL, `curl` downloads from that host can occasionally suffer SSL drops; if so, download it manually on Windows and place it alongside the script (the script verifies its SHA256). Delete it afterwards; do not commit this `.deb` to the repository.

The base image is **Armbian 26.2.1 trixie vendor 6.1.115 minimal** (specified by Pollen; domestic mirrors only keep 26.8.1, while 26.2.1 is at `https://fi.mirror.armbian.de/archive/radxa-zero3/archive/`). Radxa's bootloader is fetched automatically from `radxa-repo.github.io`'s `u-boot-rk2410` package, with version and sha256 pinned in the script.

The script performs five steps:

1. Writes `idbloader.img` at sector 64 and `u-boot.itb` at sector 16384 (Radxa `u-boot-rk2410` 2017.09-64, DDR v1.25, BL31 v1.46).
2. Writes `/boot/extlinux/extlinux.conf` (Radxa U-Boot reads `extlinux`, not Armbian's `boot.scr`); enables `uart2-m0` (servo UART `/dev/ttyS2`) and `dwc3-peripheral` (OTG port as USB serial) overlays, with kernel console on `tty1`.
3. Writes first-login wizard presets to `/root/.not_logged_in_yet` (user, password, timezone, locale), applied only after authentication; configures `wpa_supplicant-wlan0.conf` for Wi-Fi auth and `/etc/systemd/network/25-wlan0.network` for wireless DHCP; removes pregenerated SSH host keys from the base image while keeping first-boot key generation enabled.
4. Enables `g_serial` + `serial-getty@ttyGS0`: plugging the board into a PC exposes a COM port at 115200 where `root` can log in.
5. Masks `serial-getty@ttyS2` / `ttyFIQ0` so login consoles do not occupy the servo UART.

After completing the first-login wizard and network setup, find `radxa-zero3` in your router and log in via `ssh duck@IP`. The base image does not include the full robot control environment; network connectivity alone does not mean the web console or servo control is available.

For subsequent software installation, see Pollen's [install-dev.md](https://github.com/pollen-robotics/microduck/blob/main/docs/robot/install-dev.md), but **do not blindly follow `migrate-network.sh` -> reboot on this image**. The upstream migration script currently inspected imports wireless credentials from netplan, will not read this image's `wpa_supplicant-wlan0.conf`, and will not automatically stop the standalone `wpa_supplicant@wlan0` / `25-wlan0.network` services. Keep the existing network setup until credential import, old-service teardown, and recovery procedures are adapted, to avoid losing network access on reboot.

Any edits the installer makes to `armbianEnv.txt` must also be checked against `/boot/extlinux/extlinux.conf` (which is what actually boots); do not assume hardware configuration is complete based solely on installer output.

## Onboard Analysis Scripts

[`onboard-analysis/`](onboard-analysis/): read-only scripts used on the night of 2026-10-12 to diagnose the "lunges immediately upon policy takeover" issue. Includes 50 Hz recording (auto-start systemd service), voltage/temperature logging, IMU self-consistency check, 4-direction tilt check, **IMU zero-point calibration** (stand HOME -> compute expected tilt in sim -> compute new mount quaternion), failure onset detection, joystick push & stride stats, and IMU disconnect analysis.
