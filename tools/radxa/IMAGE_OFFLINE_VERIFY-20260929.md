# 20260929 Public Candidate Image Offline Verification

This verification targets the public image's first-login failure and missing DHCP config. No physical hardware was attached, no personal Wi-Fi image was read, and no ARM binaries inside the image were executed. The candidate was published separately as a Pre-release while retaining the older release files.

## First-Login Root Cause

Verified the SHA256 of the compressed 20260920 public image against the Release checksum:

```text
4de8a355d3d9180e465af486c409e9b3e4ac82c0e241dc73d4fc0f0db7a67579
```

Read GPT root partition start sector 32768 and mounted with `loop,ro,noload,offset=16777216`; tested password candidates without printing `/etc/shadow` contents:

| Check | Result |
|---|---|
| `duck` exists in `/etc/passwd` | No |
| `root` password matches `1234` | Yes |
| `root` password matches `duck1234` | No |
| `/etc/systemd/network/25-wlan0.network` | Missing |

`PRESET_ROOT_PASSWORD`, `PRESET_USER_NAME`, and `PRESET_USER_PASSWORD` in `/root/.not_logged_in_yet` are wizard inputs only. Lines 10-11 of `/etc/profile.d/armbian-check-first-login.sh` invoke `/usr/lib/armbian/armbian-firstlogin` after root logs in; line 670 reads the presets, line 823 updates the root password, `add_user` creates the regular user at line 589 and sets its password at line 602, and line 626 deletes the first-login marker. Therefore initial login must use `root / 1234`, and `duck` plus the new root password apply only after wizard completion -- presets are not initial auth credentials.

## New Candidate Artifact

Copied solely from the public image above with offline patches:

1. Added `/etc/systemd/network/25-wlan0.network` matching `wlan0` with `DHCP=ipv4`.
2. Updated `/root/CONNECT_WIFI_FIRST.txt` (the on-card Wi-Fi guide in the 20260929 candidate) to clarify initial root login, the wizard, password changes, and Wi-Fi setup; fixed heredoc closing-tag indentation in the command block and verified extracted commands with `bash -n` (zero errors or warnings).
3. Removed the 3 pairs of pregenerated SSH host private/public keys and zeroed out their data and free space. `/etc/machine-id` is empty and the stock `sshd-keygen.service` is enabled (`ConditionFirstBoot=yes`, `Before=ssh.service`, `ExecStart=ssh-keygen -A`); actual first-boot generation still requires SD card hardware testing.

Full comparison of file SHA256 hashes, permissions, ownership, and symlinks across both read-only mounted trees showed differences on only those 8 file paths. The first 16 MiB boot area is byte-for-byte identical. `e2fsck -f -n` on the root partition completed all 5 passes with exit code 0. No intact private key bytes from the old host keys were found in raw image scans.

Privacy checks covered Wi-Fi credential files, NetworkManager connections, `/etc/environment`, `authorized_keys`, root/home shell histories, and user directories; the base image had no personal Wi-Fi/proxy/user credentials and the new build introduced none. Default public passwords remain and must be changed on first use. Full report: [`image-verification-20260929.json`](image-verification-20260929.json).

The new artifact remains a base OS without web servo console, robot runtime, servo settings, IMU, or policies. The current card-building script is also synchronized with the first-login notes and SSH host key handling; this candidate was built by offline-patching the original public image rather than rerunning the full build script.

## Pending Verification

This new artifact has not yet been flashed to an SD card to test booting, SSH host key generation, or live Wi-Fi connection. The 2026-09-28 live Wi-Fi test on a personal DHCP-fixed image does not replace hardware acceptance for this candidate. Camera, servo control, IMU, and gait were also outside this offline verification scope.
