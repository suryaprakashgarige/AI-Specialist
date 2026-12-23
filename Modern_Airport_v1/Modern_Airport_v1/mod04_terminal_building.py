"""
mod04_terminal_building.py - Section 04: Modern International Passenger Terminal.
- Sweeping airfoil-camber wave roof computed directly from terminal_roof_z(y) in params.py.
- Exposed structural steel roof ribs & V/Y-columns along airside and landside cantilevers.
- Single-sheet tilted curtain-wall glass facade with aluminum mullions/transoms (GLB BLEND clean).
- Interior departures mezzanine, check-in counter islands, seating rows, and rooftop HVAC plant.
"""
from __future__ import annotations

import math

import bmesh

from blender_core import (
    add_box_to_bm,
    add_cylinder_to_bm,
    add_quad_to_bm,
    add_tube_between,
    finalize_bm,
    get_or_reset_collection,
)
from params import UV_SCALES, ZONES, rect_bounds, terminal_roof_z

COLLECTION_NAME = "04_Terminal_Building"


def _build_sweeping_roof(mats, col) -> None:
    """Multi-station lofted airfoil wave roof with exposed underside steel ribs."""
    t = ZONES["terminal"]
    x0, x1, y0, y1 = rect_bounds(t["center"][0], t["center"][1], t["length_x"], t["depth_y"])
    ry0 = y0 - t["airside_overhang_y"]
    ry1 = y1 + t["landside_overhang_y"]
    rx0 = x0 - 6.0
    rx1 = x1 + 6.0
    nx = 24
    ny = 16
    thick_mid = 1.15

    bm_roof = bmesh.new()
    top_grid = []
    bot_grid = []
    for ix in range(nx + 1):
        u_x = ix / nx
        x = rx0 + (rx1 - rx0) * u_x
        # Gentle longitudinal architectural wave along the 320m facade
        wave_x = 0.55 * math.sin(2.0 * math.pi * u_x * 3.0)
        row_t = []
        row_b = []
        for iy in range(ny + 1):
            u_y = iy / ny
            y = ry0 + (ry1 - ry0) * u_y
            zt = terminal_roof_z(y) + wave_x * math.sin(math.pi * u_y)
            # Taper roof thickness smoothly toward leading/trailing cantilevered eaves
            local_t = 0.28 + (thick_mid - 0.28) * (math.sin(math.pi * u_y) ** 0.65)
            row_t.append(bm_roof.verts.new((x, y, zt)))
            row_b.append(bm_roof.verts.new((x, y, zt - local_t)))
        top_grid.append(row_t)
        bot_grid.append(row_b)

    for ix in range(nx):
        for iy in range(ny):
            bm_roof.faces.new((top_grid[ix][iy], top_grid[ix + 1][iy], top_grid[ix + 1][iy + 1], top_grid[ix][iy + 1]))
            bm_roof.faces.new((bot_grid[ix][iy], bot_grid[ix][iy + 1], bot_grid[ix + 1][iy + 1], bot_grid[ix + 1][iy]))
    # Close perimeter fascia edge
    for ix in range(nx):
        bm_roof.faces.new((bot_grid[ix][0], bot_grid[ix + 1][0], top_grid[ix + 1][0], top_grid[ix][0]))
        bm_roof.faces.new((top_grid[ix][ny], top_grid[ix + 1][ny], bot_grid[ix + 1][ny], bot_grid[ix][ny]))
    for iy in range(ny):
        bm_roof.faces.new((top_grid[0][iy], top_grid[0][iy + 1], bot_grid[0][iy + 1], bot_grid[0][iy]))
        bm_roof.faces.new((bot_grid[nx][iy], bot_grid[nx][iy + 1], top_grid[nx][iy + 1], top_grid[nx][iy]))

    finalize_bm(bm_roof, "Terminal_Wave_Roof_Shell", mats["alu_roof"], col, tile_m=UV_SCALES["metal_panel_m"], smooth=True)

    # Structural steel space-frame transverse arch ribs + Y-columns supporting overhangs
    bm_steel = bmesh.new()
    bay = t["bay_spacing_x"]
    n_bays = int(round(t["length_x"] / bay))
    for i in range(n_bays + 1):
        bx = x0 + i * bay
        # Transverse underside steel chord segments
        prev_pt = None
        for iy in range(0, ny + 1, 2):
            u_y = iy / ny
            y = ry0 + (ry1 - ry0) * u_y
            zt = terminal_roof_z(y) - 0.95
            pt = (bx, y, zt)
            if prev_pt is not None:
                add_tube_between(bm_steel, prev_pt, pt, radius=0.22, segments=8)
            prev_pt = pt
        # Structural Y-columns along airside (y0 - 2.0) and landside (y1 + 2.5) canopies
        for cy, y_out in ((y0 - 1.2, y0 - 4.2), (y1 + 1.5, y1 + 5.2)):
            z_split = 8.2
            z_top_in = terminal_roof_z(cy) - 0.85
            z_top_out = terminal_roof_z(y_out) - 0.55
            add_cylinder_to_bm(bm_steel, 0.34, 0.28, z_split, (bx, cy, 0.5 * z_split), segments=10)
            add_tube_between(bm_steel, (bx, cy, z_split), (bx, cy, z_top_in), radius=0.18, segments=8)
            add_tube_between(bm_steel, (bx, cy, z_split), (bx, y_out, z_top_out), radius=0.18, segments=8)

    finalize_bm(bm_steel, "Terminal_Steel_Structure_YColumns", mats["steel_dark"], col, tile_m=4.0, smooth=True)


def _build_facade_and_interior(mats, col) -> None:
    t = ZONES["terminal"]
    x0, x1, y0, y1 = rect_bounds(t["center"][0], t["center"][1], t["length_x"], t["depth_y"])
    mz = t["mezzanine_z"]

    # Ground concourse slab + Departures mezzanine floor + solid end cores
    bm_conc = bmesh.new()
    add_box_to_bm(bm_conc, (t["length_x"], t["depth_y"], 0.45), (0.0, t["center"][1], 0.225))
    add_box_to_bm(bm_conc, (t["length_x"] - 8.0, t["depth_y"] - 10.0, 0.55), (0.0, t["center"][1] + 2.0, mz - 0.275))
    # Solid architectural end-core stair/elevator piers on West & East ends
    for sx in (-1.0, 1.0):
        ex = sx * (0.5 * t["length_x"] - 7.0)
        z_wall = terminal_roof_z(t["center"][1]) - 1.2
        add_box_to_bm(bm_conc, (14.0, t["depth_y"] - 2.0, z_wall), (ex, t["center"][1], 0.5 * z_wall))
    finalize_bm(bm_conc, "Terminal_Floors_And_EndCores", mats["interior_floor"], col, tile_m=UV_SCALES["concrete_slab_m"])

    # Single-sheet Curtain Wall Glazing (Airside South + Landside North + End Strips)
    bm_glass = bmesh.new()
    bm_mullion = bmesh.new()
    gx0 = x0 + 14.0
    gx1 = x1 - 14.0
    z_air = terminal_roof_z(y0) - 0.65
    z_land = terminal_roof_z(y1) - 0.65

    # Single-sheet glass quads (NO double-walled box -> clean BLEND transparency in Cycles & glTF)
    add_quad_to_bm(bm_glass, (gx0, y0, 0.45), (gx1, y0, 0.45), (gx1, y0, z_air), (gx0, y0, z_air))
    add_quad_to_bm(bm_glass, (gx1, y1, 0.45), (gx0, y1, 0.45), (gx0, y1, z_land), (gx1, y1, z_land))

    # Vertical mullions every 4.0m and horizontal transoms every 3.6m
    m_step = 4.0
    n_m = int(round((gx1 - gx0) / m_step))
    for i in range(n_m + 1):
        mx = gx0 + i * ((gx1 - gx0) / n_m)
        add_box_to_bm(bm_mullion, (0.14, 0.26, z_air), (mx, y0, 0.5 * z_air))
        add_box_to_bm(bm_mullion, (0.14, 0.26, z_land), (mx, y1, 0.5 * z_land))
    for tz in (3.6, 7.2, 10.8, 14.2):
        if tz < z_air:
            add_box_to_bm(bm_mullion, (gx1 - gx0, 0.24, 0.16), (0.0, y0, tz))
        if tz < z_land:
            add_box_to_bm(bm_mullion, (gx1 - gx0, 0.24, 0.16), (0.0, y1, tz))
    # Mezzanine spandrel band fascia along both facades
    add_box_to_bm(bm_mullion, (gx1 - gx0, 0.45, 0.85), (0.0, y0, mz))
    add_box_to_bm(bm_mullion, (gx1 - gx0, 0.45, 0.85), (0.0, y1, mz))

    finalize_bm(bm_glass, "Terminal_CurtainWall_Glass", mats["glass_terminal"], col, tile_m=4.0, recalc_normals=False)
    finalize_bm(bm_mullion, "Terminal_CurtainWall_Mullions", mats["alu_cladding"], col, tile_m=4.0)

    # Interior Check-in Islands, Warm Ceiling Light Ribbons & Gate Lounges (visible through glass)
    bm_int = bmesh.new()
    bm_glow = bmesh.new()
    for ix in (-96.0, -48.0, 0.0, 48.0, 96.0):
        # Check-in desk island on departures mezzanine
        add_box_to_bm(bm_int, (18.0, 4.2, 1.15), (ix, t["center"][1] + 8.0, mz + 0.575))
        # Gate holding lounge bench rows on airside mezzanine
        for row_y in (y0 + 6.0, y0 + 10.5):
            add_box_to_bm(bm_int, (22.0, 0.9, 0.75), (ix, row_y, mz + 0.375))
    # Warm architectural linear ceiling cove strips inside concourse
    for ly in (y0 + 10.0, t["center"][1], y1 - 10.0):
        zc = terminal_roof_z(ly) - 1.45
        add_box_to_bm(bm_glow, (t["length_x"] - 36.0, 0.85, 0.15), (0.0, ly, zc))

    finalize_bm(bm_int, "Terminal_Interior_Fixtures", mats["steel_dark"], col, tile_m=2.0)
    finalize_bm(bm_glow, "Terminal_Interior_Lighting", mats["interior_warm"], col, tile_m=4.0)


def _build_rooftop_hvac(mats, col) -> None:
    """Louvered mechanical screening enclosures & HVAC chiller banks set back cleanly on roof spine."""
    t = ZONES["terminal"]
    cy = t["center"][1]
    z_roof = terminal_roof_z(cy)
    bm_screen = bmesh.new()
    bm_units = bmesh.new()

    for hx in (-72.0, 72.0):
        # Louvered screening parapet
        add_box_to_bm(bm_screen, (36.0, 12.0, 2.2), (hx, cy, z_roof + 0.8))
        # 4 twin-fan chiller modules inside parapet
        for k in (-12.0, -4.0, 4.0, 12.0):
            add_box_to_bm(bm_units, (5.8, 7.6, 2.1), (hx + k, cy, z_roof + 0.85))
            for fy in (-1.8, 1.8):
                add_cylinder_to_bm(bm_units, 1.05, 1.05, 0.35, (hx + k, cy + fy, z_roof + 2.05), segments=12)

    finalize_bm(bm_screen, "Terminal_Roof_HVAC_Screens", mats["alu_cladding"], col, tile_m=4.0)
    finalize_bm(bm_units, "Terminal_Roof_HVAC_Chillers", mats["steel_galv"], col, tile_m=2.0)


def build_section_04(mats):
    col = get_or_reset_collection(COLLECTION_NAME, reset=True)
    _build_sweeping_roof(mats, col)
    _build_facade_and_interior(mats, col)
    _build_rooftop_hvac(mats, col)
    print(f"[OK] {COLLECTION_NAME}: {len(col.objects)} objects")
    return col
