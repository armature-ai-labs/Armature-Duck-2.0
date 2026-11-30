# Local Music Tracking Restoration Project

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development. Perform the tasks in the following order, running each failure regression first, then implementing and reviewing it.

**Goal:** Fixed the problem that the beat could not stably drive the head/body under real microphone music, clearly waited for the beat and the actual movement state, and verified the takeover boundary of the physical handle.

**Architecture:** Preserve single-channel microphone, existing robot.head/robot.pose interface and motion policy. The acquisition request period is 20ms; the beat uses a limited volume envelope and periodic evidence advanced by samples, and does not generate actions for unstable inputs. The web page continues to retain the original protection for recording/playback. Music control only allows idle controllers when there is sufficient evidence, and general protection is not deleted.

**Tech Stack:** Python standard library, ALSA arecord, Studio Python/Preact, existing Unix RPC and bypass handle data.

## Evidence obtained

2026-10-26 The user performs two sets of 8-second collections that only save values while playing music: the default period is 6000 frames/125ms; request `--period-time=20000 --buffer-time=80000` The last actual period is 960 frames/20ms, all ended normally. There are 0 stable snapshots of the old detector of small-period real music; the volume envelope of the same segment has repeatability at about 0.6s delay, and the drum beat cannot be located solely by the 1.65 times increase in adjacent frames. The evidence is in the root workspace artifacts/music-local-fix-20261026/capture-ab.json, and PCM has not been installed.

## Task 1: Collect timeline and real music beat

Files: `software/duck-echo/continuous_audio.py`, `music_feel.py`, `test_music_feel.py`, `test_alsa_linux.py`; If you need additional testing, you can add the same directory `test_music_timing.py`.

- [ ] Add first-failure regression: the same fixed PCM, 20ms uniform input and 125ms batch input should obtain similar BPM and valid last_beat that is not in the future; the input block boundary must not change the energy timeline.
- [ ] Add numerical envelope regression of real music (take a small period of capture-ab); BPM must come from repeated evidence, not fixed 100/120. Original use cases such as strong drum beat 75/125, swing, sustained equal volume, mute/expiration, speed change, etc. are retained.
- [ ] Capture request 20ms period/80ms buffer; verify voice segmentation/prompt sound/cancel without fallback. Finite window period estimation remains unknown when no reliable beat is available, and releases the old beat after stopping the sound.
- [ ] Control test command:`python -X utf8 -m unittest test_music_feel test_music_timing test_continuous_audio`;Full set `python -X utf8 -m unittest discover -p 'test_*.py'`. Device Linux runs all tests before deploying.
- [ ] Submit the task code; do a quality review after independent specification review and fix important issues.

## Task 2: Action links and visible states

Files: `software/studio/studio/audio_interaction.py`, `motion_studio.py`, `pad.py`, `pad_drive.py`(only when necessary),`web/motion-studio.js`, `web/audio-interaction.js`, matching test.

- [ ] Track the real control rights and sending paths; confirm posture, BPM, action session and robot.pose readback, position first and then change.
- [ ] Display the waiting for stable beat as a clear state to avoid only displaying "beating to the music" without any action. Verify headers for status invalidation, mute and stop switches/pose inactive.
- [ ] The controller is only connected and separated from the active input; first check whether the native padd idle mode continues to write head/pose. Only allow music to run when it is confirmed that there is no contention and the bypass is fresh. The actual operation cancels the current music; the original rules of emergency stop and recording and playback are maintained. If there is no pattern evidence, identify the protocol gap and do not remove protection across the board based on connection status.
- [ ] Run affected Studio backend and Node tests. To update Studio only, you need to first check the device parking conditions and save the user status and process identity.
- [ ] Submit and undergo specification and quality review.

## Task 3: Computer use, review and recording

- [ ] Deploy voice components using fixed commits and hashes, run device Linux tests, save rollback backups, and restart only necessary services.
- [ ] Read back the actual ALSA period, beat freshness/BPM/confidence; if necessary, retest with the music the user is playing to avoid taking the fake microphone results as actual passes.
- [ ] Verify web page wait/movement/stop state and real head/body output; physical actions are confirmed by the user and do not require file existence to replace acceptance.
- [ ] Update the software function general ledger F24/F25 and verification records to record the modified code, deployed, real machine passed and missing content respectively.
