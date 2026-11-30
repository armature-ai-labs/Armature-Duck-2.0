# Network change fallback hot spots: source code candidates and real machine recovery records

Date: 2026-11-04 (Tokyo time). Source code baseline cc253f3, independent workspace branch fix/hotspot-recovery-20261104. The user confirmed that this machine burned the 20261027 image, and reported that hotspots did not appear automatically after changing locations, and requested subsequent repairs.

## Actual machine can confirm the facts

- The duck is duck-658d. Initially there are no SSH/web endpoints on the LAN; BLE broadcasts are visible, but GATT service reads and pairing are not connected. Microduck-658d is not visible on the computer or the user's mobile phone.
- The original system card is provided after the user shuts down the computer. It is confirmed that it is a DD-TEK USB card reader with a Linux card of about 29.12 GiB. It is first mounted as device read-only and ext4 ro, noload to avoid replaying the file system log.
- The firstboot/netcheck program and enablement link in the card are complete, Microduck-Hotspot is configured, and the saved old network is not on site. Historical kernel logs include AP started and client association records. The current software version tree is 2026.10.3101.
- The netcheck/NetworkManager service log when the failure occurred was not persisted, and the card cannot directly prove why there was no broadcast this time. The later constructed source code failure sequence cannot be considered as the local root cause has been identified.
- The user has explicit authorization to add a new on-site Wi-Fi configuration and the local SSH public key is already maintained. Only these two files are actually added; the original network configuration, robotd configuration and servo/IMU calibration are checked one by one and the hashes are consistent before and after writing. No reburning, no model change, no movement command issued. Credentials were read from the local saved network and were not printed in the conversation or public document.
- After the system card is normally uninstalled and the card reader is released, the user reinstalls and boots up; SSH has used the host public key read by the system card to verify the identity and connect to 192.168.0.104. The web page /healthz returns 200 and the suite_version is 2026.10.3101.
- Read-only return packet: imu_source=bus, board=imu_to_dxl, protocol=feetech, IMU ready, direction record verified; 15 servo feedbacks are all fresh, voltage is about 7.74 V, policy is turned off, and torque readback is turned off. This proves that it can be read at that time, but does not prove that the installation angle, zero position or movement effect is accurate.

## Source code candidate

1. In addition to the original 45-second disconnected rule, a 123-second fallback judgment for cross-connecting/disconnected retries is added for continuous offline events; the web page's active network change window and successful networking will reset the old timeout.
2. When there is a lack of hotspot connection in the NetworkManager memory, the existing keyfile will be explicitly loaded first, and the user's SSID/password will be retained; only if the file is missing, hotspot-only will be run to create it and load it explicitly.
3. Stop the startup after failure to create, load, connect identity readback or activation status readback, and back off for the original 60 seconds; do not equate the success of the command with the phone being able to see the hotspot.

## Verification scope

- The original 28-item netcheck baseline passed.
- The first batch of 8 regressions were added. 8 assertion failures did occur in the original program; after modification, all 36 items passed. Then I added an example of "Clear old connection timeout after the network card is unavailable during the hotspot period". First, it failed to reproduce, and then added a line to reset. Finally, all 37 items passed. Retain the original use cases of valid web connection window, network card not ready, existing hotspot client, scan failure and retry interval.
- Independent code review and review of the last line of correction found no important correctness or regression issues, 37 special tests passed, and git diff --check was clean.
- The complete image test failed for the first time on Windows due to lack of sh; after adding the existing Git Bash path to the test process, 136 items were rerun, which took 674.207 seconds, 1 failed, 3 errors, and 1 was skipped. Among them, file attribute records and residual reference checks reproduced the same errors/failures in two directed comparisons of the unmodified baseline; the other two errors were that the Windows process could not find openssl. These image assembly codes have not been changed, nor have they been changed to skip. After the last special test was added, the entire set was not re-run. The image cannot be claimed to have passed the full set of tests.

## Not yet completed

The source code candidate has not been installed on Duck, pushed for release, or created a new image. Actual network disconnection rollback, mobile phone visibility, recovery of new Wi-Fi password errors, and acceptance of new and old image migrations still need to be completed. The problem with the original image cannot be marked as resolved based on this set of unit tests alone.

Raw data and logs are saved in the workspace root artifacts/bus-duck-check-20261104; this directory contains maintenance private data and should not be added to Git as a whole or released as attachments.
