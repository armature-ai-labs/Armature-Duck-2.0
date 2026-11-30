# Even if you only connect to the IMU, you can also check the diagnosis on the web page.

Software 2026.10.30 adds independent bus IMU read-only diagnostics. Only connect IMU with ID 200, no
When the servo is connected, or only part of the servo is connected, the main program will still try to read the IMU while waiting for the complete device.
The web overview and IMU pages display the IMU and servo status respectively.

This is diagnostic information: the board is recognized, a sample is read, the installation direction is confirmed, and the movement of the whole machine is allowed. It is different.
conditions. The recognition result will not allow standing, walking, servo enable or calibration writing, nor will it be used as a calibrated
Use the whole machine attitude. When a device is missing, the main program continues to wait and displays the original startup reason.

## How to update existing equipment

Release page:[Software 2026.10.30](https://github.com/fanhao375/microduck-replica/releases/tag/microduck-software-v2026.10.30).

1. Original control webpage → **Settings → Software Update**, check, download and install as ready to check `2026.10.30`.
   When unable to connect to the Internet, download the complete version from the release page `2026.10.30.software-update.tar`, upload offline package.
2. After reconnecting to the web page and confirming the version, on the same page **Main program update** Medium, follow the prompts to support and unload force.
   Install the main program after explicit confirmation **`.47` / API 42**. Only the web page is updated and there is no new equipment observation data.
3. Disconnect power from hardware before replacing wiring. Connect the IMU according to the instructions of the selected motherboard and interface, confirm the power supply, and then turn on the computer.
4. Open **Overview** or **IMU** Page, view "Bus IMU read-only diagnostics". It is not necessary to activate a policy for this.

The upgrade retains the original network, pairing, model, action, API Key and personal calibration without reburning the card.
The main program update supports the verified items of this project `.44`, `.45`, `.46` Build, unknown binary and incomplete
The old upgrade transaction continues to be rejected based on specific reasons, and the protection record cannot be deleted by itself.

The readiness check from the original version is still valid. If you are currently only connected to the IMU, the old version cannot be upgraded due to incomplete equipment.
Ready state, first complete the upgrade on the complete device according to the process, or handle it by the maintainer according to the controlled process; do not
To force a stand through inspection, fake status, or bypass protection. For compatible old cards that do not have an upgrade portal, use
Release page `microduck-bootstrap-20261030.tar.gz`, the maintainer installs the entrance according to the instructions in the attachment.

## How to understand the displayed results

| Web page diagnosis | Meaning |
| --- | --- |
| Diagnostic sample identified/read | The current board response and corresponding information have been obtained, but it still does not mean that the whole machine is ready. |
| There is response, type or data to be confirmed | The board responded, but the identity, sample, status or continuity was not confirmed |
| No response | No valid response was received for this diagnosis. Check the power supply, wiring, baud rate and selected configuration. |
| Data expired/unknown | The evidence has expired, the connection has been interrupted, or the main program does not provide an independent diagnostic field |

The main program collection time and the web service reception time jointly determine whether the evidence is valid. After stopping the acquisition, read again
Caching will not make old data "just read" again. Unidentified individuals will not impersonate this project IMU.

Diagnostics follow the current actual configuration. When using a bus board, the bus source should be selected; if the I²C module is still selected,
The system will not secretly switch sources because ID 200 is connected to the bus. Default legacy protocols support known Feetech
The board is compatible with DXL2 layout; Qinmo uses its independent configuration and does not automatically interpret it according to another set of gyro ranges.
After changing the source, protocol, board or installation method, recheck the direction and calibration according to the actual hardware.

## Verification record

Native, web, signed upgrade and actual hardware verification scope, see[Release verification record](superpowers/verification/2026-10-30-independent-imu-software.md).
Automated serial port simulation and software testing cannot replace physical acceptance of different boards.
