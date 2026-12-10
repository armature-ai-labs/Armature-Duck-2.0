# Bus IMU automatic identification · 20261023c

This version integrates DXL 2.0 IMU compatible access to the actual robotd running program, calibration process and Studio, and the image is automatically recognized by default.
The original servo web debugging tool supports DXL2, which does not mean that the motion main program supports it; this version also updates the handover information of these two layers.

## Support range

| Connection method | Support content | Select method |
|---|---|---|
| Feetech servo bus, ID 200 | FT6 and IMU-to-DXL compatible Feetech firmware, 56/15 data blocks | Automatic identification and reply sequence |
| The same Feetech servo bus, ID 200 | DXL 2.0 protocol, 124/12 SFLP data layout | Read-only identification and check data layout, then query separately from Feetech servos |
| Motherboard I²C | Original BNO08x / LSM6DSV16X | Continue to use first boot identification and explicit configuration |

in `[bus]` can be specified in `imu_protocol = "auto"`(default),`"feetech"` or `"dxl2"`.
If the protocol fails to be fixed, an error will be reported directly; the protocol will not be changed secretly during operation. Unsupported register formats, other IDs or baud rates require adaptation,
Just because they are called IMU does not mean they are all universal. Probing does not modify the chip firmware, ID, baud rate, or EEPROM.

Studio displays the actual protocol and layout reported by the main program. Changing protocols will invalidate old acquisition/computation results;
Successfully verified installation direction save protocol binding. The bus calibration of the old version without recorded binding is processed by Feetech.
Cannot directly authorize DXL2 Shangli; the page can still enter recalibration. Recalibration is also required after replacing the physical module or installation method.
Chip counters, status bits and chip-side data ages that are not included in the DXL2 data remain default and the page does not fabricate these diagnostic values.

### Verified ScrapMeta bus firmware

[imu_to_dxl firmware for ScrapMeta/microduck-diy](https://github.com/ScrapMeta/microduck-diy/tree/db04d323caa053ae0c96629268392cdbe7dc8b4f/imu_to_dxl/firmware)
Submitted as fixed `db04d323caa053ae0c96629268392cdbe7dc8b4f` Check. Its default contract is DXL 2.0,
12-byte block of ID 200, 1 Mbps, address 124; the identity byte is `d8 27 01`(model 10200, firmware 1).
The gyroscope is little-endian i16, 17.5 mdps/LSB; the quaternion xyz is little-endian binary16, rebuilt w by the motherboard.
These formats are already in **20261023c delivery image**Supported, there is no need to change robotd or recreate a mirror with the same content.

This time the other party’s unmodified `dxl_slave.c`, `dxl_crc.c`, `control_table.c`, `imu_pack.c` Compile into host side
Test peer, actual Rust used by the shipping version of robotd via pseudo serial port `Bus`, decoder and freshness check communication.
7 cross-implementation use cases passed: auto-recognition, fixed DXL2, data with escaped bytes, all zeros not ready, frozen, illegal quaternion
Bad CRC; normal read includes 15 analog Feetech servos on the same serial port. 21 assertions tested by the other party’s original host
Also passed. The tests did not involve writing a DXL2 response simulator to replace the other party's protocol implementation.

This version only reads the common 124/12 core block; the other party `@136` The 8-byte custom diagnosis is not connected and cannot be applied to Feetech
Or other firmware status bit definitions. Probing only confirms the protocol/data layout and does not constitute vendor or physical module identity authentication.
After connecting the matching module, the master selects the bus IMU and maintains `imu_protocol = "auto"`, then complete the servo and IMU calibration.
Confirm the installation direction again after replacing the module or installation method.

The IMU small board needs to be pre-burned with firmware that matches its hardware. The other party's code targets its v0.3 STM32G031F8P6 + LSM6DSV16X
Reference board; the mainboard image will not automatically flash the small board, nor does it mean that the pins and buffers of other boards with the same chip can be used universally.
This subdirectory has independent [MIT License](https://github.com/ScrapMeta/microduck-diy/blob/db04d323caa053ae0c96629268392cdbe7dc8b4f/imu_to_dxl/LICENSE).
This time only the motherboard side compatibility is verified, and the other party’s MCU programming file is not built, distributed or flashed; the real small board’s continuous bus reading,
Calibration, standing and movement are still pending acceptance of the actual machine.

Runtime commit is `0791fcd44f71c705dc8bb0fbcde405593b52d19b`. For the corresponding build, test scope and image list, see [20261023c release page](https://github.com/fanhao375/microduck-replica/releases/tag/microduck-replica-image-20261023c).

## Software Verification

- Studio final feature submission `a5546a4161a9b70bd2b4aed57a9b3eef8bc112dd` The complete test ran 1,037 items, 4 items were skipped, and the rest passed; of which 151 items related to the protocol-related backend, assistant, and real browser processes passed.
- 251 control core items and 110 parameter items passed; including 19 DXL2 codec, mixed serial port, error packet return, sharing time limit, freeze detection, calibration binding and diagnostic counting tests.
- The robotd unit tests are run independently one by one: the new version passes 296 items, 2 items are skipped, and 17 items fail; the original submission passed 295 items, 2 items were skipped, and the same 17 items failed under the same conditions, and there are no new failed items. The original failure involved model/control test expectations, startup report assertions and control loop timeouts, which were not circumvented by modifying production logic or weakening assertions.
- The new DXL2 calibration serial port simulation process passed, and the original Feetech process passed; 18 items of single instance and updated health gate control integration tests passed.
- `cargo clippy` Done, still existing style/large enums/test warnings; no claims of zero failures or zero warnings for the full set of Rust tests.
- Item 117 of the image build script passed under Linux root; fixed the problem that the test tool did not explicitly call sh when using umask, causing the 0644 script extracted from the Git archive to fail to run.

The runtime source code is submitted as `0791fcd44f71c705dc8bb0fbcde405593b52d19b`, ARM64 binary
SHA256 is `edf182edb7bf11aeeeedfdab98170ab2ec48a9ec18417f9b68c744b0a60c6d16`.
Please see the release page and image list for the delivery file hash and frozen image source code submission.

## Delivery image verification

Image committed by freeze `dd7a753026c40b0bf385374a896e7253cff42720` Build, deliver files
`microduck-replica-20261023c.img.xz` is 712,068,864 bytes, SHA256 is
`10009c0a4aa963900719649836f5544036ad52cc15e3a0228eef05f6b747dab5`.

The partition check and ext4 read-only check after independent re-decompression passed. 337 Studio files are consistent with frozen source code,
39 runtime/model file digest matches, 9 model configuration references present; helper 0.7.1,`imu_protocol = "auto"`,
15 uncalibrated factory zero positions and calibration modes are checked. Machine identity, SSH host and developer keys, Wi-Fi configuration and private
Recalibration status is not brought in. Actual ARM64 robotd done in QEMU `--version` with `--help` Start checking;
This is only a verification program that can be loaded and commanded. It does not mean that the real serial port, sensor or motion has been verified.

[20261023c official release page](https://github.com/fanhao375/microduck-replica/releases/tag/microduck-replica-image-20261023c)
Set to Latest,`draft=false`, `prerelease=false`. The server-side sizes of six attachments all matched SHA256;
The public image download link returns HTTP 200, and the content of the re-downloaded verification file is consistent. Old 20261023b / 20261021b release page
A new version entrance has been added, and the old image attachments are retained. After merging back to the local development branch, 151 directed regressions passed again, and the unreleased training
Changes and private notes remain local.

## Awaiting actual machine acceptance

This time, software serial port simulation and mirroring were used for offline inspection, and no real duck was connected. Real wiring of FT6, DXL2, I²C modules,
The initial calibration, re-calibration, standing and walking of the new card require actual machine acceptance. The camera still defaults to the test source and automatically starts and stops based on the hardware.
Camera/ToF service is not implemented this time.
