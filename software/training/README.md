# Microduck HD1910 simulation training

The training code, model, parameters, dependency lock files and tests of Feetech HD-1910 are maintained in this directory.
Download or clone `microduck-replica` You can get the complete project without pulling the training branch or initializing sub-modules.

adopt **[LuwuDynamics public 1910 BAM M6 parameters](src/mjlab_microduck/robot/hd1910/README.md)**,
Training framework with Microduck geometry from [Pollen Robotics](https://github.com/pollen-robotics/microduck_rl),
Actuator model from [Rhoban/BAM](https://github.com/Rhoban/bam). The parameters are not the result of self-identification of this project.
This project supplements HD1910 task configuration, Feetech controller status initialization adaptation and regression check.

## Quick start

Using Linux with NVIDIA CUDA GPU, or WSL2 with GPU configured; requires Git and [uv](https://docs.astral.sh/uv/).
Execute in Linux / WSL terminal:

```bash
git clone https://github.com/fanhao375/microduck-replica.git
cd microduck-replica/software/training
uv sync --frozen --python 3.12

# Use first 64 environment, 5 Round iteration check training link
uv run --frozen train Mjlab-Velocity-Flat-MicroDuck-HD1910 \
  --env.scene.num-envs 64 --agent.max-iterations 5 \
  --agent.logger tensorboard
```

If you have downloaded this repository, enter directly `software/training/` Just install and run.
The optional HF Jobs cloud submission function requires Git cloning in order to package the source code according to Git ignore rules;
Direct download ZIP is suitable for the above local training.
Logs and checkpoints are saved in this directory `logs/rsl_rl/microduck_hd1910_velocity/`, not released with source code.
5 short training rounds to check the loading, stepping and saving process, not enough to learn to walk yet.

| Entrance | Purpose |
|---|---|
| `Mjlab-Velocity-Flat-MicroDuck-HD1910` | HD1910 Flat Speed Mission |
| `Mjlab-Velocity-Rough-MicroDuck-HD1910` | HD1910 Terrain Speed Mission |

This is currently the simulated access baseline, and there is no walking policy that has passed the actual test of this machine. The mass inertia still uses the original Microduck
Simulation value; subsequent corrections need to be combined with Feetech's actual machine, and the zero position, direction, limit, power supply, IMU and communication timing need to be checked.

## Description and Testing

- [Instructions for use, verification records and explanation of initialization problems](docs/hd1910-baseline.md): What is missing is the target angle history of the Feetech controller. The fix does not change the borrowed M6 parameters.
- [Source, fixed version and license scope](UPSTREAM.md).
- [Original training project README](README.upstream.md): Retain the upstream task and tool description, where the default task is for XL330; the free version uses the HD1910 entry in the above table.

Run access and regression checks (including GPU stepping) in this directory:

```bash
uv run --frozen --with pytest python -m pytest -q \
  tests/test_hd1910_cfg.py tests/test_hd1910_rollout.py \
  tests/test_ground_pick_cfg.py tests/test_nan_guard.py tests/test_obs_nan_guard.py \
  tests/test_hf_source_snapshot.py
```

Policy export and inheritance `scripts/export.py`, include observation normalization in ONNX. Short training checkpoints are only used for
Verification process, not released as a real machine gait.

## Permission

The code, configuration, parameters and documents of this training directory adopt [Apache-2.0](LICENSE), retain third-party signature.
**3D models and meshes comply with the upstream CC BY-NC-SA statement**, will not be changed to Apache-2.0 due to merging into this repository;
See details [UPSTREAM.md](UPSTREAM.md) with root directory [NOTICE.md](../../NOTICE.md).
