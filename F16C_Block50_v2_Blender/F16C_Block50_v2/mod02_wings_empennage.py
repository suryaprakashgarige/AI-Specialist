"""
mod02_wings_empennage.py — Exact NACA 64A204 40-deg swept main wings,
swept-hinge LEF_L/R leading-edge maneuvering flaps, swept-hinge Flaperon_L/R,
wingtip LAU-129 rails, all-moving Stabilator_L/R tailplanes, vertical tail
(Z_tip = 5.090 m exact) + dorsal ECM/parabrake housing + hinged Rudder,
and 4-petal split clamshell Speedbrakes.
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
    n_pts: int = 16,
) -> list[tuple[float, float, float]]:
    """Build closed NACA 64A204 airfoil loop over chord fraction [s_start, s_end]."""
    ring: list[tuple[float, float, float]] = []
    # Upper surface from s_start -> s_end
    for i in range(n_pts):
        u = i / (n_pts - 1)
        # Cosine clustering near leading edge if s_start == 0
        s = s_start + (s_end - s_start) * (0.5 * (1.0 - math.cos(math.pi * u)) if s_start == 0.0 else u)
        zu, _ = P.naca_64a204_profile(s, tc=tc, camber=camber)
        ring.append((x_pos, y_le - s * chord, z_mean + zu * chord))
    # Lower surface from s_end -> s_start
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
    tc: float = 0.048,
    n_pts: int = 14,
) -> list[tuple[float, float, float]]:
    """Build closed symmetric NACA vertical-fin section loop at height z_pos."""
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
    uv_s = P.PARAMS["exterior_uv_scale"]
    pivots: dict[str, bpy.types.Object] = {}

    x_root = P.PARAMS["wing_root_x"]
    x_tip = P.PARAMS["wing_tip_x"]
    lef_f = P.PARAMS["lef_chord_frac"]
    flap_f = P.PARAMS["flaperon_chord_frac"]

    # =========================================================================
    # 1. Main Wings (Center Torsion Box + Hinged LEFs + Hinged Flaperons + Rails)
    # =========================================================================
    for side, tag in ((-1.0, "L"), (1.0, "R")):
        # Main fixed wing torsion box (slightly overlapped into fuselage at X = 0.92 for watertight seal)
        xs = [0.80, x_root, 1.38, 2.35, 3.35, 4.18, x_tip]
        box_rings = []
        for ax in xs:
            yle, _, ch = P.wing_le_te_at_x(max(ax, x_root))
            zm = P.wing_z_at_x(max(ax, x_root))
            # Inside the span of LEF and Flaperon, stop main wing box at hinge lines to avoid z-fighting
            s0 = lef_f + 0.008 if (P.PARAMS["lef_x_in"] <= ax <= P.PARAMS["lef_x_out"]) else 0.0
            s1 = 1.0 - flap_f - 0.008 if (P.PARAMS["flaperon_x_in"] <= ax <= P.PARAMS["flaperon_x_out"]) else 1.0
            r = _naca_section_ring(side * ax, yle, ch, zm, s_start=s0, s_end=s1, n_pts=14)
            box_rings.append(r if side > 0 else list(reversed(r)))
        make_loft_object(
            f"F16_MainWing_{tag}", box_rings, col, mats["upper"], cap_start=True, cap_end=True, smooth=True, uv_scale=uv_s
        )

        # --- Leading-Edge Maneuvering Flap (LEF) on true 40 deg swept hinge axis ---
        lx0, lx1 = P.PARAMS["lef_x_in"], P.PARAMS["lef_x_out"]
        yle0, _, ch0 = P.wing_le_te_at_x(lx0)
        yle1, _, ch1 = P.wing_le_te_at_x(lx1)
        zm0, zm1 = P.wing_z_at_x(lx0), P.wing_z_at_x(lx1)
        lef_hinge_in = (side * lx0, yle0 - lef_f * ch0, zm0)
        lef_hinge_out = (side * lx1, yle1 - lef_f * ch1, zm1)
        lef_piv = create_hinged_pivot(f"LEF_{tag}", lef_hinge_in, lef_hinge_out, col, local_axis="X")
        lef_rings = []
        for ax in (lx0, 0.5 * (lx0 + lx1), lx1):
            yle, _, ch = P.wing_le_te_at_x(ax)
            r = _naca_section_ring(side * ax, yle, ch, P.wing_z_at_x(ax), s_start=0.0, s_end=lef_f, n_pts=12)
            lef_rings.append(r if side > 0 else list(reversed(r)))
        lef_mesh = make_loft_object(
            f"F16_LEF_Mesh_{tag}", lef_rings, col, mats["upper"], cap_start=True, cap_end=True, smooth=True, uv_scale=uv_s
        )
        group_with_origin(lef_piv, [lef_mesh])
        pivots[f"LEF_{tag}"] = lef_piv

        # --- Trailing-Edge Flaperon on true swept TE hinge axis ---
        fx0, fx1 = P.PARAMS["flaperon_x_in"], P.PARAMS["flaperon_x_out"]
        fyle0, _, fch0 = P.wing_le_te_at_x(fx0)
        fyle1, _, fch1 = P.wing_le_te_at_x(fx1)
        fzm0, fzm1 = P.wing_z_at_x(fx0), P.wing_z_at_x(fx1)
        fl_hinge_in = (side * fx0, fyle0 - (1.0 - flap_f) * fch0, fzm0)
        fl_hinge_out = (side * fx1, fyle1 - (1.0 - flap_f) * fch1, fzm1)
        fl_piv = create_hinged_pivot(f"Flaperon_{tag}", fl_hinge_in, fl_hinge_out, col, local_axis="X")
        fl_rings = []
        for ax in (fx0, 0.5 * (fx0 + fx1), fx1):
            yle, _, ch = P.wing_le_te_at_x(ax)
            r = _naca_section_ring(side * ax, yle, ch, P.wing_z_at_x(ax), s_start=1.0 - flap_f, s_end=1.0, n_pts=10)
            fl_rings.append(r if side > 0 else list(reversed(r)))
        fl_mesh = make_loft_object(
            f"F16_Flaperon_Mesh_{tag}", fl_rings, col, mats["upper"], cap_start=True, cap_end=True, smooth=True, uv_scale=uv_s
        )
        group_with_origin(fl_piv, [fl_mesh])
        pivots[f"Flaperon_{tag}"] = fl_piv

        # --- Wingtip LAU-129 Missile Launcher Rail (reaches X = +/-4.725 m exact!) ---
        rx = side * P.PARAMS["rail_x_center"]
        ry_mid = 0.5 * (P.PARAMS["rail_y_front"] + P.PARAMS["rail_y_rear"])
        r_len = P.PARAMS["rail_y_front"] - P.PARAMS["rail_y_rear"]
        make_box(
            f"F16_Wingtip_LAU129_{tag}",
            (rx, ry_mid, P.wing_z_at_x(x_tip)),
            (2.0 * P.PARAMS["rail_half_width"], r_len, P.PARAMS["rail_height"]),
            col,
            mats["dark_trim"],
            bevel=0.008,
        )

    # =========================================================================
    # 2. All-Moving Horizontal Stabilators (Spindle Pivots)
    # =========================================================================
    hx0 = P.PARAMS["htail_root_x"]
    hx1 = P.PARAMS["htail_half_span"]
    hz = P.PARAMS["htail_z"]
    h_piv_y = P.PARAMS["htail_root_le_y"] - P.PARAMS["htail_pivot_frac"] * P.PARAMS["htail_root_chord"]

    for side, tag in ((-1.0, "L"), (1.0, "R")):
        st_piv = create_hinged_pivot(
            f"Stabilator_{tag}",
            (side * hx0, h_piv_y, hz),
            (side * hx1, h_piv_y, hz),
            col,
            local_axis="X",
        )
        h_rings = []
        for ax in (hx0 - 0.06, hx0, 0.5 * (hx0 + hx1), hx1):
            yle, _, ch = P.htail_le_te_at_x(max(ax, hx0))
            r = _naca_section_ring(side * ax, yle, ch, hz, s_start=0.0, s_end=1.0, tc=0.042, camber=0.0, n_pts=14)
            h_rings.append(r if side > 0 else list(reversed(r)))
        st_mesh = make_loft_object(
            f"F16_Stabilator_Mesh_{tag}", h_rings, col, mats["upper"], cap_start=True, cap_end=True, smooth=True, uv_scale=uv_s
        )
        group_with_origin(st_piv, [st_mesh])
        pivots[f"Stabilator_{tag}"] = st_piv

    # =========================================================================
    # 3. Vertical Stabilizer (Z_tip = 5.090 m Exact), ECM Fairing & Hinged Rudder
    # =========================================================================
    z_vr = P.PARAMS["vtail_z_root"]
    z_vt = P.PARAMS["vtail_z_tip"]
    z_rb = P.PARAMS["rudder_z_bot"]
    z_rt = P.PARAMS["rudder_z_top"]
    rud_f = P.PARAMS["rudder_chord_frac"]

    # Fixed vertical fin box
    vz_stations = [z_vr - 0.08, z_vr, z_rb, 3.30, 4.10, z_rt, z_vt]
    vt_rings = []
    for z in vz_stations:
        zc = max(z, z_vr)
        yle, _, ch = P.vtail_le_te_at_z(zc)
        s1 = (1.0 - rud_f - 0.01) if (z_rb <= z <= z_rt) else 1.0
        vt_rings.append(_vtail_section_ring(z, yle, ch, s_start=0.0, s_end=s1, tc=P.PARAMS["vtail_tc_ratio"], n_pts=14))
    make_loft_object(
        "F16_Vertical_Stabilizer", vt_rings, col, mats["upper"], cap_start=True, cap_end=True, smooth=True, uv_scale=uv_s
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
    for z in (z_rb, 0.5 * (z_rb + z_rt), z_rt):
        yle, _, ch = P.vtail_le_te_at_z(z)
        rud_rings.append(_vtail_section_ring(z, yle, ch, s_start=1.0 - rud_f, s_end=1.0, tc=P.PARAMS["vtail_tc_ratio"], n_pts=10))
    rud_mesh = make_loft_object(
        "F16_Rudder_Mesh", rud_rings, col, mats["upper"], cap_start=True, cap_end=True, smooth=True, uv_scale=uv_s
    )
    group_with_origin(rud_piv, [rud_mesh])
    pivots["Rudder"] = rud_piv

    # Dorsal Fin Root ECM / Parabrake Housing (Signature Block 50 Extended Fairing)
    ef_ys = [P.PARAMS["ecm_fairing_y_front"], -4.20, -5.60, P.PARAMS["ecm_fairing_y_rear"]]
    ef_rings = []
    hw_e = P.PARAMS["ecm_fairing_half_w"]
    hh_e = P.PARAMS["ecm_fairing_height"]
    for idx_e, y in enumerate(ef_ys):
        zb = P.fuselage_surface_z_top(max(y, P.PARAMS["y_fuselage_end"]), 0.0) - 0.04
        scale_w = 0.65 if idx_e == 0 else (0.78 if idx_e == len(ef_ys) - 1 else 1.0)
        ef_rings.append([
            (-hw_e * scale_w, y, zb),
            (-hw_e * 0.85 * scale_w, y, zb + hh_e * 0.88),
            (0.0, y, zb + hh_e),
            (hw_e * 0.85 * scale_w, y, zb + hh_e * 0.88),
            (hw_e * scale_w, y, zb),
        ])
    make_loft_object(
        "F16_Fin_ECM_Parabrake_Fairing", ef_rings, col, mats["upper"], cap_start=True, cap_end=True, smooth=True, uv_scale=uv_s
    )

    # =========================================================================
    # 4. Four Split Clamshell Speedbrakes (Upper/Lower, Port/Starboard)
    # =========================================================================
    sb_x = P.PARAMS["speedbrake_x"]
    sb_yh = P.PARAMS["speedbrake_y_hinge"]
    sb_len = P.PARAMS["speedbrake_len"]
    sb_w = P.PARAMS["speedbrake_width"]
    sb_zm = P.PARAMS["speedbrake_z_mid"]

    for side, stag in ((-1.0, "L"), (1.0, "R")):
        for v_sgn, vtag in ((1.0, "U"), (-1.0, "L")):
            nm = f"Speedbrake_{vtag}{stag}"
            z_off = sb_zm + v_sgn * 0.065
            piv = create_hinged_pivot(
                nm,
                (side * (sb_x - 0.5 * sb_w), sb_yh, z_off),
                (side * (sb_x + 0.5 * sb_w), sb_yh, z_off),
                col,
                local_axis="X",
            )
            plate = make_box(
                f"F16_{nm}_Mesh",
                (side * sb_x, sb_yh - 0.5 * sb_len, z_off + v_sgn * 0.014),
                (sb_w, sb_len, 0.026),
                col,
                mats["dark_trim"],
                bevel=0.004,
            )
            group_with_origin(piv, [plate])
            pivots[nm] = piv

    return pivots
