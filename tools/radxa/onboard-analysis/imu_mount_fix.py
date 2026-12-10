"""Run on PC: compute a new IMU mount quaternion from the mount tilt offsets reported by sim_home_tilt.py.
robotd convention (duck-control/src/imu.rs): mount quaternion M is [w,x,y,z] (sensor -> body); body gravity = M * g_sensor * M^-1.
Compensation prepends a small rotation: M' = C * M, where C rotates body-frame readings by pitch_offset around +Y and roll_offset around +X.
Usage: python imu_mount_fix.py <pitch_offset_deg> <roll_offset_deg> [current_M w x y z]
Example (2026-10-12 robot #1): python imu_mount_fix.py 8.54 1.78 0.5 0.5 0.5 0.5
  -> [0.454164155, 0.544101455, 0.527409117, 0.468538313]"""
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
print('New mount quat [w,x,y,z] = [%.9f, %.9f, %.9f, %.9f]' % N)
# Self-check: take a gravity vector reading pitch dp / roll dr under M; under N it should read ~0 / 0
gx = math.sin(math.radians(dp)); gyv = -math.sin(math.radians(dr)); g_old = (gx, gyv, -math.sqrt(1 - gx * gx - gyv * gyv))
g_sensor = rot((M[0], -M[1], -M[2], -M[3]), g_old)
print('Self-check: old M reads pitch %+.2f deg roll %+.2f deg -> new N reads pitch %+.2f deg roll %+.2f deg (expect ~0)' % ((dp, dr) + ang(rot(N, g_sensor))))
print('Write to ["imu_mounts"."bno08x"] -> "quat" in /etc/robot/feetech-ft5/hd1910-calibration.toml after backing it up; restart robotd while limp.')
