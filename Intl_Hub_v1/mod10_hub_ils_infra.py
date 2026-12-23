"""
mod10_hub_ils_infra.py - Section 10 (Intl_Hub_v1): Full-Scale Precision Approach & Hub Infrastructure.
Adds:
  - Extended ALSF-1 precision approach lighting (600 m west & east of thresholds 09 & 27 + 300 m crossbar)
  - ILS Localizer 14-dipole antenna arrays on concrete foundation pads past both stopways
  - ILS Glideslope shelter cabins + 12 m lattice masts abeam both touchdown zones
  - Jet-A1 Fuel Farm (4 cylindrical storage tanks + concrete containment bund + gantry + warning beacons)
  - ARFF Fire Station (3 high-visibility red bay doors, apron slab, hose-drying tower & obstruction beacon)
"""
from __future__ import annotations

import bmesh

from blender_core import (
    add_box_to_bm,
    add_cylinder_to_bm,
    add_tube_between,
    finalize_bm,
    get_or_reset_collection,
)
from params import UV_SCALES, Z_LAYERS, ZONES, surroundings_elevation_z

COLLECTION_NAME = "10_Hub_ILS_And_Infra"


def build_section_10(mats):
    col = get_or_reset_collection(COLLECTION_NAME, reset=True)
    rwy = ZONES["runway"]
    rx, ry = rwy["center"][0], rwy["center"][1]
    rl = rwy["length_x"]
    bp = rwy["blast_pad_length"]
    hx_site = 0.5 * ZONES["site"]["width_x"]

    bm_conc = bmesh.new()
    bm_galv = bmesh.new()
    bm_dark = bmesh.new()
    bm_white_paint = bmesh.new()
    bm_orange = bmesh.new()
    bm_red_paint = bmesh.new()
    bm_emit_w = bmesh.new()
    bm_emit_r = bmesh.new()

    # 1. Extended ALSF-1 Precision Approach Lighting (600 m each end, 30 m bars + 300 m crossbar)
    for end_sign in (-1.0, 1.0):
        x_start = rx + end_sign * (0.5 * rl + bp + 30.0)
        for idx in range(20):
            dist = idx * 30.0
            ax = x_start + end_sign * dist
            gz = Z_LAYERS["terrain_top"] if abs(ax) <= hx_site else surroundings_elevation_z(ax, ry)
            mast_h = 1.6 + 0.012 * dist  # gentle upward approach slope
            is_crossbar = (idx == 9)  # 300 m crossbar
            bar_w = 30.0 if is_crossbar else 5.2
            add_cylinder_to_bm(bm_galv, 0.10, 0.08, mast_h, (ax, ry, gz + 0.5 * mast_h), segments=6)
            add_box_to_bm(bm_galv, (0.28, bar_w, 0.24), (ax, ry, gz + mast_h))
            n_lamps = 11 if is_crossbar else 5
            for k in range(n_lamps):
                ly = ry + (k - 0.5 * (n_lamps - 1)) * (bar_w / max(1, n_lamps - 1))
                add_box_to_bm(bm_emit_w, (0.28, 0.42, 0.28), (ax + end_sign * 0.14, ly, gz + mast_h + 0.22))
            if idx < 3:
                # Inner 100 m red terminating side row bars
                for side in (-1.0, 1.0):
                    sy = ry + side * 6.5
                    add_cylinder_to_bm(bm_galv, 0.07, 0.06, mast_h, (ax, sy, gz + 0.5 * mast_h), segments=6)
                    add_box_to_bm(bm_emit_r, (0.28, 1.8, 0.26), (ax + end_sign * 0.12, sy, gz + mast_h + 0.15))

    # 2. ILS Localizer 14-Dipole Antenna Array (at x = +-1635 m, centerline y = -240 m)
    for end_sign in (-1.0, 1.0):
        lx = rx + end_sign * (0.5 * rl + bp + 75.0)
        add_box_to_bm(bm_conc, (3.2, 34.0, 0.30), (lx, ry, 0.15))
        add_box_to_bm(bm_white_paint, (2.2, 3.6, 2.5), (lx + end_sign * 4.5, ry + 14.0, 1.25))  # shelter
        add_cylinder_to_bm(bm_emit_r, 0.14, 0.12, 0.24, (lx + end_sign * 4.5, ry + 14.0, 2.65), segments=8)
        for k in range(14):
            ay = ry - 15.6 + k * 2.4
            add_cylinder_to_bm(bm_orange if k % 2 == 0 else bm_white_paint, 0.09, 0.07, 3.1, (lx, ay, 1.85), segments=6)
            add_box_to_bm(bm_red_paint, (0.65, 0.20, 0.40), (lx - end_sign * 0.25, ay, 3.15))

    # 3. ILS Glideslope Shelter + 12 m Lattice Mast (abeam each TDZ at y = -162 m, clear of drainage & TWY)
    for end_sign in (-1.0, 1.0):
        gx = rx + end_sign * (0.5 * rl - 280.0)
        gy = -162.0
        add_box_to_bm(bm_conc, (7.0, 6.0, 0.28), (gx, gy, 0.14))
        add_box_to_bm(bm_white_paint, (3.4, 2.6, 2.7), (gx - end_sign * 1.4, gy, 1.63))
        mx = gx + end_sign * 1.8
        add_cylinder_to_bm(bm_orange, 0.22, 0.14, 6.0, (mx, gy, 3.28), segments=8)
        add_cylinder_to_bm(bm_white_paint, 0.14, 0.10, 6.0, (mx, gy, 9.28), segments=8)
        for az in (3.5, 6.8, 10.2):
            add_box_to_bm(bm_galv, (0.18, 1.8, 0.18), (mx, gy, az))
        add_cylinder_to_bm(bm_emit_r, 0.16, 0.12, 0.28, (mx, gy, 12.42), segments=8)

    # 4. Jet-A1 Fuel Farm (East of ATC tower at x = 460 m, y = 45 m)
    fx, fy = 460.0, 45.0
    add_box_to_bm(bm_conc, (86.0, 56.0, 0.30), (fx, fy, 0.15))
    # Concrete containment bund walls
    for sy in (-27.0, 27.0):
        add_box_to_bm(bm_conc, (86.0, 0.9, 1.8), (fx, fy + sy, 1.05))
    for sx in (-42.5, 42.5):
        add_box_to_bm(bm_conc, (0.9, 54.0, 1.8), (fx + sx, fy, 1.05))
    # 4 cylindrical Jet-A1 tanks + catwalk pipe rack
    for tx_off in (-28.0, -9.5, 9.5, 28.0):
        tx = fx + tx_off
        add_cylinder_to_bm(bm_white_paint, 7.6, 7.6, 11.5, (tx, fy + 4.0, 6.05), segments=24)
        add_cylinder_to_bm(bm_galv, 7.75, 1.2, 1.6, (tx, fy + 4.0, 12.6), segments=24)
        add_cylinder_to_bm(bm_emit_r, 0.18, 0.14, 0.30, (tx, fy + 4.0, 13.55), segments=8)
        add_tube_between(bm_orange, (tx, fy - 3.6, 2.2), (tx, fy - 18.0, 2.2), radius=0.22, segments=8)
    add_box_to_bm(bm_galv, (68.0, 2.6, 0.45), (fx, fy - 14.0, 4.2))
    for sx in (-28.0, -9.5, 9.5, 28.0):
        add_cylinder_to_bm(bm_dark, 0.22, 0.22, 4.2, (fx + sx, fy - 14.0, 2.1), segments=8)

    # 5. ARFF Fire Station (West of Hangar at x = -560 m, y = 45 m)
    ax_fs, ay_fs = -560.0, 45.0
    add_box_to_bm(bm_conc, (74.0, 48.0, 0.22), (ax_fs, ay_fs - 4.0, 0.11))
    add_box_to_bm(bm_white_paint, (52.0, 26.0, 9.5), (ax_fs, ay_fs + 4.0, 4.95))
    add_box_to_bm(bm_red_paint, (53.0, 27.0, 1.3), (ax_fs, ay_fs + 4.0, 9.95))  # red fascia band
    # 3 high-visibility red vehicle bay doors facing airside (-Y)
    for bx_off in (-14.0, 0.0, 14.0):
        add_box_to_bm(bm_red_paint, (8.2, 0.35, 6.2), (ax_fs + bx_off, ay_fs - 9.05, 3.2))
        add_box_to_bm(bm_dark, (9.0, 0.45, 0.35), (ax_fs + bx_off, ay_fs - 9.10, 6.45))
    # Hose-drying & watch tower
    add_box_to_bm(bm_white_paint, (6.5, 6.5, 17.5), (ax_fs + 23.0, ay_fs + 10.0, 8.95))
    add_box_to_bm(bm_red_paint, (7.0, 7.0, 1.2), (ax_fs + 23.0, ay_fs + 10.0, 18.0))
    add_cylinder_to_bm(bm_emit_r, 0.22, 0.18, 0.35, (ax_fs + 23.0, ay_fs + 10.0, 18.8), segments=8)

    finalize_bm(bm_conc, "Hub_ILS_And_Infra_Concrete", mats["concrete_struct"], col, tile_m=UV_SCALES["concrete_slab_m"])
    finalize_bm(bm_galv, "Hub_ILS_ALSF_Steel", mats["steel_galv"], col, tile_m=2.0)
    finalize_bm(bm_dark, "Hub_Infra_DarkSteel", mats["steel_dark"], col, tile_m=2.0)
    finalize_bm(bm_white_paint, "Hub_Infra_White", mats["paint_white"], col, tile_m=2.0)
    finalize_bm(bm_orange, "Hub_ILS_Orange", mats["paint_orange"], col, tile_m=1.0)
    finalize_bm(bm_red_paint, "Hub_ARFF_Red", mats["paint_red"], col, tile_m=2.0)
    finalize_bm(bm_emit_w, "Lights_ALSF_Approach_White", mats["emit_white"], col, tile_m=1.0)
    finalize_bm(bm_emit_r, "Lights_ILS_Beacons_Red", mats["emit_red"], col, tile_m=1.0)
    print(f"[OK] {COLLECTION_NAME}: {len(col.objects)} objects")
    return col
