# Microduck / Armature Image Builder

Scripts for sanitizing and customizing a Radxa Zero 3W (Armbian) root filesystem image into an offline flashable `.img.xz` image (`build-image.sh` -> `apply-rootfs.sh`), plus `patch-armature-image.py` for offline patching on macOS/Linux without loop mounts.

## Overview

- **`apply-rootfs.sh`**: Installs `payload.tgz`, `software/studio`, `overlay/` systemd units, factory uncalibrated servo config (`calib/hd1910-calibration.option-a.toml`), masks `serial-getty@ttyFIQ0.service`, adds `quiet loglevel=3` to `/boot/extlinux/extlinux.conf`, hardens updater keys, cleans logs/history/machine-id/SSH host keys, and runs leak & dangling-symlink checks.
- **`build-image.sh`**: Runs inside Linux/WSL as `root` to copy a base image, mount `p1`, invoke `apply-rootfs.sh`, shrink ext4/partition, and compress `.img.xz` + `.sha256`.
- **`capture-payload.sh`**: Archives binary payloads and sanitized `robotd.toml` from a reference robot.
- **`overlay/`**: First-boot (`microduck-firstboot`), Wi-Fi/hotspot manager (`microduck-netcheck`), `ARMATURE` provisioning support, mDNS configs, quiet-console sysctl, and docs under `overlay/usr/share/doc/microduck/`:
  - `LICENSE_OPEN_SOURCE.txt`
  - `THIRD_PARTY.txt`
  - `MODEL_NOTES.txt`
- **`voice_resources.py`** & **`software_components.py`**: Offline Vosk ASR (`vosk-model-small-en-us-0.15`) + signed updater bundle verification.

## First-Boot Provisioning (`ARMATURE` FAT32 Partition)

Images produced with `patch-armature-image.py` include a 4 MiB cross-platform FAT32 `ARMATURE` partition (`p2`) readable on macOS, Windows, and Linux. Placing `/armature-provision.json` on `ARMATURE` configures hostname override, SSH `authorized_keys`, `PasswordAuthentication`, Wi-Fi credentials (plaintext PSK is scrubbed after application), hotspot override, and Studio LAN access automatically on first boot.

## Quick Verification

```bash
python3 -m unittest discover -s software/image/tests -v
```
