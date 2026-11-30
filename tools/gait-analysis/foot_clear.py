"""Ground clearance of stepping feet (read-only analysis): use IMU Gravity turns the fuselage upright, which is the lowest point of the stepping foot. − lowest point of supporting foot’.
Every frame: two-foot collision box 8 forward kinematics at an angle (trunk coordinates)→ Press safety.gravity Go to horizontal coordinates → The lower foot counts as supporting the ground and the other counts as stepping..
used simultaneously targets(The model gives the servo the target) to replace the ”stepping leg” / Ground support leg”, where does the gap loss come from when removing it?:
  Actual/Actual: true gap; target/Actual: The gap when the stepping leg completely catches up with the target; Actual/Target: The gap when the supporting leg does not collapse at all; target/Target: original intention of the model.
Usage: python foot_clear.py MJCF.xml Name=Video.jsonl[@Start wall[@End wall]] ...
"""
import json
import math
import sys

import mujoco
import numpy as np

J14 = ['left_hip_yaw', 'left_hip_roll', 'left_hip_pitch', 'left_knee', 'left_ankle', 'neck_pitch', 'head_pitch',
       'head_yaw', 'head_roll', 'right_hip_yaw', 'right_hip_roll', 'right_hip_pitch', 'right_knee', 'right_ankle']
LEGIDX = {'left': [0, 1, 2, 3, 4], 'right': [9, 10, 11, 12, 13]}
LEGNAME = ['Hip yaw', 'Hip roll', 'Hip Pitch', 'Knee', 'Ankle']
SIDES = ('left', 'right')
CN = {'left': 'Left foot', 'right': 'Right foot'}


def load(spec):
    parts = spec.split('@'); path = parts[0]
    t0 = float(parts[1]) if len(parts) > 1 and parts[1] else -1e18
    t1 = float(parts[2]) if len(parts) > 2 and parts[2] else 1e18
    held, walk = [], []
    for line in open(path, encoding='utf-8', errors='replace'):
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if not r.get('joints') or not r.get('targets'):
            continue
        if not t0 <= r.get('wall', 0) < t1:
            continue
        g = (r.get('safety') or {}).get('gravity') or (r.get('imu') or {}).get('gravity')
        if not g:
            continue
        j = r['joints']; tg = r['targets']
        row = (np.array(j[:9] + j[10:15]), np.array(tg[:9] + tg[10:15]), np.array(g, float))
        req = (r.get('move') or {}).get('requested', [0, 0, 0])
        if r.get('policy') == 'held' and not (r.get('safety') or {}).get('limp'):
            held.append(row)
        elif r.get('policy') == 'walk' and math.hypot(req[0], req[1]) > 0.02:
            walk.append(row)
    return held, walk


def level(g):
    """Rotation that converts body coordinates to horizontal coordinates (only roll/Pitch, convert the direction of gravity to -z)."""
    v = g / np.linalg.norm(g); t = np.array([0.0, 0.0, -1.0])
    ax = np.cross(v, t); s = np.linalg.norm(ax); c = float(np.dot(v, t))
    if s < 1e-9:
        return np.eye(3)
    k = ax / s; K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + s * K + (1 - c) * K @ K


def main():
    m = mujoco.MjModel.from_xml_path(sys.argv[1]); d = mujoco.MjData(m)
    adr = [m.jnt_qposadr[m.joint(n).id] for n in J14]
    gid = {s: m.geom(f'{s}_foot_collision').id for s in SIDES}
    base = m.body('trunk_base').id

    def corners(q):
        d.qpos[:] = m.qpos0
        for a, v in zip(adr, q): d.qpos[a] = v
        mujoco.mj_kinematics(m, d)
        Rb = d.xmat[base].reshape(3, 3); pb = d.xpos[base]
        out = {}
        for s in SIDES:
            g = gid[s]; c = d.geom_xpos[g]; R = d.geom_xmat[g].reshape(3, 3); sz = m.geom_size[g]
            pts = np.array([c + R @ (np.array([a, b, e]) * sz) for a in (-1, 1) for b in (-1, 1) for e in (-1, 1)])
            out[s] = (pts - pb) @ Rb                                     # Torso coordinates: x front y Left z Up
        return out

    def label(p, side):
        """Where is the lowest angle on the sole of the foot: Front/After + Inside/outside."""
        fb = 'Toes' if p[0] > 0 else 'Heel'
        inner = (p[1] < 0) if side == 'left' else (p[1] > 0)
        return fb + ('Inside' if inner else 'Outside')

    for spec in sys.argv[2:]:
        name, src = spec.split('=', 1)
        held, walk = load(src)
        print(f'\n## {name}: Station HOME {len(held)} frame, walk {len(walk) / 50:.1f} s')
        if len(held) >= 25:
            gap = []
            for q, _, g in held[-150:]:
                C = corners(q); L = level(g)
                zl = (C['left'] @ L.T)[:, 2]; zr = (C['right'] @ L.T)[:, 2]
                gap.append((zl.min() - zr.min()) * 1000)
            print(f'  Self-test: Station HOME lowest point of left foot − lowest point of right foot = {np.mean(gap):+.1f} mm(Should be close to 0, Both feet on the ground)')
        if len(walk) < 100:
            continue
        A = [corners(q) for q, _, _ in walk]; T = [corners(t) for _, t, _ in walk]
        Ls = [level(g) for _, _, g in walk]
        def zmin(C, L, s): return float((C[s] @ L.T)[:, 2].min())
        za = {s: np.array([zmin(C, L, s) for C, L in zip(A, Ls)]) for s in SIDES}
        zt = {s: np.array([zmin(C, L, s) for C, L in zip(T, Ls)]) for s in SIDES}
        stance = np.where(za['left'] <= za['right'], 'left', 'right')
        roll = np.degrees([math.asin(-g[1] / np.linalg.norm(g)) for _, _, g in walk])
        for s in SIDES:
            o = 'right' if s == 'left' else 'left'
            sw = stance == o                                              # Frame where this foot is stepping
            idx = np.flatnonzero(sw)
            if len(idx) < 10:
                continue
            segs = np.split(idx, np.flatnonzero(np.diff(idx) > 1) + 1)
            segs = [g for g in segs if len(g) >= 3]
            def peak(zs, zo):
                v = (zs - zo) * 1000
                return np.array([v[g].max() for g in segs]), v
            aa, va = peak(za[s], za[o]); ta, _ = peak(zt[s], za[o]); at, _ = peak(za[s], zt[o]); tt, _ = peak(zt[s], zt[o])
            drag = np.mean(va[idx] < 2.0) * 100
            low = [label((A[g[np.argmax(va[g])]][s] @ Ls[g[np.argmax(va[g])]].T)[np.argmin((A[g[np.argmax(va[g])]][s] @ Ls[g[np.argmax(va[g])]].T)[:, 2])], s) for g in segs]
            top = max(set(low), key=low.count)
            print(f'  {CN[s]} Take a step {len(segs):3d} times  Maximum gap per step Median {np.median(aa):4.1f} mm  (Step into the frame <2 mm Occupy {drag:3.0f}%)  '
                  f'Most of the highest and lowest points are in {top}({low.count(top)}/{len(low)})')
            print(f'        Split: original intention of the model {np.median(tt):4.1f}  ｜ The walking leg keeps up completely {np.median(ta):4.1f}  ｜ Keep your legs on the ground without collapsing {np.median(at):4.1f}  ｜ Actual {np.median(aa):4.1f} mm'
                  f'   Average body roll when taking steps {roll[sw].mean():+.1f}°')
        # Follow: each leg each joint Actual vs Target The swing ratio and average deviation of / Step away)
        Q = np.array([q for q, _, _ in walk]); Tg = np.array([t for _, t, _ in walk])
        for s in SIDES:
            o = 'right' if s == 'left' else 'left'
            row = []
            for k, i in enumerate(LEGIDX[s]):
                amp_q = np.percentile(Q[:, i], 95) - np.percentile(Q[:, i], 5)
                amp_t = np.percentile(Tg[:, i], 95) - np.percentile(Tg[:, i], 5)
                bias_st = np.degrees(np.mean((Q[:, i] - Tg[:, i])[stance == s]))
                row.append(f'{LEGNAME[k]} Target swing {math.degrees(amp_t):4.1f}° Actual/Target {amp_q / amp_t if amp_t > 1e-6 else 0:4.2f} Deviation when supporting the ground {bias_st:+4.1f}°')
            print(f'  {CN[s]}Leg Follow: ' + '; '.join(row[1:]))


if __name__ == '__main__':
    main()
