# software · software

> This directory retains the upstream simulation models required for training.**Not a print source of the latest physical structural parts**. Model downloads are unified to [microduck-replica-cad](https://github.com/fanhao375/microduck-replica-cad);The introduced Feetech servo parameters are not equal to the updated CAD geometry, mass and inertia.

Official runtime [`pollen-robotics/microduck`](https://github.com/pollen-robotics/microduck) It is written according to Dynamixel XL330. This repository uses Feetech HD-1910 as the main line, so the main program needs to be modified.

## List of software currently used

| Software | What to do | Where and how to use | Permission |
|---|---|---|---|
| **Replicate image** | A complete system that can be used immediately after burning the card: main program, model, Studio, first boot and network configuration | [`image/`](image/): User sees[Burning and first use](image/flashing-and-first-use.md), the person who makes the mirror will see [image/README.md](image/README.md). See the published version [Releases](https://github.com/fanhao375/microduck-replica/releases/latest) | Build script Apache-2.0; the permissions of each part in the image can be found in the image `/usr/share/doc/microduck/` |
| **Microduck Studio** | Web central control installed on the duck: status, unloading force, servo zero position, IMU direction, writing into the main program, handle, remote control, log | [`studio/`](studio/). If you use a replica image, you don’t need to install it separately. | Code Apache-2.0 |
| **Web software update** | Signed component package, independent update service, offline upload, installation and rollback | [`updater/`](updater/), 20261027 image is pre-installed; the old card needs to be booted via SSH once.[Operating Instructions](../docs/software-update-and-voice-guide-20261027.md) | Apache-2.0 |
| **Local sit-stand voice** | R3 click monitoring switch, Chinese sit/stand up, duck call prompt | [`duck-echo/`](duck-echo/), 20261027 image with Chinese model and ARM64 dependency; no cloud key required | Code Apache-2.0, models and dependencies are licensed under their respective licenses |
| **Main program robotd / padd / mediad** | Added Feetech HD-1910 servo bus, I²C IMU module, gyro fusion, and UDP handle to the official version 0.15.1 | The replica image has been installed. For the build, commit number and download of each version, please see [Mirror description](image/README.md)and[Public release page](https://github.com/fanhao375/microduck-replica/releases) | Apache-2.0 |
| **Walking and action model** | Walk, sit/stand up, lower your head to pick up, roll forward, kick left and right, roller skate 4 times | Included in the replica image. What each model does, which controller key it corresponds to, and who trained it, see[Model Description](image/overlay/usr/share/doc/microduck/model-notes.txt) | Author's personal, non-commercial license,**Not an open source license**: Not allowed to be distributed with paid products |
| **Training Project** | HD-1910 simulation training | [`training/`](training/) | Code Apache-2.0, 3D mesh CC BY-NC-SA |
| **Microduck Training Studio** | Web training workbench on the computer: experiment management, curves, evaluation and model export | [`training-studio/`](training-studio/README.md), run separately from Studio on the duck | Code Apache-2.0; see the directory description for dependencies and material licenses |
| servo-web (old) | September’s web servo debugging bench, used before Studio came out | [`tools/servo-web/`](../tools/servo-web/) | Apache-2.0 |

Independent servo test, IMU check and gait analysis portal see[Tool Navigation](../tools/README.md); See circuit board and firmware entry[Hardware Engineering](../hardware/README.md).

## HD1910 simulation training

**[`training/`](training/)** Contains a complete Python training project: model, 1910 M6 parameters of LuwuDynamics,
HD1910 task configuration, Feetech controller initialization and adaptation, dependency lock file and testing. You can obtain it by cloning this repository.
No further download required `microduck_rl` Branch.

[Quick start](training/README.md) · [Operation instructions and explanation of initialization issues](training/docs/hd1910-baseline.md) ·
[Sources and Licenses](training/UPSTREAM.md). It is currently the simulation access baseline, and the actual measured gait training of the machine has not yet been completed.

## IMU bare board debugging

STM32G031 + LSM6DSV16X firmware and hardware information are placed in [`hardware/imu_to_dxl/firmware/`](../hardware/imu_to_dxl/firmware/). Attitude display incorporated [`tools/servo-web/`](../tools/servo-web/):Use `python server.py --port COM5 --imu-jlink imu-jlink.json`, the same model receives both the servo joint angle and the J-Link torso posture; only available when it is a bare board `--fake` Replace serial port parameters.

**Scope: Firmware and simulation verification, SWD bench observation.** Comes with 0.2.0 source code that has implemented Feetech SCS/STS protocol, ID 200, 15-byte block of address 56 and synchronous read queuing; see the host test and simulation bus acceptance records [`VALIDATION.md`](../hardware/imu_to_dxl/firmware/VALIDATION.md). The actual board has been programmed and IMU observation records have been recorded, but the real hybrid bus, response/release timing and overall machine runtime acceptance have not yet been completed. The previous description of "still a Dynamixel baseline and not yet implemented contract" is outdated and cannot be confused with "the true bus has not yet been accepted".

## History: First version of Feetech backend in September (no longer used)

> The main program currently used is the fork in the list above. The following is the first version of Feetech backend written in September based on the official version 0.14.1. It has not been boarded yet and is reserved for reference.
>
> [`fanhao375/microduck` · `feetech` Branch](https://github.com/fanhao375/microduck/tree/feetech): Already keeping up with the official **0.14.1**, all three crate tests passed (duck-control 80 / robotd-params 151 / robotd 93).

| File | Number of rows | What did |
|---|---|---|
| [`duck-control/src/bus_feetech.rs`](https://github.com/fanhao375/microduck/blob/feetech/duck-control/src/bus_feetech.rs) | 744 (new) | **`FeetechIo` Subject**: once per tick `sync_read` Address 56 length 15; position conversion with direction table; write target with clamp;`set_gain` Write only P (Feetech has no I/D isomorphism);`reboot` Turn off the torque first and then 0x08; check END byte order/response level/operation mode/baud rate/phase after power on;`imu_ready()` always false. Contains 11 unit tests |
| [`duck-control/src/bus_select.rs`](https://github.com/fanhao375/microduck/blob/feetech/duck-control/src/bus_select.rs) | 149 (new) | `AnyBus` Enumeration, choose one of the two backends (`Box<dyn RobotIo>` Can’t edit, see the reason[Architecture documentation](feetech-adaptation-architecture.md) §3.1) |
| `robotd-params/` | +50 | `[bus] protocol = "dynamixel2" \| "feetech-sts"`, `[bus.feetech] p_scale / directions`, registered in the parameter table |
| `robotd/src/main.rs` | +63 | `BusIo` Replace with `AnyBus`, with protocol when opening the bus; if the parameters are illegal, an error will be reported directly without retrying. |
| `duck-control/src/model.rs` | +8 | Expected values for HD-1910 factory operating mode 4 |
| `deploy/robotd.toml` | — | Two new keys, annotated |

Compilation (requires Rust):

```bash
git clone -b feetech https://github.com/fanhao375/microduck.git
cd microduck && cargo test -p duck-control -p robotd-params -p robotd
```

**Why put the fork instead of this repository?**: `FeetechIo` In the official Rust workspace `duck-control` A file for this crate,
Use the official one `RobotIo` trait, `Safety<T>` Generics and parameter system - cannot be compiled by copying them out separately.
Put it on the fork branch, when it is officially updated `git rebase` can keep up (followed 55 submissions on 2026-09-20, zero conflicts),
In the future, PR can also be submitted directly to the official. The official version is Apache-2.0, and the changes are left in the fork and the source is clear.

| File | Content |
|---|---|
| [`feetech-adaptation-architecture.md`](feetech-adaptation-architecture.md) | The existing architecture of the official runtime (where the seams are, what each tick does, the boot sequence), the item-by-item differences between the two servos, and the adaptation plan,**`imu_to_dxl` Small board firmware architecture (§4)**, bench acceptance, to-be-checked list, build deployment/strategic relationship/failure mode, review record |

The interface contract of the small board firmware (15-byte blocks, timing, queuing rules, acceptance) is documented separately:[`hardware/imu_to_dxl/bus-protocol.md`](../hardware/imu_to_dxl/bus-protocol.md), supporting tools [`tools/imu200/`](../tools/imu200/)(fake board + test vector + real board acceptance).

How to burn the board and install the official runtime? [No HAT](../docs/hatless-build.md) and [`tools/radxa/`](../tools/radxa/).

The official original text of Feetech protocol and memory table (2026 version snapshot) is at [`docs/feetech-reference/`](../docs/feetech-reference/).

Turn on the servo before moving the code:[`tools/servo-web/`](../tools/servo-web/) It is a web debugging platform connected to the serial port. It can be used for dragging sliders, reading back, guiding registers, and following 3D duck movements. It is used for items 0-8 in the architecture document bench list.
