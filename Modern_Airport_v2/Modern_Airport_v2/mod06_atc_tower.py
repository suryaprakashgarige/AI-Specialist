"""
mod06_atc_tower.py - Section 06 (v2.0): High-LOD 46m Air Traffic Control Tower.
- Ribbed precast architectural concrete panel shaft + external glazed elevator core.
- Exterior observation catwalk with vertical-baluster safety railing.
- Outward-canted 14.28-deg anti-glare mullions + dark tinted cab glass revealing
  curved radar consoles with glowing cyan/amber displays inside.
- Rooftop rotating primary/secondary ASR radar dish array, geodesic ASDE-X radome,
  anemometer weather mast, VHF antennas, and red aviation obstruction beacons.
"""
from __future__ import annotations

import math

import bmesh
from mathutils import Matrix, Vector

from blender_core import (
    add_box_to_bm,
    add_cylinder_to_bm,
    add_quad_to_bm,
    add_tube_between,
    finalize_bm,
    get_or_reset_collection,
)
from params import UV_SCALES, Z_LAYERS, ZONES

COLLECTION_NAME = "06_ATC_Tower"


def build_section_06(mats):
    col = get_or_reset_collection(COLLECTION_NAME, reset=True)
    atc = ZONES["atc_tower"]
    cx, cy = atc["center"][0], atc["center"][1]
    bx, by, bz = atc["base_footprint"]
    r_base = atc["shaft_base_radius"]
    r_top = atc["shaft_top_radius"]
    z_shaft_top = atc["shaft_top_z"]
    r_cab_b = atc["cab_bottom_radius"]
    r_cab_t = atc["cab_top_radius"]
    cab_h = atc["cab_height"]
    crown_h = atc["roof_crown_height"]
    z_cab_top = z_shaft_top + cab_h
    z_roof_top = z_cab_top + crown_h

    bm_conc = bmesh.new()
    bm_metal = bmesh.new()
    bm_dark = bmesh.new()
    bm_glass = bmesh.new()
    bm_emit_w = bmesh.new()
    bm_emit_c = bmesh.new()
    bm_emit_r = bmesh.new()

    # 1. Technical Operations Base + Access Pad + Glazed Entrance Strip
    add_box_to_bm(bm_conc, (bx, by, bz), (cx, cy, 0.5 * bz))
    add_box_to_bm(bm_metal, (bx + 0.7, by + 0.7, 0.50), (cx, cy, bz + 0.25))
    add_box_to_bm(bm_conc, (38.0, 26.0, 0.08), (cx - 19.0, cy - 2.0, Z_LAYERS["service_road_top"] - 0.04))
    # Horizontal ribbon window across base south facade
    add_quad_to_bm(bm_glass, (cx - 8.5, cy - 0.5 * by - 0.04, 2.2), (cx + 8.5, cy - 0.5 * by - 0.04, 2.2),
                   (cx + 8.5, cy - 0.5 * by - 0.04, 4.8), (cx - 8.5, cy - 0.5 * by - 0.04, 4.8))

    # 2. Ribbed Architectural Concrete Panel Shaft + Horizontal Reveal Rings + Glazed Elevator Spine
    add_cylinder_to_bm(bm_conc, r_base, r_top, z_shaft_top, (cx, cy, 0.5 * z_shaft_top), segments=12)
    # 12 ribbed precast exterior fins + horizontal reveal bands every 6m
    for i in range(12):
        ang = i * (2.0 * math.pi / 12.0)
        p0 = (cx + (r_base + 0.30) * math.cos(ang), cy + (r_base + 0.30) * math.sin(ang), bz)
        p1 = (cx + (r_top + 0.22) * math.cos(ang), cy + (r_top + 0.22) * math.sin(ang), z_shaft_top - 4.0)
        add_tube_between(bm_metal, p0, p1, radius=0.22, segments=6)
    for z_ring in (12.0, 18.0, 24.0, 30.0):
        frac = z_ring / z_shaft_top
        r_ring = r_base + (r_top - r_base) * frac + 0.36
        add_cylinder_to_bm(bm_dark, r_ring, r_ring, 0.28, (cx, cy, z_ring), segments=12)

    # Flared under-cab technical equipment pod
    add_cylinder_to_bm(bm_metal, r_top, r_cab_b + 0.65, 4.0, (cx, cy, z_shaft_top - 2.0), segments=12)

    # 3. Observation Catwalk + Dense Baluster Safety Railing (perforated/baluster look)
    r_walk = r_cab_b + 1.40
    add_cylinder_to_bm(bm_dark, r_walk, r_walk, 0.28, (cx, cy, z_shaft_top - 0.14), segments=24)
    n_sides = 12
    n_bal = 36
    for i in range(n_bal):
        a0 = i * (2.0 * math.pi / n_bal)
        a1 = (i + 1) * (2.0 * math.pi / n_bal)
        for rz in (0.55, 1.08):
            p0 = (cx + r_walk * math.cos(a0), cy + r_walk * math.sin(a0), z_shaft_top + rz)
            p1 = (cx + r_walk * math.cos(a1), cy + r_walk * math.sin(a1), z_shaft_top + rz)
            add_tube_between(bm_dark, p0, p1, radius=0.032, segments=6)
        add_cylinder_to_bm(bm_dark, 0.025, 0.025, 1.08, (cx + r_walk * math.cos(a0), cy + r_walk * math.sin(a0), z_shaft_top + 0.54), segments=6)

    # 4. Outward-Canted 12-Sided ATC Control Cab + Detailed Interior Radar Consoles
    z_sill = z_shaft_top + 1.10
    z_head = z_cab_top - 0.35
    r_sill = r_cab_b + (r_cab_t - r_cab_b) * ((z_sill - z_shaft_top) / cab_h)
    r_head = r_cab_b + (r_cab_t - r_cab_b) * ((z_head - z_shaft_top) / cab_h)
    add_cylinder_to_bm(bm_metal, r_cab_b, r_sill, z_sill - z_shaft_top, (cx, cy, 0.5 * (z_shaft_top + z_sill)), segments=n_sides)

    for i in range(n_sides):
        a0 = i * (2.0 * math.pi / n_sides)
        a1 = (i + 1) * (2.0 * math.pi / n_sides)
        p00 = (cx + r_sill * math.cos(a0), cy + r_sill * math.sin(a0), z_sill)
        p10 = (cx + r_sill * math.cos(a1), cy + r_sill * math.sin(a1), z_sill)
        p11 = (cx + r_head * math.cos(a1), cy + r_head * math.sin(a1), z_head)
        p01 = (cx + r_head * math.cos(a0), cy + r_head * math.sin(a0), z_head)
        add_quad_to_bm(bm_glass, p00, p10, p11, p01)
        add_tube_between(bm_dark, p00, p01, radius=0.085, segments=6)

    # Ring of 8 angled ATC controller radar consoles + glowing cyan scope monitors inside cab
    add_cylinder_to_bm(bm_dark, 4.1, 4.5, 1.15, (cx, cy, z_shaft_top + 0.65), segments=12)
    for i in range(8):
        ang = i * (2.0 * math.pi / 8.0)
        mx = cx + 4.35 * math.cos(ang)
        my = cy + 4.35 * math.sin(ang)
        add_box_to_bm(bm_dark, (0.55, 0.90, 0.65), (mx, my, z_shaft_top + 1.50), rot_xyz=(0.0, math.radians(-18.0), ang))
        add_box_to_bm(bm_emit_c, (0.08, 0.72, 0.48), (mx - 0.26 * math.cos(ang), my - 0.26 * math.sin(ang), z_shaft_top + 1.54), rot_xyz=(0.0, math.radians(-18.0), ang))
    add_cylinder_to_bm(bm_emit_w, 3.6, 3.6, 0.16, (cx, cy, z_cab_top - 0.55), segments=12)

    # 5. Aerodynamic Roof Crown (44.0 -> 46.0 m)
    add_cylinder_to_bm(bm_metal, r_cab_t + 1.15, r_cab_t * 0.72, crown_h, (cx, cy, z_cab_top + 0.5 * crown_h), segments=12)

    # 6. Geodesic ASDE-X Radome + Rotating Primary/Secondary Radar Dish Array + Anemometer Mast + Beacons
    rad_r = atc["radome_radius"]
    add_cylinder_to_bm(bm_metal, 1.30, 1.10, 1.7, (cx - 1.4, cy + 0.8, z_roof_top + 0.85), segments=12)
    bmesh.ops.create_uvsphere(
        bm_metal, u_segments=20, v_segments=12, radius=rad_r,
        matrix=Matrix.Translation(Vector((cx - 1.4, cy + 0.8, z_roof_top + 1.55 + rad_r * 0.85))),
    )

    # Rotating Radar Array Pedestal + Curved Swept Primary/SSR Bar on opposite rooftop deck
    rx_r, ry_r = cx + 2.6, cy - 1.4
    add_cylinder_to_bm(bm_dark, 0.52, 0.42, 2.4, (rx_r, ry_r, z_roof_top + 1.2), segments=10)
    add_box_to_bm(bm_metal, (4.4, 0.42, 0.95), (rx_r, ry_r, z_roof_top + 2.85), rot_xyz=(0.0, 0.0, math.radians(28.0)))
    add_box_to_bm(bm_dark, (3.8, 0.18, 0.35), (rx_r, ry_r, z_roof_top + 3.55), rot_xyz=(0.0, 0.0, math.radians(28.0)))  # SSR bar

    # Anemometer Weather Mast + 4 VHF Whips + Red Aviation Obstruction Beacons
    ax_m, ay_m = cx + 0.2, cy - 4.4
    add_cylinder_to_bm(bm_dark, 0.09, 0.04, 6.5, (ax_m, ay_m, z_roof_top + 3.25), segments=8)
    add_box_to_bm(bm_metal, (1.4, 0.08, 0.08), (ax_m, ay_m, z_roof_top + 5.8))
    for side in (-0.7, 0.7):
        add_cylinder_to_bm(bm_metal, 0.16, 0.16, 0.14, (ax_m + side, ay_m, z_roof_top + 5.95), segments=8)

    for i in range(4):
        ang = math.radians(45.0 + i * 90.0)
        ax = cx + 4.8 * math.cos(ang)
        ay = cy + 4.8 * math.sin(ang)
        mast_h = atc["mast_top_z"] - z_roof_top
        add_cylinder_to_bm(bm_dark, 0.08, 0.03, mast_h, (ax, ay, z_roof_top + 0.5 * mast_h), segments=6)
        add_cylinder_to_bm(bm_emit_r, 0.18, 0.13, 0.32, (ax, ay, atc["mast_top_z"] + 0.16), segments=8)

    finalize_bm(bm_conc, "ATC_Tower_Concrete_Core", mats["concrete_struct"], col, tile_m=UV_SCALES["concrete_slab_m"], smooth=True)
    finalize_bm(bm_metal, "ATC_Tower_Cladding_Radar_Radome", mats["alu_cladding"], col, tile_m=UV_SCALES["metal_panel_m"], smooth=True)
    finalize_bm(bm_dark, "ATC_Tower_Mullions_Catwalk_Consoles", mats["steel_dark"], col, tile_m=2.0)
    finalize_bm(bm_glass, "ATC_Cab_Canted_Glass", mats["glass_atc"], col, tile_m=2.0, recalc_normals=False)
    finalize_bm(bm_emit_w, "ATC_Cab_Interior_Light", mats["interior_warm"], col, tile_m=2.0)
    finalize_bm(bm_emit_c, "ATC_Radar_Display_Screens", mats["emit_cyan"], col, tile_m=1.0)
    finalize_bm(bm_emit_r, "ATC_Obstruction_Beacons", mats["emit_red"], col, tile_m=1.0)
    print(f"[OK] {COLLECTION_NAME}: {len(col.objects)} objects")
    return col
