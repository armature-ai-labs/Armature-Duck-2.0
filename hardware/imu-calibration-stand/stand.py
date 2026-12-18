"""microDuck IMU calibration stand: parametric CadQuery model (fully 3D printed).

The duck stands at HOME on a two-axis tilt table whose top is levelled with printed shims. Spring-free printed pins
lock the table at 0, +-15, +-20 and +-25 deg in pitch (beak down / up) and roll (left / right side down). A rear
column and boom carry a slack elastic tether to a strap round the trunk: it only catches a fall, and for
commissioning (torque off) a shorter tether lets the duck hang.

Frame: x = forward (beak), y = duck's left, z = up. z = 0 is the top face of the base. Units: mm.
Every part fits a 200 x 200 mm bed. Run: python3 stand.py  ->  out/*.stl, out/stand.step, out/stand.glb
Non-printed: an elastic cord (about 3 mm) and a hook-and-loop strap (20-25 mm) round the trunk.
Duck numbers come from the training MJCF (STAND): soles x -19..33, |y| 22..62; trunk x -47..35, z 76..162 above sole.
"""
import math
import os

import cadquery as cq

# ---------------- Parameters ----------------
CL = 0.4                  # Hole clearance
H = 75.0                  # Height of both tilt axes above the base top
PX, PY, PT = 130.0, 164.0, 8.0     # Foot plate size; plate top at H - 6
PLATE_TOP = H - 6.0
T = 8.0                   # Wall / plate thickness of the gimbal parts
R1, R2 = 40.0, 55.0       # Detent radii above the axis
DET_R1 = (-20, 20)        # Angles on the inner radius
DET_R2 = (-25, -15, 0, 15, 25)   # Angles on the outer radius
PIN = 8.0                 # Pivot pin diameter
DPIN = 6.0                # Detent pin diameter
TOP = H + R2 + 9          # Top of the detent tabs and arcs

FRAME_X = PX / 2 + 1.0            # Inner face of the frame's front / back walls
FRAME_Y = PY / 2 + 3.0            # Inner face of the frame's side beams (plate corners swing to 83.2)
FRAME_Z0 = H - 36.0               # Bottom of the frame ring
FRAME_Z1 = H + 12.0               # Top of the ring (tabs and arcs rise above)
PED_Y = FRAME_Y + T + 0.5         # Inner face of the pedestals

BASE_X, BASE_Y, BASE_T = 100.0, 125.0, 8.0   # Base halves: x -100..100, y 0..+-125
LAP = 15.0
TAIL_X0 = -170.0
COL = 24.0                # Column section
COL_X = -140.0
BOOM_END_X = -55.0        # Tether drops just behind the trunk (trunk back at x = -47)
COL_TOP = 380.0
COL_SPLIT = 180.0
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")


def hole_y(wp, x, z, d, y0, y1):
    """Through hole along y at (x, z) between y0 and y1."""
    return wp.cut(cq.Workplane("XZ").workplane(offset=-y1).center(x, z).circle(d / 2).extrude(y1 - y0))


def hole_x(wp, y, z, d, x0, x1):
    return wp.cut(cq.Workplane("YZ").workplane(offset=x0).center(y, z).circle(d / 2).extrude(x1 - x0))


def hole_z(wp, x, y, d, z0, z1):
    return wp.cut(cq.Workplane("XY").workplane(offset=z0).center(x, y).circle(d / 2).extrude(z1 - z0))


def arc_pts(angles, r):
    return [(r * math.sin(math.radians(a)), H + r * math.cos(math.radians(a))) for a in angles]


def label(wp, text, plane, origin, size=5.0, depth=0.6):
    """Engrave text on a face (best effort: skipped if no font is available)."""
    try:
        t = cq.Workplane(plane, origin=origin).text(text, size, -depth, combine=False, halign="center", valign="center")
        return wp.cut(t)
    except Exception:  # noqa: BLE001
        return wp


# ---------------- Gimbal ----------------

def foot_plate():
    """Moving part of the roll axis. Duck stands here; tabs at the front and back carry the roll pins."""
    p = cq.Workplane("XY").box(PX, PY, T, centered=(True, True, False)).translate((0, 0, PLATE_TOP - T))
    for sx in (-1, 1):                              # Tabs rising at the front / back ends
        tab = (cq.Workplane("YZ").workplane(offset=sx * (PX / 2) - (T if sx > 0 else 0))
               .center(0, (PLATE_TOP - T + TOP) / 2).rect(34, TOP - PLATE_TOP + T).extrude(T))
        p = p.union(tab)
    for sx in (-1, 1):
        x0 = sx * PX / 2 - (T if sx > 0 else 0)
        p = hole_x(p, 0, H, PIN + CL, x0 - 1, x0 + T + 1)
        for r in (R1, R2):
            p = hole_x(p, 0, H + r, DPIN + CL, x0 - 1, x0 + T + 1)
    for sy in (-1, 1):                              # Sole pockets (1.5 mm) from the MJCF sole outline + 2 mm
        p = p.cut(cq.Workplane("XY").workplane(offset=PLATE_TOP - 1.5).center(7, sy * 42).rect(56, 44).extrude(2))
    arrow = (cq.Workplane("XY").workplane(offset=PLATE_TOP - 0.8)
             .polyline([(38, -10), (58, 0), (38, 10)]).close().extrude(1))
    p = p.cut(arrow)
    p = label(p, "beak", "XY", (46, -18, PLATE_TOP), 6)
    p = p.cut(cq.Workplane("XY").workplane(offset=PLATE_TOP - 0.6).rect(PX - 30, 1.2).extrude(1))   # Centre lines
    p = p.cut(cq.Workplane("XY").workplane(offset=PLATE_TOP - 0.6).center(-PX / 2 + 8, 0).rect(10, 1.2).extrude(1))
    return p


def frame():
    """Moving part of the pitch axis; fixed part of the roll axis (carries the roll detent arcs)."""
    outer = cq.Workplane("XY").box(2 * (FRAME_X + T), 2 * (FRAME_Y + T), FRAME_Z1 - FRAME_Z0, centered=(True, True, False))
    inner = cq.Workplane("XY").box(2 * FRAME_X, 2 * FRAME_Y, FRAME_Z1 - FRAME_Z0 + 2, centered=(True, True, False)).translate((0, 0, -1))
    f = outer.cut(inner).translate((0, 0, FRAME_Z0))
    arc_w = 2 * (R2 * math.sin(math.radians(25)) + 9)
    for sx in (-1, 1):                              # Front / back walls rise into roll detent arcs
        x0 = sx * FRAME_X if sx > 0 else -FRAME_X - T
        up = cq.Workplane("YZ").workplane(offset=x0).center(0, (FRAME_Z1 - 1 + TOP) / 2).rect(arc_w, TOP - FRAME_Z1 + 1).extrude(T)
        f = f.union(up)
        f = hole_x(f, 0, H, PIN + CL, x0 - 1, x0 + T + 1)
        for r, angs in ((R1, DET_R1), (R2, DET_R2)):
            for (y, z) in arc_pts(angs, r):
                f = hole_x(f, y, z, DPIN + CL, x0 - 1, x0 + T + 1)
        if sx > 0:
            for r, angs in ((R1, DET_R1), (R2, DET_R2)):
                for a, (y, z) in zip(angs, arc_pts(angs, r)):
                    txt = "0" if a == 0 else ("L" if a > 0 else "R") + str(abs(a))   # Hole at +y serves "left side down"
                    f = label(f, txt, cq.Plane(origin=(x0 + T, y, z + 7), xDir=(0, -1, 0), normal=(1, 0, 0)), (0, 0, 0), 3.5)
    for sy in (-1, 1):                              # Side beams: pitch pins and the moving detent holes
        y0 = sy * FRAME_Y if sy > 0 else -FRAME_Y - T
        tab = cq.Workplane("XZ").workplane(offset=-(y0 + T)).center(0, (FRAME_Z1 - 1 + TOP) / 2).rect(34, TOP - FRAME_Z1 + 1).extrude(T)
        f = f.union(tab)
        f = hole_y(f, 0, H, PIN + CL, y0 - 1, y0 + T + 1)
        for r in (R1, R2):
            f = hole_y(f, 0, H + r, DPIN + CL, y0 - 1, y0 + T + 1)
    return f


def pedestal(side):
    """Fixed part of the pitch axis: pivot hole, pitch detent arcs, outward foot flange with gussets."""
    y0 = PED_Y if side > 0 else -PED_Y - T
    prof = [(-60, 0), (60, 0), (36, TOP), (-36, TOP)]
    p = cq.Workplane("XZ").workplane(offset=-(y0 + T)).polyline(prof).close().extrude(T)
    yo = y0 + T if side > 0 else y0 - 20
    p = p.union(cq.Workplane("XY").box(120, 20, 6, centered=(True, False, False)).translate((0, yo, 0)))
    for gx in (-50, 50):
        g = (cq.Workplane("YZ").workplane(offset=gx - 2)
             .polyline([(y0 + T if side > 0 else y0, 6), (yo + (20 if side > 0 else 0), 6), (y0 + T if side > 0 else y0, 30)])
             .close().extrude(4))
        p = p.union(g)
    p = hole_y(p, 0, H, PIN + CL, y0 - 1, y0 + T + 1)
    for r, angs in ((R1, DET_R1), (R2, DET_R2)):
        for (x, z) in arc_pts(angs, r):
            p = hole_y(p, x, z, DPIN + CL, y0 - 1, y0 + T + 1)
    face_y = y0 + T if side > 0 else y0
    nrm = (0, 1, 0) if side > 0 else (0, -1, 0)
    for r, angs in ((R1, DET_R1), (R2, DET_R2)):
        for a, (x, z) in zip(angs, arc_pts(angs, r)):
            txt = "0" if a == 0 else ("dn" if a > 0 else "up") + str(abs(a))      # Hole at +x serves "beak down"
            p = label(p, txt, cq.Plane(origin=(x, face_y, z + 7), xDir=(side, 0, 0), normal=nrm), (0, 0, 0), 3.5)
    yc = yo + 10
    for x in (-45, 0, 45):
        p = hole_z(p, x, yc, DPIN + CL, -1, 7)
    return p


# ---------------- Base, column, boom ----------------

def base_half(side):
    """side +1 = duck's left half (carries the lap tongue), -1 = right half."""
    y_lo, y_hi = (0, BASE_Y) if side > 0 else (-BASE_Y, 0)
    b = cq.Workplane("XY").box(2 * BASE_X, BASE_Y, BASE_T, centered=(True, False, False)).translate((0, y_lo, -BASE_T))
    lap = cq.Workplane("XY").box(2 * BASE_X, LAP, BASE_T / 2, centered=(True, False, False)).translate((0, -LAP, -BASE_T))
    b = b.union(lap) if side > 0 else b.cut(lap)
    for x in (-70, 0, 70):                          # Seam pegs
        b = hole_z(b, x, -LAP / 2, DPIN + CL, -BASE_T - 1, 1)
    rear = cq.Workplane("XY").box(LAP, 50, BASE_T / 2, centered=(False, False, False)).translate((-BASE_X, min(0, side * 50), -BASE_T / 2))
    b = b.cut(rear)                                 # Rebate for the tail lap
    b = hole_z(b, -BASE_X + LAP / 2, side * 30, DPIN + CL, -BASE_T - 1, 1)
    yc = side * (PED_Y + T + 10)                    # Pedestal pegs (blind)
    for x in (-45, 0, 45):
        b = hole_z(b, x, yc, DPIN + CL, -6, 1)
    foot = cq.Workplane("XY").workplane(offset=-BASE_T - 6).center(85, side * 108).circle(12).extrude(6)
    b = b.union(foot)
    b = hole_z(b, 85, side * 108, DPIN + CL, -BASE_T - 7, -BASE_T - 1)
    b = label(b, "L" if side > 0 else "R", "XY", (60, side * 60, 0), 10)
    return b


def tail():
    t = cq.Workplane("XY").box(-BASE_X - TAIL_X0, 100, BASE_T, centered=(False, True, False)).translate((TAIL_X0, 0, -BASE_T))
    lap = cq.Workplane("XY").box(LAP, 100, BASE_T / 2, centered=(False, True, False)).translate((-BASE_X, 0, -BASE_T / 2))
    t = t.union(lap)
    for s in (-1, 1):
        t = hole_z(t, -BASE_X + LAP / 2, s * 30, DPIN + CL, -BASE_T - 1, 1)
    boss = cq.Workplane("XY").box(COL + 16, COL + 16, 30, centered=(True, True, False)).translate((COL_X, 0, 0))
    t = t.union(boss).cut(cq.Workplane("XY").box(COL + CL, COL + CL, 31, centered=(True, True, False)).translate((COL_X, 0, 0)))
    t = hole_y(t, COL_X, 15, 4.4, -30, 30)
    foot = cq.Workplane("XY").workplane(offset=-BASE_T - 6).center(-160, 0).circle(12).extrude(6)
    t = t.union(foot)
    t = hole_z(t, -160, 0, DPIN + CL, -BASE_T - 7, -BASE_T - 1)
    return t


def column(lower):
    z0, z1 = (0, COL_SPLIT) if lower else (COL_SPLIT, COL_TOP)
    c = cq.Workplane("XY").box(COL, COL, z1 - z0, centered=(True, True, False)).translate((COL_X, 0, z0))
    if lower:
        c = c.union(cq.Workplane("XY").box(14, 14, 18, centered=(True, True, False)).translate((COL_X, 0, COL_SPLIT)))
        c = hole_y(c, COL_X, 15, 4.4, -20, 20)
        c = hole_y(c, COL_X, COL_SPLIT + 9, 4.4, -20, 20)
    else:
        c = c.cut(cq.Workplane("XY").box(14 + CL, 14 + CL, 19, centered=(True, True, False)).translate((COL_X, 0, COL_SPLIT)))
        c = hole_y(c, COL_X, COL_SPLIT + 9, 4.4, -20, 20)
        c = hole_y(c, COL_X, COL_TOP - 15, 4.4, -20, 20)
    return c


def boom():
    s = COL + 12
    b = cq.Workplane("XY").box(s, s, 36, centered=(True, True, False)).translate((COL_X, 0, COL_TOP - 30))
    b = b.cut(cq.Workplane("XY").box(COL + CL, COL + CL, 31, centered=(True, True, False)).translate((COL_X, 0, COL_TOP - 31)))
    arm_x0 = COL_X + s / 2 - 1
    arm = cq.Workplane("XY").box(BOOM_END_X + 12 - arm_x0, 20, 16, centered=(False, True, False)).translate((arm_x0, 0, COL_TOP - 10))
    b = b.union(arm)
    b = hole_y(b, COL_X, COL_TOP - 15, 4.4, -30, 30)
    b = hole_z(b, BOOM_END_X, 0, 6, COL_TOP - 11, COL_TOP + 7)             # Cord hole
    cleat = (cq.Workplane("XY").workplane(offset=COL_TOP - 11).center(BOOM_END_X - 14, 0)
             .polyline([(-3, -10.5), (3, -10.5), (0.6, -1.2), (-0.6, -1.2)]).close().extrude(18))
    return b.cut(cleat)                              # V-cleat: pinch the cord to set the length


# ---------------- Small parts ----------------

def pivot_pin():
    """Head + shaft + groove for the clip. Grip length: two 8 mm walls + 0.5 mm gap."""
    grip = 2 * T + 0.5
    p = cq.Workplane("XY").circle(7).extrude(3).faces(">Z").workplane().circle(PIN / 2 - 0.1).extrude(grip + 4)
    groove = cq.Workplane("XY").workplane(offset=3 + grip + 0.3).circle(PIN / 2 + 1).circle(PIN / 2 - 0.8).extrude(1.4)
    return p.cut(groove)


def pin_clip():
    c = cq.Workplane("XY").circle(7).circle(PIN / 2 - 0.7).extrude(1.2)
    return c.cut(cq.Workplane("XY").center(5, 0).rect(10, PIN - 2.4).extrude(2))


def detent_pin():
    """Pull ring + 6 mm shaft long enough for two walls; a small bump keeps it from sliding out."""
    ring = cq.Workplane("XY").circle(11).circle(7).extrude(4)
    shaft = cq.Workplane("XY").center(11 + 0.5, 0).rect(1, 1).extrude(1)
    p = ring.union(cq.Workplane("YZ").workplane(offset=10).circle(DPIN / 2 - 0.15).extrude(2 * T + 8)
                   .translate((0, 0, 2)))
    bump = cq.Workplane("YZ").workplane(offset=10 + 2 * T + 3).center(DPIN / 2 - 0.4, 2).circle(0.8).extrude(2)
    return p.union(bump).union(shaft)


def peg(length=11.0):
    return cq.Workplane("XY").circle(DPIN / 2 - 0.1).extrude(length).edges(">Z or <Z").chamfer(0.6)


def shim(t):
    """Stackable levelling shim: disc with a pin on top and a socket underneath."""
    s = cq.Workplane("XY").circle(12).extrude(t).faces(">Z").workplane().circle(DPIN / 2 - 0.1).extrude(4)
    s = s.cut(cq.Workplane("XY").workplane(offset=-0.01).circle(DPIN / 2 + CL / 2).extrude(min(t, 2.4) if t >= 1.0 else 0.01))
    return label(s, f"{t:g}", "XY", (0, 7, t), 4.5, 0.4)


def col_pin():
    return cq.Workplane("XY").circle(2.05).extrude(COL + 10)


# ---------------- Assembly + export ----------------

def duck_ghost():
    """Rough envelope of the duck at HOME for the assembly view only (not printed)."""
    z = PLATE_TOP
    g = cq.Workplane("XY")
    parts = [cq.Workplane("XY").box(52, 40, 30, centered=(False, False, False)).translate((-19, s * 22 if s > 0 else -62, z))
             for s in (1, -1)]
    parts += [cq.Workplane("XY").box(16, 16, 50, centered=True).translate((5, s * 40, z + 55)) for s in (1, -1)]
    parts.append(cq.Workplane("XY").box(82, 64, 86, centered=(False, True, False)).translate((-47, 0, z + 76)))
    parts.append(cq.Workplane("XY").sphere(40).translate((15, 0, z + 232)))
    for p in parts:
        g = g.union(p)
    return g


PRINTS = {   # name: (builder, count, note)
    "base_left": (lambda: base_half(1), 1, "flat, top face up"),
    "base_right": (lambda: base_half(-1), 1, "flat, top face up"),
    "base_tail": (tail, 1, "flat"),
    "pedestal_left": (lambda: pedestal(1), 1, "on its side (x up), no supports"),
    "pedestal_right": (lambda: pedestal(-1), 1, "on its side (x up), no supports"),
    "tilt_frame": (frame, 1, "upright as modelled"),
    "foot_plate": (foot_plate, 1, "upright as modelled (tabs up)"),
    "column_lower": (lambda: column(True), 1, "lying down"),
    "column_upper": (lambda: column(False), 1, "lying down"),
    "boom": (boom, 1, "as modelled"),
    "pivot_pin": (pivot_pin, 4, "head down, 100% infill"),
    "pin_clip": (pin_clip, 4, "flat; PETG if possible"),
    "detent_pin": (detent_pin, 2, "ring flat"),
    "peg_6x11": (peg, 13, "upright, 100% infill"),
    "column_pin": (col_pin, 3, "upright, 100% infill"),
    "shim_0.4": (lambda: shim(0.4), 3, "flat"),
    "shim_0.8": (lambda: shim(0.8), 3, "flat"),
    "shim_1.6": (lambda: shim(1.6), 3, "flat"),
    "shim_3.2": (lambda: shim(3.2), 3, "flat"),
}

COLORS = {"base_left": "gray80", "base_right": "gray80", "base_tail": "gray80", "pedestal_left": "steelblue",
          "pedestal_right": "steelblue", "tilt_frame": "seagreen", "foot_plate": "darkorange", "column_lower": "gray50",
          "column_upper": "gray50", "boom": "gray50"}


def build(pitch=0.0, roll=0.0):
    a = cq.Assembly(name="imu_calibration_stand")
    shapes = {k: PRINTS[k][0]() for k in COLORS}
    for k in ("base_left", "base_right", "base_tail", "pedestal_left", "pedestal_right", "column_lower", "column_upper", "boom"):
        a.add(shapes[k], name=k, color=cq.Color(COLORS[k]))
    pitch_loc = cq.Location((0, 0, H)) * cq.Location((0, 0, 0), (0, 1, 0), pitch) * cq.Location((0, 0, -H))
    roll_loc = cq.Location((0, 0, H)) * cq.Location((0, 0, 0), (1, 0, 0), roll) * cq.Location((0, 0, -H))
    gim = cq.Assembly(name="pitch", loc=pitch_loc)
    gim.add(shapes["tilt_frame"], name="tilt_frame", color=cq.Color(COLORS["tilt_frame"]))
    rollg = cq.Assembly(name="roll", loc=roll_loc)
    rollg.add(shapes["foot_plate"], name="foot_plate", color=cq.Color(COLORS["foot_plate"]))
    rollg.add(duck_ghost(), name="duck_envelope", color=cq.Color(0.85, 0.85, 0.9, 0.35))
    gim.add(rollg)
    a.add(gim)
    return a, shapes


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for name, (fn, count, note) in PRINTS.items():
        shape = fn()
        bb = shape.val().BoundingBox()
        cq.exporters.export(shape, os.path.join(OUT, f"{name}.stl"), tolerance=0.05, angularTolerance=0.15)
        print(f"{name:16s} x{count:<2d} {bb.xlen:6.1f} x {bb.ylen:6.1f} x {bb.zlen:6.1f} mm  ({note})")
    assy, _ = build()
    assy.save(os.path.join(OUT, "stand.step"))
    assy.save(os.path.join(OUT, "stand.glb"))
    print("assembly exported")
