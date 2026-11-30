# fold_contact · Wherever the leg joint turns, it will be supported by the part

If you want to use "shrunk" as the mechanical reference point for zero position calibration (if you hold it straight with your hand in the air, it will fall if there is an error of one or two degrees), you must first know: what is supporting each joint when it is shrunk, and at what degree it stops. This script uses the official simulation model to calculate this.

**Last resort**(Debug Bench [`tools/servo-web`](../servo-web/) "Official folding (head and neck straightening)" benchmark starting from 0.14.0): the legs are placed according to the official FOLD, the knees are folded to the ankles and just attached to the thigh servo (the contact point in the second row of the table below), the hip pitch is vertical with a square ruler; the hip yaw/roll, ankles, and head and neck are straightened (0°), and the mouth is closed; 15 points are marked together, and the zero point is still the official 2048.

```bash
pip install mujoco python-fcl numpy
python fold_contact.py --mjcf <microduck_rl>/src/mjlab_microduck/robot/microduck/robot_walk.xml [--json Result.json]
```

- MuJoCo only counts forward kinematics (where each part is). Useless or not **fcl performs exact intersection on the original triangular mesh**: MuJoCo’s own collision uses the grid as a convex hull, which is “fatter” than the real thing, and the contact angle will be smaller.
- The 20 pairs of geometries interspersed when the zero position (legs are straight) are regarded as assembly relationships (the servo is installed in the bracket and the bearing is installed in the seat), and are excluded during scanning.
- The scanning step is 0.25°, which will be divided into two parts to 0.05° after the collision.

## Results (official XL330 original geometry, 2026-09-22, microduck_rl d424a0c)

The angle agreed upon by the model, the left leg is written in the table below. The knee and ankle of the right leg have the same values but opposite signs;**Hip pitch asymmetry**(The left and right shells are different), listed on both sides.

| Joint · Condition | Angle of encounter | Who can stand up to whom? |
|---|---|---|
| Knee folding direction, hip 0°, ankle 0° | **±70.7°** | Foot-to-hip roll stand |
| Knee folding direction, hip ±90° (official FOLD hip), ankle 0° | **±89.6°** | Ankle touches servo on thigh |
| The hip pitch is in the folding direction, and the knees are folded to the bottom. | Left **+126.0°**, right **−122.9°** | Ankle Touch Torso Shell |
| After the ankles, knees and hips are all bent to the bottom | only **+0.4 ～ −19.8°** Able to move | One end touches the shell and the other end touches the thigh. |
| Neck pitch toward the official FOLD direction, legs folded | **+66.6°**(Head pitch 0° is the same as 57°) | The servo on the neck touches the torso shell |

Official three postures (`scene.xml` keyframe):

| Posture | Will the parts push together? |
|---|---|
| STAND station | No |
| SIT | No |
| FOLD (hip, knee ±90°) | **Yes**: The ankle pushes into the thigh servo about 0.36° (official knee 1.57 rad = 89.95°, contact at 89.59°). The knee of FOLD is almost the contact point; when the debugging table is folded, the knee only folds 88° |

FOLD's neck/head pitch is 57° (1 rad), not a contact point: the neck needs to be turned **66.6°** I just came across the part. 57° is empty at the front and back, so I can’t tell with my eyes. Therefore, when the debugging station uses folding as the calibration benchmark, the head and neck are changed to straight (0°).

The knee target during calibration is calculated according to the official 1.57 rad, but the actual position is the contact point of 89.59°, so the zero point difference is about 0.36° (4 steps), which can be ignored.

## What does "shrinking as a calibration benchmark" mean?

1. **All the joints are supported are the feet and ankles**, not the limit of the joint itself. Therefore, where each joint stops is related to the angle of other joints: the same is "the knee is bent to the bottom", when the hip is at 0°, it stops at 70.7°, and when the hip is at 90°, it stops at 89.6°.
2. **Ankle is not locked when retracted**, there is still about 20° of space, and the ankle cannot be adjusted by holding it tightly. The hip yaw/roll and the head are inherently unrestrained.
3. If you really want to adjust your hips and knees by shrinking, you have to**Write to death**(First swing the hip to a certain degree, push the ankle to which direction, and then fold the knee). The angle is calculated using the same swing method.
4. **These are the original XL330 geometries**. The free version has modified 8 parts that match the steering wheel, and the contact angle will change: Either export the free version assembly to the zero position and export the STL of each link and run it again, or use the same swing method in SolidWorks.
5. A more stable path is**Calibration fixture**: Print a few splints stuck between the thighs, calves, and feet, and clamp the joints at a certain angle (such as straightening at zero position, vertical feet), which is easier to define than "shrinking to the bottom", and the left and right sides are consistent.

Debug Bench (`tools/servo-web`, starting from 0.13.0) You can superimpose the official posture in 3D, and list the "actual − official" difference by joint by joint, which can be used to see how much the current zero point is offset; starting from 0.15.0, you can also superimpose the "calibration fold" (official folding of the legs, straightening of the head and neck), which is how it should be posed during calibration.
