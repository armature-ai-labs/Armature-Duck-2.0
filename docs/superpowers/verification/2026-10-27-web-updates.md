# Web software update, local voice and new mirroring: delivery record

Date: 2026-10-27 (Tokyo time). The user requested that the web page be upgraded online and the local voice "sit down/stand up" be included in the new image; then it was confirmed that "it will be closed temporarily and the local software and image will be completed first". Free AI voice conversations remain paused.

**Completed software, signed package, first boot input package, and matching image. Subsequent user authorization push and public release, master source code, 20261027 Latest image and 2026.10.27 software release have been completed, see[Public Release Records](2026-10-27-web-updates-publication.md). There is no deployment to closed ducks or burned cards. The first boot of the old card and the physical acceptance of the new image still need to be done after the power is turned on.**

## Versions and Products

Run file frozen at`e382f0741d7dfe4e972605e2843474df7219cade`; thereafter`1b7416e`Only the waiting conditions for three existing browser regression tests are corrected, and there is no difference in the running files. Software version`2026.10.27`. The final document submission is recorded in Git history and does not change the running source within the package.

The root directory of the workspace`Replicate image-20261027`, `Software upgrade package-20261027`For local delivery. The full file size/hash is saved in`artifacts/software-updates-20261027/delivery.json`; Images, upgrade packages, and first boot archives are all attached with SHA256 files.

| Product | SHA256 |
| --- | --- |
| `microduck-replica-20261027.img.xz` | `91ab5550e0f409d634722718a638d6e9615412b779b5d26c0af5c777056d0194` |
| `2026.10.27.software-update.tar` | `b6543c9f3a2ad6477106410dbed9753be9fa37c61b79ea0350767a18229d0e55` |
| `microduck-bootstrap-20261027.tar.gz` | `866f8d49e3097133ab911debda9c4fdc66b9f02b867a789aadfb9793b99b3610` |
| Issue public key | `0878853a92b10c9196c5b63e02087664923c576e6bc2e064d3bbdcc1be056bf5` |
| Voice resource list | `2639f40cd196c7f64fd5adef2220c135b82186c5ebe22ff527c57fde7ae66b9c` |

The image is 741,604,104 bytes, the web page upgrade package is 5,683,200 bytes, and the first boot archive is 57,811,043 bytes. The boot archive only contains frozen public source code, original ARM64 engine, public key, signature package, ASR resources, license and operation instructions; it is not a web page upload package, and it has not been executed on the duck. Ordinary web page uploads use a separate`.software-update.tar`. The new image has completed the same bootstrap, so there is no need to repeat the initial installation.

## Implementation and Boundaries

- Added new software updates at the top of settings: version, check, download, offline upload, verification, installation, task status, reconnection readback and rollback. Login, Host/Origin/CSRF and no-store are still used; the whitelist does not accept any source, path or shell.
- A set of signature software components manages Studio, matching helpers and duck-echo. Executor/healthcheck/publickey, user data and ASR resources are outside the version tree. Freezes the whitelist of Git running files, excluding tests, logs, user status or private keys. The four outer USTAR files are strictly verified, and the inner tar.zst is verified by the original engine.
- Use the original image to actually ARM64 updaterd0.15.1, source code`1fa84386f07884e27866411bc1ba166977bced95`, IPCAPI37, customized profile/from_dir/dry_run; no other transaction switching engine is written.`auto_apply=off`, no periodic check/automatic installation.
- The independent root controller provides fixed verbs through IPC with peer permission check; the publishing source is fixed as`fanhao375/microduck-replica`of`microduck-software-v`Officially released. No release, network error, successful download and successful installation are displayed respectively. The first 2026.10.27 software release has been made public; it is normal that there is no higher version when checking the same version image.
- The original engine will also try to restart updaterd/btd with a delay, and the stable service boundary will reject them, allowing only web and voice services. Offline builds prohibit modification of any host service; health checks use the real absolute systemctl path.
- Check the fresh bus readback, actual stance/policy off, 15 joints/speed/time, power supply, space and recording/calibration/servo/audio occupancy before switching. Marker and cross-process lock simultaneously protect the web page and entity R3, cancel late ASR, avoid pre-check and sit-stand command race conditions; emergency stop, unloading and turn off monitoring retention.
- Check the old service drop-in during the first boot, overwrite the known 10-image.conf, and reject unknown custom startup configurations. The old state is copied to private temporary storage after fixed UID, no following directory descriptor, type/number of links/size checks, and then atomically migrated to an empty target; no recursive chown user-controllable tree. A new non-empty state has been retained; if an exception occurs, the original service and program entry will be restored.
- Studio is run as a normal user, with explicit external StateDirectory/LogsDirectory, and the program tree root is not writable. Voice default actions/toggle/duck, start without monitoring, clearly share ASR path, Mic3R startup preparation and audio/input permissions.

## Practical verification

| Check | Results and Scope |
| --- | --- |
| Studio complete non-browser return | `STUDIO_E2E=0 py -3.13 -I run_tests.py`: 1201 items, 268.296 seconds, OK, 75 skipped. The Windows AF_UNIX voice status thread has a known environment prompt and does not claim that the Windows native audio link is passed. |
| Local voice | 155 items, OK, 18 skipped; another 12 targeted checks passed, including WSL actual flock and late ASR cancellation. |
| UpdaterLinux | 18 items passed the independent quality review, including real UID65534 authentication/log writing, symbolic link and migration race rejection. |
| Mirror side | 128 items passed, 49.590 seconds, including incorrect hash/unknown path, complete component input, shared signature bootstrap and failure will not be recorded as success. |
| Original ARM updater/QEMU | 10 checks are all true: signature first installation, dry-run, wrong hash/manifest signature rejection, 27 → 28 switch, manual rollback, automatic rollback on health failure, kill engine restart recovery after persistent switch, service scope. No motion commands are sent to the actual robotd. |
| The final real Edge | e382f07 actual Studio/controller, one item passed in 17.394 seconds; 1440/390/320 layout, no release, download pending, verification, installation, refresh task, rollback, upload, bad package and extra root fields rejected, console error is empty. The engine/device pre-inspection is a clear test stand-in; the original engine affairs are actually tested, and the stand-in is not called a real machine upgrade. |
| Independent specification review | 503b7cf passed: 9 controller + 4 voice check, R3 mutex P2 is closed. |
| Independent quality review | e382f074 passed: external status/log, old status no follow migration problem has been closed, no remaining P1/P2. |
| Mirror actual ARM Python | Python3.13.5/Vosk in the read-only image successfully loaded the Chinese model, and the silent recognition was empty; ARM Python started the Studio with non-writable source code via QEMU with UID65534, healthz was successful, and the external status/log was writable. Robot endpoints are all closed. |

A complete run with the old browser use case had 1200 items, 3 failures, and 5 skips. It has been compared with the 18cd3 baseline, and is positioned as a test race condition in which the battery value has been locked by the filter before Edge is started, and the servo is turned off earlier than the asynchronous accounting is completed; 1b7416e only fixes the test synchronization, without changing the product or weakening the original assertion. The original three failed re-runs passed in 35.020 seconds, and then the above-mentioned 1201 non-browser items were fully returned and passed; the entire old browser suite was not run again.

Report located at`artifacts/software-updates-20261027`: studio-unit-regression.log, image-tests.log, engine-acceptance.log, browser-final/browser.json and screenshots, image-verification.json, native-voice-check.json, unprivileged-startup.json, build-image.log, verify-image.log and delivery.json.

## Image construction and read-only acceptance

Use the verified base map and runtime payload without changing the gait model:

- Basemap SHA256:`652dd54e70f49fd3633058d5ed9bbb2f63b435648da2346dfbfa60fcaa4c5bcc`.
- payload SHA256: `370f64af5c690eeebab429f4c59d9c5d00883b5cf1e7f0d0e2c18d4afe45998d`.
- robotd SHA256: `edf182edb7bf11aeeeedfdab98170ab2ec48a9ec18417f9b68c744b0a60c6d16`; source`0791fcd44f71c705dc8bb0fbcde405593b52d19b`.
- Original updated SHA256:`d5f9086bae5c2ec10ba75fc2d41c27578236a12d9a6364bffa8d9315fda97fa6`.
- Vosk small-cn0.22 ZIP SHA256: `3af8b0e7e0f835ae9d414ce5df580237a3cfb08d586c9fbbb0f7ff29ad5b14ba`; 11 sets of ARM64/cp313 wheels, 304 resource files, 80,414,834 bytes. Model Apache-2.0, dependent license reserved.

Freeze the Git archive to build the signature package, and the existing WSL mirror script calls the same shared bootstrap. Independently decompress and deliver xz, SHA/xz/partition/e2fsck read-only check passes, then ro, noload mount acceptance and uninstall:

- Original runtime/model 39-item hash, 9 model references are consistent; 15 servos remain uncalibrated, and IMU commissioning is correct by default.
- The item-by-item hashes of software350 running files are consistent, the current relative link and root are not writable; the source e382f07 and the package hash are consistent.
- The independent upgrader/public key/configuration, automatic application shutdown, stable service, State/Logs permissions and 90 coverage are correct, and the sudoers syntax is passed.
- The hashes of 304 voice resource files are consistent, Mic3R prepares and clears the ASR path, actions/toggle/duck defaults to the same, and the actual ARM model is loaded successfully.
- No personal Wi-Fi, SSH host/developer key, machine ID, web user data, AI Key or issuance private key. The camera is still a test source.

The distribution private key is only in the private directory of the build machine, and Git/image/delivery package only contains the public key. Copy the product to the Windows directory and recheck the size/hash. Subsequently, the source code has been pushed and the image/software attachment has been released according to the user's instructions; see the public status and anonymous download verification.[Release record](2026-10-27-web-updates-publication.md).

## Pending physical verification

Duck shutdown, not performing the first boot of the old card/actual web page upgrade/rollback, physical power-off recovery, real-person acoustics or complete first start-up of the new card. The original password was successfully confirmed by the user; this image combination still needs to be verified on the computer. QEMU kill/start recovery does not replace actual power supply interruption acceptance.

The problem of music tracking and head and body movement still needs to be fixed, and the free AI vocal dialogue is not connected. This version will not count them as completed. See the usage steps[Software Updates and Voice](../../software-update-and-voice-guide-20261027.md).
