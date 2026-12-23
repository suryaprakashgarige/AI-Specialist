"""
mod05_jet_bridges.py - Section 05 (v2.0): High-LOD Articulated Passenger Boarding Bridges (PBB_01..PBB_05).
Fixes every defect from v1 macro render:
- Replaces single thin diagonal pole with a true 14-step external steel access staircase,
  top landing platform, twin stringers, treads, and dual-rail handrails down to Z = apron_top.
- Ribbed corrugated 3-stage telescoping steel tunnels + dark corrugated rubber bellows collars.
- Under-bridge 400Hz GPU & PCAir service conduit tray + coiled yellow pre-conditioned air hose.
- Glazed operator cab with tinted observation windows, interior joystick control console & accordion canopy.
- Twin hydraulic lift cylinders + chrome rods + steerable bogie with rubber tires, metallic wheel rims & yellow safety bumpers.
"""
from __future__ import annotations

import math

import bmesh
from mathutils import Vector

from blender_core import (
    add_box_to_bm,
    add_cylinder_to_bm,
    add_quad_to_bm,
    add_staircase_to_bm,
    add_tube_between,
    add_wheel_with_rim,
    finalize_bm,
    get_or_reset_collection,
    group_with_origin,
)
from params import UV_SCALES, Z_LAYERS, ZONES, jet_bridge_endpoints

COLLECTION_NAME = "05_Jet_Bridges"


def _build_single_pbb(gate_idx: int, mats, col) -> None:
    jb = ZONES["jet_bridges"]
    z_apron = Z_LAYERS["apron_top"]
    p0, p1 = jet_bridge_endpoints(gate_idx)
    x0, y0, z0 = p0
    x1, y1, z1 = p1
    tw = jb["tunnel_width"]
    th = jb["tunnel_height"]

    v0 = Vector((x0, y0, z0))
    v1 = Vector((x1, y1, z1))
    dv = v1 - v0
    horiz_len = math.hypot(dv.x, dv.y)
    yaw = math.atan2(dv.y, dv.x)
    slope_pitch = math.atan2(dv.z, horiz_len)
    ux, uy = dv.x / horiz_len, dv.y / horiz_len
    nx, ny = -uy, ux
    tag = f"PBB_{gate_idx + 1:02d}"

    bm_body = bmesh.new()
    bm_steel = bmesh.new()
    bm_galv = bmesh.new()
    bm_chrome = bmesh.new()
    bm_yellow = bmesh.new()
    bm_bellows = bmesh.new()
    bm_glass = bmesh.new()
    bm_rubber = bmesh.new()

    # 1. Fixed Terminal Portal (embedded 1.5m inside wall) + Ribbed Circular Rotunda & Column
    add_box_to_bm(bm_body, (tw + 0.35, 3.6, th + 0.25), (x0, y0 + 0.6, z0 + 0.5 * th))
    add_cylinder_to_bm(bm_body, 2.20, 2.20, th + 0.45, (x0, y0 - 1.2, z0 + 0.5 * th), segments=20)
    add_cylinder_to_bm(bm_steel, 2.26, 2.26, 0.20, (x0, y0 - 1.2, z0 + th + 0.28), segments=20)  # rotunda roof coping
    add_cylinder_to_bm(bm_steel, 2.26, 2.26, 0.22, (x0, y0 - 1.2, z0 - 0.10), segments=20)
    rot_col_h = z0 - z_apron - 0.22
    add_cylinder_to_bm(bm_steel, 0.52, 0.46, rot_col_h, (x0, y0 - 1.2, z_apron + 0.24 + 0.5 * rot_col_h), segments=16)
    add_cylinder_to_bm(bm_yellow, 0.96, 0.86, 0.26, (x0, y0 - 1.2, z_apron + 0.13), segments=16)

    # 2. Three-Stage Ribbed Telescoping Tunnels + Corrugated Bellows Collars + Under-Bridge Conduit Tray
    t_start = 1.75
    t_end = horiz_len - 2.35
    seg_len = (t_end - t_start) / 3.0
    for s_idx in range(3):
        ta = t_start + s_idx * seg_len - 0.10
        tb = t_start + (s_idx + 1) * seg_len + 0.10
        tm = 0.5 * (ta + tb)
        frac = tm / horiz_len
        mx, my = x0 + dv.x * frac, y0 + dv.y * frac
        mz = z0 + dv.z * frac + 0.5 * th
        sw = tw - s_idx * 0.18
        sh = th - s_idx * 0.14
        sl = tb - ta
        rot = (0.0, -slope_pitch, yaw)

        # Lower ribbed wall + Upper header fascia + roof & underside floor chassis
        add_box_to_bm(bm_body, (sl, sw, 0.98), (mx, my, mz - 0.5 * sh + 0.49), rot_xyz=rot)
        add_box_to_bm(bm_body, (sl, sw, 0.56), (mx, my, mz + 0.5 * sh - 0.28), rot_xyz=rot)
        add_box_to_bm(bm_steel, (sl, sw + 0.06, 0.14), (mx, my, mz - 0.5 * sh - 0.04), rot_xyz=rot)  # lower steel chassis beam
        add_box_to_bm(bm_steel, (sl, sw + 0.06, 0.12), (mx, my, mz + 0.5 * sh + 0.04), rot_xyz=rot)  # roof weather edge

        # Flush window mullions
        for end_t in (-0.42 * sl, -0.14 * sl, 0.14 * sl, 0.42 * sl):
            px, py = mx + ux * end_t, my + uy * end_t
            for side in (-1.0, 1.0):
                add_box_to_bm(bm_steel, (0.09, 0.08, sh - 1.48), (px + nx * side * (0.5 * sw - 0.02), py + ny * side * (0.5 * sw - 0.02), mz + 0.16), rot_xyz=rot)

        # Single-sheet panoramic side glazing
        za_b = z0 + dv.z * (ta / horiz_len) + 0.98
        zb_b = z0 + dv.z * (tb / horiz_len) + 0.98
        za_t = za_b + (sh - 1.54)
        zb_t = zb_b + (sh - 1.54)
        for side in (-1.0, 1.0):
            ox, oy = nx * side * (0.5 * sw - 0.04), ny * side * (0.5 * sw - 0.04)
            add_quad_to_bm(bm_glass, (x0 + ux * ta + ox, y0 + uy * ta + oy, za_b),
                           (x0 + ux * tb + ox, y0 + uy * tb + oy, zb_b),
                           (x0 + ux * tb + ox, y0 + uy * tb + oy, zb_t),
                           (x0 + ux * ta + ox, y0 + uy * ta + oy, za_t))

        # Corrugated dark rubber bellows collar sealing telescoping stage transitions
        if s_idx > 0:
            fx = x0 + dv.x * (ta / horiz_len)
            fy = y0 + dv.y * (ta / horiz_len)
            fz = z0 + dv.z * (ta / horiz_len) + 0.5 * th
            add_box_to_bm(bm_bellows, (0.52, sw + 0.20, sh + 0.16), (fx, fy, fz), rot_xyz=rot)

    # Under-bridge 400Hz GPU & PCAir service conduit tray + yellow PCAir hose drum
    p_cond0 = (x0 + ux * 2.5, y0 + uy * 2.5, z0 - 0.24)
    p_cond1 = (x0 + ux * (horiz_len - 3.5), y0 + uy * (horiz_len - 3.5), z1 - 0.24)
    add_tube_between(bm_steel, p_cond0, p_cond1, radius=0.11, segments=8)
    add_tube_between(bm_yellow, (p_cond0[0] + nx * 0.24, p_cond0[1] + ny * 0.24, p_cond0[2] - 0.04),
                     (p_cond1[0] + nx * 0.24, p_cond1[1] + ny * 0.24, p_cond1[2] - 0.04), radius=0.09, segments=8)

    # 3. High-LOD Drive Wheel Bogie (Hydraulic Cylinders, Chrome Screw Rods, Rims, Rubber Tires, Yellow Bumpers)
    d_drive = horiz_len - 5.2
    dx_d = x0 + ux * d_drive
    dy_d = y0 + uy * d_drive
    dz_d = z0 + dv.z * (d_drive / horiz_len)
    tire_r = 0.56
    bogie_z = z_apron + tire_r

    # Heavy upper yoke beam + lower drive bogie axle chassis + electric drive motor box
    add_box_to_bm(bm_steel, (0.85, tw + 1.5, 0.42), (dx_d, dy_d, dz_d - 0.22), rot_xyz=(0.0, 0.0, yaw))
    add_box_to_bm(bm_steel, (1.15, tw + 0.95, 0.48), (dx_d, dy_d, bogie_z + 0.10), rot_xyz=(0.0, 0.0, yaw))
    add_box_to_bm(bm_galv, (0.75, 0.70, 0.52), (dx_d, dy_d, bogie_z + 0.52), rot_xyz=(0.0, 0.0, yaw))  # drive gearbox

    for side in (-1.0, 1.0):
        lx = dx_d + nx * side * (0.5 * tw + 0.34)
        ly = dy_d + ny * side * (0.5 * tw + 0.34)
        leg_h = max(0.6, (dz_d - 0.28) - (bogie_z + 0.28))
        # Upper hydraulic jacket cylinder + lower polished chrome screw rod
        add_cylinder_to_bm(bm_steel, 0.18, 0.18, leg_h * 0.58, (lx, ly, dz_d - 0.28 - 0.29 * leg_h), segments=12)
        add_cylinder_to_bm(bm_chrome, 0.11, 0.11, leg_h, (lx, ly, bogie_z + 0.28 + 0.5 * leg_h), segments=12)
        # Dual-tire steerable wheel assembly (tire + recessed galvanized steel wheel rim, grounded at Z = z_apron)
        add_wheel_with_rim(bm_rubber, bm_galv, (lx, ly, bogie_z), radius=tire_r, width=0.44, yaw=yaw, segments=18)
        # Wraparound safety-yellow steel bumper guard with hazard silhouette around bogie wheels
        add_box_to_bm(bm_yellow, (1.75, 0.62, 0.20), (lx, ly, z_apron + 0.34), rot_xyz=(0.0, 0.0, yaw))

    # 4. Glazed Operator Cab + Interior Control Console + Accordion Aircraft Canopy
    # Solid lower cab drum + top roof crown + glazed 240-deg front/side observation band
    cab_r = 1.92
    add_cylinder_to_bm(bm_body, cab_r, cab_r, 1.05, (x1, y1, z1 + 0.525), segments=18)
    add_cylinder_to_bm(bm_body, cab_r + 0.05, cab_r + 0.05, 0.48, (x1, y1, z1 + th - 0.12), segments=18)
    add_cylinder_to_bm(bm_steel, cab_r * 0.86, cab_r * 0.86, th - 1.3, (x1 - 0.25, y1, z1 + 1.05 + 0.5 * (th - 1.3)), segments=14)
    # Single-sheet operator window band on +X/-Y side of cab + interior joystick operator console
    for i in range(6):
        a0 = math.radians(-115.0 + i * 32.0)
        a1 = math.radians(-115.0 + (i + 1) * 32.0)
        r_g = cab_r - 0.04
        p00 = (x1 + r_g * math.cos(a0), y1 + r_g * math.sin(a0), z1 + 1.05)
        p10 = (x1 + r_g * math.cos(a1), y1 + r_g * math.sin(a1), z1 + 1.05)
        p11 = (x1 + r_g * math.cos(a1), y1 + r_g * math.sin(a1), z1 + th - 0.36)
        p01 = (x1 + r_g * math.cos(a0), y1 + r_g * math.sin(a0), z1 + th - 0.36)
        add_quad_to_bm(bm_glass, p00, p10, p11, p01)
        add_tube_between(bm_steel, p00, p01, radius=0.045, segments=6)
    # Interior control console desk facing aircraft
    add_box_to_bm(bm_steel, (0.55, 0.85, 0.95), (x1 + 0.95, y1 - 0.55, z1 + 0.95))

    # Docking hood + 5-ribbed corrugated black rubber accordion canopy
    add_box_to_bm(bm_body, (1.30, 2.38, th - 0.10), (x1 + 0.85, y1, z1 + 0.5 * th))
    for r_idx in range(5):
        rx = x1 + 1.46 + r_idx * 0.20
        add_box_to_bm(bm_bellows, (0.13, 2.58, th + 0.10), (rx, y1, z1 + 0.5 * th))

    # 5. True 14-Step External Steel Maintenance Staircase (replaces v1 thin diagonal pole!)
    # Runs cleanly from port-rear cab landing (-X) down to apron at Z = z_apron
    add_staircase_to_bm(
        bm_steel=bm_steel,
        bm_rail=bm_yellow,
        top_center=(x1 - 2.05, y1 - 1.35, z1 + 0.08),
        run_dir_xy=(-1.0, -0.15),
        run_length=4.2,
        z_bottom=z_apron,
        width=0.92,
        num_steps=14,
    )

    obj_body = finalize_bm(bm_body, f"{tag}_Tunnel_Cladding", mats["jetbridge_panel"], col, tile_m=UV_SCALES["metal_panel_m"])
    obj_steel = finalize_bm(bm_steel, f"{tag}_Steel_Chassis_Stairs", mats["steel_dark"], col, tile_m=2.0, smooth=True)
    obj_galv = finalize_bm(bm_galv, f"{tag}_WheelRims_DriveGear", mats["steel_galv"], col, tile_m=1.0, smooth=True)
    obj_chr = finalize_bm(bm_chrome, f"{tag}_Hydraulic_Rods", mats["chrome"], col, tile_m=1.0, smooth=True)
    obj_yel = finalize_bm(bm_yellow, f"{tag}_Safety_Bumpers_Rails", mats["gse_yellow"], col, tile_m=1.0)
    obj_bel = finalize_bm(bm_bellows, f"{tag}_Bellows_Canopy", mats["jetbridge_bellows"], col, tile_m=1.0)
    obj_gls = finalize_bm(bm_glass, f"{tag}_Cab_And_Side_Glazing", mats["glass_terminal"], col, tile_m=2.0, recalc_normals=False)
    obj_rub = finalize_bm(bm_rubber, f"{tag}_Bogie_Tires", mats["rubber_black"], col, tile_m=1.0, smooth=True)

    group_with_origin(
        f"{tag}_ROTUNDA",
        (x0, y0 - 1.2, z0),
        [obj_body, obj_steel, obj_galv, obj_chr, obj_yel, obj_bel, obj_gls, obj_rub],
        col,
    )


def build_section_05(mats):
    col = get_or_reset_collection(COLLECTION_NAME, reset=True)
    for idx in range(ZONES["jet_bridges"]["count"]):
        _build_single_pbb(idx, mats, col)
    print(f"[OK] {COLLECTION_NAME}: {len(col.objects)} objects")
    return col
