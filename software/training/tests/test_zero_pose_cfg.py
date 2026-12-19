"""The ZeroPose HD1910 tasks train around the all-zero pose; the base tasks keep STAND2."""

import mjlab_microduck.tasks  # noqa: F401  (registers tasks)
from mjlab.tasks.registry import load_env_cfg


def test_zero_pose_task_uses_all_zero_home():
    for terrain in ("Flat", "Rough"):
        cfg = load_env_cfg(f"Mjlab-Velocity-{terrain}-MicroDuck-HD1910-ZeroPose")
        assert cfg.scene.entities["robot"].init_state.joint_pos == {".*": 0.0}


def test_base_hd1910_task_keeps_stand2_home():
    cfg = load_env_cfg("Mjlab-Velocity-Flat-MicroDuck-HD1910")
    assert cfg.scene.entities["robot"].init_state.joint_pos[r".*neck_pitch.*"] == 0.3491


def test_walk_bundle_contract_carries_the_trained_home():
    import importlib.util
    from pathlib import Path

    spec = importlib.util.spec_from_file_location(
        "package_hd1910_walk", Path(__file__).parents[1] / "scripts" / "package_hd1910_walk.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    task = "Mjlab-Velocity-Flat-MicroDuck-HD1910-ZeroPose"
    c = mod.build_contract(task, load_env_cfg(task))
    assert c["task_adapter"] == "hd1910-v1" and c["slot"] == "walk"
    assert all(j["home_rad"] == 0.0 for j in c["model"]["joints"])
    assert c["model"]["actuators"][0]["kp_fw"] == 5.0
    assert c["model"]["actuators"][0]["parameter_file"]["sha256"].startswith("ef2d51adfb1c")
    base = mod.build_contract("Mjlab-Velocity-Flat-MicroDuck-HD1910",
                              load_env_cfg("Mjlab-Velocity-Flat-MicroDuck-HD1910"))
    homes = {j["name"]: j["home_rad"] for j in base["model"]["joints"]}
    assert homes["neck_pitch"] == 0.3491 and homes["left_hip_pitch"] == -0.4579
