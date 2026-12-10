# 20261104 test image and 2026.11.4 supporting software

This version integrates today's IMU calibration repair, distribution network hotspot recovery, and software functions after the 20261027 image into a new image. The card burning startup and motion effects of the new image still require on-site acceptance, so it is released as a beta version.

## What’s new and fixed today

| Project | This behavior | Verification scope |
| --- | --- | --- |
| Re-adopt the IMU installation direction in standing position | When the model is closed, the HOME station is stable, and the feedback is fresh, you can keep the standing posture still and lean forward; keep the candidate results after unloading the force, and then follow the prompts to verify and save. | Readback of web page, back-end test and real machine software installation; the real direction action of this round is pending acceptance |
| ID 200 true direction verification | The main program checks the upright residual and forward tilt direction, and saves them after passing them; incorrect directions, invalid postures, timeouts and cancellations are not saved. | Analog bus, interface and fault regression; new image burning test is pending acceptance |
| Calibration correction amount display | The web page displays the pitch, roll and total changes, indicating that the deviation of the static reference attitude will also be folded into the installation direction | Browser and backend regression |
| IMU data check | Check for valid quaternions, data freshness, repeat numbers, and count continuity; provide raw data diagnostics | Protocol, Simulation Bus and Regression Testing |
| Restore hotspot after changing Wi-Fi | Limit old network connection retries and explicitly load the hotspot configuration for recovery; it has nothing to do with whether the servos and IMU are complete | Distribution network automation; actual network replacement is still pending acceptance |

Standing posture acquisition will not automatically start the motion model. Before saving the new direction, still follow the page prompts to support and release the force; this step will retain the selected candidates.

## Compared with 20261027 complete image, the existing functions are completed

- Controller button remapping, joystick and trigger calibration and configuration saving.
- The camera card is enlarged and restored to its original position and displayed according to the actual screen ratio.
- SSH connection guide, explaining the difference between web page password and motherboard login password.
- Add, select, delete and play music files independently; action control and music playback are managed separately.
- Local voice sit down, stand up, action recording playback, and existing voice configuration entrance.
- Illustration, click and lead correction of mouth ID 34 and head yaw ID 32.
- Independent diagnosis of IMU and servo, Qinmo manual configuration adaptation, signature software update and rollback.

These belong to previous software updates. They are pre-installed in the new version of the complete image this time. They are not all re-developed today.

## Complete quaternion and small board firmware

The main program supports explicit selection of matching complete quaternion paths. The new image still uses the output format compatible with the old small board by default, and will not automatically flash the small board, nor will it assume that all boards are installed in the same direction just because the address is ID 200.

The 1.1 experimental firmware and PC-side burning test board tooling tried today belong to another delivery link. If the tooling shows that the programming readback is consistent, it only means that the Flash verification has passed, but it does not mean that the attitude, communication and movement have been accepted. 1.2 The compensation experiment is not used as the default firmware of this version.

Fixed installation orientation presets, personal models and personal calibrations not being put into the universal image. The fixed defaults are left to this discussion for later; it is not claimed that the problems of walking forwards and backwards, rolling or getting up after falling to the ground have been solved.

## How to use

New card download [20261104 test image](https://github.com/fanhao375/microduck-replica/releases/tag/microduck-replica-image-20261104), check SHA256 and then burn, and then set your own duck according to the first boot, network configuration, servo zero position and IMU direction process.

Users who already have available system cards can [2026.11.4 Supporting software released](https://github.com/fanhao375/microduck-replica/releases/tag/microduck-software-v2026.11.4) Download complete `.software-update.tar`, upload in "Settings → Software Update"; the driver will process it independently according to the page prompts, retaining the model, calibration and personal data. If you have installed the version 31 supporting driver before, please first follow the "Restore the old supporting driver" process on the page. For details, see [Native component update instructions](native-update-20261104.md). Beta versions may not appear in the default stable update list.

The supporting software package updates the IMU, main control and web page; this hotspot recovery patch is provided with the new image, and the uploaded software package cannot be regarded as the system distribution component of the old card that has been updated.

The factory image clears the maintainer's Wi-Fi, SSH identity, personal API Key, music, actions and calibration, and retains the original license and model description of each component. Source code, build input, attachment hash and test scope are provided with the release record; offline inspection does not equal card burn-in and real machine movement acceptance.

Completed build, automation, and GitHub attachments read back [Release acceptance record](release-acceptance-20261104.md).
