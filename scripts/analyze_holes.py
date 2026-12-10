#!/usr/bin/env python3
"""from STL Grid reverse hole feature for restoring fastener lists.

Ideas: CAD In the exported mesh, a hole is a cylindrical surface..
  1. Weld vertices and build patch adjacency graph
  2. Cut according to dihedral angle (break at sharp edge)), region-grow Produce ”smooth surface patch”’
  3. Each fitted cylinder: the normal direction is perpendicular to the axis -> Shaft = Normal covariance minimum eigenvector
  4. Fitting circle projected onto a plane with vertical axis -> diameter
  5. Normal direction towards axis = hole; away from the axis = Shaft/Boss

Usage:
    python scripts/analyze_holes.py <assets Directory> [Output json]
"""
import sys, os, struct, json, glob
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

SMOOTH_DEG   = 35.0     # Dihedral angle threshold: angles smaller than this are considered to belong to a smooth surface
AXIS_TOL     = 0.25     # |Normal·Shaft| Upper limit, if it exceeds the limit, it means it is not a cylindrical surface.
FIT_TOL      = 0.03     # Upper limit of relative residual error of circle fitting
MIN_FACES    = 6        # A cylindrical surface must have at least this many triangular surfaces
MIN_DIA, MAX_DIA = 0.8, 14.0   # Only holes of fastener size are concerned (mm)


def read_stl_mm(path):
    """Read binary STL, Back (N,3,3) Vertex array, unit mm."""
    b = open(path, 'rb').read()
    n = struct.unpack('<I', b[80:84])[0]
    a = np.frombuffer(b, dtype=np.uint8, count=n * 50, offset=84).reshape(n, 50)
    f = a[:, :48].copy().view('<f4').reshape(n, 12)
    return f[:, 3:12].reshape(n, 3, 3).astype(np.float64) * 1000.0


def weld(tris):
    """Merge duplicate vertices and return (Vertex table, Face index)."""
    P = tris.reshape(-1, 3)
    key = np.round(P, 4)
    _, idx, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    return P[idx], inv.reshape(-1, 3)


def face_normals(V, F):
    n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    L = np.linalg.norm(n, axis=1, keepdims=True)
    return n / np.where(L < 1e-12, 1, L)


def smooth_patches(V, F, N):
    """Cut according to the dihedral angle and gather the dough pieces into smooth curved pieces.."""
    nf = len(F)
    e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    e = np.sort(e, axis=1)
    fid = np.tile(np.arange(nf), 3)
    order = np.lexsort((e[:, 1], e[:, 0]))
    e, fid = e[order], fid[order]
    same = np.all(e[1:] == e[:-1], axis=1)          # Two adjacent records are on the same edge
    f1, f2 = fid[:-1][same], fid[1:][same]
    if len(f1) == 0:
        return np.zeros(nf, int), 1
    keep = np.einsum('ij,ij->i', N[f1], N[f2]) > np.cos(np.radians(SMOOTH_DEG))
    f1, f2 = f1[keep], f2[keep]
    g = coo_matrix((np.ones(len(f1)), (f1, f2)), shape=(nf, nf))
    return connected_components(g, directed=False)[1], connected_components(g, directed=False)[0]


def fit_circle(xy):
    """Kasa Algebraic circle fitting, return (center of circle, Radius, Relative residual)."""
    x, y = xy[:, 0], xy[:, 1]
    A = np.c_[x, y, np.ones(len(x))]
    b = x ** 2 + y ** 2
    try:
        s, *_ = np.linalg.lstsq(A, b, rcond=None)
    except np.linalg.LinAlgError:
        return None, None, 9e9
    cx, cy = s[0] / 2, s[1] / 2
    r2 = s[2] + cx ** 2 + cy ** 2
    if r2 <= 0:
        return None, None, 9e9
    r = np.sqrt(r2)
    resid = np.abs(np.hypot(x - cx, y - cy) - r).mean()
    return np.array([cx, cy]), r, resid / max(r, 1e-9)


def analyze(path):
    tris = read_stl_mm(path)
    V, F = weld(tris)
    N = face_normals(V, F)
    lab, k = smooth_patches(V, F, N)
    holes = []
    for p in range(k):
        sel = np.where(lab == p)[0]
        if len(sel) < MIN_FACES:
            continue
        n = N[sel]
        # The normal directions of the cylindrical surface are perpendicular to the axis -> The axis is the smallest eigenvector of the normal covariance matrix
        w, vec = np.linalg.eigh(n.T @ n)
        axis = vec[:, 0]
        if np.abs(n @ axis).max() > AXIS_TOL:
            continue
        pts = V[F[sel]].reshape(-1, 3)
        e1 = np.cross(axis, [1, 0, 0])
        if np.linalg.norm(e1) < 1e-6:
            e1 = np.cross(axis, [0, 1, 0])
        e1 /= np.linalg.norm(e1)
        e2 = np.cross(axis, e1)
        xy = np.c_[pts @ e1, pts @ e2]
        c, r, res = fit_circle(xy)
        if r is None or res > FIT_TOL:
            continue
        dia = 2 * r
        if not (MIN_DIA <= dia <= MAX_DIA):
            continue
        # Judgment of concavity and convexity: normal direction points to the axis = hole
        cen3 = c[0] * e1 + c[1] * e2
        fc = V[F[sel]].mean(1)
        radial = fc - (cen3 + np.outer(fc @ axis, axis))
        radial /= np.maximum(np.linalg.norm(radial, axis=1, keepdims=True), 1e-9)
        inward = (np.einsum('ij,ij->i', n, radial) < 0).mean()
        if inward < 0.7:
            continue                                  # What protrudes is the shaft/Boss, not hole
        ang = np.arctan2(xy[:, 1] - c[1], xy[:, 0] - c[0])
        cover = np.degrees(np.ptp(np.sort(ang)))
        depth = float(np.ptp(pts @ axis))
        holes.append({'diameter mm': round(float(dia), 3),
                      'depth mm': round(depth, 2),
                      'wrap angle deg': round(float(cover)),
                      'face count': int(len(sel))})
    return holes


def main():
    src = sys.argv[1] if len(sys.argv) > 1 else "upstream/microduck_rl/src/mjlab_microduck/robot/microduck/assets"
    out = sys.argv[2] if len(sys.argv) > 2 else "docs/hole_analysis.json"
    files = sorted(glob.glob(os.path.join(src, "*.stl")))
    if not files:
        sys.exit("Not found STL: " + src)
    result = {}
    for f in files:
        name = os.path.basename(f)
        try:
            h = analyze(f)
        except Exception as ex:
            print(f"  !! {name}: {type(ex).__name__} {ex}")
            continue
        result[name] = h
        if h:
            print(f"  {name:42s} {len(h):3d} hole")
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    json.dump(result, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print("\n Write", out)


if __name__ == '__main__':
    main()
