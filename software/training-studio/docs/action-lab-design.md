# Movement Lab: One-Leg Balance

Date: 2026-10-23. The user has authorized the first zero-code action gameplay within the existing training platform.

## User flow

According to the final layout specified by the user, the Action Lab is an independent page within the same training platform. `#/actions`, juxtaposed with the training workbench in the left navigation and bottom bar of the mobile phone. The home page retains the browsing entrance. The recipe library first contains the existing flat ground walking, undulating terrain, and single-leg balancing, and supports search, filtering by category, as well as preview and text description. After selecting the recipe, enter the existing new training drawer without creating another product or server.

Single-foot balance: The user selects the supporting foot (left/right of the robot itself), how much to raise the other foot, and how long to keep it; the advanced training parameters are still folded. Recipe card from backend `catalog` Metadata reads category, tag, preview type, source and verification status; only loads the 3D preview being viewed at a time to avoid creating a large number of WebGL scenes at the same time when the recipe increases. Text instructions are also full card types and do not require videos for every recipe.

The three-dimensional target indication shows the left and right feet and the direction of lifting the foot, and is marked with "Target indication·Non-training results". Drawings do not claim accurate kinematics or balance verification. The created experiment saves the action parameters, and the parameters are read-only; copy the experiment or short test run and transfer to formal training to inherit the parameters. Modifying the action target requires a new matching short test run. Actual policy effects only come from physical evaluation videos of selected checkpoints.

## Fixed interface

- Recipe `hd1910-single-leg`, task `Mjlab-Balance-Flat-MicroDuck-HD1910`, Experiment directory `microduck_hd1910_balance`.
- Request and record added `skill` Object:`support_side` for `left/right`; `lift_height_m` 0.005–0.02, default 0.01;`hold_seconds` 1–5, default 3. Reject Boolean values, non-limited values, unknown fields, and walking recipe entrained skill parameters.
- Recipe metadata added `experiment_name`;Single leg formula provided `skill_defaults` and `skill_limits`, the front end displays centimeters and seconds according to the back end range. The new formula defaults to 256 environments, 1000 rounds, and 25 rounds of saves; the short test run still forces 64 environments, 5 rounds, and saves each round.
- Action parameters are added to short test run matching, recovery, export source and evaluation. There are no old walking records `skill` Maintain compatibility; does not accept arbitrary task names, paths, or command fragments.
- The log directory of each recipe is obtained from the server whitelist. Training log identification, PT scanning, recovery path, and evaluation/export checkpoint verification must be consistent.

## Training engine

Deep copy from HD1910 speed configuration, retaining Feetech BAM, 61D observation, 14D motion, 50 Hz, NaN guard and matching physics randomization. Added exclusive commands, bonuses, and stage progression; removed gait bonuses/lessons that would negate foot lift or override commands. Only the selected supporting feet are trained on the left and right, and unconditional mirror loss is not enabled.

The action includes stabilization, foot lifting, holding, landing, and ending when both feet are stable; the complete cycle and parameters are fixed with the experiment. Reward and success judgment must check the correct supporting foot, foot lifting height, trunk posture, slipping, disabling body grounding, foot recovery, and preventing the foot from leaving the ground after falling to cheat the reward. The new command semantics are recorded separately, and it cannot be claimed that the old robot runtime can be used directly just because the input and output dimensions are the same.

Training CLI uses typed command configuration fields to pass parameters; evaluation and export use the same verification function to apply and save parameters before creating the environment. The existing normalized export path is retained, the dependency lock file is not changed, and the existing walking recipe behavior is not changed.

## Acceptance

1. CPU configuration/bonus testing: range, left and right mapping, phase boundaries, termination/success gating, finite values, 61/14/50 contract, old factory isolation; checks that candidate poses and geometries support goals.
2. Service regression: matching short test runs, old records, recipe isolation paths, error parameters, pause/continue training, export parameters and sources.
3. Front end: draft, unit conversion, left and right switching, short test run access control, copy, result display and mobile layout. Objective statements shall not serve as evidence of evaluation.
4. Real GPU: 64 environments 5 rounds, save PT, evaluate multiple times over full cycle, real video, export ONNX and check inference. Record the actual number of successes; successful exit from training does not equal success of the action.
5. Integrate back to the stable workspace, retaining existing experiment and service status. Only restart the service when there are no active tasks.

## Boundary

The first version completes the single-leg balance configurable training closed loop. Jumping and precise circles are not shown as runnable templates. Long training convergence and real machine effects are reported based on actual evidence and are not replaced by schematic animations or short trial runs.

## Follow-up Positioning: Community Action Recipe Library

Users further clarified: Action Lab should host action tasks written by community authors, allowing ordinary users to choose and train, without requiring everyone to write reward code from scratch. The first edition of One-Leg Balancing is a complete example of this process. Community publishing, review, downloading and automatic installation have not yet been implemented.

The recipe in planning should include: author and source, license, recipe version, adapted hardware and engine version, action description, adjustable parameters and range, training rules, success and failure determination, evaluation conditions and sample videos. Parameters should be entered into training, continued training, evaluation and export at the same time. Users should keep their own experimental records after modifying the target.

The contribution process is prioritized in the repository PR: The author implements the tasks and tests → the maintainer reviews the compatibility and verification evidence → includes it as an optional recipe → formal training after the user’s short test run. Currently, tasks are still whitelisted on the server side; future pages cannot treat any upload script directly as an audited built-in capability.

The verification status of the recipe card needs to express "training link passed", "action completed under specified conditions" and "real machine verified" respectively. A successful exit or several short trial runs cannot be upgraded to a learned action. The existing policy weights are optional independent results, indicating the source and corresponding target, and are not confused with the training formula.

The page will subsequently render cards and parameter forms based on recipe metadata, gradually reducing the hard coding of action names. First stabilize the recipe agreement and contribution samples, and then build the sharing entrance; there is no new account, upload service or community backend in this round.
