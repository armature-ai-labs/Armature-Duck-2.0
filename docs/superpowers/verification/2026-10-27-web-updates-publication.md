# 20261027 image and software package released to the public

Date: 2026-10-27 (Tokyo time). After local delivery and IMU code verification, the user explicitly requested "push, press latest, and create a mirror." This authorization covers pushing source code, releasing corresponding software packages and images; there is no authorization to burn cards or let closed ducks move.

**Public release completed: source code has been pushed to master, image 20261027 is set to Latest, software 2026.10.27 will be released separately; the server size/SHA256 of 8 image attachments and 10 software attachments all match. The actual anonymous update directory, software package download/signing, and image verification file/XZ file header inspection passed. Both releases have draft=false and prerelease=false; the physical acceptance of this version is still to be completed.**

## Version and Source

- Source code integration push:`762b0d44b784104aeb73c7b6bad10a25713daa44`, keep 16 new remote document submissions; only the README has conflicts, keep the latest project introduction and then add the new version of the software entrance.
- Software/image running source:`e382f0741d7dfe4e972605e2843474df7219cade`. The Studio, duck-echo, updater, and image installation scripts of the release tree are consistent with the submission path by path. There is no need to redo the image with the same content.
- Both release tags are annotation tags, dereferenced to e382f074; do not submit subsequent documents to pretend to be the source of the image build.
- runtime source code`0791fcd44f71c705dc8bb0fbcde405593b52d19b`Public existence has been confirmed through GitHub submission API, robotd/gait model/bus ID200 IMU support maintains version 20261023c.
- The original local training recipe modification has not entered the public release tree;`software/training`and`software/training-studio`Same as origin/master before release. Original local branch and user untracked documentation remains.

## Release portal and files

| Release | Entrance | Attachments and Verification |
| --- | --- | --- |
| Mirror 20261027 | [Mirror release page](https://github.com/fanhao375/microduck-replica/releases/tag/microduck-replica-image-20261027) | 8: xz, SHA256, manifest, license, model, third party, voice description and README, all server-side digests match, Latest reads back correctly. |
| Software 2026.10.27 | [Software release page](https://github.com/fanhao375/microduck-replica/releases/tag/microduck-software-v2026.10.27) | 10: signed package/verification, manifest/signature, first boot package/verification, public key, Apache license, voice description and README, all server-side digests match. |

| Core product | number of bytes | SHA256 |
| --- | --- | --- |
| `microduck-replica-20261027.img.xz` | 741604104 | `91ab5550e0f409d634722718a638d6e9615412b779b5d26c0af5c777056d0194` |
| `2026.10.27.software-update.tar` | 5683200 | `b6543c9f3a2ad6477106410dbed9753be9fa37c61b79ea0350767a18229d0e55` |
| `microduck-bootstrap-20261027.tar.gz` | 57811043 | `866f8d49e3097133ab911debda9c4fdc66b9f02b867a789aadfb9793b99b3610` |

All assets are explicitly uploaded one by one without using workspace wildcards. The release private key is not in the attachment; Git only contains the release public key. After the Chinese voice description file was automatically normalized to default.txt by GitHub, the content hash was checked during the draft stage and changed to a clear ASCII file name.`microduck-software-20261027-voice.txt`, made public after further verification.

## Release Verification

- Local delivery file rechecked size/hash, internal and external signatures and boot archive 319 manifest files, passed.
- Original local complete verification and independent review see[Build Verification](2026-10-27-web-updates.md). Release merge only changes the document; the running file is consistent with the accepted frozen source. After the merger, 18 items of the Linux updater and 18 items of Studio update HTTP5 were run, and all passed.
- The two GitHub tags pointed to, the uploaded status, size and SHA256 of the software 10 attachment were checked one by one. The draft asset URL contains a temporary untagged path, and the stable tag download URL will only be checked after it is officially released.
- The complete 18 attachments and two tag sources passed, Latest pointed to the image 20261027; the anonymous directory client of the actual published code can correctly distinguish the image and the software, identified 2026.10.27 and downloaded the 5,683,200-byte software package, and the hash and two minisign signatures passed. The public image SHA256 file is consistent with the local one, and Range reading returns the correct XZ file header.
- See the public acceptance snapshot[release-assets.json](2026-10-27-release-assets.json). The integrity of the image is verified by independent decompression/file-by-file read-only acceptance and the complete file summary on the GitHub server. Physical acceptance is recorded separately.

Evidence in work area`artifacts/software-updates-20261027`publication-assets.json, draft/public staged publication-verification.json and release notes files. The local_only=true of the original delivery.json is retained as the history of the first local delivery and does not cover this public status.

## Physical boundaries

Duck is closed, there are no SSH installations, card burns, robot actions or cloud requests this round. The initial boot/upgrade/rollback of the old card, the first use of the new card, real power outage and real acoustics are still to be accepted; the title and text of the release page are clearly stated. Software distribution is not automatically applied by default, and images and component packages are identified separately.

The head and body movement of the music has not been repaired, and the free AI vocal dialogue is not connected; the original physical sitting/standing/recording and playback success cannot replace the physical acceptance of this combined image. The first paragraph of the Release Notes preserves the boundaries of the free personal non-commercial reproduction and mockup licenses.
