"""
mod08_landside_viaduct.py - Section 08: Landside Departures Viaduct, Sloped Approach/Exit Ramps,
Arrivals Boulevard, Glazed Pedestrian Skybridges, 3-Level Parking Garage w/ Solar Canopies & Vehicles.
- Viaduct south curb meets Terminal north wall flush (Y = +74.0 m).
- Continuous 90m sloped approach/exit ramps descend smoothly from Z=5.20m to Z=0.03m (5.74% grade).
"""
from __future__ import annotations

import math

import bmesh

from blender_core import (
    add_box_to_bm,
    add_cylinder_to_bm,
    add_quad_to_bm,
    finalize_bm,
    get_or_reset_collection,
)
from params import UV_SCALES, Z_LAYERS, ZONES, rect_bounds, viaduct_surface_z

COLLECTION_NAME = "08_Landside_Viaduct_Parking"


def _build_viaduct_and_ramps(mats, col) -> None:
    ls = ZONES["landside"]
    vy = ls["viaduct_center"][1]
    vw = ls["viaduct_width_y"]
    vl = ls["viaduct_length_x"]
    rl = ls["viaduct_ramp_length_x"]
    dt = ls["viaduct_deck_thickness"]
    z_ground = Z_LAYERS["service_road_top"]

    bm_conc = bmesh.new()
    bm_asph = bmesh.new()
    bm_paint = bmesh.new()
    bm_steel = bmesh.new()
    bm_emit = bmesh.new()

    # Ground-level Arrivals Boulevard connecting ramp toes to terminal & parking
    bx = ls["arrivals_boulevard_x"]
    by0 = ls["arrivals_boulevard_y_start"]
    by1 = ls["arrivals_boulevard_y_end"]
    add_box_to_bm(bm_asph, (bx, by1 - by0, 0.06), (0.0, 0.5 * (by0 + by1), z_ground - 0.03))

    # Continuous segmented Departures Viaduct + West/East 90m Approach/Exit Ramps
    x_total_half = 0.5 * vl + rl
    n_segs = 50
    dx = (2.0 * x_total_half) / n_segs
    for i in range(n_segs):
        xa = -x_total_half + i * dx
        xb = xa + dx
        xm = 0.5 * (xa + xb)
        za = viaduct_surface_z(xa)
        zb = viaduct_surface_z(xb)
        zm = 0.5 * (za + zb)
        seg_len = math.hypot(xb - xa, zb - za) + 0.08
        pitch = -math.atan2(zb - za, xb - xa)
        # Concrete box-girder deck
        add_box_to_bm(bm_conc, (seg_len, vw, dt), (xm, vy, zm - 0.5 * dt), rot_xyz=(0.0, pitch, 0.0))
        # Asphalt wearing surface on deck top
        add_box_to_bm(bm_asph, (seg_len, vw - 1.2, 0.08), (xm, vy, zm + 0.02), rot_xyz=(0.0, pitch, 0.0))
        # Jersey safety barriers on north edge (and outer ramps)
        add_box_to_bm(bm_conc, (seg_len, 0.45, 1.05), (xm, vy + 0.5 * vw - 0.25, zm + 0.525), rot_xyz=(0.0, pitch, 0.0))
        if abs(xm) > 0.5 * vl:
            add_box_to_bm(bm_conc, (seg_len, 0.45, 1.05), (xm, vy - 0.5 * vw + 0.25, zm + 0.525), rot_xyz=(0.0, pitch, 0.0))
        # Dashed white traffic lane lines along viaduct & ramps
        if i % 2 == 0:
            add_box_to_bm(bm_paint, (seg_len * 0.6, 0.16, 0.015), (xm, vy, zm + 0.065), rot_xyz=(0.0, pitch, 0.0))

    # Concrete Y-Piers & Viaduct Streetlights every 22m
    px = -x_total_half + 18.0
    while px <= x_total_half - 18.0:
        zp = viaduct_surface_z(px)
        pier_h = zp - dt
        if pier_h > 0.35:
            # Grounded twin tapered columns + hammerhead cap beam
            for py_off in (-3.8, 3.8):
                add_cylinder_to_bm(bm_conc, 0.62, 0.52, pier_h, (px, vy + py_off, 0.5 * pier_h), segments=10)
            add_box_to_bm(bm_conc, (1.2, vw - 2.0, 0.75), (px, vy, pier_h - 0.35))
        # Streetlight pole along north parapet
        pole_h = 7.5
        add_cylinder_to_bm(bm_steel, 0.12, 0.07, pole_h, (px, vy + 0.5 * vw - 0.25, zp + 1.0 + 0.5 * pole_h), segments=8)
        add_box_to_bm(bm_steel, (0.14, 2.2, 0.12), (px, vy + 0.5 * vw - 1.3, zp + 1.0 + pole_h))
        add_box_to_bm(bm_emit, (0.35, 0.85, 0.08), (px, vy + 0.5 * vw - 2.1, zp + 0.92 + pole_h))
        px += 22.0

    finalize_bm(bm_conc, "Landside_Viaduct_Concrete", mats["concrete_struct"], col, tile_m=UV_SCALES["concrete_slab_m"])
    finalize_bm(bm_asph, "Landside_Viaduct_Roadways", mats["asphalt_road"], col, tile_m=UV_SCALES["asphalt_tile_m"])
    finalize_bm(bm_paint, "Landside_Road_Markings", mats["paint_white"], col, tile_m=4.0)
    finalize_bm(bm_steel, "Landside_Streetlight_Poles", mats["steel_galv"], col, tile_m=2.0)
    finalize_bm(bm_emit, "Landside_Streetlight_LEDs", mats["emit_white"], col, tile_m=1.0)


def _build_skybridges_and_parking(mats, col) -> None:
    ls = ZONES["landside"]
    px, py = ls["parking_center"][0], ls["parking_center"][1]
    pl, pd = ls["parking_length_x"], ls["parking_depth_y"]
    levels = ls["parking_levels"]
    fh = ls["parking_floor_height"]
    x0, x1, y0, y1 = rect_bounds(px, py, pl, pd)
    vy_north = ls["viaduct_center"][1] + 0.5 * ls["viaduct_width_y"]

    bm_conc = bmesh.new()
    bm_metal = bmesh.new()
    bm_glass = bmesh.new()
    bm_solar = bmesh.new()
    bm_trees_f = bmesh.new()
    bm_trees_b = bmesh.new()

    # 1. Twin Glazed Pedestrian Skybridges linking Departures Viaduct (Y=88) to Parking Garage (Y=119)
    sb_w = ls["skybridge_width"]
    sb_z = ls["skybridge_z"]
    sb_h = 3.6
    sb_len = y0 - vy_north
    sb_cy = 0.5 * (vy_north + y0)
    for sx in ls["skybridge_x_positions"]:
        add_box_to_bm(bm_conc, (sb_w, sb_len + 1.0, 0.45), (sx, sb_cy, sb_z - 0.225))
        add_box_to_bm(bm_metal, (sb_w + 0.4, sb_len + 1.0, 0.35), (sx, sb_cy, sb_z + sb_h))
        # Mid-span support pier
        add_cylinder_to_bm(bm_conc, 0.55, 0.48, sb_z - 0.45, (sx, sb_cy, 0.5 * (sb_z - 0.45)), segments=10)
        # Single-sheet glass sides
        for side in (-1.0, 1.0):
            gx = sx + side * (0.5 * sb_w - 0.08)
            add_quad_to_bm(bm_glass, (gx, vy_north, sb_z), (gx, y0, sb_z), (gx, y0, sb_z + sb_h - 0.15), (gx, vy_north, sb_z + sb_h - 0.15))

    # 2. 3-Level Multi-Story Parking Structure (Central 200 x 72m block + flanking surface lots)
    g_len = 200.0
    g_dep = 72.0
    gx0, gx1, gy0, gy1 = rect_bounds(px, py, g_len, g_dep)
    # Surface asphalt apron surrounding parking garage
    add_box_to_bm(bm_conc, (pl, pd, 0.08), (px, py, 0.04))

    for lvl in range(levels + 1):
        lz = lvl * fh
        add_box_to_bm(bm_conc, (g_len, g_dep, 0.38), (px, py, lz + 0.19))
        if lvl > 0:
            # Perimeter parapet spandrel walls
            add_box_to_bm(bm_conc, (g_len, 0.35, 1.15), (px, gy0 + 0.175, lz + 0.75))
            add_box_to_bm(bm_conc, (g_len, 0.35, 1.15), (px, gy1 - 0.175, lz + 0.75))
            add_box_to_bm(bm_conc, (0.35, g_dep, 1.15), (gx0 + 0.175, py, lz + 0.75))
            add_box_to_bm(bm_conc, (0.35, g_dep, 1.15), (gx1 - 0.175, py, lz + 0.75))

    # Structural column grid & twin helical access ramp drums on West/East ends of garage
    total_h = levels * fh
    for cx_col in range(int(gx0 + 10), int(gx1), 18):
        for cy_col in range(int(gy0 + 8), int(gy1), 18):
            add_box_to_bm(bm_conc, (0.65, 0.65, total_h), (float(cx_col), float(cy_col), 0.5 * total_h))
    for r_side in (-1.0, 1.0):
        rx = px + r_side * (0.5 * g_len + 10.5)
        add_cylinder_to_bm(bm_conc, 10.5, 10.5, total_h + 1.1, (rx, py, 0.5 * (total_h + 1.1)), segments=20)
        add_cylinder_to_bm(bm_metal, 10.8, 10.8, 0.35, (rx, py, total_h + 1.25), segments=20)

    # Rooftop Photovoltaic Solar Shade Canopies on Top Parking Deck
    z_top = total_h + 0.38
    for row_y in (gy0 + 14.0, py, gy1 - 14.0):
        # Support frame posts
        for sx in range(int(gx0 + 16), int(gx1 - 12), 20):
            add_box_to_bm(bm_metal, (0.32, 0.32, 3.4), (float(sx), row_y, z_top + 1.7))
        # Tilted solar array panel strip
        add_box_to_bm(bm_solar, (g_len - 20.0, 11.5, 0.18), (px, row_y, z_top + 3.5), rot_xyz=(math.radians(9.0), 0.0, 0.0))

    # Stylized Landscaping Tree Boulevard along North Parking Frontage & Landside Medians
    for tx in range(-150, 151, 18):
        for ty in (y1 + 10.0, 104.0):
            if abs(tx) < 16 and ty < 115.0:
                continue
            add_cylinder_to_bm(bm_trees_b, 0.24, 0.16, 2.8, (float(tx), ty, 1.4), segments=7)
            add_cylinder_to_bm(bm_trees_f, 2.4, 1.2, 4.2, (float(tx), ty, 4.3), segments=9)

    finalize_bm(bm_conc, "Parking_Garage_And_Skybridge_Concrete", mats["concrete_struct"], col, tile_m=UV_SCALES["concrete_slab_m"])
    finalize_bm(bm_metal, "Parking_Steel_And_SolarFrames", mats["alu_cladding"], col, tile_m=4.0)
    finalize_bm(bm_glass, "Skybridge_Curtain_Glass", mats["glass_terminal"], col, tile_m=4.0, recalc_normals=False)
    finalize_bm(bm_solar, "Parking_Roof_SolarCanopies", mats["solar_panel"], col, tile_m=4.0)
    finalize_bm(bm_trees_f, "Landside_Trees_Foliage", mats["foliage"], col, tile_m=2.0, smooth=True)
    finalize_bm(bm_trees_b, "Landside_Trees_Trunks", mats["bark"], col, tile_m=1.0)


def _build_parked_vehicles(mats, col) -> None:
    """Stylized low-poly faceted passenger cars on viaduct drop-off lanes & parking deck."""
    ls = ZONES["landside"]
    vy = ls["viaduct_center"][1]
    vz = ls["viaduct_elevation_z"] + 0.06
    px, py = ls["parking_center"][0], ls["parking_center"][1]
    z_roof = ls["parking_levels"] * ls["parking_floor_height"] + 0.38

    car_bms = [bmesh.new() for _ in range(4)]
    car_mats = [mats["car_blue"], mats["car_silver"], mats["car_red"], mats["car_white"]]
    bm_wheels = bmesh.new()

    def add_car(bm_body, cx: float, cy: float, cz: float, yaw: float) -> None:
        # Lower body + tapered cabin greenhouse
        add_box_to_bm(bm_body, (4.4, 1.82, 0.78), (cx, cy, cz + 0.65), rot_xyz=(0.0, 0.0, yaw))
        add_box_to_bm(bm_body, (2.3, 1.56, 0.56), (cx - 0.15 * math.cos(yaw), cy - 0.15 * math.sin(yaw), cz + 1.28), rot_xyz=(0.0, 0.0, yaw))
        # 4 wheels grounded cleanly at cz
        c, s = math.cos(yaw), math.sin(yaw)
        for lx in (-1.35, 1.35):
            for ly in (-0.88, 0.88):
                wx = cx + lx * c - ly * s
                wy = cy + lx * s + ly * c
                add_cylinder_to_bm(bm_wheels, 0.32, 0.32, 0.22, (wx, wy, cz + 0.32), segments=8, rot_xyz=(0.5 * math.pi, 0.0, yaw))

    # Drop-off traffic along Departures Viaduct
    for idx, cx in enumerate(range(-125, 130, 26)):
        add_car(car_bms[idx % 4], float(cx), vy - 2.6, vz, 0.0)
        if idx % 2 == 0:
            add_car(car_bms[(idx + 2) % 4], float(cx + 9.0), vy + 2.4, vz, 0.0)

    # Parked cars on Rooftop Solar Parking Deck
    c_idx = 0
    for row_y in (py - 22.0, py - 15.0, py + 15.0, py + 22.0):
        for cx in range(-84, 85, 7):
            if (cx + int(row_y)) % 3 == 0:
                continue
            add_car(car_bms[c_idx % 4], float(cx), row_y, z_roof, 0.5 * math.pi)
            c_idx += 1

    for i, (bm_c, mat_c) in enumerate(zip(car_bms, car_mats), start=1):
        finalize_bm(bm_c, f"Landside_Vehicles_Color{i}", mat_c, col, tile_m=2.0)
    finalize_bm(bm_wheels, "Landside_Vehicle_Tires", mats["rubber_black"], col, tile_m=1.0, smooth=True)


def build_section_08(mats):
    col = get_or_reset_collection(COLLECTION_NAME, reset=True)
    _build_viaduct_and_ramps(mats, col)
    _build_skybridges_and_parking(mats, col)
    _build_parked_vehicles(mats, col)
    print(f"[OK] {COLLECTION_NAME}: {len(col.objects)} objects")
    return col
