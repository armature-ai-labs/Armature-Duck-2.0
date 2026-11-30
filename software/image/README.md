# Microduck fork image: build script

> **20261104 Beta version:**This round integrates stance IMU recalibration, ID200 true direction verification, hotspot recovery, and 31-r1 software functions; it has not been calibrated before leaving the factory, and is compatible with old small board output by default. Complete quaternions require explicit matching settings and do not automatically burn the board. For the new image card burning/network changing/motion acceptance boundaries and the old card software upgrade range, see[This round of update instructions](../../docs/release-notes-20261104.md). The existing release records below are retained as history.

> The user sees this:[Burning and first use](flashing-and-first-use.md). The following is what people who do mirrors see.

> When the hotspot does not appear, first confirm that the motherboard is **Zero 3W or 3E without onboard Wi-Fi**. Hotspot does not rely on servo ID; this image has not been verified for 3E adaptation. see[Hotspot and motherboard model troubleshooting](../../docs/hotspot-and-board-troubleshooting.md).

> **Issued on 2026-10-27:**[20261027 Latest image](https://github.com/fanhao375/microduck-replica/releases/tag/microduck-replica-image-20261027)with[2026.10.27 software package](https://github.com/fanhao375/microduck-replica/releases/tag/microduck-software-v2026.10.27)Already published, pre-installed with web signature update/rollback, matching helper and local R3 sit-stand voice, including Chinese ASR model and ARM64 dependencies. Run the source e382f074, and use the same installer for the signed package and the image. The size/hash of all attachments on the server side and the public download entrance have been verified, the duck is temporarily closed, the card is not burned/on the computer, and the physical acceptance of this version is pending;[Product hash and verification boundaries](../../docs/superpowers/verification/2026-10-27-web-updates.md), [Software updates and voice usage](../../docs/software-update-and-voice-guide-20261027.md). The following 10-25 notes are retained as historical status.

> 2026-10-25: [Software Functions and Upgraded General Ledger](../../docs/software-features-and-upgrades.md)Record the differences between the source code, the current machine and the image, as well as the subsequent upgrade direction of the shared component package. Today's standalone voice services and selected frequency bands remain unavailable to common image builds; online upgrades are still to be implemented.

> Follow-up on the same day: Web recording playback and smartness have been implemented in c18783c and deployed to the current duck via SSH. Inline camera preview and paired input recovery have also been synchronized with matching versions. There is no rebuilding of the existing image; frozen source code packages and stand-alone deployment cannot be regarded as general online upgrades. see[This round of acceptance](../../docs/superpowers/verification/2026-10-25-web-motion-studio.md).

> Update: aa825fc further adds sit/stand recording, which has been deployed and confirmed by the user to save and actually play back normally; see v2 recording compatibility and fallback range.[Sit and stand acceptance](../../docs/superpowers/verification/2026-10-25-web-posture-recording.md). This version is still not re-mirrored.

The replica image is an SD card that is ready to use: our forked main program, walking and action model, Microduck Studio,
The first boot (naming, identifying IMU, and setting up a hotspot) and network configuration (turning on the hotspot when not connected to WiFi) are all installed.
This directory is the script for making this card: read-only pull the main program and model from a tuned duck, and load it into the base map.
Clear the machine identity, logs and things left by others, and shrink and compress it.

The image is free to download and is only for personal non-commercial reproduction.**Not distributed with any paid products**: The models inside are under the author's personal non-commercial license,
See [`overlay/usr/share/doc/microduck/model-notes.txt`](overlay/usr/share/doc/microduck/model-notes.txt).

## What’s in the Mirror

| Component | Position in the mirror | Where it comes from | Permission |
|---|---|---|---|
| System base | `/` | Armbian 26.2.1 (Debian 13), kernel 6.1.115-vendor-rk35xx, Radxa's U-Boot | Each package has its own,`/usr/share/doc/<bag>/copyright` |
| Official runtime 0.15.1 | `/opt/robot/daemon/`, `/usr/local/bin/robotctl` | Pollen Robotics, source code submission 1fa8438, included in the base map | Apache-2.0 |
| Main program robotd, padd, mediad | `/opt/robot/feetech-ft5-r5/` | Our fork (official 0.15.1 + Feetech bus, I²C IMU module, gyro fusion, UDP handle), pulled from the tuned duck | Apache-2.0 |
| ONNX Runtime 1.28.0 | `/opt/robot/feetech-ft5-r5/onnxruntime/` | Microsoft, as is | MIT |
| 10 walking and action models | `/opt/robot/feetech-ft5-r5/models/`, `roller/` | Community author trained, pulled from the adjusted duck, and deleted the training archive. | Personal, non-commercial |
| Microduck Studio | from 20261027`/opt/microduck/software/current/studio/`, service`microduck-studio`, port 8000; the early image is`/home/radxa/studio-dev/` | [`../studio/`](../studio/), signature running file | Apache-2.0 |
| Local sit-stand voice | `/opt/microduck/software/current/duck-echo/`;The resource is`/opt/microduck/resources/`, default R3 click switch, duck call confirmation | [`../duck-echo/`](../duck-echo/), Vosk small-cn0.22 and ARM64/cp313 dependencies | Apache-2.0 and its respective licenses |
| Software update executor | `/usr/local/lib/microduck-updater/`, independent root service; version tree`/opt/microduck/software/releases/` | [`../updater/`](../updater/), original ARM updaterd0.15.1; built-in its own issuance public key, automatic application shutdown | Apache-2.0 |
| First boot, network configuration, root assistant | `/usr/local/sbin/microduck-firstboot`, `microduck-netcheck`, `microduck-helper` | [`overlay/`](overlay/), Studio `deploy/` | Apache-2.0 |
| Factory calibration | `/etc/robot/feetech-ft5/hd1910-calibration.toml` | [`calib/hd1910-calibration.option-a.toml`](calib/hd1910-calibration.option-a.toml): 15 pieces are all 2048 / −1 / uncalibrated | — |

The full text of the license for each part is in the mirror `/usr/share/doc/microduck/`, it is also copied to the output directory when building and released together with the release.

There are several differences from Duck No. 2 when it leaves the factory:

- **Main program runs calibration mode**(`robotd.service.d/zzzz-zz-microduck-commissioning.conf` Add it `--commissioning`).
  Uncalibrated ducks can only read the IMU, do IMU rough calibration, and see the 15-point calibration in calibration mode; Step 3 of the Getting Started List
  After "writing into the main program" is successful, the root assistant deletes the file and the main program returns to sports mode.
- **The camera uses the test image by default**(Official configuration `/etc/robot/robotd.toml` of `[media] source = "test"`),
  Mediad without a camera will not crash repeatedly.
- **radxa default password `microduck`**, root is locked, SSH only recognizes the key.
- The handle keys and walking parameters follow those of No.2 Duck `robotd.toml`(range of motion 0.7, does not automatically unload force when falling, does not automatically shut down when battery is discharged).

## Ready to input

### 1. Base map

`microduck-zero3w-0.15.1-R1-V112.img`: On the R1 image published by the community, use `tools/radxa/` R1 conversion script in
(parameter `--no-tof --overlay i2c4-m0`) Modified: Change Radxa’s U-Boot and B1 device tree, open I²C4 (pin 27/28)
For IMU module. The official runtime 0.15.1 is already included in the basemap. The basemap used for the 20261020 and 20261021 versions
both sha256 `652dd54e70f49fd3633058d5ed9bbb2f63b435648da2346dfbfa60fcaa4c5bcc`.

In the future, I plan to switch to a clean Armbian + official installer for basemaps, so I don’t have to rely on other people’s images.

### 2. payload (pulled from a tuned duck)

This duck needs to be installed with the main program of our fork and is ready to run:

- `/opt/robot/feetech-ft5-r5/` There are `robotd`, `padd`, `mediad`, `onnxruntime/`, `models/`, `roller/`;
- `/etc/systemd/system/robotd.service.d/zzzz-r17-0151.conf`(The startup parameters of the main program cannot be `--commissioning`);
- `/etc/robot/feetech-ft5/robotd.toml`(When pulling, the IMU wiring of the unit will be automatically removed, and the sound package will return to the official one).

The pulled things are whitelisted, read-only, and do not change any files on the duck:

```sh
# On the computer: copy the script
scp capture-payload.sh radxa@<duck IP>:/tmp/
# Duck up
sudo sh /tmp/capture-payload.sh /tmp/microduck-payload.tgz
# On computer: pull back
scp radxa@<duck IP>:/tmp/microduck-payload.tgz .
```

20261020 That version was pulled from Duck No. 2, and the payload’s sha256 `9e1e64b8…`. Inside robotd (sha256 `9b734239…`)
It was compiled in the fork workspace from 10-15.**Not exactly equal to**Which commit (previously written here `a844db6`, incorrect).

20261021 That version still uses this payload, only replacing robotd with fork `hd1910-v167-imu-autodetect` Branch
Submit `f4bbe53` compiled arm64 version (sha256 `0a6a86b2…`, for the address of the fork, see the "Software" section on the home page),
`payload.json` Change the sha256 of robotd accordingly; the changed payload sha256 `26252fbc…`.
In the future, robotd will be compiled from submissions to match the source code.

[20261023c mirror](https://github.com/fanhao375/microduck-replica/releases/tag/microduck-replica-image-20261023c)The robotd comes from `hd1910-v167-imu-dxl2` branch,
Submit `0791fcd44f71c705dc8bb0fbcde405593b52d19b`, build identification `4734cbb-feetech-imu-auto-control.44`.
Using Rust 1.99.0,`cargo zigbuild --locked --release --target aarch64-unknown-linux-gnu.2.31 -p robotd --bin robotd`,
`CARGO_PROFILE_RELEASE_CODEGEN_UNITS=1`;robotd sha256 is
`edf182edb7bf11aeeeedfdab98170ab2ec48a9ec18417f9b68c744b0a60c6d16`.
Only replace robotd in the verified payload and set it explicitly in the run and save configurations `[bus] imu_protocol = "auto"`;
Other daemons, models and ONNX Runtime keep the original files. Each file's size and hash are revalidated during repacking,
`payload.json` Save the source code submission, build parameters and source description entry; the complete payload hash is subject to the delivery image list.
Support scope, legacy test failure control and real board acceptance boundary see[Record of this edition](../../docs/HD1910-20261023-bus-IMU-auto-detection.md).

### 3. Builder

Ubuntu 22.04 or any Linux with WSL, requiring root (loop device):

```sh
sudo apt install fdisk e2fsprogs xz-utils openssl python3.11
```

The script requires Python 3.11 or above (use `tomllib`). Comes with Ubuntu 22.04 `python3` is 3.10,
After installing python3.11, let `python3` Point to it, for example, create a directory containing only this link, add it to `PATH` The front.

## Build

The fully functional image of 20261027 requires a complete set of four inputs. If any one is missing, it will be rejected before modifying rootfs. First generate a signature package from frozen Git commits, using`voice_resources.py`Prepare and verify the official Chinese model and ARM64/cp313 wheel resources; do not mix the development machine Python dependencies or personal voice/Key. The issuance private key is only used for signatures by the build machine and is not used as an image input.

```sh
export SOFTWARE_UPDATE_PACKAGE=/path/to/2026.10.27.software-update.tar
export SOFTWARE_UPDATE_PUBLIC_KEY=/path/to/software/updater/release.pub
export SOFTWARE_UPDATE_ENGINE=/path/to/verified-arm64-updaterd
export VOICE_RESOURCES_DIR=/path/to/verified-resources
# x86 Build machine required separately qemu-user, And give verified ARM64 loader/libs root directory; native ARM Just leave the build machine blank..
export SOFTWARE_UPDATE_ENGINE_COMMAND_JSON='["qemu-aarch64","-L","/path/to/arm64-libs"]'
```

The following command retains the above environment when executing the root build shell; when calling through sudo, these fixed inputs need to be passed in explicitly to avoid returning to the old version of the build after sudo cleans up the environment. The entire set of component inputs is not set. Only the old image build behavior is retained, and the new upgrade/speech suite is not included. final image check`/usr/share/doc/microduck/software-components.json`, voice resource description and actual version file.

When the signed software contains the controller companion package, after the shared installer is completed,`controller_factory.py` Read and check the frozen main program, padd, two native manifests and voice dependencies from the verified version tree. The two binaries in the image payload must be consistent byte by byte before the four declared services will be installed. Drop-in, root, all voice compatibility gates and compatibility tags, the files are all 0644; the list is missing, the hash does not match, or the target symbolic link is rejected. Supports file origin and hashing in `software-components.json` of `controller_bundle` Medium. Older packages that do not have accompanying packages retain the original build behavior. This step only operates offline ROOT, does not start services, does not copy personal status, does not change model, calibration or legacy protocol default values, and does not flash MCU.

```sh
sudo STUDIO_VERSION=<Studio commit number> IMAGE_VERSION=<Submission number for this catalog> \
    sh build-image.sh /path/to/microduck-zero3w-0.15.1-R1-V112.img \
    /path/to/microduck-payload.tgz ../studio ~/microduck-out
```

- `OUT_DIR` cannot be placed `/mnt` Next: The loop on the Windows disk of WSL is very slow and the permissions are incorrect; use `~/microduck-out`.
- Only for your own acceptance card:`DEV_AUTHORIZED_KEY="$(cat a certain.pub)"` This public key will be written into radxa
  `authorized_keys`, detected problems can be directly corrected remotely without reburning the card, it will be noted in the image list.**Never set the official release date**:
  That leaves a backdoor for all users.
- If the version number is not given, the script will use it itself. `git rev-parse`(There are uncommitted changes plus `-dirty`), write "unknown" if you can't get it.
  When reading the git worktree on the Windows disk in WSL, it is often not available, so I upload it myself when publishing.
- The default image file name is `microduck-replica-Date.img.xz`;The second edition was published on the same day `IMAGE_TAG=20261021b` Such a name (only numbers and lowercase letters).
- About 10 minutes. Output:
  - `microduck-replica-YYYYMMDD.img.xz` Same name as `.sha256`;
  - `Image list.txt`: sha256 of the base image and payload, what was deleted and what was added;
  - `open-source-licenses.txt`, `third-party.txt`, `model-notes.txt`;
  - `work.img`: Always retained, manually deleted after confirmation.

Separate inspection entry (no root required):

```sh
sh build-image.sh --selftest                 # GPT / MBR Partition row rewritten
sh capture-payload.sh --clean-toml IN OUT    # robotd.toml Cleanup function
sh apply-rootfs.sh ROOT PAYLOAD ../studio ./overlay   # Trial installation on fake directory tree(ROOT Can’t be /)
```

## Test

```sh
# WSL root Run all the way down (there are a few requirements root Only then can the owner and permissions be verified)
python3 -I -m unittest discover -s tests -v
sh -n apply-rootfs.sh && sh -n build-image.sh && sh -n capture-payload.sh
```

For use on Windows `py -3.13 -I -m unittest discover -s tests -v` It can also run (Git Bash's sh), but the permissions will be skipped.

## Things that the script will block on its own

Stop if any of the following are not satisfied during the construction process, and write down which step you are stuck at and what to do:

- The sha256 of each file in the payload does not match the list, there are files outside the list, and there are symbolic links;
- overlay, Studio `deploy/`, `run.py` There is a Windows line break (CR) in:
  When cloning on Windows `core.autocrlf=true` The script without suffix will be changed into CRLF, and it will not run when booting.
  Repository `.gitattributes` LF has been assigned to these directories;
- Other files in the image (including binaries) also have the old image author logo; fixed `model-notes.txt` Signature and `payload.json` Keep source code source records;
- `etc/systemd`, `udev`, `cron` There are dangling links or references to deleted files;
- `opt/robot/feetech-ft5-r5` There is also a training archive (`export-data.zip`, `training-*.json`, `upstream-params`, `*.pt`);
- There are also ordinary documents in "To be manually confirmed" (please confirm that they do not contain personal data before using `ALLOW_UNCONFIRMED=1` Release, it will be noted in the list);
- Official sound card initialization (`aic3104-init`) is incomplete.

In addition: all deletions are printed first and then deleted; all writes are lost. `safe_dir` / `safe_file`, symbolic links pointing to the outside in ROOT will cause the script to fail.
Will not write bad host;`apply-rootfs.sh` Do not touch the loop device and do not chroot.

## Check before publishing

1. All tests passed (WSL root).
2. Build with the submitted code,`STUDIO_VERSION`, `IMAGE_VERSION` Write the commit number, which is not in the log. `ALLOW_UNCONFIRMED` Release.
3. Deliver the `.img.xz` Unzip it, mount it read-only, at least see: sha256 is correct;`e2fsck -fn` That’s right;
   The sha256 of the main program and model are consistent with the payload.`robotd.toml` All the referenced models are present;
   Calibration mode drop-in;`machine-id` It is empty and has no SSH host key; SSH only recognizes the key;
   Old author IDs are only allowed to exist in fixed `model-notes.txt` Signature and `payload.json` In the source list.
4. Record the new card in this version and start from the beginning[Burning and first use](flashing-and-first-use.md)Physical acceptance scope: hot spots → distribution network → 6 steps to get started → stand up and walk. When it is not completed, it is clearly marked in the release notes, and the old version of the real machine cannot be used to pass the conclusion. 20261027 is authorized by the user to release the verified software/image first, and the physical acceptance of this version will be carried out after startup.
5. The fork submission corresponding to the main program in the image has been pushed to the fork.
6. Release: GitHub Releases `.img.xz`, `.sha256`, `Image list.txt` and three txt;
   The first paragraph of the Release description reads "Free, only for personal non-commercial reproduction, and will not be distributed with paid products."
