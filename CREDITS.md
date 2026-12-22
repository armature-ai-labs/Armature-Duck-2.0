# Credits

Try Microduck is a learning copy. The robot, the replica and most of the code here are other people's work. This page says who made what, so that credit and questions go to the right place.

## The original robot: Pollen Robotics

[Microduck](https://pollen-robotics.com/microduck/) is designed and sold by **Pollen Robotics**. If you want a duck that works out of the box, [buy theirs](https://pollen-robotics.com/microduck/).

| Their repository | What we use from it | License |
|---|---|---|
| [microduck](https://github.com/pollen-robotics/microduck) | The robot's software (`robotd` and the other daemons) that everything here runs on | Apache-2.0 |
| [microduck_rl](https://github.com/pollen-robotics/microduck_rl) | The simulation model, training code and training recipe | Code: Apache-2.0. 3D model files: [CC BY-NC-SA 4.0](https://github.com/pollen-robotics/microduck_rl/blob/main/LICENSE-MODELS.md) |
| [elec_RPI_Robot_HAT](https://github.com/pollen-robotics/elec_RPI_Robot_HAT) | The HAT board | Apache-2.0 |

## The replica: fanhao375 and the duck community

This repository was copied from [**fanhao375/microduck-replica**](https://github.com/fanhao375/microduck-replica) on 26 November 2026. Working out how to build a Microduck from parts anyone can buy is their work: the parts list, the boards, the SD card image, the Studio web console, the training workbench, the test records and the troubleshooting notes. Their repository is still very active and is ahead of this one. Follow it, star it, and send general replica fixes there.

| Who | What they made |
|---|---|
| [@fanhao375](https://github.com/fanhao375) | The replica project, Microduck Studio, the image, documentation and hardware testing |
| **机械行者Robo** (Mechanical Walker Robo): [Bilibili](https://space.bilibili.com/312747174), [Xiaohongshu](https://www.xiaohongshu.com/user/profile/5ad950114eacab046016f038) | All the mechanical CAD for the Feetech build, the print project, the shopping list, the assembly manual and the 12 assembly videos ([CAD repository](https://github.com/fanhao375/microduck-replica-cad), CC BY-NC-SA 4.0) |
| [@kissqy](https://github.com/kissqy/Microduck-kissqy) | The walking and motion policies in the SD card image, under the author's [personal non-commercial license](software/image/overlay/usr/share/doc/microduck/model-notes.txt) |
| [@Abo1ish](https://github.com/Abo1ish) | Firmware for the bus IMU board, and the attitude view in the servo console |
| [@yoyojacky](https://github.com/yoyojacky) | The Rust test tool for Feetech servos |
| [@yansis2026](https://github.com/yansis2026) | The phone console and offline voice control |
| [@Liangjin5437](https://github.com/Liangjin5437) | The Radxa Cubie A7Z port |
| [@LathamZ](https://github.com/LathamZ/microduck-color-studio) | Microduck color studio, for choosing colors before you print |
| [@fengj4780-sudo](https://github.com/fengj4780-sudo/MICDUCK_FTHD1901_REBUILD) | Reinforced and CNC versions of the Feetech structural parts |
| A community member credited upstream without a name | The boot recipe for the Radxa ZERO 3W V1.12J |

This list covers what was in the replica when we copied it. The [replica's own list](https://github.com/fanhao375/microduck-replica/blob/master/README.en.md#-contributions-from-the-flock) is the current one.

## Servo and training research

| Who | What we use | License |
|---|---|---|
| [LuwuDynamics/xgoduck_rl](https://github.com/LuwuDynamics/xgoduck_rl) | The HD-1910 servo parameters used in training | Apache-2.0 |
| [Rhoban/bam](https://github.com/Rhoban/bam) | The servo model and the method behind it | Apache-2.0 |
| [mujocolab/mjlab](https://github.com/mujocolab/mjlab) | The simulation training framework | See the project |
| [Feetech](https://gitee.com/ftservo) | Servo manuals, SDK and tools | MIT for the bundled tools |

## What Armature AI Labs added

- The English translation of the documentation, Studio and tools.
- Armature Studio: a restyled and extended copy of Microduck Studio, with servo safety checks, an agent and MCP server, chat and a desktop app.
- The IMU Setup page and the [IMU calibration stand](hardware/imu-calibration-stand/README.md).
- The zero-pose training experiment.
- The guides written for people trying this for the first time.

People: see [AUTHORS.md](AUTHORS.md). Licenses for every folder: see [NOTICE.md](NOTICE.md) and [LICENSE](LICENSE).

**Did we miss you, or get something wrong?** Open an issue and we will fix it.
