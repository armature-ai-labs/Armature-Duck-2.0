# Project Research Archive

[Return to homepage](../README.md) · [Document Navigation](README.md) · [English](project-research-archive.en.md)

> Archived from README on 2026-10-25. The following is an early analysis of the upstream XL330 design and the progress of the replication at that time. The size, price, feasibility judgment and to-do list are all retained as original records and do not represent the current status. Please install now with [CAD Repository](https://github.com/fanhao375/microduck-replica-cad), [Assembly BOM](../BOM/README.md)and[Mirror usage instructions](../software/image/flashing-and-first-use.md)Subject to. The reproduction command needs to be run in the root directory of the repository.

## 🔨 Physical progress

> This repository repeatedly emphasizes that "simulated STL is not a printable engineering part".**The build log verifies this sentence.**
> The conclusion will be recorded truthfully, regardless of whether it is positive or negative.

**→ [Build log](../BUILD-LOG.md)**(Mechanical)· **[Debug log](../DEBUG-LOG.md)**(Electrical and Software)· **[Trampling on pit records](../TROUBLESHOOTING.md)**

---

## Exploded view of assembly

![Exploded graph](../assembly-drawings/06_exploded_three-quarter.png)

`assembly-drawings/` There are 7 pictures in total:

| File | Content |
|---|---|
| `01_ Front` `02_ Side` `03_ Back` `04_ three quarters` | Assembly completed, original color |
| **`05_ Exploded View _ Side`** | 15 parts exploded along the kinematic chain, labeled with names and masses |
| **`06_ Exploded View _ three quarters`** | Stereoscopic viewing angle, you can clearly see the mirror image relationship of the left and right legs |
| `07_ Color separation control _ Assembly state` | Completed assembly in the same color as the exploded diagram, for comparison |

## Assembly structure

```
Torso body 199g
├─ Left hip yaw→roll 23g → Left hip roll 6g → Left thigh 48g → Left calf 22g → Left ankle+feet 30g
├─ Root of neck 37g → Neck pitch piece 6g → Head yaw/roll Organization 49g → Head assembly+Beak 189g
└─ Right hip yaw→roll 23g → Right hip roll 6g → Right thigh 48g → Right calf 22g → Right ankle+feet 30g

Complete machine 737.2g   Appearance 144 × 141 × 264 mm
```

The torso weighs almost as much as the head (199g vs 189g) -**The head accounts for a quarter of the entire machine, and the center of gravity is very high**,
This explains why its walking policy is difficult to train.

## Joint parameters

5 degrees of freedom for each leg, 4 for head and neck - **14 controlled**.
Actual installation of the whole machine **15 Dynamixel XL330**: The 15th drives the beak/mandible, moves the passive link, and does not enter the action space.

| Joint | Itinerary |
|---|---|
| `hip_yaw` | -25° ~ +30° |
| `hip_roll` | ±22° |
| `hip_pitch` / `knee` / `ankle` / `head_pitch` | ±90° |
| `neck_pitch` | -90° ~ +60° |
| `head_yaw` | ±170° |
| `head_roll` | ±25° |

## 📋 Bill of Materials (BOM)

**Free Special Edition · Compiled by Mechanical Walker Robo the Mechanical Walker · 2026-10-23: 33 printed items and 23 purchased items.** Contains materials, quantities, price records and purchasing links; XL330's servo and supporting electronic controls need to be verified separately.

**[Online preview](../BOM/README.md)** · **[Download complete Excel](../BOM/assembly-BOM-Mechanical-Walker-Robo-2026-10-23-with-shopping-links.xlsx)**. The version list is also available simultaneously in the CAD repository.

[Early reverse material statistics](../BOM.md)Reserved for historical reference, please see the latest version of the list above for assembly procurement.

## 3D Prints and CAD Assemblies

**Unified to [fanhao375/microduck-replica-cad](https://github.com/fanhao375/microduck-replica-cad) Download.** SolidWorks, STEP, print engineering, assembly BOM and installation instructions are maintained in the same repository.

| Servo version | Print data entry |
|---|---|
| Fit HD-1910 | [Free special edition area](https://github.com/fanhao375/microduck-replica-cad#%E9%A3%9E%E7%89%B9-hd-1910-%E6%89%93%E5%8D%B0%E8%B5%84%E6%96%99) |
| Dynamixel XL330 | [XL330 Edition Zone](https://github.com/fanhao375/microduck-replica-cad#dynamixel-xl330-%E6%89%93%E5%8D%B0%E8%B5%84%E6%96%99) |

This repository is old `print/` Single piece and `cad/` The assembly STL comes from the upstream simulation model and has not been synchronized with physical modifications. It has been removed; these two directories retain download instructions.**Do not mix Fit and XL330 mating parts, and do not use this repository training/web grid for printing.**

For specific file versions, changes and printing methods, please see the corresponding area of the CAD repository. For details, see [Print instructions](../print/README.md). Drawings and instructions by **Mechanical Walker Robo** Modeling organized, see CAD repository for sources and licenses. The assembly process can be compared[Video Tutorial](../README.md#-assembly-videos).

---

## Electronic control scheme deduced from operation time

<div align="center">
  <img src="../assets/hw/01-physical-layout.png" alt="Microduck Overview of electronic control: where are the boards installed?" width="880">
  <br>
  <sub><b>Physical layout of five modules</b> ——The gray dotted box is the physical area, the solid line box is the module, and the red dotted box indicates that it is installed in the shell.<b>Outside</b>.<br>
  <b>orange</b>It is the servo bus (top-down),<b>red</b>Is battery powered (bottom up).<br>
  The most common mistake:<b>The main control, HAT, and camera are all in the head</b>, the camera is about 13 mm from the center of the main control board and there is no joint in the middle——<br>
  So the MIPI cable does not pass through the neck. What really passes through the neck is the servo bus and power supply cable.<br>
  <a href="../docs/hardware-getting-started.md">Complete gallery and explanation →</a> · <a href="../assets/hw/Microduck-hardware-atlas.pdf">Download PDF album (7 images, A3)</a></sub>
</div>


**A 1 Mbps TTL serial bus does it all.**

```
                Radxa Zero 3W (RK3566) · Armbian
                  ├── UART2  1 Mbps TTL Single line half duplex ── 15× XL330 + imu_to_dxl (ID 200)
                  ├── I2C3   400 kHz (pin 3/5) ────── AIC3104@0x18 · ToF@0x29 · BMI088(Not used)
                  ├── I2S3   12.288 MHz ───────────── Audio
                  ├── MIPI CSI ────────────────────── IMX219(I2C@0x10, Turn 90°)
                  ├── Bluetooth ────────────────────────── gamepad / Mobile phone App
                  ├── Wi-Fi ───────────────────────── WebRTC
                  └── USB-C ───────────────────────── Power supply + maskrom
```

| | |
|---|---|
| **Master control** | **Radxa Zero 3W** —— Commercially available module,**Not a custom carrier board** |
| SoC | RK3566, quad-core Cortex-A55, Mali-G52, 0.8 TOPS NPU. Officially announced 1 GB memory / 32 GB storage; buy a replica with 1G or 2G**No eMMC** version + 32 GB microSD card, only go through official channels, see [Electronic control purchase list](../docs/electronics-shopping-list.md#which-configuration-should-i-buy) |
| **Servo bus** | **Single Wire Half Duplex TTL** —— **No** RS-232, **Neither** RS-485. Dynamixel Protocol V2 @ 1 Mbps, go `/dev/ttyS2` |
| **Homemade Board 1** | **`imu_to_dxl` v2** —— An LSM6DSV16X that speaks Dynamixel: bus ID 200, register 124, 12-byte block in**Same time** `sync_read` Read back together with the servo |
| **Homemade Board 2** | **RPI Robot HAT** —— TLV320AIC3104 @ 0x18, a dormant BMI088, and the Stemma socket connected to ToF.**Officially open source**([`elec_RPI_Robot_HAT`](https://github.com/pollen-robotics/elec_RPI_Robot_HAT)) |
| Battery | Sony NP-F550, 2S lithium battery.**No fuel gauge and no ADC** ——The battery voltage is**Read the self-supply voltage reported by the servo**Earned |
| Sensor | LSM6DSV16X IMU · VL53L5CX/L8CX 8×8 ToF · IMX219 (Raspberry Pi Camera v2) |

`imu_to_dxl` This is the most beautiful design in the whole set:**IMU does not go I²C**, instead disguising itself as a Dynamixel slave,
So the attitude data and joint status are returned in the same bus transaction - no second bus is needed, and the host does not need to run attitude fusion.
(The on-chip SFLP block of LSM6DSV16X directly outputs the game rotation quaternion and estimates the gyro zero bias by itself).

**Full details:** [Hardware Solution Reverse](../docs/hardware-teardown.md) · [Quick Hardware Specs Check](../docs/hardware-specifications.md)

---

## Feasibility: Can it be built?

**The whole machine can be reproduced, the problem is the cost, not the technology.** Current status:

| Project | Status |
|---|---|
| Part geometry | ✅ 47 STL |
| Assembly relationship | ✅ Accurate to 0.1mm, pictured |
| Joint axis/stroke | ✅ All 14 |
| Mass / Inertia | ✅ All 15 rigid bodies are available |
| Servo model | ✅ Dynamixel XL330 ×15 → [docs/actuator-selection.md](../docs/actuator-selection.md) |
| Bearing | ✅ Ø22×16×4 and Ø15×10×3 |
| **HAT board** | ✅ **Official KiCad + Gerber + BOM has been open source**, direct proofing → [`elec_RPI_Robot_HAT`](https://github.com/pollen-robotics/elec_RPI_Robot_HAT) |
| **`imu_to_dxl` Board** | ⚠️ Not open source, need to draw by yourself; protocol and register layout have been completely restored → [docs/hardware-teardown.md](../docs/hardware-teardown.md) |
| Master control | ✅ **Radxa Zero 3W, commercially available module**(previously misjudged to be a custom carrier board) |
| **Fastener List** | ✅ Deduced from STL hole position → [docs/fastener-reconstruction.md](../docs/fastener-reconstruction.md) |
| Battery/Sensor | ✅ **NP-F550** 2S, IMX219, VL53L8CX, LSM6DSV16X |
| **Cabling scheme** | ❌ None |
| **Control software** | ✅ The same Radxa Zero 3W as the main control can be used to run directly (Apache-2.0); transplantation is required only when changing the main control |
| **Official Policy ONNX** | ✅ Keep the same hardware and you can use it directly (9 pieces); only retraining is required if the body or electronic control is changed. |

⚠️ **Simulation STL ≠ printable engineering parts.** The simulation only cares about the shape and inertia, and does not guarantee the fit tolerance.
Threaded holes, melt nut seats, and wiring space. If you print directly, you will most likely not be able to install it, and you will need to supplement the engineering details yourself.

💰 **Making it yourself will most likely be more expensive than buying it, but the difference depends on the channel.** 15 XL330 at ROBOTIS International Station approx. **$359**,
US Station **$412**, Europe tax included **€603–629** ——That is, it is possible from "slightly lower than the price of the whole machine" to "far exceeding".
Adding the main control, battery, two boards for proofing and printing consumables will definitely be more expensive. See full pricing [BOM.md](../BOM.md).

## Realistic Path

Give up 100% replica (`imu_to_dxl` Plate and editable mechanical CAD (not open source), changed to**Mechanical copying + self-built electronic control**:

| | Plan |
|---|---|
| Machinery | Arrive [CAD Repository](https://github.com/fanhao375/microduck-replica-cad) Select the model and assembly instructions corresponding to the servo version |
| Servo | XL330 × 15, buy commercially available parts |
| Master control | **Radxa Zero 3W**, commercially available module, the same model as the official one |
| IMU board | Draw it yourself `imu_to_dxl`:LSM6DSV16X + MCU + half-duplex transceiver, protocol has been restored |
| HAT board | **Official Gerber direct proofing**(4-layer board). If you do not want to record, you can omit it entirely, but**Half-duplex direction circuit requires an additional adapter board**, see [Electronic control purchase list](../docs/electronics-shopping-list.md#six-or-two-pcbs) |
| Software | If the main control is the same, the official Rust runtime can be run directly (Apache-2.0) |
| Policy | Official 9 ONNX available; use after changing the hardware [microduck_rl](https://github.com/pollen-robotics/microduck_rl) Retraining |

**The conclusion has been revised from "The machine can be copied, but the electronic control is a hard wall" to "The whole machine can be copied."** ——
The main control is a commercially available module, and the functions and protocols of the self-made board have been completely restored from the source code.
See details [docs/hardware-teardown.md](../docs/hardware-teardown.md).

---

## Three must-step pitfalls

1. **Armbian runs the login console on UART2 by default.** `serial-getty@ttyS2` Occupying the serial port,
   required `systemctl mask` Dropped. Pollen is used `fuser -v /dev/ttyS2` Detected.
2. **i2c3 and FUSB302 compete for pins.** Use pin 3/5 hardware I²C, the price is**USB-C PD negotiation lost**
   (Normal 5V charging still available).
3. **The NPU is turned off before leaving the factory.** Armbian is disabled by default. To run the RKNN model, you must refresh the overlay and restart.

---

## Ecological Navigation

Microduck’s stuff is scattered in multiple organizations on GitHub and HuggingFace.**Official hardware repositorys are particularly vulnerable to leaks**.
[`docs/ecosystem.md`](../docs/ecosystem.md) Bring official repositories, simulators, policy models, data sets, and community projects
"What it is and what it can be used for" are marked one by one.

## In-depth documentation

| Documentation | Content |
|---|---|
| [Fastener pushback](../docs/fastener-reconstruction.md)([English](../docs/fastener-reconstruction.en.md)) | From 47 STL scanning hole features, the M2 screw system and purchase quantity are deduced |
| [Actuator selection](../docs/actuator-selection.md)([English](../docs/actuator-selection.en.md)) | XL330 parameters, BAM M6 configuration, 5 groups of calibration PD, hysteresis modeling;**Why can’t I change to closed-loop stepper? What will happen if I change to STS3215?**(737g vs 2107g actual measurement comparison),**Horizontal comparison of servos of the same level**(including Yushu S288 in-depth evaluation) |
| [**Trampling on pit records**](../TROUBLESHOOTING.md) | **Scan it before getting started** —— Shopping/making boards/flying lines/software/tools, three sentences each: phenomenon, reason, and what to do |
| [**Debug log**](../DEBUG-LOG.md) | **Step by step after getting the goods** ——What parameters should be changed for the servo with ID (including ID comparison table), how to supply power, and the process will be recorded by date later. |
| [**HD-1910 pre-training data list**](../docs/HD-1910-pretraining-data-checklist.md) | **For retraining the algorithm** ——Geometry, mass inertia, joint calibration, servo specifications, IMU installation, some in the repository are all filled out and marked, and the actual test items on the bench are listed and how to measure them. |
| [**No HAT**](../docs/hatless-build.md) | **Is HAT proofing too expensive?** ¥70 buck module + half-duplex adapter board to replace the flying wires, step by step, which step will burn things |
| [**Getting Started with Hardware**](../docs/hardware-getting-started.md) | **Explain clearly one board at a time** ——What do the five modules do? How does the signal flow in a tick? What will change if you take the Feetech route? At the end, there are "Five things to check before replication" |
| [**Quick Hardware Specs Check**](../docs/hardware-specifications.md) | **One page specification sheet** ——System block diagram, chip model, bus parameters, replica list, must-step pitfalls |
| [Hardware Solution Reverse](../docs/hardware-teardown.md) | Complete derivation process and evidence sources ([English](../docs/hardware-teardown.en.md)) |
| [**Electronic control purchase list**](../docs/electronics-shopping-list.md) | **Taobao real link** —— Main control / camera / ToF / power supply / two PCBs / wires and debugging boards, including selection calculation and pit avoidance (2026-09-04 snapshot) |
| [**Machinery Procurement List**](../docs/mechanical-shopping-list.md) | **Taobao real link** —— Bearings / M2 fasteners / hot melt nuts and pressure heads / thread glue / consumables |
| [Community updates](../docs/community-updates.md) | X/GitHub intelligence with external validation, noise and risk warnings |

Quick summary:**The whole machine is M2 screw system**(Ø2.2 via hole ×77 + Ø4.4 countersunk hole ×28 + Ø1.6 tapping bottom hole ×20),
There are about 146 through holes in structural parts; bearings Ø22×16×4 and Ø15×10×3.

---

## Reappearance

```bash
# 1. Pull the upstream for the following assembly drawing generation script (the training project is already in software/training/, No need for this step)
bash scripts/fetch_upstream.sh

# 2. Regenerate assembly drawing
python scripts/render_assembly.py upstream/microduck_rl assembly-drawings

# 3. Export upstream assembly analysis preview (not as a physical printout)
python scripts/export_assembly_stl.py upstream/microduck_rl analysis-output/cad-upstream

# 4. Rescan hole features
python scripts/analyze_holes.py upstream/microduck_rl/src/mjlab_microduck/robot/microduck/assets
```

Dependencies:`mujoco` `numpy` `pillow` `scipy`. Rendering requires an available OpenGL context.

---

## License

- `scripts/`, `software/studio/` code,`software/image/` —— Apache-2.0
- The walking and action models in the reproduced image are not in this repository, and the personal non-commercial license of the model author applies.**Images must not be distributed with paid products**(See[Model Description](../software/image/overlay/usr/share/doc/microduck/model-notes.txt))
- `assembly-drawings/` and retained simulation mesh—— **CC BY-SA-NC 4.0**(Upstream 3D model is CC BY-SA-NC,
  Derivative works based on ShareAlike terms must continue to use the same agreement.**Not for commercial use**)

See details [NOTICE.md](../NOTICE.md). This project is not affiliated with or endorsed by Pollen Robotics.
