"""
mod02_wings_empennage.py — High-LOD NACA 64A204 40-deg swept main wings with
2K planar livery UV parity, swept-hinge LEF_L/R & Flaperon_L/R, underwing
flaperon actuator fairings, static discharge wicks, wingtip LAU-129 rails,
all-moving Stabilator_L/R, Vertical Stabilizer + Rudder mapped to "WW" Misawa
tail flash livery, sleek tapered ECM housing, and 4-petal Speedbrakes.
"""
from __future__ import annotations

import math
import bpy

import params as P
from blender_core import (
    create_hinged_pivot,
    ensure_collection,
    group_with_origin,
    make_box,
    make_loft_object,
    make_tube_segment,
)


def _naca_section_ring(
    x_pos: float,
    y_le: float,
    chord: float,
    z_mean: float,
    s_start: float = 0.0,
    s_end: float = 1.0,
    tc: float | None = None,
    camber: float | None = None,
    n_pts: int = 20,
) -> list[tuple[float, float, float]]:
    ring: list[tuple[float, float, float]] = []
    for i in range(n_pts):
        u = i / (n_pts - 1)
        s = s_start + (s_end - s_start) * (0.5 * (1.0 - math.cos(math.pi * u)) if s_start == 0.0 else u)
        zu, _ = P.naca_64a204_profile(s, tc=tc, camber=camber)
        ring.append((x_pos, y_le - s * chord, z_mean + zu * chord))
    for i in range(n_pts - 2, 0, -1):
        u = i / (n_pts - 1)
        s = s_start + (s_end - s_start) * (0.5 * (1.0 - math.cos(math.pi * u)) if s_start == 0.0 else u)
        _, zl = P.naca_64a204_profile(s, tc=tc, camber=camber)
        ring.append((x_pos, y_le - s * chord, z_mean + zl * chord))
    return ring


def _vtail_section_ring(
    z_pos: float,
    y_le: float,
    chord: float,
    s_start: float = 0.0,
    s_end: float = 1.0,
    tc: float = 0.046,
    n_pts: int = 18,
) -> list[tuple[float, float, float]]:
    ring: list[tuple[float, float, float]] = []
    for i in range(n_pts):
        u = i / (n_pts - 1)
        s = s_start + (s_end - s_start) * (0.5 * (1.0 - math.cos(math.pi * u)) if s_start == 0.0 else u)
        zu, _ = P.naca_64a204_profile(s, tc=tc, camber=0.0)
        ring.append((zu * chord, y_le - s * chord, z_pos))
    for i in range(n_pts - 2, 0, -1):
        u = i / (n_pts - 1)
        s = s_start + (s_end - s_start) * (0.5 * (1.0 - math.cos(math.pi * u)) if s_start == 0.0 else u)
        zu, _ = P.naca_64a204_profile(s, tc=tc, camber=0.0)
        ring.append((-zu * chord, y_le - s * chord, z_pos))
    return ring


def build_wings_empennage(mats: dict[str, bpy.types.Material]) -> dict[str, bpy.types.Object]:
    col = ensure_collection("02_Wings_Empennage")
    pivots: dict[str, bpy.types.Object] = {}

    x_root = P.PARAMS["wing_root_x"]
    x_tip = P.PARAMS["wing_tip_x"]
    lef_f = P.PARAMS["lef_chord_frac"]
    flap_f = P.PARAMS["flaperon_chord_frac"]

    # =========================================================================
    # 1. Main Wings (Planar Top UV -> Seamless 2K Camo, Panel Lines & USAF Star!)
    # =========================================================================
    for side, tag in ((-1.0, "L"), (1.0, "R")):
        xs = [0.76, x_root, 1.38, 2.05, 2.75, 3.45, 4.18, x_tip]
        box_rings = []
        for ax in xs:
            yle, _, ch = P.wing_le_te_at_x(max(ax, x_root))
            zm = P.wing_z_at_x(max(ax, x_root))
            s0 = lef_f + 0.006 if (P.PARAMS["lef_x_in"] <= ax <= P.PARAMS["lef_x_out"]) else 0.0
            s1 = 1.0 - flap_f - 0.006 if (P.PARAMS["flaperon_x_in"] <= ax <= P.PARAMS["flaperon_x_out"]) else 1.0
            r = _naca_section_ring(side * ax, yle, ch, zm, s_start=s0, s_end=s1, n_pts=20)
            box_rings.append(r if side > 0 else list(reversed(r)))
        make_loft_object(
            f"F16_MainWing_{tag}", box_rings, col, mats["upper"], cap_start=True, cap_end=True, smooth=True, uv_mode="top"
        )

        # Leading-Edge Maneuvering Flap (LEF)
        lx0, lx1 = P.PARAMS["lef_x_in"], P.PARAMS["lef_x_out"]
        yle0, _, ch0 = P.wing_le_te_at_x(lx0)
        yle1, _, ch1 = P.wing_le_te_at_x(lx1)
        zm0, zm1 = P.wing_z_at_x(lx0), P.wing_z_at_x(lx1)
        lef_piv = create_hinged_pivot(
            f"LEF_{tag}", (side * lx0, yle0 - lef_f * ch0, zm0), (side * lx1, yle1 - lef_f * ch1, zm1), col, local_axis="X"
        )
        lef_rings = []
        for ax in (lx0, 0.35 * lx0 + 0.65 * lx1, 0.65 * lx0 + 0.35 * lx1, lx1):
            yle, _, ch = P.wing_le_te_at_x(ax)
            r = _naca_section_ring(side * ax, yle, ch, P.wing_z_at_x(ax), s_start=0.0, s_end=lef_f, n_pts=16)
            lef_rings.append(r if side > 0 else list(reversed(r)))
        lef_mesh = make_loft_object(
            f"F16_LEF_Mesh_{tag}", lef_rings, col, mats["upper"], cap_start=True, cap_end=True, smooth=True, uv_mode="top"
        )
        group_with_origin(lef_piv, [lef_mesh])
        pivots[f"LEF_{tag}"] = lef_piv

        # Trailing-Edge Flaperon + Static Discharge Wicks
        fx0, fx1 = P.PARAMS["flaperon_x_in"], P.PARAMS["flaperon_x_out"]
        fyle0, _, fch0 = P.wing_le_te_at_x(fx0)
        fyle1, _, fch1 = P.wing_le_te_at_x(fx1)
        fzm0, fzm1 = P.wing_z_at_x(fx0), P.wing_z_at_x(fx1)
        fl_piv = create_hinged_pivot(
            f"Flaperon_{tag}",
            (side * fx0, fyle0 - (1.0 - flap_f) * fch0, fzm0),
            (side * fx1, fyle1 - (1.0 - flap_f) * fch1, fzm1),
            col,
            local_axis="X",
        )
        fl_rings = []
        for ax in (fx0, 0.5 * (fx0 + fx1), fx1):
            yle, _, ch = P.wing_le_te_at_x(ax)
            r = _naca_section_ring(side * ax, yle, ch, P.wing_z_at_x(ax), s_start=1.0 - flap_f, s_end=1.0, n_pts=14)
            fl_rings.append(r if side > 0 else list(reversed(r)))
        fl_mesh = make_loft_object(
            f"F16_Flaperon_Mesh_{tag}", fl_rings, col, mats["upper"], cap_start=True, cap_end=True, smooth=True, uv_mode="top"
        )
        fl_children = [fl_mesh]
        # 2 slender static discharge wicks trailing off flaperon TE
        for wi, wax in enumerate((2.15, 3.85)):
            _, wyte, _ = P.wing_le_te_at_x(wax)
            fl_children.append(
                make_tube_segment(
                    f"F16_StaticWick_{tag}_{wi+1}",
                    (side * wax, wyte + 0.01, P.wing_z_at_x(wax)),
                    (side * wax, wyte - 0.14, P.wing_z_at_x(wax)),
                    0.003,
                    0.0012,
                    col,
                    mats["dark_trim"],
                    segments=6,
                )
            )
        group_with_origin(fl_piv, fl_children)
        pivots[f"Flaperon_{tag}"] = fl_piv

        # Underwing Flaperon Hinge Actuator Fairings (iconic F-16 aerodynamic canoes!)
        for ai, aax in enumerate((1.88, 3.42)):
            ayle, _, ach = P.wing_le_te_at_x(aax)
            ay_h = ayle - (1.0 - flap_f) * ach
            az_b = P.wing_surface_z(aax, ay_h, upper=False) - 0.020
            make_tube_segment(
                f"F16_Flap_Actuator_Fairing_{tag}_{ai+1}",
                (side * aax, ay_h + 0.24, az_b),
                (side * aax, ay_h - 0.14, az_b + 0.008),
                0.028,
                0.012,
                col,
                mats["lower"],
                segments=12,
            )

        # Wingtip LAU-129 Missile Launcher Rail (reaches X = +/-4.725 m exact!)
        rx = side * P.PARAMS["rail_x_center"]
        ry_mid = 0.5 * (P.PARAMS["rail_y_front"] + P.PARAMS["rail_y_rear"])
        r_len = P.PARAMS["rail_y_front"] - P.PARAMS["rail_y_rear"]
        make_box(
            f"F16_Wingtip_LAU129_{tag}",
            (rx, ry_mid, P.wing_z_at_x(x_tip)),
            (2.0 * P.PARAMS["rail_half_width"], r_len, P.PARAMS["rail_height"]),
            col,
            mats["dark_trim"],
            bevel=0.013,
            smooth=True,
        )
        # Flush beveled adapter collar + tapered nose cone on LAU-129 rail
        z_rail_t = P.wing_z_at_x(x_tip)
        y_rf = P.PARAMS["rail_y_front"]
        make_box(
            f"F16_LAU129_Collar_{tag}",
            (rx, y_rf + 0.015, z_rail_t),
            (2.0 * P.PARAMS["rail_half_width"] * 0.92, 0.035, P.PARAMS["rail_height"] * 0.80),
            col,
            mats["dark_trim"],
            bevel=0.010,
            smooth=True,
        )
        make_tube_segment(
            f"F16_LAU129_NoseCap_{tag}",
            (rx, y_rf + 0.025, z_rail_t),
            (rx, y_rf + 0.18, z_rail_t),
            0.024,
            0.005,
            col,
            mats["dark_trim"],
            segments=16,
        )

    # =========================================================================
    # 2. All-Moving Horizontal Stabilators (Spindle Pivots + Planar Top UV)
    # =========================================================================
    hx0 = P.PARAMS["htail_root_x"]
    hx1 = P.PARAMS["htail_half_span"]
    hz = P.PARAMS["htail_z"]
    h_piv_y = P.PARAMS["htail_root_le_y"] - P.PARAMS["htail_pivot_frac"] * P.PARAMS["htail_root_chord"]

    for side, tag in ((-1.0, "L"), (1.0, "R")):
        st_piv = create_hinged_pivot(
            f"Stabilator_{tag}", (side * hx0, h_piv_y, hz), (side * hx1, h_piv_y, hz), col, local_axis="X"
        )
        h_rings = []
        for ax in (hx0 - 0.05, hx0, 0.5 * (hx0 + hx1), hx1):
            yle, _, ch = P.htail_le_te_at_x(max(ax, hx0))
            r = _naca_section_ring(side * ax, yle, ch, hz, s_start=0.0, s_end=1.0, tc=0.040, camber=0.0, n_pts=18)
            h_rings.append(r if side > 0 else list(reversed(r)))
        st_mesh = make_loft_object(
            f"F16_Stabilator_Mesh_{tag}", h_rings, col, mats["upper"], cap_start=True, cap_end=True, smooth=True, uv_mode="top"
        )
        group_with_origin(st_piv, [st_mesh])
        pivots[f"Stabilator_{tag}"] = st_piv

    # =========================================================================
    # 3. Vertical Stabilizer & Rudder ("WW" Misawa Tail Livery + Tapered ECM Fairing)
    # =========================================================================
    z_vr = P.PARAMS["vtail_z_root"]
    z_vt = P.PARAMS["vtail_z_tip"]
    z_rb = P.PARAMS["rudder_z_bot"]
    z_rt = P.PARAMS["rudder_z_top"]
    rud_f = P.PARAMS["rudder_chord_frac"]

    vz_fixed_stations = [z_vr - 0.16, z_vr, z_rb - 0.01]
    vt_base_rings = []
    for z in vz_fixed_stations:
        zc = max(z, z_vr)
        yle, _, ch = P.vtail_le_te_at_z(zc)
        vt_base_rings.append(_vtail_section_ring(z, yle, ch, s_start=0.0, s_end=1.0, tc=P.PARAMS["vtail_tc_ratio"], n_pts=18))
    make_loft_object(
        "F16_Vertical_Stabilizer_Root", vt_base_rings, col, mats["tail_livery"], cap_start=False, cap_end=False, smooth=True, uv_mode="side"
    )

    vz_stations = [z_rb - 0.01, 3.15, 3.85, 4.40, z_rt]
    vt_rings = []
    for z in vz_stations:
        yle, _, ch = P.vtail_le_te_at_z(z)
        s1 = 1.0 - rud_f - 0.008
        vt_rings.append(_vtail_section_ring(z, yle, ch, s_start=0.0, s_end=s1, tc=P.PARAMS["vtail_tc_ratio"], n_pts=18))
    make_loft_object(
        "F16_Vertical_Stabilizer", vt_rings, col, mats["tail_livery"], cap_start=False, cap_end=False, smooth=True, uv_mode="side"
    )

    vz_tip_rings = []
    for z in (z_rt, z_vt):
        yle, _, ch = P.vtail_le_te_at_z(z)
        vz_tip_rings.append(_vtail_section_ring(z, yle, ch, s_start=0.0, s_end=1.0, tc=P.PARAMS["vtail_tc_ratio"], n_pts=18))
    make_loft_object(
        "F16_Vertical_Stabilizer_Tip", vz_tip_rings, col, mats["tail_livery"], cap_start=False, cap_end=True, smooth=True, uv_mode="side"
    )

    # Hinged Rudder on true swept rudder hinge line
    yle_rb, _, ch_rb = P.vtail_le_te_at_z(z_rb)
    yle_rt, _, ch_rt = P.vtail_le_te_at_z(z_rt)
    rud_piv = create_hinged_pivot(
        "Rudder",
        (0.0, yle_rb - (1.0 - rud_f) * ch_rb, z_rb),
        (0.0, yle_rt - (1.0 - rud_f) * ch_rt, z_rt),
        col,
        up_hint=(1.0, 0.0, 0.0),
        local_axis="Z",
    )
    rud_rings = []
    for z in (z_rb - 0.02, 0.5 * (z_rb + z_rt), z_rt):
        yle, _, ch = P.vtail_le_te_at_z(z)
        rud_rings.append(_vtail_section_ring(z, yle, ch, s_start=1.0 - rud_f, s_end=1.0, tc=P.PARAMS["vtail_tc_ratio"], n_pts=14))
    rud_mesh = make_loft_object(
        "F16_Rudder_Mesh", rud_rings, col, mats["tail_livery"], cap_start=True, cap_end=True, smooth=True, uv_mode="side"
    )
    group_with_origin(rud_piv, [rud_mesh])
    pivots["Rudder"] = rud_piv

    # Sleek Tapered Block 50 Fin-Root ECM / Parabrake Fairing (NO boxy brick!)
    ef_ys = [P.PARAMS["ecm_fairing_y_front"], -3.45, -4.35, -5.45, -6.25, P.PARAMS["ecm_fairing_y_rear"]]
    ef_rings = []
    hw_e = P.PARAMS["ecm_fairing_half_w"]
    hh_e = P.PARAMS["ecm_fairing_height"]
    for idx_e, y in enumerate(ef_ys):
        zb = P.fuselage_surface_z_top(max(y, P.PARAMS["y_fuselage_end"]), 0.0) - 0.05
        # Smooth aerodynamic teardrop taper sealing seamlessly into fin root
        sw = [0.22, 0.78, 1.00, 0.98, 0.86, 0.58][idx_e]
        sh = [0.22, 0.86, 1.04, 1.04, 0.98, 0.78][idx_e]
        ef_rings.append([
            (-hw_e * sw, y, zb),
            (-hw_e * 0.92 * sw, y, zb + hh_e * 0.62 * sh),
            (-hw_e * 0.52 * sw, y, zb + hh_e * 0.94 * sh),
            (0.0, y, zb + hh_e * sh),
            (hw_e * 0.52 * sw, y, zb + hh_e * 0.94 * sh),
            (hw_e * 0.92 * sw, y, zb + hh_e * 0.62 * sh),
            (hw_e * sw, y, zb),
        ])
    make_loft_object(
        "F16_Fin_ECM_Parabrake_Fairing", ef_rings, col, mats["upper"], cap_start=True, cap_end=True, smooth=True, uv_mode="top"
    )
    # Dark rear RWR / radar-warning sensor cap at tail of ECM housing
    make_tube_segment(
        "F16_ECM_Tail_RWR_Cap",
        (0.0, P.PARAMS["ecm_fairing_y_rear"] + 0.02, 2.26),
        (0.0, P.PARAMS["ecm_fairing_y_rear"] - 0.08, 2.26),
        0.068,
        0.045,
        col,
        mats["dark_trim"],
        segments=14,
    )

    # =========================================================================
    # 4. Four Split Clamshell Speedbrakes (Beveled Aft Shelf Fairings)
    # =========================================================================
    sb_x = 0.685
    sb_yh = P.PARAMS["speedbrake_y_hinge"]
    sb_len = 0.640
    sb_w = 0.210
    sb_zm = P.PARAMS["speedbrake_z_mid"]

    for side, stag in ((-1.0, "L"), (1.0, "R")):
        for v_sgn, vtag in ((1.0, "U"), (-1.0, "L")):
            nm = f"Speedbrake_{vtag}{stag}"
            z_off = sb_zm + v_sgn * 0.036
            piv = create_hinged_pivot(
                nm,
                (side * (sb_x - 0.5 * sb_w), sb_yh, z_off),
                (side * (sb_x + 0.5 * sb_w), sb_yh, z_off),
                col,
                local_axis="X",
            )
            plate = make_box(
                f"F16_{nm}_Mesh",
                (side * sb_x, sb_yh - 0.5 * sb_len, z_off + v_sgn * 0.012),
                (sb_w, sb_len, 0.022),
                col,
                mats["dark_trim"],
                rot_euler=(v_sgn * math.radians(-2.5), side * v_sgn * math.radians(10.0), 0.0),
                bevel=0.008,
                smooth=True,
            )
            group_with_origin(piv, [plate])
            pivots[nm] = piv

    return pivots
