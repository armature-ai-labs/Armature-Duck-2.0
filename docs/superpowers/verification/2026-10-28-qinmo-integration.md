# Qinmo IMU local integration verification

Report date: 2026-10-28, Asia/Tokyo. Final confirmation by the user: Existing boards are automatically recognized by default, and optional Qinmo configurations are provided on the IMU page, which can be used after saving and booting; change the type and re-verify the installation direction.

## Freezing sources and scope of delivery

- Studio/helper implementation:`058963af5a11b2ebfe6d84b4106d1435a22bbbc7`, has passed independent specification and quality review; local `studio-dev` from `9ff314c` Fast forward to this implementation.
- Runtime:`bdf494ab3fd74898b5159419fbffe87113b4097c`, based on `0791fcd44f71c705dc8bb0fbcde405593b52d19b`; Passed independent specifications and quality review. Local development reference `hd1910-v167-imu-dxl2` The commit has been fast forwarded, and the original main workspace and untracked logs have not been changed.
- Manufacturer Agreement 1.2: Submitted by QinmoTech/IMU-DXL `4644a9d19e07ac47f2c145c5e064c96683a5450b`. The manufacturer does not disclose the MCU firmware; the simulated peers are all standard models.
- helper is `0.7.2`. The official version of robotd is still displayed `0.15.1`, the actual adaptation identity is `deployment-info` of `0791fcd-feetech-qinmo-control.45`, IPC API40, model API2; cannot rely solely on `--version` It is determined that this adaptation has been installed.

Currently only the local code, ARM64 main program and deployment input have been completed; no SSH updates of devices, card burning, duck moving or changes to publicly released assets have been completed.

## Implement behavior

Default `imu_profile=legacy` Corresponds to the web page "Automatic identification (existing board)". Qinmo manually selects the original IMU page and reconnects to the calibration mode under control; the main/saved configuration retains other fields, and the original parameters and calibration are backed up by bytes. Normal cancellation will restore the original state; startup recovery cancellation will stay in the factory calibration mode that can be selected again. Controllers and enabled R3 voices are excluded from the transaction and restored to their original state after completion; unloading and the actual global space path are retained.

The first version of Qinmo only supports the Feetech bus, PING/56/15, gyro original value ÷16.4, explicitly ready unit quaternion, counter freshness and 15 servos share a 20ms time limit. Original/I²C conversion retained. Calibrate binding protocols and data types; unknown, contradictory, or malformed metadata cannot be used as old board defaults. After state changes are observed during collection, calculation, and verification, the old asynchronous results will be invalidated even if they later return to the same state.

Identity descriptions are displayed separately from physical units: FT6/homemade boards use known identities, generic DXL2 only confirms compatible layouts, Qinmo displays configured types. It does not claim to automatically certify manufacturers or automatically identify any range.

## Practical verification and limitations

| Check | Actual results and sources |
| --- | --- |
| Rust Core/Parameters | 261/111 passed; 10 Qinmo checks passed; 8 existing cycle model integration checks still ignored |
| Runtime focus link | Original/DXL2/Qinmo commissioning PTY, I²C, read-only, startup diagnostics, single instance, upgrader interface check passed; see runtime delivery record for details |
| Complete daemon isolation control | Logically equivalent in production`1fb76af`299 passed, 2 were ignored, and 17 failed. The name of the failed use case was the same as the fixed old baseline; in the future, Rust only added tests and modified a diagnostic copy. Not claiming that the entire Rust workspace is green |
| Windows wide return | `f071ed1`1229 items on, 76 skipped, 244.110 seconds, OK. This round predates subsequent metadata/async context fixes and cannot be considered a full wide regression of the final commit |
| Finally the Linux spotlight returns | `058963a`The last 183 items passed: 45 Qinmo items, 37 backends, 46 commits, 23 old redo, 32 helper calibrations; Python3.12/POSIX checks file permissions and other logic, and the device target is still Python3.13 |
| Final actual browser | `058963a`Passed the Edge 1 item, covering default/manual selection, unit, abnormal status, cancellation/resume, space unloading, and clearing the collection results when the error message changes. |
| Independent metadata matrix | 48/48 passed: native/top-level explicit unknown or malformed protocol, type, configuration type rejects old calibration and old pending; the real default old field is still compatible |
| Real release configuration format | Actual 20261027 main/saved file × two types, a total of 4 items passed; other parsed values and nested model arrays remain the same, and repeated selections are idempotent. |
| Inspection after integration | canonical `studio-dev`45 Qinmo checks pass, 1 POSIX skip on Windows; training tree hash and 3 private untracked document SHAs remain unchanged |

The wide regression log retains Windows AF_UNIX audio thread exceptions and resource warnings; the test process finally exits 0 and does not describe the log as no warning.

## ARM64 build

Build from frozen Git archive, Rust 1.99, locked dependencies, target`aarch64-unknown-linux-gnu.2.31`. ELF check is AArch64, max GLIBC reference 2.30. Standalone QEMU runs actual ARM64 binaries and verifies five groups of OK, frozen, not ready, bad quaternion and bad parity conditions via PTY/IPC, all checks preventing motor writes.

`robotd-qinmo-arm64`:5564672 bytes, SHA256:

```text
febf44e2e5d4e573f4513f25a1ae6480b976c3988dd3d5e7cdfcf84d2a2d5063
```

Freeze runtime source archive SHA256:`1ab2540c55fb0e22e688e52f15e55c4b7a7ee70f0d078275b6bc833faa32a0e6`.

## Local delivery and physical acceptance

Local workspace`artifacts/qinmo-imu-20261027/`Save build scripts, raw logs, spec sources, standalone results, and protected file lists. The source code is frozen by`package-local-adaptation.py`Generate versioned maintenance input; actual file name, source submission and SHA are recorded in`local-delivery.json`, inside the bag`files.json`Verify file by file. The package contains the main program and corresponding source code for controlled maintenance or the next version of image construction.

The current web signature upgrader covers Studio/helper/duck-echo and has not been extended to robotd. Maintainers need to install the matching main program and web page/helper; there is no need to force the card to be reburned. After installation press[Web Guide](../../Qinmo-IMU-web-guide.md)Selection and calibration.

The real Qinmo board, collinear long-term stability, actual installation direction, standing and walking have not yet been accepted. The existing public 20261027 image and upgrade package remain the original version; a new version should be created and re-verified for the next release.
