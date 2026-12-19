"""Package an exported HD1910 walk ONNX as a Studio model archive (zip).

The archive holds policy.onnx, manifest.json and deployment-contract.json in the
"hd1910-v1" contract format that robotd (fanhao375/microduck, deployment.rs)
and Studio (software/studio/studio/model_package.py) accept. robotd takes the
walk model's per-joint ``home_rad`` as the robot's deployment HOME, so a policy
trained around another default pose (e.g. the ZeroPose task) brings its own
stand pose with it and needs no firmware rebuild.

Every value is read from the task's env cfg, so the contract describes what the
policy was actually trained with.

    uv run --frozen python scripts/package_hd1910_walk.py \
        Mjlab-Velocity-Flat-MicroDuck-HD1910-ZeroPose walk_zeropose.onnx \
        --out walk_zeropose_bundle.zip --name "Walk (Zero Pose)"
"""
from __future__ import annotations

import argparse
import hashlib
import json
import zipfile
from pathlib import Path

JOINTS = (
    "left_hip_yaw", "left_hip_roll", "left_hip_pitch", "left_knee", "left_ankle",
    "neck_pitch", "head_pitch", "head_yaw", "head_roll", "right_hip_yaw",
    "right_hip_roll", "right_hip_pitch", "right_knee", "right_ankle",
)
TERMS = ("base_ang_vel", "projected_gravity", "joint_pos", "joint_vel", "actions",
         "command", "head_command", "body_command")


def _callable(func) -> str:
    return f"{getattr(func, '__module__', '')}.{getattr(func, '__name__', str(func))}"


def _home(cfg) -> list[float]:
    import re

    joint_pos = cfg.scene.entities["robot"].init_state.joint_pos
    home = []
    for name in JOINTS:
        hits = [v for pattern, v in joint_pos.items() if re.fullmatch(pattern, name)]
        if not hits:
            raise SystemExit(f"no default position for {name}")
        home.append(float(hits[0]))
    return home


def build_contract(task: str, cfg) -> dict:
    actuators = cfg.scene.entities["robot"].articulation.actuators
    if len(actuators) != 1:
        raise SystemExit("expected exactly one BAM actuator cfg")
    act = actuators[0]
    bam = Path(act.json_path).read_bytes()

    terms = {}
    obs = cfg.observations["actor"].terms
    if tuple(obs) != TERMS:
        raise SystemExit(f"actor observation terms differ from the 61D contract: {tuple(obs)}")
    for name, term in obs.items():
        if term.clip is not None or term.scale not in (None, 1.0):
            raise SystemExit(f"{name}: clip/scale is not supported by robotd")
        params = {k: v for k, v in term.params.items() if isinstance(v, (int, float, str, bool))}
        terms[name] = {"func": {"callable": _callable(term.func)}, "params": params,
                       "clip": None, "scale": None, "history_length": 0}

    action = cfg.actions["joint_pos"]
    twist = cfg.commands["twist"].ranges
    return {
        "schema": "microduck-deployment-contract/v1",
        "task": task,
        "task_adapter": "hd1910-v1",
        "slot": "walk",
        "input_dim": 61,
        "output_dim": 14,
        "obs_normalizer": "baked_in_onnx",
        "control_hz": 50.0,
        "model": {
            "joints": [{"name": n, "home_rad": h} for n, h in zip(JOINTS, _home(cfg))],
            "actuators": [{"kp_fw": float(act.kp_fw), "parameter_file": {
                "name": Path(act.json_path).name, "sha256": hashlib.sha256(bam).hexdigest()}}],
        },
        "onnx_metadata": {"joint_names": ",".join(JOINTS)},
        "actions": {"joint_pos": {"scale": float(action.scale), "offset": float(action.offset),
                                  "use_default_offset": bool(action.use_default_offset),
                                  "clip": action.clip}},
        "inference_action_scale": {"value": 1.0, "baked_into_onnx": False},
        "action_ema_old_weight": 0.0,
        "observations": {"terms": terms},
        "commands": {
            "twist": {"ranges": {"lin_vel_x": list(twist.lin_vel_x),
                                 "lin_vel_y": list(twist.lin_vel_y),
                                 "ang_vel_z": list(twist.ang_vel_z)}},
            "head_pose": {"ranges": [list(r) for r in cfg.commands["head_pose"].ranges]},
            "body_pose": {"ranges": [list(r) for r in cfg.commands["body_pose"].ranges]},
        },
        "note": "Trained unfiltered: set Studio Control Feel head/legs lowpass to 1.0 if possible.",
    }


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("task")
    p.add_argument("onnx", type=Path)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--name", default=None)
    a = p.parse_args()

    import mjlab_microduck.tasks  # noqa: F401  (registers tasks)
    from mjlab.tasks.registry import load_env_cfg

    cfg = load_env_cfg(a.task, play=False)
    contract = build_contract(a.task, cfg)
    policy = a.onnx.read_bytes()
    digest = hashlib.sha256(policy).hexdigest()
    manifest = {"schema_version": 2, "obs_len": 61, "action_len": 14, "task": a.task,
                "name": a.name or a.task, "kind": "perpetual", "onnx_sha256": digest}
    with zipfile.ZipFile(a.out, "w", compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr("policy.onnx", policy)
        z.writestr("manifest.json", json.dumps(manifest, indent=2))
        z.writestr("deployment-contract.json", json.dumps(contract, indent=2))
    homes = {j["name"]: round(j["home_rad"], 4) for j in contract["model"]["joints"]}
    print(f"Wrote {a.out} (onnx sha256 {digest[:12]}), home_rad: {homes}")


if __name__ == "__main__":
    main()
