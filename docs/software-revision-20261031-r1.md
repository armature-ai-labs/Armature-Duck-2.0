# Mouth 34/Yaw 32 icon revision and group 14 QR code

The software version is **2026.10.3101**: Indicates the 01st revision on October 31, 2026. Using the three-segment number format supported by the original upgrader, devices that have installed 2026.10.31 can also discover the new version. It is a software package, not a new image; the original 31 packages are reserved for rollback.

[Software package and verification accessories](https://github.com/fanhao375/microduck-replica/releases/tag/microduck-software-v2026.10.3101)

## There is an update entry for the 27th version.

1. Press the page to prepare to check the stopping policy, voice, music and motion/servo/calibration session.
2. Open **Settings → Software Update → Check for Updates**, install **2026.10.3101**.
3. Wait for the webpage to reconnect, check the version, and then refresh the servo page: click on the mouth servo, it should be selected on the right **34 "mouth"**;Corresponding to yaw servo **32 "Head Yaw"**.

When unable to connect to the Internet, download the complete `2026.10.3101.software-update.tar` Upload to the software update page, do not unpack first. File size 9,287,680 bytes, SHA256:

```text
0502c452e7062aa29286f6a82c046ed4ceaaf8beecaa6d98958341a80c95ea77
```

## What was fixed?

The original 3D program assigns numbers according to the distance from the center of the servo housing to the origin of the joint axis, so the mouth and yaw are numbered incorrectly. The model now explicitly binds these two, and the click, highlight, and numbered leads use the same mapping. The actual joint numbers, directions, motion commands and servo data are not interchanged.

The model list will re-verify the HTTP cache and then select the corresponding IndexedDB record to avoid continuing to use the old correspondence that has been cached for one day after updating. Large grids continue to be cached and do not have to be re-downloaded each time.

The supporting robotd/padd is exactly the same as version 31. Components that have been actually verified by the page do not need to be reinstalled; equipment that has not been completed still needs to be stabilized and unloaded according to the original process, and the supporting updates must be clearly confirmed. You cannot just press the main program`.47`version or see a new button to determine that the supporting driver has been completed.

There is no software update entry, or still from`/home/radxa/studio-dev`The running compatible old card/development card requires the maintainer to check the layout, backup and do a first boot through SSH. Boot attachments cannot be uploaded to the web page; users of version 27 who already have an entrance should not repeat this step.

## Group QR code

README has been updated to provide user **Duck Replica Group 14** Original image, annotated **Valid until November 7, 2026**. QR code files are copied byte by byte without redrawing or compression, see[Original image](../assets/wechat-group-14.png). It belongs to repository data and is not put into the device running package.

## Verification scope

23 real CAD/Three and cache regression items, and 32 related Python regression items passed; the real browser has verified the correspondence between 32/34 lines, highlighting and annotation after mouse click. The original 27 ARM upgrader performed installation, rollback, bad signature/hash rejection, health failure and interrupt recovery checks from the original 27 and 31 packages respectively in the isolation directory. The use of recording fixtures for service operations does not equal physical deployment.

Source code frozen in`3952471a8394c8b720817d2160ffd95ce5a54456`;Then it is stated that the document update does not change the program in the package. The issuance public key follows version 27. There are no private songs, recordings, camera images or keys in the package; networks, models, calibrations, actions and personal music are saved outside the program version directory.

Please see the release attachment for the verification scope of accurate binary and inherited version 31.`runtime-provenance.json`. There is no software installed on the physical duck in this round, nor is there any reburning of the image.
