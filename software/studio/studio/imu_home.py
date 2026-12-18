"""Expected trunk attitude at HOME from live joint angles (orientation-only forward kinematics).

Policy training (MJCF STAND keyframe) has a level trunk with both soles flat. On the real duck the knees,
hips and ankles never sit exactly at HOME, so the trunk really leans a little. Studio uses this module to tell
the two apart: with both feet assumed flat on the floor, the joint angles alone predict how much the trunk
should lean; whatever the IMU reads beyond that is mounting error.

Model data: imu_home_kinematics.json, generated from the training MJCF by tools/gen_imu_home_kinematics.py
(orientations only; link lengths do not affect sole orientation). Pure stdlib so it runs on the duck.
"""
import json
import math
import os

from . import imu_calib as M

JOINT_NAMES = ("left_hip_yaw", "left_hip_roll", "left_hip_pitch", "left_knee", "left_ankle",
               "neck_pitch", "head_pitch", "head_yaw", "head_roll", "mouth",
               "right_hip_yaw", "right_hip_roll", "right_hip_pitch", "right_knee", "right_ankle")
FEET_AGREE_MAX_DEG = 3.0     # Left/right sole predictions further apart than this: a foot is not flat, or joints are off
LEAN_MAX_DEG = 12.0          # Predicted lean beyond this is not a HOME stance

_MODEL = None


def model():
    global _MODEL
    if _MODEL is None:
        with open(os.path.join(os.path.dirname(__file__), "imu_home_kinematics.json"), encoding="utf-8") as f:
            _MODEL = json.load(f)
    return _MODEL


def _axis_angle(axis, angle):
    a = M.unit(tuple(axis))
    h = angle / 2.0
    s = math.sin(h)
    return (math.cos(h), a[0] * s, a[1] * s, a[2] * s)


def _foot_rotation(chain, joints):
    """Rotation trunk <- sole for the given joint angles (dict name -> rad)."""
    q = (1.0, 0.0, 0.0, 0.0)
    for link in chain["links"]:
        q = M.q_mul(q, tuple(link["quat"]))
        if link.get("joint"):
            q = M.q_mul(q, _axis_angle(link["axis"], float(joints.get(link["joint"], 0.0))))
    q = M.q_mul(q, tuple(chain["site_quat"]))
    return M.mat_from_q(q)


def _pitch_roll(g):
    """Forward lean (+ nose down) and roll (+ right side down) of a body-frame gravity vector, degrees."""
    n = M.norm(g)
    return (math.degrees(math.asin(max(-1.0, min(1.0, g[0] / n)))),
            math.degrees(math.asin(max(-1.0, min(1.0, -g[1] / n)))))


def joints_dict(joints):
    """Accept robotd's 15-element list (JOINT_NAMES order) or a name -> rad mapping."""
    if isinstance(joints, dict):
        out = {k: float(v) for k, v in joints.items() if isinstance(v, (int, float)) and math.isfinite(v)}
    elif isinstance(joints, (list, tuple)) and len(joints) == len(JOINT_NAMES):
        out = {}
        for name, v in zip(JOINT_NAMES, joints):
            if not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v):
                return None
            out[name] = float(v)
    else:
        return None
    legs = [n for n in JOINT_NAMES if n.startswith(("left_", "right_"))]
    return out if all(n in out for n in legs) else None


def expected(joints):
    """Expected trunk-frame gravity with both soles flat, or None if joints are unusable.

    Returns {"gravity", "left", "right", "feet_deg", "pitch_deg", "roll_deg", "lean_deg", "ok", "why"}.
    """
    js = joints_dict(joints)
    if js is None:
        return None
    mdl = model()
    out = {}
    for side, key in (("left", "left_foot"), ("right", "right_foot")):
        chain = mdl["feet"][key]
        r_tf = _foot_rotation(chain, js)                       # trunk <- sole (now)
        r_wf = tuple(tuple(r) for r in chain["stand_world"])   # world <- sole (STAND, trunk level)
        r_wt = M.mat_mul(r_wf, M.mat_t(r_tf))                  # world <- trunk, sole held at its STAND attitude
        out[side] = M.mat_vec(M.mat_t(r_wt), (0.0, 0.0, -1.0))  # gravity in trunk frame
    g = M.unit(M.add(out["left"], out["right"]))
    if g is None:
        return None
    feet = M.angle_deg(out["left"], out["right"]) or 0.0
    pitch, roll = _pitch_roll(g)
    lean = M.angle_deg(g, M.DOWN) or 0.0
    why = None
    if feet > FEET_AGREE_MAX_DEG:
        why = (f"Left and right legs disagree by {feet:.1f} deg about how the trunk sits: a foot may not be flat, "
               "or a leg joint zero is off")
    elif lean > LEAN_MAX_DEG:
        why = f"Joints put the trunk {lean:.1f} deg from level: this is not a HOME stance"
    return {"gravity": [round(c, 6) for c in g], "left": [round(c, 6) for c in out["left"]],
            "right": [round(c, 6) for c in out["right"]], "feet_deg": round(feet, 2),
            "pitch_deg": round(pitch, 2), "roll_deg": round(roll, 2), "lean_deg": round(lean, 2),
            "ok": why is None, "why": why}


def residual(measured, exp):
    """Compare measured body gravity with the expected one: total, pitch and roll differences in degrees."""
    if exp is None or not isinstance(measured, (list, tuple)) or len(measured) != 3:
        return None
    try:
        g = M.unit(tuple(float(x) for x in measured))
    except (TypeError, ValueError):
        return None
    if g is None or not all(math.isfinite(c) for c in g):
        return None
    mp, mr = _pitch_roll(g)
    return {"deg": round(M.angle_deg(g, tuple(exp["gravity"])) or 0.0, 2),
            "pitch_deg": round(mp - exp["pitch_deg"], 2), "roll_deg": round(mr - exp["roll_deg"], 2),
            "measured_pitch_deg": round(mp, 2), "measured_roll_deg": round(mr, 2)}
