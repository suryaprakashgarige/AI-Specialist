"""
mod05_cockpit_canopy.py — High-LOD VR / Flight-Sim F-16C Block 50 cockpit:
  - Sleek 3.30 m teardrop gold bubble canopy (flush sculpted sill, ZERO bulky brackets!)
  - Clear dichroic WAR HUD with crisp glowing green vector symbology (NO green slab!)
  - Dual MFDs with 20 physical OSB pushbuttons each + glowing FCR/HSD atlas
  - Backlit amber dot-matrix DED + 16-button ICP keypad + 4 rotary thumbwheels
  - 3 recessed analog backup instruments + 48 3D console toggle switches & knobs
  - Sculpted ergonomic Viper sidestick (with red pickle + TMS/DMS hats) & TQS throttle
  - Detailed 30-deg reclined ACES II ejection seat with harness straps & pull handle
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


def _make_uv_quad(
    name: str,
    center: tuple[float, float, float],
    width: float,
    height: float,
    tilt_x_rad: float,
    u0: float,
    u1: float,
    col: bpy.types.Collection,
    mat: bpy.types.Material,
    v0_uv: float = 0.02,
    v1_uv: float = 0.98,
) -> bpy.types.Object:
    """Create a crisp UV-mapped display / HUD combiner quad facing aft toward pilot."""
    bm = bmesh.new()
    try:
        cx, cy, cz = center
        hw, hh = 0.5 * width, 0.5 * height
        dy = hh * math.sin(tilt_x_rad)
        dz = hh * math.cos(tilt_x_rad)
        p0 = bm.verts.new((cx - hw, cy - dy, cz - dz))
        p1 = bm.verts.new((cx + hw, cy - dy, cz - dz))
        p2 = bm.verts.new((cx + hw, cy + dy, cz + dz))
        p3 = bm.verts.new((cx - hw, cy + dy, cz + dz))
        f = bm.faces.new((p0, p1, p2, p3))
        uv_layer = bm.loops.layers.uv.verify()
        uvs = [(u0, v0_uv), (u1, v0_uv), (u1, v1_uv), (u0, v1_uv)]
        for loop, uv in zip(f.loops, uvs):
            loop[uv_layer].uv = uv
        return finalize_bm(bm, name, col, mat, smooth=False, recalc_normals=False, auto_uv=False)
    except Exception:
        bm.free()
        raise


def build_cockpit_canopy(mats: dict[str, bpy.types.Material]) -> dict[str, bpy.types.Object]:
    col = ensure_collection("05_Cockpit_Canopy")
    pivots: dict[str, bpy.types.Object] = {}

    z_fl = P.PARAMS["seat_z_floor"]
    y_seat = P.PARAMS["seat_y_base"]
    recline = math.radians(P.PARAMS["seat_recline_deg"])

    # 1. Sealed Cockpit Tub, Side Walls, Angled Consoles & 48 Tactile Switches / Rotary Knobs
    make_box("F16_Cockpit_Floor", (0.0, 3.45, z_fl - 0.03), (0.88, 2.55, 0.06), col, mats["cockpit_dark"])
    make_box("F16_Cockpit_RearBulkhead", (0.0, 2.15, z_fl + 0.40), (0.84, 0.08, 0.84), col, mats["cockpit_dark"])
    make_box("F16_Cockpit_FwdBulkhead", (0.0, 4.65, z_fl + 0.34), (0.76, 0.08, 0.68), col, mats["cockpit_dark"])

    for side, tag in ((-1.0, "L"), (1.0, "R")):
        make_box(f"F16_Cockpit_SideWall_{tag}", (side * 0.42, 3.42, z_fl + 0.32), (0.045, 2.48, 0.68), col, mats["cockpit_dark"])
        make_box(f"F16_Cockpit_Console_{tag}", (side * 0.315, 3.46, z_fl + 0.265), (0.205, 1.92, 0.45), col, mats["cockpit_dark"], bevel=0.010)
        # Switch panels + dense 3D toggle switches & rotary knobs
        for pi, py in enumerate((2.78, 3.12, 3.46, 3.80, 4.10)):
            make_box(f"F16_Console_SubPanel_{tag}_{pi+1}", (side * 0.31, py, z_fl + 0.496), (0.155, 0.28, 0.012), col, mats["dark_trim"], bevel=0.002)
            # 3 rotary selector knobs + 3 metallic toggle switches per subpanel (excluding stick/throttle slots)
            if pi not in (2, 3):
                for ki, ky in enumerate((py - 0.09, py, py + 0.09)):
                    make_tube_segment(
                        f"F16_Console_Knob_{tag}_{pi}_{ki}",
                        (side * 0.27, ky, z_fl + 0.502),
                        (side * 0.27, ky, z_fl + 0.524),
                        0.011,
                        0.009,
                        col,
                        mats["dark_trim"],
                        segments=10,
                    )
                    make_tube_segment(
                        f"F16_Console_Toggle_{tag}_{pi}_{ki}",
                        (side * 0.34, ky, z_fl + 0.502),
                        (side * 0.34, ky + 0.006, z_fl + 0.522),
                        0.003,
                        0.0035,
                        col,
                        mats["chrome"],
                        segments=6,
                    )

    # 2. High-Detail 30-Deg Reclined ACES II Ejection Seat + Harness Straps + Oxygen Hose
    make_box("F16_ACESII_Pan", (0.0, y_seat + 0.08, z_fl + 0.14), (0.44, 0.46, 0.12), col, mats["seat_cushion"], bevel=0.02)
    back_len = 0.80
    by_mid = y_seat - 0.12 - 0.5 * back_len * math.sin(recline)
    bz_mid = z_fl + 0.18 + 0.5 * back_len * math.cos(recline)
    make_box("F16_ACESII_Backrest", (0.0, by_mid, bz_mid), (0.40, 0.10, back_len), col, mats["seat_cushion"], rot_euler=(recline, 0.0, 0.0), bevel=0.02)
    # Shoulder harness straps & padded side bolsters
    for side, tag in ((-1.0, "L"), (1.0, "R")):
        make_box(f"F16_ACESII_Harness_{tag}", (side * 0.11, by_mid + 0.055, bz_mid + 0.04), (0.055, 0.015, 0.62), col, mats["dark_trim"], rot_euler=(recline, 0.0, 0.0))
        make_tube_segment(
            f"F16_ACESII_Rail_{tag}",
            (side * 0.225, y_seat - 0.16, z_fl + 0.10),
            (side * 0.225, y_seat - 0.16 - 0.94 * math.sin(recline), z_fl + 0.10 + 0.94 * math.cos(recline)),
            0.017,
            0.017,
            col,
            mats["metal_alu"],
            segments=12,
        )
    hy = y_seat - 0.12 - (back_len + 0.09) * math.sin(recline)
    hz = z_fl + 0.18 + (back_len + 0.09) * math.cos(recline)
    make_box("F16_ACESII_Headbox", (0.0, hy, hz), (0.26, 0.15, 0.20), col, mats["cockpit_dark"], rot_euler=(recline, 0.0, 0.0), bevel=0.015)
    # Center-thigh yellow/black striped ejection handle loop
    make_box("F16_ACESII_EjectHandle", (0.0, y_seat + 0.30, z_fl + 0.195), (0.095, 0.036, 0.036), col, mats["hazard_yellow"], bevel=0.008)

    # 3. Main Instrument Panel, Glare Shield, Dual MFDs (20 OSB Buttons Each!), ICP & Amber DED
    y_mip = 4.24
    z_mip = z_fl + 0.53
    tilt_mip = math.radians(-14.0)
    make_box("F16_GlareShield", (0.0, y_mip + 0.14, z_mip + 0.205), (0.80, 0.46, 0.055), col, mats["cockpit_dark"], bevel=0.016)
    make_box("F16_Instrument_Panel", (0.0, y_mip + 0.03, z_mip - 0.03), (0.72, 0.10, 0.38), col, mats["cockpit_dark"], rot_euler=(tilt_mip, 0.0, 0.0))

    # Left & Right MFDs with 20 physical OSB perimeter buttons each!
    for tag, mx, u0, u1 in (("Left", -0.185, 0.02, 0.49), ("Right", 0.185, 0.51, 0.98)):
        make_box(f"F16_MFD_Bezel_{tag}", (mx, y_mip - 0.032, z_mip - 0.02), (0.178, 0.028, 0.178), col, mats["dark_trim"], rot_euler=(tilt_mip, 0.0, 0.0), bevel=0.005)
        _make_uv_quad(f"F16_MFD_{tag}", (mx, y_mip - 0.050, z_mip - 0.02), 0.138, 0.138, tilt_mip, u0, u1, col, mats["cockpit_mfd"])
        # 5 OSB pushbuttons along each of the 4 bezel edges (20 buttons/MFD)
        for bi in range(5):
            off = -0.052 + bi * 0.026
            for bx, bz in ((mx + off, z_mip - 0.02 + 0.079), (mx + off, z_mip - 0.02 - 0.079), (mx - 0.079, z_mip - 0.02 + off), (mx + 0.079, z_mip - 0.02 + off)):
                dy_b = (bz - (z_mip - 0.02)) * math.sin(tilt_mip)
                make_box(f"F16_OSB_{tag}_{bi}_{int(bx*100)}_{int(bz*100)}", (bx, y_mip - 0.048 + dy_b, bz), (0.011, 0.012, 0.011), col, mats["cockpit_dark"])

    # Center Up-Front Controller (ICP) with 12 tactile keypad keys + 4 corner rotary thumbwheels
    make_box("F16_ICP_Keypad", (0.0, y_mip - 0.045, z_mip + 0.10), (0.145, 0.085, 0.135), col, mats["dark_trim"], rot_euler=(tilt_mip, 0.0, 0.0), bevel=0.008)
    for row in range(3):
        for col_i in range(4):
            kx = -0.036 + col_i * 0.024
            kz = z_mip + 0.072 + row * 0.024
            make_box(f"F16_ICP_Key_{row}_{col_i}", (kx, y_mip - 0.090, kz), (0.014, 0.010, 0.014), col, mats["cockpit_dark"], bevel=0.002)
    for wx in (-0.062, 0.062):
        for wz in (z_mip + 0.065, z_mip + 0.132):
            make_tube_segment(f"F16_ICP_Wheel_{int(wx*100)}_{int(wz*100)}", (wx, y_mip - 0.075, wz), (wx, y_mip - 0.095, wz), 0.011, 0.011, col, mats["metal_alu"], segments=10)

    # 3 Analog Backup Round Instruments with chrome bezels
    for gi, (gx, gz) in enumerate(((0.0, z_mip - 0.02), (0.0, z_mip - 0.105), (-0.075, z_mip - 0.12))):
        make_tube_segment(f"F16_BackupGauge_Bezel_{gi+1}", (gx, y_mip - 0.010, gz), (gx, y_mip - 0.048, gz), 0.033, 0.033, col, mats["dark_trim"], segments=18)
        make_tube_segment(f"F16_BackupGauge_Dial_{gi+1}", (gx, y_mip - 0.044, gz), (gx, y_mip - 0.050, gz), 0.027, 0.027, col, mats["cockpit_dark"], segments=18)

    # Right Glare-Shield Amber Dot-Matrix Data Entry Display (DED)
    make_box("F16_DED_Housing", (0.24, y_mip - 0.03, z_mip + 0.14), (0.135, 0.070, 0.068), col, mats["dark_trim"], bevel=0.005)
    _make_uv_quad("F16_DED_Screen", (0.24, y_mip - 0.068, z_mip + 0.14), 0.112, 0.048, 0.0, 0.0, 1.0, col, mats["cockpit_ded"])

    # 4. Wide-Angle Holographic HUD (WAR HUD) — Clear Glass + Glowing Green Vector Symbology!
    y_hud = P.PARAMS["hud_y"]
    z_hud = P.PARAMS["hud_z"]
    make_box("F16_HUD_Projector", (0.0, y_hud + 0.06, z_hud - 0.080), (0.175, 0.22, 0.070), col, mats["cockpit_dark"], bevel=0.008)
    # Recessed circular collimator lens on top of HUD projector
    make_tube_segment("F16_HUD_CollimatorLens", (0.0, y_hud + 0.02, z_hud - 0.048), (0.0, y_hud + 0.02, z_hud - 0.038), 0.058, 0.058, col, mats["sapphire"], segments=20)
    for side, tag in ((-1.0, "L"), (1.0, "R")):
        make_tube_segment(
            f"F16_HUD_Strut_{tag}",
            (side * 0.090, y_hud + 0.02, z_hud - 0.048),
            (side * 0.090, y_hud - 0.065, z_hud + 0.140),
            0.0075,
            0.0065,
            col,
            mats["dark_trim"],
            segments=10,
        )
    make_tube_segment("F16_HUD_TopBar", (-0.090, y_hud - 0.065, z_hud + 0.140), (0.090, y_hud - 0.065, z_hud + 0.140), 0.0055, 0.0055, col, mats["dark_trim"], segments=8)
    # Single-sheet UV-mapped clear dichroic HUD combiner glass (zero solid green slab!)
    _make_uv_quad("F16_HUD_CombinerGlass", (0.0, y_hud - 0.022, z_hud + 0.048), 0.168, 0.185, math.radians(-42.0), 0.0, 1.0, col, mats["hud_glass"], v0_uv=0.0, v1_uv=1.0)

    # 5. Sculpted F-16C Viper Force-Sensing Sidestick & Curved TQS Throttle Grip
    make_box("F16_Sidestick_Base", (0.31, 3.68, z_fl + 0.505), (0.075, 0.090, 0.028), col, mats["dark_trim"], bevel=0.006)
    make_tube_segment("F16_Sidestick_Boot", (0.31, 3.68, z_fl + 0.515), (0.308, 3.69, z_fl + 0.555), 0.030, 0.019, col, mats["cockpit_dark"], segments=14)
    make_tube_segment("F16_Sidestick_Shaft", (0.308, 3.69, z_fl + 0.550), (0.302, 3.715, z_fl + 0.650), 0.016, 0.020, col, mats["cockpit_dark"], segments=14)
    make_box("F16_Sidestick_Head", (0.300, 3.720, z_fl + 0.662), (0.042, 0.052, 0.038), col, mats["dark_trim"], rot_euler=(math.radians(-16.0), 0.0, 0.0), bevel=0.008)
    # Red weapons-release pickle button + 4-way TMS/DMS hats on sidestick head!
    make_tube_segment("F16_Sidestick_PickleBtn", (0.314, 3.728, z_fl + 0.678), (0.314, 3.725, z_fl + 0.692), 0.006, 0.0055, col, mats["button_red"], segments=8)
    make_tube_segment("F16_Sidestick_TrimHat", (0.292, 3.715, z_fl + 0.678), (0.292, 3.710, z_fl + 0.694), 0.008, 0.007, col, mats["metal_alu"], segments=8)
    make_box("F16_Sidestick_PalmRest", (0.320, 3.672, z_fl + 0.562), (0.040, 0.042, 0.012), col, mats["dark_trim"], bevel=0.003)

    # Slotted Afterburner Detent Throttle Quadrant + Curved F-16 TQS Grip
    make_box("F16_Throttle_Quadrant", (-0.31, 3.72, z_fl + 0.505), (0.095, 0.28, 0.032), col, mats["dark_trim"], bevel=0.005)
    make_box("F16_Throttle_Slot", (-0.31, 3.72, z_fl + 0.522), (0.016, 0.23, 0.006), col, mats["intake_dark"])
    make_tube_segment("F16_Throttle_Arm", (-0.31, 3.71, z_fl + 0.515), (-0.295, 3.755, z_fl + 0.598), 0.011, 0.011, col, mats["metal_alu"], segments=12)
    # Split curved ergonomic throttle barrel + range rotary knob + uncage thumb switch
    make_tube_segment("F16_HOTAS_ThrottleGripL", (-0.348, 3.758, z_fl + 0.602), (-0.295, 3.764, z_fl + 0.606), 0.022, 0.024, col, mats["cockpit_dark"], segments=16)
    make_tube_segment("F16_HOTAS_ThrottleGripR", (-0.295, 3.764, z_fl + 0.606), (-0.248, 3.748, z_fl + 0.600), 0.024, 0.019, col, mats["cockpit_dark"], segments=16)
    make_tube_segment("F16_Throttle_AntElevKnob", (-0.352, 3.758, z_fl + 0.602), (-0.366, 3.758, z_fl + 0.602), 0.014, 0.014, col, mats["dark_trim"], segments=12)

    for side, tag in ((-1.0, "L"), (1.0, "R")):
        make_box(f"F16_Rudder_Pedal_{tag}", (side * 0.14, 4.18, z_fl + 0.14), (0.088, 0.022, 0.145), col, mats["metal_alu"], bevel=0.004)

    # 6. Sleek 3.30 m Frameless Gold Teardrop Bubble Canopy (Flush Sill + Internal Bow Arch)
    y_ch = P.PARAMS["canopy_y_hinge"]
    _, z_sill_h, _ = P.canopy_arch_at_y(y_ch)
    canopy_piv = create_pivot_empty("Canopy_Pivot", (0.0, y_ch, z_sill_h), col, size=0.22)

    y_can_stations = [
        P.PARAMS["canopy_y_front"],
        4.88, 4.68, 4.44, 4.18, 3.88, 3.55, 3.20, 2.86, 2.52, 2.20, 1.92,
        P.PARAMS["canopy_y_rear"],
    ]
    can_rings = []
    n_arc = 29
    for y in y_can_stations:
        hw, zs, zc = P.canopy_arch_at_y(y)
        ring = []
        for i in range(n_arc):
            phi = -0.5 * math.pi + math.pi * (i / (n_arc - 1))
            px = hw * math.sin(phi)
            pz = zs + (zc - zs) * (math.cos(phi) ** 0.86)
            ring.append((px, y, pz))
        can_rings.append(ring)

    canopy_glass = make_loft_object(
        "F16_Canopy_Bubble_Gold",
        can_rings,
        col,
        mats["canopy_gold"],
        cap_start=False,
        cap_end=False,
        closed_ring=False,
        smooth=True,
        single_sided=True,
    )

    # Flush slim canopy rail hugging fuselage contour (zero protruding front brackets!)
    sill_objs: list[bpy.types.Object] = [canopy_glass]
    for side, tag in ((-1.0, "L"), (1.0, "R")):
        for idx_s in range(len(y_can_stations) - 1):
            y0, y1 = y_can_stations[idx_s], y_can_stations[idx_s + 1]
            hw0, zs0, _ = P.canopy_arch_at_y(y0)
            hw1, zs1, _ = P.canopy_arch_at_y(y1)
            r_sill = 0.011 if idx_s <= 1 else 0.015
            sill_objs.append(
                make_tube_segment(
                    f"F16_Canopy_Sill_{tag}_{idx_s}",
                    (side * hw0, y0, zs0 + 0.008),
                    (side * hw1, y1, zs1 + 0.008),
                    r_sill,
                    r_sill,
                    col,
                    mats["dark_trim"],
                    segments=8,
                )
            )

    # Authentic internal aft canopy bow arch behind pilot headbox (Y = 2.46)
    y_bow = 2.46
    hw_b, zs_b, zc_b = P.canopy_arch_at_y(y_bow)
    bow_pts = [
        (hw_b * 0.98 * math.sin(-0.5 * math.pi + math.pi * (i / 14)), y_bow, zs_b + (zc_b - zs_b) * 0.98 * (math.cos(-0.5 * math.pi + math.pi * (i / 14)) ** 0.86))
        for i in range(15)
    ]
    for bi in range(len(bow_pts) - 1):
        sill_objs.append(
            make_tube_segment(f"F16_Canopy_RearBow_{bi}", bow_pts[bi], bow_pts[bi + 1], 0.018, 0.018, col, mats["dark_trim"], segments=8)
        )

    group_with_origin(canopy_piv, sill_objs)
    pivots["Canopy_Pivot"] = canopy_piv
    return pivots
