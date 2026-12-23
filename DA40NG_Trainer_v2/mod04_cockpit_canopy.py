"""
mod04_cockpit_canopy.py (v2 Photoreal VR) - Hero-quality VR cockpit designed for 1.2 m camera distance:
- Contoured fuselage-fitted interior tub & instrument panel (ZERO hull bleed-through, ZERO corner gaps)
- Smooth 36-segment curved leather glare shield w/ stitched edge lip sealed flush into windshield base
- Beveled anodized G1000 PFD/MFD bezels, 24 softkeys, dual-concentric rotary knobs, backlit standby gauges
- Recessed slotted FADEC throttle quadrant w/ sculpted T-grip, anodized end caps & friction lock nut
- Ergonomic lofted pistol-grip dual control sticks (palm swell, finger contours, thumb hat, red PTT)
- High-res sculpted bucket seats w/ curved bolsters, 4-point harnesses & metallic rotary buckles
- Razor-flush wrap-around bubble canopy (canopy_front + canopy_glass) w/ slim perimeter seal & handles.
"""
from __future__ import annotations

import math

import bpy
import bmesh
from mathutils import Matrix, Vector

from blender_core import (
    add_beveled_box,
    build_bishop_pipe,
    ensure_collection,
    finalize_bm,
    loft_rings,
    orient_normals_away_from,
    rebase_object_to_frame,
    resample_catmull_rom,
)
from params import (
    PARAMS as P,
    canopy_z_top_at,
    fuselage_half_width_at,
    fuselage_inner_half_width_at,
    fuselage_z_bot_at,
    fuselage_z_top_at,
)


def _build_cockpit_tub_and_console(col: bpy.types.Collection, mats: dict) -> list[bpy.types.Object]:
    objs = []

    # 1. Fuselage-Conforming Interior Tub, Floorpan, Bulkheads, Side Armrests & Map Pockets
    # Every vertex is bounded strictly inside fuselage_inner_half_width_at(y, z) -> ZERO bleed-through!
    bm_tub = bmesh.new()
    y_tub = [0.96, 0.72, 0.45, 0.15, -0.15, -0.45, -0.75, -1.05, -1.20]
    tub_rings = []
    for y in y_tub:
        zb = max(P["z_floor"] - 0.012, fuselage_z_bot_at(y) + 0.042)
        zt = fuselage_z_top_at(y) - 0.015
        hw_bot = fuselage_inner_half_width_at(y, zb, wall_margin=0.040)
        hw_mid = fuselage_inner_half_width_at(y, 0.5 * (zb + zt), wall_margin=0.032)
        hw_top = fuselage_inner_half_width_at(y, zt, wall_margin=0.028)
        # U-shaped cabin interior liner (open across top)
        ring = [
            (-hw_top, y, zt),
            (-hw_mid, y, 0.5 * (zb + zt)),
            (-hw_bot, y, zb + 0.025),
            (-hw_bot * 0.78, y, zb),
            ( 0.0,           y, zb),
            ( hw_bot * 0.78, y, zb),
            ( hw_bot, y, zb + 0.025),
            ( hw_mid, y, 0.5 * (zb + zt)),
            ( hw_top, y, zt),
        ]
        tub_rings.append(ring)
    loft_rings(bm_tub, tub_rings, closed_ring=False, cap_start=False, cap_end=False)

    # Contoured forward firewall & aft cabin bulkhead strictly fitted to fuselage inner contour
    for y_bk, z_lo, z_hi in ((0.95, P["z_floor"], 0.24), (-1.18, P["z_floor"] + 0.02, 0.36)):
        hw_b = fuselage_inner_half_width_at(y_bk, 0.5 * (z_lo + z_hi), wall_margin=0.045)
        add_beveled_box(bm_tub, (0.0, y_bk, 0.5 * (z_lo + z_hi)), (hw_b * 1.85, 0.028, z_hi - z_lo), bevel=0.005, segments=2)

    # Sculpted cabin side armrests & recessed map pockets (seated cleanly inside side liner)
    for side in (-1.0, 1.0):
        hw_arm = fuselage_inner_half_width_at(0.0, -0.04, wall_margin=0.035)
        add_beveled_box(bm_tub, (side * (hw_arm - 0.038), -0.02, -0.035), (0.072, 0.70, 0.042), bevel=0.010, segments=3)
        add_beveled_box(bm_tub, (side * (hw_arm - 0.028), 0.14, -0.180), (0.038, 0.34, 0.130), bevel=0.006, segments=2)
        add_beveled_box(bm_tub, (side * (hw_arm - 0.046), 0.14, -0.118), (0.014, 0.32, 0.016), bevel=0.004, segments=2)

    # Smooth beveled center console tunnel
    add_beveled_box(bm_tub, (0.0, 0.05, -0.235), (0.168, 1.34, 0.215), bevel=0.014, segments=3)
    add_beveled_box(bm_tub, (0.0, 0.33, -0.138), (0.158, 0.42, 0.068), bevel=0.010, segments=3, rot_x_deg=-9.0)
    objs.append(finalize_bm(bm_tub, "Cockpit_Tub_Armrests", col, mats["cockpit_charcoal"], smooth=True, sharp_angle_deg=42.0, uv_scale=4.0))

    # 2. Recessed Slotted FADEC Throttle Quadrant Plate, Trim Wheel, Flap Switch & Circuit Breaker Subpanel
    bm_quad = bmesh.new()
    # Raised anodized quadrant bezel plate w/ recessed dark lever slot (left + right rails)
    add_beveled_box(bm_quad, (-0.036, 0.34, -0.098), (0.056, 0.24, 0.012), bevel=0.003, segments=2, rot_x_deg=-9.0)
    add_beveled_box(bm_quad, ( 0.036, 0.34, -0.098), (0.056, 0.24, 0.012), bevel=0.003, segments=2, rot_x_deg=-9.0)
    add_beveled_box(bm_quad, ( 0.000, 0.455, -0.080), (0.128, 0.022, 0.012), bevel=0.003, segments=2, rot_x_deg=-9.0)
    add_beveled_box(bm_quad, ( 0.000, 0.225, -0.116), (0.128, 0.022, 0.012), bevel=0.003, segments=2, rot_x_deg=-9.0)
    # Recessed dark slot base
    add_beveled_box(bm_quad, ( 0.000, 0.34, -0.106), (0.022, 0.22, 0.008), bevel=0.001, segments=1, rot_x_deg=-9.0)

    # Knurled pitch trim wheel protruding cleanly through aft quadrant slot
    ty, tz = 0.14, -0.135
    tw_rings = [
        [(-0.014, ty + 0.064 * math.cos(2 * math.pi * i / 32), tz + 0.064 * math.sin(2 * math.pi * i / 32)) for i in range(32)],
        [( 0.014, ty + 0.064 * math.cos(2 * math.pi * i / 32), tz + 0.064 * math.sin(2 * math.pi * i / 32)) for i in range(32)],
    ]
    loft_rings(bm_quad, tw_rings, closed_ring=True, cap_start=True, cap_end=True)

    # Flap selector gated switch (UP / T/O / LDG) on starboard console shoulder
    add_beveled_box(bm_quad, (0.050, 0.43, -0.088), (0.026, 0.048, 0.012), bevel=0.003, segments=2)
    build_bishop_pipe(bm_quad, [(0.050, 0.43, -0.088), (0.050, 0.43, -0.056)], radii=0.0045, segments=10)
    add_beveled_box(bm_quad, (0.050, 0.43, -0.050), (0.030, 0.012, 0.014), bevel=0.003, segments=2)

    # Circuit Breaker Subpanel (strictly inside right cabin width: x in [0.095, 0.345] < hw 0.44 m!)
    py = P["panel_y"]
    add_beveled_box(bm_quad, (0.220, py - 0.006, -0.112), (0.275, 0.014, 0.072), bevel=0.003, segments=2)
    for row in range(2):
        for col_i in range(8):
            bx = 0.105 + col_i * 0.032
            bz = -0.096 - row * 0.030
            build_bishop_pipe(bm_quad, [(bx, py - 0.010, bz), (bx, py - 0.028, bz)], radii=0.0052, segments=10)
    objs.append(finalize_bm(bm_quad, "Cockpit_Console_Hardware", col, mats["dark_metal"], smooth=True, sharp_angle_deg=38.0))

    # Red fuel selector valve on aft console + silver friction lock nut
    bm_fuelv = bmesh.new()
    build_bishop_pipe(bm_fuelv, [(0.0, -0.08, -0.128), (0.0, -0.08, -0.098)], radii=0.014, segments=16)
    add_beveled_box(bm_fuelv, (0.0, -0.065, -0.094), (0.012, 0.054, 0.012), bevel=0.003, segments=2)
    objs.append(finalize_bm(bm_fuelv, "Cockpit_Fuel_Selector", col, mats["safety_red"], smooth=True, sharp_angle_deg=40.0))

    # 3. Movable Sculpted FADEC `throttle_lever` (replaces v1 plumbing T-pipe!)
    tx, ty0, tz0 = P["throttle_x"], P["throttle_y"], P["throttle_z_base"]
    bm_thr = bmesh.new()
    # Tapered anodized angled lever arm
    arm_pts = [(tx, ty0, tz0), (tx, ty0 + 0.010, tz0 + 0.065), (tx, ty0 + 0.025, tz0 + 0.135)]
    build_bishop_pipe(bm_thr, arm_pts, radii=[0.008, 0.0075, 0.0065], segments=16)
    # Ergonomic contoured palm T-grip (wider in center, tapered toward ends)
    grip_x = [-0.042, -0.036, -0.018, 0.0, 0.018, 0.036, 0.042]
    grip_r = [ 0.008,  0.013,  0.0155, 0.0165, 0.0155, 0.013, 0.008]
    g_rings = [
        [(tx + gx, ty0 + 0.025 + gr * 1.15 * math.cos(2 * math.pi * i / 20), tz0 + 0.142 + gr * 0.90 * math.sin(2 * math.pi * i / 20)) for i in range(20)]
        for gx, gr in zip(grip_x, grip_r)
    ]
    loft_rings(bm_thr, g_rings, closed_ring=True, cap_start=True, cap_end=True)
    obj_thr = finalize_bm(bm_thr, "throttle_lever", col, mats["rubber_seal"], smooth=True, sharp_angle_deg=45.0)
    piv_thr = rebase_object_to_frame(obj_thr, (tx, ty0, tz0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), col=col, pivot_name="pivot_throttle_lever")

    # Brushed stainless end caps & collar on throttle grip (child of throttle_lever)
    bm_tc = bmesh.new()
    for sx in (-0.041, 0.041):
        build_bishop_pipe(bm_tc, [(tx + sx, ty0 + 0.025, tz0 + 0.142), (tx + sx + (0.005 if sx > 0 else -0.005), ty0 + 0.025, tz0 + 0.142)], radii=0.010, segments=16)
    build_bishop_pipe(bm_tc, [(tx, ty0 + 0.018, tz0 + 0.110), (tx, ty0 + 0.022, tz0 + 0.124)], radii=0.0095, segments=14)
    obj_tc = finalize_bm(bm_tc, "Throttle_Stainless_Caps", col, mats["stainless"], smooth=True, sharp_angle_deg=42.0)
    rebase_object_to_frame(obj_tc, (tx, ty0, tz0))
    obj_tc.parent = obj_thr
    obj_tc.location = (0.0, 0.0, 0.0)

    objs.extend([piv_thr, obj_thr, obj_tc])
    return objs


def _build_ergonomic_seats_and_harnesses(col: bpy.types.Collection, mats: dict) -> list[bpy.types.Object]:
    objs = []
    bm_seats = bmesh.new()
    bm_harn = bmesh.new()
    bm_buck = bmesh.new()

    for side in (-1.0, 1.0):
        sx = side * P["seat_x"]
        sy = P["seat_y"]
        sz = P["seat_z"]

        profile_pts = [
            ( 0.25,  0.036, 0.40, 0.034),
            ( 0.14,  0.012, 0.41, 0.040),
            ( 0.02,  0.000, 0.41, 0.046),
            (-0.12,  0.018, 0.41, 0.054),
            (-0.20,  0.120, 0.40, 0.060),
            (-0.26,  0.240, 0.39, 0.058),
            (-0.31,  0.370, 0.38, 0.050),
            (-0.36,  0.500, 0.33, 0.028),
            (-0.39,  0.600, 0.23, 0.012),
            (-0.40,  0.655, 0.17, 0.004),
        ]
        rings = []
        n_w = 24
        for dy, dz, w, bol in profile_pts:
            ring = []
            for i in range(n_w):
                ang = 2.0 * math.pi * i / n_w
                ca, sa = math.cos(ang), math.sin(ang)
                px = sx + 0.5 * w * ca
                if sa >= 0.0:
                    bolster = bol * (ca * ca)
                    py = sy + dy + 0.034 + bolster
                    pz = sz + dz + 0.022 * (1.0 - abs(ca)) + 0.024 * bolster
                else:
                    py = sy + dy - 0.036 * abs(sa)
                    pz = sz + dz - 0.026 * abs(sa)
                ring.append((px, py, pz))
            rings.append(ring)
        loft_rings(bm_seats, rings, closed_ring=True, cap_start=True, cap_end=True)

        # 4-point dark fabric harness (smooth curved shoulder + lap straps)
        for sh_side in (-1.0, 1.0):
            strap_pts = resample_catmull_rom([
                (sx + sh_side * 0.092, sy - 0.35, sz + 0.50),
                (sx + sh_side * 0.092, sy - 0.25, sz + 0.35),
                (sx + sh_side * 0.078, sy - 0.15, sz + 0.19),
                (sx + sh_side * 0.032, sy - 0.05, sz + 0.075),
            ], subdivisions=3)
            s_rings = [[
                (sp[0] - 0.020, sp[1] + 0.005, sp[2] + 0.004),
                (sp[0] + 0.020, sp[1] + 0.005, sp[2] + 0.004),
                (sp[0] + 0.020, sp[1] - 0.004, sp[2] - 0.004),
                (sp[0] - 0.020, sp[1] - 0.004, sp[2] - 0.004),
            ] for sp in strap_pts]
            loft_rings(bm_harn, s_rings, closed_ring=True, cap_start=True, cap_end=True)

            lap_pts = resample_catmull_rom([
                (sx + sh_side * 0.180, sy - 0.06, sz + 0.032),
                (sx + sh_side * 0.095, sy - 0.02, sz + 0.068),
                (sx + sh_side * 0.025, sy - 0.03, sz + 0.072),
            ], subdivisions=3)
            l_rings = [[
                (lp[0], lp[1] + 0.018, lp[2] + 0.004),
                (lp[0], lp[1] - 0.018, lp[2] + 0.004),
                (lp[0], lp[1] - 0.018, lp[2] - 0.004),
                (lp[0], lp[1] + 0.018, lp[2] - 0.004),
            ] for lp in lap_pts]
            loft_rings(bm_harn, l_rings, closed_ring=True, cap_start=True, cap_end=True)

        # Brushed stainless quick-release buckle
        build_bishop_pipe(bm_buck, [(sx, sy - 0.036, sz + 0.072), (sx, sy - 0.016, sz + 0.072)], radii=0.024, segments=20)

    objs.append(finalize_bm(bm_seats, "Cockpit_Bucket_Seats", col, mats["cockpit_charcoal"], smooth=True, sharp_angle_deg=48.0, uv_scale=4.0))
    objs.append(finalize_bm(bm_harn, "Cockpit_Harnesses_4Pt", col, mats["harness"], smooth=True, sharp_angle_deg=45.0))
    objs.append(finalize_bm(bm_buck, "Cockpit_Harness_Buckles", col, mats["stainless"], smooth=True, sharp_angle_deg=40.0))
    return objs


def _build_g1000_panel_and_glareshield(col: bpy.types.Collection, mats: dict) -> list[bpy.types.Object]:
    """
    Smooth 36-segment curved matte leather glare shield sealed flush to the windshield base,
    contoured fuselage-fitted instrument panel (ZERO black side gaps!), beveled G1000 bezels,
    dual-concentric rotary knobs, backlit standby gauges, and clean UV PFD/MFD quads.
    """
    objs = []
    py = P["panel_y"]
    gz = P["glare_z"]

    # 1. Smooth 36-Segment Leather Glare Shield extending cleanly forward to windshield sill (y=0.93)
    bm_gs = bmesh.new()
    n_arc = 36
    gs_stations = [
        (0.26, -0.012, 0.018),   # Forward lip meeting windshield base at y=0.91
        (0.16,  0.006, 0.022),
        (0.05,  0.015, 0.024),
        (-0.04, 0.010, 0.022),
        (-0.10, -0.002, 0.018),  # Rounded overhanging eyebrow lip
        (-0.115, -0.010, 0.010),
    ]
    gs_rings = []
    for y_off, z_off, thick in gs_stations:
        hw = fuselage_inner_half_width_at(py + y_off, gz + z_off - 0.02, wall_margin=0.012)
        ring = []
        for i in range(n_arc + 1):
            t = -1.0 + 2.0 * i / n_arc
            px = t * hw
            pz = gz + z_off - 0.036 * (t * t)
            ring.append((px, py + y_off, pz))
        for i in range(n_arc, -1, -1):
            t = -1.0 + 2.0 * i / n_arc
            px = t * hw
            pz = gz + z_off - 0.036 * (t * t) - thick
            ring.append((px, py + y_off, pz))
        gs_rings.append(ring)
    loft_rings(bm_gs, gs_rings, closed_ring=True, cap_start=True, cap_end=True)
    objs.append(finalize_bm(bm_gs, "Cockpit_Glare_Shield", col, mats["glare_shield"], smooth=True, sharp_angle_deg=44.0, uv_scale=4.0))

    # 2. Contoured Fuselage-Fitted Instrument Panel Fascia (curves neatly to cabin sidewalls -> ZERO side gaps!)
    bm_pan = bmesh.new()
    z_pan_vals = [-0.155, -0.090, -0.020, 0.055, 0.130, 0.195]
    pan_front, pan_back = [], []
    # Build as lofted contoured slab spanning left-to-right inner fuselage width at every Z
    p_rings = []
    for dy_p in (0.002, 0.048):
        ring = []
        # Bottom edge left -> right, then up right wall, across top arch, down left wall
        hw_b = fuselage_inner_half_width_at(py + dy_p, z_pan_vals[0], wall_margin=0.015)
        for i in range(7):
            x = -hw_b + 2.0 * hw_b * i / 6.0
            ring.append((x, py + dy_p, z_pan_vals[0]))
        for zv in z_pan_vals[1:]:
            hw = fuselage_inner_half_width_at(py + dy_p, zv, wall_margin=0.015)
            ring.append((hw, py + dy_p, zv))
        hw_t = fuselage_inner_half_width_at(py + dy_p, z_pan_vals[-1], wall_margin=0.015)
        for i in range(5, -1, -1):
            x = -hw_t + 2.0 * hw_t * i / 6.0
            t = x / max(0.01, hw_t)
            ring.append((x, py + dy_p, gz - 0.015 - 0.034 * (t * t)))
        for zv in reversed(z_pan_vals[1:-1]):
            hw = fuselage_inner_half_width_at(py + dy_p, zv, wall_margin=0.015)
            ring.append((-hw, py + dy_p, zv))
        p_rings.append(ring)
    loft_rings(bm_pan, p_rings, closed_ring=True, cap_start=True, cap_end=True)
    objs.append(finalize_bm(bm_pan, "Cockpit_Instrument_Panel", col, mats["cockpit_charcoal"], smooth=True, sharp_angle_deg=35.0, uv_scale=4.0))

    # 3. Dual Recessed Beveled G1000 Display Bezel Frames + Dual-Concentric Knobs + Backlit Standby Gauges
    bm_bez = bmesh.new()
    bm_knobs = bmesh.new()
    bm_dial = bmesh.new()
    scr_w, scr_h = 0.232, 0.162
    bez_t = 0.022

    for cx, scr_name, scr_mat in ((-0.252, "screen_pfd_glass", mats["g1000_pfd"]), (0.252, "screen_mfd_glass", mats["g1000_mfd"])):
        cz = 0.068
        # Chamfered anodized 4-sided bezel frame
        add_beveled_box(bm_bez, (cx, py - 0.008, cz + 0.5 * scr_h + 0.5 * bez_t), (scr_w + 2 * bez_t, 0.022, bez_t), bevel=0.0025, segments=2)
        add_beveled_box(bm_bez, (cx, py - 0.008, cz - 0.5 * scr_h - 0.5 * bez_t), (scr_w + 2 * bez_t, 0.022, bez_t), bevel=0.0025, segments=2)
        add_beveled_box(bm_bez, (cx - 0.5 * scr_w - 0.5 * bez_t, py - 0.008, cz), (bez_t, 0.022, scr_h), bevel=0.0025, segments=2)
        add_beveled_box(bm_bez, (cx + 0.5 * scr_w + 0.5 * bez_t, py - 0.008, cz), (bez_t, 0.022, scr_h), bevel=0.0025, segments=2)

        # 12 physical beveled bottom softkeys
        for k in range(12):
            kx = cx - 0.45 * scr_w + (0.90 * scr_w) * k / 11.0
            add_beveled_box(bm_knobs, (kx, py - 0.020, cz - 0.5 * scr_h - 0.5 * bez_t), (0.011, 0.008, 0.0065), bevel=0.0012, segments=1)
        # Dual-concentric rotary encoders (outer + inner stepped knobs)
        for kx_side in (-1.0, 1.0):
            for kz_off in (0.056, 0.004, -0.050):
                bx = cx + kx_side * (0.5 * scr_w + 0.5 * bez_t)
                build_bishop_pipe(bm_knobs, [(bx, py - 0.014, cz + kz_off), (bx, py - 0.026, cz + kz_off)], radii=0.0088, segments=16)
                build_bishop_pipe(bm_knobs, [(bx, py - 0.025, cz + kz_off), (bx, py - 0.036, cz + kz_off)], radii=0.0056, segments=16)

        # Clean UV-mapped Display Quad (facing -Y toward VR pilot eye, UV [0,1]x[0,1])
        bm_scr = bmesh.new()
        uv_layer = bm_scr.loops.layers.uv.verify()
        sy_scr = py - 0.002
        v0 = bm_scr.verts.new((cx - 0.5 * scr_w, sy_scr, cz - 0.5 * scr_h))
        v1 = bm_scr.verts.new((cx + 0.5 * scr_w, sy_scr, cz - 0.5 * scr_h))
        v2 = bm_scr.verts.new((cx + 0.5 * scr_w, sy_scr, cz + 0.5 * scr_h))
        v3 = bm_scr.verts.new((cx - 0.5 * scr_w, sy_scr, cz + 0.5 * scr_h))
        f = bm_scr.faces.new((v0, v1, v2, v3))
        f.loops[0][uv_layer].uv = (0.0, 0.0)
        f.loops[1][uv_layer].uv = (1.0, 0.0)
        f.loops[2][uv_layer].uv = (1.0, 1.0)
        f.loops[3][uv_layer].uv = (0.0, 1.0)
        objs.append(finalize_bm(bm_scr, scr_name, col, scr_mat, smooth=False, sharp_angle_deg=None, recalc_normals=False, uv_scale=None))

    # Center GMA 1347 audio panel + 3 backlit round standby backup instruments (ASI, AI, ALT)
    add_beveled_box(bm_bez, (0.0, py - 0.007, 0.068), (0.092, 0.018, 0.204), bevel=0.0025, segments=2)
    for gz_b in (0.132, 0.068, 0.004):
        build_bishop_pipe(bm_knobs, [(0.0, py - 0.010, gz_b), (0.0, py - 0.023, gz_b)], radii=0.024, segments=24, hollow_inner_ratio=0.80)
        # Backlit circular dial disc inside bezel
        build_bishop_pipe(bm_dial, [(0.0, py - 0.011, gz_b), (0.0, py - 0.014, gz_b)], radii=0.0195, segments=24)

    objs.append(finalize_bm(bm_bez, "Cockpit_G1000_Bezels", col, mats["dark_metal"], smooth=True, sharp_angle_deg=38.0))
    objs.append(finalize_bm(bm_knobs, "Cockpit_G1000_Knobs_Softkeys", col, mats["rubber_seal"], smooth=True, sharp_angle_deg=42.0))
    objs.append(finalize_bm(bm_dial, "Cockpit_Standby_Dials", col, mats["standby_dial"], smooth=True, sharp_angle_deg=45.0))
    return objs


def _build_sticks_and_pedals(col: bpy.types.Collection, mats: dict) -> list[bpy.types.Object]:
    """Sculpted ergonomic aviation pistol-grip dual control sticks (ZERO Minecraft cubes!) + dual rudder pedals."""
    objs = []

    for side, name, piv_name in ((-1.0, "control_stick", "pivot_control_stick"), (1.0, "control_stick_copilot", "pivot_control_stick_copilot")):
        sx = side * P["stick_x"]
        sy = P["stick_y"]
        sz = P["stick_z_base"]

        # 1. Lower curved steel stick shaft (smooth Catmull-Rom)
        bm_shaft = bmesh.new()
        shaft_pts = resample_catmull_rom([
            (sx, sy,        sz),
            (sx, sy - 0.02, sz + 0.11),
            (sx, sy - 0.08, sz + 0.23),
            (sx, sy - 0.11, sz + 0.31),
        ], subdivisions=4)
        build_bishop_pipe(bm_shaft, shaft_pts, radii=0.0105, segments=18)

        # 2. Ergonomic Sculpted Aviation Pistol Grip (palm swell, contoured finger grooves, angled thumb crown)
        # Lofted along 12 stations from grip collar (z+0.305) to rounded crown (z+0.455)
        grip_specs = [
            # (dy_from_sy, dz_from_sz, rx, ry, lean_y)
            (-0.110, 0.305, 0.013, 0.014,  0.000),   # Base metal collar transition
            (-0.109, 0.320, 0.016, 0.019,  0.002),   # Lower pinky flare
            (-0.107, 0.338, 0.015, 0.018,  0.001),   # Finger groove 1
            (-0.105, 0.354, 0.017, 0.021,  0.003),   # Ridge 1
            (-0.103, 0.370, 0.016, 0.019,  0.002),   # Finger groove 2
            (-0.101, 0.386, 0.018, 0.022,  0.004),   # Palm swell peak
            (-0.099, 0.402, 0.016, 0.020,  0.002),   # Index finger groove
            (-0.097, 0.418, 0.018, 0.023,  0.003),   # Upper thumb neck
            (-0.094, 0.434, 0.021, 0.026, -0.002),   # Flared hat-switch head
            (-0.091, 0.448, 0.019, 0.023, -0.004),   # Crown bevel
            (-0.089, 0.456, 0.011, 0.013, -0.005),   # Rounded dome top
        ]
        n_g = 24
        g_rings = []
        for dy, dz, rx, ry, lean in grip_specs:
            ring = []
            for i in range(n_g):
                a = 2.0 * math.pi * i / n_g
                ca, sa = math.cos(a), math.sin(a)
                # Subtle front finger ridge + rear palm swell asymmetry
                px = sx + rx * ca
                py = sy + dy + ry * sa + (lean if sa > 0 else -lean * 0.5)
                pz = sz + dz + 0.003 * sa
                ring.append((px, py, pz))
            g_rings.append(ring)
        loft_rings(bm_shaft, g_rings, closed_ring=True, cap_start=True, cap_end=True)

        # Front index-finger PTT trigger paddle
        add_beveled_box(bm_shaft, (sx, sy - 0.078, sz + 0.406), (0.008, 0.016, 0.020), bevel=0.002, segments=2, rot_x_deg=-15.0)

        obj_st = finalize_bm(bm_shaft, name, col, mats["rubber_seal"], smooth=True, sharp_angle_deg=48.0, uv_scale=8.0)
        piv = rebase_object_to_frame(obj_st, (sx, sy, sz), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), col=col, pivot_name=piv_name)

        # Recessed 4-way castle trim hat + subtle red autopilot disconnect button on angled top face
        bm_hat = bmesh.new()
        build_bishop_pipe(bm_hat, [(sx, sy - 0.092, sz + 0.454), (sx, sy - 0.090, sz + 0.464)], radii=[0.004, 0.0085], segments=16)
        obj_hat = finalize_bm(bm_hat, f"{name}_TrimHat", col, mats["dark_metal"], smooth=True, sharp_angle_deg=40.0)
        rebase_object_to_frame(obj_hat, (sx, sy, sz))
        obj_hat.parent = obj_st
        obj_hat.location = (0.0, 0.0, 0.0)

        bm_ap = bmesh.new()
        build_bishop_pipe(bm_ap, [(sx + side * 0.011, sy - 0.104, sz + 0.448), (sx + side * 0.013, sy - 0.108, sz + 0.452)], radii=0.0042, segments=12)
        obj_ap = finalize_bm(bm_ap, f"{name}_APDisconnect", col, mats["safety_red"], smooth=True, sharp_angle_deg=40.0)
        rebase_object_to_frame(obj_ap, (sx, sy, sz))
        obj_ap.parent = obj_st
        obj_ap.location = (0.0, 0.0, 0.0)

        # Multi-pleat accordion leather gimbal floor boot
        bm_boot = bmesh.new()
        b_specs = [(0.048, -0.010), (0.042, 0.008), (0.045, 0.022), (0.034, 0.036), (0.036, 0.048), (0.024, 0.062), (0.016, 0.074)]
        b_rings = [[(sx + br * math.cos(2 * math.pi * i / 20), sy + br * math.sin(2 * math.pi * i / 20), sz + bz) for i in range(20)] for br, bz in b_specs]
        loft_rings(bm_boot, b_rings, closed_ring=True, cap_start=True, cap_end=True)
        objs.extend([piv, obj_st, obj_hat, obj_ap, finalize_bm(bm_boot, f"{name}_FloorBoot", col, mats["cockpit_charcoal"], smooth=True, sharp_angle_deg=45.0)])

    # 2. Dual Machined Rudder Pedals w/ Toe-Brake Ribs
    bm_ped = bmesh.new()
    py_p, pz_p = P["pedal_y"], P["pedal_z"]
    for side in (-1.0, 1.0):
        base_x = side * P["seat_x"]
        for foot in (-0.102, 0.102):
            px = base_x + foot
            build_bishop_pipe(bm_ped, [(px, py_p + 0.08, pz_p - 0.10), (px, py_p, pz_p + 0.05)], radii=0.008, segments=12)
            add_beveled_box(bm_ped, (px, py_p - 0.008, pz_p + 0.045), (0.070, 0.012, 0.132), bevel=0.003, segments=2, rot_x_deg=18.0)
        build_bishop_pipe(bm_ped, [(base_x - 0.115, py_p + 0.08, pz_p - 0.10), (base_x + 0.115, py_p + 0.08, pz_p - 0.10)], radii=0.010, segments=12)
    objs.append(finalize_bm(bm_ped, "Cockpit_Rudder_Pedals", col, mats["stainless"], smooth=True, sharp_angle_deg=38.0))
    return objs


def _build_bubble_canopy(col: bpy.types.Collection, mats: dict) -> list[bpy.types.Object]:
    """
    Razor-flush wrap-around frameless DA40 NG bubble canopy:
    - Slim composite perimeter frame (11 mm low-profile oval rail instead of chunky 20 mm white hose!)
    - High-res 36x28 smooth single-sheet transparent `canopy_glass` with outward normals
    - Flush dark rubber gasket seal + delicate stainless grab handles.
    """
    objs = []
    y_f = P["y_canopy_front"]
    y_r = P["y_canopy_rear"]
    hinge_pt = (0.0, y_f, fuselage_z_top_at(y_f) + 0.025)

    y_stations = [y_f - (y_f - y_r) * k / 28.0 for k in range(29)]
    n_arc = 32

    # 1. Single-Sheet Frameless Bubble Canopy Glass (`canopy_glass`)
    bm_glass = bmesh.new()
    glass_rings = []
    for y in y_stations:
        hw = fuselage_half_width_at(y)
        zt = canopy_z_top_at(y)
        zs = fuselage_z_top_at(y)
        ring = []
        for i in range(n_arc + 1):
            th = math.pi * (0.03 + 0.94 * i / n_arc)
            ct, st = math.cos(th), math.sin(th)
            px = math.copysign(abs(ct) ** 0.92, ct) * (hw - 0.005)
            pz = zs + (zt - zs) * math.pow(max(0.0, st), 0.88)
            ring.append((px, y, pz))
        glass_rings.append(ring)
    loft_rings(bm_glass, glass_rings, closed_ring=False, cap_start=False, cap_end=False)
    orient_normals_away_from(bm_glass, (0.0, -0.15, -0.15))
    obj_glass = finalize_bm(bm_glass, "canopy_glass", col, mats["canopy_glass"], smooth=True, sharp_angle_deg=None, recalc_normals=False, uv_scale=1.0)

    # 2. Razor-Flush Low-Profile Composite Perimeter Frame (`canopy_front`)
    bm_frame = bmesh.new()
    for side in (-1.0, 1.0):
        rail_path = [(side * (fuselage_half_width_at(y) - 0.007), y, fuselage_z_top_at(y) + 0.008) for y in y_stations]
        build_bishop_pipe(bm_frame, rail_path, radii=0.011, segments=14)
    # Slim flush forward & aft structural canopy arches
    for y_arch, r_arch in ((y_f - 0.012, 0.012), (y_r + 0.015, 0.014)):
        hw = fuselage_half_width_at(y_arch) - 0.007
        zt = canopy_z_top_at(y_arch)
        zs = fuselage_z_top_at(y_arch) + 0.006
        arch_pts = [
            (
                math.copysign(abs(math.cos(th)) ** 0.92, math.cos(th)) * hw,
                y_arch,
                zs + (zt - zs) * math.pow(max(0.0, math.sin(th)), 0.88),
            )
            for th in [math.pi * (0.03 + 0.94 * i / 24) for i in range(25)]
        ]
        build_bishop_pipe(bm_frame, arch_pts, radii=r_arch, segments=14)

    obj_canopy = finalize_bm(bm_frame, "canopy_front", col, mats["pearl_white"], smooth=True, sharp_angle_deg=48.0)
    piv_can = rebase_object_to_frame(obj_canopy, hinge_pt, (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), col=col, pivot_name="pivot_canopy_front")

    rebase_object_to_frame(obj_glass, hinge_pt)
    obj_glass.parent = obj_canopy
    obj_glass.location = (0.0, 0.0, 0.0)

    # 3. Subtle Dark Rubber Perimeter Seal + Dark Frit Sill Trim (child of canopy_front)
    bm_seal = bmesh.new()
    for side in (-1.0, 1.0):
        seal_path = [(side * (fuselage_half_width_at(y) - 0.002), y, fuselage_z_top_at(y) + 0.001) for y in y_stations]
        build_bishop_pipe(bm_seal, seal_path, radii=0.0065, segments=12)
    obj_seal = finalize_bm(bm_seal, "Canopy_Rubber_Seal", col, mats["rubber_seal"], smooth=True, sharp_angle_deg=45.0)
    rebase_object_to_frame(obj_seal, hinge_pt)
    obj_seal.parent = obj_canopy
    obj_seal.location = (0.0, 0.0, 0.0)

    # 4. Delicate Stainless Exterior & Interior Canopy Grab Handles (child of canopy_front)
    bm_grab = bmesh.new()
    for side in (-1.0, 1.0):
        yg = -0.58
        hw = fuselage_half_width_at(yg)
        zg = fuselage_z_top_at(yg) + 0.042
        build_bishop_pipe(bm_grab, [
            (side * (hw - 0.012), yg + 0.040, zg),
            (side * (hw + 0.014), yg + 0.036, zg),
            (side * (hw + 0.014), yg - 0.036, zg),
            (side * (hw - 0.012), yg - 0.040, zg),
        ], radii=0.0045, segments=12)
        build_bishop_pipe(bm_grab, [
            (side * (hw - 0.028), yg + 0.040, zg + 0.035),
            (side * (hw - 0.056), yg + 0.036, zg + 0.035),
            (side * (hw - 0.056), yg - 0.036, zg + 0.035),
            (side * (hw - 0.028), yg - 0.040, zg + 0.035),
        ], radii=0.0042, segments=12)
    obj_grab = finalize_bm(bm_grab, "Canopy_Grab_Handles", col, mats["stainless"], smooth=True, sharp_angle_deg=45.0)
    rebase_object_to_frame(obj_grab, hinge_pt)
    obj_grab.parent = obj_canopy
    obj_grab.location = (0.0, 0.0, 0.0)

    objs.extend([piv_can, obj_canopy, obj_glass, obj_seal, obj_grab])
    return objs


def build_cockpit_canopy(mats: dict) -> list[bpy.types.Object]:
    col = ensure_collection("04_Cockpit_Canopy")
    objs = _build_cockpit_tub_and_console(col, mats)
    objs.extend(_build_ergonomic_seats_and_harnesses(col, mats))
    objs.extend(_build_g1000_panel_and_glareshield(col, mats))
    objs.extend(_build_sticks_and_pedals(col, mats))
    objs.extend(_build_bubble_canopy(col, mats))
    return objs
