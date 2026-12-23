"""
mod02_wings_controls.py (Airbus_A320neo_v1) -
- Swept 25-deg supercritical low wings with 5-deg dihedral, Yehudi kink, & tall 2.40 m blended Sharklets
  reaching exact ±17.900 m (35.800 m wingspan!)
- All 8 swept wing movable control surfaces rebased under hinge-aligned `pivot_*` Empties:
  `aileron_L/R`, `flap_L/R` (Fowler-style), `slat_L/R` (leading-edge), `spoiler_L/R` (upper-wing speedbrakes)
- 4 sculpted under-wing flap track fairing canoes per wing (8 total)
- Recessed wingtip aerodynamic nav/strobe light pods (Red L / Green R + rear white strobes + clear lenses).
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
    fuselage_inner_half_width_at,
    supercritical_airfoil_z,
    wing_hinge_line,
    wing_planform_at,
    wing_surface_point,
)


def _wing_section_ring(side: float, abs_x: float, u_min: float = 0.0, u_max: float = 1.0, n_pts: int = 44, conform_to_hull: bool = False) -> list[tuple[float, float, float]]:
    ring = []
    for i in range(n_pts):
        ang = 2.0 * math.pi * i / n_pts
        u = u_min + (u_max - u_min) * 0.5 * (1.0 - math.cos(ang))
        px, py, pz = wing_surface_point(side * abs_x, u, upper=(ang <= math.pi))
        if conform_to_hull:
            px = side * fuselage_inner_half_width_at(py, pz, wall_margin=0.050)
        ring.append((px, py, pz))
    return ring


def _build_main_wing_and_sharklet(side: float, tag: str, col: bpy.types.Collection, mats: dict) -> bpy.types.Object:
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.verify()

    # Spanwise stations honoring slat, flap & aileron recess clearances
    u_fl = 1.0 - P["flap_chord_frac"] - 0.012
    u_ai = 1.0 - P["aileron_chord_frac"] - 0.012
    u_sl = P["slat_chord_frac"] + 0.010

    x_specs = [
        (P["wing_root_x"], 0.0, 1.0),
        (2.45, 0.0, 1.0),
        (P["flap_x_in"], 0.0, u_fl),
        (P["slat_x_in"], u_sl, u_fl),
        (4.80, u_sl, u_fl),
        (P["wing_kink_x"], u_sl, u_fl),
        (8.60, u_sl, u_fl),
        (10.50, u_sl, u_fl),
        (P["flap_x_out"], u_sl, u_fl),
        (P["aileron_x_in"], u_sl, u_ai),
        (14.40, u_sl, u_ai),
        (P["aileron_x_out"], u_sl, u_ai),
        (16.75, 0.0, 1.0),
        (P["wing_sharklet_x_start"], 0.0, 1.0),
    ]
    n_pts = 44
    rings = [_wing_section_ring(side, ax, u_min=umin, u_max=umax, n_pts=n_pts, conform_to_hull=(idx == 0)) for idx, (ax, umin, umax) in enumerate(x_specs)]

    # 12-station tall blended A320neo Sharklet (2.40 m tall, reaching exact ±17.900 m!)
    y_le_t, c_t, z_t, tc_t, _ = wing_planform_at(P["wing_sharklet_x_start"])
    w_steps = 12
    dx_tot = P["wing_half_span"] - P["wing_sharklet_x_start"]
    dz_tot = P["sharklet_height"]
    for s in range(1, w_steps + 1):
        t = s / w_steps
        t_s = t * t * (3.0 - 2.0 * t)
        ang_turn = t_s * math.radians(78.0)
        cur_x = P["wing_sharklet_x_start"] + dx_tot * math.sin(t * math.pi * 0.5)
        cur_z = z_t + dz_tot * (1.0 - math.cos(t * math.pi * 0.5))
        cur_y_le = y_le_t + P["sharklet_sweep_y"] * (t ** 1.18)
        cur_c = c_t + (P["sharklet_tip_chord"] - c_t) * (t ** 0.88)
        cur_tc = tc_t * (1.0 - 0.30 * t)
        nx, nz = -side * math.sin(ang_turn), math.cos(ang_turn)
        ring = []
        for i in range(n_pts):
            a = 2.0 * math.pi * i / n_pts
            u = 0.5 * (1.0 - math.cos(a))
            zu, zl = supercritical_airfoil_z(u, cur_tc, camber=0.008 * (1.0 - t))
            off = (zu if a <= math.pi else zl) * cur_c
            ring.append((side * cur_x + nx * off, cur_y_le - u * cur_c, cur_z + nz * off))
        rings.append(ring)

    loft_rings(bm, rings, closed_ring=True, cap_start=True, cap_end=True, flip_winding=(side < 0.0))
    return finalize_bm(bm, f"Wing_Main_{tag}", col, mats["wing_livery"], smooth=True, sharp_angle_deg=44.0, uv_scale=None)


def _build_trailing_control_surface(name: str, pivot_name: str, side: float, x_in: float, x_out: float, chord_frac: float, col: bpy.types.Collection, mats: dict) -> list[bpy.types.Object]:
    bm = bmesh.new()
    u_h = 1.0 - chord_frac
    n_span, n_prof = 10, 20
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
                pt = p_mid + c_vec * dist_te + up_vec * (s_side * half_t * (0.10 + 0.90 * (1.0 - dist_te)))
            ring.append(tuple(pt))
        rings.append(ring)
    loft_rings(bm, rings, closed_ring=True, cap_start=True, cap_end=True, flip_winding=(side < 0.0))
    obj = finalize_bm(bm, name, col, mats["wing_grey"], smooth=True, sharp_angle_deg=42.0, uv_scale=0.5)
    p_in, p_out = wing_hinge_line(side, x_in, x_out, u_h)
    origin, x_ax, y_ax, z_ax = create_hinge_frame_from_endpoints(p_in, p_out, approx_up=(0.0, 0.0, 1.0))
    piv = rebase_object_to_frame(obj, origin, x_ax, y_ax, z_ax, col=col, pivot_name=pivot_name)
    return [piv, obj]


def _build_leading_edge_slat(name: str, pivot_name: str, side: float, x_in: float, x_out: float, chord_frac: float, col: bpy.types.Collection, mats: dict) -> list[bpy.types.Object]:
    bm = bmesh.new()
    n_span, n_prof = 12, 20
    rings = []
    for k in range(n_span):
        ax = x_in + (x_out - x_in) * k / (n_span - 1)
        ring = []
        for i in range(n_prof):
            ang = 2.0 * math.pi * i / n_prof
            u = chord_frac * 0.5 * (1.0 - math.cos(ang))
            px, py, pz = wing_surface_point(side * ax, u, upper=(ang <= math.pi))
            ring.append((px, py, pz))
        rings.append(ring)
    loft_rings(bm, rings, closed_ring=True, cap_start=True, cap_end=True, flip_winding=(side < 0.0))
    obj = finalize_bm(bm, name, col, mats["titanium"], smooth=True, sharp_angle_deg=44.0, uv_scale=0.6)
    p_in, p_out = wing_hinge_line(side, x_in, x_out, chord_frac)
    origin, x_ax, y_ax, z_ax = create_hinge_frame_from_endpoints(p_in, p_out, approx_up=(0.0, 0.0, 1.0))
    piv = rebase_object_to_frame(obj, origin, x_ax, y_ax, z_ax, col=col, pivot_name=pivot_name)
    return [piv, obj]


def _build_upper_spoilers(name: str, pivot_name: str, side: float, col: bpy.types.Collection, mats: dict) -> list[bpy.types.Object]:
    """5 segmented upper-wing Airbus spoiler / speedbrake panels rebased cleanly along their forward hinge line!"""
    bm = bmesh.new()
    x0, x1 = P["spoiler_x_in"], P["spoiler_x_out"]
    u0, u1 = P["spoiler_u_start"], P["spoiler_u_end"]
    n_panels = 5
    span_each = (x1 - x0) / n_panels
    for idx in range(n_panels):
        xa = x0 + idx * span_each + 0.04
        xb = x0 + (idx + 1) * span_each - 0.04
        rings = []
        for ax in (xa, xb):
            p_f = Vector(wing_surface_point(side * ax, u0, True))
            p_a = Vector(wing_surface_point(side * ax, u1, True))
            rings.append([
                (p_f.x, p_f.y, p_f.z + 0.012),
                (p_a.x, p_a.y, p_a.z + 0.012),
                (p_a.x, p_a.y, p_a.z - 0.010),
                (p_f.x, p_f.y, p_f.z - 0.010),
            ])
        loft_rings(bm, rings, closed_ring=True, cap_start=True, cap_end=True, flip_winding=(side < 0.0))
    obj = finalize_bm(bm, name, col, mats["wing_grey"], smooth=True, sharp_angle_deg=35.0, uv_scale=0.5)
    p_in = wing_surface_point(side * x0, u0, True)
    p_out = wing_surface_point(side * x1, u0, True)
    origin, x_ax, y_ax, z_ax = create_hinge_frame_from_endpoints(p_in, p_out, approx_up=(0.0, 0.0, 1.0))
    piv = rebase_object_to_frame(obj, origin, x_ax, y_ax, z_ax, col=col, pivot_name=pivot_name)
    return [piv, obj]


def _build_flap_canoes_and_wingtip_lights(col: bpy.types.Collection, mats: dict) -> list[bpy.types.Object]:
    objs = []

    # 1. 4 Sculpted Under-Wing Flap Track Fairing Canoes per wing (8 total!)
    bm_canoes = bmesh.new()
    canoe_xs = (4.15, 6.95, 9.55, 11.95)
    for side in (-1.0, 1.0):
        for idx, cx in enumerate(canoe_xs):
            scale = 1.0 - 0.14 * idx
            p_h = Vector(wing_surface_point(side * cx, 0.78, upper=False))
            c_specs = [
                ( 0.72 * scale, 0.03 * scale, 0.03 * scale,  0.04),
                ( 0.28 * scale, 0.14 * scale, 0.16 * scale, -0.04),
                (-0.35 * scale, 0.15 * scale, 0.18 * scale, -0.06),
                (-1.05 * scale, 0.10 * scale, 0.12 * scale, -0.03),
                (-1.55 * scale, 0.02 * scale, 0.02 * scale,  0.02),
            ]
            c_rings = [
                [(p_h.x + rx * math.cos(2 * math.pi * i / 14), p_h.y + dy, p_h.z + dz + rz * math.sin(2 * math.pi * i / 14)) for i in range(14)]
                for dy, rx, rz, dz in c_specs
            ]
            loft_rings(bm_canoes, c_rings, closed_ring=True, cap_start=True, cap_end=True)
    objs.append(finalize_bm(bm_canoes, "Wing_FlapTrack_Canoes", col, mats["pearl_white"], smooth=True, sharp_angle_deg=45.0))

    # 2. Recessed Aerodynamic Sharklet Wingtip Nav/Strobe Light Pods (Red L / Green R + Rear White Strobe + Clear Lens)
    for side, tag, led_mat in ((-1.0, "L", mats["led_red"]), (1.0, "R", mats["led_green"])):
        y_le_t, c_t, z_t, _, _ = wing_planform_at(P["wing_sharklet_x_start"])
        tx = side * (P["wing_sharklet_x_start"] + 0.18)
        ty = y_le_t - 0.16
        tz = z_t + 0.14

        bm_pod = bmesh.new()
        pod_rings = [
            [(tx + side * (rx * math.cos(2 * math.pi * i / 14) - 0.02), ty + dy, tz + rz * math.sin(2 * math.pi * i / 14)) for i in range(14)]
            for dy, rx, rz in [(0.16, 0.02, 0.02), (0.08, 0.055, 0.045), (-0.16, 0.055, 0.045), (-0.34, 0.035, 0.032), (-0.46, 0.01, 0.01)]
        ]
        loft_rings(bm_pod, pod_rings, closed_ring=True, cap_start=True, cap_end=True)
        objs.append(finalize_bm(bm_pod, f"Wingtip_LightPod_Base_{tag}", col, mats["dark_trim"], smooth=True, sharp_angle_deg=45.0))

        bm_nav = bmesh.new()
        build_bishop_pipe(bm_nav, [(tx + side * 0.015, ty + 0.02, tz), (tx + side * 0.028, ty + 0.10, tz)], radii=0.026, segments=10)
        objs.append(finalize_bm(bm_nav, f"Wingtip_NavLight_{tag}", col, led_mat, smooth=True, sharp_angle_deg=45.0))

        bm_st = bmesh.new()
        build_bishop_pipe(bm_st, [(tx + side * 0.015, ty - 0.16, tz), (tx + side * 0.028, ty - 0.26, tz)], radii=0.022, segments=10)
        objs.append(finalize_bm(bm_st, f"Wingtip_StrobeLight_{tag}", col, mats["led_white"], smooth=True, sharp_angle_deg=45.0))

        bm_nl = bmesh.new()
        nl_rings = []
        for k in range(8):
            u = k / 7.0
            py = ty + 0.14 - 0.50 * u
            env = math.sin(math.pi * (0.12 + 0.76 * u))
            nl_rings.append([(tx + side * (0.068 * env * math.cos(a) - 0.005), py, tz + 0.054 * env * math.sin(a)) for a in [-1.45 + 2.9 * j / 7.0 for j in range(8)]])
        loft_rings(bm_nl, nl_rings, closed_ring=False, cap_start=False, cap_end=False)
        orient_normals_away_from(bm_nl, (tx - side * 0.50, ty, tz))
        objs.append(finalize_bm(bm_nl, f"Wingtip_LightLens_{tag}", col, mats["lens_clear"], smooth=True, sharp_angle_deg=None, recalc_normals=False))

    return objs


def build_wings_controls(mats: dict) -> list[bpy.types.Object]:
    col = ensure_collection("02_Wings_Controls")
    objs: list[bpy.types.Object] = []
    for side, tag in ((-1.0, "L"), (1.0, "R")):
        objs.append(_build_main_wing_and_sharklet(side, tag, col, mats))
        objs.extend(_build_trailing_control_surface(f"flap_{tag}", f"pivot_flap_{tag}", side, P["flap_x_in"], P["flap_x_out"], P["flap_chord_frac"], col, mats))
        objs.extend(_build_trailing_control_surface(f"aileron_{tag}", f"pivot_aileron_{tag}", side, P["aileron_x_in"], P["aileron_x_out"], P["aileron_chord_frac"], col, mats))
        objs.extend(_build_leading_edge_slat(f"slat_{tag}", f"pivot_slat_{tag}", side, P["slat_x_in"], P["slat_x_out"], P["slat_chord_frac"], col, mats))
        objs.extend(_build_upper_spoilers(f"spoiler_{tag}", f"pivot_spoiler_{tag}", side, col, mats))
    objs.extend(_build_flap_canoes_and_wingtip_lights(col, mats))
    return objs
