# Web page recording, playback and flexibility: implementation and stand-alone deployment acceptance

Date: 2026-10-25 (Tokyo time; device log is +08:00). The user authorizes "Let's start... Smart... Do it in the web version first", and then select the existing control URL of the duck.

## Results and scope of this round

Run code submission:`c18783c9a2b2e2635124c6c4d53007e3fefb3ba6`, fast forward and merge `studio-dev`. The original unsubmitted routes/voice records are retained, and the workspace is not reset or the voice source code is modified.

Added recording, pause/continue, end/name save, draft discard, select playback 1/3/5 times, pause/continue/stop, rename/delete to the existing remote control area. The smart style of the old servo page has been changed to normal `robot.head`/`robot.mouth` Intent output can be turned on individually or during recording; the generated target is recorded and playback is no longer randomly generated.

First version 60 seconds per segment/6,000 events/1 MiB, maximum 20 segments. Content is saved in Studio state `motion-recordings/`, retained after refresh and restart. Recordings only contain accepted web movements, head/body/mouth, and known sounds, not microphone audio, camera video, standing/squatting, setup, or model skills. There is a lack of reliable skills to complete the readback, so skills such as kicking, rolling, and picking up are refused before sending when recording; "stop sending commands" is not regarded as the physical skills have stopped.

Recording/smart/playback requires that the existing policy is ready, the status is fresh, there is no physical handle conflict, and it does not automatically stand up or enable. Independent token for each session, 100ms heartbeat, 500ms expiration; exiting the control area, background/out of focus, disconnection, takeover, controller connection, unloading and status changes will stop, and reconnection will not continue. Pause to clear consecutive targets; continue to restore the head/body/mouth posture, and wait for subsequent valid frames. Late goals are merged, and outdated campaigns are not focused on reissues. Model file content/configuration fingerprint mismatch rejects old records.

## Software Verification

Final pass **351 software checks**: 203 actions/original controller backend (44 + 159), 140 HTTP/original virtual controller/overview/sensor regression, 7 Node heartbeat tests, 1 new action browser end-to-end test. Problems in independent requirements and code reviews were reproduced and tested and fixed, and there were no pending findings in the final review.

in `software/studio` Run (Windows Python 3.13, runtime dependencies use existing `deps/`):

```powershell
py -3.13 -X utf8 -I -c "import sys;sys.path[:0]=['deps','.'];import unittest;unittest.main(module=None,argv=['x','tests.test_motion_studio','tests.test_pad'])"
node --test tests/motion_heartbeat.test.mjs
py -3.13 -X utf8 -I -c "import sys;sys.path[:0]=['deps','.'];import unittest;unittest.main(module=None,argv=['x','tests.test_http','tests.test_vpad_e2e','tests.test_overview_e2e','tests.test_sensors_ui','tests.test_sensors_http'])"
py -3.13 -X utf8 -I -c "import sys;sys.path[:0]=['deps','.'];import unittest;unittest.main(module=None,argv=['x','tests.test_motion_studio_e2e'])"
```

Browser test uses real Studio, fake robotd and Edge, through smart recording, pause/continue, name save, playback pause/continue/stop, 3 limited loops, name change, refresh retention, page cut stop and delete. Effective action frames actually sent: recording 30, normal playback 18, three-round playback 82, see the round `[1,2,3]`, console error `[]`. Replay will merge late consecutive frames, so every outdated sample is not required to be reissued. Desktop 1440px, mobile phone 390/320px screenshots have been manually checked; finally integrated into `studio-dev` Later passed 44 action tests.

Evidence in work area `artifacts/web-motion-20261025/`: `backend-final.log`, `regression.log`, `browser-final2/browser.json` and `browser-final2/shots/`. In the end, both 203 and 140 items were OK. An earlier round of the original pairing test encountered file occupation when Windows deleted the temporary log; its assertions were completed, and the single item passed 5 times in a row and finally the entire set passed. Keep the instructions and do not report the existing teardown resource competition into a new pairing fix.

## duck-0de6 deployment readback

The deployment target is selected by the user `http://duck-0de6:8000/#/pad`。%E5%85%88%E7%94%A8%E5%86%BB%E7%BB%93 Git Compare device files by bytes to confirm that dependency versions are consistent and the installation path does not have out-of-bounds or symbolic links., Python Can compile; read back immediately `motion/control`, `policy_enabled=false`, there is no servo session mark, so the program is switched.

Updated 12 files:

```text
studio/motion_store.py       studio/motion_studio.py
studio/pad.py                studio/pad_drive.py
web/app.js                  web/pad.js
web/pad.css                 web/sensors.js
web/sensors.css              web/motion-heartbeat.js
web/motion-studio.js         web/motion-studio.css
```

The matching resources of app/sensors/pad include the previous local inline camera and pairing recovery version to avoid incomplete dependencies caused by just replacing the entry file. No real camera enabled, no changes to network, model, main program, padd, bluetooth or voice service.

Stop and restart only `microduck-studio`, PID changed from 980 to 15333, currently active. Before and after deployment `robotd=1105`, `padd=1138`, `duck-echo=1110` The same monotonic startup time as each other, all three services are active, and voice is enabled. The 12 files installed all match the manifest SHA-256.

`/`, `/healthz`, `/pad.js` and three new static files all return HTTP 200; the JS/CSS byte hash of the service is consistent with the installation file, and the static resources `Cache-Control: no-cache`. The log shows that Studio is connected to the interface v40 main program normally, and there is no startup exception this time. The original 11 user data files are consistent byte by byte with the backup when the service was stopped.

The device currently has web login protection and is not logged in. `/api/session` 401; no modification or authentication bypass to take action snapshot. The application's request to open the control page is queued, and the existing Edge is minimized, so it does not claim to have seen the entrance or completed the action test on the real login page. Refresh/login and smart trial issues have been issued to users;**The real action effect still needs to be confirmed by the user.**. No stand-up, walking, agility or playback instructions were actively sent to the real duck in this round.

Private backup:`/home/radxa/.microduck-backups/web-motion-20261025-e6610b5e21`, directory permissions 0700, including pre-update running files, user state, list and success receipt. local `artifacts/web-motion-20261025/device-before/full-runtime/` Save related programs before update,`deployment-manifest.json`, `deployment-result.json`, `device-verification.json` Save the complete verification results; not included in the public package.

Standalone switch script restores old files and restarts Studio when installation/service health check fails. Failure rollback was not triggered this time; the automatic rollback branch did not inject real device faults and cannot be called a verified universal OTA rollback. During manual recovery, first ensure that the duck is stopped and there is no servo session before stopping Studio; restore the original files according to the backup list, delete new files that did not exist before in the list, and only restart Studio and verify HTTP. The original state is retained; the user state in the backup is only used for damage recovery and does not overwrite subsequent newly saved recordings.

## Freeze delivery and follow-up

Local Delivery Directory: Workspace `artifacts/web-motion-20261025/release/`, contains the Studio source code archive generated by Git commit, version/hash list, and this acceptance copy. The package does not contain device state, personal passwords, SSH keys, home Wi-Fi, pairing or recording data; it is a traceable input for maintenance and subsequent component releases, and is not yet a web one-click upgrader.

No new image is created, updaterd is enabled, or published to the remote end. Existing images remain the original version. The next step is to complete the user action trial first, then organize voice and Studio into unified version components, and design universal installation/migration/rollback and new card/old system acceptance; controller/voice binding, save and playback are still follow-up requirements.

## Correction of status judgment after user screenshots

The user then provided a screenshot of the real web page, confirming that the "Action Recording and Playback" and "Agility" entrances have appeared; the button is gray, the stance is "Standing (Hold)", but it still prompts "The last model skill has no verifiable completion status, manual stop policy first". The log shows that the user has performed sit/stand and "stop (stand)".

Read-only readback found:`robot.policies.enabled=true`, `homed=true`, `sitting=false`, while `robot.busStatus.policy_enabled=false`, `mode=motion`, `phase=control`, `homed=true`. The main program source code makes it clear that the former comes from the startup configuration. `[policy] enabled`, not a running switch. first edition `policy_feed` Incorrectly requiring the configuration switch and the run switch to be false at the same time, resulting in the failure to record the stop boundary after the real machine stops the policy. The original tester artificially set both switches to false at the same time, which did not cover the situation where the real machine's configuration remained true.

Correction commit:`db970dd470f7cc1586b1ce3a4ed6a2792b1f71ce`. Use fresh instead `bus.policy_enabled=false` Confirm the actual stop; after that, you still have to observe the running switch true, configuration permission, homed of both parties, and existing ready conditions. Successful RPC receipts do not independently unblock. The prompt after confirming the stop is changed to "Click "Start Walking" above and wait for a fresh readback to confirm "Ready to Go"." The skill barrier is not deleted or the status requirements for normal starting actions are relaxed.

Two new backend regressions are added: when the configuration is continuously enabled, stop → re-enable → fresh and ready to resume recording/animation; only the configuration is disabled and the running switch is still on cannot replace the stop evidence. The test first reproduces the failure and then passes the modification; finally **205 actions/original handle backend passed**, the independent review also reran with 205 passes and no pending findings. The browser additionally goes through "Model Skills → Stop and Stand → Gray and prompts Start Walking → Start Walking → Button Resume", and then perform the complete recording playback/save/page switching process; 1 browser test passed,`skill_gate_recovered=true`, console error `[]`, 1440/390/320px are all passed. The 140 other regressions and 7 Node tests in the first round were not rerun after this narrow revision, and they are not declared to be full retests of the new version.

Deployed db970dd via SSH, updates only `studio/motion_studio.py`, only restart Studio (15333→21540). The original robot, controller and voice processes are still 1105/1138/1110, and the startup time remains the same; the four services are active and voice is enabled. The installation file SHA-256 is `966c16c1f833baef6d314af899a0ad166a9c0ef8bda0ea2f60b9a015dd4f676b`, HTTP and static resource inspection passed, and the original 12 user data files are maintained byte by byte.

This private backup is `/home/radxa/.microduck-backups/web-motion-20261025-8ac5417e9b`(0700). Device reads evidence in workspace `artifacts/web-motion-20261025/live-skill-gate-readback.json`, the browser evidence is in the same directory `skill-gate-browser/`; Single machine update list, success receipt, service/file readback and new frozen source code delivery in `artifacts/web-motion-20261025-skill-gate/`, the original first round record is retained.

The user has been told to refresh, click "Start Walking", wait for "Ready to Go" and then turn on "Smart". The web page entrance has been confirmed by the user's screenshot, and the corrected real head and mouth movement effects are still waiting for the user's reply; there is no active movement command issued by this round of script, no image update or universal online upgrade enabled.
