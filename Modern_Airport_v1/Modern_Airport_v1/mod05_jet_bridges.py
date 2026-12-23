"""
mod05_jet_bridges.py - Section 05: Five Articulated Passenger Boarding Bridges (PBB_01..PBB_05).
- Anchored flush into terminal airside concourse (1.5m embedded portal -> zero daylight gap).
- 3-stage telescoping corrugated tunnels with single-sheet side glazing strips.
- Twin-leg screw drive column + steerable rubber bogie tires resting exactly on apron Z = 0.05 m.
- Rotating docking cab + black accordion rubber aircraft canopy aligned to A320neo L1 door.
- Named rig pivot Empties (`PBB_01_ROTUNDA` .. `PBB_05_ROTUNDA`) for Unity/Three.js animation.
"""
from __future__ import annotations

import math

import bmesh
from mathutils import Vector

from blender_core import (
    add_box_to_bm,
    add_cylinder_to_bm,
    add_quad_to_bm,
    add_tube_between,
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
    tag = f"PBB_{gate_idx + 1:02d}"

    bm_body = bmesh.new()
    bm_steel = bmesh.new()
    bm_glass = bmesh.new()
    bm_rubber = bmesh.new()

    # 1. Fixed terminal connector corridor (embedded 1.5m into terminal facade) + Circular Rotunda Pier
    add_box_to_bm(bm_body, (tw + 0.3, 3.6, th + 0.2), (x0, y0 + 0.6, z0 + 0.5 * th))
    add_cylinder_to_bm(bm_body, 2.15, 2.15, th + 0.4, (x0, y0 - 1.2, z0 + 0.5 * th), segments=18)
    # Rotunda vertical steel support column down to apron Z = 0.05
    rot_col_h = z0 - z_apron
    add_cylinder_to_bm(bm_steel, 0.52, 0.44, rot_col_h, (x0, y0 - 1.2, z_apron + 0.5 * rot_col_h), segments=14)
    add_cylinder_to_bm(bm_steel, 0.95, 0.85, 0.28, (x0, y0 - 1.2, z_apron + 0.14), segments=14)

    # 2. Three-stage telescoping tunnel segments from rotunda to cab
    ux = dv.x / horiz_len
    uy = dv.y / horiz_len
    nx = -uy
    ny = ux
    t_start = 1.6
    t_end = horiz_len - 2.2
    seg_len = (t_end - t_start) / 3.0
    for s_idx in range(3):
        ta = t_start + s_idx * seg_len - 0.15
        tb = t_start + (s_idx + 1) * seg_len + 0.15
        tm = 0.5 * (ta + tb)
        frac = tm / horiz_len
        mx = x0 + dv.x * frac
        my = y0 + dv.y * frac
        mz = z0 + dv.z * frac + 0.5 * th
        # Step tunnel width/height slightly per telescoping stage
        sw = tw - s_idx * 0.14
        sh = th - s_idx * 0.12
        sl = tb - ta
        rot = (0.0, -slope_pitch, yaw)
        # Main lower + upper opaque tunnel walls + roof/floor
        add_box_to_bm(bm_body, (sl, sw, 0.95), (mx, my, mz - 0.5 * sh + 0.475), rot_xyz=rot)
        add_box_to_bm(bm_body, (sl, sw, 0.55), (mx, my, mz + 0.5 * sh - 0.275), rot_xyz=rot)
        # Structural corner steel mullions
        for end_t in (-0.48 * sl, 0.0, 0.48 * sl):
            px = mx + ux * end_t
            py = my + uy * end_t
            for side in (-1.0, 1.0):
                add_box_to_bm(bm_steel, (0.14, 0.12, sh), (px + nx * side * 0.5 * sw, py + ny * side * 0.5 * sw, mz), rot_xyz=rot)
        # Single-sheet panoramic side windows along both sides of tunnel
        za_b = z0 + dv.z * (ta / horiz_len) + 0.95
        zb_b = z0 + dv.z * (tb / horiz_len) + 0.95
        za_t = za_b + (sh - 1.50)
        zb_t = zb_b + (sh - 1.50)
        for side in (-1.0, 1.0):
            ox = nx * side * (0.5 * sw - 0.03)
            oy = ny * side * (0.5 * sw - 0.03)
            p_a0 = (x0 + ux * ta + ox, y0 + uy * ta + oy, za_b)
            p_b0 = (x0 + ux * tb + ox, y0 + uy * tb + oy, zb_b)
            p_b1 = (x0 + ux * tb + ox, y0 + uy * tb + oy, zb_t)
            p_a1 = (x0 + ux * ta + ox, y0 + uy * ta + oy, za_t)
            add_quad_to_bm(bm_glass, p_a0, p_b0, p_b1, p_a1)

    # 3. Drive Wheel Bogie Column (telescoping vertical legs + twin rubber tires grounded at z_apron)
    d_drive = horiz_len - 4.8
    dx_d = x0 + ux * d_drive
    dy_d = y0 + uy * d_drive
    dz_d = z0 + dv.z * (d_drive / horiz_len)
    tire_r = 0.52
    bogie_z = z_apron + tire_r
    # Transverse bogie axle beam & cross-frame under tunnel
    add_box_to_bm(bm_steel, (0.65, tw + 1.4, 0.36), (dx_d, dy_d, dz_d - 0.18), rot_xyz=(0.0, 0.0, yaw))
    add_box_to_bm(bm_steel, (0.70, tw + 0.9, 0.45), (dx_d, dy_d, bogie_z + 0.12), rot_xyz=(0.0, 0.0, yaw))
    for side in (-1.0, 1.0):
        lx = dx_d + nx * side * (0.5 * tw + 0.25)
        ly = dy_d + ny * side * (0.5 * tw + 0.25)
        leg_h = max(0.5, (dz_d - 0.18) - (bogie_z + 0.25))
        # Outer hydraulic cylinder + inner chrome screw rod
        add_cylinder_to_bm(bm_steel, 0.16, 0.16, leg_h * 0.55, (lx, ly, dz_d - 0.18 - 0.275 * leg_h), segments=10)
        add_cylinder_to_bm(bm_steel, 0.11, 0.11, leg_h, (lx, ly, bogie_z + 0.25 + 0.5 * leg_h), segments=10)
        # Heavy steerable solid rubber bogie tire resting cleanly on apron (bottom at Z = z_apron)
        add_cylinder_to_bm(
            bm_rubber,
            tire_r,
            tire_r,
            0.38,
            (lx, ly, bogie_z),
            segments=16,
            rot_xyz=(0.5 * math.pi, 0.0, yaw),
        )
        # Yellow safety bumper guard around bogie
        add_box_to_bm(bm_steel, (1.45, 0.52, 0.18), (lx, ly, bogie_z - 0.18), rot_xyz=(0.0, 0.0, yaw))

    # 4. Rotating Docking Cab + Accordion Rubber Canopy aligned toward +X (A320neo L1 door)
    add_cylinder_to_bm(bm_body, 1.85, 1.85, th + 0.15, (x1, y1, z1 + 0.5 * th), segments=16)
    # Cab docking hood protruding +1.1m toward aircraft fuselage (+X)
    add_box_to_bm(bm_body, (1.35, 2.35, th - 0.10), (x1 + 0.85, y1, z1 + 0.5 * th))
    # Ribbed black rubber accordion bellows canopy
    for r_idx in range(4):
        rx = x1 + 1.48 + r_idx * 0.22
        add_box_to_bm(bm_rubber, (0.14, 2.55, th + 0.08), (rx, y1, z1 + 0.5 * th))
    # External maintenance stairs hanging cleanly beside cab down toward apron
    add_tube_between(bm_steel, (x1 - 1.5, y1 - 1.2, z1), (x1 - 4.2, y1 - 1.2, z_apron + 0.05), radius=0.09, segments=6)

    obj_body = finalize_bm(bm_body, f"{tag}_Tunnel_Panels", mats["jetbridge_panel"], col, tile_m=UV_SCALES["metal_panel_m"])
    obj_steel = finalize_bm(bm_steel, f"{tag}_Drive_Structure", mats["steel_dark"], col, tile_m=2.0, smooth=True)
    obj_glass = finalize_bm(bm_glass, f"{tag}_Side_Glazing", mats["glass_terminal"], col, tile_m=2.0, recalc_normals=False)
    obj_rub = finalize_bm(bm_rubber, f"{tag}_Canopy_Tires", mats["rubber_black"], col, tile_m=1.0, smooth=True)

    # Named rig pivot at rotunda center for engine articulation
    group_with_origin(f"{tag}_ROTUNDA", (x0, y0 - 1.2, z0), [obj_body, obj_steel, obj_glass, obj_rub], col)


def build_section_05(mats):
    col = get_or_reset_collection(COLLECTION_NAME, reset=True)
    for idx in range(ZONES["jet_bridges"]["count"]):
        _build_single_pbb(idx, mats, col)
    print(f"[OK] {COLLECTION_NAME}: {len(col.objects)} objects")
    return col
