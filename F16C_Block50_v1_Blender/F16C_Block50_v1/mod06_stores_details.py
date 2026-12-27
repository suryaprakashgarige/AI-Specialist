"""
mod06_stores_details.py — Exterior sensors (AoA vanes, UHF/VHF antennas),
navigation/anti-collision/formation "slime" lights, and optional combat stores
(underwing Stations 3/7 pylons + wingtip AIM-120C training missiles).
"""
from __future__ import annotations

import math
import bpy

import params as P
from blender_core import ensure_collection, make_box, make_tube_segment


def build_stores_and_details(
    mats: dict[str, bpy.types.Material],
    clean_config: bool = False,
) -> None:
    col = ensure_collection("06_Stores_Details")

    # 1. Twin Forebody AoA Vanes + Pitot-Static Probes (surface-evaluated)
    y_aoa = 5.42
    wc_aoa, _, zt_aoa, zb_aoa = P.fuselage_envelope_at(y_aoa)
    zm_aoa = 0.5 * (zt_aoa + zb_aoa)
    for side, tag in ((-1.0, "L"), (1.0, "R")):
        make_tube_segment(
            f"F16_AoA_Probe_{tag}",
            (side * (wc_aoa - 0.01), y_aoa, zm_aoa - 0.02),
            (side * (wc_aoa + 0.09), y_aoa + 0.03, zm_aoa - 0.02),
            0.010,
            0.004,
            col,
            mats["chrome"],
            segments=8,
        )

    # 2. Dorsal & Ventral UHF/VHF Blade Antennas
    y_ant_top = -0.35
    z_ant_top = P.fuselage_surface_z_top(y_ant_top, 0.0) + 0.18
    make_box(
        "F16_UHF_Antenna_Dorsal",
        (0.0, y_ant_top, z_ant_top + 0.11),
        (0.014, 0.24, 0.24),
        col,
        mats["dark_trim"],
        rot_euler=(math.radians(-22.0), 0.0, 0.0),
    )
    y_ant_bot = 3.85
    z_ant_bot = P.fuselage_surface_z_bot(y_ant_bot, 0.0)
    make_box(
        "F16_UHF_Antenna_Ventral",
        (0.0, y_ant_bot, z_ant_bot - 0.09),
        (0.014, 0.20, 0.19),
        col,
        mats["dark_trim"],
        rot_euler=(math.radians(24.0), 0.0, 0.0),
    )

    # 3. Navigation Lights (Port Red / Starboard Green on Intake Sides + Wingtips) & Tail Beacon
    w_in, zt_in, zb_in = P.intake_profile_at_y(2.25)
    z_in_mid = 0.5 * (zt_in + zb_in)
    for side, mat_key, tag in ((-1.0, "nav_red", "Port"), (1.0, "nav_green", "Stbd")):
        make_box(
            f"F16_Intake_NavLight_{tag}",
            (side * (w_in + 0.005), 2.25, z_in_mid + 0.04),
            (0.022, 0.16, 0.045),
            col,
            mats[mat_key],
        )
        make_box(
            f"F16_Wingtip_NavLight_{tag}",
            (side * P.PARAMS["rail_x_center"], P.PARAMS["rail_y_front"] - 0.14, P.wing_z_at_x(P.PARAMS["wing_tip_x"]) + 0.045),
            (0.032, 0.09, 0.024),
            col,
            mats[mat_key],
        )

    # Top of Vertical Tail Anti-Collision Beacon (sits flush inside fin tip Z <= 5.090)
    yle_top, _, ch_top = P.vtail_le_te_at_z(P.PARAMS["vtail_z_tip"] - 0.02)
    make_box(
        "F16_Tail_AntiCollision_Beacon",
        (0.0, yle_top - 0.22 * ch_top, P.PARAMS["vtail_z_tip"] - 0.012),
        (0.036, 0.11, 0.024),
        col,
        mats["nav_red"],
    )

    # USAF Electroluminescent Formation "Slime" Strips along Forebody & Tail
    for side, tag in ((-1.0, "L"), (1.0, "R")):
        wc_sl, _, zt_sl, zb_sl = P.fuselage_envelope_at(3.95)
        make_box(
            f"F16_Formation_Slime_Fwd_{tag}",
            (side * (wc_sl + 0.006), 3.95, 0.5 * (zt_sl + zb_sl) + 0.18),
            (0.012, 0.52, 0.045),
            col,
            mats["slime_light"],
        )
        make_box(
            f"F16_Formation_Slime_Tail_{tag}",
            (side * 0.055, -5.25, 3.65),
            (0.012, 0.62, 0.055),
            col,
            mats["slime_light"],
        )

    # 4. Optional Combat Stores: Stations 3/7 Underwing Pylons (Clean flag skips stores)
    if not clean_config:
        px = P.PARAMS["pylon_mid_x"]
        plen = P.PARAMS["pylon_mid_len"]
        ph = P.PARAMS["pylon_mid_height"]
        yle_p, _, ch_p = P.wing_le_te_at_x(px)
        y_pylon_mid = yle_p - 0.48 * ch_p
        z_wing_bot = P.wing_surface_z(px, y_pylon_mid, upper=False)

        for side, tag in ((-1.0, "L"), (1.0, "R")):
            # Aerodynamic underwing pylon seated cleanly into lower wing skin
            make_box(
                f"F16_Underwing_Pylon_{tag}",
                (side * px, y_pylon_mid, z_wing_bot - 0.5 * ph + 0.015),
                (0.075, plen, ph),
                col,
                mats["lower"],
                bevel=0.015,
            )
            # Inert CATM-120C training round mounted beneath pylon (within wingspan envelope!)
            z_mis = z_wing_bot - ph - 0.085
            make_tube_segment(
                f"F16_CATM120_Body_{tag}",
                (side * px, y_pylon_mid - 1.55, z_mis),
                (side * px, y_pylon_mid + 1.35, z_mis),
                0.088,
                0.088,
                col,
                mats["missile_body"],
                segments=16,
            )
            make_tube_segment(
                f"F16_CATM120_Nose_{tag}",
                (side * px, y_pylon_mid + 1.35, z_mis),
                (side * px, y_pylon_mid + 1.85, z_mis),
                0.088,
                0.008,
                col,
                mats["gear_white"],
                segments=16,
            )
            # 4 clipped mid-body & tail missile fins
            for fin_y, f_span, f_len in ((y_pylon_mid + 0.15, 0.22, 0.34), (y_pylon_mid - 1.35, 0.24, 0.30)):
                for ang_deg in (45.0, 135.0, 225.0, 315.0):
                    ar = math.radians(ang_deg)
                    make_box(
                        f"F16_CATM120_Fin_{tag}_{int(fin_y*10)}_{int(ang_deg)}",
                        (side * px + 0.5 * f_span * math.cos(ar), fin_y, z_mis + 0.5 * f_span * math.sin(ar)),
                        (f_span, f_len, 0.010),
                        col,
                        mats["dark_trim"],
                        rot_euler=(0.0, -ar, 0.0),
                    )
