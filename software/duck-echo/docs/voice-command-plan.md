# R3 Local Voice Actions (Design Note)

Independent background voice-command integration deployed over SSH without flashing or restarting `robotd` or `padd`.

## Architecture

- Uses offline Vosk ASR (`vosk-model-small-en-us-0.15`, ~40 MB) in a persistent background worker thread; zero audio uploaded to cloud services.
- Constrained grammar including `[unk]`, negations, and compound phrases keeps inference latency low on the Radxa CPU instead of running full-dictation decoding (6-7 s).
- Strict whitelist matches normalized utterances to sit/stand intents only (`sit`, `sit down`, `stand`, `stand up`, `get up`). Negations (`don't sit`), mixed intents (`sit down then stand up`), and low-confidence results are rejected; no fuzzy matching.
- Pending commands are cancelled on new recording, controller disconnect, or service exit; stale recognitions (> 6 s) are dropped, and capture caps at 10 s.
- Before sending any posture change, `duck-echo` queries `robot.policies` and `robot.busStatus`: repeating `sit` while sitting or `stand` while standing is a no-op; standing up from limp/unhomed uses `robot.init`, while standing from a healthy active sit uses `sit_toggle`.
- Sitting from active hold verifies homed state and torque confirmation, zeroes velocity, activates the hold policy via `robot.enable`, waits for readback, and requests `sit_toggle`. Any rejection stops safely without altering firmware, calibration, or safety limits.

## Module Layout

1. `voice_commands.py`: utterance parser, bounded JSON-RPC client, and idempotent posture state machine.
2. `speech_control.py`: Vosk recognizer wrapper (`EnglishRecognizer`), bounded queue, cancellation, and staleness checks.
3. `duck_echo.py`: R3/web toggle trigger, ALSA capture/playback, and socket server.
4. `install.py` / `install_speech.py`: isolated deployment to `/opt/duck-echo` and systemd unit management with backup/rollback.

## References

- https://alphacephei.com/vosk/models
- https://alphacephei.com/vosk/install
- https://github.com/alphacep/vosk-api/blob/master/python/example/test_simple.py
- Shared sit/stand policy contracts from `studio/pad_drive.py` and NDJSON RPC from `studio/rpc.py`.
