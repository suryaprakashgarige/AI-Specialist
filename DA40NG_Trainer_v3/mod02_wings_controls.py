"""
mod02_wings_controls.py (v3 True DA40 NG) -
- True glider-derived DA40 NG wing planform: constant rectangular inboard chord (1.32 m to 40% span)
  transitioning to sleek sailplane taper & tall (0.42 m), swept, slender blended winglets.
- Fixed left-wing UV parity (uses flip_winding instead of ring.reverse -> boarding wing-walk mats
  sit cleanly on the UPPER inboard surface of BOTH left and right wings!).
- Real topological leading-edge bay cutout in Wing_Main_L between x=-1.16 and x=-1.42 exposing
  recessed dark reflector bay, twin chrome parabolic reflector bowls, white LEDs, and flush clear lens!
- Hinge-aligned flaps & ailerons, sleek compact flap hinge fairings, heated airfoil-blade pitot tube,
  static port, stall-warning vane, flush wingtip nav/strobe pods, recessed fuel caps, static wicks.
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
    wing_hinge_line,
    wing_planform_at,
    wing_surface_point,
)


def _wing_section_ring(side: float, abs_x: float, u_max: float = 1.0, n_pts: int = 48) -> list[tuple[float, float, float]]:
    ring = []
    for i in range(n_pts):
        ang = 2.0 * math.pi * i / n_pts
        u = u_max * 0.5 * (1.0 - math.cos(ang))
        upper = ang <= math.pi
        ring.append(wing_surface_point(side * abs_x, u, upper=upper))
    return ring


def _build_main_wing_and_winglet(side: float, tag: str, col: bpy.types.Collection, mats: dict) -> list[bpy.types.Object]:
    objs = []
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.verify()

    # Stations include exact landing light cutout bounds (1.16, 1.42) on left wing!
    x_list = [
        (P["wing_root_x"], 1.0),
        (0.66, 1.0),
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
    rings = [_wing_section_ring(side, ax, u_max=um, n_pts=n_pts) for ax, um in x_list]

    # 14-station graceful tall swept DA40 NG sailplane blended winglet reaching exact ±5.970 m
    y_le_t, c_t, z_t, tc_t, _ = wing_planform_at(P["wing_winglet_x_start"])
    w_steps = 14
    dx_total = P["wing_half_span"] - P["wing_winglet_x_start"]   # 0.290 m generous bend radius
    dz_total = P["winglet_height"]                                # 0.420 m tall slender winglet
    for s in range(1, w_steps + 1):
        t = s / w_steps
        t_s = t * t * (3.0 - 2.0 * t)
        # Smooth circular quarter-arc elbow turning upward to ~76 deg cant
        ang_turn = t_s * math.radians(76.0)
        cur_x = P["wing_winglet_x_start"] + dx_total * math.sin(t * math.pi * 0.5)
        cur_z = z_t + dz_total * (1.0 - math.cos(t * math.pi * 0.5))
        cur_y_le = y_le_t + P["winglet_sweep_y"] * math.pow(t, 1.25)
        cur_c = c_t + (P["winglet_tip_chord"] - c_t) * math.pow(t, 0.90)
        cur_tc = tc_t * (1.0 - 0.30 * t)

        nx = -side * math.sin(ang_turn)
        nz = math.cos(ang_turn)
        ring = []
        for i in range(n_pts):
            a = 2.0 * math.pi * i / n_pts
            u = 0.5 * (1.0 - math.cos(a))
            zu, zl = airfoil_z_offsets(u, cur_tc, camber=0.010 * (1.0 - t))
            off = (zu if a <= math.pi else zl) * cur_c
            ring.append((side * cur_x + nx * off, cur_y_le - u * cur_c, cur_z + nz * off))
        rings.append(ring)

    # Loft manually so we can cleanly open the leading-edge landing light bay on Left Wing (r == 3: x in [1.16, 1.42])
    n_rings = len(rings)
    vert_rings = [[bm.verts.new(p) for p in ring] for ring in rings]
    flip = side < 0.0

    # Indices near leading edge (ang near 0 or 2*pi -> i in [0..5] or [n_pts-5..n_pts-1], u <= 0.14)
    le_cut_indices = set(range(0, 6)) | set(range(n_pts - 6, n_pts))
    bm_bay = bmesh.new() if side < 0.0 else None
    bm_lens = bmesh.new() if side < 0.0 else None

    for r in range(n_rings - 1):
        u0 = r / (n_rings - 1)
        u1 = (r + 1) / (n_rings - 1)
        is_ll_bay = (side < 0.0) and (r == 3)  # Exact bay between x=-1.16 and x=-1.42
        for i in range(n_pts):
            j = (i + 1) % n_pts
            v0 = i / n_pts
            v1 = (i + 1) / n_pts
            if is_ll_bay and (i in le_cut_indices):
                # Build crystal-clear flush curved aerodynamic lens following exact airfoil LE!
                p00, p01 = rings[r][i], rings[r][j]
                p10, p11 = rings[r + 1][i], rings[r + 1][j]
                lv = [bm_lens.verts.new(p) for p in (p00, p10, p11, p01)]
                try:
                    bm_lens.faces.new(lv)
                except ValueError:
                    pass
                continue
            try:
                if flip:
                    f = bm.faces.new((vert_rings[r][i], vert_rings[r + 1][i], vert_rings[r + 1][j], vert_rings[r][j]))
                    f.loops[0][uv_layer].uv = (u0, v0)
                    f.loops[1][uv_layer].uv = (u1, v0)
                    f.loops[2][uv_layer].uv = (u1, v1)
                    f.loops[3][uv_layer].uv = (u0, v1)
                else:
                    f = bm.faces.new((vert_rings[r][i], vert_rings[r][j], vert_rings[r + 1][j], vert_rings[r + 1][i]))
                    f.loops[0][uv_layer].uv = (u0, v0)
                    f.loops[1][uv_layer].uv = (u0, v1)
                    f.loops[2][uv_layer].uv = (u1, v1)
                    f.loops[3][uv_layer].uv = (u1, v0)
            except ValueError:
                pass

    # Cap root & winglet tip cleanly
    for idx_r, rev_cap in ((0, not flip), (n_rings - 1, flip)):
        c_pt = sum((Vector(p) for p in rings[idx_r]), Vector((0.0, 0.0, 0.0))) / n_pts
        vc = bm.verts.new(c_pt)
        for i in range(n_pts):
            j = (i + 1) % n_pts
            try:
                tri = (vc, vert_rings[idx_r][j], vert_rings[idx_r][i]) if rev_cap else (vc, vert_rings[idx_r][i], vert_rings[idx_r][j])
                bm.faces.new(tri)
            except ValueError:
                pass

    objs.append(finalize_bm(bm, f"Wing_Main_{tag}", col, mats["wing_livery"], smooth=True, sharp_angle_deg=44.0, uv_scale=None))

    # Build real recessed LED Landing/Taxi Reflector Cavity inside the opened Left Wing bay!
    if side < 0.0 and bm_bay is not None and bm_lens is not None:
        x_mid = -1.29
        p_u = Vector(wing_surface_point(x_mid, 0.04, True))
        p_l = Vector(wing_surface_point(x_mid, 0.04, False))
        lc = 0.5 * (p_u + p_l)

        # Dark recessed interior bay box sealed behind the exact cutout opening
        bay_loop = [rings[3][i] for i in list(range(n_pts - 6, n_pts)) + list(range(0, 7))]
        bay_loop2 = [rings[4][i] for i in list(range(n_pts - 6, n_pts)) + list(range(0, 7))]
        back_loop1 = [(p[0], p[1] - 0.11, p[2]) for p in bay_loop]
        back_loop2 = [(p[0], p[1] - 0.11, p[2]) for p in bay_loop2]
        loft_rings(bm_bay, [bay_loop, back_loop1], closed_ring=False, cap_start=False, cap_end=False)
        loft_rings(bm_bay, [back_loop2, bay_loop2], closed_ring=False, cap_start=False, cap_end=False)
        loft_rings(bm_bay, [back_loop1, back_loop2], closed_ring=False, cap_start=False, cap_end=False)
        # Top & bottom walls of bay
        loft_rings(bm_bay, [[bay_loop[0], bay_loop2[0]], [back_loop1[0], back_loop2[0]]], closed_ring=False, cap_start=False, cap_end=False)
        loft_rings(bm_bay, [[bay_loop[-1], bay_loop2[-1]], [back_loop1[-1], back_loop2[-1]]], closed_ring=False, cap_start=False, cap_end=False)
        objs.append(finalize_bm(bm_bay, "Wing_LandingLight_Housing", col, mats["dark_metal"], smooth=False, sharp_angle_deg=35.0))

        # Twin parabolic chrome reflector bowls + high-output white LED emitters
        bm_ref = bmesh.new()
        bm_led = bmesh.new()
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


def _build_wing_control_surface(
    name: str,
    pivot_name: str,
    side: float,
    x_in: float,
    x_out: float,
    chord_frac: float,
    col: bpy.types.Collection,
    mats: dict,
) -> list[bpy.types.Object]:
    bm = bmesh.new()
    u_h = 1.0 - chord_frac
    n_span = 12
    n_prof = 24
    rings = []
    for k in range(n_span):
        t = k / (n_span - 1)
        ax = x_in + t * (x_out - x_in)
        p_u = Vector(wing_surface_point(side * ax, u_h, True))
        p_l = Vector(wing_surface_point(side * ax, u_h, False))
        p_te = Vector(wing_surface_point(side * ax, 1.0, True))
        p_mid = 0.5 * (p_u + p_l)
        half_t = 0.5 * (p_u - p_l).length
        c_vec = p_te - p_mid
        up_vec = (p_u - p_l).normalized()
        fwd_vec = (-c_vec).normalized()

        ring = []
        for i in range(n_prof):
            ang = 2.0 * math.pi * i / n_prof
            if ang <= math.pi * 0.5 or ang >= math.pi * 1.5:
                pt = p_mid + fwd_vec * (half_t * 0.85 * math.cos(ang)) + up_vec * (half_t * math.sin(ang))
            else:
                frac = (ang - math.pi * 0.5) / math.pi
                s_side = 1.0 - 2.0 * frac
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

    # 1. Sleek Low-Profile Flap Hinge Fairings (tucked snugly under flap hinge — zero duckbill crease!)
    bm_canoes = bmesh.new()
    for side in (-1.0, 1.0):
        for cx in (1.16, 2.04, 2.82):
            p_h = Vector(wing_surface_point(side * cx, 1.0 - P["flap_chord_frac"], upper=False))
            c_specs = [
                ( 0.090, 0.005, 0.006,  0.006),
                ( 0.045, 0.014, 0.018, -0.005),
                (-0.020, 0.015, 0.020, -0.010),
                (-0.095, 0.010, 0.014, -0.007),
                (-0.145, 0.003, 0.004,  0.000),
            ]
            c_rings = [
                [(p_h.x + rx * math.cos(2 * math.pi * i / 16), p_h.y + dy, p_h.z + dz + rz * math.sin(2 * math.pi * i / 16)) for i in range(16)]
                for dy, rx, rz, dz in c_specs
            ]
            loft_rings(bm_canoes, c_rings, closed_ring=True, cap_start=True, cap_end=True)
    objs.append(finalize_bm(bm_canoes, "Wing_FlapTrack_Canoes", col, mats["pearl_white"], smooth=True, sharp_angle_deg=45.0))

    # 2. Recessed Fuel Filler Caps w/ Twist Latches (both wings)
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

    # 3. Sculpted Swept Airfoil-Blade Heated Pitot Mast + Static Port under Left Wing
    bm_pitot = bmesh.new()
    pt = Vector(wing_surface_point(P["pitot_x"], P["pitot_u"], upper=False))
    # Streamlined airfoil-section mast pylon (replaces clunky round wire!)
    mast_rings = [
        [(pt.x + 0.007 * math.sin(2 * math.pi * i / 14), pt.y + 0.026 * math.cos(2 * math.pi * i / 14), pt.z + 0.008) for i in range(14)],
        [(pt.x + 0.005 * math.sin(2 * math.pi * i / 14), pt.y - 0.020 + 0.018 * math.cos(2 * math.pi * i / 14), pt.z - 0.088) for i in range(14)],
    ]
    loft_rings(bm_pitot, mast_rings, closed_ring=True, cap_start=True, cap_end=True)
    # Slim hollow stainless probe tube
    build_bishop_pipe(bm_pitot, [(pt.x, pt.y - 0.028, pt.z - 0.088), (pt.x, pt.y + 0.125, pt.z - 0.088)], radii=[0.0052, 0.0036], segments=14, hollow_inner_ratio=0.60)
    st_pt = Vector(wing_surface_point(P["pitot_x"] - 0.16, 0.42, upper=False))
    build_bishop_pipe(bm_pitot, [(st_pt.x, st_pt.y, st_pt.z + 0.003), (st_pt.x, st_pt.y, st_pt.z - 0.004)], radii=0.011, segments=14, hollow_inner_ratio=0.50)
    objs.append(finalize_bm(bm_pitot, "Wing_Pitot_StaticPort", col, mats["stainless"], smooth=True, sharp_angle_deg=45.0))

    # 4. Stall-Warning Vane on Left Wing Leading Edge
    bm_stall = bmesh.new()
    sv = Vector(wing_surface_point(P["stall_vane_x"], 0.012, upper=False))
    build_bishop_pipe(bm_stall, [(sv.x - 0.016, sv.y - 0.005, sv.z), (sv.x + 0.016, sv.y - 0.005, sv.z)], radii=0.006, segments=10)
    build_bishop_pipe(bm_stall, [(sv.x, sv.y, sv.z), (sv.x, sv.y + 0.032, sv.z - 0.006)], radii=[0.0038, 0.0020], segments=10)
    objs.append(finalize_bm(bm_stall, "Wing_StallWarning_Vane", col, mats["stainless"], smooth=True, sharp_angle_deg=45.0))

    # 5. Flush Wingtip Navigation & Strobe Lights inside Blended Winglet Elbow
    for side, tag, led_mat in ((-1.0, "L", mats["led_red"]), (1.0, "R", mats["led_green"])):
        y_le_t, c_t, z_t, _, _ = wing_planform_at(P["wing_winglet_x_start"])
        tx = side * (P["wing_winglet_x_start"] + 0.145)
        ty = y_le_t - 0.11
        tz = z_t + 0.075

        bm_nav = bmesh.new()
        build_bishop_pipe(bm_nav, [(tx - side * 0.010, ty - 0.022, tz), (tx + side * 0.008, ty + 0.028, tz)], radii=0.013, segments=14)
        objs.append(finalize_bm(bm_nav, f"Wingtip_NavLight_{tag}", col, led_mat, smooth=True, sharp_angle_deg=45.0))

        bm_st = bmesh.new()
        build_bishop_pipe(bm_st, [(tx, ty - 0.125, tz + 0.01), (tx + side * 0.012, ty - 0.165, tz + 0.01)], radii=0.010, segments=14)
        objs.append(finalize_bm(bm_st, f"Wingtip_StrobeLight_{tag}", col, mats["led_white"], smooth=True, sharp_angle_deg=45.0))

        bm_nl = bmesh.new()
        nl_rings = []
        for k in range(9):
            u = k / 8.0
            py = ty + 0.062 - 0.25 * u
            rad_z = 0.023 * math.sin(math.pi * (0.14 + 0.72 * u))
            nl_rings.append([(tx + side * (0.022 * math.cos(a) + 0.004), py, tz + rad_z * math.sin(a)) for a in [-1.4 + 2.8 * j / 6.0 for j in range(7)]])
        loft_rings(bm_nl, nl_rings, closed_ring=False, cap_start=False, cap_end=False)
        orient_normals_away_from(bm_nl, (tx - side * 0.20, ty, tz))
        objs.append(finalize_bm(bm_nl, f"Wingtip_LightLens_{tag}", col, mats["lens_clear"], smooth=True, sharp_angle_deg=None, recalc_normals=False))

    # 6. Static Discharge Wicks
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
