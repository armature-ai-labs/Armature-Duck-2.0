"""Validated public configuration. No user input becomes a shell fragment."""
import copy
import json
import math


class StudioError(Exception):
    def __init__(self, error, status=400, detail=None):
        super().__init__(error)
        self.error, self.status, self.detail = error, status, detail


DEFAULTS = {"num_envs": 2048, "iterations": 1000, "save_interval": 50,
            "seed": 42, "learning_rate": 0.001}
BALANCE_RECIPE = "hd1910-single-leg"
SKILL_DEFAULTS = {"support_side": "left", "lift_height_m": 0.01, "hold_seconds": 3.0}
SKILL_LIMITS = {"support_side": ["left", "right"],
                "lift_height_m": {"min": 0.005, "max": 0.02, "step": 0.005},
                "hold_seconds": {"min": 1, "max": 5, "step": 1}}
RECIPES = [
    {"id": "hd1910-flat", "title": "HD1910 Walking on flat ground", "description": "Practice standing still, walking forward, and turning on flat ground. Do a short test run first to confirm that the environment can operate normally..",
     "catalog": {"category": "walking", "tags": ["Flat ground", "Basic gait", "Turn"],
                 "preview_kind": "robot_model", "source_label": "Built-in project",
                 "verification_state": "pipeline", "verification_label": "Short test run completed",
                 "instructions": ["Start by standing on both feet.", "Practice walking and turning based on speed goals.", "Observation of actual gait with checkpoint evaluation after training."]},
     "task_id": "Mjlab-Velocity-Flat-MicroDuck-HD1910", "experiment_name": "microduck_hd1910_velocity", "defaults": dict(DEFAULTS),
     "hardware": "Linux + NVIDIA CUDA Graphics card; HD1910 Servo model", "validation": "Passed WSL / RTX 5060 Ti of 64 Environment, 5 A short test run; only to verify the process, it does not mean that you have learned to walk."},
    {"id": "hd1910-rough", "title": "HD1910 Undulating Terrain", "description": "Practice balancing and walking on undulating surfaces. First complete a short test run of the same configuration.",
     "catalog": {"category": "walking", "tags": ["Undulating Terrain", "Gait", "Balance"],
                 "preview_kind": "text", "source_label": "Built-in project",
                 "verification_state": "unverified", "verification_label": "Wait GPU Verification",
                 "instructions": ["Practice walking on undulating ground.", "Maintain body stability during speed targets and terrain changes.", "Currently, task descriptions are provided, but there are no actual playbacks verified by this project.."]},
     "task_id": "Mjlab-Velocity-Rough-MicroDuck-HD1910", "experiment_name": "microduck_hd1910_velocity", "defaults": dict(DEFAULTS),
     "hardware": "Linux + NVIDIA CUDA Graphics card; HD1910 Servo model", "validation": "Not yet GPU Verification; please watch the replay after training before deciding whether to use it for robots."},
    {"id": BALANCE_RECIPE, "title": "HD1910 Balance on one foot", "description": "Choose the supporting foot, how much to lift the other foot and how long to hold it, and train the complete foot lifting, holding and landing movements.",
     "catalog": {"category": "Balance", "tags": ["Standing on one leg", "Lift your feet", "Target of your choice"],
                 "preview_kind": "balance_target", "source_label": "Built-in project",
                 "verification_state": "pipeline", "verification_label": "Short test run completed",
                 "instructions": ["Stand on both feet first and shift your weight to the supporting foot..", "Lift the other foot and maintain the set height and time.", "Land on your feet. An action is not completed until the feet are restored to support.."]},
     "task_id": "Mjlab-Balance-Flat-MicroDuck-HD1910", "experiment_name": "microduck_hd1910_balance",
     "defaults": dict(DEFAULTS, num_envs=256, save_interval=25),
     "skill_defaults": dict(SKILL_DEFAULTS), "skill_limits": copy.deepcopy(SKILL_LIMITS),
     "hardware": "Linux + NVIDIA CUDA Graphics card; HD1910 Servo model",
     "validation": "Two sets of real left and right groups have been completed GPU Short test run, evaluation and export; current 5 The round policy is 0/8 Success, the movements have not been learned and have not been verified by real machines.."},
]
RECIPE_BY_ID = {r["id"]: r for r in RECIPES}


def validate_skill(recipe_id, value):
    if not isinstance(recipe_id, str) or recipe_id not in RECIPE_BY_ID:
        raise StudioError("Unknown training formula")
    if recipe_id != BALANCE_RECIPE:
        if value is not None:
            raise StudioError("Walking recipe does not accept single-leg balance parameters")
        return None
    if value is None:
        value = {}
    if not isinstance(value, dict) or set(value) - set(SKILL_DEFAULTS):
        raise StudioError("The action parameter contains an unknown field, or is not JSON Object")
    result = dict(SKILL_DEFAULTS, **value)
    if result["support_side"] not in ("left", "right"):
        raise StudioError("support_side Must be left or right")
    for name in ("lift_height_m", "hold_seconds"):
        number, limits = result[name], SKILL_LIMITS[name]
        if type(number) not in (int, float) or not limits["min"] <= number <= limits["max"] or not math.isfinite(number):
            raise StudioError(f"{name} Must be {limits['min']}–{limits['max']} a finite number of")
        result[name] = float(number)
    return result


def skill_command_contract(skill):
    """Portable copy of engine balance_parameters contract; parity is tested.

    The Studio runtime need not have the engine's Python package installed.
    Update the version together with the engine when command semantics change.
    """
    skill = validate_skill(BALANCE_RECIPE, skill)
    return {
        "version": "microduck.single_leg_balance.v1",
        "actor_observation_size": 61, "action_size": 14, "control_hz": 50,
        "twist_slots": ["support_sign (+1 left, -1 right)",
                        "scheduled swing sole clearance (metres)",
                        "phase / 3 (0 init, 1 lift, 2 hold, 3 return)"],
        "phase_seconds": {"init": 1.0, "lift": 1.0,
                          "hold": skill["hold_seconds"], "return": 1.5},
        "return_includes_settle_seconds": .5,
        "cycle_seconds": skill["hold_seconds"] + 3.5,
        "head_body_commands": "Near-zero pose command padding; deployment uses zeros.",
        "runtime_adapter_required": True,
        "runtime_note": "A matching phase scheduler is required; this is not a velocity policy.",
        "hardware_validated": False, "skill": skill,
    }


def recipe_config(recipe_id, value, kind):
    if not isinstance(value, dict):
        raise StudioError("Configuration must be JSON Object")
    return validate_config(dict(RECIPE_BY_ID[recipe_id]["defaults"], **value), kind)


def validate_config(config, kind):
    if kind not in ("smoke", "train"):
        raise StudioError("Task type must be smoke or train")
    if not isinstance(config, dict) or set(config) - set(DEFAULTS):
        raise StudioError("Configuration contains unknown fields, or is not JSON Object")
    result = dict(DEFAULTS, **config)
    for name, lower, upper in (("num_envs", 16, 16384), ("iterations", 1, 100000),
                               ("save_interval", 1, 10000), ("seed", 0, 2147483647)):
        value = result[name]
        if type(value) is not int or not lower <= value <= upper:
            raise StudioError(f"{name} Must be {lower}–{upper} integer of")
    if result["num_envs"] % 4:
        raise StudioError("num_envs Must be 4 Multiples of(PPO Mini-batch constraint)")
    lr = result["learning_rate"]
    if type(lr) not in (int, float) or not 0.000001 <= lr <= 0.01 or not math.isfinite(lr):
        raise StudioError("learning_rate Must be in 0.000001–0.01 between")
    result["learning_rate"] = float(lr)
    if kind == "smoke":
        result.update(num_envs=64, iterations=5, save_interval=1)
    return result


def validate_profile(profile):
    if profile is None:
        return None
    if not isinstance(profile, dict) or profile.get("schema") != "microduck-studio-duck-profile/v1":
        raise StudioError("Archives schema Must be microduck-studio-duck-profile/v1")
    allowed = {"schema", "exported_at", "note", "duck", "body", "imu", "joints", "servo", "walk_model", "policy_global", "voltage"}
    if set(profile) - allowed:
        raise StudioError("File contains unknown top-level fields")
    try:
        encoded = json.dumps(profile, ensure_ascii=False, allow_nan=False).encode("utf-8")
    except (ValueError, TypeError, RecursionError):
        raise StudioError("File contains non-limited number or is invalid JSON value") from None
    if len(encoded) > 65536:
        raise StudioError("File must not exceed 64 KiB")

    def walk(value, depth=0):
        if depth > 10:
            raise StudioError("File nested too deeply")
        if isinstance(value, dict):
            if len(value) > 128:
                raise StudioError("Too many fields in file object")
            for key, child in value.items():
                if not isinstance(key, str) or len(key) > 100:
                    raise StudioError("Invalid file field name")
                walk(child, depth + 1)
        elif isinstance(value, list):
            if len(value) > 256:
                raise StudioError("File array is too long")
            for child in value:
                walk(child, depth + 1)
        elif isinstance(value, str):
            if len(value) > 4096 or any(ord(c) < 32 and c not in "\n\r\t" for c in value):
                raise StudioError("File text is invalid or too long")
        elif type(value) in (int, float):
            if abs(value) > 1e12 or not math.isfinite(value):
                raise StudioError("File number out of range")
        elif value is not None and type(value) is not bool:
            raise StudioError("Invalid file value type")

    walk(profile)
    for key in ("duck", "body", "imu", "servo", "walk_model", "policy_global", "voltage"):
        if profile.get(key) is not None and not isinstance(profile[key], dict):
            raise StudioError(f"Archives {key} Must be an object or null")
    for key, value in (profile.get("body") or {}).items():
        if key.endswith("_g") and value is not None and (type(value) not in (int, float) or not 0 < value <= 10000):
            raise StudioError("File weight must be within 0–10000 between grams")
    quat = (profile.get("imu") or {}).get("mount_quat_wxyz")
    if (profile.get("imu") or {}).get("verified") is not None and type(profile["imu"]["verified"]) is not bool:
        raise StudioError("IMU verified Must be a boolean or null")
    if quat is not None and (not isinstance(quat, list) or len(quat) != 4 or
                             any(type(v) not in (int, float) for v in quat) or
                             not 0.8 <= sum(v * v for v in quat) <= 1.2):
        raise StudioError("IMU Quaternions must contain 4 a normalized finite number")
    joints = profile.get("joints")
    if joints is not None:
        if not isinstance(joints, list) or len(joints) > 32:
            raise StudioError("The joint file must be the most 32 Array of items")
        ids = set()
        for joint in joints:
            if not isinstance(joint, dict):
                raise StudioError("Joint file must be an object")
            jid = joint.get("id")
            if jid is not None:
                if type(jid) is not int or not 1 <= jid <= 253 or jid in ids:
                    raise StudioError("Joint ID Must be unique and present 1–253 between")
                ids.add(jid)
            if joint.get("direction") is not None and (type(joint["direction"]) not in (int, float) or joint["direction"] not in (-1, 1)):
                raise StudioError("The joint direction must be -1 or 1")
            for key in ("min_rad", "max_rad"):
                if joint.get(key) is not None and (type(joint[key]) not in (int, float) or abs(joint[key]) > 4 * math.pi):
                    raise StudioError("Joint angle is out of range")
            if joint.get("min_rad") is not None and joint.get("max_rad") is not None and joint["min_rad"] >= joint["max_rad"]:
                raise StudioError("The minimum angle of the joint must be smaller than the maximum angle")
    voltage = profile.get("voltage") or {}
    if set(voltage) - {"adapt", "nominal_v", "mult"}:
        raise StudioError("Voltage file contains unknown fields")
    if voltage.get("adapt") is not None and type(voltage["adapt"]) is not bool:
        raise StudioError("Voltage adapt Must be a boolean or null")
    for key, upper in (("nominal_v", 30), ("mult", 10)):
        value = voltage.get(key)
        if value is not None and (type(value) not in (int, float) or not 0 < value <= upper):
            raise StudioError("Voltage file value is out of range")
    return copy.deepcopy(profile)
