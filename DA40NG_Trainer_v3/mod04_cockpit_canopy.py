"""
mod04_cockpit_canopy.py (v3 True 4-Seat Diamond DA40 NG VR Cockpit & Canopy) -
- Full dark upholstered Cockpit_Interior_Liner (including inner B-pillar trim & rear headliner)
  eliminating 100% of white exterior paint bleed inside VR!
- Superellipse-contoured forward firewall & rear baggage bulkhead (ZERO rectangular corner bleed-through!)
- Hero G1000 NXi panel: PFD + GMA 1347 audio panel w/ illuminated mic buttons + MFD + 3 backlit
  standby gauges (ASI, AI, ALT) w/ real dial textures + lower rocker switch bank + starter key +
  guarded red Engine Master + panel flap switch + magnetic whiskey compass + defrost vents.
- Slender authentic DA40 tubular curved dual control sticks + refined leather pistol grip + accordion boot.
- 4 sculpted aviation seats (2 front + 2 rear passenger bench) w/ twin-post chrome headrests & 4-pt harnesses.
- Single continuous closed perimeter canopy_front frame (ZERO detached floating pipes!), crystal-clear
  tinted canopy_glass, and flush glazed rear teardrop passenger side windows w/ ceramic frit borders.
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
    fuselage_surface_point,
    fuselage_z_bot_at,
    fuselage_z_top_at,
)


def _is_front_canopy_cut(y: float, z: float) -> bool:
    return (P["y_bpillar_front"] < y < P["y_canopy_front"]) and (z > fuselage_z_top_at(y) + 0.008)


def _is_rear_win_cut(y: float, x: float, z: float) -> bool:
    y0, y1 = P["y_bpillar_rear"], P["y_rear_win_rear"]
    if not (y1 < y < y0):
        return False
    t = (y0 - y) / (y0 - y1)
    hw = fuselage_half_width_at(y)
    z_bot = fuselage_z_top_at(y) + 0.018 + 0.080 * (t ** 1.6)
    z_top = canopy_z_top_at(y) - 0.055 - 0.040 * (t ** 1.3)
    return (z_top > z_bot + 0.03) and (z_bot < z < z_top) and (abs(x) > hw * 0.34)


def _build_contoured_bulkhead(bm: bmesh.types.BMesh, y_pos: float, z_min: float, z_max: float, thickness: float = 0.020) -> None:
    """Build a curved superellipse bulkhead strictly inset inside fuselage OML -> ZERO corner poke-through!"""
    n_pts = 32
    rings = []
    for dy in (-0.5 * thickness, 0.5 * thickness):
        y = y_pos + dy
        zb = max(z_min, fuselage_z_bot_at(y) + 0.032)
        zt = min(z_max, canopy_z_top_at(y) - 0.025)
        zc = 0.5 * (zt + zb)
        hz = max(0.02, 0.5 * (zt - zb))
        ring = []
        for i in range(n_pts):
            th = 2.0 * math.pi * i / n_pts
            pz = zc + math.sin(th) * hz
            hw = fuselage_inner_half_width_at(y, pz, wall_margin=0.024)
            px = math.cos(th) * hw
            ring.append((px, y, pz))
        rings.append(ring)
    loft_rings(bm, rings, closed_ring=True, cap_start=True, cap_end=True)


def _build_interior_liner_and_console(col: bpy.types.Collection, mats: dict) -> list[bpy.types.Object]:
    objs = []

    # 1. Complete Dark Upholstered 4-Seat Cabin Interior Liner (including B-pillar inner trim & rear headliner!)
    # Inset by 16 mm inside Fuselage_Monocoque so it mates seamlessly with the fuselage rim return flanges!
    bm_liner = bmesh.new()
    y_liner = [
        1.02, 0.96, 0.88, 0.76, 0.62, 0.46, 0.28, 0.10, -0.08, -0.26, -0.42, -0.52,
        -0.60, -0.68, -0.84, -1.00, -1.16, -1.32, -1.44, -1.52, -1.60,
    ]
    n_seg = 48
    vert_rings = []
    coord_rings = []
    for y in y_liner:
        c_ring = []
        for i in range(n_seg):
            th = 2.0 * math.pi * i / n_seg
            px, py, pz = fuselage_surface_point(y, th, use_canopy_oml=True)
            # Inset radially toward cabin centerline (0, y, -0.05) by 16 mm
            inward = (Vector((0.0, y, -0.05)) - Vector((px, py, pz))).normalized() * 0.016
            pt = Vector((px, py, pz)) + inward
            # Flatten bottom slightly into cabin floorpan at z_floor
            if pt.z < P["z_floor"]:
                pt.z = P["z_floor"]
            c_ring.append(tuple(pt))
        coord_rings.append(c_ring)
        vert_rings.append([bm_liner.verts.new(p) for p in c_ring])

    for r in range(len(y_liner) - 1):
        y_mid = 0.5 * (y_liner[r] + y_liner[r + 1])
        for i in range(n_seg):
            j = (i + 1) % n_seg
            p00, p01 = coord_rings[r][i], coord_rings[r][j]
            p10, p11 = coord_rings[r + 1][i], coord_rings[r + 1][j]
            xc = 0.25 * (p00[0] + p01[0] + p10[0] + p11[0])
            zc = 0.25 * (p00[2] + p01[2] + p10[2] + p11[2])
            if _is_front_canopy_cut(y_mid, zc) or _is_rear_win_cut(y_mid, xc, zc):
                continue
            try:
                # Reverse winding so interior liner normals face INWARD toward the VR pilot!
                bm_liner.faces.new((vert_rings[r][i], vert_rings[r + 1][i], vert_rings[r + 1][j], vert_rings[r][j]))
            except ValueError:
                pass

    unused = [v for v in bm_liner.verts if len(v.link_faces) == 0]
    if unused:
        bmesh.ops.delete(bm_liner, geom=unused, context="VERTS")
    objs.append(finalize_bm(bm_liner, "Cockpit_Interior_Liner", col, mats["cockpit_liner"], smooth=True, sharp_angle_deg=44.0, recalc_normals=False, uv_scale=4.0))

    # 2. Contoured Forward Firewall, Rear Baggage Bulkhead, Armrests, Map Pockets & Full-Length Center Console
    bm_tub = bmesh.new()
    # Curved superellipse forward firewall & rear baggage bulkhead -> ZERO belly or windshield corner bleed!
    _build_contoured_bulkhead(bm_tub, 0.99, P["z_floor"], 0.26, thickness=0.022)
    _build_contoured_bulkhead(bm_tub, -1.54, P["z_floor"] + 0.02, 0.39, thickness=0.022)

    # Rear baggage floor deck behind rear seats
    add_beveled_box(bm_tub, (0.0, -1.36, -0.22), (0.68, 0.36, 0.032), bevel=0.005, segments=1)

    # Sculpted side armrests & recessed map pockets (left & right front cabin)
    for side in (-1.0, 1.0):
        hw_arm = fuselage_inner_half_width_at(0.0, -0.04, wall_margin=0.026)
        add_beveled_box(bm_tub, (side * (hw_arm - 0.036), -0.02, -0.035), (0.068, 0.68, 0.040), bevel=0.009, segments=2)
        add_beveled_box(bm_tub, (side * (hw_arm - 0.026), 0.14, -0.180), (0.036, 0.34, 0.125), bevel=0.005, segments=2)
        add_beveled_box(bm_tub, (side * (hw_arm - 0.042), 0.14, -0.120), (0.014, 0.32, 0.015), bevel=0.003, segments=1)

    # Full-length beveled center console tunnel (firewall -> rear passenger bench)
    add_beveled_box(bm_tub, (0.0, -0.14, -0.235), (0.165, 1.72, 0.210), bevel=0.013, segments=2)
    add_beveled_box(bm_tub, (0.0, 0.33, -0.138), (0.156, 0.42, 0.066), bevel=0.009, segments=2, rot_x_deg=-9.0)
    objs.append(finalize_bm(bm_tub, "Cockpit_Tub_Armrests", col, mats["cockpit_charcoal"], smooth=True, sharp_angle_deg=42.0, uv_scale=4.0))

    # 3. Recessed Slotted FADEC Quadrant, Knurled Trim Wheel & Circuit Breaker Matrix
    bm_quad = bmesh.new()
    add_beveled_box(bm_quad, (-0.036, 0.34, -0.098), (0.054, 0.24, 0.012), bevel=0.003, segments=2, rot_x_deg=-9.0)
    add_beveled_box(bm_quad, ( 0.036, 0.34, -0.098), (0.054, 0.24, 0.012), bevel=0.003, segments=2, rot_x_deg=-9.0)
    add_beveled_box(bm_quad, ( 0.000, 0.455, -0.080), (0.126, 0.022, 0.012), bevel=0.003, segments=2, rot_x_deg=-9.0)
    add_beveled_box(bm_quad, ( 0.000, 0.225, -0.116), (0.126, 0.022, 0.012), bevel=0.003, segments=2, rot_x_deg=-9.0)
    add_beveled_box(bm_quad, ( 0.000, 0.34, -0.106), (0.022, 0.22, 0.008), bevel=0.001, segments=1, rot_x_deg=-9.0)

    # Knurled pitch trim wheel
    ty, tz = 0.14, -0.135
    tw_rings = [
        [(-0.014, ty + 0.062 * math.cos(2 * math.pi * i / 28), tz + 0.062 * math.sin(2 * math.pi * i / 28)) for i in range(28)],
        [( 0.014, ty + 0.062 * math.cos(2 * math.pi * i / 28), tz + 0.062 * math.sin(2 * math.pi * i / 28)) for i in range(28)],
    ]
    loft_rings(bm_quad, tw_rings, closed_ring=True, cap_start=True, cap_end=True)

    # Circuit breaker matrix (right lower subpanel, strictly inside cabin width)
    py = P["panel_y"]
    add_beveled_box(bm_quad, (0.235, py - 0.006, -0.102), (0.265, 0.014, 0.068), bevel=0.003, segments=1)
    for row in range(2):
        for col_i in range(8):
            bx = 0.122 + col_i * 0.032
            bz = -0.086 - row * 0.028
            build_bishop_pipe(bm_quad, [(bx, py - 0.010, bz), (bx, py - 0.026, bz)], radii=0.0048, segments=8)
    objs.append(finalize_bm(bm_quad, "Cockpit_Console_Hardware", col, mats["dark_metal"], smooth=True, sharp_angle_deg=38.0))

    # Red fuel selector valve on aft console
    bm_fuelv = bmesh.new()
    build_bishop_pipe(bm_fuelv, [(0.0, -0.06, -0.128), (0.0, -0.06, -0.098)], radii=0.013, segments=14)
    add_beveled_box(bm_fuelv, (0.0, -0.045, -0.094), (0.012, 0.052, 0.012), bevel=0.003, segments=1)
    objs.append(finalize_bm(bm_fuelv, "Cockpit_Fuel_Selector", col, mats["safety_red"], smooth=True, sharp_angle_deg=40.0))

    # 4. Movable FADEC `throttle_lever` + stainless friction nut & caps
    tx, ty0, tz0 = P["throttle_x"], P["throttle_y"], P["throttle_z_base"]
    bm_thr = bmesh.new()
    build_bishop_pipe(bm_thr, [(tx, ty0, tz0), (tx, ty0 + 0.010, tz0 + 0.065), (tx, ty0 + 0.024, tz0 + 0.132)], radii=[0.0075, 0.0070, 0.0060], segments=14)
    grip_x = [-0.040, -0.034, -0.016, 0.0, 0.016, 0.034, 0.040]
    grip_r = [ 0.008,  0.0125, 0.015, 0.016, 0.015, 0.0125, 0.008]
    g_rings = [
        [(tx + gx, ty0 + 0.024 + gr * 1.12 * math.cos(2 * math.pi * i / 18), tz0 + 0.138 + gr * 0.88 * math.sin(2 * math.pi * i / 18)) for i in range(18)]
        for gx, gr in zip(grip_x, grip_r)
    ]
    loft_rings(bm_thr, g_rings, closed_ring=True, cap_start=True, cap_end=True)
    obj_thr = finalize_bm(bm_thr, "throttle_lever", col, mats["rubber_seal"], smooth=True, sharp_angle_deg=45.0)
    piv_thr = rebase_object_to_frame(obj_thr, (tx, ty0, tz0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), col=col, pivot_name="pivot_throttle_lever")

    bm_tc = bmesh.new()
    for sx in (-0.039, 0.039):
        build_bishop_pipe(bm_tc, [(tx + sx, ty0 + 0.024, tz0 + 0.138), (tx + sx + (0.005 if sx > 0 else -0.005), ty0 + 0.024, tz0 + 0.138)], radii=0.0095, segments=14)
    build_bishop_pipe(bm_tc, [(tx, ty0 + 0.016, tz0 + 0.106), (tx, ty0 + 0.020, tz0 + 0.120)], radii=0.009, segments=12)
    obj_tc = finalize_bm(bm_tc, "Throttle_Stainless_Caps", col, mats["stainless"], smooth=True, sharp_angle_deg=42.0)
    rebase_object_to_frame(obj_tc, (tx, ty0, tz0))
    obj_tc.parent = obj_thr
    obj_tc.location = (0.0, 0.0, 0.0)

    objs.extend([piv_thr, obj_thr, obj_tc])
    return objs


def _build_4_aviation_seats(col: bpy.types.Collection, mats: dict) -> list[bpy.types.Object]:
    """4 Sculpted Diamond DA40 NG seats (2 front pilot/copilot + 2 rear passenger bench) w/ twin-post chrome headrests & 4-pt harnesses."""
    objs = []
    bm_seats = bmesh.new()
    bm_posts = bmesh.new()
    bm_harn = bmesh.new()
    bm_buck = bmesh.new()

    seat_rows = [
        # (y_center, x_offset, scale_w, has_harness)
        (P["seat_y"],      P["seat_x"], 1.00, True),    # Front Pilot & Copilot
        (P["seat_rear_y"], 0.225,       0.88, True),    # Rear 2-Seat Passenger Bench
    ]

    for sy, x_off, sw, has_h in seat_rows:
        sz = P["seat_z"]
        for side in (-1.0, 1.0):
            sx = side * x_off
            # Smooth 24-seg bucket seat pan + contoured backrest (smooth cushion, separate headrest!)
            profile_pts = [
                ( 0.24,  0.036, 0.40 * sw, 0.034),
                ( 0.12,  0.010, 0.41 * sw, 0.042),
                (-0.02,  0.000, 0.41 * sw, 0.048),
                (-0.14,  0.022, 0.40 * sw, 0.056),
                (-0.22,  0.140, 0.39 * sw, 0.060),
                (-0.28,  0.270, 0.38 * sw, 0.056),
                (-0.33,  0.400, 0.36 * sw, 0.044),
                (-0.37,  0.500, 0.30 * sw, 0.020),
                (-0.38,  0.535, 0.22 * sw, 0.008),
            ]
            rings = []
            n_w = 22
            for dy, dz, w, bol in profile_pts:
                ring = []
                for i in range(n_w):
                    a = 2.0 * math.pi * i / n_w
                    ca, sa = math.cos(a), math.sin(a)
                    px = sx + 0.5 * w * ca
                    if sa >= 0.0:
                        bolster = bol * (ca * ca)
                        py = sy + dy + 0.034 + bolster
                        pz = sz + dz + 0.022 * (1.0 - abs(ca)) + 0.024 * bolster
                    else:
                        py = sy + dy - 0.034 * abs(sa)
                        pz = sz + dz - 0.024 * abs(sa)
                    ring.append((px, py, pz))
                rings.append(ring)
            loft_rings(bm_seats, rings, closed_ring=True, cap_start=True, cap_end=True)

            # Separate sculpted aviation headrest on twin chrome posts!
            for px_post in (-0.052, 0.052):
                build_bishop_pipe(bm_posts, [(sx + px_post, sy - 0.37, sz + 0.51), (sx + px_post, sy - 0.385, sz + 0.585)], radii=0.006, segments=10)
            hr_rings = [
                [(sx + rx * math.cos(2 * math.pi * i / 18), sy - 0.385 + ry * math.sin(2 * math.pi * i / 18), sz + hz) for i in range(18)]
                for hz, rx, ry in [(0.565, 0.085, 0.038), (0.610, 0.105, 0.048), (0.655, 0.095, 0.044), (0.680, 0.055, 0.026)]
            ]
            loft_rings(bm_seats, hr_rings, closed_ring=True, cap_start=True, cap_end=True)

            # 4-point dark fabric harness & brushed stainless rotary buckle
            if has_h:
                for sh_side in (-1.0, 1.0):
                    strap_pts = resample_catmull_rom([
                        (sx + sh_side * 0.085 * sw, sy - 0.36, sz + 0.49),
                        (sx + sh_side * 0.085 * sw, sy - 0.25, sz + 0.34),
                        (sx + sh_side * 0.072 * sw, sy - 0.15, sz + 0.18),
                        (sx + sh_side * 0.030 * sw, sy - 0.05, sz + 0.075),
                    ], subdivisions=2)
                    s_rings = [[
                        (sp[0] - 0.019, sp[1] + 0.005, sp[2] + 0.004),
                        (sp[0] + 0.019, sp[1] + 0.005, sp[2] + 0.004),
                        (sp[0] + 0.019, sp[1] - 0.004, sp[2] - 0.004),
                        (sp[0] - 0.019, sp[1] - 0.004, sp[2] - 0.004),
                    ] for sp in strap_pts]
                    loft_rings(bm_harn, s_rings, closed_ring=True, cap_start=True, cap_end=True)
                build_bishop_pipe(bm_buck, [(sx, sy - 0.036, sz + 0.072), (sx, sy - 0.018, sz + 0.072)], radii=0.022, segments=16)

    objs.append(finalize_bm(bm_seats, "Cockpit_Bucket_Seats", col, mats["cockpit_charcoal"], smooth=True, sharp_angle_deg=48.0, uv_scale=4.0))
    objs.append(finalize_bm(bm_posts, "Cockpit_Headrest_Posts", col, mats["chrome"], smooth=True, sharp_angle_deg=45.0))
    objs.append(finalize_bm(bm_harn, "Cockpit_Harnesses_4Pt", col, mats["harness"], smooth=True, sharp_angle_deg=45.0))
    objs.append(finalize_bm(bm_buck, "Cockpit_Harness_Buckles", col, mats["stainless"], smooth=True, sharp_angle_deg=40.0))
    return objs


def _build_g1000_nxi_panel_and_glareshield(col: bpy.types.Collection, mats: dict) -> list[bpy.types.Object]:
    """
    Hero VR G1000 NXi instrument panel:
    - Smooth 36-seg leather glare shield w/ defrost vents & magnetic whiskey compass
    - Contoured fuselage-fitted full-width charcoal panel (ZERO white gaps!)
    - GDU 1050 PFD (left) + GMA 1347 audio panel w/ illuminated LED buttons + GDU 1050 MFD (right)
    - 3 Real Backlit Standby Gauges (ASI, AI, ALT) w/ actual dial faces (NO blank rings!)
    - Lower rocker switch bank (8 rockers), rotary starter key, guarded red Engine Master, panel flap switch!
    """
    objs = []
    py = P["panel_y"]
    gz = P["glare_z"]

    # 1. Curved Matte Leather Glare Shield strictly bounded inside cabin OML (ZERO windshield poke-through!)
    bm_gs = bmesh.new()
    n_arc = 36
    gs_stations = [
        (0.24, -0.010, 0.018),
        (0.14,  0.008, 0.022),
        (0.04,  0.016, 0.024),
        (-0.04, 0.011, 0.022),
        (-0.10, -0.002, 0.018),
        (-0.115, -0.009, 0.010),
    ]
    gs_rings = []
    for y_off, z_off, thick in gs_stations:
        hw = fuselage_inner_half_width_at(py + y_off, gz + z_off - 0.02, wall_margin=0.020)
        ring = []
        for i in range(n_arc + 1):
            t = -1.0 + 2.0 * i / n_arc
            ring.append((t * hw, py + y_off, gz + z_off - 0.036 * (t * t)))
        for i in range(n_arc, -1, -1):
            t = -1.0 + 2.0 * i / n_arc
            ring.append((t * hw, py + y_off, gz + z_off - 0.036 * (t * t) - thick))
        gs_rings.append(ring)
    loft_rings(bm_gs, gs_rings, closed_ring=True, cap_start=True, cap_end=True)

    # Defrost vent slots & magnetic whiskey compass housing atop glare shield
    for vx in (-0.22, 0.22):
        add_beveled_box(bm_gs, (vx, py + 0.14, gz + 0.009), (0.14, 0.024, 0.006), bevel=0.001, segments=1)
    # Magnetic compass pedestal & housing at top center
    build_bishop_pipe(bm_gs, [(0.0, py + 0.02, gz + 0.012), (0.0, py + 0.02, gz + 0.034)], radii=0.009, segments=12)
    add_beveled_box(bm_gs, (0.0, py + 0.02, gz + 0.056), (0.048, 0.044, 0.042), bevel=0.007, segments=2)
    objs.append(finalize_bm(bm_gs, "Cockpit_Glare_Shield", col, mats["glare_shield"], smooth=True, sharp_angle_deg=44.0, uv_scale=4.0))

    # 2. Contoured Fuselage-Fitted Instrument Panel Fascia
    bm_pan = bmesh.new()
    z_pan_vals = [-0.155, -0.090, -0.020, 0.055, 0.130, 0.195]
    p_rings = []
    for dy_p in (0.002, 0.048):
        ring = []
        hw_b = fuselage_inner_half_width_at(py + dy_p, z_pan_vals[0], wall_margin=0.018)
        for i in range(7):
            ring.append((-hw_b + 2.0 * hw_b * i / 6.0, py + dy_p, z_pan_vals[0]))
        for zv in z_pan_vals[1:]:
            ring.append((fuselage_inner_half_width_at(py + dy_p, zv, wall_margin=0.018), py + dy_p, zv))
        hw_t = fuselage_inner_half_width_at(py + dy_p, z_pan_vals[-1], wall_margin=0.018)
        for i in range(5, -1, -1):
            x = -hw_t + 2.0 * hw_t * i / 6.0
            t = x / max(0.01, hw_t)
            ring.append((x, py + dy_p, gz - 0.015 - 0.034 * (t * t)))
        for zv in reversed(z_pan_vals[1:-1]):
            ring.append((-fuselage_inner_half_width_at(py + dy_p, zv, wall_margin=0.018), py + dy_p, zv))
        p_rings.append(ring)
    loft_rings(bm_pan, p_rings, closed_ring=True, cap_start=True, cap_end=True)
    objs.append(finalize_bm(bm_pan, "Cockpit_Instrument_Panel", col, mats["cockpit_charcoal"], smooth=True, sharp_angle_deg=35.0, uv_scale=4.0))

    # 3. Dual GDU 1050 Bezels + GMA 1347 Audio Panel + 3 Real Backlit Standby Gauges (ASI, AI, ALT)
    bm_bez = bmesh.new()
    bm_knobs = bmesh.new()
    bm_sw_w = bmesh.new()
    bm_sw_r = bmesh.new()
    bm_led_g = bmesh.new()
    scr_w, scr_h, bez_t = 0.228, 0.158, 0.021

    for cx, scr_name, scr_mat in ((-0.262, "screen_pfd_glass", mats["g1000_pfd"]), (0.262, "screen_mfd_glass", mats["g1000_mfd"])):
        cz = 0.068
        add_beveled_box(bm_bez, (cx, py - 0.008, cz + 0.5 * scr_h + 0.5 * bez_t), (scr_w + 2 * bez_t, 0.022, bez_t), bevel=0.0022, segments=1)
        add_beveled_box(bm_bez, (cx, py - 0.008, cz - 0.5 * scr_h - 0.5 * bez_t), (scr_w + 2 * bez_t, 0.022, bez_t), bevel=0.0022, segments=1)
        add_beveled_box(bm_bez, (cx - 0.5 * scr_w - 0.5 * bez_t, py - 0.008, cz), (bez_t, 0.022, scr_h), bevel=0.0022, segments=1)
        add_beveled_box(bm_bez, (cx + 0.5 * scr_w + 0.5 * bez_t, py - 0.008, cz), (bez_t, 0.022, scr_h), bevel=0.0022, segments=1)

        for k in range(12):
            kx = cx - 0.45 * scr_w + (0.90 * scr_w) * k / 11.0
            add_beveled_box(bm_knobs, (kx, py - 0.020, cz - 0.5 * scr_h - 0.5 * bez_t), (0.011, 0.007, 0.006), bevel=0.001, segments=1)
        for kx_side in (-1.0, 1.0):
            for kz_off in (0.054, 0.004, -0.048):
                bx = cx + kx_side * (0.5 * scr_w + 0.5 * bez_t)
                build_bishop_pipe(bm_knobs, [(bx, py - 0.014, cz + kz_off), (bx, py - 0.025, cz + kz_off)], radii=0.0082, segments=14)
                build_bishop_pipe(bm_knobs, [(bx, py - 0.024, cz + kz_off), (bx, py - 0.034, cz + kz_off)], radii=0.0052, segments=14)

        bm_scr = bmesh.new()
        uv_layer = bm_scr.loops.layers.uv.verify()
        sy_scr = py - 0.002
        vs = [
            bm_scr.verts.new((cx - 0.5 * scr_w, sy_scr, cz - 0.5 * scr_h)),
            bm_scr.verts.new((cx + 0.5 * scr_w, sy_scr, cz - 0.5 * scr_h)),
            bm_scr.verts.new((cx + 0.5 * scr_w, sy_scr, cz + 0.5 * scr_h)),
            bm_scr.verts.new((cx - 0.5 * scr_w, sy_scr, cz + 0.5 * scr_h)),
        ]
        f = bm_scr.faces.new(vs)
        for lp, uv in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
            lp[uv_layer].uv = uv
        objs.append(finalize_bm(bm_scr, scr_name, col, scr_mat, smooth=False, sharp_angle_deg=None, recalc_normals=False, uv_scale=None))

    # Central Vertical GMA 1347 Audio Panel (left half of center stack) + 3 Real Backlit Standby Gauges (right half)
    add_beveled_box(bm_bez, (-0.048, py - 0.007, 0.068), (0.042, 0.018, 0.198), bevel=0.002, segments=1)
    for k in range(8):
        kz = 0.145 - k * 0.020
        add_beveled_box(bm_knobs, (-0.048, py - 0.018, kz), (0.018, 0.006, 0.008), bevel=0.001, segments=1)
        if k in (0, 1, 3, 5):
            add_beveled_box(bm_led_g, (-0.036, py - 0.018, kz), (0.004, 0.004, 0.004), bevel=0.0005, segments=1)

    # 3 Real Backlit Standby Instruments: ASI (top), AI (mid), ALT (bot) w/ crisp UV-mapped circular dial faces!
    add_beveled_box(bm_bez, (0.030, py - 0.007, 0.068), (0.068, 0.018, 0.198), bevel=0.002, segments=1)
    for gz_b, d_name, d_mat in (
        (0.130, "Cockpit_Standby_ASI", mats["dial_asi"]),
        (0.068, "Cockpit_Standby_AI",  mats["dial_ai"]),
        (0.006, "Cockpit_Standby_ALT", mats["dial_alt"]),
    ):
        build_bishop_pipe(bm_knobs, [(0.030, py - 0.010, gz_b), (0.030, py - 0.022, gz_b)], radii=0.025, segments=24, hollow_inner_ratio=0.82)
        # Circular UV-mapped dial face (facing -Y toward VR pilot eye)
        bm_d = bmesh.new()
        uv_d = bm_d.loops.layers.uv.verify()
        rad_d = 0.0205
        n_d = 24
        vc = bm_d.verts.new((0.030, py - 0.014, gz_b))
        ring_v = [bm_d.verts.new((0.030 + rad_d * math.cos(2 * math.pi * i / n_d), py - 0.014, gz_b + rad_d * math.sin(2 * math.pi * i / n_d))) for i in range(n_d)]
        for i in range(n_d):
            j = (i + 1) % n_d
            f = bm_d.faces.new((vc, ring_v[i], ring_v[j]))
            f.loops[0][uv_d].uv = (0.5, 0.5)
            f.loops[1][uv_d].uv = (0.5 + 0.5 * math.cos(2 * math.pi * i / n_d), 0.5 + 0.5 * math.sin(2 * math.pi * i / n_d))
            f.loops[2][uv_d].uv = (0.5 + 0.5 * math.cos(2 * math.pi * j / n_d), 0.5 + 0.5 * math.sin(2 * math.pi * j / n_d))
        objs.append(finalize_bm(bm_d, d_name, col, d_mat, smooth=False, sharp_angle_deg=None, recalc_normals=False, uv_scale=None))

    # 4. Lower Pilot Switch Bank (8 tactile rocker switches, red Engine Master toggle, starter key, panel flap toggle!)
    add_beveled_box(bm_bez, (-0.255, py - 0.006, -0.098), (0.295, 0.014, 0.068), bevel=0.002, segments=1)
    # 8 aviation white rocker switches (Master, Avionics, Pitot, Nav, Strobe, Taxi, Landing, Fuel Pump)
    for k in range(8):
        sx = -0.375 + k * 0.030
        add_beveled_box(bm_bez, (sx, py - 0.014, -0.088), (0.016, 0.008, 0.024), bevel=0.001, segments=1)
        add_beveled_box(bm_sw_w, (sx, py - 0.019, -0.086), (0.011, 0.010, 0.018), bevel=0.0015, segments=1, rot_x_deg=14.0 if k % 2 == 0 else -12.0)
    # Red Guarded Engine Master Switch + Rotary Starter Key
    add_beveled_box(bm_sw_r, (-0.135, py - 0.019, -0.088), (0.018, 0.014, 0.028), bevel=0.002, segments=1)
    build_bishop_pipe(bm_knobs, [(-0.105, py - 0.012, -0.088), (-0.105, py - 0.026, -0.088)], radii=0.010, segments=14)
    # Panel-mounted 3-position Flap Selector (UP / T/O / LDG) right of center console
    add_beveled_box(bm_bez, (0.065, py - 0.010, -0.092), (0.036, 0.014, 0.046), bevel=0.002, segments=1)
    build_bishop_pipe(bm_sw_w, [(0.065, py - 0.014, -0.092), (0.065, py - 0.036, -0.086)], radii=0.0042, segments=10)
    add_beveled_box(bm_sw_w, (0.065, py - 0.038, -0.085), (0.024, 0.010, 0.008), bevel=0.002, segments=1)

    objs.append(finalize_bm(bm_bez, "Cockpit_G1000_Bezels", col, mats["dark_metal"], smooth=True, sharp_angle_deg=38.0))
    objs.append(finalize_bm(bm_knobs, "Cockpit_G1000_Knobs_Softkeys", col, mats["rubber_seal"], smooth=True, sharp_angle_deg=42.0))
    objs.append(finalize_bm(bm_sw_w, "Cockpit_Switches_White", col, mats["switch_white"], smooth=True, sharp_angle_deg=40.0))
    objs.append(finalize_bm(bm_sw_r, "Cockpit_Switches_Red", col, mats["safety_red"], smooth=True, sharp_angle_deg=40.0))
    objs.append(finalize_bm(bm_led_g, "Cockpit_Audio_LEDs", col, mats["led_green"], smooth=False, sharp_angle_deg=None))
    return objs


def _build_sticks_and_pedals(col: bpy.types.Collection, mats: dict) -> list[bpy.types.Object]:
    """Authentic Diamond DA40 NG slender curved tubular center sticks + refined slim leather grip + rudder pedals."""
    objs = []

    for side, name, piv_name in ((-1.0, "control_stick", "pivot_control_stick"), (1.0, "control_stick_copilot", "pivot_control_stick_copilot")):
        sx, sy, sz = side * P["stick_x"], P["stick_y"], P["stick_z_base"]

        bm_st = bmesh.new()
        shaft_pts = resample_catmull_rom([
            (sx, sy,        sz),
            (sx, sy - 0.02, sz + 0.11),
            (sx, sy - 0.08, sz + 0.23),
            (sx, sy - 0.11, sz + 0.32),
        ], subdivisions=4)
        build_bishop_pipe(bm_st, shaft_pts, radii=0.0095, segments=16)

        # Slim refined ergonomic DA40 leather pistol grip (max radius 16 mm — NOT a fat bowling pin!)
        grip_specs = [
            (-0.110, 0.315, 0.011, 0.012,  0.000),
            (-0.108, 0.334, 0.0135, 0.016, 0.002),
            (-0.106, 0.354, 0.0130, 0.015, 0.001),
            (-0.104, 0.374, 0.0145, 0.017, 0.003),
            (-0.101, 0.394, 0.0140, 0.016, 0.002),
            (-0.098, 0.414, 0.0150, 0.018, 0.002),
            (-0.095, 0.432, 0.0165, 0.020, -0.002),
            (-0.092, 0.444, 0.0140, 0.016, -0.003),
            (-0.090, 0.451, 0.0080, 0.009, -0.004),
        ]
        n_g = 20
        g_rings = []
        for dy, dz, rx, ry, lean in grip_specs:
            ring = []
            for i in range(n_g):
                a = 2.0 * math.pi * i / n_g
                ca, sa = math.cos(a), math.sin(a)
                ring.append((sx + rx * ca, sy + dy + ry * sa + (lean if sa > 0 else -lean * 0.4), sz + dz + 0.002 * sa))
            g_rings.append(ring)
        loft_rings(bm_st, g_rings, closed_ring=True, cap_start=True, cap_end=True)

        obj_st = finalize_bm(bm_st, name, col, mats["rubber_seal"], smooth=True, sharp_angle_deg=48.0, uv_scale=8.0)
        piv = rebase_object_to_frame(obj_st, (sx, sy, sz), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), col=col, pivot_name=piv_name)

        # Compact dark 4-way trim hat + tiny realistic 3.2 mm red AP disconnect button
        bm_hat = bmesh.new()
        build_bishop_pipe(bm_hat, [(sx, sy - 0.092, sz + 0.448), (sx, sy - 0.090, sz + 0.457)], radii=[0.0035, 0.0068], segments=14)
        obj_hat = finalize_bm(bm_hat, f"{name}_TrimHat", col, mats["dark_metal"], smooth=True, sharp_angle_deg=40.0)
        rebase_object_to_frame(obj_hat, (sx, sy, sz))
        obj_hat.parent = obj_st
        obj_hat.location = (0.0, 0.0, 0.0)

        bm_ap = bmesh.new()
        build_bishop_pipe(bm_ap, [(sx + side * 0.008, sy - 0.102, sz + 0.442), (sx + side * 0.010, sy - 0.106, sz + 0.445)], radii=0.0032, segments=10)
        obj_ap = finalize_bm(bm_ap, f"{name}_APDisconnect", col, mats["safety_red"], smooth=True, sharp_angle_deg=40.0)
        rebase_object_to_frame(obj_ap, (sx, sy, sz))
        obj_ap.parent = obj_st
        obj_ap.location = (0.0, 0.0, 0.0)

        # Accordion leather gimbal floor boot
        bm_boot = bmesh.new()
        b_rings = [[(sx + br * math.cos(2 * math.pi * i / 18), sy + br * math.sin(2 * math.pi * i / 18), sz + bz) for i in range(18)]
                   for br, bz in [(0.046, -0.010), (0.040, 0.008), (0.043, 0.022), (0.032, 0.036), (0.034, 0.048), (0.022, 0.060), (0.014, 0.072)]]
        loft_rings(bm_boot, b_rings, closed_ring=True, cap_start=True, cap_end=True)
        objs.extend([piv, obj_st, obj_hat, obj_ap, finalize_bm(bm_boot, f"{name}_FloorBoot", col, mats["cockpit_charcoal"], smooth=True, sharp_angle_deg=45.0)])

    # Dual Rudder Pedals
    bm_ped = bmesh.new()
    py_p, pz_p = P["pedal_y"], P["pedal_z"]
    for side in (-1.0, 1.0):
        base_x = side * P["seat_x"]
        for foot in (-0.100, 0.100):
            px = base_x + foot
            build_bishop_pipe(bm_ped, [(px, py_p + 0.08, pz_p - 0.10), (px, py_p, pz_p + 0.05)], radii=0.0075, segments=10)
            add_beveled_box(bm_ped, (px, py_p - 0.008, pz_p + 0.045), (0.068, 0.011, 0.128), bevel=0.0025, segments=1, rot_x_deg=18.0)
        build_bishop_pipe(bm_ped, [(base_x - 0.112, py_p + 0.08, pz_p - 0.10), (base_x + 0.112, py_p + 0.08, pz_p - 0.10)], radii=0.0095, segments=10)
    objs.append(finalize_bm(bm_ped, "Cockpit_Rudder_Pedals", col, mats["stainless"], smooth=True, sharp_angle_deg=38.0))
    return objs


def _canopy_point(y: float, frac_arc: float, inset: float = 0.003) -> tuple[float, float, float]:
    """
    Exact continuous point on the forward bubble canopy OML (frac_arc in [0=starboard sill .. 1=port sill]).
    Used by BOTH canopy_glass AND canopy_front frame so they weld flush with ZERO detached gaps!
    """
    hw = fuselage_half_width_at(y) - inset
    zt = canopy_z_top_at(y) - inset
    zs = fuselage_z_top_at(y)
    # Match exact superellipse OML angle from sill upward
    zb = fuselage_z_bot_at(y)
    zc = 0.5 * (zt + zb)
    hz = max(0.02, 0.5 * (zt - zb))
    sill_ratio = max(-0.9, min(0.9, (zs - zc) / hz))
    th0 = math.asin(sill_ratio)
    th = th0 + frac_arc * (math.pi - 2.0 * th0)
    ct, st = math.cos(th), math.sin(th)
    px = math.copysign(abs(ct) ** 0.94, ct) * hw
    pz = zc + math.copysign(abs(st) ** 0.94, st) * hz
    return (px, y, pz)


def _build_bubble_canopy_and_rear_windows(col: bpy.types.Collection, mats: dict) -> list[bpy.types.Object]:
    """
    1. Forward-hinged bubble canopy (`canopy_front` + crystal-clear `canopy_glass` + rubber seal + handles):
       - Frame is a SINGLE CONTINUOUS CLOSED PERIMETER LOOP tracing windshield -> starboard sill ->
         B-pillar arch -> port sill -> windshield with zero disconnected floating pipe ends!
    2. Flush glazed rear passenger teardrop side windows (`Canopy_RearWindows_Glass` + dark ceramic frit frame).
    """
    objs = []
    y_f = P["y_canopy_front"]
    y_r = P["y_bpillar_front"]
    hinge_pt = (0.0, y_f, fuselage_z_top_at(y_f) + 0.020)

    y_stations = [y_f - (y_f - y_r) * k / 24.0 for k in range(25)]
    n_arc = 32

    # 1. Crystal-Clear Forward Bubble Canopy Glass (`canopy_glass`)
    bm_glass = bmesh.new()
    glass_rings = [[_canopy_point(y, i / n_arc, inset=0.002) for i in range(n_arc + 1)] for y in y_stations]
    loft_rings(bm_glass, glass_rings, closed_ring=False, cap_start=False, cap_end=False)
    orient_normals_away_from(bm_glass, (0.0, 0.15, -0.25))
    obj_glass = finalize_bm(bm_glass, "canopy_glass", col, mats["canopy_glass"], smooth=True, sharp_angle_deg=None, recalc_normals=False, uv_scale=1.0)

    # 2. Single Continuous Closed Perimeter Frame Loop (`canopy_front`) — ZERO floating gaps!
    perimeter_pts: list[tuple[float, float, float]] = []
    # (a) Starboard sill rail front -> rear (y_f -> y_r, frac_arc=0.0)
    for y in y_stations:
        perimeter_pts.append(_canopy_point(y, 0.0, inset=0.004))
    # (b) Rear arch along B-pillar front edge (frac_arc 0.0 -> 1.0 at y_r)
    for k in range(1, 24):
        perimeter_pts.append(_canopy_point(y_r, k / 24.0, inset=0.004))
    # (c) Port sill rail rear -> front (y_r -> y_f, frac_arc=1.0)
    for y in reversed(y_stations):
        perimeter_pts.append(_canopy_point(y, 1.0, inset=0.004))
    # (d) Forward windshield base arch (frac_arc 1.0 -> 0.0 at y_f) closing loop cleanly!
    for k in range(1, 25):
        perimeter_pts.append(_canopy_point(y_f, 1.0 - k / 24.0, inset=0.004))

    bm_frame = bmesh.new()
    build_bishop_pipe(bm_frame, perimeter_pts, radii=0.011, segments=12, cap_start=False, cap_end=False)
    obj_canopy = finalize_bm(bm_frame, "canopy_front", col, mats["pearl_white"], smooth=True, sharp_angle_deg=48.0)
    piv_can = rebase_object_to_frame(obj_canopy, hinge_pt, (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), col=col, pivot_name="pivot_canopy_front")

    rebase_object_to_frame(obj_glass, hinge_pt)
    obj_glass.parent = obj_canopy
    obj_glass.location = (0.0, 0.0, 0.0)

    # Dark rubber perimeter seal & ceramic frit border hugging the exact closed loop (child of canopy_front)
    bm_seal = bmesh.new()
    seal_pts = [tuple(Vector(p) + Vector((0.0, 0.0, -0.003))) for p in perimeter_pts]
    build_bishop_pipe(bm_seal, seal_pts, radii=0.007, segments=10, cap_start=False, cap_end=False)
    obj_seal = finalize_bm(bm_seal, "Canopy_Rubber_Seal", col, mats["rubber_seal"], smooth=True, sharp_angle_deg=45.0)
    rebase_object_to_frame(obj_seal, hinge_pt)
    obj_seal.parent = obj_canopy
    obj_seal.location = (0.0, 0.0, 0.0)

    # Delicate stainless canopy grab handles (child of canopy_front)
    bm_grab = bmesh.new()
    for side in (-1.0, 1.0):
        yg = -0.36
        p_sill = _canopy_point(yg, 0.04 if side > 0 else 0.96, inset=0.004)
        build_bishop_pipe(bm_grab, [
            (p_sill[0] - side * 0.006, yg + 0.036, p_sill[2] + 0.012),
            (p_sill[0] + side * 0.014, yg + 0.032, p_sill[2] + 0.012),
            (p_sill[0] + side * 0.014, yg - 0.032, p_sill[2] + 0.012),
            (p_sill[0] - side * 0.006, yg - 0.036, p_sill[2] + 0.012),
        ], radii=0.004, segments=10)
    obj_grab = finalize_bm(bm_grab, "Canopy_Grab_Handles", col, mats["stainless"], smooth=True, sharp_angle_deg=45.0)
    rebase_object_to_frame(obj_grab, hinge_pt)
    obj_grab.parent = obj_canopy
    obj_grab.location = (0.0, 0.0, 0.0)

    # 3. Flush Glazed Rear Passenger Teardrop Side Windows (L & R behind B-pillar) + Ceramic Frit Borders!
    bm_rw_glass = bmesh.new()
    bm_rw_frit = bmesh.new()
    y0, y1 = P["y_bpillar_rear"], P["y_rear_win_rear"]
    n_ry, n_rz = 14, 10
    for side in (-1.0, 1.0):
        w_rings = []
        top_edge, bot_edge = [], []
        for ky in range(n_ry + 1):
            t = ky / n_ry
            y = y0 - (y0 - y1) * t
            z_bot = fuselage_z_top_at(y) + 0.014 + 0.080 * (t ** 1.6)
            z_top = canopy_z_top_at(y) - 0.050 - 0.040 * (t ** 1.3)
            if z_top < z_bot + 0.012:
                z_top = z_bot + 0.012
            ring = []
            for kz in range(n_rz + 1):
                fz = kz / n_rz
                pz = z_bot + (z_top - z_bot) * fz
                # Evaluate exact exterior hull X at (y, pz) with 2 mm flush inset
                hw_exact = fuselage_inner_half_width_at(y, pz, wall_margin=0.002)
                ring.append((side * hw_exact, y, pz))
            w_rings.append(ring)
            bot_edge.append(ring[0])
            top_edge.append(ring[-1])
        loft_rings(bm_rw_glass, w_rings, closed_ring=False, cap_start=False, cap_end=False, flip_winding=(side < 0.0))
        # Dark ceramic frit perimeter trim around teardrop rear window
        frit_loop = bot_edge + list(reversed(top_edge)) + [bot_edge[0]]
        build_bishop_pipe(bm_rw_frit, frit_loop, radii=0.0075, segments=10, cap_start=False, cap_end=False)

    orient_normals_away_from(bm_rw_glass, (0.0, -1.05, 0.15))
    obj_rw_glass = finalize_bm(bm_rw_glass, "Canopy_RearWindows_Glass", col, mats["canopy_glass"], smooth=True, sharp_angle_deg=None, recalc_normals=False)
    obj_rw_frit = finalize_bm(bm_rw_frit, "Canopy_RearWindows_Frit", col, mats["rubber_seal"], smooth=True, sharp_angle_deg=45.0)

    objs.extend([piv_can, obj_canopy, obj_glass, obj_seal, obj_grab, obj_rw_glass, obj_rw_frit])
    return objs


def build_cockpit_canopy(mats: dict) -> list[bpy.types.Object]:
    col = ensure_collection("04_Cockpit_Canopy")
    objs = _build_interior_liner_and_console(col, mats)
    objs.extend(_build_4_aviation_seats(col, mats))
    objs.extend(_build_g1000_nxi_panel_and_glareshield(col, mats))
    objs.extend(_build_sticks_and_pedals(col, mats))
    objs.extend(_build_bubble_canopy_and_rear_windows(col, mats))
    return objs
