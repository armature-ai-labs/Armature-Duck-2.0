# How to get new features in the 27th version of the system

What is delivered this time is **2026.10.31 software update**, using the upgrade mechanism already available in the 20261027 image. Just update the software for the existing card, no need to re-burn it. The original 20261027 image and its download file remain unchanged.

[Software packages, checksums and first boot attachments](https://github.com/fanhao375/microduck-replica/releases/tag/microduck-software-v2026.10.31) · [Accurate source code and acceptance scope](https://github.com/fanhao375/microduck-replica/releases/download/microduck-software-v2026.10.31/runtime-provenance.json). The software package has been signed and accepted by the original version 27 upgrader; this version of the new controller driver still needs to be installed and accepted on the actual machine. The completion of the source code or release cannot be regarded as the device has been updated.

| Name | No matter what |
|---|---|
| 20261027 Mirror | New card installed in the entire system for the first time |
| 2026.10.31 software package | Update web pages, voice services and matching assistants |
| Supporting driver update | Install matching main program, handle program and service settings |

## The 27th version image has been used

1. Keep the motherboard connected to the Internet. Stop policy, voice monitoring, music, action recording and playback, servo and calibration sessions, and check the operations according to the preparation page.
2. Open the original control web page **Settings → Software Update**, check, download and install new software packages; when unable to connect to the Internet, upload the complete `2026.10.31.software-update.tar`.
3. Wait for the web page to automatically reconnect and check the software version. If the page prompts that the supporting driver has not been updated, follow the prompts in this area to stabilize, remove the force and confirm clearly to complete the second stage.
4. Wait until the actual driver check passes, and then use the handle to remap. The appearance of a new button on the web page does not mean that the supporting driver has been installed; the main program was originally `.47` Your device may still need to update the controller program.

Do not rerun the first boot for version 27 devices that already have an upgrade portal, and do not upload the bootstrap compressed package to the web page.

## Older card or manually developed card

If there is no software update entry, or the service is still from `/home/radxa/studio-dev` To run, the maintainer needs to do a compatibility check, backup and first boot via SSH. Guide the installation of upgrade services, public keys and voice resources; then use the same web page upgrade process.

Keep the current situation and specific reasons when not passing the preparation inspection, do not falsify the number of devices, stop status or unloading confirmation, and do not forcefully stand up to solve the upgrade problem. The initial boot is not a step that must be repeated for all version 27 users.

## Where are the new features?

### Gamepad button remapping/calibration

Entering the handle area **Remap/Calibrate**:

1. Connect the entity handle and put the duck in a stop state that allows learning according to the page requirements.
2. Start key learning. Click A on the web page, and then press the button on the physical controller that you want to use as A; the other buttons operate similarly.
3. Follow the prompts to complete the stroke of both ends of the rocker and return it to the center. You can set the direction and dead zone, and calibrate the analog or digital trigger.
4. Check the preview correspondence, name it and save it, release all the buttons and return the joystick to the center before restoring control. Then re-verify the emergency stop.

No handle movements and voice actions are performed during learning. After saving, the web page display, actual control and R3/Select voice button use the same mapping. It cannot be saved if the required items are not set; you can cancel retaining the old configuration or restore the default recognition of the device.

Configuration is saved as identifiable device. Some receivers present different connection methods as the same device and cannot guarantee that each upstream USB/Bluetooth method has an independent identity. Really different models of handles still need to be inspected one by one.

### The camera zooms in place

The camera card under the duck model displays the complete picture according to the actual horizontal and vertical proportions.**Zoom in**Expand the current card,**Restore**Restore the original size, the operation will not jump to another page or re-establish the video connection.

This only changes the display size and does not increase camera detail or correct exposure. The current camera source settings are retained; devices originally configured as test screens will not automatically become real cameras due to software updates. Hardware, wiring and actual drawings need to be confirmed separately.

### SSH Guidance and Music Playback

The SSH guide in settings explains the difference between web passwords and motherboard SSH passwords, and provides connection information that can be used by AI tools. The connection instructions do not contain clear text passwords.

The music player can add, play and delete the user's own music files, and the action control and playback are independent. User music, actions, networks, models, calibrations and API Keys are not replaced with the program version tree; the release package does not include the maintainer's personal audio or songs.

## Rollback and recovery

Software update failure and supporting driver update failure are two transactions, each showing the actual status. When an interruption occurs during the driver upgrade process, first follow the recovery process on the current page, and then force start without deleting the protection file.

Before returning to the old software that does not support mapping, you need to use the new assistant to completely restore the matching old controller program and service settings. You can't just roll back the web page and continue to let the old voice service read the new controller mapping; compatibility protection will reject this combination.

Web page upload package `2026.10.31.software-update.tar` Size is 9,287,680 bytes, SHA256 is `5f6a597abe27d9c4af8e137841c9dcab4b6c4b378f44c8f88f4c7b4f6ae09204`, continue to use version 27 issuance public key. Software source code is frozen in `26150eb61407d3498dc2e2c5d1f9dc3ea130acde`; Subsequent document submission will not change the program in the package.

165 items of Linux control and mapping, 13 items of voice mapping, 322 cross-language real socket status checks, and the installation/rollback/failure recovery check of the original version 27 ARM upgrader have passed. There are also real systemd users, groups, persistent directories, network permissions and old voice fallback protection checks; among them, the service principal, native file recovery and hardware input use test fixtures, which is not equivalent to running a complete driver upgrade transaction on the actual ARM. For the full range see [Linux verification record](superpowers/verification/2026-10-31-controller-linux.md).

For devices that have not been actually installed and read back for confirmation, it cannot be inferred that they already have new functions based on the software package version. Different models of handles, actual servo emergency stops, and first boot of old development cards still need to be individually inspected and accepted on the device.
