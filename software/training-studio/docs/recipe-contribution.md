# Include an action recipe

The Action Lab is the recipe library within the training bench. Currently, repository maintainers collect tasks through code and PR, and users select recipes, set parameters, and train on the page. Web page upload, remote download, automatic installation and community account system have not yet been implemented.

## What the author delivers

An action recipe that can be included must also provide:

1. Action target, starting state, ending state and failure condition.
2. Adapted robot model, servo and engine versions.
3. Really registered training tasks, reward and termination rules, sensible defaults, and independent experiment directory.
4. The type, range and unit of the parameters can be modified; parameters must be passed through training, continued training, evaluation and export.
5. Complete cycle evaluation method and success determination; cumulative rewards cannot be used to directly replace whether the action is completed.
6. Testing, short test runs, raw video and known limitations. When there is no actual playback, text description can be provided first.
7. Author, source code source, license and version information. The trained weights are used as independent optional results, with corresponding recipes and goals indicated.

## Current collection position

The engine task is located at `software/training/src/mjlab_microduck/tasks/`, registered in the task registry. Use of training bench `software/training-studio/training_studio/config.py` The server whitelist does not accept the page to directly execute any task name or script.

Current single-leg balancing examples include `balance_parameters.py`, `microduck_balance_env_cfg.py`, related `mdp.py` Functions and tests. To add other types of actions, you need to implement parameter verification and CLI transfer suitable for them. The three fields of single-leg balance cannot be directly applied.

per recipe `catalog` Metadata determines what Action Lab shows:

| field | Purpose |
| --- | --- |
| `category` | Page classification, such as walking, balance |
| `tags` | Tags for search |
| `preview_kind` | Currently supported `robot_model`, `balance_target`, `text` |
| `source_label` | Current card source description, does not replace source code signature and license |
| `verification_state` / `verification_label` | Verification status and user-readable label |
| `instructions` | A brief description of the steps or goals of this action |

3D models or target representations must be marked as non-training results. When adding video/picture preview types in the future, the actual strategies, goals, conditions and sources need to be recorded together, and the demonstration animation cannot be displayed as a video of successful training.

## How to review and display verification status

Review hardware and task interfaces before running CPU test, 64 environment × 5 short test runs, full motion evaluation and export verification. The pages are displayed separately:

- **Not verified yet**: Indicates that the task exists and the corresponding verification evidence has not been obtained.
- **Short test run passed**：The training and product links are running smoothly, which does not mean that the action has been learned.
- **Action verification result**: Gives the number of successes, attempts and failures under fixed goals and conditions.
- **Real machine verification results**: Separately record hardware, deployment interfaces and actual measurement evidence.

The current page only has three recipes built into the project. Single-leg balancing has passed a real short test run, and the action success rate of the 5-round policy is still 0/8; the undulating terrain has not yet been verified by the GPU for this project. The same evidence standard is used for future community author recipes.
