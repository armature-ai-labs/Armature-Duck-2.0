"""IMU Setup: which board, where it sits in the trunk, photos of it, and a check of all three.

The mount quaternion robotd needs (sensor -> trunk) is split the way flight controllers do it:
  mount = placement (board -> trunk, one of 24 right-angle orientations)  x  chip_on_board (fixed per board revision)
Studio knows chip_on_board; the user picks the placement on a picture (helped by photos, Claude's photo check and a
live tip test); the standing calibration then measures the last few degrees. Nothing here writes to robotd.

Board frame: the PCB's own CAD frame. +Z out of the component side, -Y toward the edge with the bus connectors.
Chip-on-board rotations come from the boards' STEP files (U2 placement): the first IMU_TO_DXL board turns the
LSM6DSV16X 180 deg about the board normal; v1.0A does not (hardware/revision-1v0a/README.md).
"""
import base64
import json
import math
import os
import re
import secrets
import time

from . import imu_calib as M

DIRS = {"forward": (1.0, 0.0, 0.0), "back": (-1.0, 0.0, 0.0), "left": (0.0, 1.0, 0.0),
        "right": (0.0, -1.0, 0.0), "up": (0.0, 0.0, 1.0), "down": (0.0, 0.0, -1.0)}
_RZ180 = ((-1.0, 0.0, 0.0), (0.0, -1.0, 0.0), (0.0, 0.0, 1.0))
_I3 = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
BOARDS = {
    "imu_to_dxl_1v0a": {"label": "IMU_TO_DXL v1.0A", "pcb_from_chip": _I3,
                        "note": "Chip turned 180 deg versus the first board: the upstream default mount reads it upside down"},
    "imu_to_dxl_v1": {"label": "IMU_TO_DXL (first board, 2026-09)", "pcb_from_chip": _RZ180,
                      "note": "Same chip axes as the upstream reference board"},
    "other": {"label": "Other IMU board", "pcb_from_chip": None,
              "note": "Studio cannot predict the chip axes: the tip check and calibration decide"},
}
DEFAULT_BOARD = "imu_to_dxl_1v0a"
MAX_PHOTOS = 4
MAX_PHOTO_BYTES = 3 * 1024 * 1024
PHOTO_ID_RE = re.compile(r"^[a-f0-9]{16}$")
MATCH_MAX_DEG = 20.0          # Measured mount within this of the picked placement counts as the same placement


class SetupError(Exception):
    """User-facing refusal."""


# ---------------- Placement math ----------------

def placement_matrix(face, connector):
    """Rotation trunk <- PCB for a component side facing `face` and connector edge pointing `connector`."""
    if face not in DIRS or connector not in DIRS:
        raise SetupError("Pick which way the chip side faces and which way the connector edge points")
    z = DIRS[face]
    y = M.scale(DIRS[connector], -1.0)
    if abs(M.dot(z, y)) > 1e-9:
        raise SetupError("The connector edge must point along the board, not out of its face: pick a direction at right angles")
    x = M.cross(y, z)
    return tuple((x[i], y[i], z[i]) for i in range(3))     # Columns are the PCB axes in the trunk frame


def predicted_mount(board, face, connector):
    b = BOARDS.get(board)
    if b is None:
        raise SetupError("Unknown IMU board")
    if b["pcb_from_chip"] is None:
        return None
    return [round(c, 9) for c in M.q_from_mat(M.mat_mul(placement_matrix(face, connector), b["pcb_from_chip"]))]


def placement_from_mount(board, mount):
    """Nearest of the 24 placements for a measured mount; returns {face, connector, off_deg} or None."""
    b = BOARDS.get(board)
    if b is None or b["pcb_from_chip"] is None or mount is None:
        return None
    r = M.mat_mul(M.mat_from_q(mount), M.mat_t(b["pcb_from_chip"]))     # trunk <- PCB
    best = None
    for face in DIRS:
        for conn in DIRS:
            if abs(M.dot(DIRS[face], DIRS[conn])) > 1e-9:
                continue
            p = placement_matrix(face, conn)
            d = M.q_angle_deg(M.q_mul(M.q_conj(M.q_from_mat(p)), M.q_from_mat(r)))
            if best is None or d < best[2]:
                best = (face, conn, d)
    return {"face": best[0], "connector": best[1], "off_deg": round(best[2], 2)}


def describe(face, connector):
    return f"chip side faces {face}, connector edge points {connector}"


# ---------------- Persistence ----------------

def _path(state_dir, name):
    return os.path.join(state_dir, name)


def load(state_dir):
    try:
        with open(_path(state_dir, "imu-setup.json"), encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save(state_dir, data):
    os.makedirs(state_dir, exist_ok=True)
    tmp = _path(state_dir, "imu-setup.json.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.replace(tmp, _path(state_dir, "imu-setup.json"))


def set_placement(state_dir, board, face, connector, by=None, how="picked"):
    if board not in BOARDS:
        raise SetupError("Unknown IMU board")
    placement_matrix(face, connector)
    data = load(state_dir)
    changed = (data.get("board"), data.get("face"), data.get("connector")) != (board, face, connector)
    data.update({"board": board, "face": face, "connector": connector, "by": by, "how": how, "at": time.time()})
    if changed:
        data.pop("tip", None)               # A new placement needs a new tip check
        pc = data.get("photo_check")
        if isinstance(pc, dict):
            # Same photos, new pick: the verdict still holds; only whether it agrees changes
            pc["agrees"] = (pc.get("face"), pc.get("connector")) == (face, connector)
            pc["selection"] = {"board": board, "face": face, "connector": connector}
    save(state_dir, data)
    return data


# ---------------- Photos ----------------

def photo_dir(state_dir):
    return _path(state_dir, "imu-photos")


def list_photos(state_dir):
    d = photo_dir(state_dir)
    try:
        names = sorted(n for n in os.listdir(d) if n.endswith((".jpg", ".png")))
    except OSError:
        return []
    out = []
    for n in names:
        pid = n.rsplit(".", 1)[0]
        if PHOTO_ID_RE.match(pid):
            st = os.stat(os.path.join(d, n))
            out.append({"id": pid, "type": "image/png" if n.endswith(".png") else "image/jpeg",
                        "bytes": st.st_size, "at": st.st_mtime})
    return sorted(out, key=lambda p: p["at"])


def add_photo(state_dir, data_b64, by=None):
    if not isinstance(data_b64, str) or not data_b64:
        raise SetupError("No photo received")
    if len(list_photos(state_dir)) >= MAX_PHOTOS:
        raise SetupError(f"Up to {MAX_PHOTOS} photos: delete one first")
    if data_b64.startswith("data:"):
        data_b64 = data_b64.split(",", 1)[-1]
    try:
        raw = base64.b64decode(data_b64, validate=True)
    except (ValueError, TypeError):
        raise SetupError("Photo data is not valid") from None
    if len(raw) > MAX_PHOTO_BYTES:
        raise SetupError("Photo is larger than 3 MB: Studio shrinks photos before upload, retry from the IMU page")
    if raw[:3] == b"\xff\xd8\xff":
        ext = "jpg"
    elif raw[:8] == b"\x89PNG\r\n\x1a\n":
        ext = "png"
    else:
        raise SetupError("Only JPEG or PNG photos are accepted")
    d = photo_dir(state_dir)
    os.makedirs(d, exist_ok=True)
    pid = secrets.token_hex(8)
    with open(os.path.join(d, f"{pid}.{ext}"), "wb") as f:
        f.write(raw)
    data = load(state_dir)
    if isinstance(data.get("photo_check"), dict):
        data["photo_check"]["stale"] = True
        save(state_dir, data)
    return {"id": pid, "bytes": len(raw), "by": by}


def photo_file(state_dir, pid):
    if not isinstance(pid, str) or not PHOTO_ID_RE.match(pid):
        return None
    for ext, mime in (("jpg", "image/jpeg"), ("png", "image/png")):
        p = os.path.join(photo_dir(state_dir), f"{pid}.{ext}")
        if os.path.isfile(p):
            return p, mime
    return None


def delete_photo(state_dir, pid):
    found = photo_file(state_dir, pid)
    if not found:
        raise SetupError("Photo not found")
    os.remove(found[0])
    data = load(state_dir)
    if isinstance(data.get("photo_check"), dict):
        data["photo_check"]["stale"] = True
        save(state_dir, data)


# ---------------- Claude photo check ----------------

PHOTO_SYSTEM = (
    "You help builders of Microduck, a small two-legged robot duck, check how its IMU circuit board is mounted. "
    "The policy that makes it walk was trained with the IMU fixed rigidly to the trunk (body), so you must judge the board's "
    "orientation relative to the duck's trunk, not relative to the camera.\n"
    "Duck directions: forward = the way the beak/head faces when it walks; up = toward the head; left/right = the duck's own "
    "left and right (when you face the duck, its left is on your right).\n"
    "The IMU board is a small rectangular PCB (roughly 25 to 45 mm long). One face carries the parts (a small square "
    "microcontroller and a tiny IMU chip); this is the 'chip side'. Its bus connectors (white or beige 3-pin plugs, one "
    "right-angle) sit together along one edge: the 'connector edge'.\n"
    "Answer two things: which trunk direction the chip side faces (the outward normal of the component side), and which "
    "trunk direction the connector edge points toward (from the board's middle toward that edge). Also say whether the "
    "board looks rigidly fixed to the trunk (not to a leg, hip bracket or the head) and anything that could shift it. "
    "If a photo does not show something clearly, say unsure rather than guess.\n"
    "Reply with JSON only, no other text: {\"face\": \"forward|back|left|right|up|down|unsure\", "
    "\"connector\": \"forward|back|left|right|up|down|unsure\", \"on_trunk\": \"yes|no|unsure\", "
    "\"rigid\": \"yes|no|unsure\", \"matches_selection\": \"yes|no|unsure\", \"confidence\": 0.0, "
    "\"notes\": \"one or two plain sentences for the builder\"}")
_ANSWERS = {"face": set(DIRS) | {"unsure"}, "connector": set(DIRS) | {"unsure"},
            "on_trunk": {"yes", "no", "unsure"}, "rigid": {"yes", "no", "unsure"},
            "matches_selection": {"yes", "no", "unsure"}}


def photo_messages(state_dir, selection):
    photos = list_photos(state_dir)
    if not photos:
        raise SetupError("Add at least one photo of the IMU board first")
    parts = [{"type": "text", "text": (
        f"The builder picked: {describe(selection['face'], selection['connector'])} "
        f"(board: {BOARDS.get(selection.get('board'), {}).get('label', 'unknown')}). "
        f"{len(photos)} photo(s) follow. Check the pick against the photos.")}]
    for p in photos:
        with open(photo_file(state_dir, p["id"])[0], "rb") as f:
            b64 = base64.b64encode(f.read()).decode("ascii")
        parts.append({"type": "image_url", "image_url": {"url": f"data:{p['type']};base64,{b64}"}})
    return [{"role": "system", "content": PHOTO_SYSTEM}, {"role": "user", "content": parts}], [p["id"] for p in photos]


def parse_photo_answer(text):
    """Pull the JSON verdict out of the model's reply; tolerate code fences and stray text."""
    if not isinstance(text, str):
        raise SetupError("Claude returned no answer")
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise SetupError("Claude's answer was not in the expected format: try again")
    try:
        raw = json.loads(m.group(0))
    except ValueError:
        raise SetupError("Claude's answer was not in the expected format: try again") from None
    out = {}
    for key, allowed in _ANSWERS.items():
        v = str(raw.get(key, "unsure")).strip().lower()
        out[key] = v if v in allowed else "unsure"
    try:
        out["confidence"] = max(0.0, min(1.0, float(raw.get("confidence", 0.0))))
    except (TypeError, ValueError):
        out["confidence"] = 0.0
    out["notes"] = str(raw.get("notes") or "")[:600]
    if (out["face"] in DIRS and out["connector"] in DIRS
            and abs(M.dot(DIRS[out["face"]], DIRS[out["connector"]])) > 1e-9):
        out["connector"] = "unsure"         # Not a possible placement; keep the face only
    return out


def record_photo_check(state_dir, verdict, photo_ids, selection, by=None):
    data = load(state_dir)
    agrees = (verdict["face"] == selection["face"] and verdict["connector"] == selection["connector"])
    data["photo_check"] = {**verdict, "photos": photo_ids, "selection": {k: selection[k] for k in ("board", "face", "connector")},
                           "agrees": agrees, "at": time.time(), "by": by, "stale": False}
    save(state_dir, data)
    return data["photo_check"]


# ---------------- Tip check / auto-detect ----------------

def tip_solve(samples, current_mount, board):
    """Still + nose-down samples (body frame under robotd's current mount) -> measured mount and nearest placement."""
    if current_mount is None:
        raise SetupError("robotd has not reported its current IMU mount yet: wait a few seconds")
    res = M.solve(samples, frame="body", old_mount=current_mount, mode="coarse", old_verified=False)
    if not res.get("ok"):
        raise SetupError(res.get("reason") or "Tip check did not complete: hold still, then tip the beak down 15-30 deg and hold")
    mount = res.get("mount")
    near = placement_from_mount(board, mount)
    return {"mount": mount, "standard": res.get("standard"), "placement": near}


def record_tip(state_dir, tip, by=None):
    data = load(state_dir)
    sel = (data.get("face"), data.get("connector"))
    near = tip.get("placement") or {}
    matches = bool(near) and (near.get("face"), near.get("connector")) == sel and near.get("off_deg", 99) <= MATCH_MAX_DEG
    data["tip"] = {"at": time.time(), "by": by, "mount": tip.get("mount"), "placement": near or None,
                   "matches": matches, "selection": {"face": sel[0], "connector": sel[1]}}
    save(state_dir, data)
    return data["tip"]


def mount_check(state_dir, mount):
    """Does a solved mount agree with the picked placement? Used to replace the bare 180 deg warnings with a clear answer."""
    data = load(state_dir)
    board, face, conn = data.get("board"), data.get("face"), data.get("connector")
    if not mount or board not in BOARDS or face not in DIRS or conn not in DIRS:
        return None
    near = placement_from_mount(board, mount)
    if near is None:
        return None
    same = (near["face"], near["connector"]) == (face, conn)
    return {"picked": describe(face, conn), "measured": describe(near["face"], near["connector"]),
            "off_deg": near["off_deg"], "matches": same and near["off_deg"] <= MATCH_MAX_DEG}


def view(state_dir, current_mount=None):
    data = load(state_dir)
    board = data.get("board") if data.get("board") in BOARDS else None
    face, conn = data.get("face"), data.get("connector")
    picked = board is not None and face in DIRS and conn in DIRS
    pred = None
    if picked:
        try:
            pred = predicted_mount(board, face, conn)
        except SetupError:
            picked = False
    cur_vs_pred = None
    if pred and current_mount:
        try:
            cur_vs_pred = round(M.q_angle_deg(M.q_mul(M.q_conj(M.q_normalize(pred)), M.q_normalize(current_mount))), 2)
        except ValueError:
            cur_vs_pred = None
    return {"boards": [{"id": k, "label": v["label"], "note": v["note"]} for k, v in BOARDS.items()],
            "board": board, "default_board": DEFAULT_BOARD, "face": face if picked else None,
            "connector": conn if picked else None, "picked": picked, "how": data.get("how"),
            "predicted_mount": pred, "current_vs_predicted_deg": cur_vs_pred,
            "photos": list_photos(state_dir), "max_photos": MAX_PHOTOS,
            "photo_check": data.get("photo_check"), "tip": data.get("tip")}
