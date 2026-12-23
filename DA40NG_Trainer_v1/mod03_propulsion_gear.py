"""
mod03_propulsion_gear.py - 3-blade swept scimitar composite propeller (propeller_hub + propeller_blades),
spinner cone with bolt ring fasteners, strutless composite main landing gear legs faired into belly,
nose gear strut & damper fairing, aerodynamic wheel pants, and true-round rolling wheels
(wheel_nose, wheel_main_L, wheel_main_R).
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
)
from params import (
    PARAMS as P,
    airfoil_z_offsets,
    fuselage_z_bot_at,
    main_wheel_center,
    nose_wheel_center,
)


def _build_propeller_assembly(col: bpy.types.Collection, mats: dict) -> list[bpy.types.Object]:
    """
    propeller_hub: Spinner cone + carbon backplate + 10 stainless bolt ring fasteners.
    propeller_blades: 3 swept scimitar composite twisted blades parented under propeller_hub.
    Pivot sits strictly on thrust axis (0, y_prop_plane, z_thrust) -> Three.js rotation.z spins cleanly.
    """
    objs = []
    y0 = P["y_prop_plane"]
    z0 = P["z_thrust"]
    r_base = P["spinner_base_radius"]
    s_len = P["spinner_length"]

    # 1. propeller_hub (sleek ogive composite spinner cone)
    bm_hub = bmesh.new()
    n_ax = 14
    n_seg = 32
    rings = []
    # Backplate lip slightly aft of y0 so no gap into cowling
    for k in range(n_ax + 1):
        t = k / n_ax
        if k == 0:
            y = y0 - 0.032
            r = r_base * 0.98
        else:
            u = (k - 1) / (n_ax - 1)
            y = y0 - 0.025 + (s_len + 0.025) * u
            # Parabolic-ogive spinner profile terminating cleanly at nose apex y_nose_tip
            r = max(0.004, r_base * math.pow(max(0.0, 1.0 - u), 0.58))
        ring = [(r * math.cos(2 * math.pi * i / n_seg), y, z0 + r * math.sin(2 * math.pi * i / n_seg)) for i in range(n_seg)]
        rings.append(ring)
    loft_rings(bm_hub, rings, closed_ring=True, cap_start=True, cap_end=True)
    obj_hub = finalize_bm(bm_hub, "propeller_hub", col, mats["pearl_white"], smooth=True, sharp_angle_deg=45.0, uv_scale=2.0)
    rebase_object_to_frame(obj_hub, (0.0, y0, z0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))

    # Carbon spinner base collar ring (child of propeller_hub)
    bm_col = bmesh.new()
    col_rings = []
    for dy, dr in [(-0.030, r_base * 1.005), (0.015, r_base * 0.992)]:
        col_rings.append([(dr * math.cos(2 * math.pi * i / n_seg), y0 + dy, z0 + dr * math.sin(2 * math.pi * i / n_seg)) for i in range(n_seg)])
    loft_rings(bm_col, col_rings, closed_ring=True, cap_start=True, cap_end=False)
    obj_collar = finalize_bm(bm_col, "Spinner_Carbon_Base", col, mats["carbon"], smooth=True, sharp_angle_deg=45.0, uv_scale=5.0)
    rebase_object_to_frame(obj_collar, (0.0, y0, z0))
    obj_collar.parent = obj_hub
    obj_collar.location = (0.0, 0.0, 0.0)

    # 10 stainless bolt ring fasteners around spinner base (child of propeller_hub)
    bm_bolts = bmesh.new()
    n_bolts = P["spinner_bolt_count"]
    for b in range(n_bolts):
        ang = 2.0 * math.pi * b / n_bolts
        r_b = r_base * 0.972
        ca, sa = math.cos(ang), math.sin(ang)
        p_in = (r_b * ca, y0 + 0.028, z0 + r_b * sa)
        p_out = ((r_b + 0.008) * ca, y0 + 0.028, z0 + (r_b + 0.008) * sa)
        build_bishop_pipe(bm_bolts, [p_in, p_out], radii=0.0048, segments=10)
    obj_bolts = finalize_bm(bm_bolts, "Spinner_Bolt_Ring", col, mats["stainless"], smooth=True, sharp_angle_deg=40.0)
    rebase_object_to_frame(obj_bolts, (0.0, y0, z0))
    obj_bolts.parent = obj_hub
    obj_bolts.location = (0.0, 0.0, 0.0)

    # 2. propeller_blades (3-blade swept scimitar composite prop, child of propeller_hub)
    bm_blades = bmesh.new()
    prop_r = 0.5 * P["prop_diameter"]
    n_b = P["prop_blade_count"]
    n_span = 16
    n_af = 20

    for bi in range(n_b):
        az = math.radians(60.0) + 2.0 * math.pi * bi / n_b
        rot_y = Matrix.Rotation(az, 4, "Y")
        rings = []
        for s in range(n_span):
            t = s / (n_span - 1)
            r = 0.105 + t * (prop_r - 0.105)
            # Scimitar planform: elliptical broadening then elegant aft sweep toward tip
            chord = (
                P["prop_root_chord"] * (1.0 - t) ** 2
                + P["prop_max_chord"] * 2.0 * t * (1.0 - t) * 1.45
                + P["prop_tip_chord"] * (t ** 2)
            )
            tc = 0.24 * (1.0 - 0.72 * t)
            # Aerodynamic blade twist: 44 deg at root -> 16 deg at tip
            pitch_rad = math.radians(44.0 - 28.0 * t)
            # Swept scimitar tangent curve along chordwise axis X
            sweep_x = 0.032 * math.sin(math.pi * t) - 0.055 * (t ** 2.6)

            ring = []
            for i in range(n_af):
                ang = 2.0 * math.pi * i / n_af
                u = 0.5 * (1.0 - math.cos(ang))
                zu, zl = airfoil_z_offsets(u, tc, camber=0.032)
                c_pos = (0.35 - u) * chord
                t_pos = (zu if ang <= math.pi else zl) * chord
                # Twist in (X, Y) plane around radial axis +Z (blade points +Z before az rotation)
                lx = sweep_x + c_pos * math.cos(pitch_rad) - t_pos * math.sin(pitch_rad)
                ly = c_pos * math.sin(pitch_rad) + t_pos * math.cos(pitch_rad)
                lz = r
                world_pt = rot_y @ Vector((lx, ly, lz))
                ring.append((world_pt.x, y0 + world_pt.y, z0 + world_pt.z))
            rings.append(ring)
        loft_rings(bm_blades, rings, closed_ring=True, cap_start=True, cap_end=True)

    obj_blades = finalize_bm(bm_blades, "propeller_blades", col, mats["carbon"], smooth=True, sharp_angle_deg=45.0, uv_scale=4.0)
    rebase_object_to_frame(obj_blades, (0.0, y0, z0))
    obj_blades.parent = obj_hub
    obj_blades.location = (0.0, 0.0, 0.0)

    objs.extend([obj_hub, obj_collar, obj_bolts, obj_blades])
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
    """Build true-round aviation tire + alloy rim + brake rotor centered on axle for clean Three.js rolling."""
    cx, cy, cz = center
    r_rim = radius * 0.48
    r_tube_v = 0.5 * (radius - r_rim)
    r_major = r_rim + r_tube_v
    hw = 0.5 * width

    # Tire torus with realistic flattened aviation sidewall profile & periodic tread UV
    bm_tire = bmesh.new()
    n_u = 40   # circumferential segments -> true-round silhouette
    n_v = 18   # cross-section profile segments
    rings = []
    for i in range(n_u):
        phi = 2.0 * math.pi * i / n_u
        cp, sp = math.cos(phi), math.sin(phi)
        ring = []
        for j in range(n_v):
            th = 2.0 * math.pi * j / n_v
            # Squircle tire crown so tread contact patch looks authentic
            ct, st = math.cos(th), math.sin(th)
            rad = r_major + r_tube_v * math.copysign(abs(ct) ** 0.85, ct)
            ax = hw * math.copysign(abs(st) ** 0.82, st)
            ring.append((cx + ax, cy + rad * cp, cz + rad * sp))
        rings.append(ring)
    # Close torus loop
    rings.append(rings[0])
    uv_u = [i / n_u for i in range(n_u + 1)]
    loft_rings(bm_tire, rings, closed_ring=True, cap_start=False, cap_end=False, uv_u_vals=uv_u)
    obj_tire = finalize_bm(bm_tire, name, col, mats["tire"], smooth=True, sharp_angle_deg=48.0, uv_scale=None)
    piv = rebase_object_to_frame(obj_tire, center, (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), col=col, pivot_name=pivot_name)

    # Alloy wheel hub & recessed lug face (child of tire so it spins with wheel)
    bm_rim = bmesh.new()
    rim_x = [-hw * 0.72, -hw * 0.55, -hw * 0.25, hw * 0.25, hw * 0.55, hw * 0.72]
    rim_r = [r_rim * 0.96, r_rim * 1.02, r_rim * 0.62, r_rim * 0.62, r_rim * 1.02, r_rim * 0.96]
    rim_rings = []
    for rx, rr in zip(rim_x, rim_r):
        rim_rings.append([(cx + rx, cy + rr * math.cos(2 * math.pi * i / 24), cz + rr * math.sin(2 * math.pi * i / 24)) for i in range(24)])
    loft_rings(bm_rim, rim_rings, closed_ring=True, cap_start=True, cap_end=True)
    obj_rim = finalize_bm(bm_rim, f"{name}_Rim", col, mats["slate_silver"], smooth=True, sharp_angle_deg=40.0)
    rebase_object_to_frame(obj_rim, center)
    obj_rim.parent = obj_tire
    obj_rim.location = (0.0, 0.0, 0.0)

    return [piv, obj_tire, obj_rim]


def _build_wheel_pant(
    name: str,
    center: tuple[float, float, float],
    tire_r: float,
    tire_w: float,
    col: bpy.types.Collection,
    mats: dict,
) -> bpy.types.Object:
    """Streamlined composite aerodynamic wheel pant with open underside cutout clearing the rolling tire."""
    cx, cy, cz = center
    bm = bmesh.new()
    # Axial profile from blunt aerodynamic nose (+Y) to sharp tapered tail (-Y)
    y_stations = [
        ( tire_r + 0.145, 0.014, 0.016,  0.005),
        ( tire_r + 0.105, 0.068, 0.072,  0.015),
        ( tire_r + 0.025, tire_w * 0.72, tire_r * 0.76,  0.028),
        (-tire_r * 0.15,  tire_w * 0.76, tire_r * 0.80,  0.032),
        (-tire_r * 0.85,  tire_w * 0.62, tire_r * 0.64,  0.020),
        (-tire_r - 0.18,  tire_w * 0.34, tire_r * 0.38,  0.012),
        (-tire_r - 0.34,  0.015, 0.020,  0.008),
    ]
    n_seg = 22
    rings = []
    z_cut = cz - tire_r * 0.38  # Cutout height well above ground so tire protrudes cleanly
    for dy, rx, rz, dz in y_stations:
        ring = []
        for i in range(n_seg):
            ang = 2.0 * math.pi * i / n_seg
            px = cx + rx * math.cos(ang)
            pz = cz + dz + rz * math.sin(ang)
            # Flatten bottom skirt at z_cut around wheel bay so tire clears cleanly
            if pz < z_cut:
                pz = z_cut
            ring.append((px, cy + dy, pz))
        rings.append(ring)
    loft_rings(bm, rings, closed_ring=True, cap_start=True, cap_end=True)
    return finalize_bm(bm, name, col, mats["pearl_white"], smooth=True, sharp_angle_deg=45.0, uv_scale=2.0)


def _build_landing_gear_structure(col: bpy.types.Collection, mats: dict) -> list[bpy.types.Object]:
    """Strutless composite main landing gear legs fairing smoothly into belly + nose gear strut & damper."""
    objs = []
    nw = nose_wheel_center()

    # 1. Main Landing Gear Composite Spring Legs (Left & Right) + Belly Fairing Boots
    for side, tag in ((-1.0, "L"), (1.0, "R")):
        mw = main_wheel_center(side)
        bm_leg = bmesh.new()
        # Curved airfoil-section composite spring leg from fuselage belly root to wheel axle
        pts = [
            (side * (P["main_gear_root_x"] - 0.05), P["main_gear_root_y"], P["main_gear_root_z"] + 0.03),
            (side * 0.62, P["main_gear_root_y"] - 0.03, -0.42),
            (side * 0.96, P["main_gear_root_y"] - 0.06, -0.55),
            (side * 1.24, P["y_main_axle"] + 0.03, -0.71),
            (side * (P["x_main_wheel"] - 0.085), P["y_main_axle"], mw[2] + 0.015),
        ]
        # Elliptical streamlined airfoil cross-section along leg
        n_seg = 16
        rings = []
        for idx, (px, py, pz) in enumerate(pts):
            t = idx / (len(pts) - 1)
            chord_y = 0.145 * (1.0 - 0.35 * t)
            thick_x = 0.032 * (1.0 - 0.25 * t)
            ring = []
            for i in range(n_seg):
                a = 2.0 * math.pi * i / n_seg
                ring.append((px + thick_x * math.sin(a), py + 0.5 * chord_y * math.cos(a), pz + 0.015 * math.sin(a)))
            rings.append(ring)
        loft_rings(bm_leg, rings, closed_ring=True, cap_start=True, cap_end=True)
        # Axle stub into wheel hub
        build_bishop_pipe(bm_leg, [pts[-1], (mw[0], mw[1], mw[2])], radii=0.022, segments=12)
        objs.append(finalize_bm(bm_leg, f"MainGear_CompositeLeg_{tag}", col, mats["pearl_white"], smooth=True, sharp_angle_deg=45.0, uv_scale=2.0))

        # Sculpted belly root fairing cuff
        bm_fair = bmesh.new()
        fx = side * 0.48
        fy = P["main_gear_root_y"]
        fz = P["main_gear_root_z"] - 0.01
        f_rings = [
            [(fx + 0.08 * math.cos(2 * math.pi * i / 16), fy + 0.18 * math.sin(2 * math.pi * i / 16), fz + 0.05) for i in range(16)],
            [(fx + side * 0.06 + 0.055 * math.cos(2 * math.pi * i / 16), fy + 0.11 * math.sin(2 * math.pi * i / 16), fz - 0.06) for i in range(16)],
        ]
        loft_rings(bm_fair, f_rings, closed_ring=True, cap_start=True, cap_end=True)
        objs.append(finalize_bm(bm_fair, f"MainGear_BellyFairing_{tag}", col, mats["pearl_white"], smooth=True, sharp_angle_deg=45.0))

    # 2. Nose Landing Gear Trailing-Link Tubular Strut & Elastomeric Damper Fairing
    bm_nose = bmesh.new()
    z_top = fuselage_z_bot_at(nw[1] + 0.08) + 0.06
    strut_path = [
        (0.0, nw[1] + 0.14, z_top),
        (0.0, nw[1] + 0.10, z_top - 0.22),
        (0.0, nw[1] + 0.06, nw[2] + 0.16),
        (0.0, nw[1],        nw[2] + 0.04),
    ]
    build_bishop_pipe(bm_nose, strut_path, radii=[0.030, 0.026, 0.024, 0.020], segments=16)
    # Fork yoke around nose wheel
    for side in (-1.0, 1.0):
        build_bishop_pipe(
            bm_nose,
            [(0.0, nw[1] + 0.04, nw[2] + 0.14), (side * 0.082, nw[1], nw[2])],
            radii=[0.016, 0.014],
            segments=10,
        )
    objs.append(finalize_bm(bm_nose, "NoseGear_Strut_Assembly", col, mats["dark_metal"], smooth=True, sharp_angle_deg=45.0))

    # Aerodynamic nose strut fairing cuff
    bm_nf = bmesh.new()
    nf_rings = [
        [(0.042 * math.sin(2 * math.pi * i / 16), nw[1] + 0.13 + 0.095 * math.cos(2 * math.pi * i / 16), z_top + 0.02) for i in range(16)],
        [(0.032 * math.sin(2 * math.pi * i / 16), nw[1] + 0.08 + 0.072 * math.cos(2 * math.pi * i / 16), nw[2] + 0.16) for i in range(16)],
    ]
    loft_rings(bm_nf, nf_rings, closed_ring=True, cap_start=True, cap_end=True)
    objs.append(finalize_bm(bm_nf, "NoseGear_Strut_Fairing", col, mats["pearl_white"], smooth=True, sharp_angle_deg=45.0))

    # 3. Aerodynamic Wheel Pants
    objs.append(_build_wheel_pant("WheelPant_Nose", nw, P["nose_tire_radius"], P["nose_tire_width"], col, mats))
    objs.append(_build_wheel_pant("WheelPant_Main_L", main_wheel_center(-1.0), P["main_tire_radius"], P["main_tire_width"], col, mats))
    objs.append(_build_wheel_pant("WheelPant_Main_R", main_wheel_center(1.0), P["main_tire_radius"], P["main_tire_width"], col, mats))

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
