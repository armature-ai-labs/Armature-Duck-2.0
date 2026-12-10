# IMU remark session supports stance maintenance acquisition

The user has clearly requested direct repair, and no additional confirmation questions will be added to this process.

## Range

After the remark session enters commissioning, it is allowed to hold the existing hold-home stance, then stay still, lean forward and solve. Only the status of standing (holding, full servo enabled, HOME error not exceeding 5°), no policy/recovery/single joint movement is allowed; all existing sampling validity and stationary checks continue to be performed. The first calibration behavior remains unchanged, the rough calibration of the motion mode is not enabled, and the motion is not automatically enabled or initiated.

The session must be in commissioning or finish_failed, and the IMU source must be consistent with the session. Prevents repeated stance enablement, coarse sampling, and mode switching while hold-home is in progress; checks must persist across asynchronous preflights.

Entering, completing, or canceling a rebrand session still requires unloading, as these steps will restart the master. After maintaining the standing posture, the solution results are retained, and the page prompts to unload the force first and then verify or cancel. The background rejects the unloaded state again before verifying the RPC; it does not automatically unload the force.

## Modify boundaries

Only modify Studio's `studio/imu.py` with `web/imu.js`, add backend and real browser regression testing. The root assistant, main control, model, calibration file, and servo parameters will not be changed. Use the current device deployment code (consistent with the code after e6f0e44 normalization and line wrapping) as the baseline; verify the old file hash and running status before deployment, save the backup, and restore the file if the installation fails.

## Verification

The test first reproduces the hold and acquisition rejection under the redo session, and then verifies that standing acquisition is allowed, movement/source change/invalid session is rejected, force unloading is forced before verification, concurrent operations are excluded, and the front end retains the acquisition results after unloading. Independently reviewed after passing relevant existing tests and browser tests. The actual machine is only deployed and checked for loading status, without clicking to enable stance or start calibration.
# 11-04 Supplement: Sports mode HOME in-situ installation direction

The user pointed out that the previous version only processed the data collected after entering commissioning, and the "recalibration direction" entry of motion mode HOME still requires force unloading. This time, the real entrance is completed: keep the sports mode, keep HOME, do not restart, do not automatically unload force, and only read the current body system gravity, static and forward tilt. The model must be closed, the HOME joint error does not exceed 5°, and the IMU and state flow must be fresh; acquisitions are rejected during climb, policy takeover, and data freeze.

Use the body frame of the original rough solver and the old installation orientation saved in the main program. The candidate results are saved in the backend of the web page and will not be cleared after unloading. The user must have manually unloaded when they last clicked verification; the backend calls the existing assistant with backup to enter commissioning, retains this candidate and checks the source, board, old installation direction and process connection generation, and then verifies, saves and restores the running mode according to the original verify-imu and finish processes. Do not relax the unloading threshold of the root assistant, and do not send any actions at the data collection entrance.
