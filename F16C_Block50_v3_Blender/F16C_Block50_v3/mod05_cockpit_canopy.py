"""
mod05_cockpit_canopy.py — High-detail VR / Flight-Simulator F-16C Block 50 cockpit:
  - Sealed matte-charcoal cockpit tub, side walls, switch consoles, glare shield
  - Iconic 30-deg reclined ACES II ejection seat
  - Proud dual MFDs with raised OSB button bezels (zero panel clipping!) + ICP + amber DED
  - Wide-angle holographic HUD projector, frame struts & dichroic combiner glass
  - Sculpted ergonomic F-16 force-sensing sidestick + split-rail HOTAS throttle + pedals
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

    # 1. Sealed Cockpit Tub Floor, Bulkheads, Side Walls & Switch Consoles
    make_box("F16_Cockpit_Floor", (0.0, 3.42, z_fl - 0.03), (0.90, 2.42, 0.06), col, mats["cockpit_dark"])
    make_box("F16_Cockpit_RearBulkhead", (0.0, 2.22, z_fl + 0.42), (0.88, 0.08, 0.88), col, mats["cockpit_dark"])
    make_box("F16_Cockpit_FwdBulkhead", (0.0, 4.56, z_fl + 0.34), (0.82, 0.08, 0.68), col, mats["cockpit_dark"])
    for side, tag in ((-1.0, "L"), (1.0, "R")):
        # Sealed inner side wall hiding fuselage cutout seams cleanly
        make_box(
            f"F16_Cockpit_SideWall_{tag}",
            (side * 0.44, 3.40, z_fl + 0.34),
            (0.05, 2.36, 0.72),
            col,
            mats["cockpit_dark"],
        )
        # Main angled instrument side console
        make_box(
            f"F16_Cockpit_Console_{tag}",
            (side * 0.33, 3.46, z_fl + 0.27),
            (0.21, 1.88, 0.46),
            col,
            mats["cockpit_dark"],
            bevel=0.012,
        )
        # Recessed switch panel blocks along console top
        for si, sy in enumerate((2.82, 3.16, 3.50, 3.84)):
            make_box(
                f"F16_Console_Panel_{tag}_{si+1}",
                (side * 0.32, sy, z_fl + 0.506),
                (0.15, 0.28, 0.016),
                col,
                mats["dark_trim"],
                bevel=0.003,
            )

    # 2. ACES II Ejection Seat (Exact 30-deg Recline for 9G Tolerance)
    make_box("F16_ACESII_Pan", (0.0, y_seat + 0.08, z_fl + 0.14), (0.44, 0.46, 0.12), col, mats["seat_cushion"], bevel=0.02)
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
    make_box("F16_ACESII_EjectHandle", (0.0, y_seat + 0.30, z_fl + 0.19), (0.09, 0.04, 0.04), col, mats["slime_light"])

    # 3. Main Instrument Panel, Glare Shield, Raised MFD Bezels, ICP & Amber DED
    y_mip = 4.24
    z_mip = z_fl + 0.54
    tilt_mip = math.radians(-14.0)
    make_box("F16_GlareShield", (0.0, y_mip + 0.14, z_mip + 0.20), (0.82, 0.44, 0.065), col, mats["cockpit_dark"], bevel=0.015)
    make_box(
        "F16_Instrument_Panel",
        (0.0, y_mip + 0.03, z_mip - 0.03),
        (0.74, 0.10, 0.38),
        col,
        mats["cockpit_dark"],
        rot_euler=(tilt_mip, 0.0, 0.0),
    )

    # Raised MFD Bezel Housings + Proud Glowing MFD Screens (Zero Clipping!)
    for tag, mx, u0, u1 in (("Left", -0.185, 0.02, 0.49), ("Right", 0.185, 0.51, 0.98)):
        make_box(
            f"F16_MFD_Bezel_{tag}",
            (mx, y_mip - 0.032, z_mip - 0.02),
            (0.172, 0.028, 0.172),
            col,
            mats["dark_trim"],
            rot_euler=(tilt_mip, 0.0, 0.0),
            bevel=0.005,
        )
        _make_mfd_screen(
            f"F16_MFD_{tag}",
            (mx, y_mip - 0.049, z_mip - 0.02),
            0.142,
            0.142,
            tilt_mip,
            u0,
            u1,
            col,
            mats["cockpit_mfd"],
        )

    # Center Up-Front Controller (ICP) + Backup Center Gauges + Right Glare-Shield DED
    make_box(
        "F16_ICP_Keypad",
        (0.0, y_mip - 0.045, z_mip + 0.10),
        (0.145, 0.085, 0.135),
        col,
        mats["dark_trim"],
        rot_euler=(tilt_mip, 0.0, 0.0),
        bevel=0.008,
    )
    for gi, gz in enumerate((z_mip - 0.04, z_mip - 0.12)):
        make_tube_segment(
            f"F16_Backup_Gauge_{gi+1}",
            (0.0, y_mip - 0.01, gz),
            (0.0, y_mip - 0.045, gz),
            0.034,
            0.034,
            col,
            mats["dark_trim"],
            segments=16,
        )
    # Amber Data Entry Display (DED) mounted on right glare shield eyebrow
    make_box("F16_DED_Housing", (0.24, y_mip - 0.03, z_mip + 0.14), (0.13, 0.07, 0.065), col, mats["dark_trim"], bevel=0.005)
    make_box("F16_DED_Screen", (0.24, y_mip - 0.066, z_mip + 0.14), (0.105, 0.006, 0.042), col, mats["ded_amber"])

    # 4. Wide-Angle Holographic HUD (WAR HUD) on Glare Shield
    y_hud = P.PARAMS["hud_y"]
    z_hud = P.PARAMS["hud_z"]
    make_box("F16_HUD_Projector", (0.0, y_hud + 0.05, z_hud - 0.085), (0.17, 0.22, 0.075), col, mats["cockpit_dark"], bevel=0.008)
    for side, tag in ((-1.0, "L"), (1.0, "R")):
        make_tube_segment(
            f"F16_HUD_Strut_{tag}",
            (side * 0.088, y_hud + 0.02, z_hud - 0.05),
            (side * 0.088, y_hud - 0.06, z_hud + 0.135),
            0.008,
            0.007,
            col,
            mats["dark_trim"],
            segments=10,
        )
    make_tube_segment(
        "F16_HUD_TopBar",
        (-0.088, y_hud - 0.06, z_hud + 0.135),
        (0.088, y_hud - 0.06, z_hud + 0.135),
        0.006,
        0.006,
        col,
        mats["dark_trim"],
        segments=8,
    )
    make_box(
        "F16_HUD_CombinerGlass",
        (0.0, y_hud - 0.02, z_hud + 0.05),
        (0.165, 0.004, 0.175),
        col,
        mats["hud_glass"],
        rot_euler=(math.radians(42.0), 0.0, 0.0),
    )

    # 5. Sculpted Right-Hand F-16 Sidestick, Left-Hand HOTAS Throttle & Rudder Pedals
    # Sidestick base boot + tilted ergonomic grip + top weapons-head + palm rest
    make_box("F16_Sidestick_Base", (0.31, 3.68, z_fl + 0.515), (0.075, 0.085, 0.032), col, mats["dark_trim"], bevel=0.006)
    make_tube_segment("F16_Sidestick_Shaft", (0.31, 3.68, z_fl + 0.525), (0.305, 3.705, z_fl + 0.645), 0.017, 0.021, col, mats["cockpit_dark"], segments=12)
    make_box("F16_Sidestick_Head", (0.303, 3.712, z_fl + 0.660), (0.048, 0.056, 0.042), col, mats["dark_trim"], rot_euler=(math.radians(-14.0), 0.0, 0.0), bevel=0.008)
    make_box("F16_Sidestick_PalmRest", (0.322, 3.665, z_fl + 0.555), (0.042, 0.045, 0.014), col, mats["dark_trim"], bevel=0.003)

    # HOTAS Throttle rail quadrant + angled arm + split ergonomic throttle grip
    make_box("F16_Throttle_Quadrant", (-0.31, 3.72, z_fl + 0.515), (0.095, 0.24, 0.034), col, mats["dark_trim"], bevel=0.005)
    make_tube_segment("F16_Throttle_Arm", (-0.31, 3.71, z_fl + 0.525), (-0.30, 3.75, z_fl + 0.605), 0.012, 0.012, col, mats["metal_alu"], segments=10)
    make_tube_segment("F16_HOTAS_ThrottleGrip", (-0.345, 3.76, z_fl + 0.610), (-0.255, 3.75, z_fl + 0.610), 0.022, 0.020, col, mats["cockpit_dark"], segments=14)

    for side, tag in ((-1.0, "L"), (1.0, "R")):
        make_box(f"F16_Rudder_Pedal_{tag}", (side * 0.14, 4.18, z_fl + 0.14), (0.09, 0.025, 0.14), col, mats["metal_alu"], bevel=0.004)

    # 6. Frameless Single-Sheet Gold-Tinted Polycarbonate Bubble Canopy under Canopy_Pivot
    y_ch = P.PARAMS["canopy_y_hinge"]
    _, z_sill_h, _ = P.canopy_arch_at_y(y_ch)
    canopy_piv = create_pivot_empty("Canopy_Pivot", (0.0, y_ch, z_sill_h), col, size=0.22)

    y_can_stations = [
        P.PARAMS["canopy_y_front"],
        4.55, 4.30, 3.98, 3.62, 3.24, 2.86, 2.48,
        P.PARAMS["canopy_y_rear"],
    ]
    can_rings = []
    n_arc = 21
    for y in y_can_stations:
        hw, zs, zc = P.canopy_arch_at_y(y)
        ring = []
        for i in range(n_arc):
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
                0.020,
                0.020,
                col,
                mats["dark_trim"],
                segments=8,
            )
            sill_objs.append(seg)

    # Rear canopy frame arch sealing aft edge cleanly to dorsal spine
    y_bow = 2.48
    hw_b, zs_b, zc_b = P.canopy_arch_at_y(y_bow)
    bow_pts = [
        (hw_b * math.sin(-0.5 * math.pi + math.pi * (i / 10)), y_bow, zs_b + (zc_b - zs_b) * (math.cos(-0.5 * math.pi + math.pi * (i / 10)) ** 0.85))
        for i in range(11)
    ]
    for bi in range(len(bow_pts) - 1):
        sill_objs.append(
            make_tube_segment(f"F16_Canopy_RearBow_{bi}", bow_pts[bi], bow_pts[bi + 1], 0.022, 0.022, col, mats["dark_trim"], segments=8)
        )

    group_with_origin(canopy_piv, sill_objs)
    pivots["Canopy_Pivot"] = canopy_piv
    return pivots
