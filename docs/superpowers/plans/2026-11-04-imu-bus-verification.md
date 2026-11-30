# ID200 installation direction verification implementation plan

> **For agentic workers:** Execute item by item according to executing-plans. Native and Studio are independently implemented according to the frozen contract; review independently after completion.

**Goal:** ID200 Only after the true upright/forward leaning verification is passed, the verified direction is saved, and the posture correction amount is disclosed on the web page.

**Architecture:** Native reuse of PendingVerify, without changing the running mode data path; Studio uses explicit capability contracts and returns to prove whether the decision is writable/successful.

**Tech Stack:** Rust1.99, Python unittest, Preact, real Edge test, ARM64 cross-build.

- [x] Save native targeted baseline:`cargo +1.99.0 test -p robotd feetech_commissioning -- --test-threads=1`; There are 21 failures in the entire baseline that have been compared by name and are not included in this round of repairs.
- [x] Add failed test first: ID200 has no reading/wrong attitude rejection, confirm and do not place the plate directly; enter the waiting position when correctly upright, and write after successful forward tilt; direction error/timeout/cancel will not be written; repeated serial numbers will not be accumulated.
- [x] Implement bus raw readings into existing verification state machines, API43 and capability fields, and update mechanism documentation.
- [x] Studio first adds regressions for old main program rejection and proof missing/error rejection, as well as rough correction of real browser assertions.
- [x] Implement capability requirements, response proof checks, correction amount prompts, and retain HOME acquisition and post-force removal candidates.
- [x] Run relevant tests to double check alignment differences; build ARM64 and check sources/hashes.
- [x] Prepare for accurate backup/installation/rollback, confirm installation after unloading, restart only necessary services, verify parameters, calibration, and model to maintain original bytes.
- [ ] Deliver the user an upright/lean forward verification step and record the actual results; software testing is separated from real motion acceptance.


Execution record (2026-11-04):

- Native submission `7036345`, 18 baseline items passed; 23 items passed after modification, including negative w complete quaternion PTY bus regression, wrong direction rejection, serial number deduplication, timeout and invalid quaternion rejection.
- Studio submission `dff4bd9`, 153 related items passed (including real Edge); 4 independent verification/contract tests passed.
- ARM64 build completed, SHA256 `eea47ce2ce02f0ca39f7be61c392a18342bb9e5b63a490417447f804f065188a`.
- Issues with timeouts, no quaternion default poses, installation interlocks, and web stop timeout recovery noted by an independent review have been fixed.
- Real machine read-only confirmation: The main program has stopped, and the Studio servo session holds UART. First time installation exits before any service changes/file replacements; waits for user to unload.
- The installer adds the current operator unloading confirmation and the exclusive torque read-only confirmation after the web page is closed; the protocol level 3 passed, confirming that only the synchronous read of register 40/1 is sent, and no action/torque write instructions are sent.
- The supporting installation package, accurate backup and failure rollback have been prepared; it has not been installed, and the true direction verification or walking action has not been triggered.


Installation and readback completed (2026-11-04):

- After the user confirms that the force has been removed, the actual machine has been returned to the main program from the steering machine session. Before installing the packaging layer, first confirm that the model is closed and 15 pieces are unloaded, then stop the service installation and resume the original running service.
- Systemctl on the board displays Conditions as[unprintable];Changed to read the a(sbbsi) structure of D-Bus to verify the actual installation of the interlock, and the real return value has been included in the regression. 10 items related to installation agreement/status threshold passed.
- Real machine operation `fullq4-bus-verify.1`, independent readback confirms the direction verification contract, IMU is ready, 15 feedbacks are fresh, the model is closed and the force unloading is confirmed.
- The main program, Studio, padd, and voice service have resumed operation; the imu.js hash actually provided by the web page is consistent with the built product, and all temporary installation interlocks have been deleted.
- The original model, 0.5/0.7 filter parameters, configuration and current servo/IMU calibration are retained. Backup path:`/var/lib/microduck-imu-q4-bench-20261104/bus-verification-before-20261104-154530`.
- The fixed installation direction is preset according to user requirements until later; the true upright/forward leaning verification and walking improvement are yet to be tested on site, and no action was triggered this time.
