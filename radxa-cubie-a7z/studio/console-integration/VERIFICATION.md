# 2026-11-09 Access and installation verification

The prototype layout has been connected to the original Studio's Preact, HTTP/CSRF and single WebSocket, and the front end has been installed `20261109-console1`. The production page does not use the mock success status of the prototype.

## Verification scope

- Local real Studio backend, isolated simulation hardware: browser-verified explicit takeover, single mid-range preview/confirmation, servo details, two-step return; IMU static sampling, forward guidance and interrupted sampling; machine file saving.
- Browser dual joystick drag left in simulated RPC `vx=0.0375`, after letting go `vx=0`; Execute simulated global force unloading after verification.
- 10 items including Origin, routing/visibility, motion lease and recording ownership of HTTP/WS, and 8 items of PTT state machine passed. The result of desensitization is `artifacts/experience-verification.json`.
- 18 items of the first startup contract, 14 items of A7Z adaptation, and the original Studio model, settings, WiFi, Stepper, and recording life cycle related Node regression passed. 24 changes to JS syntax with required static imports passed.
- Installer 43 temporary file tests passed on native and master Python 3.13, covering atomic swaps, failure recovery, rollback retries, link rejections, Linux FD metadata compatibility.
- All 32 changes in the real machine manifest match the original file SHA; after installation, the complete web manifest is correct, and the content and modification time of the four original model resources are retained.
- Real machine browser verification overview, servo read-only entry, model/setting classification and not ready status; check 1440px and 390px, save the screenshot, there is no horizontal page overflow on the mobile phone; there is no JS error during the check.

## Release evidence

- Equipment:`cubie-XXXX`, `BOARD_IP:8000`.
- Method:`--apply --static-startup`; stage `motion / waiting_for_bus`, does not claim hardware or unloading confirmed.
- robotd PID `477`, Studio PID `444`, unchanged before and after release; the service has not been restarted.
- Binary SHA256:`1e46542006209b10a1e1d4d07bceb66bd492e6057138b7a4491dce47d9f940dc`.
- Calibration SHA256:`6d5d0677676ff185193a2aabd48d7d56efc588650ba41e6a97de2c89634c0ba0`.
- Transaction journal is `installed`, the front and rear guards are consistent; the three backend digests continue to match the README baseline.
- Backup:`/opt/microduck-studio/console-backups/20261109T024849766301Z-c5f27ff2b853/`.
- Front-end package SHA256:`60f1adfded3671169a21dc646053c34c8bf9a38a964a9ec3222e0d7dadd3c263`.
- Final installer SHA256:`dea2f36d7795593bf0c18d8776c145b599b3f3ccb1a4dacc8f9bbb0976c3d0c5`.

First published in staging. Linux Python does not support path chmod. `follow_symlinks=False`, the web page remains unchanged. Corrected to `O_NOFOLLOW` Update metadata through FD after opening, and retry successfully after the main control runs 43 tests. Failed transactions are retained and successful backups are not overwritten.

## Pending acceptance or activation

The user confirms that the servo is not connected and the actual object is not standing, walking or calibrated. The physical effects of servo/IMU readback, zero position/stance calibration, model execution and recording playback still require on-site acceptance after the hardware is connected.

The main control startup parameters are `--configd none`, `--tof none`, `--camera-socket none`. The controller/distribution network, ToF, and camera need to enable the corresponding board-side services; the joint tracking backend is not installed. Voice still requires corresponding service, configuration and microphone permissions. The page retains the real entrance and reasons for unavailability.

If you need to roll back, re-upload the same version of the installer, preview the above backup first, and then execute `--apply`. Only currently remains `motion / waiting_for_bus` used when `--static-startup`;Connect the hardware and enter `control` Then press the default strict access control to roll back. The actual production rollback has not yet been performed; the transaction rollback has been completed in the master temporary directory.
