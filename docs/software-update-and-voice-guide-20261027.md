# Software updates and local sit-stand voice

This delivery manages the web page, matching assistant and local voice as a set of signed software packages; the new image uses the same package. Local voice does not require an AI account or API Key. Build, deploy, and physical acceptance of this release scope to[Verification record](superpowers/verification/2026-10-27-web-updates.md)Subject.

## Issuance portal

The software version is`2026.10.27`, supporting image`20261027`: [Software packages and first boot accessories](https://github.com/fanhao375/microduck-replica/releases/tag/microduck-software-v2026.10.27) · [Mirroring and SHA256](https://github.com/fanhao375/microduck-replica/releases/tag/microduck-replica-image-20261027). The new image has the same version of software installed. It is normal to check for updates and it will show that it is the latest version.

## Already have ducks and new cards

Existing cards do not need to be reflashed for routine software updates. You need to install a compatible upgrade portal and resources for the first time, and then update from the web page. The new image pre-installation entrance, issuance public key, Chinese voice model and ARM64 dependency; the new card still needs to complete Wi-Fi network configuration, servo/IMU calibration and start-up inspection.

The installation package retains its own Wi-Fi, pairing, calibration, model selection, recording actions, and AI Key; the public image clears these personal information. The new image cannot directly overwrite the personal data of existing cards instead of upgrading.

## Web page update

Open the "Settings" of the original control address, and the "Software Update" at the top will display the package version and task results. First set and log in to the web page password.

1. Click "Check for Updates" to view new versions and instructions. There are currently no software packages in the release source, network failure, and already the latest version will be displayed separately; it is normal that the first version does not have a higher version.
2. Click "Download Updates". You can also download the same file on your computer when the Internet is disconnected`.software-update.tar`file, then click "Upload offline package".
3. Turn off voice monitoring, music, recording/playback and servo/calibration sessions, stop and stand according to the original process, turn off the motion policy, and ensure that the battery is sufficient. If the preparation is not satisfied, the download package will be retained, and the specific reasons will be displayed on the page.
4. The upgrade engine verifies the signature, file hash and installation requirements. After it is shown that it can be installed, click "Update Now". New web page actions and voice sit-stands are paused during updates, and stop and unload entrances are retained.
5. The web service will restart briefly, the page will automatically reconnect and read back the task results. Refreshing the web page will not cancel the background installation; do not continuously submit new tasks due to temporary disconnection.
6. Automatically restore the previous version when the new service check fails. You can also click "Return to the previous version" when an old version is available and use the existing version on your machine without re-downloading.

Online checking and downloading requires the duck to be able to access the publishing address; having traffic on the mobile phone does not mean that the duck can access the Internet. Software release and image release are identified separately, and image files will not be installed as web update packages. Only packages that have been verified by the built-in distribution public key can be installed. Ordinary compressed packages cannot be renamed and uploaded.

## Voice "Sit down/Stand up"

Follow the existing R3 operation: press the right rocker button once to turn it on, and after hearing the short prompt, say "sit down" or "stand up"; press R3 again to turn it off, and there will be a different prompt sound. Monitoring can also be turned on and off on the web page "Voice and Music Interaction". Once turned on, you can say multiple sentences continuously, and process each sentence after a pause.

This is local explicit password recognition: no cloud required, no recording uploaded; negative, mixed actions, or low-confidence passwords should not be executed. Complete normal calibration and preparation for standing firm first. If the current posture does not allow it, follow the original recovery process. The sit-stand command is not executed in the music mode. Exit the music mode first. Voice actions will be blocked during the update, and monitoring will be re-enabled in the original way after the update.

By default, duck calls are used to confirm actions, and ordinary speech is not automatically repeated. Free AI human voice dialogue has not yet been accessed; the "vocal answer + web page text" selected by the user needs to be retained separately, and the current text model configuration cannot be regarded as a completed microphone dialogue.

## The relationship between software packages and images

The daily upgrade package only contains web pages/backends, matching helpers and voice programs; fixed upgrade executors and model resources are outside the version directory. Changing the gait model, runtime, kernel or boot involves different installation conditions, and this version of the web update process cannot be applied. The physical effect of the music tracking still needs to be fixed according to the original record, and this version does not mark it as resolved.

The new image comes with the same signature package, resource verification list and version source; the old card upgrade and the new card installation use the same set of components. The current upgrader will not automatically install or switch versions in the background, but will be triggered by the user on the web page.

## Maintainer retention

The distribution private key is only in the private directory of the build machine, and the source code and image only contain the distribution public key. The private key should be kept separately; the public key cannot be used to sign new versions. The update package must be generated from frozen Git commits, retaining package hashes, source code commits, image hashes, rollback tests, and actual acceptance records. Personal SD cards under development cannot be used as public images.
