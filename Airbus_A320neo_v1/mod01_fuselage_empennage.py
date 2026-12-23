"""
mod01_fuselage_empennage.py (Airbus_A320neo_v1) -
- Boundary-conformal 64-vertex pressurized oval fuselage (3.95 m x 4.14 m) with exact smooth
  6-pane Airbus cockpit windshield opening (ZERO stair-stepping!)
- Smooth nose radome w/ subtle lightning diverter strips + hollow titanium APU exhaust nozzle at y=-19.570 m
- Sculpted belly Karman wing-root fairing blending wing into fuselage
- Recessed 3D passenger window belt frames + dark tinted glazing strip
- Tall swept vertical stabilizer (z_top=+7.710 m -> 11.760 m height) + `rudder` (`pivot_rudder`)
- Swept horizontal tailplane + `elevator` (`pivot_elevator`)
- SATCOM teardrop dome, VHF blade antennas (spine & belly), 3 nose Pitots, 2 AoA vanes, static ports,
  dorsal/ventral red anti-collision beacons, and belly taxi/landing lights.
"""
from __future__ import annotations

import math

import bpy
import bmesh
from mathutils import Vector

from blender_core import (
    build_bishop_pipe,
    ensure_collection,
    finalize_bm,
    loft_rings,
    orient_normals_away_from,
    rebase_object_to_frame,
)
from params import (
    PARAMS as P,
    cockpit_windshield_z_bounds,
    fuselage_half_width_at,
    fuselage_side_uv,
    fuselage_surface_point,
    fuselage_theta_for_z,
    fuselage_z_bot_at,
    fuselage_z_top_at,
    htail_planform_at,
    sym_airfoil_z,
    vtail_planform_at,
)


def fuselage_band_thetas(y: float) -> list[float]:
    """
    Shared 64-vertex boundary-conformal circumferential angle layout used by BOTH
    Fuselage_Monocoque AND Cockpit_Interior_Shell so the 6-pane Airbus windshield
    cutout traces razor-smooth curved window boundaries with ZERO stair-stepping:
      - Band A (i=0..11,  12 segs): Starboard windshield height [th_bot_R -> th_top_R]
      - Band B (i=12..19,  8 segs): Cockpit eyebrow / roof crown [th_top_R -> th_top_L]
      - Band C (i=20..31, 12 segs): Port windshield height       [th_top_L -> th_bot_L]
      - Band D (i=32..63, 32 segs): Lower fuselage flanks -> Belly (i=48) -> Starboard lower
    """
    ywf, ywr = P["y_win_front"], P["y_win_rear"]
    if ywr <= y <= ywf:
        zb, zt = cockpit_windshield_z_bounds(y)
        th_bot_r = fuselage_theta_for_z(y, zb)
        th_top_r = fuselage_theta_for_z(y, zt)
        if th_top_r < th_bot_r + 0.06:
            th_top_r = th_bot_r + 0.06
    elif y > ywf:
        t = min(1.0, (y - ywf) / 0.85)
        t_s = t * t * (3.0 - 2.0 * t)
        zb0, zt0 = cockpit_windshield_z_bounds(ywf)
        th_b0, th_t0 = fuselage_theta_for_z(ywf, zb0), fuselage_theta_for_z(ywf, zt0)
        th_bot_r = th_b0 * (1.0 - t_s) + (0.04 * math.pi) * t_s
        th_top_r = th_t0 * (1.0 - t_s) + (0.34 * math.pi) * t_s
    else:
        t = min(1.0, (ywr - y) / 1.20)
        t_s = t * t * (3.0 - 2.0 * t)
        zb0, zt0 = cockpit_windshield_z_bounds(ywr)
        th_b0, th_t0 = fuselage_theta_for_z(ywr, zb0), fuselage_theta_for_z(ywr, zt0)
        th_bot_r = th_b0 * (1.0 - t_s) + (0.04 * math.pi) * t_s
        th_top_r = th_t0 * (1.0 - t_s) + (0.34 * math.pi) * t_s

    th_top_l = math.pi - th_top_r
    th_bot_l = math.pi - th_bot_r

    thetas: list[float] = []
    for k in range(12):
        thetas.append(th_bot_r + (th_top_r - th_bot_r) * k / 12.0)
    for k in range(8):
        thetas.append(th_top_r + (th_top_l - th_top_r) * k / 8.0)
    for k in range(12):
        thetas.append(th_top_l + (th_bot_l - th_top_l) * k / 12.0)
    th_end = 2.0 * math.pi + th_bot_r
    for k in range(32):
        thetas.append(th_bot_l + (th_end - th_bot_l) * k / 32.0)
    return thetas


def _build_fuselage_and_apu(col: bpy.types.Collection, mats: dict) -> list[bpy.types.Object]:
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.verify()

    y_stations = [
        18.000, 17.950, 17.850, 17.680, 17.450, 17.180, 16.880, 16.550, 16.300,
        16.050, 15.860, 15.650, 15.420, 15.160, 14.880, 14.640, 14.420,
        13.950, 13.300, 12.400, 10.200, 7.500, 4.500, 1.500, -1.500, -4.800, -8.600,
        -10.200, -11.800, -13.400, -15.000, -16.400, -17.600, -18.550, -19.200, -19.520,
    ]
    n_seg = 64
    vert_rings: list[list[bmesh.types.BMVert]] = []
    for y in y_stations:
        thetas = fuselage_band_thetas(y)
        vert_rings.append([bm.verts.new(fuselage_surface_point(y, th)) for th in thetas])

    for r in range(len(y_stations) - 1):
        y_mid = 0.5 * (y_stations[r] + y_stations[r + 1])
        in_win_y = P["y_win_rear"] < y_mid < P["y_win_front"]
        # Wraparound 6-pane Airbus windshield: forward panes span across front crown (i=0..31),
        # aft side panes span port & starboard sides (i=0..11 & i=20..31) leaving cockpit roof intact!
        is_front_wrap = y_mid > 15.20
        for i in range(n_seg):
            j = (i + 1) % n_seg
            if in_win_y:
                if is_front_wrap and (0 <= i <= 31):
                    continue
                if (not is_front_wrap) and ((0 <= i <= 11) or (20 <= i <= 31)):
                    continue
            try:
                f = bm.faces.new((vert_rings[r][i], vert_rings[r][j], vert_rings[r + 1][j], vert_rings[r + 1][i]))
                for lp in f.loops:
                    lp[uv_layer].uv = fuselage_side_uv(lp.vert.co.y, lp.vert.co.z)
            except ValueError:
                pass

    # Cap smooth radome nose tip at exact y = 18.000 m
    vc_nose = bm.verts.new((0.0, P["y_nose_tip"], -0.470))
    for i in range(n_seg):
        j = (i + 1) % n_seg
        try:
            f = bm.faces.new((vc_nose, vert_rings[0][j], vert_rings[0][i]))
            for lp in f.loops:
                lp[uv_layer].uv = fuselage_side_uv(lp.vert.co.y, lp.vert.co.z)
        except ValueError:
            pass

    # Add 75 mm structural skin return flange around cockpit windshield opening
    bm.edges.ensure_lookup_table()
    win_edges = [
        (e.verts[0], e.verts[1])
        for e in bm.edges
        if len(e.link_faces) == 1 and (14.35 < 0.5 * (e.verts[0].co.y + e.verts[1].co.y) < 16.12)
    ]
    rim_map: dict[bmesh.types.BMVert, bmesh.types.BMVert] = {}
    for v0, v1 in win_edges:
        for v in (v0, v1):
            if v not in rim_map:
                inward = (Vector((0.0, v.co.y, 0.30)) - v.co).normalized() * 0.075
                rim_map[v] = bm.verts.new(v.co + inward)
        try:
            f = bm.faces.new((v0, v1, rim_map[v1], rim_map[v0]))
            for lp in f.loops:
                lp[uv_layer].uv = fuselage_side_uv(lp.vert.co.y, lp.vert.co.z)
        except ValueError:
            pass

    unused = [v for v in bm.verts if len(v.link_faces) == 0]
    if unused:
        bmesh.ops.delete(bm, geom=unused, context="VERTS")

    obj_fus = finalize_bm(bm, "Fuselage_Monocoque", col, mats["fuselage_livery"], smooth=True, sharp_angle_deg=44.0, uv_scale=None)

    # Hollow Metallic Titanium APU Exhaust Nozzle Cone terminating at exact y = -19.570 m (length = 37.570 m!)
    bm_apu = bmesh.new()
    zc_apu = P["z_apu_center"]
    r_apu = P["apu_exhaust_radius"]
    build_bishop_pipe(
        bm_apu,
        [(0.0, -19.250, zc_apu), (0.0, -19.440, zc_apu), (0.0, P["y_tail_aft"], zc_apu)],
        radii=[r_apu * 1.10, r_apu * 0.96, r_apu * 0.86],
        segments=28,
        hollow_inner_ratio=0.80,
    )
    obj_apu = finalize_bm(bm_apu, "TailCone_APU_Exhaust", col, mats["exhaust_core"], smooth=True, sharp_angle_deg=45.0, uv_scale=4.0)

    # Radome Lightning Diverter Strips (6 crisp metallic ribs on nose cone)
    bm_div = bmesh.new()
    for ang_deg in (-42, -16, 12, 168, 196, 222):
        th = math.radians(ang_deg)
        pts = []
        for yd in (17.78, 17.42, 17.02, 16.62):
            px, py, pz = fuselage_surface_point(yd, th)
            n = Vector((px, 0.0, pz + 0.45)).normalized()
            pts.append((px + n.x * 0.008, py, pz + n.z * 0.008))
        build_bishop_pipe(bm_div, pts, radii=0.006, segments=6)
    obj_div = finalize_bm(bm_div, "Radome_Lightning_Diverters", col, mats["titanium"], smooth=True, sharp_angle_deg=45.0)

    return [obj_fus, obj_apu, obj_div]


def _build_karman_belly_fairing(col: bpy.types.Collection, mats: dict) -> bpy.types.Object:
    """Signature Airbus A320 belly wing-box Karman fairing blending wing root smoothly into lower fuselage."""
    bm = bmesh.new()
    # Axial belly fairing stations spanning y = +6.40 m to -5.10 m
    specs = [
        ( 6.40, 0.90, -1.65, -2.02),
        ( 5.40, 1.65, -1.20, -2.14),
        ( 4.10, 2.04, -0.78, -2.24),
        ( 2.20, 2.10, -0.68, -2.28),
        ( 0.00, 2.10, -0.72, -2.28),
        (-2.20, 2.04, -0.82, -2.26),
        (-3.60, 1.72, -1.10, -2.16),
        (-4.50, 1.15, -1.52, -2.06),
        (-5.10, 0.45, -1.85, -1.98),
    ]
    n_seg = 32
    rings = []
    for y, hw, zt, zb in specs:
        zc, hz = 0.5 * (zt + zb), max(0.05, 0.5 * (zt - zb))
        ring = []
        for i in range(n_seg):
            a = 2.0 * math.pi * i / n_seg
            ca, sa = math.cos(a), math.sin(a)
            px = math.copysign(abs(ca) ** 0.85, ca) * hw
            pz = zc + math.copysign(abs(sa) ** 0.85, sa) * hz
            ring.append((px, y, pz))
        rings.append(ring)
    loft_rings(bm, rings, closed_ring=True, cap_start=True, cap_end=True)
    return finalize_bm(bm, "Fuselage_Karman_BellyFairing", col, mats["pearl_white"], smooth=True, sharp_angle_deg=48.0, uv_scale=0.5)


def _build_cabin_window_strip_and_doors(col: bpy.types.Collection, mats: dict) -> list[bpy.types.Object]:
    """
    Crisp 3D dark-tinted flush recessed passenger window band + subtle frame bezels on both port & starboard flanks
    (overlaid directly onto the orthographic livery window belt for real specular reflections at close range!).
    """
    bm_glass = bmesh.new()
    bm_frame = bmesh.new()
    z_win = 0.380
    for side in (-1.0, 1.0):
        # Continuous sleek dark tinted window glass strip with crisp upper/lower trim rails spanning forward & aft cabin
        for y_start, y_end in ((11.45, 2.05), (-1.40, -10.35)):
            n_y = 14
            y_vals = [y_start + (y_end - y_start) * k / (n_y - 1) for k in range(n_y)]
            th_b = fuselage_theta_for_z(0.0, z_win - 0.145)
            th_t = fuselage_theta_for_z(0.0, z_win + 0.145)
            if side < 0.0:
                th_b, th_t = math.pi - th_t, math.pi - th_b
            g_rings = []
            for y in y_vals:
                ring = []
                for k in range(5):
                    th = th_b + (th_t - th_b) * k / 4.0
                    px, py, pz = fuselage_surface_point(y, th)
                    out = Vector((px, 0.0, pz)).normalized() * 0.005
                    ring.append((px + out.x, py, pz + out.z))
                g_rings.append(ring)
            loft_rings(bm_glass, g_rings, closed_ring=False, cap_start=False, cap_end=False, flip_winding=(side < 0.0))

            # Subtle dark trim rails framing the window belt
            for edge_idx in (0, -1):
                rail_pts = [g_rings[r][edge_idx] for r in range(n_y)]
                build_bishop_pipe(bm_frame, rail_pts, radii=0.009, segments=6)

        # Subtle L1/R1, L2/R2 door handles & overwing exit grab recesses
        for yd, zd in ((12.66, 0.25), (-11.50, 0.42)):
            th_d = fuselage_theta_for_z(yd, zd)
            if side < 0.0:
                th_d = math.pi - th_d
            px, py, pz = fuselage_surface_point(yd, th_d)
            out = Vector((px, 0.0, pz)).normalized() * 0.012
            build_bishop_pipe(bm_frame, [(px + out.x, py - 0.12, pz + out.z), (px + out.x, py + 0.12, pz + out.z)], radii=0.014, segments=8)

    orient_normals_away_from(bm_glass, (0.0, 0.0, 0.0))
    return [
        finalize_bm(bm_glass, "Cabin_PassengerWindows_Glass", col, mats["cabin_glass"], smooth=True, sharp_angle_deg=None, recalc_normals=False),
        finalize_bm(bm_frame, "Cabin_Window_Door_Trim", col, mats["dark_trim"], smooth=True, sharp_angle_deg=42.0),
    ]


def _build_empennage_and_controls(col: bpy.types.Collection, mats: dict) -> list[bpy.types.Object]:
    objs = []

    # 1. Tall Swept Vertical Stabilizer (`Vertical_Stabilizer`, z_top = +7.710 m -> exact 11.760 m height!)
    bm_fin = bmesh.new()
    z_vals = [1.50, 1.90, 2.05, 3.00, 4.10, 5.20, 6.35, 7.52, P["vtail_tip_z"]]
    n_af = 28
    rings = []
    for z in z_vals:
        y_le, chord, tc = vtail_planform_at(z)
        u_max = (1.0 - P["rudder_chord_frac"] - 0.014) if (P["rudder_z_bot"] <= z <= P["rudder_z_top"]) else 1.0
        tip_t = 0.25 if z >= P["vtail_tip_z"] - 0.01 else 1.0
        ring = []
        for i in range(n_af):
            ang = 2.0 * math.pi * i / n_af
            u = u_max * 0.5 * (1.0 - math.cos(ang))
            xu = sym_airfoil_z(u, tc * tip_t) * chord * (1.0 if ang <= math.pi else -1.0)
            ring.append((xu, y_le - u * chord, z))
        rings.append(ring)
    loft_rings(bm_fin, rings, closed_ring=True, cap_start=True, cap_end=True)
    objs.append(finalize_bm(bm_fin, "Vertical_Stabilizer", col, mats["tail_livery"], smooth=True, sharp_angle_deg=42.0, uv_scale=None))

    # Swept Dorsal Fin Fillet blending fin leading edge smoothly into fuselage spine
    bm_dors = bmesh.new()
    d_rings = []
    for yd, z_top_d, hw in [(-9.50, 2.04, 0.05), (-10.50, 2.26, 0.14), (-11.45, 2.75, 0.24), (-12.50, 3.35, 0.26)]:
        z_bot_d = fuselage_z_top_at(yd) - 0.18
        d_rings.append([(0.0, yd, z_top_d), (hw, yd, 0.5 * (z_top_d + z_bot_d)), (hw * 0.9, yd, z_bot_d), (-hw * 0.9, yd, z_bot_d), (-hw, yd, 0.5 * (z_top_d + z_bot_d))])
    loft_rings(bm_dors, d_rings, closed_ring=True, cap_start=True, cap_end=True)
    objs.append(finalize_bm(bm_dors, "Vertical_Fin_DorsalFillet", col, mats["navy"], smooth=True, sharp_angle_deg=45.0))

    # 2. Swept `rudder` rebased under `pivot_rudder` (Three.js rotation.y tracks exact swept hinge line!)
    bm_rud = bmesh.new()
    z_rud = [P["rudder_z_bot"], 2.85, 3.85, 4.95, 6.20, P["rudder_z_top"]]
    u_rh = 1.0 - P["rudder_chord_frac"]
    r_rings = []
    for z in z_rud:
        y_le, chord, tc = vtail_planform_at(z)
        y_h = y_le - u_rh * chord
        c_rud = chord * P["rudder_chord_frac"]
        half_t = sym_airfoil_z(u_rh, tc) * chord
        ring = []
        for i in range(20):
            ang = 2.0 * math.pi * i / 20
            if ang <= math.pi * 0.5 or ang >= math.pi * 1.5:
                sx, py = half_t * math.sin(ang), y_h + half_t * 0.85 * math.cos(ang)
            else:
                s_side = 1.0 - 2.0 * ((ang - math.pi * 0.5) / math.pi)
                dist_te = 1.0 - abs(s_side)
                py, sx = y_h - dist_te * c_rud, s_side * half_t * (0.10 + 0.90 * (1.0 - dist_te))
            ring.append((sx, py, z))
        r_rings.append(ring)
    loft_rings(bm_rud, r_rings, closed_ring=True, cap_start=True, cap_end=True)
    obj_rud = finalize_bm(bm_rud, "rudder", col, mats["navy"], smooth=True, sharp_angle_deg=42.0, uv_scale=0.5)

    yle_b, cb, _ = vtail_planform_at(P["rudder_z_bot"])
    yle_t, ct, _ = vtail_planform_at(P["rudder_z_top"])
    p_bot = Vector((0.0, yle_b - u_rh * cb, P["rudder_z_bot"]))
    p_top = Vector((0.0, yle_t - u_rh * ct, P["rudder_z_top"]))
    z_hinge = (p_top - p_bot).normalized()
    x_hinge = Vector((1.0, 0.0, 0.0))
    piv_rud = rebase_object_to_frame(obj_rud, tuple(0.5 * (p_bot + p_top)), tuple(x_hinge), tuple(z_hinge.cross(x_hinge).normalized()), tuple(z_hinge), col=col, pivot_name="pivot_rudder")
    objs.extend([piv_rud, obj_rud])

    # 3. Swept Horizontal Tailplane (L & R, 6-deg dihedral)
    bm_ht = bmesh.new()
    u_eh = 1.0 - P["elevator_chord_frac"]
    for side in (-1.0, 1.0):
        x_ht = [0.55, P["elevator_x_in"], 1.90, 3.40, 4.85, P["elevator_x_out"], P["htail_half_span"]]
        ht_rings = []
        for ax in x_ht:
            y_le, chord, z_c, tc = htail_planform_at(ax)
            u_max = (u_eh - 0.015) if (P["elevator_x_in"] <= ax <= P["elevator_x_out"]) else 1.0
            tip_t = 0.28 if ax >= P["htail_half_span"] - 0.01 else 1.0
            ring = []
            for i in range(24):
                ang = 2.0 * math.pi * i / 24
                u = u_max * 0.5 * (1.0 - math.cos(ang))
                zu = sym_airfoil_z(u, tc * tip_t) * chord * (1.0 if ang <= math.pi else -1.0)
                ring.append((side * ax, y_le - u * chord, z_c + zu))
            ht_rings.append(ring)
        loft_rings(bm_ht, ht_rings, closed_ring=True, cap_start=True, cap_end=True, flip_winding=(side < 0.0))
    objs.append(finalize_bm(bm_ht, "Horizontal_Stabilizer", col, mats["wing_grey"], smooth=True, sharp_angle_deg=42.0, uv_scale=0.5))

    # 4. Coupled Pitch `elevator` (L & R panels unified cleanly under `pivot_elevator` for single-axis JSBSim pitch!)
    bm_el = bmesh.new()
    for side in (-1.0, 1.0):
        x_el = [P["elevator_x_in"], 1.90, 3.40, 4.85, P["elevator_x_out"]]
        el_rings = []
        for ax in x_el:
            y_le, chord, z_c, tc = htail_planform_at(ax)
            y_h = y_le - u_eh * chord
            c_el = chord * P["elevator_chord_frac"]
            half_t = sym_airfoil_z(u_eh, tc) * chord
            ring = []
            for i in range(20):
                ang = 2.0 * math.pi * i / 20
                if ang <= math.pi * 0.5 or ang >= math.pi * 1.5:
                    sz, py = half_t * math.sin(ang), y_h + half_t * 0.85 * math.cos(ang)
                else:
                    s_side = 1.0 - 2.0 * ((ang - math.pi * 0.5) / math.pi)
                    dist_te = 1.0 - abs(s_side)
                    py, sz = y_h - dist_te * c_el, s_side * half_t * (0.08 + 0.92 * (1.0 - dist_te))
                ring.append((side * ax, py, z_c + sz))
            el_rings.append(ring)
        loft_rings(bm_el, el_rings, closed_ring=True, cap_start=True, cap_end=True, flip_winding=(side < 0.0))
    obj_el = finalize_bm(bm_el, "elevator", col, mats["wing_grey"], smooth=True, sharp_angle_deg=42.0, uv_scale=0.5)
    yle_e, ce, ze, _ = htail_planform_at(2.40)
    piv_el = rebase_object_to_frame(obj_el, (0.0, yle_e - u_eh * ce, ze), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), col=col, pivot_name="pivot_elevator")
    objs.extend([piv_el, obj_el])

    return objs


def _build_antennas_probes_and_beacons(col: bpy.types.Collection, mats: dict) -> list[bpy.types.Object]:
    objs = []

    # 1. Spine SATCOM Teardrop Radome Fairing (y = -4.0..-6.6 m)
    bm_sat = bmesh.new()
    sat_specs = [(-4.00, 0.05, 0.03), (-4.45, 0.34, 0.24), (-5.20, 0.42, 0.30), (-6.10, 0.32, 0.22), (-6.75, 0.05, 0.03)]
    sat_rings = []
    for ys, rx, rz in sat_specs:
        zb = fuselage_z_top_at(ys) - 0.04
        sat_rings.append([(rx * math.cos(2 * math.pi * i / 18), ys, zb + rz * max(0.0, math.sin(2 * math.pi * i / 18))) for i in range(18)])
    loft_rings(bm_sat, sat_rings, closed_ring=True, cap_start=True, cap_end=True)
    objs.append(finalize_bm(bm_sat, "Antenna_SATCOM_Radome", col, mats["pearl_white"], smooth=True, sharp_angle_deg=48.0))

    # 2. VHF Spine & Belly Blade Antennas
    bm_ant = bmesh.new()
    for y_a, z_dir, h_a in ((10.20, 1.0, 0.42), (-8.80, 1.0, 0.38), (6.50, -1.0, 0.34), (-6.20, -1.0, 0.32)):
        z0 = (fuselage_z_top_at(y_a) - 0.03) if z_dir > 0 else (fuselage_z_bot_at(y_a) + 0.03)
        a_rings = [
            [(0.025 * math.sin(2 * math.pi * i / 12), y_a + 0.14 * math.cos(2 * math.pi * i / 12), z0) for i in range(12)],
            [(0.012 * math.sin(2 * math.pi * i / 12), y_a - 0.16 + 0.07 * math.cos(2 * math.pi * i / 12), z0 + z_dir * h_a) for i in range(12)],
        ]
        loft_rings(bm_ant, a_rings, closed_ring=True, cap_start=True, cap_end=True)
    objs.append(finalize_bm(bm_ant, "Antennas_VHF_Blades", col, mats["pearl_white"], smooth=True, sharp_angle_deg=44.0))

    # 3. Nose Pitot Probes (3), AoA Vanes (2), and Static Ports mounted strictly onto nose fuselage OML!
    bm_probes = bmesh.new()
    for side, z_p, y_p in ((-1.0, -0.35, 15.65), (-1.0, -0.68, 15.25), (1.0, -0.45, 15.55)):
        th = fuselage_theta_for_z(y_p, z_p)
        if side < 0.0:
            th = math.pi - th
        px, py, pz = fuselage_surface_point(y_p, th)
        n = Vector((px, 0.0, pz)).normalized()
        # Base mast + L-tube pointing forward +Y
        p_out = Vector((px, py, pz)) + n * 0.085
        build_bishop_pipe(bm_probes, [(px - n.x * 0.02, py, pz - n.z * 0.02), tuple(p_out)], radii=0.012, segments=10)
        build_bishop_pipe(bm_probes, [(p_out.x, py - 0.03, p_out.z), (p_out.x, py + 0.17, p_out.z)], radii=[0.008, 0.005], segments=10)

    for side in (-1.0, 1.0):
        y_aoa, z_aoa = 14.85, -0.22
        th = fuselage_theta_for_z(y_aoa, z_aoa)
        if side < 0.0:
            th = math.pi - th
        px, py, pz = fuselage_surface_point(y_aoa, th)
        n = Vector((px, 0.0, pz)).normalized()
        build_bishop_pipe(bm_probes, [(px, py, pz), (px + n.x * 0.05, py - 0.04, pz + n.z * 0.05)], radii=[0.016, 0.004], segments=8)
        # Flush Static Port plate slightly aft
        th_s = fuselage_theta_for_z(13.80, -0.45)
        if side < 0.0:
            th_s = math.pi - th_s
        sx, sy, sz = fuselage_surface_point(13.80, th_s)
        ns = Vector((sx, 0.0, sz)).normalized()
        build_bishop_pipe(bm_probes, [(sx - ns.x * 0.01, sy, sz - ns.z * 0.01), (sx + ns.x * 0.008, sy, sz + ns.z * 0.008)], radii=0.042, segments=14)
    objs.append(finalize_bm(bm_probes, "Nose_Pitot_AoA_StaticPorts", col, mats["titanium"], smooth=True, sharp_angle_deg=44.0))

    # 4. Dorsal & Ventral Red Anti-Collision Beacon Domes + Belly Landing/Taxi Lights
    bm_bcn_base, bm_bcn_led = bmesh.new(), bmesh.new()
    for y_b, z_dir in ((3.20, 1.0), (5.80, -1.0)):
        zb = fuselage_z_top_at(y_b) if z_dir > 0 else fuselage_z_bot_at(y_b)
        build_bishop_pipe(bm_bcn_base, [(0.0, y_b, zb - z_dir * 0.03), (0.0, y_b, zb + z_dir * 0.045)], radii=[0.078, 0.068], segments=16)
        build_bishop_pipe(bm_bcn_led, [(0.0, y_b, zb + z_dir * 0.040), (0.0, y_b, zb + z_dir * 0.115)], radii=[0.052, 0.020], segments=16)
    objs.append(finalize_bm(bm_bcn_base, "AntiCollision_Beacon_Bases", col, mats["titanium"], smooth=True, sharp_angle_deg=42.0))
    objs.append(finalize_bm(bm_bcn_led, "AntiCollision_Beacons_Red", col, mats["led_red"], smooth=True, sharp_angle_deg=45.0))

    # Belly Taxi & Runway Turnoff Lights near nose gear bay
    bm_tl = bmesh.new()
    for sx in (-0.38, 0.38):
        zb_l = fuselage_z_bot_at(12.20)
        build_bishop_pipe(bm_tl, [(sx, 12.15, zb_l + 0.04), (sx, 12.30, zb_l - 0.02)], radii=0.065, segments=14)
    objs.append(finalize_bm(bm_tl, "Belly_LandingTaxi_Lights", col, mats["led_white"], smooth=True, sharp_angle_deg=45.0))

    return objs


def build_fuselage_empennage(mats: dict) -> list[bpy.types.Object]:
    col = ensure_collection("01_Fuselage_Empennage")
    objs = _build_fuselage_and_apu(col, mats)
    objs.append(_build_karman_belly_fairing(col, mats))
    objs.extend(_build_cabin_window_strip_and_doors(col, mats))
    objs.extend(_build_empennage_and_controls(col, mats))
    objs.extend(_build_antennas_probes_and_beacons(col, mats))
    return objs
