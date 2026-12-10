# Online software upgrade process for existing ducks

Date: 2026-10-27 (Tokyo time). Based on the discussion in the community about "adding incremental updates to images to avoid repeated burning", users first check the online upgrade process and then authorize the implementation. This article retains the initial plan; the local software, signature package and matching image have been completed on the same day. The actual results are shown in[Delivery Verification](superpowers/verification/2026-10-27-web-updates.md)and[Instructions for use](software-update-and-voice-guide-20261027.md). Subsequently, the source code has been pushed and the image/software package has been made public according to the user's instructions. See[Release record](superpowers/verification/2026-10-27-web-updates-publication.md);Duck is closed, not deployed or stuck. The "current/future" description below is a design-time state and does not cover delivery records.

## Recommended practices

adopt**Software upgrade packages released by components**: When the web page and voice are updated, only the corresponding software will be updated, and the model will be updated independently; the system image is used for the first installation of the new card and system recovery. The "incremental" version of the first version means not rewriting the entire card, but only downloading the changed components. A complete and reproducible version package is first used inside the component to avoid binary differences from generating patches for each old version. In the future, if download size does become a problem, content addressing or differential transmission will be added; the installation and rollback process does not rely on differential transmission.

The first batch only covers the Studio web page/backend, its matching assistant and duck-echo voice program; the speech recognition model resources can be reused according to hash, and there is no need to download it again every time. The assistant is processed with associated components that are restarted/replaced only when needed. Feetech robotd/padd, action model, and system base have their own update contracts, so they will not be mixed into web updates for now. The user interface can still be displayed as a "complete set of software versions", with each component version and dependencies maintained internally.

## The complete process seen by the user

| Steps | Pages and Actual Behavior |
| --- | --- |
| 1. View version | Set up a new "Software Update" to list the current complete version, component version, and latest update results; the version is determined by the actual running bytes and installation records, and cannot only display the existing general version.`0.1.0-dev`. |
| 2. Check for updates | Duck obtains a list of trusted versions from the maintainer's release address, showing new features/fixes, download size, supported hardware and systems, which services should be restarted, and rollback range. There are no updates, no access to the Internet, and version mismatches are explained separately. |
| 3. Download to local machine | Download to a separate temporary directory, you can try again; set limits according to declared size and disk margin, verify signature, package hash, unpacking list and compatibility. If the download fails, the current software will be retained and the installation success will not be displayed. |
| 4. Click "Update Now" | Check battery/power supply, disk, operation occupancy and latest robot status again before actual switching. The web page/voice package follows the proven precondition of "stop and stand still, policy is closed"; it cannot be determined by just returning the joystick to zero. The runtime/model package needs to confirm the installation status separately, and "restart robotd while standing" cannot be applied. If the preparation is not satisfied, the specific reason will be displayed and the current version will be maintained. |
| 5. Backup and switch | Lock a single update task, back up the data to be migrated and the previous version, and write persistent transaction records. The independent update service stops necessary services, switches to a complete new version, and then starts again; the backend of the web page being updated cannot also serve as the sole executor. |
| 6. Verify and restore the page | Verify the actual files/running identities, service interfaces, static resources and key configurations of the new version. When the webpage is briefly disconnected, it displays "Updating, waiting for reconnection"; after recovery, the real results are read according to the task ID, and success is announced without relying on the countdown of the old page. After passing, record the current version and keep the previous version. |
| 7. Automatic fallback on failure | Restore the previous version and compatible data snapshot when startup or check fails, and verify that the old version can run. After the network is disconnected, you can use the existing packages on the machine to fall back. Manual "rolling back to the previous version" also follows the same execution path; updates with irreversible data migration must be explained before release and provide a verifiable recovery plan. |

Daily default**The user clicks Update to install**. It does not automatically restart or switch software when a new version is detected; it does not copy the upstream default mandatory minimum version automatic application policy. There is no need to add new scheduled tasks in the first version.

## First access and subsequent updates

There is currently no update portal for Duck's web page. You need to install a compatible update service, trusted public key and web portal through SSH for the first time, and register the existing component baseline; this is a one-time boot and does not require reburning the card. The first boot itself must also be backed up and verified. Click to update the web page later.

The new baseline image is pre-installed with the same upgrader and version list. New image installation and old card upgrade use the same batch of signature component packages and installation rules, so that "newly burned card" and "old card upgrade" will eventually reach the same software version. The old image first identifies the machine model, runtime, installation path and actual file hash, and then uses the supported migration portal; unknown or modified statuses are clearly reported and are not blindly overwritten.

Online download requirements**The duck itself can access the publishing address**. The computer/mobile phone is only responsible for opening web pages and triggering tasks. When there is mobile phone traffic but the duck cannot access the Internet, the duck still cannot download it by itself. Keep "Upload downloaded update package from web page" as an offline entry in parallel, using exactly the same signature, compatibility check and installer; instead of the browser uploading any script and then executing it.

The release address uses GitHub Releases or an HTTPS file site accessible from the target network. Network conditions determine the downloading experience, but no matter where you download from, the signature is verified based on the built-in public key; you cannot turn off verification or jump to an unfamiliar address with user credentials just because a certain address cannot be connected.

## Update package and data boundaries

The publisher builds a version package, which includes: complete set and component versions, source code submission, target hardware/ARM64/system and Python requirements, component interface dependencies, file list and hash, compression/expansion size, required services, data migration/rollback instructions, health check and change instructions. Signed with the maintainer's private key, the duck only contains the public key. Configuration and execution verbs are controlled by the local updater whitelist; web pages cannot issue arbitrary shell commands or replace update sources.

User data is separated from the program version directory, and the upgrade cannot overwrite the user device with the configuration of the publisher machine:

- Keep the servo zero position, direction, limit, IMU calibration/installation direction and existing parameters.
- Keep Wi-Fi, controller pairing, device identity, SSH and web login settings.
- Preserves imported models, current model selections/keys, device profiles, saved actions, and voice preferences.
- Keep the saved AI connection and API Key. Data backup containing Key remains private and does not enter the release package, logs or diagnostics.

The program version directory uses a complete snapshot and atomic pointer switching; directories that are not downloaded or unpacked and not verified cannot be run. Persistent transaction steps before and after switching and verification, so that the update process exits abnormally/the device is restarted to identify whether to continue verification or rollback. Power outage recovery is an acceptance item and cannot be relied upon solely`os.replace`Or "there is a backup" claiming that it can be restored after a power outage.

## Local verification results and reuse judgment

| Existing assets | Facts checked | How to use |
| --- | --- | --- |
| Original updaterd source code | The local Rust updater includes manifest, signature verification, download, version directory/switching, health check, fallback, UNIX IPC and local sources; configured with component installation directory, service actions and custom command health check. | Give priority to using existing engines for compatibility verification, and then determine the scope of adaptation to avoid repeating complete update transactions. |
| Original deployment configuration | The default daemon directory is`/opt/robot/daemon`, the update source/signature belongs to the upstream, and periodic checking and mandatory automatic application are also configured. | The current Feetech runtime is different from the Studio directory, and the original configuration cannot be directly enabled. The fork stack requires its own component configuration, trusted publishing source and public key, and user click installation policy. |
| Current Studio | from`/home/radxa/studio-dev`Running, the web page has no online update route; the user status defaults to`/var/lib/microduck-studio`Or source code directory state. | Migrate to the program version directory that can be rolled back first, and the status remains outside the version; the existing URL/login is maintained. |
| duck-echo | Independent`/opt/duck-echo`Run, the installation script only restarts itself, there is a fixed running file list and installation rollback. | Independent component; identify dependencies/model resources and manage them separately, retaining user default settings. |
| Recent stand-alone SSH updates | Frozen commit, changed file hash, stop readback, private backup, failed recovery and post-deployment HTTP/hash/12 original user files/core process identity checks have been performed. | These are the actual acceptance basis of the updater, which does not mean that there is already a public general OTA. |
| Mirror script | Check the existing build file according to the payload list, and write the image/Studio source information; clean the personal configuration. | In the future, the same set of signed component version packages will be consumed, and the SD card under development will not be copied into a public image. |

The current machine updaterd was inactive/disabled in the previous inventory, and the service was not rechecked or enabled this round; the functions existing in the source code cannot be directly regarded as the installed capabilities of the current device. First, verify that the existing engine can manage Studio and duck-echo and their recovery in the fake root/temporary directory, and then compile the first boot package. If the device's old engine lacks necessary interfaces, explicitly upgrade the boot components to prevent web pages from bypassing signatures or executing arbitrary root scripts.

## Implementation sequence and acceptance

1. Consolidate the currently deployed Studio991bb50, Voice 2f24a6a and the actual dependency/runtime information as**First baseline package to be produced**; First check all running bytes and do not load the paused AI voice draft. Supplement the component version registration. This is not an announcement that it has been packaged and released.
2. Do local package installation, verification, rollback and logging with the same installer, giving priority to verifying existing updaterd adaptation. The fake root test covers wrong signature/wrong hardware/version span, unpacking out of bounds, insufficient space, configuration migration failure, concurrent installation, service failure, executor crash and power outage recovery.
3. Add a "Software Update" page and a minimally restricted agent after web login, and reuse login/Origin/CSRF; upload/check/download, installation, rollback, and status are each clearly defined, and check for updates and installation are not mixed into one step.
4. The current duck installs the boot package in one go; physical verification fails and falls back, user data is retained, web pages are reconnected, and services are restarted as needed. Specifically confirmed that the independent update service can still be restored when Studio fails.
5. The same batch of packages is installed into a new image; verify that the old card upgrade and the new card first installation have the same program hash, and the public image has no personal network/Key/recording data.
6. After the above is passed, it will be expanded to Feetech runtime and model update, and the main program shutdown attitude, model execution contract and rollback will be independently verified. Common OS/kernel/boot A/B upgrades are not a prerequisite for this round of daily software updates.

## Basis

- [Function and Upgrade General Ledger F21](software-features-and-upgrades.md)
- [Image building and existing distribution process](../software/image/README.md)
- [Upstream updater design](../../Microduck-kissqy/microduck-hd1910/firmware/docs/design/updater-design.md)
- [Actual updater deployment configuration](../../Microduck-kissqy/microduck-hd1910/firmware/deploy/updater.toml)
- [Latest stand-alone web page deployment record](superpowers/verification/2026-10-27-ai-provider-settings.md)

In the initial planning stage, only the process is formed and the equipment is not modified. Subsequent user authorization has been implemented locally: the signature private key is retained only on the build machine, and the public key is entered into the package/image; the boot input package is prepared, and the device service remains unchanged. The AI ​​voice "human voice reply + webpage text" preference is retained in the independent draft branch and will be continued in the future.
