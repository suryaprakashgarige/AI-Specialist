"""
mod07_hangar_cargo.py - Section 07 (v2.0): Maintenance Hangar & Air Cargo Terminal.
- Multi-leaf sliding hangar doors on steel floor tracks (partially open revealing interior
  steel roof trusses, diagonal bracing, yellow bridge crane, and workbay lighting).
- Corrugated cladding, side clerestory glass, and workshop annex.
- Air cargo hub with cantilevered canopy, roll-up shutters, hydraulic dock levelers,
  yellow safety bollards, pallet storage racks, and aluminum LD3 ULD containers.
"""
from __future__ import annotations

import math

import bmesh

from blender_core import (
    add_box_to_bm,
    add_cylinder_to_bm,
    add_quad_to_bm,
    add_tube_between,
    finalize_bm,
    get_or_reset_collection,
)
from params import UV_SCALES, Z_LAYERS, ZONES, rect_bounds

COLLECTION_NAME = "07_Hangar_Cargo"


def _build_maintenance_hangar(mats, col) -> None:
    hc = ZONES["hangar_cargo"]
    hx, hy = hc["hangar_center"][0], hc["hangar_center"][1]
    sx, sy, sz = hc["hangar_size"]
    x0, x1, y0, y1 = rect_bounds(hx, hy, sx, sy)
    dw, dh = hc["hangar_door_width"], hc["hangar_door_height"]
    open_frac = hc["hangar_door_open_fraction"]

    bm_shell = bmesh.new()
    bm_door = bmesh.new()
    bm_steel = bmesh.new()
    bm_crane = bmesh.new()
    bm_glass = bmesh.new()
    bm_floor = bmesh.new()
    bm_glow = bmesh.new()

    wall_t = 0.85
    eave_z = sz - 3.6
    add_box_to_bm(bm_floor, (sx, sy, 0.14), (hx, hy, 0.07))
    add_box_to_bm(bm_shell, (sx, wall_t, eave_z), (hx, y1 - 0.5 * wall_t, 0.5 * eave_z))
    add_box_to_bm(bm_shell, (wall_t, sy, eave_z), (x0 + 0.5 * wall_t, hy, 0.5 * eave_z))
    add_box_to_bm(bm_shell, (wall_t, sy, eave_z), (x1 - 0.5 * wall_t, hy, 0.5 * eave_z))

    pier_w = 0.5 * (sx - dw)
    add_box_to_bm(bm_shell, (pier_w, wall_t, eave_z), (x0 + 0.5 * pier_w, y0 + 0.5 * wall_t, 0.5 * eave_z))
    add_box_to_bm(bm_shell, (pier_w, wall_t, eave_z), (x1 - 0.5 * pier_w, y0 + 0.5 * wall_t, 0.5 * eave_z))
    add_box_to_bm(bm_shell, (dw, 1.4, eave_z - dh), (hx, y0 + 0.7, dh + 0.5 * (eave_z - dh)))

    # Vaulted arched corrugated roof
    n_arc = 14
    for i in range(n_arc):
        u0, u1 = i / n_arc, (i + 1) / n_arc
        xa, xb = x0 - 1.2 + (sx + 2.4) * u0, x0 - 1.2 + (sx + 2.4) * u1
        za, zb = eave_z + 3.6 * math.sin(math.pi * u0), eave_z + 3.6 * math.sin(math.pi * u1)
        seg_w = math.hypot(xb - xa, zb - za) + 0.15
        ang_y = -math.atan2(zb - za, xb - xa)
        add_box_to_bm(bm_shell, (seg_w, sy + 2.4, 0.55), (0.5 * (xa + xb), hy, 0.5 * (za + zb)), rot_xyz=(0.0, ang_y, 0.0))

    # Open-web interior steel roof trusses + diagonal web struts + overhead bridge crane
    for ty in (y0 + 8.0, y0 + 18.0, y0 + 28.0, y0 + 38.0, y0 + 46.0):
        add_box_to_bm(bm_steel, (sx - 2.0, 0.35, 0.32), (hx, ty, eave_z - 0.25))
        add_box_to_bm(bm_steel, (sx - 2.0, 0.35, 0.32), (hx, ty, eave_z - 1.65))
        for kx in range(-32, 32, 8):
            add_tube_between(bm_steel, (hx + kx, ty, eave_z - 1.65), (hx + kx + 4.0, ty, eave_z - 0.25), 0.10, 6)
            add_tube_between(bm_steel, (hx + kx + 4.0, ty, eave_z - 0.25), (hx + kx + 8.0, ty, eave_z - 1.65), 0.10, 6)
    add_box_to_bm(bm_crane, (sx - 4.0, 1.15, 0.95), (hx, y0 + 16.0, dh - 1.1))
    add_box_to_bm(bm_crane, (2.6, 1.9, 0.90), (hx + 5.0, y0 + 16.0, dh - 1.85))
    for lx in (hx - 20.0, hx, hx + 20.0):
        add_box_to_bm(bm_glow, (1.2, sy - 10.0, 0.18), (lx, hy, eave_z - 1.85))

    # Multi-leaf sliding hangar doors + recessed floor steel rail tracks + yellow entrance safety bollards
    n_leaves_side = 3
    leaf_w = (0.5 * dw) / n_leaves_side
    add_box_to_bm(bm_steel, (sx - 3.0, 1.4, 0.06), (hx, y0 + 0.35, 0.08))
    for bx in (hx - 0.5 * dw - 0.6, hx + 0.5 * dw + 0.6):
        add_cylinder_to_bm(bm_crane, 0.18, 0.18, 1.25, (bx, y0 - 0.6, 0.68), segments=10)
    for side in (-1.0, 1.0):
        for k in range(n_leaves_side):
            closed_cx = hx + side * ((k + 0.5) * leaf_w)
            shift = side * open_frac * (0.5 * dw) * (1.0 - 0.18 * k)
            dx = max(x0 + 0.5 * leaf_w + 1.0, min(x1 - 0.5 * leaf_w - 1.0, closed_cx + shift))
            dy = y0 + 0.35 + k * 0.28
            add_box_to_bm(bm_door, (leaf_w - 0.12, 0.26, dh - 0.15), (dx, dy, 0.5 * dh))
            # Door bottom guide frame
            add_box_to_bm(bm_steel, (leaf_w - 0.10, 0.32, 0.45), (dx, dy, 0.25))

    for side_x in (x0 - 0.05, x1 + 0.05):
        add_quad_to_bm(bm_glass, (side_x, y0 + 6.0, eave_z - 3.2), (side_x, y1 - 6.0, eave_z - 3.2),
                       (side_x, y1 - 6.0, eave_z - 1.0), (side_x, y0 + 6.0, eave_z - 1.0))

    finalize_bm(bm_shell, "Hangar_Corrugated_Shell", mats["hangar_corrugated"], col, tile_m=UV_SCALES["metal_panel_m"])
    finalize_bm(bm_door, "Hangar_Sliding_Doors", mats["hangar_door_blue"], col, tile_m=UV_SCALES["metal_panel_m"])
    finalize_bm(bm_steel, "Hangar_Interior_Trusses_Tracks", mats["steel_dark"], col, tile_m=4.0)
    finalize_bm(bm_crane, "Hangar_Bridge_Crane_Bollards", mats["gse_yellow"], col, tile_m=2.0)
    finalize_bm(bm_glass, "Hangar_Clerestory_Glass", mats["glass_terminal"], col, tile_m=4.0, recalc_normals=False)
    finalize_bm(bm_floor, "Hangar_Interior_Floor", mats["concrete_apron"], col, tile_m=UV_SCALES["concrete_slab_m"])
    finalize_bm(bm_glow, "Hangar_Bay_Lights", mats["interior_warm"], col, tile_m=4.0)


def _build_cargo_terminal(mats, col) -> None:
    hc = ZONES["hangar_cargo"]
    cx, cy = hc["cargo_center"][0], hc["cargo_center"][1]
    sx, sy, sz = hc["cargo_size"]
    x0, x1, y0, y1 = rect_bounds(cx, cy, sx, sy)
    z_apron = Z_LAYERS["apron_top"]

    bm_body = bmesh.new()
    bm_trim = bmesh.new()
    bm_shutter = bmesh.new()
    bm_uld = bmesh.new()
    bm_bollard = bmesh.new()
    bm_rubber = bmesh.new()

    add_box_to_bm(bm_body, (sx, sy, sz), (cx, cy, 0.5 * sz))
    add_box_to_bm(bm_trim, (sx + 1.2, sy + 1.2, 0.60), (cx, cy, sz + 0.30))

    # Cantilevered Airside Weather Canopy + Columns
    add_box_to_bm(bm_trim, (sx, 6.8, 0.38), (cx, y0 - 3.4, 6.2))
    for px in range(int(x0 + 4), int(x1), 12):
        add_box_to_bm(bm_trim, (0.35, 0.35, 6.2), (float(px), y0 - 6.0, 3.1))

    # 6 Airside & Landside Roll-Up Corrugated Shutters + Hydraulic Dock Levelers + Yellow Safety Bollards + Bumpers
    for k in range(6):
        dx = x0 + 6.0 + k * 9.5
        # Airside roll-up bay + yellow safety bollards
        add_box_to_bm(bm_shutter, (4.2, 0.22, 4.5), (dx, y0 - 0.12, 2.25))
        for bside in (-2.4, 2.4):
            add_cylinder_to_bm(bm_bollard, 0.13, 0.13, 1.15, (dx + bside, y0 - 0.65, z_apron + 0.575), segments=8)
        # Landside raised dock apron + hydraulic steel dock leveler plate + roll-up shutter + rubber bumpers
        add_box_to_bm(bm_trim, (4.4, 1.8, 1.15), (dx, y1 + 0.90, 0.575))  # dock platform
        add_box_to_bm(bm_shutter, (3.6, 0.22, 3.8), (dx, y1 + 0.12, 1.20 + 1.9))
        for bside in (-1.9, 1.9):
            add_box_to_bm(bm_rubber, (0.28, 0.35, 0.78), (dx + bside, y1 + 1.85, 0.95))

    # Airside Steel Pallet Racks + Stacked Aluminum LD3 ULD Containers
    for row in range(2):
        for col_i in range(6):
            ux = x0 + 8.0 + col_i * 7.5
            uy = y0 - 9.2 - row * 4.0
            # Steel roller rack base
            add_box_to_bm(bm_trim, (2.3, 1.8, 0.32), (ux, uy, z_apron + 0.16))
            # Chamfered-style LD3 aluminum container
            add_box_to_bm(bm_uld, (2.0, 1.55, 1.60), (ux, uy, z_apron + 0.32 + 0.80))

    finalize_bm(bm_body, "Cargo_Warehouse_Corrugated", mats["hangar_corrugated"], col, tile_m=UV_SCALES["metal_panel_m"])
    finalize_bm(bm_trim, "Cargo_Canopy_Docks_Racks", mats["steel_dark"], col, tile_m=4.0)
    finalize_bm(bm_shutter, "Cargo_RollUp_Shutters", mats["alu_cladding"], col, tile_m=2.0)
    finalize_bm(bm_uld, "Cargo_ULD_Containers", mats["steel_galv"], col, tile_m=2.0)
    finalize_bm(bm_bollard, "Cargo_Safety_Bollards", mats["gse_yellow"], col, tile_m=1.0, smooth=True)
    finalize_bm(bm_rubber, "Cargo_Dock_Bumpers", mats["rubber_black"], col, tile_m=1.0)


def build_section_07(mats):
    col = get_or_reset_collection(COLLECTION_NAME, reset=True)
    _build_maintenance_hangar(mats, col)
    _build_cargo_terminal(mats, col)
    print(f"[OK] {COLLECTION_NAME}: {len(col.objects)} objects")
    return col
