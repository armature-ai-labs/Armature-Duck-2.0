# microDuck IMU calibration stand (fully 3D printed)

The duck stands at HOME on a two-axis tilt table. Printed pins lock each axis at 0, ±15, ±20 or ±25 degrees, so every tilt in Studio's IMU Setup is repeatable. A rear column and boom carry a slack safety tether to a strap around the trunk. The tether only catches a fall. For commissioning with torque off, shorten the tether so the duck hangs.

The stand does not depend on where the IMU board sits; nothing touches the trunk except the strap you place.

- Model: `stand.py` (CadQuery, parametric). Run `python3 stand.py`; it writes `out/*.stl`, `out/stand.step` and `out/stand.glb`.
- Overall size: about 330 × 250 × 456 mm. Both tilt axes are 100 mm above the base, and every detent hangs below its axis, so nothing tall stands beside the duck when it tilts. Every part fits a 200 × 200 mm bed.
- **Checked against the real duck.** The clearances use the v2.2 Feetech (HD-1910) CAD assembly from [fanhao375/microduck-replica-cad](https://github.com/fanhao375/microduck-replica-cad), modelled by 机械行者Robo: 72 parts, including the IMU, HUB, POGO, HAT and Zero boards.
  - That assembly is in the joint-zero pose. `duck/pose_duck.py` aligns it to the training MJCF (median error about 1 mm), assigns each part to its leg, neck or head link, and moves it to the HOME pose. The result is 272.6 mm tall (the MJCF says 272).
  - At every one of the 49 detent combinations nothing touches the duck. The closest approach is 10.9 mm, at beak-up 25° with right-side-down 25°; single-axis tilts leave 15 to 26 mm.
  - The posed duck mesh is not committed, because that repository has no license file. Run the script to regenerate `out/duck_home.glb`.
- **Where the IMU board sits (per the CAD).** Vertically at the back of the trunk, 81 to 112 mm above the soles, chip side facing forward and connector edge pointing up. In Studio's IMU Setup, Step 1, pick: chip side faces **Forward**, connector edge points **Up**. Confirm it on each real duck with photos and the tip check.

## Print list (PLA or PETG, 0.2 mm layers)

| Part | Qty | Orientation / settings |
|---|---|---|
| `base_left`, `base_right` | 1 each | Flat, top face up, 4 walls, 25% infill |
| `base_tail` | 1 | Flat |
| `pedestal_left`, `pedestal_right` | 1 each | On the side so the triangle stands up, no supports, 4 walls, 30% infill |
| `tilt_frame` | 1 | Upside down (ring top on the bed, tabs up), 4 walls, 30% infill |
| `foot_plate` | 1 | Upside down (top face on the bed, tabs up), 4 walls, 30% infill |
| `column_1`, `column_2`, `column_3` | 1 each | Lying down, 4 walls, 25% infill |
| `boom` | 1 | As modelled |
| `pivot_pin` | 4 | Head down, 100% infill |
| `pin_clip` | 4 | Flat; PETG preferred so it springs |
| `detent_pin` | 2 | Ring flat |
| `peg_6x11` | 13 | Upright, 100% infill; press fit, add a drop of glue if loose |
| `column_pin` | 4 | Upright, 100% infill |
| `shim_0.4`, `shim_0.8`, `shim_1.6`, `shim_3.2` | 4 each | Flat; they stack under the three feet |

Bought parts: an elastic cord (about 3 mm, 40 cm) and a hook-and-loop strap (20 to 25 mm wide) around the trunk.

Holes are modelled with 0.4 mm clearance (`CL` in `stand.py`). If pins are tight or loose on your printer, change `CL` and regenerate.

## Assembly

1. **Base.** Join `base_left` and `base_right` with 3 pegs along the seam. Join `base_tail` to the rear edge with 2 pegs.
2. **Pedestals.** Peg each pedestal onto its half: 3 pegs, flange outward, the engraved "dn" side toward the front of the stand.
3. **Gimbal.**
   - Put `foot_plate` inside `tilt_frame` and fit two pivot pins through the front and back walls into the plate tabs (the roll axis). Add the clips.
   - Lower the frame between the pedestals and fit two pivot pins through the pedestals into the frame's side tabs (the pitch axis). Add the clips.
4. **Column.** Insert `column_1` into the tail socket and add a column pin. Stack `column_2` and `column_3` on it, pinning each joint, then slide on `boom` and pin it.
5. **Tether.** Thread the cord down through the boom hole and tie it to the strap at the back of the trunk. Pinch it in the V-cleat to set the length: slack by about 2 cm when the duck stands.

## Levelling

1. Lock both axes at 0.
2. Put a phone level app on the foot plate, first along the beak arrow, then across it.
3. Add shims under the low feet until both directions read within 0.2°. A 0.4 mm shim tilts the base by about 0.1°.

## Using it with Studio's IMU Setup

| Studio step | Stand position |
|---|---|
| Still / HOME zero, acceptance test | Pitch 0, roll 0. Duck standing at HOME, tether slack, hands off |
| Tilt forward / back | Pitch pin at `dn20` / `up20` (pedestal) |
| Tilt left / right | Roll pin at `L20` / `R20` (front wall of the frame) |
| Tip check (beak down) | Pitch `dn20` |
| Commissioning, torque off | Shorten the tether until the feet just lift, then tilt the duck by hand |

How the engraved labels map to tilts:
- **Pitch** (on the pedestals): `dn` = beak down, `up` = beak up.
- **Roll** (on the frame's front wall): `L` = duck's left side down, `R` = right side down.

Only one pin per axis goes in at a time. The detent arcs sit below each pivot: 0 and ±15/±25 on the outer arc, ±20 on the inner arc.

## Open points

- Confirm on each duck that the IMU board sits where the CAD puts it, so the strap stays clear of it.
- Test-fit the pivot and detent pins on one printer before printing a batch.
- The sole pockets follow the MJCF sole outline plus 2 mm. If your printed soles differ, adjust them in `foot_plate()`.
