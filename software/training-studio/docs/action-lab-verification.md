# Action laboratory acceptance · 2026-10-23

The first version now integrates the experimental HD1910 single-foot balance into existing trainers: select support foot, foot lift height and hold time, and use the original training, pause/resume, checkpoint, evaluation and export process. In the future, independent ones will be added according to user requirements. `#/actions` Action Lab, containing the current three built-in recipes. Community publishing and automatic installation are not yet implemented.

## Independent action library page acceptance

Directory metadata submission `6ca4d5f`, interface submission `109083a` Passed `a8e498f` merge `studio-dev`, the entrance is still serving the original 8094. The new content only involves the table of contents, navigation and documentation, and does not change the proven training engine.

- Node status and parameter test updated to **21/21**; Backend action recipe returns **13/13**.
- Edge/Playwright checks the isolation demo service and the original real service respectively: workbench entrance, left navigation, direct access, refresh, browser forward/backward, as well as classification, multi-keyword search, and no result clearing.
- The three recipes verify the model, text and single-leg target indication respectively. The directory itself does not create a WebGL view. Opening the preview only loads one view and releases it after closing; closing, Escape, Tab focus cycle and focus recovery pass.
- Both the card and the details entrance open the training settings of the correct formula, and the default is a short test run. The entire browsing and selection acceptance did not send any POST request to create the task.
- Check 1440, 768, 390, 320 pixel width. There is no horizontal overflow in the five-item navigation of the mobile phone, and the bottom operations of the preview and training drawer are visible. Geometry assertion waits for the drawer entry animation to end; screenshot has been manually checked.
- The original service confirms that the GPU environment is ready and there are no active tasks; old flat earth experiment `caa6a1c5de10` Experimenting with one foot `a930fbbab951` Reserved, single foot result is still 0/8, actual video can be played. Page exceptions and failed resources are both zero.
- No P1/P2 remaining from independent code review. This time there is no repeated launch of GPU training, and no new community online publishing function.

Evidence is located in the outer layer `Local record/training-action-lab-20261023/catalog-browser.mjs`, `catalog-validation/` with `catalog-validation-stable/`, including reports and screenshots of desktop and mobile phones. See the inclusion process [Contribute recipe](recipe-contribution.md).

## Verification scope

- Windows backend 73 items: 70 passed, 3 Linux-specific skips; WSL backend 73/73 passed.
- Node status and parameter test 18/18 passed.
- Engine parameters, configuration, sole geometry, HD1910 and NaN regression 46/46 passed.
- Real CUDA 4-environment, 30-step test passed: right foot command, 61D actor, 14D action, 50 Hz, limited critic/reward, local reset OK.
- Edge / Playwright at 1440 vs. 390 width checking target editing, centimeter conversion, recipe independent draft, copying, short test run access after changing parameters, demo evaluation logo and actual playback. No page exceptions or horizontal overflow.
- Independent specification and code review found an issue with evaluation initialization random seeds, which has been fixed and retested; no P1/P2 remaining.

The CPU test has a tuple/list type warning of the original configuration, and the GPU test has a prompt that the actuator name also matches site, but execution is not blocked. ONNX Runtime's CPU inference will print WSL GPU device detection warnings before CPU inference is actually completed; these prompts cannot be used as evidence of GPU training failure.

## Real training and products

Hardware is RTX 5060 Ti 16 GB, WSL2 Ubuntu 22.04, torch 2.9.1+cu128, mjlab 1.3.0, rsl-rl-lib 5.0.1. No changes have been made to the dependency lock file.

| Experiment | target | Result |
| --- | --- | --- |
| `1eddca56e439`, isolation service | Support the left foot, lift the foot 1 cm, and hold for 3 seconds | 64 environments × 5 rounds, 7,680 samples, 5 PT; actual evaluation and ONNX export completed |
| `a930fbbab951`, original 8094 service | Support the right foot, lift the foot 0.5 cm, and hold for 1 second | 64 environments × 5 rounds, 7,680 samples, including startup 28.9 seconds, 5 PT; actual evaluation, close-up video and export completed |

Official entrance experiment `a930fbbab951` Final acceptance of:

- 8 attempts triggered physical failure in advance,**Success 0/8**, actual total of 250 steps. Each budget includes a full 4.5-second period; failure will end early and is not a fixed cut into a short video each time.
- Video 960×540, 50 FPS, 250 frames, 5 seconds, all 8 attempts are retained; the browser actually plays successfully. The lens is adjusted from the default 3 m to 0.7 m, allowing the feet to be clearly seen.
- Initialize seed 42; reset seed 42–49 one after another. After the two revised evaluations, the number of termination steps is the same, and the average reward only has a floating point difference of about 3.43e-8. Sharing an initialization voltage/resistance sample 8 times does not mean covering the entire hardware randomization distribution.
- Checkpoint 76 tensors are all limited, actor weights and observation normalization are strictly loaded successfully.
- ONNX checker, 32 groups of zero/random input CPU inference passed, input 61 dimensions, output 14 dimensions; PT/ONNX maximum absolute difference `4.0531158447265625e-6`, passed `atol=1e-5, rtol=1e-4`.
- The saved environment YAML, run.skill, skill.json, assessment summary, ONNX command metadata, and exported ZIP targets are exactly the same.
- Export contract explicitly marked `runtime_adapter_required=true`, `hardware_validated=false`. The same input and output dimensions do not mean that they can be used directly on the original walking deployment end.

The final representative product SHA-256:

- `model_4.pt`: `b785059649269a9f18065e18050122a3acd571d06f5a96b387d8883cffab3b1e`
- `policy.onnx`: `2076ce787aaf20fc1b9c3dd83eba229d3d6dae09e6471739e7701c5b72e3c878`
- `rl-video-step-0.mp4`: `f547716356ba95f66bb76bef357277fda04151fdc054ab8a3691d3d0a90d8da6`

## Integration and Evidence

Developed in a separate workspace, from `9d0fe05` start; engine `2e5a3f1`, start random seed repair `9261167`, close-up lens repair `a168cc2` Merged `studio-dev`. At the same time, other submissions and `software/studio/docs/` File not tracked. Only restart when the original service has no active tasks, continue to use the original state directory, and old walking experiment `caa6a1c5de10` Readable. Temporary 8095/8096 service has ended and users continue to use 8094.

outer layer `Local record/training-action-lab-20261023/` Save browser scripts, running logs, screenshots and isolation verification;`stable-validation/` Save the inspection script, product report and final screenshot of the official entrance. The real run.json/product is still saved in the original `Local record/training-local-20261023/state/runs/a930fbbab951/`. Models and videos are not included in Git.

The Git path of the Windows worktree cannot be parsed directly by WSL Git, and the run record git_commit may still be null; the source file SHA-256 is retained. The new record has kept the actual installed version and the platform candidate version in the lock file separately to avoid writing the cu129 lock file candidate as the actual installed version.

## Conclusion boundary

This round proves that the configurable goal goes through real training, saving, full cycle attempts, actual playback and export.**There is no proof that the policy has learned to balance on one foot.**. Model geometry allowed for 5–20 mm foot lift, but reliable static balance was not demonstrated; short training failures were faithfully demonstrated.

Long training convergence, real long training pause/resume of new tasks, cloud platform and real machine deployment still need to be verified separately. Existing pause/resume regressions passed in service testing should not be represented as completion of these additional live tests. Jumping, precise circles, video imitation and community recipe release are still not currently within the scope of operation.
