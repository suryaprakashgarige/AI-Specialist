"""
qa_mesh.py - Self-contained in-Blender mesh, transform, pivot, texture,
and hero-camera NDC framing audit -> writes output/qa_report.json.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import bmesh
import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector


def run_mesh_qa(
    out_path: Path,
    specs: dict | None = None,
    hero_cam_name: str = "Cam_Hero_Front34",
    exclude_prefixes: tuple[str, ...] = ("Studio_",),
) -> dict:
    specs = specs or {}
    depsgraph = bpy.context.evaluated_depsgraph_get()
    issues: list[str] = []
    warnings: list[str] = []

    asset_meshes = [
        obj for obj in bpy.data.objects
        if obj.type == "MESH"
        and not obj.hide_render
        and not any(obj.name.startswith(p) for p in exclude_prefixes)
    ]

    min_v = Vector((math.inf, math.inf, math.inf))
    max_v = Vector((-math.inf, -math.inf, -math.inf))
    total_tris = 0
    non_manifold_objs: list[str] = []
    loose_vert_objs: list[str] = []
    neg_scale_objs: list[str] = []
    unapplied_scale_objs: list[str] = []

    for obj in asset_meshes:
        sx, sy, sz = obj.scale
        if min(sx, sy, sz) < 0.0:
            neg_scale_objs.append(obj.name)
        if any(abs(s - 1.0) > 1e-3 for s in (sx, sy, sz)):
            unapplied_scale_objs.append(obj.name)

        if not obj.material_slots or any(slot.material is None for slot in obj.material_slots):
            issues.append(f"Missing material on {obj.name}")

        eval_obj = obj.evaluated_get(depsgraph)
        mesh = eval_obj.to_mesh()
        try:
            mesh.calc_loop_triangles()
            total_tris += len(mesh.loop_triangles)
            mw = eval_obj.matrix_world
            for v in mesh.vertices:
                w = mw @ v.co
                for i in range(3):
                    if not math.isfinite(w[i]):
                        issues.append(f"Non-finite vertex in {obj.name}")
                        break
                    min_v[i] = min(min_v[i], w[i])
                    max_v[i] = max(max_v[i], w[i])

            bm = bmesh.new()
            try:
                bm.from_mesh(mesh)
                if any(not e.is_manifold for e in bm.edges):
                    non_manifold_objs.append(obj.name)
                if any(len(v.link_edges) == 0 for v in bm.verts):
                    loose_vert_objs.append(obj.name)
            finally:
                bm.free()
        finally:
            eval_obj.to_mesh_clear()

    dims = [round(max_v[i] - min_v[i], 4) for i in range(3)] if asset_meshes else [0.0, 0.0, 0.0]
    z_min = round(min_v.z, 4) if asset_meshes else 0.0

    if abs(z_min) > 0.005:
        issues.append(f"Ground contact Z_min={z_min}m exceeds +/-5mm tolerance")
    if neg_scale_objs:
        issues.append(f"Negative scale (inverted winding risk) on: {neg_scale_objs[:5]}")
    if loose_vert_objs:
        warnings.append(f"Loose vertices detected on {len(loose_vert_objs)} objects: {loose_vert_objs[:5]}")
    if unapplied_scale_objs:
        warnings.append(f"Non-unit scale on {len(unapplied_scale_objs)} objects: {unapplied_scale_objs[:5]}")

    target = specs.get("dimensions_m")  # [X width, Y length, Z height]
    if target and asset_meshes:
        tol = specs.get("dimension_tolerance", 0.01)
        for axis, got, want in zip("XYZ", dims, target):
            if abs(got - want) > tol * want:
                issues.append(f"{axis} size {got} m differs from spec {want} m")
    elif not target:
        issues.append("specs.json has no dimensions_m, so size is unchecked")

    open_ok = tuple(specs.get("open_mesh_prefixes", []))  # intentional single-sheet parts
    leaky = [n for n in non_manifold_objs if not (open_ok and n.startswith(open_ok))]
    if leaky:
        warnings.append(f"Non-manifold edges on {len(leaky)} objects: {leaky[:5]}")

    max_tris = specs.get("max_triangles")
    if max_tris and total_tris > max_tris:
        issues.append(f"Triangle count {total_tris} exceeds budget {max_tris}")

    unpacked = [img.name for img in bpy.data.images if img.source == "GENERATED" and not img.packed_file]
    if unpacked:
        issues.append(f"Unpacked generated images: {unpacked}")

    missing_pivots = [p for p in specs.get("required_pivots", []) if p not in bpy.data.objects]
    if missing_pivots:
        issues.append(f"Missing required rig pivots: {missing_pivots}")

    ndc_ok = None
    cam = bpy.data.objects.get(hero_cam_name)
    if cam and asset_meshes:
        corners = [
            Vector((x, y, z))
            for x in (min_v.x, max_v.x)
            for y in (min_v.y, max_v.y)
            for z in (min_v.z, max_v.z)
        ]
        proj = [world_to_camera_view(bpy.context.scene, cam, c) for c in corners]
        ndc_ok = all(0.04 <= p.x <= 0.96 and 0.04 <= p.y <= 0.96 and p.z > 0.0 for p in proj)
        if not ndc_ok:
            warnings.append(f"{hero_cam_name} crops or clips asset bounding box corners")

    report = {
        "mesh_objects": len(asset_meshes),
        "total_triangles": total_tris,
        "bbox_min": [round(min_v[i], 4) for i in range(3)] if asset_meshes else None,
        "bbox_max": [round(max_v[i], 4) for i in range(3)] if asset_meshes else None,
        "dimensions_m": dims,
        "z_min_m": z_min,
        "non_manifold_count": len(non_manifold_objs),
        "hero_camera_framed": ndc_ok,
        "warnings": warnings,
        "issues": issues,
        "note": "Geometry sanity only. It says nothing about likeness, design or realism.",
        "pass": len(issues) == 0 and len(asset_meshes) > 0,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"[MESH QA] pass={report['pass']} tris={total_tris} dims={dims} issues={len(issues)} warnings={len(warnings)}")
    return report
