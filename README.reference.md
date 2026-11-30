# Armature Duck 2.0 (Indie Duck)

[![Quick Start Guide](https://img.shields.io/badge/Guide-Getting%20Started-blue)](GETTING_STARTED.md)
[![Hardware BOM](https://img.shields.io/badge/Hardware-Electronics%20BOM-brightgreen)](BOM/Microduck_Replica_Electronics_BOM.xlsx)

**Translated reference** · [English](README.md)

Based on [Pollen Robotics Microduck](https://pollen-robotics.com/microduck/) A third-party complete machine replica project, providing information from procurement, printing, assembly to calibration, control and training. Equipped with a new English/internationalized Web central control console and a complete electronic bill of materials.

> 🚀 **Beginner's Guide: View [Quick Start Guide (GETTING_STARTED.md)](GETTING_STARTED.md) Learn the complete process of assembling and configuring an Indie Duck from scratch!**


## Download the image according to the motherboard

Let’s look at the motherboard silk screen first.**Radxa ZERO 3W** and **Radxa Cubie A7Z** Use different images, please check the download page and the complete model number on the motherboard before burning the card.

| Motherboard | Mirror download | first use |
|---|---|---|
| **Radxa ZERO 3W** | [ZERO 3W · 20261112 RC4 test image](https://github.com/fanhao375/microduck-replica/releases/tag/microduck-replica-image-zero3w-20261112-rc4) · [Old version official image](https://github.com/fanhao375/microduck-replica/releases/tag/microduck-replica-image-20261027) | [ZERO 3W programming and network configuration](software/image/flashing-and-first-use.md) |
| **Radxa Cubie A7Z** | [Cubie A7Z preview image](https://github.com/Liangjin5437/microduck-replica/releases/tag/a7z-duck-image-20261109-preview1) | [A7Z programming and network configuration](radxa-cubie-a7z/image/README.md) |

**The Feetech HD-1910 version has completed the actual machine verification: standing, walking, rolling forward and getting up have all passed.** Main line use **15 pcs Feetech HD-1910 servos**, provides programmable**Replicate image**and **Microduck Studio web control**, complete network configuration, calibration and remote control through mobile phone or computer browser.

**The first start-up process has been run on the real machine:** Burn image → Hotspot configuration → Servo and IMU calibration → Equipped with handle, test emergency stop → Stand and walk.[View actual machine verification records](docs/update-history.md#latest-updates)

## What the duck looks like now

**2026-10-24 · Real machine motion verification passed**: The two real-life videos below show rolling forward and then getting up and walking on the table.

<table>
<tr>
<th align="center">Forward roll and stand up</th>
<th align="center">Desktop walking</th>
</tr>
<tr>
<td align="center" valign="middle"><a href="assets/demos/2026-10-24-roll-and-rise.mp4"><img src="assets/demos/2026-10-24-roll-and-rise.gif" alt="The actual machine completed the forward roll and then stood up again." width="260"></a></td>
<td align="center" valign="middle"><a href="assets/demos/2026-10-24-walking.mp4"><img src="assets/demos/2026-10-24-walking.gif" alt="Free special duck walking on the table" width="400"></a></td>
</tr>
<tr>
<td align="center"><a href="assets/demos/2026-10-24-roll-and-rise.mp4">Full MP4 · About 8 seconds</a></td>
<td align="center"><a href="assets/demos/2026-10-24-walking.mp4">Full MP4 · About 6 seconds</a></td>
</tr>
</table>

The animation is a silent preview, and the MP4 retains the complete picture and sound.

**[Download the image according to the motherboard](#download-the-image-according-to-the-motherboard)** · **[First Time User Guide (PDF/Web)](docs/first-use-guide/README.md)** · **[CAD and prints](https://github.com/fanhao375/microduck-replica-cad)** · **[Assembly Tutorial](#-assembly-video-tutorial)** · **[BOM purchasing list](BOM/README.md)** · **[Hardware Engineering](hardware/README.md)**

---

### Applicable version

- **Fit HD-1910 + Radxa Zero 3W**: Use the repository image and Studio web control.
- **Fit HD-1910 + Radxa Cubie A7Z (Preview)**: [Adaptation source code and instructions](radxa-cubie-a7z/README.md) · [Download the image according to the motherboard](#download-the-image-according-to-the-motherboard). Please see the release page for the actual machine acceptance range of the preview image.
- **Dynamixel XL330**: Provides corresponding CAD and assembly data, and requires the use of matching operating software.

[Select printouts and purchase lists](#printouts-and-purchase-lists) · [View detailed comparison of servos](docs/actuator-selection.md)

---

## Communication group

Someone is doing the same thing, and they have formed a WeChat group to discuss the replication progress, pitfalls encountered, and component procurement.

Below is**Duck Replica Group 16**QR code (the WeChat group cannot be scanned to join after it reaches 200 people).

<div align="center">
  <img src="assets/wechat-group-16.png" alt="Duck Replica Group 16 WeChat QR code" width="280">
  <br>
  <sub><b>Duck Replica Group 16 · The QR code is valid until 2026-11-20</b>(WeChat group code automatically expires within 7 days)<br>
  Expired, please open one. <a href="https://github.com/fanhao375/microduck-replica/issues">issue</a> Just tell me and I will replace it with a new one</sub>
</div>

---

## 📺 Assembly video tutorial

**[Bilibili Collection "MicroDuck Installation Tutorial from Scratch"](https://space.bilibili.com/312747174/lists/9279084?type=season)** — Author of CAD drawings and assembly BOMs **Mechanical Walker Robo** Recorded, starting from the parts list, one component per assembly. There are 8 episodes in total, 6 episodes have been updated as of 2026-10-12:

On the right side of the episode directory is the author’s account, in order **Bilibili, Xiaohongshu, Douyin**, you can scan the code or click on the picture to enter.

<table>
<thead>
<tr><th>set</th><th>Content</th><th nowrap>Duration</th><th>Station B</th><th>Little Red Book</th><th>TikTok</th></tr>
</thead>
<tbody>
<tr>
<td nowrap><a href="https://www.bilibili.com/video/BV1RoHX68EFV/">Episode 1</a></td><td width="260"><a href="https://www.bilibili.com/video/BV1RoHX68EFV/">Parts and Accessories List</a></td><td nowrap>1:32</td>
<td rowspan="6" align="center" valign="middle" width="210"><a href="https://space.bilibili.com/312747174"><img src="assets/social/bilibili-qr.jpg" alt="B Station: Mechanical Walker Robo" width="200"></a><br><sub><b>Mechanical Walker Robo</b><br>UID 312747174</sub></td>
<td rowspan="6" align="center" valign="middle" width="210"><a href="https://www.xiaohongshu.com/user/profile/5ad950114eacab046016f038"><img src="assets/social/xiaohongshu-qr.jpg" alt="Little Red Book: Mechanical Walker" width="200"></a><br><sub><b>Mechanical Walker</b><br>Xiaohongshu number 270594280</sub></td>
<td rowspan="6" align="center" valign="middle" width="210"><a href="https://www.douyin.com/user/MS4wLjABAAAArLa_6yE3GE-AoRURoQnIHdbbI7yM-GHhzlgLZ-XbeYE"><img src="assets/social/douyin-qr.jpg" alt="Douyin: Mechanical Walker Robo" width="200"></a><br><sub><b>Mechanical Walker Robo</b><br>Douyin account 1852366168</sub></td>
</tr>
<tr><td nowrap><a href="https://www.bilibili.com/video/BV1Xppb6tECr/">Episode 2</a></td><td><a href="https://www.bilibili.com/video/BV1Xppb6tECr/">Calf installation</a></td><td nowrap>2:21</td></tr>
<tr><td nowrap><a href="https://www.bilibili.com/video/BV1ycpb6yEwB/">Episode 3</a></td><td><a href="https://www.bilibili.com/video/BV1ycpb6yEwB/">Thigh installation</a></td><td nowrap>5:13</td></tr>
<tr><td nowrap><a href="https://www.bilibili.com/video/BV1Kwpg6wE9G/">Episode 4</a></td><td><a href="https://www.bilibili.com/video/BV1Kwpg6wE9G/">Torso Assembly Installation</a></td><td nowrap>2:29</td></tr>
<tr><td nowrap><a href="https://www.bilibili.com/video/BV1EEpg6nEkD/">Episode 5</a></td><td><a href="https://www.bilibili.com/video/BV1EEpg6nEkD/">Neck Mount</a></td><td nowrap>0:40</td></tr>
<tr><td nowrap><a href="https://www.bilibili.com/video/BV1aKpE6hEzj/">Episode 6</a></td><td><a href="https://www.bilibili.com/video/BV1aKpE6hEzj/">Head installation</a></td><td nowrap>5:50</td></tr>
</tbody>
</table>

### Printouts and purchase lists

First select the printing data according to the servo version, and then prepare the corresponding purchased parts.

| Information | Applicable version | Entrance |
|---|---|---|
| **Prints and CAD** | **Fit HD-1910** | [Enter the Free Special Edition area](https://github.com/fanhao375/microduck-replica-cad#%E9%A3%9E%E7%89%B9-hd-1910-%E6%89%93%E5%8D%B0%E8%B5%84%E6%96%99): Print project, CAD source files and update instructions |
| **Prints and CAD** | **Dynamixel XL330** | [Enter the XL330 version area](https://github.com/fanhao375/microduck-replica-cad#dynamixel-xl330-%E6%89%93%E5%8D%B0%E8%B5%84%E6%96%99): Corresponding version of CAD source files and printing instructions |
| **Assembly Purchase List** | **Fit HD-1910** | **[Online preview](BOM/README.md)** · **[Download Excel](BOM/assembly-BOM-Mechanical-Walker-Robo-2026-10-23-with-shopping-links.xlsx)**：Compiled by Mechanical Walker Robo, the Mechanical Walker, version 2026-10-23, including quantity, materials and purchasing links |

The matching parts of the two servos cannot be mixed. The specific version and update date of the printed file are maintained in the corresponding area of ​​the CAD repository; this purchase list is organized according to Feetech's plan, and the XL330 servo and supporting electronic controls need to be checked separately.

---

## Where are we now?

as of **2026-10-25**, **The entire Feetech version has been reproduced, and the movement link between the first use and the real machine has been run through.**. The following introduces the results of each part and subsequent expansion projects. For the specific test scope and historical process, see[Update record](docs/update-history.md).

---

## 💻 Software · Replica Image and Microduck Studio

**Revised on 2026-10-31 · 2026.10.3101: Mouth 34/yaw 32 icon correction**: Fixed the mismatch between the two servo housings in the 3D model and the cache of the old model. The selection, highlighting and numbering leads are consistent and the physical IDs are not exchanged. There is an update portal for version 27 that can be installed directly, and version 31 can also be upgraded; the supporting native program will continue to use version 31 without reburning the image.[Software Fix Pack](https://github.com/fanhao375/microduck-replica/releases/tag/microduck-software-v2026.10.3101) · [Update steps and group 14 information](docs/software-revision-20261031-r1.md)

**2026-10-31 · Software package update: handle remapping, camera in-place zoom and SSH guidance**: For devices that already have version 27 update portal, just install the software package without reburning the image. The controller saves the configuration after learning the buttons, joysticks and triggers; the driver needs to be confirmed separately according to the page prompts, and cannot just update the web page. The original version 27 upgrader, Linux mapping and service permission checks have passed, but the physical installation of the new controller driver and each model of controller are still to be accepted.[Software packages and first boot accessories](https://github.com/fanhao375/microduck-replica/releases/tag/microduck-software-v2026.10.31) · [Operation steps and verification scope](docs/software-upgrade-20261030.md)

**2026-10-30 · Software package update: independent diagnosis can also be performed only by connecting to the IMU**: Bus IMU is no longer blocked by servo start check. When there is no or only some servos connected, the overview and IMU pages still display the board response, identification and sample status; expired, disconnected and switched configurations will not inherit the old results. Diagnostics does not release motion or calibration writes. Upgrade the web page first, and then explicitly confirm that the main program is updated to `.47` / API 42.[Software packages and boot accessories](https://github.com/fanhao375/microduck-replica/releases/tag/microduck-software-v2026.10.30) · [Update steps and instructions](docs/IMU-only-diagnostics-and-update-20261030.md)

**2026-10-29 · Software package update: IMU and servo status are displayed separately**: While the main program is waiting for the IMU, the overview and servo pages continue to display the received servo return packet, original position, voltage and temperature, and distinguish between missing, unknown and expired data. Upgrade the web page first, and then explicitly confirm that the main program is updated to `.46`, an existing card has been installed via software update.[Software packages and boot accessories](https://github.com/fanhao375/microduck-replica/releases/tag/microduck-software-v2026.10.29) · [Update steps and acceptance scope](docs/software-update-and-device-status-20261029.md)

**2026-10-28 · Software package update (without reflashing the SD card)**: Users who already have the settings page upgrade entrance should install it first. `2026.10.28` Web page/voice package, it can support the unloading force after reconnection and clearly confirm the main program update, and then select it on the IMU page `Qinmo · Feetech`, Verify direction. The main program automatic update only supports the known 20261027 baseline; existing boards continue to be automatically recognized by default. The Qinmo physical product and this version of the complete machine upgrade are still awaiting acceptance, and music tracking and free AI vocal dialogue are still unresolved.[Software packages and boot accessories](https://github.com/fanhao375/microduck-replica/releases/tag/microduck-software-v2026.10.28) · [Steps to update existing users](docs/software-update-and-Qinmo-guide-20261028.md) · [Qinmo web page usage](docs/Qinmo-IMU-web-guide.md)

**Reprinted image 20261027: Web software upgrade and local sit-stand voice.** The settings page can check, download or upload signed software packages, and you can roll back if the installation fails; R3 clicks the switch to monitor, recognizes "sit down/stand up", comes with Chinese models, and does not require a cloud account. Web page recording and playback, animation and model management are retained. If you have an existing card, install the upgrade portal through SSH first, and then you don’t need to reinstall it for daily software updates.

This version retains the main program, gait model and bus ID 200 IMU automatic identification of 20261023c. The software, signature transaction, browser and image read-only verification have passed; the first use of this version of the new card, the upgrade/return of the old card and the real-person acoustics are still pending physical acceptance. The head and body tracking of music still needs to be fixed, and the free AI vocal dialogue has not yet been connected.[Image and check value](https://github.com/fanhao375/microduck-replica/releases/tag/microduck-replica-image-20261027) · [Software upgrade package](https://github.com/fanhao375/microduck-replica/releases/tag/microduck-software-v2026.10.27) · [Updates and Voice Usage](docs/software-update-and-voice-guide-20261027.md) · [Verification scope](docs/superpowers/verification/2026-10-27-web-updates.md)

<p align="center"><a href="software/studio/README.md"><img src="assets/studio-overview-20261025-demo.jpg" alt="Microduck Studio Current interface demonstration, device readings are simulated data" width="920"></a><br><sub>Studio interface demonstration, device readings are simulated data</sub></p>

**[Download the image according to the motherboard](#download-the-image-according-to-the-motherboard)** · **[First time user guide](docs/first-use-guide/README.md)** · **[Studio Description](software/studio/README.md)**

The image is free and is for personal non-commercial reproduction only; see the release page for the license of each part. The camera default test source, the verification range of real cameras and ToF are described in this version.

---

## 🔧 Mechanical · One-stop printing and assembly

**Robot Walker continues to maintain two sets of data for Feetech HD-1910 and Dynamixel XL330.** Models, printing projects and update instructions are concentrated in the CAD repository, select according to your own servo version.

| What is needed | Entrance |
|---|---|
| **One-stop printing** | **[Tuozhu MakerWorld (Feetech version)](https://makerworld.com.cn/zh/models/2963569-microduck#profileId-3478428)** · [Bambu Studio 3MF Project](https://github.com/fanhao375/microduck-replica-cad#%E6%89%93%E5%8D%B0) |
| **Models and printing materials** | **[Feetech HD-1910 Zone](https://github.com/fanhao375/microduck-replica-cad#%E9%A3%9E%E7%89%B9-hd-1910-%E6%89%93%E5%8D%B0%E8%B5%84%E6%96%99)** · **[XL330 Zone](https://github.com/fanhao375/microduck-replica-cad#dynamixel-xl330-%E6%89%93%E5%8D%B0%E8%B5%84%E6%96%99)** |
| **Assembly Tutorial** | **[Assembly Instructions PDF](https://github.com/fanhao375/microduck-replica-cad/blob/master/%E5%AE%89%E8%A3%85%E8%AF%B4%E6%98%8E%E4%B9%A6/microduck%E8%A3%85%E9%85%8D%E5%AE%89%E8%A3%85%E8%AF%B4%E6%98%8E%E4%B9%A6.pdf)** · **[Diversity video](#-assembly-video-tutorial)**;The two versions are assembled according to the corresponding structural parts |
| **Purchase list** | **[BOM online preview](BOM/README.md)** · **[Download Excel](BOM/assembly-BOM-Mechanical-Walker-Robo-2026-10-23-with-shopping-links.xlsx)**: 2026-10-23 Feetech version, XL330’s servo and supporting electronic control need to be verified separately |

[CAD Repository and Latest Releases](https://github.com/fanhao375/microduck-replica-cad/releases) · [Build record](BUILD-LOG.md)

---

## 🔌 Electrical · Five circuit boards

This repository provides engineering information for the bus IMU board, servo bus HUB and battery interface board; the main control adopts Renesas **Radxa ZERO 3W**, the expansion board uses Pollen Robotics official open source **RPI Robot HAT**.

<table>
<tr>
<th>Bus IMU Board</th>
<th>Servo bus HUB</th>
<th>Battery interface board</th>
<th>Raisa Master Control<br>Radxa ZERO 3W</th>
<th>Official HAT<br>RPI Robot HAT</th>
</tr>
<tr>
<td align="center" valign="middle" width="170"><a href="assets/hw/imu-to-dxl-1v0a-3d.png"><img src="assets/hw/imu-to-dxl-1v0a-3d.png" alt="Bus IMU Board 3D Design Preview" width="160"></a></td>
<td align="center" valign="middle" width="170"><a href="assets/hw/wire-hub-1v0a-3d.png"><img src="assets/hw/wire-hub-1v0a-3d.png" alt="Servo bus HUB 3D Design Preview" width="160"></a></td>
<td align="center" valign="middle" width="170"><a href="assets/hw/pogo-pin-1v0a-3d.png"><img src="assets/hw/pogo-pin-1v0a-3d.png" alt="Battery interface board 3D Design Preview" width="160"></a></td>
<td align="center" valign="middle" width="170"><a href="assets/hw/radxa-zero3w-official.webp"><img src="assets/hw/radxa-zero3w-official.webp" alt="Risa official ZERO 3W Board diagram" width="160"></a></td>
<td align="center" valign="middle" width="170"><a href="assets/hw/rpi-robot-hat-official.png"><img src="assets/hw/rpi-robot-hat-official.png" alt="Pollen Robotics Official RPI Robot HAT Design Drawing" width="160"></a></td>
</tr>
<tr>
<td align="center" valign="top"><a href="assets/hw/imu-to-dxl-1v0a-pcb.png">PCB Preview</a><br><a href="hardware/revision-1v0a/imu_to_dxl_1V0A/">Project files</a></td>
<td align="center" valign="top"><a href="assets/hw/wire-hub-1v0a-pcb.png">PCB Preview</a><br><a href="hardware/revision-1v0a/wire_hub_1V0A/">Project files</a></td>
<td align="center" valign="top"><a href="assets/hw/pogo-pin-1v0a-pcb.png">PCB Preview</a><br><a href="hardware/revision-1v0a/POGO_PIN_1V0A/">Project files</a></td>
<td align="center" valign="top"><a href="https://item.taobao.com/item.htm?id=763812025816">Purchase (Taobao)</a><br><a href="https://docs.radxa.com/en/zero/zero3">Official information</a> · <a href="https://docs.radxa.com/en/zero/zero3/download#hardware-design">Design files</a></td>
<td align="center" valign="top"><a href="https://github.com/pollen-robotics/elec_RPI_Robot_HAT">KiCad Project</a><br><a href="https://github.com/pollen-robotics/elec_RPI_Robot_HAT/tree/main/production">Production proofing files</a></td>
</tr>
</table>

The first three pictures are 3D design previews of the self-made board, and the last two pictures of Raisa and HAT are from official materials. Click on the image to view the original image,[Image source](assets/hw/official-board-images.md). Raissa's design data includes schematics, 2D dimensions and 3D models; the Jialichuang EDA project, STEP and measured progress of the three self-made boards can be found in each project description.

[All hardware projects](hardware/README.md) · [Description of three boards](hardware/revision-1v0a/README.md) · [Bus IMU Firmware](hardware/imu_to_dxl/README.md)

---

## 🧠 Algorithm · Feetech Official BAM

[**Feetech Official HD-1910 BAM**](https://gitee.com/ftservo/ftservo-bam) Provide servo dynamics model and identification parameters for simulation training reference. This repository provides open source[Training Project](software/training/README.md)with[Web training workbench](software/training-studio/README.md), for specific model configuration and parameter sources, see[Parameter description](docs/HD-1910-M6-parameter-origins.md).

---

## 🖥️ Open source training platform · Microduck Training Studio

We also did **Microduck Training Studio**: Create training experiments, view curves, pause and resume, evaluate checkpoints, and export ONNX models via the web on your computer. The training workbench and the Studio on the duck are two independent services.

<p align="center"><a href="software/training-studio/README.md"><img src="assets/training-studio-20261025-demo.jpg" alt="Microduck Training Studio Actual interface: 3D model, training control and synthetic demonstration curve" width="920"></a><br><sub>Training platform demonstration interface: 3D is the model preview, and the curve is the synthetic demonstration data</sub></p>

The link verification of the real GPU short test run, evaluation playback and model export has been completed; the real machine verification of the long training and self-training strategies still needs to be completed.

**[Training platform and instructions for use](software/training-studio/README.md)** · **[Movement Lab Guide](software/training-studio/web/custom-actions.md)** · **[Training Project](software/training/README.md)** · [Verification record](software/training-studio/docs/verification.md)

---

## 🧰 Tools · Card burning, debugging and information

Commonly used software and development tools are concentrated in[Tool Navigation](tools/README.md), just select what you want to do.

| What to do | Tools and Access |
|---|---|
| Burn image | **[Rufus Portable EXE](tools/rufus/rufus-4.15p.exe)** · [Instructions for burning card](tools/rufus/README.md) |
| Serial port and servo debugging | **[Feetech FD and serial port assistant](tools/feetech/README.md)** · [3D web debugging station](tools/servo-web/README.md) |
| Check Feetech data and access SDK | **[Official manual, model specifications and SDK](docs/feetech-reference/README.md)**, indicating the official website version and offline copy date |
| Test servo and analyze problems | [HD1910M test tool](tools/FeeTech_HD1910M_Servo/README.md) · [STS3215 test tool](tools/sts3215Servo_testtool/README.md) · [Gait Analysis](tools/gait-analysis/README.md) |

---

## 🦆 Contributed by duck friends

This repository was not written by one person. The merged code and the conclusions verified by actual testing are all recorded here.

| Who | What has been contributed? |
|---|---|
| [@yoyojacky](https://github.com/yoyojacky) | **Rust version of Feetech servo testing tool**([PR #27](https://github.com/fanhao375/microduck-replica/pull/27), merged). The minimal STS/SCS protocol implemented by myself (frame packaging, checksum, ping, read and write registers, status analysis), the command line can scan the bus (with progress bar), read status, go to the specified position, single test and batch test, output position deviation, peak current, peak load, voltage temperature and determine PASS/FAIL. One command for bench acceptance produces a summary table → [`tools/sts3215Servo_testtool/`](tools/sts3215Servo_testtool/) |
| [@Abo1ish](https://github.com/Abo1ish) | **IMU small board firmware + debugging station attitude display**([PR #32](https://github.com/fanhao375/microduck-replica/pull/32), merged). I wrote the STM32G031 firmware basics for imu_to_dxl, which is not officially open source, and verified it on the real board, with host-side testing and a clear boundary document. [`VALIDATION.md`](hardware/imu_to_dxl/firmware/VALIDATION.md) → [`hardware/imu_to_dxl/firmware/`](hardware/imu_to_dxl/firmware/); Then use J-Link to read out the IMU attitude in real time and enter it into the web debugging station. The 3D duck's torso rotates with the real board (`--imu-jlink`, can be used without a board `--imu-demo` Let’s see the effect first) → [`tools/servo-web/`](tools/servo-web/) |
| [@yansis2026](https://github.com/yansis2026) | **Mobile version of central control and offline voice**([PR #52](https://github.com/fanhao375/microduck-replica/pull/52), merged). in `/m` Provides mobile phone controller, model management and camera images. The mobile phone microphone sends the voice to the duck through HTTPS, which is recognized by the onboard Vosk, and can be used offline even with the duck hotspot. The contributors have run through this process on their own ducks, and the merged version has passed the software regression and is awaiting retest on the real machine. see[Mobile and Offline User Guide](software/studio/deploy/OFFLINE.md). |
| [@Liangjin5437](https://github.com/Liangjin5437) | **Radxa Cubie A7Z adaptation and preview image**([PR #54](https://github.com/fanhao375/microduck-replica/pull/54), merged). Provides A7Z's hotspot network, UART bus and packet reading, Studio adaptation, temperature control and image building tools for Feetech HD-1910 servo and bus IMU. Contributors have verified the fit on their own A7Z ducks. The existing preview image is earlier than merged and repaired, and the updated version needs to be repackaged and accepted for boarding. see [A7Z adaptation and download instructions](radxa-cubie-a7z/README.md). |
| Duck friends in WeChat group | **Radxa Zero 3W V1.12J startup solution**. This batch of boards (the WiFi was replaced by AIC8800DS2) still can't start up just by replacing the Renesas boot. He actually tested that the device tree also needs to be replaced by Renesas B1:**B1 boot + B1 DTB + Armbian 6.1.115 kernel + Trixie system**, passed → written in[Trampling on pit records](TROUBLESHOOTING.md#software)and[Mirror usage instructions](tools/radxa/image-usage.md#6-if-your-board-is-not-from-this-batch) |

---

## Duck friend’s project

Some duck enthusiasts open their own separate repositorys and make them. They are not in this repository, but they are directly related to ducks and do well. I would like to recommend them here:

| Project | Author | What to do |
|---|---|---|
| [microduck-color-studio](https://github.com/LathamZ/microduck-color-studio)([Online trial](https://lathamz.github.io/microduck-color-studio/)) | [@LathamZ](https://github.com/LathamZ) | **Duck's 3D color matching studio, set the color on the web page before printing.** Color the 70 parts one by one, choose the material (PLA / matte / PETG / metal / carbon fiber / TPU) and lighting to see the effect; fill in what consumables you have on hand, and it will recommend color matching according to the inventory (only use existing / complementary color / acrylic embellishment). You can also import your own 3MF (such as Feetech version) and export**Colored multi-disk 3MF** There are presets for STL and Takuzhu P1S / A1 mini / H2D that have been disassembled. Chinese and English interface, can also be viewed on mobile phones |
| [MICDUCK_FTHD1901_REBUILD](https://github.com/fengj4780-sudo/MICDUCK_FTHD1901_REBUILD) | [@fengj4780-sudo](https://github.com/fengj4780-sudo) | **Feetech version structural improvements + optional CNC reinforcements.** In our[Editable SolidWorks drawings](https://github.com/fanhao375/microduck-replica-cad)Basic modifications: adapted to Feetech servo (written as HD1901 in his repository, the parts file is HD-1910-C001), strengthened weak parts, repaired assembly interference and several damaged models. legs **5 parts can be exchanged for CNC parts**Make the force more reasonable (still making samples and testing, he estimates that 5 pieces including shipping cost about 45 yuan); it is also possible to print directly without CNC, and the strength is better than the original version. Attached is one-click printing of 3MF (Touch H2D, 0.4 mm, 5 disks) and improved SolidWorks drawings |
| [Microduck-kissqy](https://github.com/kissqy/Microduck-kissqy) | [@kissqy](https://github.com/kissqy) | **Training process and control implementation reference of Feetech HD1910.** Provides training central control, training environment preparation and task management instructions, ONNX model export, as well as robot central control, firmware and demonstration videos; it is recommended to refer to this project for the specific training process of the algorithm part. |

I have done a project related to ducks (tools, tutorials, modifications, strategies...), open an issue and post a link, and we will add it.

Want to join: open directly [issue](https://github.com/fanhao375/microduck-replica/issues) PR may be submitted.
Hardware, firmware, algorithms, documents, and measured data all count—— **Measured data are especially welcome**, the rule of this repository is to record the conclusion truthfully, regardless of whether it is positive or negative.

---

## Data Navigation

The path is relative to the root directory of this repository; mechanical CAD is maintained in an independent repository.

| Project | Repository location | Description and Entry |
|---|---|---|
| Use and assembly | [CAD Repository](https://github.com/fanhao375/microduck-replica-cad) · [BOM/](BOM/README.md) | [First time user guide](docs/first-use-guide/README.md) · [Purchase list](BOM/README.md) · [Assembly video](#-assembly-video-tutorial) |
| Software and Mirroring | [software/](software/README.md) | [Studio central control](software/studio/README.md) · [Image build](software/image/README.md) |
| Training Platform and Engineering | [software/training-studio/](software/training-studio/README.md)<br>[software/training/](software/training/README.md) | Web training workbench, simulation environment and model export |
| Electrical and Firmware | [hardware/](hardware/README.md) | [Circuit Board Engineering](hardware/README.md) · [IMU firmware](hardware/imu_to_dxl/README.md) |
| Debugging and Analysis Tools | [tools/](tools/README.md) | [Tool Navigation](tools/README.md) · Card burning, serial port debugging, free special data and analysis scripts |
| Documentation and Records | [docs/](docs/README.md) | [Full document navigation](docs/README.md) · [Step into the trap](TROUBLESHOOTING.md) · [Debugging](DEBUG-LOG.md) · [Build](BUILD-LOG.md) |
| History and Community | [docs/](docs/README.md#in-depth-research-and-archiving) | [Official update tracking](docs/upstream-update-tracker.md) · [Historical update](docs/update-history.md) · [Community Contribution](docs/community-contributions.md) |

---

## License and Source

The code, simulation materials and models in the image are subject to their respective licenses. For details, see[License and Attribution](NOTICE.md)and[Model Terms of Use](software/image/overlay/usr/share/doc/microduck/model-notes.txt).**The cloned image is for personal non-commercial reproduction only and may not be distributed with paid products.**

This project is not affiliated with or endorsed by Pollen Robotics.

### ❤️Support the author

From assembly and debugging to software and documentation, this project was accumulated through trial and error. If these information and tools have helped you, please click a Star ⭐, provide feedback, or share your forking experience; you can also voluntarily give rewards, buy the author a cup of coffee, and support the continued maintenance of the project. Thank you to every duck friend for your support.

<p align="center"><a href="assets/alipay-support.jpg"><img src="assets/alipay-support.jpg" alt="Alipay reward QR code, click to view the original image" width="240"></a><br><sub>Alipay code scanning support · Click on the image to view the original image</sub></p>
