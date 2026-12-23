"""
mod03_apron_stands.py - Section 03: Main & Hangar Concrete Aprons, 5 Code-4C Aircraft Stands,
Airside GSE Service Road, Apron Floodlight High-Masts, GPU Carts, Baggage Tractors & Dollies.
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
    # Non-overlapping flush concrete slabs (Main Apron + Hangar/Cargo Apron)
    add_box_to_bm(bm, (ap["length_x"], ap["depth_y"], h), (ap["center"][0], ap["center"][1], z_top - 0.5 * h))
    add_box_to_bm(bm, (hap["length_x"], hap["depth_y"], h), (hap["center"][0], hap["center"][1], z_top - 0.5 * h))
    finalize_bm(bm, "Apron_Concrete_Slabs", mats["concrete_apron"], col, tile_m=UV_SCALES["concrete_slab_m"])


def _build_stand_markings(mats, col) -> None:
    ap = ZONES["apron"]
    ap_x0, ap_x1, ap_y0, ap_y1 = rect_bounds(ap["center"][0], ap["center"][1], ap["length_x"], ap["depth_y"])
    z_m = Z_LAYERS["apron_top"] + Z_LAYERS["marking_offset"]
    mt = 0.008

    bm_y = bmesh.new()
    bm_r = bmesh.new()
    bm_w = bmesh.new()

    # Apron taxilane centerline behind parked tails (Y = -64.0)
    y_lane = -64.0
    add_box_to_bm(bm_y, (ap["length_x"] - 20.0, 0.35, mt), (ap["center"][0], y_lane, z_m))

    # Airside GSE service road markings along terminal frontage (Y = gse_road_y)
    ry = ap["gse_road_y"]
    rw = ap["gse_road_width"]
    for side in (-1.0, 1.0):
        add_box_to_bm(bm_w, (ap["length_x"] - 12.0, 0.28, mt), (ap["center"][0], ry + side * 0.5 * rw, z_m))
    x = ap_x0 + 10.0
    while x < ap_x1 - 10.0:
        add_box_to_bm(bm_w, (4.0, 0.16, mt), (x + 2.0, ry, z_m))
        x += 10.0

    # 5 Code 4C Aircraft Stands (lead-in line, nose wheel stop bar, red safety envelope, gate stencil)
    bw = ap["stand_box_width"]
    bd = ap["stand_box_depth"]
    y_nose = ap["stand_nose_wheel_y"]
    y_tip = ap["stand_nose_tip_y"]

    for idx, gx in enumerate(ap["stand_x_positions"], start=1):
        # Lead-in yellow centerline from taxilane (-64) up to nose stop bar (-11)
        lead_len = y_nose - y_lane
        add_box_to_bm(bm_y, (0.35, lead_len, mt), (gx, 0.5 * (y_lane + y_nose), z_m))
        # Nose wheel stop bar (A320 / B737 cross-bar)
        add_box_to_bm(bm_y, (4.2, 0.45, mt), (gx, y_nose, z_m))
        add_box_to_bm(bm_y, (2.6, 0.30, mt), (gx, y_nose - 2.2, z_m))

        # Red Equipment Restraint Area (ERA) safety polygon around parked aircraft
        y_box_n = y_tip + 3.0
        y_box_s = y_box_n - bd
        add_box_to_bm(bm_r, (bw, 0.32, mt), (gx, y_box_n, z_m))
        add_box_to_bm(bm_r, (bw, 0.32, mt), (gx, y_box_s, z_m))
        add_box_to_bm(bm_r, (0.32, bd, mt), (gx - 0.5 * bw, 0.5 * (y_box_n + y_box_s), z_m))
        add_box_to_bm(bm_r, (0.32, bd, mt), (gx + 0.5 * bw, 0.5 * (y_box_n + y_box_s), z_m))

        # Crisp packed 1024x1024 Gate Number Stencil painted on apron
        create_decal_quad(
            f"Apron_Gate_Stencil_{idx:02d}",
            (gx + 8.5, y_tip + 0.5, z_m + 0.004),
            (5.5, 5.5),
            mats[f"decal_gate_{idx}"],
            col,
        )

    finalize_bm(bm_y, "Apron_Markings_Yellow", mats["paint_yellow"], col, tile_m=4.0)
    finalize_bm(bm_r, "Apron_Safety_Boxes_Red", mats["paint_red"], col, tile_m=4.0)
    finalize_bm(bm_w, "Apron_GSERoad_Markings_White", mats["paint_white"], col, tile_m=4.0)


def _build_high_mast_floodlights(mats, col) -> None:
    """22m galvanized tapered apron floodlight masts with cross-arms, LED arrays, and concrete bases."""
    z0 = Z_LAYERS["apron_top"]
    xs = [-196.0, -96.0, -32.0, 32.0, 96.0, 196.0, -378.0, -290.0]
    y_mast = 18.8
    h_mast = 22.0

    bm_base = bmesh.new()
    bm_pole = bmesh.new()
    bm_emit = bmesh.new()
    bm_obs = bmesh.new()

    for mx in xs:
        add_cylinder_to_bm(bm_base, 0.85, 0.72, 1.1, (mx, y_mast, z0 + 0.55), segments=10)
        add_cylinder_to_bm(bm_pole, 0.36, 0.16, h_mast, (mx, y_mast, z0 + 1.1 + 0.5 * h_mast), segments=12)
        z_head = z0 + 1.1 + h_mast
        # Headframe crossbars & maintenance basket
        add_box_to_bm(bm_pole, (4.8, 1.2, 0.22), (mx, y_mast - 0.3, z_head))
        add_box_to_bm(bm_pole, (4.8, 0.12, 1.0), (mx, y_mast - 0.85, z_head + 0.5))
        # 6 tilted LED floodlight pods aiming south toward aircraft stands
        for k in range(-2, 3):
            fx = mx + k * 0.95
            add_box_to_bm(bm_pole, (0.68, 0.36, 0.42), (fx, y_mast - 0.55, z_head + 0.35), rot_xyz=(math.radians(32.0), 0.0, 0.0))
            add_box_to_bm(bm_emit, (0.58, 0.08, 0.32), (fx, y_mast - 0.72, z_head + 0.28), rot_xyz=(math.radians(32.0), 0.0, 0.0))
        # Red aviation obstruction light on top of mast
        add_cylinder_to_bm(bm_obs, 0.14, 0.10, 0.25, (mx, y_mast, z_head + 1.15), segments=8)

    finalize_bm(bm_base, "Apron_FloodMast_Bases", mats["concrete_struct"], col, tile_m=2.0)
    finalize_bm(bm_pole, "Apron_FloodMast_Poles", mats["steel_galv"], col, tile_m=2.0, smooth=True)
    finalize_bm(bm_emit, "Apron_FloodMast_LEDs", mats["emit_white"], col, tile_m=1.0)
    finalize_bm(bm_obs, "Apron_FloodMast_Beacons", mats["emit_red"], col, tile_m=1.0)


def _build_gse_equipment(mats, col) -> None:
    """Ground Power Units (GPUs), baggage tractors + twin dollies, and belt loaders parked cleanly in GSE staging zones."""
    ap = ZONES["apron"]
    z0 = Z_LAYERS["apron_top"]

    bm_yellow = bmesh.new()
    bm_metal = bmesh.new()
    bm_rubber = bmesh.new()

    for idx, gx in enumerate(ap["stand_x_positions"]):
        # GPU generator cart on starboard side of each stand
        ux, uy = gx + 16.5, -9.0
        add_box_to_bm(bm_yellow, (2.6, 1.35, 1.15), (ux, uy, z0 + 0.35 + 0.575))
        add_box_to_bm(bm_metal, (0.9, 0.14, 0.12), (ux - 1.6, uy, z0 + 0.45))  # towbar
        for wx in (-0.85, 0.85):
            for wy in (-0.68, 0.68):
                add_cylinder_to_bm(bm_rubber, 0.28, 0.28, 0.22, (ux + wx, uy + wy, z0 + 0.28), segments=10, rot_xyz=(0.5 * math.pi, 0.0, 0.0))

        # Baggage tug + 2 covered luggage dollies staged along service zone on odd/even stands
        tx, ty = gx + 24.0, 6.5 if idx % 2 == 0 else -18.5
        # Tug chassis & cab
        add_box_to_bm(bm_yellow, (3.1, 1.6, 0.85), (tx, ty, z0 + 0.35 + 0.425))
        add_box_to_bm(bm_metal, (1.4, 1.45, 0.95), (tx - 0.3, ty, z0 + 1.2 + 0.475))
        for wx in (-1.0, 1.0):
            for wy in (-0.82, 0.82):
                add_cylinder_to_bm(bm_rubber, 0.34, 0.34, 0.26, (tx + wx, ty + wy, z0 + 0.34), segments=10, rot_xyz=(0.5 * math.pi, 0.0, 0.0))
        # Two luggage dollies trailing behind tug
        for d in (1, 2):
            dx = tx + d * 3.8
            add_box_to_bm(bm_metal, (2.9, 1.5, 0.18), (dx, ty, z0 + 0.42))
            add_box_to_bm(bm_metal, (2.7, 1.4, 1.35), (dx, ty, z0 + 0.51 + 0.675))
            for wx in (-0.95, 0.95):
                for wy in (-0.72, 0.72):
                    add_cylinder_to_bm(bm_rubber, 0.24, 0.24, 0.18, (dx + wx, ty + wy, z0 + 0.24), segments=8, rot_xyz=(0.5 * math.pi, 0.0, 0.0))

    finalize_bm(bm_yellow, "GSE_Vehicles_Yellow", mats["gse_yellow"], col, tile_m=2.0)
    finalize_bm(bm_metal, "GSE_Dollies_Steel", mats["alu_cladding"], col, tile_m=2.0)
    finalize_bm(bm_rubber, "GSE_Tires_Rubber", mats["rubber_black"], col, tile_m=1.0, smooth=True)


def build_section_03(mats):
    col = get_or_reset_collection(COLLECTION_NAME, reset=True)
    _build_apron_slabs(mats, col)
    _build_stand_markings(mats, col)
    _build_high_mast_floodlights(mats, col)
    _build_gse_equipment(mats, col)
    print(f"[OK] {COLLECTION_NAME}: {len(col.objects)} objects")
    return col
