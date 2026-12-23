"""
mod02_runways_taxiways.py - Section 02 (v2.0): Runway 09/27, Blast Pads, Taxiways,
Weathered Markings, Feathered Touchdown Rubber Skid Decals, Physical Edge & Centerline Lights,
Glowing Taxiway Signage Boxes (A, B, C, D, 09-27), Windsock Mast, PAPI Units & Blast Deflectors.
"""
from __future__ import annotations

import math

import bmesh

from blender_core import (
    add_box_to_bm,
    add_cylinder_to_bm,
    add_prism_to_bm,
    add_tube_between,
    create_decal_quad,
    create_vertical_decal_quad,
    finalize_bm,
    get_or_reset_collection,
)
from params import UV_SCALES, Z_LAYERS, ZONES

COLLECTION_NAME = "02_Runways_Taxiways"


def _add_fillet_corner(bm: bmesh.types.BMesh, cx: float, cy: float, sx: float, sy: float, r: float, z_bot: float, z_top: float, segs: int = 8):
    pts = [(cx, cy)]
    ox = cx + sx * r
    oy = cy + sy * r
    for i in range(segs + 1):
        ang = (i / segs) * (0.5 * math.pi)
        pts.append((ox - sx * r * math.sin(ang), oy - sy * r * math.cos(ang)))
    area = sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1] for i in range(len(pts)))
    if area < 0.0:
        pts.reverse()
    add_prism_to_bm(bm, pts, z_bot, z_top)


def _build_runway_and_blastpads(mats, col) -> None:
    rwy = ZONES["runway"]
    rx, ry = rwy["center"][0], rwy["center"][1]
    rl, rw = rwy["length_x"], rwy["width_y"]
    sh = rwy["shoulder_width"]
    bp = rwy["blast_pad_length"]
    z_top = Z_LAYERS["runway_top"]
    h = 0.12

    bm_rwy = bmesh.new()
    add_box_to_bm(bm_rwy, (rl, rw, h), (rx, ry, z_top - 0.5 * h))
    finalize_bm(bm_rwy, "Runway_09_27_Surface", mats["asphalt_runway"], col, tile_m=UV_SCALES["asphalt_tile_m"])

    bm_sh = bmesh.new()
    z_sh = z_top - 0.016
    h_sh = 0.10
    add_box_to_bm(bm_sh, (rl + 2.0 * bp, sh, h_sh), (rx, ry - 0.5 * rw - 0.5 * sh, z_sh - 0.5 * h_sh))
    add_box_to_bm(bm_sh, (rl + 2.0 * bp, sh, h_sh), (rx, ry + 0.5 * rw + 0.5 * sh, z_sh - 0.5 * h_sh))
    add_box_to_bm(bm_sh, (bp, rw, h_sh), (rx - 0.5 * rl - 0.5 * bp, ry, z_sh - 0.5 * h_sh))
    add_box_to_bm(bm_sh, (bp, rw, h_sh), (rx + 0.5 * rl + 0.5 * bp, ry, z_sh - 0.5 * h_sh))
    finalize_bm(bm_sh, "Runway_Shoulders_BlastPads", mats["asphalt_shoulder"], col, tile_m=UV_SCALES["asphalt_tile_m"])

    # Weathered ICAO White Runway Markings
    bm_w = bmesh.new()
    mz = z_top + Z_LAYERS["marking_offset"]
    mt = 0.010
    for side in (-1.0, 1.0):
        add_box_to_bm(bm_w, (rl - 6.0, 0.90, mt), (rx, ry + side * (0.5 * rw - 1.2), mz))

    for end_sign in (-1.0, 1.0):
        x_thr = rx + end_sign * (0.5 * rl - 22.0)
        for k in range(-6, 6):
            by = ry + (k + 0.5) * 3.2
            if abs(by - ry) < 1.2:
                continue
            add_box_to_bm(bm_w, (28.0, 1.8, mt), (x_thr, by, mz))
        x_aim = rx + end_sign * (0.5 * rl - 135.0)
        for side in (-1.0, 1.0):
            add_box_to_bm(bm_w, (36.0, 6.2, mt), (x_aim, ry + side * 11.5, mz))
        for dist, bars in ((85.0, 2), (195.0, 2), (255.0, 1)):
            x_td = rx + end_sign * (0.5 * rl - dist)
            for side in (-1.0, 1.0):
                for b_idx in range(bars):
                    add_box_to_bm(bm_w, (20.0, 1.6, mt), (x_td, ry + side * (9.0 + b_idx * 3.0), mz))

    x = rx - 0.5 * rl + 68.0
    while x < rx + 0.5 * rl - 68.0:
        add_box_to_bm(bm_w, (26.0, 0.90, mt), (x + 13.0, ry, mz))
        x += 46.0
    finalize_bm(bm_w, "Runway_ICAO_Markings_White", mats["paint_white"], col, tile_m=8.0)

    # Blast pad yellow chevrons
    bm_y = bmesh.new()
    zy = z_sh + Z_LAYERS["marking_offset"]
    for end_sign in (-1.0, 1.0):
        base_x = rx + end_sign * (0.5 * rl + 12.0)
        for idx in range(2):
            cx = base_x + end_sign * idx * 18.0
            for side in (-1.0, 1.0):
                add_box_to_bm(
                    bm_y, (20.0, 1.2, mt),
                    (cx + end_sign * 5.0, ry + side * 8.5, zy),
                    rot_xyz=(0.0, 0.0, -end_sign * side * math.radians(42.0)),
                )
    finalize_bm(bm_y, "Runway_BlastPad_Chevrons", mats["paint_yellow"], col, tile_m=8.0)

    # Crisp 1024x1024 Runway 09 / 27 Numerals
    create_decal_quad("Runway_Numeral_09", (rx - 0.5 * rl + 52.0, ry, mz + 0.004), (16.0, 18.0), mats["decal_rwy_09"], col, rot_z=-0.5 * math.pi)
    create_decal_quad("Runway_Numeral_27", (rx + 0.5 * rl - 52.0, ry, mz + 0.004), (16.0, 18.0), mats["decal_rwy_27"], col, rot_z=0.5 * math.pi)

    # Feathered Alpha-Blended Rubber Touchdown Skid Buildup (replaces blocky v1 grey strips!)
    create_decal_quad("Runway_SkidZone_09", (rx - 0.5 * rl + 150.0, ry, mz + 0.007), (165.0, 22.0), mats["rubber_skid"], col)
    create_decal_quad("Runway_SkidZone_27", (rx + 0.5 * rl - 150.0, ry, mz + 0.007), (165.0, 22.0), mats["rubber_skid"], col)


def _build_taxiways(mats, col) -> None:
    twy = ZONES["taxiway_parallel"]
    tx, ty = twy["center"][0], twy["center"][1]
    tl, tw = twy["length_x"], twy["width_y"]
    sh = twy["shoulder_width"]
    z_top = Z_LAYERS["taxiway_top"]
    h = 0.09

    bm_twy = bmesh.new()
    bm_sh = bmesh.new()
    bm_y = bmesh.new()
    mz = z_top + Z_LAYERS["marking_offset"]
    mt = 0.010

    add_box_to_bm(bm_twy, (tl, tw, h), (tx, ty, z_top - 0.5 * h))
    add_box_to_bm(bm_sh, (tl + 2.0 * sh, sh, h - 0.015), (tx, ty - 0.5 * tw - 0.5 * sh, z_top - 0.014 - 0.5 * (h - 0.015)))
    add_box_to_bm(bm_sh, (tl + 2.0 * sh, sh, h - 0.015), (tx, ty + 0.5 * tw + 0.5 * sh, z_top - 0.014 - 0.5 * (h - 0.015)))

    add_box_to_bm(bm_y, (tl - 12.0, 0.35, mt), (tx, ty, mz))
    for side in (-1.0, 1.0):
        add_box_to_bm(bm_y, (tl - 4.0, 0.28, mt), (tx, ty + side * (0.5 * tw - 0.6), mz))

    for c in ZONES["taxiway_connectors"]:
        cx, cw = c["x"], c["width"]
        y0, y1 = c["y_start"], c["y_end"]
        clen, cy = y1 - y0, 0.5 * (y0 + y1)
        add_box_to_bm(bm_twy, (cw, clen, h), (cx, cy, z_top - 0.5 * h))
        for sx in (-1.0, 1.0):
            edge_x = cx + sx * 0.5 * cw
            if abs(edge_x) < 0.5 * tl - 1.0:
                _add_fillet_corner(bm_twy, edge_x, y0, sx, 1.0, 10.0, z_top - h, z_top)
                _add_fillet_corner(bm_twy, edge_x, y1, sx, -1.0, 10.0, z_top - h, z_top)
        add_box_to_bm(bm_y, (0.35, clen + 8.0, mt), (cx, cy, mz))
        y_hold = y0 + 22.0
        for dy in (-0.65, -0.25):
            add_box_to_bm(bm_y, (cw - 1.5, 0.22, mt), (cx, y_hold + dy, mz))
        for dy in (0.25, 0.65):
            for k in range(-3, 4):
                add_box_to_bm(bm_y, (1.8, 0.22, mt), (cx + k * 3.0, y_hold + dy, mz))

    for ac in ZONES["apron_connectors"]:
        cx, cw = ac["x"], ac["width"]
        y0, y1 = ac["y_start"], ac["y_end"]
        clen, cy = y1 - y0, 0.5 * (y0 + y1)
        add_box_to_bm(bm_twy, (cw, clen, h), (cx, cy, z_top - 0.5 * h))
        for sx in (-1.0, 1.0):
            _add_fillet_corner(bm_twy, cx + sx * 0.5 * cw, y0, sx, 1.0, 7.5, z_top - h, z_top)
            _add_fillet_corner(bm_twy, cx + sx * 0.5 * cw, y1, sx, -1.0, 7.5, z_top - h, z_top)
        add_box_to_bm(bm_y, (0.35, clen + 10.0, mt), (cx, cy, mz))

    finalize_bm(bm_twy, "Taxiway_Network_Asphalt", mats["asphalt_runway"], col, tile_m=UV_SCALES["asphalt_tile_m"])
    finalize_bm(bm_sh, "Taxiway_Shoulders", mats["asphalt_shoulder"], col, tile_m=UV_SCALES["asphalt_tile_m"])
    finalize_bm(bm_y, "Taxiway_Markings_Yellow", mats["paint_yellow"], col, tile_m=8.0)


def _build_lighting_signs_windsock_and_deflectors(mats, col) -> None:
    rwy = ZONES["runway"]
    twy = ZONES["taxiway_parallel"]
    rx, ry = rwy["center"][0], rwy["center"][1]
    rl, rw = rwy["length_x"], rwy["width_y"]
    z_r = Z_LAYERS["runway_top"]
    z_t = Z_LAYERS["taxiway_top"]

    bm_housings = bmesh.new()
    bm_galv = bmesh.new()
    bm_white = bmesh.new()
    bm_amber = bmesh.new()
    bm_green = bmesh.new()
    bm_red = bmesh.new()
    bm_blue = bmesh.new()
    bm_orange = bmesh.new()
    bm_pwhite = bmesh.new()

    # 1. Runway Edge Lights (physical staked housings + yellow base collar + glass lens)
    step = rwy["edge_light_spacing"]
    n_lights = int(rl / step)
    for i in range(n_lights + 1):
        x = rx - 0.5 * rl + i * (rl / n_lights)
        target_bm = bm_amber if abs(x - rx) > (0.5 * rl - 160.0) else bm_white
        for side in (-1.0, 1.0):
            ly = ry + side * (0.5 * rw + 1.6)
            add_cylinder_to_bm(bm_housings, 0.16, 0.16, 0.08, (x, ly, z_r + 0.02), segments=8)
            add_cylinder_to_bm(bm_galv, 0.06, 0.06, 0.30, (x, ly, z_r + 0.19), segments=8)
            add_cylinder_to_bm(target_bm, 0.12, 0.10, 0.18, (x, ly, z_r + 0.40), segments=8)

    # 2. Recessed Runway Centerline Inset Light Fixtures (every 30m)
    c_step = rwy["centerline_light_spacing"]
    n_cl = int((rl - 60.0) / c_step)
    for i in range(n_cl + 1):
        x = rx - 0.5 * rl + 30.0 + i * c_step
        add_cylinder_to_bm(bm_housings, 0.22, 0.20, 0.03, (x, ry, z_r + 0.015), segments=10)
        add_box_to_bm(bm_white, (0.16, 0.14, 0.025), (x, ry, z_r + 0.026))

    # 3. Threshold Green/Red Bars, Hooded PAPI 4-Light Banks, ALS Approach Stanchions & Jet Blast Deflectors
    for end_sign in (-1.0, 1.0):
        x_end = rx + end_sign * (0.5 * rl + 0.9)
        for k in range(-7, 8):
            ly = ry + k * 2.8
            add_box_to_bm(bm_housings, (0.38, 0.38, 0.26), (x_end, ly, z_r + 0.10))
            add_box_to_bm(bm_green, (0.30, 0.28, 0.13), (x_end + end_sign * 0.14, ly, z_r + 0.25))
            add_box_to_bm(bm_red, (0.30, 0.28, 0.13), (x_end - end_sign * 0.14, ly, z_r + 0.25))

        # Detailed PAPI 4-Light Bank with Twin Legs & Glare Hoods
        x_papi = rx + end_sign * (0.5 * rl - 145.0)
        y_papi_side = ry + (-1.0 if end_sign < 0 else 1.0) * (0.5 * rw + rwy["shoulder_width"] + 7.5)
        for p_idx in range(4):
            py = y_papi_side + (-1.0 if end_sign < 0 else 1.0) * p_idx * 4.5
            for leg_y in (-0.32, 0.32):
                add_cylinder_to_bm(bm_galv, 0.04, 0.04, 0.45, (x_papi, py + leg_y, 0.225), segments=6)
            add_box_to_bm(bm_housings, (1.15, 0.95, 0.52), (x_papi, py, 0.62))
            add_box_to_bm(bm_housings, (0.32, 0.98, 0.08), (x_papi + end_sign * 0.68, py, 0.86))  # glare hood
            lens_bm = bm_white if p_idx < 2 else bm_red
            add_box_to_bm(lens_bm, (0.14, 0.76, 0.30), (x_papi + end_sign * 0.56, py, 0.64))

        # ALS Approach Stanchions
        for s_idx in range(1, 4):
            ax = rx + end_sign * (0.5 * rl + rwy["blast_pad_length"] + s_idx * 10.5)
            bar_w = 18.0 if s_idx == 2 else 6.0
            add_box_to_bm(bm_galv, (0.25, bar_w, 0.22), (ax, ry, 0.90))
            add_cylinder_to_bm(bm_galv, 0.08, 0.08, 0.90, (ax, ry, 0.45), segments=6)
            for ly in (-0.4 * bar_w, 0.0, 0.4 * bar_w):
                add_box_to_bm(bm_white, (0.24, 0.38, 0.22), (ax + end_sign * 0.14, ry + ly, 1.08))

        # Angled Louvered Steel Jet Blast Deflector Fence behind runway overrun
        bx = rx + end_sign * rwy["blast_deflector_offset_x"]
        def_w = 34.0
        add_box_to_bm(bm_galv, (0.28, def_w, 3.6), (bx, ry, 1.65), rot_xyz=(0.0, end_sign * math.radians(28.0), 0.0))
        for k in range(-4, 5):
            sy = ry + k * 4.0
            add_tube_between(bm_housings, (bx, sy, 3.1), (bx + end_sign * 2.4, sy, 0.0), radius=0.09, segments=6)

    # 4. Blue Taxiway Edge Lights
    tx, ty = twy["center"][0], twy["center"][1]
    tl, tw = twy["length_x"], twy["width_y"]
    n_t = int(tl / twy["edge_light_spacing"])
    conn_xs = [c["x"] for c in ZONES["taxiway_connectors"]] + [a["x"] for a in ZONES["apron_connectors"]]
    for i in range(n_t + 1):
        x = tx - 0.5 * tl + i * (tl / n_t)
        if any(abs(x - cx) < 19.0 for cx in conn_xs):
            continue
        for side in (-1.0, 1.0):
            ly = ty + side * (0.5 * tw + 1.2)
            add_cylinder_to_bm(bm_housings, 0.10, 0.08, 0.34, (x, ly, z_t + 0.15), segments=8)
            add_cylinder_to_bm(bm_blue, 0.10, 0.09, 0.16, (x, ly, z_t + 0.38), segments=8)

    # 5. Illuminated Taxiway Signage Boxes (A, B, C, D + Mandatory Red 09-27 Hold Signs)
    for c in ZONES["taxiway_connectors"]:
        sx = c["x"] - 0.5 * c["width"] - 4.2
        sy = c["y_start"] + 22.0
        # Black aluminum housing box on frangible legs
        for lx in (-1.3, 1.3):
            add_cylinder_to_bm(bm_galv, 0.05, 0.05, 0.38, (sx + lx, sy, 0.19), segments=6)
        add_box_to_bm(bm_housings, (3.6, 0.42, 0.95), (sx, sy, 0.84))
        # Glowing vertical sign faces (taxiway letter on left + 09-27 red mandatory box on right)
        letter = c["label"]
        create_vertical_decal_quad(f"Sign_{letter}_Face", (sx - 1.05, sy + 0.23, 0.84), 1.15, 0.80, mats[f"sign_{letter}"], col, yaw_z=0.0)
        create_vertical_decal_quad(f"Sign_{letter}_RWY_Face", (sx + 0.55, sy + 0.23, 0.84), 1.90, 0.80, mats["sign_09_27"], col, yaw_z=0.0)

    # 6. Segmented Orange/White Fabric Windsock Mast inside infield
    wx, wy, _ = rwy["windsock_pos"]
    add_cylinder_to_bm(bm_housings, 0.45, 0.40, 0.22, (wx, wy, 0.11), segments=10)
    add_cylinder_to_bm(bm_galv, 0.11, 0.07, 7.6, (wx, wy, 3.9), segments=10)
    add_cylinder_to_bm(bm_red, 0.12, 0.09, 0.22, (wx, wy, 7.85), segments=8)
    # Tapered 5-ring orange/white fabric windsock streaming gently downwind (+X)
    for seg_i in range(5):
        r0 = 0.46 - seg_i * 0.06
        r1 = 0.40 - seg_i * 0.06
        seg_x = wx + 0.65 + seg_i * 0.62
        seg_z = 7.35 - seg_i * 0.14
        target_sock = bm_orange if seg_i % 2 == 0 else bm_pwhite
        add_cylinder_to_bm(target_sock, r0, r1, 0.64, (seg_x, wy, seg_z), segments=14, rot_xyz=(0.0, math.radians(102.0), 0.0))

    finalize_bm(bm_housings, "Airfield_Light_And_Sign_Housings", mats["steel_dark"], col, tile_m=1.0)
    finalize_bm(bm_galv, "Airfield_Fixtures_Galvanized", mats["steel_galv"], col, tile_m=2.0)
    finalize_bm(bm_white, "Lights_Runway_White", mats["emit_white"], col, tile_m=1.0)
    finalize_bm(bm_amber, "Lights_Runway_Amber", mats["emit_amber"], col, tile_m=1.0)
    finalize_bm(bm_green, "Lights_Threshold_Green", mats["emit_green"], col, tile_m=1.0)
    finalize_bm(bm_red, "Lights_Threshold_Red_PAPI", mats["emit_red"], col, tile_m=1.0)
    finalize_bm(bm_blue, "Lights_Taxiway_Blue", mats["emit_blue"], col, tile_m=1.0)
    finalize_bm(bm_orange, "Windsock_Orange_Bands", mats["paint_orange"], col, tile_m=1.0, smooth=True)
    finalize_bm(bm_pwhite, "Windsock_White_Bands", mats["paint_white"], col, tile_m=1.0, smooth=True)


def build_section_02(mats):
    col = get_or_reset_collection(COLLECTION_NAME, reset=True)
    _build_runway_and_blastpads(mats, col)
    _build_taxiways(mats, col)
    _build_lighting_signs_windsock_and_deflectors(mats, col)
    print(f"[OK] {COLLECTION_NAME}: {len(col.objects)} objects")
    return col
