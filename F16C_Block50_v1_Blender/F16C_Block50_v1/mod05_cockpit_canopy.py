"""
mod05_cockpit_canopy.py — VR / Flight-Simulator-ready F-16C Block 50 cockpit:
  - Full recessed cockpit tub, side consoles, glare shield
  - Iconic 30-deg reclined ACES II ejection seat
  - Dual MFDs (mapped to 1024x1024 procedural radar/HSD atlas) + ICP + backup gauges
  - Wide-angle holographic HUD projector & dichroic combiner glass
  - Right-hand force-sensing sidestick + left-hand HOTAS throttle + rudder pedals
  - Frameless single-sheet gold-tinted polycarbonate bubble canopy under Canopy_Pivot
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


def _make_mfd_screen(
    name: str,
    center: tuple[float, float, float],
    width: float,
    height: float,
    tilt_x_rad: float,
    u0: float,
    u1: float,
    col: bpy.types.Collection,
    mat: bpy.types.Material,
) -> bpy.types.Object:
    """Create a crisp UV-mapped MFD display quad facing aft toward the pilot."""
    bm = bmesh.new()
    try:
        cx, cy, cz = center
        hw, hh = 0.5 * width, 0.5 * height
        dy = hh * math.sin(tilt_x_rad)
        dz = hh * math.cos(tilt_x_rad)
        v0 = bm.verts.new((cx - hw, cy - dy, cz - dz))
        v1 = bm.verts.new((cx + hw, cy - dy, cz - dz))
        v2 = bm.verts.new((cx + hw, cy + dy, cz + dz))
        v3 = bm.verts.new((cx - hw, cy + dy, cz + dz))
        f = bm.faces.new((v0, v1, v2, v3))
        uv_layer = bm.loops.layers.uv.verify()
        uvs = [(u0, 0.04), (u1, 0.04), (u1, 0.96), (u0, 0.96)]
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

    # 1. Cockpit Tub Floor, Bulkheads & Left/Right Consoles
    make_box("F16_Cockpit_Floor", (0.0, 3.42, z_fl - 0.03), (0.86, 2.38, 0.06), col, mats["cockpit_dark"])
    make_box("F16_Cockpit_RearBulkhead", (0.0, 2.24, z_fl + 0.42), (0.84, 0.08, 0.88), col, mats["cockpit_dark"])
    for side, tag in ((-1.0, "L"), (1.0, "R")):
        make_box(
            f"F16_Cockpit_Console_{tag}",
            (side * 0.34, 3.45, z_fl + 0.28),
            (0.22, 1.85, 0.48),
            col,
            mats["cockpit_dark"],
            bevel=0.015,
        )

    # 2. ACES II Ejection Seat (Exact 30-deg Recline for 9G Tolerance)
    # Seat pan + tilted backrest + drogue chute headbox + side rails + ejection handle
    make_box("F16_ACESII_Pan", (0.0, y_seat + 0.08, z_fl + 0.14), (0.44, 0.46, 0.12), col, mats["seat_cushion"], bevel=0.02)
    # Backrest tilts AFT (negative Y with increasing Z) by 30 deg -> rotation around X = +recline
    back_len = 0.82
    by_mid = y_seat - 0.12 - 0.5 * back_len * math.sin(recline)
    bz_mid = z_fl + 0.18 + 0.5 * back_len * math.cos(recline)
    make_box(
        "F16_ACESII_Backrest",
        (0.0, by_mid, bz_mid),
        (0.42, 0.10, back_len),
        col,
        mats["seat_cushion"],
        rot_euler=(recline, 0.0, 0.0),
        bevel=0.02,
    )
    # Headbox (drogue chute housing) continuing along exact 30-deg axis
    hy = y_seat - 0.12 - (back_len + 0.10) * math.sin(recline)
    hz = z_fl + 0.18 + (back_len + 0.10) * math.cos(recline)
    make_box(
        "F16_ACESII_Headbox",
        (0.0, hy, hz),
        (0.28, 0.16, 0.22),
        col,
        mats["cockpit_dark"],
        rot_euler=(recline, 0.0, 0.0),
        bevel=0.015,
    )
    for side, tag in ((-1.0, "L"), (1.0, "R")):
        make_tube_segment(
            f"F16_ACESII_Rail_{tag}",
            (side * 0.23, y_seat - 0.16, z_fl + 0.10),
            (side * 0.23, y_seat - 0.16 - 0.96 * math.sin(recline), z_fl + 0.10 + 0.96 * math.cos(recline)),
            0.018,
            0.018,
            col,
            mats["metal_alu"],
            segments=10,
        )
    # Center-thigh yellow/black ejection pull handle
    make_box("F16_ACESII_EjectHandle", (0.0, y_seat + 0.30, z_fl + 0.19), (0.09, 0.04, 0.04), col, mats["slime_light"])

    # 3. Instrument Panel, Glare Shield, Dual MFDs & ICP
    y_mip = 4.22
    z_mip = z_fl + 0.56
    make_box("F16_GlareShield", (0.0, y_mip + 0.14, z_mip + 0.18), (0.76, 0.42, 0.06), col, mats["cockpit_dark"], bevel=0.015)
    make_box(
        "F16_Instrument_Panel",
        (0.0, y_mip, z_mip - 0.04),
        (0.68, 0.12, 0.36),
        col,
        mats["cockpit_dark"],
        rot_euler=(math.radians(-16.0), 0.0, 0.0),
    )
    # Left MFD (FCR Radar) & Right MFD (HSD/ADI) mapped directly to packed 1024x1024 atlas
    _make_mfd_screen("F16_MFD_Left", (-0.17, y_mip - 0.065, z_mip - 0.01), 0.145, 0.145, math.radians(-16.0), 0.02, 0.49, col, mats["cockpit_mfd"])
    _make_mfd_screen("F16_MFD_Right", (0.17, y_mip - 0.065, z_mip - 0.01), 0.145, 0.145, math.radians(-16.0), 0.51, 0.98, col, mats["cockpit_mfd"])
    # Up-Front Controller (ICP) center block
    make_box("F16_ICP_Keypad", (0.0, y_mip - 0.03, z_mip + 0.08), (0.14, 0.10, 0.13), col, mats["cockpit_dark"], bevel=0.008)

    # 4. Wide-Angle Holographic HUD (WAR HUD) on Glare Shield
    y_hud = P.PARAMS["hud_y"]
    z_hud = P.PARAMS["hud_z"]
    make_box("F16_HUD_Projector", (0.0, y_hud + 0.06, z_hud - 0.08), (0.16, 0.20, 0.07), col, mats["cockpit_dark"], bevel=0.008)
    for side, tag in ((-1.0, "L"), (1.0, "R")):
        make_tube_segment(
            f"F16_HUD_Strut_{tag}",
            (side * 0.085, y_hud + 0.02, z_hud - 0.05),
            (side * 0.085, y_hud - 0.06, z_hud + 0.13),
            0.007,
            0.006,
            col,
            mats["cockpit_dark"],
            segments=8,
        )
    # Dichroic single-sheet HUD combiner glass angled 45 deg
    make_box(
        "F16_HUD_CombinerGlass",
        (0.0, y_hud - 0.02, z_hud + 0.05),
        (0.16, 0.004, 0.17),
        col,
        mats["hud_glass"],
        rot_euler=(math.radians(42.0), 0.0, 0.0),
    )

    # 5. Right-Hand Force-Sensing Sidestick & Left-Hand HOTAS Throttle + Pedals
    make_tube_segment("F16_Sidestick_Grip", (0.31, 3.68, z_fl + 0.52), (0.31, 3.71, z_fl + 0.67), 0.018, 0.022, col, mats["cockpit_dark"], segments=10)
    make_box("F16_HOTAS_Throttle", (-0.31, 3.74, z_fl + 0.55), (0.09, 0.065, 0.055), col, mats["cockpit_dark"], bevel=0.01)
    for side, tag in ((-1.0, "L"), (1.0, "R")):
        make_box(f"F16_Rudder_Pedal_{tag}", (side * 0.14, 4.18, z_fl + 0.14), (0.09, 0.025, 0.14), col, mats["metal_alu"])

    # 6. Frameless Single-Sheet Gold-Tinted Polycarbonate Bubble Canopy under Canopy_Pivot
    y_ch = P.PARAMS["canopy_y_hinge"]
    _, z_sill_h, _ = P.canopy_arch_at_y(y_ch)
    canopy_piv = create_pivot_empty("Canopy_Pivot", (0.0, y_ch, z_sill_h), col, size=0.22)

    # Build smooth teardrop bubble canopy strictly as a SINGLE-SHEET glazing shell
    y_can_stations = [
        P.PARAMS["canopy_y_front"],
        4.55, 4.30, 3.98, 3.62, 3.24, 2.86, 2.48,
        P.PARAMS["canopy_y_rear"],
    ]
    can_rings = []
    n_arc = 19
    for y in y_can_stations:
        hw, zs, zc = P.canopy_arch_at_y(y)
        ring = []
        for i in range(n_arc):
            # Semi-elliptical arch from starboard sill (-pi/2 -> +pi/2)
            phi = -0.5 * math.pi + math.pi * (i / (n_arc - 1))
            px = hw * math.sin(phi)
            pz = zs + (zc - zs) * (math.cos(phi) ** 0.85)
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

    # Slim canopy base sill frame rail + rear bow arch (zero front windshield bow — authentic F-16!)
    sill_objs: list[bpy.types.Object] = [canopy_glass]
    for side, tag in ((-1.0, "L"), (1.0, "R")):
        for idx_s in range(len(y_can_stations) - 1):
            y0, y1 = y_can_stations[idx_s], y_can_stations[idx_s + 1]
            hw0, zs0, _ = P.canopy_arch_at_y(y0)
            hw1, zs1, _ = P.canopy_arch_at_y(y1)
            seg = make_tube_segment(
                f"F16_Canopy_Sill_{tag}_{idx_s}",
                (side * hw0, y0, zs0),
                (side * hw1, y1, zs1),
                0.018,
                0.018,
                col,
                mats["dark_trim"],
                segments=8,
            )
            sill_objs.append(seg)

    group_with_origin(canopy_piv, sill_objs)
    pivots["Canopy_Pivot"] = canopy_piv
    return pivots
