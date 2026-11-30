# Movement Lab: Starting with the First Movement

Applicable: HD1910 Microduck · 2026-10-23

## 1. Start by playing like this with zero foundation

Enter the "Motion Lab" from the left navigation or the training platform homepage. This is an independent action recipe library: you can search, filter by category, view preview or text description. Use this formula after selecting "One-Leg Balance", and use the recommended goals first:**Support the left foot, raise the other foot 1 cm, hold for 3 seconds**. The left and right are subject to the robot itself.

1. **Select an action target.** Adjust the support foot, foot lift height and holding time. 3D diagrams help understand the target, not physical simulations or training results.
2. **Click "Start Short Test Run".** Using 64 environments, 5 rounds, confirming environments, training and saving are working properly. This move usually won’t be learned after a few trial runs.
3. **After passing the trial run, formal training begins.** You can keep the recommended parameters first. Round progress indicates how much calculation has been done, not how much has been learned.
4. **Select the checkpoint and click "Evaluate".** The balance assessment runs for 8 attempts, each consisting of setup, foot lift, hold, and foot drop. View the number of successes and actual replays.
5. **Adjust based on playback.** Start with a low foot lift and a short hold; change the goal and try again with a short test run. Save different experiments and compare their goals and results.

When there is no checkpoint evaluation video, turning the 3D duck cannot determine whether it has learned it. The demo mode uses synthetic data and is only used to familiarize yourself with the page; practicing actions requires real GPU mode.

### Trained model and official V8

Action Lab's "Pre-training Models" tab includes the official V8 policy collection and the HD1910 model released by kissqy V167. You can search by source, action type or keyword, view version, hardware, checkpoint number, acquisition address and license. Part of kissqy's weight is in its complete release package, and the location in the package is listed in detail.

**The official policy collection has arrived in V8, but the new experiments on this training platform are still trained from scratch and will not be automatically loaded into V8.** The official V8 list is adapted to XL330; kissqy self-training version is adapted to HD1910. These two types of weights cannot be interchanged just by name or the same input dimension. V8's default VelStand includes walking, zero-speed standing and fall recovery, with early independent walking/standing models also retained in the collection.[Official V8 Listing](https://huggingface.co/pollen-robotics/microduck-policies/blob/665ae4eb20bfe13bca1ef4ea6d4bb6b4a096e448/manifest.json)

"Get ONNX" opens the publisher's weight file; "View published package" opens the original package page, and the robot will not be automatically installed or modified. The current catalog does not yet provide local simulation evaluation or continued training of external models. ONNX is used for inference and does not have a complete PPO training status; continuing training requires compatible PT checkpoints, configuration and normalization data, and ONNX cannot be uploaded as the same file.

### What data to look at during training?

The "Execution Side Resources" on the details page displays the current GPU model, occupancy, temperature, video memory, CPU model, occupancy and temperature, and memory usage. Refreshed approximately every 3 seconds; items that cannot be read will display the reason. WSL's CPU temperature is usually not readable, CPU/Memory is the visible range of the virtual machine, and GPU is the entire card reading, including other processes. When viewing the completed experiment, the resource data is still the current machine status, not the historical occupation of that training.

The number of training rounds and sampling speed come from the experimental log. When it has just started and the first round has not yet been output, there is no throughput for the time being; when the experiment ends, the last recorded indicators will be retained. The number of rounds is not the number of physical simulation steps, nor is it the success rate of actions.

## 2. What do the three options mean?

| Options | Current range | Meaning |
| --- | --- | --- |
| Support feet | Left foot / Right foot | Keep this foot on the ground and lift the other foot |
| Foot lift height | 0.5–2 cm | Target distance of the raised foot relative to the ground |
| Hold time | 1–5 seconds | Continue to hold when the conditions for standing firm are met, not the total duration of the entire movement. |

The sequence of actions is: prepare the feet → lift the feet → maintain → place the feet and restore the support of the feet. The complete cycle is approximately "hold time + 3.5 seconds". This defines the mission goal; the policy finds its own joint control methods and does not copy the preview poses.

This is**Experimental Simulation Recipe**. The model can achieve these foot lift heights, but it does not prove that the policy can be completed stably, nor does it prove that the real thing performs the same. Mass, inertia, power supply and servo errors will still affect the results. Importing duck files is used for record verification. The physical model will not be automatically rewritten currently.

## 3. How to judge whether you have really learned it?

A rising reward curve indicates that the policy is more consistent with the training score. Additional checks for movement acceptance: continuous support of the designated foot, lifting the other foot off the ground, controlled body posture and speed, maintaining for sufficient time, and finally returning to support of both feet. Falling down and then falling down cannot be considered a complete success.

The report retains the results, hold times, and reasons for failure for each attempt, and the video contains all attempts.**0/8 will also be displayed faithfully**. 8 times is a small sample for repeated inspection; more initial attitude, perturbation and real-machine verification are needed before deployment.

| Phenomenon in playback | Next step |
| --- | --- |
| Fell at the beginning | Check the model, tasks and values; don’t just increase the number of rounds |
| Able to stand without lifting feet | Check goals and training progress, try lower goals |
| Put it down quickly after lifting it up | First shorten the holding time and check the support and tilt conditions |
| Stay finished, fall down when landing | The return stage has not been learned yet, and the complete action is still considered a failure. |
| High score, but wrong movements | Keep the video and configuration, adjust the task rules, and cannot use scores to replace acceptance. |

Pause preserves processes and video memory. Closing the browser will not end training; pausing will not automatically shut down the cloud computer or stop platform billing. You can continue from a saved checkpoint after stopping.

## 4. What to do if you want to play more strange actions?

**You don’t need to learn to code first, and you don’t need to use AI first.** For connected actions, you can directly select templates, change parameters, run and watch playback. Completely new actions need to connect the task rules to the engine first; at this stage, it is not possible to automatically train any action by inputting a sentence.

The follow-up direction of Action Lab is jointly built by the community**Action recipe library**: The author writes the action goals, training rules and verification methods, and they are included after review; other users can train by themselves by selecting the formula and adjusting the parameters. Currently three built-in training recipes and twenty upstream pre-trained model entries are provided. The model is obtained through the original publisher; community web page submission and automatic installation have not yet been implemented.

| Ideas | Current entry or next step |
| --- | --- |
| Stand on the left foot, stand on the right foot, change height and time | One-Leg Balancing in the Movement Lab |
| Walking on flat ground and adapting to undulating terrain | Existing walking recipe |
| Head shaking, waving, fixed sequence performance | Joint keyframe arrangement can be considered; this editor is not currently available on this training platform. |
| Jump and then stand still | Not connected yet; first check the servo output and landing conditions |
| Stop after a full circle of precision | Not connected yet; need to accumulate corner and stop conditions |
| Upload a dance video for ducklings to imitate | Not supported yet; action mapping and imitation training required |

When describing a new action, write clearly:**What position to start from → How to move which part → How long to hold → Which position to stop at the end → What situation is considered a failure**. For example: "Stand with both feet, support your right foot, lift your left foot 1 cm, hold for 2 seconds, then stand with both feet straight, and do not support the ground with your head during this period."

## 5. How the officials train

The official uses PPO reinforcement learning to try actions in a large number of simulation environments, adjust the policy through rewards, and then export ONNX. When developing a new action, first select a similar task, confirm the physical conditions, define goals and acceptance, and then do a short test run.[Official Project](https://github.com/pollen-robotics/microduck_rl) · [Official Development Guide](https://github.com/pollen-robotics/microduck_rl/blob/develop/AGENTS.md#building-a-new-env--the-workflow)

The training platform packages the realized tasks into optional recipes. One-leg balancing is a new HD1910 lab task in this repository. Officially, there are also SitStand, StandUp, BallKick, Roulade and other tasks, but they need to be adapted to HD1910; Spin uses a roller skating model and cannot be directly put on the current sole of the foot.[Official mission registration form](https://github.com/pollen-robotics/microduck_rl/blob/develop/src/mjlab_microduck/tasks/__init__.py)

## 6. Advanced: Add your own actions

If you just want to try existing actions, you can skip this section.

1. Measure the model, joint range, actuators and contacts to confirm that the target is reachable, and then verify whether it can stand firm after disturbance.
2. Configure multiplexed actuators and observation interfaces from HD1910, add task and independent experiment names.
3. Define the target command, reward, and failure conditions; success is determined independently of the reward and covers the final recovery phase.
4. Test configuration, left and right feet, boundary values and "error action cannot succeed".
5. Run 64 environments, 5 rounds, check logs, checkpoints, full cycle evaluation and export.
6. Practice easy targets first, then decide whether to increase the difficulty based on replays.
7. Access limited action parameters to ensure that training, continued training, evaluation and export use the same target.

The following paths are relative to `software/training/`:

| File | Function |
| --- | --- |
| `src/mjlab_microduck/balance_parameters.py` | Parameters, cycles, success determination and command conventions |
| `src/mjlab_microduck/tasks/microduck_balance_env_cfg.py` | HD1910 balanced environment and experimental configuration |
| `src/mjlab_microduck/tasks/mdp.py` | Commands, Rewards and Physical Measurements |
| `src/mjlab_microduck/tasks/__init__.py` | Task registration |
| `scripts/export.py` | Preserve observation normalization and target derivation |

The training table recipe is in `software/training-studio/training_studio/config.py`. Logs and checkpoints parse directories according to recipes; simply adding web cards cannot form trainable actions.

## 7. Command line short test run

Applies to Linux/WSL2 with dependencies already prepared, in `software/training/` Directory execution. The following commands actually use the GPU.

```bash
uv run --frozen list-envs

uv run --frozen train Mjlab-Balance-Flat-MicroDuck-HD1910 \
  --env.scene.num-envs 64 --agent.max-iterations 5 \
  --agent.save-interval 1 --agent.logger tensorboard \
  --env.commands.twist.support-side left \
  --env.commands.twist.lift-height-m 0.01 \
  --env.commands.twist.hold-seconds 3
```

The local dependency is frozen to mjlab 1.3.0, see the upstream version `UPSTREAM.md`. The task names in the latest online documents do not represent local support and are based on the current `list-envs` Subject.

## 8. What else is missing after exporting?

Export package preserving checkpoints, action targets, training configurations, evaluation evidence and ONNX with observation normalization. The balancing policy still uses **61D observation, 14D motion, 50 Hz**, but the meaning of the target command has changed.

**The same dimensions do not mean that they can be directly installed into the existing travel controller.** The deployment end needs to provide the supporting side, foot lifting target and action phase according to the command agreement in the package, and check the joint sequence, zero position and output. The single-legged balance real machine deployment has not yet been verified; the simulation results must be confirmed first, and then controlled real machine testing can be carried out.
