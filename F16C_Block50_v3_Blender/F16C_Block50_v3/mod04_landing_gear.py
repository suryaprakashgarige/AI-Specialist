"""
mod04_landing_gear.py — Exact wheelbase (4.000 m), main track (2.370 m), and
Z=0.000 ground-contact tricycle undercarriage for F-16C Block 50:
  - Steerable nose gear behind MCID intake + taxi/landing lights + scissor links
  - Iconic inward-tucked angled F-16 main landing gear A-frame struts + oleos
  - Open wheel bay doors with white USAF enamel interiors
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
    make_tube_segment,
    make_wheel_assembly,
)


def build_landing_gear(mats: dict[str, bpy.types.Material]) -> dict[str, bpy.types.Object]:
    col = ensure_collection("04_Landing_Gear")
    pivots: dict[str, bpy.types.Object] = {}

    # =========================================================================
    # 1. Steerable Nose Landing Gear (Wheelbase anchor Y = +1.720, Z_min = 0.000)
    # =========================================================================
    yn = P.PARAMS["gear_nose_y"]
    rn = P.PARAMS["tire_nose_r"]
    wn = P.PARAMS["tire_nose_w"]
    yn_att = P.PARAMS["gear_nose_attach_y"]
    zn_att = P.PARAMS["gear_nose_attach_z"]

    nose_piv = create_pivot_empty("Gear_Nose_Pivot", (0.0, yn_att, zn_att), col, size=0.22)
    nose_steer = create_pivot_empty("Gear_Nose_Steer", (0.0, yn, rn + 0.18), col, size=0.18)
    wheel_nose_piv = create_pivot_empty("Wheel_Nose", (0.0, yn, rn), col, size=0.16)

    # Upper housing cylinder + lower chrome oleo piston + fork
    n_upper = make_tube_segment(
        "F16_NoseGear_UpperStrut", (0.0, yn_att, zn_att), (0.0, yn, rn + 0.24), 0.044, 0.038, col, mats["gear_white"]
    )
    n_oleo = make_tube_segment(
        "F16_NoseGear_OleoChrome", (0.0, yn, rn + 0.24), (0.0, yn, rn), 0.028, 0.028, col, mats["chrome"]
    )
    n_drag = make_tube_segment(
        "F16_NoseGear_DragBrace", (0.0, yn_att - 0.34, zn_att + 0.04), (0.0, yn, rn + 0.26), 0.022, 0.020, col, mats["gear_white"]
    )
    # Scissor torque links (aft side of nose strut)
    n_scis1 = make_tube_segment(
        "F16_NoseGear_ScissorTop", (0.0, yn - 0.03, rn + 0.26), (0.0, yn - 0.13, rn + 0.15), 0.012, 0.010, col, mats["gear_white"]
    )
    n_scis2 = make_tube_segment(
        "F16_NoseGear_ScissorBot", (0.0, yn - 0.13, rn + 0.15), (0.0, yn - 0.03, rn + 0.04), 0.010, 0.012, col, mats["gear_white"]
    )
    # Dual Landing / Taxi Headlights mounted on nose strut yoke
    n_lamp_l = make_tube_segment(
        "F16_NoseGear_LandingLight", (-0.06, yn + 0.02, rn + 0.27), (-0.06, yn + 0.09, rn + 0.27), 0.040, 0.042, col, mats["nav_white"]
    )
    n_lamp_r = make_tube_segment(
        "F16_NoseGear_TaxiLight", (0.06, yn + 0.02, rn + 0.27), (0.06, yn + 0.09, rn + 0.27), 0.036, 0.038, col, mats["nav_white"]
    )
    # Nose wheel axle & tire/rim (hub at Z = rn -> Z_min = 0.000 exact)
    n_axle = make_tube_segment(
        "F16_NoseGear_Axle", (-0.095, yn, rn), (0.095, yn, rn), 0.020, 0.020, col, mats["metal_alu"]
    )
    n_wheel_parts = make_wheel_assembly(
        "F16_NoseWheel", (0.0, yn, rn), rn, wn, rn * 0.48, col, mats["tire"], mats["gear_white"]
    )
    # Open right-side nose gear bay door (hinged along starboard intake lower edge)
    n_door = make_box(
        "F16_NoseGear_Door",
        (P.PARAMS["gear_nose_door_x"], P.PARAMS["gear_nose_door_y"], zn_att - 0.22),
        (0.024, 0.84, 0.40),
        col,
        mats["lower"],
        rot_euler=(0.0, math.radians(-8.0), 0.0),
        bevel=0.005,
    )

    group_with_origin(wheel_nose_piv, n_wheel_parts)
    group_with_origin(nose_steer, [n_oleo, n_scis1, n_scis2, n_lamp_l, n_lamp_r, n_axle, wheel_nose_piv])
    group_with_origin(nose_piv, [n_upper, n_drag, n_door, nose_steer])
    pivots["Gear_Nose_Pivot"] = nose_piv
    pivots["Gear_Nose_Steer"] = nose_steer
    pivots["Wheel_Nose"] = wheel_nose_piv

    # =========================================================================
    # 2. Main Landing Gear (Iconic Inward-Tucked A-Frame Struts, Track 2.370 m)
    # =========================================================================
    ym = P.PARAMS["gear_main_y"]
    xm = P.PARAMS["gear_main_x"]
    rm = P.PARAMS["tire_main_r"]
    wm = P.PARAMS["tire_main_w"]
    xa = P.PARAMS["gear_main_attach_x"]
    ya = P.PARAMS["gear_main_attach_y"]
    za = P.PARAMS["gear_main_attach_z"]

    for side, tag in ((-1.0, "L"), (1.0, "R")):
        m_piv = create_pivot_empty(f"Gear_Main_{tag}_Pivot", (side * xa, ya, za), col, size=0.22)
        w_piv = create_pivot_empty(f"Wheel_Main_{tag}", (side * xm, ym, rm), col, size=0.18)

        # Knee elbow point (allows wheel clearance & authentic F-16 canted stance)
        knee_off = P.PARAMS["gear_main_knee_inboard_offset"]
        x_knee = side * (xm - knee_off)
        y_knee = ym + 0.04
        z_knee = rm + 0.16

        # Primary inclined main strut (fuselage bay -> knee)
        m_upper = make_tube_segment(
            f"F16_MainGear_Upper_{tag}", (side * xa, ya, za), (x_knee, y_knee, z_knee), 0.056, P.PARAMS["gear_main_strut_r"], col, mats["gear_white"]
        )
        # Chrome oleo piston (knee -> hub inboard knuckle)
        m_oleo = make_tube_segment(
            f"F16_MainGear_Oleo_{tag}", (x_knee, y_knee, z_knee), (side * (xm - knee_off + 0.025), ym, rm), 0.036, 0.034, col, mats["chrome"]
        )
        # Forward A-frame drag brace (stabilizing high-sink-rate touchdowns)
        m_drag = make_tube_segment(
            f"F16_MainGear_DragBrace_{tag}", (side * (xa - 0.08), ya + 0.56, za + 0.02), (x_knee, y_knee + 0.05, z_knee + 0.12), 0.030, 0.026, col, mats["gear_white"]
        )
        # Lateral actuator link
        m_act = make_tube_segment(
            f"F16_MainGear_Actuator_{tag}", (side * 0.12, ya - 0.08, za + 0.06), (x_knee - side * 0.10, y_knee, z_knee + 0.22), 0.022, 0.022, col, mats["chrome"]
        )
        # Stub axle + brake disc assembly
        m_axle = make_tube_segment(
            f"F16_MainGear_Axle_{tag}", (side * (xm - knee_off), ym, rm), (side * (xm + 0.05), ym, rm), 0.032, 0.030, col, mats["metal_alu"]
        )
        # Main wheel tire + alloy rim (exact Z = rm -> Z_min = 0.000 m!)
        m_wheel_parts = make_wheel_assembly(
            f"F16_MainWheel_{tag}", (side * xm, ym, rm), rm, wm, rm * 0.52, col, mats["tire"], mats["gear_white"]
        )
        # Open main gear bay door mounted on belly outer hinge
        m_door = make_box(
            f"F16_MainGear_Door_{tag}",
            (side * (xa + 0.18), ya - 0.12, za - 0.30),
            (0.028, 1.18, 0.52),
            col,
            mats["lower"],
            rot_euler=(0.0, side * math.radians(14.0), 0.0),
            bevel=0.005,
        )

        group_with_origin(w_piv, m_wheel_parts)
        group_with_origin(m_piv, [m_upper, m_oleo, m_drag, m_act, m_axle, m_door, w_piv])
        pivots[f"Gear_Main_{tag}_Pivot"] = m_piv
        pivots[f"Wheel_Main_{tag}"] = w_piv

    return pivots
