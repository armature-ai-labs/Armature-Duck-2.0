# Try Microduck

**Learn how a small walking robot works by building one.** Try Microduck collects the parts list, assembly steps, software and training code for a do-it-yourself Microduck, in English, with notes for people doing this for the first time.

> **This is not our robot.** The original [**Microduck**](https://pollen-robotics.com/microduck/) is designed and sold by **Pollen Robotics**. The build-it-yourself version is [**microduck-replica**](https://github.com/fanhao375/microduck-replica) by **fanhao375**, with CAD and assembly videos by **机械行者Robo** (Mechanical Walker Robo) and help from a large community. We copied that project to learn from it, translate it and help others try it. We are not affiliated with or endorsed by Pollen Robotics or microduck-replica. Full list: [CREDITS.md](CREDITS.md).

**Want a finished duck?** [Buy the original from Pollen Robotics.](https://pollen-robotics.com/microduck/)
**Want the newest replica files?** Use [microduck-replica](https://github.com/fanhao375/microduck-replica). It is updated almost daily and is ahead of this copy.

<table>
<tr>
<th align="center">Forward roll and recovery</th>
<th align="center">Tabletop walking</th>
</tr>
<tr>
<td align="center"><a href="assets/demos/2026-10-24-roll-and-rise.mp4"><img src="assets/demos/2026-10-24-roll-and-rise.gif" alt="A replica duck does a forward roll and stands back up" width="260"></a></td>
<td align="center"><a href="assets/demos/2026-10-24-walking.mp4"><img src="assets/demos/2026-10-24-walking.gif" alt="A replica duck walks on a tabletop" width="400"></a></td>
</tr>
</table>

<sub>These are microduck-replica's ducks, filmed by that project in October 2026. Ours isn't walking yet.</sub>

## Build one, step by step

| Step | What you do | Guide |
|---|---|---|
| 1 | Get the parts: 15 servos, 5 boards, bearings, screws and the printed parts | [Parts list](docs/parts-and-assembly.md#parts) |
| 2 | Print and assemble | [Assembly, step by step](docs/parts-and-assembly.md#assembly) · [original videos](docs/parts-and-assembly.md#the-original-videos) |
| 3 | Wire it | [Wiring guide](docs/HARDWARE_WIRING_GUIDE.md) · [microduck-replica's 3D wiring diagram](https://fanhao375.github.io/microduck-replica/wiring3d/) |
| 4 | Flash the SD card and connect | [SD card image](#sd-card-image) · [Getting started](GETTING_STARTED.md) |
| 5 | Set servo zeros and directions, then calibrate the IMU | [From built to walking](docs/from-built-to-walking.md) · [IMU Setup](docs/imu-setup.md) |
| 6 | Walk with the policy that is already on the card | [From built to walking](docs/from-built-to-walking.md#3-walk-with-the-policy-already-on-the-card) |
| 7 | Train your own | [From built to walking](docs/from-built-to-walking.md#4-train-your-own-policy) · [Training project](software/training/README.md) |

**Go in that order.** Most "the policy doesn't work" problems are a reversed servo or an IMU that is a few degrees off. Step 6 tells you which side of that line you are on before you spend GPU hours.

## Which version this covers

Feetech **HD-1910** servos with a **Radxa ZERO 3W**, the main build in microduck-replica. There is also a version with Dynamixel XL330 servos (closer to the original robot); its printed parts are **not** interchangeable. See [the servo comparison](docs/actuator-selection.en.md).

### SD card image

| Board | Image |
|---|---|
| Radxa ZERO 3W | [microduck-replica 20261104](https://github.com/fanhao375/microduck-replica/releases/tag/microduck-replica-image-20261104) |
| Radxa Cubie A7Z | [microduck-replica's current list](https://github.com/fanhao375/microduck-replica/blob/master/README.en.md#download-the-image-for-your-board) |

We also keep a version with Armature Studio preinstalled in `try-microduck-firmware`. That repository isn't public yet.

## Where we are

| | Status |
|---|---|
| Hardware | One duck assembled and wired |
| Servo zeros and directions | Set. The neck still has to be checked, see [the 2-minute neck check](docs/from-built-to-walking.md#1-check-the-neck-first) |
| IMU calibration | In progress |
| Walking | Not yet on our duck |
| Training | One zero-pose run finished in simulation (19 December 2026). Not proven on hardware |

Anything in this repository described as "validated on real hardware" was validated by microduck-replica on their ducks, unless it says otherwise.

## What's in here

| Folder | What it is | Where it came from |
|---|---|---|
| [docs/](docs/README.en.md) | Guides, test records, research notes | microduck-replica, translated, plus our guides |
| [BOM/](BOM/README.md) | Shopping lists | 机械行者Robo; electronics list by us |
| [hardware/](hardware/README.md) | Board projects and IMU firmware | microduck-replica and its contributors |
| [hardware/imu-calibration-stand/](hardware/imu-calibration-stand/README.md) | Printable stand for calibrating the IMU | Ours, cut from 机械行者Robo's CAD |
| [software/studio/](software/studio/README.md) | Armature Studio, the web page for setting up and driving the duck | microduck-replica's Microduck Studio, extended by us |
| [software/desktop/](docs/studio-chat-and-desktop-app.md) | Desktop app for Studio | Ours |
| [software/training/](software/training/README.md) | Simulation training | Pollen Robotics, adapted by microduck-replica, plus our zero-pose task |
| [software/training-studio/](software/training-studio/README.md) | Web page for managing training runs | microduck-replica |
| [tools/](tools/README.en.md) | Flashing, servo and debugging tools | microduck-replica, Feetech and others, plus ours |

CAD and print files live in [microduck-replica-cad](https://github.com/fanhao375/microduck-replica-cad).

Working on this with an AI agent? Start at [AGENTS.md](AGENTS.md). Setting up a new computer? See [RESUME_GUIDE.md](RESUME_GUIDE.md).

## License: for learning, not for selling

- **3D models, CAD and documentation:** [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). Credit the authors, share changes under the same license, **no commercial use**.
- **Code:** mostly Apache-2.0.
- **Walking and motion policies in the SD card image:** kissqy's [personal non-commercial license](software/image/overlay/usr/share/doc/microduck/model-notes.txt). Companies and organizations need the author's written permission. They can't be shipped with a kit or product.

Details for every folder: [LICENSE](LICENSE) and [NOTICE.md](NOTICE.md). Microduck is Pollen Robotics' product name; we use it only to say what this project is about.

## Help and contributing

Questions, build stories and fixes to the English guides are welcome in [issues](https://github.com/armature-ai-labs/try-microduck/issues). If you find a bug that is also in microduck-replica, please report it [there](https://github.com/fanhao375/microduck-replica/issues) so everyone gets the fix.

Maintained by Ronie Joseph and contributors at [Armature AI Labs](https://armatureailabs.com). See [AUTHORS.md](AUTHORS.md).
