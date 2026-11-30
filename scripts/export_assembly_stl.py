#!/usr/bin/env python3
"""from Microduck of MJCF Export ”Assembled” STL.

In the upstream warehouse 47 Only the servo with number 0001: can completely receive this command and return the response message. STL They are all in the part’s own coordinate system and can be imported directly. CAD All will be piled at the origin.
Only used for upstream simulation model analysis and does not generate the latest physical objects. CAD Print of.
Default output analysis-output/cad-upstream/, Do not write to the main warehouse model download entry.
This script reads MJCF kinematics tree, press each mesh world transform Transform to the correct position,
Then export by rigid body group, and you can get the result directly in CAD / Assembly opened in slicing software.

Usage:
    python scripts/export_assembly_stl.py <upstream microduck_rl path> [Output directory]
"""
import sys, os, struct, json
import numpy as np
import mujoco

MJCF = "src/mjlab_microduck/robot/microduck/robot_allcollisions.xml"

CN = {
    'trunk_base':'01_ Torso body','yaw2roll':'02_ Left hip yaw-roll','hip_l':'03_ Left hip roll',
    'upper_leg_left':'04_ Left thigh','leg':'05_ Left calf','ankle_left':'06_ Left ankle',
    'neck':'07_ Root of neck','neck_pitch':'08_ Neck pitch','yaw_roll_motion':'09_ Head yaw-roll',
    'jaw_soft':'10_ Head assembly','bearing_roll':'11_ Right hip yaw-roll','hip_l_2':'12_ Right hip roll',
    'upper_leg_right':'13_ Right thigh','leg_2':'14_ Right calf','ankle_right':'15_ Right ankle foot',
}


def write_stl(path, tris):
    """Write binary STL.tris: (N,3,3) Vertex array, unit mm."""
    with open(path, 'wb') as f:
        f.write(b'\0' * 80)
        f.write(struct.pack('<I', len(tris)))
        for t in tris:
            n = np.cross(t[1] - t[0], t[2] - t[0])
            L = np.linalg.norm(n)
            n = n / L if L > 1e-12 else np.zeros(3)
            f.write(struct.pack('<3f', *n))
            for v in t:
                f.write(struct.pack('<3f', *v))
            f.write(b'\0\0')


def geom_tris(m, d, g):
    """Take a single geom Triangular surface of , transformed to world coordinates, unit rotation mm."""
    mid = m.geom_dataid[g]
    if mid < 0:
        return None
    va, vn = m.mesh_vertadr[mid], m.mesh_vertnum[mid]
    fa, fn = m.mesh_faceadr[mid], m.mesh_facenum[mid]
    V = m.mesh_vert[va:va + vn].reshape(-1, 3)
    F = m.mesh_face[fa:fa + fn].reshape(-1, 3)
    R = d.geom_xmat[g].reshape(3, 3)
    W = (V @ R.T) + d.geom_xpos[g]
    return W[F] * 1000.0


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    root = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else "analysis-output/cad-upstream"
    os.makedirs(out, exist_ok=True)

    path = os.path.join(root, MJCF)
    if not os.path.exists(path):
        sys.exit(f"Not found MJCF: {path}\n Please run first scripts/fetch_upstream.sh")

    m = mujoco.MjModel.from_xml_path(path)
    d = mujoco.MjData(m)
    d.qpos[:] = 0
    d.qpos[3] = 1.0          # Free joint unit quaternion —— Zero reference attitude
    mujoco.mj_forward(m, d)

    names = [mujoco.mj_id2name(m, mujoco.mjtObj.mjOBJ_BODY, i) for i in range(m.nbody)]
    allt, manifest = [], {}

    for b in range(1, m.nbody):
        tris, srcs = [], []
        for g in range(m.ngeom):
            if m.geom_bodyid[g] != b or m.geom_group[g] != 2:   # group 2 = Visual Grid
                continue
            t = geom_tris(m, d, g)
            if t is None:
                continue
            tris.append(t)
            srcs.append(mujoco.mj_id2name(m, mujoco.mjtObj.mjOBJ_MESH, m.geom_dataid[g]))
        if not tris:
            continue
        T = np.concatenate(tris, 0)
        allt.append(T)
        name = CN.get(names[b], names[b])
        write_stl(os.path.join(out, f"{name}.stl"), T)
        manifest[name] = {'body': names[b], 'source STL': srcs, 'Triangular surface': len(T)}
        print(f"  {name:22s} {len(T):7d} tris  <- {len(srcs)} Source Grid")

    A = np.concatenate(allt, 0)
    write_stl(os.path.join(out, "00_Microduck_ Complete machine assembly.stl"), A)
    bb = A.reshape(-1, 3)
    print(f"\n Complete machine {len(A)} Triangular surface")
    print(f"Dimensions (mm): {bb[:,0].ptp():.1f} x {bb[:,1].ptp():.1f} x {bb[:,2].ptp():.1f}")

    with open(os.path.join(out, "parts-reference.json"), 'w', encoding='utf-8') as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)


if __name__ == '__main__':
    main()
