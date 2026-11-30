# Comparison with kissqy training control · 2026-10-23

Reference repository:[kissqy/Microduck-kissqy](https://github.com/kissqy/Microduck-kissqy), submitted for this verification `525a215a19397767a073b782f57e97cf53683761`. Checked the public training control page, description and actual backend source code; did not run the other party's training program, nor incorporated its code into this project.

## Which step can be used currently?

Our native demonstration process has actually passed: new experiment, short test run, formal demonstration, pause/continue/stop, persistent recording, selected checkpoint evaluation, download and continued training, and experiment comparison. Linux process control is tested with real CPU subprocesses and signals.

The real training mode has completed 64 environments, 5 rounds of training, video evaluation, ONNX export and PT/ONNX inference consistency check on the native WSL2 / RTX 5060 Ti. For details, see [Acceptance record](verification.md). Users can first repeat a short test run on their local machine; the target cloud GPU, long training, and real machine have not yet been accepted. Demonstration models, indicators and replays do not prove that the policy has learned the moves.

## Main differences

| Priority | implementation of kissqy | Our current status | Work to be made up |
|---|---|---|---|
| P0 real training verification | Publicly record the CPU physical stepping, PPO update and PT/ONNX consistency verification of the frozen engine; and clearly retain the GPU long-term training and real machine acceptance restrictions | 64 environment, 5 rounds and product verification passed for native GPU; missing target cloud GPU verification | Repeat training in GPULab → Save PT → Policy playback → Export ONNX → Compare with input inference and save evidence |
| P1 cloud connection | The page configures SSH, deploys the environment, and establishes port forwarding; the remote independent background service saves the queue and results. | Users need to manually prepare dependencies, run services and SSH forwarding; the web page can continue when it is closed, but the service shutdown will stop the tasks it owns. | Add connection guidance and reconnectable execution services, and prepare for page environment |
| P1 real action observation | Ability to read rigid body poses from the specified environment being trained, and also enable interactive physics evaluation of PT/ONNX | 3D area is CAD; policy effects evaluated via 250-step checkpoint video after stopping training | Distinguish between model appearance, training site, and checkpoint evaluation; first add interactive policy evaluation, and then add training site sampling with overhead control |
| P1 export verification | ONNX checker, Runtime inference, joint/observation/action/frequency and calibration conventions of models and firmware | The existing normalized exporter has been called to package the source and evaluation records; this sample has been verified by independent inference, and the inference check and complete deployment compatibility check after each export have not yet been built in. | Add export verification results and specific failure reasons; downloadable does not mean deployable |
| P2 batch experiment | The queue saves parameter snapshots, sequential execution, and failure handling when entering the queue; the interface lists 14 types of actions and 35 recipes | A single active mission, two HD1910 recipes, five common advanced values | First do replication experiments and sequential queues, and then expand the proven action recipes one by one. |
| P2 training diagnostics | GPU/memory/temperature, estimated remaining, sub-award and course information | Currently iteration, reward, round length, sampling speed and log are the main ones | Display real resource data and sub-rewards, and explain the reasons for stagnation or failure; the time estimate must indicate the estimate |

## Designs that should be retained

- Default simple, advanced folding. The other party concentrates servers, queues, physical parameters, courses, etc. on long pages with rich functions; our new user entrance can be more focused. This judgment comes from page comparison, not user usability testing.
- The same light gray shell, duck logo, buttons and mobile navigation as the robot central control, reducing the learning cost between the two sets of tools.
- Fixed short trial runs and configuration matching checks for learning rates, seeds, and files.
- The real training process is paused/continued. The other party's pause queue allows the current training to continue; the other set of pause/resume is for the simulation viewer, and these operations cannot be regarded as the same capability.
- Experimental comparison, evaluation and continued training of selected checkpoints, clear demonstration markers and product sources.

## Implementation sequence

1. First complete the real small task closed loop of the target GPU to locate environment and engine interface problems.
2. Add cloud connection and interactive policy evaluation, allowing users to see their trained actions.
3. Improve post-export verification, model and firmware compatibility check.
4. Add queues, diagnostics and more proven recipes; keep the default simple interface.

This comparison did not activate paid cloud resources, modify the image, copy the other party's code, or commit to training convergence. Refer to the original part of the repository to declare a personal non-commercial license. If you reuse the code in the future, you need to check the license separately; this round only analyzes the interaction and implementation ideas.

### Subsequent implementation updates

On the same day, the independent action laboratory, the third HD1910 single-leg balance experimental formula, and the official V8 / kissqy V167 10 pre-training model source directories have been added. The catalog provides versions, hardware and acquisition links, but does not mean that local evaluation or continued training has been imported. The new training is still started from scratch; the community has the right to retain the permission of the original publisher and is not packaged into this project.

Training details have been added with real GPU model, utilization, temperature, video memory, CPU model, utilization and available temperature, memory readings, refreshed in about 3 seconds. WSL Unexposed CPU temperature display is unreadable. The above is the current overall status of the execution end; sub-rewards, courses, estimated completion time and historical resource curve have not yet been realized. Remote connection management and automatic installation still need to be implemented separately.

## Code and documentation basis

- [Project Training Instructions](https://github.com/kissqy/Microduck-kissqy/blob/525a215a19397767a073b782f57e97cf53683761/microduck-hd1910/training-console/README.md)
- [Realistic training, evaluation and export](https://github.com/kissqy/Microduck-kissqy/blob/525a215a19397767a073b782f57e97cf53683761/microduck-hd1910/training-console/training/runtime_adapter.py)
- [Training site sampling](https://github.com/kissqy/Microduck-kissqy/blob/525a215a19397767a073b782f57e97cf53683761/microduck-hd1910/training-console/training/live_view.py)
- [SSH deployment and connection](https://github.com/kissqy/Microduck-kissqy/blob/525a215a19397767a073b782f57e97cf53683761/microduck-hd1910/training-console/training/remote_ssh.py)
- [Independent remote service](https://github.com/kissqy/Microduck-kissqy/blob/525a215a19397767a073b782f57e97cf53683761/microduck-hd1910/training-console/training/remote_server_boot.py)
- [Training background keep alive](https://github.com/kissqy/Microduck-kissqy/blob/525a215a19397767a073b782f57e97cf53683761/microduck-hd1910/training-console/training/durable_manager.py)
- [Queue snapshots and pause semantics](https://github.com/kissqy/Microduck-kissqy/blob/525a215a19397767a073b782f57e97cf53683761/microduck-hd1910/training-console/training/training_queue.py)
- [Public verification records and unverified range](https://github.com/kissqy/Microduck-kissqy/blob/525a215a19397767a073b782f57e97cf53683761/microduck-hd1910/training-console/docs/Verification.md)
