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
