"""
mod04_landing_gear.py — High-LOD F-16C Block 50 undercarriage:
  - 48-segment profiled tires resting flush on Z=0.000 m (wheelbase 4.000 m, track 2.370 m)
  - 10 lug bolts per alloy rim + ventilated carbon brake rotors + calipers
  - Braided hydraulic brake hoses routed down oleo struts + scissor torque links
  - Open wheel bay doors with interior structural stiffener ribs & hinge actuators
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


def _add_wheel_hardware(
    prefix: str,
    center: tuple[float, float, float],
    rim_r: float,
    tire_w: float,
    col: bpy.types.Collection,
    mats: dict[str, bpy.types.Material],
    outboard_sign: float = 1.0,
    add_brake: bool = True,
) -> list[bpy.types.Object]:
    cx, cy, cz = center
    objs: list[bpy.types.Object] = []
    # 10 lug bolts proudly seated on outboard alloy rim face (outside rim lip 0.44 * tire_w!)
    bolt_x = cx + outboard_sign * (0.442 * tire_w)
    bolt_r = rim_r * 0.56
    for bi in range(10):
        ang = 2.0 * math.pi * bi / 10
        objs.append(
            make_tube_segment(
                f"{prefix}_LugBolt_{bi+1:02d}",
                (bolt_x - outboard_sign * 0.010, cy + bolt_r * math.cos(ang), cz + bolt_r * math.sin(ang)),
                (bolt_x + outboard_sign * 0.016, cy + bolt_r * math.cos(ang), cz + bolt_r * math.sin(ang)),
                0.0095,
                0.0085,
                col,
                mats["metal_alu"],
                segments=10,
            )
        )
    # Smooth 24-seg center axle nut cap
    objs.append(
        make_tube_segment(
            f"{prefix}_HubCap",
            (cx - 0.46 * tire_w, cy, cz),
            (cx + 0.46 * tire_w, cy, cz),
            rim_r * 0.24,
            rim_r * 0.24,
            col,
            mats["dark_trim"],
            segments=24,
        )
    )
    if add_brake:
        # Inboard ventilated brake rotor + hydraulic brake caliper block
        bx = cx - outboard_sign * (0.48 * tire_w)
        objs.append(
            make_tube_segment(
                f"{prefix}_BrakeRotor",
                (bx - 0.014, cy, cz),
                (bx + 0.014, cy, cz),
                rim_r * 0.84,
                rim_r * 0.84,
                col,
                mats["brake_rotor"],
                segments=24,
            )
        )
        objs.append(
            make_box(
                f"{prefix}_BrakeCaliper",
                (bx, cy + rim_r * 0.56, cz + rim_r * 0.42),
                (0.048, 0.095, 0.085),
                col,
                mats["dark_trim"],
                bevel=0.008,
            )
        )
    return objs


def build_landing_gear(mats: dict[str, bpy.types.Material]) -> dict[str, bpy.types.Object]:
    col = ensure_collection("04_Landing_Gear")
    pivots: dict[str, bpy.types.Object] = {}

    # 1. Steerable Nose Landing Gear
    yn = P.PARAMS["gear_nose_y"]
    rn = P.PARAMS["tire_nose_r"]
    wn = P.PARAMS["tire_nose_w"]
    yn_att = P.PARAMS["gear_nose_attach_y"]
    zn_att = P.PARAMS["gear_nose_attach_z"]

    nose_piv = create_pivot_empty("Gear_Nose_Pivot", (0.0, yn_att, zn_att), col, size=0.22)
    nose_steer = create_pivot_empty("Gear_Nose_Steer", (0.0, yn, rn + 0.18), col, size=0.18)
    wheel_nose_piv = create_pivot_empty("Wheel_Nose", (0.0, yn, rn), col, size=0.16)

    n_upper = make_tube_segment("F16_NoseGear_UpperStrut", (0.0, yn_att, zn_att), (0.0, yn, rn + 0.24), 0.044, 0.038, col, mats["gear_white"], segments=24)
    n_collar = make_tube_segment("F16_NoseGear_OleoCollar", (0.0, yn, rn + 0.26), (0.0, yn, rn + 0.20), 0.046, 0.046, col, mats["dark_trim"], segments=20)
    n_oleo = make_tube_segment("F16_NoseGear_OleoChrome", (0.0, yn, rn + 0.24), (0.0, yn, rn), 0.028, 0.028, col, mats["chrome"], segments=20)
    n_drag = make_tube_segment("F16_NoseGear_DragBrace", (0.0, yn_att - 0.34, zn_att + 0.04), (0.0, yn, rn + 0.26), 0.022, 0.020, col, mats["gear_white"], segments=16)
    n_hose = make_tube_segment("F16_NoseGear_HydLine", (-0.036, yn_att - 0.02, zn_att - 0.04), (-0.034, yn - 0.02, rn + 0.22), 0.006, 0.006, col, mats["dark_trim"], segments=8)
    n_scis1 = make_tube_segment("F16_NoseGear_ScissorTop", (0.0, yn - 0.03, rn + 0.26), (0.0, yn - 0.13, rn + 0.15), 0.012, 0.010, col, mats["gear_white"], segments=12)
    n_scis2 = make_tube_segment("F16_NoseGear_ScissorBot", (0.0, yn - 0.13, rn + 0.15), (0.0, yn - 0.03, rn + 0.04), 0.010, 0.012, col, mats["gear_white"], segments=12)
    # Open-ended dark bezel hoods surrounding visible glowing landing & taxi lamps!
    n_lamp_l = make_tube_segment("F16_NoseGear_LandingLight", (-0.06, yn + 0.02, rn + 0.27), (-0.06, yn + 0.070, rn + 0.27), 0.036, 0.036, col, mats["nav_white"], segments=24)
    n_lamp_r = make_tube_segment("F16_NoseGear_TaxiLight", (0.06, yn + 0.02, rn + 0.27), (0.06, yn + 0.070, rn + 0.27), 0.032, 0.032, col, mats["nav_white"], segments=24)
    n_lamp_hood_l = make_tube_segment("F16_NoseGear_LampBezelL", (-0.06, yn + 0.005, rn + 0.27), (-0.06, yn + 0.086, rn + 0.27), 0.044, 0.044, col, mats["dark_trim"], segments=24, cap=False)
    n_lamp_hood_r = make_tube_segment("F16_NoseGear_LampBezelR", (0.06, yn + 0.005, rn + 0.27), (0.06, yn + 0.086, rn + 0.27), 0.040, 0.040, col, mats["dark_trim"], segments=24, cap=False)
    n_axle = make_tube_segment("F16_NoseGear_Axle", (-0.095, yn, rn), (0.095, yn, rn), 0.020, 0.020, col, mats["metal_alu"], segments=14)
    n_wheel_parts = make_wheel_assembly("F16_NoseWheel", (0.0, yn, rn), rn, wn, rn * 0.48, col, mats["tire"], mats["gear_white"], segments=44)
    n_wheel_parts.extend(_add_wheel_hardware("F16_NoseWheel", (0.0, yn, rn), rn * 0.48, wn, col, mats, outboard_sign=1.0, add_brake=False))

    # Open right-side nose bay door + white interior stiffener frame + exterior hinge knuckles/rib + actuator link
    nd_x = P.PARAMS["gear_nose_door_x"]
    nd_y = P.PARAMS["gear_nose_door_y"]
    n_door = make_box("F16_NoseGear_Door", (nd_x, nd_y, zn_att - 0.21), (0.022, 0.84, 0.40), col, mats["lower"], rot_euler=(0.0, math.radians(-8.0), 0.0), bevel=0.006)
    n_door_rib = make_box("F16_NoseGear_DoorRib", (nd_x + 0.011, nd_y, zn_att - 0.21), (0.008, 0.72, 0.028), col, mats["lower"], rot_euler=(0.0, math.radians(-8.0), 0.0), bevel=0.003)
    n_door_h1 = make_tube_segment("F16_NoseGear_DoorHinge1", (nd_x + 0.012, nd_y - 0.26, zn_att - 0.03), (nd_x + 0.012, nd_y - 0.16, zn_att - 0.03), 0.011, 0.011, col, mats["metal_alu"], segments=10)
    n_door_h2 = make_tube_segment("F16_NoseGear_DoorHinge2", (nd_x + 0.012, nd_y + 0.16, zn_att - 0.03), (nd_x + 0.012, nd_y + 0.26, zn_att - 0.03), 0.011, 0.011, col, mats["metal_alu"], segments=10)
    n_door_in = make_box("F16_NoseGear_DoorInner", (nd_x - 0.014, nd_y, zn_att - 0.21), (0.008, 0.76, 0.34), col, mats["gear_white"], rot_euler=(0.0, math.radians(-8.0), 0.0))
    n_door_act = make_tube_segment("F16_NoseGear_DoorAct", (nd_x - 0.14, nd_y - 0.15, zn_att - 0.02), (nd_x - 0.02, nd_y - 0.15, zn_att - 0.18), 0.009, 0.009, col, mats["chrome"], segments=8)

    group_with_origin(wheel_nose_piv, n_wheel_parts)
    group_with_origin(nose_steer, [n_collar, n_oleo, n_scis1, n_scis2, n_lamp_l, n_lamp_r, n_lamp_hood_l, n_lamp_hood_r, n_axle, wheel_nose_piv])
    group_with_origin(nose_piv, [n_upper, n_drag, n_hose, n_door, n_door_rib, n_door_h1, n_door_h2, n_door_in, n_door_act, nose_steer])
    pivots["Gear_Nose_Pivot"] = nose_piv
    pivots["Gear_Nose_Steer"] = nose_steer
    pivots["Wheel_Nose"] = wheel_nose_piv

    # 2. Main Landing Gear (Iconic Inward-Tucked A-Frame Struts + Brakes + Hoses)
    ym = P.PARAMS["gear_main_y"]
    xm = P.PARAMS["gear_main_x"]
    rm = P.PARAMS["tire_main_r"]
    wm = P.PARAMS["tire_main_w"]
    xa = P.PARAMS["gear_main_attach_x"]
    ya = P.PARAMS["gear_main_attach_y"]
    za = P.PARAMS["gear_main_attach_z"]
    knee_off = P.PARAMS["gear_main_knee_inboard_offset"]

    for side, tag in ((-1.0, "L"), (1.0, "R")):
        m_piv = create_pivot_empty(f"Gear_Main_{tag}_Pivot", (side * xa, ya, za), col, size=0.22)
        w_piv = create_pivot_empty(f"Wheel_Main_{tag}", (side * xm, ym, rm), col, size=0.18)

        x_knee = side * (xm - knee_off)
        y_knee = ym + 0.04
        z_knee = rm + 0.16

        m_upper = make_tube_segment(f"F16_MainGear_Upper_{tag}", (side * xa, ya, za), (x_knee, y_knee, z_knee), 0.054, P.PARAMS["gear_main_strut_r"], col, mats["gear_white"], segments=24)
        m_collar = make_tube_segment(f"F16_MainGear_Collar_{tag}", (x_knee, y_knee, z_knee + 0.03), (x_knee, y_knee, z_knee - 0.04), 0.054, 0.054, col, mats["dark_trim"], segments=18)
        m_oleo = make_tube_segment(f"F16_MainGear_Oleo_{tag}", (x_knee, y_knee, z_knee), (side * (xm - knee_off + 0.025), ym, rm), 0.036, 0.034, col, mats["chrome"], segments=20)
        m_drag = make_tube_segment(f"F16_MainGear_DragBrace_{tag}", (side * (xa - 0.08), ya + 0.56, za + 0.02), (x_knee, y_knee + 0.05, z_knee + 0.12), 0.030, 0.026, col, mats["gear_white"], segments=16)
        # Anchor retraction actuator directly onto upper strut midpoint (ZERO floating rod!)
        m_act = make_tube_segment(
            f"F16_MainGear_Actuator_{tag}",
            (side * 0.22, ya - 0.05, za + 0.04),
            (0.5 * (side * xa + x_knee), 0.5 * (ya + y_knee), 0.5 * (za + z_knee)),
            0.022,
            0.020,
            col,
            mats["chrome"],
            segments=16,
        )
        m_hose = make_tube_segment(f"F16_MainGear_BrakeHose_{tag}", (side * xa, ya - 0.04, za - 0.05), (x_knee, y_knee - 0.045, z_knee - 0.02), 0.008, 0.008, col, mats["dark_trim"], segments=8)
        m_scis1 = make_tube_segment(f"F16_MainGear_ScissorTop_{tag}", (x_knee, y_knee - 0.03, z_knee), (x_knee, y_knee - 0.11, 0.5 * (z_knee + rm)), 0.012, 0.011, col, mats["gear_white"], segments=10)
        m_scis2 = make_tube_segment(f"F16_MainGear_ScissorBot_{tag}", (x_knee, y_knee - 0.11, 0.5 * (z_knee + rm)), (side * (xm - knee_off + 0.025), ym - 0.03, rm + 0.02), 0.011, 0.012, col, mats["gear_white"], segments=10)
        m_axle = make_tube_segment(f"F16_MainGear_Axle_{tag}", (side * (xm - knee_off), ym, rm), (side * (xm + 0.05), ym, rm), 0.032, 0.030, col, mats["metal_alu"], segments=16)

        m_wheel_parts = make_wheel_assembly(f"F16_MainWheel_{tag}", (side * xm, ym, rm), rm, wm, rm * 0.52, col, mats["tire"], mats["gear_white"], segments=48)
        m_wheel_parts.extend(_add_wheel_hardware(f"F16_MainWheel_{tag}", (side * xm, ym, rm), rm * 0.52, wm, col, mats, outboard_sign=side, add_brake=True))

        # Open main bay door + white interior stiffener + exterior structural bead & hinges + retraction rod
        m_door = make_box(f"F16_MainGear_Door_{tag}", (side * (xa + 0.16), ya - 0.10, za - 0.28), (0.024, 1.16, 0.48), col, mats["lower"], rot_euler=(0.0, side * math.radians(14.0), 0.0), bevel=0.006)
        m_door_rib = make_box(f"F16_MainGear_DoorRib_{tag}", (side * (xa + 0.172), ya - 0.10, za - 0.28), (0.008, 0.98, 0.032), col, mats["lower"], rot_euler=(0.0, side * math.radians(14.0), 0.0), bevel=0.003)
        m_door_in = make_box(f"F16_MainGear_DoorInner_{tag}", (side * (xa + 0.145), ya - 0.10, za - 0.28), (0.010, 1.06, 0.40), col, mats["gear_white"], rot_euler=(0.0, side * math.radians(14.0), 0.0))
        m_door_rod = make_tube_segment(f"F16_MainGear_DoorRod_{tag}", (side * (xa - 0.04), ya + 0.18, za - 0.02), (side * (xa + 0.13), ya + 0.18, za - 0.22), 0.010, 0.010, col, mats["chrome"], segments=8)

        group_with_origin(w_piv, m_wheel_parts)
        group_with_origin(m_piv, [m_upper, m_collar, m_oleo, m_drag, m_act, m_hose, m_scis1, m_scis2, m_axle, m_door, m_door_rib, m_door_in, m_door_rod, w_piv])
        pivots[f"Gear_Main_{tag}_Pivot"] = m_piv
        pivots[f"Wheel_Main_{tag}"] = w_piv

    return pivots
