# 20260929 Public candidate image offline verification

This time, we will verify the issue of failure to log in to the public image for the first time and lack of DHCP. There is no connection to the real machine or reading the personal WiFi image, nor running the ARM program in the image. The candidate version is released separately as Pre-release, and the old version files are retained.

## First landing root cause

Verify SHA256 on 20260920 public compressed image, the result is consistent with Release:

```text
4de8a355d3d9180e465af486c409e9b3e4ac82c0e241dc73d4fc0f0db7a67579
```

Reading root partition starting sector 32768 from GPT to `loop,ro,noload,offset=16777216` Mount; only output whether the password candidate matches, no printing `/etc/shadow` Content.

| Check | Result |
|---|---|
| `/etc/passwd` There is duck in it | No |
| root password match `1234` | Yes |
| root password match `duck1234` | No |
| `/etc/systemd/network/25-wlan0.network` | Missing |

Original image `/root/.not_logged_in_yet` Medium `PRESET_ROOT_PASSWORD`, `PRESET_USER_NAME` and `PRESET_USER_PASSWORD` Wizard input only.`/etc/profile.d/armbian-check-first-login.sh` Lines 10–11 are called after root login `/usr/lib/armbian/armbian-firstlogin`; The latter reads the default on line 670 and sets the root password on line 823.`add_user` Create an ordinary user on line 589, set the password on line 602, and delete the first login mark on line 626. So for the first time you should use `root / 1234`, apply duck and the new root password only after the wizard is completed; the default cannot be used as first-time authentication credentials.

## New product candidates

Only copied from the above public image, modified offline:

1. increase `/etc/systemd/network/25-wlan0.network`, matches `wlan0`, `DHCP=ipv4`.
2. Update `/root/connect first WiFi.txt`, clarify the first root login, wizard, password change and networking; fix the indentation of the heredoc end tag in the command block, after extracting the command `bash -n` No errors or warnings.
3. Remove 3 sets of SSH host keys and public keys from the original package, and clear related content and free space.`/etc/machine-id` Empty, the original system has enabled it `sshd-keygen.service`, `ConditionFirstBoot=yes`, `Before=ssh.service`, `ExecStart=ssh-keygen -A`; The actual first startup generation still needs to be verified by burning the card.

Full comparison of file SHA256, permissions, owners and symbolic links of two read-only mounted file trees: only the above 8 file paths are different. The first 16 MiB of the boot area is consistent byte-for-byte. root partition `e2fsck -f -n` Five stages completed, exit code 0. The complete private key content of the old host was not found in the new bare image scan.

Privacy check covers WiFi authentication files, NetworkManager connections,`/etc/environment`, authorized_keys, shell history and user directory of root/home; the original package does not have personal WiFi/agent/user credentials and has not been introduced in the new version. The default public password is retained and needs to be changed upon first use. See the verification report [`image-verification-20260929.json`](image-verification-20260929.json).

The new product is still a basic system and does not include a web debugger, robot runtime, servo settings, IMU or policy. The current card production script has also synchronized the first login prompt and SSH host key processing; this candidate product is an offline patch of the original public image, rather than re-running the entire card production script build.

## Not yet completed

This new product has not yet been flashed, new SSH host key generation or actual WiFi connection verified. The actual network test of the personal DHCP repair image on September 28 cannot replace the actual machine acceptance of this candidate file. Cameras, servo controls, IMU and gait are also outside the scope of this offline check.
