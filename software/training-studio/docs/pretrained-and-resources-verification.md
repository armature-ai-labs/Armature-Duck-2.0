# Pre-training directory and computing resource acceptance · 2026-10-23

In this round, the source directory of the ready-made model is added to the action laboratory, and the current resource monitoring of the execution end is added to the training details. No changes were made to the training algorithm, robot policy, or original experimental status.

## Model source

- Official [V8](https://huggingface.co/pollen-robotics/microduck-policies/blob/665ae4eb20bfe13bca1ef4ea6d4bb6b4a096e448/manifest.json): Fixed `665ae4eb20bfe13bca1ef4ea6d4bb6b4a096e448`, 10 ONNX, XL330, 61D observation, 14D motion, 50 Hz. Early independent walking/standing models remain in the V8 collection; default walking is VelStand.
- [kissqy V167](https://github.com/kissqy/Microduck-kissqy/blob/525a215a19397767a073b782f57e97cf53683761/microduck-hd1910/firmware/verification/v167/arm64-models.json): Fixed `525a215a19397767a073b782f57e97cf53683761`, 10 HD1910 models, 4 of which require casters. Author audit for QEMU ARM64 inference,`hardware_tested=false`, does not mean that the physical evaluation of this project has been completed.
- All 15 standalone ONNX's upstream byte streams SHA-256 matched; all 10 ONNX within the 34,138,802 byte firmware package also matched. No weights are copied into the product or execution model. There are no PT/PTHs among the 161 members of the package, nor the full Git tree; no inference is made for other unexamined packages.
- Each of the 20 entries has hardware, author, fixed version, SHA, actual byte size, license and access. In-package weights and single-file links are marked separately, and community-restricted weights are still distributed by the original publisher.
- Currently only source description and upstream acquisition are provided, and there is no access to local simulation, automatic installation or continued training of external models. The new recipe experiment is trained from scratch, and the original checkpoint continuation training process maintains the original constraints.

## Resources and Interactions

- Windows Python test 93 items: 90 passed, 3 Linux-specific skips; WSL Python 93/93; Node 26/26.
- An independent review found that cross-machine clock comparisons can falsely report out-of-date data, reported in `7598562` Change to the sample age calculated by the server's monotonic clock, plus the local elapsed time after the browser receives it; the remote clock difference and page hang regression pass. No P1/P2 remaining for review.
- Browser acceptance of the isolated demo service and the original 8094 real service passed: 20 models, source/category/keyword filtering, source address and SHA of all details, mobile phone details button, original recipe entry, real resource sampling, disconnection to retain old readings/expiration mark/restore, and stop front-end polling after leaving the experiment. Zero page anomalies, browsing and choosing not to send a training POST.
- Real service reads RTX 5060 Ti (16311 MiB total memory), i5-14600KF (20 logical cores), CPU utilization and WSL memory (16640778240 bytes total). GPU temperature changes with sampling; CPU temperature is null because WSL does not expose the corresponding sensor. The resources come from the entire execution end and are not claimed to be exclusive for this training.
- Desktop 1440 and mobile 320 width check and manually view screenshots. Original stop experiment `9843544f2296` The 0/1000 round, 9 seconds, and 0 checkpoints are still retained; the other three old experiments are also completely retained. Only update restarts when the service has no active tasks and the GPU environment is still ready.

## Evidence

outer layer `Local record/training-action-lab-20261023/` Save `pretrained-source-package-audit.json`, `kiss-model-inventory.json`, official refs/manifest/tree, and `models-resources-browser.mjs`.`models-resources-validation-stable/` Save the report and screenshot of the original 8094 service,`models-resources-validation/` Save quarantine acceptance.`pretrained-ui-mock/` This is a UI boundary test that explicitly uses simulated resources and is not used as evidence of real hardware.

No real GPU training, paid cloud computers or robot actions are started in this round; only a synthetic training record is created in the isolated demo service to display the resource panel.
