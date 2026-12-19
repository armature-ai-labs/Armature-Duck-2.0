"""microDuck IMU calibration stand: parametric CadQuery model (fully 3D printed).

The duck stands at HOME on a two-axis tilt table, levelled with printed shims. Printed pins lock the table at
0, +-15, +-20 and +-25 deg in pitch (beak down / up) and roll (left / right side down). Both axes sit 100 mm up and
every detent hangs below them, so nothing tall stands beside the duck when it tilts. A rear column and boom carry
an optional slack tether. The duck itself stands in the HOME fixture (fixture.py): an L of base + back wall
whose pads are cut from the real duck CAD, pegged onto the foot plate.

Clearances are checked against the real duck: the v2.2 Feetech (HD-1910) assembly from fanhao375/microduck-replica-cad
(72 parts incl. the IMU, HUB, POGO, HAT and Zero boards), re-posed from its joint-zero pose to HOME with the training
MJCF kinematics (tools in duck/). See README.

Frame: x = forward (beak), y = duck's left, z = up. z = 0 is the top face of the base. Units: mm.
Every part fits a 200 x 200 mm bed and prints without supports (see PRINTS). Run: python3 stand.py  ->  out/*.stl
(assembly frame), print/step/*.step + print/stl/*.stl (print orientation), out/stand.step, out/stand.glb
Non-printed: an elastic cord (about 3 mm) and a hook-and-loop strap (20-25 mm) round the trunk.
Duck numbers come from the training MJCF (STAND): soles x -19..33, |y| 22..62; trunk x -47..35, z 76..162 above sole.
"""
import math
import os

import cadquery as cq

# ---------------- Parameters ----------------
CL = 0.4                  # Hole clearance
H = 100.0                 # Height of both tilt axes above the base top
PX, PY, PT = 130.0, 164.0, 8.0     # Foot plate size
PLATE_TOP = H + 14.0      # Plate sits above the axes; every detent hangs below them, clear of the duck
FIX_UNDER = 3.0           # HOME fixture (fixture.py) base below its pocket floor
FLOOR_Z = PLATE_TOP + FIX_UNDER   # Soles of the duck, standing in the fixture pockets
FIX_PEGS = ((-40.0, 64.0), (-40.0, -64.0), (-8.0, 0.0))   # Fixture locating pegs (6 mm) into the foot plate
T = 8.0                   # Wall / plate thickness of the gimbal parts
R1, R2 = 40.0, 55.0       # Detent radii below the axis
DET_R1 = (-20, 20)        # Angles on the inner radius
DET_R2 = (-25, -15, 0, 15, 25)   # Angles on the outer radius
PIN = 8.0                 # Pivot pin diameter
DPIN = 6.0                # Detent pin diameter
LOW = H - R2 - 9          # Bottom of the detent tabs and arcs

FRAME_X = PX / 2 + 1.0            # Inner face of the frame's front / back walls
FRAME_Y = PY / 2 + 3.0            # Inner face of the frame's side beams (plate corners swing to 83.2)
FRAME_Z0 = H - 36.0               # Bottom of the frame ring
FRAME_Z1 = H + 6.0                # Top of the ring
PED_Y = FRAME_Y + T + 0.5         # Inner face of the pedestals
PED_TOP = H + 12.0

BASE_X, BASE_Y, BASE_T = 100.0, 125.0, 8.0   # Base halves: x -100..100, y 0..+-125
SPLICE_T = 4.0            # Splice plates join the base pieces, flush in pockets on the top face (prints flat, no supports)
SEAM_SPLICE = (-80.0, 90.0, 15.0)            # Left / right halves: x0, x1, half width
SEAM_PEGS_X = (-55.0, 5.0, 65.0)             # ... pegs at y = +-7.5
TAIL_SPLICE = (-115.0, -85.0, 50.0)          # Halves / tail
TAIL_PEGS = ((-107.5, 30.0), (-107.5, -30.0), (-92.5, 30.0), (-92.5, -30.0))
TAIL_X0 = -235.0
FOOT_R, FOOT_H, FOOT_PIN = 12.0, 6.0, 7.0    # Separate printed feet: disc + pin into the base; shims slide onto the pin
BASE_FEET = ((85.0, 108.0), (85.0, -108.0))
TAIL_FEET = ((TAIL_X0 + 14.0, 38.0), (TAIL_X0 + 14.0, -38.0))
TENON = 12.0              # Column joints: square tenon turned 45 deg (a diamond) so it prints lying down without supports
COL = 24.0                # Column section
COL_X = -200.0            # Clears the fixture head piece and the head at 25 deg beak up
COL_SPLITS = (0.0, 150.0, 300.0, 440.0)
COL_TOP = COL_SPLITS[-1]
BOOM_END_X = -55.0        # Tether drops just behind the trunk (trunk back at x = -47)
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")


def hole_y(wp, x, z, d, y0, y1):
    """Through hole along y at (x, z) between y0 and y1."""
    return wp.cut(cq.Workplane("XZ").workplane(offset=-y1).center(x, z).circle(d / 2).extrude(y1 - y0))


def hole_x(wp, y, z, d, x0, x1):
    return wp.cut(cq.Workplane("YZ").workplane(offset=x0).center(y, z).circle(d / 2).extrude(x1 - x0))


def hole_z(wp, x, y, d, z0, z1):
    return wp.cut(cq.Workplane("XY").workplane(offset=z0).center(x, y).circle(d / 2).extrude(z1 - z0))


def tear_x(wp, y, z, d, x0, x1, tip=-1):
    """Through hole along x with a 45 deg point toward z * tip: prints round with the point up, no supports."""
    r, k = d / 2, d / 2 / math.sqrt(2)
    base = cq.Workplane("YZ").workplane(offset=x0)
    c = base.center(y, z).circle(r).extrude(x1 - x0)
    t = base.polyline([(y - k, z + tip * k), (y + k, z + tip * k), (y, z + tip * r * math.sqrt(2))]).close().extrude(x1 - x0)
    return wp.cut(c.union(t))


def tear_y(wp, x, z, d, y0, y1, tip=-1):
    """Through hole along y with a 45 deg point toward z * tip."""
    r, k = d / 2, d / 2 / math.sqrt(2)
    base = cq.Workplane("XZ").workplane(offset=-y1)
    c = base.center(x, z).circle(r).extrude(y1 - y0)
    t = base.polyline([(x - k, z + tip * k), (x + k, z + tip * k), (x, z + tip * r * math.sqrt(2))]).close().extrude(y1 - y0)
    return wp.cut(c.union(t))


def pitch_pts(angles, r):
    """Fixed pedestal holes: the frame's hole r below the axis, pitched by a (+ = beak down), lands at x = -r sin a."""
    return [(-r * math.sin(math.radians(a)), H - r * math.cos(math.radians(a))) for a in angles]


def roll_pts(angles, r):
    """Fixed frame holes: the plate's hole r below the axis, rolled by a (+ = right side down), lands at y = r sin a."""
    return [(r * math.sin(math.radians(a)), H - r * math.cos(math.radians(a))) for a in angles]


def label(wp, text, plane, origin, size=5.0, depth=0.6):
    """Engrave text on a face (best effort: skipped if no font is available)."""
    try:
        t = cq.Workplane(plane, origin=origin).text(text, size, -depth, combine=False, halign="center", valign="center")
        return wp.cut(t)
    except Exception:  # noqa: BLE001
        return wp


# ---------------- Gimbal ----------------

def foot_plate():
    """Moving part of the roll axis. Duck stands here; tabs hang below the front and back for the roll pins.
    Print it upside down (top face on the bed): the tabs then point up and need no supports. The holes in the tabs
    are teardrops whose point is up in that orientation."""
    p = cq.Workplane("XY").box(PX, PY, T, centered=(True, True, False)).translate((0, 0, PLATE_TOP - T))
    for sx in (-1, 1):
        x0 = sx * PX / 2 - (T if sx > 0 else 0)
        tab = cq.Workplane("YZ").workplane(offset=x0).center(0, (LOW + PLATE_TOP - T + 1) / 2).rect(34, PLATE_TOP - T + 1 - LOW).extrude(T)
        p = p.union(tab)
        p = tear_x(p, 0, H, PIN + CL, x0 - 1, x0 + T + 1)          # Teardrops: point up when printed upside down
        for r in (R1, R2):
            p = tear_x(p, 0, H - r, DPIN + CL, x0 - 1, x0 + T + 1)
    for x, y in FIX_PEGS:                           # The HOME fixture (fixture.py) sits on three pegs
        p = p.cut(cq.Workplane("XY").workplane(offset=PLATE_TOP - T - 1).center(x, y).circle((6.0 + CL) / 2).extrude(T + 2))
    for sy in (1, -1):                              # Beak arrow: a chevron of narrow grooves (this face prints on
        a0, a1 = cq.Vector(38, sy * 10, 0), cq.Vector(58, 0, 0)   # the bed, so a filled arrow would be a wide bridge)
        d = a1 - a0
        groove = (cq.Workplane("XY").workplane(offset=PLATE_TOP - 0.8).center((a0.x + a1.x) / 2, (a0.y + a1.y) / 2)
                  .transformed(rotate=(0, 0, math.degrees(math.atan2(d.y, d.x)))).rect(d.Length + 1.2, 1.2).extrude(1))
        p = p.cut(groove)
    p = label(p, "beak", "XY", (46, -18, PLATE_TOP), 6)
    p = p.cut(cq.Workplane("XY").workplane(offset=PLATE_TOP - 0.6).rect(PX - 30, 1.2).extrude(1))   # Centre lines
    return p


def frame():
    """Moving part of the pitch axis; fixed part of the roll axis. Every tab hangs below the ring, so it prints
    upside down (ring top on the bed) without supports and nothing rises beside the duck. Every hole is then
    horizontal, so each is a teardrop with its point up in that orientation."""
    outer = cq.Workplane("XY").box(2 * (FRAME_X + T), 2 * (FRAME_Y + T), FRAME_Z1 - FRAME_Z0, centered=(True, True, False))
    inner = cq.Workplane("XY").box(2 * FRAME_X, 2 * FRAME_Y, FRAME_Z1 - FRAME_Z0 + 2, centered=(True, True, False)).translate((0, 0, -1))
    f = outer.cut(inner).translate((0, 0, FRAME_Z0))
    arc_w = 2 * (R2 * math.sin(math.radians(25)) + 9)
    for sx in (-1, 1):                              # Front / back walls carry the roll pins and roll detent arcs
        x0 = sx * FRAME_X if sx > 0 else -FRAME_X - T
        down = cq.Workplane("YZ").workplane(offset=x0).center(0, (LOW + FRAME_Z0 + 1) / 2).rect(arc_w, FRAME_Z0 + 1 - LOW).extrude(T)
        f = f.union(down)
        f = tear_x(f, 0, H, PIN + CL, x0 - 1, x0 + T + 1)
        for r, angs in ((R1, DET_R1), (R2, DET_R2)):
            for a, (y, z) in zip(angs, roll_pts(angs, r)):
                f = tear_x(f, y, z, DPIN + CL, x0 - 1, x0 + T + 1)
                if sx > 0:
                    txt = "0" if a == 0 else ("R" if a > 0 else "L") + str(abs(a))
                    f = label(f, txt, cq.Plane(origin=(x0 + T, y, z - 6.5), xDir=(0, 1, 0), normal=(1, 0, 0)), (0, 0, 0), 3.5)
    for sy in (-1, 1):                              # Side beams: pitch pins and the moving pitch detent holes
        y0 = sy * FRAME_Y if sy > 0 else -FRAME_Y - T
        tab = cq.Workplane("XZ").workplane(offset=-(y0 + T)).center(0, (LOW + FRAME_Z0 + 1) / 2).rect(34, FRAME_Z0 + 1 - LOW).extrude(T)
        f = f.union(tab)
        f = tear_y(f, 0, H, PIN + CL, y0 - 1, y0 + T + 1)
        for r in (R1, R2):
            f = tear_y(f, 0, H - r, DPIN + CL, y0 - 1, y0 + T + 1)
    return f


def pedestal(side):
    """Fixed part of the pitch axis: pivot hole, pitch detent arcs below it, outward foot flange with gussets.
    Prints lying flat on its inner face: the pivot and detent holes are then vertical, so they come out round."""
    y0 = PED_Y if side > 0 else -PED_Y - T
    prof = [(-60, 0), (60, 0), (30, PED_TOP), (-30, PED_TOP)]
    p = cq.Workplane("XZ").workplane(offset=-(y0 + T)).polyline(prof).close().extrude(T)
    yo = y0 + T if side > 0 else y0 - 20
    p = p.union(cq.Workplane("XY").box(120, 20, 6, centered=(True, False, False)).translate((0, yo, 0)))
    for gx in (-50, 50):
        g = (cq.Workplane("YZ").workplane(offset=gx - 2)
             .polyline([(y0 + T if side > 0 else y0, 6), (yo + (20 if side > 0 else 0), 6), (y0 + T if side > 0 else y0, 30)])
             .close().extrude(4))
        p = p.union(g)
    p = hole_y(p, 0, H, PIN + CL, y0 - 1, y0 + T + 1)
    face_y = y0 + T if side > 0 else y0
    nrm = (0, 1, 0) if side > 0 else (0, -1, 0)
    for r, angs in ((R1, DET_R1), (R2, DET_R2)):
        for a, (x, z) in zip(angs, pitch_pts(angs, r)):
            p = hole_y(p, x, z, DPIN + CL, y0 - 1, y0 + T + 1)
            txt = "0" if a == 0 else ("dn" if a > 0 else "up") + str(abs(a))
            p = label(p, txt, cq.Plane(origin=(x, face_y, z - 6.5), xDir=(side, 0, 0), normal=nrm), (0, 0, 0), 3.5)
    yc = yo + 10
    for x in (-45, 0, 45):
        p = hole_z(p, x, yc, DPIN + CL, -1, 7)
    return p


# ---------------- Base, column, boom ----------------

def base_half(side):
    """side +1 = duck's left half, -1 = right half. Prints top face up: the feet are separate parts and the joints
    are splice plates in pockets on the top face, so nothing hangs over the bed."""
    y_lo = 0 if side > 0 else -BASE_Y
    b = cq.Workplane("XY").box(2 * BASE_X, BASE_Y, BASE_T, centered=(True, False, False)).translate((0, y_lo, -BASE_T))
    sx0, sx1, sw = SEAM_SPLICE                      # Seam splice pocket (half of it on each half)
    b = b.cut(cq.Workplane("XY").box(sx1 - sx0, sw, SPLICE_T + 1, centered=False).translate((sx0, 0 if side > 0 else -sw, -SPLICE_T)))
    for x in SEAM_PEGS_X:
        b = hole_z(b, x, side * sw / 2, DPIN + CL, -BASE_T - 1, 1)
    tx0, tx1, tw = TAIL_SPLICE                      # Tail splice pocket, rear edge
    b = b.cut(cq.Workplane("XY").box(tx1 + BASE_X, tw, SPLICE_T + 1, centered=False).translate((-BASE_X, 0 if side > 0 else -tw, -SPLICE_T)))
    for x, y in TAIL_PEGS:
        if x > -BASE_X and side * y > 0:
            b = hole_z(b, x, y, DPIN + CL, -BASE_T - 1, 1)
    yc = side * (PED_Y + T + 10)                    # Pedestal pegs (blind)
    for x in (-45, 0, 45):
        b = hole_z(b, x, yc, DPIN + CL, -6, 1)
    for x, y in BASE_FEET:                          # Foot pin socket (blind, from below)
        if side * y > 0:
            b = hole_z(b, x, y, DPIN + CL, -BASE_T - 1, -BASE_T + FOOT_PIN + 0.2)
    b = label(b, "L" if side > 0 else "R", "XY", (60, side * 60, 0), 10)
    return b


def tail():
    """Rear plate with the column socket. Prints top face up (socket up)."""
    t = cq.Workplane("XY").box(-BASE_X - TAIL_X0, 2 * TAIL_SPLICE[2], BASE_T, centered=(False, True, False)).translate((TAIL_X0, 0, -BASE_T))
    tx0, tx1, tw = TAIL_SPLICE
    t = t.cut(cq.Workplane("XY").box(-BASE_X - tx0, 2 * tw, SPLICE_T + 1, centered=(False, True, False)).translate((tx0, 0, -SPLICE_T)))
    for x, y in TAIL_PEGS:
        if x < -BASE_X:
            t = hole_z(t, x, y, DPIN + CL, -BASE_T - 1, 1)
    boss = cq.Workplane("XY").box(COL + 16, COL + 16, 30, centered=(True, True, False)).translate((COL_X, 0, 0))
    t = t.union(boss).cut(cq.Workplane("XY").box(COL + CL, COL + CL, 31, centered=(True, True, False)).translate((COL_X, 0, 0)))
    t = hole_y(t, COL_X, 15, 4.4, -30, 30)
    for x, y in TAIL_FEET:                          # Two rear feet: wider stance against the tall column
        t = hole_z(t, x, y, DPIN + CL, -BASE_T - 1, -BASE_T + FOOT_PIN + 0.2)
    return t


def splice(x0, x1, w, pegs):
    """Flat plate that drops into a top pocket across a joint; pegs go through it into the pieces below."""
    s_ = (cq.Workplane("XY").box(x1 - x0 - CL, 2 * w - CL, SPLICE_T, centered=(True, True, False))
          .translate(((x0 + x1) / 2, 0, -SPLICE_T)).edges(">Z").chamfer(0.5))
    for x, y in pegs:
        s_ = hole_z(s_, x, y, DPIN + CL, -SPLICE_T - 1, 1)
    return s_


def splice_seam():
    x0, x1, w = SEAM_SPLICE
    return splice(x0, x1, w, [(x, sy * w / 2) for x in SEAM_PEGS_X for sy in (1, -1)])


def splice_tail():
    return splice(*TAIL_SPLICE, TAIL_PEGS)


def diamond(side, z0, h):
    """Square of the given side turned 45 deg about z, on the column axis, from z0 up by h."""
    return (cq.Workplane("XY").workplane(offset=z0).center(COL_X, 0).transformed(rotate=(0, 0, 45))
            .rect(side, side).extrude(h))


def column(seg):
    """Column segment 0, 1 or 2 (bottom to top). Diamond tenon on top of 0 and 1, diamond mortise under 1 and 2.
    Prints lying on a side face: the diamond's lower faces are 45 deg, so neither needs supports."""
    z0, z1 = COL_SPLITS[seg], COL_SPLITS[seg + 1]
    c = cq.Workplane("XY").box(COL, COL, z1 - z0, centered=(True, True, False)).translate((COL_X, 0, z0))
    if seg == 0:
        c = hole_y(c, COL_X, 15, 4.4, -20, 20)
    else:
        c = c.cut(diamond(TENON + CL, z0 - 1, 20))
        c = hole_y(c, COL_X, z0 + 9, 4.4, -20, 20)
    if seg < 2:
        c = c.union(diamond(TENON, z1, 18))
        c = hole_y(c, COL_X, z1 + 9, 4.4, -20, 20)
    else:
        c = hole_y(c, COL_X, COL_TOP - 15, 4.4, -20, 20)
    return c


def boom():
    """Socket on the column top + arm with the cord hole and cleat. Prints upside down (arm top on the bed)."""
    s_ = COL + 12
    b = cq.Workplane("XY").box(s_, s_, 36, centered=(True, True, False)).translate((COL_X, 0, COL_TOP - 30))
    b = b.cut(cq.Workplane("XY").box(COL + CL, COL + CL, 31, centered=(True, True, False)).translate((COL_X, 0, COL_TOP - 31)))
    arm_x0 = COL_X + s_ / 2 - 1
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
    """Pull ring + 6 mm shaft long enough for two walls; a small bump keeps it from sliding out. The shaft is cut
    flat where it meets the bed, so the part lies flat and the round underside starts at 45 deg."""
    ring = cq.Workplane("XY").circle(11).circle(7).extrude(4)
    shaft = cq.Workplane("XY").center(11 + 0.5, 0).rect(1, 1).extrude(1)
    p = ring.union(cq.Workplane("YZ").workplane(offset=10).circle(DPIN / 2 - 0.15).extrude(2 * T + 8)
                   .translate((0, 0, 2)))
    bump = cq.Workplane("YZ").workplane(offset=10 + 2 * T + 3).center(DPIN / 2 - 0.4, 2).circle(0.8).extrude(2)
    p = p.union(bump).union(shaft)
    return p.cut(cq.Workplane("XY").box(80, 40, 5, centered=(True, True, False)).translate((10, 0, -5)))


def peg(length=11.0):
    return cq.Workplane("XY").circle(DPIN / 2 - 0.1).extrude(length).edges(">Z or <Z").chamfer(0.6)


def foot():
    """Foot: disc with a pin that goes up through any shims into the socket under the base."""
    f = cq.Workplane("XY").circle(FOOT_R).extrude(FOOT_H).edges("<Z").chamfer(0.4)
    pin = cq.Workplane("XY").workplane(offset=FOOT_H).circle(DPIN / 2 - 0.1).extrude(FOOT_PIN).faces(">Z").chamfer(0.6)
    return f.union(pin)


def shim(t, n):
    """Levelling washer: stacks on a foot's pin between the foot and the base. n notches on the rim mark the
    thickness (1 = 0.4, 2 = 0.8, 3 = 1.6, 4 = 3.2 mm), since text does not fit on the thin ones."""
    s_ = cq.Workplane("XY").circle(FOOT_R).circle((DPIN + CL) / 2).extrude(t)
    for k in range(n):
        a = math.radians(90 + 25 * (k - (n - 1) / 2))
        s_ = s_.cut(cq.Workplane("XY").workplane(offset=-1).center(FOOT_R * math.cos(a), FOOT_R * math.sin(a)).circle(1.2).extrude(t + 2))
    return s_


def col_pin():
    """Cross pin for the column joints, lying on a 0.6 mm flat (prints across its length, the strong way)."""
    r = 2.05
    p = cq.Workplane("YZ").circle(r).extrude(COL + 10).translate((0, 0, r - 0.6))
    return p.cut(cq.Workplane("XY").box(COL + 20, 10, 2, centered=(False, True, False)).translate((-5, 0, -2)))


# ---------------- Assembly + export ----------------

# Print orientation: rotations (axis, degrees) from the assembly frame, applied in order; then the part is moved
# onto the bed (lowest point at z = 0, centred in x and y). Every part prints with no supports in this orientation.
FLAT = ()
FLIP = (("x", 180),)
PRINTS = {   # name: (builder, count, orientation, how it lies on the bed, slicer settings)
    "base_left": (lambda: base_half(1), 1, FLAT, "top face up", "4 walls, 25% infill"),
    "base_right": (lambda: base_half(-1), 1, FLAT, "top face up", "4 walls, 25% infill"),
    "base_tail": (tail, 1, FLAT, "top face up, socket up", "4 walls, 25% infill"),
    "splice_seam": (splice_seam, 1, FLAT, "flat, chamfer up", "4 walls, 40% infill"),
    "splice_tail": (splice_tail, 1, FLAT, "flat, chamfer up", "4 walls, 40% infill"),
    "pedestal_left": (lambda: pedestal(1), 1, (("x", 90),), "lying flat, inner face down, flange and gussets up",
                      "4 walls, 30% infill"),
    "pedestal_right": (lambda: pedestal(-1), 1, (("x", -90),), "lying flat, inner face down, flange and gussets up",
                       "4 walls, 30% infill"),
    "tilt_frame": (frame, 1, FLIP, "upside down: ring top on the bed, tabs up", "4 walls, 30% infill"),
    "foot_plate": (foot_plate, 1, FLIP, "upside down: top face on the bed, tabs up", "4 walls, 30% infill"),
    "column_1": (lambda: column(0), 1, (("x", 90),), "lying on a side face, pin holes vertical", "4 walls, 25% infill"),
    "column_2": (lambda: column(1), 1, (("x", 90),), "lying on a side face, pin holes vertical", "4 walls, 25% infill"),
    "column_3": (lambda: column(2), 1, (("x", 90),), "lying on a side face, pin holes vertical", "4 walls, 25% infill"),
    "boom": (boom, 1, FLIP, "upside down: arm top on the bed, socket open at the top", "4 walls, 30% infill"),
    "pivot_pin": (pivot_pin, 4, FLAT, "head down", "100% infill"),
    "pin_clip": (pin_clip, 4, FLAT, "flat", "100% infill; PETG if you have it, so it springs"),
    "detent_pin": (detent_pin, 2, FLAT, "flat, on the ring and the shaft's flat", "100% infill"),
    "peg_6x8": (lambda: peg(8.0), 10, FLAT, "upright", "100% infill"),
    "peg_6x11": (peg, 9, FLAT, "upright", "100% infill"),
    "peg_6x13": (lambda: peg(13.0), 4, FLAT, "upright", "100% infill"),
    "column_pin": (col_pin, 4, FLAT, "lying on its flat", "100% infill"),
    "foot": (foot, 4, FLAT, "disc down, pin up", "100% infill"),
    "shim_0.4": (lambda: shim(0.4, 1), 4, FLAT, "flat", "100% infill"),
    "shim_0.8": (lambda: shim(0.8, 2), 4, FLAT, "flat", "100% infill"),
    "shim_1.6": (lambda: shim(1.6, 3), 4, FLAT, "flat", "100% infill"),
    "shim_3.2": (lambda: shim(3.2, 4), 4, FLAT, "flat", "100% infill"),
}
PRINT_DIR = os.path.join(os.path.dirname(OUT), "print")


def to_print(shape, orient):
    """cq Shape (or Workplane) turned to its print orientation and set on the bed, centred."""
    s_ = shape.val() if isinstance(shape, cq.Workplane) else shape
    for ax, deg in orient:
        s_ = s_.rotate(cq.Vector(0, 0, 0), cq.Vector(*{"x": (1, 0, 0), "y": (0, 1, 0), "z": (0, 0, 1)}[ax]), deg)
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    b = Bnd_Box()
    BRepBndLib.AddOptimal_s(s_.wrapped, b, False, False)     # Exact box (the default one is padded)
    x0, y0, z0, x1, y1, _ = b.Get()
    return s_.translate(cq.Vector(-(x0 + x1) / 2, -(y0 + y1) / 2, -z0))


def export_print(name, shape, orient):
    """print/step/<name>.step (solid B-rep) and print/stl/<name>.stl, both in the print orientation."""
    p = to_print(shape, orient)
    for sub in ("step", "stl"):
        os.makedirs(os.path.join(PRINT_DIR, sub), exist_ok=True)
    cq.exporters.export(cq.Workplane().add(p), os.path.join(PRINT_DIR, "step", f"{name}.step"))
    cq.exporters.export(cq.Workplane().add(p), os.path.join(PRINT_DIR, "stl", f"{name}.stl"), tolerance=0.02, angularTolerance=0.1)
    return p.BoundingBox()


COLORS = {"base_left": "gray80", "base_right": "gray80", "base_tail": "gray80", "splice_seam": "gray60",
          "splice_tail": "gray60", "pedestal_left": "steelblue",
          "pedestal_right": "steelblue", "tilt_frame": "seagreen", "foot_plate": "darkorange", "column_1": "gray50",
          "column_2": "gray50", "column_3": "gray50", "boom": "gray50"}


def build(pitch=0.0, roll=0.0):
    a = cq.Assembly(name="imu_calibration_stand")
    shapes = {k: PRINTS[k][0]() for k in COLORS}
    for k in ("base_left", "base_right", "base_tail", "splice_seam", "splice_tail", "pedestal_left", "pedestal_right",
              "column_1", "column_2", "column_3", "boom"):
        a.add(shapes[k], name=k, color=cq.Color(COLORS[k]))
    for i, (x, y) in enumerate(BASE_FEET + TAIL_FEET):
        a.add(foot(), name=f"foot_{i + 1}", loc=cq.Location((x, y, -BASE_T - FOOT_H)), color=cq.Color("gray30"))
    pitch_loc = cq.Location((0, 0, H)) * cq.Location((0, 0, 0), (0, 1, 0), pitch) * cq.Location((0, 0, -H))
    roll_loc = cq.Location((0, 0, H)) * cq.Location((0, 0, 0), (1, 0, 0), roll) * cq.Location((0, 0, -H))
    gim = cq.Assembly(name="pitch", loc=pitch_loc)
    gim.add(shapes["tilt_frame"], name="tilt_frame", color=cq.Color(COLORS["tilt_frame"]))
    rollg = cq.Assembly(name="roll", loc=roll_loc)
    rollg.add(shapes["foot_plate"], name="foot_plate", color=cq.Color(COLORS["foot_plate"]))
    gim.add(rollg)
    a.add(gim)
    return a, shapes


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for name, (fn, count, orient, lie, settings) in PRINTS.items():
        shape = fn()
        cq.exporters.export(shape, os.path.join(OUT, f"{name}.stl"), tolerance=0.05, angularTolerance=0.15)
        bb = export_print(name, shape, orient)
        print(f"{name:16s} x{count:<2d} on the bed {bb.xlen:6.1f} x {bb.ylen:6.1f}, {bb.zlen:6.1f} tall  ({lie})")
    assy, _ = build()
    assy.save(os.path.join(OUT, "stand.step"))
    assy.save(os.path.join(OUT, "stand.glb"))
    print("assembly exported")
