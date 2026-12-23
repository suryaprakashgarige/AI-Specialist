"""
mod03_apron_stands.py - Section 03 (v2.0): Concrete Apron Slabs, Weathered Stand Markings,
Oil/Fuel Stand Stain Decals, In-Pavement Fueling Hydrant Pits, VDGS Docking Displays & Apron Floodmasts.
(All vehicles/GSE are now built at high-LOD in dedicated mod09_gse_props.py.)
"""
from __future__ import annotations

import math

import bmesh

from blender_core import (
    add_box_to_bm,
    add_cylinder_to_bm,
    create_decal_quad,
    finalize_bm,
    get_or_reset_collection,
)
from params import UV_SCALES, Z_LAYERS, ZONES, rect_bounds

COLLECTION_NAME = "03_Apron_Stands"


def _build_apron_slabs(mats, col) -> None:
    ap = ZONES["apron"]
    hap = ZONES["hangar_apron"]
    z_top = Z_LAYERS["apron_top"]
    h = 0.08
    bm = bmesh.new()
    add_box_to_bm(bm, (ap["length_x"], ap["depth_y"], h), (ap["center"][0], ap["center"][1], z_top - 0.5 * h))
    add_box_to_bm(bm, (hap["length_x"], hap["depth_y"], h), (hap["center"][0], hap["center"][1], z_top - 0.5 * h))
    finalize_bm(bm, "Apron_Concrete_Slabs", mats["concrete_apron"], col, tile_m=UV_SCALES["concrete_slab_m"])


def _build_stands_hydrants_and_vdgs(mats, col) -> None:
    ap = ZONES["apron"]
    ap_x0, ap_x1, ap_y0, ap_y1 = rect_bounds(ap["center"][0], ap["center"][1], ap["length_x"], ap["depth_y"])
    z_m = Z_LAYERS["apron_top"] + Z_LAYERS["marking_offset"]
    mt = 0.008

    bm_y = bmesh.new()
    bm_r = bmesh.new()
    bm_w = bmesh.new()
    bm_steel = bmesh.new()
    bm_vdgs_led = bmesh.new()

    y_lane = -64.0
    add_box_to_bm(bm_y, (ap["length_x"] - 20.0, 0.35, mt), (ap["center"][0], y_lane, z_m))

    ry = ap["gse_road_y"]
    rw = ap["gse_road_width"]
    for side in (-1.0, 1.0):
        add_box_to_bm(bm_w, (ap["length_x"] - 12.0, 0.28, mt), (ap["center"][0], ry + side * 0.5 * rw, z_m))
    x = ap_x0 + 10.0
    while x < ap_x1 - 10.0:
        add_box_to_bm(bm_w, (4.0, 0.16, mt), (x + 2.0, ry, z_m))
        x += 10.0

    bw = ap["stand_box_width"]
    bd = ap["stand_box_depth"]
    y_nose = ap["stand_nose_wheel_y"]
    y_tip = ap["stand_nose_tip_y"]

    for idx, gx in enumerate(ap["stand_x_positions"], start=1):
        lead_len = y_nose - y_lane
        add_box_to_bm(bm_y, (0.35, lead_len, mt), (gx, 0.5 * (y_lane + y_nose), z_m))
        add_box_to_bm(bm_y, (4.2, 0.45, mt), (gx, y_nose, z_m))
        add_box_to_bm(bm_y, (2.6, 0.30, mt), (gx, y_nose - 2.2, z_m))

        y_box_n = y_tip + 3.0
        y_box_s = y_box_n - bd
        add_box_to_bm(bm_r, (bw, 0.32, mt), (gx, y_box_n, z_m))
        add_box_to_bm(bm_r, (bw, 0.32, mt), (gx, y_box_s, z_m))
        add_box_to_bm(bm_r, (0.32, bd, mt), (gx - 0.5 * bw, 0.5 * (y_box_n + y_box_s), z_m))
        add_box_to_bm(bm_r, (0.32, bd, mt), (gx + 0.5 * bw, 0.5 * (y_box_n + y_box_s), z_m))

        # Subtle oil/hydrocarbon & tire turn-in stain decal centered on stand
        create_decal_quad(f"Apron_Stand_OilStain_{idx:02d}", (gx, y_nose - 14.0, z_m + 0.002), (24.0, 30.0), mats["oil_stain"], col)

        # Crisp packed 1024x1024 Gate Stencil
        create_decal_quad(f"Apron_Gate_Stencil_{idx:02d}", (gx + 8.5, y_tip + 0.5, z_m + 0.004), (5.5, 5.5), mats[f"decal_gate_{idx}"], col)

        # Twin In-Pavement Jet-A1 Fueling Hydrant Pits (recessed cast-iron lids + yellow safety rings)
        for hx_off in (5.2, 7.6):
            hy_pit = y_nose - 14.5
            add_cylinder_to_bm(bm_y, 0.62, 0.62, 0.012, (gx + hx_off, hy_pit, z_m), segments=14)
            add_cylinder_to_bm(bm_steel, 0.44, 0.44, 0.020, (gx + hx_off, hy_pit, z_m + 0.006), segments=14)

        # VDGS (Visual Docking Guidance System) Pole/Board mounted facing incoming pilot
        vy_vdgs = 19.2
        add_cylinder_to_bm(bm_steel, 0.14, 0.12, 6.2, (gx, vy_vdgs, Z_LAYERS["apron_top"] + 3.1), segments=10)
        add_box_to_bm(bm_steel, (1.45, 0.35, 1.85), (gx, vy_vdgs - 0.15, 6.4))
        add_box_to_bm(bm_vdgs_led, (1.15, 0.06, 1.40), (gx, vy_vdgs - 0.34, 6.4))

    finalize_bm(bm_y, "Apron_Markings_Yellow", mats["paint_yellow"], col, tile_m=6.0)
    finalize_bm(bm_r, "Apron_Safety_Boxes_Red", mats["paint_red"], col, tile_m=4.0)
    finalize_bm(bm_w, "Apron_GSERoad_Markings_White", mats["paint_white"], col, tile_m=6.0)
    finalize_bm(bm_steel, "Apron_Hydrants_And_VDGS_Housings", mats["steel_dark"], col, tile_m=2.0)
    finalize_bm(bm_vdgs_led, "Apron_VDGS_LED_Displays", mats["emit_amber"], col, tile_m=1.0)


def _build_high_mast_floodlights(mats, col) -> None:
    z0 = Z_LAYERS["apron_top"]
    xs = [-196.0, -96.0, -32.0, 32.0, 96.0, 196.0, -378.0, -290.0]
    y_mast = 18.8
    h_mast = 22.0

    bm_base = bmesh.new()
    bm_pole = bmesh.new()
    bm_emit = bmesh.new()
    bm_obs = bmesh.new()

    for mx in xs:
        add_cylinder_to_bm(bm_base, 0.90, 0.76, 1.15, (mx, y_mast, z0 + 0.575), segments=12)
        add_cylinder_to_bm(bm_pole, 0.38, 0.17, h_mast, (mx, y_mast, z0 + 1.15 + 0.5 * h_mast), segments=12)
        z_head = z0 + 1.15 + h_mast
        # Double-tier maintenance cage & angled LED head array
        add_box_to_bm(bm_pole, (5.2, 1.35, 0.24), (mx, y_mast - 0.35, z_head))
        add_box_to_bm(bm_pole, (5.2, 0.10, 1.05), (mx, y_mast - 0.98, z_head + 0.52))
        add_box_to_bm(bm_pole, (5.2, 0.10, 1.05), (mx, y_mast + 0.28, z_head + 0.52))
        for tier_z in (0.35, 0.82):
            for k in range(-2, 3):
                fx = mx + k * 1.05
                add_box_to_bm(bm_pole, (0.76, 0.38, 0.38), (fx, y_mast - 0.62, z_head + tier_z), rot_xyz=(math.radians(34.0), 0.0, 0.0))
                add_box_to_bm(bm_emit, (0.64, 0.08, 0.28), (fx, y_mast - 0.80, z_head + tier_z - 0.08), rot_xyz=(math.radians(34.0), 0.0, 0.0))
        add_cylinder_to_bm(bm_obs, 0.14, 0.10, 0.26, (mx, y_mast, z_head + 1.25), segments=8)

    finalize_bm(bm_base, "Apron_FloodMast_Bases", mats["concrete_struct"], col, tile_m=2.0)
    finalize_bm(bm_pole, "Apron_FloodMast_Poles", mats["steel_galv"], col, tile_m=2.0, smooth=True)
    finalize_bm(bm_emit, "Apron_FloodMast_LEDs", mats["emit_white"], col, tile_m=1.0)
    finalize_bm(bm_obs, "Apron_FloodMast_Beacons", mats["emit_red"], col, tile_m=1.0)


def build_section_03(mats):
    col = get_or_reset_collection(COLLECTION_NAME, reset=True)
    _build_apron_slabs(mats, col)
    _build_stands_hydrants_and_vdgs(mats, col)
    _build_high_mast_floodlights(mats, col)
    print(f"[OK] {COLLECTION_NAME}: {len(col.objects)} objects")
    return col
