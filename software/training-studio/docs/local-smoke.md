# Short test run of local machine

Choose first **HD1910 Flat Walking → 64 Environments → 5 Wheels**. The "Start Short Test Run" on the page will automatically use this set of parameters and save them once for each round. The training engine samples each environment for 24 steps per round, so the total `64 × 24 × 5 = 7,680` strip sampling; log round number starts from 0, the last file is `model_4.pt`.

## Operate in the interface

1. Start the real training service and open the address it displays. Confirm that the real mode, CUDA, graphics backend and task checks pass in "Computing Environment".
2. Click "New Training", select "HD1910 Flat Walking", fill in the experiment name, and click "Start Short Test Run". Keep the default seed and learning rate at first.
3. Waiting status changes to Complete. 5 indicator points should appear and `model_0.pt` to `model_4.pt`, ​​the log has accumulated 7,680 steps.
4. Choose the last one `model_4.pt` Conduct an evaluation and view a 250-step, ~5-second policy replay. The CAD appearance of the training area is different from the evaluation video purpose.
5. Export the model package and confirm the download is successful. Before deployment, check the model and robot configuration and conduct independent simulation verification.

5 rounds checking only loading, GPU emulation, optimizer updates and production flow. Negative rewards, duck falls or unstable movements are not enough to determine the failure of this short test; the key points are exit without error, limited indicators, checkpoints that can be loaded, and videos that can be played. Pass this test first before arranging long training.

## Windows uses WSL2

The real training service is executed in Linux; Windows is responsible for the browser interface. NVIDIA driver is required to support WSL CUDA, within WSL `nvidia-smi` The graphics card is visible and Python 3.12 and uv are installed. The following command is executed in the WSL project root directory:

```sh
export PATH="$HOME/.local/bin:$PATH"
cd software/training
uv sync --frozen --python 3.12
cd ../training-studio
../training/.venv/bin/python run.py --port 8094
```

Then open in Windows browser <http://127.0.0.1:8094>. 8094 is used to distinguish the demonstration service from the default 8093; do not add it when starting `--demo`.

The default graphics backend is EGL, and environment preflight and training/evaluation use the same settings. Ubuntu 22.04 if missing `libEGL.so.1`, system package needs to be installed `libegl1` Retest later. explicitly set `MUJOCO_GL` will be retained, and the system dependencies of the selected backend must also be prepared. The preflight only checks whether the graphics library can be loaded, and the actual rendering passes the policy evaluation video verification.

Registering all tasks for the first time may take tens of seconds, preflight allows up to 60 seconds. Closing the webpage does not stop the service; closing the operation `run.py` The terminal will end the task it owns. Before changing the startup directory or recording directory, be sure to keep the training engine log and service state records.

## This actual measurement

2026-10-23, Windows + WSL Ubuntu 22.04, RTX 5060 Ti 16 GB, Python 3.12.14, torch 2.9.1+cu128, mjlab 1.3.0: The above 5 rounds are completed in about 41 seconds (including startup loading), and 5 PTs are generated. Evaluation results in 960×540, 50 FPS, 250 frames video. ONNX checker and 32 groups of input PT/ONNX inference checks passed. Elapsed time is a current measurement and may differ for first kernel compilation or for other machines.
