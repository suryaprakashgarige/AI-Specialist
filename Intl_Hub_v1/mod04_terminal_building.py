"""
mod04_terminal_building.py - Section 04 (v2.0): High-LOD International Passenger Terminal.
- Standing-seam airfoil wave roof with dark perimeter parapet coping, expansion joints,
  3 aluminum-framed skylight ribbons, and warm architectural recessed soffit panels.
- Exposed space-frame steel ribs & Y-columns.
- Single-sheet curtain-wall glazing revealing departures mezzanine, glass balustrades,
  check-in islands, lounge seating rows, glowing FIDS boards, and linear ceiling coves.
- Rooftop HVAC chiller yards with fan shrouds, grilles, and sheet-metal duct trunks.
"""
from __future__ import annotations

import math

import bmesh

from blender_core import (
    add_box_to_bm,
    add_cylinder_to_bm,
    add_quad_to_bm,
    add_tube_between,
    create_vertical_decal_quad,
    finalize_bm,
    get_or_reset_collection,
)
from params import UV_SCALES, ZONES, rect_bounds, terminal_roof_z

COLLECTION_NAME = "04_Terminal_Building"


def _build_sweeping_roof_and_skylights(mats, col) -> None:
    t = ZONES["terminal"]
    x0, x1, y0, y1 = rect_bounds(t["center"][0], t["center"][1], t["length_x"], t["depth_y"])
    ry0 = y0 - t["airside_overhang_y"]
    ry1 = y1 + t["landside_overhang_y"]
    rx0 = x0 - 6.0
    rx1 = x1 + 6.0
    nx, ny = 28, 16
    thick_mid = 1.15

    bm_roof = bmesh.new()
    bm_soffit = bmesh.new()
    top_grid = []
    bot_grid = []
    for ix in range(nx + 1):
        u_x = ix / nx
        x = rx0 + (rx1 - rx0) * u_x
        wave_x = 0.55 * math.sin(2.0 * math.pi * u_x * 3.0)
        row_t, row_b = [], []
        for iy in range(ny + 1):
            u_y = iy / ny
            y = ry0 + (ry1 - ry0) * u_y
            zt = terminal_roof_z(y) + wave_x * math.sin(math.pi * u_y)
            local_t = 0.30 + (thick_mid - 0.30) * (math.sin(math.pi * u_y) ** 0.65)
            row_t.append(bm_roof.verts.new((x, y, zt)))
            row_b.append(bm_roof.verts.new((x, y, zt - local_t)))
        top_grid.append(row_t)
        bot_grid.append(row_b)

    for ix in range(nx):
        for iy in range(ny):
            bm_roof.faces.new((top_grid[ix][iy], top_grid[ix + 1][iy], top_grid[ix + 1][iy + 1], top_grid[ix][iy + 1]))
            bm_roof.faces.new((bot_grid[ix][iy], bot_grid[ix][iy + 1], bot_grid[ix + 1][iy + 1], bot_grid[ix + 1][iy]))
    for ix in range(nx):
        bm_roof.faces.new((bot_grid[ix][0], bot_grid[ix + 1][0], top_grid[ix + 1][0], top_grid[ix][0]))
        bm_roof.faces.new((top_grid[ix][ny], top_grid[ix + 1][ny], bot_grid[ix + 1][ny], bot_grid[ix][ny]))
    for iy in range(ny):
        bm_roof.faces.new((top_grid[0][iy], top_grid[0][iy + 1], bot_grid[0][iy + 1], bot_grid[0][iy]))
        bm_roof.faces.new((bot_grid[nx][iy], bot_grid[nx][iy + 1], top_grid[nx][iy + 1], top_grid[nx][iy]))

    # Recessed warm wood-tone soffit strips underneath airside & landside overhangs
    for y_ov in (y0 - 3.0, y1 + 4.0):
        z_ov = terminal_roof_z(y_ov) - 0.62
        add_box_to_bm(bm_soffit, (t["length_x"] + 8.0, 4.6, 0.12), (0.0, y_ov, z_ov))

    finalize_bm(bm_roof, "Terminal_Wave_Roof_Shell", mats["alu_roof"], col, tile_m=UV_SCALES["metal_panel_m"], smooth=True)
    finalize_bm(bm_soffit, "Terminal_Overhang_Soffits", mats["soffit_warm"], col, tile_m=4.0)

    # Dark Perimeter Parapet Coping, Expansion Joints, Transverse Steel Ribs & Y-Columns
    bm_steel = bmesh.new()
    bm_sky_frame = bmesh.new()
    bm_sky_glass = bmesh.new()

    # Perimeter fascia coping trim along airside & landside eaves
    add_box_to_bm(bm_steel, (rx1 - rx0 + 0.4, 0.45, 0.46), (0.0, ry0, terminal_roof_z(ry0) - 0.14))
    add_box_to_bm(bm_steel, (rx1 - rx0 + 0.4, 0.45, 0.46), (0.0, ry1, terminal_roof_z(ry1) - 0.14))

    bay = t["bay_spacing_x"]
    n_bays = int(round(t["length_x"] / bay))
    for i in range(n_bays + 1):
        bx = x0 + i * bay
        # Top roof expansion joint standing seam rib every 16m
        prev_top = None
        prev_bot = None
        for iy in range(0, ny + 1, 2):
            u_y = iy / ny
            y = ry0 + (ry1 - ry0) * u_y
            zt = terminal_roof_z(y)
            pt_t = (bx, y, zt + 0.14)
            pt_b = (bx, y, zt - 0.96)
            if prev_top is not None:
                add_tube_between(bm_steel, prev_top, pt_t, radius=0.09, segments=6)
                add_tube_between(bm_steel, prev_bot, pt_b, radius=0.22, segments=8)
            prev_top, prev_bot = pt_t, pt_b

        for cy, y_out in ((y0 - 1.2, y0 - 4.2), (y1 + 1.5, y1 + 5.2)):
            z_split = 8.2
            add_cylinder_to_bm(bm_steel, 0.34, 0.28, z_split, (bx, cy, 0.5 * z_split), segments=10)
            add_tube_between(bm_steel, (bx, cy, z_split), (bx, cy, terminal_roof_z(cy) - 0.85), radius=0.18, segments=8)
            add_tube_between(bm_steel, (bx, cy, z_split), (bx, y_out, terminal_roof_z(y_out) - 0.55), radius=0.18, segments=8)

    # 3 Architectural Skylight Glazing Monitors with Aluminum Frames along Roof Spine
    cy_t = t["center"][1]
    z_crest = terminal_roof_z(cy_t)
    for sx_c, slen in ((-116.0, 44.0), (0.0, 62.0), (116.0, 44.0)):
        sw = 7.4
        sh = 1.05
        # Side curbs + central ridge bar
        add_box_to_bm(bm_sky_frame, (slen, 0.32, 0.65), (sx_c, cy_t - 0.5 * sw, z_crest + 0.28))
        add_box_to_bm(bm_sky_frame, (slen, 0.32, 0.65), (sx_c, cy_t + 0.5 * sw, z_crest + 0.28))
        add_box_to_bm(bm_sky_frame, (slen, 0.24, 0.24), (sx_c, cy_t, z_crest + sh))
        # Cross aluminum mullions every 4m
        n_m = max(4, int(slen / 4.0))
        for k in range(n_m + 1):
            mx = sx_c - 0.5 * slen + k * (slen / n_m)
            add_tube_between(bm_sky_frame, (mx, cy_t - 0.5 * sw, z_crest + 0.55), (mx, cy_t, z_crest + sh), 0.08, 6)
            add_tube_between(bm_sky_frame, (mx, cy_t + 0.5 * sw, z_crest + 0.55), (mx, cy_t, z_crest + sh), 0.08, 6)
        # Single-sheet sloped skylight glass panes
        xa, xb = sx_c - 0.5 * slen, sx_c + 0.5 * slen
        add_quad_to_bm(bm_sky_glass, (xa, cy_t - 0.5 * sw, z_crest + 0.55), (xb, cy_t - 0.5 * sw, z_crest + 0.55),
                       (xb, cy_t, z_crest + sh), (xa, cy_t, z_crest + sh))
        add_quad_to_bm(bm_sky_glass, (xb, cy_t + 0.5 * sw, z_crest + 0.55), (xa, cy_t + 0.5 * sw, z_crest + 0.55),
                       (xa, cy_t, z_crest + sh), (xb, cy_t, z_crest + sh))

    finalize_bm(bm_steel, "Terminal_Steel_Structure_Coping_YColumns", mats["steel_dark"], col, tile_m=4.0, smooth=True)
    finalize_bm(bm_sky_frame, "Terminal_Skylight_Frames", mats["alu_cladding"], col, tile_m=2.0)
    finalize_bm(bm_sky_glass, "Terminal_Skylight_Glass", mats["glass_terminal"], col, tile_m=4.0, recalc_normals=False)


def _build_facade_and_interior(mats, col) -> None:
    t = ZONES["terminal"]
    x0, x1, y0, y1 = rect_bounds(t["center"][0], t["center"][1], t["length_x"], t["depth_y"])
    mz = t["mezzanine_z"]

    bm_conc = bmesh.new()
    add_box_to_bm(bm_conc, (t["length_x"], t["depth_y"], 0.45), (0.0, t["center"][1], 0.225))
    add_box_to_bm(bm_conc, (t["length_x"] - 8.0, t["depth_y"] - 10.0, 0.55), (0.0, t["center"][1] + 2.0, mz - 0.275))
    for sx in (-1.0, 1.0):
        ex = sx * (0.5 * t["length_x"] - 7.0)
        z_wall = terminal_roof_z(t["center"][1]) - 1.2
        add_box_to_bm(bm_conc, (14.0, t["depth_y"] - 2.0, z_wall), (ex, t["center"][1], 0.5 * z_wall))
    finalize_bm(bm_conc, "Terminal_Floors_And_EndCores", mats["interior_floor"], col, tile_m=UV_SCALES["concrete_slab_m"])

    bm_glass = bmesh.new()
    bm_mullion = bmesh.new()
    gx0, gx1 = x0 + 14.0, x1 - 14.0
    z_air = terminal_roof_z(y0) - 0.65
    z_land = terminal_roof_z(y1) - 0.65

    add_quad_to_bm(bm_glass, (gx0, y0, 0.45), (gx1, y0, 0.45), (gx1, y0, z_air), (gx0, y0, z_air))
    add_quad_to_bm(bm_glass, (gx1, y1, 0.45), (gx0, y1, 0.45), (gx0, y1, z_land), (gx1, y1, z_land))
    # Interior mezzanine glass safety balustrades visible behind facade
    y_bal_s = t["center"][1] - 0.5 * (t["depth_y"] - 10.0) + 2.0
    add_quad_to_bm(bm_glass, (gx0 + 6.0, y_bal_s, mz), (gx1 - 6.0, y_bal_s, mz),
                   (gx1 - 6.0, y_bal_s, mz + 1.15), (gx0 + 6.0, y_bal_s, mz + 1.15))
    add_box_to_bm(bm_mullion, (gx1 - gx0 - 12.0, 0.10, 0.08), (0.0, y_bal_s, mz + 1.18))

    n_m = int(round((gx1 - gx0) / 4.0))
    for i in range(n_m + 1):
        mx = gx0 + i * ((gx1 - gx0) / n_m)
        add_box_to_bm(bm_mullion, (0.14, 0.28, z_air), (mx, y0, 0.5 * z_air))
        add_box_to_bm(bm_mullion, (0.14, 0.28, z_land), (mx, y1, 0.5 * z_land))
    for tz in (3.6, 7.2, 10.8, 14.2):
        if tz < z_air:
            add_box_to_bm(bm_mullion, (gx1 - gx0, 0.24, 0.16), (0.0, y0, tz))
        if tz < z_land:
            add_box_to_bm(bm_mullion, (gx1 - gx0, 0.24, 0.16), (0.0, y1, tz))
    add_box_to_bm(bm_mullion, (gx1 - gx0, 0.48, 0.88), (0.0, y0, mz))
    add_box_to_bm(bm_mullion, (gx1 - gx0, 0.48, 0.88), (0.0, y1, mz))

    finalize_bm(bm_glass, "Terminal_CurtainWall_And_Balustrade_Glass", mats["glass_terminal"], col, tile_m=4.0, recalc_normals=False)
    finalize_bm(bm_mullion, "Terminal_CurtainWall_Mullions", mats["alu_cladding"], col, tile_m=4.0)

    # Interior Check-in Islands, Gate Lounge Seating Rows, Glowing FIDS Displays & Warm Cove Lighting
    bm_int = bmesh.new()
    bm_glow = bmesh.new()
    for idx, ix in enumerate((-112.0, -56.0, 0.0, 56.0, 112.0), start=1):
        # Check-in island counter + baggage conveyor spine on departures mezzanine
        add_box_to_bm(bm_int, (20.0, 4.4, 1.15), (ix, t["center"][1] + 9.0, mz + 0.575))
        add_box_to_bm(bm_int, (16.0, 1.2, 0.35), (ix, t["center"][1] + 9.0, mz + 1.32))
        # Departure lounge multi-row bench seating near airside curtain wall
        for row_y in (y0 + 5.0, y0 + 8.5, y0 + 12.0):
            add_box_to_bm(bm_int, (24.0, 0.85, 0.50), (ix, row_y, mz + 0.25))
            add_box_to_bm(bm_int, (24.0, 0.14, 0.55), (ix, row_y + 0.38, mz + 0.72))
        # Glowing Flight Information Display (FIDS) board suspended cleanly inside concourse
        add_box_to_bm(bm_int, (5.4, 0.24, 2.8), (ix, y0 + 14.5, mz + 4.4))
        create_vertical_decal_quad(f"Terminal_FIDS_Board_{idx:02d}", (ix, y0 + 14.35, mz + 4.4), 5.0, 2.45, mats["fids_board"], col, yaw_z=0.0)

    for ly in (y0 + 8.0, t["center"][1] - 6.0, t["center"][1] + 6.0, y1 - 8.0):
        zc = terminal_roof_z(ly) - 1.45
        add_box_to_bm(bm_glow, (t["length_x"] - 36.0, 0.85, 0.16), (0.0, ly, zc))

    finalize_bm(bm_int, "Terminal_Interior_Fixtures_Seating", mats["steel_dark"], col, tile_m=2.0)
    finalize_bm(bm_glow, "Terminal_Interior_Lighting", mats["interior_warm"], col, tile_m=4.0)


def _build_rooftop_hvac(mats, col) -> None:
    """Louvered HVAC yards with chiller banks, cylindrical fan shrouds, grilles, and sheet-metal duct trunks."""
    t = ZONES["terminal"]
    cy = t["center"][1]
    z_roof = terminal_roof_z(cy)
    bm_screen = bmesh.new()
    bm_units = bmesh.new()
    bm_dark = bmesh.new()

    for hx in (-62.0, 62.0):
        # 4-sided louvered screening parapet wall (open top so chillers & fans read sharply from above)
        add_box_to_bm(bm_screen, (38.0, 0.35, 2.3), (hx, cy - 6.2, z_roof + 0.9))
        add_box_to_bm(bm_screen, (38.0, 0.35, 2.3), (hx, cy + 6.2, z_roof + 0.9))
        add_box_to_bm(bm_screen, (0.35, 12.6, 2.3), (hx - 19.0, cy, z_roof + 0.9))
        add_box_to_bm(bm_screen, (0.35, 12.6, 2.3), (hx + 19.0, cy, z_roof + 0.9))
        # Main longitudinal sheet-metal supply/return duct trunk
        add_box_to_bm(bm_units, (34.0, 1.35, 1.05), (hx, cy + 4.4, z_roof + 0.65))
        for k in (-12.5, -4.2, 4.2, 12.5):
            add_box_to_bm(bm_units, (6.2, 6.4, 2.0), (hx + k, cy - 1.2, z_roof + 0.85))
            # Branch duct into trunk
            add_box_to_bm(bm_units, (1.1, 2.6, 0.85), (hx + k, cy + 2.8, z_roof + 0.65))
            # Twin rooftop fan shrouds + dark grille disks
            for fx_off in (-1.45, 1.45):
                for fy_off in (-1.4, 1.4):
                    add_cylinder_to_bm(bm_units, 0.88, 0.82, 0.42, (hx + k + fx_off, cy - 1.2 + fy_off, z_roof + 2.05), segments=14)
                    add_cylinder_to_bm(bm_dark, 0.72, 0.72, 0.08, (hx + k + fx_off, cy - 1.2 + fy_off, z_roof + 2.24), segments=14)

    finalize_bm(bm_screen, "Terminal_Roof_HVAC_Screens", mats["alu_cladding"], col, tile_m=4.0)
    finalize_bm(bm_units, "Terminal_Roof_HVAC_Chillers_Ducts", mats["steel_galv"], col, tile_m=2.0)
    finalize_bm(bm_dark, "Terminal_Roof_HVAC_FanGrilles", mats["steel_dark"], col, tile_m=1.0)


def build_section_04(mats):
    col = get_or_reset_collection(COLLECTION_NAME, reset=True)
    _build_sweeping_roof_and_skylights(mats, col)
    _build_facade_and_interior(mats, col)
    _build_rooftop_hvac(mats, col)
    print(f"[OK] {COLLECTION_NAME}: {len(col.objects)} objects")
    return col
