# Training project source and maintenance location

This directory is an ordinary source code directory. `microduck-replica` Clone and download together, not a Git submodule.
The follow-up HD1910 training work is maintained here; the original `fanhao375/microduck_rl` The HD1910 branch is retained as a historical source.

## Import version

2026-09-24 Import the tracked complete source code snapshot from the following fixed version:

- Source:[fanhao375/microduck_rl @ d9e1926](https://github.com/fanhao375/microduck_rl/tree/d9e1926c5220a0eb79fa5aab9df7b336f8e9a226)
- Complete submission:`d9e1926c5220a0eb79fa5aab9df7b336f8e9a226`
- Pollen Robotics Upstream Baseline:`d424a0c899f6b33cbd3daeb279913134349c0b63`;Add HD1910 tasks, M6 parameter references, initialization adaptation and testing on top of it.
- Import method: the submitted `git archive` Source code snapshot; not included `.git`, virtual environment, training log or checkpoint.
- Save the original README as [README.upstream.md](README.upstream.md). Migrate and adjust the description and entry link of this directory,
  And correct the packaging root directory of HF Jobs so that the archive only contains training projects; add local packaging regression testing.
  Training/executor logic, dependency lock files, configuration, legacy tests and geometry assets remain in this version.

The Microduck geometry, mass inertia, and joint conventions in this snapshot are from the training project and do not mean that measurements have been completed on the actual Feetech replica.

## Author and License

| Content | Source | Permission |
|---|---|---|
| Training framework, original tasks, tools and documentation | [Pollen Robotics / microduck_rl](https://github.com/pollen-robotics/microduck_rl) | [Apache-2.0](LICENSE) |
| Microduck 3D model and mesh | Same as above | CC BY-SA-NC statement of the upstream README; this repository retains the attribution, non-commercial and share-alike conditions in accordance with CC BY-NC-SA 4.0, see [NOTICE](../../NOTICE.md#license-name-description) |
| `1910_m6.json` Servo dynamics parameters and supporting configuration reference | [LuwuDynamics / xgoduck_rl](https://github.com/LuwuDynamics/xgoduck_rl) | [Apache-2.0 copy](src/mjlab_microduck/robot/hd1910/LICENSE) |
| BAM actuator model and identification library (installed through dependencies) | [Rhoban / BAM](https://github.com/Rhoban/bam) | Apache-2.0; lock file fixed `62bd8ce12154340be97e06f7f41a0ca8f116d967` |
| HD1910 tasks, state initialization adaptation, corresponding tests and new documents in this directory | This reproduction project | Apache-2.0 |

The root directory's CC license for other documentation in this project does not cover the Apache documentation in this training directory; the 3D model license is reserved separately.
Dependent libraries continue to comply with their respective licenses.

## Original source of parameters

- LuwuDynamics fixed commit:`326d77a1122870bdefa2c36403937502c958e69c`
- Original path:`src/mjlab_microduck/robot/xgoduck/params/1910_m6.json`
- Path to this directory:[`src/mjlab_microduck/robot/hd1910/1910_m6.json`](src/mjlab_microduck/robot/hd1910/1910_m6.json)
- Original file SHA-256:`ef2d51adfb1cc0831b9b02ca19aa9176fceecdf725148d084378d7d9a64afceb`

The parameters are retained according to the original file and are not the result of self-identification of this project. For detailed reference and configuration boundaries, see
[Parameter source](src/mjlab_microduck/robot/hd1910/README.md). In the future, when you train your own policy based on these parameters, the signature of the parameter author will still be retained.
