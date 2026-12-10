# 2026.10.29 Software update: IMU and servo display status separately

This version updates existing cards through software packages without re-burning the image. Release page:
[2026.10.29 software update](https://github.com/fanhao375/microduck-replica/releases/tag/microduck-software-v2026.10.29).

## What was fixed

While the main program is waiting for the IMU, it will continue to report the received servo return packet. Web pages can be displayed simultaneously
"Servo 15/15 online" and "Waiting for IMU data" can also be distinguished by ID as "responding, not responding, unknown".
The original position value, voltage and temperature are subject to the actual return packet; the old data will return to unknown after expiration.

Startup checks in both sport mode and factory calibration mode support independent device diagnostics.
IMU, calibration, force relief confirmation, and motion access conditions continue to be in effect; diagnostic readings are used to indicate device status.
When the IMU is missing, the "servo is not powered on" is no longer uniformly guessed.

## There is a webpage "Software Update" entrance

1. Open the original duck control website, log in, and enter **Settings → Software Update**.
2. point **Check for updates → Download updates**; When unable to connect to the Internet, download the release page on the computer.
   `2026.10.29.software-update.tar`, upload the complete offline package on the same page.
3. Complete preparation check by page: stop policy, turn off voice and music, end recording, playback, servo and
   Calibration session, maintain power. The first stage of the old upgrader still uses the original preparation conditions.
4. point **Update now**, wait for the web page to reconnect, check the web page version `2026.10.29`.
5. To enable complete independent diagnostics, find on the same page **Main program update**. Support the duck and confirm the unloading force,
   Install the main program after clear confirmation on the page and wait for the actual running identity verification.
6. Refresh the overview and servo pages. The new moderator program identification ends with **`.46`**, the interface API is **41**.

The web page layer and main program are updated in two times. The webpage displays a new version number, which only means that the webpage layer has been updated; the main program also
After the update is completed, the new independent device return package will be provided. Installed `.46` The device does not need to reinstall the main program.

The native main programs that can be automatically upgraded include those that have been verified by this project `.44`, `.45` Build. Unknown customization
The binary and startup methods continue to require verification by the maintainer, and the page retains the specific reasons for rejection. If the old version is in the IMU
Missing or unable to complete the preparation check in the first calibration state, please keep the on-site log and let the maintainer handle it;
Don't force yourself to stand just to pass an upgrade check.

The original Wi-Fi, pairing, actions, models, API Keys, parameters and calibrations will continue to be retained.
The IMU source and installation direction are still configured according to the actual hardware; after changing the motherboard, IMU or installation method, you should recheck
Calibrate the local machine, especially do not directly regard the direction and zero position of the original duck as the calibration result of another duck.

## There is no update entry for the old card

Using the same publishing page `microduck-bootstrap-20261029.tar.gz` and the corresponding verification file, press
`bootstrap-README.txt` Install a compatible upgrade portal, and then use the above web process.
The boot package continues to use the original release public key, and resource, signature and compatibility checks are performed as usual.

## Actual verification scope

This time, the selected I²C IMU has been left without data on a Radxa ZERO 3, and the confirmation web page is still displayed.
Fifteen servos are online, and the original position, voltage and temperature of each servo are obtained; the main program keeps waiting and the servos unload force.
Standing, walking and the movement effects of different IMU objects are not within the acceptance scope of this display repair.

See software check and actual machine records[Fix validation](superpowers/verification/2026-10-29-startup-device-status.md).
