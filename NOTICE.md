# Attribution and Sources

Try Microduck is a **learning copy of [fanhao375/microduck-replica](https://github.com/fanhao375/microduck-replica)**, a third-party replica research project based on Pollen Robotics' Microduck.
It is not affiliated with or endorsed by Pollen Robotics or microduck-replica. Where this notice says "this project" about work dated before 26 November 2026, that work was done by microduck-replica and its contributors. [CREDITS.md](CREDITS.md) lists them.

## Upstream sources

| Source | Author | License |
|---|---|---|
| [pollen-robotics/microduck_rl](https://github.com/pollen-robotics/microduck_rl) | Pollen Robotics | Code: Apache-2.0; **3D models: CC BY-NC-SA** (written as "BY-SA-NC" in the upstream README) |
| [pollen-robotics/microduck](https://github.com/pollen-robotics/microduck) | Pollen Robotics | Apache-2.0 |
| 1910 M6 parameters and related configuration from [LuwuDynamics/xgoduck_rl](https://github.com/LuwuDynamics/xgoduck_rl) | LuwuDynamics | Apache-2.0 |
| [Rhoban/BAM](https://github.com/Rhoban/bam) actuator modeling and identification library (training dependency) | Rhoban | Apache-2.0 |

Microduck is a commercial product by Pollen Robotics. Its hardware is **partially open source**:

- The **RPI Robot HAT board is fully open source**, including its KiCad project and production files: [`elec_RPI_Robot_HAT`](https://github.com/pollen-robotics/elec_RPI_Robot_HAT), Apache-2.0.
- The **`imu_to_dxl` board, editable mechanical CAD, complete robot BOM and assembly documentation** have not been published by the upstream project.

All geometric information in this repository comes from the **public MJCF simulation models and STL meshes** in `microduck_rl`. Electrical and control-system conclusions come from source code, device trees and configuration files in `microduck`.

> Correction (2026-09-03): This notice previously stated that the hardware was not open source. That was incorrect: the HAT board is open source.

## Derived and original content

The following material was generated or compiled from the upstream public MJCF and STL files. It is distributed as **CC BY-NC-SA derivative work**:

| Path | Content | Relationship to upstream |
|---|---|---|
| `assembly-drawings/` | Renderings and exploded views | Rendered from upstream MJCF and STL files |
| 3D meshes in `software/training/` | Simulation geometry | Retains upstream model attribution and licensing; not physical print files |
| `tools/servo-web/model/` | Web debugging model | Converted from upstream MJCF/STL; not the latest physical CAD |
| `software/studio/web/model/` | Studio's 3D duck | Appearance-only conversion of the upstream simulation model; not the latest physical CAD |
| `docs/hole_analysis.json` | Hole geometry measurements | Computed from upstream STLs |

> **Model download migration (2026-09-28):** `print/` and `cad/` now point to the [CAD repository](https://github.com/fanhao375/microduck-replica-cad). Old individual STLs, assembly STLs and reference tables were removed to prevent confusion with current print files. Historical models remain derivatives produced by renaming, categorizing or transforming upstream STLs, and retain CC BY-NC-SA licensing. Removing copies does not change their authorship or license.

**Original project content:**

| Path | Content | License |
|---|---|---|
| `scripts/` | Rendering, export and hole-analysis scripts | **Apache-2.0** |
| `tools/stl_viewer.html` | Zero-dependency WebGL STL viewer | **Apache-2.0** |
| Code in `software/studio/` | Studio web console, excluding `web/vendor/`, `deps/` and `web/model/` | **Apache-2.0** |
| `software/image/` | Replica image builds, first boot and network setup | **Apache-2.0** |
| `software/updater/` | Signed component packages, upstream update-engine integration, web upgrades and bootstrap tools | **Apache-2.0**; original updaterd by Pollen Robotics, source revision `1fa8438` |
| Code in `software/duck-echo/` | Local R3 voice, recording and music interaction; excludes build-machine private keys and user recordings | **Apache-2.0**; external Vosk models and ARM64 dependencies retain their own licenses, provenance and hashes |
| `docs/*.md`, `*.md` | Project documentation and reverse-engineering text | **CC BY-NC-SA 4.0**, subject to the training-documentation exception below |
| Photos in `build-log/` | Physical build photos | **CC BY-NC-SA 4.0**, photographed and licensed by project participants |
| Original assets in `assets/` | Covers, community QR codes and project previews, excluding the official board images below | Same as above |

## Official board images

These images are reproduced unchanged and retain their authors and original licenses. The project's CC BY-NC-SA license does not override them:

| Path | Source and author | License |
|---|---|---|
| `assets/hw/radxa-zero3w-official.webp` | [Radxa ZERO 3 documentation](https://docs.radxa.com/en/zero/zero3), Radxa Computer (Shenzhen) Co., Ltd. | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| `assets/hw/rpi-robot-hat-official.png` | [Official HAT repository](https://github.com/pollen-robotics/elec_RPI_Robot_HAT), Pollen Robotics | [Apache-2.0](https://github.com/pollen-robotics/elec_RPI_Robot_HAT/blob/main/LICENSE) |

Original image URLs, fixed revisions and checksums are recorded in [image provenance](assets/hw/official-board-images.md).

## Bundled training project

[`software/training/`](software/training/) includes the training code, parameters and simulation models. See [UPSTREAM.md](software/training/UPSTREAM.md) for the pinned import and local changes.

- Pollen Robotics' training code, tools and original documentation remain **Apache-2.0**. Added HD1910 tasks, initialization adapters, tests and documentation use the same license; the full text is in `software/training/LICENSE`.
- **3D models and meshes retain the upstream CC BY-NC-SA statement**, not the code license.
- LuwuDynamics' `1910_m6.json` is retained unchanged. Its fixed source, checksum and license copy are in `software/training/src/mjlab_microduck/robot/hd1910/`. This project did not identify those actuator parameters; future policies trained with them must retain the citation.
- Rhoban/BAM is installed as a pinned dependency and retains its source and license attribution.

The general documentation CC license does not override Apache-licensed documents in the training directory.

## Other third-party software

The following third-party distributions retain their original licenses:

| Path | Content | Source | License |
|---|---|---|---|
| `tools/feetech/` | Feetech FD Debug 1.9.8.5 and CH340 driver | [ftservo/fddebug](https://gitee.com/ftservo/fddebug), copied 2026-09-11 | **MIT**, FTServo 2024; license included alongside the files |
| `tools/rufus/` | Rufus 4.15 portable Windows x64 executable and matching source archive | [pbatard/rufus v4.15](https://github.com/pbatard/rufus/releases/tag/v4.15), downloaded unchanged 2026-10-25 | **GPL-3.0-or-later**; license, source archive, checksums and provenance included |
| `software/studio/web/vendor/` | Preact, htm 3.1.1 and three.js 0.160.0 | Official distributions | Preact and three.js: **MIT**; htm: **Apache-2.0**; licenses in `web/vendor/licenses/` |
| `software/studio/deps/` | Python dependencies: anyio, click, h11, idna, pyserial, sniffio, starlette, typing_extensions, uvicorn and wsproto | Original PyPI wheels; versions and hashes in `deps/VERSIONS.txt` | MIT, BSD-3-Clause, PSF-2.0 and other upstream licenses, retained in each package's `*.dist-info` |

Source excerpts in the documentation, including comments, constants and register definitions, come from `pollen-robotics/microduck` under **Apache-2.0**, with source paths cited at the quotation.

## Companion SolidWorks CAD repository

The [CAD repository](https://github.com/fanhao375/microduck-replica-cad) maintains editable SolidWorks/STEP models, print files and a 21-page assembly manual. Feetech and XL330 versions are separate; use the file list for the corresponding release. This repository does not maintain a second physical-print model set.

| Content | Author | License |
|---|---|---|
| SolidWorks models, assembly manual and component drawings | **Mechanical Walker Robo** (Xiaohongshu 270594280; Douyin 1852366168) | **CC BY-NC-SA 4.0** |

These editable parametric models were reconstructed from public upstream STL meshes and are CC BY-NC-SA derivatives. **Copyright belongs to their author.** Retain attribution when redistributing them. They are maintained separately because the uncompressed SolidWorks sources total approximately 340 MB.

## License naming

The canonical name is **CC BY-NC-SA 4.0**: Attribution–NonCommercial–ShareAlike. The upstream README uses "BY-SA-NC"; this repository treats that as the same license.

> Pollen Robotics has since confirmed this in [`LICENSE-MODELS.md`](https://github.com/pollen-robotics/microduck_rl/blob/main/LICENSE-MODELS.md): the `.stl` model files are CC BY-NC-SA 4.0, and everything else in `microduck_rl`, including the MJCF robot descriptions, is Apache-2.0.

## Source and compliance statement

The project's conclusions are based on publicly available:

- Pollen Robotics source code and device trees (`pollen-robotics/microduck`, Apache-2.0).
- Simulation models and meshes (`pollen-robotics/microduck_rl`).
- KiCad projects (`pollen-robotics/elec_RPI_Robot_HAT`, Apache-2.0).
- LuwuDynamics 1910 M6 parameters and related configuration (`LuwuDynamics/xgoduck_rl`, Apache-2.0).
- Manufacturer datasheets and specifications.

**No non-public information was used, no physical product was disassembled, and no unpublished design files were accessed for this research.** The upstream `imu_to_dxl` firmware is not publicly available in an open-source repository; this project reconstructs only its externally observable bus behavior.

## Non-commercial use

The upstream 3D models use **CC BY-NC-SA**, so their derivatives **must not be used commercially**. This repository is for learning, research and personal replication.

## Suggested attribution

> Based on Pollen Robotics' Microduck models (CC BY-NC-SA).
> https://github.com/pollen-robotics/microduck_rl
> Replica: fanhao375 and contributors, https://github.com/fanhao375/microduck-replica
> Mechanical CAD: 机械行者Robo, https://github.com/fanhao375/microduck-replica-cad
> English guides and adaptations: Armature AI Labs, https://github.com/armature-ai-labs/try-microduck
