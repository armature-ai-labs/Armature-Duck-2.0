"""Generate Studio's orientation-only HOME kinematics from the training MJCF (needs `pip install mujoco`).

Usage (from repo root):
  python3 tools/gen_imu_home_kinematics.py \
      software/training/src/mjlab_microduck/robot/microduck/scene_walk.xml \
      software/studio/studio/imu_home_kinematics.json
Also writes <out>-tests.json with MuJoCo reference results; copy it to
software/studio/tests/fixtures/imu-home-kinematics-tests.json so the pure-Python FK stays verified.
Re-run whenever the MJCF leg geometry or the STAND keyframe changes."""
import json, sys, mujoco, numpy as np, math
xml = sys.argv[1]; out = sys.argv[2]
m = mujoco.MjModel.from_xml_path(xml); d = mujoco.MjData(m)
def chain(site):
    sid = m.site(site).id; b = m.site_bodyid[sid]; links = []
    while m.body(b).name != 'trunk_base':
        js = [j for j in range(m.njnt) if m.jnt_bodyid[j] == b]
        assert len(js) <= 1
        links.append({"body": m.body(b).name, "quat": [round(float(x), 9) for x in m.body_quat[b]],
                      "joint": m.joint(js[0]).name if js else None,
                      "axis": [round(float(x), 9) for x in m.jnt_axis[js[0]]] if js else None})
        b = m.body_parentid[b]
    return {"links": links[::-1], "site_quat": [round(float(x), 9) for x in m.site_quat[sid]]}
k = m.key('STAND'); d.qpos[:] = k.qpos; mujoco.mj_kinematics(m, d)
trunk = d.body('trunk_base').xmat.reshape(3, 3)
model = {"source": xml.split('/')[-1] + " (STAND keyframe)", "feet": {}, "imu_site_quat": [round(float(x), 9) for x in m.site_quat[m.site('imu').id]],
         "stand": {m.joint(j).name: round(float(k.qpos[m.jnt_qposadr[j]]), 9) for j in range(m.njnt) if m.jnt_type[j] == 3}}
for f in ('left_foot', 'right_foot'):
    c = chain(f)
    R = trunk.T @ d.site(f).xmat.reshape(3, 3)       # foot orientation relative to level trunk at STAND
    c["stand_world"] = [[round(float(x), 9) for x in row] for row in d.site(f).xmat.reshape(3, 3)]
    model["feet"][f] = c
assert np.allclose(trunk, np.eye(3), atol=1e-9), trunk
json.dump(model, open(out, 'w'), indent=1)
# Test vectors: random joint offsets around STAND, expected trunk-frame gravity from mujoco
rng = np.random.default_rng(1); tests = []
names = [m.joint(j).name for j in range(m.njnt) if m.jnt_type[j] == 3]
ref = {f: d.site(f).xmat.reshape(3, 3).copy() for f in ('left_foot', 'right_foot')}
for _ in range(40):
    q = k.qpos.copy(); q[3:7] = [1, 0, 0, 0]
    joints = {}
    for j in range(m.njnt):
        if m.jnt_type[j] != 3: continue
        q[m.jnt_qposadr[j]] += rng.normal(0, 0.08); joints[m.joint(j).name] = float(q[m.jnt_qposadr[j]])
    d.qpos[:] = q; mujoco.mj_kinematics(m, d)
    g = {}
    for f in ref:
        Rwb = ref[f] @ d.site(f).xmat.reshape(3, 3).T
        g[f] = list(Rwb.T @ np.array([0, 0, -1.0]))
    tests.append({"joints": joints, "gravity": g})
json.dump(tests, open(out.replace('.json', '-tests.json'), 'w'))
print('ok', len(tests))
