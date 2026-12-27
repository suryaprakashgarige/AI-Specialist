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

        # Smooth C1 cockpit bay recess strictly behind the glare-shield lip (y <= 4.62)
        # so the uncut nose sweeps seamlessly straight into the flush gold windscreen (ZERO front notch!)
        if in_cockpit and ct > 0.12 and 2.34 <= y <= 4.62:
            u_in = abs(x) / max(canopy_hw * 0.96, 1e-6)
            if u_in < 1.0:
                y_fade_f = min(1.0, max(0.0, (4.62 - y) / 0.20))
                y_fade_r = min(1.0, max(0.0, (y - 2.34) / 0.22))
                y_w = y_fade_f * y_fade_r
                y_w = y_w * y_w * (3.0 - 2.0 * y_w)
                if u_in <= 0.86:
                    x_w = 1.0
                else:
                    t_wall = (u_in - 0.86) / 0.14
                    x_w = 1.0 - (t_wall * t_wall * (3.0 - 2.0 * t_wall))
                blend = x_w * y_w
                floor_z = P.PARAMS["seat_z_floor"] - 0.06
                z = z * (1.0 - blend) + floor_z * blend

        pts.append((x, y, z))
    return pts


def build_fuselage_lerx(mats: dict[str, bpy.types.Material]) -> dict[str, bpy.types.Object]:
    col = ensure_collection("01_Fuselage_LERX")
    uv_s = P.PARAMS["exterior_uv_scale"]
    refs: dict[str, bpy.types.Object] = {}

    # 1. Sleek Dielectric Ogive Nose Radome (6.995 -> 5.180, matched 96-seg to fuselage!)
    y_rad_stations = [6.995, 6.91, 6.76, 6.54, 6.26, 5.92, 5.56, 5.180]
    rad_rings = [_fuselage_ring(y, n_ring=96, open_cockpit=False) for y in y_rad_stations]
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

    # 2. High-LOD Blended Wing-Body Fuselage & Razor LERX (96-seg + dense cockpit stations for smooth sill!)
    y_fuse_stations = [
        5.180, 5.060, 5.020, 4.920, 4.800, 4.700, 4.620, 4.560, 4.480, 4.400,
        4.240, 4.060, 3.880, 3.700, 3.500, 3.300, 3.100, 2.900, 2.700, 2.500,
        2.340, 2.180, 2.020, 1.840, 1.720, 1.480, 1.250, 0.750, 0.200, -0.450,
        -1.100, -1.750, -2.400, -2.950, -3.400, -3.950, -4.550, -5.150, -5.680,
        -6.080, -6.340,
    ]
    fuse_rings = [_fuselage_ring(y, n_ring=96, open_cockpit=True) for y in y_fuse_stations]
    refs["Fuselage_Main"] = make_loft_object(
        "F16_Fuselage_LERX",
        fuse_rings,
        col,
        mats["upper"],
        cap_start=False,
        cap_end=False,
        smooth=True,
        uv_mode="top",
    )

    # Flush UARRSI Aerial Refueling Door seated cleanly on sleek turtledeck (NO boxy spine!)
    y_uarrsi = 0.85
    z_uarrsi = P.fuselage_surface_z_top(y_uarrsi, 0.0) + 0.075
    make_box("F16_UARRSI_Door", (0.0, y_uarrsi, z_uarrsi), (0.21, 0.48, 0.014), col, mats["dark_trim"], bevel=0.004)

    # 3. Seamless Single-Manifold MCID "Big Mouth" Chin Air Intake (outer cowl -> rolled lip -> inner trunk!)
    y_in_stations = [2.860, 2.810, 2.700, 2.480, 2.150, 1.720, 1.220, 0.680, 0.120, -0.450]
    cant_tan = math.tan(math.radians(P.PARAMS["intake_lip_cant_deg"]))
    n_in = 64

    def _intake_ring_pts(hw: float, zt: float, zb: float, y_base: float, lip_w: float, ex_x: float = 0.78, ex_z: float = 0.86) -> list[tuple[float, float, float]]:
        zc = 0.5 * (zt + zb)
        rz = 0.5 * (zt - zb)
        out = []
        for i in range(n_in):
            ang = 2.0 * math.pi * i / n_in
            sx, cz = math.sin(ang), math.cos(ang)
            px = hw * math.copysign(abs(sx) ** ex_x, sx)
            pz = zc + rz * math.copysign(abs(cz) ** ex_z, cz)
            py = y_base + (pz - zc) * cant_tan * lip_w
            out.append((px, py, pz))
        return out

    # Outer cowl (aft -> front lip)
    outer_rings = []
    for y in reversed(y_in_stations):
        hw, zt, zb = P.intake_profile_at_y(y)
        lip_w = max(0.0, 1.0 - (2.860 - y) / 0.72)
        outer_rings.append(_intake_ring_pts(hw, zt, zb, y, lip_w))

    # Exact semicircular rolled lip arc bridging outer lip wall -> inner trunk wall seamlessly!
    w_lip, zt_lip, zb_lip = P.intake_profile_at_y(2.860)
    wt = P.PARAMS["intake_wall_thick"]
    lip_arc_rings = []
    for k in range(1, 5):
        ang_l = (math.pi * k) / 5.0
        off = 0.5 * wt * (1.0 - math.cos(ang_l))
        dy = 0.5 * wt * math.sin(ang_l)
        lip_arc_rings.append(_intake_ring_pts(w_lip - off, zt_lip - off, zb_lip + off, 2.860 + dy, 1.0))

    # Inner FS 36622 light-grey forward trunk continuing directly from inner edge of lip arc!
    trunk_rings = []
    for idx_d, yd in enumerate((2.860, 2.740, 2.420, 1.980, 1.560)):
        t = idx_d / 4.0
        hw = (w_lip - wt) * (1.0 - 0.14 * t)
        zt = (zt_lip - wt) + 0.10 * t
        zb = (zb_lip + wt) + 0.14 * t
        lip_w = max(0.0, 1.0 - idx_d * 0.45)
        trunk_rings.append(_intake_ring_pts(hw, zt, zb, yd, lip_w))

    # Build ONE vertex-shared closed-lip cowl + trunk with 2 material slots (zero seam!)
    outer_len = len(outer_rings)
    lip_len = len(lip_arc_rings)
    all_intake_rings = outer_rings + lip_arc_rings + trunk_rings
    intake_obj = make_loft_object(
        "F16_MCID_Chin_Intake", all_intake_rings, col, mats["lower"], cap_start=True, cap_end=False, smooth=True, uv_scale=uv_s
    )
    intake_obj.data.materials.append(mats["intake_trunk"])
    # Outer cowl + front half of lip = slot 0 (lower); inner half of lip + trunk = slot 1 (intake_trunk)
    split_ring = outer_len + 1
    end_ring = len(all_intake_rings) - 1
    for p_idx, poly in enumerate(intake_obj.data.polygons):
        ring_idx = p_idx // n_in
        if split_ring <= ring_idx < end_ring:
            poly.material_index = 1
    intake_obj.data.update()
    refs["Chin_Intake_Cowl"] = intake_obj

    # Smooth rear dark diffuser transitioning exact trunk superellipse -> circular fan shroud
    rear_duct_rings = []
    for idx_r, yd in enumerate((1.565, 1.380, 1.120, 0.560)):
        t = idx_r / 3.0
        hw = (w_lip - wt) * (0.86 - 0.12 * t)
        zt = (zt_lip - wt) + 0.10 + 0.04 * t
        zb = (zb_lip + wt) + 0.14 + 0.08 * t
        ex_x = 0.78 + 0.22 * t
        ex_z = 0.86 + 0.14 * t
        rear_duct_rings.append(_intake_ring_pts(hw, zt, zb, yd, 0.0, ex_x=ex_x, ex_z=ex_z))
    make_loft_object(
        "F16_Intake_Plenum_Rear", rear_duct_rings, col, mats["intake_dark"], cap_start=False, cap_end=True, smooth=True
    )

    # Deep GE F110 Front Compressor Spinner & 24 Titanium Fan Blades inside duct!
    y_fan, z_fan = 1.48, 0.90
    make_tube_segment("F16_Fan_Spinner", (0.0, y_fan - 0.08, z_fan), (0.0, y_fan + 0.18, z_fan), 0.11, 0.015, col, mats["chrome"], segments=18)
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

    # Sharp swept aerodynamic boundary-layer diverter wedge (replaces boxy post!)
    y_div = 2.66
    z_belly_div = P.fuselage_surface_z_bot(y_div, 0.0) + 0.012
    _, zt_div, _ = P.intake_profile_at_y(y_div)
    zt_d = zt_div - 0.008
    div_r0 = [(-0.006, 2.74, zt_d), (-0.11, 2.48, zt_d), (-0.09, 2.26, zt_d), (0.09, 2.26, zt_d), (0.11, 2.48, zt_d), (0.006, 2.74, zt_d)]
    div_r1 = [(-0.008, 2.79, z_belly_div), (-0.13, 2.48, z_belly_div), (-0.10, 2.24, z_belly_div), (0.10, 2.24, z_belly_div), (0.13, 2.48, z_belly_div), (0.008, 2.79, z_belly_div)]
    make_loft_object("F16_Intake_Splitter_Post", [div_r0, div_r1], col, mats["dark_trim"], cap_start=True, cap_end=True, smooth=False)

    # 4. Flush Strut Mounting Pads & Wheel-Well Cavities (tucked cleanly inside belly skin — zero protruding blocks!)
    make_box("F16_NoseWheel_Well_Cavity", (0.0, 1.84, 0.618), (0.14, 0.34, 0.025), col, mats["intake_dark"])
    for side, tag in ((-1.0, "L"), (1.0, "R")):
        make_box(f"F16_MainWheel_Well_Cavity_{tag}", (side * 0.42, -2.02, 1.24), (0.34, 0.98, 0.06), col, mats["intake_dark"])

    # 5. M61A1 20mm Vulcan Cannon Sculpted Teardrop Aerodynamic Blister (straight gun-bore axis, zero droop!)
    x_gun = -0.82
    rg_m = _fuselage_ring(3.22, n_ring=96, open_cockpit=False)
    ug_m = [pt for pt in rg_m if pt[2] >= P.PARAMS["wing_z_root"] - 0.05 and pt[0] < 0.0]
    z_muz = min(ug_m, key=lambda p: abs(p[0] - x_gun))[2] + 0.016
    gun_stations = [
        (2.02, 0.012, 0.008, -0.025),
        (2.26, 0.052, 0.032, -0.006),
        (2.58, 0.072, 0.048, 0.000),
        (2.90, 0.066, 0.046, 0.000),
        (3.12, 0.052, 0.042, 0.000),
        (3.24, 0.044, 0.038, 0.000),
    ]
    gun_rings = [
        [
            (x_gun + rx_g * math.cos(2.0 * math.pi * i / 20), yg, (z_muz + dz_g) + rz_g * math.sin(2.0 * math.pi * i / 20))
            for i in range(20)
        ]
        for yg, rx_g, rz_g, dz_g in gun_stations
    ]
    make_loft_object("F16_M61A1_Vulcan_Fairing", gun_rings, col, mats["upper"], cap_start=True, cap_end=True, smooth=True, uv_mode="top")
    make_tube_segment("F16_M61A1_Muzzle_Recess", (x_gun, 3.20, z_muz), (x_gun, 3.265, z_muz), 0.034, 0.034, col, mats["intake_dark"], segments=18)
    for bi in range(6):
        ba = 2.0 * math.pi * bi / 6
        make_tube_segment(
            f"F16_Vulcan_Barrel_{bi+1}",
            (x_gun + 0.017 * math.cos(ba), 3.16, z_muz + 0.017 * math.sin(ba)),
            (x_gun + 0.017 * math.cos(ba), 3.285, z_muz + 0.017 * math.sin(ba)),
            0.005,
            0.005,
            col,
            mats["nozzle_outer"],
            segments=10,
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
