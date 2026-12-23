"""
mod02_wings_controls.py (v4 Production Photoreal DA40 NG) -
- Wing starts at wing_root_x=0.538 m (strictly outboard of Cockpit_Interior_Liner -> ZERO white intrusion in VR!)
- Dedicated ultra-matte 3D Wing_Walk_GripPads (Roughness=0.94, Coat=0.0 -> zero mirror reflection!)
- Topological leading-edge LED landing light bay + crisp 6 mm dark anodized perimeter bezel frame
- Seamless embedded single-body teardrop flap-track canoes (zero split gap)
- Flush aerodynamic wingtip nav/strobe light pod housings w/ dark reflector bays, red/green LEDs, rear white strobes, and curved clear lenses!
"""
from __future__ import annotations

import math

import bpy
import bmesh
from mathutils import Vector

from blender_core import (
    build_bishop_pipe,
    create_hinge_frame_from_endpoints,
    ensure_collection,
    finalize_bm,
    loft_rings,
    orient_normals_away_from,
    rebase_object_to_frame,
)
from params import (
    PARAMS as P,
    airfoil_z_offsets,
    fuselage_inner_half_width_at,
    wing_hinge_line,
    wing_planform_at,
    wing_surface_point,
)


def _wing_section_ring(side: float, abs_x: float, u_max: float = 1.0, n_pts: int = 48, conform_to_hull: bool = False) -> list[tuple[float, float, float]]:
    ring = []
    for i in range(n_pts):
        ang = 2.0 * math.pi * i / n_pts
        px, py, pz = wing_surface_point(side * abs_x, u_max * 0.5 * (1.0 - math.cos(ang)), upper=(ang <= math.pi))
        if conform_to_hull:
            # Conform root contour cleanly 8 mm inside exterior hull -> 8 mm strictly outside Cockpit_Interior_Liner (16 mm inset)!
            px = side * fuselage_inner_half_width_at(py, pz, wall_margin=0.008)
        ring.append((px, py, pz))
    return ring


def _build_main_wing_and_winglet(side: float, tag: str, col: bpy.types.Collection, mats: dict) -> list[bpy.types.Object]:
    objs = []
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.verify()

    x_list = [
        (P["wing_root_x"], 1.0),
        (0.68, 1.0),
        (P["flap_x_in"], 1.0 - P["flap_chord_frac"] - 0.014),
        (1.16, 1.0 - P["flap_chord_frac"] - 0.014),
        (1.42, 1.0 - P["flap_chord_frac"] - 0.014),
        (1.90, 1.0 - P["flap_chord_frac"] - 0.014),
        (P["wing_kink_x"], 1.0 - P["flap_chord_frac"] - 0.014),
        (P["flap_x_out"], 1.0 - P["flap_chord_frac"] - 0.014),
        (0.5 * (P["flap_x_out"] + P["aileron_x_in"]), 1.0),
        (P["aileron_x_in"], 1.0 - P["aileron_chord_frac"] - 0.014),
        (3.65, 1.0 - P["aileron_chord_frac"] - 0.014),
        (4.35, 1.0 - P["aileron_chord_frac"] - 0.014),
        (5.00, 1.0 - P["aileron_chord_frac"] - 0.014),
        (P["aileron_x_out"], 1.0 - P["aileron_chord_frac"] - 0.014),
        (5.60, 1.0),
        (P["wing_winglet_x_start"], 1.0),
    ]
    n_pts = 48
    rings = [_wing_section_ring(side, ax, u_max=um, n_pts=n_pts, conform_to_hull=(idx == 0)) for idx, (ax, um) in enumerate(x_list)]

    # 14-station graceful tall swept DA40 NG sailplane blended winglet reaching exact ±5.970 m
    y_le_t, c_t, z_t, tc_t, _ = wing_planform_at(P["wing_winglet_x_start"])
    w_steps = 14
    dx_total = P["wing_half_span"] - P["wing_winglet_x_start"]
    dz_total = P["winglet_height"]
    for s in range(1, w_steps + 1):
        t = s / w_steps
        t_s = t * t * (3.0 - 2.0 * t)
        ang_turn = t_s * math.radians(76.0)
        cur_x = P["wing_winglet_x_start"] + dx_total * math.sin(t * math.pi * 0.5)
        cur_z = z_t + dz_total * (1.0 - math.cos(t * math.pi * 0.5))
        cur_y_le = y_le_t + P["winglet_sweep_y"] * math.pow(t, 1.25)
        cur_c = c_t + (P["winglet_tip_chord"] - c_t) * math.pow(t, 0.90)
        cur_tc = tc_t * (1.0 - 0.30 * t)

        nx, nz = -side * math.sin(ang_turn), math.cos(ang_turn)
        ring = []
        for i in range(n_pts):
            a = 2.0 * math.pi * i / n_pts
            u = 0.5 * (1.0 - math.cos(a))
            zu, zl = airfoil_z_offsets(u, cur_tc, camber=0.010 * (1.0 - t))
            off = (zu if a <= math.pi else zl) * cur_c
            ring.append((side * cur_x + nx * off, cur_y_le - u * cur_c, cur_z + nz * off))
        rings.append(ring)

    n_rings = len(rings)
    vert_rings = [[bm.verts.new(p) for p in ring] for ring in rings]
    flip = side < 0.0
    le_cut_indices = set(range(0, 6)) | set(range(n_pts - 6, n_pts))
    bm_bay = bmesh.new() if side < 0.0 else None
    bm_lens = bmesh.new() if side < 0.0 else None

    for r in range(n_rings - 1):
        u0, u1 = r / (n_rings - 1), (r + 1) / (n_rings - 1)
        is_ll_bay = (side < 0.0) and (r == 3)
        for i in range(n_pts):
            j = (i + 1) % n_pts
            v0, v1 = i / n_pts, (i + 1) / n_pts
            if is_ll_bay and (i in le_cut_indices):
                lv = [bm_lens.verts.new(p) for p in (rings[r][i], rings[r + 1][i], rings[r + 1][j], rings[r][j])]
                try:
                    bm_lens.faces.new(lv)
                except ValueError:
                    pass
                continue
            try:
                if flip:
                    f = bm.faces.new((vert_rings[r][i], vert_rings[r + 1][i], vert_rings[r + 1][j], vert_rings[r][j]))
                    f.loops[0][uv_layer].uv, f.loops[1][uv_layer].uv, f.loops[2][uv_layer].uv, f.loops[3][uv_layer].uv = (u0, v0), (u1, v0), (u1, v1), (u0, v1)
                else:
                    f = bm.faces.new((vert_rings[r][i], vert_rings[r][j], vert_rings[r + 1][j], vert_rings[r + 1][i]))
                    f.loops[0][uv_layer].uv, f.loops[1][uv_layer].uv, f.loops[2][uv_layer].uv, f.loops[3][uv_layer].uv = (u0, v0), (u0, v1), (u1, v1), (u1, v0)
            except ValueError:
                pass

    for idx_r, rev_cap in ((0, not flip), (n_rings - 1, flip)):
        c_pt = sum((Vector(p) for p in rings[idx_r]), Vector((0.0, 0.0, 0.0))) / n_pts
        vc = bm.verts.new(c_pt)
        for i in range(n_pts):
            j = (i + 1) % n_pts
            try:
                bm.faces.new((vc, vert_rings[idx_r][j], vert_rings[idx_r][i]) if rev_cap else (vc, vert_rings[idx_r][i], vert_rings[idx_r][j]))
            except ValueError:
                pass

    objs.append(finalize_bm(bm, f"Wing_Main_{tag}", col, mats["wing_livery"], smooth=True, sharp_angle_deg=44.0, uv_scale=None))

    # Left Wing Leading-Edge LED Landing/Taxi Bay + Factory Dark Anodized Bezel Trim!
    if side < 0.0 and bm_bay is not None and bm_lens is not None:
        x_mid = -1.29
        lc = 0.5 * (Vector(wing_surface_point(x_mid, 0.04, True)) + Vector(wing_surface_point(x_mid, 0.04, False)))
        bay_loop = [rings[3][i] for i in list(range(n_pts - 6, n_pts)) + list(range(0, 7))]
        bay_loop2 = [rings[4][i] for i in list(range(n_pts - 6, n_pts)) + list(range(0, 7))]
        back_loop1 = [(p[0], p[1] - 0.11, p[2]) for p in bay_loop]
        back_loop2 = [(p[0], p[1] - 0.11, p[2]) for p in bay_loop2]
        loft_rings(bm_bay, [bay_loop, back_loop1], closed_ring=False, cap_start=False, cap_end=False)
        loft_rings(bm_bay, [back_loop2, bay_loop2], closed_ring=False, cap_start=False, cap_end=False)
        loft_rings(bm_bay, [back_loop1, back_loop2], closed_ring=False, cap_start=False, cap_end=False)
        loft_rings(bm_bay, [[bay_loop[0], bay_loop2[0]], [back_loop1[0], back_loop2[0]]], closed_ring=False, cap_start=False, cap_end=False)
        loft_rings(bm_bay, [[bay_loop[-1], bay_loop2[-1]], [back_loop1[-1], back_loop2[-1]]], closed_ring=False, cap_start=False, cap_end=False)
        # Crisp 4.5 mm dark anodized perimeter bezel rim framing the clear lens cutout
        bezel_rim = bay_loop + list(reversed(bay_loop2)) + [bay_loop[0]]
        build_bishop_pipe(bm_bay, bezel_rim, radii=0.0045, segments=10, cap_start=False, cap_end=False)
        objs.append(finalize_bm(bm_bay, "Wing_LandingLight_Housing", col, mats["dark_metal"], smooth=True, sharp_angle_deg=38.0))

        bm_ref, bm_led = bmesh.new(), bmesh.new()
        for dx in (-0.056, 0.056):
            r_rings = [
                [(lc.x + dx + 0.010 * math.cos(2 * math.pi * i / 20), lc.y - 0.085, lc.z + 0.010 * math.sin(2 * math.pi * i / 20)) for i in range(20)],
                [(lc.x + dx + 0.036 * math.cos(2 * math.pi * i / 20), lc.y - 0.020, lc.z + 0.030 * math.sin(2 * math.pi * i / 20)) for i in range(20)],
            ]
            loft_rings(bm_ref, r_rings, closed_ring=True, cap_start=True, cap_end=False)
            build_bishop_pipe(bm_led, [(lc.x + dx, lc.y - 0.082, lc.z), (lc.x + dx, lc.y - 0.052, lc.z)], radii=0.012, segments=14)
        objs.append(finalize_bm(bm_ref, "Wing_LandingLight_Reflector", col, mats["chrome"], smooth=True, sharp_angle_deg=45.0))
        objs.append(finalize_bm(bm_led, "Wing_LandingLight_LEDs", col, mats["led_white"], smooth=True, sharp_angle_deg=45.0))

        orient_normals_away_from(bm_lens, (lc.x, lc.y - 0.30, lc.z))
        objs.append(finalize_bm(bm_lens, "Wing_LandingLight_Lens", col, mats["lens_clear"], smooth=True, sharp_angle_deg=None, recalc_normals=False))

    return objs


def _build_wing_control_surface(name: str, pivot_name: str, side: float, x_in: float, x_out: float, chord_frac: float, col: bpy.types.Collection, mats: dict) -> list[bpy.types.Object]:
    bm = bmesh.new()
    u_h = 1.0 - chord_frac
    n_span, n_prof = 12, 24
    rings = []
    for k in range(n_span):
        ax = x_in + (x_out - x_in) * k / (n_span - 1)
        p_u, p_l = Vector(wing_surface_point(side * ax, u_h, True)), Vector(wing_surface_point(side * ax, u_h, False))
        p_te = Vector(wing_surface_point(side * ax, 1.0, True))
        p_mid, half_t = 0.5 * (p_u + p_l), 0.5 * (p_u - p_l).length
        c_vec, up_vec = p_te - p_mid, (p_u - p_l).normalized()
        fwd_vec = (-c_vec).normalized()
        ring = []
        for i in range(n_prof):
            ang = 2.0 * math.pi * i / n_prof
            if ang <= math.pi * 0.5 or ang >= math.pi * 1.5:
                pt = p_mid + fwd_vec * (half_t * 0.85 * math.cos(ang)) + up_vec * (half_t * math.sin(ang))
            else:
                s_side = 1.0 - 2.0 * ((ang - math.pi * 0.5) / math.pi)
                dist_te = 1.0 - abs(s_side)
                pt = p_mid + c_vec * dist_te + up_vec * (s_side * half_t * (0.08 + 0.92 * (1.0 - dist_te)))
            ring.append(tuple(pt))
        rings.append(ring)
    loft_rings(bm, rings, closed_ring=True, cap_start=True, cap_end=True, flip_winding=(side < 0.0))
    obj = finalize_bm(bm, name, col, mats["pearl_white"], smooth=True, sharp_angle_deg=42.0, uv_scale=1.5)
    p_in, p_out = wing_hinge_line(side, x_in, x_out, chord_frac)
    origin, x_ax, y_ax, z_ax = create_hinge_frame_from_endpoints(p_in, p_out, approx_up=(0.0, 0.0, 1.0))
    piv = rebase_object_to_frame(obj, origin, x_ax, y_ax, z_ax, col=col, pivot_name=pivot_name)
    return [piv, obj]


def _build_wing_hardware(col: bpy.types.Collection, mats: dict) -> list[bpy.types.Object]:
    objs = []

    # 1. Dedicated Ultra-Matte 3D Boarding Wing-Walk Grip Pads on BOTH upper inboard wings (ZERO mirror shine!)
    bm_walk = bmesh.new()
    for side in (-1.0, 1.0):
        # Conforms cleanly to airfoil upper skin at x in [0.76, 1.24] m, u in [0.24, 0.72]
        x_vals = [0.76 + (1.24 - 0.76) * k / 6.0 for k in range(7)]
        u_vals = [0.24 + (0.72 - 0.24) * k / 10.0 for k in range(11)]
        top_rings = []
        for ax in x_vals:
            ring = []
            # Closed thin slab profile: top surface (+2.2 mm proud) -> bottom embedded (-1.5 mm)
            for u in u_vals:
                p = wing_surface_point(side * ax, u, upper=True)
                ring.append((p[0], p[1], p[2] + 0.0022))
            for u in reversed(u_vals):
                p = wing_surface_point(side * ax, u, upper=True)
                ring.append((p[0], p[1], p[2] - 0.0015))
            top_rings.append(ring)
        loft_rings(bm_walk, top_rings, closed_ring=True, cap_start=True, cap_end=True, flip_winding=(side < 0.0))
    objs.append(finalize_bm(bm_walk, "Wing_Walk_GripPads", col, mats["wing_grip"], smooth=True, sharp_angle_deg=35.0, uv_scale=4.0))

    # 2. Seamless Single-Body Teardrop Flap Hinge Fairings embedded cleanly into wing underside
    bm_canoes = bmesh.new()
    for side in (-1.0, 1.0):
        for cx in (1.16, 2.04, 2.82):
            p_h = Vector(wing_surface_point(side * cx, 1.0 - P["flap_chord_frac"], upper=False))
            c_specs = [
                ( 0.095, 0.004, 0.005,  0.012),
                ( 0.048, 0.014, 0.018,  0.004),
                (-0.015, 0.016, 0.022,  0.000),
                (-0.088, 0.011, 0.015,  0.002),
                (-0.140, 0.003, 0.004,  0.008),
            ]
            c_rings = [
                [(p_h.x + rx * math.cos(2 * math.pi * i / 16), p_h.y + dy, p_h.z + dz + rz * math.sin(2 * math.pi * i / 16)) for i in range(16)]
                for dy, rx, rz, dz in c_specs
            ]
            loft_rings(bm_canoes, c_rings, closed_ring=True, cap_start=True, cap_end=True)
    objs.append(finalize_bm(bm_canoes, "Wing_FlapTrack_Canoes", col, mats["pearl_white"], smooth=True, sharp_angle_deg=45.0))

    # 3. Recessed Fuel Filler Caps w/ Twist Latches
    bm_fuel = bmesh.new()
    for side in (-1.0, 1.0):
        px, py, pz = wing_surface_point(side * P["fuel_cap_x"], P["fuel_cap_u"], upper=True)
        rings = [
            [(px + 0.042 * math.cos(2 * math.pi * i / 24), py + 0.042 * math.sin(2 * math.pi * i / 24), pz - 0.004) for i in range(24)],
            [(px + 0.042 * math.cos(2 * math.pi * i / 24), py + 0.042 * math.sin(2 * math.pi * i / 24), pz + 0.0025) for i in range(24)],
            [(px + 0.031 * math.cos(2 * math.pi * i / 24), py + 0.031 * math.sin(2 * math.pi * i / 24), pz + 0.0025) for i in range(24)],
            [(px + 0.031 * math.cos(2 * math.pi * i / 24), py + 0.031 * math.sin(2 * math.pi * i / 24), pz - 0.002) for i in range(24)],
        ]
        loft_rings(bm_fuel, rings, closed_ring=True, cap_start=False, cap_end=True)
        build_bishop_pipe(bm_fuel, [(px - 0.021, py, pz + 0.005), (px + 0.021, py, pz + 0.005)], radii=0.0038, segments=10)
    objs.append(finalize_bm(bm_fuel, "Wing_Fuel_Caps", col, mats["stainless"], smooth=True, sharp_angle_deg=40.0))

    # 4. Swept Airfoil-Blade Heated Pitot Mast + Static Port under Left Wing
    bm_pitot = bmesh.new()
    pt = Vector(wing_surface_point(P["pitot_x"], P["pitot_u"], upper=False))
    mast_rings = [
        [(pt.x + 0.007 * math.sin(2 * math.pi * i / 14), pt.y + 0.026 * math.cos(2 * math.pi * i / 14), pt.z + 0.008) for i in range(14)],
        [(pt.x + 0.005 * math.sin(2 * math.pi * i / 14), pt.y - 0.020 + 0.018 * math.cos(2 * math.pi * i / 14), pt.z - 0.088) for i in range(14)],
    ]
    loft_rings(bm_pitot, mast_rings, closed_ring=True, cap_start=True, cap_end=True)
    build_bishop_pipe(bm_pitot, [(pt.x, pt.y - 0.028, pt.z - 0.088), (pt.x, pt.y + 0.125, pt.z - 0.088)], radii=[0.0052, 0.0036], segments=14, hollow_inner_ratio=0.60)
    st_pt = Vector(wing_surface_point(P["pitot_x"] - 0.16, 0.42, upper=False))
    build_bishop_pipe(bm_pitot, [(st_pt.x, st_pt.y, st_pt.z + 0.003), (st_pt.x, st_pt.y, st_pt.z - 0.004)], radii=0.011, segments=14, hollow_inner_ratio=0.50)
    objs.append(finalize_bm(bm_pitot, "Wing_Pitot_StaticPort", col, mats["stainless"], smooth=True, sharp_angle_deg=45.0))

    # 5. Stall-Warning Vane
    bm_stall = bmesh.new()
    sv = Vector(wing_surface_point(P["stall_vane_x"], 0.012, upper=False))
    build_bishop_pipe(bm_stall, [(sv.x - 0.016, sv.y - 0.005, sv.z), (sv.x + 0.016, sv.y - 0.005, sv.z)], radii=0.006, segments=10)
    build_bishop_pipe(bm_stall, [(sv.x, sv.y, sv.z), (sv.x, sv.y + 0.032, sv.z - 0.006)], radii=[0.0038, 0.0020], segments=10)
    objs.append(finalize_bm(bm_stall, "Wing_StallWarning_Vane", col, mats["stainless"], smooth=True, sharp_angle_deg=45.0))

    # 6. Sleek Sculpted Aerodynamic Wingtip Nav/Strobe Light Pods (dark housing + red/green LED + rear white strobe + clear lens)
    for side, tag, led_mat in ((-1.0, "L", mats["led_red"]), (1.0, "R", mats["led_green"])):
        y_le_t, c_t, z_t, _, _ = wing_planform_at(P["wing_winglet_x_start"])
        # Seat cleanly along outboard leading edge of wingtip elbow
        tx = side * (P["wing_winglet_x_start"] + 0.095)
        ty = y_le_t - 0.070
        tz = z_t + 0.048

        # Dark anodized recessed pod base fairing blended into winglet elbow
        bm_pod = bmesh.new()
        pod_rings = [
            [(tx + side * (rx * math.cos(2 * math.pi * i / 16) - 0.010), ty + dy, tz + rz * math.sin(2 * math.pi * i / 16)) for i in range(16)]
            for dy, rx, rz in [(0.080, 0.006, 0.006), (0.045, 0.018, 0.016), (-0.055, 0.018, 0.016), (-0.125, 0.014, 0.013), (-0.175, 0.005, 0.005)]
        ]
        loft_rings(bm_pod, pod_rings, closed_ring=True, cap_start=True, cap_end=True)
        objs.append(finalize_bm(bm_pod, f"Wingtip_LightPod_Base_{tag}", col, mats["dark_metal"], smooth=True, sharp_angle_deg=45.0))

        # Crisp recessed Red (L) / Green (R) forward nav LED emitter
        bm_nav = bmesh.new()
        build_bishop_pipe(bm_nav, [(tx + side * 0.004, ty + 0.010, tz), (tx + side * 0.010, ty + 0.044, tz)], radii=0.0085, segments=12)
        objs.append(finalize_bm(bm_nav, f"Wingtip_NavLight_{tag}", col, led_mat, smooth=True, sharp_angle_deg=45.0))

        # Crisp rear white strobe LED emitter
        bm_st = bmesh.new()
        build_bishop_pipe(bm_st, [(tx + side * 0.004, ty - 0.060, tz), (tx + side * 0.010, ty - 0.095, tz)], radii=0.0075, segments=12)
        objs.append(finalize_bm(bm_st, f"Wingtip_StrobeLight_{tag}", col, mats["led_white"], smooth=True, sharp_angle_deg=45.0))

        # Flush crystal-clear curved aerodynamic lens cover enclosing both LEDs
        bm_nl = bmesh.new()
        nl_rings = []
        for k in range(10):
            u = k / 9.0
            py = ty + 0.068 - 0.215 * u
            env = math.sin(math.pi * (0.10 + 0.80 * u))
            nl_rings.append([(tx + side * (0.024 * env * math.cos(a) - 0.002), py, tz + 0.020 * env * math.sin(a)) for a in [-1.45 + 2.9 * j / 8.0 for j in range(9)]])
        loft_rings(bm_nl, nl_rings, closed_ring=False, cap_start=False, cap_end=False)
        orient_normals_away_from(bm_nl, (tx - side * 0.20, ty, tz))
        objs.append(finalize_bm(bm_nl, f"Wingtip_LightLens_{tag}", col, mats["lens_clear"], smooth=True, sharp_angle_deg=None, recalc_normals=False))

    # 7. Static Discharge Wicks
    bm_wicks = bmesh.new()
    for side in (-1.0, 1.0):
        for wx in (5.56, 5.66):
            p_te = Vector(wing_surface_point(side * wx, 1.0, True))
            build_bishop_pipe(bm_wicks, [tuple(p_te), (p_te.x, p_te.y - 0.11, p_te.z)], radii=[0.0022, 0.0011], segments=8)
    objs.append(finalize_bm(bm_wicks, "Wing_Static_Wicks", col, mats["dark_metal"], smooth=True, sharp_angle_deg=45.0))

    return objs


def build_wings_controls(mats: dict) -> list[bpy.types.Object]:
    col = ensure_collection("02_Wings_Controls")
    objs: list[bpy.types.Object] = []
    for side, tag in ((-1.0, "L"), (1.0, "R")):
        objs.extend(_build_main_wing_and_winglet(side, tag, col, mats))
        objs.extend(_build_wing_control_surface(f"flap_{tag}", f"pivot_flap_{tag}", side, P["flap_x_in"], P["flap_x_out"], P["flap_chord_frac"], col, mats))
        objs.extend(_build_wing_control_surface(f"aileron_{tag}", f"pivot_aileron_{tag}", side, P["aileron_x_in"], P["aileron_x_out"], P["aileron_chord_frac"], col, mats))
    objs.extend(_build_wing_hardware(col, mats))
    return objs
