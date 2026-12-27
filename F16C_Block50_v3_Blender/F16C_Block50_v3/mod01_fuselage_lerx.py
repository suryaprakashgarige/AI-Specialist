"""
mod01_fuselage_lerx.py — Blended wing-body fuselage, dielectric radome + pitot,
LERX forebody strakes, MCID "Big Mouth" chin intake with splitter & deep fan duct,
cockpit opening recess, dorsal spine, Vulcan gun port, IFF blades, ventral fins,
and arresting tailhook.
"""
from __future__ import annotations

import math
import bmesh
import bpy

import params as P
from blender_core import (
    create_pivot_empty,
    ensure_collection,
    finalize_bm,
    group_with_origin,
    make_box,
    make_loft_object,
    make_tube_segment,
)


def _fuselage_ring(y: float, n_ring: int = 36, open_cockpit: bool = False) -> list[tuple[float, float, float]]:
    """
    Generate an ordered closed cross-section ring at longitudinal station y,
    incorporating the signature F-16 blended fuselage + LERX wing-root chines.
    When open_cockpit=True inside the cockpit Y-range, lowers the top crown cleanly
    into the recessed cockpit tub sill so the canopy interior is 100% unobstructed.
    """
    wc, wl, zt, zb = P.fuselage_envelope_at(y)
    z_mid = 0.5 * (zt + zb)
    z_wing = P.PARAMS["wing_z_root"]
    lerx_blend = max(0.0, (wl - wc) / max(wl, 1e-6))

    in_cockpit = (
        open_cockpit
        and (P.PARAMS["y_cockpit_rear"] <= y <= P.PARAMS["y_cockpit_front"])
    )
    canopy_hw, canopy_sill, _ = P.canopy_arch_at_y(y)

    pts: list[tuple[float, float, float]] = []
    for i in range(n_ring):
        # Angle theta around cross-section: 0 = top centerline, pi/2 = starboard chine, pi = bottom
        theta = 2.0 * math.pi * i / n_ring
        st = math.sin(theta)
        ct = math.cos(theta)

        # Base elliptic fuselage core
        x_core = wc * st
        z_core = z_mid + (zt - z_mid) * ct if ct >= 0.0 else z_mid + (z_mid - zb) * ct

        # Add blended LERX chine bulge concentrated near equator (|sin(theta)| -> 1)
        chine_weight = (abs(st) ** 3.2) * (1.0 - 0.35 * max(0.0, -ct))
        x = x_core + math.copysign((wl - wc) * chine_weight, st) if abs(st) > 1e-6 else 0.0
        # Pull outer LERX chine toward wing mean Z plane
        z = z_core + (z_wing - z_core) * (lerx_blend * (abs(st) ** 4.0) * 0.85)

        # Carve recessed cockpit sill cleanly so interior is never obstructed by solid shell
        if in_cockpit and ct > 0.25 and abs(x) < canopy_hw * 0.94:
            # Drop upper deck inside cockpit opening down to cockpit floor/sill wall
            u_in = abs(x) / max(canopy_hw * 0.94, 1e-6)
            floor_z = P.PARAMS["seat_z_floor"] - 0.04
            z = floor_z + (canopy_sill - floor_z) * (u_in ** 3.0)

        pts.append((x, y, z))
    return pts


def build_fuselage_lerx(mats: dict[str, bpy.types.Material]) -> dict[str, bpy.types.Object]:
    col = ensure_collection("01_Fuselage_LERX")
    uv_s = P.PARAMS["exterior_uv_scale"]
    refs: dict[str, bpy.types.Object] = {}

    # 1. Dielectric Nose Radome (y_radome_tip -> y_radome_base)
    y_rad_stations = [6.995, 6.86, 6.65, 6.35, 6.00, 5.55, 5.050]
    rad_rings = [_fuselage_ring(y, n_ring=32, open_cockpit=False) for y in y_rad_stations]
    refs["Radome"] = make_loft_object(
        "F16_Radome", rad_rings, col, mats["radome"], cap_start=True, cap_end=False, smooth=True, uv_scale=uv_s
    )

    # Nose Pitot Probe (reaches exact Y = +7.515 -> total length 15.030 m!)
    z_nose = P.PARAMS["z_nose_tip"]
    refs["Nose_Pitot"] = make_tube_segment(
        "F16_Nose_Pitot",
        (0.0, P.PARAMS["y_radome_tip"] - 0.03, z_nose),
        (0.0, P.PARAMS["y_pitot_tip"], z_nose),
        0.016,
        0.004,
        col,
        mats["chrome"],
        segments=14,
    )

    # 4 Radome Lightning Diverter Strips (surface-evaluated onto radome envelope)
    for idx, ang_deg in enumerate((45.0, 135.0, 225.0, 315.0)):
        ang = math.radians(ang_deg)
        y0, y1 = 6.72, 5.15
        wc0, _, zt0, zb0 = P.fuselage_envelope_at(y0)
        wc1, _, zt1, zb1 = P.fuselage_envelope_at(y1)
        p0 = (wc0 * math.sin(ang), y0, 0.5 * (zt0 + zb0) + 0.5 * (zt0 - zb0) * math.cos(ang))
        p1 = (wc1 * math.sin(ang), y1, 0.5 * (zt1 + zb1) + 0.5 * (zt1 - zb1) * math.cos(ang))
        make_tube_segment(f"F16_Radome_Diverter_{idx+1}", p0, p1, 0.004, 0.005, col, mats["metal_alu"], segments=8)

    # 2. Main Blended Fuselage & LERX Strakes (with recessed open cockpit bay)
    y_fuse_stations = [
        5.050, 4.760, 4.680, 4.300, 3.800, 3.300, 2.750, 2.220, 2.080,
        1.550, 0.900, 0.200, -0.600, -1.500, -2.400, -3.250, -4.100, -4.950, -5.750, -6.380
    ]
    fuse_rings = [_fuselage_ring(y, n_ring=36, open_cockpit=True) for y in y_fuse_stations]
    refs["Fuselage_Main"] = make_loft_object(
        "F16_Fuselage_LERX", fuse_rings, col, mats["upper"], cap_start=False, cap_end=True, smooth=True, uv_scale=uv_s
    )

    # 3. Dorsal Avionics & UARRSI Refueling Spine (from rear of canopy to vertical fin base)
    spine_ys = [2.10, 1.50, 0.50, -0.70, -2.00, -3.15, -3.45]
    spine_rings = []
    for y in spine_ys:
        zt = P.fuselage_surface_z_top(y, 0.0)
        t = (2.10 - y) / (2.10 - (-3.45))
        hw = 0.24 - 0.075 * t
        hh = 0.21 + 0.08 * max(0.0, (t - 0.72) / 0.28)
        ring = [
            (-hw, y, zt - 0.05),
            (-hw * 0.72, y, zt + hh * 0.80),
            (0.0, y, zt + hh),
            (hw * 0.72, y, zt + hh * 0.80),
            (hw, y, zt - 0.05),
        ]
        spine_rings.append(ring)
    refs["Dorsal_Spine"] = make_loft_object(
        "F16_Dorsal_Spine", spine_rings, col, mats["upper"], cap_start=True, cap_end=True, smooth=True, uv_scale=uv_s
    )

    # Aerial Refueling Receptacle (UARRSI) flush plate atop dorsal spine
    y_uarrsi = 0.85
    z_uarrsi = P.fuselage_surface_z_top(y_uarrsi, 0.0) + 0.19
    make_box("F16_UARRSI_Door", (0.0, y_uarrsi, z_uarrsi), (0.24, 0.52, 0.024), col, mats["dark_trim"], bevel=0.004)

    # 4. MCID "Big Mouth" Chin Air Intake + Boundary-Layer Diverter + Deep Fan Duct
    y_in_stations = [2.820, 2.650, 2.350, 1.900, 1.350, 0.750, 0.150, -0.350]
    cant_tan = math.tan(math.radians(P.PARAMS["intake_lip_cant_deg"]))
    outer_rings = []
    for y in y_in_stations:
        hw, zt, zb = P.intake_profile_at_y(y)
        zc = 0.5 * (zt + zb)
        rz = 0.5 * (zt - zb)
        ring = []
        n_seg = 28
        for i in range(n_seg):
            ang = 2.0 * math.pi * i / n_seg
            # Smiling D-shape / superellipse characteristic of F-16 MCID inlet
            sx = math.sin(ang)
            cz = math.cos(ang)
            px = hw * math.copysign(abs(sx) ** 0.82, sx)
            pz = zc + rz * math.copysign(abs(cz) ** 0.88, cz)
            # Apply lip cant only near intake mouth
            lip_w = max(0.0, 1.0 - (2.820 - y) / 0.65)
            py = y + (pz - zc) * cant_tan * lip_w
            ring.append((px, py, pz))
        outer_rings.append(ring)

    refs["Chin_Intake_Cowl"] = make_loft_object(
        "F16_MCID_Chin_Intake", outer_rings, col, mats["lower"], cap_start=False, cap_end=True, smooth=True, uv_scale=uv_s
    )

    # Deep recessed inner intake duct wall + compressor fan face (prevents daylight hole)
    w_lip, zt_lip, zb_lip = P.intake_profile_at_y(2.820)
    wt = P.PARAMS["intake_wall_thick"]
    duct_ys = [2.820, 2.550, 2.100, 1.400, 0.550]
    duct_rings = []
    for idx_d, yd in enumerate(duct_ys):
        t = idx_d / (len(duct_ys) - 1)
        hw = (w_lip - wt) * (1.0 - 0.18 * t)
        zt = (zt_lip - wt) + 0.14 * t
        zb = (zb_lip + wt) + 0.24 * t
        zc = 0.5 * (zt + zb)
        rz = 0.5 * (zt - zb)
        ring = []
        for i in range(28):
            ang = 2.0 * math.pi * i / 28
            sx, cz = math.sin(ang), math.cos(ang)
            px = hw * math.copysign(abs(sx) ** 0.84, sx)
            pz = zc + rz * math.copysign(abs(cz) ** 0.88, cz)
            lip_w = 1.0 if idx_d == 0 else 0.0
            py = yd + (pz - zc) * cant_tan * lip_w
            ring.append((px, py, pz))
        duct_rings.append(ring)
    refs["Intake_Duct_Interior"] = make_loft_object(
        "F16_Intake_Duct_Interior", duct_rings, col, mats["intake_dark"], cap_start=False, cap_end=True, smooth=True
    )

    # Boundary-layer splitter strut connecting intake upper lip cleanly to fuselage belly
    y_div = 2.62
    z_belly_div = P.fuselage_surface_z_bot(y_div, 0.0)
    _, zt_div, _ = P.intake_profile_at_y(y_div)
    make_box(
        "F16_Intake_Splitter_Post",
        (0.0, y_div - 0.18, 0.5 * (z_belly_div + zt_div)),
        (0.24, 0.42, max(0.04, z_belly_div - zt_div + 0.04)),
        col,
        mats["dark_trim"],
    )

    # 5. M61A1 20mm Vulcan Cannon Port Fairing (Port LERX strake, X < 0)
    y_gun = 2.90
    x_gun = -0.86
    z_gun = P.fuselage_surface_z_top(y_gun, x_gun) + 0.035
    make_tube_segment(
        "F16_M61A1_Vulcan_Fairing",
        (x_gun, y_gun - 0.65, z_gun - 0.01),
        (x_gun, y_gun + 0.28, z_gun + 0.005),
        0.075,
        0.042,
        col,
        mats["dark_trim"],
        segments=14,
    )

    # 6. Four IFF "Bird-Slicer" AIFF Interrogator Blades forward of cockpit
    y_iff = 4.92
    for i, x_off in enumerate((-0.18, -0.06, 0.06, 0.18)):
        z_s = P.fuselage_surface_z_top(y_iff, x_off)
        make_box(
            f"F16_IFF_Blade_{i+1}",
            (x_off, y_iff, z_s + 0.042),
            (0.010, 0.145, 0.095),
            col,
            mats["dark_trim"],
            rot_euler=(math.radians(-14.0), 0.0, 0.0),
        )

    # 7. Twin Ventral Stability Fins (Canted outward 15 deg, evaluated on lower belly)
    cant_rad = math.radians(P.PARAMS["vfin_cant_deg"])
    yf_vf = P.PARAMS["vfin_y_front"]
    yr_vf = P.PARAMS["vfin_y_rear"]
    span_vf = P.PARAMS["vfin_span"]
    xr_vf = P.PARAMS["vfin_x_root"]
    for side, tag in ((-1.0, "L"), (1.0, "R")):
        z_root_f = P.fuselage_surface_z_bot(yf_vf, side * xr_vf) + 0.02
        z_root_r = P.fuselage_surface_z_bot(yr_vf, side * xr_vf) + 0.02
        dx_tip = side * span_vf * math.sin(cant_rad)
        dz_tip = -span_vf * math.cos(cant_rad)
        t_h = 0.018
        r0 = [
            (side * xr_vf - t_h, yf_vf, z_root_f),
            (side * xr_vf + t_h, yf_vf, z_root_f),
            (side * xr_vf + t_h, yr_vf, z_root_r),
            (side * xr_vf - t_h, yr_vf, z_root_r),
        ]
        r1 = [
            (side * xr_vf + dx_tip - 0.5 * t_h, yf_vf - 0.55, z_root_f + dz_tip),
            (side * xr_vf + dx_tip + 0.5 * t_h, yf_vf - 0.55, z_root_f + dz_tip),
            (side * xr_vf + dx_tip + 0.5 * t_h, yf_vf - 0.55 - P.PARAMS["vfin_tip_chord"], z_root_r + dz_tip),
            (side * xr_vf + dx_tip - 0.5 * t_h, yf_vf - 0.55 - P.PARAMS["vfin_tip_chord"], z_root_r + dz_tip),
        ]
        make_loft_object(
            f"F16_Ventral_Fin_{tag}", [r0, r1], col, mats["lower"], cap_start=True, cap_end=True, smooth=False, uv_scale=uv_s
        )

    # 8. Runway Arresting Tailhook under Tailhook_Pivot
    y_th = P.PARAMS["tailhook_y_hinge"]
    z_th = P.fuselage_surface_z_bot(y_th, 0.0) - 0.03
    th_pivot = create_pivot_empty("Tailhook_Pivot", (0.0, y_th, z_th), col, size=0.20)
    th_shaft = make_tube_segment(
        "F16_Tailhook_Shaft",
        (0.0, y_th, z_th),
        (0.0, y_th - P.PARAMS["tailhook_len"], z_th + 0.04),
        0.026,
        0.020,
        col,
        mats["dark_trim"],
        segments=12,
    )
    th_shoe = make_box(
        "F16_Tailhook_Shoe",
        (0.0, y_th - P.PARAMS["tailhook_len"] - 0.04, z_th + 0.02),
        (0.09, 0.14, 0.08),
        col,
        mats["metal_alu"],
        bevel=0.01,
    )
    group_with_origin(th_pivot, [th_shaft, th_shoe])
    refs["Tailhook_Pivot"] = th_pivot

    return refs
