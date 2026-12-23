"""Real microDuck geometry for the calibration stand: the v2.2 Feetech (HD-1910) CAD assembly, posed at HOME.

Source: fanhao375/microduck-replica-cad, 安装说明书/MicroDuck-飞特版三维装配.html (the CAD author's offline assembly:
72 parts with their assembly matrices, including the IMU, HUB, POGO, HAT and Zero boards). That assembly is in the
joint-zero pose (straight legs, feet behind the trunk). This script:
  1. reads the embedded meshes and placements,
  2. turns the CAD frame (z up, beak toward -y) into the stand frame (x beak, y duck's left, z up),
  3. aligns it to the training MJCF at its zero pose (translation fit, median error about 1 mm),
  4. assigns every part to the MJCF link it overlaps most (hip, thigh, shank, foot, neck, head),
  5. moves each link from the MJCF INIT (zero) pose to the STAND (HOME) pose, then snaps each link onto the MJCF mesh
     of a part both models share, and checks that the hip plate is level and the soles are flat and mirrored
     (duck/pose_check.json),
  6. stands the soles at stand.FLOOR_Z (the HOME fixture nests) and writes duck/cache/duck_home.pkl (for
     fixture.py) and out/duck_home.glb (stand frame, mm),
  7. checks clearances against the stand (needs python-fcl; skip with --no-check, fixture.py does the full check).

Usage (repo root):
  git clone --depth 1 https://github.com/fanhao375/microduck-replica-cad /tmp/microduck-replica-cad
  pip install mujoco trimesh python-fcl fast-simplification
  python3 hardware/imu-calibration-stand/duck/pose_duck.py /tmp/microduck-replica-cad --no-check
  python3 hardware/imu-calibration-stand/fixture.py
"""
import base64
import json
import os
import pickle
import sys

import mujoco
import numpy as np
import trimesh
from scipy.spatial import cKDTree

HERE = os.path.dirname(os.path.abspath(__file__))
STAND = os.path.dirname(HERE)
REPO = os.path.dirname(os.path.dirname(STAND))
MJCF = os.path.join(REPO, "software/training/src/mjlab_microduck/robot/microduck/scene_walk.xml")
sys.path.insert(0, STAND)
import stand as S  # noqa: E402

TRUNK_ANCHOR = "trunk_base"     # MJCF mesh of the hip plate: it carries the hip servos, so it defines a level trunk
PADDED = ("trunk_base", "upper_leg_left", "upper_leg_right", "leg", "leg_2", "ankle_left", "ankle_right", "jaw_soft")
R_CAD = np.array([[0, -1, 0], [1, 0, 0], [0, 0, 1]], float)    # CAD (beak -y) -> stand (beak +x)


def load_cad(cad_repo):
    path = os.path.join(cad_repo, "安装说明书", "MicroDuck-飞特版三维装配.html")
    s = open(path, encoding="utf-8").read()
    i = s.index("const DATA=")
    j = s.index("{", i)
    k = s.index("};\ntry{", j)
    d = json.loads(s[j:k + 1])
    parts = []
    for p in d["parts"]:
        a = d["assets"][p["model"]]
        v = np.frombuffer(base64.b64decode(a["v"]), np.float32).reshape(-1, 3).astype(float)
        f = np.frombuffer(base64.b64decode(a["f"]), np.uint32 if a["large"] else np.uint16).reshape(-1, 3).astype(np.int64)
        M = np.array(p["matrix"], float).reshape(4, 4)
        w = (np.c_[v, np.ones(len(v))] @ M.T)[:, :3] @ R_CAD.T
        parts.append({"id": p["id"], "name": p["name"], "kind": p["kind"], "color": p["color"], "src": p.get("src"),
                      "v": w / 1000.0, "f": f})
    return parts


def mjcf_poses(m, d, key):
    d.qpos[:] = m.key(key).qpos
    d.qpos[:3] = 0
    d.qpos[3:7] = [1, 0, 0, 0]
    mujoco.mj_kinematics(m, d)
    out = {}
    for b in range(m.nbody):
        T = np.eye(4)
        T[:3, :3] = d.xmat[b].reshape(3, 3)
        T[:3, 3] = d.xpos[b]
        out[b] = T
    return out


def main(cad_repo):
    parts = load_cad(cad_repo)
    m = mujoco.MjModel.from_xml_path(MJCF)
    d = mujoco.MjData(m)
    p0 = mjcf_poses(m, d, "INIT")
    pts, lab = [], []
    for g in range(m.ngeom):
        b = m.geom_bodyid[g]
        if b == 0 or m.geom_type[g] != mujoco.mjtGeom.mjGEOM_MESH:
            continue
        mid = m.geom_dataid[g]
        a, n = m.mesh_vertadr[mid], m.mesh_vertnum[mid]
        w = m.mesh_vert[a:a + n] @ d.geom_xmat[g].reshape(3, 3).T + d.geom_xpos[g]
        w = w[::max(1, n // 800)]
        pts.append(w)
        lab += [b] * len(w)
    pts, lab = np.vstack(pts), np.array(lab)
    tree = cKDTree(pts)
    sample = np.vstack([p["v"][::max(1, len(p["v"]) // 300)] for p in parts])
    t = pts.mean(0) - sample.mean(0)
    for _ in range(40):                              # Translation-only ICP (both frames share axes)
        dist, idx = tree.query(sample + t)
        keep = dist < np.percentile(dist, 80)
        t += (pts[idx[keep]] - (sample[keep] + t)).mean(0)
    dist, _ = tree.query(sample + t)
    print(f"CAD to MJCF fit: median {np.median(dist) * 1000:.2f} mm, p90 {np.percentile(dist, 90) * 1000:.2f} mm")
    p1 = mjcf_poses(m, d, "STAND")
    moves = {b: p1[b] @ np.linalg.inv(p0[b]) for b in p0}
    names = [m.body(i).name for i in range(m.nbody)]
    for p in parts:
        s = p["v"][::max(1, len(p["v"]) // 400)] + t
        _, idx = tree.query(s)
        body = int(np.bincount(lab[idx], minlength=m.nbody).argmax())
        p["link"] = names[body]
        p["body"] = body
        p["home"] = (np.c_[p["v"] + t, np.ones(len(p["v"]))] @ moves[body].T)[:, :3] * 1000.0
    pose_check(parts, refine(m, d, parts, names))
    zmin = min(p["home"][:, 2].min() for p in parts)
    cache = os.path.join(HERE, "cache")
    os.makedirs(cache, exist_ok=True)
    with open(os.path.join(cache, "duck_home.pkl"), "wb") as f:     # Sole frame (z = 0 at the lowest sole point)
        pickle.dump([{k: p[k] for k in ("id", "name", "kind", "color", "src", "link", "f")}
                     | {"v": p["home"] - [0, 0, zmin]} for p in parts], f)
    dz = S.FLOOR_Z - zmin
    scene, imu = trimesh.Scene(), None
    os.makedirs(os.path.join(STAND, "out"), exist_ok=True)
    for p in parts:
        mesh = trimesh.Trimesh(p["home"] + [0, 0, dz], p["f"], process=True)
        if p["kind"] == "pcb" and "imu" in (p["src"] or "").lower():
            imu = mesh.copy()
        if len(mesh.faces) > 4000:
            try:
                mesh = mesh.simplify_quadric_decimation(percent=0.75)
            except Exception:  # noqa: BLE001
                pass
        rgba = trimesh.visual.color.hex_to_rgba(p["color"])
        mesh.visual = trimesh.visual.ColorVisuals(mesh, face_colors=np.tile(rgba, (len(mesh.faces), 1)))
        scene.add_geometry(mesh, node_name=f"duck_{p['id']}_{p['kind']}", geom_name=f"g{p['id']}")
    scene.export(os.path.join(STAND, "out", "duck_home.glb"))
    if imu is not None:
        lo, hi = imu.bounds
        print(f"IMU board at HOME (stand frame, mm): x {lo[0]:.1f}..{hi[0]:.1f}, y {lo[1]:.1f}..{hi[1]:.1f}, "
              f"z {lo[2] - S.FLOOR_Z:.1f}..{hi[2] - S.FLOOR_Z:.1f} above the soles")
    with open(os.path.join(HERE, "part_links.json"), "w", encoding="utf-8") as f:
        json.dump([{"id": p["id"], "name": p["name"], "link": p["link"]} for p in parts], f, ensure_ascii=False, indent=1)
    if "--no-check" not in sys.argv:
        clearance_check(trimesh.util.concatenate([trimesh.Trimesh(p["home"] + [0, 0, dz], p["f"]) for p in parts]))


def kabsch(a, b):
    ca, cb = a.mean(0), b.mean(0)
    u, _, vt = np.linalg.svd((a - ca).T @ (b - cb))
    r = (u @ vt).T
    if np.linalg.det(r) < 0:
        vt[-1] *= -1
        r = (u @ vt).T
    return r, cb - ca @ r.T


def surface(v, f, n):
    """n points spread evenly over a mesh surface, with their face normals (repeatable)."""
    pts, fi = trimesh.sample.sample_surface(trimesh.Trimesh(v, f, process=False), n, seed=0)
    t = np.asarray(v)[np.asarray(f)[fi]]
    nrm = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    return np.asarray(pts), nrm / np.maximum(np.linalg.norm(nrm, axis=1), 1e-12)[:, None]


def rotvec(w):
    a = np.linalg.norm(w)
    return np.eye(3) if a < 1e-12 else trimesh.transformations.rotation_matrix(a, w / a)[:3, :3]


def fit_part(src, dst, dst_n, R, t):
    """Point-to-plane ICP: rigid move (R, t) of the points src onto a surface given as dense points and normals.
    Only points close to the surface vote, so holes or small design changes do not pull the fit."""
    tree = cKDTree(dst)
    for tol in (3.0, 1.0, 0.5, 0.3, 0.3):
        for _ in range(40):
            cur = src @ R.T + t
            dist, i = tree.query(cur)
            k = dist < tol
            if k.sum() < 200:
                return None
            c = cur[k].mean(0)
            A = np.c_[np.cross(cur[k] - c, dst_n[i[k]]), dst_n[i[k]]]
            x = np.linalg.lstsq(A, np.einsum("ij,ij->i", dst[i[k]] - cur[k], dst_n[i[k]]), rcond=None)[0]
            dR = rotvec(x[:3])
            R, t = dR @ R, (t - c) @ dR.T + c + x[3:]
            if np.linalg.norm(x[:3]) < 1e-7 and np.linalg.norm(x[3:]) < 1e-5:
                break
    dist, i = tree.query(src @ R.T + t)
    off = np.abs(np.einsum("ij,ij->i", dst[i] - (src @ R.T + t), dst_n[i]))
    return R, t, float(np.mean((dist < 0.5) & (off < 0.05)))


def refine(m, d, parts, names):
    """Snap each link of the CAD duck onto the training model at STAND, using a part that both of them share.

    The CAD assembly is pitched 1.00 deg beak-up and its leg joints are up to a few degrees from zero, so every link
    needs its own small rotation. Each printed part is fitted to the MJCF mesh of the same part, and the link follows
    the part that matches best. (An earlier version fitted all parts of a link at once to the nearest MJCF point.
    It stopped early on several links: the trunk stayed 0.25 deg off level and the left sole 1.4 deg off flat.)"""
    mujoco.mj_resetDataKeyframe(m, d, m.key("STAND").id)
    d.qpos[:3] = 0
    d.qpos[3:7] = [1, 0, 0, 0]
    mujoco.mj_kinematics(m, d)
    target = {}
    for g in range(m.ngeom):
        b = m.geom_bodyid[g]
        if b == 0 or m.geom_type[g] != mujoco.mjtGeom.mjGEOM_MESH:
            continue
        i = m.geom_dataid[g]
        a, n, fa, fn = m.mesh_vertadr[i], m.mesh_vertnum[i], m.mesh_faceadr[i], m.mesh_facenum[i]
        v = (m.mesh_vert[a:a + n] @ d.geom_xmat[g].reshape(3, 3).T + d.geom_xpos[g]) * 1000
        target.setdefault(b, {})[m.mesh(i).name] = (v, m.mesh_face[fa:fa + fn])
    print("Per-link fit to the MJCF at STAND (share of the part's surface within 0.05 mm, correction):")
    report = []
    for b, meshes in sorted(target.items()):
        ps = [p for p in parts if p["body"] == b]
        found = []
        for p in ps:
            if p["kind"] in ("metal", "pcb", "servo"):       # Repeated or symmetric parts can match the wrong way round
                continue
            src, _ = surface(p["home"], p["f"], 4000)
            size = np.sort(np.ptp(p["home"], axis=0))
            for name, (v, f) in meshes.items():
                if np.abs(np.sort(np.ptp(v, axis=0)) - size).max() > 5:
                    continue
                if names[b] == "trunk_base" and name != TRUNK_ANCHOR:
                    continue
                dst, dst_n = surface(v, f, 150000)
                for start in (np.zeros(3), v.mean(0) - p["home"].mean(0)):
                    r = fit_part(src, dst, dst_n, np.eye(3), start)
                    if r and (np.trace(r[0]) - 1) / 2 > np.cos(np.radians(8)):   # A round part can spin: not a real fit
                        found.append((*r, name, trimesh.Trimesh(p["home"], p["f"], process=False).area))
        if not ps:
            continue
        top = max((q[2] for q in found), default=0)          # Of the parts that match about equally well, the largest
        best = max((q for q in found if q[2] > top - 0.05), key=lambda q: q[4], default=None)
        if best is None or best[2] < (0.8 if names[b] in PADDED else 0.3):
            if names[b] in PADDED:
                raise SystemExit(f"{names[b]}: no CAD part matches the training model closely enough to place this link")
            print(f"  {names[b]:18s} no close match, left where the joints put it (no pad faces it)")
            continue
        R, t, share, name, _ = best
        ang = np.degrees(np.arccos(np.clip((np.trace(R) - 1) / 2, -1, 1)))
        c = np.vstack([p["home"] for p in ps]).mean(0)
        for p in ps:
            p["home"] = p["home"] @ R.T + t
        move = np.linalg.norm(c @ R.T + t - c)
        report.append({"link": names[b], "fitted_on": name, "surface_within_0.05mm": round(share, 2),
                       "rotated_deg": round(float(ang), 2), "moved_mm": round(float(move), 2)})
        print(f"  {names[b]:18s} on {name:20s} {share * 100:4.0f} %  {ang:5.2f} deg {move:5.2f} mm")
    return report


def flat_tilt(v, f, up):
    """Pitch and roll (deg) of a part's largest flat face that looks up or down."""
    t = trimesh.Trimesh(v, f, process=True)
    n, a = t.facets_normal, t.facets_area.copy()
    a[np.abs(n[:, 2]) < 0.97] = 0
    a[n[:, 2] * up < 0] = 0
    k = n[int(np.argmax(a))] * up
    return float(np.degrees(np.arctan2(k[0], k[2]))), float(np.degrees(np.arctan2(-k[1], k[2])))


def pose_check(parts, fit):
    """The rig is only as level as this model: the hip plate must be level and both soles flat, equal and mirrored."""
    trunk = [p for p in parts if p["link"] == "trunk_base" and p["kind"] == "part"]
    plate = max(trunk, key=lambda p: np.ptp(p["home"][:, 0]) * np.ptp(p["home"][:, 1]) / np.ptp(p["home"][:, 2]))
    pitch, roll = flat_tilt(plate["home"], plate["f"], 1)
    feet = {}
    for side in ("ankle_left", "ankle_right"):
        ps = [p for p in parts if p["link"] == side and p["kind"] == "part"]
        feet[side] = min(ps, key=lambda p: p["home"][:, 2].min())["home"]
    lo = {k: float(v[:, 2].min()) for k, v in feet.items()}
    mirrored = feet["ankle_left"] * [1, -1, 1]
    gap = cKDTree(feet["ankle_right"]).query(mirrored)[0]
    rep = {"hip_plate_pitch_deg": round(pitch, 3), "hip_plate_roll_deg": round(roll, 3),
           "sole_height_difference_mm": round(abs(lo["ankle_left"] - lo["ankle_right"]), 3),
           "left_sole_vs_mirrored_right_max_mm": round(float(np.percentile(gap, 99)), 3), "links": fit}
    with open(os.path.join(HERE, "pose_check.json"), "w", encoding="utf-8") as f:
        json.dump(rep, f, indent=1)
    print("Pose check:", {k: v for k, v in rep.items() if k != "links"})
    if max(abs(pitch), abs(roll)) > 0.05 or rep["sole_height_difference_mm"] > 0.1 \
            or rep["left_sole_vs_mirrored_right_max_mm"] > 0.25:
        raise SystemExit("The posed duck is not level or not symmetric: do not cut a fixture from it")


def clearance_check(duck):
    duck = duck.simplify_quadric_decimation(percent=0.95)
    load = lambda n: trimesh.load(os.path.join(STAND, "out", f"{n}.stl"))  # noqa: E731
    fixed = {n: load(n) for n in ("base_left", "base_right", "base_tail", "pedestal_left", "pedestal_right",
                                  "column_1", "column_2", "column_3", "boom")}
    frame = load("tilt_frame")
    rot = lambda ax, deg: trimesh.transformations.rotation_matrix(np.radians(deg), ax, [0, 0, S.H])  # noqa: E731
    cm = trimesh.collision.CollisionManager()
    for n, mh in fixed.items():
        cm.add_object(n, mh)
    cm.add_object("frame", frame)
    angles = (-25, -20, -15, 0, 15, 20, 25)
    worst = (1e9, None)
    for pitch in angles:
        for roll in angles:
            tp = rot([0, 1, 0], pitch)
            cm.set_transform("frame", tp)
            dist, name = cm.min_distance_single(duck, transform=tp @ rot([1, 0, 0], roll), return_name=True)
            if dist < worst[0]:
                worst = (dist, (pitch, roll, name))
    print(f"Smallest duck clearance over all 49 detent combinations: {worst[0]:.1f} mm at pitch/roll/part {worst[1]}")


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    main(args[0] if args else "/tmp/microduck-replica-cad")
