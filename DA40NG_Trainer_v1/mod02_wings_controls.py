"""
mod02_wings_controls.py - Tapered 5 deg dihedral composite wings, blended upward winglets,
hinge-aligned movable flaps (flap_L/R) & ailerons (aileron_L/R), 6 flap-track canoes,
recessed fuel filler caps w/ twist latches, L-shaped pitot tube + static port,
stall-warning vane, recessed LED landing/taxi light pod with reflector bowl,
flush wingtip nav/strobe light pods with curved clear lenses, and static wicks.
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
    rebase_object_to_frame,
)
from params import (
    PARAMS as P,
    airfoil_z_offsets,
    wing_hinge_line,
    wing_planform_at,
    wing_surface_point,
)


def _wing_section_ring(side: float, abs_x: float, u_max: float = 1.0, n_pts: int = 34) -> list[tuple[float, float, float]]:
    ring = []
    for i in range(n_pts):
        ang = 2.0 * math.pi * i / n_pts
        # Cosine spacing concentrates vertices cleanly at leading edge
        u = u_max * 0.5 * (1.0 - math.cos(ang))
        upper = ang <= math.pi
        ring.append(wing_surface_point(side * abs_x, u, upper=upper))
    return ring


def _build_main_wing_and_winglet(side: float, tag: str, col: bpy.types.Collection, mats: dict) -> list[bpy.types.Object]:
    objs = []
    bm = bmesh.new()

    # Span stations with clean transitions around flap & aileron trailing-edge cutouts
    x_list = [
        (P["wing_root_x"], 1.0),
        (0.68, 1.0),
        (P["flap_x_in"], 1.0 - P["flap_chord_frac"] - 0.015),
        (1.40, 1.0 - P["flap_chord_frac"] - 0.015),
        (P["wing_kink_x"], 1.0 - P["flap_chord_frac"] - 0.015),
        (P["flap_x_out"], 1.0 - P["flap_chord_frac"] - 0.015),
        (0.5 * (P["flap_x_out"] + P["aileron_x_in"]), 1.0),
        (P["aileron_x_in"], 1.0 - P["aileron_chord_frac"] - 0.015),
        (3.85, 1.0 - P["aileron_chord_frac"] - 0.015),
        (4.70, 1.0 - P["aileron_chord_frac"] - 0.015),
        (P["aileron_x_out"], 1.0 - P["aileron_chord_frac"] - 0.015),
        (5.54, 1.0),
        (P["wing_winglet_x_start"], 1.0),
    ]
    n_pts = 34
    rings = [_wing_section_ring(side, ax, u_max=um, n_pts=n_pts) for ax, um in x_list]
    if side < 0.0:
        rings = [list(reversed(r)) for r in rings]

    # Blend smoothly into upward canted winglet ending exactly at abs_x = wing_half_span (5.970 m)
    y_le_t, c_t, z_t, tc_t, _ = wing_planform_at(P["wing_winglet_x_start"])
    w_steps = 8
    dx_total = P["wing_half_span"] - P["wing_winglet_x_start"]
    dz_total = P["winglet_height"]
    for s in range(1, w_steps + 1):
        t = s / w_steps
        # Smooth upward circular elbow turning into 22-deg canted winglet
        ang_turn = t * (math.pi * 0.5 - math.radians(P["winglet_cant_deg"]))
        cur_x = P["wing_winglet_x_start"] + dx_total * (1.0 - math.pow(1.0 - t, 1.35))
        cur_z = z_t + dz_total * math.pow(t, 1.35)
        cur_y_le = y_le_t + P["winglet_sweep_y"] * t
        cur_c = c_t + (P["winglet_tip_chord"] - c_t) * t
        cur_tc = tc_t * (1.0 - 0.25 * t)

        # Normal of winglet section rotates from +Z (horizontal wing) toward -side*X (vertical winglet)
        nx = -side * math.sin(ang_turn)
        nz = math.cos(ang_turn)
        ring = []
        for i in range(n_pts):
            a = 2.0 * math.pi * i / n_pts
            u = 0.5 * (1.0 - math.cos(a))
            zu, zl = airfoil_z_offsets(u, cur_tc, camber=0.012 * (1.0 - t))
            off = (zu if a <= math.pi else zl) * cur_c
            px = side * cur_x + nx * off
            py = cur_y_le - u * cur_c
            pz = cur_z + nz * off
            ring.append((px, py, pz))
        if side < 0.0:
            ring.reverse()
        rings.append(ring)

    u_uv = [i / (len(rings) - 1) for i in range(len(rings))]
    loft_rings(bm, rings, closed_ring=True, cap_start=True, cap_end=True, uv_u_vals=u_uv)
    objs.append(finalize_bm(bm, f"Wing_Main_{tag}", col, mats["wing_livery"], smooth=True, sharp_angle_deg=42.0, uv_scale=None))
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
    """Build aerodynamic flap or aileron and rebase into exact 3D skewed hinge frame."""
    bm = bmesh.new()
    u_h = 1.0 - chord_frac
    n_span = 8
    n_prof = 18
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
                # Aerodynamic rounded leading nose fitting inside wing shroud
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
    """
    Flap track canoes (6), recessed fuel filler caps w/ twist latches (2),
    pitot tube + static port (left), stall-warning vane (left),
    recessed LED landing/taxi light pod with reflector bowl & lens cover,
    flush wingtip nav/strobe lights (red L, green R, white rear strobe + curved clear lenses),
    and static discharge wicks.
    """
    objs = []

    # 1. Flap Track Canoes (3 under each wing)
    bm_canoes = bmesh.new()
    for side in (-1.0, 1.0):
        for cx in (1.15, 2.05, 2.82):
            p_hinge = Vector(wing_surface_point(side * cx, 1.0 - P["flap_chord_frac"], upper=False))
            c_rings = []
            for dy, rx, rz in [(0.11, 0.008, 0.008), (0.04, 0.022, 0.028), (-0.06, 0.020, 0.030), (-0.17, 0.007, 0.010)]:
                ring = [(p_hinge.x + rx * math.cos(2 * math.pi * i / 12), p_hinge.y + dy, p_hinge.z - 0.018 + rz * math.sin(2 * math.pi * i / 12)) for i in range(12)]
                c_rings.append(ring)
            loft_rings(bm_canoes, c_rings, closed_ring=True, cap_start=True, cap_end=True)
    objs.append(finalize_bm(bm_canoes, "Wing_FlapTrack_Canoes", col, mats["pearl_white"], smooth=True, sharp_angle_deg=45.0))

    # 2. Recessed Fuel Filler Caps with Twist Latches (both wings)
    bm_fuel = bmesh.new()
    for side in (-1.0, 1.0):
        px, py, pz = wing_surface_point(side * P["fuel_cap_x"], P["fuel_cap_u"], upper=True)
        # Flush anodized ring + recessed center disc
        rings = [
            [(px + 0.042 * math.cos(2 * math.pi * i / 18), py + 0.042 * math.sin(2 * math.pi * i / 18), pz - 0.004) for i in range(18)],
            [(px + 0.042 * math.cos(2 * math.pi * i / 18), py + 0.042 * math.sin(2 * math.pi * i / 18), pz + 0.004) for i in range(18)],
            [(px + 0.032 * math.cos(2 * math.pi * i / 18), py + 0.032 * math.sin(2 * math.pi * i / 18), pz + 0.004) for i in range(18)],
            [(px + 0.032 * math.cos(2 * math.pi * i / 18), py + 0.032 * math.sin(2 * math.pi * i / 18), pz - 0.001) for i in range(18)],
        ]
        loft_rings(bm_fuel, rings, closed_ring=True, cap_start=False, cap_end=True)
        # Raised twist latch tab
        build_bishop_pipe(bm_fuel, [(px - 0.022, py, pz + 0.006), (px + 0.022, py, pz + 0.006)], radii=0.0045, segments=8)
    objs.append(finalize_bm(bm_fuel, "Wing_Fuel_Caps", col, mats["stainless"], smooth=True, sharp_angle_deg=40.0))

    # 3. Pitot Tube & Static Port under Left Wing
    bm_pitot = bmesh.new()
    pt = Vector(wing_surface_point(P["pitot_x"], P["pitot_u"], upper=False))
    # Strut pylon down from lower wing skin
    build_bishop_pipe(bm_pitot, [(pt.x, pt.y, pt.z + 0.006), (pt.x, pt.y - 0.02, pt.z - 0.095)], radii=[0.009, 0.007], segments=12)
    # Forward-pointing hollow pitot probe
    build_bishop_pipe(bm_pitot, [(pt.x, pt.y - 0.025, pt.z - 0.095), (pt.x, pt.y + 0.145, pt.z - 0.095)], radii=[0.0065, 0.0045], segments=14, hollow_inner_ratio=0.60)
    # Static port bezel ring under left wing slightly outboard
    st_pt = Vector(wing_surface_point(P["pitot_x"] - 0.16, 0.42, upper=False))
    build_bishop_pipe(bm_pitot, [(st_pt.x, st_pt.y, st_pt.z + 0.003), (st_pt.x, st_pt.y, st_pt.z - 0.005)], radii=0.012, segments=14, hollow_inner_ratio=0.50)
    objs.append(finalize_bm(bm_pitot, "Wing_Pitot_StaticPort", col, mats["stainless"], smooth=True, sharp_angle_deg=45.0))

    # 4. Stall-Warning Vane on Left Wing Leading Edge
    bm_stall = bmesh.new()
    sv = Vector(wing_surface_point(P["stall_vane_x"], 0.012, upper=False))
    # Mounting plate + small metal lift tab protruding slightly forward
    build_bishop_pipe(bm_stall, [(sv.x - 0.018, sv.y - 0.006, sv.z), (sv.x + 0.018, sv.y - 0.006, sv.z)], radii=0.008, segments=8)
    build_bishop_pipe(bm_stall, [(sv.x, sv.y, sv.z), (sv.x, sv.y + 0.036, sv.z - 0.008)], radii=[0.0045, 0.0025], segments=8)
    objs.append(finalize_bm(bm_stall, "Wing_StallWarning_Vane", col, mats["stainless"], smooth=True, sharp_angle_deg=45.0))

    # 5. Recessed Landing / Taxi LED Light Pod in Left Wing Leading Edge
    lp = Vector(wing_surface_point(P["landing_light_x"], 0.015, upper=True))
    lp_l = Vector(wing_surface_point(P["landing_light_x"], 0.015, upper=False))
    lc = 0.5 * (lp + lp_l)
    # Dark recessed housing
    bm_lh = bmesh.new()
    lh_rings = [
        [(lc.x + 0.11 * math.cos(2 * math.pi * i / 18), lc.y - 0.045, lc.z + 0.036 * math.sin(2 * math.pi * i / 18)) for i in range(18)],
        [(lc.x + 0.11 * math.cos(2 * math.pi * i / 18), lc.y + 0.008, lc.z + 0.036 * math.sin(2 * math.pi * i / 18)) for i in range(18)],
    ]
    loft_rings(bm_lh, lh_rings, closed_ring=True, cap_start=True, cap_end=False)
    objs.append(finalize_bm(bm_lh, "Wing_LandingLight_Housing", col, mats["dark_metal"], smooth=True, sharp_angle_deg=45.0))

    # Twin parabolic chrome reflector bowls + LED emitters
    bm_ref = bmesh.new()
    bm_led = bmesh.new()
    for dx in (-0.045, 0.045):
        ref_rings = [
            [(lc.x + dx + 0.012 * math.cos(2 * math.pi * i / 16), lc.y - 0.038, lc.z + 0.012 * math.sin(2 * math.pi * i / 16)) for i in range(16)],
            [(lc.x + dx + 0.030 * math.cos(2 * math.pi * i / 16), lc.y - 0.005, lc.z + 0.026 * math.sin(2 * math.pi * i / 16)) for i in range(16)],
        ]
        loft_rings(bm_ref, ref_rings, closed_ring=True, cap_start=True, cap_end=False)
        build_bishop_pipe(bm_led, [(lc.x + dx, lc.y - 0.035, lc.z), (lc.x + dx, lc.y - 0.018, lc.z)], radii=0.010, segments=12)
    objs.append(finalize_bm(bm_ref, "Wing_LandingLight_Reflector", col, mats["chrome"], smooth=True, sharp_angle_deg=45.0))
    objs.append(finalize_bm(bm_led, "Wing_LandingLight_LEDs", col, mats["led_white"], smooth=True, sharp_angle_deg=45.0))

    # Flush curved clear lens cover (single-sheet)
    bm_lens = bmesh.new()
    lens_rings = []
    for k in range(5):
        ang_x = -0.5 * math.pi + math.pi * k / 4.0
        px = lc.x + 0.112 * math.sin(ang_x)
        py_bow = lc.y + 0.010 + 0.012 * math.cos(ang_x)
        ring = [(px, py_bow + 0.008 * math.cos(a), lc.z + 0.038 * math.sin(a)) for a in [-1.2, -0.6, 0.0, 0.6, 1.2]]
        lens_rings.append(ring)
    loft_rings(bm_lens, lens_rings, closed_ring=False, cap_start=False, cap_end=False)
    objs.append(finalize_bm(bm_lens, "Wing_LandingLight_Lens", col, mats["lens_clear"], smooth=True, sharp_angle_deg=45.0))

    # 6. Flush Wingtip Navigation & Strobe Lights (Red L, Green R, White Rear Strobe + Clear Curved Lenses)
    for side, tag, led_mat in ((-1.0, "L", mats["led_red"]), (1.0, "R", mats["led_green"])):
        y_le_t, c_t, z_t, _, _ = wing_planform_at(P["wing_winglet_x_start"])
        tx = side * (P["wing_winglet_x_start"] + 0.035)
        ty = y_le_t - 0.08
        tz = z_t + 0.045

        # Nav LED emitter
        bm_nav = bmesh.new()
        build_bishop_pipe(bm_nav, [(tx - side * 0.012, ty - 0.03, tz), (tx + side * 0.012, ty + 0.03, tz)], radii=0.014, segments=12)
        objs.append(finalize_bm(bm_nav, f"Wingtip_NavLight_{tag}", col, led_mat, smooth=True, sharp_angle_deg=45.0))

        # Rear white strobe emitter
        bm_st = bmesh.new()
        build_bishop_pipe(bm_st, [(tx, ty - 0.14, tz + 0.01), (tx + side * 0.015, ty - 0.18, tz + 0.01)], radii=0.011, segments=12)
        objs.append(finalize_bm(bm_st, f"Wingtip_StrobeLight_{tag}", col, mats["led_white"], smooth=True, sharp_angle_deg=45.0))

        # Single-sheet clear aerodynamic lens cover
        bm_nl = bmesh.new()
        nl_rings = []
        for k in range(6):
            u = k / 5.0
            py = ty + 0.065 - 0.27 * u
            rad_z = 0.026 * math.sin(math.pi * (0.15 + 0.70 * u))
            ring = []
            for j in range(6):
                a = -0.5 * math.pi + math.pi * j / 5.0
                ring.append((tx + side * (0.024 * math.cos(a) + 0.006), py, tz + rad_z * math.sin(a)))
            nl_rings.append(ring)
        loft_rings(bm_nl, nl_rings, closed_ring=False, cap_start=False, cap_end=False)
        objs.append(finalize_bm(bm_nl, f"Wingtip_LightLens_{tag}", col, mats["lens_clear"], smooth=True, sharp_angle_deg=45.0))

    # 7. Static Discharge Wicks on Aileron/Wingtip Trailing Edges
    bm_wicks = bmesh.new()
    for side in (-1.0, 1.0):
        for wx in (5.58, 5.74):
            p_te = Vector(wing_surface_point(side * wx, 1.0, True))
            build_bishop_pipe(bm_wicks, [tuple(p_te), (p_te.x, p_te.y - 0.11, p_te.z)], radii=[0.0025, 0.0012], segments=6)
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
