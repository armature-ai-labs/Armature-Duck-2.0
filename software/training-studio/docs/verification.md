# Training platform acceptance record · 2026-10-22

## Passed verification

| Environment | Check | Result |
|---|---|---|
| Windows / Python 3.12 | `python -m unittest discover -s tests -v` | 54 items: 51 passed, 3 Linux-specific tests skipped |
| WSL Ubuntu 22.04 / Python 3.11 | Same backend test command | 54/54 passed |
| Node.js | `node --test tests/state.test.mjs` | 11/11 Passed |
| Edge / Playwright | `node dev/browser-check.mjs` | 1440×1000 desktop, 390×844 mobile phone process passed, no page exception or horizontal overflow |

Browser acceptance starts the isolated demo service, actually calling the HTTP API, without mocking the interface, and without bypassing the CSP. Covers access tokens, shared CAD loads, fixed 64 environments/5-run short runs, advanced settings fold retention, formal experiments, pause after saving checkpoints, round freeze, continue after refresh, stop, old checkpoint evaluation, certification download, export package content, new retraining from selected checkpoints, experiment comparison, search, model list, environment retest and mobile drawer. Modifying the learning parameters will result in a new short trial run, and the original formal training draft will still be retained.

Linux-specific tests use real operating system signals and CPU subprocesses, not simulated `killpg` or `waitid`:

- The counters of the main process and its descendants are frozen after SIGSTOP; they continue to grow after SIGCONT.
- The service is shut down during suspension and the owned process group is cleaned up.
- When the main process exits but the descendants still hold stdout, both the training and evaluation tasks can end and clean up the descendants.

## Review and Correction

The front and back ends have been independently reviewed for specifications and code quality, and there are no blocking items in the end. During the review, issues such as configuration mismatch can still be officially trained, checkpoint matching is inaccurate, pause control error carries checkpoint parameters, environment detection cache is not refreshed, exit cleanup race state, incompletely written checkpoints, log pipeline causes the task to not end, continued training name is too long, export of missing evaluation evidence and source information, etc.

## Validation boundaries

The above 2026-10-22 verification did not start NVIDIA GPU training. 2026-10-23 The following local GPU actual measurement has been added; the target cloud computer, long training and real machine still need to be accepted separately. Adapt the locked mjlab 1.3.0 and rsl-rl-lib 5.0.1 calling interfaces; a short test does not mean that the robot has learned to walk.

Demo ZIP package does not contain PT/ONNX weights. The duck file is used for archiving and verification and will not automatically rewrite the physical model. Pausing does not shut down the cloud computer or stop cloud platform billing.

## Central control style alignment review · 2026-10-23

- Adopt the actual color, font, duck logo, light sidebar, black capsule button, white card and gray three-dimensional stage of the central control; the mobile phone is changed to four bottom navigation.
- `node --test tests/state.test.mjs`: Passed on 11/11. The modified real demo browser passed the entire process, including authentication, CAD, task control, assessment export, comparison and mobile drawer; there were no page exceptions or failed resources.
- Independent review checks four routes in eight widths of 1440, 1024, 960, 840, 701, 700, 390, and 320 px. There is no horizontal overflow of the page, and the navigation selection is correct. The mobile drawer submit button is not blocked by the bottom bar, and the front and back tab focus remains in the dialog box.
- Fix the mobile chart scaling discovered by the review: SVG is laid out according to the actual width of the container, 320/390 px coordinates remain 12 px; empty data, single point, multi-point and window width switching all pass.
- In this round of style alignment, only the front end and documents were changed, and the training back end was not changed; the following is the real native verification added later.

## Native GPU short test run · 2026-10-23

Environment: Windows/WSL2 Ubuntu 22.04, NVIDIA GeForce RTX 5060 Ti 16 GB, driver 617.14, Python 3.12.14, actual installation of torch 2.9.1+cu128, mjlab 1.3.0, rsl-rl-lib 5.0.1. Use current `software/training` With the lock file, the isolated virtual environment was prepared through offline caching, with no changes to the training engine parameter definition or the lock file.

Manipulate the real mode page through Edge / Playwright, create `caa6a1c5de10`: HD1910 flatland, 64 environments, 5 rounds, save each round, seed 42, learning rate 0.001. There is no simulation API or training data.

| Check | Actual measurement results |
|---|---|
| CUDA emulation and PPO updates | 5 rounds completed, 7,680 samples, including startup loading which took 40.54 seconds |
| Metrics and Checkpoints | 5 indicator points,`model_0.pt` to `model_4.pt`;Used for the last file `torch.load(weights_only=True)` Read successfully, recursively check 76 tensors all finite |
| Policy Assessment | The last checkpoint completed 250 steps, generating H.264, 960×540, 50 FPS, 250 frames, 5 seconds video; the first and last frame decoding passed |
| Derivation and inference | The engine exports ONNX and model packages normally; ONNX checker passes, CPU Runtime inputs 61 dimensions and outputs 14 dimensions |
| PT/ONNX conformance | Use MLPModel with rsl-rl installed to strictly load all actor weights and normalization; 31 sets of random input comparisons with zero input + fixed seed, maximum absolute difference `1.9073486328125e-6`, passed `atol=1e-5, rtol=1e-4` |
| Browser after restarting | Real mode is ready; the saved experiment is reloaded, the evaluation video is actually played, the model package is downloaded successfully, and there is no page exception. |
| Regression verification | Windows Python 3.12: 53 out of 56 passed, 3 skipped; WSL Python 3.12: 56/56 passed; independent code review, no blocking entries |

Two environmental problems were discovered and fixed in actual operations: task cold import takes about 24 seconds, and the original pre-check of 20 seconds will give false alarms, now changed to 60 seconds; pre-check and training use different GL environments, and the display is still ready when EGL is missing. The running environment is now unified and the selected graphics backend is actually imported. Ubuntu reinstallation `libegl1` The post-real video is successfully generated. explicitly set `MUJOCO_GL` Will be retained. The repaired service has been restarted, the actual EGL/CUDA/task preflight passed, and the original experiments and products can still be read.

Source Boundary: Running baseline for Windows Git commits `adfb878cf944853aaa720dff4554fdab2dcaadb8` Add this pre-check repair. of this Windows worktree `.git` The path cannot be parsed directly by WSL Git, so the recorded `git_commit` is null, file SHA-256 reserved. in record `dependency_versions` is a summary of the multi-platform lock file, where torch shows cu129; above cu128 is from the actual interpreter read. This summary does not serve as proof of the installed version.

Local evidence is saved outside the workspace `Local record/training-local-20261023/`: Original logs, running snapshots, screenshots, product verification scripts and `artifact-verification.json`. Large logs and models are not included in Git. Representative product SHA-256:

- `model_4.pt`: `0caa0e69f38533d1694960aaa4e7d260625bc6dc803852b15f1e3df82015f9ac`
- `policy.onnx`: `673bc7e787a084df1f3a8593a43ce987d2a05472ee12097b393e1ddb7311da57`
- `rl-video-step-0.mp4`: `e967b6d33b4debc28a10a88fe026dbb2250f3cf51bae44b6c197aa1cc2119f3d`

This result covers a set of short test runs on flat ground. PT/ONNX consistency is an independent acceptance this time and has not been automatically added to each export process; it does not include GPU long training pause/resume actual measurement, undulating terrain training, cloud platform or real machine verification. See the operating steps [Short test run of local machine](local-smoke.md).

## Custom action description entry · 2026-10-23

- Added Chinese custom action guide, covering the official development process, existing ability boundaries, examples of one-leg standing requirements, jumping feasibility and circle acceptance. The source code is `web/custom-actions.md`, the static reading page is `web/guide.html`.
- The sidebar and the new training window provide access to read in a new tab. An independent source code review checked the upstream XL330 and local HD1910, Spin roller skating model, new tasks that have not yet been implemented, existing commands, and access restrictions to the fixed experimental directory, and found no clear issues.
- Use Edge to accept 1440×1000 and 390×844 on the current real service: the portal is opened successfully, the original form name is retained, all directory anchors exist, return to the training platform and source file access are normal, and there are no page exceptions or horizontal overflows.
- This round only adds new documents, static styles, document generation tools and reading links, without starting new training or changing the engine and server logic. Screenshots and acceptance records are in `Local record/training-custom-guide-20261023/`.
