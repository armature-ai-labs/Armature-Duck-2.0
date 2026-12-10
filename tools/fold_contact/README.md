# fold_contact - Leg Joint Mechanical Contact Angles

If you want to use the folded pose as a mechanical reference point for zero-position calibration (holding the robot suspended by hand in a straight pose introduces one or two degrees of error, which is enough to make it fall), you first need to know what stops each joint when folded and at what angle it stops. This script computes those angles using the official simulation model.

**Final approach** (the "Official Fold (Head/Neck Centered)" reference in [`tools/servo-web`](../servo-web/) since 0.14.0): fold the legs per the official FOLD pose, flex the knee until the ankle just touches the thigh servo (contact point in row 2 below), and align hip pitch perpendicularly with a try square; center hip yaw/roll, ankle, neck, and head (0 deg), and close the mouth; calibrate all 15 servos together, keeping the official zero point at 2048.

```bash
pip install mujoco python-fcl numpy
python fold_contact.py --mjcf <microduck_rl>/src/mjlab_microduck/robot/microduck/robot_walk.xml [--json result.json]
```

- MuJoCo only computes forward kinematics (where each part is). Contact detection uses **fcl for exact triangle-mesh intersection**: MuJoCo's built-in collision treats meshes as convex hulls, which are "fatter" than the physical parts and underestimate contact angles.
- The 20 geom pairs that already interpenetrate at zero position (legs straight) are treated as assembly fits (servos seated in brackets, bearings in housings) and excluded from the sweep.
- Sweep step size is 0.25 deg, refined by binary search to 0.05 deg upon contact.

## Results (Official Original XL330 Geometry, 2026-09-22, microduck_rl d424a0c)

Angles follow the model convention; the table lists the left leg. Right-leg knee and ankle have the same magnitude with opposite sign; **hip pitch is asymmetric** (left and right shells differ), so both sides are listed.

| Joint & Condition | Contact Angle | Contacting Parts |
|---|---|---|
| Knee toward fold, hip 0 deg, ankle 0 deg | **+/-70.7 deg** | Foot sole contacts hip roll bracket |
| Knee toward fold, hip +/-90 deg (official FOLD hip), ankle 0 deg | **+/-89.6 deg** | Ankle contacts thigh servo |
| Hip pitch toward fold, knee fully folded | Left **+126.0 deg**, Right **-122.9 deg** | Ankle contacts torso shell |
| Ankle, after both knee and hip are fully folded | Only **+0.4 to -19.8 deg** free travel | Torso shell on one side, thigh on the other |
| Neck pitch toward official FOLD, legs folded | **+66.6 deg** (same for head pitch 0 deg and 57 deg) | Neck servo contacts torso shell |

The three official poses (`scene.xml` keyframes):

| Pose | Do parts interfere? |
|---|---|
| STAND | No |
| SIT | No |
| FOLD (hip & knee +/-90 deg) | **Yes**: ankle penetrates thigh servo by ~0.36 deg (official knee 1.57 rad = 89.95 deg, contact at 89.59 deg). FOLD knee is practically the contact point; the web console uses 88 deg for knee when commanding fold. |

In FOLD, neck/head pitch is 57 deg (1 rad), which is not a contact point: the neck has to rotate to **66.6 deg** before hitting a part, leaving free space on both sides of 57 deg that cannot be eyeballed accurately. Therefore, when using the folded pose as a calibration reference in the web console, head and neck are centered (0 deg) instead.

During calibration, the knee target is computed from the official 1.57 rad while physically resting at the 89.59 deg contact point, leaving a zero-point offset of ~0.36 deg (4 steps), which is negligible.

## Implications for Using the Folded Pose as a Calibration Reference

1. **Every joint stop comes from the foot and ankle**, not the joint's own travel limit. Thus, where each joint stops depends on the angles of other joints: the same "knee folded to stop" lands at 70.7 deg when hip is 0 deg, vs. 89.6 deg when hip is 90 deg.
2. **The ankle is unconstrained when folded**, with ~20 deg of free play remaining, so it cannot be calibrated from the fold. Hip yaw/roll and head are inherently unconstrained as well.
3. To calibrate hip and knee from the folded pose, you must **fix the exact sequence** (set hip to a defined angle first, push ankle to one side, then fold knee) and use target angles computed under that same pose.
4. **These values are for the original XL330 geometry.** The Feetech variant modified 8 parts interfacing with servo horns, which changes the contact angles: either export STLs per link at zero pose from the Feetech assembly and rerun this script, or measure directly in SolidWorks using the same folding procedure.
5. A more reliable approach is a **calibration jig**: 3D-print spacers that clip between thigh, shin, and foot to lock joints at deterministic angles (e.g., straight at zero position, foot sole perpendicular), which is much easier to define than "fold until hard stop" and stays symmetric left-to-right.

Starting in `tools/servo-web` 0.13.0, you can overlay official poses in 3D and list per-joint "actual - official" deltas to inspect current zero-point drift; since 0.15.0, it can also overlay "Calibration Fold" (official leg fold, head/neck centered) directly showing the target pose for calibration.
