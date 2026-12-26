# Parts and assembly

Every part of the Feetech HD-1910 build, and how it goes together.

> **Whose work this is.** The robot is [Microduck](https://pollen-robotics.com/microduck/) by Pollen Robotics. The CAD, the original 24-page manual and the videos are by **机械行者Robo** (Mechanical Walker Robo) in [microduck-replica-cad](https://github.com/fanhao375/microduck-replica-cad), for fanhao375's [microduck-replica](https://github.com/fanhao375/microduck-replica). This page is an English rewrite of that manual, checked against the CAD, with the steps it leaves out filled in. CC BY-NC-SA 4.0: learn from it, keep the credit, don't sell it. Not an official Pollen Robotics guide.

<img src="images/microduck-assembled.png" alt="The assembled Feetech Microduck replica, drawn from the CAD" width="380">

<sub>Drawn from 机械行者Robo's CAD, simplified. CC BY-NC-SA 4.0. For exploded views see [assembly-drawings](../assembly-drawings/) (the original servo version, so small shapes differ).</sub>

**We wrote this from the manual, the CAD and the wiring diagram. We have not built a duck by following this page alone.** Steps marked **Not in the manual** come from the CAD and the wiring diagram, so test the fit before you tighten anything.

## Before you buy

- **Choose your servo first.** Everything here fits the Feetech **HD-1910**. Parts for the Dynamixel XL330 version don't fit, because the horns are different.
- **Buy the metal set.** Seven plates carry the load. The shopping list calls them printed parts, but the author recommends aluminum and leaves them out of the December 2026 print project.
- **The battery is an NP-F550**, even though the CAD file is named NP-F970. An NP-F970 is about three times as thick and doesn't fit.

## Parts

Sizes are the overall size in mm, from the CAD.

### Printed parts

Print them from the author's [Bambu Studio project](https://github.com/fanhao375/microduck-replica-cad#打印), which has all five plates laid out.

| Part | Qty | Material | Size | Where |
|---|---:|---|---|---|
| Contact board clip | 1 | PETG | 54.05 × 3.8 × 6.65 | Trunk |
| Trunk shell, left | 1 | PLA | 33.71 × 80.89 × 41.69 | Trunk |
| Battery holder | 1 | PETG | 54.5 × 17 × 83.49 | Trunk |
| Trunk shell, right (switch slot) | 1 | PLA | 31.76 × 80.9 × 41.69 | Trunk |
| Hip yaw bracket | 2 | PETG | 23 × 25.8 × 20.5 | Legs |
| Hip arm | 2 | PETG | 32.45 × 34.5 × 19 | Legs |
| Thigh cover, left | 1 | PLA | 28.4 × 60.74 × 49.11 | Legs |
| Shin | 2 | PETG | 7.95 × 20 × 58 | Legs |
| Ankle, left | 1 | PLA | 36.52 × 39.5 × 25.49 | Feet |
| Foot, left | 1 | PLA | 40.09 × 54 × 16.91 | Feet |
| Soft sole, left | 1 | TPU 95A | 41.1 × 54 × 12.91 | Feet |
| Neck pitch bracket | 1 | PETG | 18 × 35 × 27.7 | Neck |
| Head yaw and roll bracket | 1 | PETG | 34 × 35.9 × 22.47 | Head |
| Head shell, bottom | 1 | PLA | 91.76 × 116.75 × 20.14 | Head |
| Face plate | 1 | PETG | 87.65 × 12.5 × 44.63 | Head |
| Soft jaw pad | 1 | TPU 95A | 87.67 × 32.23 × 8.44 | Head |
| Jaw | 1 | PLA | 91.42 × 68.71 × 29.45 | Head |
| Head servo frame | 1 | PETG | 73.5 × 54.2 × 18.8 | Head |
| Eye ring | 1 | PLA | 30 × 9.5 × 30 | Head |
| Soft upper lip | 1 | TPU 95A | 87.82 × 32.56 × 3.28 | Head |
| Head shell, top | 1 | PLA | 91.76 × 122.69 × 46.34 | Head |
| Thigh cover, right | 1 | PLA | 28 × 47.66 × 61 | Legs |
| Ankle, right | 1 | PLA | 36.52 × 39.5 × 25.49 | Feet |
| Foot, right | 1 | PLA | 40.09 × 54 × 16.91 | Feet |
| Soft sole, right | 1 | TPU 95A | 41.1 × 54 × 12.91 | Feet |

28 pieces. Roughly 68 g PETG, 165 g PLA and 37 g TPU, without supports. The print project uses PLA for the soft jaw pad and upper lip; TPU is what the shopping list suggests.

**Optional roller skates:** 2 printed brackets, 4 TPU tires and 4 bearings of 6 × 12 × 3 mm.

### Metal plates

| Part | Qty | Size | Where |
|---|---:|---|---|
| Trunk base plate | 1 | 57.03 × 36.06 × 3.58 | Trunk |
| Hip roll plate | 2 | 23 × 40 × 3 | Legs |
| Thigh plate | 2 | 58.46 × 45.19 × 1 | Legs |
| Neck plate | 2 | 14 × 20 × 3 | Neck |

### Servos

15 × Feetech **HD-1910M** (HD-1910-C001). Set each ID **before** you build.

| | Hip yaw | Hip roll | Hip pitch | Knee | Ankle |
|---|---|---|---|---|---|
| Right leg | 10 | 11 | 12 | 13 | 14 |
| Left leg | 20 | 21 | 22 | 23 | 24 |

| | Neck pitch | Head pitch | Head yaw | Head roll | Jaw |
|---|---|---|---|---|---|
| Head | 30 | 31 | 32 | 33 | 34 |

The IMU board is ID **200** on the same bus.

### Boards, sensors and other bought parts

| Part | Qty | What to buy | Where |
|---|---:|---|---|
| Bus IMU board | 1 | imu_to_dxl 1V0A bus IMU board (LSM6DSV16X, bus ID 200) | Trunk |
| Battery contact board | 1 | POGO_PIN 1V0A battery contact (banana) board | Trunk |
| Servo bus hub board | 1 | wire_hub 1V0A servo bus hub board | Trunk |
| M2 standoff | 1 | M2 brass standoff, about 10 mm | Trunk |
| NP-F550 battery | 1 | NP-F550 battery, 2S 7.4 V, 70.8 × 38.6 × 20.6 mm | Trunk |
| RPI Robot HAT | 1 | Pollen Robotics RPI Robot HAT (ASE01187-D1) | Head |
| Camera and wide lens | 1 | IMX219 camera module, 160 degree lens | Head |
| Radxa ZERO 3W | 1 | Radxa ZERO 3W with header, 2 GB (1 GB also works) | Head |
| ToF distance sensor | 1 | VL53L5CX or VL53L5X-V2 time-of-flight module, 3.3 V, with cover | Head |
| Speaker | 1 | Small speaker, 8 Ω, 2 W, about 35 × 25 × 7 mm | Head |
| Cooling fan | 1 | 5 V DC fan, about 25 × 25 × 5 mm (optional, not on the original parts list) | Head |
| Power switch | 1 | SS12D11 slide switch, G5 lever. It only carries the signal | Trunk |
| Power switch board | 1 | MOSFET slide switch board with reverse voltage protection, 4.5 to 40 V, **6 A continuous or more**, up to 26 × 21 × 5 mm. For example [Pololu 2815](https://www.pololu.com/product/2815) | Trunk |
| Fuse | 1, plus spares | **5 A** mini blade fuse, 32 V DC, with two crimp sockets. A fuse holder doesn't fit | Trunk |

### Bearings

| Size | Qty | Where |
|---|---:|---|
| 16 × 22 × 4 mm | 11 | 2 on each of hip yaw, hip roll, hip pitch and knee; 1 on head yaw, 2 on head roll |
| 10 × 15 × 3 mm | 3 | 1 in each ankle, 1 in the jaw |

### Screws

The counts are the manual's own. It gives none for the neck joints, trunk shells, thigh covers or top head shell, so buy a bag of each size.

| Screw | Count in the manual | Used for |
|---|---:|---|
| M2 × 8 self-tapping | 38 | Servos to plates and brackets |
| M2 × 5 machine, threadlocker | 32 | Into the metal servo horns. **The shopping list leaves these out.** |
| M2 × 6 self-tapping | 6 | Hip roll plates, feet |
| M2 × 5 self-tapping | 16 | IMU board, ankles, head bracket |
| M2 × 6 | 4 | Jaw |

The shopping list also has M2.5 × 6 and M2.5 × 8 self-tapping screws. The manual never says where they go.

### Also needed

- **Metal front servo horns** ×9: Optional, for HD-1910 servos
- **Threadlocker, medium strength**: Such as Loctite 243. Not on the parts list
- **microSD card**: 32 or 64 GB, A1 or A2
- **Camera ribbon for a Pi Zero size socket**: As short as will reach
- **3-wire servo cables, AMP 2.0 mm**: To link the chains. Measure before you order
- **3-wire 1.2 mm ACH cable**: Hub to IMU, if your boards use that socket
- **Silicone wire, 18 AWG, red and black**: Battery contacts, fuse, power board and hub
- **Thin wire, 26 to 28 AWG**: For the 3 slide switch wires
- **Heat-shrink tubing and polyimide tape**: For every bare joint and around the power board
- **Feetech URT-2 board**: To set servo IDs
- **AMP 2.0 to 5264 cable, same direction**: Connects a servo to the URT-2
- **NP-F battery charger**: Not on the parts list
- **Bluetooth gamepad**: The list has a GameSir
- **Anti-slip rubber sheet**: Black, 10 × 27 cm, for under the soles

**Tools:** Small Phillips and hex screwdrivers, tweezers, soldering iron, multimeter, wire crimper, computer with a USB port.

Prices and shop links are in the [shopping list](../BOM/README.md) (Taobao, October 2026; the hub, servos and boards have a [newer link upstream](https://github.com/fanhao375/microduck-replica/blob/master/BOM/README.md)). The author's total is about ¥2,970.

## Before you start

- **Keep the battery out unless a step says to put it in.** Lithium packs can start a fire if they are shorted.
- **Buy a good battery and charge it with care.** Choose an NP-F550 from a known brand that states built-in short-circuit protection. Charge it out of the duck, on a surface that won't burn, and stay with it. Never use a swollen, dented or wet pack.
- **Keep fingers clear, and children too.** The joints can pinch hard, above all at the knees, hips and jaw, and they can move without warning. This is not a toy for young children.
- **Center the servos before you screw anything on.** If you don't, a leg can swing the wrong way the first time it gets power.
- **Keep left and right apart.** Hips, thighs, shins, ankles and feet are mirrored. Label them.
- Tighten screws in a cross pattern, a little at a time. Self-tapping screws strip plastic easily.
- Put threadlocker only on the M2 × 5 machine screws in metal horns. It cracks some plastics.
- After each joint, turn it by hand. It should move freely, with no rubbing.

## Assembly

### Prepare the servos

**1. Set up every servo**

Do this before anything is screwed on, one servo at a time, on the URT-2 board with Feetech's FD software. Give it the ID in its name here: right leg 10 to 14, left leg 20 to 24, neck and head 30 to 34. Turn on over-current and over-voltage protection. Both ship off, and without them a jammed servo can burn out. Save, read the settings back, move the servo to its center, and label it.

<sub>[video 11](https://www.bilibili.com/video/BV1Eih46HE8C/)</sub>

**2. Take off 13 rear horns**

Leave servos 30 and 31 whole, for the neck. On the other 13, undo the silver screw and take off the rear horn. The front horn has the black screw.

<sub>manual step 1 · [video 1](https://www.bilibili.com/video/BV1RoHX68EFV/)</sub>

**3. Fit metal front horns (optional)**

For the 8 hip and knee servos and the jaw servo, swap the plastic front horn for a metal one. Reuse the black screws with threadlocker. The 2 ankle and 2 head servos keep plastic horns.

<sub>manual step 2 · [video 1](https://www.bilibili.com/video/BV1RoHX68EFV/)</sub>

### Neck, thighs and hips

**4. Join the two neck servos**

Lay servos 30 and 31 end to end, with their horns on the same sides, and bridge them with the two neck plates. The plates have 8 holes, but the manual lists 4 screws.

<sub>Screws: 4 × M2 × 8 self-tapping · manual step 3 · [video 5](https://www.bilibili.com/video/BV1EEpg6nEkD/)</sub>

**5. Screw the thigh servos to their plates**

Each 1 mm thigh plate takes a hip pitch servo and a knee servo, both on its outer side. The two plates are mirror images. Check left and right first.

<sub>Screws: 8 × M2 × 8 self-tapping · manual step 4 · [video 3](https://www.bilibili.com/video/BV1ycpb6yEwB/)</sub>

**6. Screw the hip yaw servos down**

Drop servos 20 and 10 onto the trunk base plate with their horns through the two large holes. The remaining corners are fixed later.

<sub>Screws: 2 × M2 × 8 self-tapping · manual step 4 · [video 3](https://www.bilibili.com/video/BV1ycpb6yEwB/)</sub>

**7. Screw the hip roll servos on**

Fix each hip roll servo behind its plate, with the horn through the large hole. Use only the 2 lower corners of each plate now. The top 2 holes are for step 9 of the manual.

<sub>Screws: 4 × M2 × 8 self-tapping · manual step 5 · [video 4](https://www.bilibili.com/video/BV1Kwpg6wE9G/)</sub>

**8. Bolt the shins to the knees**

Press a large bearing over each knee horn, then bolt the shin to the horn through it. Put threadlocker on these screws.

<sub>Screws: 8 × M2 × 5 machine, threadlocker · manual step 6 · [video 2](https://www.bilibili.com/video/BV1Xppb6tECr/)</sub>

**9. Screw the ankle servos to the shins**

These are the two servos with plastic horns. The horn faces outward, away from the shin.

<sub>Screws: 4 × M2 × 8 self-tapping · manual step 6 · [video 2](https://www.bilibili.com/video/BV1Xppb6tECr/)</sub>

**10. Bolt the hip arms to the thighs**

Press a large bearing over each hip pitch horn, then bolt on the curved hip arm. Its other end will reach the front of the hip. Use threadlocker.

<sub>Screws: 8 × M2 × 5 machine, threadlocker · manual step 7 · [video 3](https://www.bilibili.com/video/BV1ycpb6yEwB/)</sub>

**11. Bolt the yaw brackets under the trunk**

Turn the trunk base over. Press a large bearing over each hip yaw horn, then bolt on the yaw bracket. The manual calls this the thigh side, but its photo shows the trunk base. Use threadlocker.

<sub>Screws: 8 × M2 × 5 machine, threadlocker · manual step 8 · [video 3](https://www.bilibili.com/video/BV1ycpb6yEwB/)</sub>

**12. Fit the hip roll servos**

Slide each hip roll servo into its yaw bracket from the front. Fix the plate to the front of the bracket with the M2 × 6 screws, then the back of the bracket to the servo with the M2 × 8 screws. Keep the two lengths apart.

<sub>Screws: 4 × M2 × 6 self-tapping, 4 × M2 × 8 self-tapping · manual step 9 · [video 4](https://www.bilibili.com/video/BV1Kwpg6wE9G/)</sub>

**13. Fix the IMU board to the battery holder**

Plug its cable in first. The chip side faces forward and the white socket points up. It has to sit flat and tight: the duck balances by this board.

<sub>Screws: 4 × M2 × 5 self-tapping · manual step 10 · [video 4](https://www.bilibili.com/video/BV1Kwpg6wE9G/)</sub>

**14. Screw the battery holder on**

It bolts to the back of the two hip yaw servos. Check from the side that the IMU cable comes out freely.

<sub>Screws: 4 × M2 × 8 self-tapping · manual step 10 · [video 4](https://www.bilibili.com/video/BV1Kwpg6wE9G/)</sub>

### Feet and legs

**15. Lay out the feet**

Pair each foot, soft sole, ankle and leg by side. Each ankle takes one small bearing, 10 × 15 × 3 mm. The manual uses the same photo for both bearing sizes, so go by the size.

<sub>manual step 11 · [video 2](https://www.bilibili.com/video/BV1Xppb6tECr/)</sub>

**16. Fit the ankles**

Slip the ankle over the ankle servo, press the small bearing in on the inner side, and screw the outer side to the servo horn. That is 4 screws a side.

<sub>Screws: 8 × M2 × 5 self-tapping · manual step 12 · [video 2](https://www.bilibili.com/video/BV1Xppb6tECr/)</sub>

**17. Fit the feet and soft soles**

One screw holds each foot to its ankle. Then stretch the soft sole over the foot.

<sub>Screws: 2 × M2 × 6 self-tapping · manual step 12 · [video 2](https://www.bilibili.com/video/BV1Xppb6tECr/)</sub>

**18. Bolt both legs to the hips**

Press a large bearing over each hip roll horn at the front, then bolt the hip arm to it. Both knees bend backward and both feet point forward.

<sub>Screws: 8 × M2 × 5 machine, threadlocker · manual step 13 · [video 7](https://www.bilibili.com/video/BV1qpCyz7E2p/)</sub>

### Trunk wiring

**19. Find plus, then fit the boards**

Contact boards differ: the same solder pad is plus on one version and ground on another. So before you solder, seat the board in the holder, slide the battery in and read the two solder pads with a meter. Don't let the probes touch each other. Mark plus, then take the battery out. The clip holds the contact board. Cover the power switch board in heat-shrink or polyimide tape, with its wires already on, and stand it between the two hip yaw servos. The hub goes above it.

<sub>**Not in the manual** · [video 7](https://www.bilibili.com/video/BV1qpCyz7E2p/) and [video 10](https://www.bilibili.com/video/BV1YZWg62Eq8/)</sub>

**20. Wire the battery, fuse and switch board**

Battery out. Red: contact board plus, to the 5 A fuse, to VIN on the switch board, then from VOUT to the hub's plus pad. Black: contact board minus to the hub's minus pad, with a branch to GND on the switch board. Keep the fuse close to the contact board, and put heat-shrink on every bare joint. The fuse protects the wires and the 4 A servo sockets. If it blows, find out why. Never fit a bigger one.

Our change: the replica has no fuse and runs all the current through a slide switch rated for 3 A. We have not tried this version on a duck yet.

<sub>**Not in the manual** · [video 10](https://www.bilibili.com/video/BV1YZWg62Eq8/)</sub>

**21. Test the power before you go on**

Only the battery parts are connected now: no servo, IMU or HAT. Battery out: put the meter across the hub's plus and minus pads. It shouldn't stay near zero ohms (a hub with a capacitor starts low, then climbs). Then slide the battery in and turn on the small switch on the power board. The hub should read about +7 to +8.4 V with the red probe on plus. A minus sign means it's reversed: stop and rewire. Turn it off and take the battery out again.

<sub>**Not in the manual**</sub>

**22. Wire the legs and the IMU**

Battery out. One 3-wire chain runs down each leg: hub, 10, 11, 12, 13, 14 on the right, and hub, 20, 21, 22, 23, 24 on the left. The IMU has its own cable to the hub. Before you plug any cable in, check each of its 3 wires with a meter: plus to plus, ground to ground. The 1.2 mm and 2.0 mm sockets are numbered opposite ways, and a reversed cable puts battery ground on the data line.

<sub>**Not in the manual** · [video 10](https://www.bilibili.com/video/BV1YZWg62Eq8/)</sub>

### Head

**23. Build the head turning unit**

Press the two large bearings onto the round ends of the bracket. Screw the bracket to the horn of servo 33 with the M2 × 5 screws. Then fit servo 32 into the bracket with the M2 × 8 screws, horn down.

<sub>Screws: 4 × M2 × 5 self-tapping, 4 × M2 × 8 self-tapping · manual step 14 · [video 6](https://www.bilibili.com/video/BV1aKpE6hEzj/)</sub>

**24. Set the servos in the bottom head shell**

Plug in the cables that chain servos 34, 32 and 33 first. Lay the turning unit and jaw servo 34 in the shell, put the frame over them, and screw it down. The manual does not mention the jaw servo, but the frame holds it.

<sub>Screws: 4 × M2 × 8 self-tapping · manual step 15 · [video 6](https://www.bilibili.com/video/BV1aKpE6hEzj/)</sub>

**25. Fit the jaw**

Press the small bearing into the jaw's right arm. Spread the arms over the head, hang the bearing side first, then screw the left arm to servo 34. Fit the soft jaw pad and the soft upper lip.

<sub>Screws: 4 × M2 × 6 · manual step 16 · [video 6](https://www.bilibili.com/video/BV1aKpE6hEzj/)</sub>

**26. Bolt the neck bracket to the head**

Press the last large bearing over its round end, then bolt it to servo 32's horn from below. The manual has no page for this joint. The bracket has 4 holes for M2 screws.

<sub>**Not in the manual** · [video 7](https://www.bilibili.com/video/BV1qpCyz7E2p/)</sub>

**27. Fit the camera and distance sensor**

Both go behind the face plate: the camera at the round hole, the sensor at the oval one. The yellow eye ring goes on the front.

<sub>manual step 17 · [video 9](https://www.bilibili.com/video/BV13BkSzUEjB/)</sub>

**28. Stack the fan and both boards**

Battery out. Plug the camera ribbon into the Radxa. Seat the Radxa on the face plate's posts, then push the HAT onto its 40-pin header. The fan is optional: red to pin 2 (5 V), black to pin 6 (ground), skipping pin 4.

<sub>manual step 18 · [video 9](https://www.bilibili.com/video/BV13BkSzUEjB/)</sub>

**29. Plug the wires into the HAT**

Sensor to socket J5: 1 GND, 2 3.3 V, 3 SDA, 4 SCL. Match the names printed on your sensor, not the wire colors or order. Speaker to the green J1 terminal. The cable from servo 33 goes to J14, and it also powers the head.

<sub>manual step 17 and 19 · [video 9](https://www.bilibili.com/video/BV13BkSzUEjB/)</sub>

**30. Set the face and speaker in the head**

Stand the face plate in the front of the bottom shell. Rest the speaker over servo 33. Look from the side: nothing should press on the boards.

<sub>manual step 19 · [video 9](https://www.bilibili.com/video/BV13BkSzUEjB/)</sub>

### Join everything

**31. Join the neck to the head**

Slide the top of servo 31 between the arms of the neck bracket and screw both of its horns on. Plug the cable from servo 31 into jaw servo 34, with slack for the neck to nod. The manual has no page for this joint.

<sub>**Not in the manual** · [video 7](https://www.bilibili.com/video/BV1qpCyz7E2p/)</sub>

**32. Close the trunk around the neck**

Solder three thin wires to the slide switch's pins first. Fit it in the right shell and check that its lever moves. Solder the other ends to the three control holes in the middle of the power board, as on the maker's diagram, and set the board's own switch to off. Set servo 30 between the ears of the two shells and bring the hub's neck cable to it. Everything is connected now, so check again before you close: battery out, meter across the hub's plus and minus pads, not staying near zero. Then close the shells. The ears screw to its horns.

<sub>**Not in the manual** · [video 8](https://www.bilibili.com/video/BV167CyzDEyK/)</sub>

**33. Fit the thigh covers**

They slip over the outside of the hip pitch and knee servos. Each has 2 screw holes. The manual never shows them.

<sub>**Not in the manual** · [video 8](https://www.bilibili.com/video/BV167CyzDEyK/)</sub>

**34. Close the head**

Tuck the wires clear of the servos, then lower the top shell. Turn the head by hand and check that no wire is pinched.

<sub>**Not in the manual** · [video 9](https://www.bilibili.com/video/BV13BkSzUEjB/)</sub>

**35. First power-up**

Move every joint by hand first. Use a battery that is charged but not fresh off the charger. Switch off, hold the duck off the table with your fingers clear of the knees, hips and jaw, and slide the battery up onto its contacts. Switch on and wait 10 seconds. If anything smells, smokes or gets hot, pull the battery out. That's the surest way to cut power, since an electronic switch can fail on. Always take the battery out when you put the duck away.

Next: [flash the SD card](../GETTING_STARTED.md#3-flashing-the-os-disk-image), then [from built to walking](from-built-to-walking.md).

## Wiring at a glance

| Chain | Order |
|---|---|
| Right leg | Hub, 10, 11, 12, 13, 14 |
| Left leg | Hub, 20, 21, 22, 23, 24 |
| Neck and head | Hub, 30, 31, 34, 32, 33, then HAT socket J14 |
| IMU | Hub, IMU board |

> **Check plug order with a meter before you connect anything.** On the replica's boards the two socket types are numbered in **opposite** orders:
>
> | Socket | Pin 1 | Pin 2 | Pin 3 |
> |---|---|---|---|
> | 1.2 mm ACH (hub J1, J2; IMU J2) | GND | Power | Data |
> | 2.0 mm (hub J3 to J6; IMU J1) | Data | Power | GND |
>
> A cable made for the wrong order puts battery ground on the data line.

**Our wiring guide describes a different harness.** [HARDWARE_WIRING_GUIDE.md](HARDWARE_WIRING_GUIDE.md) is for Armature's own duck, with an 18650 pack, a fuse and an XT30 plug:

| | The replica (this page) | Our wiring guide |
|---|---|---|
| Power path | Battery to contact board, fuse, switch board, then hub. The head chain powers the HAT through J14 | Battery to switch and fuse to HAT terminal, then to the hub |
| Switch | A power switch board in the red wire, told to turn on by the slide switch. The original replica puts the slide switch in the black wire | A rocker switch in the red wire |
| Speaker | 8 Ω, 2 W | 4 Ω, 3 W |

Pick one and follow it all the way through. Don't mix them.

## Where the manual, the shopping list and the CAD disagree

- Manual step 4 says 8 M2 × 8 screws join 'two servos' to the leg plates. Its photo shows four servos (hip pitch and knee, both legs) on two plates.
- Manual step 4's photo 03, labeled as the waist plate, is the hip roll plate from step 5. Photo 04 shows the real trunk base plate.
- Manual step 8's text puts the bearings on the thigh assemblies. Its photo and the CAD show them on the hip yaw servos under the trunk base.
- Manual step 3 lists 4 screws for the two neck plates. The CAD plates have 8 holes.
- The manual places 10 of the 11 large bearings (16 × 22 × 4 mm). The eleventh is the head yaw bearing between the neck bracket and servo 32, which no page shows.
- The manual has no page for: hub, contact board, clip and standoff; neck bracket to head; neck to bracket; trunk shells and switch; thigh covers; top head shell; jaw servo 34; battery. No screw counts exist for these.
- The BOM lists only self-tapping screws. The manual calls the M2 × 5 screws into the horns in steps 6, 7, 8 and 13 plain screws with threadlocker (32 of them), and metal horns need a machine thread.
- The BOM lists M2.5 × 6 and M2.5 × 8 self-tapping screws. The manual never uses them.
- The contact boards disagree. On `banana_pcb 0.2`, in the author's photo, the solder pad nearer its end of the board is plus. On `POGO_PIN 1V0A` that same pad is ground. Measure yours (step 19).
- Not in the BOM but needed or shown: threadlocker, metal servo horns, M2 standoff, SS12D11 slide switch, 5 V fan, battery charger, camera ribbon.
- The BOM lists one hip yaw bracket (`yaw2roll`). The CAD uses two, one per leg. Print two.
- Neck plates, trunk base, hip roll plates and thigh plates are PLA 'printed parts' in the BOM (with a note to use aluminum), but the 16 Dec 2026 print project leaves all 7 out. Buy the metal set.
- Material: the BOM lists everything as PLA. The print project uses PETG for legs, brackets, battery holder and face plate, TPU for the soles, and PLA for the soft jaw pad and lip, which the BOM suggests in TPU.
- The CAD file name says NP-F970. The mesh is 38.6 × 20.6 × 70.8 mm, which is an NP-F550. An NP-F970 is far thicker and will not fit.
- In the author's 3D viewer the labels of the two hip yaw bearings are swapped left to right. Names here go by position.
- The soft jaw pad in the print project is 29.7 mm deep and 32.2 mm in the 3D assembly. The print project's shape is used here.
- Several CAD parts overlap by 0.2 to 1.5 mm where they press together (bearings in plates, thigh covers over servos, contact board in its holder), so test fit them.

## The original videos

By 机械行者Robo, in Chinese: the [full playlist on Bilibili](https://space.bilibili.com/312747174/lists/9279084?type=season). We matched videos to the steps marked **Not in the manual** by their titles, so the part you need may be in a neighboring video.

| | Video |
|---|---|
| 1 | [Parts and hardware](https://www.bilibili.com/video/BV1RoHX68EFV/) |
| 2 | [Lower legs](https://www.bilibili.com/video/BV1Xppb6tECr/) |
| 3 | [Thighs](https://www.bilibili.com/video/BV1ycpb6yEwB/) |
| 4 | [Torso](https://www.bilibili.com/video/BV1Kwpg6wE9G/) |
| 5 | [Neck](https://www.bilibili.com/video/BV1EEpg6nEkD/) |
| 6 | [Head](https://www.bilibili.com/video/BV1aKpE6hEzj/) |
| 7 | [Joining the modules](https://www.bilibili.com/video/BV1qpCyz7E2p/) |
| 8 | [Putting the robot together](https://www.bilibili.com/video/BV167CyzDEyK/) |
| 9 | [Head wiring](https://www.bilibili.com/video/BV13BkSzUEjB/) |
| 10 | [Torso wiring](https://www.bilibili.com/video/BV1YZWg62Eq8/) |
| 11 | [Servo IDs and zeros](https://www.bilibili.com/video/BV1Eih46HE8C/) |
| 12 | [Flashing the SD card](https://www.bilibili.com/video/BV1hHxe6jE16/) |
