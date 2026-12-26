"""How well does each stand pose hold itself up, according to the training model?

Loads the training MJCF, holds a pose with the HD-1910 servo model's stiffness (P = 5, 7.4 V, no policy, no IMU)
and reports where the weight falls and whether the duck stays up for 6 seconds.

This is a comparison between poses, not a prediction for a real duck: it uses the original robot's masses and a
simplified servo (no backlash, no command delay).

    pip install mujoco numpy
    python3 tools/stand-pose-check/stand_pose_check.py
"""
import json
import math
from pathlib import Path

import mujoco
import numpy as np

ROOT = Path(__file__).resolve().parents[2] / "software/training/src/mjlab_microduck/robot"
SCENE = ROOT / "microduck/scene_walk.xml"
SERVO = json.loads((ROOT / "hd1910/1910_m6.json").read_text())
VOLTS, KP_FW, ERROR_GAIN = 7.4, 5, 0.166          # Same P gain as training; error gain from Rhoban/bam (STS3215)

m = mujoco.MjModel.from_xml_path(str(SCENE))
d = mujoco.MjData(m)
m.opt.timestep = 0.002
m.actuator_gainprm[:] = 0                          # We apply the servo torque ourselves
m.actuator_biasprm[:] = 0
NAMES = [m.joint(i).name for i in range(1, m.njnt)]
for name in NAMES:
    adr = m.joint(name).dofadr[0]
    m.dof_armature[adr], m.dof_frictionloss[adr], m.dof_damping[adr] = SERVO["armature"], 0.05, 0
STALL = SERVO["kt"] * VOLTS / SERVO["R"]
STIFFNESS = STALL * KP_FW * ERROR_GAIN * SERVO["error_gain_ratio"]      # Nm per rad
DAMPING = SERVO["kt"] ** 2 / SERVO["R"]                                 # Back-EMF, Nm per rad/s
FEET = [g for g in range(m.ngeom) if m.geom(g).name.endswith("foot_collision")]


def sole_points():
    out = []
    for g in FEET:
        mesh = m.geom_dataid[g]
        a, n = m.mesh_vertadr[mesh], m.mesh_vertnum[mesh]
        out.append(m.mesh_vert[a:a + n] @ d.geom_xmat[g].reshape(3, 3).T + d.geom_xpos[g])
    return np.vstack(out)


def place(pose):
    mujoco.mj_resetData(m, d)
    d.qpos[:] = 0
    d.qpos[3] = 1
    d.qpos[7:] = pose
    mujoco.mj_forward(m, d)
    pts = sole_points()
    low = pts[:, 2].min()
    contact = pts[pts[:, 2] < low + 0.0015][:, 0]
    d.qpos[2] = -low + 0.0005
    mujoco.mj_forward(m, d)
    return d.subtree_com[1][0], contact.min(), contact.max()


def hold(pose, seconds=6.0):
    for k in range(int(seconds / m.opt.timestep)):
        torque = np.clip(STIFFNESS * (pose - d.qpos[7:]), -0.97 * STALL, 0.97 * STALL) - DAMPING * d.qvel[6:]
        d.qfrc_applied[6:] = torque
        mujoco.mj_step(m, d)
        r = np.zeros(9)
        mujoco.mju_quat2Mat(r, d.qpos[3:7])
        if r[8] < math.cos(math.radians(50)):
            return f"falls after {k * m.opt.timestep:.1f} s"
    return f"stands, leaning {math.degrees(math.atan2(r[2], r[8])):+.0f} deg"


def main():
    home = m.key("STAND").qpos[7:].copy()
    neck, head = NAMES.index("neck_pitch"), NAMES.index("head_pitch")
    one = home.copy()
    one[neck] *= -1
    both = one.copy()
    both[head] *= -1
    straight = home.copy()
    straight[[neck, head]] = 0
    rows = (("HOME (STAND2)", home), ("HOME, neck servo reversed", one), ("HOME, neck and head reversed", both),
            ("HOME legs, neck and head at 0", straight), ("Zero Pose, all joints 0", np.zeros_like(home)))
    print(f"{'Pose':32}{'Weight to toe edge':>20}{'Neck load':>12}   Held for 6 s")
    for name, pose in rows:
        com, _heel, toe = place(pose)
        load = d.qfrc_bias[m.joint("neck_pitch").dofadr[0]]
        print(f"{name:32}{(toe - com) * 1000:>17.0f} mm{abs(load):>9.3f} Nm   {hold(pose)}")


if __name__ == "__main__":
    main()
