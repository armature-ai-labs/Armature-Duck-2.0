# R3 Chinese voice action (2026-10-25)

User chooses to hold down the controller key to speak, release to execute, and continue updating via SSH. Existing R3 repetition is retained: Explicit recognition is performed when sitting down or standing up, and repetition continues for the remaining utterances.

## Design

- Use Vosk small-cn-0.22 local Chinese model (official about 42 MB), do not upload recordings. The model resides in the background recognition thread and only processes a limited recording after R3 is released.
- Use a small vocabulary to retain unknown speech, negation and reference forms. A complete dictation takes 6–7 seconds on the board; a small word list takes about 0.26–0.51 seconds on the same board with 14 synthesized speech sounds.
- Whitelist only sit and stand and a few explicit synonyms. Complete sentences are matched accurately after removing blanks and punctuation; "Don't sit down", "Sit down and then stand up" and low-confidence results do not trigger actions and do not use fuzzy matching.
- Ordinary speech, clear "repeat" prefix and recordings where no password is recognized continue to be repeated. Cancel the old password that has not yet been executed when starting a new recording, disconnecting the handle, or exiting the service; the result of processing for more than 6 seconds shall not be executed. When the recording reaches the upper limit of 10 seconds, this session will be canceled and will not be executed automatically.
- Read robot.policies and robot.busStatus first for each execution. If you say sit down again when you are already sitting, the switch will not be sent; if you stand up again when you are already standing, no switch will be sent. Stand up and walk when soft robot.init; stand up and walk when sitting and the policy is normal sit_toggle.
- To sit down from the standing hold state, first check HOME and torque confirmation, then clear the speed, enable the policy through robot.enable, and request sit_toggle after waiting for readback. The main program will stop if it refuses any step; the firmware, motion configuration, calibration and safety gate will not be changed.
- Do not forcefully initialize or bypass the posture rules of the existing main program when sitting and unloading. Action receipts and target sitting and standing status are checked separately.
- Only modify /opt/duck-echo and its services; you can turn off the voice mode and return to pure repetition. Models and dependencies are installed in isolation, and the motion service does not restart.

## Documentation and Verification Sequence

1. `voice_commands.py`: Password parsing, limited JSON-RPC, sit and stand state actions; write negative sentences first, low confidence, idempotent sit and stand, and unknown state rejection tests.
2. `speech_control.py`: Vosk recognition, limited queue, cancellation and expiration; use real models and system synthesis to test speech verification recognition, and use unit tests to verify late results will not be executed.
3. `duck_echo.py`: Only mount the processor when voice is enabled; retain the original behavior when not enabled; cover ordinary statement rollback, timeout cancellation and disconnection cancellation.
4. Install scripts and services: Install two modules, isolate dependencies and model paths, increase the memory budget required for voice mode; update through the existing rollback mechanism.
5. Get on the computer after Linux testing, real model testing, and service configuration verification are completed. Check the CPU/memory, read-only action status and model loading; first observe and identify, then verify sitting down and standing up with the real R3 password, and double check that the original movement process has not been restarted.

## Source

- https://alphacephei.com/vosk/models
- https://alphacephei.com/vosk/install
- https://github.com/alphacep/vosk-api/blob/master/python/example/test_simple.py
- The stand up/sit down state logic of studio/pad_drive.py and the NDJSON RPC of studio/rpc.py in this project.

## Completed verification and deployment

- 45 software tests passed (Linux realistic simulation of ALSA subprocess, state machine, password, concurrent cancellation, installation rollback and offline dependency unpacking).
- Both the Windows real model and the board-end ARM64 real model verify forward/negative/reference/normal speech; all 14 synthesized voices on the board end receive the expected command or are rejected, and the peak memory is 144 MB.
- The board-side Python 3.13 does not have pip; use the ARM64/cp313 wheel officially distributed by PyPI, and unpack it offline to /opt/duck-echo/asr-deps, without changing the system Python package.
- The model is installed to /opt/duck-echo/models, the mode ECHO_VOICE_MODE=actions is turned on, the service is active, the voice worker thread is ready, and the resident memory is about 123 MB.
- Motion service robotd PID 1090, padd PID 1128 and their start time unchanged, control loop around 50 Hz.
- The initial action state is not HOME, torque is off, and sitting=false. Let's first say "stand up" and use the native robot.init; test sitting down after standing up normally.
- Review of actual robot.policies slots found[] Structural and input overflow cancellation issues have been reproduced with failed tests and then fixed.
- The user has clearly replied "Both standing up and sitting down were successful", and the acceptance of the human R3 voice and sitting movements is completed; this conclusion comes from user feedback.
- The SSH review timed out after acceptance. The bound wired network card scan did not find the SSH host, and no new log corresponding to this live action was obtained. Previous deployment and identification logs are retained, and network intermittent problems have not been eliminated; no voice control or movement behavior has been changed to troubleshoot the network.
