# IMU relabeling stance collection implementation plan

> **For agentic workers:** Use the item-by-item verification method of executing-plans to execute; after completion, request independent review according to requesting-code-review.

**Goal:** When redoing the initial IMU calibration, you can first enable the stance and stand firm, then stay still and lean forward.

**Architecture:** Reuse commissioning hold-home with existing sampling paths. Only stances that release valid redo sessions remain collected; mode switching is still strictly unloaded. Prevent holds from being interleaved with session switches using existing operation busy flags.

**Tech Stack:** Python unittest, Preact/htm, Node, existing local Edge browser tests.

- [x] Check the actual deployment code of the device and the baseline; 60 tests of the existing backend/assistant passed.
- [x] Write back-end regression tests first: re-label hold, stance acquisition/solution, invalid state rejection, unloading before verification, concurrent busy check; run and save expected failures.
- [x] Minimal modification `studio/imu.py`: Hold is allowed for valid sessions. The existing threshold is used for standing sampling. Unloading is required separately before verification. Standing operation and session switching are mutually exclusive.
- [x] Modify `web/imu.js`, at `tests/imu_bus_ui.mjs` Verify the actual button and acquisition status: enable, disable acquisition when climbing, enable acquisition when standing firm, disable verification when holding force, and retain the results after removing force.
- [x] Run relevant backend/assistant/IMU algorithm and actual browser tests, independently review and correct important issues.
- [x] Submit the repair, back up and deploy the two change files, verify that the web service reads the new code and the master control/calibration has not been changed; no action is automatically initiated.

Verification: Six sets of related unittests passed a total of 158 items (including real Edge page assertions),`git diff --check` and JavaScript syntax check passed. An independent review found no P1/P2 issues introduced by this change. The browser test proactively closes its own browser process to prevent child processes left behind after the Windows Edge launcher exits from affecting temporary directory recycling.

The actual installation package only contains `studio/imu.py` with `web/imu.js`; Fixed old file hash, backup before installation, rollback on failure. The installer requires that the model be shut down, the unloading force be confirmed, there is no ongoing recalibration session, and the service to be restarted is only Studio; after installation, check that the main control process, model, calibration, execution parameters, and assistant have not changed.

Installed to duck-658d on 2026-11-04. Studio health check HTTP 200, the imu.js hash returned by HTTP is the same as the candidate file; master PID 7510 unchanged, Studio new PID 8513. The main control file, configuration, calibration, execution parameters and assistant hash remain unchanged, and the device still confirms the unloading force. The backup is located at `/var/lib/microduck-imu-q4-bench-20261104/studio-stance-before-20261104-140519`. There is no remote trigger enable, data acquisition or write calibration; actual stance sampling is left to user operation.

## HOME original entry completion

The user’s actual measurement pointed out that the above modification only solves the problem of commissioning internal sampling, and the entrance to the sports mode HOME is still blocked by “unloading force first”. This time, we complete the HOME in-situ read-only collection: no action is sent, no mode is switched, static collection, leaning forward, and candidate calculation are performed. Finally, the user manually unloads the work and clicks verification to enter the original backup, verification, and recovery transactions. Keep the unloading check of the original root assistant.

- [x] The browser entrance using the actual sports mode HOME reappears with a gray button, a new backend and browser regression.
- [x] Check the HOME joint error, policy shutdown, and IMU freshness, and press t_ns to remove duplicates and collect the fuselage system gravity.
- [x] The connection generation of the board, old direction and main program during binding collection; check again before and after solving and before verification.
- [x] Manual unloading is required before verification writing, waiting for the main program to reconnect, retaining candidates and reusing the original verify / finish transaction.
- [x] 168 related tests passed, including delayed reconnection tests with present / hello / calib_valid_after; problems found by independent review have been corrected.
- [x] Update the live web page and verify services, files, and protected data.
- [x] Push to GitHub master branch (3725b46).

Read-only real machine data verification: before installation, duck-658d is closed for motion/HOME and policy, and the HOME joint error is about 3.71°. Handing this real readback to the candidate backend, we get `coarse_sampling.available=true`, `reason=null`, meets the threshold of direct acquisition of static.

The installation has been completed after the user manually unloaded the force. Studio PID updated from 8513 to 13613, master PID 7510 unchanged, health check HTTP 200, HTTP returned JavaScript consistent with test file summary. Python module summaries are also confirmed; views that only read-load installed modules can also read back the original collection capabilities. The main control, model, configuration, calibration and assistant remain unchanged, and there is no automatic enablement, data acquisition or calibration writing. Backup as `/var/lib/microduck-imu-q4-bench-20261104/studio-home-entry-before-20261104-143119`. After refreshing the page, the user can press HOME to stand firm → recalibrate the direction → stay still → lean forward; manual force removal is still required before final writing.
