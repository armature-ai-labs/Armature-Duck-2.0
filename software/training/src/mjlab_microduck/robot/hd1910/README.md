# 1910 M6 Parameter provenance

of this directory `1910_m6.json` **Using the 1910 BAM M6 parameters disclosed by LuwuDynamics**,
It is not the result of self-identification or measurement by this project. Thanks to LuwuDynamics for sharing publicly.
Even if this set of parameters is subsequently used to train the walking policy by itself, the servo model parameters should still indicate this source.

## Fixed source

- Item:[LuwuDynamics/xgoduck_rl](https://github.com/LuwuDynamics/xgoduck_rl)
- Version:`326d77a1122870bdefa2c36403937502c958e69c`
- [Original parameter file](https://github.com/LuwuDynamics/xgoduck_rl/blob/326d77a1122870bdefa2c36403937502c958e69c/src/mjlab_microduck/robot/xgoduck/params/1910_m6.json)
- [Supporting training configuration](https://github.com/LuwuDynamics/xgoduck_rl/blob/326d77a1122870bdefa2c36403937502c958e69c/src/mjlab_microduck/robot/xgoduck_constants.py)
- Original file SHA-256:`ef2d51adfb1cc0831b9b02ca19aa9176fceecdf725148d084378d7d9a64afceb`
- Date of acquisition: 2026-09-24; JSON is saved as the original file without changing the parameters.
- License: Upstream Repository **Apache-2.0**;A copy can be found in this directory `LICENSE`.

The upstream calls the servo HLS1910, JSON `actuator: "sts3215"` Used to select the
Feetech controller implementation is not to replace the parameters with the factory model of STS3215. The maintainer of the fork project has confirmed
This project uses the same model 1910; this confirmation does not mean that we have reproduced the upstream identification experiment.

## Current application

`Mjlab-Velocity-{Flat,Rough}-MicroDuck-HD1910` Use this parameter and inherit the upstream training settings:
`kp_fw=5`, `vin_range=(7.4, 8.0)`, `vin_min=7.0`, load voltage drop gain `(0.0, 0.2)`,
Command delay `3–6` simulation steps. Preserves native Microduck geometry and joint conventions.

`max_velocity=100` It is a setting used by the upstream to approximately cancel the target position slope speed limit, not a claim
The no-load speed of the servo is 100 rad/s; the model is still speed limited by power supply and back EMF.
`q_offset` It is the identification offset in the parameter file and should not be copied into the joint-by-joint zero position table of the actual machine.
JSON `command_delay` Keep the source value; mjlab's command queue delay is controlled by the above lag configuration,
The simple sum of the two cannot be declared as the total delay of the actual machine.

The original identification data, test voltage and firmware version are not provided together with the parameter records reviewed this time.
The upstream training uses P=5, and its Arduino runtime temporary gain is P=6, D=20; the two cannot be directly
Treat it as a verified real machine configuration. No servo registers will be modified this time.

## Upstream projects

- LuwuDynamics: 1910 parameters are configured with XgoDuck, Apache-2.0.
- [Pollen Robotics / microduck_rl](https://github.com/pollen-robotics/microduck_rl):
  The local training framework and task code use Apache-2.0; the Microduck 3D model and mesh are retained upstream
  CC BY-NC-SA statement (upstream README written BY-SA-NC).
- [Rhoban / BAM](https://github.com/Rhoban/bam): Actuator model and identification framework, Apache-2.0.

`1910_m6.json` is redistributed unchanged from LuwuDynamics/xgoduck_rl at the
revision above under Apache-2.0. It is not an independently identified model by
this replica project. Local integration changes are the additional HD1910 task
configuration and documentation; original attribution is retained.
