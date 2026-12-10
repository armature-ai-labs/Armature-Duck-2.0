# Flashing & First Boot Guide

## Flashing the Image

You can flash the `.img.xz` image using:
1. **Armature Studio Integrated Flasher**: Run `python3 software/studio/run.py --flasher` (or `python3 tools/flash_armature.py`) to auto-detect your microSD card, inject your SSH public key and Wi-Fi SSID/PSK into the `ARMATURE` partition, flash, and verify.
2. **CLI helper (`firmware-repo/tools/flash_sd_card.sh`)**: Unmounts the disk, writes via `dd`, and optionally provisions `ARMATURE`.

> Note: On first flash, `microduck-firstboot` reads `/armature-provision.json` from `ARMATURE`, applies SSH/Wi-Fi settings, scrubs the Wi-Fi passphrase from `ARMATURE`, writes `/armature-status.json`, generates local HTTPS CA certs, and detects any trunk IMU (`robotd.toml`).

## Default Access

- **Hostname**: `duck-XXXX` (derived deterministically from board serial or `wlan0` MAC unless overridden via `ARMATURE`)
- **Username**: `radxa`
- **Default password**: `microduck` (`sudo` enabled; change via `passwd` on first login)
- **Fallback Hotspot**: `Microduck-XXXX` (`10.42.0.1`, passphrase `microduck`, activates automatically if no saved Wi-Fi connects within 45 s—or immediately on first boot when no Wi-Fi profile is provisioned)
- **Armature Studio**: `http://duck-XXXX.local:8000` (or `http://10.42.0.1:8000` on hotspot)

## Post-Boot Checklist

1. SSH in or open Armature Studio at `:8000`.
2. Open the Calibration / Commissioning workflow to verify servo zero positions, directions, and trunk IMU orientation before enabling torque/motion.
3. Policy weight mapping and controls are documented on the target filesystem under `/usr/share/doc/microduck/MODEL_NOTES.txt`.
