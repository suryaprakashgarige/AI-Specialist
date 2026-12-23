"""
mod01_site_layout.py - Section 01 (v2.0): Master Site, 6.4km Rolling Countryside Skirt,
Distant Access Highways, Woodland Tree Lines, Gravel Shoulders, Recessed Drainage,
Upgraded Security Fence (concrete post bases, tension wires, security gatehouse) & Warning Beacons.
"""
from __future__ import annotations

import math

import bmesh

from blender_core import (
    add_box_to_bm,
    add_cylinder_to_bm,
    add_quad_to_bm,
    add_tube_between,
    create_box,
    finalize_bm,
    get_or_reset_collection,
)
from params import (
    UV_SCALES,
    Z_LAYERS,
    ZONES,
    fence_bounds,
    service_road_inner_bounds,
    service_road_outer_bounds,
    surroundings_elevation_z,
)

COLLECTION_NAME = "01_Site_Layout"


def _build_surroundings_skirt(mats, col) -> None:
    """6400 x 6400 m undulating surrounding countryside skirt + distant highways + woodland tree belts."""
    sur = ZONES["surroundings"]
    ow = sur["outer_width_x"]
    od = sur["outer_depth_y"]
    nx, ny = 80, 80

    bm = bmesh.new()
    verts = []
    for ix in range(nx + 1):
        x = -0.5 * ow + ow * (ix / nx)
        row = []
        for iy in range(ny + 1):
            y = -0.5 * od + od * (iy / ny)
            z = surroundings_elevation_z(x, y)
            row.append(bm.verts.new((x, y, z)))
        verts.append(row)
    for ix in range(nx):
        for iy in range(ny):
            bm.faces.new((verts[ix][iy], verts[ix + 1][iy], verts[ix + 1][iy + 1], verts[ix][iy + 1]))
    finalize_bm(bm, "Surroundings_Terrain_Skirt", mats["surroundings"], col, tile_m=UV_SCALES["surroundings_tile_m"], smooth=True)

    # Distant 4-lane Airport Access Expressway (North) & Regional Cross Highway
    bm_hw = bmesh.new()
    bm_mark = bmesh.new()
    hw_w = sur["highway_width"]
    hy0 = sur["highway_y_start"]
    hy1 = sur["highway_y_end"]
    n_seg = 40
    dy = (hy1 - hy0) / n_seg
    for i in range(n_seg):
        ya = hy0 + i * dy
        yb = ya + dy
        ym = 0.5 * (ya + yb)
        za = surroundings_elevation_z(0.0, ya)
        zb = surroundings_elevation_z(0.0, yb)
        zm = 0.5 * (za + zb) + 0.08
        pitch = math.atan2(zb - za, yb - ya)
        add_box_to_bm(bm_hw, (hw_w, dy + 1.0, 0.20), (0.0, ym, zm), rot_xyz=(pitch, 0.0, 0.0))
        if i % 2 == 0:
            add_box_to_bm(bm_mark, (0.35, dy * 0.55, 0.04), (0.0, ym, zm + 0.11), rot_xyz=(pitch, 0.0, 0.0))

    # East-West regional expressway at Y = cross_highway_y
    cy_hw = sur["cross_highway_y"]
    n_xseg = 56
    dx = (ow - 400.0) / n_xseg
    for i in range(n_xseg):
        xa = -0.5 * (ow - 400.0) + i * dx
        xb = xa + dx
        xm = 0.5 * (xa + xb)
        za = surroundings_elevation_z(xa, cy_hw)
        zb = surroundings_elevation_z(xb, cy_hw)
        zm = 0.5 * (za + zb) + 0.10
        roll = -math.atan2(zb - za, xb - xa)
        add_box_to_bm(bm_hw, (dx + 1.0, hw_w * 0.9, 0.22), (xm, cy_hw, zm), rot_xyz=(0.0, roll, 0.0))
        if i % 2 == 0:
            add_box_to_bm(bm_mark, (dx * 0.55, 0.35, 0.04), (xm, cy_hw, zm + 0.12), rot_xyz=(0.0, roll, 0.0))

    finalize_bm(bm_hw, "Surroundings_Access_Highways", mats["asphalt_road"], col, tile_m=UV_SCALES["asphalt_tile_m"])
    finalize_bm(bm_mark, "Surroundings_Highway_Markings", mats["paint_white"], col, tile_m=4.0)

    # Distant Perimeter Tree Lines & Woodland Groves framing horizon outside airport fence
    bm_fol_a = bmesh.new()
    bm_fol_b = bmesh.new()
    bm_trunks = bmesh.new()

    def plant_tree(tx: float, ty: float, scale: float, dark: bool) -> None:
        tz = surroundings_elevation_z(tx, ty)
        add_cylinder_to_bm(bm_trunks, 0.32 * scale, 0.20 * scale, 3.2 * scale, (tx, ty, tz + 1.6 * scale), segments=6)
        target = bm_fol_b if dark else bm_fol_a
        add_cylinder_to_bm(target, 3.2 * scale, 2.2 * scale, 3.8 * scale, (tx, ty, tz + 4.4 * scale), segments=8)
        add_cylinder_to_bm(target, 2.3 * scale, 0.6 * scale, 3.4 * scale, (tx, ty, tz + 7.2 * scale), segments=8)

    # Perimeter tree belts along South, East, West, and North outer buffer (scaled to site bounds, outside approach cones!)
    hx = int(0.5 * ZONES["site"]["width_x"])
    hy = int(0.5 * ZONES["site"]["depth_y"])
    idx = 0
    for tx in range(-hx + 80, hx - 79, 85):
        for ty_base in (-hy - 48.0, hy + 58.0):
            if ty_base > 0 and abs(tx) < 60.0:
                continue  # keep northern access highway clear
            jitter_x = ((idx * 17) % 13) - 6.0
            jitter_y = ((idx * 23) % 15) - 7.5
            sc = 1.0 + 0.5 * ((idx * 7) % 5) / 4.0
            plant_tree(tx + jitter_x, ty_base + jitter_y, sc, dark=(idx % 2 == 0))
            idx += 1

    # Flanking East/West woodland bands (kept strictly outside runway 09/27 approach corridor)
    rwy_y = ZONES["runway"]["center"][1]
    for ty in range(-hy, hy + 120, 60):
        if rwy_y - 70.0 <= ty <= rwy_y + 70.0:
            continue
        for side in (-1.0, 1.0):
            for ring in (hx + 75.0, hx + 145.0):
                tx = side * ring + (((idx * 19) % 16) - 8.0)
                sc = 1.05 + 0.55 * ((idx * 11) % 5) / 4.0
                plant_tree(tx, float(ty), sc, dark=(idx % 3 == 0))
                idx += 1

    finalize_bm(bm_fol_a, "Surroundings_Trees_Foliage_Light", mats["foliage"], col, tile_m=4.0, smooth=True)
    finalize_bm(bm_fol_b, "Surroundings_Trees_Foliage_Dark", mats["foliage_dark"], col, tile_m=4.0, smooth=True)
    finalize_bm(bm_trunks, "Surroundings_Trees_Trunks", mats["bark"], col, tile_m=2.0)


def _build_perimeter_road_and_shoulders(mats, col) -> None:
    s = ZONES["site"]
    rw = s["service_road_width"]
    z_top = Z_LAYERS["service_road_top"]
    z_grv = Z_LAYERS["gravel_shoulder_top"]
    h = 0.045
    cz = z_top - 0.5 * h
    ox0, ox1, oy0, oy1 = service_road_outer_bounds()
    ix0, ix1, iy0, iy1 = service_road_inner_bounds()

    # Gravel maintenance shoulders flanking service road (adds real-world turf/road breakup)
    bm_grv = bmesh.new()
    gw = rw + 3.4
    gh = 0.03
    add_box_to_bm(bm_grv, (ox1 - ox0 + 3.4, gw, gh), (0.0, oy1 - 0.5 * rw, z_grv - 0.5 * gh))
    add_box_to_bm(bm_grv, (ox1 - ox0 + 3.4, gw, gh), (0.0, oy0 + 0.5 * rw, z_grv - 0.5 * gh))
    add_box_to_bm(bm_grv, (gw, iy1 - iy0, gh), (ox1 - 0.5 * rw, 0.0, z_grv - 0.5 * gh))
    add_box_to_bm(bm_grv, (gw, iy1 - iy0, gh), (ox0 + 0.5 * rw, 0.0, z_grv - 0.5 * gh))
    # Landside access connector from airport north edge to parking & expressway
    hy = 0.5 * s["depth_y"]
    add_box_to_bm(bm_grv, (30.0, hy - 190.0, gh), (0.0, 0.5 * (205.0 + hy + 15.0), z_grv - 0.5 * gh))
    finalize_bm(bm_grv, "ServiceRoad_Gravel_Shoulders", mats["gravel"], col, tile_m=UV_SCALES["gravel_tile_m"])

    bm = bmesh.new()
    add_box_to_bm(bm, (ox1 - ox0, rw, h), (0.0, oy1 - 0.5 * rw, cz))
    add_box_to_bm(bm, (ox1 - ox0, rw, h), (0.0, oy0 + 0.5 * rw, cz))
    add_box_to_bm(bm, (rw, iy1 - iy0, h), (ox1 - 0.5 * rw, 0.0, cz))
    add_box_to_bm(bm, (rw, iy1 - iy0, h), (ox0 + 0.5 * rw, 0.0, cz))
    # Main landside airport entry boulevard connecting parking lot out to north expressway
    add_box_to_bm(bm, (24.0, hy - 185.0, h), (0.0, 0.5 * (205.0 + hy + 20.0), cz))
    finalize_bm(bm, "Perimeter_Service_Road", mats["asphalt_road"], col, tile_m=UV_SCALES["asphalt_tile_m"])

    bm_m = bmesh.new()
    mz = z_top + 0.008
    for y_cl in (oy1 - 0.5 * rw, oy0 + 0.5 * rw):
        x = ix0 + 4.0
        while x < ix1 - 4.0:
            add_box_to_bm(bm_m, (4.0, 0.16, 0.012), (x + 2.0, y_cl, mz))
            x += 12.0
    for x_cl in (ox1 - 0.5 * rw, ox0 + 0.5 * rw):
        y = iy0 + 4.0
        while y < iy1 - 4.0:
            add_box_to_bm(bm_m, (0.16, 4.0, 0.012), (x_cl, y + 2.0, mz))
            y += 12.0
    finalize_bm(bm_m, "Perimeter_Road_Markings", mats["paint_white"], col, tile_m=2.0)


def _build_recessed_drainage(mats, col) -> None:
    z_rim = Z_LAYERS["drainage_rim"]
    z_inv = Z_LAYERS["drainage_invert"]
    z_grv = Z_LAYERS["gravel_shoulder_top"]
    bm_conc = bmesh.new()
    bm_grate = bmesh.new()
    bm_grv = bmesh.new()

    for seg in ZONES["drainage_segments"]:
        x0, x1 = seg["x_start"], seg["x_end"]
        y = seg["y"]
        w = seg["width"]
        length = x1 - x0
        cx = 0.5 * (x0 + x1)
        wall_t = 0.24
        depth = max(0.25, z_rim - z_inv)

        # Dirt/gravel rip-rap verge strips flanking each concrete drainage swale
        for side in (-1.0, 1.0):
            add_box_to_bm(bm_grv, (length, 1.4, 0.024), (cx, y + side * (0.5 * w + 0.7), z_grv - 0.012))

        add_box_to_bm(bm_conc, (length, w, 0.14), (cx, y, z_inv - 0.07))
        add_box_to_bm(bm_conc, (length, wall_t, depth), (cx, y - 0.5 * w + 0.5 * wall_t, z_rim - 0.5 * depth))
        add_box_to_bm(bm_conc, (length, wall_t, depth), (cx, y + 0.5 * w - 0.5 * wall_t, z_rim - 0.5 * depth))
        for ex in (x0, x1):
            add_box_to_bm(bm_conc, (0.48, w + 0.45, depth + 0.12), (ex, y, z_rim - 0.5 * depth + 0.04))
            for k in (-0.8, -0.4, 0.0, 0.4, 0.8):
                add_cylinder_to_bm(bm_grate, 0.03, 0.03, depth, (ex, y + k, z_rim - 0.5 * depth), segments=6)

    finalize_bm(bm_grv, "Drainage_Gravel_Verges", mats["gravel"], col, tile_m=UV_SCALES["gravel_tile_m"])
    finalize_bm(bm_conc, "Airside_Drainage_Channels", mats["concrete_dark"], col, tile_m=UV_SCALES["concrete_slab_m"])
    finalize_bm(bm_grate, "Airside_Drainage_Culvert_Grates", mats["steel_galv"], col, tile_m=2.0)


def _build_security_fence_and_gate(mats, col) -> None:
    """Galvanized 4m security fence with concrete post plinths, tension wires, 3 barbed-wire strands,
    transparent chain-link panels, and an airside security vehicle gatehouse."""
    s = ZONES["site"]
    fx0, fx1, fy0, fy1 = fence_bounds()
    fh = s["fence_height"]
    spacing = s["fence_post_spacing"]
    arm_len = s["fence_arm_len"]
    arm_ang = math.radians(s["fence_arm_angle_deg"])
    arm_out = arm_len * math.sin(arm_ang)
    arm_up = arm_len * math.cos(arm_ang)

    bm_bases = bmesh.new()
    bm_posts = bmesh.new()
    bm_wire = bmesh.new()
    bm_mesh = bmesh.new()
    bm_gate_y = bmesh.new()

    def add_post(px: float, py: float, nx: float, ny: float) -> None:
        add_cylinder_to_bm(bm_bases, 0.16, 0.13, 0.22, (px, py, 0.11), segments=8)
        add_cylinder_to_bm(bm_posts, 0.045, 0.045, fh, (px, py, 0.5 * fh), segments=8)
        p_base = (px, py, fh)
        p_tip = (px + nx * arm_out, py + ny * arm_out, fh + arm_up)
        add_tube_between(bm_posts, p_base, p_tip, radius=0.025, segments=6)

    def add_edge(p_start, p_end, nx: float, ny: float, skip_ends: bool = False) -> None:
        x0, y0 = p_start
        x1, y1 = p_end
        dist = math.hypot(x1 - x0, y1 - y0)
        n_seg = max(2, int(round(dist / spacing)))
        i_start = 1 if skip_ends else 0
        i_end = n_seg if skip_ends else n_seg + 1
        for i in range(i_start, i_end):
            t = i / n_seg
            add_post(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, nx, ny)
        # Top, middle & bottom horizontal tension rails
        for rz in (0.14, 0.5 * fh, fh - 0.06):
            add_tube_between(bm_posts, (x0, y0, rz), (x1, y1, rz), radius=0.022, segments=6)
        # 3 outward barbed-wire strands
        for frac in (0.35, 0.68, 1.0):
            ax = nx * arm_out * frac
            ay = ny * arm_out * frac
            az = fh + arm_up * frac
            add_tube_between(bm_wire, (x0 + ax, y0 + ay, az), (x1 + ax, y1 + ay, az), radius=0.009, segments=4)
        add_quad_to_bm(bm_mesh, (x0, y0, 0.08), (x1, y1, 0.08), (x1, y1, fh - 0.05), (x0, y0, fh - 0.05))

    # South, West, East full edges; North edge split cleanly around Landside Boulevard (X in [-16, +16]) & Security Gate
    add_edge((fx0, fy0), (fx1, fy0), 0.0, -1.0, skip_ends=False)
    add_edge((fx0, fy1), (fx0, fy0), -1.0, 0.0, skip_ends=True)
    add_edge((fx1, fy0), (fx1, fy1), 1.0, 0.0, skip_ends=True)
    add_edge((fx1, fy1), (16.0, fy1), 0.0, 1.0, skip_ends=False)
    add_edge((-16.0, fy1), (fx0, fy1), 0.0, 1.0, skip_ends=False)

    # Airside Security Gatehouse & Sliding Gate Portal on East-North perimeter (X = security_gate_x)
    gx = s["security_gate_x"]
    add_box_to_bm(bm_bases, (5.5, 4.2, 3.2), (gx + 5.0, fy1 - 3.5, 1.6))
    add_box_to_bm(bm_posts, (6.2, 4.8, 0.25), (gx + 5.0, fy1 - 3.5, 3.3))
    add_box_to_bm(bm_gate_y, (0.35, 0.35, 1.15), (gx - 4.0, fy1 - 2.0, 0.575))
    add_tube_between(bm_gate_y, (gx - 4.0, fy1 - 2.0, 0.95), (gx + 2.5, fy1 - 2.0, 0.95), radius=0.06, segments=6)

    finalize_bm(bm_bases, "Perimeter_Fence_ConcreteBases", mats["concrete_struct"], col, tile_m=2.0)
    finalize_bm(bm_posts, "Perimeter_Fence_Structure", mats["steel_galv"], col, tile_m=2.0)
    finalize_bm(bm_wire, "Perimeter_Fence_BarbedWire", mats["steel_dark"], col, tile_m=1.0)
    finalize_bm(bm_mesh, "Perimeter_Fence_Chainlink", mats["fence_chainlink"], col, tile_m=UV_SCALES["fence_tile_m"], recalc_normals=False)
    finalize_bm(bm_gate_y, "Perimeter_Security_Barrier", mats["gse_yellow"], col, tile_m=1.0)


def _build_corner_bollards(mats, col) -> None:
    fx0, fx1, fy0, fy1 = fence_bounds()
    corners = [(fx0 - 1.8, fy0 - 1.8), (fx1 + 1.8, fy0 - 1.8), (fx1 + 1.8, fy1 + 1.8), (fx0 - 1.8, fy1 + 1.8)]
    bm_plinth = bmesh.new()
    bm_orange = bmesh.new()
    bm_white = bmesh.new()
    bm_beacon = bmesh.new()
    for cx, cy in corners:
        add_box_to_bm(bm_plinth, (1.15, 1.15, 0.20), (cx, cy, 0.10))
        add_cylinder_to_bm(bm_orange, 0.30, 0.23, 0.88, (cx, cy, 0.20 + 0.44), segments=14)
        add_cylinder_to_bm(bm_white, 0.235, 0.21, 0.28, (cx, cy, 1.08 + 0.14), segments=14)
        add_cylinder_to_bm(bm_orange, 0.21, 0.15, 0.30, (cx, cy, 1.36 + 0.15), segments=14)
        # Red aviation corner warning beacon
        add_cylinder_to_bm(bm_beacon, 0.12, 0.09, 0.20, (cx, cy, 1.76), segments=10)
    finalize_bm(bm_plinth, "Boundary_Bollard_Plinths", mats["concrete_struct"], col, tile_m=2.0)
    finalize_bm(bm_orange, "Boundary_Bollards_Orange", mats["paint_orange"], col, tile_m=1.0, smooth=True)
    finalize_bm(bm_white, "Boundary_Bollards_Reflective", mats["paint_white"], col, tile_m=1.0, smooth=True)
    finalize_bm(bm_beacon, "Boundary_Corner_Beacons", mats["emit_red"], col, tile_m=1.0, smooth=True)


def build_section_01(mats):
    s = ZONES["site"]
    col = get_or_reset_collection(COLLECTION_NAME, reset=True)
    _build_surroundings_skirt(mats, col)
    pad_t = s["pad_thickness"]
    create_box(
        "Site_Terrain_Pad",
        (s["width_x"], s["depth_y"], pad_t),
        (0.0, 0.0, Z_LAYERS["terrain_top"] - 0.5 * pad_t),
        mats["grass"],
        col,
        tile_m=UV_SCALES["grass_tile_m"],
    )
    _build_perimeter_road_and_shoulders(mats, col)
    _build_recessed_drainage(mats, col)
    _build_security_fence_and_gate(mats, col)
    _build_corner_bollards(mats, col)
    print(f"[OK] {COLLECTION_NAME}: {len(col.objects)} objects")
    return col
