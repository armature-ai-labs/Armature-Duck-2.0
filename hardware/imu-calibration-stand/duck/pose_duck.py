"""Real microDuck geometry for the calibration stand: the v2.2 Feetech (HD-1910) CAD assembly, posed at HOME.

Source: fanhao375/microduck-replica-cad, 安装说明书/MicroDuck-飞特版三维装配.html (the CAD author's offline assembly:
72 parts with their assembly matrices, including the IMU, HUB, POGO, HAT and Zero boards). That assembly is in the
joint-zero pose (straight legs, feet behind the trunk). This script:
  1. reads the embedded meshes and placements,
  2. turns the CAD frame (z up, beak toward -y) into the stand frame (x beak, y duck's left, z up),
  3. aligns it to the training MJCF at its zero pose (translation fit, median error about 1 mm),
  4. assigns every part to the MJCF link it overlaps most (hip, thigh, shank, foot, neck, head),
  5. moves each link from the MJCF INIT (zero) pose to the STAND (HOME) pose, then fits each link (rotation +
     translation) onto that link's own MJCF meshes at STAND (median 0.2 to 0.6 mm),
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
    refine(m, d, parts, names)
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


def refine(m, d, parts, names):
    """Per-link rigid fit (rotation + translation) of the CAD parts onto that link's MJCF meshes at STAND.
    The single translation fit above leaves up to ~2 deg of tilt on some links (CAD and MJCF zero poses differ
    slightly); a 0.5 mm fixture needs better, so each link is snapped onto the training model's own geometry."""
    mujoco.mj_resetDataKeyframe(m, d, m.key("STAND").id)
    d.qpos[:3] = 0
    d.qpos[3:7] = [1, 0, 0, 0]
    mujoco.mj_kinematics(m, d)
    target = {}
    for g in range(m.ngeom):
        b = m.geom_bodyid[g]
        if b == 0 or m.geom_type[g] != mujoco.mjtGeom.mjGEOM_MESH:
            continue
        mid = m.geom_dataid[g]
        a, n = m.mesh_vertadr[mid], m.mesh_vertnum[mid]
        target.setdefault(b, []).append((m.mesh_vert[a:a + n] @ d.geom_xmat[g].reshape(3, 3).T + d.geom_xpos[g]) * 1000)
    print("Per-link fit to the MJCF at STAND (median distance before -> after, correction):")
    for b, tl in sorted(target.items()):
        ps = [p for p in parts if p["body"] == b]
        if not ps:
            continue
        tgt = np.vstack(tl)
        tree = cKDTree(tgt)
        src = np.vstack([p["home"][::max(1, len(p["home"]) // 600)] for p in ps])
        R, t = np.eye(3), np.zeros(3)
        before = np.median(tree.query(src)[0])
        for _ in range(60):
            cur = src @ R.T + t
            dist, idx = tree.query(cur)
            keep = dist < max(np.percentile(dist, 70), 0.3)
            dR, dt = kabsch(cur[keep], tgt[idx[keep]])
            R, t = dR @ R, dR @ t + dt
        after = np.median(tree.query(src @ R.T + t)[0])
        ang = np.degrees(np.arccos(np.clip((np.trace(R) - 1) / 2, -1, 1)))
        if after < before:
            for p in ps:
                p["home"] = p["home"] @ R.T + t
        print(f"  {names[b]:18s} {before:5.2f} -> {after:5.2f} mm, {ang:4.2f} deg {np.linalg.norm(t):5.2f} mm"
              + ("" if after < before else "  (kept)"))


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
