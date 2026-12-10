> **This Release was withdrawn on 2026-10-21** (obsolete). For a ready-to-flash image, use the [replica release image](https://github.com/fanhao375/microduck-replica/releases/latest). The original release notes are preserved below for reference.

> **Candidate Image (Pre-release): offline-verified, not yet flashed, booted, or Wi-Fi-tested on hardware.** Built from the 20260920 original public image with only wireless DHCP added, on-card login/network notes corrected, and pregenerated SSH host keys removed. The older release files remain in the original Release. Existing old cards can be fixed per the guide without reflashing just for this update.

Baseline target: Radxa Zero 3W V1.12 / AIC8800, Armbian 26.2.1 Trixie vendor 6.1.115 minimal + Radxa `u-boot-rk2410`. Other board batches, cameras, and routers require separate verification.

**This is a base OS only -- it does not include the robot runtime, web servo console, servo settings, IMU config, or gait policy. No personal Wi-Fi, proxy, or login keys are embedded.** The live Wi-Fi test on 09-28 used a separate personal image and does not count as hardware card-boot verification for this candidate artifact.

### Attachments

| File | Purpose |
|---|---|
| `armbian-26.2.1-zero3w-v1.12-dhcpfix-20260929.img.xz` | New candidate image; flash to an 8 GB+ SD card with Rufus / balenaEtcher / Armbian Imager |
| `sha256.txt` | Checksum for this compressed candidate image; do not mix with the older release checksum |
| `radxa-zero3w-image-guide-zh.md` | First login, Wi-Fi setup, changing Wi-Fi, old-card fixes, power, and board batch notes |
| `image-verification-20260929.json` | Offline checks, source hash, raw/compressed SHA256, file-level diff, and unverified-on-hardware flag |

Compressed image size: 419,157,756 bytes; SHA256:

```text
d7a4dc60a0c622786ae3eb03ebea2d5316d4cff44373945f4a61f44ac7019f63
```

### First Login and Networking

1. Verify checksum and flash. For USB serial, connect **`5V IN / USB_OTG` (USB 2.0)** to your PC with a data cable, powered via USB alone; do not stack HAT power. USB 3.0 Host is for peripherals.
2. Wait for the COM port to appear and open at **115200 8N1**. **Initial account is `root / 1234`**, not `duck`.
3. Complete the Armbian first-login wizard (choose `bash` when prompted), which creates `duck / duck1234` and sets root's password to `duck1234`. Still in the root terminal, run `passwd` and `passwd duck` immediately to change both default passwords. If the wizard was interrupted, accounts may be in an intermediate state; resume with the updated root password.
4. Configure your Wi-Fi per Section 4 of the attached guide. `wpa_supplicant` handles auth, and the preinstalled `/etc/systemd/network/25-wlan0.network` lets `systemd-networkd` acquire IPv4. Base image has no NetworkManager / `nmtui`.
5. Confirm `wpa_state=COMPLETED`, an IPv4 address, and a default route, then connect via `ssh duck@<board-IP>` from the same reachable LAN. Verify the host fingerprint displayed locally on the board on first SSH.

### Verification Performed

- Derived solely from the original public `.img.xz` (SHA256 `4de8a355d3d9180e465af486c409e9b3e4ac82c0e241dc73d4fc0f0db7a67579`), without using any private Wi-Fi image.
- GPT root partition starts at sector 32768. The first 16 MiB boot area is byte-for-byte unchanged; kernel, DTB, overlays, and account DB are untouched.
- Read-only `e2fsck -f -n` passed on the root partition; final inspection used `ro,noload` mount. File contents, permissions, ownership, and symlinks matched the original except for the three changes listed above.
- Initial `root` password matches `1234`, not `duck1234`; `duck` does not exist initially, preserving Armbian's stock first-login presets and flow.
- Candidate contains no SSH host keys; empty `machine-id` plus enabled `sshd-keygen.service` triggers `ssh-keygen -A` on first boot. Static service wiring is verified; actual first-boot execution remains to be tested.
- No Wi-Fi credential files, personal proxies, `authorized_keys`, user home contents, or shell histories. No intact private key material from the old host keys remains in the raw image. On-card Wi-Fi commands passed `bash -n` syntax check.

See the attached verification JSON for full metrics. Offline checks do not replace SD card boot, SSH key generation, live Wi-Fi, or hardware acceptance tests.

### Project Status and Sources

A separately deployed web console (0.15.4) read 3000/3000 valid packets from 14 servos over a ~64 s pose-hold window (target 50 Hz, actual ~46.87 Hz) with zero timeout/checksum/ID errors in that window. Occasional missed replies still occurred in other intervals; this does not represent full control-loop, IMU, loaded motion, or gait acceptance. Camera output is so far confirmed only on official B1. See [test summary](https://github.com/fanhao375/microduck-replica/blob/master/tools/radxa/HOLD_POSE_50HZ_STATE-20260928.md).

Base OS from [Armbian](https://www.armbian.com/radxa-zero-3/), bootloader from Radxa [`u-boot-rk2410`](https://radxa-repo.github.io/bookworm/pool/main/u/u-boot-rk2410/), under GPL and respective licenses. Community-modified build, not an official Armbian or Radxa release. [Card-building scripts and guides](https://github.com/fanhao375/microduck-replica/tree/master/tools/radxa).
