# -*- coding: utf-8 -*-
"""Compute leg-joint mechanical contact angles and check whether official poses cause part interference.

Used to find mechanical reference points for zero-position calibration: which part stops each joint
when the duck is folded and at what angle.
MuJoCo only computes forward kinematics (each part's pose), while exact triangle-mesh intersection
is computed via fcl - MuJoCo's built-in collision treats meshes as convex hulls, which are "fatter"
than physical parts and underestimate contact angles.

  python fold_contact.py --mjcf <microduck_rl>/src/mjlab_microduck/robot/microduck/robot_walk.xml
  python fold_contact.py --mjcf ... --json out.json

Dependencies: mujoco, python-fcl, numpy (pip install mujoco python-fcl numpy).
Geom pairs that already interpenetrate at zero position (legs straight) are treated as assembly fits
(servos inside brackets, bearings inside housings) and excluded from the sweep.
The official model uses original XL330 geometry; the Feetech variant modifies 8 mating parts and
requires recomputing on the Feetech model.
"""
import argparse
import json
import math
import sys
import time

import fcl
import mujoco
import numpy as np

# microduck_rl scene.xml keyframes (d424a0c), 14 joints in MJCF order
JOINTS = ["left_hip_yaw", "left_hip_roll", "left_hip_pitch", "left_knee", "left_ankle",
          "neck_pitch", "head_pitch", "head_yaw", "head_roll",
          "right_hip_yaw", "right_hip_roll", "right_hip_pitch", "right_knee", "right_ankle"]
KEYFRAMES = {
    "STAND": [0, -0.08726646259971647, -0.457924, -0.004940, 0.452984,
              0.3490658503988659, 0.3490658503988659, 0, 0,
              0, 0.08726646259971647, 0.457924, 0.004940, -0.452984],
    "SIT": [0, 0, -0.5236, 1.0472, 0, 0.5, 1.6, 0, 0, 0, 0, 0.5236, -1.0472, 0],
    "FOLD": [0, 0, 1.57, 1.57, 0, 1, 1, 0, 0, 0, 0, -1.57, -1.57, 0],
}


class Model:
    def __init__(self, path):
        self.m = mujoco.MjModel.from_xml_path(path)
        self.d = mujoco.MjData(self.m)
        m = self.m
        # Visual meshes only (group 2): match physical geometry; group 3 holds simplified training colliders
        self.geoms = [g for g in range(m.ngeom) if m.geom_type[g] == mujoco.mjtGeom.mjGEOM_MESH
                      and m.geom_group[g] == 2 and m.geom_dataid[g] >= 0]
        self.bvh = {}
        for g in self.geoms:
            mid = m.geom_dataid[g]
            v = m.mesh_vert[m.mesh_vertadr[mid]:m.mesh_vertadr[mid] + m.mesh_vertnum[mid]].astype(np.float64)
            f = m.mesh_face[m.mesh_faceadr[mid]:m.mesh_faceadr[mid] + m.mesh_facenum[mid]].astype(np.int32)
            b = fcl.BVHModel()
            b.beginModel(len(v), len(f))
            b.addSubModel(v, f)
            b.endModel()
            self.bvh[g] = b
        self.q0 = m.qpos0.copy()
        self.baseline = {p for p in self.pairs(self.q0, self.geoms, self.geoms)}

    def name(self, obj, i):
        return mujoco.mj_id2name(self.m, obj, i)

    def label(self, g):
        m = self.m
        return f"{self.name(mujoco.mjtObj.mjOBJ_BODY, m.geom_bodyid[g])}/{self.name(mujoco.mjtObj.mjOBJ_MESH, m.geom_dataid[g])}"

    def qadr(self, joint):
        return self.m.jnt_qposadr[mujoco.mj_name2id(self.m, mujoco.mjtObj.mjOBJ_JOINT, joint)]

    def with_joints(self, values, base=None):
        q = (self.q0 if base is None else base).copy()
        for j, v in values.items():
            q[self.qadr(j)] = v
        return q

    def objects(self, q):
        self.d.qpos[:] = q
        mujoco.mj_kinematics(self.m, self.d)
        return {g: fcl.CollisionObject(self.bvh[g], fcl.Transform(self.d.geom_xmat[g].reshape(3, 3).copy(),
                                                                  self.d.geom_xpos[g].copy()))
                for g in self.geoms}

    def pairs(self, q, set_a, set_b, skip=()):
        """Intersecting geom pairs across distinct bodies in set_a x set_b at pose q."""
        objs = self.objects(q)
        out = set()
        for a in set_a:
            for b in set_b:
                p = (min(a, b), max(a, b))
                if a == b or p in out or p in skip or self.m.geom_bodyid[a] == self.m.geom_bodyid[b]:
                    continue
                if fcl.collide(objs[a], objs[b], fcl.CollisionRequest(), fcl.CollisionResult()) > 0:
                    out.add(p)
        return out

    def subtree_geoms(self, joint):
        m = self.m
        root = m.jnt_bodyid[mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_JOINT, joint)]
        bodies = {root}
        grew = True
        while grew:
            grew = False
            for b in range(1, m.nbody):
                if m.body_parentid[b] in bodies and b not in bodies:
                    bodies.add(b)
                    grew = True
        return {g for g in self.geoms if m.geom_bodyid[g] in bodies}

    def sweep(self, joint, sign, base, max_deg=180.0, step=0.25, tol=0.05):
        """Rotate joint from base in direction sign; return (first contact angle in deg, contacting parts) or (None, []) if clear up to max_deg."""
        distal = self.subtree_geoms(joint)
        proximal = set(self.geoms) - distal
        adr = self.qadr(joint)
        start = base[adr]

        def hits(deg):
            q = base.copy()
            q[adr] = start + sign * math.radians(deg)
            return self.pairs(q, distal, proximal, self.baseline)

        prev, a = 0.0, 0.0
        while a <= max_deg:
            if hits(a):
                lo, hi = prev, a
                while hi - lo > tol:
                    mid = (lo + hi) / 2
                    if hits(mid):
                        hi = mid
                    else:
                        lo = mid
                who = sorted({(self.label(x), self.label(y)) for x, y in hits(hi)})
                return math.degrees(start) + sign * hi, who
            prev, a = a, a + step
        return None, []


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mjcf", required=True, help="Path to robot_walk.xml (or compatible model)")
    ap.add_argument("--json", help="Save results to JSON file")
    a = ap.parse_args()
    t0 = time.time()
    mdl = Model(a.mjcf)
    out = {"mjcf": a.mjcf, "baseline_pairs": sorted((mdl.label(x), mdl.label(y)) for x, y in mdl.baseline),
           "sweeps": {}, "keyframes": {}}
    print(f"Excluding {len(mdl.baseline)} assembly geom pairs that interpenetrate at zero pose (servos in brackets, bearings in housings)")

    def record(key, res):
        ang, who = res
        out["sweeps"][key] = {"deg": None if ang is None else round(ang, 2), "contact": who[:3]}
        print(f"  {key}: " + ("no contact within 180 deg" if ang is None else f"{ang:+.2f} deg  contact {who[:2]}"))

    for side, s in (("left", +1), ("right", -1)):   # s = official FOLD direction
        print(f"== {side} leg (fold sign {s:+d})")
        knee = mdl.sweep(f"{side}_knee", s, mdl.q0)
        record(f"{side}.knee fold (hip, ankle 0 deg)", knee)
        base = mdl.with_joints({f"{side}_hip_pitch": s * 1.57})
        record(f"{side}.knee fold (hip {s * 90:+d} deg, ankle 0 deg, official FOLD hip)", mdl.sweep(f"{side}_knee", s, base))
        if knee[0] is not None:
            qk = mdl.with_joints({f"{side}_knee": math.radians(knee[0] - s * 0.1)})
            hip = mdl.sweep(f"{side}_hip_pitch", s, qk)
            record(f"{side}.hip pitch fold (knee fully folded)", hip)
            if hip[0] is not None:
                qh = qk.copy()
                qh[mdl.qadr(f"{side}_hip_pitch")] = math.radians(hip[0] - s * 0.1)
                record(f"{side}.ankle + (knee & hip fully folded)", mdl.sweep(f"{side}_ankle", +1, qh))
                record(f"{side}.ankle - (knee & hip fully folded)", mdl.sweep(f"{side}_ankle", -1, qh))

    # Neck: official FOLD has neck/head pitch = 1 rad (57 deg). Check if it hits a stop: fold legs, start from neck/head 0 deg, sweep neck in FOLD direction (+)
    print("== neck (legs in official FOLD)")
    fold = mdl.with_joints(dict(zip(JOINTS, KEYFRAMES["FOLD"])))
    for head, rad in (("0 deg", 0.0), ("57 deg, official FOLD head", 1.0)):
        q = fold.copy()
        q[mdl.qadr("neck_pitch")] = 0.0
        q[mdl.qadr("head_pitch")] = rad
        record(f"neck pitch toward FOLD (head pitch {head})", mdl.sweep("neck_pitch", +1, q))

    print("== official poses: do parts interfere?")
    for key, vals in KEYFRAMES.items():
        q = mdl.with_joints(dict(zip(JOINTS, vals)))
        bad = mdl.pairs(q, mdl.geoms, mdl.geoms, mdl.baseline)
        who = sorted({(mdl.label(x), mdl.label(y)) for x, y in bad})
        out["keyframes"][key] = who
        print(f"  {key}: " + (f"interpenetrating {len(who)} pairs {who[:3]}" if who else "no interference"))
    print(f"Elapsed {time.time() - t0:.0f} s")
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
