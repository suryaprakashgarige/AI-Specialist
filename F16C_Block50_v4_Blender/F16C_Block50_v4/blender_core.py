"""
blender_core.py — Self-contained Blender 5.2+ / 5.3+ geometry, UV, pivot, and
texture packing library. Zero external paths, guaranteed bmesh.free() hygiene.
"""
from __future__ import annotations

import math
from pathlib import Path
from typing import Callable, Iterable, Sequence

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector


def ensure_collection(name: str, parent: bpy.types.Collection | None = None) -> bpy.types.Collection:
    """Get or create a Blender collection cleanly."""
    if name in bpy.data.collections:
        return bpy.data.collections[name]
    col = bpy.data.collections.new(name)
    if parent is None:
        bpy.context.scene.collection.children.link(col)
    else:
        parent.children.link(col)
    return col


def link_object(obj: bpy.types.Object, collection: bpy.types.Collection) -> bpy.types.Object:
    """Link object exclusively to target collection."""
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    collection.objects.link(obj)
    return obj


def set_smooth_shading(mesh: bpy.types.Mesh, smooth: bool = True) -> None:
    """Blender 5.2+ safe smooth shading (no deprecated use_auto_smooth)."""
    if len(mesh.polygons) > 0:
        mesh.polygons.foreach_set("use_smooth", [smooth] * len(mesh.polygons))


def assign_box_uv(bm: bmesh.types.BMesh, uv_scale: float = 1.0) -> None:
    """Assign deterministic triplanar box UVs with consistent world-metric scale."""
    uv_layer = bm.loops.layers.uv.verify()
    for face in bm.faces:
        n = face.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in face.loops:
            co = loop.vert.co
            if az >= ax and az >= ay:
                u, v = co.x * uv_scale, co.y * uv_scale
            elif ax >= ay and ax >= az:
                u, v = co.y * uv_scale, co.z * uv_scale
            else:
                u, v = co.x * uv_scale, co.z * uv_scale
            loop[uv_layer].uv = (u, v)




def assign_aircraft_planar_uv(
    bm: bmesh.types.BMesh,
    y_min: float = -7.515,
    y_max: float = 7.515,
    x_span: float = 4.725,
    mode: str = "top",
    z_min: float = 0.50,
    z_max: float = 5.10,
) -> None:
    """
    Assign exact normalized [0,1] aircraft-space UVs so high-res 2K tactical
    livery, camo demarcation, panel lines, USAF roundels, and tail stencils
    align pixel-accurately onto the airframe without distortion or tiling seams!
    mode='top'  : U = normalized Y (tail=0 -> nose=1), V = normalized X (-span -> +span)
    mode='side' : Split-side vertical tail UV (Y in [-7.515, -2.515], Z in [2.10, 5.15])
                  Port (-X) maps to bottom half [0..0.5] with reversed U so decals read
                  left-to-right identically on BOTH sides; Starboard (+X) maps to [0.5..1].
    """
    uv_layer = bm.loops.layers.uv.verify()
    inv_y = 1.0 / max(y_max - y_min, 1e-6)
    inv_x = 1.0 / max(2.0 * x_span, 1e-6)
    inv_z = 1.0 / max(z_max - z_min, 1e-6)
    inv_ty = 1.0 / 5.00
    inv_tz = 1.0 / 3.05
    for face in bm.faces:
        if mode == "side":
            # Use average X / normal X so port (-X) & starboard (+X) skins never mirror text
            is_port = face.normal.x < -0.05 or (abs(face.normal.x) <= 0.05 and sum(l.vert.co.x for l in face.loops) < 0.0)
            for loop in face.loops:
                co = loop.vert.co
                ut = max(0.0, min(1.0, (co.y - (-7.515)) * inv_ty))
                vt = max(0.0, min(1.0, (co.z - 2.10) * inv_tz))
                if is_port:
                    loop[uv_layer].uv = (1.0 - ut, 0.02 + 0.46 * vt)
                else:
                    loop[uv_layer].uv = (ut, 0.52 + 0.46 * vt)
        else:
            for loop in face.loops:
                co = loop.vert.co
                u = (co.y - y_min) * inv_y
                v = (co.x + x_span) * inv_x
                loop[uv_layer].uv = (max(0.0, min(1.0, u)), max(0.0, min(1.0, v)))


def finalize_bm(
    bm: bmesh.types.BMesh,
    name: str,
    collection: bpy.types.Collection,
    material: bpy.types.Material | None = None,
    smooth: bool = True,
    uv_scale: float = 1.0,
    recalc_normals: bool = True,
    auto_uv: bool = True,
    uv_mode: str = "box",
) -> bpy.types.Object:
    """Finalize BMesh into a Blender Object with guaranteed bm.free() cleanup."""
    try:
        bm.normal_update()
        if recalc_normals and len(bm.faces) > 0:
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        if auto_uv and len(bm.faces) > 0:
            if uv_mode in ("top", "side"):
                assign_aircraft_planar_uv(bm, mode=uv_mode)
            else:
                assign_box_uv(bm, uv_scale=uv_scale)
        mesh = bpy.data.meshes.new(name)
        bm.to_mesh(mesh)
        set_smooth_shading(mesh, smooth=smooth)
        mesh.update()
        obj = bpy.data.objects.new(name, mesh)
        link_object(obj, collection)
        if material is not None:
            if len(obj.data.materials) == 0:
                obj.data.materials.append(material)
            else:
                obj.data.materials[0] = material
        return obj
    finally:
        bm.free()


def make_loft_object(
    name: str,
    rings: Sequence[Sequence[tuple[float, float, float]]],
    collection: bpy.types.Collection,
    material: bpy.types.Material | None = None,
    cap_start: bool = True,
    cap_end: bool = True,
    closed_ring: bool = True,
    smooth: bool = True,
    uv_scale: float = 1.0,
    single_sided: bool = False,
    uv_mode: str = "box",
) -> bpy.types.Object:
    """Build a multi-station loft mesh from ordered 3D cross-section rings."""
    bm = bmesh.new()
    try:
        n_rings = len(rings)
        n_pts = len(rings[0])
        v_rings: list[list[bmesh.types.BMVert]] = []
        for r in rings:
            v_rings.append([bm.verts.new(pt) for pt in r])

        seg_count = n_pts if closed_ring else (n_pts - 1)
        for i in range(n_rings - 1):
            r0 = v_rings[i]
            r1 = v_rings[i + 1]
            for j in range(seg_count):
                jn = (j + 1) % n_pts
                try:
                    bm.faces.new((r0[j], r0[jn], r1[jn], r1[j]))
                except ValueError:
                    pass

        if cap_start and closed_ring and n_pts >= 3:
            try:
                bm.faces.new(list(reversed(v_rings[0])))
            except ValueError:
                pass
        if cap_end and closed_ring and n_pts >= 3:
            try:
                bm.faces.new(v_rings[-1])
            except ValueError:
                pass

        return finalize_bm(
            bm,
            name=name,
            collection=collection,
            material=material,
            smooth=smooth,
            uv_scale=uv_scale,
            recalc_normals=not single_sided,
            uv_mode=uv_mode,
        )
    except Exception:
        bm.free()
        raise


def make_box(
    name: str,
    center: tuple[float, float, float],
    size: tuple[float, float, float],
    collection: bpy.types.Collection,
    material: bpy.types.Material | None = None,
    rot_euler: tuple[float, float, float] = (0.0, 0.0, 0.0),
    bevel: float = 0.0,
    smooth: bool = False,
    uv_scale: float = 1.0,
) -> bpy.types.Object:
    """Create a metric oriented box with optional safe bmesh bevel."""
    bm = bmesh.new()
    try:
        mat_scale = Matrix.Diagonal((size[0], size[1], size[2], 1.0))
        mat_rot = Matrix.Rotation(rot_euler[2], 4, "Z") @ Matrix.Rotation(rot_euler[1], 4, "Y") @ Matrix.Rotation(rot_euler[0], 4, "X")
        mat_trans = Matrix.Translation(center)
        bmesh.ops.create_cube(bm, size=1.0, matrix=mat_trans @ mat_rot @ mat_scale)
        if bevel > 0.0:
            max_b = 0.35 * min(size)
            bmesh.ops.bevel(
                bm,
                geom=list(bm.edges),
                offset=min(bevel, max_b),
                segments=2,
                affect="EDGES",
                clamp_overlap=True,
            )
        return finalize_bm(bm, name, collection, material, smooth=smooth, uv_scale=uv_scale)
    except Exception:
        bm.free()
        raise


def make_tube_segment(
    name: str,
    p0: tuple[float, float, float],
    p1: tuple[float, float, float],
    r0: float,
    r1: float,
    collection: bpy.types.Collection,
    material: bpy.types.Material | None = None,
    segments: int = 20,
    cap: bool = True,
    smooth: bool = True,
    uv_scale: float = 1.0,
) -> bpy.types.Object:
    """Create a tapered cylinder/strut directly between exact 3D endpoints p0 -> p1."""
    v0 = Vector(p0)
    v1 = Vector(p1)
    dv = v1 - v0
    length = dv.length
    if length < 1e-6:
        raise ValueError(f"Zero-length tube segment for {name}")
    axis = dv.normalized()
    ref = Vector((0.0, 0.0, 1.0)) if abs(axis.z) < 0.95 else Vector((1.0, 0.0, 0.0))
    u = axis.cross(ref).normalized()
    w = axis.cross(u).normalized()

    ring0 = []
    ring1 = []
    for i in range(segments):
        ang = 2.0 * math.pi * i / segments
        ca, sa = math.cos(ang), math.sin(ang)
        n_dir = u * ca + w * sa
        ring0.append(tuple(v0 + n_dir * r0))
        ring1.append(tuple(v1 + n_dir * r1))
    return make_loft_object(
        name=name,
        rings=[ring0, ring1],
        collection=collection,
        material=material,
        cap_start=cap,
        cap_end=cap,
        closed_ring=True,
        smooth=smooth,
        uv_scale=uv_scale,
    )


def make_wheel_assembly(
    name: str,
    center: tuple[float, float, float],
    tire_r: float,
    tire_w: float,
    rim_r: float,
    collection: bpy.types.Collection,
    mat_tire: bpy.types.Material,
    mat_rim: bpy.types.Material,
    segments: int = 36,
) -> list[bpy.types.Object]:
    """Create a realistic aircraft tire + recessed alloy rim wheel centered at center (axle along X)."""
    cx, cy, cz = center
    objs: list[bpy.types.Object] = []

    # 1. Profiled rounded-shoulder aircraft tire (revolved around X axis)
    profile = [
        (-0.50 * tire_w, rim_r),
        (-0.50 * tire_w, rim_r + 0.35 * (tire_r - rim_r)),
        (-0.46 * tire_w, rim_r + 0.78 * (tire_r - rim_r)),
        (-0.34 * tire_w, tire_r - 0.004),
        (0.00, tire_r),
        (0.34 * tire_w, tire_r - 0.004),
        (0.46 * tire_w, rim_r + 0.78 * (tire_r - rim_r)),
        (0.50 * tire_w, rim_r + 0.35 * (tire_r - rim_r)),
        (0.50 * tire_w, rim_r),
    ]
    rings = []
    for dx, r in profile:
        ring = []
        for i in range(segments):
            ang = 2.0 * math.pi * i / segments
            ring.append((cx + dx, cy + r * math.cos(ang), cz + r * math.sin(ang)))
        rings.append(ring)
    objs.append(
        make_loft_object(
            f"{name}_Tire",
            rings,
            collection,
            mat_tire,
            cap_start=False,
            cap_end=False,
            closed_ring=True,
            smooth=True,
            uv_scale=2.5,
        )
    )

    # 2. Recessed alloy rim & hub cap
    rim_profile = [
        (-0.44 * tire_w, 0.04),
        (-0.44 * tire_w, rim_r * 0.92),
        (-0.30 * tire_w, rim_r * 0.78),
        (-0.30 * tire_w, rim_r * 1.02),
        (0.30 * tire_w, rim_r * 1.02),
        (0.30 * tire_w, rim_r * 0.78),
        (0.44 * tire_w, rim_r * 0.92),
        (0.44 * tire_w, 0.04),
    ]
    rim_rings = []
    for dx, r in rim_profile:
        ring = []
        for i in range(segments):
            ang = 2.0 * math.pi * i / segments
            ring.append((cx + dx, cy + r * math.cos(ang), cz + r * math.sin(ang)))
        rim_rings.append(ring)
    objs.append(
        make_loft_object(
            f"{name}_Rim",
            rim_rings,
            collection,
            mat_rim,
            cap_start=True,
            cap_end=True,
            closed_ring=True,
            smooth=True,
            uv_scale=2.0,
        )
    )
    return objs


def create_pivot_empty(
    name: str,
    location: tuple[float, float, float],
    collection: bpy.types.Collection,
    rotation_matrix: Matrix | None = None,
    size: float = 0.25,
) -> bpy.types.Object:
    """
    Create a named rig pivot Empty with explicit matrix_world set immediately
    (even when rotation_matrix is None) so headless scripts never read a stale
    Identity matrix_world before depsgraph evaluation.
    """
    empty = bpy.data.objects.new(name, None)
    empty.empty_display_type = "ARROWS"
    empty.empty_display_size = size
    if rotation_matrix is not None:
        m = rotation_matrix.to_4x4()
        m.translation = Vector(location)
    else:
        m = Matrix.Translation(Vector(location))
    empty.matrix_world = m
    link_object(empty, collection)
    return empty


def create_hinged_pivot(
    name: str,
    p_in: tuple[float, float, float],
    p_out: tuple[float, float, float],
    collection: bpy.types.Collection,
    up_hint: tuple[float, float, float] = (0.0, 0.0, 1.0),
    local_axis: str = "X",
) -> bpy.types.Object:
    """
    Create a rig pivot Empty whose local X (or Z) axis aligns EXACTLY with the
    physical 3D swept hinge line p_in -> p_out so rotating locally never shears
    swept wings, flaperons, LEFs, or rudders.
    """
    v0 = Vector(p_in)
    v1 = Vector(p_out)
    mid = 0.5 * (v0 + v1)
    h = (v1 - v0).normalized()
    up = Vector(up_hint).normalized()
    if abs(h.dot(up)) > 0.98:
        up = Vector((0.0, 1.0, 0.0))

    if local_axis == "Z":
        z_ax = h
        y_ax = up.cross(z_ax).normalized()
        x_ax = y_ax.cross(z_ax).normalized()
    else:
        x_ax = h
        y_ax = up.cross(x_ax).normalized()
        z_ax = x_ax.cross(y_ax).normalized()

    rot = Matrix((
        (x_ax.x, y_ax.x, z_ax.x),
        (x_ax.y, y_ax.y, z_ax.y),
        (x_ax.z, y_ax.z, z_ax.z),
    ))
    return create_pivot_empty(name, tuple(mid), collection, rotation_matrix=rot, size=0.30)


def group_with_origin(
    pivot: bpy.types.Object,
    children: Iterable[bpy.types.Object],
) -> bpy.types.Object:
    """
    Parent world-space meshes or nested pivot Empties under `pivot` with ZERO
    double-translation risk in headless Blender 5.2+ AND clean local-space
    coordinates in exported glTF 2.0 / GLB:
      - Mesh children: transform vertex coordinates directly into `pivot`'s local
        frame (`inv_parent @ ch.matrix_world`) and zero the child's local TRS.
      - Nested Empty pivots: compute exact `matrix_basis = inv_parent @ child_mw`
        with identity `matrix_parent_inverse`.
    """
    bpy.context.view_layer.update()
    # Force explicit matrix_basis -> matrix_world synchronization
    parent_mw = pivot.matrix_basis.copy()
    if pivot.parent is not None:
        parent_mw = pivot.matrix_world.copy()
    else:
        pivot.matrix_world = parent_mw
    inv_parent = parent_mw.inverted()

    for ch in children:
        if ch is None or ch == pivot:
            continue
        ch_mw = ch.matrix_basis.copy() if ch.parent is None else ch.matrix_world.copy()
        local_m = inv_parent @ ch_mw
        if ch.type == "MESH" and ch.data is not None:
            ch.data.transform(local_m)
            ch.data.update()
            ch.parent = pivot
            ch.matrix_parent_inverse = Matrix.Identity(4)
            ch.matrix_basis = Matrix.Identity(4)
        else:
            ch.parent = pivot
            ch.matrix_parent_inverse = Matrix.Identity(4)
            ch.matrix_basis = local_m
    bpy.context.view_layer.update()
    return pivot


def pack_numpy_image(
    name: str,
    rgba_float: np.ndarray,
    colorspace: str = "sRGB",
    cache_dir: Path | None = None,
) -> bpy.types.Image:
    """
    Create, cache (optional), and pack a deterministic float32 RGBA numpy image
    into Blender 5.2+ cleanly so textures never turn black in Cycles or GLB.
    """
    h, w, c = rgba_float.shape
    assert c == 4, f"Expected RGBA (H,W,4), got {rgba_float.shape}"
    rgba_clean = np.clip(rgba_float.astype(np.float32), 0.0, 1.0)

    if name in bpy.data.images:
        bpy.data.images.remove(bpy.data.images[name])

    img = bpy.data.images.new(name=name, width=w, height=h, alpha=True, float_buffer=False)
    img.colorspace_settings.name = colorspace
    img.pixels.foreach_set(rgba_clean.ravel())

    if cache_dir is not None:
        cache_dir.mkdir(parents=True, exist_ok=True)
        out_png = cache_dir / f"{name}.png"
        img.filepath_raw = str(out_png)
        img.file_format = "PNG"
        img.save()

    img.pack()
    return img


def heightfield_to_normal_rgba(height: np.ndarray, strength: float = 1.5) -> np.ndarray:
    """Convert a 2D tileable heightfield in [0,1] into tangent-space RGB normal RGBA array."""
    gy, gx = np.gradient(height.astype(np.float32))
    nx = -gx * strength
    ny = -gy * strength
    nz = np.ones_like(nx)
    norm = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-8
    out = np.empty((height.shape[0], height.shape[1], 4), dtype=np.float32)
    out[..., 0] = 0.5 * (nx / norm) + 0.5
    out[..., 1] = 0.5 * (ny / norm) + 0.5
    out[..., 2] = 0.5 * (nz / norm) + 0.5
    out[..., 3] = 1.0
    return out
