"""
blender_core.py - Self-contained Blender 5.2+/5.3+ bmesh, UV, collection, and pivot toolkit.
Zero hardcoded paths; guaranteed try/finally bm.free() on every geometry builder.
"""
from __future__ import annotations

import math
from typing import Iterable, List, Optional, Sequence, Tuple

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector


def clear_default_scene() -> None:
    """Remove default startup objects (Cube/Light/Camera) cleanly."""
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for col in list(bpy.data.collections):
        if col.users == 0:
            bpy.data.collections.remove(col)
    for mesh in list(bpy.data.meshes):
        if mesh.users == 0:
            bpy.data.meshes.remove(mesh)


def get_or_reset_collection(name: str, reset: bool = True, parent=None):
    """Return a clean collection, wiping prior objects if reset=True for idempotent rebuilds."""
    if name in bpy.data.collections:
        col = bpy.data.collections[name]
        if reset:
            for obj in list(col.objects):
                bpy.data.objects.remove(obj, do_unlink=True)
    else:
        col = bpy.data.collections.new(name)
        target = parent if parent else bpy.context.scene.collection
        target.children.link(col)
    return col


def link_obj(obj, col) -> None:
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)


def apply_box_uv(bm: bmesh.types.BMesh, tile_m: float = 4.0) -> None:
    """Metric tri-planar box projection UVs so all surfaces share exact real-world texture scale."""
    uv_layer = bm.loops.layers.uv.verify()
    inv = 1.0 / max(1e-4, tile_m)
    bm.faces.ensure_lookup_table()
    for f in bm.faces:
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in f.loops:
            co = loop.vert.co
            if az >= ax and az >= ay:
                u, v = co.x * inv, co.y * inv
            elif ax >= ay:
                u, v = co.y * inv, co.z * inv
            else:
                u, v = co.x * inv, co.z * inv
            loop[uv_layer].uv = (u, v)


def finalize_bm(
    bm: bmesh.types.BMesh,
    name: str,
    mat,
    col,
    tile_m: float = 4.0,
    smooth: bool = False,
    location: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    rotation_euler: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    recalc_normals: bool = True,
):
    """Convert bmesh to mesh object with metric UVs, material, and guaranteed bm.free()."""
    try:
        if recalc_normals:
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        apply_box_uv(bm, tile_m=tile_m)
        mesh = bpy.data.meshes.new(name)
        bm.to_mesh(mesh)
    finally:
        bm.free()

    if smooth and len(mesh.polygons) > 0:
        mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    mesh.update()

    obj = bpy.data.objects.new(name, mesh)
    obj.location = Vector(location)
    obj.rotation_euler = Euler(rotation_euler, "XYZ")
    if mat is not None:
        if isinstance(mat, (list, tuple)):
            for m in mat:
                obj.data.materials.append(m)
        else:
            obj.data.materials.append(mat)
    link_obj(obj, col)
    return obj


def add_box_to_bm(
    bm: bmesh.types.BMesh,
    size_xyz: Tuple[float, float, float],
    center_xyz: Tuple[float, float, float],
    rot_xyz: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    mat_idx: int = 0,
) -> None:
    """Append an oriented box into an existing BMesh."""
    sx, sy, sz = size_xyz
    mat = (
        Matrix.Translation(Vector(center_xyz))
        @ Euler(rot_xyz, "XYZ").to_matrix().to_4x4()
        @ Matrix.Diagonal((sx, sy, sz, 1.0))
    )
    res = bmesh.ops.create_cube(bm, size=1.0, matrix=mat)
    if mat_idx != 0:
        verts_set = set(res["verts"])
        for f in bm.faces:
            if all(v in verts_set for v in f.verts):
                f.material_index = mat_idx


def add_cylinder_to_bm(
    bm: bmesh.types.BMesh,
    r_bottom: float,
    r_top: float,
    height: float,
    center_xyz: Tuple[float, float, float],
    segments: int = 16,
    rot_xyz: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    cap_ends: bool = True,
    mat_idx: int = 0,
) -> None:
    """Append a tapered or uniform cylinder/cone into an existing BMesh."""
    mat = Matrix.Translation(Vector(center_xyz)) @ Euler(rot_xyz, "XYZ").to_matrix().to_4x4()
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
    if mat_idx != 0:
        verts_set = set(res["verts"])
        for f in bm.faces:
            if all(v in verts_set for v in f.verts):
                f.material_index = mat_idx


def add_prism_to_bm(
    bm: bmesh.types.BMesh,
    pts_xy: Sequence[Tuple[float, float]],
    z_bottom: float,
    z_top: float,
    mat_idx: int = 0,
) -> None:
    """Extrude a 2D CCW polygon in XY from z_bottom to z_top."""
    n = len(pts_xy)
    if n < 3:
        return
    bot = [bm.verts.new((x, y, z_bottom)) for x, y in pts_xy]
    top = [bm.verts.new((x, y, z_top)) for x, y in pts_xy]
    try:
        fb = bm.faces.new(list(reversed(bot)))
        ft = bm.faces.new(top)
        fb.material_index = mat_idx
        ft.material_index = mat_idx
    except ValueError:
        pass
    for i in range(n):
        j = (i + 1) % n
        try:
            fs = bm.faces.new((bot[i], bot[j], top[j], top[i]))
            fs.material_index = mat_idx
        except ValueError:
            pass


def add_quad_to_bm(
    bm: bmesh.types.BMesh,
    p0: Tuple[float, float, float],
    p1: Tuple[float, float, float],
    p2: Tuple[float, float, float],
    p3: Tuple[float, float, float],
    mat_idx: int = 0,
) -> None:
    """Append a single-sheet quad face (ideal for single-sheet glazing and decals)."""
    vs = [bm.verts.new(p) for p in (p0, p1, p2, p3)]
    try:
        f = bm.faces.new(vs)
        f.material_index = mat_idx
    except ValueError:
        pass


def add_tube_between(
    bm: bmesh.types.BMesh,
    p0: Tuple[float, float, float],
    p1: Tuple[float, float, float],
    radius: float,
    segments: int = 10,
    mat_idx: int = 0,
) -> None:
    """Append a structural strut/pipe connecting p0 to p1."""
    v0 = Vector(p0)
    v1 = Vector(p1)
    dv = v1 - v0
    length = dv.length
    if length < 1e-5:
        return
    mid = 0.5 * (v0 + v1)
    quat = Vector((0.0, 0.0, 1.0)).rotation_difference(dv.normalized())
    mat = Matrix.Translation(mid) @ quat.to_matrix().to_4x4()
    res = bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segments,
        radius1=radius,
        radius2=radius,
        depth=length,
        matrix=mat,
    )
    if mat_idx != 0:
        verts_set = set(res["verts"])
        for f in bm.faces:
            if all(v in verts_set for v in f.verts):
                f.material_index = mat_idx


def create_box(
    name: str,
    size_xyz: Tuple[float, float, float],
    center_xyz: Tuple[float, float, float],
    mat,
    col,
    tile_m: float = 4.0,
    rot_xyz: Tuple[float, float, float] = (0.0, 0.0, 0.0),
):
    bm = bmesh.new()
    add_box_to_bm(bm, size_xyz, center_xyz, rot_xyz=rot_xyz)
    return finalize_bm(bm, name, mat, col, tile_m=tile_m)


def create_decal_quad(
    name: str,
    center_xyz: Tuple[float, float, float],
    size_xy: Tuple[float, float],
    mat,
    col,
    rot_z: float = 0.0,
):
    """Flat UV-mapped [0..1] quad for crisp runway numerals, gate stencils, and signs."""
    bm = bmesh.new()
    try:
        hx, hy = 0.5 * size_xy[0], 0.5 * size_xy[1]
        cx, cy, cz = center_xyz
        c, s = math.cos(rot_z), math.sin(rot_z)
        corners = [(-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy)]
        uvs = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
        verts = [bm.verts.new((cx + x * c - y * s, cy + x * s + y * c, cz)) for x, y in corners]
        face = bm.faces.new(verts)
        uv_layer = bm.loops.layers.uv.verify()
        for loop, uv in zip(face.loops, uvs):
            loop[uv_layer].uv = uv
        mesh = bpy.data.meshes.new(name)
        bm.to_mesh(mesh)
    finally:
        bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mat)
    link_obj(obj, col)
    return obj


def group_with_origin(name: str, origin_xyz: Tuple[float, float, float], children: Iterable, col):
    """Create a named rig pivot Empty and parent children while preserving world-space transforms."""
    pivot = bpy.data.objects.new(name, None)
    pivot.empty_display_type = "ARROWS"
    pivot.empty_display_size = 2.0
    pivot.location = Vector(origin_xyz)
    link_obj(pivot, col)
    inv = Matrix.Translation(Vector(origin_xyz)).inverted()
    for child in children:
        if child is None:
            continue
        child.parent = pivot
        child.matrix_parent_inverse = inv
    return pivot
