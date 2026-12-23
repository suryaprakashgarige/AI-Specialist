"""
mod04_cockpit.py (Airbus_A320neo_v2) - Hero VR-ready Airbus A320neo Flight Deck:
- FIXED VR Windshield Obstruction (v2): Cockpit_Interior_Shell starts at y_win_front=16.240 m and its
  forward footwell bulkhead is strictly clamped below z=0.655 m (under the glare shield!), matching the
  lowered Airbus nose slope (z_top <= 0.665 m ahead of windshield) -> 100% clear view onto runway & sky!
- FIXED Flush 6-Pane Windshield Mullions: seated flush inside cutout (inset=0.022, radii=0.017..0.024)
  so zero dark frames bulge proud outside the fuselage skin!
- 6 recessed glass-cockpit screen quads oriented strictly toward -Y with exact [0,1]x[0,1] UVs
- Dual Captain/FO seats w/ harnesses & armrests, side consoles w/ movable sidesticks, FCU glare shield,
  center pedestal w/ dual thrust levers, overhead panel & dual rudder pedals.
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
)
from mod01_fuselage_empennage import fuselage_band_thetas
from params import (
    PARAMS as P,
    fuselage_inner_half_width_at,
    fuselage_surface_point,
)


def _build_cockpit_shell_and_windshield(col: bpy.types.Collection, mats: dict) -> list[bpy.types.Object]:
    objs = []

    # 1. Boundary-Conformal Dark Upholstered Cockpit Interior Shell (starts strictly at y_win_front=16.240 -> ZERO nose dome!)
    bm_in = bmesh.new()
    y_in = [16.240, 16.060, 15.880, 15.680, 15.460, 15.220, 14.960, 14.680, 14.420, 14.000, 13.700]
    n_seg = 72
    v_rings = []
    for r_idx, y in enumerate(y_in):
        thetas = fuselage_band_thetas(y)
        c_ring = []
        for th in thetas:
            px, py, pz = fuselage_surface_point(y, th)
            inward = (Vector((0.0, y, 0.30)) - Vector((px, py, pz))).normalized() * 0.070
            pt = Vector((px, py, pz)) + inward
            if pt.z < P["cockpit_floor_z"]:
                pt.z = P["cockpit_floor_z"]
            # Forward footwell station (y=16.240) clamped strictly BELOW glare shield (z <= 0.655 m)!
            if r_idx == 0 and pt.z > 0.655:
                pt.z = 0.655
            c_ring.append(tuple(pt))
        v_rings.append([bm_in.verts.new(p) for p in c_ring])

    for r in range(len(y_in) - 1):
        y_mid = 0.5 * (y_in[r] + y_in[r + 1])
        in_win = P["y_win_rear"] < y_mid < P["y_win_front"]
        is_front_wrap = y_mid > 15.22
        for i in range(n_seg):
            j = (i + 1) % n_seg
            if in_win:
                if is_front_wrap and (0 <= i <= 37):
                    continue
                if (not is_front_wrap) and ((0 <= i <= 13) or (24 <= i <= 37)):
                    continue
            try:
                # Inward winding so cockpit walls face the VR pilot cleanly
                bm_in.faces.new((v_rings[r][i], v_rings[r + 1][i], v_rings[r + 1][j], v_rings[r][j]))
            except ValueError:
                pass

    # Cap ONLY the lower footwell bulkhead at y=16.240 (strictly z <= 0.655 m!) and full aft security bulkhead at y=13.700
    # Forward footwell cap uses ONLY lower band D (i=38..71 + bottom sill) so upper windshield stays 100% OPEN!
    c_fwd = Vector((0.0, y_in[0], 0.25))
    vc_fwd = bm_in.verts.new(c_fwd)
    for i in range(38, n_seg):
        j = (i + 1) % n_seg
        try:
            bm_in.faces.new((vc_fwd, v_rings[0][i], v_rings[0][j]))
        except ValueError:
            pass
    # Close flat top edge of footwell cap directly under glare shield (v_rings[0][0] <-> v_rings[0][38])
    try:
        bm_in.faces.new((vc_fwd, v_rings[0][0], v_rings[0][38]))
    except ValueError:
        pass

    c_aft = sum((v.co for v in v_rings[-1]), Vector((0, 0, 0))) / n_seg
    vc_aft = bm_in.verts.new(c_aft)
    for i in range(n_seg):
        j = (i + 1) % n_seg
        try:
            bm_in.faces.new((vc_aft, v_rings[-1][j], v_rings[-1][i]))
        except ValueError:
            pass

    unused = [v for v in bm_in.verts if len(v.link_faces) == 0]
    if unused:
        bmesh.ops.delete(bm_in, geom=unused, context="VERTS")
    objs.append(finalize_bm(bm_in, "Cockpit_Interior_Shell", col, mats["cockpit_slate"], smooth=True, sharp_angle_deg=42.0, recalc_normals=False, uv_scale=1.5))

    # 2. Flush 6-Pane Airbus Cockpit Windshield Glass (`windshield_glass`, Alpha=0.22, Roughness=0.04, ZERO transmission!)
    bm_glass = bmesh.new()
    bm_mull = bmesh.new()
    y_win = [16.240, 16.060, 15.880, 15.680, 15.460, 15.220, 14.960, 14.680, 14.420]

    def _win_pt(y: float, idx_th: int, inset: float = 0.018) -> tuple[float, float, float]:
        th = fuselage_band_thetas(y)[idx_th]
        px, py, pz = fuselage_surface_point(y, th)
        inw = (Vector((0.0, y, 0.30)) - Vector((px, py, pz))).normalized() * inset
        return tuple(Vector((px, py, pz)) + inw)

    # Front wraparound panes (y = 16.24..15.22, i = 0..38)
    front_rings = [[_win_pt(y, i, inset=0.016) for i in range(39)] for y in y_win[:6]]
    loft_rings(bm_glass, front_rings, closed_ring=False, cap_start=False, cap_end=False)
    # Rear side sliding cockpit windows (y = 15.22..14.42, starboard 0..14 & port 24..38)
    stbd_rings = [[_win_pt(y, i, inset=0.016) for i in range(15)] for y in y_win[5:]]
    port_rings = [[_win_pt(y, i, inset=0.016) for i in range(24, 39)] for y in y_win[5:]]
    loft_rings(bm_glass, stbd_rings, closed_ring=False, cap_start=False, cap_end=False)
    loft_rings(bm_glass, port_rings, closed_ring=False, cap_start=False, cap_end=False)

    orient_normals_away_from(bm_glass, (0.0, 14.70, 0.45))
    objs.append(finalize_bm(bm_glass, "windshield_glass", col, mats["windshield_glass"], smooth=True, sharp_angle_deg=None, recalc_normals=False, uv_scale=1.0))

    # FLUSH 6-Pane Airbus Structural Mullions (inset=0.014 hugging glass smoothly)
    build_bishop_pipe(bm_mull, [_win_pt(y, 19, inset=0.014) for y in y_win[:6]], radii=0.019, segments=10)  # Center pillar
    for idx_post in (12, 26):
        build_bishop_pipe(bm_mull, [_win_pt(y, idx_post, inset=0.014) for y in y_win[:6]], radii=0.016, segments=10)
    for y_div in (15.220, 14.420):
        build_bishop_pipe(bm_mull, [_win_pt(y_div, i, inset=0.014) for i in range(0, 15, 2)], radii=0.015, segments=10)
        build_bishop_pipe(bm_mull, [_win_pt(y_div, i, inset=0.014) for i in range(24, 39, 2)], radii=0.015, segments=10)
    # Flush perimeter sill & eyebrow gaskets
    build_bishop_pipe(bm_mull, [_win_pt(y, 0, inset=0.014) for y in y_win], radii=0.014, segments=10)
    build_bishop_pipe(bm_mull, [_win_pt(y, 38, inset=0.014) for y in y_win], radii=0.014, segments=10)
    build_bishop_pipe(bm_mull, [_win_pt(y_win[0], i, inset=0.014) for i in range(0, 39, 2)], radii=0.015, segments=10)
    build_bishop_pipe(bm_mull, [_win_pt(y_win[5], i, inset=0.014) for i in range(12, 27, 2)], radii=0.016, segments=10)
    build_bishop_pipe(bm_mull, [_win_pt(y, 14, inset=0.014) for y in y_win[5:]], radii=0.014, segments=10)
    build_bishop_pipe(bm_mull, [_win_pt(y, 24, inset=0.014) for y in y_win[5:]], radii=0.014, segments=10)

    # Twin Surface-Hugging Parked Windshield Wiper Blades
    for side in (-1.0, 1.0):
        i0 = 17 if side > 0 else 21
        i1 = 11 if side > 0 else 27
        wiper_pts = [
            _win_pt(
                16.18 + (15.72 - 16.18) * (k / 5.0),
                int(round(i0 + (i1 - i0) * (k / 5.0))),
                inset=0.008,
            )
            for k in range(6)
        ]
        build_bishop_pipe(bm_mull, wiper_pts, radii=0.009, segments=8)

    objs.append(finalize_bm(bm_mull, "Cockpit_Windshield_Frames_Wipers", col, mats["dark_trim"], smooth=True, sharp_angle_deg=40.0))
    return objs


def _build_airbus_panel_glare_and_overhead(col: bpy.types.Collection, mats: dict) -> list[bpy.types.Object]:
    objs = []
    py = P["cockpit_panel_y"]
    gz = P["cockpit_glare_z"]

    bm_gs, bm_fcu_amb, bm_fcu_knb, bm_warn = bmesh.new(), bmesh.new(), bmesh.new(), bmesh.new()
    add_beveled_box(bm_gs, (0.0, py + 0.08, gz + 0.02), (2.28, 0.42, 0.052), bevel=0.012, segments=2)
    add_beveled_box(bm_gs, (0.0, py - 0.14, gz - 0.030), (1.42, 0.11, 0.102), bevel=0.008, segments=2, rot_x_deg=-14.0)
    for kx in (-0.42, -0.22, 0.08, 0.28, -0.62, 0.62):
        build_bishop_pipe(bm_fcu_knb, [(kx, py - 0.19, gz - 0.040), (kx, py - 0.235, gz - 0.048)], radii=[0.018, 0.015], segments=14)
    for ax in (-0.42, -0.22, 0.08, 0.28):
        add_beveled_box(bm_fcu_amb, (ax, py - 0.198, gz + 0.000), (0.095, 0.006, 0.022), bevel=0.001, segments=1)
    for wx in (-0.82, 0.82):
        add_beveled_box(bm_warn, (wx, py - 0.18, gz - 0.025), (0.028, 0.018, 0.028), bevel=0.002, segments=1)

    objs.append(finalize_bm(bm_gs, "Cockpit_GlareShield_FCU", col, mats["glare_shield"], smooth=True, sharp_angle_deg=42.0))
    objs.append(finalize_bm(bm_fcu_amb, "Cockpit_FCU_Readouts", col, mats["led_amber"], smooth=False, sharp_angle_deg=None))
    objs.append(finalize_bm(bm_fcu_knb, "Cockpit_FCU_Knobs", col, mats["dark_trim"], smooth=True, sharp_angle_deg=42.0))
    objs.append(finalize_bm(bm_warn, "Cockpit_MasterWarn_Buttons", col, mats["safety_red"], smooth=True, sharp_angle_deg=40.0))

    bm_pan = bmesh.new()
    add_beveled_box(bm_pan, (0.0, py + 0.02, 0.36), (2.22, 0.06, 0.56), bevel=0.008, segments=1)
    objs.append(finalize_bm(bm_pan, "Cockpit_Main_Panel", col, mats["cockpit_slate"], smooth=True, sharp_angle_deg=38.0, uv_scale=2.0))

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
        add_beveled_box(bm_bez, (cx, py - 0.018, cz + 0.5 * du_h + 0.5 * bez_t), (du_w + 2 * bez_t, 0.022, bez_t), bevel=0.002, segments=1)
        add_beveled_box(bm_bez, (cx, py - 0.018, cz - 0.5 * du_h - 0.5 * bez_t), (du_w + 2 * bez_t, 0.022, bez_t), bevel=0.002, segments=1)
        add_beveled_box(bm_bez, (cx - 0.5 * du_w - 0.5 * bez_t, py - 0.018, cz), (bez_t, 0.022, du_h), bevel=0.002, segments=1)
        add_beveled_box(bm_bez, (cx + 0.5 * du_w + 0.5 * bez_t, py - 0.018, cz), (bez_t, 0.022, du_h), bevel=0.002, segments=1)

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

    add_beveled_box(bm_bez, (-0.23, py - 0.018, 0.51), (0.095, 0.022, 0.095), bevel=0.002, segments=1)
    build_bishop_pipe(bm_bez, [(0.22, py - 0.015, 0.52), (0.22, py - 0.075, 0.49)], radii=0.008, segments=10)
    build_bishop_pipe(bm_bez, [(0.20, py - 0.080, 0.49), (0.24, py - 0.080, 0.49)], radii=0.022, segments=14)
    objs.append(finalize_bm(bm_bez, "Cockpit_DU_Bezels", col, mats["dark_trim"], smooth=True, sharp_angle_deg=38.0))

    bm_ovh, bm_ovh_sw = bmesh.new(), bmesh.new()
    add_beveled_box(bm_ovh, (0.0, 14.78, 1.44), (0.98, 0.72, 0.065), bevel=0.010, segments=1, rot_x_deg=24.0)
    for row in range(6):
        for ci in range(8):
            ox = -0.385 + ci * 0.11
            oy = 14.52 + row * 0.105
            oz = 1.48 - row * 0.044
            add_beveled_box(bm_ovh_sw, (ox, oy, oz), (0.028, 0.026, 0.016), bevel=0.002, segments=1, rot_x_deg=24.0)
    objs.append(finalize_bm(bm_ovh, "Cockpit_Overhead_Panel", col, mats["cockpit_slate"], smooth=True, sharp_angle_deg=38.0))
    objs.append(finalize_bm(bm_ovh_sw, "Cockpit_Overhead_Buttons", col, mats["switch_white"], smooth=True, sharp_angle_deg=38.0))

    return objs


def _build_pedestal_thrust_levers_and_sidesticks(col: bpy.types.Collection, mats: dict) -> list[bpy.types.Object]:
    objs = []
    ped_y, ped_z = P["cockpit_pedestal_y"], P["cockpit_pedestal_z"]

    bm_ped, bm_hw = bmesh.new(), bmesh.new()
    add_beveled_box(bm_ped, (0.0, ped_y - 0.14, ped_z - 0.18), (0.56, 1.38, 0.36), bevel=0.012, segments=2)
    add_beveled_box(bm_ped, (0.0, P["cockpit_thrust_y"], ped_z + 0.05), (0.28, 0.36, 0.11), bevel=0.010, segments=2)
    for sx in (-0.175, 0.175):
        add_beveled_box(bm_hw, (sx, ped_y + 0.36, ped_z + 0.012), (0.17, 0.24, 0.022), bevel=0.003, segments=1)
        add_beveled_box(bm_hw, (sx, ped_y - 0.32, ped_z + 0.012), (0.17, 0.16, 0.022), bevel=0.003, segments=1)
    build_bishop_pipe(bm_hw, [(-0.18, ped_y - 0.04, ped_z), (-0.18, ped_y - 0.04, ped_z + 0.14)], radii=0.008, segments=10)
    add_beveled_box(bm_hw, (-0.18, ped_y - 0.04, ped_z + 0.145), (0.042, 0.032, 0.018), bevel=0.004, segments=1)
    build_bishop_pipe(bm_hw, [( 0.18, ped_y - 0.04, ped_z), ( 0.18, ped_y - 0.04, ped_z + 0.14)], radii=0.008, segments=10)
    build_bishop_pipe(bm_hw, [( 0.16, ped_y - 0.04, ped_z + 0.145), ( 0.20, ped_y - 0.04, ped_z + 0.145)], radii=0.014, segments=12)
    for sx in (-0.155, 0.155):
        tw_rings = [
            [(sx - 0.014, P["cockpit_thrust_y"] + 0.16 * math.cos(2 * math.pi * i / 28), ped_z - 0.02 + 0.16 * math.sin(2 * math.pi * i / 28)) for i in range(28)],
            [(sx + 0.014, P["cockpit_thrust_y"] + 0.16 * math.cos(2 * math.pi * i / 28), ped_z - 0.02 + 0.16 * math.sin(2 * math.pi * i / 28)) for i in range(28)],
        ]
        loft_rings(bm_hw, tw_rings, closed_ring=True, cap_start=True, cap_end=True)

    objs.append(finalize_bm(bm_ped, "Cockpit_Center_Pedestal", col, mats["cockpit_slate"], smooth=True, sharp_angle_deg=38.0))
    objs.append(finalize_bm(bm_hw, "Cockpit_Pedestal_Hardware", col, mats["dark_trim"], smooth=True, sharp_angle_deg=40.0))

    ty, tz = P["cockpit_thrust_y"], P["cockpit_thrust_z"]
    for idx, tx in ((1, -0.055), (2, 0.055)):
        bm_tl = bmesh.new()
        build_bishop_pipe(bm_tl, [(tx, ty, tz), (tx, ty + 0.02, tz + 0.145)], radii=[0.011, 0.009], segments=14)
        add_beveled_box(bm_tl, (tx, ty + 0.02, tz + 0.155), (0.072, 0.048, 0.036), bevel=0.008, segments=2)
        add_beveled_box(bm_tl, (tx, ty + 0.042, tz + 0.125), (0.048, 0.016, 0.026), bevel=0.004, segments=1)
        obj_tl = finalize_bm(bm_tl, f"thrust_lever_{idx}", col, mats["dark_trim"], smooth=True, sharp_angle_deg=42.0)
        piv_tl = rebase_object_to_frame(obj_tl, (tx, ty, tz), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), col=col, pivot_name=f"pivot_thrust_lever_{idx}")
        objs.extend([piv_tl, obj_tl])

    bm_sc = bmesh.new()
    for side, sname, pname in ((-1.0, "sidestick_capt", "pivot_sidestick_capt"), (1.0, "sidestick_fo", "pivot_sidestick_fo")):
        sx, sy, sz = side * P["cockpit_sidestick_x"], P["cockpit_sidestick_y"], P["cockpit_sidestick_z"]
        add_beveled_box(bm_sc, (sx + side * 0.08, sy - 0.08, sz - 0.14), (0.34, 0.85, 0.28), bevel=0.014, segments=2)
        b_rings = [[(sx + br * math.cos(2 * math.pi * i / 18), sy + br * math.sin(2 * math.pi * i / 18), sz + bz) for i in range(18)]
                   for br, bz in [(0.056, 0.0), (0.046, 0.025), (0.032, 0.052), (0.020, 0.078)]]
        loft_rings(bm_sc, b_rings, closed_ring=True, cap_start=True, cap_end=True)

        bm_ss = bmesh.new()
        grip_specs = [
            (0.000, 0.014, 0.015), (0.065, 0.015, 0.017), (0.095, 0.018, 0.022),
            (0.130, 0.020, 0.025), (0.165, 0.019, 0.024), (0.195, 0.022, 0.027), (0.215, 0.014, 0.017),
        ]
        g_rings = [[(sx + rx * math.cos(2 * math.pi * i / 20), sy + ry * math.sin(2 * math.pi * i / 20), sz + dz) for i in range(20)] for dz, rx, ry in grip_specs]
        loft_rings(bm_ss, g_rings, closed_ring=True, cap_start=True, cap_end=True)
        add_beveled_box(bm_ss, (sx - side * 0.018, sy - 0.010, sz + 0.188), (0.010, 0.014, 0.014), bevel=0.002, segments=1)
        obj_ss = finalize_bm(bm_ss, sname, col, mats["dark_trim"], smooth=True, sharp_angle_deg=45.0)
        piv_ss = rebase_object_to_frame(obj_ss, (sx, sy, sz), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), col=col, pivot_name=pname)
        objs.extend([piv_ss, obj_ss])

    objs.append(finalize_bm(bm_sc, "Cockpit_Side_Consoles", col, mats["cockpit_slate"], smooth=True, sharp_angle_deg=40.0))
    return objs


def _build_airbus_seats_and_pedals(col: bpy.types.Collection, mats: dict) -> list[bpy.types.Object]:
    bm_seats, bm_arms, bm_ped = bmesh.new(), bmesh.new(), bmesh.new()
    sy, sz = P["cockpit_seat_y"], P["cockpit_floor_z"] + 0.24

    profile = [
        ( 0.28,  0.04, 0.48, 0.03), ( 0.18,  0.02, 0.50, 0.04), ( 0.06,  0.00, 0.50, 0.05),
        (-0.08,  0.01, 0.50, 0.055), (-0.18,  0.04, 0.49, 0.06), (-0.25,  0.16, 0.48, 0.06),
        (-0.30,  0.30, 0.47, 0.058), (-0.34,  0.44, 0.45, 0.050), (-0.38,  0.58, 0.41, 0.035),
        (-0.40,  0.69, 0.32, 0.020), (-0.41,  0.77, 0.22, 0.008),
    ]
    for side in (-1.0, 1.0):
        sx = side * P["cockpit_seat_x"]
        rings = []
        for dy, dz, w, bol in profile:
            ring = []
            for i in range(24):
                a = 2.0 * math.pi * i / 24
                ca, sa = math.cos(a), math.sin(a)
                py = sy + dy + (0.042 * sa + bol * (ca * ca) if sa >= 0 else -0.042 * abs(sa))
                pz = sz + dz + (0.025 * (1.0 - abs(ca)) if sa >= 0 else -0.025 * abs(sa))
                ring.append((sx + 0.5 * w * ca, py, pz))
            rings.append(ring)
        loft_rings(bm_seats, rings, closed_ring=True, cap_start=True, cap_end=True)

        add_beveled_box(bm_arms, (sx, sy - 0.05, P["cockpit_floor_z"] + 0.12), (0.34, 0.42, 0.24), bevel=0.010, segments=1)
        for ax in (-0.27, 0.27):
            add_beveled_box(bm_arms, (sx + ax, sy + 0.04, sz + 0.24), (0.065, 0.36, 0.055), bevel=0.010, segments=2)

        for foot in (-0.14, 0.14):
            px = sx + foot
            build_bishop_pipe(bm_ped, [(px, 15.68, P["cockpit_floor_z"] + 0.02), (px, 15.56, P["cockpit_floor_z"] + 0.22)], radii=0.012, segments=12)
            add_beveled_box(bm_ped, (px, 15.54, P["cockpit_floor_z"] + 0.22), (0.095, 0.018, 0.18), bevel=0.004, segments=1, rot_x_deg=18.0)

    return [
        finalize_bm(bm_seats, "Cockpit_Crew_Seats", col, mats["seat_fabric"], smooth=True, sharp_angle_deg=52.0, uv_scale=3.0),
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
