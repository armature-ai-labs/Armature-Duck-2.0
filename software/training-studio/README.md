# Microduck Training Studio

A visual training workbench for Little Duck. Recommended parameters are used by default, and advanced settings can be expanded; it supports training curves, 3D models, checkpoint evaluation playback, pause/resume, experimental comparison and results export.

The interface follows the light gray color scheme, duck logo, black buttons and bottom navigation of the mobile phone of the robot central control Studio.

Action Lab provides two tabs: "Training Recipe" and "Pre-training Model". The ready-made model catalog permanently includes 10 XL330 models from the official V8 collection and 10 HD1910 models from kissqy V167, showing the source, hardware, version, license and upstream acquisition address. External ONNX is not automatically installed, evaluated, or retrained here, nor are they recorded as native experiments; new recipe experiments are still trained from scratch. Some community weights can only be obtained from the author's complete firmware release package.

Training details include execution-end resources refreshed approximately every 3 seconds: GPU model/utilization/temperature/video memory, CPU model/utilization/temperature, and memory. Linux/WSL use `/proc`, available CPU temperature sensor and timeout `nvidia-smi`, Windows uses system counters and driver tools; there is no need to install monitoring dependencies. Missing fields are left blank and explained why. The resource is the overall reading of the current execution end. WSL CPU/memory is the visible range of the subsystem and cannot be regarded as exclusive or historical occupation of a single experiment.

The training engine is located adjacent to [`../training`](../training/README.md), the robot central control is located at [`../studio`](../studio/README.md). This directory is an independent service. It uses the existing training project and does not need to update the robot image.

## Try it on this machine first

Requires Python 3.12. The service itself uses standard libraries, there are no build steps for web pages, and no dependencies are loaded from a CDN. Please keep adjacent `studio/web`, which provides web libraries and 3D models that are distributed with the repository.

```console
cd software/training-studio
python run.py --demo --open
```

Windows can also double-click `start-demo.cmd`;Linux/macOS executable `sh start-demo.sh`. Default address:<http://127.0.0.1:8093>.

Demonstration mode will start an independent lightweight quantum process to generate**Synthetic indicators, textual checkpoints and clearly annotated SVG schematic playback**, used to experience the operation process. It does not perform GPU policy training. The demo export package only contains records and does not contain deployable ONNX/PT weights.

## Practical training

On a prepared Linux NVIDIA GPU computer or Windows WSL2, use the training project of this repository and its locked dependencies. Real mode checks MuJoCo graphics backend, mjlab 1.3.0, CUDA and HD1910 task registration; does not automatically install packages, does not apply for cloud computers, and does not process recharges. See the operation of this machine [Short test run of local machine](docs/local-smoke.md).

```sh
cd software/training
uv sync --frozen --python 3.12
cd ../training-studio
../training/.venv/bin/python run.py
```

Open a new terminal forwarding port on this machine (fill in the user name and address according to your cloud computer):

```sh
ssh -N -L 8093:127.0.0.1:8093 Username@Cloud computer address
```

Then open <http://127.0.0.1:8093>. Available `--training-root /path/software/training` Specify engine location,`--state-dir /Persistent Directory/training-studio` Specify the recording directory. Closing the webpage will not stop training;**Closing the trainer service will stop the child processes it owns**. Long running times should be maintained via the Terminal Session Manager or Service Manager on the cloud computer `run.py` Running.

The service only listens to the local machine by default. If you really need to use it through other network portals, you can set `STUDIO_ACCESS_TOKEN` For later use `--host 0.0.0.0` Start; the page will ask for a token. It is recommended to use the SSH forwarding above to access the cloud computer from the local machine; for direct LAN connection, you need to use the listening address of the machine where the service is located. The token is only saved in the current browser session and is required for API and product downloads `X-Studio-Token`;Host/Origin verification remains on.

## A complete exercise

The "Action Lab" in the navigation is an independent recipe library page (`#/actions`), the entrance is reserved on the home page. You can search, filter by category, view model previews or text descriptions, and then use recipes to start training. Currently, walking on flat ground, undulating terrain, and single-foot balancing are marked with verification status; see the inclusion method of community contributions. [Action Recipe Contribution Instructions](docs/recipe-contribution.md).

Which is experimental **HD1910 single leg balance**Allows selection of support foot, foot lift height (0.5–2 cm) and holding time (1–5 seconds) without changing the code. The complete cycle includes preparation, lifting, holding and landing recovery. Three-dimensional target representation does not represent physical balance or training results. Jumping, precise circles and video imitation are not yet available.

See the development steps for zero-based operations, result judgment and new actions. [Getting started with Action Lab](web/custom-actions.md), can also be opened from the sidebar or the new training window.

1. Confirm that the test passes in "Computing Environment"; you can retest after installing dependencies.
2. Create a new experiment, select first **HD1910 Walking on flat ground**. First execution of pinning **64 environments, 5 rounds**A short test run to check the loading, simulation stepping and saving links. A short test run is not a training outcome.
3. Enter formal training after successful trial run. The number of parallel environments, number of training rounds, save interval, seeds, and learning rate can be expanded; the summary of changes will still be displayed after collapsing. After modifying the action target, learning rate, random seed or importing the file, you need to complete the short trial run of the matching settings again; the number of environments and rounds can be enlarged for formal training.
4. View raw training metrics, epochs, and logs. The percentage indicates the progress of the planned rounds and does not indicate the degree of mastery of the movements. 3D models can be rotated;**CAD models and demonstration actions cannot be used to judge policy performance**.
5. Pause, continue, or stop the task. Evaluate after selecting a checkpoint: the walking task generates 250 step replays; the balancing task performs 8 complete cycle attempts with seed records, and early failure will also retain the video and failure reasons. The page displays the number of successes, retention, and landing status. Replays correspond to selected checkpoints, not continuous real-time training footage.
6. Compare formal experiments with the same tasks and models; confirm the required checkpoints and export the model package, and then follow the existing simulation and real machine verification processes.

| Operation | Behavior |
|---|---|
| Pause | Linux uses the process group SIGSTOP to retain the policy, optimizer and video memory; the demo child process updates the interface after confirming the suspension |
| Continue | The paused state uses the original process to continue; the stopped/completed state creates a new experiment from the selected checkpoint and records the source |
| Stop | End the owned training process, retaining checkpoints that have been written; there is no guarantee that unwritten iterations will be saved |
| Assessment | After training is stopped, run step-capped inference on selected checkpoints and generate video |
| Export | Call engine `scripts/export.py`, retains its built-in observation normalization, and packages ONNX, checkpoint, configuration, and provenance records |

Pause still occupies video memory.**Will not automatically shut down the cloud computer or stop platform billing**. The same service performs only one training, evaluation, or export operation at a time. Restarting the service will mark the old unfinished tasks as interrupted and operate other processes without relying on the PID in the record.

## Archives and Results

Support import `microduck-studio-duck-profile/v1` JSON (up to 64 KiB). The files are saved with the experiment for verification.**Will not automatically overwrite mass, inertia, joint zero position or servo configuration during training**. The current HD1910 formula is a simulation baseline and still needs to be independently verified with its own physical product.

The service record defaults to `state/runs/<id>/`, the engine raw log and PT checkpoint are still `../training/logs/rsl_rl/`. Keep these two points during backup or migration; the interface records the original path of the reference engine checkpoint. The exported ZIP can be saved separately, but there is no "Upload ZIP to restore training" entry in this version.

Balance tasks using independent `microduck_hd1910_balance` Experiment directory and put `skill.json` Used for training, continued training, evaluation and export. Export packages contain command conventions. Although the policy is still 61-dimensional observation, 14-dimensional action, and 50 Hz, the meaning of its command slots has changed, and the existing walking deployment end needs to adapt to phase scheduling; single-leg balancing has not yet completed real-machine verification.

One-legged balancing has completed two sets of real GPU short test runs, 8 evaluations, and ONNX consistency checks on the left and right. The current success rate of the 5-round policy is 0/8, which only proves that the link is available. See details [Action Laboratory Acceptance](docs/action-lab-verification.md). For the positioning and contribution process of the community action recipe library, see [Design Notes](docs/action-lab-design.md#follow-up-positioning-community-action-recipe-library), sharing and automatic installation have not been implemented yet.

The HD1910 flatland task has completed the real 64 environment, 5 rounds of training, PT saving, 250-step video evaluation and ONNX export on WSL2 / RTX 5060 Ti, and independently checked the PT/ONNX inference consistency. See details [Acceptance record](docs/verification.md). Undulating terrain, long training, target cloud computer and real machine deployment still need to be separately inspected; short test runs do not prove that the movements have been matured.

## Development verification

```console
python -m unittest discover -s tests -v
node --test tests/state.test.mjs
```

Browser acceptance uses Playwright. The script starts an isolated demo service by itself, sets the test token, actually calls the interface and saves the screenshot. settings `PLAYWRIGHT_MODULE_ROOT` for existing `node_modules` The path can be used to reuse the installed Playwright; Playwright can also be installed in the development environment.`BROWSER_EXECUTABLE` Chrome/Edge executable file can be specified,`PYTHON` Python 3.12 can be specified. There is no need to install browser dependencies to run the previous unit tests.

```console
node dev/browser-check.mjs
```

The acceptance output is written to the system temporary directory by default and is available. `BROWSER_CHECK_OUTPUT` Specify directory. Testing does not connect to cloud platforms, GPUs, or robots. See design and API conventions [design.md](docs/design.md), see the implementation acceptance list [implementation-plan.md](docs/implementation-plan.md), please see the results of this test and review [verification.md](docs/verification.md).

Action Guide with `web/custom-actions.md` is the source file. After modification, run it in the document editing environment with Python-Markdown installed. `python dev/build-guide.py`, generated by synchronous submission `web/guide.html`. Web pages use generated files directly; there is no need to install Markdown or perform a build to run the training bench.

## Signature

The original code in this directory uses the repository Apache-2.0; the documents are retained according to the corresponding document license of the repository. Shared models, web libraries and training engines are subject to their respective licenses, see [NOTICE.md](NOTICE.md).

Comparison of similar projects and next step priorities see [kissqy training control comparison](docs/reference-comparison-2026-10-23.md).
