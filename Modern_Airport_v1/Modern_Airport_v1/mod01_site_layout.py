"""
mod01_site_layout.py - Section 01: Master Site, Perimeter Road, Recessed Drainage & Chain-Link Fence.
- Zero hardcoded coordinates (100% driven by specs.json / params.py).
- Recessed U-channel concrete drainage swales segmented clear of all taxiways + culvert headwalls.
- True 4m-spaced security fence with 3 barbed-wire strands and alpha-transparent chain-link panels.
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
from params import UV_SCALES, Z_LAYERS, ZONES, fence_bounds, service_road_inner_bounds, service_road_outer_bounds

COLLECTION_NAME = "01_Site_Layout"


def _build_perimeter_road(mats, col) -> None:
    s = ZONES["site"]
    rw = s["service_road_width"]
    z_top = Z_LAYERS["service_road_top"]
    h = 0.04
    cz = z_top - 0.5 * h
    ox0, ox1, oy0, oy1 = service_road_outer_bounds()
    ix0, ix1, iy0, iy1 = service_road_inner_bounds()

    bm = bmesh.new()
    # Non-overlapping North/South & East/West asphalt strips
    add_box_to_bm(bm, (ox1 - ox0, rw, h), (0.0, oy1 - 0.5 * rw, cz))
    add_box_to_bm(bm, (ox1 - ox0, rw, h), (0.0, oy0 + 0.5 * rw, cz))
    add_box_to_bm(bm, (rw, iy1 - iy0, h), (ox1 - 0.5 * rw, 0.0, cz))
    add_box_to_bm(bm, (rw, iy1 - iy0, h), (ox0 + 0.5 * rw, 0.0, cz))
    finalize_bm(bm, "Perimeter_Service_Road", mats["asphalt_road"], col, tile_m=UV_SCALES["asphalt_tile_m"])

    # Painted dashed centerline around perimeter road
    bm_m = bmesh.new()
    mz = z_top + 0.008
    dash_l = 4.0
    gap = 8.0
    for y_cl in (oy1 - 0.5 * rw, oy0 + 0.5 * rw):
        x = ix0 + 4.0
        while x < ix1 - 4.0:
            add_box_to_bm(bm_m, (dash_l, 0.16, 0.012), (x + 0.5 * dash_l, y_cl, mz))
            x += dash_l + gap
    for x_cl in (ox1 - 0.5 * rw, ox0 + 0.5 * rw):
        y = iy0 + 4.0
        while y < iy1 - 4.0:
            add_box_to_bm(bm_m, (0.16, dash_l, 0.012), (x_cl, y + 0.5 * dash_l, mz))
            y += dash_l + gap
    finalize_bm(bm_m, "Perimeter_Road_Markings", mats["paint_white"], col, tile_m=2.0)


def _build_recessed_drainage(mats, col) -> None:
    """Recessed concrete U-channel swales with sloped aprons and culvert headwalls at ends."""
    z_rim = Z_LAYERS["drainage_rim"]
    z_inv = Z_LAYERS["drainage_invert"]
    bm_conc = bmesh.new()
    bm_grate = bmesh.new()

    for seg in ZONES["drainage_segments"]:
        x0, x1 = seg["x_start"], seg["x_end"]
        y = seg["y"]
        w = seg["width"]
        length = x1 - x0
        cx = 0.5 * (x0 + x1)
        wall_t = 0.24
        depth = max(0.25, z_rim - z_inv)

        # Bottom invert slab (sunk cleanly below Z = 0)
        add_box_to_bm(bm_conc, (length, w, 0.14), (cx, y, z_inv - 0.07))
        # North & South concrete curb walls (flush at z_rim = +1 cm, never a tall curb)
        add_box_to_bm(bm_conc, (length, wall_t, depth), (cx, y - 0.5 * w + 0.5 * wall_t, z_rim - 0.5 * depth))
        add_box_to_bm(bm_conc, (length, wall_t, depth), (cx, y + 0.5 * w - 0.5 * wall_t, z_rim - 0.5 * depth))
        # End culvert headwalls
        for ex in (x0, x1):
            add_box_to_bm(bm_conc, (0.45, w + 0.4, depth + 0.12), (ex, y, z_rim - 0.5 * depth + 0.04))
            # Culvert protective steel bar screen
            for k in (-0.8, -0.4, 0.0, 0.4, 0.8):
                add_cylinder_to_bm(bm_grate, 0.03, 0.03, depth, (ex, y + k, z_rim - 0.5 * depth), segments=6)

    finalize_bm(bm_conc, "Airside_Drainage_Channels", mats["concrete_dark"], col, tile_m=UV_SCALES["concrete_slab_m"])
    finalize_bm(bm_grate, "Airside_Drainage_Culvert_Grates", mats["steel_galv"], col, tile_m=2.0)


def _build_security_fence(mats, col) -> None:
    """Galvanized 4m-spaced security fence with angled arms, 3 barbed-wire strands, and transparent chain-link."""
    s = ZONES["site"]
    fx0, fx1, fy0, fy1 = fence_bounds()
    fh = s["fence_height"]
    spacing = s["fence_post_spacing"]
    arm_len = s["fence_arm_len"]
    arm_ang = math.radians(s["fence_arm_angle_deg"])
    arm_out = arm_len * math.sin(arm_ang)
    arm_up = arm_len * math.cos(arm_ang)

    bm_posts = bmesh.new()
    bm_wire = bmesh.new()
    bm_mesh = bmesh.new()

    def add_post(px: float, py: float, nx: float, ny: float) -> None:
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
        # Top & bottom horizontal galvanized tension rails
        for rz in (0.12, fh - 0.06):
            add_tube_between(bm_posts, (x0, y0, rz), (x1, y1, rz), radius=0.024, segments=6)
        # 3 strands of outward barbed wire along extension arms
        for frac in (0.35, 0.68, 1.0):
            ax = nx * arm_out * frac
            ay = ny * arm_out * frac
            az = fh + arm_up * frac
            add_tube_between(bm_wire, (x0 + ax, y0 + ay, az), (x1 + ax, y1 + ay, az), radius=0.008, segments=4)
        # Single-sheet transparent chain-link mesh ribbon (alphaMode="BLEND")
        add_quad_to_bm(bm_mesh, (x0, y0, 0.08), (x1, y1, 0.08), (x1, y1, fh - 0.05), (x0, y0, fh - 0.05))

    add_edge((fx0, fy0), (fx1, fy0), 0.0, -1.0, skip_ends=False)
    add_edge((fx1, fy1), (fx0, fy1), 0.0, 1.0, skip_ends=False)
    add_edge((fx0, fy1), (fx0, fy0), -1.0, 0.0, skip_ends=True)
    add_edge((fx1, fy0), (fx1, fy1), 1.0, 0.0, skip_ends=True)

    finalize_bm(bm_posts, "Perimeter_Fence_Structure", mats["steel_galv"], col, tile_m=2.0)
    finalize_bm(bm_wire, "Perimeter_Fence_BarbedWire", mats["steel_dark"], col, tile_m=1.0)
    finalize_bm(bm_mesh, "Perimeter_Fence_Chainlink", mats["fence_chainlink"], col, tile_m=UV_SCALES["fence_tile_m"], recalc_normals=False)


def _build_corner_bollards(mats, col) -> None:
    """Tapered aviation orange/white striped corner boundary bollards with concrete plinths."""
    fx0, fx1, fy0, fy1 = fence_bounds()
    corners = [(fx0 - 1.8, fy0 - 1.8), (fx1 + 1.8, fy0 - 1.8), (fx1 + 1.8, fy1 + 1.8), (fx0 - 1.8, fy1 + 1.8)]
    bm_plinth = bmesh.new()
    bm_orange = bmesh.new()
    bm_white = bmesh.new()
    for cx, cy in corners:
        add_box_to_bm(bm_plinth, (1.1, 1.1, 0.18), (cx, cy, 0.09))
        add_cylinder_to_bm(bm_orange, 0.28, 0.22, 0.85, (cx, cy, 0.18 + 0.425), segments=14)
        add_cylinder_to_bm(bm_white, 0.225, 0.20, 0.28, (cx, cy, 1.03 + 0.14), segments=14)
        add_cylinder_to_bm(bm_orange, 0.20, 0.14, 0.30, (cx, cy, 1.31 + 0.15), segments=14)
    finalize_bm(bm_plinth, "Boundary_Bollard_Plinths", mats["concrete_struct"], col, tile_m=2.0)
    finalize_bm(bm_orange, "Boundary_Bollards_Orange", mats["paint_orange"], col, tile_m=1.0, smooth=True)
    finalize_bm(bm_white, "Boundary_Bollards_Reflective", mats["paint_white"], col, tile_m=1.0, smooth=True)


def build_section_01(mats):
    s = ZONES["site"]
    col = get_or_reset_collection(COLLECTION_NAME, reset=True)
    pad_t = s["pad_thickness"]
    create_box(
        "Site_Terrain_Pad",
        (s["width_x"], s["depth_y"], pad_t),
        (0.0, 0.0, Z_LAYERS["terrain_top"] - 0.5 * pad_t),
        mats["grass"],
        col,
        tile_m=UV_SCALES["grass_tile_m"],
    )
    _build_perimeter_road(mats, col)
    _build_recessed_drainage(mats, col)
    _build_security_fence(mats, col)
    _build_corner_bollards(mats, col)
    print(f"[OK] {COLLECTION_NAME}: {len(col.objects)} objects")
    return col
