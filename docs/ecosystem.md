# Microduck ecological navigation

**Translated reference** · [English](ecosystem.en.md)

Microduck’s stuff is scattered in several organizations on GitHub and three resource types on HuggingFace.
**Official hardware repositories are especially vulnerable to being missed**(not in the main repository, the prefix is `elec_`).

This index explains everything clearly**What is it and what can it be used for?**. Data as of **2026-09-04**, the number of stars will change.

---

## 1. Official repository (pollen-robotics)

### Core two

| Repository | Star | Permission | What is this |
|---|---|---|---|
| [**microduck**](https://github.com/pollen-robotics/microduck) | 6982 | Apache-2.0 | **Onboard runtime**. All software written in Rust and running on the robot: 50Hz control loop, updater, BLE, camera/WebRTC, ToF, voice. If you want to read the hardware specifications, check here - the device path, I²C address, and registers are all written in the code. |
| [**microduck_rl**](https://github.com/pollen-robotics/microduck_rl) | 1668 | Apache-2.0 | **Reinforcement Learning Training Environment**(based on mjlab).**47 STL and full MJCF here**, is the only source of all geometric information |

### Hardware (two easily missed)

| Repository | Star | Permission | What is this |
|---|---|---|---|
| [**elec_RPI_Robot_HAT**](https://github.com/pollen-robotics/elec_RPI_Robot_HAT) | 15 | Apache-2.0 | ⭐ **Complete open source project for HAT board**. KiCad 9 schematic diagram and PCB, Gerber, BOM, patch coordinates, STEP, full set of device manuals.**You don’t need to draw this board yourself, download it `production/` Direct proofing**(4-layer board) |
| [**lib_KiCAD**](https://github.com/pollen-robotics/lib_KiCAD) | 3 | — | Pollen's KiCad symbol/footprint/3D model library.**You must install the above project before opening it**, otherwise an unresolved symbol |

> Many people think that “Microduck hardware is not open source”——**The HAT board is actually open source**, just not in the main repository.
> What is really not disclosed is `imu_to_dxl` Board, editable mechanical CAD and complete machine BOM.

### Matching

| Repository | Star | What is this |
|---|---|---|
| [rustypot](https://github.com/pollen-robotics/rustypot) | 56 | Dynamixel communication library (Rust). Use it to talk to the servo during operation.`xl330.rs` Here is the complete register table |
| [microduck-gst-plugins](https://github.com/pollen-robotics/microduck-gst-plugins) | 13 | Precompiled aarch64 GStreamer plugin: Rockchip MPP hardware encoder + WebRTC |
| `duck_detector` | — | ⚠️ **Private**(404). The training repository of the NPU detection model, which is referenced in the official documentation but cannot be accessed externally. |

---

## 2. HuggingFace

### Simulator and Visualization

| Name | ♥ | Description |
|---|---|---|
| [**pollen-robotics/microduck-simulator**](https://huggingface.co/spaces/pollen-robotics/microduck-simulator) | **374** | ⭐ **Official web simulator, you can play it just by opening it**, no need to install anything. If you want to feel it first, start here |
| [mishig/microduck-anatomy](https://huggingface.co/spaces/mishig/microduck-anatomy) | 6 | Visualization of structural anatomy by HF staff |
| multimodalart/microduck-ar | 1 | AR View |
| AlexWortega/microduck-vla-simulator | 0 | VLA (Visual-Language-Action) Simulation |

### Policy Model

| Name | ♥ | Description |
|---|---|---|
| [**pollen-robotics/microduck-policies**](https://huggingface.co/pollen-robotics/microduck-policies) | 8 | ⭐ **Official 9 ONNX Strategies**. The same hardware can be used directly without retraining. |
| [RemiFabre/microduck-flamingo-cycle](https://huggingface.co/RemiFabre/microduck-flamingo-cycle) | 21 | Posted by Rémi himself, standing on one leg cycle |
| RemiFabre/microduck-rough-walk-e / -g | 1 | Walking on rough ground |

The community also has a number of action strategies:`happy-hop`(jump),`polite-bow`(Bow),`moonwalk-backward`(moonwalk),
`beak-throw`(throwing objects with beak),`electric-slide`, `swing`(swing),`stilts`(stilts),`running`.

> The upstream gave `uv run publish` A command to send your trained strategies directly to the Hub.

### Dataset (only recently started to appear)

| Name | Update | Description |
|---|---|---|
| [craigm26/microduck-stairs-challenge](https://huggingface.co/datasets/craigm26/microduck-stairs-challenge) | 09-02 | Stair climbing challenge |
| craigm26/microduck-ball-challenge | 09-02 | Chasing the ball |
| allen73/microduck-trajectory-dataset | 09-02 | Trajectory data |
| devorah-ai-2026/microduck-locomotion-dataset-v1 | 09-03 | Sports data |
| pngwn/microduck-detection-dataset | 09-03 | Target detection |
| craigm26/microduck-policy-golden-vectors | 08-31 | Golden Vectors for Policy Regression Testing |

> The dataset appears in early September and is the community**From "playing" to "training"**signal.

---

## 3. Community projects

### Tools and Frameworks

| Repository | Star | What is this |
|---|---|---|
| [rokbenko/quackd](https://github.com/rokbenko/quackd) | 139 | Connect a brain to a small robot and use natural language to command Microduck / Open Duck Mini |
| [jonathanhawkins/microduck-lab](https://github.com/jonathanhawkins/microduck-lab) | 73 | **Training RL policies on a regular Mac, no CUDA required** |
| [joeynyc/awesome-microduck](https://github.com/joeynyc/awesome-microduck) | 67 | English awesome list |
| [craigm26/duckkit](https://github.com/craigm26/duckkit) | 6 | Pure Swift implementation, true policy and true kinematics |
| [aj-dev-smith/microduck-mcp](https://github.com/aj-dev-smith/microduck-mcp) | 2 | Driver emulator with MCP client |

### Training and Simulation

| Repository | Star | What is this |
|---|---|---|
| [Vottivott/microduck-playground](https://github.com/Vottivott/microduck-playground) | 14 | Reproducible RL experiments, strategies, and simulation assets |
| [kabilankb/isaaclab-microduck](https://github.com/kabilankb/isaaclab-microduck) | 6 | Isaac Lab 3.0 / Newton MJWarp environment |
| [Macmachi/microduck-rl-genesis](https://github.com/Macmachi/microduck-rl-genesis) | 2 | Genesis port,**Training on AMD graphics cards** |
| [AlexBodner/microduck-tracking](https://github.com/AlexBodner/microduck-tracking) | 12 | Multiple target tracking |
| [ftservo/ftservo-bam](https://gitee.com/ftservo/ftservo-bam)(Gitee, Feetech official) | — | Freeter derivative of Rhoban/BAM (Apache-2.0): New **HD-1910** BAM parameters (m1~m6) and specialized control models, as well as HD-1910 / STS3215 data recording scripts. See the comparison with Lu Wu 1910 M6[Parameter source description](HD-1910-M6-parameter-origins.md#feetech-official-hd-1910-bam) |

### Reproduction and Hardware

| Repository | Star | What is this |
|---|---|---|
| **This repository** | 414 | Assembly analysis + electronic control reverse engineering; models and printed files are unified in the CAD repository |
| [IronSpiderMan/MicroDuckModels](https://github.com/IronSpiderMan/MicroDuckModels) | 30 | **Chinese**. Three.js web 3D previewer, interactive viewing at kinematic level |
| [ScrapMeta/microduck-diy](https://github.com/ScrapMeta/microduck-diy) | 16 | **Chinese**. Record of "One Month Hand Rub Challenge" |
| [SaberOnGo/open-microduck](https://github.com/SaberOnGo/open-microduck) | 7 | Chinese and English bilingual hardware documentation (**Currently only documentation, no PCB files**) |
| [boris721/microduck-3d](https://github.com/boris721/microduck-3d) | 6 | STL + MJCF extracted from upstream |
| [Rhoban/microban](https://github.com/Rhoban/microban) | — | ⭐ **Not a Microduck, but using the same HAT**. 19×XL330 + Pi Zero 2W feet,**Full disclosure of BOM and assembly guide available**(about $567), worth comparing when purchasing |

### Historical clues

| Repository | Description |
|---|---|
| [TommyZihao/microduck_runtime](https://github.com/TommyZihao/microduck_runtime) | **Public image of prototype runtime**. Original repository `apirrone/microduck_runtime` Private. One thing is recorded in it:**The prototype uses BNO055 for I²C**, not now `imu_to_dxl` Board |

---

## Where to start

| What do you want to do? | Where to go |
|---|---|
| Feel it first | [Official web simulator](https://huggingface.co/spaces/pollen-robotics/microduck-simulator), open it and you can play |
| See what it looks like and how to install it | [CAD Repository Models and Installation Instructions](https://github.com/fanhao375/microduck-replica-cad); The assembly rendering of this repository is only for reference for upstream analysis. |
| Print parts | [CAD Repository](https://github.com/fanhao375/microduck-replica-cad); [Version prompt](../print/README.md) |
| Understand electronic control | This repository [`docs/hardware-teardown.md`](hardware-teardown.md) |
| Make HAT board | [`elec_RPI_Robot_HAT`](https://github.com/pollen-robotics/elec_RPI_Robot_HAT) of `production/`, don’t forget to install it first `lib_KiCAD` |
| Teach yourself strategies | [`microduck_rl`](https://github.com/pollen-robotics/microduck_rl); Use it if you don’t have an N card. [microduck-lab](https://github.com/jonathanhawkins/microduck-lab) |
| Read hardware specifications | [`microduck`](https://github.com/pollen-robotics/microduck) Source code—— **Code is specification** |
