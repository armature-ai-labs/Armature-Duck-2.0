# Project progress

**Project**：Microduck replica
**Start**: 2026-08-28
**Historical progress benchmark**:2026-09-03 (Hardware open source status errata: HAT board has officially been open source)
**Repository**: https://github.com/fanhao375/microduck-replica (Public)

> **Model entry update (2026-09-28)**: Structural parts, CAD and printing engineering are unified into [microduck-replica-cad](https://github.com/fanhao375/microduck-replica-cad) Download. Main repository old `print/`, `cad/` STL has been removed, the directory only retains the entry description. The batches and quantities analyzed below are historical records; see the latest physical progress [Build log](BUILD-LOG.md), see version verification [CAD record](docs/CAD-parts-revision-check-20260928.md).

---

## target

Replica of Pollen Robotics **Microduck**(25cm bipedal robotic duck, $399, on sale Christmas 2026).
Official software open source; hardware**Partially open source** —— **HAT board with complete KiCad engineering and production files**
([`elec_RPI_Robot_HAT`](https://github.com/pollen-robotics/elec_RPI_Robot_HAT), Apache-2.0),
But `imu_to_dxl` Boards, editable mechanical CAD, complete machine BOM and assembly documents are not public.

> **Errata 2026-09-03**: Previously recorded as "hardware not open source, no PCB schematic diagram",**Error in judgment**.
> The reason is that only the search `microduck` Main repository, missing the same organization `elec_` Prefixed hardware repository.

This project is released from the official **MJCF simulation model + 47 STL** Determine all the information required for mechanical reproduction.

---

## Current status (2026-09-29)

| link | Confirmed | What else is missing? |
|---|---|---|
| Feetech Machinery | The whole machine has been installed, and the stand up/sit down demonstration was completed on 09-18; the models are unified in the CAD repository | 14 joints tested in this round; mouth ID 29 was excluded according to user requirements and not accepted; the assembly zero position and range still need to be checked joint by joint |
| Armbian and HAT | DHCP repaired personal image is online; HAT has `/dev/ttyS2` Read through joint; Debugbench 0.15.4 deployed | Long-term, motion communication and protection configuration acceptance |
| 50 Hz readback target | 3000 rounds, 14 pieces, 42000 states in total, zero error in this window, actual 46.8664 Hz; keep the original posture and settings | Does not include IMU, inference or action writing; cannot be equivalent to the 50 Hz control loop of the whole machine, and there are still occasional lack of responses in other windows |
| Camera | Correctly arranged official B1 capture 40 frames, 1920×1080 | Armbian configuration retest and sustained frame rate of this project |
| IMU and Rust | 0.2.0 firmware’s Feetech interface has software/simulation test records; Rust `feetech` Fork already has adaptation implementation | The real hybrid bus, response timing and board acceptance of the whole machine have not been completed. |
| Training | HD1910 engineering, M6 parameters and short training checks have been integrated into `software/training` | Local machine calibration, model verification and real machine gait |
| Public image | The old version’s first posting description is changed to `root / 1234`, create duck after wizard; add DHCP repair candidate version | The candidate image is only verified offline, and the new product has not been tested for card burning; the basic image does not have the robot runtime installed. |

Basis:[3000 round test summary](tools/radxa/50Hz-pose-hold-status-20260928.md), [Mirror usage instructions](tools/radxa/image-usage.md), [Camera recording](tools/radxa/camera-debug-log-20260928.md). The next step is to conduct joint-by-joint small-scale verification under physical support conditions, and then complete protection, IMU and runtime access. The following retains the early analysis process, and the completed items and to-dos therein cannot replace the current actual machine acceptance status.

## Historical Analysis Baseline (2026-09-03)

| link | Status | Description |
|---|---|---|
| Part geometry | ✅ Complete | 47 STL |
| Assembly relationship | ✅ Complete | Accurate to 0.1mm, exploded diagram has been produced |
| CAD assembly | ✅ Complete | World transformation has been applied and can be imported directly |
| Joint parameters | ✅ Complete | Axes and travel of 14 controlled joints |
| Mass inertia | ✅ Complete | 15 rigid bodies |
| Fastener List | ✅ Complete | Hole feature inversion, M2 system |
| Actuator selection | ✅ Complete | XL330 ×15, BAM M6 parameters |
| Bearing specifications | ✅ Complete | Ø22×16×4, Ø15×10×3 |
| **Electronic control solution** | ✅ Complete | Complete restoration from Rust source code, see "Batch 6" |
| Main control selection | ✅ Complete | **Radxa Zero 3W commercially available module**, non-customized carrier board |
| **HAT board** | ✅ Officially open source | KiCad + Gerber + BOM + patch coordinates, direct proofing (4-layer board) |
| **`imu_to_dxl` Board** | ✅ Self-painted (not proofed) | There are no public projects on the entire network; the chip/address/protocol has been completely restored, and this repository provides schematic + PCB |
| **Cabling scheme** | ❌ missing | No official information |
| **Control software** | ✅ Available | If the main control is the same, the official Rust runtime will run directly; transplantation is required when changing the main control. |
| **Policy retraining** | ✅ Optional | If the hardware is the same, the official 9 ONNX can be used directly; retraining is required only if the body/electronic control is changed. |

---

## Completed

### Batch 1 · Data exploration

- ~~Confirm **Microduck hardware is not open source**~~: `microduck` The repository is all Rust software,
  `docs/` The next 5 subdirectories are all software documents, and none can be found in the entire database. `.stl/.step/.f3d/bom` File
  —— **This conclusion is wrong**(Corrected on 2026-09-03). Only the main repository was checked, not those under the same organization. `elec_` prefixed
  Hardware repository;**HAT board in [`elec_RPI_Robot_HAT`](https://github.com/pollen-robotics/elec_RPI_Robot_HAT)
  It is completely open source**(Apache-2.0, with KiCad + Gerber + BOM + patch coordinates).
  Lesson: When judging "whether a certain part of a project is open source", you must search**Entire Organization**, you can’t just look at the main repository.
- Confirm **`microduck_rl` 47 STL + full MJCF**, which is the only geometric source
- Confirm **3D model license is CC BY-NC-SA**(non-commercial), code is Apache-2.0
- Open Duck Mini v2 route excluded (see Decision Record)

### Batch 2 · Assembly Drawing

- Off-screen rendering with MuJoCo, white skybox, 1600×2100
- 4 regular views + 2 exploded views + 1 color separation view
- The explosion map is offset step by step along the kinematic chain (48mm per step), the closer to the end of the chain the farther it is exploded
- I implemented the projection of world coordinates → pixels, which is used to draw annotation leads and avoid typesetting.
- Output:`assembly-drawings/`(7 pictures), script `scripts/render_assembly.py`

### Batch 3 · CAD Assemblies

- The 47 upstream STLs are all**Part’s own coordinate system**, if imported directly into CAD, everything will be piled at the origin.
- Get the world transformation of each geom from MJCF, apply it and export it by rigid body grouping
- Output:`cad/` —— Complete machine single file (796792 triangles) + 15 parts, unit mm
- Measured appearance of the whole machine **144 × 141 × 264 mm**(consistent with the official nominal 25cm)
- Script `scripts/export_assembly_stl.py`

### Batch 4 · Fastener Reverse Push

- Wrote hole feature identification: welding vertices → building patch adjacency graph → cutting smooth curved patch according to dihedral angle 35°
  → Each piece of fitting cylinder (axis = normal covariance minimum eigenvector) → Project the fitting circle to find the diameter
  → Identify holes/bosses according to normal direction
- It takes 2.5 seconds to scan 47 parts
- Output:`docs/fastener-reconstruction.md`, `docs/hole_analysis.json`, `scripts/analyze_holes.py`

### Batch 10 · English documentation

- Background: The awesome list is specially marked with "In Chinese"; traffic data shows Google only 5 times
  And Bing 132 times, the English circle basically didn’t come in
- Prioritize according to the number of visits, turn first `hardware-teardown.md`(2nd, 84th visit to the site),
  because it is**Unique content across the entire network** — 3D anatomy page by HF employee @mishig25 (36,000 views)
  The layer of "what does the whole machine look like" has been covered, and the specification documents overlap with it, while the chip address, bus protocol,
  12-byte data block layout. These are only available in this repository.
- Output:`docs/hardware-teardown.en.md`(line 426) + `docs/actuator-selection.en.md`(line 459),
  All linked to the Chinese version
- The document index of the English README is changed to use 🇬🇧 to mark which ones have English versions.

### Batch 9 · Actuator Selection Analysis

- Answer two high-frequency questions: Why use a servo instead of a closed-loop stepper? Can the mechanical parts be replaced with a cheaper STS3215?
- **Hard data comparison**: Same as 15 rigid body bipedal duck, XL330 version **737.2 g** vs STS3215 version **2107.1 g**,
  2.86 times worse - Open Duck Mini v2 is the "STS3215 answer" (42cm / 2.1kg)
- **Actuator parameter comparison**:kp difference is 32×, forcerange difference is 3.5×, damping and frictionloss are each 11× difference,
  armature difference 15.5× —— each item is an order of magnitude different
- Counter-intuitively found: the backlash of XL330 modeling is larger (±1.0° vs ±0.5°)
- Conclusion:**No middle way** ——Keep XL330 (servo ¥4500) or replace with STS3215
  (equivalent to doing Open Duck Mini v2)
- **Supplementary horizontal comparison of servos of the same level**：Feetech STS3032 (20 g / 23.2×12.1×28.5 mm / 0.44 N·m /
  4.8–6 V) is smaller than XL330 and has the same weight, but has about 85% of the torque (same voltage caliber) and an upper voltage limit of 6 V;
  SCS0009 only 11 g but only 0.23 N·m (used by Pollen himself on the Amazing Hand)
- Conclusion: The gap is clearly "18–20 g / ≥0.9 N·m / 7.4 V / bus", and currently only Robotis meets it
- **In-depth evaluation of Yushu S288**(Read through the official 11-page manual): 19.5 g / 34×20×23 mm /
  **Reduction ratio 288.35:1 is exactly the same as XL330** / M2 fixed / single wire half duplex - almost mechanically equivalent
- Two substantial upgrades to the S288:**Impedance control**(τ = τ_ff + k_p·Δp + k_d·Δω) and
  **Output encoder**(OutPos 13-bit) - The latter directly eliminates the entire complexity of hysteresis modeling
- Three hard constraints for the S288: voltage 12.6 V (3S) vs Microduck’s 7.4 V (2S);
  The bus address space is only 0~14 and cannot accommodate the 16th device (IMU must use separate SPI);
  **Questionable moment labeling**(Both interpretations of the rotor end/output end make no sense), four questions for verification from the manufacturer have been listed
- Output: Rewrite `docs/actuator-selection.md`(106 → 424 lines)

### Batch 8 · X Community Intelligence & External Validation ⭐

- Read X public posts through opencli’s twitter read command (search / thread)
- **Core harvest: The reverse conclusion has been externally and independently verified.** — Hardware Teardown by @tspy (169 likes)
  Independently listed Radxa ZERO 3W / RK3566, exactly the same as this repository
- Record popularity data: the three official tweets have a total of about 8.6 million views; GitHub increased 3.7 times in three days
- Record the secondary developments that the community has made (R2D2 speech synthesis, laser pointer tracking, somersaults, break dancing)
- **Identify and label noise**: A large number of meme coins are gaining popularity; "Microdino" is checked in the reply area
  Riddled with scam accusations and vague CAD issues,**Determined as untrustworthy and will not be quoted.**
- Clarify a premise:**As of 8/31, there is no physical product on the market.**, all public teardowns are reasoning rather than physical teardowns
- Output:`docs/community-updates.md`(line 150)

### Batch 7 · Official specification cross-validation + community updates

- Officially released on 2026-08-27, announcing some specifications; reverse engineering results with this repository**item by item comparison**
- Mutual confirmation: RK3566 / NP-F550 / 8×8 ToF / Width 140mm All aligned
- Official supplement: RAM 1GB + 32GB eMMC (**It is the SKU of Radxa Zero 3W, which reversely supports the main control judgment.**; There is no supporting evidence in the source code, it is recommended to reproduce 2G/16G),
  NPU 0.8 TOPS, NFC dual antenna
- Reverse unique: main control model, main bus scheme, all chip addresses and protocols
- **A contradiction found**: Officially marked 2 IMUs, only 1 is in use in the source code (BMI088 marked dormant)
- Documenting the official open source position: Pollen explicitly asks the media**No**Call it "open source hardware" (but add "for now")
- Record three unanswered issues in the community (#175 STEP / #173 Print source file / #174 Power board schematic diagram)

### Batch 6 · Hardware Solution Reverse ⭐

- Idea:**To drive real hardware at runtime, the device path, I2C address, register offset, and
  Baud rates and protocols – the code is the specification**
- from `duck-control/src/{model,imu,bus}.rs`, `deploy/*.dts`, `deploy/robotd.toml`,
  `tof/`, `mediad/` Digging out the complete electronic control scheme item by item
- Output:`docs/hardware-teardown.md`(394 lines, complete derivation) + `docs/hardware-specifications.md`(270 lines, quick one page)

### Batch 5 · Actuator Selection

- Clean up BAM M6 configuration, three-term domain randomization range, hysteresis encoder modeling
- Extraction `joints_properties.xml` 5 sets of BAM measured and calibrated native PD parameters
- Output:`docs/actuator-selection.md`

---

## Key findings

1. **The whole machine is M2 screw system.**
   Ø2.2 via hole ×77, Ø4.4 countersunk hole ×28, Ø1.6 tapping bottom hole ×20.
   Ø2.2 and Ø4.4 appear in pairs = via + counterbore combination of M2 hexagon socket head.
   Cross-validation:`xl330.stl` It is Ø2.0×4 + Ø1.6×8, consistent with the M2 mounting hole of XL330.
   Structural component vias approx. **146**.

2. **It’s 15 servos, not 14.**
   `xl330` The grid is referenced in the overall MJCF **15 times**. 14 strategic action spaces
   (left leg 5 + neck 4 + right leg 5), 15th drive beak/jaw, go `passive_*` Connecting rod.
   This is consistent with the official README's "15 servos" - just counting the joint list will miss out.

3. **The head accounts for a quarter of the weight of the entire machine.**
   The trunk is 199g, the head assembly is 189g, and the whole machine is 737g. The center of gravity is very high,
   This explains why its walking policy is difficult to train.

4. **Hysteresis modeling is a key detail of sim2real.**
   Real servo magnetic encoder in gear gap**Output side**, the firmware position loop is closed at
   `Main joint angle + Backlash angle` Up; the measured position of the servo when idling in the dead zone remains unchanged, and the PD error also remains unchanged.

5. **Making it yourself is more expensive than buying it.**
   15 XL330 ranging from $359 (ROBOTIS International) to €629 (MyBotShop) by channel,
   That is, from slightly less than to much more than the $399 price of the whole machine. See BOM.md for verified prices.

6. **⭐ The main control is a commercially available module, not a customized carrier board - the previous judgment was wrong.**
   (Added on 2026-08-31: This conclusion has been independently disassembled and verified by @tspy on X)
   Hardcoded in the device tree `compatible = "radxa,zero-3w", "rockchip,rk3566"`,
   Just what you can buy on the market **Radxa Zero 3W**(Pi Zero form, 65×30mm, consistent with STL).
   This directly overturns the conclusion that "electronic control is a hard wall".

7. **The IMU is hung on the Dynamixel bus and does not use I2C.**
   Homemade `imu_to_dxl` v2 board: LSM6DSV16X, bus ID 200, register 124, 12-byte block
   (gyro 6 bytes + SFLP quaternion fp16 6 bytes). and 15 servos in**The same sync_read**
   Read back, zero extra bus overhead, the host does not need to run attitude fusion.

8. **No fuel gauge, no ADC.**
   The battery voltage directly reads the servo's own supply voltage reported through Dynamixel.
   So 6.6–8.2V is the “available range with load” rather than the battery range. When replication**No need to design any battery monitoring circuit**.

---

## Decision Record

| Decision | Conclusion | Reason |
|---|---|---|
| Microduck or Open Duck Mini v2 | **Make a Microduck** | The user explicitly wants Microduck itself. Open Duck Mini v2 is fully open source (complete with BOM/CAD/STL/assembly guide), but it is another robot |
| Is the repository public or private? | **Public** | User selection. CC BY-NC-SA allows reposting, and has been equipped with signature, agreement, and non-commercial statement |
| Whether to package the 6 upstream repositorys together | **Not packed** | Analysis script usage `scripts/fetch_upstream.sh` Get the upstream. 2026-09-04 once provided `print/` STL copy; removed on 2026-09-28 to avoid accidental typing, and model downloads are directed to the CAD repository. Sources and licenses for training projects see also `software/training/UPSTREAM.md`. |
| License | **Dual Agreement** | `scripts/` Original → Apache-2.0;`assembly-drawings/` `cad/` It is a derivative work of CC BY-SA-NC → Use the same license under ShareAlike |
| What to do when encountering the PCB wall? | **Mechanical copying + self-built electronic control** | 100% impossible to reproduce. Users said that they can make PCB by themselves, so this path is feasible. |

---

## Early pending archive (the following is the historical status)

### High priority
- [x] **Painting `imu_to_dxl` Board** —— **Schematic and PCB are complete**(2026-09-07).
      STM32G031F8P6 + LSM6DSV16X + SN74LVC2G241 Half-duplex buffering;
      45 × 22 mm Double-layer board, whole bottom layer GND, 22 All networks available, DRC 0 Violation.
      **No proofing, no physical verification** → [Engineering and review results](hardware/imu_to_dxl/)
- [ ] **`imu_to_dxl` Proofing verification** —— Before placing an order, run device standardization and review screen printing;
      Connector height (straight plug 8 mm vs Trunk cavity) required STEP Confirm in assembly
- [x] ~~**PCB frame reverse push**~~ —— **Canceled**:Official KiCad Engineering and Gerber directly provide accurate frame,
      Holes and connector openings, no need to STL Backward
- [ ] **Decide whether to use HAT board or not** ——If you don’t want recording/speaker, you can omit it completely.
      ToF Hang directly i2c3, Ready-made power supply UBEC

### Priority Medium
- [x] ~~English culture~~ **Completed**：Hardware solution reverse engineering/actuator selection/fastener reverse engineering, all three copies in English,
      Add README Total 4 bilingual.`community-updates.md` with `PROGRESS.md` Do not turn over ——
      The former is timely and will expire, while the latter is an internal progress
- [ ] `hardware-specifications.md` Not turning it over yet - it has a high degree of overlap with the content of @mishig25's 3D Anatomy Space
- [ ] **STL printability check** —— Verify whether the 47 meshes are watertight and have non-manifold edges,
      Determine whether it can be sliced directly
- [ ] **Printing process evaluation** ——The simulation grid has no fit tolerance, and it is necessary to evaluate which holes need to be increased.
      Which sides need support
- [ ] **Trace channel analysis** —— Reverse the traversable line path from the internal cavity of the assembly

### Priority low
- [ ] **Control software solution** ——Rust runtime binding RK3566, evaluating porting costs
      vs use Python Rewrite control loop
- [ ] **Policy retraining** ——The official ONNX is invalid after replacing the electronic control and needs to be used `microduck_rl` Retraining
      (required CUDA GPU, Or use `--hf-jobs` running on HuggingFace Up)

---

## Risks and Known Limitations

1. **Simulation STL ≠ printable engineering parts.** The simulation only guarantees the shape and inertia, but does not guarantee the fit tolerance.
   Threaded holes, hot melt nut seats, wiring space. If you print it directly, you will most likely not be able to install it.
2. **Fasteners are reversed, not from the drawing.** The screw length is calculated based on the hole depth, which is a range and not an actual measured value.
   Print shrinkage also changes the actual aperture diameter (Ø2.2 on FDM is typically 0.1–0.3mm smaller).
3. **`imu_to_dxl` The board needs to be painted by yourself.** There are no public projects in the entire network, and we can only design them according to the original protocol.
   (HAT board is officially open source, including Gerber,**Does not constitute blocking**.)
4. **Official policies cannot be migrated.** After replacing the electronic control, all 9 ONNXs have failed and must be retrained.
5. **Non-commercial restriction.** All geometry-derived content is subject to CC BY-SA-NC and may not be used in commercial products.

---

## File index

| path | Content |
|---|---|
| `README.md` | Project overview, assembly structure, joint parameters, feasibility analysis |
| `PROGRESS.md` | This document |
| `NOTICE.md` | Signature and Source |
| `assembly-drawings/` | 7 assembly drawings |
| `cad/`, `print/` | CAD repository download entrance; old STL and comparison table have been removed, historical analysis output can be traced from Git history |
| `docs/fastener-reconstruction.md` | M2 screw system, purchase quantity, bearing specifications |
| `docs/actuator-selection.md` | XL330 parameters, BAM M6, 5 groups of calibration PD, hysteresis modeling |
| `docs/hardware-specifications.md` | One-page hardware specification sheet |
| `docs/hardware-teardown.md` | Complete derivation and evidence of electronic control scheme |
| `docs/community-updates.md` | X/GitHub Intelligence, External Validation, Noise and Risk |
| `docs/hole_analysis.json` | Hole scan raw data |
| `scripts/` | Pull upstream / render / export CAD / scan holes, 4 scripts |
