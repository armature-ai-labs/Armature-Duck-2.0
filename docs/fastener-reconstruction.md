# Fastener pushback

> 🛒 For purchasing links of screw sets, hot-melt nuts and pressure heads, and thread adhesive, please see [Machinery Procurement List](mechanical-shopping-list.md).

**Translated reference** · [English](fastener-reconstruction.en.md)

There is no mechanical BOM upstream, and no screw list (the HAT board has an electronic BOM, but no structural parts). This document is**Back inference from geometric features of 47 STL meshes**The result comes out.

## Method

`scripts/analyze_holes.py`:

1. Weld repeated vertices and build patch adjacency graph
2. Cut according to the dihedral angle of 35°, and region-grow out a "smooth curved piece" (cut off at sharp edges)
3. Each piece of fitted cylinder - the normal direction of the cylinder surface is perpendicular to the axis, so**axis = minimum eigenvector of normal covariance matrix**
4. Vertex projected onto the plane of the vertical axis, Kåsa algebraic circle fitting to find diameter, relative residual >3% discarded
5. Normal direction points to axis = **Hole**;Departure from axis = axis/boss, excluded
6. Statistics of wrap angles, only complete circular holes ≥300° retained

All 47 parts are scanned, taking 2.5 seconds.

## Conclusion: The whole machine is an M2 screw system

Diameter distribution of complete circular holes in structural parts:

| Diameter | Quantity | Interpretation |
|---|---|---|
| **Ø2.2** | **77** | **M2 via**(standard M2 clearance 2.2–2.4) |
| **Ø4.4** | **28** | **M2 countersunk hole**(M2 hexagonal socket Ø3.8, counterbore 4.0–4.5) |
| **Ø1.6** | **20** | **M2 tapping bottom hole**(M2 standard bottom hole is exactly 1.6) |
| Ø2.4 | 22 | M2 loose via |
| Ø2.0 | 12 | M2 tight-fit vias |
| Ø2.7 / Ø2.8 | 20 | M2.5 via (a small amount) |
| Ø4.8 | 10 | M2 counterbore (another counterbore depth) |
| Ø5.4 / Ø6.0 | 16 | Shaft hole/bearing seat, not screw |

**Ø2.2 and Ø4.4 appear in pairs**in `yaw2roll`, `leg`, `ankle_left`, `neck_pitch`, `yaw_roll_motion` Up ——
This is typical**Via + Counterbore**Combination, confirm using **M2 hexagon socket head screws**.

Cross-validation:`xl330.stl` own **Ø2.0×4 + Ø1.6×8**, consistent with the M2 mounting holes of the Dynamixel XL330.

## Piece-by-piece hole position statistics

Weighted by the actual number of references of each grid in the entire machine:

| Grid | Whole machine usage | M2 via | M2 bottom hole | Countersunk hole |
|---|---|---|---|---|
| `xl330` | **×15** | 4 | 8 | — |
| `hip_l` | ×2 | 9 | — | 6 |
| `yaw2roll` | ×2 | 8 | — | 6 |
| `leg` | ×2 | 6 | — | 6 |
| `neck_pitch` | ×1 | 12 | — | 4 |
| `face_part` | ×1 | 10 | 4 | — |
| `ankle_left` / `ankle_right` | ×1 each | 5 | — | 5 |
| `yaw_roll_motion` | ×1 | 4 | — | 6 |
| `power_support` | ×1 | — | 8 | — |
| `left_shell` / `right_shell` | ×1 each | 7 / 6 | — / 1 | — |
| `bearing_roll` | ×2 | 4 | — | — |
| `neck` | ×2 | 4 | — | — |
| `upper_leg_rigidity_plate` | ×2 | 4 | — | — |
| `jaw` | ×1 | 5 | — | — |
| `trunk_base` | ×1 | 4 | — | — |
| `bottom_head_shell` / `top_head_shell` | ×1 each | 4 / 3 | — | — |
| `m12_lens_holder` | ×1 | 3 | — | — |

> **`xl330` Appears 15 times** ——The whole machine has 15 servos, not 14.
> 14 controlled by policy, 15th drives beak/jaw (in `passive_*` In the connecting rod, not entering the action space).
> This is consistent with the official README's "15 servos".

## Procurement Estimate

- M2 grade hole of the whole machine (Ø1.9–2.5 mm, wrap angle ≥300°)**Total 237 weighted by assembly usage**,
  60 of them are on the servo body (15×4), 21 are on standard parts such as bearings/PCB/batteries, and about 156 are on structural parts.

  > ⚠️ **Errata (2026-09-04)**: Previously written "213" cannot be recalculated. The difference comes from two sources:
  > Early statistics**Not weighted by assembly usage**(`leg` Actual ×4,`hip_l`/`yaw2roll` etc. ×2),
  > and**Mixed in mesh not referenced by any MJCF**. The following aperture and depth distribution table is**Unweighted**Caliber
  > (counted once for each STL), two tables cannot be added directly.
- Remove the servo and purchased parts (bearings/PCB/battery),**Approximately 146 structural parts via holes**

**Recommended purchase quantity**(including loss and trial installation):

| Specifications | Recommended quantity | Purpose |
|---|---|---|
| M2×4 hexagonal cylindrical head | 60 | Thin-wall position (hole depth 0–3mm, 51/79) |
| M2×6 hexagonal cylindrical head | 80 | Main specifications |
| M2×8 inner hexagonal cylindrical head | 40 | Hole depth 3–5mm position (24/79) |
| M2×12 hexagonal cylindrical head | 15 | A small number of deep holes (8–12mm, 4 places) |
| M2 nut | 50 | No tapping place |
| M2 hot melt nut | 60 | Printed parts are recommended instead of direct tapping. |
| M2.5×6 | 20 | A small number of Ø2.7 holes |

The screw length is calculated based on the measured depth distribution of Ø2.2 holes: 51 pcs for 0–3mm, 24 pcs for 3–5mm, and 4 pcs for 8–12mm.

## Bearing

| Source file | Actual measured size |
|---|---|
| `seeed_bearing__configuration__22x16x4` | **outer diameter 22 × inner diameter 16 × thickness 4 mm** |
| `seeed_bearing__configuration_default` | Outer diameter 15 × Inner diameter ~10 × Thickness 3 mm (for complete machine × 3) |

## ⚠️Limitations

1. **This is inferred from the simulation mesh, not the engineering drawing.** The simulation grid only ensures that the shape and inertia are correct.
   Fit tolerances and complete thread details are not guaranteed.
2. **Print shrinkage will change the actual aperture diameter.** Design holes of Ø2.2 are usually drilled 0.1–0.3mm too small on FDM.
   The test piece must be tested before actual assembly.
3. **Countersunks and vias may be counted twice**(two characteristics of the same screw),
   The number of screws is based on the "via holes", and the countersunk holes are not counted separately.
4. **Unrecognized feature**: Non-circular holes (waist holes, special-shaped grooves), partial arcs with wrapping angle <300°,
   Large openings with a diameter >14mm are not included in the statistics.
5. Screw**Length**It is an interval calculated based on the hole depth, not the actual measured value.
