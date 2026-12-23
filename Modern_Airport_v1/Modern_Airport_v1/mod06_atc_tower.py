"""
mod06_atc_tower.py - Section 06: Modern 46m Air Traffic Control Tower.
- Technical operations base building (22 x 18 x 6.5m) + paved access apron to main ramp.
- Tapered fluted octagonal concrete shaft (38.5m) with glazed external elevator spine.
- Outward-canted 360-deg anti-glare single-sheet ATC cab (14.28 deg cant) + interior consoles.
- Circumferential maintenance catwalk, sloped metallic crown, ASR geodesic radome & VHF antennas.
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
    bm_emit_r = bmesh.new()

    # 1. Technical Base Block + Access Apron Pad connecting toward main apron
    add_box_to_bm(bm_conc, (bx, by, bz), (cx, cy, 0.5 * bz))
    add_box_to_bm(bm_metal, (bx + 0.6, by + 0.6, 0.45), (cx, cy, bz + 0.225))
    # Paved service pad & connector road west to main apron (X = 210..244)
    z_pad = Z_LAYERS["service_road_top"]
    add_box_to_bm(bm_conc, (38.0, 26.0, 0.08), (cx - 19.0, cy - 2.0, z_pad - 0.04))

    # 2. Tapered Octagonal Concrete Shaft + Fluted Vertical Architectural Ribs
    add_cylinder_to_bm(bm_conc, r_base, r_top, z_shaft_top, (cx, cy, 0.5 * z_shaft_top), segments=12)
    # 8 exterior structural fins tapering cleanly up the shaft
    for i in range(8):
        ang = i * (2.0 * math.pi / 8.0)
        p0 = (cx + (r_base + 0.35) * math.cos(ang), cy + (r_base + 0.35) * math.sin(ang), bz)
        p1 = (cx + (r_top + 0.25) * math.cos(ang), cy + (r_top + 0.25) * math.sin(ang), z_shaft_top - 2.0)
        add_tube_between(bm_metal, p0, p1, radius=0.34, segments=6)

    # Flared cantilevered under-cab technical pod (z_shaft_top - 4.0 -> z_shaft_top)
    add_cylinder_to_bm(bm_metal, r_top, r_cab_b + 0.6, 4.0, (cx, cy, z_shaft_top - 2.0), segments=12)

    # 3. Circumferential Maintenance Catwalk + Safety Handrail at z_shaft_top
    r_walk = r_cab_b + 1.35
    add_cylinder_to_bm(bm_dark, r_walk, r_walk, 0.26, (cx, cy, z_shaft_top - 0.13), segments=12)
    n_sides = 12
    for i in range(n_sides):
        a0 = i * (2.0 * math.pi / n_sides)
        a1 = (i + 1) * (2.0 * math.pi / n_sides)
        p0 = (cx + r_walk * math.cos(a0), cy + r_walk * math.sin(a0), z_shaft_top + 1.05)
        p1 = (cx + r_walk * math.cos(a1), cy + r_walk * math.sin(a1), z_shaft_top + 1.05)
        add_tube_between(bm_dark, p0, p1, radius=0.04, segments=6)
        add_cylinder_to_bm(bm_dark, 0.04, 0.04, 1.05, (p0[0], p0[1], z_shaft_top + 0.525), segments=6)

    # 4. Outward-Canted 12-Sided ATC Control Cab (Single-Sheet Anti-Glare Glazing + Thin Mullions)
    z_sill = z_shaft_top + 1.05
    z_head = z_cab_top - 0.35
    # Solid lower console knee-wall (z_shaft_top -> z_sill)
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
        # Slender canted steel corner mullion
        add_tube_between(bm_dark, p00, p01, radius=0.08, segments=6)

    # Interior ATC Radar Consoles & Warm Ceiling Ring visible through canted glass
    add_cylinder_to_bm(bm_dark, 3.8, 4.2, 1.15, (cx, cy, z_shaft_top + 0.70), segments=12)
    add_cylinder_to_bm(bm_emit_w, 3.4, 3.4, 0.16, (cx, cy, z_cab_top - 0.55), segments=12)

    # 5. Overhanging Aerodynamic Roof Crown (z_cab_top -> z_roof_top = 46.0 m)
    add_cylinder_to_bm(bm_metal, r_cab_t + 1.1, r_cab_t * 0.72, crown_h, (cx, cy, z_cab_top + 0.5 * crown_h), segments=12)

    # 6. Airport Surface Detection Equipment (ASDE-X) Geodesic Radome + VHF/UHF Antenna Array + Obstruction Beacons
    rad_r = atc["radome_radius"]
    add_cylinder_to_bm(bm_metal, 1.35, 1.15, 1.8, (cx, cy, z_roof_top + 0.9), segments=12)
    # Geodesic radome sphere seated on mast plinth
    bmesh.ops.create_uvsphere(
        bm_metal,
        u_segments=20,
        v_segments=12,
        radius=rad_r,
        matrix=Matrix.Translation(Vector((cx, cy, z_roof_top + 1.6 + rad_r * 0.85))),
    )

    # 4 perimeter VHF/UHF communication whips + red aviation obstruction beacons
    for i in range(4):
        ang = math.radians(45.0 + i * 90.0)
        ax = cx + 4.8 * math.cos(ang)
        ay = cy + 4.8 * math.sin(ang)
        mast_h = atc["mast_top_z"] - z_roof_top
        add_cylinder_to_bm(bm_dark, 0.08, 0.03, mast_h, (ax, ay, z_roof_top + 0.5 * mast_h), segments=6)
        add_cylinder_to_bm(bm_emit_r, 0.16, 0.12, 0.30, (ax, ay, atc["mast_top_z"] + 0.15), segments=8)

    finalize_bm(bm_conc, "ATC_Tower_Concrete_Core", mats["concrete_struct"], col, tile_m=UV_SCALES["concrete_slab_m"], smooth=True)
    finalize_bm(bm_metal, "ATC_Tower_Cladding_Radome", mats["alu_cladding"], col, tile_m=UV_SCALES["metal_panel_m"], smooth=True)
    finalize_bm(bm_dark, "ATC_Tower_Steel_Mullions", mats["steel_dark"], col, tile_m=2.0)
    finalize_bm(bm_glass, "ATC_Cab_Canted_Glass", mats["glass_atc"], col, tile_m=2.0, recalc_normals=False)
    finalize_bm(bm_emit_w, "ATC_Cab_Interior_Light", mats["interior_warm"], col, tile_m=2.0)
    finalize_bm(bm_emit_r, "ATC_Obstruction_Beacons", mats["emit_red"], col, tile_m=1.0)
    print(f"[OK] {COLLECTION_NAME}: {len(col.objects)} objects")
    return col
