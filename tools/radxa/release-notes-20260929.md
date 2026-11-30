> **This Release was removed on 2026-10-21**(Too old). Please use a ready-made card[Replicate image](https://github.com/fanhao375/microduck-replica/releases/latest). Below are the release notes from that time for your records.

> **Candidate Image (Pre-release): Offline verification has been completed, but this new product has not yet been tested for flashing, startup and networking.** This version is made from the original public image of 20260920. It only adds wireless DHCP, corrects the in-card login/networking instructions, and removes the pre-generated SSH host key. Older files remain in the original Release. If you already have an old card, you can follow the guide to repair it, you don’t have to re-flash it just for this update.

Applicable baseline: Radxa Zero 3W V1.12 / AIC8800, Armbian 26.2.1 Trixie vendor 6.1.115 minimal + Radxa `u-boot-rk2410`. Other board batches, cameras and routers need to be verified separately.

**This is the base system and does not include the robot runtime, web debugger, servo settings, IMU configuration or gait policy. No personal WiFi, proxy or login keys are written.** This machine 09-28 has verified that what is connected to the network is another personal image. This result cannot be regarded as the candidate product has completed the flash test.

### Accessories

| File | Purpose |
|---|---|
| `armbian-26.2.1-zero3w-v1.12-dhcpfix-20260929.img.xz` | New candidate image, written to at least 8 GB card using Rufus / balenaEtcher / Armbian Imager |
| `sha256.txt` | Verify this version of the compressed image; do not mix checksums from older versions |
| `radxa-zero3w-image-guide-zh.md` | First login, networking, WiFi replacement, old card repair, power supply and board batch instructions |
| `image-verification-20260929.json` | Offline inspection, source, bare image/compressed file SHA256, file-by-file differences and untested flags |

Compressed image size: 419,157,756 bytes; SHA256:

```text
d7a4dc60a0c622786ae3eb03ebea2d5316d4cff44373945f4a61f44ac7019f63
```

### First login and networking

1. Burn the card after verifying the downloaded file. USB serial port using motherboard **`5V IN / USB_OTG`(USB 2.0) port**, the data cable is connected to the computer and powered by USB alone; do not superimpose power supply with HAT input. USB 3.0 Host is a peripheral interface.
2. Wait until the COM port appears after startup. **115200 8N1** Open.**The first account is `root / 1234`**, not duck.
3. Complete the Armbian first login wizard (shell optional `bash`), the wizard is created `duck / duck1234` and set the root password to `duck1234`. Execute immediately while still in the root terminal `passwd`, `passwd duck` Change two default passwords. The wizard may be in an intermediate state when interrupted and continue to complete the initialization with the root password that has been set.
4. Configure your own WiFi as per section 4 of the accompanying guide.`wpa_supplicant` Responsible for authentication, preset in this version `/etc/systemd/network/25-wlan0.network` by `systemd-networkd` Apply for an IPv4 address. The base image does not have NetworkManager/ `nmtui`.
5. Check `wpa_state=COMPLETED`, IPv4 address and default route, then use it from the same interoperable LAN `ssh duck@Motherboard IP`. When SSHing for the first time, please check the host fingerprint displayed locally on the motherboard.

### This verification

- Only use the original public source `.img.xz`, SHA256 is `4de8a355d3d9180e465af486c409e9b3e4ac82c0e241dc73d4fc0f0db7a67579`, mirroring with personal WiFi is not used.
- GPT root partition starts at sector 32768. The first 16 MiB of the boot area is unchanged byte by byte, and the kernel, DTB, overlay and account library are all unchanged.
- Root partition read-only `e2fsck -f -n` passed; mounted for use `ro,noload` Do final inspection. File content, permissions, ownership and symbolic links are compared with the original version, only involving the three types of changes listed above.
- root initial password match `1234`, does not match `duck1234`;Initially no duck, retain the original Armbian first login default and process.
- Candidate image does not contain SSH host key; empty `machine-id` with enabled `sshd-keygen.service` Make the original system execute at first startup `ssh-keygen -A`. The static service mechanism has been verified, and the actual first startup still needs to be verified.
- No WiFi authentication file, personal agent, authorized_keys, user directory contents, or shell history. The complete contents of the old mirror host's private key are not retained in the new bare mirror. Card intranet commands pass Bash syntax checking.

For complete data, please refer to the attached verification report. Offline verification does not replace flash boot, SSH key generation, actual wireless connection, or hardware acceptance.

### Project Progress and Sources

The debugging station 0.15.4 separately deployed on the motherboard once read 14 3000/3000 valid states each in a window of about 64 seconds while maintaining the existing posture. The target is 50 Hz and the actual is about 46.87 Hz. There are no timeout/checksum/ID errors in the window. There will still be occasional lack of response during other periods; this does not represent complete control loop, IMU, load action or gait acceptance. The camera currently only has official B1 confirmed images. see[Test summary](https://github.com/fanhao375/microduck-replica/blob/master/tools/radxa/50Hz%E4%BF%9D%E6%8C%81%E5%A7%BF%E5%8A%BF%E8%AF%BB%E7%8A%B6%E6%80%81-20260928.md).

The bottom bag comes from [Armbian](https://www.armbian.com/radxa-zero-3/), guidance from Raisa [`u-boot-rk2410`](https://radxa-repo.github.io/bookworm/pool/main/u/u-boot-rk2410/), follow the GPL and each software's own license. This is a community modified version and not an official release from Armbian or Ryza.[Card Making Scripts and Guides](https://github.com/fanhao375/microduck-replica/tree/master/tools/radxa).
