"""
mod02_wings_controls.py (v2 Photoreal) - High-LOD 48-pt airfoil composite wings,
12-station graceful swept blended winglets, hinge-aligned movable flaps & ailerons,
clean single-body teardrop flap-track canoes, recessed fuel caps w/ twist latches,
hollow pitot + static port, stall-warning vane, recessed LED landing pod w/ twin
chrome reflector bowls & outward-normal curved lens, flush wingtip nav/strobe pods, static wicks.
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
    bm = bmesh.new()
    x_list = [
        (P["wing_root_x"], 1.0),
        (0.68, 1.0),
        (P["flap_x_in"], 1.0 - P["flap_chord_frac"] - 0.014),
        (1.15, 1.0 - P["flap_chord_frac"] - 0.014),
        (1.62, 1.0 - P["flap_chord_frac"] - 0.014),
        (P["wing_kink_x"], 1.0 - P["flap_chord_frac"] - 0.014),
        (2.55, 1.0 - P["flap_chord_frac"] - 0.014),
        (P["flap_x_out"], 1.0 - P["flap_chord_frac"] - 0.014),
        (0.5 * (P["flap_x_out"] + P["aileron_x_in"]), 1.0),
        (P["aileron_x_in"], 1.0 - P["aileron_chord_frac"] - 0.014),
        (3.60, 1.0 - P["aileron_chord_frac"] - 0.014),
        (4.25, 1.0 - P["aileron_chord_frac"] - 0.014),
        (4.90, 1.0 - P["aileron_chord_frac"] - 0.014),
        (P["aileron_x_out"], 1.0 - P["aileron_chord_frac"] - 0.014),
        (5.56, 1.0),
        (5.70, 1.0),
        (P["wing_winglet_x_start"], 1.0),
    ]
    n_pts = 48
    rings = [_wing_section_ring(side, ax, u_max=um, n_pts=n_pts) for ax, um in x_list]
    if side < 0.0:
        rings = [list(reversed(r)) for r in rings]

    # 12-station smooth C1 blended upswept DA40 NG winglet ending at exact half-span (5.970 m)
    y_le_t, c_t, z_t, tc_t, _ = wing_planform_at(P["wing_winglet_x_start"])
    w_steps = 12
    dx_total = P["wing_half_span"] - P["wing_winglet_x_start"]
    dz_total = P["winglet_height"]
    for s in range(1, w_steps + 1):
        t = s / w_steps
        t_smooth = t * t * (3.0 - 2.0 * t)
        ang_turn = t_smooth * (math.pi * 0.5 - math.radians(P["winglet_cant_deg"]))
        cur_x = P["wing_winglet_x_start"] + dx_total * (1.0 - math.pow(1.0 - t, 1.45))
        cur_z = z_t + dz_total * math.pow(t, 1.45)
        cur_y_le = y_le_t + P["winglet_sweep_y"] * math.pow(t, 1.15)
        cur_c = c_t + (P["winglet_tip_chord"] - c_t) * t
        cur_tc = tc_t * (1.0 - 0.28 * t)

        nx = -side * math.sin(ang_turn)
        nz = math.cos(ang_turn)
        ring = []
        for i in range(n_pts):
            a = 2.0 * math.pi * i / n_pts
            u = 0.5 * (1.0 - math.cos(a))
            zu, zl = airfoil_z_offsets(u, cur_tc, camber=0.012 * (1.0 - t))
            off = (zu if a <= math.pi else zl) * cur_c
            ring.append((side * cur_x + nx * off, cur_y_le - u * cur_c, cur_z + nz * off))
        if side < 0.0:
            ring.reverse()
        rings.append(ring)

    u_uv = [i / (len(rings) - 1) for i in range(len(rings))]
    loft_rings(bm, rings, closed_ring=True, cap_start=True, cap_end=True, uv_u_vals=u_uv)
    return [finalize_bm(bm, f"Wing_Main_{tag}", col, mats["wing_livery"], smooth=True, sharp_angle_deg=44.0, uv_scale=None)]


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
        if side < 0.0:
            ring.reverse()
        rings.append(ring)

    loft_rings(bm, rings, closed_ring=True, cap_start=True, cap_end=True)
    obj = finalize_bm(bm, name, col, mats["pearl_white"], smooth=True, sharp_angle_deg=42.0, uv_scale=1.5)
    p_in, p_out = wing_hinge_line(side, x_in, x_out, chord_frac)
    origin, x_ax, y_ax, z_ax = create_hinge_frame_from_endpoints(p_in, p_out, approx_up=(0.0, 0.0, 1.0))
    piv = rebase_object_to_frame(obj, origin, x_ax, y_ax, z_ax, col=col, pivot_name=pivot_name)
    return [piv, obj]


def _build_wing_hardware(col: bpy.types.Collection, mats: dict) -> list[bpy.types.Object]:
    objs = []

    # 1. Clean Single-Body Teardrop Flap Track Canoes (3 per wing, seated cleanly into wing underside)
    bm_canoes = bmesh.new()
    for side in (-1.0, 1.0):
        for cx in (1.18, 2.04, 2.82):
            p_h = Vector(wing_surface_point(side * cx, 1.0 - P["flap_chord_frac"], upper=False))
            c_specs = [
                ( 0.130, 0.004, 0.005,  0.004),
                ( 0.075, 0.018, 0.020, -0.006),
                ( 0.005, 0.023, 0.026, -0.012),
                (-0.080, 0.019, 0.024, -0.011),
                (-0.165, 0.010, 0.014, -0.006),
                (-0.220, 0.003, 0.005, -0.001),
            ]
            c_rings = [
                [(p_h.x + rx * math.cos(2 * math.pi * i / 18), p_h.y + dy, p_h.z + dz + rz * math.sin(2 * math.pi * i / 18)) for i in range(18)]
                for dy, rx, rz, dz in c_specs
            ]
            loft_rings(bm_canoes, c_rings, closed_ring=True, cap_start=True, cap_end=True)
    objs.append(finalize_bm(bm_canoes, "Wing_FlapTrack_Canoes", col, mats["pearl_white"], smooth=True, sharp_angle_deg=45.0))

    # 2. Recessed Fuel Filler Caps with Twist Latches (both wings)
    bm_fuel = bmesh.new()
    for side in (-1.0, 1.0):
        px, py, pz = wing_surface_point(side * P["fuel_cap_x"], P["fuel_cap_u"], upper=True)
        rings = [
            [(px + 0.044 * math.cos(2 * math.pi * i / 24), py + 0.044 * math.sin(2 * math.pi * i / 24), pz - 0.004) for i in range(24)],
            [(px + 0.044 * math.cos(2 * math.pi * i / 24), py + 0.044 * math.sin(2 * math.pi * i / 24), pz + 0.003) for i in range(24)],
            [(px + 0.032 * math.cos(2 * math.pi * i / 24), py + 0.032 * math.sin(2 * math.pi * i / 24), pz + 0.003) for i in range(24)],
            [(px + 0.032 * math.cos(2 * math.pi * i / 24), py + 0.032 * math.sin(2 * math.pi * i / 24), pz - 0.002) for i in range(24)],
        ]
        loft_rings(bm_fuel, rings, closed_ring=True, cap_start=False, cap_end=True)
        build_bishop_pipe(bm_fuel, [(px - 0.022, py, pz + 0.0055), (px + 0.022, py, pz + 0.0055)], radii=0.004, segments=10)
    objs.append(finalize_bm(bm_fuel, "Wing_Fuel_Caps", col, mats["stainless"], smooth=True, sharp_angle_deg=40.0))

    # 3. Pitot Tube & Static Port under Left Wing
    bm_pitot = bmesh.new()
    pt = Vector(wing_surface_point(P["pitot_x"], P["pitot_u"], upper=False))
    build_bishop_pipe(bm_pitot, [(pt.x, pt.y, pt.z + 0.008), (pt.x, pt.y - 0.022, pt.z - 0.095)], radii=[0.009, 0.0065], segments=14)
    build_bishop_pipe(bm_pitot, [(pt.x, pt.y - 0.025, pt.z - 0.095), (pt.x, pt.y + 0.145, pt.z - 0.095)], radii=[0.0065, 0.0042], segments=16, hollow_inner_ratio=0.60)
    st_pt = Vector(wing_surface_point(P["pitot_x"] - 0.16, 0.42, upper=False))
    build_bishop_pipe(bm_pitot, [(st_pt.x, st_pt.y, st_pt.z + 0.003), (st_pt.x, st_pt.y, st_pt.z - 0.005)], radii=0.012, segments=16, hollow_inner_ratio=0.50)
    objs.append(finalize_bm(bm_pitot, "Wing_Pitot_StaticPort", col, mats["stainless"], smooth=True, sharp_angle_deg=45.0))

    # 4. Stall-Warning Vane on Left Wing Leading Edge
    bm_stall = bmesh.new()
    sv = Vector(wing_surface_point(P["stall_vane_x"], 0.012, upper=False))
    build_bishop_pipe(bm_stall, [(sv.x - 0.018, sv.y - 0.006, sv.z), (sv.x + 0.018, sv.y - 0.006, sv.z)], radii=0.007, segments=10)
    build_bishop_pipe(bm_stall, [(sv.x, sv.y, sv.z), (sv.x, sv.y + 0.036, sv.z - 0.008)], radii=[0.0042, 0.0022], segments=10)
    objs.append(finalize_bm(bm_stall, "Wing_StallWarning_Vane", col, mats["stainless"], smooth=True, sharp_angle_deg=45.0))

    # 5. Recessed Landing / Taxi LED Light Pod in Left Wing Leading Edge
    lp_u = Vector(wing_surface_point(P["landing_light_x"], 0.015, upper=True))
    lp_l = Vector(wing_surface_point(P["landing_light_x"], 0.015, upper=False))
    lc = 0.5 * (lp_u + lp_l)
    bm_lh = bmesh.new()
    lh_rings = [
        [(lc.x + 0.11 * math.cos(2 * math.pi * i / 24), lc.y - 0.048, lc.z + 0.034 * math.sin(2 * math.pi * i / 24)) for i in range(24)],
        [(lc.x + 0.11 * math.cos(2 * math.pi * i / 24), lc.y + 0.008, lc.z + 0.034 * math.sin(2 * math.pi * i / 24)) for i in range(24)],
    ]
    loft_rings(bm_lh, lh_rings, closed_ring=True, cap_start=True, cap_end=False)
    objs.append(finalize_bm(bm_lh, "Wing_LandingLight_Housing", col, mats["dark_metal"], smooth=True, sharp_angle_deg=45.0))

    bm_ref = bmesh.new()
    bm_led = bmesh.new()
    for dx in (-0.046, 0.046):
        ref_rings = [
            [(lc.x + dx + 0.010 * math.cos(2 * math.pi * i / 20), lc.y - 0.040, lc.z + 0.010 * math.sin(2 * math.pi * i / 20)) for i in range(20)],
            [(lc.x + dx + 0.030 * math.cos(2 * math.pi * i / 20), lc.y - 0.004, lc.z + 0.025 * math.sin(2 * math.pi * i / 20)) for i in range(20)],
        ]
        loft_rings(bm_ref, ref_rings, closed_ring=True, cap_start=True, cap_end=False)
        build_bishop_pipe(bm_led, [(lc.x + dx, lc.y - 0.036, lc.z), (lc.x + dx, lc.y - 0.016, lc.z)], radii=0.010, segments=14)
    objs.append(finalize_bm(bm_ref, "Wing_LandingLight_Reflector", col, mats["chrome"], smooth=True, sharp_angle_deg=45.0))
    objs.append(finalize_bm(bm_led, "Wing_LandingLight_LEDs", col, mats["led_white"], smooth=True, sharp_angle_deg=45.0))

    bm_lens = bmesh.new()
    lens_rings = []
    for k in range(9):
        ang_x = -0.5 * math.pi + math.pi * k / 8.0
        px = lc.x + 0.112 * math.sin(ang_x)
        py_bow = lc.y + 0.010 + 0.012 * math.cos(ang_x)
        ring = [(px, py_bow + 0.008 * math.cos(a), lc.z + 0.036 * math.sin(a)) for a in [-1.2, -0.8, -0.4, 0.0, 0.4, 0.8, 1.2]]
        lens_rings.append(ring)
    loft_rings(bm_lens, lens_rings, closed_ring=False, cap_start=False, cap_end=False)
    orient_normals_away_from(bm_lens, (lc.x, lc.y - 0.25, lc.z))
    objs.append(finalize_bm(bm_lens, "Wing_LandingLight_Lens", col, mats["lens_clear"], smooth=True, sharp_angle_deg=None, recalc_normals=False))

    # 6. Flush Wingtip Navigation & Strobe Lights (Red L, Green R, White Rear Strobe + Clear Curved Lenses)
    for side, tag, led_mat in ((-1.0, "L", mats["led_red"]), (1.0, "R", mats["led_green"])):
        y_le_t, c_t, z_t, _, _ = wing_planform_at(P["wing_winglet_x_start"])
        tx = side * (P["wing_winglet_x_start"] + 0.018)
        ty = y_le_t - 0.085
        tz = z_t + 0.042

        bm_nav = bmesh.new()
        build_bishop_pipe(bm_nav, [(tx - side * 0.012, ty - 0.025, tz), (tx + side * 0.010, ty + 0.030, tz)], radii=0.014, segments=14)
        objs.append(finalize_bm(bm_nav, f"Wingtip_NavLight_{tag}", col, led_mat, smooth=True, sharp_angle_deg=45.0))

        bm_st = bmesh.new()
        build_bishop_pipe(bm_st, [(tx, ty - 0.135, tz + 0.01), (tx + side * 0.014, ty - 0.175, tz + 0.01)], radii=0.011, segments=14)
        objs.append(finalize_bm(bm_st, f"Wingtip_StrobeLight_{tag}", col, mats["led_white"], smooth=True, sharp_angle_deg=45.0))

        bm_nl = bmesh.new()
        nl_rings = []
        for k in range(9):
            u = k / 8.0
            py = ty + 0.068 - 0.27 * u
            rad_z = 0.025 * math.sin(math.pi * (0.14 + 0.72 * u))
            ring = [(tx + side * (0.024 * math.cos(a) + 0.004), py, tz + rad_z * math.sin(a)) for a in [-1.4 + 2.8 * j / 6.0 for j in range(7)]]
            nl_rings.append(ring)
        loft_rings(bm_nl, nl_rings, closed_ring=False, cap_start=False, cap_end=False)
        orient_normals_away_from(bm_nl, (tx - side * 0.20, ty, tz))
        objs.append(finalize_bm(bm_nl, f"Wingtip_LightLens_{tag}", col, mats["lens_clear"], smooth=True, sharp_angle_deg=None, recalc_normals=False))

    # 7. Static Discharge Wicks
    bm_wicks = bmesh.new()
    for side in (-1.0, 1.0):
        for wx in (5.58, 5.74):
            p_te = Vector(wing_surface_point(side * wx, 1.0, True))
            build_bishop_pipe(bm_wicks, [tuple(p_te), (p_te.x, p_te.y - 0.11, p_te.z)], radii=[0.0025, 0.0012], segments=8)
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
