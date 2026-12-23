"""
mod01_fuselage_empennage.py (v2 Photoreal) - Smooth 64-seg teardrop composite monocoque fuselage
with continuous canopy-sill depression (zero pinch at y=-1.25 m), sculpted DA40 NG twin asymmetric
recessed cooling intakes with radiator core fins, hollow brushed stainless exhaust stub + recessed
heat-shield bezel, zero-z-fighting Karman wing-root fillets, T-tail empennage with dorsal fairing,
hinged rudder & elevator, VHF/XPDR antennas, tail skid + tie-down ring, and Camloc cowl latches.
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
    rebase_object_to_frame,
)
from params import (
    PARAMS as P,
    airfoil_z_offsets,
    canopy_z_top_at,
    fuselage_half_width_at,
    fuselage_surface_point,
    fuselage_z_bot_at,
    fuselage_z_top_at,
    htail_planform_at,
    vtail_planform_at,
    wing_surface_point,
)


def _cockpit_bay_blend(y: float) -> float:
    """Smooth C1 blend in [0, 1] opening the cockpit bay from y_canopy_front to y_canopy_rear (zero sharp crease!)."""
    yf = P["y_canopy_front"]
    yr = P["y_canopy_rear"]
    if y >= yf or y <= yr:
        return 0.0
    # 0.14 m smooth ramp at windshield base and 0.24 m smooth ramp into aft dorsal spine
    ramp_f = min(1.0, (yf - y) / 0.14)
    ramp_r = min(1.0, (y - yr) / 0.24)
    tf = ramp_f * ramp_f * (3.0 - 2.0 * ramp_f)
    tr = ramp_r * ramp_r * (3.0 - 2.0 * ramp_r)
    return tf * tr


def _fuselage_ring_smooth(y: float, n_seg: int = 64) -> list[tuple[float, float, float]]:
    """64-segment smooth fuselage ring with smooth C1 cockpit tub depression."""
    hw = fuselage_half_width_at(y)
    zt_sill = fuselage_z_top_at(y)
    zt_oml = canopy_z_top_at(y)
    zb = fuselage_z_bot_at(y)
    bay = _cockpit_bay_blend(y)

    ring = []
    for i in range(n_seg):
        theta = 2.0 * math.pi * i / n_seg
        px_oml, py_oml, pz_oml = fuselage_surface_point(y, theta, use_canopy_oml=True)
        if bay <= 1e-4:
            ring.append((px_oml, py_oml, pz_oml))
            continue

        ct = math.cos(theta)
        st = math.sin(theta)
        if st <= 0.14:
            ring.append((px_oml, py_oml, pz_oml))
        else:
            # Smoothly recess upper arch into coaming sill & inner tub well strictly inside outer skin
            s_frac = (st - 0.14) / 0.86  # 0 at sill outer, 1 at centerline
            x_sill = ct * hw
            if s_frac < 0.22:
                k = s_frac / 0.22
                x_dep = x_sill * (1.0 - 0.06 * k)
                z_dep = zt_sill + 0.008 * math.sin(math.pi * k)
            else:
                k = (s_frac - 0.22) / 0.78
                # Keep interior basin strictly above belly by >= 35 mm so zero poke-through
                z_floor_safe = max(P["z_floor"] - 0.015, zb + 0.040)
                x_dep = x_sill * (0.94 - 0.18 * k)
                z_dep = zt_sill * (1.0 - k) + z_floor_safe * k
            px = px_oml * (1.0 - bay) + x_dep * bay
            pz = pz_oml * (1.0 - bay) + z_dep * bay
            ring.append((px, y, pz))
    return ring


def _build_fuselage_shell(col: bpy.types.Collection, mats: dict) -> bpy.types.Object:
    bm = bmesh.new()
    # High-density 54 axial stations for silk-smooth teardrop curvature
    y_stations = [
        2.185, 2.165, 2.130, 2.085, 2.030, 1.960, 1.880, 1.790, 1.690, 1.580,
        1.460, 1.330, 1.200, 1.090, 1.020, 0.960, 0.940, 0.900, 0.840, 0.760,
        0.660, 0.540, 0.400, 0.250, 0.100, -0.060, -0.220, -0.380, -0.540, -0.700,
        -0.850, -0.980, -1.080, -1.160, -1.210, -1.250, -1.320, -1.420, -1.560,
        -1.740, -1.960, -2.220, -2.520, -2.840, -3.180, -3.520, -3.860, -4.180,
        -4.480, -4.740, -4.960, -5.100, -5.180,
    ]
    n_seg = 64
    rings = [_fuselage_ring_smooth(y, n_seg=n_seg) for y in y_stations]
    y_min, y_max = y_stations[-1], y_stations[0]
    uv_u = [(y_max - y) / (y_max - y_min) for y in y_stations]
    loft_rings(bm, rings, closed_ring=True, cap_start=True, cap_end=True, uv_u_vals=uv_u)
    return finalize_bm(bm, "Fuselage_Monocoque", col, mats["fuselage_livery"], smooth=True, sharp_angle_deg=48.0, uv_scale=None)


def _build_asymmetric_nose_intakes(col: bpy.types.Collection, mats: dict) -> list[bpy.types.Object]:
    """
    Prominent, sculpted DA40 NG twin asymmetric cheek cooling intakes + lower radiator chin scoop.
    Positioned proud of the nose cowl cheek contour so the dark recessed ducts & horizontal
    radiator fins read clearly in macro & hero renders (never swallowed inside the cowl).
    """
    objs = []
    # (name, x_center, y_mouth, z_center, w_half, h_half, depth, yaw_deg)
    intake_specs = [
        ("Cowl_Intake_Starboard",  0.225, 2.095,  0.045, 0.095, 0.044, 0.250,  14.0),
        ("Cowl_Intake_Port",      -0.215, 2.100,  0.062, 0.072, 0.036, 0.230, -14.0),
        ("Cowl_Intake_Chin",       0.000, 2.035, -0.105, 0.112, 0.038, 0.240,   0.0),
    ]
    for name, xc, yf, zc, wh, hh, depth, yaw_deg in intake_specs:
        bm_lip = bmesh.new()
        bm_cowl_cheek = bmesh.new()
        n_pts = 32
        cyaw = math.cos(math.radians(yaw_deg))
        syaw = math.sin(math.radians(yaw_deg))

        def _pt(lx: float, ly: float, lz: float) -> tuple[float, float, float]:
            # Rotate gently to follow nose cheek curvature
            rx = lx * cyaw - ly * syaw
            ry = lx * syaw + ly * cyaw
            return (xc + rx, yf + ry, zc + lz)

        # 1. White painted sculpted aerodynamic intake housing blending smoothly aft into cowling
        cheek_stations = [
            (-0.32, 0.72, 0.65),
            (-0.18, 1.12, 1.12),
            (-0.05, 1.18, 1.18),
            ( 0.025, 1.08, 1.08),
            ( 0.042, 0.98, 0.98),
        ]
        cheek_rings = []
        for dy, sx, sz in cheek_stations:
            ring = []
            for i in range(n_pts):
                ang = 2.0 * math.pi * i / n_pts
                ca, sa = math.cos(ang), math.sin(ang)
                lx = math.copysign(abs(ca) ** 0.65, ca) * wh * sx
                lz = math.copysign(abs(sa) ** 0.65, sa) * hh * sz
                ring.append(_pt(lx, dy, lz))
            cheek_rings.append(ring)
        loft_rings(bm_cowl_cheek, cheek_rings, closed_ring=True, cap_start=True, cap_end=False)
        objs.append(finalize_bm(bm_cowl_cheek, f"{name}_Fairing", col, mats["pearl_white"], smooth=True, sharp_angle_deg=45.0, uv_scale=2.0))

        # 2. Carbon-fiber sharp intake lip curling into deep dark duct
        lip_stations = [
            ( 0.042, 0.99, 0.99),
            ( 0.052, 0.94, 0.93),
            ( 0.036, 0.85, 0.82),
            (-depth, 0.72, 0.68),
        ]
        lip_rings = []
        for dy, sx, sz in lip_stations:
            ring = []
            for i in range(n_pts):
                ang = 2.0 * math.pi * i / n_pts
                ca, sa = math.cos(ang), math.sin(ang)
                lx = math.copysign(abs(ca) ** 0.65, ca) * wh * sx
                lz = math.copysign(abs(sa) ** 0.65, sa) * hh * sz
                ring.append(_pt(lx, dy, lz))
            lip_rings.append(ring)
        loft_rings(bm_lip, lip_rings, closed_ring=True, cap_start=False, cap_end=False)
        objs.append(finalize_bm(bm_lip, f"{name}_CarbonLip", col, mats["carbon"], smooth=True, sharp_angle_deg=45.0, uv_scale=6.0))

        # 3. Deep dark radiator core + horizontal aluminum cooling louvres inside duct
        bm_core = bmesh.new()
        dy_back = -depth + 0.025
        ring_back = [_pt(math.copysign(abs(math.cos(2 * math.pi * i / n_pts)) ** 0.65, math.cos(2 * math.pi * i / n_pts)) * wh * 0.74,
                         dy_back,
                         math.copysign(abs(math.sin(2 * math.pi * i / n_pts)) ** 0.65, math.sin(2 * math.pi * i / n_pts)) * hh * 0.70)
                     for i in range(n_pts)]
        ring_back2 = [_pt(math.copysign(abs(math.cos(2 * math.pi * i / n_pts)) ** 0.65, math.cos(2 * math.pi * i / n_pts)) * wh * 0.74,
                          dy_back - 0.02,
                          math.copysign(abs(math.sin(2 * math.pi * i / n_pts)) ** 0.65, math.sin(2 * math.pi * i / n_pts)) * hh * 0.70)
                      for i in range(n_pts)]
        loft_rings(bm_core, [ring_back, ring_back2], closed_ring=True, cap_start=True, cap_end=True)
        # 3 horizontal radiator vane slats recessed inside duct
        for fz in (-0.36, 0.0, 0.36):
            p_l = _pt(-wh * 0.66, -0.055, hh * fz)
            p_r = _pt( wh * 0.66, -0.055, hh * fz)
            build_bishop_pipe(bm_core, [p_l, p_r], radii=0.0032, segments=8)
        objs.append(finalize_bm(bm_core, f"{name}_Core", col, mats["intake_dark"], smooth=False, sharp_angle_deg=35.0))

    return objs


def _build_exhaust_stub(col: bpy.types.Collection, mats: dict) -> list[bpy.types.Object]:
    """Hollow thin-walled brushed stainless exhaust pipe exiting lower left cowling through a stainless heat-shield collar."""
    objs = []
    ex = P["exhaust_x"]
    ey = P["exhaust_y"]
    zb = fuselage_z_bot_at(ey)

    # Recessed metallic heat-shield exit collar seated flush on lower cowling belly
    bm_col = bmesh.new()
    col_rings = [
        [(ex * 0.92 + 0.055 * math.cos(2 * math.pi * i / 20), ey + 0.02 + 0.085 * math.sin(2 * math.pi * i / 20), zb + 0.025) for i in range(20)],
        [(ex * 0.96 + 0.044 * math.cos(2 * math.pi * i / 20), ey + 0.00 + 0.072 * math.sin(2 * math.pi * i / 20), zb - 0.008) for i in range(20)],
    ]
    loft_rings(bm_col, col_rings, closed_ring=True, cap_start=True, cap_end=True)
    objs.append(finalize_bm(bm_col, "Exhaust_HeatShield_Bezel", col, mats["dark_metal"], smooth=True, sharp_angle_deg=42.0))

    # Smooth curved hollow stainless exhaust pipe with angled slash-cut exit
    bm_pipe = bmesh.new()
    path = [
        (ex * 0.78, ey + 0.14, zb + 0.12),
        (ex * 0.92, ey + 0.04, zb + 0.03),
        (ex * 1.00, ey - 0.06, zb - 0.032),
        (ex * 1.04, ey - 0.16, zb - 0.055),
        (ex * 1.06, ey - 0.25, zb - 0.064),
    ]
    build_bishop_pipe(bm_pipe, path, radii=[0.025, 0.025, 0.024, 0.024, 0.0235], segments=24, hollow_inner_ratio=0.85)
    objs.append(finalize_bm(bm_pipe, "Exhaust_Stub_Stainless", col, mats["stainless"], smooth=True, sharp_angle_deg=45.0, uv_scale=6.0))
    return objs


def _build_wing_root_fillets(col: bpy.types.Collection, mats: dict) -> list[bpy.types.Object]:
    """
    Zero-z-fighting Karman wing-root fillets:
    Every station sits proud of the wing skin (+4 mm min outward offset) and rolls smoothly
    back into a crisp 3 mm recessed tuck at x=0.76 — completely eliminating jagged coplanar tearing!
    """
    objs = []
    n_u = 36
    # (x_station, upper_lift_m, lower_drop_m, le_ext_m, te_ext_m)
    stations = [
        (0.42, 0.095, 0.030, 0.110, 0.140),
        (0.49, 0.072, 0.024, 0.085, 0.115),
        (0.56, 0.048, 0.018, 0.056, 0.082),
        (0.63, 0.026, 0.012, 0.028, 0.048),
        (0.69, 0.011, 0.007, 0.010, 0.022),
        (0.735, 0.004, 0.004, 0.003, 0.006),
        (0.745, -0.004, -0.004, -0.002, -0.002),  # Crisp clean tuck under wing skin -> ZERO z-fighting!
    ]
    for side, tag in ((-1.0, "L"), (1.0, "R")):
        bm = bmesh.new()
        rings = []
        for xs, ul, ld, le_e, te_e in stations:
            ring = []
            for i in range(n_u):
                ang = 2.0 * math.pi * i / n_u
                u = 0.5 * (1.0 - math.cos(ang))
                upper = ang <= math.pi
                px, py, pz = wing_surface_point(side * xs, u, upper=upper)
                env = math.sin(math.pi * u) ** 0.75
                if upper:
                    pz += ul * env + (0.003 if ul > 0 else -0.003)
                else:
                    pz -= ld * env + (0.003 if ld > 0 else -0.003)
                py += le_e * ((1.0 - u) ** 3) - te_e * (u ** 3)
                ring.append((px, py, pz))
            if side < 0.0:
                ring.reverse()
            rings.append(ring)
        loft_rings(bm, rings, closed_ring=True, cap_start=True, cap_end=True)
        objs.append(finalize_bm(bm, f"Wing_Root_Fillet_{tag}", col, mats["pearl_white"], smooth=True, sharp_angle_deg=46.0, uv_scale=1.5))
    return objs


def _build_empennage_and_controls(col: bpy.types.Collection, mats: dict) -> list[bpy.types.Object]:
    """High-res T-tail vertical fin + dorsal root strake, horizontal stab, hinged rudder & elevator."""
    objs = []

    # 1. Vertical Stabilizer Fixed Fin (high-res 32-pt symmetric airfoil)
    bm_fin = bmesh.new()
    z_vals = [P["vtail_root_z"] - 0.06, 0.045, 0.16, 0.30, 0.45, 0.60, 0.74, 0.865, P["vtail_tip_z"]]
    n_af = 32
    rings = []
    for z in z_vals:
        y_le, chord, tc = vtail_planform_at(z)
        u_max = (1.0 - P["rudder_chord_frac"] - 0.014) if (P["rudder_z_bot"] <= z <= P["rudder_z_top"]) else 1.0
        ring = []
        for i in range(n_af):
            ang = 2.0 * math.pi * i / n_af
            u = u_max * 0.5 * (1.0 - math.cos(ang))
            xu, _ = airfoil_z_offsets(u, tc, camber=0.0)
            sx = xu * chord * (1.0 if ang <= math.pi else -1.0)
            ring.append((sx, y_le - u * chord, z))
        rings.append(ring)
    loft_rings(bm_fin, rings, closed_ring=True, cap_start=True, cap_end=True)
    objs.append(finalize_bm(bm_fin, "Vertical_Stabilizer", col, mats["pearl_white"], smooth=True, sharp_angle_deg=44.0, uv_scale=1.5))

    # Aerodynamic Dorsal Fin Fillet strake blending tail boom smoothly into vertical fin leading edge
    bm_dors = bmesh.new()
    d_rings = [
        [(0.018 * math.cos(2 * math.pi * i / 16), -3.35 + 0.05 * math.sin(2 * math.pi * i / 16), canopy_z_top_at(-3.35) - 0.02) for i in range(16)],
        [(0.036 * math.cos(2 * math.pi * i / 16), -3.85 + 0.12 * math.sin(2 * math.pi * i / 16), canopy_z_top_at(-3.85) + 0.01) for i in range(16)],
        [(0.042 * math.cos(2 * math.pi * i / 16), -4.18 + 0.16 * math.sin(2 * math.pi * i / 16), 0.18) for i in range(16)],
    ]
    loft_rings(bm_dors, d_rings, closed_ring=True, cap_start=True, cap_end=True)
    objs.append(finalize_bm(bm_dors, "Vertical_Fin_DorsalFillet", col, mats["pearl_white"], smooth=True, sharp_angle_deg=45.0))

    # T-tail bullet fairing at fin/htail intersection (aerospace cobalt blue accent)
    bm_bul = bmesh.new()
    bul_y = [-4.44, -4.54, -4.72, -4.96, -5.18, -5.36]
    bul_r = [0.010, 0.044, 0.062, 0.058, 0.040, 0.014]
    bul_rings = [
        [(br * math.cos(2 * math.pi * i / 24), by, P["htail_z"] + 0.014 + br * 0.82 * math.sin(2 * math.pi * i / 24)) for i in range(24)]
        for by, br in zip(bul_y, bul_r)
    ]
    loft_rings(bm_bul, bul_rings, closed_ring=True, cap_start=True, cap_end=True)
    objs.append(finalize_bm(bm_bul, "TTail_Bullet_Fairing", col, mats["cobalt_blue"], smooth=True, sharp_angle_deg=45.0))

    # 2. Rudder (`rudder` under `pivot_rudder`, Three.js rotation.y)
    bm_rud = bmesh.new()
    z_rud = [P["rudder_z_bot"], 0.20, 0.38, 0.56, 0.72, P["rudder_z_top"]]
    u_h = 1.0 - P["rudder_chord_frac"]
    r_rings = []
    for z in z_rud:
        y_le, chord, tc = vtail_planform_at(z)
        y_hinge = y_le - u_h * chord
        c_rud = chord * P["rudder_chord_frac"]
        t_h, _ = airfoil_z_offsets(u_h, tc, camber=0.0)
        half_t = t_h * chord
        ring = []
        for i in range(22):
            ang = 2.0 * math.pi * i / 22
            if ang <= math.pi * 0.5 or ang >= math.pi * 1.5:
                sx = half_t * math.sin(ang)
                py = y_hinge + half_t * 0.88 * math.cos(ang)
            else:
                frac = (ang - math.pi * 0.5) / math.pi
                s_side = 1.0 - 2.0 * frac
                dist_te = 1.0 - abs(s_side)
                py = y_hinge - dist_te * c_rud
                sx = s_side * half_t * (0.10 + 0.90 * (1.0 - dist_te))
            ring.append((sx, py, z))
        r_rings.append(ring)
    loft_rings(bm_rud, r_rings, closed_ring=True, cap_start=True, cap_end=True)
    obj_rud = finalize_bm(bm_rud, "rudder", col, mats["pearl_white"], smooth=True, sharp_angle_deg=42.0, uv_scale=1.5)

    yle_b, cb, _ = vtail_planform_at(P["rudder_z_bot"])
    yle_t, ct, _ = vtail_planform_at(P["rudder_z_top"])
    p_bot = Vector((0.0, yle_b - u_h * cb, P["rudder_z_bot"]))
    p_top = Vector((0.0, yle_t - u_h * ct, P["rudder_z_top"]))
    z_hinge = (p_top - p_bot).normalized()
    x_hinge = Vector((1.0, 0.0, 0.0))
    y_hinge_dir = z_hinge.cross(x_hinge).normalized()
    piv_rud = rebase_object_to_frame(obj_rud, tuple(0.5 * (p_bot + p_top)), tuple(x_hinge), tuple(y_hinge_dir), tuple(z_hinge), col=col, pivot_name="pivot_rudder")
    objs.extend([piv_rud, obj_rud])

    # 3. Horizontal T-Tail Stabilizer (high-res 28-pt airfoil + rounded aerodynamic tips)
    bm_ht = bmesh.new()
    x_ht = [-P["htail_half_span"], -1.36, -1.05, -0.65, -0.25, 0.0, 0.25, 0.65, 1.05, 1.36, P["htail_half_span"]]
    u_eh = 1.0 - P["elevator_chord_frac"]
    ht_rings = []
    for x in x_ht:
        y_le, chord, tc = htail_planform_at(abs(x))
        u_max = (u_eh - 0.014) if abs(x) <= P["elevator_x_out"] else 1.0
        tip_taper = 0.35 if abs(x) >= P["htail_half_span"] - 0.005 else 1.0
        ring = []
        for i in range(28):
            ang = 2.0 * math.pi * i / 28
            u = u_max * 0.5 * (1.0 - math.cos(ang))
            zu, _ = airfoil_z_offsets(u, tc * tip_taper, camber=0.0)
            sz = zu * chord * (1.0 if ang <= math.pi else -1.0)
            ring.append((x, y_le - u * chord, P["htail_z"] + sz))
        ht_rings.append(ring)
    loft_rings(bm_ht, ht_rings, closed_ring=True, cap_start=True, cap_end=True)
    objs.append(finalize_bm(bm_ht, "Horizontal_Stabilizer_TTail", col, mats["pearl_white"], smooth=True, sharp_angle_deg=42.0, uv_scale=1.5))

    # 4. Elevator (`elevator` under `pivot_elevator`, Three.js rotation.x)
    bm_el = bmesh.new()
    x_el = [-P["elevator_x_out"], -1.10, -0.70, -0.30, 0.0, 0.30, 0.70, 1.10, P["elevator_x_out"]]
    y_el_hinge = P["htail_root_y_le"] - u_eh * P["htail_root_chord"]
    el_rings = []
    for x in x_el:
        y_le, chord, tc = htail_planform_at(abs(x))
        y_te = y_le - chord
        c_el = max(0.18, y_el_hinge - y_te)
        tu, _ = airfoil_z_offsets(u_eh, tc, camber=0.0)
        half_t = tu * chord
        ring = []
        for i in range(22):
            ang = 2.0 * math.pi * i / 22
            if ang <= math.pi * 0.5 or ang >= math.pi * 1.5:
                sz = half_t * math.sin(ang)
                py = y_el_hinge + half_t * 0.85 * math.cos(ang)
            else:
                frac = (ang - math.pi * 0.5) / math.pi
                s_side = 1.0 - 2.0 * frac
                dist_te = 1.0 - abs(s_side)
                py = y_el_hinge - dist_te * c_el
                sz = s_side * half_t * (0.08 + 0.92 * (1.0 - dist_te))
            ring.append((x, py, P["htail_z"] + sz))
        el_rings.append(ring)
    loft_rings(bm_el, el_rings, closed_ring=True, cap_start=True, cap_end=True)
    obj_el = finalize_bm(bm_el, "elevator", col, mats["pearl_white"], smooth=True, sharp_angle_deg=42.0, uv_scale=1.5)
    piv_el = rebase_object_to_frame(obj_el, (0.0, y_el_hinge, P["htail_z"]), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), col=col, pivot_name="pivot_elevator")
    objs.extend([piv_el, obj_el])

    return objs


def _build_antennas_and_tail_skid(col: bpy.types.Collection, mats: dict) -> list[bpy.types.Object]:
    """VHF spine blade antenna w/ base teardrop pad, belly transponder blade, tail skid + tie-down ring, cowl latches."""
    objs = []

    # 1. VHF Spine Blade Antenna with flush teardrop mounting base
    bm_vhf = bmesh.new()
    y0 = P["vhf_antenna_y"]
    z0 = canopy_z_top_at(y0) - 0.008
    vhf_rings = [
        [(0.018 * math.sin(2 * math.pi * i / 16), y0 + 0.055 * math.cos(2 * math.pi * i / 16), z0) for i in range(16)],
        [(0.015 * math.sin(2 * math.pi * i / 16), y0 + 0.048 * math.cos(2 * math.pi * i / 16), z0 + 0.014) for i in range(16)],
        [(0.006 * math.sin(2 * math.pi * i / 16), y0 - 0.015 + 0.036 * math.cos(2 * math.pi * i / 16), z0 + 0.032) for i in range(16)],
        [(0.004 * math.sin(2 * math.pi * i / 16), y0 - 0.135 + 0.018 * math.cos(2 * math.pi * i / 16), z0 + 0.275) for i in range(16)],
    ]
    loft_rings(bm_vhf, vhf_rings, closed_ring=True, cap_start=True, cap_end=True)
    objs.append(finalize_bm(bm_vhf, "Antenna_VHF_Spine", col, mats["pearl_white"], smooth=True, sharp_angle_deg=45.0))

    # 2. Belly Transponder Blade Antenna
    bm_xp = bmesh.new()
    yx = P["xpdr_antenna_y"]
    zx = fuselage_z_bot_at(yx) + 0.006
    xp_rings = [
        [(0.012 * math.sin(2 * math.pi * i / 14), yx + 0.034 * math.cos(2 * math.pi * i / 14), zx) for i in range(14)],
        [(0.005 * math.sin(2 * math.pi * i / 14), yx - 0.008 + 0.025 * math.cos(2 * math.pi * i / 14), zx - 0.014) for i in range(14)],
        [(0.003 * math.sin(2 * math.pi * i / 14), yx - 0.038 + 0.013 * math.cos(2 * math.pi * i / 14), zx - 0.095) for i in range(14)],
    ]
    loft_rings(bm_xp, xp_rings, closed_ring=True, cap_start=True, cap_end=True)
    objs.append(finalize_bm(bm_xp, "Antenna_Transponder_Belly", col, mats["dark_metal"], smooth=True, sharp_angle_deg=45.0))

    # 3. Aft Fuselage Tail Skid & Stainless Tie-Down Ring
    bm_skid = bmesh.new()
    ys = P["tail_skid_y"]
    zs = fuselage_z_bot_at(ys) + 0.010
    skid_path = [
        (0.0, ys + 0.18, fuselage_z_bot_at(ys + 0.18) + 0.012),
        (0.0, ys + 0.06, zs - 0.046),
        (0.0, ys - 0.08, zs - 0.054),
        (0.0, ys - 0.20, fuselage_z_bot_at(ys - 0.20) + 0.012),
    ]
    build_bishop_pipe(bm_skid, skid_path, radii=[0.013, 0.017, 0.017, 0.012], segments=16)
    objs.append(finalize_bm(bm_skid, "Tail_Skid_Bumper", col, mats["rubber_seal"], smooth=True, sharp_angle_deg=45.0))

    bm_tie = bmesh.new()
    yt = ys - 0.26
    zt = fuselage_z_bot_at(yt) - 0.022
    ring_path = [(0.0, yt + 0.024 * math.cos(2 * math.pi * i / 20), zt + 0.024 * math.sin(2 * math.pi * i / 20)) for i in range(21)]
    build_bishop_pipe(bm_tie, ring_path, radii=0.0055, segments=12, cap_start=False, cap_end=False)
    objs.append(finalize_bm(bm_tie, "Tail_TieDown_Ring", col, mats["stainless"], smooth=True, sharp_angle_deg=45.0))

    # 4. Flush Stainless Cowling Camloc Fasteners along side cowl split seam
    bm_cam = bmesh.new()
    for side in (-1.0, 1.0):
        for yc in (1.96, 1.74, 1.50, 1.26, 1.08):
            ang = 0.02 if side > 0 else math.pi - 0.02
            px, py, pz = fuselage_surface_point(yc, ang, use_canopy_oml=True)
            build_bishop_pipe(bm_cam, [(px - side * 0.004, py, pz), (px + side * 0.0025, py, pz)], radii=0.006, segments=12)
    objs.append(finalize_bm(bm_cam, "Cowl_Fastener_Latches", col, mats["stainless"], smooth=True, sharp_angle_deg=42.0))

    return objs


def build_fuselage_empennage(mats: dict) -> list[bpy.types.Object]:
    col = ensure_collection("01_Fuselage_Empennage")
    objs = [_build_fuselage_shell(col, mats)]
    objs.extend(_build_asymmetric_nose_intakes(col, mats))
    objs.extend(_build_exhaust_stub(col, mats))
    objs.extend(_build_wing_root_fillets(col, mats))
    objs.extend(_build_empennage_and_controls(col, mats))
    objs.extend(_build_antennas_and_tail_skid(col, mats))
    return objs
