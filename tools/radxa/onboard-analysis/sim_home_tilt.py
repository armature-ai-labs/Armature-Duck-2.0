"""Run on computer (requires mujoco and official microduck_rl of MJCF).Kinesiology: with MJCF of STAND The key frame (standing in simulation, soles of feet flat on the ground) is the reference for ”feet flat”,
After replacing the joint angles of the real machine, keep the left and right foot postures the same as the reference (still flat against the ground), reverse the body posture, and read imu Site’s physical gravity.
Usage: python sim_home_tilt.py <microduck_rl>/src/mjlab_microduck/robot/microduck/scene_backlash.xml home-capture.json
Output‘IMU Installation deviation (actual measurement − Should)”, handed over to imu_mount_fix.py."""
import json, sys, math
import numpy as np, mujoco
m = mujoco.MjModel.from_xml_path(sys.argv[1]); d = mujoco.MjData(m); real = json.load(open(sys.argv[2]))
ORDER15 = ['left_hip_yaw','left_hip_roll','left_hip_pitch','left_knee','left_ankle','neck_pitch','head_pitch','head_yaw','head_roll','mouth',
           'right_hip_yaw','right_hip_roll','right_hip_pitch','right_knee','right_ankle']
HOME14 = dict(zip([n for n in ORDER15 if n!='mouth'], [0.0,-0.0873,-0.4579,-0.0049,0.453,0.3491,0.3491,0.0,0.0,0.0,0.0873,0.4579,0.0049,-0.453]))
bodies = [m.body(i).name for i in range(m.nbody)]
feet = [b for b in bodies if 'foot' in b.lower()] or [b for b in bodies if 'ankle' in b.lower()]
print('Feet body: ', feet)
def fk(qpos):
    d.qpos[:] = qpos; mujoco.mj_kinematics(m, d)
    return {b: d.body(b).xmat.reshape(3,3).copy() for b in feet + ['trunk_base' if 'trunk_base' in bodies else bodies[1]]}, d.site('imu').xmat.reshape(3,3).copy()
k = m.key('STAND'); q0 = k.qpos.copy()
print('STAND Keyframe body quaternions', np.round(q0[3:7],4), ' Each joint(°):', {m.joint(i).name: round(math.degrees(q0[m.jnt_qposadr[i]]),1) for i in range(m.njnt) if m.jnt_type[i]!=0 and 'passive' not in m.joint(i).name})
# Reference: STAND The posture of the sole of the foot in the world system at this time (assuming it is flat against the ground at this time)
ref, imu_ref = fk(q0)
g = lambda Rimu: Rimu.T @ np.array([0,0,-1.0])
def ang(v): n=np.linalg.norm(v); return math.degrees(math.asin(v[0]/n)), math.degrees(math.asin(-v[1]/n))
print('STAND The keyframe itself: imu Lean forward %+.2f° Right leaning %+.2f°' % ang(g(imu_ref)))
def tilt_for(qmap):
    q = q0.copy(); q[3:7] = [1,0,0,0]
    for i in range(m.njnt):
        if m.jnt_type[i]==0: continue
        n = m.joint(i).name
        q[m.jnt_qposadr[i]] = qmap.get(n, 0.0) if not n.startswith('passive') else 0.0
    Rs, Rimu = fk(q)   # The posture of each component when the fuselage is horizontal
    out = []
    for f in feet:
        # Request R_world_base * R_base_foot = R_ref_foot  ⇒  R_world_base = R_ref_foot * R_base_foot^T(here base horizontal so xmat that is R_base_x)
        Rwb = ref[f] @ Rs[f].T
        out.append(ang(g(Rwb @ Rimu)))
    return out
for label, qmap in (('ideal HOME', HOME14), ('The joint angle of the real machine at this moment', {n: real['joints15'][i] for i,n in enumerate(ORDER15)})):
    res = tilt_for(qmap)
    print(f"{label}: Press left foot flat Lean forward {res[0][0]:+.2f}° Right leaning {res[0][1]:+.2f}° ｜ Press right foot flat Lean forward {res[1][0]:+.2f}° Right leaning {res[1][1]:+.2f}°")
pr, rr = ang(np.array(real['gravity']))
res = tilt_for({n: real['joints15'][i] for i,n in enumerate(ORDER15)})
ps = sum(r[0] for r in res)/len(res); rs = sum(r[1] for r in res)/len(res)
print(f"Real machine IMU Actual measurement: lean forward {pr:+.2f}° Right leaning {rr:+.2f}°")
print(f"⇒ IMU Installation deviation (actual measurement − should): lean forward {pr-ps:+.2f}°  Right leaning {rr-rs:+.2f}°")
