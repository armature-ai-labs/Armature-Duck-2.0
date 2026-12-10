# Controller remapping/calibration: Studio, speech and cross-language verification

This record corresponds to `feat/pad-remap-studio-20261030`, design baseline `6dc40ce`, supporting native submission `b5b91c4`. Local implementation and segwit only; no publishing, pushing, deploying to motherboards or access to physical ducks.

## Implementation scope

- Studio `PadMapping` Only call the limited-length/time-limited socket in the worker, the snapshot only reads the memory; the token is exclusive by page connection, and the status/diagnostic package does not expose the token. When starting to wait for the driver ACK, first close the local action gate. If the ACK is lost, it will be conservatively paused until the fresh status is confirmed. Five-second native leases take effect independently.
- Learn buttons, four-way cap axes, four joysticks, and analog/digital LT/RT with fresh raw cursor; supports end-travel, center, reverse, axis-by-axis dead zone, and conflict rejection. Press and hold before entering, input history loss, SYN_DROPPED, and device replacement have all returned.
- Allow clearing the memory draft of any character when editing a saved configuration, for swapping Select/Start or joystick axis;`skip` Still only available for optional roles, incomplete drafts are still prohibited from being saved, and the original persistence configuration remains unchanged until it is completely saved.
- The page displays native `mapped`／`preview`, saving is subject to driver persistence readback; includes skip, clear, re-record, cancel retention, restore to default, disconnect and reconnect and multi-page ownership. Page switching and background cancellation, background stop renewal, and refresh will not automatically restore the session.
- Web page actions, pairing, recording/playback, servo, IMU/calibration, software updates, and REST model writing/uploading and mapping are mutually exclusive. Model transaction locks and upload locks reversely prevent starting mapping; begin/servo.open in the same WebSocket package are mutually exclusive. Web page unloading retained.
- duck-echo listens according to the native target node and the same R3/Select original binding, and supports controllers without the default 318; it does not fall back to the default when R3 is omitted in the custom configuration. Pause and cancel monitoring/identification/pending actions/playback, configuration and device changes and re-baseline;`updates_allowed`, `motion_lease` Check again for pause.
- The runtime status is damaged, the process exits, or the file disappears after the new version status has been read, all of which will conservatively block the voice. Across UIDs `kill(pid,0)` Return EPERM for live process, voice deactivated without error; ESRCH still blocked. Independent installation and package bootstrap duck-echo service added `robot` Add-on group, installation/package manifest contains shared read module.
- in diagnostic package `mapping.device.unique` Reuse the original MAC desensitization rules.

## Verification entrance and evidence

Local evidence directory:`F:/chengshenzhilu/Robot/Microduck/artifacts/pad-remap-20261030/`. These are local test artifacts and do not commit the entire directory containing the browser profile/temporary state.

### Python and interfaces return

Studio working directory is `software/studio`:

```powershell
py -3.13 -X utf8 -I -c "import sys;sys.path[:0]=['deps','.'];import unittest;unittest.main(module=None,argv=['x','-q','tests.test_pad_mapping','tests.test_pad_mapping_integration','tests.test_pad','tests.test_http','tests.test_models_http'])"
```

final **All 300 items passed**(147.878 seconds), see output `studio-edit-swap-final.log`, the list includes input loss history, ACK loss, model HTTP two-way mutual exclusion, and input exchange required when editing existing configurations. Existing background audio-status for Windows `AF_UNIX` No warning, temporary socket/file ResourceWarning and unittest assertion failure are recorded separately; the real Unix socket and voice subprocess are verified separately on Linux.

Additional use of WSL Python 3.13 to run mapping/PadOps/models HTTP and two mutually exclusive WebSocket/servo, total **All 42 items passed**(`studio-edit-swap-linux.log`). New HTTP test appears briefly while waiting for policies `None` The predicate has been fixed and revalidated on Linux.

duck-echo full test: Windows Python 3.13 **Total 172 items, 153 passed, 19 platform/hardware tests skipped, 0 failed**; WSL Ubuntu 22.04 Python 3.10 for **All 172 items passed**(`voice-final-windows.log`, `voice-final-linux.log`). Linux includes a real ALSA surrogate child process and a read test with different UIDs; this test only calls setuid/setgid 65534 on the child process, reads temporary files, and does not change any accounts or real services.

Software updater full quantity **21 items in total, 17 passed, 4 platform tests were skipped, 0 failed**.`install.py` The runtime list and updater whitelist have been overwritten `duck-echo/pad_mapping.py`.`install_speech.py` There is not another source copy manifest, it reuses the independent installation directory and `install.py`.

### Real browser

`tests.test_pad_mapping_e2e` Enable isolation of fake robotd, real Studio/Authentication/WebSocket and headless Edge; only simulate native raw input bounds. eventually `edit-swap-final/browser.json` All scenarios passed (19.48 seconds), Runtime exceptions are zero:

- AB swap, repeat conflict no coverage, four-way cap, analog LT vs. digital RT, axis swap, direction calibration, and dead zone.
- native preview, save and readback, saved configuration after refresh, no automatic recovery, cancel retention, disconnect and reconnect, restore to default.
- The save button is disabled when clearing the saved required joystick axes. After completing the swap, save again. After re-entering, the native preview is updated according to the real axis after the swap.
- The second connection is readable but cannot modify/get the token; page switching is canceled, native cancel ACK is received in the background, and the UI converges after it becomes visible again.
- `robot.jsonl` None `robot.init/enable/do/head/mouth/move` Request. Studio original when connected `robot.pose {active:false}` Neutral cleaning reserved.
- 1440/390/320 pixels without horizontal overflow, a total of six screenshots of the main panel and footer, visually inspected. The desktop panel avoids the ceiling instrument belt; 320 pixels are displayed in line-by-axis configuration.

Set new at runtime `PAD_MAPPING_E2E_DIR`, do not reuse old browser state. A pre-release review of the real protocol found that the original test incorrectly `robot.policies.enabled` Change to false; it is actually the model loading switch in the configuration, not the running state. This modification and the corresponding error gate have been deleted, and the `policies.enabled=true` with the top layer `busStatus.policy_enabled=false` Leave as is. Windows fixture file replacement performs bounded retries of up to 500 ms on ephemeral NTFS share locks, still maintaining atomic replacement.

### Python × Rust production socket contracts

`tests/pad_mapping_native_contract.py` Start the native test-only synthetic evdev fixture in Linux and pass it to actual production `mapping.sock` handler uses Studio `MappingClient`／`PadMapping`. The input injection switch is not added to the production program. The final native binary source is `b5b91c4`:

```text
python3 software/studio/tests/pad_mapping_native_contract.py \
  --fixture /root/target-v167-autodetect-dxl2-board/debug/deps/padd-1ee51bf31d9dcfb2 \
  --dir /tmp/<New quarantine directory>
```

`cross-language-edit-swap.json` All ten categories of results passed: ownership, duplicate conflicts, AB/all cap directions/reverse dead zone of axis change/analog trigger in two release directions/preview save, duck-echo read of real runtime, disk reread and disconnect and reconnect, cancel reservation, digital trigger, saved Select/Start and dual-axis swap, restore default, five-second lease. Corresponding fixture log in WSL `/tmp/pad-remap-cross-studio-edit-swap/native.log`.

Native Rust single tests, ARM64 builds, and QEMU version/help are documented by the native branch; this branch reports a final 112 passed Rust tests. This Studio test directly runs its final production socket handler and does not use two separate mocks as contract verification.

## Independent review and restrictions

Modern state file missing fallback, REST model entry mutex, begin ACK missing, and cross-UID EPERM issues discovered in independent spec/quality reviews have been redtested, fixed, and returned. The final independent review gave respectively:**Specification compliance passed, quality/safety passed; new code range Critical 0, Important 0, Minor 0**.

The first round of independent re-inspection includes 39 items of mapping/PadOps/model HTTP, two items of Linux Python 3.13 WebSocket/servo, 12 items of Linux voice mapping (including real different UIDs), Rust production socket × Python nine-category contract, and one item of complete real browser. The original model's select bypass replication has returned 409 and the handler has not been executed; the native and Studio doors that have lost the begin response and reproduced remain blocked. Independent browser products are in `C:/Users/12440/AppData/Local/Temp/pad-mapping-e2e-gw4miziq`, independent contract fixture in WSL `/tmp/pad-remap-independent-contract-1793364239399`.

Draft of required roles to follow `clear`/ The independent incremental review of exchange minor repairs also passed, with Critical/Important/Minor all being 0. The independent 22 items of unit/PadOps, ten types of real Rust socket contracts and the complete browser (19.244 seconds) all passed; additional confirmations of non-owner clear, required skip and incomplete save were all rejected, native did not write save, and the output was still blocked. This delta was also included in the final 300 full and Linux 42 regressions.

Independent incremental product: WSL `/tmp/pad-remap-clear-review-1793365335413`; browser `C:/Users/12440/AppData/Local/Temp/pad-mapping-e2e-plcff9dj`.

### Pre-release real wire fixes

No evidence of previously passed learning/mapping test `policies.enabled` An issue with runtime semantics where an incorrect overriding of browser fixtures that masked the true stop state was still being rejected. After the fix Studio starts gating reads of fresh, flat bus run fields:`phase=control`, `policy_enabled=false`, `home_recovery=false`, `torque_off_pending=false`, and confirm evidence of incapacitation of HOME/Torque of holding or limp. Configuration `policies.enabled=true` Learning is no longer blocked; unknown, old nested shapes, expired, and transitional states are still rejected, and native independent stopping proofs remain unchanged.

In addition to the original live recording, the regression also uses the actual Rust of the current robotd `Bus::report()`／`PoliciesResult`／`RobotState` Serialized output, saved as is in `software/studio/tests/fixtures/robotd-stopped-wire.json`, SHA256 `aa9036954c808aa251fb3f560a302340538235abf52dc9faf66e93eb6b95e5b3`, the source is shown in the same catalog description. Currently fixed Linux fixed point 46 passes, full browser without tampering with configuration switches passes in 19.926 seconds, evidence in `artifacts/software-features-20261030/mapping-wire-browser`. The independent review verified the Rust production serialization and export test source code, Linux integration/same package HTTP 9 items and the full browser (18.926 seconds) passed, and the limited repair Critical/Important/Minor were all 0; this does not mean that the accompanying upgrade bundle that has not yet been implemented has been accepted.

Physical acceptance is still required: controllers from different manufacturers, USB/Bluetooth modes, real evdev disconnection and SYN_DROPPED, controller firmware event combinations, real device neutral gate control and R3 microphone/audio. The browser background path is verified with the real page visibilitychange event handler and native receipt, but does not impersonate the freeze/kill page behavior of all mobile systems; the native five-second lease is also verified by the real Rust contract test. The supporting padd/Studio/duck-echo/systemd need to be updated together and will not be deployed this round.
