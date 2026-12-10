# HD-1910 M6 parameter sources and applications

2026-09-24: This project adopts **1910 BAM M6 dynamics parameters published by LuwuDynamics**, as
Initial model for HD-1910 simulation training. Thanks to LuwuDynamics for sharing. The parameters are not owned by this project
The result of identification or measurement; what this project is currently doing is access and verification, and the actual machine test will be carried out by the maintainer.

## Citations and Permissions

| Project | Fixed source |
|---|---|
| Author/Publishing Organization | [LuwuDynamics](https://github.com/LuwuDynamics) |
| Repository | [xgoduck_rl](https://github.com/LuwuDynamics/xgoduck_rl) |
| version | `326d77a1122870bdefa2c36403937502c958e69c` |
| Parameters | [`src/mjlab_microduck/robot/xgoduck/params/1910_m6.json`](https://github.com/LuwuDynamics/xgoduck_rl/blob/326d77a1122870bdefa2c36403937502c958e69c/src/mjlab_microduck/robot/xgoduck/params/1910_m6.json) |
| Training configuration | [`xgoduck_constants.py`](https://github.com/LuwuDynamics/xgoduck_rl/blob/326d77a1122870bdefa2c36403937502c958e69c/src/mjlab_microduck/robot/xgoduck_constants.py) |
| License | [Apache-2.0](https://github.com/LuwuDynamics/xgoduck_rl/blob/326d77a1122870bdefa2c36403937502c958e69c/LICENSE) |
| Parameter original file SHA-256 | `ef2d51adfb1cc0831b9b02ca19aa9176fceecdf725148d084378d7d9a64afceb` |

Model and identification framework from [Rhoban/BAM](https://github.com/Rhoban/bam);Local training framework and
Microduck geometry from [Pollen Robotics/microduck_rl](https://github.com/pollen-robotics/microduck_rl).
Sources and permissions for the above items are reserved separately. To use this set of parameters to train your own policy, you still need to reference LuwuDynamics
The servo parameters; only new parameters obtained through independent identification in the future can be separately marked as the identification results of this project.

## How to use

Training code, parameters, models and access repairs are unified in this repository **[`software/training/`](../software/training/)**,
Clone or download this repository to get the complete project.[Instructions for use and verification records](../software/training/docs/hd1910-baseline.md)
Contains commands, test results, and causes and fixes for issues with Feetech controller target history initialization.

- Save the parameter file as it is and retain it. `model: "m6"` and `actuator: "sts3215"`;The latter option
  Freet controller implementation for BAM. The upstream writes the model number as HLS1910, and the maintainer has confirmed that it uses the same model 1910.
- Supporting training settings: P=5, voltage random range 7.4–8.0 V, voltage drop lower limit 7.0 V, delay 3–6
  Simulation step.`max_velocity=100` Used to release the target slope limit, not the true no-load speed of the servo.
- Add independent `Mjlab-Velocity-{Flat,Rough}-MicroDuck-HD1910` Training entrance, easy to communicate with
  Original XL330 baseline comparison. The current access retains the local Microduck geometry, joint order, and default pose.
- The zero position, direction and limit of each joint of the actual machine still use the calibration results of this project; do not copy the encoder of the other machine
  Zero-bit or off-the-shelf ONNX as a turnkey policy.

## Current validation boundaries

Exposing parameters allows us to start simulation access, and no longer uses a complete self-built identification bench as a prerequisite for starting simulation.
This project has not yet verified Lu Wu’s parameters with a real machine. It is also necessary to check the local gain, power supply, response delay, mass inertia,
IMU and main control communication timing; first use a small step response to compare the simulation and the real thing, and then decide whether to re-identify.

For other static and dynamic data requirements see[Pre-training data list](HD-1910-pretraining-data-checklist.md).
The currently added training baseline uses the M6 parameters from the source indicated here.

## Feetech Official HD-1910 BAM

Collected on 2026-10-14. Feetech was released on Gitee at the end of September [ftservo/ftservo-bam](https://gitee.com/ftservo/ftservo-bam), yes [Rhoban/BAM](https://github.com/Rhoban/bam) Fork of Apache-2.0:

- **Parameters**: `bam/params/feetech_hd1910_7_4V/m1.json`～`m6.json`. The last changes to the m6 file were submitted `79eff6d`(09-26), SHA-256 `81a441fb921130bcc9bcfbd9ee0c77e3c38d9ab758bc7e0559fb029c436355ba`;The repository HEAD is when collecting `4f7c0b0`(09-30);
- **Control model**: `bam/feetech/actuator.py` of `HD1910Actuator`, pure P control: duty cycle = clip(0.163 × P × angle error, ±0.97), power supply 7.4 V, no speed limit, no D;
- **Identification**: Load is hung on the swing arm, P is 4, 8, 16, 32, 64, and 4 excitation trajectories are run (`bam/feetech/all_record.py`).

**Compared with Luwu 1910 M6**(The first five lines are calculated according to the BAM formula, followed by the original values in JSON, which are not actual measurements):

| | Lu Wu 1910 M6 | Fit HD-1910 m6 |
|---|---|---|
| Control model | Borrowed from STS3215 (0.166 × fitting gain factor 1.32) | Specialized HD1910 (0.163) |
| Error per rad, duty cycle per unit P | 0.219 | 0.163 |
| When P=5, how big is the error before saturation? | 0.88 rad | 1.19 rad |
| 7.4 V stall torque | 0.91 N·m | 1.37 N·m |
| Small error static stiffness (P=5) | 1.03 N·m/rad | 1.15 N·m/rad |
| Motor resistance R | 4.91 Ω | 2.97 Ω |
| Moment of inertia `armature` | 0.00178 | 0.00183 |
| Drive side load friction `load_friction_motor` | 0.069 | 0.353 |
| External load friction `load_friction_external` | 0.158 | 0.043 |
| Command delay `command_delay` | 6.0 ms | 1.0 ms |

`command_delay` Just the value recorded during identification: the BAM version locked in this repository is not read during training, and the delay is configured by training. `delay_min_lag`／`delay_max_lag` Additional setting (3~6 simulation steps).

**Pay attention when accessing**:
1. The official JSON written is `"actuator": "hd1910"`, the key in the registry is `"HD1910"`, the case does not match, directly `load_model` Report `KeyError`. Used in Fit's repository, put `actuator` Change to `"HD1910"` It can be loaded; you can also submit an issue to Feetech;
2. The conversion coefficient is different: Feetech is 0.163 (when P=1, the 4000 count error corresponds to 100% PWM, that is, 1 / (4000 × 2π / 4096) ≈ 0.163; from the early documentation of Feetech, historical submission `3c37f36`, later deleted), Rhoban original STS3215 is 0.166. Training projects put into this repository (locked Rhoban BAM `62bd8ce`), when using the sts3215 control model to calculate, three changes need to be made:`actuator` Change to `"sts3215"`; `error_gain_ratio` Fill in 0.163 / 0.166 ≈ 0.98193;`max_velocity` Fill in 100 as Lu Wu did, and let go of the target speed limit (if you don’t write it in, the default is about 5.2 rad/s, Feetech’s model has no speed limit). When filling in 100, each physical step still jumps up to 0.5 rad, which is the same as Lu Wu’s, which is an approximation;
3. Data recording script `record.py` Write only P (HD-1910 is address 50), target speed 0 and target position; D, torque limit and acceleration are all original values in the servo. If the factory D=40, the damping of D will probably be fitted into the friction parameters (speculation, not verified). For models trained with it, you must confirm D before boarding the plane. It is best to ask Feetech;
4. Several friction parameters stop at the fitting boundary:`load_friction_external_quad` 0.0099999 (upper bound 0.01),`friction_stribeck` 0 (lower bound 0),`load_friction_motor_stribeck` Only 1.7e-6, also attached to the Nether. Sticking to the boundary is not necessarily wrong, but the values of these items should not be interpreted directly as physical quantities.

This repository training project still uses Lu Wu’s share. The plan for integrating Feetech parameters into the training project has been reviewed for one round, but has not yet been implemented; we have not yet compared the two plans on a real machine, which one is more accurate.
