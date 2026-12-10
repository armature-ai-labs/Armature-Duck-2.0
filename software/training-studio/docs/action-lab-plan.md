# Action Lab Implementation Plan

> **For agentic workers:** Use subagent-driven-development to implement this plan task by task, with independent specification and quality reviews.

**Goal:** Users can set single-leg balance targets on existing training pages and use the real engine to train, evaluate, save and export.

**Architecture:** The exclusive HD1910 task undertakes physical actions; the service passes limited skill parameters into training, evaluation, export and archiving; the existing Preact drawer adds visual configuration. The recipe whitelist uniformly determines the experimental path, and all process ownership rules follow existing services.

**Tech Stack:** Python 3.12 stdlib service, mjlab 1.3.0 / rsl-rl 5.0.1, WSL2 CUDA, Preact/Three.js, unittest/pytest/Node/Playwright.

## 1. Environment and Baseline

- [x] from `9d0fe05` Establish an independent workspace and retain stable services 8094.
- [x] Windows backend 56 (53 passed, 3 skipped), Node 11 passed.
- [x] Lock virtual environment offline `/root/.cache/microduck-action-lab-20261023`, editable points to the new workspace; the stable environment will not be changed.

## 2. Added new balancing engine

Files: `software/training/src/mjlab_microduck/tasks/microduck_balance_env_cfg.py`, `tasks/mdp.py`, `tasks/__init__.py`, `scripts/export.py`;New `tests/test_balance_cfg.py`, `tests/test_balance_mdp.py`.

- [x] First write the configuration, stage, left and right feet, error parameters and success judgment failure use cases, and run to confirm that the new task is missing and causes failure.
- [x] Implement dedicated commands, parameter application functions, reward and success counting, correct HD1910 physical configuration and registration. The field is fixed to `support_side`, `lift_height_m`, `hold_seconds`.
- [x] Validate parameters to change environment configuration via real CLI parsing and evaluate/export application functions using the same parameters.
- [x] Run CPU tests and geometry/attitude measurements to record the feasibility boundaries of the target. The new test should verify that the foot lift cannot be successful when falling to the ground, the left and right switching is correct, and the foot still needs to be landed after completing the hold.

## 3. Server-side recipes and parameters are connected

Files: `training_studio/config.py`, `commands.py`, `service.py`, `environment.py`, `evaluate.py`;New `tests/test_skills.py`.

- [x] Use a real CPU to demonstrate the child process to test the skill. After the parameters are changed, the formal training qualification will be lost; the old walking records still match; the process will not be created when the parameters are invalid.
- [x] `validate_skill(recipe_id, value)` Return normalized parameters or None;`experiment_for(run)` Only check server whitelist and verify task id; all log/checkpoint paths use it instead.
- [x] New records, restores, source ZIPs, and evaluation parameters are all saved in a consistent skill; real commands only use fixed flags and verified values.
- [x] The evaluation covers a full cycle and multiple attempts, and each result and sub-statistics are saved; the read summary is displayed under the selected checkpoint, and the failure results must also be visible.
- [x] Run full Windows/WSL backend tests and engine parameter passing integration tests.

## 4. Zero code operation on the same page

Files: `web/skillform.js`, `state.js`, `newrun.js`, `views.js`, `ui.js`, `styles.css`, `tests/state.test.mjs`.

- [x] Write parameter normalization/short test run matching/unit conversion/summary Node test first.
- [x] Home page Action Lab entrance, new recipes and basic skill controls, scoped from the backend; retain each recipe draft.
- [x] Reuse Duck3D to create clearly labeled target representations; kinematic centimeter values are not fictitious from the drawing. Shows complete stage descriptions with left and right foot text.
- [x] Correct the old hard coding that non-rough always displays flat ground; experiment details, replication, comparison and checkpoint evaluation all display the corresponding action targets and results.
- [x] 1440/390 width browser test: action settings, old recipe switching, draft, variable parameter access control, parameter submission, distinction between details and true/demo results, no overflow/page exception.

## 5. Authentic Verification and Delivery

- [x] Independent specification review, then independent code quality review; fix specific issues.
- [x] New service isolation status, the browser starts a real balanced short test run 64×5, and checks the logs, PT, and action configuration YAML.
- [x] Evaluate multiple times according to the complete action cycle, actually play the video; export ONNX, check input and output, limited values and PT/ONNX consistency.
- [x] If the short test run only proves the link, clearly report the success rate and retain the experimental template, and do not claim that the actions have been learned; if debugging rewards are needed, first check the actual test failure and then modify it.
- [x] Update the usage guide and acceptance record, and merge it into the stable workspace after submission; retain other user changes, and switch services after confirming that there are no active tasks.
