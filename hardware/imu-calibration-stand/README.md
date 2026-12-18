# microDuck IMU calibration stand and HOME fixture

**Status:** CAD ready for review, then a test print. Comments and changes are welcome; see [How to give feedback](#how-to-give-feedback).

![The stand with the microDuck strapped into the HOME fixture](docs/overview.png)

## Why we need this

Before we train a walking policy on the microDuck, its IMU has to be calibrated against a known pose. The policy learns from the training model, and in that model the trunk's tilt at HOME is known exactly. If the real duck isn't exactly at HOME while we calibrate (a leg slightly bent, a foot slightly turned, the trunk leaning a degree), that error gets baked into the IMU zero and every policy we train afterwards inherits it.

Studio's [IMU Setup](../../docs/imu-setup.md) walks through the calibration. It needs two things from the hardware:

1. **The duck held exactly at HOME**, and a way to see whether it is.
2. **Repeatable tilts** (forward, back, left, right) so the steps can be repeated on every duck.

This folder is the hardware for both.

## What it is

- **The tilt table.** A two-axis table with printed pins that lock each axis at 0, ±15, ±20 or ±25°. Both axes are 100 mm up, and every detent hangs below its axis, so nothing tall swings past the duck.
- **The HOME fixture.** An L made of a base and a back wall that sits on the table and tilts with it. Its contact surfaces are cut from the real duck CAD:
  - **Firm (they set the pose):** a nest for each sole, pads behind the trunk, two seats under the trunk, and a strap.
  - **Check pads, which never touch:** behind the heels, shins, knees, thighs and head, each 0.5 mm from its part. If one touches, or its gap is clearly wrong, that joint isn't at HOME, so fix it before calibrating.

| The fixture with the duck | The fixture alone: the pad shapes |
|---|---|
| ![Duck in the fixture](docs/fixture_with_duck.png) | ![Fixture pads](docs/fixture_pads.png) |

The stand at 25° beak-up and 25° roll, the tightest position, still clears the duck and fixture by at least 7 mm:

![Tilted to 25 degrees in both axes](docs/tilted_25.png)

## Look at it in 3D

GitHub shows STL files in an interactive 3D viewer: click a file, then drag to rotate.

- [`out/fixture_lower.stl`](out/fixture_lower.stl): base, lower wall and every pad except the head
- [`out/fixture_head.stl`](out/fixture_head.stl): upper wall with the head pad
- [`out/foot_plate.stl`](out/foot_plate.stl), [`out/tilt_frame.stl`](out/tilt_frame.stl), [`out/pedestal_left.stl`](out/pedestal_left.stl): the tilting parts
- [`out/stand.step`](out/stand.step): the whole table as STEP, for FreeCAD, Fusion or Onshape

The duck in the pictures is the CAD assembly by 机械行者Robo (see [How the duck was modelled](#how-the-duck-was-modelled)). It is not in this repo, so the STLs show the stand and fixture only.

## What we want feedback on

1. **The HOME pose.** The fixture holds the training model's STAND keyframe:
   - hip pitch ±26.2°, hip roll ±5°, knee ±0.3°, ankle ±26.0°;
   - neck pitch 20°, head pitch 20°.

   Is this the pose we calibrate at?
2. **Where the IMU board sits.** Per the CAD, it is upright at the back of the trunk, with the chip facing forward and the connector edge pointing up. Does that match your duck? Photos welcome.
3. **The trunk contacts.** The pads and seats press on the trunk shell beside the battery, never on the battery, because it is removable. Is the shell stiff enough there?
4. **The soles.** The nests follow the CAD soles, whose rims are rounded with a radius of about 8 mm. In the CAD the right sole sits 0.45 mm higher than the left. Do your printed soles match?
5. **Gaps and tolerances.** 0.2 mm on the firm contacts and 0.5 mm on the check pads. Is that right for our printers?
6. **The head pad.** Is it useful, or is it one constraint too many?
7. **Anything you would print differently:** orientation, infill, material, splitting.

## How to give feedback

- **Comments:** open an issue in this repo titled `[IMU stand] ...`. Point to a part and a place, for example "fixture_lower, the left knee pad". A screenshot from the GitHub STL viewer helps.
- **Changes:** everything is generated from two scripts, so a change is a parameter edit, not hand-editing an STL.
  - `stand.py` is the table: axis height, detent angles, hole clearance (`CL`), column position.
  - `fixture.py` is the fixture:
    - the gaps: `GAP_FIRM`, `GAP_CHECK`, `FOOT_FIT`;
    - where each pad sits and which part it faces (`PADS`);
    - the seats, the wall, and the split between the two printed pieces.

  Regenerate the files (see below) and open a pull request. Include the new `duck/fixture_check.json` and say what changed in it. A change should keep every gap at its design value and leave the loading path and the 49 tilt positions clear.
- **After a test print:** report what touched, what rocked, and what was loose, with photos.

## Plan to print

1. **Test pieces first:** one sole nest and one trunk pad, cut out of `fixture_lower` in your slicer. Check them against a real duck.
2. **Then the full fixture,** and then the table (print list below).
3. **Then levelling and the first IMU calibration** on a real duck.

## Files

- `stand.py`: the tilt table (CadQuery, parametric). It writes `out/*.stl`, `out/stand.step` and `out/stand.glb`.
- `fixture.py`: the HOME fixture. It writes `out/fixture_lower.stl` and `out/fixture_head.stl`, plus the check report `duck/fixture_check.json`.
- `duck/pose_duck.py`: poses the real duck CAD at HOME, for the fixture and for the clearance checks.
- `docs/`: the pictures in this README.

Overall size is about 340 × 250 × 456 mm. Every part fits a 200 × 200 mm bed.

## The HOME fixture

The fixture has two kinds of contact:
- **Firm contacts set the pose.**
  - **Sole nests:** each nest is shaped from that sole's own underside, 4 mm deep. The flat of the sole rests on it, and the rounded rim gets 0.3 mm of clearance.
  - **Trunk back pads:** 0.2 mm clearance.
  - **Trunk seats:** two ledges under the trunk shell, beside the battery, also 0.2 mm.
  - **Strap:** a hook-and-loop strap through two slots in the wall, round the trunk.
- **Check pads never touch.** The heel, shin, knee, thigh and head pads each keep a 0.5 mm gap to their part.

With the trunk and both feet fixed, every leg joint has only one possible angle, which is its HOME value. So if a check pad touches, or its gap is clearly wrong, that joint is not at HOME.

### How the duck was modelled

**Source.** The v2.2 Feetech (HD-1910) CAD assembly from [fanhao375/microduck-replica-cad](https://github.com/fanhao375/microduck-replica-cad), modelled by 机械行者Robo. It has 72 parts, including the IMU, HUB, POGO, HAT and Zero boards. That assembly is in the joint-zero pose, so `duck/pose_duck.py` does three things:
1. It aligns the assembly to the training MJCF and assigns each part to its link.
2. It moves each link to the STAND keyframe.
3. It fits each link, by rotation and translation, onto that link's own MJCF meshes. The median error is 0.2 to 0.6 mm per link.

A translation-only fit had left some links 1 to 3° off, which is too much for 0.5 mm gaps. The posed duck is 272.6 mm tall; the MJCF gives 272.

**How the pads are made.** `fixture.py` rasterises the duck's back surface at 0.1 mm and sweeps it over the 5 mm lowering. It then offsets that surface by each pad's gap and turns it into a printable solid.

**Checks against the CAD** (exact mesh distances, `duck/fixture_check.json`):

| | Design | Measured |
|---|---|---|
| Trunk back pads, trunk seats | 0.2 mm | 0.23 to 0.25 mm |
| Check pads (heels, shins, knees, thighs, head) | 0.5 mm | 0.41 to 0.55 mm closest; the gap opens to about 1.2 mm across each pad's face |
| Sole nests | Resting | Both soles rest on their nests and lift clear by 0.02 mm |
| Loading path (5 mm up, slide back 40 mm, lower) | No contact | Touches nothing; closest 0.18 mm |
| Tilt table, all 49 detent combinations | | Duck and fixture clear the stand by at least 7.0 mm |

**A note on the soles.** In the posed CAD, the right sole sits 0.45 mm higher than the left, and the left sole is tilted about 0.5°. The MJCF has both soles flat. The nests follow the CAD, foot by foot. If a printed duck rocks in its nests, this is the first thing to look at.

**Licensing.** The posed duck mesh is not committed, because the CAD repository has no license file. To regenerate everything:
```
git clone --depth 1 https://github.com/fanhao375/microduck-replica-cad /tmp/microduck-replica-cad
python3 duck/pose_duck.py /tmp/microduck-replica-cad --no-check
python3 stand.py
python3 fixture.py
```
`fixture.py` needs `cadquery`, `trimesh`, `manifold3d`, `opencv-python`, `python-fcl` and `scipy`. It takes about 6 minutes and peaks at about 3.5 GB of memory.

### Where the IMU board sits (per the CAD)

The board stands upright at the back of the trunk, 82 to 112 mm above the soles, behind the battery. The chip side faces forward and the connector edge points up. In Studio's IMU Setup, Step 1, pick: chip side faces **Forward**, connector edge points **Up**. Confirm this on each real duck with the photo check and the tip check. No pad touches the board.

## Print list (PLA or PETG, 0.2 mm layers)

| Part | Qty | Orientation / settings |
|---|---|---|
| `fixture_lower` | 1 | Lying on the wall's back face, pads up; no supports. 4 walls, 25% infill. About 148 × 193 mm on the bed, 101 mm tall |
| `fixture_head` | 1 | Lying on its back face, head pad up |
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
| `peg_6x11` | 16 | Upright, 100% infill; press fit, add a drop of glue if loose |
| `peg_6x13` | 4 | Upright, 100% infill (joins the head piece to the lower wall) |
| `column_pin` | 4 | Upright, 100% infill |
| `shim_0.4`, `shim_0.8`, `shim_1.6`, `shim_3.2` | 4 each | Flat; they stack under the three feet |

Bought part: one hook-and-loop strap, 20 to 25 mm wide. An elastic cord for the optional tether is about 3 mm thick and 40 cm long.

Print the fixture at the same dimensional accuracy as the duck's own parts. If your printer runs tight, print one sole nest region and one trunk pad as a test first. Holes in the stand are modelled with 0.4 mm clearance (`CL` in `stand.py`).

## Assembly

1. **Base.** Join `base_left` and `base_right` with 3 pegs along the seam. Join `base_tail` to the rear edge with 2 pegs.
2. **Pedestals.** Peg each pedestal onto its half with 3 pegs, flange outward, and the engraved "dn" side toward the front of the stand.
3. **Gimbal.**
   - Put `foot_plate` inside `tilt_frame`. Fit two pivot pins through the front and back walls into the plate tabs (the roll axis), then add the clips.
   - Lower the frame between the pedestals. Fit two pivot pins through the pedestals into the frame's side tabs (the pitch axis), then add the clips.
4. **Column.** Insert `column_1` into the tail socket and add a column pin. Stack `column_2` and `column_3` on it, pinning each joint, then slide on `boom` and pin it.
5. **Fixture.** Press 3 pegs into the foot plate and set `fixture_lower` on them, with the beak arrow pointing forward. Join `fixture_head` behind the top of the lower wall with 4 × `peg_6x13`.

## Levelling

1. Lock both axes at 0.
2. Put a phone level app on the fixture base, first along the beak arrow, then across it.
3. Add shims under the low feet until both directions read within 0.2°. A 0.4 mm shim tilts the base by about 0.1°.

## Loading the duck and checking HOME

1. In Studio, put the duck at HOME with torque on.
2. Hold the duck about 5 mm up and slide it straight back until the trunk meets the wall. Then lower it into the sole nests. The pads are shaped for this path; tipping it in at an angle may catch a pad.
3. Pass the strap through the two wall slots and close it round the trunk.
4. Check the firm contacts:
   - the trunk touches its back pads and seats;
   - both soles sit flat in their nests and do not rock.
5. Check the gaps. A 0.4 mm feeler (or two layers of printer paper) should pass behind every check pad, and no gap should be more than about 2 mm. If a pad touches or a gap is large, that leg or neck joint is off HOME: fix its servo zero before calibrating the IMU.

Because the trunk is fixed in x (pads), z (seats) and by the strap, and each foot is fixed by its nest, the duck holds HOME even with torque off. You can use this to read the joint positions at a known pose.

## Using it with Studio's IMU Setup

| Studio step | Stand position |
|---|---|
| Still / HOME zero, acceptance test | Pitch 0, roll 0. Duck strapped in the fixture, hands off |
| Tilt forward / back | Pitch pin at `dn20` / `up20` (pedestal) |
| Tilt left / right | Roll pin at `L20` / `R20` (front wall of the frame) |
| Tip check (beak down) | Pitch `dn20` |

How the engraved labels map to tilts:
- **Pitch** (on the pedestals): `dn` = beak down, `up` = beak up.
- **Roll** (on the frame's front wall): `L` = duck's left side down, `R` = right side down.

Only one pin per axis goes in at a time. The detent arcs sit below each pivot: 0 and ±15/±25 on the outer arc, ±20 on the inner arc.

The tether is optional now that the strap holds the duck to the fixture. If you use it, tie it to the strap behind the wall.

## Open points

- Confirm on each duck that the IMU board sits where the CAD puts it.
- Test-fit one sole nest and one trunk pad against a real duck before printing the whole fixture. The pads follow the CAD, and a real duck may differ from it.
- Test-fit the pivot and detent pins on one printer before printing a batch.
