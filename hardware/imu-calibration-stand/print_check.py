"""Print check: every file in print/stl lies on the bed, fits a 200 x 200 mm bed, and needs no supports.

A face needs support when it faces down at more than 45 deg from vertical and is not on the bed. Those faces are
grouped into patches; a patch whose width is at most BRIDGE mm is a hole top or a short bridge, which a
printer spans without support (teardrop holes have none at all). Anything wider is reported as needing support.
Run after stand.py and fixture.py:  python3 print_check.py  ->  print/print_check.json
"""
import json
import os

import numpy as np
import trimesh

HERE = os.path.dirname(os.path.abspath(__file__))
STL = os.path.join(HERE, "print", "stl")
BED = 200.0
LIMIT = 45.0      # Overhang angle from vertical that prints without support
BRIDGE = 10.0     # Widest horizontal span treated as a bridge


def check(m):
    n = m.face_normals
    z = m.triangles[:, :, 2]
    down = n[:, 2] < -np.cos(np.radians(LIMIT)) - 0.01      # Faces at exactly 45 deg print fine
    sel = down & (z.max(1) > 0.05)
    patches = []
    if sel.any():
        sub = m.submesh([np.where(sel)[0]], append=True)
        for c in sub.split(only_watertight=False):
            e = c.extents
            area = float(c.area_faces.sum())
            edges = np.sort(c.edges, axis=1)
            u, cnt = np.unique(edges, axis=0, return_counts=True)
            border = float(np.linalg.norm(c.vertices[u[cnt == 1, 0]] - c.vertices[u[cnt == 1, 1]], axis=1).sum())
            # Width of the patch: its box, or 4 x area / outline for thin diagonal or bent strips (a chevron groove)
            narrow = min(float(min(e[0], e[1])), 4 * area / border if border else 0.0)
            patches.append({"area_mm2": round(area, 1), "narrow_mm": round(narrow, 1),
                            "long_mm": round(float(max(e[0], e[1])), 1), "z_mm": round(float(c.bounds[0][2]), 1)})
    need = [p for p in patches if p["narrow_mm"] > BRIDGE]
    ex = m.extents
    return {"bed_xy_mm": [round(float(ex[0]), 1), round(float(ex[1]), 1)], "height_mm": round(float(ex[2]), 1),
            "fits_200_bed": bool(max(ex[0], ex[1]) <= BED and min(ex[0], ex[1]) <= BED),
            "on_bed": bool(abs(m.bounds[0][2]) < 1e-3), "bed_contact_mm2": round(float(m.area_faces[(n[:, 2] < -0.999) & (z.max(1) < 0.01)].sum())),
            "overhang_mm2_bridged": round(sum(p["area_mm2"] for p in patches if p["narrow_mm"] <= BRIDGE)),
            "widest_bridge_mm": max([p["narrow_mm"] for p in patches if p["narrow_mm"] <= BRIDGE], default=0.0),
            "needs_support": need}


if __name__ == "__main__":
    rep, bad = {}, []
    for f in sorted(os.listdir(STL)):
        if not f.endswith(".stl"):
            continue
        name = f[:-4]
        r = check(trimesh.load(os.path.join(STL, f)))
        rep[name] = r
        ok = r["fits_200_bed"] and r["on_bed"] and not r["needs_support"]
        bad += [] if ok else [name]
        print(f"{name:16s} {r['bed_xy_mm'][0]:6.1f} x {r['bed_xy_mm'][1]:6.1f}, {r['height_mm']:5.1f} tall  "
              f"bed contact {r['bed_contact_mm2']:6d} mm2  bridges up to {r['widest_bridge_mm']:4.1f} mm  "
              f"{'OK' if ok else 'NEEDS SUPPORT: ' + str(r['needs_support'][:2])}")
    with open(os.path.join(HERE, "print", "print_check.json"), "w") as fh:
        json.dump(rep, fh, indent=1)
    print("all parts print without supports" if not bad else f"needs attention: {bad}")
