"""Lateral (roll) difference between the two soles in HOME stance, per-joint contribution, and which edge is lower (read-only analysis).
Sole normal = shortest axis of the foot collision box; roll = tilt angle of the normal in the trunk y-z plane (+ = normal tilts left = sole lower on the left).
Sole roll diff = left foot roll - right foot roll, **relative to sim HOME pose**: in the sim model at HOME, the two soles already differ by 5.97 deg
(outer edge ~3 deg lower on each foot, from model geometry; see initial self-check line), which is subtracted below.
Joint readings and HOME targets share the same zero point, so zero-offset errors are invisible here.
Joint contribution = change in roll diff when replacing only that joint from HOME with the measured value (all other joints kept at HOME).
Inner/outer edges = mean height of the long edge closer to the body midline (inner) vs farther from the midline (outer) on the sole bottom when torso is level;
the collision box is a simplified foot geometry, so inspect physical hardware as well.
Usage: python home_roll.py MJCF.xml label=recording.jsonl ...   (takes last 150 frames of each policy=held non-limp segment)
       python home_roll.py MJCF.xml label=home-capture.json ... (single frame with field joints15)
"""
import json
import math
import sys

import mujoco
import numpy as np

J14 = ['left_hip_yaw', 'left_hip_roll', 'left_hip_pitch', 'left_knee', 'left_ankle', 'neck_pitch', 'head_pitch',
       'head_yaw', 'head_roll', 'right_hip_yaw', 'right_hip_roll', 'right_hip_pitch', 'right_knee', 'right_ankle']
HOME = np.array([0.0, -0.0873, -0.4579, -0.0049, 0.453, 0.3491, 0.3491, 0.0, 0.0, 0.0, 0.0873, 0.4579, 0.0049, -0.453])
LEG = {'left': [0, 1, 2, 3, 4], 'right': [9, 10, 11, 12, 13]}
NAME = ['hip yaw', 'hip roll', 'hip pitch', 'knee', 'ankle']
CN = {'left': 'Left', 'right': 'Right'}

m = mujoco.MjModel.from_xml_path(sys.argv[1]); d = mujoco.MjData(m)
adr = [m.jnt_qposadr[m.joint(n).id] for n in J14]
gid = {s: m.geom(f'{s}_foot_collision').id for s in ('left', 'right')}
base = m.body('trunk_base').id


def fk(q):
    d.qpos[:] = m.qpos0
    for a, v in zip(adr, q): d.qpos[a] = v
    mujoco.mj_kinematics(m, d)
    return d.xmat[base].reshape(3, 3), d.xpos[base]


def rolls(q):
    Rb, _ = fk(q); out = {}
    for s, g in gid.items():
        R = d.geom_xmat[g].reshape(3, 3); n = Rb.T @ R[:, int(np.argmin(m.geom_size[g]))]
        if n[2] < 0: n = -n
        out[s] = math.degrees(math.atan2(n[1], n[2]))       # + = normal tilts left = sole lower on left
    return out


def diff(q):
    r = rolls(q); return r['left'] - r['right']


def edges(q):
    """Mean height (mm) of inner and outer sole edges in trunk frame.
    Bottom = face pointing downward along the thinnest box axis; inner/outer = long edge closer/farther from midline."""
    Rb, pb = fk(q); out = {}
    for s, g in gid.items():
        R = Rb.T @ d.geom_xmat[g].reshape(3, 3); c = Rb.T @ (d.geom_xpos[g] - pb); h = m.geom_size[g]
        n = int(np.argmin(h)); down = -1.0 if R[2, n] > 0 else 1.0
        rest = [k for k in range(3) if k != n]
        lat = max(rest, key=lambda k: abs(R[1, k])); lon = [k for k in rest if k != lat][0]
        bottom = c + down * h[n] * R[:, n]
        side = {}
        for sg in (-1.0, 1.0):
            e = bottom + sg * h[lat] * R[:, lat]
            side[sg] = (abs(e[1]), np.mean([(e + sx * h[lon] * R[:, lon])[2] for sx in (-1.0, 1.0)]))
        inner, outer = sorted(side.values())                  # smaller |y| is inner edge
        out[s] = (inner[1] * 1000, outer[1] * 1000)
    return out


def edge_text(q):
    parts = []
    for s, (zi, zo) in edges(q).items():
        parts.append(f"{CN[s]} foot {'outer' if zo < zi else 'inner'} edge lower by {abs(zo - zi):.1f} mm")
    return ', '.join(parts)


def report(name, Q):
    Q = np.asarray(Q); qm = np.median(Q, axis=0); base_d = diff(HOME)
    total = diff(qm) - base_d
    parts = []
    for s in ('left', 'right'):
        for k, i in enumerate(LEG[s]):
            q1 = HOME.copy(); q1[i] = qm[i]
            c = diff(q1) - base_d
            if abs(c) >= 0.05: parts.append(f"{CN[s]} {NAME[k]} {c:+.2f} deg")
    devs = '  '.join(f"{CN[s]} {NAME[k]} {math.degrees(qm[i] - HOME[i]):+.1f} deg"
                     for s in ('left', 'right') for k, i in enumerate(LEG[s]) if k in (0, 1))
    print(f"{name:28s} {len(Q):6d} frames  sole roll diff {total:+.2f} deg  = {'  '.join(parts)}\n"
          f"{'':36s}hip yaw/roll actual-HOME: {devs}\n{'':36s}With torso level: {edge_text(qm)}")


def held_segments(path):
    segs, cur = [], []
    for line in open(path, encoding='utf-8', errors='replace'):
        try: r = json.loads(line)
        except ValueError: continue
        if not r.get('joints'):
            continue
        j = r['joints']; q = j[:9] + j[10:15]
        if r.get('policy') == 'held' and not (r.get('safety') or {}).get('limp'):
            cur.append(q)
        elif cur:
            if len(cur) >= 100: segs.append(cur)
            cur = []
    if len(cur) >= 100: segs.append(cur)
    return segs


print(f"Sim HOME self-check: sole roll diff {diff(HOME):+.3f} deg, {edge_text(HOME)} (baseline subtracted below)")
for spec in sys.argv[2:]:
    name, path = spec.split('=', 1)
    if path.endswith('.json'):
        j = json.load(open(path, encoding='utf-8'))['joints15']; report(name, [j[:9] + j[10:15]])
        continue
    for k, seg in enumerate(held_segments(path)):
        report(f'{name}#{k + 1}', seg[-150:])
