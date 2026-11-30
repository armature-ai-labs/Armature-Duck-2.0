# HD1910 M6 simulation training baseline

This baseline uses **[LuwuDynamics/xgoduck_rl](https://github.com/LuwuDynamics/xgoduck_rl)
Published 1910 BAM M6 kinetic parameters**, is not the data identified by this project.
[Source record](../src/mjlab_microduck/robot/hd1910/README.md)Contains fixed commits and original files
SHA-256, accompanying configuration, and a copy of the Apache-2.0 license. Thanks LuwuDynamics,
[Pollen Robotics](https://github.com/pollen-robotics/microduck_rl) and
[Rhoban/BAM](https://github.com/Rhoban/bam) Open source work.

## Accessed content

| Project | Current configuration |
|---|---|
| Level entrance | `Mjlab-Velocity-Flat-MicroDuck-HD1910` |
| Terrain Entrance | `Mjlab-Velocity-Rough-MicroDuck-HD1910` |
| Servo parameters | LuwuDynamics `1910_m6.json`, leave it as is |
| Gain/Voltage | `kp_fw=5`, 7.4–8.0 V random voltage, lower voltage drop limit 7.0 V |
| Control delay | 3–6 simulation steps; current simulation step is 5 ms, or 15–30 ms |
| Policy interface | 50 Hz, 61-dimensional observation, 14-dimensional action; retain the original Microduck order |
| Model | Native Microduck geometry, mass, inertia and default stance |
| Log | Independent `microduck_hd1910_velocity` Directory, default TensorBoard local record |

The original XL330 training portal is still available. HD1910 factory copies the robot configuration and replaces the actuator without affecting the
Other tasks. There is no porting of XgoDuck's 0.8 kg model, encoder zero, direction or ONNX to this unit.
The existing Microduck mass inertia is still the original simulation value, and needs to be corrected according to the actual data of Feetech.

### Local compatibility fix

What is repaired here is the initialization of the running status of the simulation controller, not re-initialization of the neural network, nor re-initialization of the neural network.
Fitting servo parameters. For free model `q_target_smooth` Save the target angle at the last moment to limit
The magnitude of the change of the target at each step; this history must exist before calculating the next step.

Locked BAM `62bd8ce` Medium, for Feetech controller `q_target_smooth` Created only when reading the identification log,
mjlab training does not follow this path. Actual GPU simulation reproduced the error of missing this field on first reset.

```text
AttributeError: 'STS3215Actuator' object has no attribute 'q_target_smooth'
```

`actuator/feetech_bam.py` Complement state initialization and on the first calculation after each environment reset,
Restart the target speed limit from the current joint position of the environment to avoid the previous round of history affecting the new posture.
When resetting an environment, only its own history is cleared; other parallel environments continue to retain their respective states.
Select the current joint position as the starting point to avoid bringing the previous round target or unified zero angle into the new round.
This adaptation does not change the LuwuDynamics parameters, nor does it modify the BAM installed on the system.

This problem is reproduced in the BAM/mjlab combination locked in this project, and the actual running time of the other party cannot be inferred based on this.
The same problem exists. Regression checks cover historical isolation after first startup, continuous calculations, and single-environment resets.

## Get code

Training code, model and parameters are unified in [software/training of microduck-replica](../README.md).
Using a Linux CUDA machine or WSL2 with a GPU configured, execute in its terminal:

```bash
git clone https://github.com/fanhao375/microduck-replica.git
cd microduck-replica/software/training
uv sync --frozen --python 3.12
```

If you have cloned or downloaded this repository, enter directly `software/training/` That's it, no need for submodules or another training repository.
Fixed import version and license see [UPSTREAM.md](../UPSTREAM.md).

## How it works

The following commands are in `software/training/` Directory execution, logs are saved in this directory by default:

```bash
# List registered tasks
uv run --frozen list-envs

# Do a short training first, check the training and saving process
uv run --frozen train Mjlab-Velocity-Flat-MicroDuck-HD1910 \
  --env.scene.num-envs 64 --agent.max-iterations 5 \
  --agent.logger tensorboard --agent.run-name hd1910_m6_smoke

# Access and regression check (including GPU actual step)
uv run --frozen --with pytest python -m pytest -q \
  tests/test_hd1910_cfg.py tests/test_hd1910_rollout.py \
  tests/test_ground_pick_cfg.py tests/test_nan_guard.py tests/test_obs_nan_guard.py \
  tests/test_hf_source_snapshot.py
```

uv defaults to `software/training/.venv/` Build environment. If you put the source code on a Windows disk,
Available for the first time `uv sync` Preset `UV_PROJECT_ENVIRONMENT`, put the virtual environment on WSL Linux
In the file system; subsequent commands use the same environment path. The free version uses the HD1910 task above,
[Original README](../README.upstream.md) The default task in is for the XL330.

optional `--hf-jobs` The cloud submission function requires Git checkout; ZIP download is only used for local training.
After migration, the package is based on the training project and does not include hardware files, photos and other directories in the clone repository.
This time only the local packaging behavior is verified, and no paid cloud tasks are submitted.

## Verification record

2026-09-24, on WSL Ubuntu-22.04, Python 3.12.14, RTX 5060 Ti before migration,
Completed 64 environments, 5 rounds of PPO short training, a total of 7,680 environment steps,
Training log `Episode_Termination/nan_state` 0 every round. Model log confirms loading
`kt=0.6238`, `R=4.9102`, 14 HD1910 actuators.

- 26 configuration, regression and GPU stepping tests passed; includes target history check when resetting only one environment.
- Short training checkpoints have been generated for ONNX via the project's standard export script, and observation normalization is included in the graph.
- ONNX check and CPU inference passed: input `[1, 61]`, output `[1, 14]`, the output is a limited value,
  Joint metadata is consistent with local Microduck order.
- mjlab issues a prompt matching site for a broad joint matching regular; the actual number of executors is checked as
  14, no site executor added. This regularity follows the upstream `^(?!passive_).*` Agreement.
- Independent code review verified reset sequence, target history isolation, original XL330 configuration isolation and source verification,
  No correctness issues were raised that need fixing; this does not replace actual machine consistency verification.
- Default standing measurement: 4 environments, fixed 7.4 V, no thrust, no auto reset; joints and torso
  The initial disturbance of roll/pitch is ±0.01 rad, maintained continuously for 3 seconds. The maximum inclination angles are
  4.47° / 6.17° / 5.94° / 5.03°, terminal trunk height approximately 0.1153–0.1156 m;
  This finite sample is not down and does not mean that all voltages, perturbations, or real hardware are stable.

The above measurement scripts, JSON, logs and exported products remain in the ignored directory of the local workspace before migration.
`artifacts/hd1910/`, the short training checkpoint is located in the workspace
`logs/rsl_rl/microduck_hd1910_velocity/2026-09-24_20-40-50_hd1910_m6_smoke/`.
These local verification products are not released with the source code snapshot. Short training checkpoints are just access test artifacts,
It has not learned to walk yet and cannot be used as a real machine gait.

### Retest after migrating microduck-replica

On the same day `software/training/` Create a new independent environment according to the path and lock file, and the installation is successful; the above 26 items
Test passed again. Another 4 offline source code packaging tests passed, covering training independent repository/subdirectory layout,
Changes, new source code, and ignored products are currently uncommitted. The migrated 64 environment and 5 rounds of PPO short training were completed again.
7,680 environment steps in total, 5 rounds `nan_state` Both are 0; the loading parameters are still `kt=0.6238`, `R=4.9102`.
The parameter original file SHA-256 is consistent with the reference source.

HF Jobs packaging path and geometry license copywriting issues discovered by independent review, corrected after confirmation by the second reviewer,
Final review found no new executable issues. This round did not repeat stance measurements or ONNX exports, and the aforementioned related data
Belongs to pre-migration records. Revalidation logs and checkpoints remain only in the local ignore directory.

## After receiving the actual machine

First confirm the status of the 15 servos and complete the zero position, direction and limit of each joint, and then connect to the main control IMU.
Record the actual P/D, operating mode, power supply and bus timing, and conduct a small step experiment to compare the model.
This baseline P=5 is the upstream training setting; the upstream Arduino uses P=6 and D=20 when running and cannot be directly
regarded as the same set of verified real machine parameters. This time I did not connect or control a real machine, nor did I write EEPROM.

The self-trained policy and the adopted servo model are two source levels: as long as this M6 parameter is still used,
Keep the reference to LuwuDynamics when publishing the model or training results.
