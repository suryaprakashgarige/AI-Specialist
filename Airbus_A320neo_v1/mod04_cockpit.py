"""
mod04_cockpit.py (Airbus_A320neo_v1) - Hero VR-ready Airbus A320neo Flight Deck (sharp at 1.2 m):
- Boundary-conformal Cockpit_Interior_Shell sharing fuselage_band_thetas(y) -> ZERO stair-steps, ZERO exterior white bleed!
- Flush 6-pane Airbus cockpit windshield (`windshield_glass`, Alpha=0.22, Roughness=0.04, ZERO transmission)
  + crisp dark matte 6-pane structural mullions + twin parked windshield wiper blades!
- Dual Captain & First Officer sculpted seats w/ bolsters, armrests & headrests
- Side consoles w/ movable `sidestick_capt` (`pivot_sidestick_capt`) & `sidestick_fo` (`pivot_sidestick_fo`) for smart-glove parity!
- Angled Airbus glare shield w/ FCU autopilot knob bar (SPD/HDG/ALT/VS knobs, amber display strip, Master Warn/Caut)
- 6 recessed glass-cockpit screen quads (`screen_pfd_capt`, `screen_nd_capt`, `screen_ecam_upper`, `screen_ecam_lower`,
  `screen_nd_fo`, `screen_pfd_fo`) oriented explicitly toward -Y (pilots) w/ exact [0,1]x[0,1] UVs!
- Center pedestal w/ movable `thrust_lever_1` & `thrust_lever_2`, flap detent lever, speedbrake lever & MCDU/radio bezels
- Sloping overhead panel silhouette above windshield + dual rudder pedals in both footwells.
"""
from __future__ import annotations

import math

import bpy
import bmesh
from mathutils import Vector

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
from mod01_fuselage_empennage import fuselage_band_thetas
from params import (
    PARAMS as P,
    fuselage_inner_half_width_at,
    fuselage_surface_point,
)


def _build_cockpit_shell_and_windshield(col: bpy.types.Collection, mats: dict) -> list[bpy.types.Object]:
    objs = []

    # 1. Boundary-Conformal Dark Upholstered Cockpit Interior Shell (y = 16.30 .. 13.70 m)
    bm_in = bmesh.new()
    y_in = [16.30, 16.05, 15.86, 15.65, 15.42, 15.16, 14.88, 14.64, 14.42, 14.00, 13.70]
    n_seg = 64
    v_rings = []
    for y in y_in:
        thetas = fuselage_band_thetas(y)
        c_ring = []
        for th in thetas:
            px, py, pz = fuselage_surface_point(y, th)
            inward = (Vector((0.0, y, 0.30)) - Vector((px, py, pz))).normalized() * 0.075
            pt = Vector((px, py, pz)) + inward
            if pt.z < P["cockpit_floor_z"]:
                pt.z = P["cockpit_floor_z"]
            c_ring.append(tuple(pt))
        v_rings.append([bm_in.verts.new(p) for p in c_ring])

    for r in range(len(y_in) - 1):
        y_mid = 0.5 * (y_in[r] + y_in[r + 1])
        in_win = P["y_win_rear"] < y_mid < P["y_win_front"]
        is_front_wrap = y_mid > 15.20
        for i in range(n_seg):
            j = (i + 1) % n_seg
            if in_win:
                if is_front_wrap and (0 <= i <= 31):
                    continue
                if (not is_front_wrap) and ((0 <= i <= 11) or (20 <= i <= 31)):
                    continue
            try:
                # Inward winding so cockpit interior walls face the VR pilot
                bm_in.faces.new((v_rings[r][i], v_rings[r + 1][i], v_rings[r + 1][j], v_rings[r][j]))
            except ValueError:
                pass

    # Cap aft cockpit security bulkhead at y = 13.70 m & forward footwell nose bulkhead at y = 16.30 m
    for r_cap, flip_c in ((0, False), (-1, True)):
        c_pt = sum((v.co for v in v_rings[r_cap]), Vector((0, 0, 0))) / n_seg
        vc = bm_in.verts.new(c_pt)
        for i in range(n_seg):
            j = (i + 1) % n_seg
            try:
                bm_in.faces.new((vc, v_rings[r_cap][j], v_rings[r_cap][i]) if flip_c else (vc, v_rings[r_cap][i], v_rings[r_cap][j]))
            except ValueError:
                pass

    unused = [v for v in bm_in.verts if len(v.link_faces) == 0]
    if unused:
        bmesh.ops.delete(bm_in, geom=unused, context="VERTS")
    objs.append(finalize_bm(bm_in, "Cockpit_Interior_Shell", col, mats["cockpit_slate"], smooth=True, sharp_angle_deg=42.0, recalc_normals=False, uv_scale=1.5))

    # 2. Flush 6-Pane Airbus Cockpit Windshield Glass (`windshield_glass`, Alpha=0.22, Roughness=0.04, ZERO transmission!)
    bm_glass = bmesh.new()
    bm_mull = bmesh.new()
    y_win = [16.050, 15.860, 15.650, 15.420, 15.160, 14.880, 14.640, 14.420]

    def _win_pt(y: float, idx_th: int, inset: float = 0.012) -> tuple[float, float, float]:
        th = fuselage_band_thetas(y)[idx_th]
        px, py, pz = fuselage_surface_point(y, th)
        inw = (Vector((0.0, y, 0.30)) - Vector((px, py, pz))).normalized() * inset
        return tuple(Vector((px, py, pz)) + inw)

    # Front wraparound panes (y = 16.05..15.16, i = 0..32)
    front_rings = [[_win_pt(y, i, inset=0.012) for i in range(33)] for y in y_win[:5]]
    loft_rings(bm_glass, front_rings, closed_ring=False, cap_start=False, cap_end=False)
    # Rear side sliding cockpit windows (y = 15.16..14.42, starboard 0..12 & port 20..32)
    stbd_rings = [[_win_pt(y, i, inset=0.012) for i in range(13)] for y in y_win[4:]]
    port_rings = [[_win_pt(y, i, inset=0.012) for i in range(20, 33)] for y in y_win[4:]]
    loft_rings(bm_glass, stbd_rings, closed_ring=False, cap_start=False, cap_end=False)
    loft_rings(bm_glass, port_rings, closed_ring=False, cap_start=False, cap_end=False)

    orient_normals_away_from(bm_glass, (0.0, 14.70, 0.45))
    objs.append(finalize_bm(bm_glass, "windshield_glass", col, mats["windshield_glass"], smooth=True, sharp_angle_deg=None, recalc_normals=False, uv_scale=1.0))

    # Crisp 6-Pane Airbus Structural Mullion Pillars (Center post + 2 inner posts + 2 outer side posts + perimeter sills!)
    # Center post (i=16 across front wrap)
    build_bishop_pipe(bm_mull, [_win_pt(y, 16, inset=0.008) for y in y_win[:5]], radii=0.036, segments=10)
    # Left & Right inner/outer posts (i=10, i=22, and vertical side divider at y=15.16 & y=14.42)
    for idx_post in (10, 22):
        build_bishop_pipe(bm_mull, [_win_pt(y, idx_post, inset=0.008) for y in y_win[:5]], radii=0.030, segments=10)
    for y_div in (15.160, 14.420):
        build_bishop_pipe(bm_mull, [_win_pt(y_div, i, inset=0.008) for i in range(0, 13, 2)], radii=0.028, segments=10)
        build_bishop_pipe(bm_mull, [_win_pt(y_div, i, inset=0.008) for i in range(20, 33, 2)], radii=0.028, segments=10)
    # Continuous bottom sill & top eyebrow dark matte frames
    build_bishop_pipe(bm_mull, [_win_pt(y, 0, inset=0.008) for y in y_win], radii=0.026, segments=10)
    build_bishop_pipe(bm_mull, [_win_pt(y, 32, inset=0.008) for y in y_win], radii=0.026, segments=10)
    build_bishop_pipe(bm_mull, [_win_pt(y_win[0], i, inset=0.008) for i in range(0, 33, 2)], radii=0.028, segments=10)
    build_bishop_pipe(bm_mull, [_win_pt(y_win[4], i, inset=0.008) for i in range(10, 23, 2)], radii=0.032, segments=10)
    build_bishop_pipe(bm_mull, [_win_pt(y, 12, inset=0.008) for y in y_win[4:]], radii=0.026, segments=10)
    build_bishop_pipe(bm_mull, [_win_pt(y, 20, inset=0.008) for y in y_win[4:]], radii=0.026, segments=10)

    # Twin Subtle Parked Exterior Windshield Wiper Blades right above lower front sill
    for side in (-1.0, 1.0):
        p_base = _win_pt(16.01, 14 if side > 0 else 18, inset=-0.015)
        p_tip = _win_pt(15.65, 9 if side > 0 else 23, inset=-0.018)
        build_bishop_pipe(bm_mull, [p_base, p_tip], radii=0.012, segments=8)

    objs.append(finalize_bm(bm_mull, "Cockpit_Windshield_Frames_Wipers", col, mats["dark_trim"], smooth=True, sharp_angle_deg=40.0))
    return objs


def _build_airbus_panel_glare_and_overhead(col: bpy.types.Collection, mats: dict) -> list[bpy.types.Object]:
    """
    Airbus A320neo 6-screen EIS2 glass cockpit + angled glare shield w/ FCU autopilot bar + sloping overhead panel!
    Every screen quad is explicitly normal-oriented toward -Y (pilots) with exact [0,1]x[0,1] UVs.
    """
    objs = []
    py = P["cockpit_panel_y"]
    gz = P["cockpit_glare_z"]

    # 1. Angled Glare Shield + FCU Autopilot Control Bar (SPD / HDG / ALT / VS knobs + amber digital strip)
    bm_gs, bm_fcu_amb, bm_fcu_knb, bm_warn = bmesh.new(), bmesh.new(), bmesh.new(), bmesh.new()
    add_beveled_box(bm_gs, (0.0, py + 0.08, gz + 0.03), (2.28, 0.42, 0.055), bevel=0.012, segments=2)
    # Raised central FCU autopilot fascia overhanging main panel
    add_beveled_box(bm_gs, (0.0, py - 0.14, gz - 0.025), (1.42, 0.11, 0.105), bevel=0.008, segments=2, rot_x_deg=-14.0)
    # 4 iconic Airbus FCU rotary knobs (SPD, HDG, ALT, V/S) + EFIS mode knobs on left/right wings
    for kx in (-0.42, -0.22, 0.08, 0.28, -0.62, 0.62):
        build_bishop_pipe(bm_fcu_knb, [(kx, py - 0.19, gz - 0.035), (kx, py - 0.235, gz - 0.042)], radii=[0.018, 0.015], segments=14)
    # Amber FCU digital readout strips
    for ax in (-0.42, -0.22, 0.08, 0.28):
        add_beveled_box(bm_fcu_amb, (ax, py - 0.198, gz + 0.005), (0.095, 0.006, 0.022), bevel=0.001, segments=1)
    # Captain & FO Red Master Warning pushbuttons on outer glare wings
    for wx in (-0.82, 0.82):
        add_beveled_box(bm_warn, (wx, py - 0.18, gz - 0.02), (0.028, 0.018, 0.028), bevel=0.002, segments=1)

    objs.append(finalize_bm(bm_gs, "Cockpit_GlareShield_FCU", col, mats["glare_shield"], smooth=True, sharp_angle_deg=42.0))
    objs.append(finalize_bm(bm_fcu_amb, "Cockpit_FCU_Readouts", col, mats["led_amber"], smooth=False, sharp_angle_deg=None))
    objs.append(finalize_bm(bm_fcu_knb, "Cockpit_FCU_Knobs", col, mats["dark_trim"], smooth=True, sharp_angle_deg=42.0))
    objs.append(finalize_bm(bm_warn, "Cockpit_MasterWarn_Buttons", col, mats["safety_red"], smooth=True, sharp_angle_deg=40.0))

    # 2. Main Airbus Slate Instrument Panel Fascia (sloped back 12 deg cleanly below glare shield)
    bm_pan = bmesh.new()
    add_beveled_box(bm_pan, (0.0, py + 0.02, 0.36), (2.22, 0.06, 0.56), bevel=0.008, segments=1)
    objs.append(finalize_bm(bm_pan, "Cockpit_Main_Panel", col, mats["cockpit_slate"], smooth=True, sharp_angle_deg=38.0, uv_scale=2.0))

    # 3. 6 Recessed Glass-Cockpit Display Units (185 x 185 mm Airbus square DUs!)
    # Layout: Capt PFD (-0.78), Capt ND (-0.50), Upper ECAM (0.0, top), Lower ECAM (0.0, bot), FO ND (+0.50), FO PFD (+0.78)
    bm_bez = bmesh.new()
    du_w, du_h, bez_t = 0.195, 0.195, 0.018
    screens = [
        (-0.76, 0.45, "screen_pfd_capt",   mats["pfd_capt"]),
        (-0.48, 0.45, "screen_nd_capt",    mats["nd_capt"]),
        ( 0.00, 0.51, "screen_ecam_upper", mats["ecam_upper"]),
        ( 0.00, 0.25, "screen_ecam_lower", mats["ecam_lower"]),
        ( 0.48, 0.45, "screen_nd_fo",      mats["nd_fo"]),
        ( 0.76, 0.45, "screen_pfd_fo",     mats["pfd_fo"]),
    ]
    for cx, cz, sname, smat in screens:
        # 4-sided raised chamfered bezel creating authentic recessed screen housing
        add_beveled_box(bm_bez, (cx, py - 0.018, cz + 0.5 * du_h + 0.5 * bez_t), (du_w + 2 * bez_t, 0.022, bez_t), bevel=0.002, segments=1)
        add_beveled_box(bm_bez, (cx, py - 0.018, cz - 0.5 * du_h - 0.5 * bez_t), (du_w + 2 * bez_t, 0.022, bez_t), bevel=0.002, segments=1)
        add_beveled_box(bm_bez, (cx - 0.5 * du_w - 0.5 * bez_t, py - 0.018, cz), (bez_t, 0.022, du_h), bevel=0.002, segments=1)
        add_beveled_box(bm_bez, (cx + 0.5 * du_w + 0.5 * bez_t, py - 0.018, cz), (bez_t, 0.022, du_h), bevel=0.002, segments=1)

        # Clean [0,1]x[0,1] UV-mapped Screen Quad oriented strictly toward -Y (pilots)!
        bm_scr = bmesh.new()
        uv_l = bm_scr.loops.layers.uv.verify()
        sy = py - 0.014
        f = bm_scr.faces.new([
            bm_scr.verts.new((cx - 0.5 * du_w, sy, cz - 0.5 * du_h)),
            bm_scr.verts.new((cx + 0.5 * du_w, sy, cz - 0.5 * du_h)),
            bm_scr.verts.new((cx + 0.5 * du_w, sy, cz + 0.5 * du_h)),
            bm_scr.verts.new((cx - 0.5 * du_w, sy, cz + 0.5 * du_h)),
        ])
        for lp, uv in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
            lp[uv_l].uv = uv
        orient_normals_away_from(bm_scr, (cx, sy + 1.0, cz))
        objs.append(finalize_bm(bm_scr, sname, col, smat, smooth=False, sharp_angle_deg=None, recalc_normals=False, uv_scale=None))

    # Landing Gear Lever right of Upper ECAM + Standby ISIS left of Upper ECAM
    add_beveled_box(bm_bez, (-0.23, py - 0.018, 0.51), (0.095, 0.022, 0.095), bevel=0.002, segments=1)
    build_bishop_pipe(bm_bez, [(0.22, py - 0.015, 0.52), (0.22, py - 0.075, 0.49)], radii=0.008, segments=10)
    build_bishop_pipe(bm_bez, [(0.20, py - 0.080, 0.49), (0.24, py - 0.080, 0.49)], radii=0.022, segments=14)
    objs.append(finalize_bm(bm_bez, "Cockpit_DU_Bezels", col, mats["dark_trim"], smooth=True, sharp_angle_deg=38.0))

    # 4. Sloping Airbus Overhead Panel Silhouette above windshield (y = 14.70..15.35, z = 1.48..1.30)
    bm_ovh = bmesh.new()
    bm_ovh_sw = bmesh.new()
    add_beveled_box(bm_ovh, (0.0, 14.92, 1.44), (0.98, 0.72, 0.065), bevel=0.010, segments=1, rot_x_deg=24.0)
    # Rows of Airbus square overhead pushbuttons
    for row in range(5):
        for ci in range(7):
            ox = -0.36 + ci * 0.12
            oy = 14.68 + row * 0.115
            oz = 1.47 - row * 0.048
            add_beveled_box(bm_ovh_sw, (ox, oy, oz), (0.028, 0.026, 0.016), bevel=0.002, segments=1, rot_x_deg=24.0)
    objs.append(finalize_bm(bm_ovh, "Cockpit_Overhead_Panel", col, mats["cockpit_slate"], smooth=True, sharp_angle_deg=38.0))
    objs.append(finalize_bm(bm_ovh_sw, "Cockpit_Overhead_Buttons", col, mats["switch_white"], smooth=True, sharp_angle_deg=38.0))

    return objs


def _build_pedestal_thrust_levers_and_sidesticks(col: bpy.types.Collection, mats: dict) -> list[bpy.types.Object]:
    objs = []
    ped_y, ped_z = P["cockpit_pedestal_y"], P["cockpit_pedestal_z"]

    # 1. Center Pedestal Housing + Dual MCDUs + Radio Panels + Speedbrake & Flap Detent Levers
    bm_ped = bmesh.new()
    bm_hw = bmesh.new()
    add_beveled_box(bm_ped, (0.0, ped_y - 0.14, ped_z - 0.18), (0.56, 1.38, 0.36), bevel=0.012, segments=2)
    # Raised throttle quadrant deck
    add_beveled_box(bm_ped, (0.0, P["cockpit_thrust_y"], ped_z + 0.05), (0.28, 0.36, 0.11), bevel=0.010, segments=2)
    # Dual MCDU bezels (left & right forward pedestal) + RMP radio bezels
    for sx in (-0.175, 0.175):
        add_beveled_box(bm_hw, (sx, ped_y + 0.36, ped_z + 0.012), (0.17, 0.24, 0.022), bevel=0.003, segments=1)
        add_beveled_box(bm_hw, (sx, ped_y - 0.32, ped_z + 0.012), (0.17, 0.16, 0.022), bevel=0.003, segments=1)
    # Speedbrake lever (left aft of throttles) & Flap detent lever (right aft of throttles)
    build_bishop_pipe(bm_hw, [(-0.18, ped_y - 0.04, ped_z), (-0.18, ped_y - 0.04, ped_z + 0.14)], radii=0.008, segments=10)
    add_beveled_box(bm_hw, (-0.18, ped_y - 0.04, ped_z + 0.145), (0.042, 0.032, 0.018), bevel=0.004, segments=1)
    build_bishop_pipe(bm_hw, [( 0.18, ped_y - 0.04, ped_z), ( 0.18, ped_y - 0.04, ped_z + 0.14)], radii=0.008, segments=10)
    build_bishop_pipe(bm_hw, [( 0.16, ped_y - 0.04, ped_z + 0.145), ( 0.20, ped_y - 0.04, ped_z + 0.145)], radii=0.014, segments=12)
    # Trim wheels flanking throttle quadrant
    for sx in (-0.155, 0.155):
        tw_rings = [
            [(sx - 0.014, P["cockpit_thrust_y"] + 0.16 * math.cos(2 * math.pi * i / 24), ped_z - 0.02 + 0.16 * math.sin(2 * math.pi * i / 24)) for i in range(24)],
            [(sx + 0.014, P["cockpit_thrust_y"] + 0.16 * math.cos(2 * math.pi * i / 24), ped_z - 0.02 + 0.16 * math.sin(2 * math.pi * i / 24)) for i in range(24)],
        ]
        loft_rings(bm_hw, tw_rings, closed_ring=True, cap_start=True, cap_end=True)

    objs.append(finalize_bm(bm_ped, "Cockpit_Center_Pedestal", col, mats["cockpit_slate"], smooth=True, sharp_angle_deg=38.0))
    objs.append(finalize_bm(bm_hw, "Cockpit_Pedestal_Hardware", col, mats["dark_trim"], smooth=True, sharp_angle_deg=40.0))

    # 2. Movable Dual Airbus Thrust Levers (`thrust_lever_1` & `thrust_lever_2` under `pivot_thrust_lever_1/2`)
    ty, tz = P["cockpit_thrust_y"], P["cockpit_thrust_z"]
    for idx, tx in ((1, -0.055), (2, 0.055)):
        bm_tl = bmesh.new()
        build_bishop_pipe(bm_tl, [(tx, ty, tz), (tx, ty + 0.02, tz + 0.145)], radii=[0.011, 0.009], segments=12)
        # Signature Airbus wide-top thrust lever grip + reverse latch trigger
        add_beveled_box(bm_tl, (tx, ty + 0.02, tz + 0.155), (0.072, 0.048, 0.036), bevel=0.008, segments=2)
        add_beveled_box(bm_tl, (tx, ty + 0.042, tz + 0.125), (0.048, 0.016, 0.026), bevel=0.004, segments=1)
        obj_tl = finalize_bm(bm_tl, f"thrust_lever_{idx}", col, mats["dark_trim"], smooth=True, sharp_angle_deg=42.0)
        piv_tl = rebase_object_to_frame(obj_tl, (tx, ty, tz), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), col=col, pivot_name=f"pivot_thrust_lever_{idx}")
        objs.extend([piv_tl, obj_tl])

    # 3. Side Consoles + Movable Airbus Sidesticks (`sidestick_capt` Left & `sidestick_fo` Right!)
    bm_sc = bmesh.new()
    for side, sname, pname in ((-1.0, "sidestick_capt", "pivot_sidestick_capt"), (1.0, "sidestick_fo", "pivot_sidestick_fo")):
        sx = side * P["cockpit_sidestick_x"]
        sy = P["cockpit_sidestick_y"]
        sz = P["cockpit_sidestick_z"]
        # Side console shelf & padded wrist rest
        add_beveled_box(bm_sc, (sx + side * 0.08, sy - 0.08, sz - 0.14), (0.34, 0.85, 0.28), bevel=0.014, segments=2)
        # Pleated leather sidestick gimbal boot
        b_rings = [[(sx + br * math.cos(2 * math.pi * i / 16), sy + br * math.sin(2 * math.pi * i / 16), sz + bz) for i in range(16)]
                   for br, bz in [(0.056, 0.0), (0.046, 0.025), (0.032, 0.052), (0.020, 0.078)]]
        loft_rings(bm_sc, b_rings, closed_ring=True, cap_start=True, cap_end=True)

        # Sculpted ergonomic Airbus sidestick grip (pivots around X pitch & Z roll in Three.js!)
        bm_ss = bmesh.new()
        grip_specs = [
            (0.000, 0.014, 0.015), (0.065, 0.015, 0.017), (0.095, 0.018, 0.022),
            (0.130, 0.020, 0.025), (0.165, 0.019, 0.024), (0.195, 0.022, 0.027), (0.215, 0.014, 0.017),
        ]
        g_rings = [[(sx + rx * math.cos(2 * math.pi * i / 18), sy + ry * math.sin(2 * math.pi * i / 18), sz + dz) for i in range(18)] for dz, rx, ry in grip_specs]
        loft_rings(bm_ss, g_rings, closed_ring=True, cap_start=True, cap_end=True)
        # Red A/P takeover pushbutton on thumb side
        add_beveled_box(bm_ss, (sx - side * 0.018, sy - 0.010, sz + 0.188), (0.010, 0.014, 0.014), bevel=0.002, segments=1)
        obj_ss = finalize_bm(bm_ss, sname, col, mats["dark_trim"], smooth=True, sharp_angle_deg=45.0)
        piv_ss = rebase_object_to_frame(obj_ss, (sx, sy, sz), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), col=col, pivot_name=pname)
        objs.extend([piv_ss, obj_ss])

    objs.append(finalize_bm(bm_sc, "Cockpit_Side_Consoles", col, mats["cockpit_slate"], smooth=True, sharp_angle_deg=40.0))
    return objs


def _build_airbus_seats_and_pedals(col: bpy.types.Collection, mats: dict) -> list[bpy.types.Object]:
    bm_seats, bm_arms, bm_ped = bmesh.new(), bmesh.new(), bmesh.new()
    sy = P["cockpit_seat_y"]
    sz = P["cockpit_floor_z"] + 0.24

    profile = [
        ( 0.28,  0.04, 0.48, 0.03), ( 0.14,  0.01, 0.50, 0.04), (-0.04,  0.00, 0.50, 0.05),
        (-0.18,  0.04, 0.49, 0.06), (-0.26,  0.18, 0.48, 0.06), (-0.32,  0.36, 0.46, 0.055),
        (-0.37,  0.54, 0.42, 0.04), (-0.40,  0.68, 0.32, 0.02), (-0.41,  0.76, 0.24, 0.01),
    ]
    for side in (-1.0, 1.0):
        sx = side * P["cockpit_seat_x"]
        rings = []
        for dy, dz, w, bol in profile:
            ring = []
            for i in range(20):
                a = 2.0 * math.pi * i / 20
                ca, sa = math.cos(a), math.sin(a)
                py = sy + dy + (0.042 * sa + bol * (ca * ca) if sa >= 0 else -0.042 * abs(sa))
                pz = sz + dz + (0.025 * (1.0 - abs(ca)) if sa >= 0 else -0.025 * abs(sa))
                ring.append((sx + 0.5 * w * ca, py, pz))
            rings.append(ring)
        loft_rings(bm_seats, rings, closed_ring=True, cap_start=True, cap_end=True)

        # Seat pedestal base & twin folding armrests
        add_beveled_box(bm_arms, (sx, sy - 0.05, P["cockpit_floor_z"] + 0.12), (0.34, 0.42, 0.24), bevel=0.010, segments=1)
        for ax in (-0.27, 0.27):
            add_beveled_box(bm_arms, (sx + ax, sy + 0.04, sz + 0.24), (0.065, 0.36, 0.055), bevel=0.010, segments=2)

        # Dual Airbus Rudder Pedals in footwells (y = 15.62 m)
        for foot in (-0.14, 0.14):
            px = sx + foot
            build_bishop_pipe(bm_ped, [(px, 15.68, P["cockpit_floor_z"] + 0.02), (px, 15.56, P["cockpit_floor_z"] + 0.22)], radii=0.012, segments=10)
            add_beveled_box(bm_ped, (px, 15.54, P["cockpit_floor_z"] + 0.22), (0.095, 0.018, 0.18), bevel=0.004, segments=1, rot_x_deg=18.0)

    return [
        finalize_bm(bm_seats, "Cockpit_Crew_Seats", col, mats["seat_fabric"], smooth=True, sharp_angle_deg=50.0, uv_scale=3.0),
        finalize_bm(bm_arms, "Cockpit_Seat_Frames_Armrests", col, mats["cockpit_slate"], smooth=True, sharp_angle_deg=40.0),
        finalize_bm(bm_ped, "Cockpit_Rudder_Pedals", col, mats["titanium"], smooth=True, sharp_angle_deg=40.0),
    ]


def build_cockpit(mats: dict) -> list[bpy.types.Object]:
    col = ensure_collection("04_Cockpit_GlassDeck")
    objs = _build_cockpit_shell_and_windshield(col, mats)
    objs.extend(_build_airbus_panel_glare_and_overhead(col, mats))
    objs.extend(_build_pedestal_thrust_levers_and_sidesticks(col, mats))
    objs.extend(_build_airbus_seats_and_pedals(col, mats))
    return objs
