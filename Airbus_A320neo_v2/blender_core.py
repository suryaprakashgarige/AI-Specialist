"""
blender_core.py - Self-contained Blender 5.2+ LTS high-LOD geometry, bevel, spline, pivot & UV core.
Zero hardcoded paths; guaranteed bmesh cleanup via try/finally.
"""
from __future__ import annotations

import math
from typing import Sequence

import bpy
import bmesh
from mathutils import Matrix, Vector


def ensure_collection(name: str, parent: bpy.types.Collection | None = None) -> bpy.types.Collection:
    if name in bpy.data.collections:
        col = bpy.data.collections[name]
    else:
        col = bpy.data.collections.new(name)
        target = parent if parent is not None else bpy.context.scene.collection
        target.children.link(col)
    return col


def link_to_collection(obj: bpy.types.Object, col: bpy.types.Collection) -> None:
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)


def assign_material(obj: bpy.types.Object, mat: bpy.types.Material) -> None:
    if obj.data is None:
        return
    if len(obj.data.materials) == 0:
        obj.data.materials.append(mat)
    else:
        obj.data.materials[0] = mat


def apply_smooth_shading(mesh: bpy.types.Mesh, smooth: bool = True) -> None:
    if len(mesh.polygons) > 0:
        mesh.polygons.foreach_set("use_smooth", [smooth] * len(mesh.polygons))
    mesh.update()


def mark_sharp_by_angle(bm: bmesh.types.BMesh, angle_deg: float = 38.0) -> None:
    rad = math.radians(angle_deg)
    bm.normal_update()
    for e in bm.edges:
        if len(e.link_faces) == 2:
            e.smooth = e.calc_face_angle(0.0) < rad
        else:
            e.smooth = False


def add_box_uvs(bm: bmesh.types.BMesh, uv_scale: float = 1.0) -> None:
    uv_layer = bm.loops.layers.uv.verify()
    for f in bm.faces:
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in f.loops:
            co = loop.vert.co
            if az >= ax and az >= ay:
                u, v = co.x * uv_scale, co.y * uv_scale
            elif ax >= ay and ax >= az:
                u, v = co.y * uv_scale, co.z * uv_scale
            else:
                u, v = co.x * uv_scale, co.z * uv_scale
            loop[uv_layer].uv = (u, v)


def add_beveled_box(
    bm: bmesh.types.BMesh,
    center: tuple[float, float, float],
    size: tuple[float, float, float],
    bevel: float = 0.003,
    segments: int = 2,
    rot_x_deg: float = 0.0,
    rot_y_deg: float = 0.0,
    rot_z_deg: float = 0.0,
) -> None:
    """Create a chamfered/beveled hard-surface box so zero cockpit/hardware parts look like raw cubes."""
    mat = (
        Matrix.Translation(center)
        @ Matrix.Rotation(math.radians(rot_z_deg), 4, "Z")
        @ Matrix.Rotation(math.radians(rot_y_deg), 4, "Y")
        @ Matrix.Rotation(math.radians(rot_x_deg), 4, "X")
        @ Matrix.Diagonal((size[0], size[1], size[2], 1.0))
    )
    res = bmesh.ops.create_cube(bm, size=1.0, matrix=mat)
    verts = res["verts"]
    edges = list({e for v in verts for e in v.link_edges})
    safe_b = min(bevel, min(size) * 0.28)
    if safe_b > 1e-5:
        bmesh.ops.bevel(
            bm,
            geom=edges,
            offset=safe_b,
            offset_type="OFFSET",
            segments=segments,
            profile=0.5,
            affect="EDGES",
            clamp_overlap=True,
        )


def resample_catmull_rom(pts: Sequence[tuple[float, float, float]], subdivisions: int = 4) -> list[tuple[float, float, float]]:
    """Smooth C1 Catmull-Rom resampling of a 3D polyline."""
    vs = [Vector(p) for p in pts]
    if len(vs) < 2:
        return list(pts)
    ext = [vs[0] + (vs[0] - vs[1])] + vs + [vs[-1] + (vs[-1] - vs[-2])]
    out: list[tuple[float, float, float]] = []
    for i in range(1, len(ext) - 2):
        p0, p1, p2, p3 = ext[i - 1], ext[i], ext[i + 1], ext[i + 2]
        steps = subdivisions if i < len(ext) - 3 else subdivisions + 1
        for s in range(steps):
            t = s / subdivisions
            t2 = t * t
            t3 = t2 * t
            pt = 0.5 * (
                (2.0 * p1)
                + (-p0 + p2) * t
                + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
                + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
            )
            out.append(tuple(pt))
    return out


def finalize_bm(
    bm: bmesh.types.BMesh,
    name: str,
    col: bpy.types.Collection,
    mat: bpy.types.Material | None = None,
    smooth: bool = True,
    sharp_angle_deg: float | None = 42.0,
    recalc_normals: bool = True,
    uv_scale: float | None = 1.0,
) -> bpy.types.Object:
    try:
        if recalc_normals:
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        if uv_scale is not None and not bm.loops.layers.uv:
            add_box_uvs(bm, uv_scale=uv_scale)
        if sharp_angle_deg is not None:
            mark_sharp_by_angle(bm, sharp_angle_deg)
        mesh = bpy.data.meshes.new(name)
        bm.to_mesh(mesh)
    finally:
        bm.free()

    apply_smooth_shading(mesh, smooth=smooth)
    obj = bpy.data.objects.new(name, mesh)
    link_to_collection(obj, col)
    if mat is not None:
        assign_material(obj, mat)
    return obj


def orient_normals_away_from(bm: bmesh.types.BMesh, ref_point: tuple[float, float, float]) -> None:
    ref = Vector(ref_point)
    bm.normal_update()
    for f in bm.faces:
        c = f.calc_center_median()
        if f.normal.dot(c - ref) < 0.0:
            f.normal_flip()
    bm.normal_update()


def loft_rings(
    bm: bmesh.types.BMesh,
    rings: Sequence[Sequence[tuple[float, float, float]]],
    closed_ring: bool = True,
    cap_start: bool = True,
    cap_end: bool = True,
    uv_u_vals: Sequence[float] | None = None,
    uv_v_vals: Sequence[float] | None = None,
    flip_winding: bool = False,
) -> list[bmesh.types.BMFace]:
    n_rings = len(rings)
    n_pts = len(rings[0])
    uv_layer = bm.loops.layers.uv.verify()

    vert_rings: list[list[bmesh.types.BMVert]] = [[bm.verts.new(p) for p in ring] for ring in rings]
    faces: list[bmesh.types.BMFace] = []
    seg_count = n_pts if closed_ring else (n_pts - 1)

    for r in range(n_rings - 1):
        u0 = uv_u_vals[r] if uv_u_vals is not None else r / max(1, n_rings - 1)
        u1 = uv_u_vals[r + 1] if uv_u_vals is not None else (r + 1) / max(1, n_rings - 1)
        for i in range(seg_count):
            j = (i + 1) % n_pts
            v0 = uv_v_vals[i] if uv_v_vals is not None else i / max(1, seg_count)
            v1 = uv_v_vals[j] if (uv_v_vals is not None and j != 0) else (i + 1) / max(1, seg_count)
            try:
                if flip_winding:
                    f = bm.faces.new((vert_rings[r][i], vert_rings[r + 1][i], vert_rings[r + 1][j], vert_rings[r][j]))
                    f.loops[0][uv_layer].uv = (u0, v0)
                    f.loops[1][uv_layer].uv = (u1, v0)
                    f.loops[2][uv_layer].uv = (u1, v1)
                    f.loops[3][uv_layer].uv = (u0, v1)
                else:
                    f = bm.faces.new((vert_rings[r][i], vert_rings[r][j], vert_rings[r + 1][j], vert_rings[r + 1][i]))
                    f.loops[0][uv_layer].uv = (u0, v0)
                    f.loops[1][uv_layer].uv = (u0, v1)
                    f.loops[2][uv_layer].uv = (u1, v1)
                    f.loops[3][uv_layer].uv = (u1, v0)
                faces.append(f)
            except ValueError:
                pass

    if cap_start and closed_ring:
        center = sum((Vector(p) for p in rings[0]), Vector((0.0, 0.0, 0.0))) / n_pts
        vc = bm.verts.new(center)
        for i in range(n_pts):
            j = (i + 1) % n_pts
            try:
                faces.append(bm.faces.new((vc, vert_rings[0][j], vert_rings[0][i])))
            except ValueError:
                pass

    if cap_end and closed_ring:
        center = sum((Vector(p) for p in rings[-1]), Vector((0.0, 0.0, 0.0))) / n_pts
        vc = bm.verts.new(center)
        for i in range(n_pts):
            j = (i + 1) % n_pts
            try:
                faces.append(bm.faces.new((vc, vert_rings[-1][i], vert_rings[-1][j])))
            except ValueError:
                pass

    return faces


def build_bishop_pipe(
    bm: bmesh.types.BMesh,
    path_pts: Sequence[tuple[float, float, float]],
    radii: float | Sequence[float],
    segments: int = 20,
    cap_start: bool = True,
    cap_end: bool = True,
    hollow_inner_ratio: float | None = None,
) -> None:
    pts = [Vector(p) for p in path_pts]
    n = len(pts)
    if n < 2:
        return
    rad_list = [float(radii)] * n if isinstance(radii, (int, float)) else [float(r) for r in radii]

    tangents = []
    for i in range(n):
        if i == 0:
            t = (pts[1] - pts[0]).normalized()
        elif i == n - 1:
            t = (pts[-1] - pts[-2]).normalized()
        else:
            t = (pts[i + 1] - pts[i - 1]).normalized()
        tangents.append(t)

    up_ref = Vector((0.0, 0.0, 1.0)) if abs(tangents[0].z) < 0.92 else Vector((1.0, 0.0, 0.0))
    normal = tangents[0].cross(up_ref).normalized()
    normals = [normal]
    for i in range(1, n):
        rot_axis = tangents[i - 1].cross(tangents[i])
        if rot_axis.length > 1e-6:
            angle = math.acos(max(-1.0, min(1.0, tangents[i - 1].dot(tangents[i]))))
            normal = (Matrix.Rotation(angle, 3, rot_axis.normalized()) @ normal).normalized()
        normal = (normal - tangents[i] * normal.dot(tangents[i])).normalized()
        normals.append(normal)

    outer_rings, inner_rings = [], []
    for i in range(n):
        t = tangents[i]
        u_vec = normals[i]
        v_vec = t.cross(u_vec).normalized()
        r = rad_list[i]
        oring, iring = [], []
        for s in range(segments):
            ang = 2.0 * math.pi * s / segments
            d = math.cos(ang) * u_vec + math.sin(ang) * v_vec
            oring.append(tuple(pts[i] + d * r))
            if hollow_inner_ratio is not None:
                iring.append(tuple(pts[i] + d * (r * hollow_inner_ratio)))
        outer_rings.append(oring)
        if hollow_inner_ratio is not None:
            inner_rings.append(iring)

    if hollow_inner_ratio is None:
        loft_rings(bm, outer_rings, closed_ring=True, cap_start=cap_start, cap_end=cap_end)
    else:
        loft_rings(bm, outer_rings, closed_ring=True, cap_start=False, cap_end=False)
        loft_rings(bm, list(reversed(inner_rings)), closed_ring=True, cap_start=False, cap_end=False)
        loft_rings(bm, [outer_rings[0], inner_rings[0]], closed_ring=True, cap_start=False, cap_end=False)
        loft_rings(bm, [inner_rings[-1], outer_rings[-1]], closed_ring=True, cap_start=False, cap_end=False)


def rebase_object_to_frame(
    obj: bpy.types.Object,
    pivot_origin: tuple[float, float, float],
    x_axis: tuple[float, float, float] = (1.0, 0.0, 0.0),
    y_axis: tuple[float, float, float] = (0.0, 1.0, 0.0),
    z_axis: tuple[float, float, float] = (0.0, 0.0, 1.0),
    col: bpy.types.Collection | None = None,
    pivot_name: str | None = None,
) -> bpy.types.Object:
    origin = Vector(pivot_origin)
    xa = Vector(x_axis).normalized()
    za = Vector(z_axis).normalized()
    ya = za.cross(xa).normalized()
    za = xa.cross(ya).normalized()

    rot_mat = Matrix((
        (xa.x, ya.x, za.x, origin.x),
        (xa.y, ya.y, za.y, origin.y),
        (xa.z, ya.z, za.z, origin.z),
        (0.0,  0.0,  0.0,  1.0),
    ))
    inv_mat = rot_mat.inverted()

    if obj.data is not None and isinstance(obj.data, bpy.types.Mesh):
        obj.data.transform(inv_mat)
        obj.data.update()

    if pivot_name:
        piv = bpy.data.objects.new(pivot_name, None)
        piv.empty_display_type = "ARROWS"
        piv.empty_display_size = 0.15
        piv.matrix_world = rot_mat
        if col is not None:
            link_to_collection(piv, col)
        obj.parent = piv
        obj.location = (0.0, 0.0, 0.0)
        obj.rotation_euler = (0.0, 0.0, 0.0)
        obj.scale = (1.0, 1.0, 1.0)
        return piv
    obj.matrix_world = rot_mat
    obj.scale = (1.0, 1.0, 1.0)
    return obj


def create_hinge_frame_from_endpoints(
    p_start: tuple[float, float, float],
    p_end: tuple[float, float, float],
    approx_up: tuple[float, float, float] = (0.0, 0.0, 1.0),
) -> tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]]:
    a = Vector(p_start)
    b = Vector(p_end)
    mid = 0.5 * (a + b)
    x_dir = (b - a).normalized()
    if x_dir.x < 0.0:
        x_dir = -x_dir
    up = Vector(approx_up).normalized()
    y_dir = up.cross(x_dir).normalized()
    z_dir = x_dir.cross(y_dir).normalized()
    return (tuple(mid), tuple(x_dir), tuple(y_dir), tuple(z_dir))


def count_scene_triangles(exclude_prefixes: tuple[str, ...] = ("Studio_",)) -> dict:
    total_tris = 0
    per_obj: dict[str, int] = {}
    for obj in bpy.data.objects:
        if obj.type != "MESH":
            continue
        if any(obj.name.startswith(p) for p in exclude_prefixes):
            continue
        tris = sum(max(0, len(p.vertices) - 2) for p in obj.data.polygons)
        per_obj[obj.name] = tris
        total_tris += tris
    return {"total_tris": total_tris, "mesh_count": len(per_obj), "per_object": per_obj}
