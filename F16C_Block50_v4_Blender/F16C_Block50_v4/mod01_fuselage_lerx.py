"""
mod01_fuselage_lerx.py — High-LOD F-16C Block 50 blended wing-body fuselage:
  - 64-segment cross-sections with slender core, concave S-blend, razor LERX chines
  - Authentic single-seat sleek turtledeck (NO F-16D boxy dorsal spine!)
  - Planar aircraft-space UV projection synced to 2K USAF camo/panel/soot atlas
  - 48-segment MCID "Big Mouth" chin intake + rounded lip + 28-blade F110 fan face
  - Recessed 6-barrel M61A1 20mm Vulcan gun port, 4 IFF bird-slicers, wheel wells
  - Symmetric airfoil 15-deg canted ventral stability fins & arresting tailhook
"""
from __future__ import annotations

import math
import bpy

import params as P
from blender_core import (
    create_pivot_empty,
    ensure_collection,
    group_with_origin,
    make_box,
    make_loft_object,
    make_tube_segment,
)


def _fuselage_ring(y: float, n_ring: int = 64, open_cockpit: bool = False) -> list[tuple[float, float, float]]:
    """
    Generate a high-resolution closed cross-section ring at station Y with
    authentic F-16C slender fuselage core + razor-edged concave-blended LERX
    strakes + sleek turtledeck aft of the cockpit.
    """
    wc, wl, zt, zb = P.fuselage_envelope_at(y)
    z_mid = 0.5 * (zt + zb)
    z_wing = P.PARAMS["wing_z_root"]
    lerx_w = max(0.0, wl - wc)
    lerx_frac = lerx_w / max(wl, 1e-6)

    # Subtle sleek turtledeck hump right behind the canopy (Y in [-2.80, 1.95])
    td_extra = 0.0
    if -2.95 <= y <= 2.02:
        t_td = (2.02 - y) / (2.02 - (-2.95))
        # Peaks right behind canopy sill and tapers gracefully down to fin root
        td_extra = 0.14 * ((1.0 - t_td) ** 1.35) * math.sin(min(1.0, t_td * 6.5) * 0.5 * math.pi)

    in_cockpit = open_cockpit and (P.PARAMS["y_cockpit_rear"] <= y <= P.PARAMS["y_cockpit_front"])
    canopy_hw, canopy_sill, _ = P.canopy_arch_at_y(y)

    pts: list[tuple[float, float, float]] = []
    for i in range(n_ring):
        theta = 2.0 * math.pi * i / n_ring
        st = math.sin(theta)
        ct = math.cos(theta)

        # Slender fuselage core ellipse + graceful turtledeck crest near top (ct > 0.55)
        x_core = wc * st
        if ct >= 0.0:
            td_bump = td_extra * (max(0.0, ct) ** 4.0)
            z_core = z_mid + (zt - z_mid) * (ct ** 0.92) + td_bump
        else:
            z_core = z_mid - (z_mid - zb) * ((-ct) ** 0.96)

        # Sharp knife-edge LERX strake flare concentrated tightly around equator!
        # Using a sharper exponent produces the real Viper concave shoulder blend
        # instead of a bloated oval sausage.
        chine_weight = (abs(st) ** 4.8) * (1.0 - 0.25 * max(0.0, -ct))
        x = x_core + (math.copysign(lerx_w * chine_weight, st) if abs(st) > 1e-6 else 0.0)
        z = z_core + (z_wing - z_core) * (lerx_frac * (abs(st) ** 5.2) * 0.94)

        # Clean cockpit bay recess hugging the bubble canopy sill
        if in_cockpit and ct > 0.22 and abs(x) < canopy_hw * 0.95:
            u_in = abs(x) / max(canopy_hw * 0.95, 1e-6)
            floor_z = P.PARAMS["seat_z_floor"] - 0.05
            z = floor_z + (canopy_sill - floor_z) * (u_in ** 3.6)

        pts.append((x, y, z))
    return pts


def build_fuselage_lerx(mats: dict[str, bpy.types.Material]) -> dict[str, bpy.types.Object]:
    col = ensure_collection("01_Fuselage_LERX")
    uv_s = P.PARAMS["exterior_uv_scale"]
    refs: dict[str, bpy.types.Object] = {}

    # 1. Sleek Dielectric Ogive Nose Radome (6.995 -> 5.180)
    y_rad_stations = [6.995, 6.91, 6.76, 6.54, 6.26, 5.92, 5.56, 5.180]
    rad_rings = [_fuselage_ring(y, n_ring=48, open_cockpit=False) for y in y_rad_stations]
    refs["Radome"] = make_loft_object(
        "F16_Radome", rad_rings, col, mats["radome"], cap_start=True, cap_end=False, smooth=True, uv_scale=uv_s
    )

    # Machined metallic radome bulkhead ring + Pitot Probe (exact Y = +7.515)
    z_nose = P.PARAMS["z_nose_tip"]
    refs["Nose_Pitot"] = make_tube_segment(
        "F16_Nose_Pitot",
        (0.0, P.PARAMS["y_radome_tip"] - 0.04, z_nose),
        (0.0, P.PARAMS["y_pitot_tip"], z_nose),
        0.015,
        0.0035,
        col,
        mats["chrome"],
        segments=16,
    )
    # 6 Radome Lightning Diverter Strips
    for idx, ang_deg in enumerate((30.0, 90.0, 150.0, 210.0, 270.0, 330.0)):
        ang = math.radians(ang_deg)
        y0, y1 = 6.78, 5.22
        wc0, _, zt0, zb0 = P.fuselage_envelope_at(y0)
        wc1, _, zt1, zb1 = P.fuselage_envelope_at(y1)
        p0 = (wc0 * math.sin(ang), y0, 0.5 * (zt0 + zb0) + 0.5 * (zt0 - zb0) * math.cos(ang))
        p1 = (wc1 * math.sin(ang), y1, 0.5 * (zt1 + zb1) + 0.5 * (zt1 - zb1) * math.cos(ang))
        make_tube_segment(f"F16_Radome_Diverter_{idx+1}", p0, p1, 0.0035, 0.0045, col, mats["metal_alu"], segments=8)

    # 2. High-LOD Blended Wing-Body Fuselage & Razor LERX (Planar Top UV -> 2K Camo/Panel Atlas!)
    y_fuse_stations = [
        5.180, 5.020, 4.880, 4.680, 4.420, 4.100, 3.750, 3.380, 3.000, 2.620,
        2.250, 1.950, 1.650, 1.250, 0.750, 0.200, -0.450, -1.100, -1.750, -2.400,
        -2.950, -3.400, -3.950, -4.550, -5.150, -5.680, -6.080, -6.340,
    ]
    fuse_rings = [_fuselage_ring(y, n_ring=64, open_cockpit=True) for y in y_fuse_stations]
    refs["Fuselage_Main"] = make_loft_object(
        "F16_Fuselage_LERX",
        fuse_rings,
        col,
        mats["upper"],
        cap_start=False,
        cap_end=True,
        smooth=True,
        uv_mode="top",
    )

    # Flush UARRSI Aerial Refueling Door seated cleanly on sleek turtledeck (NO boxy spine!)
    y_uarrsi = 0.85
    z_uarrsi = P.fuselage_surface_z_top(y_uarrsi, 0.0) + 0.075
    make_box("F16_UARRSI_Door", (0.0, y_uarrsi, z_uarrsi), (0.21, 0.48, 0.014), col, mats["dark_trim"], bevel=0.004)

    # 3. High-LOD MCID "Big Mouth" Chin Air Intake + Rounded Lip + Deep Duct + 28-Blade Fan
    y_in_stations = [2.860, 2.810, 2.700, 2.480, 2.150, 1.720, 1.220, 0.680, 0.120, -0.450]
    cant_tan = math.tan(math.radians(P.PARAMS["intake_lip_cant_deg"]))
    n_in = 48
    outer_rings = []
    for idx_i, y in enumerate(y_in_stations):
        hw, zt, zb = P.intake_profile_at_y(y)
        zc = 0.5 * (zt + zb)
        rz = 0.5 * (zt - zb)
        # Subtle aerodynamic lip rounding at very front edge
        lip_shrink = 0.965 if idx_i == 0 else 1.0
        ring = []
        for i in range(n_in):
            ang = 2.0 * math.pi * i / n_in
            sx, cz = math.sin(ang), math.cos(ang)
            px = hw * lip_shrink * math.copysign(abs(sx) ** 0.78, sx)
            pz = zc + rz * lip_shrink * math.copysign(abs(cz) ** 0.86, cz)
            lip_w = max(0.0, 1.0 - (2.860 - y) / 0.72)
            py = y + (pz - zc) * cant_tan * lip_w
            ring.append((px, py, pz))
        outer_rings.append(ring)
    refs["Chin_Intake_Cowl"] = make_loft_object(
        "F16_MCID_Chin_Intake", outer_rings, col, mats["lower"], cap_start=False, cap_end=True, smooth=True, uv_scale=uv_s
    )

    # Inner recessed intake throat (wraps lip cleanly -> deep dark duct -> compressor fan)
    w_lip, zt_lip, zb_lip = P.intake_profile_at_y(2.860)
    wt = P.PARAMS["intake_wall_thick"]
    duct_ys = [2.855, 2.740, 2.420, 1.920, 1.250, 0.480]
    duct_rings = []
    for idx_d, yd in enumerate(duct_ys):
        t = idx_d / (len(duct_ys) - 1)
        hw = (w_lip - wt) * (1.0 - 0.20 * t)
        zt = (zt_lip - wt) + 0.16 * t
        zb = (zb_lip + wt) + 0.26 * t
        zc = 0.5 * (zt + zb)
        rz = 0.5 * (zt - zb)
        ring = []
        for i in range(n_in):
            ang = 2.0 * math.pi * i / n_in
            sx, cz = math.sin(ang), math.cos(ang)
            px = hw * math.copysign(abs(sx) ** 0.80, sx)
            pz = zc + rz * math.copysign(abs(cz) ** 0.86, cz)
            lip_w = max(0.0, 1.0 - idx_d * 0.45)
            py = yd + (pz - zc) * cant_tan * lip_w
            ring.append((px, py, pz))
        duct_rings.append(ring)
    refs["Intake_Duct_Interior"] = make_loft_object(
        "F16_Intake_Duct_Interior", duct_rings, col, mats["intake_dark"], cap_start=False, cap_end=True, smooth=True
    )

    # Deep GE F110 Front Compressor Spinner & 24 Titanium Fan Blades inside duct!
    y_fan, z_fan = 0.62, 0.94
    make_tube_segment("F16_Fan_Spinner", (0.0, y_fan - 0.08, z_fan), (0.0, y_fan + 0.18, z_fan), 0.11, 0.015, col, mats["metal_alu"], segments=18)
    for kb in range(24):
        ang = 2.0 * math.pi * kb / 24
        bx = 0.24 * math.cos(ang)
        bz = z_fan + 0.21 * math.sin(ang)
        make_box(
            f"F16_Fan_Blade_{kb+1:02d}",
            (bx, y_fan, bz),
            (0.012, 0.09, 0.24),
            col,
            mats["metal_alu"],
            rot_euler=(math.radians(24.0), ang, 0.0),
        )

    # Boundary-layer diverter splitter strut + aerodynamic ramp wedge
    y_div = 2.66
    z_belly_div = P.fuselage_surface_z_bot(y_div, 0.0)
    _, zt_div, _ = P.intake_profile_at_y(y_div)
    make_box(
        "F16_Intake_Splitter_Post",
        (0.0, y_div - 0.16, 0.5 * (z_belly_div + zt_div)),
        (0.26, 0.44, max(0.04, z_belly_div - zt_div + 0.04)),
        col,
        mats["dark_trim"],
        bevel=0.008,
    )

    # 4. Recessed Dark Wheel-Well Cavities (anchors landing gear doors cleanly!)
    make_box("F16_NoseWheel_Well_Cavity", (0.0, 1.56, 0.72), (0.44, 0.88, 0.12), col, mats["intake_dark"])
    for side, tag in ((-1.0, "L"), (1.0, "R")):
        make_box(f"F16_MainWheel_Well_Cavity_{tag}", (side * 0.44, -2.02, 1.04), (0.46, 1.24, 0.16), col, mats["intake_dark"])

    # 5. M61A1 20mm Vulcan Cannon Sculpted Fairing + 6-Barrel Recessed Muzzle (Port LERX)
    y_gun = 2.95
    x_gun = -0.82
    z_gun = P.fuselage_surface_z_top(y_gun, x_gun) + 0.025
    make_tube_segment(
        "F16_M61A1_Vulcan_Fairing",
        (x_gun, y_gun - 0.72, z_gun - 0.012),
        (x_gun, y_gun + 0.24, z_gun + 0.004),
        0.072,
        0.042,
        col,
        mats["dark_trim"],
        segments=18,
    )
    make_tube_segment(
        "F16_M61A1_Muzzle_Recess",
        (x_gun, y_gun + 0.20, z_gun + 0.004),
        (x_gun, y_gun + 0.26, z_gun + 0.005),
        0.032,
        0.032,
        col,
        mats["intake_dark"],
        segments=14,
    )
    for bi in range(6):
        ba = 2.0 * math.pi * bi / 6
        make_tube_segment(
            f"F16_Vulcan_Barrel_{bi+1}",
            (x_gun + 0.016 * math.cos(ba), y_gun + 0.16, z_gun + 0.004 + 0.016 * math.sin(ba)),
            (x_gun + 0.016 * math.cos(ba), y_gun + 0.27, z_gun + 0.005 + 0.016 * math.sin(ba)),
            0.0045,
            0.0045,
            col,
            mats["nozzle_outer"],
            segments=8,
        )

    # 6. Four Crisp IFF "Bird-Slicer" AIFF Interrogator Blades forward of windscreen
    y_iff = 5.10
    for i, x_off in enumerate((-0.165, -0.055, 0.055, 0.165)):
        z_s = P.fuselage_surface_z_top(y_iff, x_off)
        make_box(
            f"F16_IFF_Blade_{i+1}",
            (x_off, y_iff, z_s + 0.038),
            (0.008, 0.135, 0.088),
            col,
            mats["dark_trim"],
            rot_euler=(math.radians(-16.0), 0.0, 0.0),
            bevel=0.002,
        )

    # 7. Twin Sleek Symmetric-Airfoil Ventral Stability Fins (15 deg outward cant)
    cant_rad = math.radians(P.PARAMS["vfin_cant_deg"])
    yf_vf = P.PARAMS["vfin_y_front"]
    yr_vf = P.PARAMS["vfin_y_rear"]
    span_vf = P.PARAMS["vfin_span"]
    xr_vf = P.PARAMS["vfin_x_root"]
    for side, tag in ((-1.0, "L"), (1.0, "R")):
        z_root_f = P.fuselage_surface_z_bot(yf_vf, side * xr_vf) + 0.025
        z_root_r = P.fuselage_surface_z_bot(yr_vf, side * xr_vf) + 0.025
        dx_tip = side * span_vf * math.sin(cant_rad)
        dz_tip = -span_vf * math.cos(cant_rad)
        ch_r = yf_vf - yr_vf
        ch_t = P.PARAMS["vfin_tip_chord"]
        # 8-point diamond/airfoil cross-section (sharp leading & trailing edges!)
        r0 = [
            (side * xr_vf, yf_vf, z_root_f),
            (side * xr_vf + 0.016, yf_vf - 0.30 * ch_r, 0.7 * z_root_f + 0.3 * z_root_r),
            (side * xr_vf + 0.014, yf_vf - 0.72 * ch_r, 0.28 * z_root_f + 0.72 * z_root_r),
            (side * xr_vf, yr_vf, z_root_r),
            (side * xr_vf - 0.014, yf_vf - 0.72 * ch_r, 0.28 * z_root_f + 0.72 * z_root_r),
            (side * xr_vf - 0.016, yf_vf - 0.30 * ch_r, 0.7 * z_root_f + 0.3 * z_root_r),
        ]
        yf_t = yf_vf - 0.48
        yr_t = yf_t - ch_t
        r1 = [
            (side * xr_vf + dx_tip, yf_t, z_root_f + dz_tip),
            (side * xr_vf + dx_tip + 0.008, yf_t - 0.30 * ch_t, 0.7 * z_root_f + 0.3 * z_root_r + dz_tip),
            (side * xr_vf + dx_tip + 0.007, yf_t - 0.72 * ch_t, 0.28 * z_root_f + 0.72 * z_root_r + dz_tip),
            (side * xr_vf + dx_tip, yr_t, z_root_r + dz_tip),
            (side * xr_vf + dx_tip - 0.007, yf_t - 0.72 * ch_t, 0.28 * z_root_f + 0.72 * z_root_r + dz_tip),
            (side * xr_vf + dx_tip - 0.008, yf_t - 0.30 * ch_t, 0.7 * z_root_f + 0.3 * z_root_r + dz_tip),
        ]
        make_loft_object(
            f"F16_Ventral_Fin_{tag}", [r0, r1], col, mats["lower"], cap_start=True, cap_end=True, smooth=True, uv_scale=uv_s
        )

    # 8. Runway Arresting Tailhook under Tailhook_Pivot
    y_th = P.PARAMS["tailhook_y_hinge"]
    z_th = P.fuselage_surface_z_bot(y_th, 0.0) - 0.025
    th_pivot = create_pivot_empty("Tailhook_Pivot", (0.0, y_th, z_th), col, size=0.20)
    th_shaft = make_tube_segment(
        "F16_Tailhook_Shaft",
        (0.0, y_th, z_th),
        (0.0, y_th - P.PARAMS["tailhook_len"], z_th + 0.035),
        0.024,
        0.018,
        col,
        mats["dark_trim"],
        segments=14,
    )
    th_shoe = make_box(
        "F16_Tailhook_Shoe",
        (0.0, y_th - P.PARAMS["tailhook_len"] - 0.04, z_th + 0.015),
        (0.085, 0.135, 0.075),
        col,
        mats["metal_alu"],
        bevel=0.012,
    )
    group_with_origin(th_pivot, [th_shaft, th_shoe])
    refs["Tailhook_Pivot"] = th_pivot

    return refs
