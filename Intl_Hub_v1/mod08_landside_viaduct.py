"""
mod08_landside_viaduct.py - Section 08 (v2.0): Landside Departures Viaduct, Ramps,
Expansion Joints, Tubular Guardrails, Glass Bus/Taxi Shelters, Overhead Directional Gantry Signs,
3-Level Parking Garage w/ Solar Canopies, Sleek Cars (tinted glass & wheel rims) & Multi-Tier Trees.
"""
from __future__ import annotations

import math

import bmesh

from blender_core import (
    add_box_to_bm,
    add_cylinder_to_bm,
    add_quad_to_bm,
    add_wheel_with_rim,
    create_vertical_decal_quad,
    finalize_bm,
    get_or_reset_collection,
)
from params import UV_SCALES, Z_LAYERS, ZONES, rect_bounds, viaduct_surface_z

COLLECTION_NAME = "08_Landside_Viaduct_Parking"


def _build_viaduct_ramps_shelters_and_gantries(mats, col) -> None:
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
    bm_dark = bmesh.new()
    bm_glass = bmesh.new()
    bm_emit = bmesh.new()

    bx = ls["arrivals_boulevard_x"]
    by0, by1 = ls["arrivals_boulevard_y_start"], ls["arrivals_boulevard_y_end"]
    add_box_to_bm(bm_asph, (bx, by1 - by0, 0.06), (0.0, 0.5 * (by0 + by1), z_ground - 0.03))
    # Landscaped central concrete median island along arrivals boulevard (Y = 104)
    add_box_to_bm(bm_conc, (320.0, 3.6, 0.24), (0.0, 104.0, z_ground + 0.12))

    x_total_half = 0.5 * vl + rl
    n_segs = 50
    dx = (2.0 * x_total_half) / n_segs
    for i in range(n_segs):
        xa, xb = -x_total_half + i * dx, -x_total_half + (i + 1) * dx
        xm = 0.5 * (xa + xb)
        za, zb = viaduct_surface_z(xa), viaduct_surface_z(xb)
        zm = 0.5 * (za + zb)
        seg_len = math.hypot(xb - xa, zb - za) + 0.08
        pitch = -math.atan2(zb - za, xb - xa)
        add_box_to_bm(bm_conc, (seg_len, vw, dt), (xm, vy, zm - 0.5 * dt), rot_xyz=(0.0, pitch, 0.0))
        add_box_to_bm(bm_asph, (seg_len, vw - 1.2, 0.08), (xm, vy, zm + 0.02), rot_xyz=(0.0, pitch, 0.0))
        # Jersey barrier + upper steel tubular safety guardrail
        add_box_to_bm(bm_conc, (seg_len, 0.45, 0.95), (xm, vy + 0.5 * vw - 0.25, zm + 0.475), rot_xyz=(0.0, pitch, 0.0))
        add_box_to_bm(bm_steel, (seg_len, 0.12, 0.10), (xm, vy + 0.5 * vw - 0.25, zm + 1.28), rot_xyz=(0.0, pitch, 0.0))
        if abs(xm) > 0.5 * vl:
            add_box_to_bm(bm_conc, (seg_len, 0.45, 0.95), (xm, vy - 0.5 * vw + 0.25, zm + 0.475), rot_xyz=(0.0, pitch, 0.0))
            add_box_to_bm(bm_steel, (seg_len, 0.12, 0.10), (xm, vy - 0.5 * vw + 0.25, zm + 1.28), rot_xyz=(0.0, pitch, 0.0))
        if i % 2 == 0:
            add_box_to_bm(bm_paint, (seg_len * 0.6, 0.16, 0.015), (xm, vy, zm + 0.065), rot_xyz=(0.0, pitch, 0.0))
        # Steel deck expansion joints every 5 segments
        if i > 0 and i % 5 == 0:
            add_box_to_bm(bm_dark, (0.35, vw - 1.0, 0.03), (xa, vy, za + 0.058), rot_xyz=(0.0, pitch, 0.0))

    # Sculpted Concrete Hammerhead Piers & Streetlamps
    px = -x_total_half + 18.0
    while px <= x_total_half - 18.0:
        zp = viaduct_surface_z(px)
        pier_h = zp - dt
        if pier_h > 0.35:
            for py_off in (-3.8, 3.8):
                add_cylinder_to_bm(bm_conc, 0.65, 0.54, pier_h, (px, vy + py_off, 0.5 * pier_h), segments=12)
            add_box_to_bm(bm_conc, (1.3, vw - 1.8, 0.80), (px, vy, pier_h - 0.35))
        pole_h = 7.6
        add_cylinder_to_bm(bm_steel, 0.12, 0.07, pole_h, (px, vy + 0.5 * vw - 0.25, zp + 0.95 + 0.5 * pole_h), segments=8)
        add_box_to_bm(bm_steel, (0.14, 2.4, 0.12), (px, vy + 0.5 * vw - 1.35, zp + 0.95 + pole_h))
        add_box_to_bm(bm_emit, (0.38, 0.88, 0.08), (px, vy + 0.5 * vw - 2.25, zp + 0.87 + pole_h))
        px += 22.0

    # Glazed Bus & Taxi Pickup Shelters along Ground Arrivals Curb (Y = 91.5)
    for sx in (-105.0, -35.0, 35.0, 105.0):
        add_box_to_bm(bm_conc, (11.0, 3.4, 0.18), (sx, 91.5, z_ground + 0.09))
        add_box_to_bm(bm_dark, (10.6, 3.0, 0.18), (sx, 91.5, z_ground + 3.05))
        for lx in (-4.8, 0.0, 4.8):
            add_cylinder_to_bm(bm_steel, 0.08, 0.08, 2.9, (sx + lx, 92.8, z_ground + 1.55), segments=8)
        add_quad_to_bm(bm_glass, (sx - 4.8, 92.8, z_ground + 0.25), (sx + 4.8, 92.8, z_ground + 0.25),
                       (sx + 4.8, 92.8, z_ground + 2.95), (sx - 4.8, 92.8, z_ground + 2.95))

    # Overhead Directional Highway Gantry Signs at West & East Viaduct Approaches
    for idx, gx in enumerate((-175.0, 175.0), start=1):
        zg = viaduct_surface_z(gx)
        g_h = 6.2
        for side in (-1.0, 1.0):
            add_cylinder_to_bm(bm_steel, 0.22, 0.18, g_h, (gx, vy + side * (0.5 * vw + 0.6), zg + 0.5 * g_h), segments=10)
        add_box_to_bm(bm_steel, (0.45, vw + 1.6, 0.55), (gx, vy, zg + g_h))
        add_box_to_bm(bm_dark, (0.35, 8.8, 2.2), (gx, vy, zg + g_h + 0.15))
        create_vertical_decal_quad(f"Landside_Gantry_Sign_{idx:02d}", (gx + (0.22 if gx < 0 else -0.22), vy, zg + g_h + 0.15),
                                   8.4, 1.95, mats["gantry_depart"], col, yaw_z=0.5 * math.pi)

    finalize_bm(bm_conc, "Landside_Viaduct_Concrete", mats["concrete_struct"], col, tile_m=UV_SCALES["concrete_slab_m"])
    finalize_bm(bm_asph, "Landside_Viaduct_Roadways", mats["asphalt_road"], col, tile_m=UV_SCALES["asphalt_tile_m"])
    finalize_bm(bm_paint, "Landside_Road_Markings", mats["paint_white"], col, tile_m=4.0)
    finalize_bm(bm_steel, "Landside_Guardrails_Poles_Gantries", mats["steel_galv"], col, tile_m=2.0)
    finalize_bm(bm_dark, "Landside_ExpansionJoints_Shelters", mats["steel_dark"], col, tile_m=2.0)
    finalize_bm(bm_glass, "Landside_BusShelter_Glass", mats["glass_terminal"], col, tile_m=2.0, recalc_normals=False)
    finalize_bm(bm_emit, "Landside_Streetlight_LEDs", mats["emit_white"], col, tile_m=1.0)


def _build_skybridges_parking_and_trees(mats, col) -> None:
    ls = ZONES["landside"]
    px, py = ls["parking_center"][0], ls["parking_center"][1]
    pl, pd = ls["parking_length_x"], ls["parking_depth_y"]
    levels, fh = ls["parking_levels"], ls["parking_floor_height"]
    x0, x1, y0, y1 = rect_bounds(px, py, pl, pd)
    vy_north = ls["viaduct_center"][1] + 0.5 * ls["viaduct_width_y"]

    bm_conc = bmesh.new()
    bm_metal = bmesh.new()
    bm_glass = bmesh.new()
    bm_solar = bmesh.new()
    bm_fol_a = bmesh.new()
    bm_fol_b = bmesh.new()
    bm_bark = bmesh.new()

    sb_w, sb_z, sb_h = ls["skybridge_width"], ls["skybridge_z"], 3.6
    sb_len = y0 - vy_north
    sb_cy = 0.5 * (vy_north + y0)
    for sx in ls["skybridge_x_positions"]:
        add_box_to_bm(bm_conc, (sb_w, sb_len + 1.0, 0.45), (sx, sb_cy, sb_z - 0.225))
        add_box_to_bm(bm_metal, (sb_w + 0.4, sb_len + 1.0, 0.35), (sx, sb_cy, sb_z + sb_h))
        add_cylinder_to_bm(bm_conc, 0.55, 0.48, sb_z - 0.45, (sx, sb_cy, 0.5 * (sb_z - 0.45)), segments=10)
        for side in (-1.0, 1.0):
            gx = sx + side * (0.5 * sb_w - 0.08)
            add_quad_to_bm(bm_glass, (gx, vy_north, sb_z), (gx, y0, sb_z), (gx, y0, sb_z + sb_h - 0.15), (gx, vy_north, sb_z + sb_h - 0.15))

    g_len, g_dep = 200.0, 72.0
    gx0, gx1, gy0, gy1 = rect_bounds(px, py, g_len, g_dep)
    add_box_to_bm(bm_conc, (pl, pd, 0.08), (px, py, 0.04))
    for lvl in range(levels + 1):
        lz = lvl * fh
        add_box_to_bm(bm_conc, (g_len, g_dep, 0.38), (px, py, lz + 0.19))
        if lvl > 0:
            add_box_to_bm(bm_conc, (g_len, 0.35, 1.15), (px, gy0 + 0.175, lz + 0.75))
            add_box_to_bm(bm_conc, (g_len, 0.35, 1.15), (px, gy1 - 0.175, lz + 0.75))
            add_box_to_bm(bm_conc, (0.35, g_dep, 1.15), (gx0 + 0.175, py, lz + 0.75))
            add_box_to_bm(bm_conc, (0.35, g_dep, 1.15), (gx1 - 0.175, py, lz + 0.75))

    total_h = levels * fh
    for cx_col in range(int(gx0 + 10), int(gx1), 18):
        for cy_col in range(int(gy0 + 8), int(gy1), 18):
            add_box_to_bm(bm_conc, (0.65, 0.65, total_h), (float(cx_col), float(cy_col), 0.5 * total_h))
    for r_side in (-1.0, 1.0):
        rx = px + r_side * (0.5 * g_len + 10.5)
        add_cylinder_to_bm(bm_conc, 10.5, 10.5, total_h + 1.1, (rx, py, 0.5 * (total_h + 1.1)), segments=22)
        add_cylinder_to_bm(bm_metal, 10.8, 10.8, 0.35, (rx, py, total_h + 1.25), segments=22)

    z_top = total_h + 0.38
    for row_y in (gy0 + 14.0, py, gy1 - 14.0):
        for sx in range(int(gx0 + 16), int(gx1 - 12), 20):
            add_box_to_bm(bm_metal, (0.32, 0.32, 3.4), (float(sx), row_y, z_top + 1.7))
        add_box_to_bm(bm_solar, (g_len - 20.0, 11.5, 0.18), (px, row_y, z_top + 3.5), rot_xyz=(math.radians(9.0), 0.0, 0.0))

    # Realistic Multi-Tier Layered Canopy Trees along Landside Median Island & Parking Boulevard
    t_idx = 0
    for tx in range(-150, 151, 16):
        for ty in (y1 + 10.0, 104.0):
            if abs(tx) < 18 and ty > 150.0:
                continue
            add_cylinder_to_bm(bm_bark, 0.24, 0.15, 2.8, (float(tx), ty, 1.4), segments=8)
            bm_f = bm_fol_a if t_idx % 2 == 0 else bm_fol_b
            add_cylinder_to_bm(bm_f, 2.5, 1.9, 2.2, (float(tx), ty, 3.6), segments=10)
            add_cylinder_to_bm(bm_f, 2.0, 1.1, 2.2, (float(tx), ty, 5.4), segments=10)
            add_cylinder_to_bm(bm_f, 1.2, 0.25, 1.6, (float(tx), ty, 7.0), segments=10)
            t_idx += 1

    finalize_bm(bm_conc, "Parking_Garage_And_Skybridge_Concrete", mats["concrete_struct"], col, tile_m=UV_SCALES["concrete_slab_m"])
    finalize_bm(bm_metal, "Parking_Steel_And_SolarFrames", mats["alu_cladding"], col, tile_m=4.0)
    finalize_bm(bm_glass, "Skybridge_Curtain_Glass", mats["glass_terminal"], col, tile_m=4.0, recalc_normals=False)
    finalize_bm(bm_solar, "Parking_Roof_SolarCanopies", mats["solar_panel"], col, tile_m=4.0)
    finalize_bm(bm_fol_a, "Landside_Trees_Foliage_A", mats["foliage"], col, tile_m=2.0, smooth=True)
    finalize_bm(bm_fol_b, "Landside_Trees_Foliage_B", mats["foliage_dark"], col, tile_m=2.0, smooth=True)
    finalize_bm(bm_bark, "Landside_Trees_Trunks", mats["bark"], col, tile_m=1.0)


def _build_sleek_vehicles(mats, col) -> None:
    """Sleek multi-part passenger sedans/SUVs with tinted greenhouse glass, rubber tires & alloy rims."""
    ls = ZONES["landside"]
    vy = ls["viaduct_center"][1]
    vz = ls["viaduct_elevation_z"] + 0.06
    px, py = ls["parking_center"][0], ls["parking_center"][1]
    z_roof = ls["parking_levels"] * ls["parking_floor_height"] + 0.38

    car_bms = [bmesh.new() for _ in range(4)]
    car_mats = [mats["car_blue"], mats["car_silver"], mats["car_red"], mats["car_white"]]
    bm_glass = bmesh.new()
    bm_tires = bmesh.new()
    bm_rims = bmesh.new()

    def add_car(bm_body, cx: float, cy: float, cz: float, yaw: float) -> None:
        c, s = math.cos(yaw), math.sin(yaw)
        # Sleek lower chassis + hood + cabin roof cap
        add_box_to_bm(bm_body, (4.5, 1.84, 0.68), (cx, cy, cz + 0.62), rot_xyz=(0.0, 0.0, yaw))
        add_box_to_bm(bm_body, (1.85, 1.50, 0.14), (cx - 0.18 * c, cy - 0.18 * s, cz + 1.44), rot_xyz=(0.0, 0.0, yaw))
        # Tinted wraparound cabin greenhouse
        add_box_to_bm(bm_glass, (2.35, 1.56, 0.48), (cx - 0.15 * c, cy - 0.15 * s, cz + 1.18), rot_xyz=(0.0, 0.0, yaw))
        # 4 grounded wheels with alloy rims
        for lx in (-1.38, 1.38):
            for ly in (-0.88, 0.88):
                wx = cx + lx * c - ly * s
                wy = cy + lx * s + ly * c
                add_wheel_with_rim(bm_tires, bm_rims, (wx, wy, cz + 0.32), radius=0.32, width=0.22, yaw=yaw, segments=10)

    for idx, cx in enumerate(range(-130, 131, 24)):
        add_car(car_bms[idx % 4], float(cx), vy - 2.6, vz, 0.0)
        if idx % 2 == 0:
            add_car(car_bms[(idx + 2) % 4], float(cx + 9.0), vy + 2.4, vz, 0.0)

    c_idx = 0
    for row_y in (py - 22.0, py - 15.0, py + 15.0, py + 22.0):
        for cx in range(-84, 85, 7):
            if (cx + int(row_y)) % 3 == 0:
                continue
            add_car(car_bms[c_idx % 4], float(cx), row_y, z_roof, 0.5 * math.pi)
            c_idx += 1

    for i, (bm_c, mat_c) in enumerate(zip(car_bms, car_mats), start=1):
        finalize_bm(bm_c, f"Landside_Vehicles_Color{i}", mat_c, col, tile_m=2.0)
    finalize_bm(bm_glass, "Landside_Vehicles_TintedGlass", mats["glass_vehicle"], col, tile_m=2.0)
    finalize_bm(bm_tires, "Landside_Vehicles_Tires", mats["rubber_black"], col, tile_m=1.0, smooth=True)
    finalize_bm(bm_rims, "Landside_Vehicles_AlloyRims", mats["alu_cladding"], col, tile_m=1.0, smooth=True)


def build_section_08(mats):
    col = get_or_reset_collection(COLLECTION_NAME, reset=True)
    _build_viaduct_ramps_shelters_and_gantries(mats, col)
    _build_skybridges_parking_and_trees(mats, col)
    _build_sleek_vehicles(mats, col)
    print(f"[OK] {COLLECTION_NAME}: {len(col.objects)} objects")
    return col
