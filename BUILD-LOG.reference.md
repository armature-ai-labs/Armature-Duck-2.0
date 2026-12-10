# Build log

**Translated reference** · [English](BUILD-LOG.en.md)

> **Current status: Fit HD-1910 version complete machine assembly completed**
> Mechanical assembly record: 2026-09-13; Electrical progress index update: 2026-09-28 | There are actual photos ↓

This repository deduces the geometry, assembly relationship and electrical control scheme from the public MJCF and source code, and also continuously records physical verification.
This log records**Make it real**The process of: what was hit, what was installed, what went wrong.

Latest electrical progress: HAT has arrived, the camera has been adjusted and the wiring has been adjusted and the picture will be published under the official B1, ready to be replaced with the project image for retest; the mouth servo has been temporarily moved to ID 21. See details[Debug log](DEBUG-LOG.md), see you for wiring reminder[Trampling on pit records](TROUBLESHOOTING.md#motherboardhatcamera).

> ⚠️ This repository has repeatedly emphasized a judgment:**Simulated STL is not a printable engineering part** ——
> The simulation only guarantees the shape and inertia, but does not guarantee the fit tolerance, threads, embedded parts seats and wiring space.
> **This log is to verify whether this sentence is correct.** The conclusion will be written here truthfully, regardless of pros and cons.

---

## Progress

| Date | Stage | Status | Remarks |
|---|---|---|---|
| 2026-09-01 | First batch of parts printed | 🔨 in progress | Head shell, torso shell, leg structural parts, feet |
| 2026-09-02 | Trial fitting of leg parts | ✅ Complete | **M2 screws are installed and the holes are available** |
| 2026-09-12 | Freete version structural parts re-moulded and re-printed | ✅ Complete | **HD-1910 convex steering wheel, XL330 concave steering wheel**, 8 mating parts changed |
| 2026-09-13 | Complete machine assembly | ✅ Complete | 15 pieces of HD-1910, match the ID and install them, see below |

Legend: 📋 Planning · 🔨 In progress · ✅ Completed · ⚠️ Problem encountered · ❌ This road is blocked

---

## Print record

| Parts | Material | Floor height | Fill | Time consuming | Result |
|---|---|---|---|---|---|
| *(to be filled in)* | | | | | |

**Printer/Slicing Software**: *(to be filled in)*

---

## The pit that has been stepped on

> This section is the most valuable part of the entire log—— **Others don’t need to step on it repeatedly.**
> Write each item according to "Phenomena → Cause → Solution". If it is not solved, write "Unsolved".

### (to be filled in)

**Phenomenon**:
**Reason**:
**Solved**:

---

## Dimensions and fit verification

Is the deduced data correct on the physical object:

| Project | Inverse value | actual measured value | Does it match? |
|---|---|---|---|
| Overall machine appearance | 144 × 141 × 264 mm | *(to be tested)* | |
| M2 via | Ø2.2 mm | *(to be tested)* | |
| M2 countersunk hole | Ø4.4 mm | *(to be tested)* | |
| M2 tapping bottom hole | Ø1.6 mm | *(to be tested)* | |
| Bearing seat | Ø22 × 16 × 4 mm | *(to be tested)* | |

> FDM printing usually makes the aperture smaller by 0.1–0.3 mm. The measured data in this column is of great value to latecomers.

---

## To be resolved

- [ ] *(to be filled in)*

---

## Photos

### 2026-09-02 · First batch of prints

![First batch of prints](build-log/photos/2026-09-02-first-printed-parts.jpg)

Printed and partially assembled parts:

- **Head assembly** ——Multi-color printing (white/black/red), including camera ring holder and indicator light opening, good surface quality
- **Neck** —— black, connected to the head
- **Torso Shell** —— white
- **Leg structural parts** —— black,**M2 screws are installed**
- **feet** —— red/yellow two-color, two

> 📌 **First physical verification point**: on black leg parts **M2 screws have been installed**.
> This means [Fastener pushback](docs/fastener-reconstruction.md) The conclusion reached is that "the whole machine is an M2 screw system".
> It is physically true - at least these holes are.
>
> The actual measured data of the precise aperture needs to be supplemented, see the "Dimensions and Fit Verification" table above.

---

## 2026-09-13 · Feetech HD-1910 version is out

<table><tr>
<td width="50%"><img src="build-log/photos/2026-09-13-feetech-build-front.jpg" alt="Front"></td>
<td width="50%"><img src="build-log/photos/2026-09-13-feetech-build-handheld.jpg" alt="Handheld"></td>
</tr></table>

**15 HD-1910s are all equipped with IDs and installed into the body.** Head, neck, legs, feet, not a few.

**Problem found**: HD-1910 is similar in appearance to XL330 (34×20×23 vs 20×34×26), but**The steering wheel is different - HD-1910 is convex, XL330 is recessed**.
The original structural parts are designed according to the concave steering wheel and cannot be installed directly. My colleague changed all the parts that match the steering wheel:

```
left_upper_leg / right_upper_leg   Upper leg          Hip pitch Knee-length helm position
leg                                Calf          Knee and ankle helm position
trunk_base                         Torso Base       Hip yaw Steering gear position
yaw2roll                           Yaw to roll     Hip yaw Steering wheel → Hip roll
bearing_roll                       Bearing roller       Hip roll Bearing seat
01-upper_leg_rigidity_plate        Upper leg reinforcement plate
99-yaw_roll_motion                 Head yaw/roll  Two variants
```

The modified SolidWorks drawing at that time (`-FT` suffix) corresponding to 9 STEPs
[CAD Repository v2.0](https://github.com/fanhao375/microduck-replica-cad/releases/tag/v2.0).**Now to download the model or print project, please go to [microduck-replica-cad](https://github.com/fanhao375/microduck-replica-cad) Select the corresponding version**; Do not regard this historical record as the latest printing guide.

**Next step**: Bench pass bus (URT-2 → Radxa), see [Debug log](DEBUG-LOG.md).
