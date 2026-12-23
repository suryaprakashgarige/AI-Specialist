"""
mod07_hangar_cargo.py - Section 07: Maintenance Hangar & Air Cargo Terminal.
- Flush against Hangar Apron at Y = +20.0 m (zero grass gap).
- Arched corrugated hangar roof, partially open multi-leaf sliding hangar doors showing lit interior
  truss bay + yellow overhead bridge crane, translucent clerestory strip, and side workshop annex.
- Cargo terminal with cantilevered airside ULD roller canopy, aluminum LD3 containers, and landside dock bays.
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
from params import UV_SCALES, Z_LAYERS, ZONES, rect_bounds

COLLECTION_NAME = "07_Hangar_Cargo"


def _build_maintenance_hangar(mats, col) -> None:
    hc = ZONES["hangar_cargo"]
    hx, hy = hc["hangar_center"][0], hc["hangar_center"][1]
    sx, sy, sz = hc["hangar_size"]
    x0, x1, y0, y1 = rect_bounds(hx, hy, sx, sy)
    dw = hc["hangar_door_width"]
    dh = hc["hangar_door_height"]
    open_frac = hc["hangar_door_open_fraction"]

    bm_shell = bmesh.new()
    bm_door = bmesh.new()
    bm_steel = bmesh.new()
    bm_crane = bmesh.new()
    bm_glass = bmesh.new()
    bm_floor = bmesh.new()
    bm_glow = bmesh.new()

    wall_t = 0.8
    eave_z = sz - 3.6
    # Concrete interior hangar floor flush with apron
    add_box_to_bm(bm_floor, (sx, sy, 0.14), (hx, hy, 0.07))
    # Rear (north) wall + West & East side walls
    add_box_to_bm(bm_shell, (sx, wall_t, eave_z), (hx, y1 - 0.5 * wall_t, 0.5 * eave_z))
    add_box_to_bm(bm_shell, (wall_t, sy, eave_z), (x0 + 0.5 * wall_t, hy, 0.5 * eave_z))
    add_box_to_bm(bm_shell, (wall_t, sy, eave_z), (x1 - 0.5 * wall_t, hy, 0.5 * eave_z))

    # Front (south, Y=y0) side piers framing the 54m hangar door opening + top box-girder lintel
    pier_w = 0.5 * (sx - dw)
    add_box_to_bm(bm_shell, (pier_w, wall_t, eave_z), (x0 + 0.5 * pier_w, y0 + 0.5 * wall_t, 0.5 * eave_z))
    add_box_to_bm(bm_shell, (pier_w, wall_t, eave_z), (x1 - 0.5 * pier_w, y0 + 0.5 * wall_t, 0.5 * eave_z))
    add_box_to_bm(bm_shell, (dw, 1.4, eave_z - dh), (hx, y0 + 0.7, dh + 0.5 * (eave_z - dh)))

    # Arched vaulted roof shell across X (spanning x0..x1 along y0..y1)
    n_arc = 14
    for i in range(n_arc):
        u0 = i / n_arc
        u1 = (i + 1) / n_arc
        xa = x0 - 1.2 + (sx + 2.4) * u0
        xb = x0 - 1.2 + (sx + 2.4) * u1
        za = eave_z + 3.6 * math.sin(math.pi * u0)
        zb = eave_z + 3.6 * math.sin(math.pi * u1)
        xm = 0.5 * (xa + xb)
        zm = 0.5 * (za + zb)
        seg_w = math.hypot(xb - xa, zb - za) + 0.15
        ang_y = -math.atan2(zb - za, xb - xa)
        add_box_to_bm(bm_shell, (seg_w, sy + 2.4, 0.55), (xm, hy, zm), rot_xyz=(0.0, ang_y, 0.0))

    # Interior structural steel roof trusses + yellow overhead bridge crane visible inside open bay
    for ty in (y0 + 10.0, y0 + 22.0, y0 + 34.0, y0 + 44.0):
        add_box_to_bm(bm_steel, (sx - 2.0, 0.55, 0.75), (hx, ty, eave_z - 0.4))
    add_box_to_bm(bm_crane, (sx - 4.0, 1.1, 0.95), (hx, y0 + 18.0, dh - 1.1))
    add_box_to_bm(bm_crane, (2.4, 1.8, 0.85), (hx + 6.0, y0 + 18.0, dh - 1.8))
    # High-bay warm interior lighting strips
    for lx in (hx - 18.0, hx, hx + 18.0):
        add_box_to_bm(bm_glow, (1.2, sy - 10.0, 0.18), (lx, hy, eave_z - 1.0))

    # Multi-leaf sliding corrugated hangar doors (partially open -> realistic active MRO hangar!)
    n_leaves_side = 3
    leaf_w = (0.5 * dw) / n_leaves_side
    # Floor steel rail track flush at apron edge
    add_box_to_bm(bm_steel, (sx - 4.0, 1.2, 0.06), (hx, y0 + 0.3, 0.08))
    for side in (-1.0, 1.0):
        for k in range(n_leaves_side):
            # Slide outer leaves partly toward piers to open the center bay
            closed_cx = hx + side * ((k + 0.5) * leaf_w)
            shift = side * open_frac * (0.5 * dw) * (1.0 - 0.18 * k)
            dx = max(x0 + 0.5 * leaf_w + 1.0, min(x1 - 0.5 * leaf_w - 1.0, closed_cx + shift))
            dy = y0 + 0.35 + k * 0.28
            add_box_to_bm(bm_door, (leaf_w - 0.12, 0.24, dh - 0.15), (dx, dy, 0.5 * dh))

    # Side clerestory translucent glazing band on East & West facades
    for side_x in (x0 - 0.05, x1 + 0.05):
        add_quad_to_bm(bm_glass, (side_x, y0 + 6.0, eave_z - 3.2), (side_x, y1 - 6.0, eave_z - 3.2),
                       (side_x, y1 - 6.0, eave_z - 1.0), (side_x, y0 + 6.0, eave_z - 1.0))

    finalize_bm(bm_shell, "Hangar_Corrugated_Shell", mats["hangar_corrugated"], col, tile_m=UV_SCALES["metal_panel_m"])
    finalize_bm(bm_door, "Hangar_Sliding_Doors", mats["hangar_door_blue"], col, tile_m=UV_SCALES["metal_panel_m"])
    finalize_bm(bm_steel, "Hangar_Interior_Trusses", mats["steel_dark"], col, tile_m=4.0)
    finalize_bm(bm_crane, "Hangar_Bridge_Crane", mats["gse_yellow"], col, tile_m=2.0)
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
    bm_uld = bmesh.new()
    bm_rubber = bmesh.new()

    # Main insulated steel cargo warehouse + raised loading dock plinth
    add_box_to_bm(bm_body, (sx, sy, sz), (cx, cy, 0.5 * sz))
    add_box_to_bm(bm_trim, (sx + 1.2, sy + 1.2, 0.55), (cx, cy, sz + 0.275))

    # Airside cantilevered weather canopy (south side over ULD staging)
    add_box_to_bm(bm_trim, (sx, 6.5, 0.35), (cx, y0 - 3.25, 6.2))
    for px in range(int(x0 + 4), int(x1), 12):
        add_box_to_bm(bm_trim, (0.35, 0.35, 6.2), (float(px), y0 - 5.8, 3.1))

    # 8 airside & landside roll-up dock doors + rubber dock bumpers
    for k in range(6):
        dx = x0 + 6.0 + k * 9.5
        # Airside bay
        add_box_to_bm(bm_trim, (4.2, 0.25, 4.5), (dx, y0 - 0.12, 2.25))
        # Landside raised truck dock bay
        add_box_to_bm(bm_trim, (3.6, 0.25, 3.8), (dx, y1 + 0.12, 1.2 + 1.9))
        for bside in (-1.9, 1.9):
            add_box_to_bm(bm_rubber, (0.28, 0.35, 0.75), (dx + bside, y1 + 0.25, 1.15))

    # Stacked Aluminum LD3 Air Cargo ULD Containers staged on airside apron
    for row in range(2):
        for col_i in range(6):
            ux = x0 + 8.0 + col_i * 7.5
            uy = y0 - 9.0 - row * 3.8
            add_box_to_bm(bm_uld, (2.0, 1.55, 1.63), (ux, uy, z_apron + 0.815))

    finalize_bm(bm_body, "Cargo_Warehouse_Body", mats["concrete_struct"], col, tile_m=UV_SCALES["concrete_slab_m"])
    finalize_bm(bm_trim, "Cargo_Canopy_And_Doors", mats["steel_dark"], col, tile_m=4.0)
    finalize_bm(bm_uld, "Cargo_ULD_Containers", mats["alu_cladding"], col, tile_m=2.0)
    finalize_bm(bm_rubber, "Cargo_Dock_Bumpers", mats["rubber_black"], col, tile_m=1.0)


def build_section_07(mats):
    col = get_or_reset_collection(COLLECTION_NAME, reset=True)
    _build_maintenance_hangar(mats, col)
    _build_cargo_terminal(mats, col)
    print(f"[OK] {COLLECTION_NAME}: {len(col.objects)} objects")
    return col
