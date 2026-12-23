"""
mod03_propulsion_gear.py (v3 True DA40 NG) -
- Flush ogive pearl-white spinner (6 mm shadow gap to nose cowl, ZERO chunky carbon spacer step)
- Swept scimitar 3-blade woven-carbon MT propeller emerging cleanly from inside spinner w/ subtle tip bands
- Robust wider-chord streamlined composite main gear legs + smooth belly & ankle fairings
- 14-deg aft-raked trailing-link nose gear w/ slender fairing, stainless swing-arm yoke & shock damper
- Low-slung razor-sleek DA40 torpedo wheel pants (+26-28 mm roof clearance, ZERO tire puncture)
- True-round 48-seg rolling wheels (wheel_nose, wheel_main_L, wheel_main_R).
"""
from __future__ import annotations

import math

import bpy
import bmesh
from mathutils import Matrix, Vector

from blender_core import (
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
    y_back = P["y_cowl_front"] + 0.006  # Crisp 6 mm realistic shadow gap to cowling nose ring!

    # 1. propeller_hub (48-seg flush ogive pearl-white composite spinner cone)
    bm_hub = bmesh.new()
    n_ax = 20
    n_seg = 48
    rings = []
    for k in range(n_ax + 1):
        u = k / n_ax
        y = y_back + (P["y_nose_tip"] - y_back) * u
        r = max(0.005, r_base * math.pow(max(0.0, 1.0 - u), 0.62))
        rings.append([(r * math.cos(2 * math.pi * i / n_seg), y, z0 + r * math.sin(2 * math.pi * i / n_seg)) for i in range(n_seg)])
    loft_rings(bm_hub, rings, closed_ring=True, cap_start=True, cap_end=True)
    obj_hub = finalize_bm(bm_hub, "propeller_hub", col, mats["pearl_white"], smooth=True, sharp_angle_deg=48.0, uv_scale=2.0)
    rebase_object_to_frame(obj_hub, (0.0, y0, z0))

    # Recessed carbon backplate disc sitting neatly inside the 6 mm shadow gap (ZERO protruding collar step!)
    bm_col = bmesh.new()
    col_rings = [
        [(r_base * 0.96 * math.cos(2 * math.pi * i / n_seg), y_back - 0.005, z0 + r_base * 0.96 * math.sin(2 * math.pi * i / n_seg)) for i in range(n_seg)],
        [(r_base * 0.98 * math.cos(2 * math.pi * i / n_seg), y_back + 0.002, z0 + r_base * 0.98 * math.sin(2 * math.pi * i / n_seg)) for i in range(n_seg)],
    ]
    loft_rings(bm_col, col_rings, closed_ring=True, cap_start=True, cap_end=False)
    obj_collar = finalize_bm(bm_col, "Spinner_Carbon_Base", col, mats["carbon"], smooth=True, sharp_angle_deg=45.0, uv_scale=6.0)
    rebase_object_to_frame(obj_collar, (0.0, y0, z0))
    obj_collar.parent = obj_hub
    obj_collar.location = (0.0, 0.0, 0.0)

    # 10 tiny flush countersunk stainless spinner screws (barely 1.5 mm proud)
    bm_bolts = bmesh.new()
    n_bolts = P["spinner_bolt_count"]
    for b in range(n_bolts):
        ang = 2.0 * math.pi * b / n_bolts
        r_b = r_base * 0.962
        ca, sa = math.cos(ang), math.sin(ang)
        build_bishop_pipe(bm_bolts, [(r_b * ca, y_back + 0.022, z0 + r_b * sa), ((r_b + 0.0025) * ca, y_back + 0.022, z0 + (r_b + 0.0025) * sa)], radii=0.0034, segments=10)
    obj_bolts = finalize_bm(bm_bolts, "Spinner_Bolt_Ring", col, mats["stainless"], smooth=True, sharp_angle_deg=40.0)
    rebase_object_to_frame(obj_bolts, (0.0, y0, z0))
    obj_bolts.parent = obj_hub
    obj_bolts.location = (0.0, 0.0, 0.0)

    # 2. propeller_blades (3 swept scimitar composite blades emerging smoothly from inside spinner — NO chunky cuffs!)
    bm_blades = bmesh.new()
    bm_tips = bmesh.new()
    prop_r = 0.5 * P["prop_diameter"]
    n_b = P["prop_blade_count"]
    n_span = 22
    n_af = 28

    for bi in range(n_b):
        az = math.radians(60.0) + 2.0 * math.pi * bi / n_b
        rot_y = Matrix.Rotation(az, 4, "Y")

        rings = []
        for s in range(n_span):
            t = s / (n_span - 1)
            r = 0.095 + t * (prop_r - 0.095)
            chord = (
                P["prop_root_chord"] * (1.0 - t) ** 2
                + P["prop_max_chord"] * 2.0 * t * (1.0 - t) * 1.48
                + P["prop_tip_chord"] * (t ** 2)
            )
            tc = 0.30 * math.pow(1.0 - t, 1.35) + 0.052
            pitch_rad = math.radians(46.0 - 30.0 * t)
            sweep_x = 0.032 * math.sin(math.pi * t) - 0.056 * (t ** 2.5)

            ring = []
            for i in range(n_af):
                ang = 2.0 * math.pi * i / n_af
                u = 0.5 * (1.0 - math.cos(ang))
                zu, zl = airfoil_z_offsets(u, tc, camber=0.030)
                c_pos = (0.35 - u) * chord
                t_pos = (zu if ang <= math.pi else zl) * chord
                lx = sweep_x + c_pos * math.cos(pitch_rad) - t_pos * math.sin(pitch_rad)
                ly = c_pos * math.sin(pitch_rad) + t_pos * math.cos(pitch_rad)
                wpt = rot_y @ Vector((lx, ly, r))
                ring.append((wpt.x, y0 + wpt.y, z0 + wpt.z))
            rings.append(ring)
        loft_rings(bm_blades, rings, closed_ring=True, cap_start=True, cap_end=True)

        # Clean proud red safety tip stripe (offset +1.2 mm -> zero z-fighting)
        tip_rings = []
        for s in (n_span - 3, n_span - 2):
            c_mid = sum((Vector(p) for p in rings[s]), Vector((0, 0, 0))) / n_af
            tip_rings.append([tuple(Vector(p) + (Vector(p) - c_mid).normalized() * 0.0012) for p in rings[s]])
        loft_rings(bm_tips, tip_rings, closed_ring=True, cap_start=False, cap_end=False)

    obj_blades = finalize_bm(bm_blades, "propeller_blades", col, mats["carbon"], smooth=True, sharp_angle_deg=48.0, uv_scale=4.0)
    rebase_object_to_frame(obj_blades, (0.0, y0, z0))
    obj_blades.parent = obj_hub
    obj_blades.location = (0.0, 0.0, 0.0)

    obj_tips = finalize_bm(bm_tips, "Propeller_Safety_Tips", col, mats["safety_red"], smooth=True, sharp_angle_deg=45.0)
    rebase_object_to_frame(obj_tips, (0.0, y0, z0))
    obj_tips.parent = obj_hub
    obj_tips.location = (0.0, 0.0, 0.0)

    objs.extend([obj_hub, obj_collar, obj_bolts, obj_blades, obj_tips])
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

    bm_tire = bmesh.new()
    n_u, n_v = 48, 22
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

    bm_rim = bmesh.new()
    rim_x = [-hw * 0.72, -hw * 0.54, -hw * 0.24, hw * 0.24, hw * 0.54, hw * 0.72]
    rim_r = [r_rim * 0.96, r_rim * 1.03, r_rim * 0.62, r_rim * 0.62, r_rim * 1.03, r_rim * 0.96]
    rim_rings = [[(cx + rx, cy + rr * math.cos(2 * math.pi * i / 24), cz + rr * math.sin(2 * math.pi * i / 24)) for i in range(24)] for rx, rr in zip(rim_x, rim_r)]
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
    Low-slung, razor-sleek DA40 NG torpedo wheel pant:
    Hugs the tire tightly (+26-28 mm roof clearance -> ZERO puncture, ZERO bulbous marshmallow height)
    with a long swept aerodynamic tail fairing and dark rubber wheel-well lip.
    """
    cx, cy, cz = center
    d = wheel_pant_dimensions(is_nose)
    tr = d["tire_r"]
    dz_c = d["dz"]
    rz_max = d["rz_max"]
    rx_max = d["rx_max"]
    z_skirt = cz + d["z_skirt_offset"]

    # Sleek elongated DA40 torpedo profile (nose tip +tr+0.145 -> sleek tail -tr-0.44)
    y_stations = [
        ( tr + 0.145, 0.08, 0.08, -0.022),
        ( tr + 0.115, 0.44, 0.46, -0.014),
        ( tr + 0.055, 0.80, 0.82, -0.005),
        ( tr * 0.16,  0.98, 0.99,  0.000),
        ( 0.00,       1.00, 1.00,  0.002),
        (-tr * 0.30,  0.96, 0.96, -0.002),
        (-tr * 0.72,  0.84, 0.82, -0.008),
        (-tr * 1.15,  0.66, 0.64, -0.016),
        (-tr - 0.16,  0.46, 0.44, -0.022),
        (-tr - 0.30,  0.25, 0.24, -0.026),
        (-tr - 0.42,  0.06, 0.06, -0.026),
    ]

    bm = bmesh.new()
    n_seg = 36
    rings = []
    for dy, sx, sz, edz in y_stations:
        ring = []
        for i in range(n_seg):
            ang = 2.0 * math.pi * i / n_seg
            ca, sa = math.cos(ang), math.sin(ang)
            px = cx + math.copysign(abs(ca) ** 0.92, ca) * rx_max * sx
            pz = cz + dz_c + edz + math.copysign(abs(sa) ** 0.92, sa) * rz_max * sz
            if pz < z_skirt:
                pz = z_skirt
            ring.append((px, cy + dy, pz))
        rings.append(ring)
    loft_rings(bm, rings, closed_ring=True, cap_start=True, cap_end=True)
    obj_pant = finalize_bm(bm, name, col, mats["pearl_white"], smooth=True, sharp_angle_deg=48.0, uv_scale=2.0)

    bm_lip = bmesh.new()
    lip_pts = [(cx + (rx_max * 0.82) * math.cos(2 * math.pi * i / 28), cy + (tr * 1.10) * math.sin(2 * math.pi * i / 28), z_skirt - 0.001) for i in range(29)]
    build_bishop_pipe(bm_lip, lip_pts, radii=0.005, segments=10, cap_start=False, cap_end=False)
    obj_lip = finalize_bm(bm_lip, f"{name}_WellTrim", col, mats["rubber_seal"], smooth=True, sharp_angle_deg=45.0)
    return [obj_pant, obj_lip]


def _build_landing_gear_structure(col: bpy.types.Collection, mats: dict) -> list[bpy.types.Object]:
    objs = []
    nw = nose_wheel_center()

    # 1. Robust Streamlined Composite Main Gear Legs (wider authentic DA40 chord!) + Belly & Ankle Fairings
    for side, tag in ((-1.0, "L"), (1.0, "R")):
        mw = main_wheel_center(side)
        ctrl_pts = [
            (side * (P["main_gear_root_x"] - 0.04), P["main_gear_root_y"], P["main_gear_root_z"] + 0.03),
            (side * 0.66, P["main_gear_root_y"] - 0.025, -0.405),
            (side * 1.00, P["main_gear_root_y"] - 0.055, -0.535),
            (side * 1.26, P["y_main_axle"] + 0.025, -0.685),
            (side * (P["x_main_wheel"] - 0.085), P["y_main_axle"], mw[2] + 0.040),
        ]
        smooth_pts = resample_catmull_rom(ctrl_pts, subdivisions=4)

        bm_leg = bmesh.new()
        n_seg = 24
        rings = []
        for idx, (px, py, pz) in enumerate(smooth_pts):
            t = idx / (len(smooth_pts) - 1)
            chord_y = 0.190 * (1.0 - 0.28 * t)   # Robust DA40 chord (190 mm -> 137 mm)
            thick_n = 0.042 * (1.0 - 0.26 * t)   # Authentic streamlined structural depth
            p_prev = Vector(smooth_pts[max(0, idx - 1)])
            p_next = Vector(smooth_pts[min(len(smooth_pts) - 1, idx + 1)])
            tang = (p_next - p_prev).normalized()
            fwd = Vector((0.0, 1.0, 0.0))
            lat = tang.cross(fwd).normalized()
            ring = []
            for i in range(n_seg):
                a = 2.0 * math.pi * i / n_seg
                ca, sa = math.cos(a), math.sin(a)
                pt = Vector((px, py, pz)) + fwd * (0.5 * chord_y * ca) + lat * (thick_n * sa * (0.76 + 0.24 * ca))
                ring.append(tuple(pt))
            rings.append(ring)
        loft_rings(bm_leg, rings, closed_ring=True, cap_start=True, cap_end=True)
        build_bishop_pipe(bm_leg, [smooth_pts[-1], (mw[0], mw[1], mw[2])], radii=0.024, segments=16)
        objs.append(finalize_bm(bm_leg, f"MainGear_CompositeLeg_{tag}", col, mats["pearl_white"], smooth=True, sharp_angle_deg=48.0, uv_scale=2.0))

        # Smooth teardrop belly fairing cuff
        bm_fair = bmesh.new()
        fx, fy, fz = side * 0.49, P["main_gear_root_y"], P["main_gear_root_z"]
        f_rings = [
            [(fx + side * dx_s + rx * math.cos(2 * math.pi * i / 24), fy + ry * math.sin(2 * math.pi * i / 24), fz + dz_s) for i in range(24)]
            for dz_s, rx, ry, dx_s in [(0.055, 0.120, 0.240, 0.00), (0.015, 0.098, 0.195, 0.02), (-0.028, 0.075, 0.155, 0.05), (-0.072, 0.054, 0.120, 0.09)]
        ]
        loft_rings(bm_fair, f_rings, closed_ring=True, cap_start=True, cap_end=True)
        objs.append(finalize_bm(bm_fair, f"MainGear_BellyFairing_{tag}", col, mats["pearl_white"], smooth=True, sharp_angle_deg=48.0))

        # Sculpted ankle fairing cuff into torpedo wheel pant
        bm_ank = bmesh.new()
        ax, ay, az = side * (P["x_main_wheel"] - 0.090), P["y_main_axle"], mw[2] + 0.058
        a_rings = [
            [(ax - side * 0.035 + 0.034 * math.cos(2 * math.pi * i / 20), ay + 0.085 * math.sin(2 * math.pi * i / 20), az + 0.045) for i in range(20)],
            [(ax + side * 0.012 + 0.046 * math.cos(2 * math.pi * i / 20), ay + 0.115 * math.sin(2 * math.pi * i / 20), az - 0.008) for i in range(20)],
            [(ax + side * 0.042 + 0.052 * math.cos(2 * math.pi * i / 20), ay + 0.132 * math.sin(2 * math.pi * i / 20), az - 0.045) for i in range(20)],
        ]
        loft_rings(bm_ank, a_rings, closed_ring=True, cap_start=True, cap_end=True)
        objs.append(finalize_bm(bm_ank, f"MainGear_AnkleFairing_{tag}", col, mats["pearl_white"], smooth=True, sharp_angle_deg=48.0))

    # 2. Authentic 14-deg Aft-Raked Trailing-Link DA40 NG Nose Gear! (NO vertical table leg!)
    z_top = fuselage_z_bot_at(nw[1] + 0.24) + 0.045
    # Raked aerodynamic upper nose strut fairing leaning smoothly aft from y=nw+0.25 -> y=nw+0.12
    bm_nf = bmesh.new()
    nf_specs = [
        (z_top + 0.02, nw[1] + 0.255, 0.040, 0.105),
        (z_top - 0.10, nw[1] + 0.220, 0.034, 0.088),
        (z_top - 0.24, nw[1] + 0.175, 0.028, 0.072),
        (nw[2] + 0.22, nw[1] + 0.140, 0.025, 0.058),
    ]
    nf_rings = [
        [(rx * math.sin(2 * math.pi * i / 24), ny + ry * math.cos(2 * math.pi * i / 24), nz) for i in range(24)]
        for nz, ny, rx, ry in nf_specs
    ]
    loft_rings(bm_nf, nf_rings, closed_ring=True, cap_start=True, cap_end=True)
    objs.append(finalize_bm(bm_nf, "NoseGear_Strut_Fairing", col, mats["pearl_white"], smooth=True, sharp_angle_deg=48.0))

    # Exposed brushed stainless raked pivot + trailing-link horizontal swing arm + elastomeric shock pack
    bm_ns = bmesh.new()
    build_bishop_pipe(bm_ns, [(0.0, nw[1] + 0.155, nw[2] + 0.25), (0.0, nw[1] + 0.125, nw[2] + 0.115)], radii=0.021, segments=18)
    for side in (-1.0, 1.0):
        # Iconic DA40 trailing-link swing arm extending aft from pivot to nose wheel axle
        build_bishop_pipe(
            bm_ns,
            [(side * 0.026, nw[1] + 0.125, nw[2] + 0.125), (side * 0.076, nw[1] + 0.060, nw[2] + 0.065), (side * 0.082, nw[1], nw[2])],
            radii=[0.015, 0.014, 0.013],
            segments=14,
        )
    # Elastomeric shock damper strut angled behind pivot
    build_bishop_pipe(bm_ns, [(0.0, nw[1] + 0.095, nw[2] + 0.215), (0.0, nw[1] + 0.025, nw[2] + 0.085)], radii=0.016, segments=14)
    objs.append(finalize_bm(bm_ns, "NoseGear_Strut_Assembly", col, mats["stainless"], smooth=True, sharp_angle_deg=45.0))

    # 3. Low-Slung Torpedo Wheel Pants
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
