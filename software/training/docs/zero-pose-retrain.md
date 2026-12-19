# Retraining the HD1910 walk/balance policy around the Zero Pose

`Mjlab-Velocity-{Flat,Rough}-MicroDuck-HD1910-ZeroPose` is the HD1910 velocity
task with one change: the robot's default joint position is the Studio
**Zero Pose (2048)**: every servo joint at 0 rad (legs straight, neck
vertical, head level, beak closed). The original tasks still use the STAND2
pose (`HOME_FRAME`) and are unchanged.

Why: on duck-c4ef the legs match STAND2, but the real neck can't hold the
STAND2 neck/head angles (it sags forward and the stand never settles), while
the duck stands balanced in the Zero Pose.

## Caveats

- A straight-legged default pose is a harder starting point for walking than
  the bent-knee STAND2. Expect the policy to learn to bend the knees itself.
  Check it in `play` before you put it on hardware.
- The policy's actions are offsets from its default pose. **The robot firmware
  must use the same default pose**, or the policy will push every joint to the
  wrong place (see "Firmware" below).

## Train (needs an NVIDIA GPU)

Smoke test (5 iterations):

```sh
cd software/training
uv sync --frozen --python 3.12
# Headless cloud GPU (e.g. Jarvis Labs PyTorch image): needs EGL
apt-get install -y libegl1 && export MUJOCO_GL=egl
uv run --frozen train Mjlab-Velocity-Flat-MicroDuck-HD1910-ZeroPose \
  --env.scene.num-envs 64 --agent.max-iterations 5 --agent.logger tensorboard
```

Full run (the deployed walk model used about 9600 iterations):

```sh
uv run --frozen train Mjlab-Velocity-Flat-MicroDuck-HD1910-ZeroPose \
  --env.scene.num-envs 4096 --agent.max-iterations 9600 --agent.logger tensorboard
```

No local GPU: add `--hf-jobs` to run on Hugging Face GPUs (see `scripts/hf/README.md`).

Checkpoints go to `logs/rsl_rl/microduck_hd1910_velocity_zeropose/`.

Watch it in sim, then export ONNX:

```sh
CKPT=$(ls logs/rsl_rl/microduck_hd1910_velocity_zeropose/*/model_*.pt | sort -V | tail -n 1)
# Headless: records logs/.../videos/play/rl-video-step-0.mp4, then serves viser on :8080
uv run --frozen play Mjlab-Velocity-Flat-MicroDuck-HD1910-ZeroPose \
  --checkpoint-file "$CKPT" --num-envs 1 --video True --video-length 500
uv run --frozen python scripts/export.py Mjlab-Velocity-Flat-MicroDuck-HD1910-ZeroPose \
  --checkpoint-file "$CKPT" --onnx-file walk_zeropose.onnx --num-envs 1
```

First run (2026-12-19, L4, 4096 envs, 9600 iterations, ~6 h): final mean
reward 136.4, fell_over 0.04; 10 s sim video stays upright and steps.

## Firmware and Studio changes needed before deploying

These live outside this training package:

1. **robotd** (`fanhao375/microduck`, `feetech` branch): `deployment.rs`
   `DEFAULT_POSITION` must be all zeros to match this policy. Rebuild and
   install robotd on the duck.
2. **Studio** (`software/studio/studio/commit.py` `HOME_RAD` and
   `servo_ops.py` `OFFICIAL["stand"]`): set these to zeros too, so the Studio's
   "Standing steady" check (HOME error ≤ 5°) and Stand button agree with the
   new pose.
3. Upload the exported ONNX as the Walk model in Studio → Models, then redo the
   IMU standing check before Start Walking.

Do not install the zero-pose ONNX on an unchanged robotd.
