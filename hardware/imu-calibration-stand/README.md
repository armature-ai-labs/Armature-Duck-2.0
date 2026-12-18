# microDuck IMU calibration stand (fully 3D printed)

The duck stands at HOME on a two-axis tilt table. Printed pins lock each axis at 0, ±15, ±20 or ±25 degrees, so every tilt in Studio's IMU Setup is repeatable. A rear column and boom carry a slack safety tether to a strap around the trunk. The tether only catches a fall. For commissioning with torque off, shorten the tether so the duck hangs.

The stand does not depend on where the IMU board sits; nothing touches the trunk except the strap you place.

- Model: `stand.py` (CadQuery, parametric). Run `python3 stand.py`; it writes `out/*.stl`, `out/stand.step` and `out/stand.glb`.
- Duck dimensions come from the training MJCF at STAND: soles at x -19..33 mm and |y| 22..62 mm; trunk at x -47..35 mm, 76..162 mm above the soles; height 272 mm; mass 0.74 kg.
- Overall size: about 330 × 250 × 386 mm. Both tilt axes are 75 mm above the base. Every part fits a 200 × 200 mm bed.
- Collision check: no part touches another at any detent combination (pitch ±25 with roll ±25), including the duck outline against the column and boom.

## Print list (PLA or PETG, 0.2 mm layers)

| Part | Qty | Orientation / settings |
|---|---|---|
| `base_left`, `base_right` | 1 each | Flat, top face up, 4 walls, 25% infill |
| `base_tail` | 1 | Flat |
| `pedestal_left`, `pedestal_right` | 1 each | On the side so the triangle stands up, no supports, 4 walls, 30% infill |
| `tilt_frame` | 1 | As modelled (open side down), 4 walls, 30% infill |
| `foot_plate` | 1 | As modelled (tabs up), 4 walls, 30% infill |
| `column_lower`, `column_upper` | 1 each | Lying down, 4 walls, 25% infill |
| `boom` | 1 | As modelled |
| `pivot_pin` | 4 | Head down, 100% infill |
| `pin_clip` | 4 | Flat; PETG preferred so it springs |
| `detent_pin` | 2 | Ring flat |
| `peg_6x11` | 13 | Upright, 100% infill; press fit, add a drop of glue if loose |
| `column_pin` | 3 | Upright, 100% infill |
| `shim_0.4`, `shim_0.8`, `shim_1.6`, `shim_3.2` | 3 each | Flat; they stack under the three feet |

Bought parts: an elastic cord (about 3 mm, 40 cm) and a hook-and-loop strap (20 to 25 mm wide) around the trunk.

Holes are modelled with 0.4 mm clearance (`CL` in `stand.py`). If pins are tight or loose on your printer, change `CL` and regenerate.

## Assembly

1. **Base.** Join `base_left` and `base_right` with 3 pegs along the seam. Join `base_tail` to the rear edge with 2 pegs.
2. **Pedestals.** Peg each pedestal onto its half: 3 pegs, flange outward, the engraved "dn" side toward the front of the stand.
3. **Gimbal.**
   - Put `foot_plate` inside `tilt_frame` and fit two pivot pins through the front and back walls into the plate tabs (the roll axis). Add the clips.
   - Lower the frame between the pedestals and fit two pivot pins through the pedestals into the frame's side tabs (the pitch axis). Add the clips.
4. **Column.** Insert `column_lower` into the tail socket and add a column pin. Join `column_upper` to it with a column pin, then slide on `boom` and pin it.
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

Only one pin per axis goes in at a time. The 0 and ±15/±25 holes sit on the outer arc; ±20 is on the inner arc.

## Open points

- Confirm where the IMU board sits on each duck, so the strap stays clear of it.
- Test-fit the pivot and detent pins on one printer before printing a batch.
- The sole pockets follow the MJCF sole outline plus 2 mm. If your printed soles differ, adjust them in `foot_plate()`.
