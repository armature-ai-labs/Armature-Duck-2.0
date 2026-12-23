# microDuck IMU calibration stand and HOME fixture

**Status:** not printed or tried on a duck yet. CAD ready for review and print-ready: STEP and STL files for every part, already turned to their print orientation, none needing supports (see [Printing](#printing)). Comments and changes are welcome; see [How to give feedback](#how-to-give-feedback).

![The stand with the microDuck strapped into the HOME fixture](docs/overview.png)

## Why we need this

Before we train a walking policy on the microDuck, its IMU has to be calibrated against a known pose. The policy learns from the training model, and in that model the trunk's tilt at HOME is known exactly. If the real duck isn't exactly at HOME while we calibrate (a leg slightly bent, a foot slightly turned, the trunk leaning a degree), that error gets baked into the IMU zero and every policy we train afterwards inherits it.

Studio's [IMU Setup](../../docs/imu-setup.md) walks through the calibration. It needs two things from the hardware:

1. **The duck held exactly at HOME**, and a way to see whether it is.
2. **Repeatable tilts** (forward, back, left, right) so the steps can be repeated on every duck.

This folder is the hardware for both.

**What it can't do:**
- **It doesn't set servo zeros.** Studio's **Calibrate All (2048)** needs Zero Pose (straight legs). Never press it with the duck in the fixture: it would save zeros up to 26° off. The fixture can only show you whether the leg zeros are right.
- **It doesn't hold the head up.** The head pad only checks the head's position.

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
- [`print/step/`](print/step) and [`print/stl/`](print/stl): every part on its own, lying the way it prints

The duck in the pictures is the CAD assembly by 机械行者Robo (see [How the duck was modelled](#how-the-duck-was-modelled)). It is not in this repo, so the STLs show the stand and fixture only.

## What we want feedback on

1. **The HOME pose.** The fixture holds the training model's STAND keyframe:
   - hip pitch ±26.2°, hip roll ±5°, knee ±0.3°, ankle ±26.0°;
   - neck pitch 20°, head pitch 20°.

   Is this the pose we calibrate at?
2. **Where the IMU board sits.** Per the CAD, it is upright at the back of the trunk, with the chip facing forward and the connector edge pointing up. Does that match your duck? Photos welcome.
3. **The trunk contacts.** The pads and seats press on the trunk shell beside the battery, never on the battery, because it is removable. Is the shell stiff enough there?
4. **The soles.** The nests follow the CAD soles, whose rims are rounded with a radius of about 8 mm. Do your printed soles match?
5. **Gaps and tolerances.** 0.2 mm on the firm contacts and 0.5 mm on the check pads. Is that right for our printers?
6. **The head pad.** Is it useful, or is it one constraint too many?
7. **Anything you would print differently:** orientation, infill, material, splitting. The current choices and the
   reasons for them are under [Printing](#printing).

## How to give feedback

- **Comments:** open an issue in this repo titled `[IMU stand] ...`. Point to a part and a place, for example "fixture_lower, the left knee pad". A screenshot from the GitHub STL viewer helps.
- **Changes:** everything is generated from two scripts, so a change is a parameter edit, not hand-editing an STL.
  - `stand.py` is the table: axis height, detent angles, hole clearance (`CL`), column position, and each part's print
    orientation (`PRINTS`).
  - `fixture.py` is the fixture:
    - the gaps: `GAP_FIRM`, `GAP_CHECK`, `FOOT_FIT`;
    - where each pad sits and which part it faces (`PADS`);
    - the seats, the wall, and the split between the two printed pieces.

  Regenerate the files (see below), run `python3 print_check.py`, and open a pull request. Include the new `duck/fixture_check.json` and say what changed in it. A change should keep every gap at its design value and leave the loading path and the 49 tilt positions clear.
- **After a test print:** report what touched, what rocked, and what was loose, with photos.

## Plan to print

1. **Test pieces first:** one sole nest and one trunk pad, cut out of `fixture_lower` in your slicer. Check them against a real duck.
2. **Then the full fixture:** `fixture_lower`, `fixture_head` and 4 × `peg_6x13`. That is enough for a first IMU calibration on a level surface: see [Without the tilt table](#without-the-tilt-table).
3. **Leave the tilt table for later.** It is about three quarters of the plastic, and its pins have more play than the levelling needs (see [Open points](#open-points)).

## Files

- `stand.py`: the tilt table (CadQuery, parametric). It writes `out/*.stl` (in place on the stand), `out/stand.step` and
  `out/stand.glb`, and the print files below.
- `fixture.py`: the HOME fixture. It writes `out/fixture_lower.stl` and `out/fixture_head.stl`, the print files, and the
  check report `duck/fixture_check.json`. `fixture_brep.py` turns its pads and nests into exact solids for STEP.
- `print/step/*.step` and `print/stl/*.stl`: one file per part, turned to its print orientation and set on the bed
  (lowest point at z = 0, centred). Load these in the slicer as they are.
- `print_check.py`: checks every print file (bed fit, nothing needing support) and writes `print/print_check.json`.
- `duck/pose_duck.py`: poses the real duck CAD at HOME, for the fixture and for the clearance checks.
- `docs/`: the pictures in this README.

Overall size is about 335 × 250 × 460 mm on its feet. Every part fits a 200 × 200 mm bed.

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
3. It snaps each link onto the MJCF mesh of a part that both models share. This matters because the CAD assembly is pitched 1.00° beak-up and its leg joints are up to about 3° from zero.
4. It checks the result (`duck/pose_check.json`) and stops if the hip plate isn't level or the soles aren't flat, equal and mirrored.

**Corrected on 23 December 2026.** The first version fitted all parts of a link at once and stopped early. The trunk stayed 0.25° beak-up, and the left sole was about 1.4° off flat and 0.45 mm low. Don't use fixture files from before this date.

**How the pads are made.** `fixture.py` rasterises the duck's back surface at 0.1 mm and sweeps it over the 5 mm lowering. It then offsets that surface by each pad's gap and turns it into a printable solid.

**Checks against the CAD** (exact mesh distances, `duck/fixture_check.json`):

| | Design | Measured |
|---|---|---|
| Hip plate (`duck/pose_check.json`) | Level | 0.00° pitch and roll |
| Soles (`duck/pose_check.json`) | Flat, same height, mirrored | Heights within 0.001 mm |
| Trunk back pads, trunk seats | 0.2 mm | 0.25 to 0.34 mm |
| Check pads (heels, shins, knees, thighs, head) | 0.5 mm | 0.40 to 0.55 mm closest; the gap opens to about 1.2 mm across each pad's face |
| Sole nests | Resting | Both soles rest on their nests and lift clear by 0.02 mm |
| Loading path (5 mm up, slide back 40 mm, lower) | No contact | Touches nothing; closest 0.25 mm |
| Tilt table, all 49 detent combinations | | Duck and fixture clear the stand by at least 7.0 mm |

**Licensing.** The posed duck mesh is not committed, because the CAD repository has no license file. To regenerate everything:
```
git clone --depth 1 https://github.com/fanhao375/microduck-replica-cad /tmp/microduck-replica-cad
python3 duck/pose_duck.py /tmp/microduck-replica-cad --no-check
python3 stand.py
python3 fixture.py
```
`fixture.py` needs `cadquery`, `trimesh`, `manifold3d`, `opencv-python`, `python-fcl` and `scipy`. It takes about 15 minutes on two cores (the exact solids take most of it) and peaks at about 3.5 GB of memory.

### Where the IMU board sits (per the CAD)

The board stands upright at the back of the trunk, 82 to 112 mm above the soles, behind the battery. The chip side faces forward and the connector edge points up. In Studio's IMU Setup, Step 1, pick: chip side faces **Forward**, connector edge points **Up**. Confirm this on each real duck with the photo check and the tip check. No pad touches the board.

## Printing

PLA or PETG, 0.2 mm layers, **no supports anywhere**. Load the files from `print/` as they are: each one is already
lying the way it should print. STEP files are exact solids (Bambu Studio, OrcaSlicer, PrusaSlicer and every CAD tool
open them); the STL files are the same parts. For the two fixture pieces use the STL in the slicer: their pads are
fine B-spline surfaces, and a slicer that meshes STEP itself can make those very heavy.

![Each part as it lies on the bed](docs/print_layout.png)

| Part | Qty | How it lies on the bed | Settings |
|---|---|---|---|
| `fixture_lower` | 1 | On the wall's back face, pads and nests up. 193 × 148 mm, 100 mm tall | 4 walls, 25% infill |
| `fixture_head` | 1 | On its back face, head pad up | 4 walls, 25% infill |
| `base_left`, `base_right` | 1 each | Top face up | 4 walls, 25% infill |
| `base_tail` | 1 | Top face up, column socket up | 4 walls, 25% infill |
| `splice_seam`, `splice_tail` | 1 each | Flat, chamfer up | 4 walls, 40% infill |
| `pedestal_left`, `pedestal_right` | 1 each | Lying flat on the inner face, flange and gussets up | 4 walls, 30% infill |
| `tilt_frame` | 1 | Upside down: ring top on the bed, tabs up | 4 walls, 30% infill |
| `foot_plate` | 1 | Upside down: top face on the bed, tabs up | 4 walls, 30% infill |
| `column_1`, `column_2`, `column_3` | 1 each | Lying on a side face, pin holes vertical | 4 walls, 25% infill |
| `boom` | 1 | Upside down: arm top on the bed, socket open at the top | 4 walls, 30% infill |
| `pivot_pin` | 4 | Head down | 100% infill |
| `pin_clip` | 4 | Flat | 100% infill; PETG if you have it, so it springs |
| `detent_pin` | 2 | Flat, on the ring and the shaft's flat | 100% infill |
| `peg_6x8` | 10 | Upright (base splices) | 100% infill |
| `peg_6x11` | 9 | Upright (pedestals 6, fixture 3) | 100% infill |
| `peg_6x13` | 4 | Upright (fixture head piece) | 100% infill |
| `column_pin` | 4 | Lying on its flat | 100% infill |
| `foot` | 4 | Disc down, pin up | 100% infill |
| `shim_0.4`, `shim_0.8`, `shim_1.6`, `shim_3.2` | 4 each | Flat | 100% infill |

Pegs press-fit; add a drop of glue if one is loose. A brim helps the upright pegs and the feet stay put.

Bought part: one hook-and-loop strap, 20 to 25 mm wide. An elastic cord for the optional tether is about 3 mm thick and 40 cm long.

Print the fixture at the same dimensional accuracy as the duck's own parts. If your printer runs tight, print one sole nest region and one trunk pad as a test first. Holes in the stand are modelled with 0.4 mm clearance (`CL` in `stand.py`).

### What was changed so nothing needs supports

`print_check.py` looks at every print file for faces that hang more than 45° past vertical. The first version of the
stand had four parts that needed supports, and two whose small parts did not work. Changes:

- **Base feet are separate parts.** The feet were moulded under the base plates, so the whole plate stood 6 mm off the
  bed on four discs. Now each plate prints flat, and a printed `foot` pins into a socket underneath.
- **Base joints are splice plates.** The halves and tail used lap joints. A lap joint always leaves one piece with a
  ledge hanging over the bed, and with three pieces there was no way to flip them all clear. Now the pieces butt
  together and two flat plates (`splice_seam`, `splice_tail`) drop into pockets on the top face, flush, with
  `peg_6x8` pegs through them.
- **Column tenons are diamonds.** A square tenon on a column lying on its side is a cantilever. Turned 45° it has
  45° faces underneath, and so does the mortise roof.
- **The boom prints upside down.** Upright, its arm hung 20 mm over the bed for 140 mm.
- **Teardrop holes.** The tilt frame and foot plate print upside down, so their pivot and detent holes are horizontal.
  They now have a 45° point (up as printed, down on the stand), so they print round without sagging. A pin rests in
  the point's V and stays centred.
- **Pedestals lie flat.** Their pivot and detent holes are then vertical and come out round, which is what sets the
  pitch angles.
- **Pins print the strong way.** `column_pin` lies on a 0.6 mm flat instead of standing up (an upright 4 mm pin
  breaks along its layers), and `detent_pin`'s shaft has a flat so it no longer hangs under its ring.
- **The beak arrow** on the foot plate is a chevron of narrow grooves. That face prints on the bed, and a filled
  arrow there was a 20 mm bridge.
- **Shims are washers.** They had a pin on top and a socket underneath, but the pin was longer than the socket, so a
  stack did not seat, and on the 1.6 mm shim the socket went right through and left the pin floating. They are now
  plain washers that slide onto the foot's pin, between the foot and the base. Notches on the rim mark the thickness
  (1 notch = 0.4, 2 = 0.8, 3 = 1.6, 4 = 3.2 mm).

`python3 print_check.py` result: every part fits a 200 × 200 bed, sits flat on it, and needs no supports. The
widest unsupported span left is 6.4 mm (the top of the foot sockets under the base, a short bridge).

**The fixture STEP files.** The fixture's pads and nests come from a 0.1 mm raster of the duck. In STEP, each pad top
and each nest floor is one bilinear B-spline face on a 0.5 mm grid, lowered until it is below the raster everywhere.
So the pads are never closer to the duck than the raster says, and the checks below are measured on these solids.

## Assembly

1. **Base.** Lay `base_left`, `base_right` and `base_tail` top up and push them together. Drop `splice_seam` into the
   pocket along the seam and `splice_tail` into the pocket across the rear edge, chamfer up, and press a `peg_6x8`
   through each splice hole (6 + 4). Turn the base over and press a `foot` into each of the 4 sockets underneath.
2. **Pedestals.** Peg each pedestal onto its half with 3 × `peg_6x11`, flange outward, and the engraved "dn" side toward the front of the stand.
3. **Gimbal.**
   - Put `foot_plate` inside `tilt_frame`. Fit two pivot pins through the front and back walls into the plate tabs (the roll axis), then add the clips.
   - Lower the frame between the pedestals. Fit two pivot pins through the pedestals into the frame's side tabs (the pitch axis), then add the clips.
4. **Column.** Insert `column_1` into the tail socket and add a column pin. Stack `column_2` and `column_3` on it, pinning each joint, then slide on `boom` and pin it.
5. **Fixture.** Press 3 pegs into the foot plate and set `fixture_lower` on them, with the beak arrow pointing forward. Join `fixture_head` behind the top of the lower wall with 4 × `peg_6x13`.

## Levelling

1. Lock both axes at 0.
2. Put a phone level app on the fixture base, first along the beak arrow, then across it.
3. At a low corner, lift the base off that foot, slide shims onto the foot's pin, and push the base back down. Stop
   when both directions read within 0.2°. A 0.4 mm shim tilts the base by about 0.1°. Up to 6 mm of shims fit on a
   foot; the pin still reaches 1 mm into the base.

## Loading the duck and checking HOME

1. Fit the battery first, then turn torque off and support the duck. With torque on, a joint that is off its zero would push against the fixture, and a stalled servo can burn out.
2. Hold the duck about 5 mm up and slide it straight back until the trunk meets the wall. Then lower it into the sole nests. The pads are shaped for this path; tipping it in at an angle may catch a pad.
3. Pass the strap through the two wall slots and close it round the trunk.
4. Check the firm contacts:
   - the trunk touches its back pads and seats;
   - both soles sit flat in their nests and do not rock.
5. Check the gaps. A 0.4 mm feeler (or two layers of printer paper) should pass behind every check pad, and no gap should be more than about 2 mm. If a pad touches or a gap is large, that part isn't at HOME. Find out why before you calibrate the IMU.
6. Read the 10 leg joint angles in Studio and compare them with HOME (hip pitch ±26.2°, hip roll ±5°, knee ±0.3°, ankle ±26.0°). Expect the fixture to be good to about 1 to 1.5° per joint (an estimate, not measured). If one is more than about 3° off, take the duck out and redo that servo's zero in Zero Pose. Keep torque off until they agree.

Because the trunk is fixed in x (pads), z (seats) and by the strap, and each foot is fixed by its nest, the duck holds HOME even with torque off. You can use this to read the joint positions at a known pose.

## Using it with Studio's IMU Setup

### Without the tilt table

The fixture stands on its own, and Studio accepts hand tilts of 12 to 30°.

1. Find a flat, level surface. Check it with a phone level app, then turn the phone 180° and check again: both readings should be within 0.2° of level.
2. Put the fixture on it and load the duck as above, torque off.
3. On Studio's IMU page, use **Recalibrate Mount** (Upright and Forward-Lean). Capture **Still** with your hands off.
4. Tilt the whole fixture beak down about 20° (stay between 15 and 30°), without rolling it, and capture **Forward**. **Keep hold of it: with the duck in, it tips over by itself at about 21°.**
5. Set it level again, click **Verify with robotd**, then tilt it beak down 15 to 30° within 20 seconds.
6. Take the duck out and run the 30-second acceptance test with it standing at HOME on a flat floor.

By Studio's code, steps 2 to 5 work with torque off, so the neck doesn't have to hold HOME. The acceptance test, Standing Calibration and walking do need all 15 joints at HOME with torque on.

**Don't run the acceptance test in the fixture.** If the fixture or the stand leans, the test leans with it and passes anyway.

### With the tilt table

| Studio step | Stand position |
|---|---|
| Still / HOME zero | Pitch 0, roll 0. Duck strapped in the fixture, hands off |
| Tilt forward / back | Pitch pin at `dn20` / `up20` (pedestal) |
| Tilt left / right | Roll pin at `L20` / `R20` (front wall of the frame) |
| Tip check (beak down) | Pitch `dn20` |
| Acceptance test | Not on the stand: on a flat floor |

How the engraved labels map to tilts:
- **Pitch** (on the pedestals): `dn` = beak down, `up` = beak up.
- **Roll** (on the frame's front wall): `L` = duck's left side down, `R` = right side down.

Only one pin per axis goes in at a time. The detent arcs sit below each pivot: 0 and ±15/±25 on the outer arc, ±20 on the inner arc.

The tether is optional now that the strap holds the duck to the fixture. If you use it, tie it to the strap behind the wall.

## Open points

- **The tilt table's pins are loose.** As drawn, a 5.7 mm pin in 6.4 mm holes, 55 mm from the axis, leaves about 0.7° of play each way at 0. In roll the weight is balanced over the axis, so the table can settle either way. Level it with the duck loaded, or take the Still step without the table.
- Confirm on each duck that the IMU board sits where the CAD puts it.
- Test-fit one sole nest and one trunk pad against a real duck before printing the whole fixture. The pads follow the CAD, and a real duck may differ from it.
- Test-fit the pivot and detent pins on one printer before printing a batch.
