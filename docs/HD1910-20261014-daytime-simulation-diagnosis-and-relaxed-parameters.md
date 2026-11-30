# 2026-10-14 Daytime · Simulation comparison to find the cause of ground rubbing, soles, new version release P / D / torque (not on the machine)

**Machine**：Same as [10-13 nights](HD1910-20261013-night-power-loss-servo-D-and-foot-drag.md). Duck is not online during the day,**This page is all computer analysis and code preparation, there is no new computer data**. The real machine data used are the segments recorded on the old card from the afternoon of 10-13 to the early morning of 10-14.
**Previous Affair**On the night of 10-13, I found that the distance between the two feet from the ground was only half of the simulated value (3~6 mm vs. 11~12 mm), and the knees on the ground could not be straightened; after D was changed to 0, the toes of the left foot pointed downward when stepping.

**One sentence conclusion**(Items 1 to 5 are findings from the simulation and have not yet been verified on real machines):
1. **The simulation must first align the conditions before it can be compared with the real machine.**. The several sets of simulations used in the morning were: motion scaling 1.0, no filtering, and a full 737g, which is different from the real machine. On the old card of the real machine, the actual action scaling of the joint model is about 0.83 (0.9 × voltage compensation), the leg filtering is 0.7, and the head filtering is 0.5; the HD-1910 model used for kissqy training is 820 g (we have not weighed this one, so estimate based on it first). After alignment (Lu Wu parameters, P4, 820 g), the knee on the ground in the simulation is −3.4° / −3.5°, which is close to the −4.5° / −2.6° of the real machine; the ground clearance is 7.4 / 7.3 mm, and the real machine is 4.8 / 5.8 mm.**From the simulation, most of the "knee cannot straighten when supporting the ground" can be explained by scaling, filtering, and weight.**; But that set of simulations is shaking (see next item) and the voltages are not aligned.
2. **After alignment, there is a high-frequency vibration in the simulation that is not found in the real machine.**: 96% tremor, cadence 4.1 Hz, while the real machine D0 only has 6%, 3.0 Hz. There are several situations in the simulation where this happens: the soles of the feet are too slippery (friction 0.3), the Feetech parameter is configured with P3, and the Feetech parameter is increased by more than 200 g on 737 g (the Luwu parameter does not tremble when it is increased to 300 g when scaling 1.0). The simulation and the real machine are not consistent at this point, and the reason has not been investigated, so the simulation can only be used to find directions and cannot directly draw conclusions.
3. **Action scaling is a ready-made adjustment**: Also with filtering, the scaling is raised from 0.83 to 1.0, the ground clearance in the simulation is raised from 11.1 / 10.4 mm to 14.0 / 13.0 mm, and the knee on the ground is raised from −1.3° / +0.1° to +3.2° / +6.1°. But the real machine can't do so much: the joint scaling is changed from 0.9 of R17 to 1.0 (the default value of V164 is 1.0), and it needs to be multiplied by voltage compensation (about 0.925 at 8.0 V). In fact, it only rises from 0.83 to about 0.925, an increase of 11%; in the simulation, it is an increase of 20%. According to linear estimation, the improvement of the real machine is only about half of the simulation (the simulation did not run the 0.925 group). It’s worth trying it on a real device while keeping an eye on the power supply.
4. **Two items have little impact**: Assuming that the 70% output upper limit is not set, the simulation results are almost the same (the Luwu parameter only cuts the peak value, and the Feetech parameter does not touch it once). It has not been verified on the real machine; the speed is not the reason for the difference. When the real machine pushes the joystick, the median is 0.21~0.25 m/s, and the simulation comparison uses 0.2.
5. **sole**: Our soles are TPU 95A, which is a bit hard; kissqy said that his 90A shoes became hard and slippery after just two days. In the simulation, if the ground is too slippery, small steps will cause tremors, but the real machine D0 does not tremble, so we cannot say that the problem lies in the soles of the shoes. Replacing your shoes with soft soles is cheap and worth a try.
6. **When standing on HOME, the left and right directions of the two feet are not coplanar.**: The difference is all due to the fact that the two hip rolls did not follow the HOME target. Every time the stance is different, the direction is "the legs are split outward", as if they are being pressed by the body weight (speculation; based on the measured joint angles plus simulated geometry). Zero position deviation cannot be seen using this method and cannot be ruled out.
7. **We have released the P / D / torque limit and head and leg filtering of the new version of kissqy (V164) locally.**: Code, testing, and review are all completed.**Not on board yet**, not public.

| | Current status |
|---|---|
| sole | TPU 95A; I am buying 85A TPU and silicone/rubber anti-slip sheet, but I haven’t replaced it yet. |
| Whole duck weight | No scale |
| New version adjustable P / D / torque | The code is completed, tested, and reviewed; it has not been installed on the new card yet. |
| Simulation script | Only local (can change servo parameters, action scaling, output upper limit, weighting, friction, head and leg filtering), not put into the repository; see §1 for the command |
| Things to do tonight | §10 |

---

## 0. List of questions

| # | Question | Conclusion | Evidence | See details |
|---|---|---|---|---|
| 1 | Why can the simulation be lifted higher and the knees straighter than the real machine? | The simulation conditions in the morning are different from the real machine; after aligning the scaling, filtering, and weight, the knee is close to the real machine | Simulation | §1, §2 |
| 2 | Why does the simulation tremble after alignment? | Not checked; real machine D0 does not vibrate | Simulation | §2 |
| 3 | Are the Luwu parameters or Feetech’s official parameters more like our servos? | When zooming to 1.0, Feetech's is more similar; after the alignment conditions, both copies are close, and Feetech's gait will be disordered after aggravation. | Simulation | §3 |
| 4 | Torque upper limit 700. Is the action cut off? | Whether the 70% upper limit is set in the simulation, the results are almost the same; it has not been verified on the real machine. | Simulation | §3 |
| 5 | Is the whole duck on the heavy side? | The simulation is 83 g lighter than the kissqy training; we did not weigh it ourselves | Simulation; not scaled | §4 |
| 6 | Is the speed too low? | It is not the reason for the gap; pushing 0.3 m/s can lift about 2 mm more | Measured speed + simulation | §5 |
| 7 | Are the soles of your feet too slippery? | If it is too slippery in the simulation, your steps will be broken and trembling, which is not comparable to the real machine D0; it is worth trying to replace the soles with soft ones. | Simulation | §6 |
| 8 | The left and right sides of the two feet are not coplanar. Is it zero position? | The part that changes each time is not the zero position, but seems to be pressed by the weight (speculation); the zero position itself cannot be seen using this method. | Measured joint angle + simulated geometry | §7 |
| 9 | New card cannot adjust P / D / torque | The local adjustable version has been written but has not been used on the computer. | Code + Testing | §8 |
| 10 | The new version of the central controller "fixing the handle connection" is useless for G50 Pro | It only recognizes the best chick Nova 2 Lite | Read the code | §9 |

---

## 1. How is the simulation done? What is the difference between it and the real machine?

- **Model**: kissqy’s walking model is the one running on the real phone `walk/policy.onnx`, unchanged at all;
- **Simulation**: Official training project 0.15.1 scene `scene_backlash.xml`(with backlash), BAM (physical model of the servo) for the servo. We modified the inference script in the training project locally and added several switches: changing the servo parameter file, limiting the upper limit of the servo output (corresponding to the torque limit in the simulation), adding weight to the torso, changing the friction between the soles of the feet and the ground, and filtering the head and legs (the same as robotd: "new target = α × model target + (1 − α) × previous shot target" for each beat); action scaling is an original parameter of the script.**This script is only local and not put into the repository.**, the command is as follows (square brackets are added as needed):

  ```
  HEADLESS=1 SIM_SECONDS=24 BAM_JSON=<Servo parameters json> MAX_PWM=0.7 \
    [EXTRA_MASS_G=83] [FRICTION=0.3] [HEAD_LOWPASS=0.5 LEGS_LOWPASS=0.7] \
    python infer_policy_kq_cmp.py --walking walk/policy.onnx --new-cmd-obs \
      --lin-vel-x 0.2 --kp-fw 4 --action-scale 0.83 \
      --scene src/mjlab_microduck/robot/microduck/scene_backlash.xml --save-csv Output.csv
  ```
- **How to compare**: Convert the simulated recording data to the same format as the real machine recording, using the same set [`tools/gait-analysis/`](../tools/gait-analysis/) Script analysis;
- **Real machine comparison**：10-14 am P4 / D0 / 681, the group that IMU has compensated ([10-13 Night §5.2](HD1910-20261013-night-power-loss-servo-D-and-foot-drag.md#52-comparison-of-several-groups-of-parameters-8-to-42-seconds-for-each-group)). Note that it only goes 12 seconds (the reporting script recommends 15+ seconds to be reliable) and the torque limit is 681, not 700.

**Conditional control**(It was not aligned in the morning and was discovered during the review in the afternoon):

| Condition | Real machine (old card P4 set) | kissqy training | Morning simulation | Make up run in the afternoon (alignment) |
|---|---|---|---|---|
| Action scaling | 0.9 × voltage compensation (7.4 / voltage, about 0.925 at 8.0 V) ≈ 0.83 | 1.0 | 1.0 | 0.83 |
| Head/Leg Filtering | 0.5 / 0.7 | No filtering | No filtering | 0.5 / 0.7 |
| Whole duck weight | No scale | 820 g (total mass of all parts in the model package) | 737 g (official 0.15.1 model) | 820 g (83 g is all added to the torso, which is different from the distribution of kissqy, see §4) |
| Servo P/D | P4 / D0 | P5 / No D in the model | P4 / No D | P4 / No D |
| Torque upper limit | 681 | No limit | 70% | 70% |
| Servo voltage | about 8.0 V | Not checked | 7.4 V | 7.4 V |
| forward speed | Neutral 0.25 m/s when pushing the joystick | Random ±0.4 | 0.2 | 0.2 |

In addition,[10-13 Night §5.2](HD1910-20261013-night-power-loss-servo-D-and-foot-drag.md#52-comparison-of-several-groups-of-parameters-8-to-42-seconds-for-each-group) The "simulation" row in the table is from another run: P5, 0.15 m/s, unlimited torque, so 11.4 / 11.8 mm. The set of P5 on this page is 0.2 m/s, 13.4 / 12.1 mm. The conditions on both sides are different, so don't compare them.

---

## 2. After the alignment conditions: the knee on the ground is close, but the simulation has more shaking

Lu Wu parameters (the one used for kissqy training), P4, output upper limit 70%, 0.2 m/s. The servo voltage is not aligned (simulation 7.4 V, real machine about 8.0 V):

| Simulation conditions | Knees on the ground left/right (+ means straight) | Ground clearance left/right | The fuselage rolls and shakes | where >4 Hz (tremor) | Cadence |
|---|---|---|---|---|---|
| Morning: Zoom 1.0, no filtering, 737 g | +3.5° / +6.5° | 12.7 / 11.9 mm | 36.5°/s | 8% | 3.14 Hz |
| Just change the scale to 0.83 | −0.6° / +1.5° | 9.6 / 8.9 mm | 33.5°/s | 6% | 3.68 Hz |
| Filter only (scale 1.0) | +3.2° / +6.1° | 14.0 / 13.0 mm | 39.0°/s | 7% | 2.80 Hz |
| Scale 0.83 + filter (= real device settings) | −1.3° / +0.1° | 11.1 / 10.4 mm | 37.4°/s | 9% | 3.31 Hz |
| Add to 820 g | **−3.4° / −3.5°** | **7.4 / 7.3 mm** | 37.2°/s | **96%** | **4.10 Hz** |
| **Real machine** P4 / D0 / 681 | **−4.5° / −2.6°** | **4.8 / 5.8 mm** | 43.7°/s | 6% | 3.01 Hz |

Pronunciation:
- **Zoom 0.83 is a big head that cannot straighten its knees when it is on the ground.**: The overall movement is 17% smaller, and the moment when the model "stretches" is also smaller. By changing just this one item, the knee dropped from +3.5° / +6.5° to −0.6° / +1.5°;
- **Filtering makes the foot lift higher.**: The cadence drops from 3.1 to 2.8 Hz, and the steps become slower and longer. Therefore, adding the two together, the height from the ground is only 1.5~1.6 mm lower than in the morning;
- **Press the 820g weight of kissqy training model again**, the knee support on the ground is −3.4° / −3.5°, which is almost the same as the −4.5° / −2.6° of the real machine; it is 7.4 / 7.3 mm off the ground, which is about 2 mm higher than the real machine. Note that we add all of these 83 g to the torso, while kissqy’s model is divided into legs and head (§4);
- **But at this time, the simulation becomes a 4.1 Hz step, and the jitter accounts for 96%**, the real machine D0 is not like this. There are several situations in the simulation that will also lead to this kind of trembling with broken steps: the soles of the feet are too slippery (§6), the fit parameters are set to P3 (§3), and the fit parameters are increased by more than 200 g (§4). I haven’t checked why the real machine is not like this. It may be related to the servo model and joint friction in the simulation. Before this was clarified, the simulated numbers could only be viewed as directions.

**Can be used**: Scaling 0.83 → 1.0 This item has a great effect in the simulation (with filtering: 11.1 / 10.4 → 14.0 / 13.0 mm off the ground, knee supported on the ground −1.3° / +0.1° → +3.2° / +6.1°). What can be done on the real machine is to change the joint scaling from 0.9 to 1.0 (the joint model defaults to 1.0 in V164 and 0.9 in R17), but it also needs to be multiplied by voltage compensation: at 8.0 V, it actually only rises from 0.83 to about 0.925, adding 11%, while in the simulation it is added 20%. According to linear estimation, the improvement of the real machine is only about half of the simulation (the simulation did not run the 0.925 group). 10-13 nights [§7.5](HD1910-20261013-night-power-loss-servo-D-and-foot-drag.md#75-next-step-only-change-one-thing-at-a-time) Number 3 was originally going to try it. The larger the zoom, the greater the current, so the power supply must be set up first (10-13 Nights §2).

---

## 3. Two sets of servo parameters: Luwu’s and Feetech’s official ones

Two parameters: Lu Wu’s public 1910 M6 (used for kissqy training), Feetech’s official HD-1910 ([Parameter source](HD-1910-M6-parameter-origins.md)). We are Feit's share**Approximately received**: The official one provides a special HD1910 control model. We used the STS3215 control model used by Lu Wu in the simulation, and converted the parameters of the official m6 (gain ratio 0.982, speed upper limit 100).

Morning (scale 1.0, no filtering, 737 g), P4, output cap 70%:

| | Knee support left / right | Ground clearance left/right | The fuselage rolls and shakes | Trembling | Cadence |
|---|---|---|---|---|---|
| Lu Wu parameters | +3.5° / +6.5° | 12.7 / 11.9 mm | 36.5°/s | 8% | 3.14 Hz |
| Feetech parameters | +0.6° / +3.3° | 10.9 / 9.9 mm | 36.8°/s | 7% | 3.35 Hz |

After PM alignment conditions (scaling 0.83, filtering):

| | Knee support left / right | Ground clearance left/right | Trembling | Cadence |
|---|---|---|---|---|
| Lu Wu parameters | −1.3° / +0.1° | 11.1 / 10.4 mm | 9% | 3.31 Hz |
| Feetech parameters | −1.0° / −1.6° | 12.3 / 10.6 mm | 10% | 3.01 Hz |
| Lu Wu parameters, 820 g | −3.4° / −3.5° | 7.4 / 7.3 mm | 96% | 4.10 Hz |
| Fit parameters, 820 g | −4.9° / −6.0° | 7.4 / 6.4 mm | 36% | 1.00 Hz (disordered gait) |

- In the morning, it looked like the parameters of the Feetech were more like the real machine; after the conditions were aligned, the two parts were almost the same, but the gait of the Feetech was messed up when it was added to 820 g.**Which of the two parameters is more like our servo? I can’t tell the difference in the simulation.**. To determine, you have to do a single-joint step response on the real machine and compare it with the two parameters each time;
- **Torque upper limit**: When P5 and 737 g, the results are almost the same if the output upper limit of 70% is not set (Lu Wu parameters: not limited to 13.4 / 12.1 mm, limited to 70% 13.5 / 12.4 mm; the two sets of data of Feetech parameters are exactly the same, indicating that the limiting is not triggered once). Under Lu Wu's parameters, the knee occasionally reaches more than 70% (last paragraph of 10-13 Nights §5.2), and only this peak value is shaved off. This only shows that simulation has little impact under this condition.**Can it be excluded on a real machine? No verification.**;
- **At P3, the simulation is not as stable as the real machine.**: Simulation P3 (zoom 1.0), Luwu parameter shake 54.7°/s, ground clearance 9.7 / 11.0 mm; Feetech parameter shake 97%, 4.27 Hz step. The real machine P3/D0 only shakes 30~36°/s and vibrates 4~8%. This is in the same category as the last item in §2.

---

## 4. Weight: The model used for simulation is 83 g lighter than kissqy training

- Official 0.15.1 simulation model, whole duck **737.2 g**, of which the trunk is 199.2 g;
- kissqy model package `deployment-contract.json` Here, the combined mass of each component is **820.0 g**(`model.total_mass_kg = 0.82`). That is, he was trained on an 820 g HD-1910 version model. Compared with the official model part by part, the extra 83 g is divided as follows: torso +14.8 g; two legs in total +40 g (each side `upper_leg` +10, `yaw2roll`(The one on the right is called `bearing_roll`)+5, `leg` +5); head and neck total +28 g (`jaw_soft` +13, `neck` +10, `yaw_roll_motion` +5);
- This is ours**Not weighed**.

Weighted torso in the morning at 737 g (scale 1.0, no filtering, P4, output capped 70%). +100 g is approximately kissqy’s training weight:

| Torso aggravation | Lu Wu: Leaving the ground left/right, supporting the knees, shaking | Flying: Leaving the ground left/right, supporting the knees, shaking |
|---|---|---|
| No addition (737 g) | 12.7 / 11.9 mm, +3.5° / +6.5°, 8% | 10.9 / 9.9 mm, +0.6° / +3.3°, 7% |
| +100 g | 11.4 / 11.1 mm, +3.2° / +4.5°, 6% | 8.9 / 8.6 mm, −0.1° / +0.9°, 9% |
| +200 g | 9.3 / 9.5 mm, +1.8° / +1.7°, 5% | 7.0 / 6.8 mm, −2.0° / −0.8°, **88%** |
| +300 g | 8.5 / 7.9 mm, +0.2° / −0.5°, 5% | 6.3 / 6.4 mm, −3.0° / −2.1°, **98%** |

- The heavier it is, the harder it is to straighten the knees when supporting the ground, and the lower the feet are raised, and the direction is the same as the real machine; if the Feetech parameter is increased by more than 200 g, it will become shakier and trembling;
- In the simulation, all the weight is added to the torso. Most of the extra weight of kissqy's model is on the legs and head (see above), and the effect is different; we don't know the weight distribution of our model;
- **Weigh it**: Kitchen scale, lift the power cord so that it does not hit the scale. Compare the measured weight with 820 g: the heavier it is, the more suspicious this is. Everyone uses HD-1910, so weighing one has reference value.

---

## 5. Speed: Not the reason for the gap

| | forward speed |
|---|---|
| When pushing the joystick on the real machine (mid/maximum) | P3/D0: 0.23/0.30; P4: 0.25/0.30; P5/D0: 0.21/0.28; 10-13 PM P5/D20: 0.13/0.30 m/s |
| The handle is pushed full | 0.3 m/s (padd’s `--max-linear` default value) |
| Model training range | Front and rear ±0.4 m/s, left and right ±0.3 m/s, steering ±1.0 rad/s |

Simulation (Luwu parameters, P4, output upper limit 70%, scaling 1.0, no filtering):

| given speed | Ground clearance left/right | Knee support left / right | Cadence |
|---|---|---|---|
| 0.2 m/s | 12.7 / 11.9 mm | +3.5° / +6.5° | 3.14 Hz |
| 0.3 m/s | 15.0 / 13.9 mm | +5.5° / +8.6° | 2.93 Hz |
| 0.4 m/s | 16.7 / 16.3 mm | +6.0° / +10.0° | 2.72 Hz |

- The median value of the real machine when pushing the joystick is 0.21~0.25 m/s, which is not lower than the 0.2 used for simulation control, so**The difference with simulation is not caused by speed**. The 10-13 afternoon group with the lowest speed (0.13) is no lower than the other groups (6.9 / 6.5 mm; that group is D20, and like the P3 / D0 and P5 / D0 groups, it was recorded before IMU compensation, with a deviation of about 2 mm);
- The greater the speed in the simulation, the larger the step, and the higher the foot is lifted: push to 0.3, which is about 2 mm more;
- When comparing several sets of parameters, push the joystick fully every time to make the speed the same. To reach 0.4, padd needs to be changed. `--max-linear`, don’t move yet.

---

## 6. Sole friction and soles

### 6.1 Simulation

When kissqy trains this model, the friction coefficient of the soles of each simulation environment is randomly selected between 0.7 and 1.3 (training configuration `foot_friction`; The foot contact priority is set higher than the ground, so the friction on this side of the foot takes effect). I have never seen a slipperier ground. In the simulation, the same model, other conditions remain unchanged (scaling 1.0, no filtering), only the friction is changed (the two feet and the ground are changed together):

| Friction coefficient | Ground clearance left/right | The fuselage rolls and shakes | where >4 Hz (tremor) | Cadence | Knee support left / right |
|---|---|---|---|---|---|
| Do not change (original value of model) | 12.7 / 11.9 mm | 36.5°/s | 8% | 3.14 Hz | +3.5° / +6.5° |
| 0.5 | 12.6 / 12.2 mm | 37.6°/s | 10% | 3.05 Hz | +3.0° / +6.4° |
| 0.3 | 7.6 / 7.1 mm | 43.7°/s | **99%** | **4.48 Hz** | −0.1° / +0.6° |
| 0.2 | Unable to walk (step frequency calculated is only 0.5 Hz, body tilted forward to 39°) | | | | |
| 0.3, the speed increases to 0.4 | 9.0 / 9.1 mm | 41.4°/s | 52% | 3.97 Hz | +3.6° / +4.8° |

- 0.5 has almost no effect; when it is reduced to 0.3, it becomes 4.5 Hz broken steps, almost all high-frequency vibration, and the foot is only lifted 7 mm;
- The real machine only has 10-13 pm. The P5 / D20 group has much more tremors (51%), which is similar in terms of "trembling"; but the step frequency of that group is 2.89 Hz, not the simulated 4.5 Hz broken steps. and **After changing D to 0, the real machine on the same desktop will no longer vibrate.**(The user confirmed that the two groups D20 and D0 were running on the same desktop, so "D was changed to 0, and the tremor dropped from 51% to 4~8%" is established). If the desktop really slides to 0.3, it should also tremble when pressing simulated D0. So the simulation**Can’t explain**According to the appearance of the real D0, "the soles of the feet are too slippery" is just a suspicion that has not been ruled out;
- The user feels that the duck moves better on the mouse pad than on the desktop. This is a feeling, not data.

### 6.2 Our soles and materials to be replaced

- 10-14 Confirm with partners: Our soles are **TPU 95A**. On the night of 10-12, the item "TPU soles need to be installed" should be changed to: TPU is also divided into soft and hard, 95A is harder;
- kissqy (said in the group): The 90A he bought became hard and started to slip after two days, so he changed it to 85A. Some people in the group also said, "It's better to just buy silicone";
- A user said in the group that our broken steps feel like friction, kissqy replied: "I haven't solved this problem yet, but it can be solved through home gain, because adding filtering will make it softer";
- The method we discussed with our partners:**85A TPU**, or **PLA base + silicone/rubber anti-slip sheet**. The one I tried in my partner’s video is a corrugated rubber anti-slip sticker, which is soft, bendable, and looks 1 to 2 mm thick;
- Our suggestions (experience, not tested):
  - Thin and flat: 1~2 mm, the same thickness for both feet, flat and full, the edges cannot be warped, the size of the feet is similar to the simulation model;
  - Bevel or round the front end of the anti-slip sheet (toe), and do not exceed the edge of the foot plate: now the foot is only raised 3 to 6 mm when stepping, and the hard edge of the toe is the easiest to hook the ground;
  - Don’t use thick sponges or EVA (too soft will sink, and the height and shaking of the machine will change); don’t use anti-slip tape with grit (too scratchy, it will scratch the floor).

### 6.3 How to measure friction (not tested yet)

- **Inclined Plate Method**: Friction coefficient = tan (the angle at which sliding begins). 35° ≈ 0.70 (the lowest value for training), 30° ≈ 0.58, 25° ≈ 0.47, 20° ≈ 0.36, 15° ≈ 0.27;
- **You cannot stand the whole duck on the inclined board to test**: With a high center of gravity and short legs, it will tip over first and then slide (rough calculation during the review, it will tip over at 11 or 2 degrees when placed with the face facing the slope, and about 25 degrees when placed on the side, no actual measurement). To make a short sample block: cut a 3×3 cm square piece from the same material, stick it to the bottom of the small box, and press 100 to 300 g on it;
- Use the surface of the board that a duck usually walks on. Lift it slowly. Stop as soon as the sample block starts to slide. Use a mobile phone level to read the angle. Measure 3 times and take the middle value;
- The user felt it was difficult to test, so he did not test it yet. Before and after changing the soles of the shoes, walk one group with the same parameters on the same table. You can also see the vibration and ground lift.

---

## 7. Stand HOME. The left and right directions of the two feet are not coplanar: the two hips roll outward and are different every time.

10-13 nights [§6](HD1910-20261013-night-power-loss-servo-D-and-foot-drag.md#6-imu-roll-zero-point-is-compensated-by-114) One problem remains: According to the servo reading, the two soles of the feet are not on the same plane in the left and right directions. New script today [`home_roll.py`](../tools/gait-analysis/home_roll.py) Break it down to each joint:

| Which segment (station HOME / stop and hold) | Roll difference between two feet (relative to HOME) | Left Hip Roll Actual − Target | Right Hip Roll Actual − Target | Which side is lower when the torso is aligned (simulated geometry) |
|---|---|---|---|---|
| 10-13 PM P5/D20 | −0.86° | +0.5° | −0.3° | Lower outside of both feet 1.9~2.0 mm |
| P5 / D0 / 850, 3 segments | −9.76°, −5.02°, −4.93° | +4.7°, +3.0°, +2.9° | −5.1°, −1.9°, −2.0° | The first section is 1.2 to 1.6 mm lower on the inside of both feet; the outer sides of the last two sections are 0.1 to 0.9 mm lower. |
| P3 / D0 / 681, 5 segments | −3.72°, −3.81°, −3.81°, **−13.08°**, −1.30° | +1.4°, +1.6°, +1.5°, +6.9°, +0.2° | −2.3°, −2.2°, −2.3°, −6.0°, −1.1° | Most of the outer sides are lower by 0.6~2.1 mm; the inner sides of the two feet at −13° are lower by 2.2~2.9 mm |
| 10-14 am, segment 5 | −0.60°, −2.60°, −1.65°, −2.54°, −1.56° | +0.3°, +2.2°, +1.0°, +0.3°, +1.3° | −0.3°, −0.3°, −0.6°, −2.2°, −0.3° | Lower outside of both feet 0.6~2.1 mm |

These segments are all "Keep HOME" frames. Some are just standing up, and some are stopping after walking (the gyro is still shaking at −13° in the P3 segment). 10-13 Night §6 The "6 times 0.4°~2.6°" use another set of samples and another algorithm (calculate the body roll by stepping on the left foot and right foot respectively), so the range does not match.

**certain**:
- Differential roll between feet**All from left and right hip roll**: The hip yaw is up to 0.4°, and other joints do not affect the left and right directions;
- Both hip rolls failed to follow the HOME target every time, deviation direction**Left +, right − every time**, the size is different each time (0.2°~6.9°).

**The zero bit cannot be seen**：The script compares "server reading − HOME target", and the reading and target use the same zero point. Therefore, how far the zero position is offset cannot be seen with this method; the guess in §6 on the night of 10-13 that "the hip roll zero position difference is 1~2°" has neither been confirmed nor ruled out. All I can say is: the part that is different every time is not zero.

**Why is it leaning in this direction?**(Conjecture, based on geometry): In the simulation model, the hip roll axis is 17.5 mm away from the body midline, and the center of the sole of the foot is 40.7 mm away from the midline. The force of the foot supporting the foot on the ground falls about 23 mm outside the axis. The generated moment is just right to rotate the left hip to + and the right hip to −, that is, the legs are split outward, as if they are being pressed by the body weight. The relationship between the degree of bias and P cannot be seen in the data (the segments of P5 / D0 are much more biased than most of the segments of P3). When the policy in the simulation is standing, the hip roll also has following errors in the same direction (left +1.6°, right −1.8°). Most of the real machines have the same magnitude of 0.2° to 2.3°; only the first segment of P5/D0 and the −13° segment of P3 significantly exceed it.

**Which side touches the ground?**: When the simulation model is in the HOME posture and the torso is straightened, the two soles of the feet are originally**Approximately 2.3 mm lower on outer edge**(The feet are 44 mm wide, about 3° each, and the difference between the soles of the two feet is 5.97°, which is the number in the self-test line at the beginning of the script). When the leg is split outward, the outside edge is raised. When the leg is split to about +2.9° / −2.9°, the foot is flat. When the leg is split more, the inside edge is lowered. The simulated foot is a simplified collision box. The real duck's foot is not exactly the same with the sole.**Which side is really raised depends on the actual object.**: When standing on HOME, look at the soles of the two feet from the front and against the table. Which side, the inner side or the outer side, is transparent?

**Correction**: In the morning of 10-14, we said orally that "the soles of the feet are on the inside side and the outside side is raised." 12 of the 14 paragraphs are exactly the opposite (only the top 2 paragraphs are on the inside side). This section shall prevail. That sentence was deduced based on intuition, without any calculation; the temporary script I wrote later used the "four lowest corners" as the soles of the feet. `home_roll.py` Change to find the bottom surface according to the thinnest direction of the collision box.

---

## 8. New version (V164) releases P / D / torque limit and head and leg filtering (local, not on the machine)

### 8.1 Why do it?

Let’s talk about the names first: kissqy calls both 1.0.146 and 1.0.164 R17. The "R17" mentioned in this repository refers to the set on the old card (Central Control 1.0.146, R17 on the board); "V164" refers to the new set (Central Control 1.0.164, Control.40 on the board).

- Discovered on the night of 10-13: The new version of kissqy (V164, running on a new card) only writes P (5 in the model contract) when turning on the force, leaving D and torque limit at the factory settings of the servo: D=40, 1000 ([10-13 Night §4.2](HD1910-20261013-night-power-loss-servo-D-and-foot-drag.md#42-servo-p--d--torque-limit-r17-can-be-set-v164-cannot)). D has a great influence on tremor when walking (same page §5);
- In the "Advanced Parameters" page of the central control (1.0.164) supporting V164,**There are no P/D/Torque boxes at all.**, there is only one joint zoom slider; the head and leg filter is only displayed and cannot be changed. The one with these three frames is the old central control (1.0.146) matched with R17;
- The "parameter file → write when applying force → restore when de-energizing" code in his R17 is still there in V164, but it is just not connected (he intentionally removed it in v1.0.154 and did not write the reason);
- If the user wants to use the new version of kissqy (it is continuing to maintain it, and new models will be released for the new version in the future), just release these things on the new version.
- **Supplementary (10-14 nights)**：kissqy released V167/control.43 (central control 1.0.167) on 10-14. The description is to "fix the duck body jitter": every time HOME is applied, write D in the 15 servo RAMs as 0, write the torque limit as 1000, and still use P in the model. 5; these two values are fixed and cannot be adjusted in the central control; when unloading, only P is restored, and D remains at 0 until the servo is powered off. So he has solved the D item; the remaining uses of the adjustable version are P, torque limit, and adjustable head and leg filters (such as the P3/700 we use). The adjustable version is still made on V164, and has not been combined with V167 (both sides have changed the same section of Shangli code, so they must be combined carefully).

### 8.2 What did

- **robotd on the board**: Take back the parameter file of R17. The file is `/etc/robot/feetech-ft5/servo-test-parameters.json`, robotd **Before opening the servo serial port**Read first; the file is damaged, robotd stops at "waiting for the bus" and reports an error, without touching the servo;
- **Installation package script**: `service.sh` Add three commands:`servo-parameters P D Torque limit`, `servo-parameters-clear`, `joint-filters Model identification Head filter Leg filter`. The order is: verification → unloading, and**Confirm that the original value has been written back** → Stop robotd → Write file → Restart → Read back for verification. If writing fails or cannot be stopped, robotd will be started again. Only saved in calibration mode. The step of confirming the unloading force is only done when robotd is in the control phase of motion mode; if robotd does not respond, is waiting for the bus, or is in calibration mode, it will stop directly;
- **Central control on the computer (1.0.164)**: Add two sections to the "Advanced Parameters" page, "Servo Parameters" (P, D, torque limit, "Application" and "Restore Default") and "Joint Model Filtering" (head, legs). The zoom follows kissqy’s original slider. Filtering only changes in the current joint model package `deployment-execution.json` For the head and legs of the head, save the original as the first change. `.orig`;
- **Range is tighter than register allows**:P 1～32, D 0～64, torque limit 200～1000, all must be integers; filtering 0.10～1.00, two decimal places;
- **Insurance**: If P is greater than 10, you need to confirm twice (P10 has brought down the adjustable power supply before); if the torque limit is lower than 500, it will prompt that it may not stand; when the central control is connected to our board, "Install/upgrade firmware" (§8.4) is blocked;
- **When no parameters are set, the behavior is exactly the same as the V164 original version.**.

### 8.3 How do the servo parameters take effect: write to RAM, not to EEPROM

- **Set once and it will always be valid.**: The parameters are stored in a file on the board and will remain even after power outage and restart, so there is no need to reset them every time;
- Each time HOME is applied: robotd first reads the current torque limits, P, and D (registers 48 to 51) of the 15 servos and writes them down, and then writes the values in the file into the servos. **RAM**, read back and check, if not correct then use the force;
- Each time you unload force: write back the original value you wrote down, read it back and check;
- How to confirm the validity:`robot.busStatus` → `native.hd1910.servo_parameters` is the value loaded by robotd,`temporary_gains_applied: true` Indicates that it has been written in and read back for verification.`registers_before_arm` It is the original value read before applying force. Normally it should be the factory D40/1000, not the value set in;
- **Why not write EEPROM**: After the servo is powered off, the RAM will be reloaded from the EEPROM (HD-1910 is shipped from the factory with P32/D40/I0, torque limit 1000). Kissqy's R17 and V164 also do this. V164 writes P=5 to RAM every time. In this way, the EEPROM will not be erased repeatedly. If there is any problem, the servo will return to the factory value once the power is cut off.

### 8.4 Two things to note

1. **robotd has been restarted when applying force, and the test parameters will remain in the servo.**. The original value is only recorded in robotd's memory and is lost as soon as the process is restarted. The process is different for V164 (including our adjustable version) and R17, but the result is the same:
   - **V164 / Adjustable version**:robotd will unload all 15 servos as soon as it starts.**The duck will collapse on the spot**(Hold well). The next time you go to HOME, it will record the test value remaining in the servo as the "original value". When unloading, the test value will still be written back;
   - **R17**: No force is released when starting. The new robotd sees that the servo has been working hard, and only checks if the value is inconsistent with the file: if it is consistent, it will continue to be used, and will not remember another copy of the original value; if it is inconsistent, it will reject HOME (with the same[Trampling on pit records](../TROUBLESHOOTING.md#policy-training-and-real-machine-migration)"If you use another program and then switch to kissqy, HOME will be rejected" is the same thing). There is no original value to write back when the force is removed later;
   - Continue to use adjustable parameters, no impact: HOME is still written according to the file every time;
   - After clicking "Restore Default" and returning to the original behavior (only writing P, leaving D and torque untouched), D and torque will stop at the just tested values, not the factory D40/1000. At this time**Cut off power to the servo once**(or press the right button of the controller to "restart the servo"), RAM is reloaded from EEPROM;
   - This situation cannot be encountered when changing parameters normally from the central control: the script will first confirm that the force is unloaded and the original value has been written back before stopping robotd. What you will encounter is robotd crash, manual `systemctl restart`, try to install programs and other accidents.
2. **After installing the robotd you modified, don’t click “Install/Upgrade Firmware” in the central control**. It will install back the robotd that comes with the kissqy installation package, and our I²C IMU patch will be flushed out along with the adjustable version; its installation script will also delete the parameter file (intentionally, to clear the old version of manual parameters). The only thing that blocks this button is our local central controller, and only the adjustable version of the board. No one can block it when connecting to it with the original kissqy central controller, or using an old central controller with an old card (R17 plus our I²C IMU patch). If you really want to go back to the original version, use kissqy’s original central control to install it. After installing the servo, cut off the power.

### 8.5 testing and review (not yet on the machine)

- Rust: `duck-control` All 189 items passed, including 3 new items (including 15 items written and then recovered, an error in half of writing can still be recovered);`robotd` The test results are exactly the same as those of the unmodified V164 (the original version has 20 items, which is due to our computer environment);
- Python: The original 48 test files of the installation package have the same results as the original version; all 15 new items passed; 1 set of interface tests passed;
- Please review the plan and code independently (open another AI session for read-only review) and go through one round of review. After review, one point must be repaired (after the parameter file is damaged, the "Restore Default" in the central control is grayed out and cannot be clicked), and several suggestions have been changed;
- I have taken a screenshot of the interface using simulated data and the display is normal.

### 8.6 Lab plan and withdrawal

- When the new card is turned on, the duck is lying on its back and does not make any effort → **Read only**Check the calibration (it is known that the IMU quaternion of the new card is still the value of 10-12, excluding the 10-14 supplementary roll of 1.14°), show the difference to the user, and then change it after agreeing → Install the adjustable version (the original file is backed up into `*.bak-20261014-tunable`) → Start without setting parameters first, and confirm that they are the same as the original version → Set P3 / D0 / 700, HOME and then read the register to confirm that it has been written in, and confirm that it has been restored after unloading → Walk and report;
- Withdraw: Restore the backup, or directly replace the old card (R17, P/D/Torque can be set originally);
- Code is only branched locally `hd1910-v164-tunable` Up,**Not public or PR for kissqy**: His central control is a personal non-commercial license. I only remember the methods and pitfalls here.

---

## 9. What the kissqy group said (as of 10-14 am; what he said, he did not verify each item)

- The new version of Central Control moved the data analysis to the computer, and Zero only forwarded the original bytes; the web page handle was changed to SSH constant connection, and he said that no conflicts or timeouts were found;
- **"Repair the controller connection" only recognizes the best chick Nova 2 Lite**: We have seen this code (`console/gamepad_repair.py`). It is specially written for GameSir Nova 2 Lite: the controller name is written in the code, and gamesir-xboxd is used to convert it into a virtual Xbox controller. When encountering other controllers, it is directly rejected and the pairing of G50 Pro will not be deleted, so it is useless for G50 Pro. See the reason why G50 Pro cannot connect to the new card [10-13 Night §1.2](HD1910-20261013-night-power-loss-servo-D-and-foot-drag.md#12-g50-pro-was-disconnected-from-pairing-again)(No Bonding), still manually pair according to the process there;
- Sole: §6.2;
- The servo of the mouth is hot: He said "the mouth is -5", so the bite force is always applied (in our calibration table, the mouth is -5° closed and +30° open); and it is closest to the main board and is roasted by the heat of the main board; the continuous bite is only 40 degrees, so it is not that the servo is broken. During our actual measurement on 10-12 nights, the temperature of the mouth servo was 60~70°C ([10-12 Night §8](HD1910-20261012-night-IMU-calibration-and-first-steps.md#8-not-yet-resolved)), higher than he said;
- IMU: Be sure to HOME before calibrating the IMU, just like we do ([Trampling on pit records](../TROUBLESHOOTING.md#policy-training-and-real-machine-migration)"IMU is tilted 8.5°");
- He is training a new model, which has not been released yet;
- His repository 10-14 has only one document commit (`7a52d29`, added his IMU hand-made video link), the release package has not changed: central control R17 V164 (1.0.164), board end control.40, training central control R1.5.27.

In addition, we discussed with our partners to use screws to fix the IMU: after falling or touching the wire, the IMU reading drifted by more than 3° ([Trampling on pit records](../TROUBLESHOOTING.md#policy-training-and-real-machine-migration)"IMU readings will drift"). After fixing it, you need to recalibrate the zero point.

---

## 10. Night test order / next step (only change one thing at a time)

1. Replace with new card and install adjustable version (§8.6). Note that the default joint scaling of the new card V164 is 1.0, and the old card R17 is 0.9. This should be noted when comparing the data of the old card;
2. When standing at HOME, look at the soles of the two feet from the front, which side is transparent (§7);
3. Weighing a whole duck (§4);
4. P3 / D0 / 700, push the joystick to full, walk on the same desktop for 20 seconds; try D5, D10 again ([10-13 Night §7.5](HD1910-20261013-night-power-loss-servo-D-and-foot-drag.md#75-next-step-only-change-one-thing-at-a-time));
5. After the power supply is stable, jointly scale 0.9 and 1.0 in one group each (§2);
6. 85A / The anti-slip sheet has arrived, the same parameters, the same tabletop, walk one set before and after changing the soles, and compare the vibration and ground lift (§6);
7. During self-training: Which servo parameters should be used (single-joint step response first), foot lift target 25~30 mm, use the measured weight of the whole duck, the random range of sole friction should cover our soles, and bring the scaling and filtering used by real machines during training.
