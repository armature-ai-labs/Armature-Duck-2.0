"""Exact solids (B-rep) of the HOME fixture, for STEP export.

fixture.py builds the pads and sole nests as meshes from a 0.1 mm raster of the duck CAD. A mesh exported to STEP
would be thousands of triangular faces. Here every pad top and every nest floor becomes one bilinear (degree 1)
B-spline face on a 0.5 mm grid, and the rest of the fixture is the same CadQuery solid as before.

The grid is conservative: every node is lowered until the surface is below the raster at every 0.1 mm sample, so
no pad comes closer to the duck than the mesh version did. fixture.py checks the result against the duck CAD again.
"""
import numpy as np
import cadquery as cq
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
from OCP.Geom import Geom_BSplineSurface
from OCP.gp import gp_Pnt
from OCP.TColgp import TColgp_Array2OfPnt
from OCP.TColStd import TColStd_Array1OfInteger, TColStd_Array1OfReal

GRID = 0.5      # Node spacing of the B-spline faces


def corner_min(T):
    """Values at the corners of a grid of cells: the lowest of the (up to 4) cells meeting at each corner."""
    nv, nu = T.shape
    c = np.full((nv + 1, nu + 1), np.inf)
    for dj in (0, 1):
        for di in (0, 1):
            np.minimum(c[dj:dj + nv, di:di + nu], T, out=c[dj:dj + nv, di:di + nu])
    return c


def lower_grid(T, c0, c1, st, e0, e1, h=GRID):
    """Node values of a bilinear surface over [e0[0], e1[0]] x [e0[1], e1[1]] that stays at or below the samples
    T[j, i] taken at (c0 + i * st, c1 + j * st). Returns node coordinates (u, v) and values S[j, i]."""
    nu_c = max(2, int(np.ceil((e1[0] - e0[0]) / h)) + 1)
    nv_c = max(2, int(np.ceil((e1[1] - e0[1]) / h)) + 1)
    U = np.linspace(e0[0], e1[0], nu_c)
    V = np.linspace(e0[1], e1[1], nv_c)
    hu, hv = U[1] - U[0], V[1] - V[0]
    nv, nu = T.shape
    uc = c0 + np.arange(nu) * st
    vc = c1 + np.arange(nv) * st
    # Each sample's coarse cell and weights
    iu = np.clip(((uc - U[0]) / hu).astype(int), 0, nu_c - 2)
    iv = np.clip(((vc - V[0]) / hv).astype(int), 0, nv_c - 2)
    fu = np.clip((uc - U[iu]) / hu, 0, 1)
    fv = np.clip((vc - V[iv]) / hv, 0, 1)
    # Start from the samples nearest each node
    ju = np.clip(np.rint((U - c0) / st).astype(int), 0, nu - 1)
    jv = np.clip(np.rint((V - c1) / st).astype(int), 0, nv - 1)
    S = T[np.ix_(jv, ju)].astype(float).copy()
    IU, IV = np.meshgrid(iu, iv)
    FU, FV = np.meshgrid(fu, fv)
    W = [((1 - FU) * (1 - FV), IV, IU), (FU * (1 - FV), IV, IU + 1), ((1 - FU) * FV, IV + 1, IU), (FU * FV, IV + 1, IU + 1)]
    nrm = sum(w * w for w, _, _ in W)

    def value(S):
        return sum(w * S[a, b] for w, a, b in W)
    # Smallest drops first: each sample above T asks its 4 nodes for the least-squares share of its excess; each
    # node takes the largest share asked of it. This keeps cliffs from pulling whole cells down.
    for _ in range(60):
        viol = value(S) - T
        if viol.max() <= 1e-6:
            break
        need = np.where(viol > 0, viol / nrm, 0.0)
        drop = np.zeros_like(S)
        for w, a, b in W:
            np.maximum.at(drop, (a.ravel(), b.ravel()), (w * need).ravel())
        S -= drop
    S = np.maximum(S, T.min())               # Nothing needs to go below the lowest sample (cliffs can pull nodes deep)
    # Then a final pass that guarantees S <= T at every sample
    for _ in range(3):
        viol = np.maximum(value(S) - T, 0.0)
        if viol.max() <= 1e-9:
            break
        cell = np.zeros((nv_c - 1, nu_c - 1))
        np.maximum.at(cell, (IV.ravel(), IU.ravel()), viol.ravel())
        drop = np.zeros_like(S)
        for dj in (0, 1):
            for di in (0, 1):
                d = drop[dj:dj + nv_c - 1, di:di + nu_c - 1]
                np.maximum(d, cell, out=d)
        S -= drop
    return U, V, S


def bspline_face(P):
    """Degree 1 B-spline face through the node grid P[j, i] = (x, y, z)."""
    nv, nu = P.shape[:2]
    poles = TColgp_Array2OfPnt(1, nu, 1, nv)
    for j in range(nv):
        for i in range(nu):
            poles.SetValue(i + 1, j + 1, gp_Pnt(*map(float, P[j, i])))

    def knots(n):
        k, m = TColStd_Array1OfReal(1, n), TColStd_Array1OfInteger(1, n)
        for a in range(n):
            k.SetValue(a + 1, float(a))
            m.SetValue(a + 1, 2 if a in (0, n - 1) else 1)
        return k, m
    ku, mu = knots(nu)
    kv, mv = knots(nv)
    surf = Geom_BSplineSurface(poles, ku, kv, mu, mv, 1, 1)
    return BRepBuilderAPI_MakeFace(surf, 1e-7).Face()


def height_solid(U, V, S, axes, sweep, cap):
    """Solid between the surface w = S(u, v) and the plane w = cap, over the node rectangle.
    axes = indices of (u, v, w) in xyz; sweep = +1 if the solid lies above the surface (w > S), -1 if below.
    Built face by face (surface, four flat sides, flat end) and sewn: booleans against a dense B-spline face are
    not reliable, this is."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakePolygon, BRepBuilderAPI_MakeWire, BRepBuilderAPI_Sewing
    from OCP.ShapeFix import ShapeFix_Solid
    from OCP.TopExp import TopExp
    from OCP.TopoDS import TopoDS
    uu, vv = np.meshgrid(U, V)
    P = np.zeros(S.shape + (3,))
    P[..., axes[0]], P[..., axes[1]], P[..., axes[2]] = uu, vv, S
    top = bspline_face(P)

    def down(p):
        q = [p.X(), p.Y(), p.Z()]
        q[axes[2]] = cap
        return gp_Pnt(*q)
    sew = BRepBuilderAPI_Sewing(1e-6)
    sew.Add(top)
    corners = []
    from OCP.BRepTools import BRepTools, BRepTools_WireExplorer
    ex = BRepTools_WireExplorer(BRepTools.OuterWire_s(top))
    while ex.More():
        e = ex.Current()
        p0 = BRep_Tool.Pnt_s(TopExp.FirstVertex_s(e, True))
        p1 = BRep_Tool.Pnt_s(TopExp.LastVertex_s(e, True))
        q0, q1 = down(p0), down(p1)
        w = BRepBuilderAPI_MakeWire()
        w.Add(e)
        w.Add(BRepBuilderAPI_MakeEdge(p1, q1).Edge())
        w.Add(BRepBuilderAPI_MakeEdge(q1, q0).Edge())
        w.Add(BRepBuilderAPI_MakeEdge(q0, p0).Edge())
        sew.Add(BRepBuilderAPI_MakeFace(w.Wire(), True).Face())
        corners.append(q0)
        ex.Next()
    poly = BRepBuilderAPI_MakePolygon()
    for q in corners:
        poly.Add(q)
    poly.Close()
    sew.Add(BRepBuilderAPI_MakeFace(poly.Wire(), True).Face())
    sew.Perform()
    shell = TopoDS.Shell_s(sew.SewedShape())
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeSolid
    fix = ShapeFix_Solid(BRepBuilderAPI_MakeSolid(shell).Solid())
    fix.Perform()
    solid = cq.Solid(fix.Solid())
    if solid.Volume() < 0:
        solid = cq.Solid(solid.wrapped.Reversed())
    return solid


def pad_grid(raw_pad, wall_front):
    """Grid of a pad (arguments for height_solid / heightfield_mesh): from 1 mm inside the wall to the pad surface (raster F, cells of 0.1 mm)."""
    F, m, u0, v0, st = raw_pad
    nv, nu = F.shape
    T = corner_min(np.where(np.isfinite(F), F, wall_front))      # As the mesh pads: each raster corner takes its
    U, V, S = lower_grid(T, u0, v0, st, (u0, v0), (u0 + nu * st, v0 + nv * st))   # lowest neighbouring cell
    return U, V, S, (1, 2, 0), -1, wall_front - 1.0


def nest_floors(raw_nest, pocket, margin=1.0):
    """Per sole: a box pocket (lo, size) to cut, and the grid of a floor solid to put back, whose top is the nest floor
    (raster zn) and which meets the base top at the pocket's edge. Cutting the B-spline floor straight out of the
    base is not reliable in OpenCascade; filling a box pocket back in is."""
    zn, mk, xa, ya, st = raw_nest
    import cv2
    deep = (mk & (zn < pocket - 1e-6)).astype(np.uint8)
    n, cc, stats, _ = cv2.connectedComponentsWithStats(deep, connectivity=8)
    out = []
    for c in range(1, n):
        if stats[c, cv2.CC_STAT_AREA] < 100:
            continue
        x, y, w, h = (stats[c, k] for k in (cv2.CC_STAT_LEFT, cv2.CC_STAT_TOP, cv2.CC_STAT_WIDTH, cv2.CC_STAT_HEIGHT))
        g = int(np.ceil(margin / st))
        i0, i1 = max(0, x - g), min(zn.shape[1], x + w + g)
        j0, j1 = max(0, y - g), min(zn.shape[0], y + h + g)
        T = corner_min(np.where(cc[j0:j1, i0:i1] == c, np.minimum(zn[j0:j1, i0:i1], pocket), pocket))
        e0 = (xa + i0 * st, ya + j0 * st)
        e1 = (xa + i1 * st, ya + j1 * st)
        U, V, S = lower_grid(T, e0[0], e0[1], st, e0, e1)
        S = np.minimum(S, pocket)
        S[0, :] = S[-1, :] = pocket                    # The rim of the window is the base top itself
        S[:, 0] = S[:, -1] = pocket
        bottom = float(S.min()) - 0.5
        box = (np.array([e0[0], e0[1], bottom]), np.array([e1[0] - e0[0], e1[1] - e0[1], pocket + 1 - bottom]))
        out.append((box, (U, V, S, (0, 1, 2), -1, bottom - 0.5)))
    return out


def heightfield_mesh(U, V, S, axes, sweep, cap):
    """The same solid as height_solid, as a mesh: two triangles per grid cell (for STL and the clearance checks)."""
    import trimesh
    nv, nu = S.shape
    uu, vv = np.meshgrid(U, V)

    def pts(w):
        p = np.zeros((nv * nu, 3))
        p[:, axes[0]], p[:, axes[1]], p[:, axes[2]] = uu.ravel(), vv.ravel(), w.ravel()
        return p
    N = nv * nu
    verts = np.vstack([pts(S), pts(np.full_like(S, cap))])
    jj, ii = np.mgrid[0:nv - 1, 0:nu - 1]
    a = (jj * nu + ii).ravel()
    b, c, d = a + 1, a + nu + 1, a + nu
    # Of the two ways to split a cell, take the one that stays on the solid's side of the bilinear face: the mesh
    # then holds all of the B-rep, so a clearance measured on it is never larger than the B-rep's.
    s_ = S.ravel()
    ac = (s_[a] + s_[c] > s_[b] + s_[d]) if sweep < 0 else (s_[a] + s_[c] < s_[b] + s_[d])
    t1 = np.where(ac[:, None], np.c_[a, b, c], np.c_[a, b, d])
    t2 = np.where(ac[:, None], np.c_[a, c, d], np.c_[b, c, d])
    faces = [t1, t2, t1[:, ::-1] + N, t2[:, ::-1] + N]
    ring = ([(0, i) for i in range(nu)] + [(j, nu - 1) for j in range(1, nv)]
            + [(nv - 1, i) for i in range(nu - 2, -1, -1)] + [(j, 0) for j in range(nv - 2, 0, -1)])
    r = np.array([j * nu + i for j, i in ring])
    r1 = np.roll(r, -1)
    faces += [np.c_[r, r1, r1 + N], np.c_[r, r1 + N, r + N]]
    m = trimesh.Trimesh(verts, np.vstack(faces), process=True)
    m.fix_normals()
    if m.volume < 0:
        m.invert()
    return m


def to_mesh(shape, tol=0.02):
    import os, tempfile, trimesh
    p = os.path.join(tempfile.gettempdir(), "_fixture_part.stl")
    cq.exporters.export(cq.Workplane().add(shape), p, tolerance=tol, angularTolerance=0.1)
    return trimesh.load(p)


def build(raw, seats, pocket):
    """B-rep lower piece and head piece, and meshes of both made from the same grids.
    seats = list of (center, size) boxes. Returns (lower, upper) solids, (lower, upper) meshes, pad meshes."""
    import trimesh
    wf = raw["wall_front"]
    grids = {n: pad_grid(p, wf) for n, p in raw["pads"].items()}
    pads = {n: height_solid(*g) for n, g in grids.items()}
    pad_m = {n: heightfield_mesh(*g) for n, g in grids.items()}
    boxes = [(np.asarray(c) - np.asarray(size) / 2, np.asarray(size)) for c, size in seats]
    floors = nest_floors(raw["nest"], pocket)
    body = raw["body"].val()
    cut = body.cut(*[cq.Solid.makeBox(*sz, cq.Vector(*lo)) for lo, sz in (f[0] for f in floors)])
    tools = [s for n, s in pads.items() if n != "head"] + [cq.Solid.makeBox(*sz, cq.Vector(*lo)) for lo, sz in boxes]
    lower = cut.fuse(*tools, *[height_solid(*f[1]) for f in floors]).clean()
    upper = raw["head"].val().fuse(pads["head"]).clean()

    mb = trimesh.boolean.difference([to_mesh(body)] + [trimesh.creation.box(bounds=[lo, lo + sz]) for lo, sz in (f[0] for f in floors)],
                                    engine="manifold")
    lower_m = trimesh.boolean.union([mb] + [m for n, m in pad_m.items() if n != "head"]
                                    + [trimesh.creation.box(bounds=[lo, lo + sz]) for lo, sz in boxes]
                                    + [heightfield_mesh(*f[1]) for f in floors], engine="manifold")
    upper_m = trimesh.boolean.union([to_mesh(raw["head"].val()), pad_m["head"]], engine="manifold")
    return (lower, upper), (lower_m, upper_m), pad_m
