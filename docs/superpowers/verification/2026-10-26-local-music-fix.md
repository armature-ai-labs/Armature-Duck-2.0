# Local music interaction fixes and practical limitations

Date: 2026-10-26 (Tokyo time). Software corrections have been deployed for this round, but users still reported that they were waiting for the beat and their heads and bodies did not move with the music.**Not yet passed the real music movement acceptance**.

## Deployed

- Voice `2f24a6ae7b5a2b16d2b222eee507aa91b988c9fc`: 20ms ALSA period/80ms buffer, audio timeline advanced by samples, continuous envelope period judgment, short stream interruption and clock drift processing, and release of old beats under the background noise when the song is stopped.
- Studio `6ca5459c781663d3872cf3a2b4697ee21a05c892`: Waiting for beats and generating rhythm are displayed separately; R3/service shutdown will end the independent music session, and resuming monitoring will not revive the old session. Frontend/heartbeat and physical handle protections remain.
- Voice backup `/var/lib/duck-echo/upgrades/20261026-012132-2f24a6ae7b`, PID 42568 during deployment; subsequent radio control only restarted the voice service, and 42568 can no longer be regarded as the current PID. Web page backup `/home/radxa/.microduck-backups/web-audio-20261025-cefb03d009`, running PID43893.
- The user confirmed to stop before updating the web page, read back standing/homed, policy_enabled=false; no stop command was reissued. Update 5 Studio files; the hashes of 12 original user data files remain unchanged. robotd1099/padd1132 and startup time remain.
- 8 HTTP resources/health checks passed, the static resource hash is the same as the frozen file and no-cache; the real WebSocket snapshot requires login, and there is no login bypass.

## Software and Performance Check

- Windows Voice 150 items: 133 passed, 17 Linux items skipped; WSL and Duck all passed 150 items. The final version of the duck took 98.600 seconds.
- 257 items of Studio Python3.13 backend and 11 items of Node passed; 88 items of related backends passed independent review.
- The local Edge complete process passed, 88.561 seconds: Waiting is displayed first without fictitious movements, and then the rhythm is displayed; the fake robot records 22 frames of the head and 21 frames of the body; retains sit-stand recording/multiple playbacks and narrow screen inspection. This is not a real machine effect.
- Two-stage independent review fixes evidence of weak attack masking repeats, slow-tempo stop song timeout, and short-mode switching cumulative time offset. There are no known important software review items left.
- ARM offline numerical benchmark (7fb0b86 test subject): 8-second envelope processing is about 521.66ms CPU, the slowest frame is 30.05ms, and the average cache snapshot is about 0.019ms; this is not a complete set of ASR/music long-term temperature tests.

## Real collection and user results

- When the user is playing music next to him, two 8-second A/B acquisitions prove that the default period 6000 frames = 125ms; after requesting a small period, the actual 960 frames = 20ms. The old attack algorithm did not have stable results in small periodic song segments, while the new algorithm can obtain about 100BPM from the numerical envelope of this segment. Only values ​​are written to disk, no PCM or conversation recording is saved.
- After getting on the machine, the user reported that "he kept waiting for the beat without moving his head or body", and it was still treated as unrepaired. The first 45 seconds of motor observation occurs before the user starts the operation: monitoring/music are both false and the policy is turned off, so its actual playback is not covered and cannot be used for action acceptance.
- The subsequent real service readback for 6 seconds showed that 60/60 items were valid, about 65.2BPM, and the confidence level was 0.667–0.815; but when read again, it returned to unknown. The lock on actual music is still shaky, and single passages don't represent the general availability of real songs.
- Running the installed AudioClient using Studio's actual Python3.13 and radxa UID1000 reads successfully; the same MusicRhythm waits correctly when unknown. The problem cannot be attributed to controlling socket permissions or proven clock differences.

## Comparison of subsequent radio recordings with independent algorithms (not yet accepted)

- Actual ALSA `cget` Check: The right Mic3R is on, the remaining PGA inputs are off, the PGA Capture Switch is on, on, the gain is 60,60 (30dB), and the AGC is off. This is consistent with the current service collecting the right channel; it cannot be concluded that the external music enters the microphone clearly just because the configuration is normal.
- There is no reliable beat in two service status observations of about 62 seconds. The RMS after removing the right DC is approximately 207–414. The user's "Test Microphone" controls have not yet received confirmation of completion, so this data cannot be considered a confirmed test segment of speech or a specific song.
- Build aubio0.4.9 DSP core in private staging, the original source code SHA256 is`d48282ae4dab83b3dc94c16cf011bcb63835c1c02b515490e1883049c3d1f3da`; No system package installed or production algorithm changed. In the 12-second real acquisition comparison, tempo outputs predicted beats but the native confidence is always 0, and specflux only reports the onset once at startup. Predicted beat numbers should not be relied upon as proof of reliable beats.
- Short beep acoustic recovery: the RMS before/after the right beep is about 302/294, and the 700Hz and 1100Hz beep periods are about 28659/32049, and the frequency components correspond; the left channel is always 0. Confirm that the right channel can receive the output of the unit. The latter has clipped. Do not reuse this volume for testing. This result cannot replace playing music outside and talking at close range.
- This prompt test only temporarily stops the voice service to monopolize the sound card, and finally restores the original monitoring/music switch; the motion interface is not called. After recovery, the voices are PID53645, Studio43893, robotd1099, and padd1132. The actual running software is still Voice 2f24a6a/Studio6ca5459.
- Starts a numeric input observer with an automatic expiration of 300 seconds, saving only time, RMS, BPM, confidence and switches, not utterances or PCM. Still need to confirm the synchronization of playing music/speaking outside and continue to locate the differences between input and detection.

## Key discovery of body model capabilities

Perform short-term, small-scale, non-walking interface comparison when the current stance is stable, the policy is running, the torque is confirmed, the joint feedback is fresh, and the physical handle is disconnected; the model is not automatically HOME, enabled or replaced. After all detections are completed, head zero/pose inactive is sent and accepted.

- 6 seconds 1Hz head-body comparison: 300 requests accepted; the actual change range of head yaw is 0.08897rad, and the body joints are basically unchanged.
- 6 seconds slow static roll 0.04rad: There is actually no visible position change of the body; adding move to zero heartbeat does not improve it, ruling out this hypothesis.
- Synchronously subscribe to the real target: the body joint target changes only about 0.002–0.010rad, and the measured position basically does not move. Just because RPC accepted does not mean that the duck can already perform the action.
- Current actual model `Mjlab-VelStand-Rough-Backlash-MicroDuck`, SHA256 `1cbf8730eadd75a5704332c9f3c10f60bfa9412135b907831c9dbd731ce1795f`. Verification of training snapshots from the complete export contract from the device:`body_pose_tracking.weight=0.0`, `head_pose_tracking.weight=2.0`; There is no subsequent course entry for enabling body tracking rewards.
- Local ONNX offline counterfactual reasoning that exactly matches this SHA: roll changes from 0 to +.04, and the left and right hip_roll output only changes to +.000238/+.000453rad; the maximum leg output changes by about .00765rad. This is single step sensitivity, not physical rollout.
- The native fixed source code 4734cbb retains the body z/roll/pitch until observations 57–59. When the stand slot is empty, it is still sent to the walk model, and the body command will not be discarded. Mainly limited to the training objectives of the current model; friction/dead zones may be additional factors that have not been quantified individually.

Therefore, the assumption earlier in this round that "the existing model can be used to make body rhythms if the interface supports it" is not true. Reliable body tracking requires independent verification of a model with body tracking capabilities, which cannot be claimed to be solved by connecting to a large voice model, amplifying instructions, or deleting protections.

## Candidate Models and Control Boundaries

Local `firmware/policies/stand/policy.onnx` HD1910 recovery teacher (SHA256 `a481d9f211f31d9476ab1a319fe362a21ef0879d9fa59442a122845af598268c`) There is a body tracking training course, the hardware /home/sequence/dim matches the current model, and the offline body input response is obvious. However, its role is teacher_only, deployment_verified=false, and the README makes it clear that it should not be automatically placed in the zero-speed stand slot; the stand slot will affect all low-speed/stop postures. Only listed as simulation candidates,**Not enabled or replaced**.

Physical controller idle coexistence still requires native channel ownership/takeover protocol: the existing raw tap does not provide native head/body/IMU mode, and stop cleaning may compete with controller writes. Keep protection this round. The music session of the previous version 6ca5459 webpage will end when it leaves the foreground; the user then explicitly requested that the background continue, and the independent life cycle has been completed and deployed in 29b9400, see[Verification running in the background](2026-10-26-background-music.md). Sound detection and body model capabilities are still subject to separate acceptance based on the evidence on this page.

In the follow-up, the reliable beat/head and mouth performance of real music will be checked first; the body model will be simulated and accepted according to the user's choice. No Doubao/Jev, no image reburning or OTA released.

Numerical and Deployment Evidence: Root Workspace `artifacts/music-local-fix-20261026/`;Final voice Linux check in `artifacts/audio-interaction-20261025/linux-tests-2f24a6ae7b.json`.
