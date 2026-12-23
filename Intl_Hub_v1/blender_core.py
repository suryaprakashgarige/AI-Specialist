"""
blender_core.py - Self-contained Blender 5.2+/5.3+ bmesh, UV, collection, wheel/rim,
staircase, and rig pivot toolkit. Guaranteed try/finally bm.free() everywhere.
"""
from __future__ import annotations

import math
from typing import Iterable, Sequence, Tuple

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector


def clear_default_scene() -> None:
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for col in list(bpy.data.collections):
        if col.users == 0:
            bpy.data.collections.remove(col)
    for mesh in list(bpy.data.meshes):
        if mesh.users == 0:
            bpy.data.meshes.remove(mesh)


def get_or_reset_collection(name: str, reset: bool = True, parent=None):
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
) -> None:
    sx, sy, sz = size_xyz
    mat = (
        Matrix.Translation(Vector(center_xyz))
        @ Euler(rot_xyz, "XYZ").to_matrix().to_4x4()
        @ Matrix.Diagonal((sx, sy, sz, 1.0))
    )
    bmesh.ops.create_cube(bm, size=1.0, matrix=mat)


def add_cylinder_to_bm(
    bm: bmesh.types.BMesh,
    r_bottom: float,
    r_top: float,
    height: float,
    center_xyz: Tuple[float, float, float],
    segments: int = 16,
    rot_xyz: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    cap_ends: bool = True,
) -> None:
    mat = Matrix.Translation(Vector(center_xyz)) @ Euler(rot_xyz, "XYZ").to_matrix().to_4x4()
    bmesh.ops.create_cone(
        bm,
        cap_ends=cap_ends,
        cap_tris=False,
        segments=segments,
        radius1=r_bottom,
        radius2=r_top,
        depth=height,
        matrix=mat,
    )


def add_wheel_with_rim(
    bm_tire: bmesh.types.BMesh,
    bm_rim: bmesh.types.BMesh,
    center_xyz: Tuple[float, float, float],
    radius: float,
    width: float,
    yaw: float = 0.0,
    segments: int = 16,
) -> None:
    """Append a rubber tire + recessed metallic wheel rim centered at center_xyz (wheel axle along local Y)."""
    rot = (0.5 * math.pi, 0.0, yaw)
    add_cylinder_to_bm(bm_tire, radius, radius, width, center_xyz, segments=segments, rot_xyz=rot)
    add_cylinder_to_bm(bm_rim, radius * 0.56, radius * 0.56, width + 0.03, center_xyz, segments=segments, rot_xyz=rot)


def add_prism_to_bm(
    bm: bmesh.types.BMesh,
    pts_xy: Sequence[Tuple[float, float]],
    z_bottom: float,
    z_top: float,
) -> None:
    n = len(pts_xy)
    if n < 3:
        return
    bot = [bm.verts.new((x, y, z_bottom)) for x, y in pts_xy]
    top = [bm.verts.new((x, y, z_top)) for x, y in pts_xy]
    try:
        bm.faces.new(list(reversed(bot)))
        bm.faces.new(top)
    except ValueError:
        pass
    for i in range(n):
        j = (i + 1) % n
        try:
            bm.faces.new((bot[i], bot[j], top[j], top[i]))
        except ValueError:
            pass


def add_quad_to_bm(
    bm: bmesh.types.BMesh,
    p0: Tuple[float, float, float],
    p1: Tuple[float, float, float],
    p2: Tuple[float, float, float],
    p3: Tuple[float, float, float],
) -> None:
    vs = [bm.verts.new(p) for p in (p0, p1, p2, p3)]
    try:
        bm.faces.new(vs)
    except ValueError:
        pass


def add_tube_between(
    bm: bmesh.types.BMesh,
    p0: Tuple[float, float, float],
    p1: Tuple[float, float, float],
    radius: float,
    segments: int = 10,
) -> None:
    v0 = Vector(p0)
    v1 = Vector(p1)
    dv = v1 - v0
    length = dv.length
    if length < 1e-5:
        return
    mid = 0.5 * (v0 + v1)
    quat = Vector((0.0, 0.0, 1.0)).rotation_difference(dv.normalized())
    mat = Matrix.Translation(mid) @ quat.to_matrix().to_4x4()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segments,
        radius1=radius,
        radius2=radius,
        depth=length,
        matrix=mat,
    )


def add_staircase_to_bm(
    bm_steel: bmesh.types.BMesh,
    bm_rail: bmesh.types.BMesh,
    top_center: Tuple[float, float, float],
    run_dir_xy: Tuple[float, float],
    run_length: float,
    z_bottom: float,
    width: float = 0.95,
    num_steps: int = 14,
) -> None:
    """Build a realistic multi-step industrial steel staircase with stringers, treads, landing, and handrails."""
    tx, ty, tz = top_center
    ux, uy = run_dir_xy
    ul = math.hypot(ux, uy)
    ux, uy = ux / max(1e-6, ul), uy / max(1e-6, ul)
    nx, ny = -uy, ux
    yaw = math.atan2(uy, ux)
    hw = 0.5 * width

    # Top landing platform
    land_l = 1.05
    add_box_to_bm(bm_steel, (land_l, width + 0.08, 0.10), (tx, ty, tz - 0.05), rot_xyz=(0.0, 0.0, yaw))
    # Landing corner handrail posts & top rails
    for s_side in (-1.0, 1.0):
        px = tx + nx * s_side * hw
        py = ty + ny * s_side * hw
        add_cylinder_to_bm(bm_rail, 0.024, 0.024, 1.0, (px - ux * 0.45, py - uy * 0.45, tz + 0.5), segments=6)
        add_cylinder_to_bm(bm_rail, 0.024, 0.024, 1.0, (px + ux * 0.48, py + uy * 0.48, tz + 0.5), segments=6)
        add_tube_between(bm_rail, (px - ux * 0.45, py - uy * 0.45, tz + 1.0), (px + ux * 0.48, py + uy * 0.48, tz + 1.0), 0.024, 6)

    # Start of stair flight just beyond landing
    sx0 = tx + ux * (0.5 * land_l)
    sy0 = ty + uy * (0.5 * land_l)
    sx1 = sx0 + ux * run_length
    sy1 = sy0 + uy * run_length
    dz = tz - z_bottom

    # Twin diagonal C-channel stringers + top/mid handrails + vertical balusters
    for s_side in (-1.0, 1.0):
        ox, oy = nx * s_side * hw, ny * s_side * hw
        add_tube_between(bm_steel, (sx0 + ox, sy0 + oy, tz - 0.08), (sx1 + ox, sy1 + oy, z_bottom + 0.08), 0.07, 6)
        add_tube_between(bm_rail, (sx0 + ox, sy0 + oy, tz + 1.0), (sx1 + ox, sy1 + oy, z_bottom + 1.0), 0.024, 6)
        add_tube_between(bm_rail, (sx0 + ox, sy0 + oy, tz + 0.52), (sx1 + ox, sy1 + oy, z_bottom + 0.52), 0.018, 6)
        for p_frac in (0.25, 0.50, 0.75, 1.0):
            bx = sx0 + ux * (run_length * p_frac) + ox
            by = sy0 + uy * (run_length * p_frac) + oy
            bz = tz - dz * p_frac
            add_cylinder_to_bm(bm_rail, 0.022, 0.022, 1.0, (bx, by, bz + 0.5), segments=6)

    # Individual flat horizontal treads
    tread_d = (run_length / num_steps) * 1.08
    for i in range(num_steps):
        frac = (i + 0.5) / num_steps
        rx = sx0 + ux * (run_length * frac)
        ry = sy0 + uy * (run_length * frac)
        rz = tz - dz * frac
        add_box_to_bm(bm_steel, (tread_d, width - 0.04, 0.045), (rx, ry, rz), rot_xyz=(0.0, 0.0, yaw))

    # Ground anchor baseplate at bottom of stairs (flush at z_bottom)
    add_box_to_bm(bm_steel, (0.45, width + 0.25, 0.06), (sx1, sy1, z_bottom + 0.03), rot_xyz=(0.0, 0.0, yaw))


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


def create_vertical_decal_quad(
    name: str,
    center_xyz: Tuple[float, float, float],
    width: float,
    height: float,
    mat,
    col,
    yaw_z: float = 0.0,
):
    """Vertical UV-mapped [0..1] quad for glowing taxiway signs, FIDS boards, and highway gantries."""
    bm = bmesh.new()
    try:
        hw, hh = 0.5 * width, 0.5 * height
        cx, cy, cz = center_xyz
        c, s = math.cos(yaw_z), math.sin(yaw_z)
        local = [(-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh)]
        uvs = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
        verts = [bm.verts.new((cx + lx * c, cy + lx * s, cz + lz)) for lx, lz in local]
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
