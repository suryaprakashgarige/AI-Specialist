"""
mod02_runways_taxiways.py - Section 02: Runway 09/27, Blast Pads, Parallel & Connector Taxiways,
ICAO Markings, Rubber Touchdown Zones, PAPI Units, Runway/Taxiway Lighting & Illuminated Guidance Signs.
Zero overlapping pavement polygons (clean non-overlapping slabs + curved fillet flares).
"""
from __future__ import annotations

import math

import bmesh

from blender_core import (
    add_box_to_bm,
    add_cylinder_to_bm,
    add_prism_to_bm,
    create_decal_quad,
    finalize_bm,
    get_or_reset_collection,
)
from params import UV_SCALES, Z_LAYERS, ZONES

COLLECTION_NAME = "02_Runways_Taxiways"


def _add_fillet_corner(bm: bmesh.types.BMesh, cx: float, cy: float, sx: float, sy: float, r: float, z_bot: float, z_top: float, segs: int = 8):
    """Build a curved corner fillet triangle-arc to avoid boxy 90-deg taxiway intersections."""
    pts = [(cx, cy)]
    # Arc sweeping from (cx + sx*r, cy) around corner center (cx + sx*r, cy + sy*r) to (cx, cy + sy*r)
    ox = cx + sx * r
    oy = cy + sy * r
    for i in range(segs + 1):
        t = i / segs
        ang = t * (0.5 * math.pi)
        # Interpolate smoothly along inner fillet curve
        px = ox - sx * r * math.sin(ang)
        py = oy - sy * r * math.cos(ang)
        pts.append((px, py))
    # Ensure CCW order in XY
    area = 0.0
    for i in range(len(pts)):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % len(pts)]
        area += (x0 * y1 - x1 * y0)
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

    # Main runway asphalt slab
    bm_rwy = bmesh.new()
    add_box_to_bm(bm_rwy, (rl, rw, h), (rx, ry, z_top - 0.5 * h))
    finalize_bm(bm_rwy, "Runway_09_27_Surface", mats["asphalt_runway"], col, tile_m=UV_SCALES["asphalt_tile_m"])

    # Shoulders & Blast Pads (sunk 1.5 cm below runway crown so zero coplanar Z-fighting)
    bm_sh = bmesh.new()
    z_sh = z_top - 0.015
    h_sh = 0.10
    add_box_to_bm(bm_sh, (rl + 2.0 * bp, sh, h_sh), (rx, ry - 0.5 * rw - 0.5 * sh, z_sh - 0.5 * h_sh))
    add_box_to_bm(bm_sh, (rl + 2.0 * bp, sh, h_sh), (rx, ry + 0.5 * rw + 0.5 * sh, z_sh - 0.5 * h_sh))
    add_box_to_bm(bm_sh, (bp, rw, h_sh), (rx - 0.5 * rl - 0.5 * bp, ry, z_sh - 0.5 * h_sh))
    add_box_to_bm(bm_sh, (bp, rw, h_sh), (rx + 0.5 * rl + 0.5 * bp, ry, z_sh - 0.5 * h_sh))
    finalize_bm(bm_sh, "Runway_Shoulders_BlastPads", mats["asphalt_shoulder"], col, tile_m=UV_SCALES["asphalt_tile_m"])

    # ICAO Runway White Markings (Threshold piano keys, aiming blocks, touchdown bars, centerline, edges)
    bm_w = bmesh.new()
    mz = z_top + Z_LAYERS["marking_offset"]
    mt = 0.010

    # Continuous runway side edge stripes
    for side in (-1.0, 1.0):
        add_box_to_bm(bm_w, (rl - 6.0, 0.90, mt), (rx, ry + side * (0.5 * rw - 1.2), mz))

    # Threshold piano keys (12 bars per end), Aiming Point blocks, Touchdown Zone markers
    for end_sign in (-1.0, 1.0):
        x_thr = rx + end_sign * (0.5 * rl - 22.0)
        for k in range(-6, 6):
            by = ry + (k + 0.5) * 3.2
            if abs(by - ry) < 1.2:
                continue
            add_box_to_bm(bm_w, (28.0, 1.8, mt), (x_thr, by, mz))
        # Aiming point heavy rectangles
        x_aim = rx + end_sign * (0.5 * rl - 135.0)
        for side in (-1.0, 1.0):
            add_box_to_bm(bm_w, (36.0, 6.2, mt), (x_aim, ry + side * 11.5, mz))
        # Touchdown zone triple/double pairs
        for dist, bars in ((85.0, 2), (195.0, 2), (255.0, 1)):
            x_td = rx + end_sign * (0.5 * rl - dist)
            for side in (-1.0, 1.0):
                for b_idx in range(bars):
                    by = ry + side * (9.0 + b_idx * 3.0)
                    add_box_to_bm(bm_w, (20.0, 1.6, mt), (x_td, by, mz))

    # Dashed runway centerline
    x = rx - 0.5 * rl + 68.0
    while x < rx + 0.5 * rl - 68.0:
        add_box_to_bm(bm_w, (26.0, 0.90, mt), (x + 13.0, ry, mz))
        x += 46.0
    finalize_bm(bm_w, "Runway_ICAO_Markings_White", mats["paint_white"], col, tile_m=4.0)

    # Blast pad yellow chevrons
    bm_y = bmesh.new()
    zy = z_sh + Z_LAYERS["marking_offset"]
    for end_sign in (-1.0, 1.0):
        base_x = rx + end_sign * (0.5 * rl + 12.0)
        for idx in range(2):
            cx = base_x + end_sign * idx * 18.0
            for side in (-1.0, 1.0):
                add_box_to_bm(
                    bm_y,
                    (20.0, 1.2, mt),
                    (cx + end_sign * 5.0, ry + side * 8.5, zy),
                    rot_xyz=(0.0, 0.0, -end_sign * side * math.radians(42.0)),
                )
    finalize_bm(bm_y, "Runway_BlastPad_Chevrons", mats["paint_yellow"], col, tile_m=4.0)

    # Crisp packed 1024x1024 Runway 09 / 27 Numerals
    create_decal_quad("Runway_Numeral_09", (rx - 0.5 * rl + 52.0, ry, mz + 0.004), (16.0, 18.0), mats["decal_rwy_09"], col, rot_z=-0.5 * math.pi)
    create_decal_quad("Runway_Numeral_27", (rx + 0.5 * rl - 52.0, ry, mz + 0.004), (16.0, 18.0), mats["decal_rwy_27"], col, rot_z=0.5 * math.pi)

    # Touchdown tire rubber skid marks (subtle translucent dark strips)
    bm_skid = bmesh.new()
    for end_sign in (-1.0, 1.0):
        x_s = rx + end_sign * (0.5 * rl - 140.0)
        for side in (-1.0, 1.0):
            add_box_to_bm(bm_skid, (95.0, 4.2, 0.004), (x_s, ry + side * 4.2, mz + 0.002))
    finalize_bm(bm_skid, "Runway_Touchdown_RubberSkids", mats["rubber_skid"], col, tile_m=8.0)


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

    # Parallel taxiway main slab + shoulders
    add_box_to_bm(bm_twy, (tl, tw, h), (tx, ty, z_top - 0.5 * h))
    add_box_to_bm(bm_sh, (tl + 2.0 * sh, sh, h - 0.015), (tx, ty - 0.5 * tw - 0.5 * sh, z_top - 0.012 - 0.5 * (h - 0.015)))
    add_box_to_bm(bm_sh, (tl + 2.0 * sh, sh, h - 0.015), (tx, ty + 0.5 * tw + 0.5 * sh, z_top - 0.012 - 0.5 * (h - 0.015)))

    # Parallel taxiway centerline + double edge lines
    add_box_to_bm(bm_y, (tl - 12.0, 0.35, mt), (tx, ty, mz))
    for side in (-1.0, 1.0):
        add_box_to_bm(bm_y, (tl - 4.0, 0.28, mt), (tx, ty + side * (0.5 * tw - 0.6), mz))

    # Runway-to-Taxiway Connectors (TWY A/B/C/D) + curved corner fillets + Hold-Short bars
    for c in ZONES["taxiway_connectors"]:
        cx = c["x"]
        cw = c["width"]
        y0, y1 = c["y_start"], c["y_end"]
        clen = y1 - y0
        cy = 0.5 * (y0 + y1)
        add_box_to_bm(bm_twy, (cw, clen, h), (cx, cy, z_top - 0.5 * h))
        # Curved corner fillets at both runway and parallel-taxiway junctions
        r_f = 10.0
        for sx in (-1.0, 1.0):
            edge_x = cx + sx * 0.5 * cw
            if abs(edge_x) < 0.5 * tl - 1.0:
                _add_fillet_corner(bm_twy, edge_x, y0, sx, 1.0, r_f, z_top - h, z_top)
                _add_fillet_corner(bm_twy, edge_x, y1, sx, -1.0, r_f, z_top - h, z_top)
        # Yellow centerline
        add_box_to_bm(bm_y, (0.35, clen + 8.0, mt), (cx, cy, mz))
        # Hold-short bar (2 solid + 2 dashed yellow lines 22m north of runway edge)
        y_hold = y0 + 22.0
        for dy in (-0.65, -0.25):
            add_box_to_bm(bm_y, (cw - 1.5, 0.22, mt), (cx, y_hold + dy, mz))
        for dy in (0.25, 0.65):
            for k in range(-3, 4):
                add_box_to_bm(bm_y, (1.8, 0.22, mt), (cx + k * 3.0, y_hold + dy, mz))

    # Apron Connectors (HANGAR_TWY, APRON_IN_W/C/E)
    for ac in ZONES["apron_connectors"]:
        cx = ac["x"]
        cw = ac["width"]
        y0, y1 = ac["y_start"], ac["y_end"]
        clen = y1 - y0
        cy = 0.5 * (y0 + y1)
        add_box_to_bm(bm_twy, (cw, clen, h), (cx, cy, z_top - 0.5 * h))
        r_f = 7.5
        for sx in (-1.0, 1.0):
            _add_fillet_corner(bm_twy, cx + sx * 0.5 * cw, y0, sx, 1.0, r_f, z_top - h, z_top)
            _add_fillet_corner(bm_twy, cx + sx * 0.5 * cw, y1, sx, -1.0, r_f, z_top - h, z_top)
        add_box_to_bm(bm_y, (0.35, clen + 10.0, mt), (cx, cy, mz))

    finalize_bm(bm_twy, "Taxiway_Network_Asphalt", mats["asphalt_runway"], col, tile_m=UV_SCALES["asphalt_tile_m"])
    finalize_bm(bm_sh, "Taxiway_Shoulders", mats["asphalt_shoulder"], col, tile_m=UV_SCALES["asphalt_tile_m"])
    finalize_bm(bm_y, "Taxiway_Markings_Yellow", mats["paint_yellow"], col, tile_m=4.0)


def _build_airfield_lighting_and_signs(mats, col) -> None:
    """Elevated runway edge lights (white/amber), green/red threshold bars, PAPI units, blue taxiway edge lights, and signs."""
    rwy = ZONES["runway"]
    twy = ZONES["taxiway_parallel"]
    rx, ry = rwy["center"][0], rwy["center"][1]
    rl, rw = rwy["length_x"], rwy["width_y"]
    z_r = Z_LAYERS["runway_top"]
    z_t = Z_LAYERS["taxiway_top"]

    bm_housings = bmesh.new()
    bm_white = bmesh.new()
    bm_amber = bmesh.new()
    bm_green = bmesh.new()
    bm_red = bmesh.new()
    bm_blue = bmesh.new()

    # Runway edge lights
    step = rwy["edge_light_spacing"]
    n_lights = int(rl / step)
    for i in range(n_lights + 1):
        x = rx - 0.5 * rl + i * (rl / n_lights)
        is_caution = abs(x - rx) > (0.5 * rl - 160.0)
        target_bm = bm_amber if is_caution else bm_white
        for side in (-1.0, 1.0):
            ly = ry + side * (0.5 * rw + 1.5)
            add_cylinder_to_bm(bm_housings, 0.14, 0.12, 0.32, (x, ly, z_r + 0.14), segments=8)
            add_cylinder_to_bm(target_bm, 0.11, 0.11, 0.16, (x, ly, z_r + 0.36), segments=8)

    # Threshold Green/Red bar lights & Approach Lighting System (ALS) strobes
    for end_sign in (-1.0, 1.0):
        x_end = rx + end_sign * (0.5 * rl + 0.8)
        for k in range(-7, 8):
            ly = ry + k * 2.8
            add_box_to_bm(bm_housings, (0.35, 0.35, 0.25), (x_end, ly, z_r + 0.10))
            add_box_to_bm(bm_green, (0.28, 0.26, 0.12), (x_end + end_sign * 0.12, ly, z_r + 0.24))
            add_box_to_bm(bm_red, (0.28, 0.26, 0.12), (x_end - end_sign * 0.12, ly, z_r + 0.24))
        # PAPI 4-light precision approach boxes on left side of each approach
        x_papi = rx + end_sign * (0.5 * rl - 145.0)
        y_papi_side = ry + (-1.0 if end_sign < 0 else 1.0) * (0.5 * rw + rwy["shoulder_width"] + 7.5)
        for p_idx in range(4):
            py = y_papi_side + (-1.0 if end_sign < 0 else 1.0) * p_idx * 4.5
            add_box_to_bm(bm_housings, (1.1, 0.9, 0.55), (x_papi, py, 0.35))
            lens_bm = bm_white if p_idx < 2 else bm_red
            add_box_to_bm(lens_bm, (0.25, 0.72, 0.28), (x_papi + end_sign * 0.52, py, 0.44))
        # ALS approach light stanchions inside blast pad & overrun
        for s_idx in range(1, 4):
            ax = rx + end_sign * (0.5 * rl + rwy["blast_pad_length"] + s_idx * 11.0)
            bar_w = 18.0 if s_idx == 2 else 6.0
            add_box_to_bm(bm_housings, (0.25, bar_w, 0.22), (ax, ry, 0.85))
            add_cylinder_to_bm(bm_housings, 0.07, 0.07, 0.85, (ax, ry, 0.425), segments=6)
            for ly in (-0.4 * bar_w, 0.0, 0.4 * bar_w):
                add_box_to_bm(bm_white, (0.22, 0.35, 0.22), (ax + end_sign * 0.14, ry + ly, 1.02))

    # Blue taxiway edge lights along parallel taxiway
    tx, ty = twy["center"][0], twy["center"][1]
    tl, tw = twy["length_x"], twy["width_y"]
    t_step = twy["edge_light_spacing"]
    n_t = int(tl / t_step)
    conn_xs = [c["x"] for c in ZONES["taxiway_connectors"]] + [a["x"] for a in ZONES["apron_connectors"]]
    for i in range(n_t + 1):
        x = tx - 0.5 * tl + i * (tl / n_t)
        if any(abs(x - cx) < 19.0 for cx in conn_xs):
            continue
        for side in (-1.0, 1.0):
            ly = ty + side * (0.5 * tw + 1.2)
            add_cylinder_to_bm(bm_housings, 0.10, 0.08, 0.34, (x, ly, z_t + 0.15), segments=8)
            add_cylinder_to_bm(bm_blue, 0.09, 0.09, 0.14, (x, ly, z_t + 0.36), segments=8)

    # Illuminated Taxiway Guidance Signs near hold-short bars
    bm_signs = bmesh.new()
    for c in ZONES["taxiway_connectors"]:
        sx = c["x"] - 0.5 * c["width"] - 3.8
        sy = c["y_start"] + 22.0
        add_box_to_bm(bm_housings, (2.8, 0.45, 0.95), (sx, sy, 0.65))
        add_box_to_bm(bm_signs, (2.5, 0.50, 0.72), (sx, sy, 0.68))

    finalize_bm(bm_housings, "Airfield_Light_Housings", mats["steel_dark"], col, tile_m=1.0)
    finalize_bm(bm_white, "Lights_Runway_White", mats["emit_white"], col, tile_m=1.0)
    finalize_bm(bm_amber, "Lights_Runway_Amber", mats["emit_amber"], col, tile_m=1.0)
    finalize_bm(bm_green, "Lights_Threshold_Green", mats["emit_green"], col, tile_m=1.0)
    finalize_bm(bm_red, "Lights_Threshold_Red_PAPI", mats["emit_red"], col, tile_m=1.0)
    finalize_bm(bm_blue, "Lights_Taxiway_Blue", mats["emit_blue"], col, tile_m=1.0)
    finalize_bm(bm_signs, "Taxiway_Guidance_Sign_Faces", mats["emit_amber"], col, tile_m=1.0)


def build_section_02(mats):
    col = get_or_reset_collection(COLLECTION_NAME, reset=True)
    _build_runway_and_blastpads(mats, col)
    _build_taxiways(mats, col)
    _build_airfield_lighting_and_signs(mats, col)
    print(f"[OK] {COLLECTION_NAME}: {len(col.objects)} objects")
    return col
