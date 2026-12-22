# From built to walking

Your duck is assembled, the servos answer, and it doesn't walk. This page is the shortest safe path from there: check the neck, finish the IMU, walk with the policy already on the SD card, and only then train your own.

Each step tells you whether the one before it really worked. **Don't skip to training.** A new policy can't fix a reversed servo or a tilted IMU, and it will hide which one you have.

**How sure are we?** Each finding is marked:
- **[code]** read in this repository's code or shown by a test
- **[model]** calculated from the training model, not measured on a duck
- **[replica]** measured by microduck-replica on their ducks
- **[to test]** our best explanation, not confirmed on our duck yet

## Before you start

- Hold the duck, or use a stand or a loose tether, every time torque comes on. A reversed servo moves the wrong way quickly.
- **Turn on the servos' stall protection.** It ships off, and a jammed servo can burn out. In Studio, open the evaluation page (`#/eval`) and press **Harden Servo Protection**. If a joint goes limp while standing, its current limit may be too low. Raise the limit with the duck supported. Don't switch the protection off.
- Know where the emergency stop is: **Disable** in Studio, **Select** on the gamepad. If something smells or smokes, pull the battery out.
- Use a charged battery, or a bench supply set to 8 V that can deliver 10 A, on short thick wires. All 15 servos pulling at once can drop a weak supply to 5 V and restart the board. [replica]

## 1. Check the neck first

Time: 2 minutes. **This is our first suspect for both the stuck calibration and the choice to train around the Zero Pose.** [to test]

Our training notes say the neck "can't hold" the HOME pose, sags forward, and the stand never settles. A weak servo doesn't explain that: at HOME the head sits almost exactly over the neck joint, and holding it takes about 0.02 Nm. The servo is rated for about 1.5 Nm. [model]

A **reversed neck servo** does explain it. At HOME the neck should lean **back** 20° while the head stays level. If servo 30 is reversed, the neck leans forward instead, and holding it takes about seven times the torque. [model]

![HOME compared with a reversed neck and with the Zero Pose](images/neck-check.png)

Watch out for the third picture: with **both** 30 and 31 reversed the head still looks level. Look at the neck, not the head.

**Do this:**

1. Hold the duck. In Studio, enable the stance and look at it from the side.
2. Does the neck lean **back**, toward the tail? Then the neck is fine. Go to step 2.
3. Does it lean **forward**? Disable torque. On the **Servos** page, select servo 30, flip **Direction**, then check 31 the same way.
4. **Write calibration to robotd** (onboarding step 3). Flipping the sign on the Servos page doesn't change how the duck stands until you do.
5. Enable the stance again and check.

> **A bug can throw your flip away.** [code] If step 1 of onboarding is marked "done" or "skipped", or you imported an IMU file, our Studio writes the *old* directions and doesn't warn you. The pose looks right on the Servos page and is still reversed when the duck stands. microduck-replica fixed this on 27 November 2026, the day after we copied it. We have ported the fix (branch `fix/write-servo-directions`). Until it is installed on your duck, press **Undo** or **Unskip** on step 1 before you write.
>
> To see what robotd is really using, on the duck: `sudo grep -A3 '"neck_pitch"' /etc/robot/feetech-ft5/hd1910-calibration.toml`

While you are there, check the knees (13, 23) too. Those and the neck were reversed on microduck-replica's first duck. [replica]

## 2. Finish the IMU calibration

Follow [IMU Setup](imu-setup.md) for the full steps. The target is **under 1° of error at HOME**. An error of 8.5° made microduck-replica's duck fall within seconds; after correcting it, the same policy stood for 70 seconds and began to step. [replica]

### If Studio refuses, find the message here

| Studio says | What it means | What to do |
|---|---|---|
| "Support the duck; wait for standing pose to settle or torque-off to confirm" | At least one of the 15 joints is more than 5° from its target. **The neck counts.** [code] | Do step 1. Or disable torque and hold the duck by hand while it samples |
| "...before verifying with robotd, support the robot and click 'Disable (Torque Off)' first" | Normal. You can sample while standing, but our version has to verify with torque off [code] | Support the duck, click **Disable**, then verify. Your samples are kept |
| "Restore HOME posture and keep policy stopped before solving" | The joints haven't settled after you tilted the duck [code] | Stand it back at HOME, wait 5 seconds, solve again |
| "Not upright enough" | More than 5° from upright when verifying starts | Hold it upright. If it already is, the board placement in Step 1 of IMU Setup is wrong |
| "Nose-down direction mismatch" | The board is turned 90° or 180° from what you picked | Run **Detect by tipping** and use its answer |
| "Timed out waiting for nose-down tilt" | You have 20 seconds | Upright first, then beak down 15° to 30°, and hold |
| "robotd did not return valid independent upright / forward-lean verification" | It needs 5° or less upright, at least 12° forward, and 20° or less of twist | Tip straight forward, at least 15°, without turning |
| "Only captured N valid samples" | The IMU is dropping out | Check the plug between the hub and the IMU board. A loose wire also makes the duck go limp while walking |

Two more things to know:

- **IMU_TO_DXL v1.0A boards** have the chip turned 180° compared with the first board. With the wrong board selected, robotd thinks the duck is upside down. Pick the right one in Step 1 of IMU Setup. [code]
- **Standing calibration is fine even if the knees sag.** Studio works out the real lean from the leg joints and removes it. [code]

microduck-replica rewrote this part on 19 and 20 December 2026, so newer versions can verify while standing and keep the result between steps. Those changes are **not** in our Studio yet.

You are done when **Policy: Ready** shows. Write down the mount numbers, the leftover error and the date.

## 3. Walk with the policy already on the card

You don't need to train anything to see your duck walk. The microduck-replica image comes with a walking policy by **kissqy**, trained for these servos, and several community ducks walk with it. [replica]

1. Weigh the duck with its battery. Expect about 800 to 820 g. Write it down; you need it in step 4.
2. Make sure the **Walk** slot holds the original policy, not a zero-pose one, and restart robotd.
3. Put the duck on a flat, slightly grippy floor. Hands ready.
4. Press **Start** once: it stands at HOME. Wait until it is still.
5. Press **Start** again: the policy takes over. **Don't touch the stick for 60 seconds.**
6. Push the stick forward gently.

| What happens | Most likely cause | Go to |
|---|---|---|
| Start does nothing the second time | A joint is more than 5° off, or the body leans more than 10° | Step 1 |
| Falls within a few seconds, always the same way | IMU zero is off | Step 2 |
| Stands, then falls after 2 or 3 steps | With a BNO085 IMU: the chip's angle jumps when a foot lands. Set `bno08x_fusion = "gyro"` if your robotd has it. With the bus IMU: check for dropped readings | [IMU jitter notes](HD1910-20261015-IMU-jitter-root-cause-and-gyro-fusion-hardware-test.md) |
| Steps on the spot, doesn't move | Slippery soles | Soft TPU or silicone soles |
| Board restarts, or everything goes limp | Voltage drop, or a loose IMU wire | Power supply and plugs |
| Walks | Your hardware and IMU are good | Step 4 |

**License:** kissqy's policies are free for personal, non-commercial use. Companies and organizations need the author's written permission. See the [model terms](../software/image/overlay/usr/share/doc/microduck/model-notes.txt).

## 4. Train your own policy

Do this once step 3 works, or once you know from step 3 that the hardware is not the problem.

### Train around HOME, not the Zero Pose

We trained a [zero-pose policy](../software/training/docs/zero-pose-retrain.md) because the neck sagged at HOME. **We suggest pausing that and fixing the neck first.** In the training model, the weight in the Zero Pose falls about 4 mm **ahead** of the toes, so the duck can't stand still in it and the policy has to catch it all the time: [model]

| Pose, held by the servos alone | Weight behind the toe edge | Result after 6 s in simulation |
|---|---|---|
| HOME | 30 mm | Stands, leaning 8° |
| HOME, neck reversed | 11 mm | Falls after 0.5 s |
| HOME, neck and head reversed | 18 mm | Falls after 0.9 s |
| Zero Pose | −4 mm | Falls after 0.4 s |

Run it yourself: `python3 tools/stand-pose-check/stand_pose_check.py`. It compares poses with a simplified servo and the original robot's weight. It doesn't predict exactly what your duck will do.

There is a contradiction here worth chasing. Our notes also say the real duck "stands balanced in the Zero Pose". If that is true, the real duck differs from the model: its zero positions, its weight, or both. Either one will hurt any policy, so find out which before training.

### Make the simulation match your duck

| Setting | Training now | Change it to |
|---|---|---|
| Weight | 737 g, varied by only ±5% [code]. A real duck is 806 to 820 g [replica], which is outside that range | Your measured weight |
| Gear play | None in the HD-1910 tasks [code] | Use the backlash version. The policy that walks on replica ducks was trained with it |
| Action filter | None [code] | Either train with the robot's filter, or set both low-pass values to 1.0 on the robot |
| Servo gain | P = 5 | Keep P = 5 on the robot too |

The first two need code changes that we haven't made yet.

### Then train in this order

You need an NVIDIA GPU. No GPU: add `--hf-jobs`, or rent one.

```bash
cd software/training
uv sync --frozen --python 3.12

# 1. Does it run at all? A few minutes. It won't learn to walk.
uv run --frozen train Mjlab-Velocity-Flat-MicroDuck-HD1910 \
  --env.scene.num-envs 64 --agent.max-iterations 5 --agent.logger tensorboard

# 2. The real run. Our 9600-iteration run took about 6 hours on an L4.
uv run --frozen train Mjlab-Velocity-Flat-MicroDuck-HD1910 \
  --env.scene.num-envs 4096 --agent.max-iterations 9600 --agent.logger tensorboard
```

3. Watch it in simulation with `play`. Push it. Don't go on until it walks and recovers.
4. Export it with `scripts/export.py` and pack it with `scripts/package_hd1910_walk.py`. The commands are in the [zero-pose notes](../software/training/docs/zero-pose-retrain.md); use the task name above instead.
5. Upload it to the **Walk** slot, restart robotd, and repeat step 3 of this page, including the 60 seconds without touching the stick.
6. Keep the original policy file. If yours falls, put the original back. If that one still walks, the problem is your policy and not the duck.

## What to write down

Copy this into your build log. It makes it much easier for someone to help you.

```
Date:
IMU board and version:
IMU leftover error at HOME (deg):
Servo directions set to +1:
Neck leans back at HOME (yes/no):
Weight with battery (g):
Power (battery or supply, volts, amps):
Policy in the Walk slot:
Seconds standing before touching the stick:
What happened, and a video from the side:
```

## Sources

- [Night of 12 October: the crooked IMU](HD1910-20261012-night-IMU-calibration-and-first-steps.md), [IMU jitter](HD1910-20261015-IMU-jitter-root-cause-and-gyro-fusion-hardware-test.md) and [simulation compared with the real duck](HD1910-20261014-daytime-simulation-diagnosis-and-relaxed-parameters.md), all by microduck-replica
- microduck-replica fixes made after our copy: [servo directions (8146dad)](https://github.com/fanhao375/microduck-replica/commit/8146dadfb7453bdec2e4ffe56c491b45f7170ea2), [solve without waiting to settle (6bb9de1)](https://github.com/fanhao375/microduck-replica/commit/6bb9de10e20c5fc72fe075f279a52f4984adeef2), [verify while standing (2da5957)](https://github.com/fanhao375/microduck-replica/commit/2da595799d8806eaa75dafff7b5c9de87d0106f1)
- [Pollen Robotics' training playbook](https://github.com/pollen-robotics/microduck_rl/blob/main/AGENTS.md)
