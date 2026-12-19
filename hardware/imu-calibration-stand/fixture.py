"""HOME-pose fixture for the microDuck: an L of base + back wall whose pads are cut from the real duck CAD.

The fixture sits on the stand's foot plate (three pegs) and tilts with it. It holds the duck in its HOME pose:

  firm (they set the pose)          sole pockets (0.3 mm fit), trunk back pads (0.2 mm), trunk seats (0.2 mm)
                                    and a hook-and-loop strap through two wall slots round the trunk
  check (0.5 mm gap, never touch)   heel, shin, knee, thigh and head pads

The trunk is fixed in x (back pads), z (seats under the shell) and held by the strap; each foot is fixed in x, y
and yaw by its pocket. With both ends of each leg fixed, every leg joint has one HOME value, so a check pad that
touches, or a gap that is visibly wrong, means that joint is not at HOME.

Loading: hold the duck about 3 mm up, slide it straight back to the wall, lower it into the pockets, close the
strap. Every pad is shaped for that path (checked below).

Pads come straight from the posed CAD (duck/cache/duck_home.pkl, written by duck/pose_duck.py): the duck's back
surface is rasterised at 0.1 mm, swept over the 3 mm lowering, offset by the gap, and turned into a printable solid.

Frame: x = beak, y = duck's left, z up; z = 0 is the pocket floor (= the soles). In the stand the floor is at
stand.FLOOR_Z. Units mm.

Prints (both lying on the wall's back face, pads up, no supports; print/step and print/stl hold them that way):
  fixture_lower   base + lower wall + all pads except the head   (about 150 x 101 x 195 mm)
  fixture_head    upper wall with the head pad, lapped onto the lower wall with four 6 x 13 pegs
The pads and nests are rasterised here; fixture_brep.py turns them into exact solids for STEP (and matching meshes for
STL and the checks below). Run: python3 duck/pose_duck.py <cad repo> --no-check ; python3 stand.py ; python3 fixture.py
"""
import json
import os
import pickle
import sys

import cadquery as cq
import cv2
import numpy as np
import trimesh

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import stand as S  # noqa: E402

CACHE = os.path.join(HERE, "duck", "cache", "duck_home.pkl")

GAP_FIRM = 0.2          # Trunk pads and seats: print clearance only
GAP_CHECK = 0.5         # Check pads
FOOT_FIT = 0.3          # Sole pockets: clearance all round
LIFT = 5.0              # Loading path: slide back 5 mm up, then lower
POCKET = 4.0            # Sole nests: height of the base top above the lowest sole point
UNDER = S.FIX_UNDER     # Base below the pocket floor
STEP = 0.1              # Raster step for the pads
SAMPLE = 0.05           # Allowance for the surface between raster samples (measured: see verify)
WALL_T = 7.0
SPLIT_Z = 190.0         # Lower / head piece joint
TOP_Z = 254.0
LAP = 6.0               # Head piece lap behind the lower wall
PEG_D = 6.0 + S.CL

# name, kind, links the pad may touch, y range, z range (fixture frame)
PADS = [
    ("trunk_left", "firm", ("trunk_base",), (21.0, 31.5), (120.0, 157.0)),
    ("trunk_right", "firm", ("trunk_base",), (-31.5, -21.0), (120.0, 157.0)),
    ("thigh_left", "check", ("upper_leg_left",), (40.0, 70.0), (74.0, 106.0)),
    ("thigh_right", "check", ("upper_leg_right",), (-70.0, -40.0), (74.0, 106.0)),
    ("knee_left", "check", ("upper_leg_left", "leg"), (32.0, 61.0), (50.0, 70.0)),
    ("knee_right", "check", ("upper_leg_right", "leg_2"), (-61.0, -32.0), (50.0, 70.0)),
    ("shin_left", "check", ("leg",), (25.0, 55.0), (22.0, 47.0)),
    ("shin_right", "check", ("leg_2",), (-55.0, -25.0), (22.0, 47.0)),
    ("heel_left", "check", ("ankle_left",), (18.0, 60.0), (POCKET, 18.0)),
    ("heel_right", "check", ("ankle_right",), (-61.0, -21.0), (POCKET, 18.0)),
    ("head", "check", ("jaw_soft",), (-22.0, 22.0), (222.0, 250.0)),
]
SEAT_Y = (23.0, 31.0)   # Trunk seats under the shell, beside the battery (|y|)
SEAT_FRONT = -33.5      # Stop short of the power bracket (x -31.5)
SEAT_T = 8.0
RAW = {}                # Raster data behind the pads and nests, kept for the B-rep build (fixture_brep.py)


# ---------------- Duck ----------------

def load_duck():
    with open(CACHE, "rb") as f:
        parts = pickle.load(f)
    tris, link, pid = [], [], []
    for p in parts:
        tris.append(p["v"][p["f"]])
        link += [p["link"]] * len(p["f"])
        pid += [p["id"]] * len(p["f"])
    return parts, np.vstack(tris), np.array(link), np.array(pid)


def zbuffer(tris, labels, axis, u0, v0, st, nu, nv):
    """Nearest surface along +axis on a (u, v) grid (u, v = the other two axes, in order). Returns depth, label."""
    b, c = [k for k in range(3) if k != axis]
    U, V, W = tris[:, :, b], tris[:, :, c], tris[:, :, axis]
    i0 = np.ceil((U.min(1) - u0) / st - 0.5).astype(np.int64).clip(0, None)
    i1 = np.floor((U.max(1) - u0) / st - 0.5).astype(np.int64).clip(None, nu - 1)
    j0 = np.ceil((V.min(1) - v0) / st - 0.5).astype(np.int64).clip(0, None)
    j1 = np.floor((V.max(1) - v0) / st - 0.5).astype(np.int64).clip(None, nv - 1)
    den = (V[:, 1] - V[:, 2]) * (U[:, 0] - U[:, 2]) + (U[:, 2] - U[:, 1]) * (V[:, 0] - V[:, 2])
    keep = (i1 >= i0) & (j1 >= j0) & (np.abs(den) > 1e-12)
    span = np.maximum(i1 - i0, j1 - j0) + 1
    depth = np.full(nu * nv, np.inf)
    lab = np.full(nu * nv, -1, np.int64)
    lo = 1
    for hi in (1, 2, 4, 8, 16, 32, 64, 128, 1 << 30):
        sel = np.where(keep & (span >= lo) & (span <= hi))[0]
        lo = hi + 1
        if not len(sel):
            continue
        k = int(min(hi, span[sel].max()))
        di = np.arange(k)
        chunk = max(1, 3_000_000 // (k * k))
        for s in range(0, len(sel), chunk):
            t = sel[s:s + chunk]
            ii = i0[t, None, None] + di[None, :, None]
            jj = j0[t, None, None] + di[None, None, :]
            u = u0 + (ii + 0.5) * st
            v = v0 + (jj + 0.5) * st
            Ut, Vt, Wt, dt = U[t, :, None, None], V[t, :, None, None], W[t, :, None, None], den[t, None, None]
            l0 = ((Vt[:, 1] - Vt[:, 2]) * (u - Ut[:, 2]) + (Ut[:, 2] - Ut[:, 1]) * (v - Vt[:, 2])) / dt
            l1 = ((Vt[:, 2] - Vt[:, 0]) * (u - Ut[:, 2]) + (Ut[:, 0] - Ut[:, 2]) * (v - Vt[:, 2])) / dt
            l2 = 1 - l0 - l1
            ok = (l0 >= -1e-9) & (l1 >= -1e-9) & (l2 >= -1e-9) & (ii <= i1[t, None, None]) & (jj <= j1[t, None, None])
            w = (l0 * Wt[:, 0] + l1 * Wt[:, 1] + l2 * Wt[:, 2])[ok]
            cell = (jj * nu + ii)[ok]
            lt = np.broadcast_to(labels[t, None, None], ok.shape)[ok]
            np.minimum.at(depth, cell, w)
            win = w <= depth[cell]
            lab[cell[win]] = lt[win]
    return depth.reshape(nv, nu), lab.reshape(nv, nu)


# ---------------- Grid solids ----------------

def clean_mask(m, open_px=2):
    m = m.astype(np.uint8)
    if open_px:
        k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * open_px + 1, 2 * open_px + 1))
        m = cv2.morphologyEx(m, cv2.MORPH_OPEN, k)
    n, cc, stats, _ = cv2.connectedComponentsWithStats(m, connectivity=4)
    if n > 1:
        m = (cc == 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))).astype(np.uint8)
    inv = (1 - m).astype(np.uint8)                       # Fill holes
    n, cc, _, _ = cv2.connectedComponentsWithStats(np.pad(inv, 1), connectivity=4)
    m = np.where((cc[1:-1, 1:-1] != cc[0, 0]) & (inv > 0), 1, m)
    m = m.astype(bool)
    while True:                                          # No cells meeting only at a corner (keeps it manifold)
        a = m[:-1, :-1] & m[1:, 1:] & ~m[:-1, 1:] & ~m[1:, :-1]
        b = m[:-1, 1:] & m[1:, :-1] & ~m[:-1, :-1] & ~m[1:, 1:]
        if not (a.any() or b.any()):
            return m
        m[:-1, 1:] |= a
        m[:-1, :-1] |= b


def grid_solid(mask, top, bot, u0, v0, st, axes):
    """Solid over the masked cells of a (u, v) grid, from w = bot to w = top (both per corner).
    axes = indices of (u, v, w) in xyz."""
    nv, nu = mask.shape
    jj, ii = np.mgrid[0:nv + 1, 0:nu + 1]
    uu, vv = u0 + ii * st, v0 + jj * st
    nidx = (nv + 1) * (nu + 1)

    def pts(w):
        p = np.zeros((nidx, 3))
        p[:, axes[0]], p[:, axes[1]], p[:, axes[2]] = uu.ravel(), vv.ravel(), w.ravel()
        return p
    verts = np.vstack([pts(top), pts(bot)])
    cid = lambda j, i: j * (nu + 1) + i  # noqa: E731
    J, I = np.where(mask)
    a, b, c, d = cid(J, I), cid(J, I + 1), cid(J + 1, I + 1), cid(J + 1, I)
    faces = [np.c_[a, b, c], np.c_[a, c, d], np.c_[a + nidx, c + nidx, b + nidx], np.c_[a + nidx, d + nidx, c + nidx]]
    pm = np.pad(mask, 1)
    for dj, di, e0, e1 in ((0, -1, (0, 0), (1, 0)), (0, 1, (1, 1), (0, 1)), (-1, 0, (0, 1), (0, 0)), (1, 0, (1, 0), (1, 1))):
        edge = mask & ~pm[1 + dj:nv + 1 + dj, 1 + di:nu + 1 + di]
        J, I = np.where(edge)
        p0, p1 = cid(J + e0[0], I + e0[1]), cid(J + e1[0], I + e1[1])
        faces += [np.c_[p0, p1, p1 + nidx], np.c_[p0, p1 + nidx, p0 + nidx]]
    m = trimesh.Trimesh(verts, np.vstack(faces), process=True)
    m.remove_unreferenced_vertices()
    m.fix_normals(multibody=True)
    if m.volume < 0:
        m.invert()
    return m


def corner_min(vals, mask):
    nv, nu = mask.shape
    c = np.full((nv + 1, nu + 1), np.inf)
    for dj in (0, 1):
        for di in (0, 1):
            sub = c[dj:dj + nv, di:di + nu]
            np.minimum(sub, np.where(mask, vals, np.inf), out=sub)
    return c


def erode_gap(D, gap, st):
    """Pad surface that keeps `gap` (3D, sphere offset) from the surface D(u, v) along +w."""
    r = int(np.ceil(gap / st))
    out = D - gap
    for dj in range(-r, r + 1):
        for di in range(-r, r + 1):
            d2 = (dj * st) ** 2 + (di * st) ** 2
            if d2 > gap * gap or (dj == 0 and di == 0):
                continue
            sh = np.full_like(D, np.inf)
            sh[max(0, -dj):D.shape[0] - max(0, dj), max(0, -di):D.shape[1] - max(0, di)] = \
                D[max(0, dj):D.shape[0] - max(0, -dj), max(0, di):D.shape[1] - max(0, -di)]
            out = np.minimum(out, sh - np.sqrt(gap * gap - d2))
    return out


def simplify(m, eps=0.01):
    import manifold3d as mf
    M = mf.Manifold(mf.Mesh(vert_properties=np.asarray(m.vertices, np.float32), tri_verts=np.asarray(m.faces, np.uint32)))
    o = M.simplify(eps).to_mesh()
    return trimesh.Trimesh(np.asarray(o.vert_properties)[:, :3], np.asarray(o.tri_verts), process=True)


# ---------------- Build ----------------

def build():
    parts, tris, link, pid = load_duck()
    links = sorted(set(link))
    lidx = np.searchsorted(links, link)
    x_rear = tris[:, :, 0].min()
    xw_f = np.floor((x_rear - 4.0) * 2) / 2         # Wall front: 4 mm behind the rearmost point of the duck
    xw_b = xw_f - WALL_T
    soles = tris[np.isin(link, ("ankle_left", "ankle_right"))]
    x_front = np.ceil(soles[:, :, 0].max() + FOOT_FIT + 6)

    # Back view of the duck: nearest surface along +x on a (y, z) grid
    y0, z0 = -80.0, -1.0
    ny, nz = int(160 / STEP), int((TOP_Z + 1) / STEP)
    near = tris[:, :, 0].min(1) < 0
    D, L = zbuffer(tris[near], lidx[near], 0, y0, z0, STEP, ny, nz)
    lift = int(round(LIFT / STEP))                    # Lowering sweep: the duck passes z .. z + LIFT
    Ds = D.copy()
    for s in range(1, lift + 1):
        Ds[s:] = np.minimum(Ds[s:], D[:-s])

    pads, info = {}, []
    Fk = {"firm": erode_gap(Ds, GAP_FIRM + SAMPLE, STEP), "check": erode_gap(Ds, GAP_CHECK + SAMPLE, STEP)}
    for name, kind, want, (ya, yb), (za, zb) in PADS:
        gap = GAP_FIRM if kind == "firm" else GAP_CHECK
        i0, i1 = int((ya - y0) / STEP) - 2, int((yb - y0) / STEP) + 3      # Work on the pad's own window
        j0, j1 = int((za - z0) / STEP) - 2, int((zb - z0) / STEP) + 3
        F, Lw = Fk[kind][j0:j1, i0:i1], L[j0:j1, i0:i1]
        jj, ii = np.mgrid[0:j1 - j0, 0:i1 - i0]
        yc, zc = y0 + (i0 + ii + 0.5) * STEP, z0 + (j0 + jj + 0.5) * STEP
        m = (yc >= ya) & (yc <= yb) & (zc >= za) & (zc <= zb) & np.isin(Lw, [links.index(w) for w in want])
        m &= np.isfinite(F) & (F > xw_f + 0.8)
        cap = np.percentile(F[m], 98)              # Filled holes in the mask must not reach past the part
        m = clean_mask(m)
        F = np.minimum(F, cap)
        RAW.setdefault("pads", {})[name] = (F.copy(), m.copy(), y0 + i0 * STEP, z0 + j0 * STEP, STEP)
        top = corner_min(F, m)
        top = np.where(np.isfinite(top), top, xw_f)
        pads[name] = grid_solid(m, top, np.full_like(top, xw_f - 1.0), y0 + i0 * STEP, z0 + j0 * STEP, STEP, (1, 2, 0))
        face = F[m & np.isfinite(F)]
        g = (Ds[j0:j1, i0:i1] - F)[m & np.isfinite(F) & np.isin(Lw, [links.index(w) for w in want])]
        info.append({"pad": name, "kind": kind, "gap_mm": gap, "area_cm2": round(m.sum() * STEP * STEP / 100, 1),
                     "gap_along_x_mm_median_p90": [round(float(np.median(g)), 2), round(float(np.percentile(g, 90)), 2)],
                     "depth_from_wall_mm": [round(float(face.min() - xw_f), 1), round(float(face.max() - xw_f), 1)]})
    del Fk, D

    # Trunk seats: under the shell, beside the battery
    shell = [p for p in parts if p["link"] == "trunk_base" and p["kind"] != "pcb"]
    zs = []
    for sy in (1, -1):
        v = np.vstack([p["v"] for p in shell])
        sel = (v[:, 0] < SEAT_FRONT + 1) & (v[:, 0] > xw_f) & (sy * v[:, 1] > SEAT_Y[0] - 1) & (sy * v[:, 1] < SEAT_Y[1] + 1)
        zs.append(v[sel, 2].min())
    seat_top = min(zs) - GAP_FIRM

    # Base + lower wall (CadQuery), then pads unioned and pockets cut as meshes
    lw = (cq.Workplane("YZ").workplane(offset=xw_b)
          .polyline([(-64, -UNDER), (64, -UNDER), (64, 30), (74, 45), (74, 115), (46, 115), (46, SPLIT_Z), (-46, SPLIT_Z),
                     (-46, 115), (-74, 115), (-74, 45), (-64, 30)]).close().extrude(WALL_T))   # Corners clear the
    #                                                                       tilt frame's side beams at 25 deg roll
    base = cq.Workplane("XY").box(x_front - xw_b, 148, UNDER + POCKET, centered=False).translate((xw_b, -74, -UNDER))
    body = lw.union(base)
    for sy in (1, -1):
        g = (cq.Workplane("XZ").workplane(offset=-sy * 64 if sy > 0 else 64)
             .polyline([(xw_f - 0.5, POCKET), (-38, POCKET), (xw_f - 0.5, 40)]).close().extrude(6 * (1 if sy > 0 else -1)))
        body = body.union(g)
        seat = trimesh.creation.box(extents=(SEAT_FRONT - xw_f + 1, SEAT_Y[1] - SEAT_Y[0], SEAT_T))
        seat.apply_translation(((SEAT_FRONT + xw_f - 1) / 2, sy * sum(SEAT_Y) / 2, seat_top - SEAT_T / 2))
        pads["seat_left" if sy > 0 else "seat_right"] = seat
        RAW.setdefault("seats", []).append((((SEAT_FRONT + xw_f - 1) / 2, sy * sum(SEAT_Y) / 2, seat_top - SEAT_T / 2),
                                            (SEAT_FRONT - xw_f + 1, SEAT_Y[1] - SEAT_Y[0], SEAT_T)))
        slot = cq.Workplane("XY").box(WALL_T + 2, 4, 28, centered=False).translate((xw_b - 1, sy * 38 - 2, 125))
        body = body.cut(slot)
    for x, y in S.FIX_PEGS:                                      # Pegs into the foot plate
        body = body.cut(cq.Workplane("XY").workplane(offset=-UNDER - 1).center(x, y).circle(PEG_D / 2).extrude(UNDER + POCKET + 2))
    for y, z in ((15, 162), (-15, 162), (15, 180), (-15, 180)):  # Pegs from the head piece's lap
        body = body.cut(cq.Workplane("YZ").workplane(offset=xw_b - 1).center(y, z).circle(PEG_D / 2).extrude(WALL_T + 2))
    arrow = cq.Workplane("XY").workplane(offset=POCKET - 0.8).polyline([(x_front - 22, -8), (x_front - 6, 0), (x_front - 22, 8)]).close().extrude(1)
    body = body.cut(arrow)

    head = (cq.Workplane("YZ").workplane(offset=xw_b).center(0, (SPLIT_Z + TOP_Z) / 2).rect(60, TOP_Z - SPLIT_Z).extrude(WALL_T)
            .union(cq.Workplane("YZ").workplane(offset=xw_b - LAP).center(0, (150 + TOP_Z) / 2).rect(60, TOP_Z - 150).extrude(LAP)))
    for y, z in ((15, 162), (-15, 162), (15, 180), (-15, 180)):
        head = head.cut(cq.Workplane("YZ").workplane(offset=xw_b - LAP - 1).center(y, z).circle(PEG_D / 2).extrude(LAP + 2))

    def mesh(w):
        p = os.path.join("/tmp", "_fix.stl")
        cq.exporters.export(w, p, tolerance=0.02, angularTolerance=0.1)
        return trimesh.load(p)

    lower = trimesh.boolean.union([mesh(body)] + [m for n, m in pads.items() if n != "head"], engine="manifold")
    upper = trimesh.boolean.union([mesh(head), pads["head"]], engine="manifold")

    # Sole nests: the underside of each sole, widened sideways by the fit (the soles are rounded at the edge, so
    # a flat pocket would only catch the rim). The flat of the sole rests on the nest; the curved rim has FOOT_FIT.
    st = 0.1
    xa, ya = np.floor(soles[:, :, 0].min()) - 2, -66.0
    nx, nyy = int((x_front - xa) / st), int(132 / st)
    zb, _ = zbuffer(soles, np.zeros(len(soles), int), 2, xa, ya, st, nx, nyy)   # Underside of the feet (inf: none)
    r = int(round(FOOT_FIT / st))
    zn = zb.copy()
    for dj in range(-r, r + 1):
        for di in range(-r, r + 1):
            if dj * dj + di * di > r * r:
                continue
            sh = np.full_like(zb, np.inf)
            sh[max(0, -dj):nyy - max(0, dj), max(0, -di):nx - max(0, di)] = zb[max(0, dj):nyy - max(0, -dj), max(0, di):nx - max(0, -di)]
            zn = np.minimum(zn, sh)
    mk = clean_mask(zn < POCKET, 0)
    zn = np.where(mk, np.minimum(zn, POCKET), POCKET)
    cut = grid_solid(mk, np.full((nyy + 1, nx + 1), POCKET + 0.3), corner_min(zn, mk), xa, ya, st, (0, 1, 2))
    flat = mk & np.isfinite(zb) & (zb - zn < 0.01)
    meta_nest = {"nest_depth_mm": POCKET, "rim_fit_mm": FOOT_FIT, "sole_area_resting_cm2": round(float(flat.sum() * st * st / 100), 1)}
    lower = trimesh.boolean.difference([lower, cut], engine="manifold")
    RAW.update(wall_front=float(xw_f), wall_back=float(xw_b), body=body, head=head, seat_top=float(seat_top),
               nest=(zn.copy(), mk.copy(), float(xa), float(ya), st))

    lower, upper = simplify(lower), simplify(upper)   # Within 0.01 mm of the exact solid; keeps the STL small
    meta = {**meta_nest, "wall_front_x": float(xw_f), "wall_back_x": float(xw_b), "base_front_x": float(x_front),
            "seat_top_z": round(float(seat_top), 2), "pads": info}
    return lower, upper, pads, cut, meta


# ---------------- Verification against the duck CAD ----------------

def verify(lower, upper, pads, pockets):
    """Gaps at every pad, pocket and seat; the loading path; returns a report dict."""
    import fcl
    parts, tris, link, pid = load_duck()
    near = (tris[:, :, 0].min(1) < -5) | (tris[:, :, 2].min(1) < 6)     # Only what can reach the fixture

    def bvh(v, f):
        m = fcl.BVHModel()
        m.beginModel(len(v), len(f))
        m.addSubModel(np.asarray(v, float), np.asarray(f, np.int32))
        m.endModel()
        return m

    def tri_bvh(t):
        return bvh(t.reshape(-1, 3), np.arange(len(t) * 3).reshape(-1, 3))

    def dist(a, b, ta=None):
        oa = fcl.CollisionObject(a, fcl.Transform() if ta is None else fcl.Transform(ta[:3, :3], ta[:3, 3]))
        req, res = fcl.DistanceRequest(enable_nearest_points=True), fcl.DistanceResult()
        d = fcl.distance(oa, fcl.CollisionObject(b, fcl.Transform()), req, res)
        return d, res.nearest_points

    duck_all = tri_bvh(tris[near])
    rep = {"pads": [], "pockets": {}, "loading": None}
    checks = [(n, k, w) for n, k, w, _, _ in PADS] + [("seat_left", "firm", ("trunk_base",)), ("seat_right", "firm", ("trunk_base",))]
    for name, kind, want in checks:
        m = pads[name]
        pm = bvh(m.vertices, m.faces)
        d_all, _ = dist(pm, duck_all)
        d_own, _ = dist(pm, tri_bvh(tris[np.isin(link, want)]))
        rep["pads"].append({"pad": name, "kind": kind, "design_gap": GAP_FIRM if kind == "firm" else GAP_CHECK,
                            "closest_to_its_part_mm": round(d_own, 2), "closest_to_any_part_mm": round(d_all, 2)})
    low = bvh(lower.vertices, lower.faces)
    for side in ("ankle_left", "ankle_right"):            # Nests: resting contact, nothing passes into the fixture
        t = tris[link == side]
        lifted = np.eye(4)
        lifted[2, 3] = 0.02
        rep["pockets"][side] = {"sole_lowest_z_mm": round(float(t[:, :, 2].min()), 2),
                                "rests_on_nest": bool(dist(tri_bvh(t), low)[0] <= 0.01),
                                "clear_when_lifted_0.02mm": bool(dist(tri_bvh(t), low, lifted)[0] > 0)}
    hd, _ = dist(bvh(upper.vertices, upper.faces), duck_all)
    rep["head_piece_closest_mm"] = round(hd, 2)
    # Loading path: 3 mm up, slide back from 40 mm in front, then lower
    fix = bvh(*[np.vstack([lower.vertices, upper.vertices]), np.vstack([lower.faces, upper.faces + len(lower.vertices)])])
    worst, hits = (1e9, None), 0
    path = [(dx, LIFT) for dx in np.arange(40, -0.01, -1.0)] + [(0.0, dz) for dz in np.arange(LIFT, 0.2, -0.25)]
    for dx, dz in path:
        T = np.eye(4)
        T[:3, 3] = (dx, 0, dz)
        d, _ = dist(duck_all, fix, T)
        hits += d <= 0
        if d < worst[0]:
            worst = (d, (float(dx), float(dz)))
    rep["loading"] = {"steps": len(path), "steps_touching": int(hits), "closest_mm": round(worst[0], 2),
                      "at_dx_dz": worst[1], "note": f"slid back {LIFT:g} mm up, then lowered to 0.25 mm above the floor"}
    return rep


def tilt_check(lower, upper):
    """Stand vs fixture + duck at all 49 detent combinations (uses the stand STLs from stand.py)."""
    import fcl
    parts, tris, _, _ = load_duck()
    duck = trimesh.Trimesh(tris.reshape(-1, 3), np.arange(len(tris) * 3).reshape(-1, 3), process=True)
    duck = duck.simplify_quadric_decimation(percent=0.95)
    moving = trimesh.util.concatenate([duck, lower, upper])
    moving.apply_translation((0, 0, S.FLOOR_Z))
    load = lambda n: trimesh.load(os.path.join(S.OUT, f"{n}.stl"))  # noqa: E731
    fixed = {n: load(n) for n in ("base_left", "base_right", "base_tail", "pedestal_left", "pedestal_right",
                                  "column_1", "column_2", "column_3", "boom")}
    rot = lambda ax, deg: trimesh.transformations.rotation_matrix(np.radians(deg), ax, [0, 0, S.H])  # noqa: E731
    cm = trimesh.collision.CollisionManager()
    for n, mh in fixed.items():
        cm.add_object(n, mh)
    cm.add_object("tilt_frame", load("tilt_frame"))
    plate = load("foot_plate")
    worst, rows = (1e9, None), []
    angles = (-25, -20, -15, 0, 15, 20, 25)
    for pitch in angles:
        for roll in angles:
            tp = rot([0, 1, 0], pitch)
            cm.set_transform("tilt_frame", tp)
            T = tp @ rot([1, 0, 0], roll)
            d, name = cm.min_distance_single(moving, transform=T, return_name=True)
            if d < worst[0]:
                worst = (d, (pitch, roll, name))
            rows.append(d)
    # The fixture must also sit on the plate without clashing with it (pegs aside)
    dp = trimesh.collision.CollisionManager()
    dp.add_object("plate", plate)
    d_plate = dp.min_distance_single(trimesh.util.concatenate([duck, upper]).apply_translation((0, 0, S.FLOOR_Z)))
    return {"closest_mm": round(float(worst[0]), 1), "at_pitch_roll_part": worst[1],
            "duck_and_head_piece_to_plate_mm": round(float(d_plate), 1)}


FIX_PRINT = (("y", -90),)   # Back face of the wall on the bed, pads up


if __name__ == "__main__":
    import fixture_brep
    _, _, mesh_pads, pockets, meta = build()                  # Raster meshes (the reference the pads come from)
    (lower_b, upper_b), (lower, upper), pads = fixture_brep.build(RAW, RAW["seats"], POCKET)
    pads.update(seat_left=mesh_pads["seat_left"], seat_right=mesh_pads["seat_right"])
    os.makedirs(S.OUT, exist_ok=True)
    lower.export(os.path.join(S.OUT, "fixture_lower.stl"))
    upper.export(os.path.join(S.OUT, "fixture_head.stl"))
    rot = trimesh.transformations.rotation_matrix(-np.pi / 2, [0, 1, 0])
    for nm, solid, m in (("fixture_lower", lower_b, lower), ("fixture_head", upper_b, upper)):
        bb = S.export_print(nm, solid, FIX_PRINT)                     # STEP from the solid ...
        pm = m.copy()                                               # ... STL from the matching mesh, same placement
        pm.apply_transform(rot)
        c = pm.bounds
        pm.apply_translation((-(c[0][0] + c[1][0]) / 2, -(c[0][1] + c[1][1]) / 2, -c[0][2]))
        pm.export(os.path.join(S.PRINT_DIR, "stl", f"{nm}.stl"))
        e = m.extents
        print(f"{nm:14s} watertight={m.is_watertight} {e[0]:.1f} x {e[1]:.1f} x {e[2]:.1f} mm  volume {m.volume / 1000:.0f} cm3"
              f"  on the bed {bb.xlen:.1f} x {bb.ylen:.1f}, {bb.zlen:.1f} tall")
    with open(os.path.join(HERE, "duck", "fixture_build.json"), "w") as f:
        json.dump(meta, f, indent=1)
    print(json.dumps(meta, indent=1))
    rep = verify(lower, upper, pads, pockets)
    rep["tilt"] = tilt_check(lower, upper)
    with open(os.path.join(HERE, "duck", "fixture_check.json"), "w") as f:
        json.dump(rep, f, indent=1)
    print(json.dumps(rep, indent=1))
