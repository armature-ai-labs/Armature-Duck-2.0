"""Run on computer: press sim_home_tilt.py calculated‘IMU Installation deviation”, giving the new installation quaternion.
robotd Agreement(duck-control/src/imu.rs): Install quaternion M Yes [w,x,y,z], Indicates sensor→fuselage; fuselage gravity = M·g Sensors·M⁻¹.
Compensation is to multiply a small rotation in front: M' = C ⊗ M, C Wrap the fuselage system +Y Turn ”forward deviation”, around +X Turn to ”right deviation”’.
Usage: python imu_mount_fix.py <Forward deviation°> <Right deviation°> [current M of w x y z]
Example(2026-10-12 First station): python imu_mount_fix.py 8.54 1.78 0.5 0.5 0.5 0.5
  → [0.454164155, 0.544101455, 0.527409117, 0.468538313]"""
import math, sys
def qmul(a, b):
    aw, ax, ay, az = a; bw, bx, by, bz = b
    return (aw*bw - ax*bx - ay*by - az*bz, aw*bx + ax*bw + ay*bz - az*by, aw*by - ax*bz + ay*bw + az*bx, aw*bz + ax*by - ay*bx + az*bw)
def rot(q, v):
    w, x, y, z = q; r = qmul(qmul(q, (0.0,) + tuple(v)), (w, -x, -y, -z)); return r[1:]
def ang(g):
    n = math.sqrt(sum(c * c for c in g)); return math.degrees(math.asin(g[0] / n)), math.degrees(math.asin(-g[1] / n))
dp, dr = float(sys.argv[1]), float(sys.argv[2])
M = tuple(float(x) for x in sys.argv[3:7]) if len(sys.argv) >= 7 else (0.5, 0.5, 0.5, 0.5)
C = qmul((math.cos(math.radians(dp) / 2), 0, math.sin(math.radians(dp) / 2), 0), (math.cos(math.radians(dr) / 2), math.sin(math.radians(dr) / 2), 0, 0))
N = qmul(C, M); n = math.sqrt(sum(c * c for c in N)); N = tuple(c / n for c in N)
print('Newly installed quaternion [w,x,y,z] = [%.9f, %.9f, %.9f, %.9f]' % N)
# Self-test: Take an ”old parameter and read forward dp, Right leaning dr’The gravity of , should be read after changing the new parameters. 0 / 0
gx = math.sin(math.radians(dp)); gyv = -math.sin(math.radians(dr)); g_old = (gx, gyv, -math.sqrt(1 - gx * gx - gyv * gyv))
g_sensor = rot((M[0], -M[1], -M[2], -M[3]), g_old)
print('Self-test: old parameter reading Lean forward %+.2f° Right leaning %+.2f° → New parameter reading Lean forward %+.2f° Right leaning %+.2f°(Should be close to 0)' % ((dp, dr) + ang(rot(N, g_sensor))))
print('Write in /etc/robot/feetech-ft5/hd1910-calibration.toml of ["imu_mounts"."bno08x"] → "quat", Backup first; robotd To take effect, it must be restarted in the unloading state..')
