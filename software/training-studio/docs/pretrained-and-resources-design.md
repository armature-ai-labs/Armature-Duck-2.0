# Pre-training model directory and execution-side resources · 2026-10-23

The user requests to add the kissqy trained model to the action lab and check the official V8; the training details need to show the GPU model, temperature, video memory, CPU and memory, and training progress. Following the established independent action laboratory and central control styles, it is split into two changes that can be independently accepted.

## Pre-trained model

Distinguish between training recipes and pre-trained models in Action Lab. The recipe creates a new experiment; the model entry displays the already weighted source, version, hardware, purpose, format, acquisition address, and verification scope. Filter by sources and keywords to explain current capabilities in detail. The interface does not disguise external weights as the native machine has completed the experiment.

The official source is fixed as `pollen-robotics/microduck-policies` V8(`665ae4eb20bfe13bca1ef4ea6d4bb6b4a096e448`), the manifest specifies XL330, 61 inputs, 14 outputs, 50 Hz. kissqy is fixed as `525a215a19397767a073b782f57e97cf53683761` The V167 release manifest, HD1910, contains ONNX visible in the source code and weights in the release package. The model acquisition link points to the original publisher, retains the attribution, version and license information, and does not redistribute models subject to personal non-commercial licenses.

The current access is to a directory of ready-made models that can be browsed and retrieved. ONNX does not have a complete PPO optimizer and training checkpoint, and the existing "continue training" cannot be used; simply 61→14 does not prove that commands, HOME, and servo dynamics are compatible. The page makes it clear that local assessment/continuation training is not connected and the current robot policy will not be rewritten. To add inclusion, you only need to expand the server list.

## Current execution end resources

Add resource panel to training details, through independent read-only `/api/resources` Get. Lazy startup in the background, cached system readings approximately every 3 seconds, GPU detection has a timeout, does not occupy training locks, and does not affect the original `/api/state` Polling. GPU supports multiple cards and displays model, load, temperature and video memory; CPU displays model, core, utilization and readable temperature; memory displays used/total amount. Epochs and throughput continue to come from actual training logs.

These are the current overall readings on the execution side. WSL CPU/memory is the visible range of the subsystem, and the GPU includes other processes; viewing completed experiments cannot be regarded as historical occupation. Missing temperature or unsupported driver fields return null and reason. Initial sampling and connection interruption show sampling in progress and data expired respectively, and zero occupancy is not forged. The demo environment does not generate fictitious hardware readings.

## Implementation and Acceptance

1. New `training_studio/pretrained.py` With versioned model manifest; testing unique IDs, fixed origins, HTTPS, format/hardware, non-renewable, and return replicas. Access `state.pretrained_models`.
2. New `training_studio/resources.py` and API; first test CSV null value/multiple cards, CPU differential, memory, temperature unavailability, timeout and cache/close, and then implement the detector. Real read of NVIDIA status of native WSL.
3. New `web/pretrained.js`, `web/resources.js`, update the action library and RunView; test query and formatting logic, accept source filtering, details, external links, null values, disconnections and resource display on the desktop and 390/320 width.
4. After independent review, Python/Node regression and browser testing are passed, it will be merged into the active branch. Only restart the original service when there are no active tasks, and retain all experiments. No training, model deployment, or paid cloud operations are triggered.
