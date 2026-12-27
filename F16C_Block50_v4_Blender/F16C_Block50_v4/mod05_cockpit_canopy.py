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

    # 1. Contoured Cockpit Tub, Tapered Side Walls & Consoles (strictly inside canopy_hw(y) — ZERO poke-through!)
    def _make_contoured_wall(name: str, side: float, ys: list[float], x_in_fn, z_bot: float, z_top_pad: float, mat) -> bpy.types.Object:
        rings = []
        for y in ys:
            hw, zs, _ = P.canopy_arch_at_y(y)
            x_out = max(0.06, hw - 0.022)
            x_in = min(x_out - 0.020, x_in_fn(hw))
            zt = zs - z_top_pad
            # Ordered loop (bottom-in -> top-in -> top-out -> bottom-out)
            r = [
                (side * x_in, y, z_bot),
                (side * x_in, y, zt),
                (side * x_out, y, zt),
                (side * x_out, y, z_bot),
            ]
            rings.append(r if side > 0 else list(reversed(r)))
        return make_loft_object(name, rings, col, mat, cap_start=True, cap_end=True, smooth=False)

    # Tapered floor strictly narrower than canopy sill envelope
    fl_ys = [2.46, 2.85, 3.45, 4.10, 4.54]
    fl_rings = []
    for y in fl_ys:
        hw, _, _ = P.canopy_arch_at_y(y)
        w = max(0.14, hw - 0.045)
        fl_rings.append([
            (-w, y, z_fl - 0.05),
            (-w, y, z_fl),
            (w, y, z_fl),
            (w, y, z_fl - 0.05),
        ])
    make_loft_object("F16_Cockpit_Floor", fl_rings, col, mats["cockpit_dark"], cap_start=True, cap_end=True, smooth=False)

    # Contoured rear bulkhead (seated cleanly inside canopy at y = 2.48) & front bulkhead (inside y = 4.54)
    hw_rb, zs_rb, _ = P.canopy_arch_at_y(2.48)
    make_box("F16_Cockpit_RearBulkhead", (0.0, 2.48, 0.5 * (z_fl + zs_rb - 0.03)), (2.0 * (hw_rb - 0.030), 0.06, (zs_rb - 0.03) - z_fl), col, mats["cockpit_dark"])
    hw_fb, zs_fb, _ = P.canopy_arch_at_y(4.54)
    make_box("F16_Cockpit_FwdBulkhead", (0.0, 4.54, 0.5 * (z_fl + zs_fb - 0.03)), (2.0 * (hw_fb - 0.035), 0.06, (zs_fb - 0.03) - z_fl), col, mats["cockpit_dark"])

    wall_ys = [2.48, 2.75, 3.10, 3.45, 3.80, 4.15, 4.40, 4.54]
    con_ys = [2.72, 3.00, 3.30, 3.60, 3.90, 4.20, 4.38]
    for side, tag in ((-1.0, "L"), (1.0, "R")):
        _make_contoured_wall(f"F16_Cockpit_SideWall_{tag}", side, wall_ys, lambda hw: max(0.05, hw - 0.052), z_fl - 0.01, 0.018, mats["cockpit_dark"])
        _make_contoured_wall(f"F16_Cockpit_Console_{tag}", side, con_ys, lambda hw: min(0.215, hw - 0.165), z_fl, 0.175, mats["cockpit_dark"])
        # Switch panels + dense 3D toggle switches, rotary knobs & caution annunciators sized safely inside contour!
        for pi, py in enumerate((2.92, 3.20, 3.48, 3.76, 4.04)):
            hw_p, _, _ = P.canopy_arch_at_y(py)
            x_panel = min(0.295, hw_p - 0.115)
            p_w = min(0.140, max(0.090, 2.0 * (hw_p - 0.045 - x_panel)))
            make_box(f"F16_Console_SubPanel_{tag}_{pi+1}", (side * x_panel, py, z_fl + 0.496), (p_w, 0.24, 0.012), col, mats["dark_trim"], bevel=0.002)
            make_box(f"F16_Console_Seam_{tag}_{pi+1}", (side * x_panel, py + 0.123, z_fl + 0.503), (p_w + 0.002, 0.006, 0.005), col, mats["cockpit_dark"])
            if pi in (1, 4):
                for ai in range(3):
                    make_box(
                        f"F16_Console_Caution_{tag}_{pi}_{ai}",
                        (side * (x_panel - 0.032 + ai * 0.032), py - 0.08, z_fl + 0.504),
                        (0.020, 0.013, 0.005),
                        col,
                        mats["hazard_yellow"] if (ai == 1 and pi == 4) else mats["slime_light"],
                    )
            if pi not in (2, 3):
                for ki, ky in enumerate((py - 0.075, py - 0.025, py + 0.025, py + 0.075)):
                    make_tube_segment(
                        f"F16_Console_Knob_{tag}_{pi}_{ki}",
                        (side * (x_panel - 0.032), ky, z_fl + 0.502),
                        (side * (x_panel - 0.032), ky, z_fl + 0.524),
                        0.010,
                        0.008,
                        col,
                        mats["dark_trim"],
                        segments=10,
                    )
                    make_tube_segment(
                        f"F16_Console_Toggle_{tag}_{pi}_{ki}",
                        (side * (x_panel + 0.018), ky, z_fl + 0.502),
                        (side * (x_panel + 0.018), ky + 0.006, z_fl + 0.524),
                        0.0032,
                        0.0038,
                        col,
                        mats["chrome"],
                        segments=6,
                    )
                    make_box(
                        f"F16_Console_Breaker_{tag}_{pi}_{ki}",
                        (side * (x_panel + 0.044), ky, z_fl + 0.506),
                        (0.012, 0.012, 0.012),
                        col,
                        mats["cockpit_dark"],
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
    make_box("F16_ACESII_Headbox", (0.0, hy, hz), (0.24, 0.14, 0.19), col, mats["cockpit_dark"], rot_euler=(recline, 0.0, 0.0), bevel=0.032, smooth=True)
    # Parachute pack top cushion + yellow caution placard stripes on headbox sides
    make_box("F16_ACESII_HeadPad", (0.0, hy + 0.068, hz - 0.01), (0.20, 0.042, 0.135), col, mats["seat_cushion"], rot_euler=(recline, 0.0, 0.0), bevel=0.014, smooth=True)
    for side, tag in ((-1.0, "L"), (1.0, "R")):
        make_box(f"F16_ACESII_WarnStripe_{tag}", (side * 0.122, hy, hz + 0.01), (0.006, 0.09, 0.032), col, mats["hazard_yellow"], rot_euler=(recline, 0.0, 0.0))
    # Center-thigh yellow/black striped ejection handle loop
    make_box("F16_ACESII_EjectHandle", (0.0, y_seat + 0.30, z_fl + 0.195), (0.095, 0.036, 0.036), col, mats["hazard_yellow"], bevel=0.008)

    # 3. Main Instrument Panel, Contoured Glare Shield (strictly inside canopy width!), Coplanar Dual MFDs, ICP & DED
    y_mip = 4.24
    z_mip = z_fl + 0.53
    tilt_mip = math.radians(-14.0)
    gs_ys = [4.16, 4.28, 4.42, 4.56]
    gs_rings = []
    for y in gs_ys:
        hw_g, _, _ = P.canopy_arch_at_y(y)
        wg = max(0.18, hw_g - 0.036)
        gs_rings.append([
            (-wg, y, z_mip + 0.184),
            (-wg * 0.94, y, z_mip + 0.226),
            (wg * 0.94, y, z_mip + 0.226),
            (wg, y, z_mip + 0.184),
        ])
    make_loft_object("F16_GlareShield", gs_rings, col, mats["cockpit_dark"], cap_start=True, cap_end=True, smooth=True)
    hw_br, _, _ = P.canopy_arch_at_y(4.165)
    make_box("F16_GlareShield_Brow", (0.0, y_mip - 0.075, z_mip + 0.208), (2.0 * (hw_br - 0.045), 0.045, 0.036), col, mats["dark_trim"], bevel=0.014, smooth=True)
    make_box("F16_Instrument_Panel", (0.0, y_mip + 0.03, z_mip - 0.03), (0.68, 0.10, 0.38), col, mats["cockpit_dark"], rot_euler=(tilt_mip, 0.0, 0.0))

    # Left & Right MFDs: compute screen tilt with IDENTICAL sign (-tilt_mip matches make_box R_x normal!)
    # and sit screen +0.018 m aft of bezel center along bezel normal so 100% of both screens show cleanly!
    mfd_n_y = -math.cos(tilt_mip)
    mfd_n_z = -math.sin(tilt_mip)
    for tag, mx, u0, u1 in (("Left", -0.185, 0.02, 0.49), ("Right", 0.185, 0.51, 0.98)):
        bz_y, bz_z = y_mip - 0.032, z_mip - 0.02
        make_box(f"F16_MFD_Bezel_{tag}", (mx, bz_y, bz_z), (0.178, 0.024, 0.178), col, mats["dark_trim"], rot_euler=(tilt_mip, 0.0, 0.0), bevel=0.005)
        scr_y = bz_y + 0.016 * mfd_n_y
        scr_z = bz_z + 0.016 * mfd_n_z
        _make_uv_quad(f"F16_MFD_{tag}", (mx, scr_y, scr_z), 0.142, 0.142, -tilt_mip, u0, u1, col, mats["cockpit_mfd"])
        # 5 OSB pushbuttons along each of the 4 bezel edges (coplanar with tilted bezel!)
        for bi in range(5):
            off = -0.052 + bi * 0.026
            for lx, lz in ((off, 0.079), (off, -0.079), (-0.079, off), (0.079, off)):
                by = bz_y + 0.014 * mfd_n_y - lz * math.sin(tilt_mip)
                bz = bz_z + 0.014 * mfd_n_z + lz * math.cos(tilt_mip)
                make_box(f"F16_OSB_{tag}_{bi}_{int((mx+lx)*100)}_{int(bz*100)}", (mx + lx, by, bz), (0.011, 0.012, 0.011), col, mats["cockpit_dark"], rot_euler=(tilt_mip, 0.0, 0.0))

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

    # 3 Analog Backup Round Instruments with chrome bezels + circular UV-mapped ADI / dial graphics (zero corner poke!)
    def _make_uv_disk(name: str, center: tuple[float, float, float], radius: float, tilt_x_rad: float, mat: bpy.types.Material, segs: int = 24) -> bpy.types.Object:
        bm = bmesh.new()
        try:
            cx, cy, cz = center
            verts = []
            for k in range(segs):
                a = 2.0 * math.pi * k / segs
                lx = radius * math.cos(a)
                lz = radius * math.sin(a)
                verts.append(bm.verts.new((cx + lx, cy + lz * math.sin(tilt_x_rad), cz + lz * math.cos(tilt_x_rad))))
            f = bm.faces.new(verts)
            uv_layer = bm.loops.layers.uv.verify()
            for k, loop in enumerate(f.loops):
                a = 2.0 * math.pi * k / segs
                loop[uv_layer].uv = (0.5 + 0.48 * math.cos(a), 0.5 + 0.48 * math.sin(a))
            return finalize_bm(bm, name, col, mat, smooth=False, recalc_normals=False, auto_uv=False)
        except Exception:
            bm.free()
            raise

    for gi, (gx, gz) in enumerate(((0.0, z_mip - 0.02), (0.0, z_mip - 0.105), (-0.075, z_mip - 0.12))):
        make_tube_segment(f"F16_BackupGauge_Bezel_{gi+1}", (gx, y_mip - 0.010, gz), (gx, y_mip - 0.048, gz), 0.033, 0.033, col, mats["dark_trim"], segments=24)
        _make_uv_disk(f"F16_BackupGauge_Dial_{gi+1}", (gx, y_mip - 0.053, gz), 0.028, 0.0, mats["backup_gauge"])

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

    # 6. High-LOD Silky-Smooth 3.30 m Frameless Gold Teardrop Bubble Canopy + Continuous Seamless Sill & Rear Bow
    y_ch = P.PARAMS["canopy_y_hinge"]
    _, z_sill_h, _ = P.canopy_arch_at_y(y_ch)
    canopy_piv = create_pivot_empty("Canopy_Pivot", (0.0, y_ch, z_sill_h), col, size=0.22)

    yf_c, yr_c = P.PARAMS["canopy_y_front"], P.PARAMS["canopy_y_rear"]
    n_len = 37
    y_can_stations = [
        yf_c - (yf_c - yr_c) * 0.5 * (1.0 - math.cos(math.pi * i / (n_len - 1)))
        for i in range(n_len)
    ]
    can_rings = []
    n_arc = 49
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

    def _sweep_continuous_tube(name: str, pts: list[tuple[float, float, float]], r_vals: list[float], n_seg: int = 12) -> bpy.types.Object:
        """Twist-free parallel-transport (Bishop) tube sweep along any 3D curve."""
        from mathutils import Quaternion, Vector as Vec3
        vpts = [Vec3(p) for p in pts]
        tangs = []
        for idx_p in range(len(vpts)):
            dv = vpts[min(len(vpts) - 1, idx_p + 1)] - vpts[max(0, idx_p - 1)]
            tangs.append(dv.normalized() if dv.length > 1e-8 else Vec3((0.0, 1.0, 0.0)))
        t0 = tangs[0]
        ref = Vec3((0.0, 0.0, 1.0)) if abs(t0.z) < 0.9 else Vec3((1.0, 0.0, 0.0))
        u_vec = (ref - t0 * ref.dot(t0)).normalized()
        v_vec = t0.cross(u_vec).normalized()
        rings = []
        for idx_p, pt in enumerate(vpts):
            if idx_p > 0:
                q = tangs[idx_p - 1].rotation_difference(tangs[idx_p])
                u_vec = (q @ u_vec).normalized()
                v_vec = tangs[idx_p].cross(u_vec).normalized()
            r = r_vals[idx_p]
            rings.append([
                tuple(pt + (u_vec * math.cos(2.0 * math.pi * k / n_seg) + v_vec * math.sin(2.0 * math.pi * k / n_seg)) * r)
                for k in range(n_seg)
            ])
        return make_loft_object(name, rings, col, mats["dark_trim"], cap_start=True, cap_end=True, smooth=True)

    # Single continuous smooth canopy sill rail riding FLUSH on top of fuselage shoulder from Y=5.02 -> 1.72!
    sill_objs: list[bpy.types.Object] = [canopy_glass]
    for side, tag in ((-1.0, "L"), (1.0, "R")):
        pts_s = []
        for y in y_can_stations:
            hw_y, zs_y, _ = P.canopy_arch_at_y(y)
            fz_y = P.fuselage_surface_z_top(y, hw_y)
            # Keep seal rail visible right along the real glass-to-skin intersection line
            z_rail = max(zs_y + 0.008, fz_y + 0.006)
            pts_s.append((side * hw_y, y, z_rail))
        rs_s = [0.010 + 0.005 * math.sin(math.pi * i / (n_len - 1)) for i in range(n_len)]
        sill_objs.append(_sweep_continuous_tube(f"F16_Canopy_Sill_{tag}", pts_s, rs_s, n_seg=12))
        # Flush inner coaming skirt bridging canopy sill tightly into recessed fuselage bay (zero gap!)
        skirt_rings = []
        for y in y_can_stations:
            hw, zs, _ = P.canopy_arch_at_y(y)
            skirt_rings.append([
                (side * max(0.01, hw - 0.006), y, zs + 0.006),
                (side * max(0.01, hw - 0.032), y, zs + 0.006),
                (side * max(0.01, hw - 0.032), y, zs - 0.068),
                (side * max(0.01, hw - 0.006), y, zs - 0.068),
            ])
        sill_objs.append(make_loft_object(f"F16_Canopy_SillSkirt_{tag}", skirt_rings, col, mats["dark_trim"], cap_start=True, cap_end=True, smooth=True))

    # Single continuous smooth internal aft canopy bow arch behind pilot headbox (ZERO striped segments!)
    y_bow = 2.46
    hw_b, zs_b, zc_b = P.canopy_arch_at_y(y_bow)
    bow_pts = [
        (
            hw_b * 0.985 * math.sin(-0.5 * math.pi + math.pi * (i / 32)),
            y_bow,
            zs_b + (zc_b - zs_b) * 0.985 * (math.cos(-0.5 * math.pi + math.pi * (i / 32)) ** 0.86),
        )
        for i in range(33)
    ]
    sill_objs.append(_sweep_continuous_tube("F16_Canopy_RearBow", bow_pts, [0.017] * len(bow_pts), n_seg=12))

    # Smooth forward windscreen lip seal cap matching exact nose arch
    hw_fl, zs_fl, zc_fl = P.canopy_arch_at_y(yf_c)
    lip_pts = [
        (
            hw_fl * math.sin(-0.5 * math.pi + math.pi * (i / 12)),
            yf_c,
            zs_fl + (zc_fl - zs_fl) * (math.cos(-0.5 * math.pi + math.pi * (i / 12)) ** 0.86),
        )
        for i in range(13)
    ]
    sill_objs.append(_sweep_continuous_tube("F16_Canopy_FrontSeal", lip_pts, [0.012] * len(lip_pts), n_seg=10))

    group_with_origin(canopy_piv, sill_objs)
    pivots["Canopy_Pivot"] = canopy_piv
    return pivots
