# Revert to hotspot recovery after network change

User expectations have been made clear: automatically open the hotspot when the old Wi-Fi is unavailable, configure the mobile phone to the new network from a fixed local address, and return to the hotspot if it fails. No visible hotspot appears on the 20261027 real machine duck-658d on 2026-11-04; both the computer and mobile phone confirm that it is not visible, the BLE broadcast is visible but the GATT/pairing is not connected. The log of this card has not yet been obtained, and a certain source code gap cannot be identified as the root cause of this card.

## This time range

Use the existing NetworkManager network configuration method, repair the recovery gap that can be reproduced independently, and retain the original network, servo, IMU and model configuration.

- The recovery timer cannot be delayed indefinitely when the old network is repeatedly retried between connecting/disconnected. The rollback decision is triggered after a continuous window of 123 seconds in which the network card is available and is not connected to the network; the actual call and hotspot startup take another time, and this is not a hard deadline for broadcast visibility. Timing boundaries are redefined for normal connections, network card unavailability and valid web page changing windows.
- When there is no hotspot connection in the memory, the existing hotspot configuration in the disk will be loaded first, and the hotspot password set by the user will be retained. The hotspot-only branch of the existing first-time initialization script is called only if the file is indeed missing.
- Explicitly notify NetworkManager to load the specified configuration after reconstruction; failure to create, load, or read back cannot continue to report hotspot success, and retry according to the existing 60-second backoff.
- `connection up` After the return is successful, the local connection status must be read back; it can only confirm the local status, which does not mean that the mobile phone can already detect the broadcast.
- The existing 45-second disconnected rule, web page active network change window, existing hotspot client protection, and IMU/servo-independent boundaries continue to take effect.

Do not infer Wi-Fi driver, power supply or radio frequency failure this time; do not automatically restart the motherboard, reload the wireless module or change the motion parameters. The local card is checked offline using read-only mounting, and repairs are not written to the card without on-site verification.

## Verification and Delivery

First run the existing 28 netcheck tests, then add failure cases for the real state sequence and configuration loading sequence to confirm that the original code failed, and then retest the complete image test after minimal corrections. The repair is first saved in a separate workspace, and the local pass is not written as a real machine repair or published image.

The actual machine acceptance requires saving the original network log after restoring the Internet, verifying the network behavior of leaving the old network, incorrect password, restarting and no servo/no IMU, and confirming on the mobile phone that the hotspot is visible and the web page can be opened.
