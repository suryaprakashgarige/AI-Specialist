"""
mod06_stores_details.py — Exterior sensors, lights, and authentic USAF Block 50
Wild Weasel SEAD combat stores (all strictly inside 9.450 m wingspan envelope):
  - Stations 3/7: Twin 370-Gallon underwing drop tanks with tail stabilizers
  - Stations 2/8: Twin CATM-120C AMRAAM missiles on outboard pylons
  - Chin Stations: AN/AAQ-33 Sniper ATP Targeting Pod (port) + AN/ASQ-213 HTS Pod (stbd)
  - AoA probes, UHF/VHF blade antennas, navigation & formation slime strips
"""
from __future__ import annotations

import math
import bpy

import params as P
from blender_core import ensure_collection, make_box, make_loft_object, make_tube_segment


def _build_370gal_drop_tank(
    name: str,
    x_pos: float,
    y_center: float,
    z_center: float,
    col: bpy.types.Collection,
    mats: dict[str, bpy.types.Material],
) -> None:
    """Build a sleek, iconic F-16 370-gallon underwing drop tank (length ~4.85 m, max r = 0.255 m)."""
    stations = [
        (2.42, 0.008),
        (2.15, 0.095),
        (1.75, 0.185),
        (1.25, 0.240),
        (0.65, 0.255),
        (-0.85, 0.255),
        (-1.45, 0.230),
        (-1.95, 0.155),
        (-2.35, 0.055),
        (-2.45, 0.010),
    ]
    rings = []
    for dy, r in stations:
        rings.append([
            (x_pos + r * math.cos(2.0 * math.pi * i / 28), y_center + dy, z_center + r * math.sin(2.0 * math.pi * i / 28))
            for i in range(28)
        ])
    make_loft_object(name, rings, col, mats["lower"], cap_start=True, cap_end=True, smooth=True, uv_scale=1.0)
    # 3 swept tapered stabilizing tail fins on the drop tank (no flat rectangular paddles!)
    for fi, ang_deg in enumerate((-35.0, 35.0, 180.0)):
        ar = math.radians(ang_deg)
        ca, sa = math.cos(ar), math.sin(ar)
        tx, tz = -sa * 0.005, ca * 0.005
        r_in, r_out = 0.075, 0.275
        yf0, yr0 = y_center - 1.72, y_center - 2.34
        yf1, yr1 = y_center - 2.04, y_center - 2.36
        ring_in = [
            (x_pos + r_in * ca + tx, yf0, z_center + r_in * sa + tz),
            (x_pos + r_in * ca + tx, yr0, z_center + r_in * sa + tz),
            (x_pos + r_in * ca - tx, yr0, z_center + r_in * sa - tz),
            (x_pos + r_in * ca - tx, yf0, z_center + r_in * sa - tz),
        ]
        ring_out = [
            (x_pos + r_out * ca + tx * 0.6, yf1, z_center + r_out * sa + tz * 0.6),
            (x_pos + r_out * ca + tx * 0.6, yr1, z_center + r_out * sa + tz * 0.6),
            (x_pos + r_out * ca - tx * 0.6, yr1, z_center + r_out * sa - tz * 0.6),
            (x_pos + r_out * ca - tx * 0.6, yf1, z_center + r_out * sa - tz * 0.6),
        ]
        make_loft_object(f"{name}_Fin_{fi+1}", [ring_in, ring_out], col, mats["lower"], cap_start=True, cap_end=True, smooth=False)


def build_stores_and_details(
    mats: dict[str, bpy.types.Material],
    clean_config: bool = False,
) -> None:
    col = ensure_collection("06_Stores_Details")

    # 1. Twin Forebody AoA Vanes + Pitot-Static Probes
    y_aoa = 5.48
    wc_aoa, _, zt_aoa, zb_aoa = P.fuselage_envelope_at(y_aoa)
    zm_aoa = 0.5 * (zt_aoa + zb_aoa)
    for side, tag in ((-1.0, "L"), (1.0, "R")):
        make_tube_segment(
            f"F16_AoA_Probe_{tag}",
            (side * (wc_aoa - 0.01), y_aoa, zm_aoa - 0.02),
            (side * (wc_aoa + 0.085), y_aoa + 0.03, zm_aoa - 0.02),
            0.009,
            0.0035,
            col,
            mats["chrome"],
            segments=8,
        )

    # 2. Dorsal & Ventral Swept UHF/VHF Blade Antennas
    y_ant_top = -0.35
    z_ant_top = P.fuselage_surface_z_top(y_ant_top, 0.0) + 0.04
    make_box("F16_UHF_Antenna_Dorsal", (0.0, y_ant_top, z_ant_top + 0.10), (0.012, 0.22, 0.21), col, mats["dark_trim"], rot_euler=(math.radians(-24.0), 0.0, 0.0), bevel=0.003)
    y_ant_bot = 3.85
    z_ant_bot = P.fuselage_surface_z_bot(y_ant_bot, 0.0)
    make_box("F16_UHF_Antenna_Ventral", (0.0, y_ant_bot, z_ant_bot - 0.085), (0.012, 0.19, 0.18), col, mats["dark_trim"], rot_euler=(math.radians(24.0), 0.0, 0.0), bevel=0.003)

    # 3. Navigation Lights, Tail Beacon & Formation "Slime" Strips
    w_in, zt_in, zb_in = P.intake_profile_at_y(2.25)
    z_in_mid = 0.5 * (zt_in + zb_in)
    for side, mat_key, tag in ((-1.0, "nav_red", "Port"), (1.0, "nav_green", "Stbd")):
        make_box(f"F16_Intake_NavLight_{tag}", (side * (w_in + 0.004), 2.25, z_in_mid + 0.04), (0.020, 0.15, 0.040), col, mats[mat_key])
        # Half-recessed teardrop wingtip nav light inside dark aerodynamic housing bracket
        z_wt = P.wing_z_at_x(P.PARAMS["wing_tip_x"]) + 0.037
        y_wt = P.PARAMS["rail_y_front"] - 0.16
        make_box(
            f"F16_Wingtip_NavHousing_{tag}",
            (side * P.PARAMS["rail_x_center"], y_wt, z_wt - 0.004),
            (0.030, 0.155, 0.018),
            col,
            mats["dark_trim"],
            bevel=0.006,
            smooth=True,
        )
        make_tube_segment(
            f"F16_Wingtip_NavLight_{tag}",
            (side * P.PARAMS["rail_x_center"], y_wt - 0.052, z_wt + 0.003),
            (side * P.PARAMS["rail_x_center"], y_wt + 0.052, z_wt + 0.003),
            0.011,
            0.008,
            col,
            mats[mat_key],
            segments=16,
        )

    yle_top, _, ch_top = P.vtail_le_te_at_z(P.PARAMS["vtail_z_tip"] - 0.02)
    make_box("F16_Tail_AntiCollision_Beacon", (0.0, yle_top - 0.22 * ch_top, P.PARAMS["vtail_z_tip"] - 0.012), (0.034, 0.105, 0.024), col, mats["nav_red"])

    for side, tag in ((-1.0, "L"), (1.0, "R")):
        wc_sl, _, zt_sl, zb_sl = P.fuselage_envelope_at(3.95)
        make_box(f"F16_Formation_Slime_Fwd_{tag}", (side * (wc_sl + 0.005), 3.95, 0.5 * (zt_sl + zb_sl) + 0.16), (0.010, 0.48, 0.038), col, mats["slime_light"])
        make_box(f"F16_Formation_Slime_Tail_{tag}", (side * 0.052, -5.25, 3.65), (0.010, 0.58, 0.048), col, mats["slime_light"])

    # 4. Combat SEAD "Wild Weasel" Stores (Skipped if --clean flag set)
    if not clean_config:
        # 4a. Stations 3 & 7: Twin 370-Gallon Underwing Drop Tanks
        px_in = P.PARAMS["pylon_mid_x"]
        plen_in = P.PARAMS["pylon_mid_len"]
        ph_in = P.PARAMS["pylon_mid_height"]
        yle_in, _, ch_in = P.wing_le_te_at_x(px_in)
        y_p_in = yle_in - 0.48 * ch_in
        z_wb_in = P.wing_surface_z(px_in, y_p_in, upper=False)

        for side, tag in ((-1.0, "L"), (1.0, "R")):
            make_box(f"F16_Pylon_Inboard_{tag}", (side * px_in, y_p_in, z_wb_in - 0.5 * ph_in + 0.015), (0.075, plen_in, ph_in), col, mats["lower"], bevel=0.016)
            _build_370gal_drop_tank(f"F16_DropTank_370Gal_{tag}", side * px_in, y_p_in + 0.12, z_wb_in - ph_in - 0.245, col, mats)

        # 4b. Stations 2 & 8: Twin CATM-120C AMRAAM Missiles on Outboard Pylons
        px_out = P.PARAMS["pylon_out_x"]
        plen_out = P.PARAMS["pylon_out_len"]
        ph_out = P.PARAMS["pylon_out_height"]
        yle_out, _, ch_out = P.wing_le_te_at_x(px_out)
        y_p_out = yle_out - 0.48 * ch_out
        z_wb_out = P.wing_surface_z(px_out, y_p_out, upper=False)

        for side, tag in ((-1.0, "L"), (1.0, "R")):
            make_box(f"F16_Pylon_Outboard_{tag}", (side * px_out, y_p_out, z_wb_out - 0.5 * ph_out + 0.015), (0.062, plen_out, ph_out), col, mats["lower"], bevel=0.012)
            z_mis = z_wb_out - ph_out - 0.085
            make_tube_segment(f"F16_CATM120_Body_{tag}", (side * px_out, y_p_out - 1.48, z_mis), (side * px_out, y_p_out + 1.32, z_mis), 0.086, 0.086, col, mats["missile_body"], segments=18)
            make_tube_segment(f"F16_CATM120_Nose_{tag}", (side * px_out, y_p_out + 1.32, z_mis), (side * px_out, y_p_out + 1.82, z_mis), 0.086, 0.008, col, mats["gear_white"], segments=18)
            # Yellow/blue tactical band rings around missile body
            make_tube_segment(f"F16_CATM120_Band_{tag}", (side * px_out, y_p_out + 0.65, z_mis), (side * px_out, y_p_out + 0.72, z_mis), 0.0875, 0.0875, col, mats["hazard_yellow"], segments=18)
            for fin_y, f_span, f_len in ((y_p_out + 0.15, 0.21, 0.34), (y_p_out - 1.30, 0.22, 0.30)):
                for ang_deg in (45.0, 135.0, 225.0, 315.0):
                    ar = math.radians(ang_deg)
                    ca, sa = math.cos(ar), math.sin(ar)
                    tx, tz = -sa * 0.0045, ca * 0.0045
                    cx_m = side * px_out
                    r_in, r_out = 0.080, f_span
                    ring_in = [
                        (cx_m + r_in * ca + tx, fin_y + 0.55 * f_len, z_mis + r_in * sa + tz),
                        (cx_m + r_in * ca + tx, fin_y - 0.45 * f_len, z_mis + r_in * sa + tz),
                        (cx_m + r_in * ca - tx, fin_y - 0.45 * f_len, z_mis + r_in * sa - tz),
                        (cx_m + r_in * ca - tx, fin_y + 0.55 * f_len, z_mis + r_in * sa - tz),
                    ]
                    ring_out = [
                        (cx_m + r_out * ca + tx * 0.5, fin_y - 0.05 * f_len, z_mis + r_out * sa + tz * 0.5),
                        (cx_m + r_out * ca + tx * 0.5, fin_y - 0.45 * f_len, z_mis + r_out * sa + tz * 0.5),
                        (cx_m + r_out * ca - tx * 0.5, fin_y - 0.45 * f_len, z_mis + r_out * sa - tz * 0.5),
                        (cx_m + r_out * ca - tx * 0.5, fin_y - 0.05 * f_len, z_mis + r_out * sa - tz * 0.5),
                    ]
                    make_loft_object(
                        f"F16_CATM120_Fin_{tag}_{int(fin_y*10)}_{int(ang_deg)}",
                        [ring_in, ring_out],
                        col,
                        mats["dark_trim"],
                        cap_start=True,
                        cap_end=True,
                        smooth=False,
                    )

        # 4c. Chin Pods: Starboard AN/AAQ-33 Sniper ATP Targeting Pod + Port AN/ASQ-213 HTS Pod
        # Mounted neatly on intake flank pylons (well clear of ground & nose wheel!)
        # Starboard Sniper ATP (smooth 32-seg faceted stealth shroud + crisp sapphire dome!)
        make_box("F16_Sniper_ChinPylon", (0.59, 1.65, 0.90), (0.08, 0.92, 0.060), col, mats["dark_trim"], bevel=0.008)
        make_tube_segment("F16_Sniper_ATP_Body", (0.64, 0.78, 0.85), (0.64, 2.38, 0.85), 0.105, 0.105, col, mats["dark_trim"], segments=32)
        make_tube_segment("F16_Sniper_ATP_Shroud", (0.64, 2.34, 0.85), (0.64, 2.48, 0.85), 0.109, 0.100, col, mats["dark_trim"], segments=32)
        make_tube_segment("F16_Sniper_ATP_SapphireDome", (0.64, 2.44, 0.85), (0.64, 2.66, 0.85), 0.096, 0.026, col, mats["sapphire"], segments=32, smooth=True)
        make_tube_segment("F16_Sniper_ATP_TipCap", (0.64, 2.65, 0.85), (0.64, 2.69, 0.85), 0.028, 0.008, col, mats["dark_trim"], segments=24, smooth=True)

        # Port AN/ASQ-213 HARM Targeting System (HTS) Pod (mounted cleanly on outer intake flank)
        make_box("F16_HTS_ChinPylon", (-0.58, 1.68, 0.90), (0.075, 0.78, 0.056), col, mats["dark_trim"], bevel=0.008)
        make_tube_segment("F16_HTS_Pod_Body", (-0.61, 1.05, 0.85), (-0.61, 2.24, 0.85), 0.080, 0.080, col, mats["dark_trim"], segments=18)
        make_tube_segment("F16_HTS_Pod_Radome", (-0.61, 2.24, 0.85), (-0.61, 2.48, 0.85), 0.080, 0.012, col, mats["radome"], segments=18)
