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

## Deploying (no firmware rebuild)

robotd (fanhao375/microduck `public/runtime-0232-control69`, `duck-control/src/deployment.rs`)
does not use the compiled-in `DEFAULT_POSITION` on Feetech ducks: the deployment HOME is the
per-joint `home_rad` in the **walk model's `deployment-contract.json`**, and each other slot
(sit/stand, kicks, ground pick) runs about its own contract's home. So the zero pose ships
with the model:

```sh
uv run --frozen python scripts/package_hd1910_walk.py \
  Mjlab-Velocity-Flat-MicroDuck-HD1910-ZeroPose walk_zeropose.onnx \
  --out walk_zeropose_bundle.zip --name "Walk (Zero Pose)"
```

The bundle (policy.onnx + manifest.json + hd1910-v1 deployment-contract.json) passes Studio's
`model_package.extract_package` and robotd's own `Contract::parse` (checked on 2026-12-19:
slot walk, home all zeros, kp_fw 5).

1. Studio -> Models -> upload `walk_zeropose_bundle.zip` into the **Walk** slot. robotd
   refuses to swap HOME on a live reload, so restart robotd (or reboot the duck) after.
2. Stand Up: the duck now goes to the all-zero pose and the "within 5 deg of HOME" gate
   compares against zeros.
3. The policy was trained **unfiltered**; robotd applies `[policy] head_lowpass` /
   `legs_lowpass` (default 0.5 / 0.7) to hd1910-v1 walk contracts. If the walk is laggy or
   oscillates, set both to 1.0 in `/etc/robot/robotd.toml` and restart robotd.
4. Contract-less skills (Studio actions page uploads) are refused while HOME differs from the
   built-in STAND2; contracted skills keep working about their own home.

To go back, upload the previous walk bundle into the Walk slot and restart robotd.
