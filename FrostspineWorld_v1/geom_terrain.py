"""
geom_terrain.py - Frostspine World v2.0 chunked LOD terrain system:
  - 8x8 seamless terrain chunks (LOD0=64x64/chunk, LOD1=32x32, LOD2=16x16)
    with downward seam skirts so transitions never crack.
  - Separate flat-shaded solid basalt plinth skirt (Plinth_Basalt_Skirt) grounded
    exactly at Z = 0.000 (eliminates vertical smooth-shading banding!).
  - Depth-mapped ocean sheet (Water_Ocean, also filling sea-level Mirror Lake)
    plus elevated reflective alpine Salt Lake sheet (Water_SaltLake).
  - Jagged magma Volcano caldera with basalt rim spires.
"""
from __future__ import annotations

import json
import math

import bmesh
import bpy

from geom_utils import add_frustum, create_pivot, ensure_collection, finalize_bm
from params import ASSETS_DIR, PARAMS, load_heightmap, world_pos


def _build_chunk_mesh(
    name: str,
    col: bpy.types.Collection,
    parent: bpy.types.Object,
    mat: bpy.types.Material,
    h_data: list[float],
    r0: int,
    r1: int,
    c0: int,
    c1: int,
    step: int,
    skirt_drop: float = 0.08,
) -> bpy.types.Object:
    m = PARAMS["grid_size"]
    s = PARAMS["world_span"]
    half = s * 0.5
    v_ex = PARAMS["vertical_exaggeration"]
    sea_z = PARAMS["sea_level_z"]

    rs = list(range(r0, r1, step))
    if rs[-1] != r1:
        rs.append(r1)
    cs = list(range(c0, c1, step))
    if cs[-1] != c1:
        cs.append(c1)

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.verify()

    grid = []
    for r in rs:
        y = (r / (m - 1)) * s - half
        row = []
        for c in cs:
            x = (c / (m - 1)) * s - half
            z = sea_z + (h_data[r * m + c] / 1000.0) * v_ex
            row.append(bm.verts.new((x, y, z)))
        grid.append(row)

    nr, nc = len(rs), len(cs)
    for ri in range(nr - 1):
        v0 = rs[ri] / (m - 1)
        v1 = rs[ri + 1] / (m - 1)
        for ci in range(nc - 1):
            u0 = cs[ci] / (m - 1)
            u1 = cs[ci + 1] / (m - 1)
            f = bm.faces.new((grid[ri][ci], grid[ri][ci + 1], grid[ri + 1][ci + 1], grid[ri + 1][ci]))
            f.material_index = 0
            for loop, uv in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
                loop[uv_layer].uv = uv

    # Compute exact continuous global vertex normals from the full 512x512 heightfield
    # so ALL 64 chunk edges have ZERO shading seam!
    dx_step = s / (m - 1)
    top_vert_normals: list[tuple[float, float, float]] = []
    for r in rs:
        rm = max(0, r - 1)
        rp = min(m - 1, r + 1)
        dy_d = (rp - rm) * dx_step
        for c in cs:
            cm = max(0, c - 1)
            cp = min(m - 1, c + 1)
            dx_d = (cp - cm) * dx_step
            zh_x = ((h_data[r * m + cp] - h_data[r * m + cm]) / 1000.0) * v_ex
            zh_y = ((h_data[rp * m + c] - h_data[rm * m + c]) / 1000.0) * v_ex
            nx_v = -zh_x / dx_d
            ny_v = -zh_y / dy_d
            nz_v = 1.0
            inv_l = 1.0 / math.sqrt(nx_v * nx_v + ny_v * ny_v + nz_v * nz_v)
            top_vert_normals.append((nx_v * inv_l, ny_v * inv_l, nz_v * inv_l))

    # Add downward seam skirts using DUPLICATED vertices so skirt folds NEVER bend top normals!
    if skirt_drop > 0.0:
        edges_seq = []
        if r0 > 0:
            edges_seq.append([grid[0][ci] for ci in range(nc)])
        if r1 < m - 1:
            edges_seq.append([grid[nr - 1][ci] for ci in range(nc - 1, -1, -1)])
        if c0 > 0:
            edges_seq.append([grid[ri][0] for ri in range(nr - 1, -1, -1)])
        if c1 < m - 1:
            edges_seq.append([grid[ri][nc - 1] for ri in range(nr)])
        for seq in edges_seq:
            sk_top = [bm.verts.new(v.co) for v in seq]
            sk_bot = [bm.verts.new((v.co.x, v.co.y, max(0.02, v.co.z - skirt_drop))) for v in seq]
            for i in range(len(seq) - 1):
                f = bm.faces.new((sk_bot[i], sk_bot[i + 1], sk_top[i + 1], sk_top[i]))
                f.material_index = 0
                f.smooth = False
                for loop in f.loops:
                    loop[uv_layer].uv = ((loop.vert.co.x + half) / s, (loop.vert.co.y + half) / s)

    obj = finalize_bm(
        bm,
        name=name,
        col=col,
        materials=[mat],
        parent=parent,
        smooth=True,
        recalc_normals=False,
        auto_uv=False,
    )
    # Lock exact continuous cross-chunk normals on the top terrain grid vertices
    mesh = obj.data
    n_top = len(top_vert_normals)
    full_normals = list(top_vert_normals)
    if len(mesh.vertices) > n_top:
        # Skirt vertices point flat downward/sideways (not interpolated into top faces)
        full_normals.extend([(0.0, 0.0, -1.0)] * (len(mesh.vertices) - n_top))
    try:
        mesh.normals_split_custom_set_from_vertices(full_normals)
    except Exception:
        pass
    mesh.update()
    return obj


def build_plinth_skirt(
    col: bpy.types.Collection,
    parent: bpy.types.Object,
    mats: dict[str, bpy.types.Material],
    h_data: list[float],
    step: int = 2,
) -> bpy.types.Object:
    """Separate flat-shaded solid basalt diorama plinth extending cleanly down to Z = 0.000."""
    m = PARAMS["grid_size"]
    s = PARAMS["world_span"]
    half = s * 0.5
    v_ex = PARAMS["vertical_exaggeration"]
    sea_z = PARAMS["sea_level_z"]
    plinth_z = PARAMS["plinth_bottom_z"]

    idx = list(range(0, m, max(1, step)))
    if idx[-1] != m - 1:
        idx.append(m - 1)

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.verify()

    perim_coords: list[tuple[float, float, float]] = []
    # South (r=0), East (c=m-1), North (r=m-1), West (c=0)
    for c in idx:
        perim_coords.append(((c / (m - 1)) * s - half, -half, sea_z + (h_data[c] / 1000.0) * v_ex))
    for r in idx[1:]:
        perim_coords.append((half, (r / (m - 1)) * s - half, sea_z + (h_data[r * m + (m - 1)] / 1000.0) * v_ex))
    for c in reversed(idx[:-1]):
        perim_coords.append(((c / (m - 1)) * s - half, half, sea_z + (h_data[(m - 1) * m + c] / 1000.0) * v_ex))
    for r in reversed(idx[1:-1]):
        perim_coords.append((-half, (r / (m - 1)) * s - half, sea_z + (h_data[r * m] / 1000.0) * v_ex))

    perim_top = [bm.verts.new(p) for p in perim_coords]
    perim_bot = [bm.verts.new((p[0], p[1], plinth_z)) for p in perim_coords]
    n_p = len(perim_top)

    for i in range(n_p):
        j = (i + 1) % n_p
        f = bm.faces.new((perim_bot[i], perim_bot[j], perim_top[j], perim_top[i]))
        f.material_index = 0
        for loop in f.loops:
            loop[uv_layer].uv = ((loop.vert.co.x + half) / 10.0, loop.vert.co.z / 4.0)

    # Bottom cap closing plinth cleanly at Z = 0.000
    center_bot = bm.verts.new((0.0, 0.0, plinth_z))
    for i in range(n_p):
        j = (i + 1) % n_p
        f = bm.faces.new((center_bot, perim_bot[j], perim_bot[i]))
        f.material_index = 0
        for loop in f.loops:
            loop[uv_layer].uv = ((loop.vert.co.x + half) / s, (loop.vert.co.y + half) / s)

    return finalize_bm(
        bm,
        name="Plinth_Basalt_Skirt",
        col=col,
        materials=[mats["Mat_Plinth_Basalt"]],
        parent=parent,
        smooth=False,
        recalc_normals=True,
        auto_uv=False,
    )


def build_terrain_chunks(
    col_lod0: bpy.types.Collection,
    parent: bpy.types.Object,
    mats: dict[str, bpy.types.Material],
    terrain_step: int = 1,
    build_extra_lods: bool = True,
) -> list[bpy.types.Object]:
    """Build 8x8 seamless chunk grid (LOD0 visible + LOD1/LOD2 hidden tiers)."""
    h_data = load_heightmap(use_eroded=True)
    m = PARAMS["grid_size"]
    n_grid = PARAMS.get("terrain_chunk_grid", 8)
    chunk_cells = (m - 1) // n_grid
    step0 = max(1, terrain_step)

    objs: list[bpy.types.Object] = []
    for gr in range(n_grid):
        r0 = gr * chunk_cells
        r1 = m - 1 if gr == n_grid - 1 else (gr + 1) * chunk_cells
        for gc in range(n_grid):
            c0 = gc * chunk_cells
            c1 = m - 1 if gc == n_grid - 1 else (gc + 1) * chunk_cells
            ch = _build_chunk_mesh(
                f"Terrain_LOD0_r{gr}_c{gc}",
                col_lod0,
                parent,
                mats["Mat_Terrain"],
                h_data,
                r0, r1, c0, c1,
                step=step0,
                skirt_drop=0.05,
            )
            objs.append(ch)

    if build_extra_lods:
        col_lod1 = ensure_collection("01b_Terrain_Chunks_LOD1")
        col_lod2 = ensure_collection("01c_Terrain_Chunks_LOD2")
        for gr in range(n_grid):
            r0 = gr * chunk_cells
            r1 = m - 1 if gr == n_grid - 1 else (gr + 1) * chunk_cells
            for gc in range(n_grid):
                c0 = gc * chunk_cells
                c1 = m - 1 if gc == n_grid - 1 else (gc + 1) * chunk_cells
                o1 = _build_chunk_mesh(
                    f"Terrain_LOD1_r{gr}_c{gc}",
                    col_lod1, parent, mats["Mat_Terrain"], h_data,
                    r0, r1, c0, c1, step=max(2, step0 * 2), skirt_drop=0.08,
                )
                o2 = _build_chunk_mesh(
                    f"Terrain_LOD2_r{gr}_c{gc}",
                    col_lod2, parent, mats["Mat_Terrain"], h_data,
                    r0, r1, c0, c1, step=max(4, step0 * 4), skirt_drop=0.14,
                )
                o1.hide_render = o1.hide_viewport = True
                o2.hide_render = o2.hide_viewport = True

    build_plinth_skirt(col_lod0, parent, mats, h_data, step=max(1, step0))
    return objs


def build_ocean_and_lakes(
    col: bpy.types.Collection,
    parent: bpy.types.Object,
    mats: dict[str, bpy.types.Material],
) -> list[bpy.types.Object]:
    """Build the ocean water plane (with depth/foam UVs) and alpine Salt Lake surface."""
    objs: list[bpy.types.Object] = []
    s = PARAMS["world_span"] - 0.04
    half = s * 0.5
    water_z = PARAMS["sea_level_z"] + PARAMS["water_surface_lift"]

    # 1. Ocean + sea-level Mirror Lake sheet (96x96 for clean specular sun glitter)
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.verify()
    res = 96
    grid = []
    for r in range(res + 1):
        v = r / res
        y = v * s - half
        grid.append([bm.verts.new(((c / res) * s - half, y, water_z)) for c in range(res + 1)])
    for r in range(res):
        v0, v1 = r / res, (r + 1) / res
        for c in range(res):
            u0, u1 = c / res, (c + 1) / res
            f = bm.faces.new((grid[r][c], grid[r][c + 1], grid[r + 1][c + 1], grid[r + 1][c]))
            f.material_index = 0
            for loop, uv in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
                loop[uv_layer].uv = uv
    objs.append(
        finalize_bm(
            bm, name="Water_Ocean", col=col, materials=[mats["Mat_Ocean_Water"]],
            parent=parent, smooth=True, recalc_normals=False, auto_uv=False,
        )
    )

    # 2. High-altitude Salt Lake reflective plane (exact baked bounds + altitude)
    meta_path = ASSETS_DIR / "baked" / "baked_meta.json"
    if meta_path.exists():
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        sl_alt_m = float(meta.get("salt_lake_alt_m", 4343.0))
        e0, e1, n0, n1 = meta.get("salt_lake_bounds", [45.2, 52.2, 51.4, 58.6])
        sl_z = PARAMS["sea_level_z"] + ((sl_alt_m + 3.0) / 1000.0) * PARAMS["vertical_exaggeration"]
        full_half = PARAMS["world_span"] * 0.5
        bm_s = bmesh.new()
        uv_s = bm_s.loops.layers.uv.verify()
        # Slightly inset lake sheet tucked smoothly inside rim basin
        x0, x1 = e0 - full_half + 0.15, e1 - full_half - 0.15
        y0, y1 = n0 - full_half + 0.15, n1 - full_half - 0.15
        vs = [
            bm_s.verts.new((x0, y0, sl_z)),
            bm_s.verts.new((x1, y0, sl_z)),
            bm_s.verts.new((x1, y1, sl_z)),
            bm_s.verts.new((x0, y1, sl_z)),
        ]
        f = bm_s.faces.new(vs)
        f.material_index = 0
        for loop, uv in zip(f.loops, ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))):
            loop[uv_s].uv = uv
        objs.append(
            finalize_bm(
                bm_s, name="Water_SaltLake", col=col, materials=[mats["Mat_Alpine_Lake"]],
                parent=parent, smooth=True, recalc_normals=False, auto_uv=False,
            )
        )

    return objs


def build_volcano(
    col: bpy.types.Collection,
    parent: bpy.types.Object,
    mats: dict[str, bpy.types.Material],
) -> bpy.types.Object:
    """Build the Volcano magma caldera pool & jagged basalt rim spires."""
    cfg = PARAMS["volcano"]
    vx, vy, vz = world_pos(cfg["e"], cfg["n"], lift=0.0, clamp_sea=True)
    pivot = create_pivot("Pivot_Volcano", location=(vx, vy, vz), parent=parent, col=col)

    bm = bmesh.new()
    add_frustum(
        bm,
        r_bottom=cfg["crater_r"] * 1.15,
        r_top=cfg["crater_r"] * 0.90,
        height=0.14,
        center=(0.0, 0.0, -0.02),
        segments=24,
        mat_index=0,  # Mat_Volcano_Lava
    )
    for i in range(14):
        ang = 2.0 * math.pi * i / 14.0
        dist = cfg["crater_r"] * (0.94 + 0.16 * math.sin(i * 2.7))
        h = 0.22 + 0.16 * abs(math.cos(i * 1.9))
        add_frustum(
            bm,
            r_bottom=0.20,
            r_top=0.04,
            height=h,
            center=(math.cos(ang) * dist, math.sin(ang) * dist, h * 0.35 - 0.06),
            rot_euler=(0.14 * math.sin(i), 0.14 * math.cos(i), ang),
            segments=7,
            mat_index=1,  # Mat_Plinth_Basalt
        )
    finalize_bm(
        bm,
        name="Volcano_Caldera",
        col=col,
        materials=[mats["Mat_Volcano_Lava"], mats["Mat_Plinth_Basalt"]],
        parent=pivot,
        smooth=False,
        uv_scale=2.0,
    )
    return pivot


def build_terrain_system(
    root_pivot: bpy.types.Object,
    mats: dict[str, bpy.types.Material],
    terrain_step: int = 1,
    build_extra_lods: bool = True,
) -> bpy.types.Object:
    col = ensure_collection("01_Terrain_and_Water")
    terrain_pivot = create_pivot("Pivot_Terrain", location=(0.0, 0.0, 0.0), parent=root_pivot, col=col)
    build_terrain_chunks(col, terrain_pivot, mats, terrain_step=terrain_step, build_extra_lods=build_extra_lods)
    build_ocean_and_lakes(col, terrain_pivot, mats)
    build_volcano(col, terrain_pivot, mats)
    return terrain_pivot
