"""Check PART_<id> roots in the open .blend against dossier/parts.json.

Extra instances are named PART_<id>.001 etc. Size is the world-axis box of the part and
its children (tolerance 2% or 0.5 mm), so declare sizes as installed.
"""
import json, sys
from pathlib import Path

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree


def geometry(root, deps, unit):
    verts, polys = [], []
    for o in [root, *root.children_recursive]:
        if o.type not in {"MESH", "CURVE", "SURFACE", "FONT"} or (o != root and o.name.startswith("PART_")):
            continue
        ev = o.evaluated_get(deps)
        me = ev.to_mesh()
        base = len(verts)
        verts += [ev.matrix_world @ v.co * unit for v in me.vertices]
        polys += [[base + i for i in p.vertices] for p in me.polygons]
        ev.to_mesh_clear()
    return verts, polys


def main():
    spec = json.loads(Path(sys.argv[sys.argv.index("--") + 1]).read_text(encoding="utf-8"))
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    unit = bpy.context.scene.unit_settings.scale_length * 1000  # to mm
    issues, built = [], {}
    for p in spec["parts"]:
        pid = p["id"]
        roots = [o for o in bpy.context.scene.objects if o.name.split(".")[0] == f"PART_{pid}"]
        if len(roots) != p.get("count", 1):
            issues.append(f"{pid}: found {len(roots)}, expected {p.get('count', 1)}")
        for r in roots:
            v, f = geometry(r, deps, unit)
            if not f:
                issues.append(f"{r.name}: no geometry"); continue
            size = [max(c[i] for c in v) - min(c[i] for c in v) for i in range(3)]
            if any(abs(g - w) > max(0.02 * w, 0.5) for g, w in zip(size, p["size_mm"])):
                issues.append(f"{r.name}: size {[round(s, 1) for s in size]} mm, spec {p['size_mm']}")
            built[r.name] = (p, v, BVHTree.FromPolygons(v, f))

    names = list(built)
    for i, a in enumerate(names):
        pa, va, ta = built[a]
        parents = [n for n in names if built[n][0]["id"] == pa.get("parent")]
        if parents:
            # vertex-to-surface distance, both directions
            gap = min(min((built[n][2].find_nearest(x)[3] for x in va), default=1e9) for n in parents)
            gap = min(gap, min(ta.find_nearest(x)[3] for n in parents for x in built[n][1]))
            touching = any(ta.overlap(built[n][2]) for n in parents)
            if gap > pa.get("max_gap_mm", 0.5) and not touching:
                issues.append(f"{a}: floating, {gap:.1f} mm from parent {pa['parent']}")
        for b in names[i + 1:]:
            pb, _, tb = built[b]
            allowed = (pa.get("parent") == pb["id"] or pb.get("parent") == pa["id"]
                       or pb["id"] in pa.get("may_intersect", []) or pa["id"] in pb.get("may_intersect", []))
            if not allowed and ta.overlap(tb):
                issues.append(f"{a} intersects {b}")
    for x in issues: print("[ASSEMBLY]", x)
    print(f"[ASSEMBLY] {'FAIL' if issues else 'PASS'}: {len(issues)} issues")
    if issues: sys.exit(1)


main()
