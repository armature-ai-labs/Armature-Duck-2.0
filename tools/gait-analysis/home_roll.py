"""Station HOME What is the difference between the two soles in the rolling (left and right) direction, which joint is causing it, and which side is lower (read-only analysis).
Normal line of sole of foot = The direction of the shortest side of the foot collision box; roll = Normal on the torso y-z Inclination in the plane(+ = The normal line falls to the left side of the fuselage = The left side of the foot is low).
Differential roll between feet = Left foot roll − Right foot roll, **Relative simulation HOME Posture**: Simulation model in HOME The soles of the two feet are inherently different. 5.97°(Each outer side is approx. 3°,
It is the model geometry, see the self-test line at the beginning), this datum will be subtracted below. readings and HOME The target uses the same zero point, so the zero deviation cannot be seen here..
Joint contribution = Only remove this joint from HOME The change in the difference value when converted to the actual measured value (the remaining joints remain HOME).
Inside and outside edges = When the torso is aligned, the average height of the bottom surface of the foot collision box is the long side (inside) close to the body midline and the long side (outside) away from the midline; the collision box is a simplified foot. The actual situation depends on the actual object..
Usage: python home_roll.py MJCF.xml Name=Video.jsonl ...   (Get each segment policy=held The last one without giving up any force 150 Frame, statistics by segment)
     python home_roll.py MJCF.xml Name=home-capture.json ...(single frame, field joints15)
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
NAME = ['Hip yaw', 'Hip roll', 'Hip Pitch', 'Knee', 'Ankle']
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
        out[s] = math.degrees(math.atan2(n[1], n[2]))       # + = The normal line falls to the left side of the fuselage = The left side of the foot is low
    return out


def diff(q):
    r = rolls(q); return r['left'] - r['right']


def edges(q):
    """The average height of the medial and lateral sides of the sole of each foot in trunk coordinates(mm).
    Bottom = The side of the collision box facing downward in the thinnest direction; inside and outside = The two long sides on the left and right sides of the bottom are closer to the midline of the body / The far one."""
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
        inner, outer = sorted(side.values())                  # |y| The smaller one is on the inside
        out[s] = (inner[1] * 1000, outer[1] * 1000)
    return out


def edge_text(q):
    parts = []
    for s, (zi, zo) in edges(q).items():
        parts.append(f"{CN[s]}feet{'Outside' if zo < zi else 'Inside'}Low {abs(zo - zi):.1f} mm")
    return ', '.join(parts)


def report(name, Q):
    Q = np.asarray(Q); qm = np.median(Q, axis=0); base_d = diff(HOME)
    total = diff(qm) - base_d
    parts = []
    for s in ('left', 'right'):
        for k, i in enumerate(LEG[s]):
            q1 = HOME.copy(); q1[i] = qm[i]
            c = diff(q1) - base_d
            if abs(c) >= 0.05: parts.append(f"{CN[s]}{NAME[k]} {c:+.2f}°")
    devs = '  '.join(f"{CN[s]}{NAME[k]} {math.degrees(qm[i] - HOME[i]):+.1f}°"
                     for s in ('left', 'right') for k, i in enumerate(LEG[s]) if k in (0, 1))
    print(f"{name:28s} {len(Q):6d} Frame  Differential roll between feet {total:+.2f}°  = {'  '.join(parts)}\n"
          f"{'':36s}Hip yaw/Hip roll Actual measurement-HOME: {devs}\n{'':36s}When the torso is aligned: {edge_text(qm)}")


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


print(f"Simulation HOME Self-check: Different feet roll {diff(HOME):+.3f}°, {edge_text(HOME)}(The following differences are all subtracted from this benchmark.)")
for spec in sys.argv[2:]:
    name, path = spec.split('=', 1)
    if path.endswith('.json'):
        j = json.load(open(path, encoding='utf-8'))['joints15']; report(name, [j[:9] + j[10:15]])
        continue
    for k, seg in enumerate(held_segments(path)):
        report(f'{name}#{k + 1}', seg[-150:])
