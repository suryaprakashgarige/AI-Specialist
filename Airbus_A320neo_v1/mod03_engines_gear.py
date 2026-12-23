"""
mod03_engines_gear.py (Airbus_A320neo_v1) -
- Twin LEAP-1A / PW1100G-JM high-bypass turbofan nacelles (open acoustic intakes, brushed titanium lips,
  hollow fan ducts, exposed thrust-reverser cascade core, translating `reverser_L/R` cowl sleeves,
  18-blade swept woven-carbon `fan_L/R` spinners, metallic core exhaust nozzles + cones, sculpted pylons)
- Retractable tricycle landing gear (`gear_nose`, `gear_main_L`, `gear_main_R`) with chrome oleo pistons,
  scissor torque links, drag braces, hinged `gear_door_nose_L/R` & `gear_door_main_L/R`,
  and dual-bogie true-round rolling wheels (`wheel_nose`, `wheel_main_L`, `wheel_main_R`) parented to their struts!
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
)
from params import (
    PARAMS as P,
    fuselage_z_bot_at,
    main_wheel_center,
    nacelle_outer_profile,
    nose_wheel_center,
    wing_planform_at,
    wing_surface_point,
)


def _build_single_turbofan(side: float, tag: str, col: bpy.types.Collection, mats: dict) -> list[bpy.types.Object]:
    objs = []
    ex = side * P["engine_x"]
    ez = P["engine_z"]
    y_in = P["engine_y_inlet"]
    y_fan = P["engine_y_fan"]
    y_rev0 = P["engine_reverser_y_start"]
    y_rev1 = P["engine_reverser_y_end"]
    y_aft = P["engine_y_cowl_aft"]
    y_core = P["engine_y_core_exit"]
    y_plug = P["engine_y_plug_tip"]
    r_fan = P["engine_fan_radius"]

    n_seg = 36
    total_len = y_in - y_aft

    # 1. Brushed Titanium Leading Inlet Lip Ring (u in [0.0, 0.14] outer + curved inner throat turn-in)
    bm_lip = bmesh.new()
    lip_rings = []
    # Inner acoustic throat start -> highlight lip -> outer front lip
    for y_pos, r_in_override, u_out in [
        (y_in - 0.16, r_fan + 0.015, None),
        (y_in - 0.03, r_fan + 0.045, None),
        (y_in + 0.02, None, 0.00),
        (y_in - 0.08, None, 0.04),
        (y_in - 0.36, None, 0.12),
    ]:
        ring = []
        for i in range(n_seg):
            th = 2.0 * math.pi * i / n_seg
            if r_in_override is not None:
                ring.append((ex + r_in_override * math.cos(th), y_pos, ez + r_in_override * math.sin(th)))
            else:
                dx, dz = nacelle_outer_profile(u_out, th)
                ring.append((ex + dx, y_pos, ez + dz))
        lip_rings.append(ring)
    loft_rings(bm_lip, lip_rings, closed_ring=True, cap_start=False, cap_end=False)
    objs.append(finalize_bm(bm_lip, f"Engine_InletLip_{tag}", col, mats["titanium"], smooth=True, sharp_angle_deg=48.0, uv_scale=1.2))

    # 2. Fixed Forward Painted Nacelle Fan Cowl (u in [0.12 .. rev_start])
    bm_cowl = bmesh.new()
    u_rev_start = (y_in - y_rev0) / total_len
    cowl_rings = []
    for k in range(7):
        u = 0.12 + (u_rev_start - 0.12) * k / 6.0
        y = y_in - u * total_len
        cowl_rings.append([(ex + nacelle_outer_profile(u, 2 * math.pi * i / n_seg)[0], y, ez + nacelle_outer_profile(u, 2 * math.pi * i / n_seg)[1]) for i in range(n_seg)])
    loft_rings(bm_cowl, cowl_rings, closed_ring=True, cap_start=False, cap_end=True)
    objs.append(finalize_bm(bm_cowl, f"Engine_FanCowl_{tag}", col, mats["pearl_white"], smooth=True, sharp_angle_deg=48.0, uv_scale=0.8))

    # 3. Deep Acoustic-Lined Intake Barrel + Hollow Bypass Duct + Exposed Cascade Grille (visible when reverser translates!)
    bm_duct = bmesh.new()
    duct_rings = [
        [(ex + (r_fan + 0.015) * math.cos(2 * math.pi * i / n_seg), y_in - 0.16, ez + (r_fan + 0.015) * math.sin(2 * math.pi * i / n_seg)) for i in range(n_seg)],
        [(ex + (r_fan + 0.008) * math.cos(2 * math.pi * i / n_seg), y_fan,       ez + (r_fan + 0.008) * math.sin(2 * math.pi * i / n_seg)) for i in range(n_seg)],
        [(ex + (r_fan + 0.004) * math.cos(2 * math.pi * i / n_seg), y_rev0,      ez + (r_fan + 0.004) * math.sin(2 * math.pi * i / n_seg)) for i in range(n_seg)],
        [(ex + (r_fan * 0.96)  * math.cos(2 * math.pi * i / n_seg), y_aft + 0.04, ez + (r_fan * 0.96) * math.sin(2 * math.pi * i / n_seg)) for i in range(n_seg)],
    ]
    # Reverse winding so dark acoustic interior faces INWARD cleanly into the open intake!
    loft_rings(bm_duct, duct_rings, closed_ring=True, cap_start=False, cap_end=False, flip_winding=True)
    # Recessed dark cascade grille drum sitting slightly inside translating reverser sleeve
    casc_rings = [
        [(ex + (r_fan + 0.045) * math.cos(2 * math.pi * i / n_seg), y_rev0 + 0.02, ez + (r_fan + 0.045) * math.sin(2 * math.pi * i / n_seg)) for i in range(n_seg)],
        [(ex + (r_fan + 0.035) * math.cos(2 * math.pi * i / n_seg), y_rev0 - 0.58, ez + (r_fan + 0.035) * math.sin(2 * math.pi * i / n_seg)) for i in range(n_seg)],
    ]
    loft_rings(bm_duct, casc_rings, closed_ring=True, cap_start=True, cap_end=True)
    objs.append(finalize_bm(bm_duct, f"Engine_AcousticDuct_{tag}", col, mats["acoustic_dark"], smooth=True, sharp_angle_deg=45.0, recalc_normals=False))

    # 4. Movable Translating Thrust Reverser Cowl Sleeve (`reverser_L/R` under `pivot_reverser_L/R`)
    bm_rev = bmesh.new()
    u_r0 = (y_in - y_rev0) / total_len
    u_r1 = (y_in - y_rev1) / total_len
    outer_rev, inner_rev = [], []
    for k in range(6):
        u = u_r0 + (u_r1 - u_r0) * k / 5.0
        y = y_in - u * total_len
        r_in_r = r_fan + 0.065 - 0.045 * (k / 5.0)
        outer_rev.append([(ex + nacelle_outer_profile(u, 2 * math.pi * i / n_seg)[0], y, ez + nacelle_outer_profile(u, 2 * math.pi * i / n_seg)[1]) for i in range(n_seg)])
        inner_rev.append([(ex + r_in_r * math.cos(2 * math.pi * i / n_seg), y, ez + r_in_r * math.sin(2 * math.pi * i / n_seg)) for i in range(n_seg)])
    loft_rings(bm_rev, outer_rev, closed_ring=True, cap_start=False, cap_end=False)
    loft_rings(bm_rev, inner_rev, closed_ring=True, cap_start=False, cap_end=False, flip_winding=True)
    # Close leading & trailing sleeve walls cleanly
    loft_rings(bm_rev, [inner_rev[0], outer_rev[0]], closed_ring=True, cap_start=False, cap_end=False)
    loft_rings(bm_rev, [outer_rev[-1], inner_rev[-1]], closed_ring=True, cap_start=False, cap_end=False)
    obj_rev = finalize_bm(bm_rev, f"reverser_{tag}", col, mats["pearl_white"], smooth=True, sharp_angle_deg=46.0, uv_scale=0.8)
    piv_rev = rebase_object_to_frame(obj_rev, (ex, y_rev0, ez), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), col=col, pivot_name=f"pivot_reverser_{tag}")
    objs.extend([piv_rev, obj_rev])

    # 5. Inner Metallic Core Exhaust Nozzle + Centerbody Exhaust Cone Plug
    bm_core = bmesh.new()
    core_specs = [(y_rev0 - 0.20, 0.72), (y_aft, 0.68), (y_core + 0.25, 0.61), (y_core, 0.54)]
    core_outer = [[(ex + r * math.cos(2 * math.pi * i / 32), y, ez + r * math.sin(2 * math.pi * i / 32)) for i in range(32)] for y, r in core_specs]
    core_inner = [[(ex + (r * 0.90) * math.cos(2 * math.pi * i / 32), y, ez + (r * 0.90) * math.sin(2 * math.pi * i / 32)) for i in range(32)] for y, r in core_specs]
    loft_rings(bm_core, core_outer, closed_ring=True, cap_start=False, cap_end=False)
    loft_rings(bm_core, core_inner, closed_ring=True, cap_start=False, cap_end=False, flip_winding=True)
    loft_rings(bm_core, [core_outer[-1], core_inner[-1]], closed_ring=True, cap_start=False, cap_end=False)
    # Centerbody exhaust plug cone
    plug_specs = [(y_aft, 0.34), (y_core, 0.28), (y_core - 0.32, 0.16), (y_plug, 0.015)]
    plug_rings = [[(ex + r * math.cos(2 * math.pi * i / 24), y, ez + r * math.sin(2 * math.pi * i / 24)) for i in range(24)] for y, r in plug_specs]
    loft_rings(bm_core, plug_rings, closed_ring=True, cap_start=True, cap_end=True)
    objs.append(finalize_bm(bm_core, f"Engine_CoreExhaust_{tag}", col, mats["exhaust_core"], smooth=True, sharp_angle_deg=45.0, uv_scale=2.0))

    # 6. Movable Turbofan Rotor (`fan_L/R` under `pivot_fan_L/R` — Spinner + 18 Wide-Chord Swept Carbon Blades!)
    bm_fan = bmesh.new()
    # Conical turbofan nose spinner
    sp_specs = [(y_fan - 0.12, 0.34), (y_fan + 0.14, 0.31), (y_fan + 0.42, 0.20), (y_fan + 0.62, 0.07), (y_fan + 0.68, 0.015)]
    sp_rings = [[(ex + r * math.cos(2 * math.pi * i / 24), y, ez + r * math.sin(2 * math.pi * i / 24)) for i in range(24)] for y, r in sp_specs]
    loft_rings(bm_fan, sp_rings, closed_ring=True, cap_start=True, cap_end=True)

    # 18 wide-chord swept twisted carbon fan blades (lean quad count: 5 span x 10 profile -> ~1,440 tris per engine!)
    n_blades = P["engine_fan_blades"]
    for bi in range(n_blades):
        az = 2.0 * math.pi * bi / n_blades
        rot_y = Matrix.Rotation(az, 4, "Y")
        b_rings = []
        for s in range(5):
            t = s / 4.0
            r = 0.29 + t * (r_fan - 0.30)
            chord = 0.24 + 0.16 * math.sin(math.pi * (0.20 + 0.65 * t))
            thick = 0.022 * (1.0 - 0.45 * t)
            pitch = math.radians(52.0 - 30.0 * t)
            sweep = 0.055 * math.sin(math.pi * t) - 0.045 * (t ** 2)
            ring = []
            for i in range(10):
                a = 2.0 * math.pi * i / 10
                c_pos = 0.5 * chord * math.cos(a)
                t_pos = 0.5 * thick * math.sin(a)
                lx = sweep + c_pos * math.cos(pitch) - t_pos * math.sin(pitch)
                ly = c_pos * math.sin(pitch) + t_pos * math.cos(pitch)
                wpt = rot_y @ Vector((lx, ly, r))
                ring.append((ex + wpt.x, y_fan + wpt.y, ez + wpt.z))
            b_rings.append(ring)
        loft_rings(bm_fan, b_rings, closed_ring=True, cap_start=True, cap_end=True)

    obj_fan = finalize_bm(bm_fan, f"fan_{tag}", col, mats["carbon"], smooth=True, sharp_angle_deg=48.0, uv_scale=2.5)
    piv_fan = rebase_object_to_frame(obj_fan, (ex, y_fan, ez), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), col=col, pivot_name=f"pivot_fan_{tag}")
    objs.extend([piv_fan, obj_fan])

    # 7. Sculpted Aerodynamic Engine Pylon blending cleanly from nacelle crown into swept wing underside!
    bm_pyl = bmesh.new()
    y_w_le, c_w, z_w, _, _ = wing_planform_at(P["engine_x"])
    pyl_specs = [
        (ez + 0.85, y_in - 1.15, y_core + 0.25, 0.24),
        (ez + 1.18, y_in - 1.25, y_core - 0.05, 0.22),
        (z_w - 0.15, y_w_le + 0.12, y_w_le - 0.85 * c_w, 0.20),
        (z_w + 0.12, y_w_le - 0.10, y_w_le - 0.78 * c_w, 0.16),
    ]
    pyl_rings = []
    for zp, yf, ya, hw in pyl_specs:
        yc, hc = 0.5 * (yf + ya), 0.5 * (yf - ya)
        ring = []
        for i in range(16):
            a = 2.0 * math.pi * i / 16
            ring.append((ex + hw * math.sin(a), yc + hc * math.cos(a), zp))
        pyl_rings.append(ring)
    loft_rings(bm_pyl, pyl_rings, closed_ring=True, cap_start=True, cap_end=True)
    objs.append(finalize_bm(bm_pyl, f"Engine_Pylon_{tag}", col, mats["pearl_white"], smooth=True, sharp_angle_deg=44.0, uv_scale=0.8))

    return objs


def _build_dual_wheel_bogie(name: str, pivot_name: str, center: tuple[float, float, float], radius: float, width: float, half_spacing: float, col: bpy.types.Collection, mats: dict, parent_strut: bpy.types.Object) -> list[bpy.types.Object]:
    """True-round dual-wheel aircraft bogie (2 vulcanized tires + 2 alloy rims + axle) parented cleanly under its gear strut!"""
    cx, cy, cz = center
    r_rim = radius * 0.48
    r_tube = 0.5 * (radius - r_rim)
    r_maj = r_rim + r_tube
    hw = 0.5 * width

    bm_tires = bmesh.new()
    bm_rims = bmesh.new()
    n_u, n_v = 36, 18
    for w_side in (-1.0, 1.0):
        wx = cx + w_side * half_spacing
        rings = []
        for i in range(n_u):
            phi = 2.0 * math.pi * i / n_u
            cp, sp = math.cos(phi), math.sin(phi)
            ring = []
            for j in range(n_v):
                th = 2.0 * math.pi * j / n_v
                ct, st = math.cos(th), math.sin(th)
                rad = r_maj + r_tube * math.copysign(abs(ct) ** 0.85, ct)
                ax = hw * math.copysign(abs(st) ** 0.82, st)
                ring.append((wx + ax, cy + rad * cp, cz + rad * sp))
            rings.append(ring)
        rings.append(rings[0])
        loft_rings(bm_tires, rings, closed_ring=True, cap_start=False, cap_end=False, uv_u_vals=[i / n_u for i in range(n_u + 1)])

        rim_rings = [
            [(wx + rx, cy + rr * math.cos(2 * math.pi * i / 20), cz + rr * math.sin(2 * math.pi * i / 20)) for i in range(20)]
            for rx, rr in [(-hw * 0.76, r_rim * 0.96), (-hw * 0.55, r_rim * 1.02), (-hw * 0.22, r_rim * 0.58), (hw * 0.22, r_rim * 0.58), (hw * 0.55, r_rim * 1.02), (hw * 0.76, r_rim * 0.96)]
        ]
        loft_rings(bm_rims, rim_rings, closed_ring=True, cap_start=True, cap_end=True)

    # Axle bar tying twin hubs
    build_bishop_pipe(bm_rims, [(cx - half_spacing, cy, cz), (cx + half_spacing, cy, cz)], radii=radius * 0.14, segments=12)

    obj_tires = finalize_bm(bm_tires, name, col, mats["tire"], smooth=True, sharp_angle_deg=50.0, uv_scale=None)
    piv_w = rebase_object_to_frame(obj_tires, center, (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), col=col, pivot_name=pivot_name)

    obj_rims = finalize_bm(bm_rims, f"{name}_Rims", col, mats["gear_grey"], smooth=True, sharp_angle_deg=40.0)
    rebase_object_to_frame(obj_rims, center)
    obj_rims.parent = obj_tires
    obj_rims.location = (0.0, 0.0, 0.0)

    # Parent wheel pivot under the retractable gear strut preserving world position cleanly!
    piv_w.parent = parent_strut
    piv_w.matrix_parent_inverse = parent_strut.matrix_world.inverted()
    return [piv_w, obj_tires, obj_rims]


def _build_landing_gear_and_doors(col: bpy.types.Collection, mats: dict) -> list[bpy.types.Object]:
    objs = []

    # --- 1. RETRACTABLE NOSE LANDING GEAR (`gear_nose` under `pivot_gear_nose`) ---
    nw = nose_wheel_center()
    y_ng, z_npiv = nw[1], P["nose_gear_pivot_z"]
    bm_ng = bmesh.new()
    bm_ng_chr = bmesh.new()
    # Main upper shock strut cylinder
    build_bishop_pipe(bm_ng, [(0.0, y_ng, z_npiv), (0.0, y_ng, nw[2] + 0.85)], radii=0.095, segments=18)
    # Forward drag stay brace + steering actuator collar
    build_bishop_pipe(bm_ng, [(0.0, y_ng + 0.65, z_npiv + 0.05), (0.0, y_ng + 0.06, nw[2] + 1.05)], radii=0.042, segments=12)
    # Mirror-chrome lower oleo piston descending to nose axle
    build_bishop_pipe(bm_ng_chr, [(0.0, y_ng, nw[2] + 0.88), (0.0, y_ng, nw[2])], radii=0.068, segments=16)
    # Articulated aft scissor torque links
    build_bishop_pipe(bm_ng, [(0.0, y_ng - 0.06, nw[2] + 0.86), (0.0, y_ng - 0.28, nw[2] + 0.56), (0.0, y_ng - 0.05, nw[2] + 0.22)], radii=0.024, segments=10)
    # Nose gear twin taxi light bar
    build_bishop_pipe(bm_ng, [(-0.14, y_ng + 0.12, nw[2] + 0.88), (0.14, y_ng + 0.12, nw[2] + 0.88)], radii=0.032, segments=10)

    obj_ng = finalize_bm(bm_ng, "gear_nose", col, mats["gear_grey"], smooth=True, sharp_angle_deg=44.0)
    piv_ng = rebase_object_to_frame(obj_ng, (0.0, y_ng, z_npiv), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), col=col, pivot_name="pivot_gear_nose")
    obj_ng_chr = finalize_bm(bm_ng_chr, "GearNose_ChromeOleo", col, mats["chrome"], smooth=True, sharp_angle_deg=45.0)
    rebase_object_to_frame(obj_ng_chr, (0.0, y_ng, z_npiv))
    obj_ng_chr.parent = obj_ng
    obj_ng_chr.location = (0.0, 0.0, 0.0)
    objs.extend([piv_ng, obj_ng, obj_ng_chr])
    objs.extend(_build_dual_wheel_bogie("wheel_nose", "pivot_wheel_nose", nw, P["nose_tire_radius"], P["nose_tire_width"], P["nose_wheel_half_spacing"], col, mats, obj_ng))

    # Hinged Nose Gear Doors (`gear_door_nose_L/R` under `pivot_gear_door_nose_L/R`)
    for side, tag in ((-1.0, "L"), (1.0, "R")):
        bm_d = bmesh.new()
        z_db = fuselage_z_bot_at(y_ng)
        add_beveled_box(bm_d, (side * 0.44, y_ng + 0.35, z_db - 0.24), (0.04, 1.85, 0.48), bevel=0.008, segments=1)
        obj_d = finalize_bm(bm_d, f"gear_door_nose_{tag}", col, mats["pearl_white"], smooth=True, sharp_angle_deg=38.0)
        piv_d = rebase_object_to_frame(obj_d, (side * 0.44, y_ng + 0.35, z_db - 0.02), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), col=col, pivot_name=f"pivot_gear_door_nose_{tag}")
        objs.extend([piv_d, obj_d])

    # --- 2. RETRACTABLE MAIN LANDING GEAR (`gear_main_L/R` under `pivot_gear_main_L/R`) ---
    for side, tag in ((-1.0, "L"), (1.0, "R")):
        mw = main_wheel_center(side)
        mx, my, mz = mw
        z_mpiv = P["main_gear_pivot_z"]
        bm_mg = bmesh.new()
        bm_mg_chr = bmesh.new()
        # Main heavy forged oleo housing strut
        build_bishop_pipe(bm_mg, [(mx, my, z_mpiv), (mx, my, mz + 0.95)], radii=[0.145, 0.132], segments=18)
        # Inboard folding side-stay brace angling up to rear spar / wing-box
        build_bishop_pipe(bm_mg, [(mx - side * 1.45, my + 0.18, z_mpiv - 0.08), (mx - side * 0.12, my + 0.04, mz + 1.05)], radii=0.058, segments=12)
        build_bishop_pipe(bm_mg, [(mx - side * 0.85, my + 0.12, z_mpiv - 0.55), (mx - side * 0.12, my + 0.04, z_mpiv - 0.18)], radii=0.042, segments=10)
        # Mirror-chrome lower shock piston
        build_bishop_pipe(bm_mg_chr, [(mx, my, mz + 1.02), (mx, my, mz)], radii=0.098, segments=16)
        # Heavy aft scissor torque links
        build_bishop_pipe(bm_mg, [(mx, my - 0.10, mz + 1.02), (mx, my - 0.42, mz + 0.58), (mx, my - 0.08, mz + 0.16)], radii=0.032, segments=10)
        # Outer strut-mounted fairing door
        add_beveled_box(bm_mg, (mx + side * 0.18, my, 0.5 * (z_mpiv + mz + 0.90)), (0.04, 0.52, 1.25), bevel=0.008, segments=1)

        obj_mg = finalize_bm(bm_mg, f"gear_main_{tag}", col, mats["gear_grey"], smooth=True, sharp_angle_deg=44.0)
        # Main gear retracts inward around local Y axis (Three.js rotation.z!)
        piv_mg = rebase_object_to_frame(obj_mg, (mx, my, z_mpiv), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), col=col, pivot_name=f"pivot_gear_main_{tag}")
        obj_mg_chr = finalize_bm(bm_mg_chr, f"GearMain_ChromeOleo_{tag}", col, mats["chrome"], smooth=True, sharp_angle_deg=45.0)
        rebase_object_to_frame(obj_mg_chr, (mx, my, z_mpiv))
        obj_mg_chr.parent = obj_mg
        obj_mg_chr.location = (0.0, 0.0, 0.0)
        objs.extend([piv_mg, obj_mg, obj_mg_chr])
        objs.extend(_build_dual_wheel_bogie(f"wheel_main_{tag}", f"pivot_wheel_main_{tag}", mw, P["main_tire_radius"], P["main_tire_width"], P["main_wheel_half_spacing"], col, mats, obj_mg))

        # Hinged Main Belly Gear Well Doors (`gear_door_main_L/R` under `pivot_gear_door_main_L/R`)
        bm_md = bmesh.new()
        z_md = -2.26
        add_beveled_box(bm_md, (side * 0.85, my, z_md - 0.36), (0.045, 1.75, 0.72), bevel=0.008, segments=1)
        obj_md = finalize_bm(bm_md, f"gear_door_main_{tag}", col, mats["pearl_white"], smooth=True, sharp_angle_deg=38.0)
        piv_md = rebase_object_to_frame(obj_md, (side * 0.85, my, z_md), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), col=col, pivot_name=f"pivot_gear_door_main_{tag}")
        objs.extend([piv_md, obj_md])

    return objs


def build_engines_gear(mats: dict) -> list[bpy.types.Object]:
    col = ensure_collection("03_Engines_LandingGear")
    objs: list[bpy.types.Object] = []
    for side, tag in ((-1.0, "L"), (1.0, "R")):
        objs.extend(_build_single_turbofan(side, tag, col, mats))
    objs.extend(_build_landing_gear_and_doors(col, mats))
    return objs
