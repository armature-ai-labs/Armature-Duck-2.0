# 20261104 test image and 2026.11.4 software package acceptance

Use source code for images and signed packages `f215b658a4f24b669cf664b6381a559c61472009`, this article documents its build, automation, and delivery inspection scope.

## Downloads and Sources

- [20261104 complete test image](https://github.com/fanhao375/microduck-replica/releases/tag/microduck-replica-image-20261104)
- [2026.11.4 Supporting software beta version](https://github.com/fanhao375/microduck-replica/releases/tag/microduck-software-v2026.11.4)
- [User update list](release-notes-20261104.md), [Driver update process for old cards](native-update-20261104.md)
- Native main program submission `eecac1878136d3188370a5f6460b7d0521cf845d`([Publish build record](https://github.com/fanhao375/microduck-replica/releases/download/microduck-replica-image-20261104/runtime-provenance.json))

| Accessories | number of bytes | SHA256 |
| --- | ---: | --- |
| `microduck-replica-20261104.img.xz` | 755670732 | `f9970ec551bcddbeeae9748b0ce38f36450fa1497618c07920723849f975aa78` |
| `2026.11.4.software-update.tar` | 9676800 | `b6e8d90896fd1aaeb4a6288e226ba7228a1fe7d738a79c9dcde7407dfadad211` |

The main program is `replica-imu-verify-control.48` /API 43, SHA256 is `e5ff7fb429fd0dfb762eb4da1bcc5a26b48b6d2dfdae4bb4904213e37e022ed0`. Preserve the published mapped handler, SHA256 is `dc1c7043a108964583fc09a11e3d6f87a25e259c346f7ce9154e77500a0881ec`;Historical source `665613a`, this version exposes the equivalent padd subtree in the native tree. `4fd36a1eafa1aa0f66ecc4ad8d8cf38a3a4a286d`.

The construction uses the verified 27-day base map, model payload, ARM update executor and 304 voice resources. The Linux LF source code is exported from frozen Git. The signature package and mirror components accurately match the main program. Source list and model attribution reserved. Issuing private keys does not enter images and attachments.

## Automated results

| Range | Result |
| --- | --- |
| Studio | 1525 items, 97 items are skipped according to browser/platform environment, the rest are passed |
| Image building and cleaning | 157 passed |
| Updater | 35 passed |
| Voice | 173 passed |
| Signature publisher | 17 passed |
| Old .47 / New .48 companion driver recovery | 24 interrupt points each passed |
| ARM64 | The frozen source code is compiled and passed; the dynamic dependencies in the delivery image are `robotd --help` Passed |

The corresponding Git subtrees between the test commits and frozen commits of Studio, Updater, and Voice are completely consistent; the mirror test contains the final source list regression. Full regression does not consider browser skips as live acceptance. Native commission acceptance, startup, complete quaternions, parameters, and read-only diagnostic related packages passed.

The expanded native package still has the following failures that are reproducible in the public baseline and are not recorded as passes:

- `nonfive_model_contract_p_is_used_with_fixed_d_and_limit`: Public baseline 91 passed/1 failed, merged 100 passed/failed the same item.
- `raw_stream` Medium `lazy_bus_rpc`, `acquisition_counts`: Baseline 6 pass/2 fail, merged 7 pass/same 2 fails.

Release attachment `validation-report.json`, `runtime-provenance.json` Provide structured records.

## GitHub delivery readback

2026-11-04 Two prereleases have been publicly released: 13 attachments for the image and 15 attachments for the software package. The size and SHA256 of each attachment returned by GitHub is consistent with the local delivery manifest, both release pages and their respective main attachments pass public HTTP 200 checks, and both tags point to frozen commits `f215b65`.

GitHub will rewrite Chinese attachment names and update the list to use `update-summary.txt`; README, Release Notes and `SHA256SUMS.txt` Unified. Reserve `microduck-replica-image-20261027` For the latest stable image.

## Final image review

Actual delivery `.img.xz` After compression integrity and SHA256 check, re-decompress and read-only mount and verify:

- Signed executable files, native programs, handles, service configurations, trusted public keys, and hashes of all voice resources.
- Factory calibration not completed, model motion not enabled, defaulting to old small board compatible format, not forcing I²C or experimenting with full quaternions.
- First startup, network configuration, web page and voice services have been enabled, and the hotspot scripts correspond to frozen source code.
- No maintainer Wi-Fi configuration, SSH identity/history, personal calibration, API key, actions and update transactions remaining.
- The license and model description are complete; the old model export usage instructions are cleaned up according to the build rules.
- `e2fsck -f -n` Passed, checked with read-only mount and loop cleaned.

For detailed items, please see the image release attachment. `microduck-replica-20261104-verification.json`.

## Real machine boundary

This version serves as **prerelease beta version**, retain the latest tag of the 20261027 stable image. The new card is burned and started from scratch, the actual Wi-Fi hotspot is restored, the true direction sampling and motion acceptance are not completed. The performance of walking, rolling and getting up after falling to the ground still needs to be compared on site and cannot be claimed to have been solved based on offline passes.

The complete quaternion needs to explicitly match the small board firmware; the image does not automatically flash the MCU, does not enable the 1.1 experimental channel or 1.2 compensation by default, and does not put in a personal fixed installation direction. Hotspot patches are provided with the complete image, upload `.software-update.tar` Do not update the network configuration script of the old card system.
