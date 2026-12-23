"""
mod01_fuselage_empennage.py - Sculpted composite teardrop monocoque fuselage,
recessed asymmetric twin cooling intakes, hollow stainless exhaust stub,
panel/hatch detailing, Karman wing-root fillets, T-tail empennage,
hinged rudder & elevator, tail skid/tie-down ring, VHF & transponder blade antennas.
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
    wing_planform_at,
    wing_surface_point,
)


def _fuselage_ring_with_cockpit(y: float, n_seg: int = 44) -> list[tuple[float, float, float]]:
    """
    Build closed fuselage ring. Inside cockpit bay (y_canopy_rear < y < y_canopy_front),
    upper arch dips cleanly to the cockpit sill rail so the open cockpit tub is recessed.
    """
    hw = fuselage_half_width_at(y)
    zt_hull = fuselage_z_top_at(y)
    zb = fuselage_z_bot_at(y)
    in_canopy = P["y_canopy_rear"] + 0.03 < y < P["y_canopy_front"] - 0.02

    ring = []
    for i in range(n_seg):
        theta = 2.0 * math.pi * i / n_seg
        if not in_canopy:
            ring.append(fuselage_surface_point(y, theta, use_canopy_oml=True))
        else:
            # Map upper semicircle smoothly into cockpit sill depression
            ct = math.cos(theta)
            st = math.sin(theta)
            if st <= 0.15:
                zc = 0.5 * (canopy_z_top_at(y) + zb)
                hz = 0.5 * (canopy_z_top_at(y) - zb)
                exp = 0.86 if st < 0.0 else 0.94
                x = math.copysign(abs(ct) ** exp, ct) * hw
                z = zc + math.copysign(abs(st) ** exp, st) * hz
                ring.append((x, y, z))
            else:
                # Fold inward across cockpit coaming sill (thickness 0.055 m) and down to floorpan
                s_frac = (st - 0.15) / 0.85  # 0 at sill outer, 1 at centerline
                x_sill = ct * hw
                if s_frac < 0.25:
                    # Coaming lip inward
                    k = s_frac / 0.25
                    x = x_sill * (1.0 - 0.10 * k)
                    z = zt_hull + 0.015 * math.sin(math.pi * k)
                else:
                    # Inner cabin wall down toward floorpan
                    k = (s_frac - 0.25) / 0.75
                    x = x_sill * (0.90 - 0.15 * k)
                    z = zt_hull * (1.0 - k) + (P["z_floor"] - 0.015) * k
                ring.append((x, y, z))
    return ring


def _build_fuselage_shell(col: bpy.types.Collection, mats: dict) -> bpy.types.Object:
    bm = bmesh.new()
    # Dense axial stations around nose cowl, canopy sill transitions, and tail boom
    y_stations = [
        2.185, 2.150, 2.090, 2.010, 1.910, 1.790, 1.650, 1.490, 1.320, 1.150, 1.050,
        0.960, 0.940, 0.890, 0.760, 0.600, 0.420, 0.220, 0.000, -0.220, -0.450,
        -0.680, -0.900, -1.100, -1.210, -1.250, -1.320, -1.520, -1.780, -2.100,
        -2.480, -2.900, -3.350, -3.800, -4.220, -4.600, -4.920, -5.180,
    ]
    n_seg = 44
    rings = [_fuselage_ring_with_cockpit(y, n_seg=n_seg) for y in y_stations]
    y_min, y_max = y_stations[-1], y_stations[0]
    uv_u = [(y_max - y) / (y_max - y_min) for y in y_stations]
    loft_rings(bm, rings, closed_ring=True, cap_start=True, cap_end=True, uv_u_vals=uv_u)
    return finalize_bm(bm, "Fuselage_Monocoque", col, mats["fuselage_livery"], smooth=True, sharp_angle_deg=44.0, uv_scale=None)


def _build_asymmetric_nose_intakes(col: bpy.types.Collection, mats: dict) -> list[bpy.types.Object]:
    """
    Sculpted twin asymmetric DA40 NG cooling air intakes:
    - Starboard (+X): wider radiator/intercooler intake scoop
    - Port (-X): narrower turbo/oil cooler intake + lower chin NACA cooling scoop
    Each has a carbon-trimmed recessed bezel lip and a deep dark interior duct capped inside (zero flat stickers).
    """
    objs = []
    intake_specs = [
        # (name, x_center, y_front, z_center, w_half, h_half, depth)
        ("Cowl_Intake_Starboard",  0.195, 2.045,  0.045, 0.115, 0.052, 0.260),
        ("Cowl_Intake_Port",      -0.185, 2.055,  0.068, 0.082, 0.042, 0.240),
        ("Cowl_Intake_Chin",       0.000, 1.970, -0.115, 0.125, 0.042, 0.220),
    ]
    for name, xc, yf, zc, wh, hh, depth in intake_specs:
        # 1. Outer carbon sculpted lip & recessed duct walls
        bm_lip = bmesh.new()
        n_pts = 24
        stations = [
            (0.000, 1.18, 1.18),   # Rear blend into cowl skin
            (0.035, 1.06, 1.06),   # Outer aerodynamic lip peak
            (0.055, 0.96, 0.95),   # Rounded front intake edge
            (0.030, 0.86, 0.82),   # Inner lip turn-in
            (-depth, 0.72, 0.68),  # Deep recessed duct interior
        ]
        rings = []
        for dy, sx, sz in stations:
            y = yf + dy
            ring = []
            for i in range(n_pts):
                ang = 2.0 * math.pi * i / n_pts
                ca, sa = math.cos(ang), math.sin(ang)
                # Squircle intake opening
                px = xc + math.copysign(abs(ca) ** 0.70, ca) * wh * sx
                pz = zc + math.copysign(abs(sa) ** 0.70, sa) * hh * sz
                ring.append((px, y, pz))
            rings.append(ring)
        loft_rings(bm_lip, rings, closed_ring=True, cap_start=False, cap_end=False)
        obj_lip = finalize_bm(bm_lip, f"{name}_Lip", col, mats["carbon"], smooth=True, sharp_angle_deg=45.0, uv_scale=4.0)
        objs.append(obj_lip)

        # 2. Deep dark recessed radiator cap with horizontal fin louvres
        bm_core = bmesh.new()
        y_back = yf - depth + 0.015
        ring_back = []
        for i in range(n_pts):
            ang = 2.0 * math.pi * i / n_pts
            ca, sa = math.cos(ang), math.sin(ang)
            px = xc + math.copysign(abs(ca) ** 0.70, ca) * wh * 0.74
            pz = zc + math.copysign(abs(sa) ** 0.70, sa) * hh * 0.70
            ring_back.append((px, y_back, pz))
        loft_rings(bm_core, [ring_back, [(p[0], p[1] - 0.02, p[2]) for p in ring_back]], closed_ring=True, cap_start=True, cap_end=True)
        objs.append(finalize_bm(bm_core, f"{name}_Core", col, mats["intake_dark"], smooth=False, sharp_angle_deg=None))
    return objs


def _build_exhaust_stub(col: bpy.types.Collection, mats: dict) -> bpy.types.Object:
    """Hollow thin-walled brushed stainless exhaust pipe exiting lower left cowling."""
    bm = bmesh.new()
    ex = P["exhaust_x"]
    ey = P["exhaust_y"]
    zb = fuselage_z_bot_at(ey)
    path = [
        (ex * 0.72, ey + 0.14, zb + 0.14),
        (ex * 0.90, ey + 0.04, zb + 0.04),
        (ex * 1.02, ey - 0.08, zb - 0.035),
        (ex * 1.06, ey - 0.24, zb - 0.068),
    ]
    build_bishop_pipe(bm, path, radii=[0.026, 0.026, 0.025, 0.024], segments=20, hollow_inner_ratio=0.84)
    return finalize_bm(bm, "Exhaust_Stub_Stainless", col, mats["stainless"], smooth=True, sharp_angle_deg=45.0, uv_scale=6.0)


def _build_wing_root_fillets(col: bpy.types.Collection, mats: dict) -> list[bpy.types.Object]:
    """Crisp Karman-style aerodynamic wing-to-fuselage root fillets on both sides."""
    objs = []
    for side, tag in ((-1.0, "L"), (1.0, "R")):
        bm = bmesh.new()
        y_le, chord, z_c, t_c, _ = wing_planform_at(0.58)
        n_u = 20
        # Loft from fuselage-embedded root outward onto wing skin at x=0.72
        x_stations = [0.46, 0.54, 0.61, 0.68, 0.74]
        flare_scales = [1.85, 1.55, 1.25, 1.07, 1.00]
        rings = []
        for xs, fl in zip(x_stations, flare_scales):
            ring = []
            # Airfoil loop from TE -> upper -> LE -> lower -> TE
            for i in range(n_u):
                ang = 2.0 * math.pi * i / n_u
                u = 0.5 * (1.0 + math.cos(ang))
                upper = ang <= math.pi
                px, py, pz = wing_surface_point(side * xs, u, upper=upper)
                # Blend upward into fuselage wall cleanly
                if upper:
                    dz_add = (fl - 1.0) * 0.085 * math.sin(math.pi * u)
                    pz += dz_add
                else:
                    pz -= (fl - 1.0) * 0.028 * math.sin(math.pi * u)
                # Slightly extend LE/TE fairing into fuselage
                if u < 0.08:
                    py += (fl - 1.0) * 0.065
                elif u > 0.92:
                    py -= (fl - 1.0) * 0.095
                ring.append((px, py, pz))
            rings.append(ring)
        loft_rings(bm, rings, closed_ring=True, cap_start=True, cap_end=True)
        objs.append(finalize_bm(bm, f"Wing_Root_Fillet_{tag}", col, mats["pearl_white"], smooth=True, sharp_angle_deg=42.0, uv_scale=1.5))
    return objs


def _build_empennage_and_controls(col: bpy.types.Collection, mats: dict) -> list[bpy.types.Object]:
    """T-tail vertical fin, horizontal stabilizer, hinged rudder (with pivot_rudder), and hinged elevator (with pivot_elevator)."""
    objs = []

    # 1. Vertical Stabilizer Fixed Fin (forward of rudder hinge line)
    bm_fin = bmesh.new()
    z_vals = [P["vtail_root_z"] - 0.05, 0.04, 0.22, 0.45, 0.68, 0.87, P["vtail_tip_z"]]
    n_af = 22
    rings = []
    for z in z_vals:
        y_le, chord, tc = vtail_planform_at(z)
        u_max = (1.0 - P["rudder_chord_frac"] - 0.015) if (P["rudder_z_bot"] <= z <= P["rudder_z_top"]) else 1.0
        ring = []
        for i in range(n_af):
            ang = 2.0 * math.pi * i / n_af
            u = u_max * 0.5 * (1.0 - math.cos(ang))
            xu, _ = airfoil_z_offsets(u, tc, camber=0.0)
            sx = xu * chord * (1.0 if ang <= math.pi else -1.0)
            ring.append((sx, y_le - u * chord, z))
        rings.append(ring)
    loft_rings(bm_fin, rings, closed_ring=True, cap_start=True, cap_end=True)
    objs.append(finalize_bm(bm_fin, "Vertical_Stabilizer", col, mats["pearl_white"], smooth=True, sharp_angle_deg=42.0, uv_scale=1.5))

    # T-tail bullet fairing at fin/htail intersection
    bm_bul = bmesh.new()
    bul_y = [-4.45, -4.58, -4.82, -5.12, -5.36]
    bul_r = [0.012, 0.048, 0.062, 0.052, 0.018]
    bul_rings = []
    for by, br in zip(bul_y, bul_r):
        bul_rings.append([(br * math.cos(2 * math.pi * i / 18), by, P["htail_z"] + 0.015 + br * 0.85 * math.sin(2 * math.pi * i / 18)) for i in range(18)])
    loft_rings(bm_bul, bul_rings, closed_ring=True, cap_start=True, cap_end=True)
    objs.append(finalize_bm(bm_bul, "TTail_Bullet_Fairing", col, mats["cobalt_blue"], smooth=True, sharp_angle_deg=45.0))

    # 2. Rudder (Movable Object: `rudder` under `pivot_rudder`, rotates cleanly around local Z in Blender -> Y in Three.js)
    bm_rud = bmesh.new()
    z_rud = [P["rudder_z_bot"], 0.24, 0.48, 0.70, P["rudder_z_top"]]
    u_h = 1.0 - P["rudder_chord_frac"]
    r_rings = []
    for z in z_rud:
        y_le, chord, tc = vtail_planform_at(z)
        y_hinge = y_le - u_h * chord
        c_rud = chord * P["rudder_chord_frac"]
        t_h, _ = airfoil_z_offsets(u_h, tc, camber=0.0)
        half_t = t_h * chord
        ring = []
        for i in range(16):
            ang = 2.0 * math.pi * i / 16
            if ang <= math.pi * 0.5 or ang >= math.pi * 1.5:
                # Rounded aerodynamic leading nose of rudder around hinge
                sx = half_t * math.sin(ang)
                py = y_hinge + half_t * 0.9 * math.cos(ang)
            else:
                # Tapered trailing wedge
                frac = (ang - math.pi * 0.5) / math.pi  # 0 (right) -> 0.5 (TE) -> 1 (left)
                s_side = 1.0 - 2.0 * frac  # +1 -> 0 -> -1
                dist_te = 1.0 - abs(s_side)
                py = y_hinge - dist_te * c_rud
                sx = s_side * half_t * (0.12 + 0.88 * (1.0 - dist_te))
            ring.append((sx, py, z))
        r_rings.append(ring)
    loft_rings(bm_rud, r_rings, closed_ring=True, cap_start=True, cap_end=True)
    obj_rud = finalize_bm(bm_rud, "rudder", col, mats["pearl_white"], smooth=True, sharp_angle_deg=42.0, uv_scale=1.5)

    # Compute exact swept rudder hinge axis (bottom -> top)
    yle_b, cb, _ = vtail_planform_at(P["rudder_z_bot"])
    yle_t, ct, _ = vtail_planform_at(P["rudder_z_top"])
    p_bot = Vector((0.0, yle_b - u_h * cb, P["rudder_z_bot"]))
    p_top = Vector((0.0, yle_t - u_h * ct, P["rudder_z_top"]))
    z_hinge = (p_top - p_bot).normalized()
    x_hinge = Vector((1.0, 0.0, 0.0))
    y_hinge_dir = z_hinge.cross(x_hinge).normalized()
    piv_rud = rebase_object_to_frame(obj_rud, tuple(0.5 * (p_bot + p_top)), tuple(x_hinge), tuple(y_hinge_dir), tuple(z_hinge), col=col, pivot_name="pivot_rudder")
    objs.extend([piv_rud, obj_rud])

    # 3. Horizontal T-Tail Stabilizer (fixed forward section)
    bm_ht = bmesh.new()
    x_ht = [-P["htail_half_span"], -1.10, -0.65, -0.10, 0.10, 0.65, 1.10, P["htail_half_span"]]
    u_eh = 1.0 - P["elevator_chord_frac"]
    ht_rings = []
    for x in x_ht:
        y_le, chord, tc = htail_planform_at(abs(x))
        u_max = (u_eh - 0.015) if abs(x) <= P["elevator_x_out"] else 1.0
        ring = []
        for i in range(20):
            ang = 2.0 * math.pi * i / 20
            u = u_max * 0.5 * (1.0 - math.cos(ang))
            zu, _ = airfoil_z_offsets(u, tc, camber=0.0)
            sz = zu * chord * (1.0 if ang <= math.pi else -1.0)
            ring.append((x, y_le - u * chord, P["htail_z"] + sz))
        ht_rings.append(ring)
    loft_rings(bm_ht, ht_rings, closed_ring=True, cap_start=True, cap_end=True)
    objs.append(finalize_bm(bm_ht, "Horizontal_Stabilizer_TTail", col, mats["pearl_white"], smooth=True, sharp_angle_deg=42.0, uv_scale=1.5))

    # 4. Elevator (Movable Object: `elevator` under `pivot_elevator`, rotates around local X)
    bm_el = bmesh.new()
    x_el = [-P["elevator_x_out"], -0.95, -0.45, 0.0, 0.45, 0.95, P["elevator_x_out"]]
    # Straight pitch hinge line at root hinge Y so elevator rotates purely around X without binding
    y_el_hinge = P["htail_root_y_le"] - u_eh * P["htail_root_chord"]
    el_rings = []
    for x in x_el:
        y_le, chord, tc = htail_planform_at(abs(x))
        y_te = y_le - chord
        c_el = max(0.18, y_el_hinge - y_te)
        tu, _ = airfoil_z_offsets(u_eh, tc, camber=0.0)
        half_t = tu * chord
        ring = []
        for i in range(16):
            ang = 2.0 * math.pi * i / 16
            if ang <= math.pi * 0.5 or ang >= math.pi * 1.5:
                sz = half_t * math.sin(ang)
                py = y_el_hinge + half_t * 0.85 * math.cos(ang)
            else:
                frac = (ang - math.pi * 0.5) / math.pi
                s_side = 1.0 - 2.0 * frac
                dist_te = 1.0 - abs(s_side)
                py = y_el_hinge - dist_te * c_el
                sz = s_side * half_t * (0.10 + 0.90 * (1.0 - dist_te))
            ring.append((x, py, P["htail_z"] + sz))
        el_rings.append(ring)
    loft_rings(bm_el, el_rings, closed_ring=True, cap_start=True, cap_end=True)
    obj_el = finalize_bm(bm_el, "elevator", col, mats["pearl_white"], smooth=True, sharp_angle_deg=42.0, uv_scale=1.5)
    piv_el = rebase_object_to_frame(obj_el, (0.0, y_el_hinge, P["htail_z"]), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), col=col, pivot_name="pivot_elevator")
    objs.extend([piv_el, obj_el])

    return objs


def _build_antennas_and_tail_skid(col: bpy.types.Collection, mats: dict) -> list[bpy.types.Object]:
    """VHF spine blade antenna, belly transponder blade, tail skid + stainless tie-down ring, and cowl latches."""
    objs = []

    # 1. VHF Spine Blade Antenna (swept airfoil blade seated directly on fuselage dorsal OML)
    bm_vhf = bmesh.new()
    y0 = P["vhf_antenna_y"]
    z0 = canopy_z_top_at(y0) - 0.008  # 8 mm embed for zero floating gap
    vhf_rings = []
    for k, (dz, dy, c, t) in enumerate([(0.0, 0.0, 0.095, 0.012), (0.04, -0.02, 0.072, 0.010), (0.28, -0.14, 0.036, 0.006)]):
        ring = []
        for i in range(12):
            ang = 2.0 * math.pi * i / 12
            px = 0.5 * t * math.sin(ang)
            py = y0 + dy + 0.5 * c * math.cos(ang)
            ring.append((px, py, z0 + dz))
        vhf_rings.append(ring)
    loft_rings(bm_vhf, vhf_rings, closed_ring=True, cap_start=True, cap_end=True)
    objs.append(finalize_bm(bm_vhf, "Antenna_VHF_Spine", col, mats["pearl_white"], smooth=True, sharp_angle_deg=45.0))

    # 2. Belly Transponder Blade Antenna
    bm_xp = bmesh.new()
    yx = P["xpdr_antenna_y"]
    zx = fuselage_z_bot_at(yx) + 0.006
    xp_rings = []
    for dz, dy, c, t in [(0.0, 0.0, 0.055, 0.009), (-0.095, -0.035, 0.026, 0.005)]:
        ring = [(0.5 * t * math.sin(2 * math.pi * i / 10), yx + dy + 0.5 * c * math.cos(2 * math.pi * i / 10), zx + dz) for i in range(10)]
        xp_rings.append(ring)
    loft_rings(bm_xp, xp_rings, closed_ring=True, cap_start=True, cap_end=True)
    objs.append(finalize_bm(bm_xp, "Antenna_Transponder_Belly", col, mats["dark_metal"], smooth=True, sharp_angle_deg=45.0))

    # 3. Aft Fuselage Tail Skid & Stainless Tie-Down Ring
    bm_skid = bmesh.new()
    ys = P["tail_skid_y"]
    zs = fuselage_z_bot_at(ys) + 0.010
    skid_path = [
        (0.0, ys + 0.16, fuselage_z_bot_at(ys + 0.16) + 0.01),
        (0.0, ys + 0.05, zs - 0.048),
        (0.0, ys - 0.08, zs - 0.055),
        (0.0, ys - 0.19, fuselage_z_bot_at(ys - 0.19) + 0.01),
    ]
    build_bishop_pipe(bm_skid, skid_path, radii=[0.014, 0.018, 0.018, 0.013], segments=12)
    objs.append(finalize_bm(bm_skid, "Tail_Skid_Bumper", col, mats["rubber_seal"], smooth=True, sharp_angle_deg=45.0))

    # Stainless tie-down eye ring directly aft of tail skid
    bm_tie = bmesh.new()
    yt = ys - 0.25
    zt = fuselage_z_bot_at(yt) - 0.022
    ring_path = [(0.0, yt + 0.024 * math.cos(2 * math.pi * i / 16), zt + 0.024 * math.sin(2 * math.pi * i / 16)) for i in range(17)]
    build_bishop_pipe(bm_tie, ring_path, radii=0.0055, segments=10, cap_start=False, cap_end=False)
    objs.append(finalize_bm(bm_tie, "Tail_TieDown_Ring", col, mats["stainless"], smooth=True, sharp_angle_deg=45.0))

    # 4. 3D Cowling Camloc Fasteners along cowling split line
    bm_cam = bmesh.new()
    for side in (-1.0, 1.0):
        for yc in (1.92, 1.66, 1.38, 1.12):
            ang = 0.08 if side > 0 else math.pi - 0.08
            px, py, pz = fuselage_surface_point(yc, ang, use_canopy_oml=True)
            p0 = (px - side * 0.004, py, pz)
            p1 = (px + side * 0.003, py, pz)
            build_bishop_pipe(bm_cam, [p0, p1], radii=0.0065, segments=10)
    objs.append(finalize_bm(bm_cam, "Cowl_Fastener_Latches", col, mats["stainless"], smooth=True, sharp_angle_deg=45.0))

    return objs


def build_fuselage_empennage(mats: dict) -> list[bpy.types.Object]:
    col = ensure_collection("01_Fuselage_Empennage")
    objs = [_build_fuselage_shell(col, mats)]
    objs.extend(_build_asymmetric_nose_intakes(col, mats))
    objs.append(_build_exhaust_stub(col, mats))
    objs.extend(_build_wing_root_fillets(col, mats))
    objs.extend(_build_empennage_and_controls(col, mats))
    objs.extend(_build_antennas_and_tail_skid(col, mats))
    return objs
