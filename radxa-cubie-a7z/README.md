# Radxa Cubie A7Z Adaptation (Preview)

This catalog provides **Radxa Cubie A7Z + Feetech HD-1910 servo/bus IMU assembly** Prepare source code for distribution network, control, Studio, temperature control and complete machine image. The default image in the main repository is still for Zero 3W; A7Z uses independent images and hardware adaptation.

[Download A7Z preview1 historical image and verification attachments](https://github.com/Liangjin5437/microduck-replica/releases/tag/a7z-duck-image-20261109-preview1) · [Image burning, first use and build instructions](image/README.md) · [Maintain branch source code](https://github.com/Liangjin5437/microduck-replica/tree/codex/cubie-a7z-preview/radxa-cubie-a7z)

Release `cubie-a7z-duck-20261109-preview1.img.xz` It is a historical preview version released before the repair. The read-only installer, image directory permissions and Wi-Fi network fixes in the current source code still need to be repackaged and verified on the actual machine. The historical image has file structure, summary, file system and compression verification records, but has not yet completed the actual machine startup, networking, complete actions or sound acceptance after burning. Occasional read failures on the existing bus still need to be investigated.

## Source code directory

- `provision/`: Independent hotspot distribution network service, installation script and decision-making test; use port 80 for web configuration and port 8000 for Studio.
- [control/](control/README.md): A7Z UART and packet synchronous read adaptation, fixed version runtime patch, read-only installation/monitoring tools, diagnostics and testing.
- [studio/](studio/README.md): A7Z Studio patches, installation tools and tracking and debugging source code;[console-integration/](studio/console-integration/README.md) Contains central control front-end change files, packaging and installer, and verification records.
- [thermal/](thermal/README.md): Temperature control policy, systemd services and testing.
- [image/](image/README.md): New assembly configuration, first boot, cleanup and image prep/build tools, and local contract testing.

The source code does not contain a full system image, external upstream checkout, model/runtime installation archive, full Python distribution, or native runtime state. The downloaded file is placed in the Release attachment;`artifacts/`, `workspace/` And plate end `evidence/` Not submitted as PR source code.

## Maintainer rebuilds boundaries

These tools record the construction steps and fixed summary of this image, but ordinary source code checkout cannot completely rebuild it with one click. You must additionally prepare the official A7Z base system, fixed R17 action/sound/inference library archive, and A7Z `robotd`, Studio independent Python installation archive and fixed submitted Studio source code; see the specific name, submission, SHA256, tool version and default directory layout. [Mirror description](image/README.md). Some scripts still use the default paths of adjacent external projects of the original build layout; the actual input should be verified before rebuilding, and the summary check cannot be skipped after replacing it with an unknown version.

in the document `BOARD_IP` and `cubie-XXXX` is the board LAN address and device name placeholder, please replace it with the actual value;`10.42.0.1` Fixed address for distribution network hotspot.

## Scope of use and verification

The image is started for the first time in the commissioning calibration mode of the new assembly, and the movement authorization of the original equipment is not used; the local servo and IMU calibration should be completed first, and then the on-site operator can verify the range of activities and actions. The camera, ToF, entity controller, persistent speech, and joint tracking backends are not enabled in this image.

Each subdirectory retains the actual scope and items to be accepted for source code testing, installation, and browser verification. See the central control front-end verification [console-integration/VERIFICATION.md](studio/console-integration/VERIFICATION.md), see image build verification [image/README.md](image/README.md); These records do not replace the actual machine startup, bus stability and motion acceptance of this image.
