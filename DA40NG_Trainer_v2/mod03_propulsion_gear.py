"""
mod03_propulsion_gear.py (v2 Photoreal) - 3-blade swept scimitar composite propeller with root cuffs
& safety tip stripes (propeller_hub + propeller_blades), 48-seg ogive spinner w/ 10 flange bolts,
organically curved beveled composite main gear spring legs w/ smooth belly & ankle fairings,
raked trailing-link nose gear w/ oleo damper & fork, mathematically cleared wheel pants (zero tire
puncture), and true-round 48-seg rolling wheels (wheel_nose, wheel_main_L, wheel_main_R).
"""
from __future__ import annotations

import math

import bpy
import bmesh
from mathutils import Matrix, Vector

from blender_core import (
    add_beveled_box,
    build_bishop_pipe,
    ensure_collection,
    finalize_bm,
    loft_rings,
    rebase_object_to_frame,
    resample_catmull_rom,
)
from params import (
    PARAMS as P,
    airfoil_z_offsets,
    fuselage_z_bot_at,
    main_wheel_center,
    nose_wheel_center,
    wheel_pant_dimensions,
)


def _build_propeller_assembly(col: bpy.types.Collection, mats: dict) -> list[bpy.types.Object]:
    objs = []
    y0 = P["y_prop_plane"]
    z0 = P["z_thrust"]
    r_base = P["spinner_base_radius"]
    s_len = P["spinner_length"]

    # 1. propeller_hub (high-res 48-seg sleek parabolic-ogive spinner cone)
    bm_hub = bmesh.new()
    n_ax = 20
    n_seg = 48
    rings = []
    for k in range(n_ax + 1):
        if k == 0:
            y = y0 - 0.032
            r = r_base * 0.985
        else:
            u = (k - 1) / (n_ax - 1)
            y = y0 - 0.025 + (s_len + 0.025) * u
            # Sleek DA40 parabolic spinner with subtly rounded aerodynamic apex
            r = max(0.005, r_base * math.pow(max(0.0, 1.0 - u), 0.62))
        rings.append([(r * math.cos(2 * math.pi * i / n_seg), y, z0 + r * math.sin(2 * math.pi * i / n_seg)) for i in range(n_seg)])
    loft_rings(bm_hub, rings, closed_ring=True, cap_start=True, cap_end=True)
    obj_hub = finalize_bm(bm_hub, "propeller_hub", col, mats["pearl_white"], smooth=True, sharp_angle_deg=48.0, uv_scale=2.0)
    rebase_object_to_frame(obj_hub, (0.0, y0, z0))

    # Carbon backplate flange collar (flush radius transition, zero harsh step)
    bm_col = bmesh.new()
    col_rings = [
        [(r_base * 0.992 * math.cos(2 * math.pi * i / n_seg), y0 - 0.034, z0 + r_base * 0.992 * math.sin(2 * math.pi * i / n_seg)) for i in range(n_seg)],
        [(r_base * 1.002 * math.cos(2 * math.pi * i / n_seg), y0 - 0.010, z0 + r_base * 1.002 * math.sin(2 * math.pi * i / n_seg)) for i in range(n_seg)],
        [(r_base * 0.995 * math.cos(2 * math.pi * i / n_seg), y0 + 0.012, z0 + r_base * 0.995 * math.sin(2 * math.pi * i / n_seg)) for i in range(n_seg)],
    ]
    loft_rings(bm_col, col_rings, closed_ring=True, cap_start=True, cap_end=False)
    obj_collar = finalize_bm(bm_col, "Spinner_Carbon_Base", col, mats["carbon"], smooth=True, sharp_angle_deg=45.0, uv_scale=6.0)
    rebase_object_to_frame(obj_collar, (0.0, y0, z0))
    obj_collar.parent = obj_hub
    obj_collar.location = (0.0, 0.0, 0.0)

    # 10 flush stainless counter-sunk spinner fasteners
    bm_bolts = bmesh.new()
    n_bolts = P["spinner_bolt_count"]
    for b in range(n_bolts):
        ang = 2.0 * math.pi * b / n_bolts
        r_b = r_base * 0.968
        ca, sa = math.cos(ang), math.sin(ang)
        build_bishop_pipe(bm_bolts, [(r_b * ca, y0 + 0.030, z0 + r_b * sa), ((r_b + 0.005) * ca, y0 + 0.030, z0 + (r_b + 0.005) * sa)], radii=0.0045, segments=12)
    obj_bolts = finalize_bm(bm_bolts, "Spinner_Bolt_Ring", col, mats["stainless"], smooth=True, sharp_angle_deg=40.0)
    rebase_object_to_frame(obj_bolts, (0.0, y0, z0))
    obj_bolts.parent = obj_hub
    obj_bolts.location = (0.0, 0.0, 0.0)

    # 2. propeller_blades (3 swept scimitar composite blades w/ smooth cylindrical root ferrules + safety tip stripes)
    bm_blades = bmesh.new()
    bm_cuffs = bmesh.new()
    bm_tips = bmesh.new()
    prop_r = 0.5 * P["prop_diameter"]
    n_b = P["prop_blade_count"]
    n_span = 22
    n_af = 28

    for bi in range(n_b):
        az = math.radians(60.0) + 2.0 * math.pi * bi / n_b
        rot_y = Matrix.Rotation(az, 4, "Y")

        # Cylindrical anodized blade root ferrule seated cleanly into spinner wall
        cuff_rings = []
        for r_c, rad_c in ((0.115, 0.034), (0.155, 0.036), (0.185, 0.030)):
            ring = []
            for i in range(20):
                a = 2.0 * math.pi * i / 20
                wpt = rot_y @ Vector((rad_c * math.cos(a), rad_c * math.sin(a), r_c))
                ring.append((wpt.x, y0 + wpt.y, z0 + wpt.z))
            cuff_rings.append(ring)
        loft_rings(bm_cuffs, cuff_rings, closed_ring=True, cap_start=True, cap_end=True)

        # Swept scimitar twisted blade loft
        rings = []
        for s in range(n_span):
            t = s / (n_span - 1)
            r = 0.140 + t * (prop_r - 0.140)
            chord = (
                P["prop_root_chord"] * (1.0 - t) ** 2
                + P["prop_max_chord"] * 2.0 * t * (1.0 - t) * 1.48
                + P["prop_tip_chord"] * (t ** 2)
            )
            tc = 0.28 * math.pow(1.0 - t, 1.3) + 0.055
            pitch_rad = math.radians(46.0 - 30.0 * t)
            sweep_x = 0.034 * math.sin(math.pi * t) - 0.058 * (t ** 2.5)

            ring = []
            for i in range(n_af):
                ang = 2.0 * math.pi * i / n_af
                u = 0.5 * (1.0 - math.cos(ang))
                zu, zl = airfoil_z_offsets(u, tc, camber=0.030)
                c_pos = (0.35 - u) * chord
                t_pos = (zu if ang <= math.pi else zl) * chord
                lx = sweep_x + c_pos * math.cos(pitch_rad) - t_pos * math.sin(pitch_rad)
                ly = c_pos * math.sin(pitch_rad) + t_pos * math.cos(pitch_rad)
                world_pt = rot_y @ Vector((lx, ly, r))
                ring.append((world_pt.x, y0 + world_pt.y, z0 + world_pt.z))
            rings.append(ring)
        loft_rings(bm_blades, rings, closed_ring=True, cap_start=True, cap_end=True)

        # Proud high-visibility white/red safety warning stripe band near blade tip (t in [0.89, 0.96])
        tip_rings = []
        for s in (n_span - 3, n_span - 2):
            # Offset outward by 1.2 mm from blade skin so zero z-fighting
            c_mid = sum((Vector(p) for p in rings[s]), Vector((0, 0, 0))) / n_af
            tip_rings.append([tuple(Vector(p) + (Vector(p) - c_mid).normalized() * 0.0014) for p in rings[s]])
        loft_rings(bm_tips, tip_rings, closed_ring=True, cap_start=False, cap_end=False)

    obj_blades = finalize_bm(bm_blades, "propeller_blades", col, mats["carbon"], smooth=True, sharp_angle_deg=48.0, uv_scale=4.0)
    rebase_object_to_frame(obj_blades, (0.0, y0, z0))
    obj_blades.parent = obj_hub
    obj_blades.location = (0.0, 0.0, 0.0)

    obj_cuffs = finalize_bm(bm_cuffs, "Propeller_Root_Cuffs", col, mats["dark_metal"], smooth=True, sharp_angle_deg=45.0)
    rebase_object_to_frame(obj_cuffs, (0.0, y0, z0))
    obj_cuffs.parent = obj_hub
    obj_cuffs.location = (0.0, 0.0, 0.0)

    obj_tips = finalize_bm(bm_tips, "Propeller_Safety_Tips", col, mats["safety_red"], smooth=True, sharp_angle_deg=45.0)
    rebase_object_to_frame(obj_tips, (0.0, y0, z0))
    obj_tips.parent = obj_hub
    obj_tips.location = (0.0, 0.0, 0.0)

    objs.extend([obj_hub, obj_collar, obj_bolts, obj_blades, obj_cuffs, obj_tips])
    return objs


def _build_wheel_mesh(
    name: str,
    pivot_name: str,
    center: tuple[float, float, float],
    radius: float,
    width: float,
    col: bpy.types.Collection,
    mats: dict,
) -> list[bpy.types.Object]:
    cx, cy, cz = center
    r_rim = radius * 0.48
    r_tube_v = 0.5 * (radius - r_rim)
    r_major = r_rim + r_tube_v
    hw = 0.5 * width

    # High-res 48x24 true-round aviation tire
    bm_tire = bmesh.new()
    n_u, n_v = 48, 24
    rings = []
    for i in range(n_u):
        phi = 2.0 * math.pi * i / n_u
        cp, sp = math.cos(phi), math.sin(phi)
        ring = []
        for j in range(n_v):
            th = 2.0 * math.pi * j / n_v
            ct, st = math.cos(th), math.sin(th)
            rad = r_major + r_tube_v * math.copysign(abs(ct) ** 0.85, ct)
            ax = hw * math.copysign(abs(st) ** 0.82, st)
            ring.append((cx + ax, cy + rad * cp, cz + rad * sp))
        rings.append(ring)
    rings.append(rings[0])
    uv_u = [i / n_u for i in range(n_u + 1)]
    loft_rings(bm_tire, rings, closed_ring=True, cap_start=False, cap_end=False, uv_u_vals=uv_u)
    obj_tire = finalize_bm(bm_tire, name, col, mats["tire"], smooth=True, sharp_angle_deg=50.0, uv_scale=None)
    piv = rebase_object_to_frame(obj_tire, center, (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), col=col, pivot_name=pivot_name)

    # Alloy rim & recessed disc brake hub
    bm_rim = bmesh.new()
    rim_x = [-hw * 0.72, -hw * 0.54, -hw * 0.24, hw * 0.24, hw * 0.54, hw * 0.72]
    rim_r = [r_rim * 0.96, r_rim * 1.03, r_rim * 0.62, r_rim * 0.62, r_rim * 1.03, r_rim * 0.96]
    rim_rings = [[(cx + rx, cy + rr * math.cos(2 * math.pi * i / 28), cz + rr * math.sin(2 * math.pi * i / 28)) for i in range(28)] for rx, rr in zip(rim_x, rim_r)]
    loft_rings(bm_rim, rim_rings, closed_ring=True, cap_start=True, cap_end=True)
    obj_rim = finalize_bm(bm_rim, f"{name}_Rim", col, mats["slate_silver"], smooth=True, sharp_angle_deg=40.0)
    rebase_object_to_frame(obj_rim, center)
    obj_rim.parent = obj_tire
    obj_rim.location = (0.0, 0.0, 0.0)

    return [piv, obj_tire, obj_rim]


def _build_wheel_pant(
    name: str,
    center: tuple[float, float, float],
    is_nose: bool,
    col: bpy.types.Collection,
    mats: dict,
) -> list[bpy.types.Object]:
    """
    Mathematically cleared aerodynamic DA40 teardrop wheel pant:
    Roof clears tire crown by 36-42 mm (ZERO tire puncturing!), sidewalls clear tire by 26-30 mm,
    and underside features a crisp dark wheel-well inner lip skirt!
    """
    cx, cy, cz = center
    d = wheel_pant_dimensions(is_nose)
    tr = d["tire_r"]
    dz_c = d["dz"]
    rz_max = d["rz_max"]
    rx_max = d["rx_max"]
    z_skirt = cz + d["z_skirt_offset"]

    # 11 smooth axial stations from sleek nose (+Y) to sharp aerodynamic tail (-Y)
    # (dy_from_axle, rx_scale, rz_scale, extra_dz)
    y_stations = [
        ( tr + 0.145, 0.08, 0.08, -0.025),
        ( tr + 0.125, 0.42, 0.44, -0.015),
        ( tr + 0.075, 0.78, 0.80, -0.004),
        ( tr * 0.18,  0.97, 0.98,  0.000),
        ( 0.00,       1.00, 1.00,  0.002),   # Peak directly over tire crown: cz + dz_c + rz_max >= cz + tr + 0.036!
        (-tr * 0.25,  0.98, 0.98,  0.000),
        (-tr * 0.65,  0.88, 0.88, -0.006),
        (-tr * 1.05,  0.72, 0.72, -0.012),
        (-tr - 0.14,  0.52, 0.52, -0.016),
        (-tr - 0.26,  0.28, 0.28, -0.018),
        (-tr - 0.36,  0.06, 0.07, -0.016),
    ]

    bm = bmesh.new()
    n_seg = 36
    rings = []
    for dy, sx, sz, edz in y_stations:
        ring = []
        for i in range(n_seg):
            ang = 2.0 * math.pi * i / n_seg
            ca, sa = math.cos(ang), math.sin(ang)
            px = cx + math.copysign(abs(ca) ** 0.90, ca) * rx_max * sx
            pz = cz + dz_c + edz + math.copysign(abs(sa) ** 0.90, sa) * rz_max * sz
            if pz < z_skirt:
                pz = z_skirt
            ring.append((px, cy + dy, pz))
        rings.append(ring)
    loft_rings(bm, rings, closed_ring=True, cap_start=True, cap_end=True)
    obj_pant = finalize_bm(bm, name, col, mats["pearl_white"], smooth=True, sharp_angle_deg=48.0, uv_scale=2.0)

    # Dark rubber wheel-well cutout trim lip along bottom opening
    bm_lip = bmesh.new()
    lip_pts = []
    for i in range(29):
        a = 2.0 * math.pi * i / 28
        lip_pts.append((cx + (rx_max * 0.82) * math.cos(a), cy + (tr * 1.12) * math.sin(a), z_skirt - 0.001))
    build_bishop_pipe(bm_lip, lip_pts, radii=0.0055, segments=10, cap_start=False, cap_end=False)
    obj_lip = finalize_bm(bm_lip, f"{name}_WellTrim", col, mats["rubber_seal"], smooth=True, sharp_angle_deg=45.0)

    return [obj_pant, obj_lip]


def _build_landing_gear_structure(col: bpy.types.Collection, mats: dict) -> list[bpy.types.Object]:
    objs = []
    nw = nose_wheel_center()

    # 1. Organically Curved Strutless Composite Main Landing Gear Legs + Smooth Belly & Ankle Fairings
    for side, tag in ((-1.0, "L"), (1.0, "R")):
        mw = main_wheel_center(side)
        ctrl_pts = [
            (side * (P["main_gear_root_x"] - 0.04), P["main_gear_root_y"], P["main_gear_root_z"] + 0.03),
            (side * 0.66, P["main_gear_root_y"] - 0.025, -0.405),
            (side * 1.00, P["main_gear_root_y"] - 0.055, -0.530),
            (side * 1.26, P["y_main_axle"] + 0.025, -0.680),
            (side * (P["x_main_wheel"] - 0.088), P["y_main_axle"], mw[2] + 0.045),
        ]
        smooth_pts = resample_catmull_rom(ctrl_pts, subdivisions=4)

        bm_leg = bmesh.new()
        n_seg = 24
        rings = []
        for idx, (px, py, pz) in enumerate(smooth_pts):
            t = idx / (len(smooth_pts) - 1)
            # Streamlined symmetrical airfoil composite spring strut (thicker at belly root, gracefully tapered to ankle)
            chord_y = 0.160 * (1.0 - 0.32 * t)
            thick_n = 0.036 * (1.0 - 0.28 * t)
            # Compute local tangent to orient cross-section cleanly perpendicular to strut
            p_prev = Vector(smooth_pts[max(0, idx - 1)])
            p_next = Vector(smooth_pts[min(len(smooth_pts) - 1, idx + 1)])
            tang = (p_next - p_prev).normalized()
            fwd = Vector((0.0, 1.0, 0.0))
            lat = tang.cross(fwd).normalized()
            ring = []
            for i in range(n_seg):
                a = 2.0 * math.pi * i / n_seg
                ca, sa = math.cos(a), math.sin(a)
                # Teardrop airfoil strut section
                y_off = 0.5 * chord_y * ca
                n_off = thick_n * sa * (0.75 + 0.25 * ca)
                pt = Vector((px, py, pz)) + fwd * y_off + lat * n_off
                ring.append(tuple(pt))
            rings.append(ring)
        loft_rings(bm_leg, rings, closed_ring=True, cap_start=True, cap_end=True)
        # Stainless axle stub + brake caliper into wheel hub
        build_bishop_pipe(bm_leg, [smooth_pts[-1], (mw[0], mw[1], mw[2])], radii=0.022, segments=16)
        objs.append(finalize_bm(bm_leg, f"MainGear_CompositeLeg_{tag}", col, mats["pearl_white"], smooth=True, sharp_angle_deg=48.0, uv_scale=2.0))

        # Smooth multi-station teardrop belly root fairing boot (replaces v1 octagonal block!)
        bm_fair = bmesh.new()
        fx, fy, fz = side * 0.49, P["main_gear_root_y"], P["main_gear_root_z"]
        fair_specs = [
            (0.055, 0.115, 0.220, 0.00),
            (0.015, 0.095, 0.185, 0.02),
            (-0.025, 0.072, 0.145, 0.05),
            (-0.068, 0.050, 0.110, 0.09),
        ]
        f_rings = [
            [(fx + side * dx_s + rx * math.cos(2 * math.pi * i / 28), fy + ry * math.sin(2 * math.pi * i / 28), fz + dz_s) for i in range(28)]
            for dz_s, rx, ry, dx_s in fair_specs
        ]
        loft_rings(bm_fair, f_rings, closed_ring=True, cap_start=True, cap_end=True)
        objs.append(finalize_bm(bm_fair, f"MainGear_BellyFairing_{tag}", col, mats["pearl_white"], smooth=True, sharp_angle_deg=48.0))

        # Smooth ankle fairing boot blending strut cleanly into wheel pant flank
        bm_ank = bmesh.new()
        ax, ay, az = side * (P["x_main_wheel"] - 0.095), P["y_main_axle"], mw[2] + 0.070
        a_rings = [
            [(ax - side * 0.035 + 0.032 * math.cos(2 * math.pi * i / 22), ay + 0.075 * math.sin(2 * math.pi * i / 22), az + 0.045) for i in range(22)],
            [(ax + side * 0.010 + 0.045 * math.cos(2 * math.pi * i / 22), ay + 0.105 * math.sin(2 * math.pi * i / 22), az - 0.010) for i in range(22)],
            [(ax + side * 0.045 + 0.052 * math.cos(2 * math.pi * i / 22), ay + 0.125 * math.sin(2 * math.pi * i / 22), az - 0.055) for i in range(22)],
        ]
        loft_rings(bm_ank, a_rings, closed_ring=True, cap_start=True, cap_end=True)
        objs.append(finalize_bm(bm_ank, f"MainGear_AnkleFairing_{tag}", col, mats["pearl_white"], smooth=True, sharp_angle_deg=48.0))

    # 2. Sleek Raked Trailing-Link Nose Gear (slender aerodynamic upper boot + stainless oleo & trailing fork)
    z_top = fuselage_z_bot_at(nw[1] + 0.10) + 0.05
    # Slender teardrop upper nose strut fairing (raked backward elegantly)
    bm_nf = bmesh.new()
    nf_specs = [
        (z_top + 0.02, nw[1] + 0.15, 0.036, 0.095),
        (z_top - 0.10, nw[1] + 0.13, 0.030, 0.078),
        (z_top - 0.24, nw[1] + 0.10, 0.026, 0.064),
        (nw[2] + 0.24, nw[1] + 0.08, 0.024, 0.054),
    ]
    nf_rings = [
        [(rx * math.sin(2 * math.pi * i / 24), ny + ry * math.cos(2 * math.pi * i / 24), nz) for i in range(24)]
        for nz, ny, rx, ry in nf_specs
    ]
    loft_rings(bm_nf, nf_rings, closed_ring=True, cap_start=True, cap_end=True)
    objs.append(finalize_bm(bm_nf, "NoseGear_Strut_Fairing", col, mats["pearl_white"], smooth=True, sharp_angle_deg=48.0))

    # Exposed brushed-stainless lower pivot, trailing-link yoke & elastomeric damper
    bm_ns = bmesh.new()
    # Main steel pivot tube
    build_bishop_pipe(bm_ns, [(0.0, nw[1] + 0.08, nw[2] + 0.26), (0.0, nw[1] + 0.06, nw[2] + 0.14)], radii=0.021, segments=18)
    # Trailing-link swing arm to nose axle
    for side in (-1.0, 1.0):
        build_bishop_pipe(
            bm_ns,
            [(side * 0.024, nw[1] + 0.075, nw[2] + 0.155), (side * 0.078, nw[1] + 0.035, nw[2] + 0.085), (side * 0.084, nw[1], nw[2])],
            radii=[0.015, 0.014, 0.013],
            segments=14,
        )
    # Elastomeric shock damper canister behind strut
    build_bishop_pipe(bm_ns, [(0.0, nw[1] + 0.025, nw[2] + 0.23), (0.0, nw[1] - 0.010, nw[2] + 0.11)], radii=0.016, segments=14)
    objs.append(finalize_bm(bm_ns, "NoseGear_Strut_Assembly", col, mats["stainless"], smooth=True, sharp_angle_deg=45.0))

    # 3. Mathematically Cleared Wheel Pants
    objs.extend(_build_wheel_pant("WheelPant_Nose", nw, True, col, mats))
    objs.extend(_build_wheel_pant("WheelPant_Main_L", main_wheel_center(-1.0), False, col, mats))
    objs.extend(_build_wheel_pant("WheelPant_Main_R", main_wheel_center(1.0), False, col, mats))

    # 4. Rolling True-Round Wheels
    objs.extend(_build_wheel_mesh("wheel_nose", "pivot_wheel_nose", nw, P["nose_tire_radius"], P["nose_tire_width"], col, mats))
    objs.extend(_build_wheel_mesh("wheel_main_L", "pivot_wheel_main_L", main_wheel_center(-1.0), P["main_tire_radius"], P["main_tire_width"], col, mats))
    objs.extend(_build_wheel_mesh("wheel_main_R", "pivot_wheel_main_R", main_wheel_center(1.0), P["main_tire_radius"], P["main_tire_width"], col, mats))

    return objs


def build_propulsion_gear(mats: dict) -> list[bpy.types.Object]:
    col = ensure_collection("03_Propulsion_LandingGear")
    objs = _build_propeller_assembly(col, mats)
    objs.extend(_build_landing_gear_structure(col, mats))
    return objs
