"""
geom_utils.py - Deterministic bmesh geometry helpers, UV projection,
collection management, and Blender 5.2+ safe mesh finalization.
"""
from __future__ import annotations

import math
from typing import Iterable, Sequence

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector


def ensure_collection(name: str, parent: bpy.types.Collection | None = None) -> bpy.types.Collection:
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
        target = parent if parent is not None else bpy.context.scene.collection
        target.children.link(col)
    return col


def link_object(obj: bpy.types.Object, col: bpy.types.Collection) -> bpy.types.Object:
    for existing in list(obj.users_collection):
        existing.objects.unlink(obj)
    col.objects.link(obj)
    return obj


def create_pivot(
    name: str,
    location: Sequence[float] = (0.0, 0.0, 0.0),
    parent: bpy.types.Object | None = None,
    col: bpy.types.Collection | None = None,
) -> bpy.types.Object:
    empty = bpy.data.objects.new(name, None)
    empty.empty_display_type = "PLAIN_AXES"
    empty.empty_display_size = 0.5
    empty.location = Vector(location)
    if parent is not None:
        empty.parent = parent
    if col is not None:
        col.objects.link(empty)
    else:
        bpy.context.scene.collection.objects.link(empty)
    return empty


def apply_box_uv(bm: bmesh.types.BMesh, scale: float = 1.0) -> None:
    """Assign clean cubic/triplanar-style UVs to all loops without relying on ops."""
    uv_layer = bm.loops.layers.uv.verify()
    for face in bm.faces:
        n = face.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in face.loops:
            co = loop.vert.co
            if az >= ax and az >= ay:
                u, v = co.x * scale, co.y * scale
            elif ax >= ay and ax >= az:
                u, v = co.y * scale, co.z * scale
            else:
                u, v = co.x * scale, co.z * scale
            loop[uv_layer].uv = (u, v)


def finalize_bm(
    bm: bmesh.types.BMesh,
    name: str,
    col: bpy.types.Collection,
    materials: Sequence[bpy.types.Material] | None = None,
    parent: bpy.types.Object | None = None,
    location: Sequence[float] = (0.0, 0.0, 0.0),
    smooth: bool = True,
    recalc_normals: bool = True,
    auto_uv: bool = True,
    uv_scale: float = 1.0,
) -> bpy.types.Object:
    """Finalize a BMesh into a Blender object, guaranteeing bm.free() in finally."""
    try:
        if recalc_normals:
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        if auto_uv and not bm.loops.layers.uv:
            apply_box_uv(bm, scale=uv_scale)
        mesh = bpy.data.meshes.new(name)
        bm.to_mesh(mesh)
    finally:
        bm.free()

    if smooth and len(mesh.polygons) > 0:
        mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    mesh.update()

    obj = bpy.data.objects.new(name, mesh)
    obj.location = Vector(location)
    obj.scale = Vector((1.0, 1.0, 1.0))
    if materials:
        for mat in materials:
            obj.data.materials.append(mat)
    if parent is not None:
        obj.parent = parent
    col.objects.link(obj)
    return obj


def add_box(
    bm: bmesh.types.BMesh,
    size: Sequence[float],
    center: Sequence[float] = (0.0, 0.0, 0.0),
    rot_euler: Sequence[float] = (0.0, 0.0, 0.0),
    mat_index: int = 0,
    bevel_width: float = 0.0,
    bevel_segments: int = 1,
) -> list[bmesh.types.BMFace]:
    """Append a closed manifold box (optionally beveled) into bm."""
    mat = (
        Matrix.Translation(Vector(center))
        @ Euler(rot_euler, "XYZ").to_matrix().to_4x4()
        @ Matrix.Diagonal((size[0], size[1], size[2], 1.0))
    )
    res = bmesh.ops.create_cube(bm, size=1.0, matrix=mat)
    verts = res["verts"]
    faces = list({f for v in verts for f in v.link_faces})
    for f in faces:
        f.material_index = mat_index

    if bevel_width > 0.0:
        edges = list({e for f in faces for e in f.edges})
        bev = bmesh.ops.bevel(
            bm,
            geom=edges,
            offset=bevel_width,
            segments=bevel_segments,
            affect="EDGES",
            clamp_overlap=True,
        )
        for f in bev.get("faces", []):
            f.material_index = mat_index
        faces = list(set(faces) | set(bev.get("faces", [])))
    return faces


def add_frustum(
    bm: bmesh.types.BMesh,
    r_bottom: float,
    r_top: float,
    height: float,
    center: Sequence[float] = (0.0, 0.0, 0.0),
    rot_euler: Sequence[float] = (0.0, 0.0, 0.0),
    segments: int = 16,
    mat_index: int = 0,
    cap_ends: bool = True,
) -> list[bmesh.types.BMFace]:
    """Append a closed manifold cylinder/frustum centered at center (Z spans -h/2..+h/2)."""
    mat = (
        Matrix.Translation(Vector(center))
        @ Euler(rot_euler, "XYZ").to_matrix().to_4x4()
    )
    res = bmesh.ops.create_cone(
        bm,
        cap_ends=cap_ends,
        cap_tris=False,
        segments=segments,
        radius1=r_bottom,
        radius2=r_top,
        depth=height,
        matrix=mat,
    )
    verts = res["verts"]
    faces = list({f for v in verts for f in v.link_faces})
    for f in faces:
        f.material_index = mat_index
    return faces


def add_uv_sphere(
    bm: bmesh.types.BMesh,
    radius: float,
    center: Sequence[float] = (0.0, 0.0, 0.0),
    scale: Sequence[float] = (1.0, 1.0, 1.0),
    rot_euler: Sequence[float] = (0.0, 0.0, 0.0),
    u_segments: int = 16,
    v_segments: int = 12,
    mat_index: int = 0,
) -> list[bmesh.types.BMFace]:
    """Append a closed manifold ellipsoid/sphere into bm."""
    mat = (
        Matrix.Translation(Vector(center))
        @ Euler(rot_euler, "XYZ").to_matrix().to_4x4()
        @ Matrix.Diagonal((scale[0], scale[1], scale[2], 1.0))
    )
    res = bmesh.ops.create_uvsphere(
        bm,
        u_segments=u_segments,
        v_segments=v_segments,
        radius=radius,
        matrix=mat,
    )
    verts = res["verts"]
    faces = list({f for v in verts for f in v.link_faces})
    for f in faces:
        f.material_index = mat_index
    return faces


def add_tube_along_points(
    bm: bmesh.types.BMesh,
    points: Sequence[Sequence[float]],
    radius: float,
    segments: int = 8,
    mat_index: int = 0,
    cap_ends: bool = True,
) -> list[bmesh.types.BMFace]:
    """Sweep a circular cross-section along a polyline to create a closed manifold cable/pipe."""
    pts = [Vector(p) for p in points]
    if len(pts) < 2:
        return []

    rings: list[list[bmesh.types.BMVert]] = []
    for i, p in enumerate(pts):
        if i == 0:
            tangent = (pts[1] - pts[0]).normalized()
        elif i == len(pts) - 1:
            tangent = (pts[-1] - pts[-2]).normalized()
        else:
            tangent = (pts[i + 1] - pts[i - 1]).normalized()
        if tangent.length < 1e-6:
            tangent = Vector((0.0, 0.0, 1.0))
        ref = Vector((0.0, 0.0, 1.0)) if abs(tangent.z) < 0.92 else Vector((1.0, 0.0, 0.0))
        u_axis = tangent.cross(ref).normalized()
        v_axis = tangent.cross(u_axis).normalized()

        ring = []
        for s in range(segments):
            ang = 2.0 * math.pi * s / segments
            offset = (u_axis * math.cos(ang) + v_axis * math.sin(ang)) * radius
            ring.append(bm.verts.new(p + offset))
        rings.append(ring)

    faces: list[bmesh.types.BMFace] = []
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        for s in range(segments):
            sn = (s + 1) % segments
            f = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
            f.material_index = mat_index
            faces.append(f)

    if cap_ends:
        f0 = bm.faces.new(list(reversed(rings[0])))
        f0.material_index = mat_index
        f1 = bm.faces.new(rings[-1])
        f1.material_index = mat_index
        faces.extend([f0, f1])

    return faces


def add_cylinder_between(
    bm: bmesh.types.BMesh,
    p0: Sequence[float],
    p1: Sequence[float],
    radius: float,
    segments: int = 8,
    mat_index: int = 0,
) -> list[bmesh.types.BMFace]:
    """Create a closed manifold strut/cable between two 3D points."""
    return add_tube_along_points(bm, [p0, p1], radius=radius, segments=segments, mat_index=mat_index, cap_ends=True)


def add_frustum_fast(
    bm: bmesh.types.BMesh,
    r_bottom: float,
    r_top: float,
    height: float,
    center: Sequence[float] = (0.0, 0.0, 0.0),
    yaw: float = 0.0,
    segments: int = 6,
    mat_index: int = 0,
    star_ratio: float = 1.0,
    droop_z: float = 0.0,
    color_layer=None,
    vert_color: Sequence[float] | None = None,
) -> None:
    """O(segments) pure-BMesh frustum/star-bough builder (100x faster than bmesh.ops in loops)."""
    cx, cy, cz = center
    z0 = cz - height * 0.5
    z1 = cz + height * 0.5
    b_ring = []
    t_ring = []
    for s in range(segments):
        ang = yaw + 2.0 * math.pi * s / segments
        ca, sa = math.cos(ang), math.sin(ang)
        sr = star_ratio if (s % 2 == 1) else 1.0
        rb = r_bottom * sr
        rt = r_top * (0.5 + 0.5 * sr)
        dz = droop_z if (s % 2 == 0) else 0.0
        b_ring.append(bm.verts.new((cx + ca * rb, cy + sa * rb, z0 + dz)))
        t_ring.append(bm.verts.new((cx + ca * rt, cy + sa * rt, z1)))

    def _paint(face: bmesh.types.BMFace) -> None:
        face.material_index = mat_index
        if color_layer is not None and vert_color is not None:
            for loop in face.loops:
                loop[color_layer] = vert_color

    for s in range(segments):
        sn = (s + 1) % segments
        _paint(bm.faces.new((b_ring[s], b_ring[sn], t_ring[sn], t_ring[s])))
    _paint(bm.faces.new(list(reversed(b_ring))))
    _paint(bm.faces.new(t_ring))


def apply_sharp_by_angle(obj: bpy.types.Object, angle_deg: float = 42.0) -> None:
    """Blender 5.x safe smooth shading with crisp edges via edge sharpness or flat fallback."""
    mesh = obj.data
    if not mesh or not mesh.polygons:
        return
    cos_thr = math.cos(math.radians(angle_deg))
    bm = bmesh.new()
    try:
        bm.from_mesh(mesh)
        bm.normal_update()
        for f in bm.faces:
            f.smooth = True
        for e in bm.edges:
            if len(e.link_faces) == 2:
                e.smooth = e.link_faces[0].normal.dot(e.link_faces[1].normal) >= cos_thr
            else:
                e.smooth = False
        bm.to_mesh(mesh)
    finally:
        bm.free()
    mesh.update()
