# Sit down and stand up to enter web recording: acceptance and deployment

Date: 2026-10-25 (Tokyo time). The user pointed out that only recording sitting down/standing up was reported as "no valid actions", and then clearly replied "Yes, also record sitting down and standing up". This round of revisions to the original first version exclude the scope of sitting and standing, see[Design](../specs/2026-10-25-web-posture-recording-design.md)with[Plan](../plans/2026-10-25-web-posture-recording.md).

**Result: The original control URL has been updated, and the user confirmed that "it can be saved, and playback of sitting and standing is also normal."** This confirmation covers the webpage sitting and standing recording, saving and actual playback of this duck, and does not extend to the acceptance of all model skills or long-term movements.

## Freeze version and behavior

The installed running code is submitted as `aa825fcf7ad153f959ed793e9ed871cabbc24e29`. Composition includes 73c9a4f (backend/strict format/emulator), 396af04 (evidence loss and time boundaries), 75ce49d (web prompts and full browser flow), and aa825fc (retaining manual sit-stand takeover). It has been fast forwarded and merged into studio-dev, and the original untracked voice source code and UI notes are retained.

Now only recording "Sit down→Wait→Stand up→Wait" can also generate a draft and save it. It is supported by the remote control button and the crosshair on the web page. Sitting and standing are recorded as whitelist targets. `studio.posture {target: sit|stand}`, instead of directly saving a toggle. During playback, check the current posture first, and do not press again if it is the target; press the fresh policy stage and the continuous actual/target joint readback to confirm before continuing. The sitting flag will disappear when getting up starts, and it cannot be used alone to determine the completion of getting up.

New module `motion_posture.py` Detached from original session/timeline. Take the policy, sample time, joints/targets of the existing robot.state, and wait for three different new samples; the source evidence must be fresh and consistent with the bus/pose. The read-only measured maximum static target deviation for eight standing samples is about 0.1305–0.1318 rad, using a 0.18 rad tolerance and requiring both continuous stability and correct policy phases; this is not a guarantee of precise physical position. The upper limit of waiting is 15 seconds. Unknown receipts do not retry the switch. Late receipts and frames collected before the receipt cannot lift the new step barrier.

Missing/expired stage or joint information, posture changes outside the target, original protection, physical handle access, page cutting/background/out of focus, disconnection and heartbeat timeout will all cancel subsequent automatic output. Evidence recovery only unoccupies physical steps and does not renew canceled sessions. Ordinary pause/stop does not physically cancel the started sit-stand, and the page clearly prompts that the current sit-stand will still be completed; clearing continuous control, freezing/terminating subsequent steps, not automatically returning to HOME or unloading force, and the original channel will still be used for emergency stops. The known and consistent actual posture allows the user to explicitly and manually take over the opposite target, avoiding strict automatic playback checks that mistakenly block ordinary "stand up"; retries with unknown targets are still rejected.

Use v2 including sitting and standing records; the old v1 is still readable, and the original upper limit of 60 seconds/6,000 events/1 MiB/20 segments is maintained. The recording duration limit is also enforced during the waiting phase; playback waiting will extend the actual playback time. The recording that ends while sitting can be played once; multiple loops must record the standing posture at the end, otherwise it will be explicitly rejected and an implicit stand-up will not be added. Kicking, rolling, picking up, applying force/unloading force, strategic start and stop, model switching and audio and video recording are still outside the scope of this round.

## Software check

Fixed running code passed **389 checks**, independent review or integrated retest without double counting:

| Range | Final result | Evidence (workspace artifacts/web-posture-recording-20261025/) |
| --- | --- | --- |
| Sitting, standing, action and original controller backend | 241 items, 33.480 seconds, OK | backend-final2.log |
| HTTP, original virtual controller, overview and sensor return | 140 items, 330.657 seconds, OK | regression-final.log |
| Page Session/Heartbeat | 7 items, OK | This round of Node tool output |
| Real Studio + fake robotd + Edge whole process | 1 item, 64.262 seconds, OK | browser-final.log, browser-final/browser.json |

Independent requirements review reappeared and fixed: Wrong broadcast resume after missing step evidence, foreign sitting postures can still continue to move after standing up, waiting to bypass the 60-second upper limit. Independent quality review reproduced and fixed: Strict convergence check misblocked normal manual stand up/recovery. After the repair, the review passed, and another 82 quality review tests were passed; after being merged into studio-dev, another 82 tests were run, 7.189 seconds, OK.

The command is executed in the software/studio directory:

```powershell
py -3.13 -X utf8 -I -c "import sys;sys.path[:0]=['deps','.'];import unittest;unittest.main(module=None,argv=['x','tests.test_motion_posture','tests.test_motion_studio','tests.test_pad'])"
py -3.13 -X utf8 -I -c "import sys;sys.path[:0]=['deps','.'];import unittest;unittest.main(module=None,argv=['x','tests.test_http','tests.test_vpad_e2e','tests.test_overview_e2e','tests.test_sensors_ui','tests.test_sensors_http'])"
node --test tests/motion_heartbeat.test.mjs
py -3.13 -X utf8 -I -c "import sys;sys.path[:0]=['deps','.'];import unittest;unittest.main(module=None,argv=['x','tests.test_motion_studio_e2e'])"
```

The browser actually sent sit-stand requests to fake robotd: 2 times for recording, 2 times for single playback, and 6 times for three-round playback; only 1 time for stopping immediately after sitting down, 1 time for page switching, and no subsequent standing up. Saved JSON is v2, target order is sit, stand; console error `[]`, desktop 1440px, mobile phone 390/320px layout and screenshots passed. It has smart, save/rename/refresh/delete and playback pause/resume check retention.

Test earlier to reproduce the original "sit down to end recording" before implementing it. The long browser test once triggered normal background cancellation due to Windows hiding the headless tag; diagnosis confirmed hidden, activity=false and stop requests, and then used focus simulation to keep the test page active in the test without changing the product background/defocus protection. Another 241-item run of the original pairing test encountered WinError 145 when clearing the temporary log directory; this single item passed five consecutive times and finally the entire set, without modifying the irrelevant pairing code. Keep old logs and do not claim to have solved the original test resource competition.

## Device switching and user confirmation

The user first clearly replies "Stopped, keep standing". The installation script reconfirms motion/control, real-time policy_enabled=false, and no servo session before switching Studio. After freezing Git bytes and checking dependency versions, only seven files were updated:

```text
studio/motion_posture.py    studio/motion_store.py
studio/motion_studio.py    studio/pad.py
studio/pad_drive.py        web/motion-studio.js
web/motion-studio.css
```

Restarting only microduck-studio, PID changes from 21540 to 29493. The PIDs and monotonic startup times of robotd=1105, padd=1138, and duck-echo=1110 are consistent; the four services are active and voice is enabled. Seven installation files are consistent with the manifest hash, and the original 12 user data files are consistent byte-for-byte with the backup taken when the web service was stopped. The root page, healthz, pad.js and action resources all return 200. The actual service JS/CSS hash is consistent with the installation file, and the static resources are no-cache.

Private backup is `/home/radxa/.microduck-backups/web-motion-20261025-aea50f88a1`(0700), including old running files and user-state. workspace `artifacts/web-posture-recording-20261025/deployment/` Save the pre-update program, list, switching results and readback; read-only real joint samples in `actual-posture-samples.json`, not included in universal delivery. Existing login protection is maintained, and action snapshots without login do not bypass authentication. The automatic test does not actively issue sit, stand or walk commands to real ducks.

After installation, the user presses "Start walking → Start recording → Sit down → Wait for confirmation → Stand up → Wait for confirmation → End → Name and save → Play back once" to try it out, reply **"It can be saved, and the playback is normal even when sitting or standing."**, recorded as the real machine passed this time.

## Subsequent delivery and fallback boundaries

Freeze the source code archive, version/hash list, and acceptance copy and save them in the workspace `artifacts/web-posture-recording-20261025/release/`. Does not include personal passwords, SSH keys, home Wi-Fi, pairing, or state. This round does not include rebuilding the image, enabling updaterd, or publicly releasing it; subsequent unified packages/mirrors must use the same frozen source before acceptance.

When the stand-alone switch fails, the script restores the old running file and only restarts Studio; this time it is successful and no real machine failure injection is performed. Before manual rollback, stop the policy, confirm that there is no servo session, stop Studio, restore the old files according to the backup list, delete only the new modules marked as non-existing in the list, and then start and check the web page. Later saved actions are retained and do not directly overwrite the old state. Falling back to v1-only code will skip v2 and cannot be deleted or repaired as a bad file; restoring the new code will allow you to continue reading.
