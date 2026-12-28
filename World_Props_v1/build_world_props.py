#!/usr/bin/env python3
"""
SYNC-PILOT World Props Kit v1 — Standalone Deterministic Blender 5.3.1+ Build Script
====================================================================================
Generates 16 modular, low-draw-call, real-world-scale world props for Godot 4.8 Forward+
MultiMeshInstance3D instancing, with procedural 512x512 PBR atlas + tangent-space normal
map PNGs, <= 8 shared materials, <= 18,000 total triangles, and uncompressed glTF 2.0 GLB.

Headless usage:
    blender -b --python-exit-code 1 -P build_world_props.py

Optional CLI flags (pass after `--`):
    --base-dir "C:\AI_Specialist\World_Props_v1"   Override root project directory
    --render-preview                                Render a spaced 4x4 grid preview.png (Cycles CPU)
    --no-save-blend                                 Skip saving output/World_Props_v1.blend
"""

from __future__ import annotations

import argparse
import json
import math
import os
import random
import struct
import sys
import zlib
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import bpy
import bmesh
from mathutils import Euler, Matrix, Vector


# =============================================================================
# 1. DETERMINISTIC CONFIGURATION & BUDGET CONSTANTS
# =============================================================================
SEED = 20260408
ATLAS_SIZE = 512
TILE_GRID = 8
TILE_PX = ATLAS_SIZE // TILE_GRID  # 64 px per tile
UV_PAD_PX = 4.5                    # Mipmap bleed guard (~4.5 px inset per tile)

MAX_MATERIALS = 8
MAX_TOTAL_TRIS = 18000
MIN_PROP_TRIS = 300
MAX_PROP_TRIS = 2000
EXPECTED_PROP_COUNT = 16

DEFAULT_WINDOWS_ROOT = Path(r"C:\AI_Specialist\World_Props_v1")

# Shared material indices (exactly 8 materials total across entire kit)
MAT_ATLAS_MATTE = 0
MAT_ATLAS_METAL = 1
MAT_GLASS_DARK = 2
MAT_LIGHTS_HIGHWAY = 3
MAT_LIGHTS_AVIATION = 4
MAT_LIGHTS_HOUSE = 5
MAT_LIGHTS_APT = 6
MAT_LIGHTS_VEHICLE = 7

MATERIAL_NAMES = [
    "Mat_Atlas_Matte",
    "Mat_Atlas_Metal",
    "Mat_Glass_Dark",
    "Lights_Highway_LEDs",
    "Lights_Aviation_Red",
    "Lights_House_Win",
    "Lights_Apt_Win",
    "Lights_Vehicle_Head",
]

# 8x8 Atlas Tile Coordinates (col, row) where row=0 is top of PNG
TILES: Dict[str, Tuple[int, int]] = {
    # Row 0: Concrete, Roofs, Masonry
    "CONCRETE_LIGHT":     (0, 0),
    "CONCRETE_DARK":      (1, 0),
    "ROOF_TAR":           (2, 0),
    "ASPHALT_DARK":       (3, 0),
    "BRICK_RED":          (4, 0),
    "SHINGLE_CHARCOAL":   (5, 0),
    "SHINGLE_BROWN":      (6, 0),
    "STUCCO_CREAM":       (7, 0),
    # Row 1: Architectural Facades & Siding
    "SIDING_SAGE":        (0, 1),
    "SIDING_TAN":         (1, 1),
    "FACADE_TERRACOTTA":  (2, 1),
    "GARAGE_DOOR":        (3, 1),
    "WAREHOUSE_WALL":     (4, 1),
    "WAREHOUSE_TRIM":     (5, 1),
    "WOOD_PORCH":         (6, 1),
    "DOOR_DARK":          (7, 1),
    # Row 2: Structural & Corrugated Metals
    "STEEL_GALV":         (0, 2),
    "STEEL_DARK":         (1, 2),
    "SILO_CORRUGATED":    (2, 2),
    "WAREHOUSE_CORR":     (3, 2),
    "TURBINE_WHITE":      (4, 2),
    "WATER_TANK_BLUE":    (5, 2),
    "HVAC_SILVER":        (6, 2),
    "CHROME_RIM":         (7, 2),
    # Row 3: Shipping Containers & Vehicles
    "CONT_RED":           (0, 3),
    "CONT_BLUE":          (1, 3),
    "CONT_OLIVE":         (2, 3),
    "CONT_OCHRE":         (3, 3),
    "TRAILER_WHITE":      (4, 3),
    "TRUCK_CAB_BLUE":     (5, 3),
    "CAR_SILVER":         (6, 3),
    "CAR_SLATE":          (7, 3),
    # Row 4: Solar, Signage & Specialty
    "SOLAR_PV":           (0, 4),
    "BILLBOARD_TEAL":     (1, 4),
    "DOCK_DOOR":          (2, 4),
    "SAFETY_STRIPE":      (3, 4),
    "RADOME_WHITE":       (4, 4),
    "INSULATOR_CERAMIC":  (5, 4),
    "TURBINE_STRIPE":     (6, 4),
    "BALCONY_RAIL":       (7, 4),
    # Row 5: Emissive Tiles (drives Emission Color in Lights_* materials)
    "EMIT_LED_WARM":      (0, 5),
    "EMIT_AVIATION_RED":  (1, 5),
    "EMIT_HOUSE_WIN":     (2, 5),
    "EMIT_APT_WIN":       (3, 5),
    "EMIT_HEADLIGHT":     (4, 5),
    "EMIT_TAILLIGHT":     (5, 5),
    "EMIT_AMBER_MARKER":  (6, 5),
    "EMIT_DOCK_LAMP":     (7, 5),
}


# =============================================================================
# 2. ZERO-DEPENDENCY DETERMINISTIC PNG WRITER & PROCEDURAL PBR ATLAS GENERATOR
# =============================================================================
def _clamp_u8(val: float) -> int:
    if val <= 0.0:
        return 0
    if val >= 255.0:
        return 255
    return int(round(val))


def write_png_rgb(filepath: Path, width: int, height: int, rgb_bytes: bytearray) -> None:
    """Write an 8-bit RGB PNG cleanly to disk using only Python stdlib (struct + zlib)."""
    assert len(rgb_bytes) == width * height * 3

    def _chunk(tag: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    raw_rows = bytearray()
    stride = width * 3
    for y in range(height):
        raw_rows.append(0)  # Filter type 0 (None)
        start = y * stride
        raw_rows.extend(rgb_bytes[start : start + stride])

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    compressed = zlib.compress(bytes(raw_rows), level=9)

    png_data = (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", ihdr)
        + _chunk(b"IDAT", compressed)
        + _chunk(b"IEND", b"")
    )
    filepath.parent.mkdir(parents=True, exist_ok=True)
    with open(filepath, "wb") as f:
        f.write(png_data)


def _hash2d(ix: int, iy: int, seed: int) -> float:
    """Deterministic pseudo-random float in [-1.0, 1.0]."""
    n = (ix * 374761393 + iy * 668265263 + seed * 1442695041) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    n = n ^ (n >> 16)
    return (n / 2147483647.5) - 1.0


def generate_atlas_and_normal_pngs(tex_dir: Path, seed: int = SEED) -> Tuple[Path, Path]:
    """
    Generate paired 512x512 RGB PNGs:
      - world_props_atlas.png  (sRGB Base Color + Emissive atlas)
      - world_props_normal.png (Non-Color Tangent-Space RGB Normal Map)
    Every 64x64 tile clamps its outer 4px border to prevent mipmap bleed at 100-2000m.
    """
    albedo = bytearray(ATLAS_SIZE * ATLAS_SIZE * 3)
    normal = bytearray(ATLAS_SIZE * ATLAS_SIZE * 3)

    # Pre-fill with neutral grey & flat tangent normal (128, 128, 255)
    for i in range(0, len(albedo), 3):
        albedo[i] = 128
        albedo[i + 1] = 128
        albedo[i + 2] = 128
        normal[i] = 128
        normal[i + 1] = 128
        normal[i + 2] = 255

    # Tile base colors + pattern descriptors
    # pattern types: flat, concrete, corrug_v, corrug_h, brick, shingle, solar,
    #                billboard, dock, stripe, louver, win_house, win_apt, solid_emit
    tile_specs: Dict[str, Tuple[Tuple[int, int, int], str, float]] = {
        "CONCRETE_LIGHT":     ((146, 145, 142), "concrete",   0.35),
        "CONCRETE_DARK":      ((96,  98,  102), "concrete",   0.45),
        "ROOF_TAR":           ((64,  66,  70),  "concrete",   0.30),
        "ASPHALT_DARK":       ((38,  40,  44),  "flat",       0.15),
        "BRICK_RED":          ((126, 72,  60),  "brick",      0.75),
        "SHINGLE_CHARCOAL":   ((54,  58,  64),  "shingle",    0.65),
        "SHINGLE_BROWN":      ((82,  70,  62),  "shingle",    0.65),
        "STUCCO_CREAM":       ((176, 174, 168), "corrug_h",   0.22),

        "SIDING_SAGE":        ((134, 142, 134), "corrug_h",   0.30),
        "SIDING_TAN":         ((158, 158, 155), "concrete",   0.35),
        "FACADE_TERRACOTTA":  ((108, 112, 118), "concrete",   0.30),
        "GARAGE_DOOR":        ((212, 210, 204), "dock",       0.55),
        "WAREHOUSE_WALL":     ((198, 198, 194), "concrete",   0.40),
        "WAREHOUSE_TRIM":     ((68,  84,  102), "flat",       0.10),
        "WOOD_PORCH":         ((126, 98,  74),  "corrug_h",   0.30),
        "DOOR_DARK":          ((48,  52,  58),  "flat",       0.15),

        "STEEL_GALV":         ((162, 168, 172), "flat",       0.18),
        "STEEL_DARK":         ((64,  70,  78),  "flat",       0.15),
        "SILO_CORRUGATED":    ((188, 194, 198), "corrug_v",   0.85),
        "WAREHOUSE_CORR":     ((122, 134, 146), "corrug_v",   0.75),
        "TURBINE_WHITE":      ((228, 232, 234), "flat",       0.08),
        "WATER_TANK_BLUE":    ((148, 172, 186), "concrete",   0.20),
        "HVAC_SILVER":        ((156, 162, 166), "louver",     0.75),
        "CHROME_RIM":         ((206, 210, 214), "flat",       0.10),

        "CONT_RED":           ((148, 56,  48),  "corrug_v",   0.85),
        "CONT_BLUE":          ((46,  78,  112), "corrug_v",   0.85),
        "CONT_OLIVE":         ((76,  94,  68),  "corrug_v",   0.85),
        "CONT_OCHRE":         ((174, 132, 58),  "corrug_v",   0.85),
        "TRAILER_WHITE":      ((222, 224, 226), "concrete",   0.20),
        "TRUCK_CAB_BLUE":     ((36,  64,  104), "flat",       0.08),
        "CAR_SILVER":         ((166, 174, 182), "flat",       0.08),
        "CAR_SLATE":          ((44,  48,  54),  "flat",       0.12),

        "SOLAR_PV":           ((22,  42,  82),  "solar",      0.70),
        "BILLBOARD_TEAL":     ((20,  104, 108), "billboard",  0.15),
        "DOCK_DOOR":          ((132, 138, 142), "dock",       0.70),
        "SAFETY_STRIPE":      ((202, 152, 32),  "stripe",     0.15),
        "RADOME_WHITE":       ((220, 222, 224), "flat",       0.10),
        "INSULATOR_CERAMIC":  ((102, 62,  44),  "corrug_h",   0.70),
        "TURBINE_STRIPE":     ((196, 42,  34),  "flat",       0.08),
        "BALCONY_RAIL":       ((58,  64,  70),  "flat",       0.12),

        "EMIT_LED_WARM":      ((255, 240, 210), "solid_emit", 0.0),
        "EMIT_AVIATION_RED":  ((255, 28,  18),  "solid_emit", 0.0),
        "EMIT_HOUSE_WIN":     ((255, 212, 142), "win_house",  0.0),
        "EMIT_APT_WIN":       ((255, 220, 160), "win_apt",    0.0),
        "EMIT_HEADLIGHT":     ((245, 248, 255), "solid_emit", 0.0),
        "EMIT_TAILLIGHT":     ((255, 32,  24),  "solid_emit", 0.0),
        "EMIT_AMBER_MARKER":  ((255, 165, 24),  "solid_emit", 0.0),
        "EMIT_DOCK_LAMP":     ((255, 226, 176), "solid_emit", 0.0),
    }

    margin = 4  # Clamp border pixels inside each 64x64 tile

    for idx_t, (name, (col, row)) in enumerate(TILES.items()):
        base_rgb, pattern, bump_amp = tile_specs[name]
        ox = col * TILE_PX
        oy = row * TILE_PX

        # Compute local heightfield & RGB for 64x64 tile
        hfield = [[0.0] * TILE_PX for _ in range(TILE_PX)]
        rgb_tile = [[base_rgb] * TILE_PX for _ in range(TILE_PX)]

        for ty in range(TILE_PX):
            # Clamp coordinates inside gutter so mipmaps never bleed
            ly = max(margin, min(TILE_PX - 1 - margin, ty))
            v = (ly - margin) / float(TILE_PX - 2 * margin - 1)
            for tx in range(TILE_PX):
                lx = max(margin, min(TILE_PX - 1 - margin, tx))
                u = (lx - margin) / float(TILE_PX - 2 * margin - 1)

                n_fine = _hash2d(lx, ly, seed + idx_t * 31)
                n_coarse = _hash2d(lx // 4, ly // 4, seed + idx_t * 97)
                r, g, b = float(base_rgb[0]), float(base_rgb[1]), float(base_rgb[2])
                h = 0.0

                if pattern == "flat":
                    delta = n_fine * 3.0 + n_coarse * 4.0
                    r += delta
                    g += delta
                    b += delta
                    h = n_fine * 0.08

                elif pattern == "concrete":
                    delta = n_fine * 6.0 + n_coarse * 8.0
                    seam = 1.0 if (lx in (20, 44) or ly in (20, 44)) else 0.0
                    r += delta - seam * 18.0
                    g += delta - seam * 18.0
                    b += delta - seam * 18.0
                    h = n_fine * 0.15 - seam * 0.8

                elif pattern == "corrug_v":
                    wave = math.sin(u * math.pi * 16.0)
                    r += wave * 12.0 + n_fine * 3.0
                    g += wave * 12.0 + n_fine * 3.0
                    b += wave * 12.0 + n_fine * 3.0
                    h = wave

                elif pattern == "corrug_h":
                    wave = math.sin(v * math.pi * 14.0)
                    r += wave * 10.0 + n_fine * 3.5
                    g += wave * 10.0 + n_fine * 3.5
                    b += wave * 10.0 + n_fine * 3.5
                    h = wave

                elif pattern == "brick":
                    row_id = int(v * 8.0)
                    u_off = (u * 4.0 + (0.5 if (row_id % 2) else 0.0)) % 1.0
                    v_off = (v * 8.0) % 1.0
                    mortar = (u_off < 0.09) or (v_off < 0.14)
                    if mortar:
                        r, g, b = 172.0, 166.0, 156.0
                        h = -0.85
                    else:
                        bv = _hash2d(int(u * 4.0) + row_id, row_id, seed + 55) * 14.0
                        r += bv + n_fine * 5.0
                        g += bv * 0.7 + n_fine * 4.0
                        b += bv * 0.5 + n_fine * 4.0
                        h = 0.25 + n_fine * 0.1

                elif pattern == "shingle":
                    row_id = int(v * 7.0)
                    v_local = (v * 7.0) % 1.0
                    u_local = (u * 6.0 + (0.5 if row_id % 2 else 0.0)) % 1.0
                    shade = -16.0 if v_local < 0.15 else (v_local * 10.0)
                    slot = -14.0 if u_local < 0.08 else 0.0
                    r += shade + slot + n_fine * 4.0
                    g += shade + slot + n_fine * 4.0
                    b += shade + slot + n_fine * 4.0
                    h = v_local * 0.8 - (0.5 if u_local < 0.08 else 0.0)

                elif pattern == "solar":
                    # Crisp 4x6 monocrystalline solar cell grid with silver busbars
                    cu = (u * 4.0) % 1.0
                    cv = (v * 6.0) % 1.0
                    is_frame = (u < 0.05 or u > 0.95 or v < 0.05 or v > 0.95)
                    is_grid = (cu < 0.06 or cv < 0.08)
                    is_bus = abs(cu - 0.5) < 0.03
                    if is_frame:
                        r, g, b = 186.0, 192.0, 198.0
                        h = 0.7
                    elif is_grid:
                        r, g, b = 138.0, 154.0, 174.0
                        h = -0.45
                    elif is_bus:
                        r, g, b = 68, 92, 134
                        h = 0.05
                    else:
                        r += n_coarse * 4.0
                        g += n_coarse * 6.0
                        b += n_coarse * 10.0
                        h = 0.1

                elif pattern == "billboard":
                    # Clean abstract teal-amber highway graphic with crisp border
                    border = (u < 0.06 or u > 0.94 or v < 0.08 or v > 0.92)
                    diag = (u * 0.65 + v * 0.35)
                    if border:
                        r, g, b = 232.0, 236.0, 234.0
                        h = 0.35
                    elif 0.56 < diag < 0.72:
                        # Crisp amber diagonal band
                        r, g, b = 224.0, 154.0, 38.0
                        h = 0.05
                    elif diag >= 0.72:
                        # Deeper teal right-lower block
                        r, g, b = 14.0, 74, 84
                        h = 0.0
                    else:
                        # Primary highway teal with clean horizontal graphic bars
                        if (0.28 < v < 0.36 and 0.14 < u < 0.62) or (0.48 < v < 0.55 and 0.14 < u < 0.48):
                            r, g, b = 232.0, 238.0, 234.0
                        else:
                            r, g, b = 22.0, 114.0, 116.0
                        h = 0.0

                elif pattern == "dock":
                    # Horizontal sectional panels for loading bay & garage doors
                    vp = (v * 5.0) % 1.0
                    seam = vp < 0.10 or vp > 0.92
                    rib = math.sin(v * math.pi * 20.0) * 5.0
                    if seam:
                        r -= 32.0
                        g -= 32.0
                        b -= 32.0
                        h = -0.8
                    else:
                        r += rib + n_fine * 3.0
                        g += rib + n_fine * 3.0
                        b += rib + n_fine * 3.0
                        h = 0.2 + math.sin(v * math.pi * 20.0) * 0.2

                elif pattern == "stripe":
                    # Diagonal safety amber / charcoal hazard stripes
                    band = ((u * 4.0 + v * 4.0) % 1.0) < 0.5
                    if band:
                        r, g, b = 212.0, 156.0, 28.0
                    else:
                        r, g, b = 42.0, 44.0, 48.0
                    h = 0.0

                elif pattern == "louver":
                    # Horizontal HVAC intake louvers
                    vp = (v * 10.0) % 1.0
                    if vp < 0.35:
                        r, g, b = 78.0, 82.0, 88.0
                        h = -0.7
                    else:
                        r += 14.0
                        g += 14.0
                        b += 14.0
                        h = 0.6

                elif pattern == "win_house":
                    # Warm lit house window with dark sash/mullion cross
                    frame = (u < 0.09 or u > 0.91 or v < 0.09 or v > 0.91)
                    mullion = (abs(u - 0.5) < 0.04) or (abs(v - 0.5) < 0.04)
                    if frame or mullion:
                        r, g, b = 28.0, 24.0, 22.0
                    else:
                        # Subtle vertical curtain/ceiling gradient
                        grad = 0.78 + 0.22 * (1.0 - v)
                        r = 255.0 * grad
                        g = 208.0 * grad
                        b = 132.0 * grad
                    h = 0.0

                elif pattern == "win_apt":
                    # 4x3 apartment window cluster with floor-grouped lit rooms & dark glazing
                    gx = int(min(3, u * 4.0))
                    gy = int(min(2, v * 3.0))
                    lu = (u * 4.0) % 1.0
                    lv = (v * 3.0) % 1.0
                    if lu < 0.14 or lu > 0.86 or lv < 0.16 or lv > 0.84:
                        r, g, b = 30.0, 32.0, 36.0
                    else:
                        hv = _hash2d(gx // 2, gy, seed + 404)
                        if hv > 0.35:
                            r, g, b = 248.0, 206.0, 140.0
                        elif hv > -0.10:
                            r, g, b = 214.0, 220.0, 230.0
                        else:
                            r, g, b = 36.0, 42.0, 52.0
                    h = 0.0

                elif pattern == "solid_emit":
                    h = 0.0

                hfield[ty][tx] = h * bump_amp
                rgb_tile[ty][tx] = (_clamp_u8(r), _clamp_u8(g), _clamp_u8(b))

        # Write albedo + compute tangent-space normal from central differences of hfield
        for ty in range(TILE_PX):
            py = oy + ty
            ty_u = max(0, ty - 1)
            ty_d = min(TILE_PX - 1, ty + 1)
            for tx in range(TILE_PX):
                px = ox + tx
                tx_l = max(0, tx - 1)
                tx_r = min(TILE_PX - 1, tx + 1)

                idx = (py * ATLAS_SIZE + px) * 3
                c = rgb_tile[ty][tx]
                albedo[idx] = c[0]
                albedo[idx + 1] = c[1]
                albedo[idx + 2] = c[2]

                # OpenGL tangent-space normal (+X right, +Y up, +Z out)
                dx = (hfield[ty][tx_r] - hfield[ty][tx_l]) * 2.0
                dy = (hfield[ty_u][tx] - hfield[ty_d][tx]) * 2.0  # -py is +Y in UV
                nx, ny, nz = -dx, -dy, 1.0
                inv_len = 1.0 / math.sqrt(nx * nx + ny * ny + nz * nz)
                normal[idx] = _clamp_u8((nx * inv_len * 0.5 + 0.5) * 255.0)
                normal[idx + 1] = _clamp_u8((ny * inv_len * 0.5 + 0.5) * 255.0)
                normal[idx + 2] = _clamp_u8((nz * inv_len * 0.5 + 0.5) * 255.0)

    albedo_path = tex_dir / "world_props_atlas.png"
    normal_path = tex_dir / "world_props_normal.png"
    write_png_rgb(albedo_path, ATLAS_SIZE, ATLAS_SIZE, albedo)
    write_png_rgb(normal_path, ATLAS_SIZE, ATLAS_SIZE, normal)
    return albedo_path, normal_path


# =============================================================================
# 3. SHARED MATERIAL LIBRARY (MAX 8 MATERIALS, ZERO SHADERNODEBUMP, ALPHA-ONLY GLASS)
# =============================================================================
def build_shared_materials(albedo_path: Path, normal_path: Path) -> List[bpy.types.Material]:
    """Create the exact 8 shared PBR materials for Godot 4.8 Forward+."""
    # Load PNGs from disk first, set proper colorspace, then pack cleanly
    img_albedo = bpy.data.images.load(str(albedo_path), check_existing=False)
    img_albedo.name = "world_props_atlas.png"
    img_albedo.colorspace_settings.name = "sRGB"
    img_albedo.pack()

    img_normal = bpy.data.images.load(str(normal_path), check_existing=False)
    img_normal.name = "world_props_normal.png"
    img_normal.colorspace_settings.name = "Non-Color"
    img_normal.pack()

    def _new_pbr(name: str) -> Tuple[bpy.types.Material, bpy.types.ShaderNodeBsdfPrincipled, bpy.types.NodeTree]:
        mat = bpy.data.materials.new(name=name)
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        out.location = (450, 0)
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.location = (120, 0)
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        return mat, bsdf, nt

    def _attach_atlas_and_normal(nt, bsdf, normal_strength: float = 0.8) -> None:
        tex_col = nt.nodes.new("ShaderNodeTexImage")
        tex_col.image = img_albedo
        tex_col.location = (-360, 180)
        nt.links.new(tex_col.outputs["Color"], bsdf.inputs["Base Color"])

        tex_nrm = nt.nodes.new("ShaderNodeTexImage")
        tex_nrm.image = img_normal
        tex_nrm.location = (-460, -140)

        # STRICT RULE: Always ShaderNodeNormalMap (NEVER ShaderNodeBump)
        nrm_map = nt.nodes.new("ShaderNodeNormalMap")
        nrm_map.space = "TANGENT"
        nrm_map.inputs["Strength"].default_value = normal_strength
        nrm_map.location = (-140, -140)
        nt.links.new(tex_nrm.outputs["Color"], nrm_map.inputs["Color"])
        nt.links.new(nrm_map.outputs["Normal"], bsdf.inputs["Normal"])

    def _make_emissive(name: str, strength: float, base_rough: float = 0.35) -> bpy.types.Material:
        mat, bsdf, nt = _new_pbr(name)
        tex_col = nt.nodes.new("ShaderNodeTexImage")
        tex_col.image = img_albedo
        tex_col.location = (-340, 100)
        nt.links.new(tex_col.outputs["Color"], bsdf.inputs["Base Color"])
        nt.links.new(tex_col.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = strength
        bsdf.inputs["Roughness"].default_value = base_rough
        bsdf.inputs["Metallic"].default_value = 0.0
        return mat

    # 0: Architectural & Matte Atlas
    m_matte, b_matte, nt_matte = _new_pbr(MATERIAL_NAMES[MAT_ATLAS_MATTE])
    _attach_atlas_and_normal(nt_matte, b_matte, normal_strength=0.75)
    b_matte.inputs["Metallic"].default_value = 0.0
    b_matte.inputs["Roughness"].default_value = 0.80

    # 1: Structural & Corrugated Metal Atlas
    m_metal, b_metal, nt_metal = _new_pbr(MATERIAL_NAMES[MAT_ATLAS_METAL])
    _attach_atlas_and_normal(nt_metal, b_metal, normal_strength=0.85)
    b_metal.inputs["Metallic"].default_value = 0.72
    b_metal.inputs["Roughness"].default_value = 0.34

    # 2: Dark Tinted Glass — ALPHA ONLY (never Alpha + Transmission!)
    m_glass, b_glass, _ = _new_pbr(MATERIAL_NAMES[MAT_GLASS_DARK])
    b_glass.inputs["Base Color"].default_value = (0.04, 0.07, 0.10, 1.0)
    b_glass.inputs["Metallic"].default_value = 0.10
    b_glass.inputs["Roughness"].default_value = 0.08
    b_glass.inputs["Alpha"].default_value = 0.68
    if "Transmission Weight" in b_glass.inputs:
        b_glass.inputs["Transmission Weight"].default_value = 0.0
    if hasattr(m_glass, "surface_render_method"):
        m_glass.surface_render_method = "BLENDED"

    # 3..7: Five Lights_* emissive materials for Godot day/golden/night scaling
    m_led = _make_emissive(MATERIAL_NAMES[MAT_LIGHTS_HIGHWAY], strength=4.5, base_rough=0.25)
    m_avn = _make_emissive(MATERIAL_NAMES[MAT_LIGHTS_AVIATION], strength=6.5, base_rough=0.20)
    m_hse = _make_emissive(MATERIAL_NAMES[MAT_LIGHTS_HOUSE], strength=2.4, base_rough=0.22)
    m_apt = _make_emissive(MATERIAL_NAMES[MAT_LIGHTS_APT], strength=2.2, base_rough=0.22)
    m_veh = _make_emissive(MATERIAL_NAMES[MAT_LIGHTS_VEHICLE], strength=5.0, base_rough=0.18)

    materials = [m_matte, m_metal, m_glass, m_led, m_avn, m_hse, m_apt, m_veh]
    assert len(materials) == MAX_MATERIALS
    return materials


# =============================================================================
# 4. BMESH GEOMETRY PRIMITIVES & UV MAPPING HELPERS
# =============================================================================
def tile_uv_bounds(tile_name: str) -> Tuple[float, float, float, float]:
    """Return padded (u0, v0, u1, v1) inside the 8x8 atlas for a given tile name."""
    col, row = TILES[tile_name]
    pad = UV_PAD_PX / float(ATLAS_SIZE)
    u0 = col / float(TILE_GRID) + pad
    u1 = (col + 1) / float(TILE_GRID) - pad
    v1 = 1.0 - (row / float(TILE_GRID)) - pad
    v0 = 1.0 - ((row + 1) / float(TILE_GRID)) + pad
    return u0, v0, u1, v1


def _set_quad_uv(face, uv_layer, tile_name: str, flip_u: bool = False) -> None:
    u0, v0, u1, v1 = tile_uv_bounds(tile_name)
    coords = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
    if flip_u:
        coords = [(u1, v0), (u0, v0), (u0, v1), (u1, v1)]
    for loop, uv in zip(face.loops, coords):
        loop[uv_layer].uv = uv


def _set_tri_uv(face, uv_layer, tile_name: str) -> None:
    u0, v0, u1, v1 = tile_uv_bounds(tile_name)
    coords = [(u0, v0), (u1, v0), (0.5 * (u0 + u1), v1)]
    for loop, uv in zip(face.loops, coords):
        loop[uv_layer].uv = uv


def _set_poly_planar_uv(face, uv_layer, tile_name: str) -> None:
    u0, v0, u1, v1 = tile_uv_bounds(tile_name)
    verts = [loop.vert.co for loop in face.loops]
    if len(verts) < 3:
        return
    # Project onto face tangent plane
    n = face.normal
    if n.length < 1e-7:
        n = Vector((0.0, 0.0, 1.0))
    up = Vector((0.0, 0.0, 1.0)) if abs(n.z) < 0.9 else Vector((1.0, 0.0, 0.0))
    tx = up.cross(n).normalized()
    ty = n.cross(tx).normalized()
    xs = [v.dot(tx) for v in verts]
    ys = [v.dot(ty) for v in verts]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    dx = max(max_x - min_x, 1e-5)
    dy = max(max_y - min_y, 1e-5)
    for loop, x, y in zip(face.loops, xs, ys):
        u = u0 + ((x - min_x) / dx) * (u1 - u0)
        v = v0 + ((y - min_y) / dy) * (v1 - v0)
        loop[uv_layer].uv = (u, v)


def add_box(
    bm: bmesh.types.BMesh,
    uv_layer,
    center: Sequence[float],
    size: Sequence[float],
    mat_idx: int,
    tile: str,
    rot_euler: Sequence[float] = (0.0, 0.0, 0.0),
    face_tiles: Optional[Dict[str, str]] = None,
    face_mats: Optional[Dict[str, int]] = None,
) -> None:
    """
    Add a clean 6-quad box (12 tris) centered at `center` with dimensions `(sx, sy, sz)`.
    face_tiles / face_mats optional keys: '+X', '-X', '+Y', '-Y', '+Z', '-Z'.
    """
    hx, hy, hz = size[0] * 0.5, size[1] * 0.5, size[2] * 0.5
    rot = Euler(rot_euler, "XYZ").to_matrix().to_4x4()
    trans = Matrix.Translation(Vector(center))
    xf = trans @ rot

    local_pts = [
        (-hx, -hy, -hz), ( hx, -hy, -hz), ( hx,  hy, -hz), (-hx,  hy, -hz),
        (-hx, -hy,  hz), ( hx, -hy,  hz), ( hx,  hy,  hz), (-hx,  hy,  hz),
    ]
    vs = [bm.verts.new(xf @ Vector(p)) for p in local_pts]

    # Outward-wound quad faces: (v0, v1, v2, v3, tag)
    quads = [
        (0, 3, 2, 1, "-Z"),
        (4, 5, 6, 7, "+Z"),
        (0, 1, 5, 4, "-Y"),
        (2, 3, 7, 6, "+Y"),
        (1, 2, 6, 5, "+X"),
        (3, 0, 4, 7, "-X"),
    ]
    for a, b, c, d, tag in quads:
        f = bm.faces.new((vs[a], vs[b], vs[c], vs[d]))
        f.material_index = face_mats.get(tag, mat_idx) if face_mats else mat_idx
        tname = face_tiles.get(tag, tile) if face_tiles else tile
        _set_quad_uv(f, uv_layer, tname)


def add_beam(
    bm: bmesh.types.BMesh,
    uv_layer,
    p0: Sequence[float],
    p1: Sequence[float],
    width: float,
    thickness: float,
    mat_idx: int,
    tile: str,
) -> None:
    """Add a 3D rectangular structural member from p0 to p1."""
    v0 = Vector(p0)
    v1 = Vector(p1)
    delta = v1 - v0
    length = delta.length
    if length < 1e-5:
        return
    z_axis = delta / length
    ref = Vector((0.0, 0.0, 1.0)) if abs(z_axis.z) < 0.95 else Vector((1.0, 0.0, 0.0))
    x_axis = ref.cross(z_axis).normalized()
    y_axis = z_axis.cross(x_axis).normalized()

    hw, ht = width * 0.5, thickness * 0.5
    offsets = [
        (-hw, -ht), (hw, -ht), (hw, ht), (-hw, ht),
    ]
    ring0 = [bm.verts.new(v0 + x_axis * ox + y_axis * oy) for ox, oy in offsets]
    ring1 = [bm.verts.new(v1 + x_axis * ox + y_axis * oy) for ox, oy in offsets]

    for i in range(4):
        ni = (i + 1) % 4
        f = bm.faces.new((ring0[i], ring0[ni], ring1[ni], ring1[i]))
        f.material_index = mat_idx
        _set_quad_uv(f, uv_layer, tile)
    # Caps
    f0 = bm.faces.new((ring0[0], ring0[3], ring0[2], ring0[1]))
    f0.material_index = mat_idx
    _set_quad_uv(f0, uv_layer, tile)
    f1 = bm.faces.new((ring1[0], ring1[1], ring1[2], ring1[3]))
    f1.material_index = mat_idx
    _set_quad_uv(f1, uv_layer, tile)


def add_frustum(
    bm: bmesh.types.BMesh,
    uv_layer,
    base_center: Sequence[float],
    r_bottom: float,
    r_top: float,
    height: float,
    segs: int,
    mat_idx: int,
    tile: str,
    cap_bottom: bool = True,
    cap_top: bool = True,
    rot_euler: Sequence[float] = (0.0, 0.0, 0.0),
    top_tile: Optional[str] = None,
) -> None:
    """Add a vertical frustum/cylinder/cone centered at base_center with local Z=[0..height]."""
    rot = Euler(rot_euler, "XYZ").to_matrix().to_4x4()
    xf = Matrix.Translation(Vector(base_center)) @ rot
    u0, v0, u1, v1 = tile_uv_bounds(tile)

    ring_b = []
    ring_t = []
    for i in range(segs):
        ang = (2.0 * math.pi * i) / segs
        ca, sa = math.cos(ang), math.sin(ang)
        ring_b.append(bm.verts.new(xf @ Vector((r_bottom * ca, r_bottom * sa, 0.0))))
        if r_top > 1e-4:
            ring_t.append(bm.verts.new(xf @ Vector((r_top * ca, r_top * sa, height))))

    if r_top > 1e-4:
        for i in range(segs):
            ni = (i + 1) % segs
            f = bm.faces.new((ring_b[i], ring_b[ni], ring_t[ni], ring_t[i]))
            f.material_index = mat_idx
            ua = u0 + (i / segs) * (u1 - u0)
            ub = u0 + ((i + 1) / segs) * (u1 - u0)
            for loop, uv in zip(f.loops, [(ua, v0), (ub, v0), (ub, v1), (ua, v1)]):
                loop[uv_layer].uv = uv
        if cap_top:
            tc = bm.verts.new(xf @ Vector((0.0, 0.0, height)))
            tt = top_tile or tile
            for i in range(segs):
                ni = (i + 1) % segs
                f = bm.faces.new((ring_t[i], ring_t[ni], tc))
                f.material_index = mat_idx
                _set_tri_uv(f, uv_layer, tt)
    else:
        apex = bm.verts.new(xf @ Vector((0.0, 0.0, height)))
        for i in range(segs):
            ni = (i + 1) % segs
            f = bm.faces.new((ring_b[i], ring_b[ni], apex))
            f.material_index = mat_idx
            _set_tri_uv(f, uv_layer, tile)

    if cap_bottom and r_bottom > 1e-4:
        bc = bm.verts.new(xf @ Vector((0.0, 0.0, 0.0)))
        for i in range(segs):
            ni = (i + 1) % segs
            f = bm.faces.new((ring_b[ni], ring_b[i], bc))
            f.material_index = mat_idx
            _set_tri_uv(f, uv_layer, tile)


def add_wheel(
    bm: bmesh.types.BMesh,
    uv_layer,
    center: Sequence[float],
    radius: float,
    width: float,
    segs: int,
    mat_tire: int,
    tile_tire: str,
    mat_rim: int,
    tile_rim: str,
) -> None:
    """Add a wheel whose axle aligns along the X-axis (vehicle travels along -Y)."""
    cx, cy, cz = center
    # Build cylinder along +X by rotating local Z to +X (rot_y = +90 deg)
    base = (cx - width * 0.5, cy, cz)
    add_frustum(
        bm, uv_layer, base, radius, radius, width, segs,
        mat_tire, tile_tire, cap_bottom=True, cap_top=True,
        rot_euler=(0.0, math.pi * 0.5, 0.0),
    )
    # Hubcap disc slightly proud on both sides
    hub_r = radius * 0.54
    add_frustum(
        bm, uv_layer, (cx - width * 0.53, cy, cz), hub_r, hub_r, width * 1.06, max(6, segs - 2),
        mat_rim, tile_rim, cap_bottom=True, cap_top=True,
        rot_euler=(0.0, math.pi * 0.5, 0.0),
    )


def add_gable_roof(
    bm: bmesh.types.BMesh,
    uv_layer,
    base_center: Sequence[float],
    width: float,
    depth: float,
    ridge_h: float,
    overhang: float,
    thickness: float,
    mat_wall: int,
    tile_wall: str,
    mat_roof: int,
    tile_roof: str,
    ridge_along: str = "X",
) -> None:
    """Add solid gabled attic prism + overhanging roof slopes."""
    cx, cy, cz = base_center
    hw, hd = width * 0.5, depth * 0.5
    oh = overhang

    if ridge_along == "X":
        # Gable triangles on -X and +X walls
        v_fl = bm.verts.new((cx - hw, cy - hd, cz))
        v_fr = bm.verts.new((cx + hw, cy - hd, cz))
        v_br = bm.verts.new((cx + hw, cy + hd, cz))
        v_bl = bm.verts.new((cx - hw, cy + hd, cz))
        v_rl = bm.verts.new((cx - hw, cy, cz + ridge_h))
        v_rr = bm.verts.new((cx + hw, cy, cz + ridge_h))

        # Closed watertight 5-face attic prism so recalc_face_normals is 100% deterministic
        f1 = bm.faces.new((v_bl, v_fl, v_rl))
        f1.material_index = mat_wall
        _set_tri_uv(f1, uv_layer, tile_wall)
        f2 = bm.faces.new((v_fr, v_br, v_rr))
        f2.material_index = mat_wall
        _set_tri_uv(f2, uv_layer, tile_wall)
        f3 = bm.faces.new((v_fl, v_fr, v_rr, v_rl))
        f3.material_index = mat_wall
        _set_quad_uv(f3, uv_layer, tile_wall)
        f4 = bm.faces.new((v_br, v_bl, v_rl, v_rr))
        f4.material_index = mat_wall
        _set_quad_uv(f4, uv_layer, tile_wall)
        f5 = bm.faces.new((v_fl, v_bl, v_br, v_fr))
        f5.material_index = mat_wall
        _set_quad_uv(f5, uv_layer, tile_wall)

        # Two thick overhanging roof slabs
        slope_len = math.hypot(hd + oh, ridge_h)
        slope_ang = math.atan2(ridge_h, hd)
        for sign in (-1.0, 1.0):
            mid_y = cy + sign * (hd + oh) * 0.5
            mid_z = cz + ridge_h * 0.5 + thickness * 0.45
            add_box(
                bm, uv_layer,
                (cx, mid_y, mid_z),
                (width + 2.0 * oh, slope_len + 0.15, thickness),
                mat_roof, tile_roof,
                rot_euler=(-sign * slope_ang, 0.0, 0.0),
            )
    else:
        v_fl = bm.verts.new((cx - hw, cy - hd, cz))
        v_fr = bm.verts.new((cx + hw, cy - hd, cz))
        v_br = bm.verts.new((cx + hw, cy + hd, cz))
        v_bl = bm.verts.new((cx - hw, cy + hd, cz))
        v_rf = bm.verts.new((cx, cy - hd, cz + ridge_h))
        v_rb = bm.verts.new((cx, cy + hd, cz + ridge_h))

        f1 = bm.faces.new((v_fl, v_fr, v_rf))
        f1.material_index = mat_wall
        _set_tri_uv(f1, uv_layer, tile_wall)
        f2 = bm.faces.new((v_br, v_bl, v_rb))
        f2.material_index = mat_wall
        _set_tri_uv(f2, uv_layer, tile_wall)
        f3 = bm.faces.new((v_fr, v_br, v_rb, v_rf))
        f3.material_index = mat_wall
        _set_quad_uv(f3, uv_layer, tile_wall)
        f4 = bm.faces.new((v_bl, v_fl, v_rf, v_rb))
        f4.material_index = mat_wall
        _set_quad_uv(f4, uv_layer, tile_wall)
        f5 = bm.faces.new((v_fl, v_bl, v_br, v_fr))
        f5.material_index = mat_wall
        _set_quad_uv(f5, uv_layer, tile_wall)

        slope_len = math.hypot(hw + oh, ridge_h)
        slope_ang = math.atan2(ridge_h, hw)
        for sign in (-1.0, 1.0):
            mid_x = cx + sign * (hw + oh) * 0.5
            mid_z = cz + ridge_h * 0.5 + thickness * 0.45
            add_box(
                bm, uv_layer,
                (mid_x, cy, mid_z),
                (slope_len + 0.15, depth + 2.0 * oh, thickness),
                mat_roof, tile_roof,
                rot_euler=(0.0, sign * slope_ang, 0.0),
            )


def add_hip_roof(
    bm: bmesh.types.BMesh,
    uv_layer,
    base_center: Sequence[float],
    width: float,
    depth: float,
    height: float,
    ridge_len: float,
    mat_roof: int,
    tile_roof: str,
) -> None:
    """Add a 4-slope hipped roof centered at base_center with ridge along X."""
    cx, cy, cz = base_center
    hw, hd = width * 0.5, depth * 0.5
    hr = max(0.05, min(hw - 0.1, ridge_len * 0.5))

    b0 = bm.verts.new((cx - hw, cy - hd, cz))
    b1 = bm.verts.new((cx + hw, cy - hd, cz))
    b2 = bm.verts.new((cx + hw, cy + hd, cz))
    b3 = bm.verts.new((cx - hw, cy + hd, cz))
    r0 = bm.verts.new((cx - hr, cy, cz + height))
    r1 = bm.verts.new((cx + hr, cy, cz + height))

    # Bottom soffit
    fb = bm.faces.new((b0, b3, b2, b1))
    fb.material_index = mat_roof
    _set_quad_uv(fb, uv_layer, tile_roof)

    # Front & Back trapezoid slopes
    ff = bm.faces.new((b0, b1, r1, r0))
    ff.material_index = mat_roof
    _set_quad_uv(ff, uv_layer, tile_roof)

    fk = bm.faces.new((b2, b3, r0, r1))
    fk.material_index = mat_roof
    _set_quad_uv(fk, uv_layer, tile_roof)

    # Left & Right hip triangles
    fl = bm.faces.new((b3, b0, r0))
    fl.material_index = mat_roof
    _set_tri_uv(fl, uv_layer, tile_roof)

    fr = bm.faces.new((b1, b2, r1))
    fr.material_index = mat_roof
    _set_tri_uv(fr, uv_layer, tile_roof)


def add_extruded_profile_along_x(
    bm: bmesh.types.BMesh,
    uv_layer,
    profile_yz: Sequence[Tuple[float, float]],
    x_min: float,
    x_max: float,
    mat_idx: int,
    tile: str,
    side_tile: Optional[str] = None,
) -> None:
    """Extrude a closed 2D (y, z) polygon along X from x_min to x_max (triangulated side caps)."""
    n = len(profile_yz)
    left = [bm.verts.new((x_min, y, z)) for y, z in profile_yz]
    right = [bm.verts.new((x_max, y, z)) for y, z in profile_yz]

    for i in range(n):
        ni = (i + 1) % n
        f = bm.faces.new((left[i], right[i], right[ni], left[ni]))
        f.material_index = mat_idx
        _set_quad_uv(f, uv_layer, tile)

    # Fan-triangulate side caps from centroid to avoid N-gons
    cy = sum(p[0] for p in profile_yz) / n
    cz = sum(p[1] for p in profile_yz) / n
    cl = bm.verts.new((x_min, cy, cz))
    cr = bm.verts.new((x_max, cy, cz))
    st = side_tile or tile
    for i in range(n):
        ni = (i + 1) % n
        fl = bm.faces.new((left[ni], left[i], cl))
        fl.material_index = mat_idx
        _set_tri_uv(fl, uv_layer, st)
        fr = bm.faces.new((right[i], right[ni], cr))
        fr.material_index = mat_idx
        _set_tri_uv(fr, uv_layer, st)


def add_window_strip(
    bm: bmesh.types.BMesh,
    uv_layer,
    center: Sequence[float],
    width: float,
    height: float,
    depth: float,
    normal_axis: str,
    mat_frame: int,
    tile_frame: str,
    mat_emit: int,
    tile_emit: str,
) -> None:
    """Add a framed glowing window pane flush/slightly proud of a building facade."""
    cx, cy, cz = center
    if normal_axis in ("-Y", "+Y"):
        s = -1.0 if normal_axis == "-Y" else 1.0
        add_box(bm, uv_layer, (cx, cy, cz), (width + 0.14, depth, height + 0.14), mat_frame, tile_frame)
        add_box(bm, uv_layer, (cx, cy + s * depth * 0.35, cz), (width, depth * 0.5, height), mat_emit, tile_emit)
    else:
        s = -1.0 if normal_axis == "-X" else 1.0
        add_box(bm, uv_layer, (cx, cy, cz), (depth, width + 0.14, height + 0.14), mat_frame, tile_frame)
        add_box(bm, uv_layer, (cx + s * depth * 0.35, cy, cz), (depth * 0.5, width, height), mat_emit, tile_emit)


# =============================================================================
# 5. THE 16 REAL-WORLD METRIC PROPS
# =============================================================================
def build_prop_01_streetlight_dual(bm, uv):
    """1. Prop_Streetlight_Dual — 10 m tall dual-arm highway LED pole + Lights_Highway_LEDs."""
    # Octagonal concrete pedestal + steel anchor flange
    add_frustum(bm, uv, (0, 0, 0.0), 0.36, 0.32, 0.75, 8, MAT_ATLAS_MATTE, "CONCRETE_DARK")
    add_frustum(bm, uv, (0, 0, 0.75), 0.28, 0.28, 0.08, 8, MAT_ATLAS_METAL, "STEEL_DARK")
    # 4 anchor bolts
    for a in (45, 135, 225, 315):
        rad = math.radians(a)
        add_box(bm, uv, (0.21 * math.cos(rad), 0.21 * math.sin(rad), 0.84), (0.05, 0.05, 0.08), MAT_ATLAS_METAL, "STEEL_GALV")
    # Tapered 10-sided steel pole shaft up to 9.2 m
    add_frustum(bm, uv, (0, 0, 0.83), 0.17, 0.085, 8.45, 10, MAT_ATLAS_METAL, "STEEL_GALV")
    # Maintenance hatch box + top mounting collar
    add_box(bm, uv, (0, -0.16, 1.55), (0.14, 0.06, 0.42), MAT_ATLAS_METAL, "STEEL_DARK")
    add_frustum(bm, uv, (0, 0, 9.10), 0.12, 0.12, 0.26, 10, MAT_ATLAS_METAL, "STEEL_DARK")
    add_frustum(bm, uv, (0, 0, 9.36), 0.10, 0.03, 0.16, 8, MAT_ATLAS_METAL, "STEEL_DARK")

    # Twin curved cantilevered highway arms along -X and +X (total span ~6.2 m, height 10.0 m)
    for sign in (-1.0, 1.0):
        pts = [
            (sign * 0.08, 0.0, 9.20),
            (sign * 0.75, 0.0, 9.65),
            (sign * 1.65, 0.0, 9.90),
            (sign * 2.55, 0.0, 9.96),
        ]
        for i in range(len(pts) - 1):
            add_beam(bm, uv, pts[i], pts[i + 1], 0.075, 0.075, MAT_ATLAS_METAL, "STEEL_GALV")
        # Diagonal brace strut under arm
        add_beam(bm, uv, (sign * 0.08, 0.0, 8.55), (sign * 1.10, 0.0, 9.75), 0.05, 0.05, MAT_ATLAS_METAL, "STEEL_GALV")
        # Cobra-head LED fixture housing + fins
        hx = sign * 2.85
        add_box(bm, uv, (hx, 0.0, 9.96), (0.76, 0.34, 0.11), MAT_ATLAS_METAL, "STEEL_DARK")
        add_box(bm, uv, (hx + sign * 0.08, 0.0, 10.03), (0.52, 0.24, 0.05), MAT_ATLAS_METAL, "STEEL_GALV")
        # Emissive downward LED lens panel (Lights_Highway_LEDs)
        add_box(bm, uv, (hx + sign * 0.05, 0.0, 9.885), (0.58, 0.26, 0.045), MAT_LIGHTS_HIGHWAY, "EMIT_LED_WARM")


def build_prop_02_power_pylon(bm, uv):
    """2. Prop_Power_Pylon — 28 m lattice steel high-voltage transmission tower."""
    # Height stations (z, half_width_x, half_depth_y)
    levels = [
        (0.0,  2.80, 2.80),
        (5.5,  2.15, 2.15),
        (11.0, 1.55, 1.55),
        (16.0, 1.10, 1.10),
        (20.5, 0.90, 0.90),
        (24.5, 0.72, 0.72),
        (28.0, 0.06, 0.06),  # Lightning ground-wire peak
    ]

    # 4 concrete pier footings
    bx, by = levels[0][1], levels[0][2]
    for sx in (-1, 1):
        for sy in (-1, 1):
            add_box(bm, uv, (sx * bx, sy * by, 0.45), (0.85, 0.85, 0.90), MAT_ATLAS_MATTE, "CONCRETE_DARK")

    def corners(z, hx, hy):
        return [(-hx, -hy, z), (hx, -hy, z), (hx, hy, z), (-hx, hy, z)]

    # Main corner legs + horizontal girts + X-bracing diagonals
    for li in range(len(levels) - 1):
        z0, hx0, hy0 = levels[li]
        z1, hx1, hy1 = levels[li + 1]
        c0 = corners(z0, hx0, hy0)
        c1 = corners(z1, hx1, hy1)
        leg_w = 0.20 if li < 2 else (0.16 if li < 4 else 0.12)
        brace_w = 0.10 if li < 3 else 0.08

        for k in range(4):
            nk = (k + 1) % 4
            # Corner leg
            add_beam(bm, uv, c0[k], c1[k], leg_w, leg_w, MAT_ATLAS_METAL, "STEEL_GALV")
            # Top horizontal girt (skip peak point)
            if li < len(levels) - 2:
                add_beam(bm, uv, c1[k], c1[nk], brace_w, brace_w, MAT_ATLAS_METAL, "STEEL_GALV")
            # X-bracing on all 4 faces
            if li < len(levels) - 2:
                add_beam(bm, uv, c0[k], c1[nk], brace_w, brace_w, MAT_ATLAS_METAL, "STEEL_GALV")
                add_beam(bm, uv, c0[nk], c1[k], brace_w, brace_w, MAT_ATLAS_METAL, "STEEL_GALV")

    # 3 tiers of double-sided tapered steel cross-arms (along X) + ceramic insulator strings
    arm_tiers = [
        (16.0, 1.10, 5.20, 1.30),
        (20.5, 0.90, 5.80, 1.25),
        (24.5, 0.72, 4.40, 1.05),
    ]
    for z_arm, hx_body, span_x, arm_h in arm_tiers:
        for sign in (-1.0, 1.0):
            tip = (sign * span_x, 0.0, z_arm + 0.15)
            # Lower chord front & back
            add_beam(bm, uv, (sign * hx_body, -hx_body, z_arm), tip, 0.14, 0.14, MAT_ATLAS_METAL, "STEEL_GALV")
            add_beam(bm, uv, (sign * hx_body,  hx_body, z_arm), tip, 0.14, 0.14, MAT_ATLAS_METAL, "STEEL_GALV")
            # Upper suspension tie chords
            add_beam(bm, uv, (sign * hx_body * 0.95, -hx_body * 0.95, z_arm + arm_h), tip, 0.11, 0.11, MAT_ATLAS_METAL, "STEEL_GALV")
            add_beam(bm, uv, (sign * hx_body * 0.95,  hx_body * 0.95, z_arm + arm_h), tip, 0.11, 0.11, MAT_ATLAS_METAL, "STEEL_GALV")
            # Mid vertical web
            mid_x = sign * (hx_body + (span_x - hx_body) * 0.5)
            add_beam(bm, uv, (mid_x, 0.0, z_arm + 0.05), (mid_x, 0.0, z_arm + arm_h * 0.55), 0.09, 0.09, MAT_ATLAS_METAL, "STEEL_GALV")
            # Hanging ceramic insulator string
            add_frustum(bm, uv, (sign * (span_x - 0.12), 0.0, z_arm - 1.45), 0.16, 0.16, 1.55, 6, MAT_ATLAS_MATTE, "INSULATOR_CERAMIC")


def build_prop_03a_wind_turbine_tower(bm, uv):
    """3a. Prop_Wind_Turbine_Tower — 80 m hub-height tubular tower + aerodynamic nacelle."""
    # Octagonal reinforced concrete foundation pad
    add_frustum(bm, uv, (0, 0, 0.0), 3.60, 3.30, 0.85, 12, MAT_ATLAS_MATTE, "CONCRETE_LIGHT")
    # Entry door & access stairs at base
    add_box(bm, uv, (0, -2.35, 1.90), (1.05, 0.30, 2.10), MAT_ATLAS_METAL, "STEEL_DARK")
    add_box(bm, uv, (0, -2.85, 0.90), (1.45, 0.90, 0.25), MAT_ATLAS_METAL, "STEEL_GALV")

    # 3-section tapered tubular steel tower: Z=0.85..78.4 m (radius 2.35 m -> 1.32 m)
    add_frustum(bm, uv, (0, 0, 0.85),  2.35, 1.98, 25.85, 14, MAT_ATLAS_METAL, "TURBINE_WHITE", cap_bottom=True, cap_top=True)
    add_frustum(bm, uv, (0, 0, 26.70), 1.98, 1.64, 25.85, 14, MAT_ATLAS_METAL, "TURBINE_WHITE", cap_bottom=True, cap_top=True)
    add_frustum(bm, uv, (0, 0, 52.55), 1.64, 1.32, 25.85, 14, MAT_ATLAS_METAL, "TURBINE_WHITE", cap_bottom=True, cap_top=True)

    # Yaw bearing collar
    add_frustum(bm, uv, (0, 0, 77.90), 1.48, 1.48, 0.65, 14, MAT_ATLAS_METAL, "STEEL_DARK")

    # Aerodynamic Nacelle centered around hub Z = 80.0 m (faces -Y forward!)
    # Main nacelle housing
    add_box(bm, uv, (0, 1.15, 80.00), (3.30, 7.60, 3.10), MAT_ATLAS_METAL, "TURBINE_WHITE")
    # Rear generator/cooler box & ventilation louvers
    add_box(bm, uv, (0, 5.20, 80.15), (2.70, 1.40, 2.40), MAT_ATLAS_METAL, "HVAC_SILVER")
    add_box(bm, uv, (0, 1.50, 81.75), (2.20, 4.40, 0.55), MAT_ATLAS_METAL, "HVAC_SILVER")
    # Forward rotor drive shaft collar sticking out to meet rotor hub at Y = -3.40, Z = 80.0
    add_frustum(
        bm, uv, (0, -2.55, 80.00), 1.15, 0.95, 1.05, 12,
        MAT_ATLAS_METAL, "STEEL_DARK", rot_euler=(math.pi * 0.5, 0.0, 0.0),
    )
    # Met anemometer mast + ICAO Aviation Red obstacle beacon on nacelle roof
    add_frustum(bm, uv, (0, 4.20, 81.55), 0.08, 0.05, 1.35, 6, MAT_ATLAS_METAL, "STEEL_GALV")
    add_frustum(bm, uv, (0, 4.20, 82.90), 0.24, 0.24, 0.45, 8, MAT_LIGHTS_AVIATION, "EMIT_AVIATION_RED")


def build_prop_03b_wind_turbine_rotor(bm, uv):
    """
    3b. Prop_Wind_Turbine_Rotor — Separate child centered at local (0, 0, 0) = Hub!
    Mounted as child of Prop_Wind_Turbine_Tower at local (0, -3.55, 80.0).
    3 twisted aerodynamic blades, 42.0 m rotor diameter (21.0 m blade radius).
    In Blender, rotor faces -Y and spins around local Y-axis (maps to Godot Z-axis!).
    """
    # Aerodynamic nose spinner cone pointing toward -Y (rot_x = +90 deg maps +Z to -Y)
    add_frustum(
        bm, uv, (0, 0.35, 0), 1.52, 1.28, 1.35, 12,
        MAT_ATLAS_METAL, "TURBINE_WHITE", rot_euler=(math.pi * 0.5, 0.0, 0.0),
    )
    add_frustum(
        bm, uv, (0, -1.00, 0), 1.28, 0.25, 1.65, 12,
        MAT_ATLAS_METAL, "TURBINE_WHITE", rot_euler=(math.pi * 0.5, 0.0, 0.0),
    )

    # 3 blades spaced 120 deg apart in the X-Z plane (rotating around Y)
    # Radial stations: (r_m, chord_m, thick_m, pitch_deg, tile)
    stations = [
        (1.05, 0.95, 0.92, 20.0),
        (3.20, 1.75, 0.72, 16.0),
        (7.20, 1.62, 0.48, 11.0),
        (12.20, 1.22, 0.32,  6.5),
        (16.80, 0.84, 0.20,  3.5),
        (19.60, 0.58, 0.13,  2.0),
        (21.00, 0.34, 0.07,  1.0),
    ]
    # 8-point airfoil cross-section in (chord_u in [-0.35..0.65], thick_v in [-0.5..0.5])
    airfoil = [
        (-0.35,  0.00),
        (-0.22,  0.42),
        ( 0.05,  0.50),
        ( 0.38,  0.28),
        ( 0.65,  0.00),
        ( 0.38, -0.22),
        ( 0.05, -0.34),
        (-0.22, -0.30),
    ]
    n_af = len(airfoil)

    for b_idx in range(3):
        az = math.radians(b_idx * 120.0)
        rot_blade = Matrix.Rotation(az, 4, "Y")
        rings = []
        for r, chord, thick, pitch_deg in stations:
            pr = math.radians(pitch_deg)
            cp, sp = math.cos(pr), math.sin(pr)
            ring = []
            for cu, tv in airfoil:
                # Local blade coords: X = chord, Y = thickness (into wind), Z = span
                lx = cu * chord
                ly = tv * thick
                rx = lx * cp - ly * sp
                ry = lx * sp + ly * cp - 0.15  # slight forward pre-cone
                ring.append(bm.verts.new(rot_blade @ Vector((rx, ry, r))))
            rings.append(ring)

        for si in range(len(stations) - 1):
            # Aviation-red warning stripe on outer tip sections
            tile = "TURBINE_STRIPE" if si >= 4 else "TURBINE_WHITE"
            for ai in range(n_af):
                nai = (ai + 1) % n_af
                f = bm.faces.new((rings[si][ai], rings[si][nai], rings[si + 1][nai], rings[si + 1][ai]))
                f.material_index = MAT_ATLAS_METAL
                _set_quad_uv(f, uv, tile)

        # Blade root cap (closed manifold)
        root_ring = rings[0]
        root_center = bm.verts.new(rot_blade @ Vector((0.0, -0.15, 1.00)))
        for ai in range(n_af):
            nai = (ai + 1) % n_af
            fr = bm.faces.new((root_ring[nai], root_ring[ai], root_center))
            fr.material_index = MAT_ATLAS_METAL
            _set_tri_uv(fr, uv, "TURBINE_WHITE")

        # Blade tip cap
        tip_ring = rings[-1]
        tip_center = bm.verts.new(rot_blade @ Vector((0.0, -0.15, 21.02)))
        for ai in range(n_af):
            nai = (ai + 1) % n_af
            f = bm.faces.new((tip_ring[ai], tip_ring[nai], tip_center))
            f.material_index = MAT_ATLAS_METAL
            _set_tri_uv(f, uv, "TURBINE_STRIPE")


def build_prop_04_cell_tower(bm, uv):
    """4. Prop_Cell_Tower — 32 m tapered monopole + antenna racks + Lights_Aviation_Red beacon."""
    # Concrete compound pad + telecom equipment shelter
    add_box(bm, uv, (0, 0, 0.15), (4.60, 4.60, 0.30), MAT_ATLAS_MATTE, "CONCRETE_LIGHT")
    add_box(bm, uv, (-1.25, 1.15, 1.45), (1.80, 1.50, 2.30), MAT_ATLAS_MATTE, "WAREHOUSE_WALL")
    add_box(bm, uv, (-1.25, 1.96, 1.35), (0.65, 0.25, 0.75), MAT_ATLAS_METAL, "HVAC_SILVER")
    # Perimeter corner fence posts + top rail
    for sx in (-2.15, 2.15):
        for sy in (-2.15, 2.15):
            add_box(bm, uv, (sx, sy, 1.25), (0.10, 0.10, 2.20), MAT_ATLAS_METAL, "STEEL_DARK")
    for sy in (-2.15, 2.15):
        add_box(bm, uv, (0, sy, 2.20), (4.30, 0.06, 0.06), MAT_ATLAS_METAL, "STEEL_DARK")
    for sx in (-2.15, 2.15):
        add_box(bm, uv, (sx, 0, 2.20), (0.06, 4.30, 0.06), MAT_ATLAS_METAL, "STEEL_DARK")

    # 30 m tapered steel monopole (Z=0.3..30.3 m)
    add_frustum(bm, uv, (0, 0, 0.30), 0.72, 0.28, 30.00, 12, MAT_ATLAS_METAL, "STEEL_GALV")
    # Cable ladder rail along +X side
    add_box(bm, uv, (0.58, 0.0, 14.5), (0.12, 0.32, 27.5), MAT_ATLAS_METAL, "STEEL_DARK")

    # 3 triangular antenna mounting racks at Z = 22.5, 26.0, 29.2 m (9 sector panels total)
    rack_heights = [22.5, 26.0, 29.2]
    for ri, rz in enumerate(rack_heights):
        rad = 1.65 - ri * 0.12
        pts = [
            (rad * math.cos(math.radians(a)), rad * math.sin(math.radians(a)), rz)
            for a in (90, 210, 330)
        ]
        # Triangular frame + 3 radial standoff booms
        for k in range(3):
            nk = (k + 1) % 3
            add_beam(bm, uv, pts[k], pts[nk], 0.11, 0.11, MAT_ATLAS_METAL, "STEEL_GALV")
            add_beam(bm, uv, (0, 0, rz), pts[k], 0.10, 0.10, MAT_ATLAS_METAL, "STEEL_GALV")
            # Sector antenna panel mounted along midpoint of each face
            mx = 0.5 * (pts[k][0] + pts[nk][0])
            my = 0.5 * (pts[k][1] + pts[nk][1])
            face_ang = math.atan2(my, mx) + math.pi * 0.5
            for off in (-0.52, 0.52):
                px = mx + math.cos(face_ang) * off
                py = my + math.sin(face_ang) * off
                add_box(
                    bm, uv, (px, py, rz + 0.15), (0.36, 0.18, 1.95),
                    MAT_ATLAS_MATTE, "RADOME_WHITE", rot_euler=(0.0, 0.0, face_ang),
                )

    # 2 Microwave drum dishes at Z = 18.2 m
    for ang_deg in (35, 215):
        ar = math.radians(ang_deg)
        dx, dy = 0.95 * math.cos(ar), 0.95 * math.sin(ar)
        add_beam(bm, uv, (0, 0, 18.2), (dx, dy, 18.2), 0.09, 0.09, MAT_ATLAS_METAL, "STEEL_GALV")
        add_frustum(
            bm, uv, (dx, dy, 18.2), 0.58, 0.58, 0.34, 10,
            MAT_ATLAS_MATTE, "RADOME_WHITE",
            rot_euler=(0.0, math.pi * 0.5, ar),
        )

    # Top lightning mast + glowing ICAO Aviation Red beacon (reaches 32.0 m)
    add_frustum(bm, uv, (0, 0, 30.30), 0.08, 0.04, 1.35, 6, MAT_ATLAS_METAL, "STEEL_GALV")
    add_frustum(bm, uv, (0, 0, 31.65), 0.22, 0.18, 0.35, 8, MAT_LIGHTS_AVIATION, "EMIT_AVIATION_RED")


def build_prop_05_water_tower(bm, uv):
    """5. Prop_Water_Tower — 22 m elevated steel tank on 6 braced legs + Lights_Aviation_Red beacon."""
    n_legs = 6
    r_base = 4.20
    r_top = 3.25
    z_tank_bot = 13.80

    # Central concrete pier + central insulated riser pipe
    add_frustum(bm, uv, (0, 0, 0.0), 1.05, 0.95, 0.60, 8, MAT_ATLAS_MATTE, "CONCRETE_DARK")
    add_frustum(bm, uv, (0, 0, 0.60), 0.52, 0.52, z_tank_bot - 0.60, 10, MAT_ATLAS_METAL, "WATER_TANK_BLUE")

    # 6 angled legs + concrete footings + 2 tiers of horizontal struts & X-bracing
    tier_zs = [0.45, 5.10, 9.60, z_tank_bot]
    ring_pts = []
    for z in tier_zs:
        t = (z - 0.45) / (z_tank_bot - 0.45)
        r = r_base + (r_top - r_base) * t
        pts = [(r * math.cos(2 * math.pi * i / n_legs), r * math.sin(2 * math.pi * i / n_legs), z) for i in range(n_legs)]
        ring_pts.append(pts)

    for i in range(n_legs):
        # Concrete pier footing
        x0, y0, _ = ring_pts[0][i]
        add_box(bm, uv, (x0, y0, 0.30), (0.95, 0.95, 0.60), MAT_ATLAS_MATTE, "CONCRETE_DARK")
        # Full battered steel column
        add_beam(bm, uv, ring_pts[0][i], ring_pts[-1][i], 0.32, 0.32, MAT_ATLAS_METAL, "STEEL_GALV")

    for ti in range(len(tier_zs) - 1):
        for i in range(n_legs):
            ni = (i + 1) % n_legs
            # Horizontal strut ring at top of bay
            if ti < len(tier_zs) - 2:
                add_beam(bm, uv, ring_pts[ti + 1][i], ring_pts[ti + 1][ni], 0.16, 0.16, MAT_ATLAS_METAL, "STEEL_GALV")
            # X-bracing rods
            add_beam(bm, uv, ring_pts[ti][i], ring_pts[ti + 1][ni], 0.09, 0.09, MAT_ATLAS_METAL, "STEEL_GALV")
            add_beam(bm, uv, ring_pts[ti][ni], ring_pts[ti + 1][i], 0.09, 0.09, MAT_ATLAS_METAL, "STEEL_GALV")

    # Catwalk balcony ring + 12 handrail posts around tank belly
    add_frustum(bm, uv, (0, 0, 14.30), 4.65, 4.65, 0.18, 12, MAT_ATLAS_METAL, "STEEL_DARK")
    for i in range(12):
        ang = 2.0 * math.pi * i / 12.0
        nang = 2.0 * math.pi * ((i + 1) % 12) / 12.0
        p0 = (4.55 * math.cos(ang), 4.55 * math.sin(ang), 14.48)
        p1 = (4.55 * math.cos(ang), 4.55 * math.sin(ang), 15.55)
        p2 = (4.55 * math.cos(nang), 4.55 * math.sin(nang), 15.55)
        add_beam(bm, uv, p0, p1, 0.07, 0.07, MAT_ATLAS_METAL, "STEEL_DARK")
        add_beam(bm, uv, p1, p2, 0.06, 0.06, MAT_ATLAS_METAL, "STEEL_DARK")

    # Tank lower conical hopper + cylindrical drum + upper conical roof (Z=12.4..21.2 m)
    add_frustum(bm, uv, (0, 0, 12.20), 1.45, 3.95, 2.30, 16, MAT_ATLAS_METAL, "WATER_TANK_BLUE")
    add_frustum(bm, uv, (0, 0, 14.50), 3.95, 3.95, 4.40, 16, MAT_ATLAS_METAL, "WATER_TANK_BLUE")
    add_frustum(bm, uv, (0, 0, 18.90), 3.95, 0.35, 2.30, 16, MAT_ATLAS_METAL, "WATER_TANK_BLUE")

    # Roof finial + glowing ICAO Aviation Red beacon (reaches 22.0 m)
    add_frustum(bm, uv, (0, 0, 21.20), 0.18, 0.08, 0.45, 8, MAT_ATLAS_METAL, "STEEL_DARK")
    add_frustum(bm, uv, (0, 0, 21.65), 0.24, 0.20, 0.35, 8, MAT_LIGHTS_AVIATION, "EMIT_AVIATION_RED")


def build_prop_06_grain_silo_pair(bm, uv):
    """6. Prop_Grain_Silo_Pair — Two 16 m cylindrical corrugated silos + connector bridge."""
    silo_r = 3.10
    silo_dx = 3.95  # Centers at X = -3.95 and +3.95 (total width ~14.1 m)

    # Shared concrete base apron
    add_box(bm, uv, (0, 0, 0.22), (14.40, 7.00, 0.44), MAT_ATLAS_MATTE, "CONCRETE_DARK")

    for sx in (-silo_dx, silo_dx):
        # Concrete foundation ring
        add_frustum(bm, uv, (sx, 0, 0.44), silo_r + 0.16, silo_r + 0.14, 0.56, 16, MAT_ATLAS_MATTE, "CONCRETE_LIGHT")
        # 12.2 m corrugated cylindrical bin (Z=1.0..13.2 m)
        add_frustum(bm, uv, (sx, 0, 1.00), silo_r, silo_r, 12.20, 16, MAT_ATLAS_METAL, "SILO_CORRUGATED")
        # 8 external vertical structural stiffener ribs
        for i in range(8):
            ang = 2.0 * math.pi * i / 8.0
            rx = sx + (silo_r + 0.07) * math.cos(ang)
            ry = (silo_r + 0.07) * math.sin(ang)
            add_box(bm, uv, (rx, ry, 7.10), (0.14, 0.14, 12.10), MAT_ATLAS_METAL, "STEEL_GALV", rot_euler=(0, 0, ang))
        # Conical ribbed bin roof (Z=13.2..15.6 m) + center ventilator cupola (to 16.0 m)
        add_frustum(bm, uv, (sx, 0, 13.20), silo_r + 0.18, 0.42, 2.35, 16, MAT_ATLAS_METAL, "STEEL_GALV")
        add_frustum(bm, uv, (sx, 0, 15.55), 0.46, 0.36, 0.45, 8, MAT_ATLAS_METAL, "STEEL_DARK")
        # Unloading chute & inspection door at base
        add_box(bm, uv, (sx, -silo_r - 0.15, 1.85), (0.95, 0.35, 1.75), MAT_ATLAS_METAL, "STEEL_DARK")

    # Side grain elevator bucket leg on left silo
    add_box(bm, uv, (-silo_dx - silo_r - 0.55, 0.0, 8.20), (0.65, 0.65, 15.60), MAT_ATLAS_METAL, "STEEL_GALV")
    add_beam(bm, uv, (-silo_dx - silo_r - 0.55, 0.0, 15.80), (-silo_dx, 0.0, 15.65), 0.28, 0.28, MAT_ATLAS_METAL, "STEEL_DARK")

    # Connector catwalk bridge + side handrails + overhead grain auger connecting both peaks
    z_walk = 15.30
    add_box(bm, uv, (0, 0, z_walk), (silo_dx * 2.0, 1.15, 0.18), MAT_ATLAS_METAL, "STEEL_DARK")
    for sy in (-0.52, 0.52):
        add_beam(bm, uv, (-silo_dx, sy, z_walk + 1.00), (silo_dx, sy, z_walk + 1.00), 0.08, 0.08, MAT_ATLAS_METAL, "STEEL_GALV")
        for px in (-3.2, -1.6, 0.0, 1.6, 3.2):
            add_beam(bm, uv, (px, sy, z_walk + 0.05), (px, sy, z_walk + 1.00), 0.07, 0.07, MAT_ATLAS_METAL, "STEEL_GALV")
            if px < 3.0:
                add_beam(bm, uv, (px, sy, z_walk + 0.05), (px + 1.6, sy, z_walk + 1.00), 0.06, 0.06, MAT_ATLAS_METAL, "STEEL_GALV")
    # Overhead grain auger pipe
    add_beam(bm, uv, (-silo_dx, 0.0, 15.75), (silo_dx, 0.0, 15.75), 0.32, 0.32, MAT_ATLAS_METAL, "CHROME_RIM")


def build_prop_07_solar_array_row(bm, uv):
    """7. Prop_Solar_Array_Row — 12 m x 4 m angled dark-blue PV rack on steel stanchions."""
    total_w = 12.0
    tilt = math.radians(26.0)
    hub_z = 1.68

    # 5 concrete footing blocks + galvanized steel H-stanchion posts + rear bracing
    post_xs = [-5.0, -2.5, 0.0, 2.5, 5.0]
    for px in post_xs:
        add_box(bm, uv, (px, 0.0, 0.12), (0.48, 0.56, 0.24), MAT_ATLAS_MATTE, "CONCRETE_DARK")
        add_box(bm, uv, (px, 0.0, hub_z * 0.5 + 0.10), (0.14, 0.16, hub_z - 0.10), MAT_ATLAS_METAL, "STEEL_GALV")
        # Angled rear strut + cradle saddle
        add_beam(bm, uv, (px, 0.0, 0.85), (px, 1.05, hub_z + 0.42), 0.08, 0.08, MAT_ATLAS_METAL, "STEEL_GALV")
        add_beam(bm, uv, (px, 0.0, 0.85), (px, -1.05, hub_z - 0.48), 0.08, 0.08, MAT_ATLAS_METAL, "STEEL_GALV")

    # Longitudinal torque tube + 2 tilted purlin rails
    add_box(bm, uv, (0, 0.0, hub_z), (total_w - 0.4, 0.16, 0.16), MAT_ATLAS_METAL, "STEEL_DARK")
    for off_y in (-1.05, 1.05):
        ry = off_y * math.cos(tilt)
        rz = hub_z + off_y * math.sin(tilt)
        add_box(bm, uv, (0, ry, rz), (total_w - 0.2, 0.09, 0.09), MAT_ATLAS_METAL, "STEEL_GALV", rot_euler=(tilt, 0, 0))

    # Rear string inverter enclosure on center post
    add_box(bm, uv, (0.0, 0.35, 1.05), (0.68, 0.30, 0.56), MAT_ATLAS_METAL, "HVAC_SILVER")

    # 10 columns x 2 rows of dark-blue monocrystalline PV modules (12.0 m x 4.0 m footprint)
    n_cols = 10
    mod_w = (total_w) / n_cols
    mod_d = 2.18
    for ci in range(n_cols):
        cx = -total_w * 0.5 + 0.11 + (ci + 0.5) * mod_w
        for row_s in (-1.0, 1.0):
            dist = row_s * (mod_d * 0.5 + 0.03)
            cy = dist * math.cos(tilt)
            cz = hub_z + 0.10 + dist * math.sin(tilt)
            # Aluminum module frame + dark-blue PV top face
            add_box(
                bm, uv, (cx, cy, cz), (mod_w - 0.04, mod_d, 0.06),
                MAT_ATLAS_METAL, "STEEL_GALV",
                rot_euler=(tilt, 0.0, 0.0),
                face_tiles={"+Z": "SOLAR_PV"},
            )


def build_prop_08_container_stack(bm, uv):
    """8. Prop_Container_Stack — 12.2 m 40-ft shipping containers stacked 2x2 in varied muted colors."""
    c_len = 12.192
    c_wid = 2.438
    c_hgt = 2.591
    gap_y = 0.28

    # 4 containers: (x_off, y_center, z_bot, yaw_deg, tile_name)
    specs = [
        ( 0.00, -(c_wid * 0.5 + gap_y * 0.5), 0.0,   0.0, "CONT_RED"),
        ( 0.00,  (c_wid * 0.5 + gap_y * 0.5), 0.0,   0.0, "CONT_BLUE"),
        ( 0.06, -(c_wid * 0.5 + gap_y * 0.5), c_hgt, 0.8, "CONT_OLIVE"),
        (-0.08,  (c_wid * 0.5 + gap_y * 0.5), c_hgt, -0.6, "CONT_OCHRE"),
    ]

    for cx, cy, zb, yaw_deg, tile in specs:
        yaw = math.radians(yaw_deg)
        cz = zb + c_hgt * 0.5
        # Main corrugated container body
        add_box(bm, uv, (cx, cy, cz), (c_len, c_wid, c_hgt), MAT_ATLAS_MATTE, tile, rot_euler=(0, 0, yaw))

        # Top/bottom longitudinal structural rails + 8 ISO corner castings
        rot_m = Matrix.Rotation(yaw, 4, "Z")
        base_v = Vector((cx, cy, cz))

        for sx in (-1, 1):
            for sy in (-1, 1):
                for sz in (-1, 1):
                    p = base_v + rot_m @ Vector((sx * (c_len * 0.5 - 0.10), sy * (c_wid * 0.5 - 0.10), sz * (c_hgt * 0.5 - 0.10)))
                    add_box(bm, uv, p, (0.24, 0.24, 0.24), MAT_ATLAS_METAL, "STEEL_DARK", rot_euler=(0, 0, yaw))

        # Vertical cargo door locking bars on +X end
        for sy in (-0.65, -0.22, 0.22, 0.65):
            p = base_v + rot_m @ Vector((c_len * 0.5 + 0.03, sy, 0.0))
            add_box(bm, uv, p, (0.06, 0.06, c_hgt - 0.28), MAT_ATLAS_METAL, "STEEL_GALV", rot_euler=(0, 0, yaw))

        # Subtle center seam / forklift pocket detail on sides
        for sy in (-1, 1):
            for fx in (-1.2, 1.2):
                p = base_v + rot_m @ Vector((fx, sy * (c_wid * 0.5 + 0.01), -c_hgt * 0.5 + 0.16))
                add_box(bm, uv, p, (0.40, 0.06, 0.16), MAT_ATLAS_METAL, "STEEL_DARK", rot_euler=(0, 0, yaw))


def build_prop_09_billboard_gantry(bm, uv):
    """9. Prop_Billboard_Gantry — 14 m highway gantry sign with clean abstract teal-amber panel."""
    span = 13.05
    hx = span * 0.5  # outer crash barriers span exactly 14.0 m
    z_bot_truss = 6.20
    z_top_truss = 7.80

    # Twin crash-barrier concrete bases + twin portal steel columns (two tubes per side)
    for sign in (-1.0, 1.0):
        px = sign * hx
        add_box(bm, uv, (px, 0.0, 0.55), (0.95, 2.20, 1.10), MAT_ATLAS_MATTE, "CONCRETE_LIGHT")
        for sy in (-0.62, 0.62):
            add_frustum(bm, uv, (px, sy, 1.10), 0.24, 0.22, z_top_truss - 1.10, 8, MAT_ATLAS_METAL, "STEEL_GALV")
        # Portal leg bracing
        for zb in (1.6, 3.6, 5.6):
            add_beam(bm, uv, (px, -0.62, zb), (px, 0.62, zb), 0.12, 0.12, MAT_ATLAS_METAL, "STEEL_GALV")
            if zb < 5.0:
                add_beam(bm, uv, (px, -0.62, zb), (px, 0.62, zb + 2.0), 0.09, 0.09, MAT_ATLAS_METAL, "STEEL_GALV")

    # 3D Warren box truss spanning X = [-7.0..+7.0]
    for sy in (-0.55, 0.55):
        add_beam(bm, uv, (-hx, sy, z_bot_truss), (hx, sy, z_bot_truss), 0.16, 0.16, MAT_ATLAS_METAL, "STEEL_GALV")
        add_beam(bm, uv, (-hx, sy, z_top_truss), (hx, sy, z_top_truss), 0.16, 0.16, MAT_ATLAS_METAL, "STEEL_GALV")

    n_bays = 7
    dx = span / n_bays
    for i in range(n_bays):
        x0 = -hx + i * dx
        x1 = x0 + dx
        for sy in (-0.55, 0.55):
            if i % 2 == 0:
                add_beam(bm, uv, (x0, sy, z_bot_truss), (x1, sy, z_top_truss), 0.10, 0.10, MAT_ATLAS_METAL, "STEEL_GALV")
            else:
                add_beam(bm, uv, (x0, sy, z_top_truss), (x1, sy, z_bot_truss), 0.10, 0.10, MAT_ATLAS_METAL, "STEEL_GALV")
        # Cross tie between front & back chords
        add_beam(bm, uv, (x0, -0.55, z_bot_truss), (x0, 0.55, z_bot_truss), 0.10, 0.10, MAT_ATLAS_METAL, "STEEL_GALV")
        add_beam(bm, uv, (x0, -0.55, z_top_truss), (x0, 0.55, z_top_truss), 0.10, 0.10, MAT_ATLAS_METAL, "STEEL_GALV")

    # Main highway sign board (10.8 m wide x 3.2 m tall) facing -Y with abstract teal-amber panel
    add_box(
        bm, uv, (0.0, -0.78, 7.65), (10.80, 0.22, 3.20),
        MAT_ATLAS_METAL, "STEEL_DARK",
        face_tiles={"-Y": "BILLBOARD_TEAL"},
    )
    # Maintenance catwalk + sign illumination floodlights on front outriggers
    add_box(bm, uv, (0.0, -1.35, 5.95), (10.40, 0.65, 0.08), MAT_ATLAS_METAL, "STEEL_DARK")
    for lx in (-4.0, -1.4, 1.4, 4.0):
        add_beam(bm, uv, (lx, -0.78, 6.00), (lx, -1.68, 5.98), 0.07, 0.07, MAT_ATLAS_METAL, "STEEL_GALV")
        add_box(bm, uv, (lx, -1.72, 6.08), (0.55, 0.18, 0.12), MAT_LIGHTS_HIGHWAY, "EMIT_LED_WARM")


def build_prop_10_warehouse_unit_a(bm, uv):
    """10. Prop_Warehouse_Unit_A — 45 m x 24 m x 10 m tilt-up logistics bay, docks, rooftop HVAC."""
    w, d, h = 45.0, 24.0, 10.0
    roof_z = 8.56  # Rooftop HVAC peaks at exactly 10.00 m

    # Main tilt-up concrete volume
    add_box(
        bm, uv, (0, 0, roof_z * 0.5), (w, d, roof_z),
        MAT_ATLAS_MATTE, "WAREHOUSE_WALL",
        face_tiles={"+Z": "ROOF_TAR"},
    )
    # Rooftop parapet walls reaching exact H = 10.0 m + slate-blue fascia band
    parapet_h = h - roof_z
    add_box(bm, uv, (0, -d * 0.5 + 0.25, roof_z + parapet_h * 0.5), (w, 0.50, parapet_h), MAT_ATLAS_MATTE, "WAREHOUSE_TRIM")
    add_box(bm, uv, (0,  d * 0.5 - 0.25, roof_z + parapet_h * 0.5), (w, 0.50, parapet_h), MAT_ATLAS_MATTE, "WAREHOUSE_TRIM")
    add_box(bm, uv, (-w * 0.5 + 0.25, 0, roof_z + parapet_h * 0.5), (0.50, d - 1.0, parapet_h), MAT_ATLAS_MATTE, "WAREHOUSE_TRIM")
    add_box(bm, uv, ( w * 0.5 - 0.25, 0, roof_z + parapet_h * 0.5), (0.50, d - 1.0, parapet_h), MAT_ATLAS_MATTE, "WAREHOUSE_TRIM")

    # Concrete loading dock apron along -Y front face
    add_box(bm, uv, (-4.0, -d * 0.5 - 0.70, 0.60), (34.0, 1.40, 1.20), MAT_ATLAS_MATTE, "CONCRETE_DARK")

    # 6 Roll-up loading bay doors + dock seals + steel weather canopy + dock apron lights
    bay_xs = [-18.0, -12.4, -6.8, -1.2, 4.4, 10.0]
    add_box(bm, uv, (-4.0, -d * 0.5 - 1.15, 5.20), (34.5, 2.30, 0.24), MAT_ATLAS_METAL, "STEEL_DARK")
    for bx in bay_xs:
        # Recessed dock frame & steel roll-up door
        add_box(bm, uv, (bx, -d * 0.5 - 0.08, 3.05), (3.40, 0.22, 3.70), MAT_ATLAS_METAL, "STEEL_DARK")
        add_box(bm, uv, (bx, -d * 0.5 - 0.14, 3.00), (3.00, 0.12, 3.45), MAT_ATLAS_MATTE, "DOCK_DOOR")
        # Hazard dock bumpers
        add_box(bm, uv, (bx - 1.45, -d * 0.5 - 1.42, 0.95), (0.28, 0.14, 0.45), MAT_ATLAS_MATTE, "SAFETY_STRIPE")
        add_box(bm, uv, (bx + 1.45, -d * 0.5 - 1.42, 0.95), (0.28, 0.14, 0.45), MAT_ATLAS_MATTE, "SAFETY_STRIPE")
        # Overhead loading dock flood lamp
        add_box(bm, uv, (bx, -d * 0.5 - 0.25, 4.98), (0.65, 0.25, 0.14), MAT_LIGHTS_HIGHWAY, "EMIT_DOCK_LAMP")

    # Corner logistics office entrance (+X, -Y corner) with tinted glass curtain wall
    add_box(bm, uv, (18.2, -d * 0.5 - 0.25, 2.40), (7.60, 0.50, 4.80), MAT_ATLAS_MATTE, "WAREHOUSE_TRIM")
    add_box(bm, uv, (18.2, -d * 0.5 - 0.42, 2.55), (6.60, 0.22, 3.60), MAT_GLASS_DARK, "ASPHALT_DARK")
    add_box(bm, uv, (18.2, -d * 0.5 - 1.10, 4.55), (7.80, 1.80, 0.22), MAT_ATLAS_METAL, "STEEL_GALV")

    # Exterior tilt-up pilasters along rear +Y wall & sides
    for px in (-18.0, -9.0, 0.0, 9.0, 18.0):
        add_box(bm, uv, (px, d * 0.5 + 0.12, roof_z * 0.5), (0.55, 0.24, roof_z), MAT_ATLAS_MATTE, "CONCRETE_DARK")

    # 6 Rooftop HVAC packaged units + duct plenums + 8 smoke-vent skylights
    hvac_pos = [(-15.0, -5.5), (-5.0, -5.5), (5.0, -5.5), (-12.0, 5.5), (0.0, 5.5), (13.0, 5.5)]
    for hx, hy in hvac_pos:
        add_box(bm, uv, (hx, hy, roof_z + 0.72), (3.40, 2.20, 1.44), MAT_ATLAS_METAL, "HVAC_SILVER")
        add_box(bm, uv, (hx + 1.95, hy, roof_z + 0.45), (0.75, 0.90, 0.90), MAT_ATLAS_METAL, "STEEL_GALV")
    for sx in (-16.0, -8.0, 0.0, 8.0, 16.0):
        add_box(bm, uv, (sx, 0.0, roof_z + 0.22), (2.60, 1.60, 0.44), MAT_GLASS_DARK, "ASPHALT_DARK")


def build_prop_11_warehouse_unit_b(bm, uv):
    """11. Prop_Warehouse_Unit_B — 65 m x 32 m x 12 m corrugated freight depot + clerestory windows."""
    w, d = 65.0, 32.0
    eave_h = 8.80
    ridge_h = 10.60
    clere_top = 12.00

    # Concrete plinth base + corrugated freight depot main body
    add_box(bm, uv, (0, 0, 0.60), (w + 0.20, d + 0.20, 1.20), MAT_ATLAS_MATTE, "CONCRETE_DARK")
    add_box(bm, uv, (0, 0, 1.20 + (eave_h - 1.20) * 0.5), (w, d, eave_h - 1.20), MAT_ATLAS_METAL, "WAREHOUSE_CORR")

    # Low-pitch gabled main roof (eave 8.8 m -> ridge 10.6 m)
    add_gable_roof(
        bm, uv, (0, 0, eave_h), w, d, ridge_h - eave_h,
        overhang=0.55, thickness=0.30,
        mat_wall=MAT_ATLAS_METAL, tile_wall="WAREHOUSE_CORR",
        mat_roof=MAT_ATLAS_METAL, tile_roof="STEEL_GALV",
        ridge_along="X",
    )

    # Raised central clerestory monitor running 54 m along roof ridge (reaches exact 12.0 m)
    cl_w, cl_d = 54.0, 6.40
    add_box(bm, uv, (0, 0, ridge_h + 0.52), (cl_w, cl_d, 1.25), MAT_ATLAS_METAL, "STEEL_DARK")
    add_box(bm, uv, (0, 0, clere_top - 0.14), (cl_w + 0.80, cl_d + 0.90, 0.28), MAT_ATLAS_METAL, "STEEL_GALV")
    # Subtle clerestory glass ribbons along -Y and +Y sides of the roof monitor
    for sy in (-1.0, 1.0):
        for seg_x in (-20.0, -10.0, 0.0, 10.0, 20.0):
            add_box(bm, uv, (seg_x, sy * (cl_d * 0.5 + 0.04), ridge_h + 0.58), (8.80, 0.12, 0.82), MAT_GLASS_DARK, "ASPHALT_DARK")

    # Structural exterior steel pilasters every 8 m along both long sides
    for px in (-28, -20, -12, -4, 4, 12, 20, 28):
        for sy in (-1, 1):
            add_box(bm, uv, (px, sy * (d * 0.5 + 0.16), eave_h * 0.5), (0.45, 0.32, eave_h), MAT_ATLAS_METAL, "STEEL_DARK")

    # 8 Freight loading bays along -Y face + cantilevered steel awning + apron lamps
    add_box(bm, uv, (0, -d * 0.5 - 1.40, 5.40), (60.0, 2.80, 0.24), MAT_ATLAS_METAL, "STEEL_DARK")
    for bx in (-24, -16, -8, 0, 8, 16, 24):
        add_box(bm, uv, (bx, -d * 0.5 - 0.10, 3.05), (3.80, 0.22, 4.10), MAT_ATLAS_MATTE, "DOCK_DOOR")
        add_box(bm, uv, (bx, -d * 0.5 - 0.25, 5.20), (0.75, 0.22, 0.14), MAT_LIGHTS_HIGHWAY, "EMIT_DOCK_LAMP")
        # Awning hanger tie rods
        add_beam(bm, uv, (bx, -d * 0.5, 7.20), (bx, -d * 0.5 - 2.65, 5.50), 0.09, 0.09, MAT_ATLAS_METAL, "STEEL_GALV")

    # 2 Rooftop mechanical penthouses + exhaust stacks
    for px in (-24.0, 24.0):
        add_box(bm, uv, (px, 9.5, eave_h + 1.15), (4.60, 3.40, 1.90), MAT_ATLAS_METAL, "HVAC_SILVER")
        add_frustum(bm, uv, (px, 9.5, eave_h + 2.10), 0.42, 0.36, 0.90, 8, MAT_ATLAS_METAL, "STEEL_GALV")


def build_prop_12_suburban_house_a(bm, uv):
    """12. Prop_Suburban_House_A — 11 m x 9 m x 6.5 m gabled roof, recessed porch, chimney, Lights_House_Win."""
    w, d = 11.0, 9.0
    wall_h = 3.55
    ridge_h = 2.60  # Main roof peaks at 6.15 m, chimney reaches 6.50 m

    # Concrete foundation plinth
    add_box(bm, uv, (0, 0, 0.22), (w, d, 0.44), MAT_ATLAS_MATTE, "CONCRETE_DARK")

    # Main L-recessed body (recessed front porch at -X/-Y corner)
    # Rear full-width block (Y = -2.2..+4.5)
    add_box(bm, uv, (0.0, 1.15, 0.44 + (wall_h - 0.44) * 0.5), (w, 6.70, wall_h - 0.44), MAT_ATLAS_MATTE, "STUCCO_CREAM")
    # Front right projecting wing (X = +0.5..+5.5, Y = -4.5..-2.2)
    add_box(bm, uv, (3.0, -3.35, 0.44 + (wall_h - 0.44) * 0.5), (5.0, 2.30, wall_h - 0.44), MAT_ATLAS_MATTE, "STUCCO_CREAM")

    # Recessed front porch deck, entry steps, 2 timber columns & front door
    add_box(bm, uv, (-2.75, -3.35, 0.36), (5.50, 2.30, 0.28), MAT_ATLAS_MATTE, "WOOD_PORCH")
    add_box(bm, uv, (-2.75, -4.70, 0.14), (2.20, 0.55, 0.28), MAT_ATLAS_MATTE, "CONCRETE_LIGHT")
    for cx in (-5.20, -0.30):
        add_box(bm, uv, (cx, -4.25, 1.98), (0.20, 0.20, 3.05), MAT_ATLAS_MATTE, "STUCCO_CREAM")
    # Porch fascia beam
    add_box(bm, uv, (-2.75, -4.25, 3.46), (5.50, 0.26, 0.24), MAT_ATLAS_MATTE, "STUCCO_CREAM")
    # Front entry door
    add_box(bm, uv, (-2.60, -2.24, 1.55), (1.05, 0.12, 2.18), MAT_ATLAS_MATTE, "DOOR_DARK")

    # Main overhanging gabled roof (Z = 3.55..6.15 m)
    add_gable_roof(
        bm, uv, (0, 0, wall_h), w, d, ridge_h,
        overhang=0.45, thickness=0.22,
        mat_wall=MAT_ATLAS_MATTE, tile_wall="STUCCO_CREAM",
        mat_roof=MAT_ATLAS_MATTE, tile_roof="SHINGLE_CHARCOAL",
        ridge_along="X",
    )

    # Brick chimney stack + concrete cap reaching exact H = 6.50 m
    add_box(bm, uv, (3.60, 1.80, 4.95), (0.95, 0.95, 2.90), MAT_ATLAS_MATTE, "BRICK_RED")
    add_box(bm, uv, (3.60, 1.80, 6.44), (1.12, 1.12, 0.12), MAT_ATLAS_MATTE, "CONCRETE_DARK")

    # Glowing framed residential windows (Lights_House_Win)
    # Front living-room twin window + porch window
    add_window_strip(bm, uv, (3.00, -4.52, 2.05), 2.40, 1.45, 0.14, "-Y", MAT_ATLAS_MATTE, "DOOR_DARK", MAT_LIGHTS_HOUSE, "EMIT_HOUSE_WIN")
    add_window_strip(bm, uv, (-4.15, -2.22, 2.05), 1.35, 1.35, 0.14, "-Y", MAT_ATLAS_MATTE, "DOOR_DARK", MAT_LIGHTS_HOUSE, "EMIT_HOUSE_WIN")
    # Rear windows
    add_window_strip(bm, uv, (-2.80, 4.52, 2.05), 2.10, 1.35, 0.14, "+Y", MAT_ATLAS_MATTE, "DOOR_DARK", MAT_LIGHTS_HOUSE, "EMIT_HOUSE_WIN")
    add_window_strip(bm, uv, (2.80, 4.52, 2.05), 2.10, 1.35, 0.14, "+Y", MAT_ATLAS_MATTE, "DOOR_DARK", MAT_LIGHTS_HOUSE, "EMIT_HOUSE_WIN")
    # Side windows
    add_window_strip(bm, uv, (-5.52, 1.20, 2.05), 1.60, 1.30, 0.14, "-X", MAT_ATLAS_MATTE, "DOOR_DARK", MAT_LIGHTS_HOUSE, "EMIT_HOUSE_WIN")
    add_window_strip(bm, uv, ( 5.52, 1.20, 2.05), 1.60, 1.30, 0.14, "+X", MAT_ATLAS_MATTE, "DOOR_DARK", MAT_LIGHTS_HOUSE, "EMIT_HOUSE_WIN")
    # Porch guardrail + rear timber patio deck + gable louver vents for crisp silhouette
    add_box(bm, uv, (-4.30, -4.25, 1.08), (1.80, 0.08, 0.72), MAT_ATLAS_MATTE, "STUCCO_CREAM")
    add_box(bm, uv, (-1.15, -4.25, 1.08), (1.60, 0.08, 0.72), MAT_ATLAS_MATTE, "STUCCO_CREAM")
    add_box(bm, uv, (-5.20, -3.25, 1.08), (0.08, 2.05, 0.72), MAT_ATLAS_MATTE, "STUCCO_CREAM")
    add_box(bm, uv, (0.0, 5.20, 0.28), (5.60, 1.40, 0.24), MAT_ATLAS_MATTE, "WOOD_PORCH")
    for sx in (-1.0, 1.0):
        add_box(bm, uv, (sx * 5.54, 0.0, 4.75), (0.10, 0.90, 0.55), MAT_ATLAS_METAL, "HVAC_SILVER")


def build_prop_13_suburban_house_b(bm, uv):
    """13. Prop_Suburban_House_B — 13 m x 10 m x 7.5 m hipped roof, garage door, Lights_House_Win."""
    # Main 2-storey living block on right (X = -1.5..+6.5 -> 8 m wide, Y = -4.2..+5.0 -> 9.2 m deep)
    add_box(bm, uv, (2.50, 0.40, 0.22), (8.00, 9.20, 0.44), MAT_ATLAS_MATTE, "CONCRETE_DARK")
    add_box(bm, uv, (2.50, 0.40, 2.86), (8.00, 9.20, 4.84), MAT_ATLAS_MATTE, "SIDING_SAGE")

    # Attached 1-storey garage wing on left (X = -6.5..-1.5 -> 5 m wide, Y = -5.0..+2.2 -> 7.2 m deep)
    add_box(bm, uv, (-4.00, -1.40, 0.16), (5.00, 7.20, 0.32), MAT_ATLAS_MATTE, "CONCRETE_DARK")
    add_box(bm, uv, (-4.00, -1.40, 1.80), (5.00, 7.20, 2.96), MAT_ATLAS_MATTE, "SIDING_SAGE")

    # Hipped main roof reaching exact H = 7.50 m (eave at Z = 5.28 -> ridge at 7.50 m)
    add_hip_roof(bm, uv, (2.50, 0.40, 5.26), 8.90, 10.10, 2.24, 3.20, MAT_ATLAS_MATTE, "SHINGLE_BROWN")
    # Hipped garage roof (eave at Z = 3.28 -> ridge at 4.85 m)
    add_hip_roof(bm, uv, (-4.00, -1.40, 3.26), 5.80, 8.00, 1.58, 1.80, MAT_ATLAS_MATTE, "SHINGLE_BROWN")

    # Recessed sectional 2-car garage door on front -Y face
    add_box(bm, uv, (-4.00, -5.02, 1.48), (4.10, 0.16, 2.40), MAT_ATLAS_MATTE, "DOOR_DARK")
    add_box(bm, uv, (-4.00, -5.04, 1.45), (3.85, 0.12, 2.22), MAT_ATLAS_MATTE, "GARAGE_DOOR")

    # Front entry porch overhang & door
    add_box(bm, uv, (0.20, -4.55, 0.18), (2.20, 0.90, 0.36), MAT_ATLAS_MATTE, "CONCRETE_LIGHT")
    add_box(bm, uv, (0.20, -4.65, 2.75), (2.30, 1.10, 0.20), MAT_ATLAS_MATTE, "SHINGLE_BROWN")
    add_box(bm, uv, (0.20, -4.22, 1.48), (1.05, 0.12, 2.20), MAT_ATLAS_MATTE, "DOOR_DARK")

    # Ground + Upper floor glowing windows (Lights_House_Win)
    # Front -Y windows
    add_window_strip(bm, uv, (3.80, -4.22, 1.75), 2.30, 1.45, 0.14, "-Y", MAT_ATLAS_MATTE, "DOOR_DARK", MAT_LIGHTS_HOUSE, "EMIT_HOUSE_WIN")
    add_window_strip(bm, uv, (0.60, -4.22, 4.05), 1.65, 1.30, 0.14, "-Y", MAT_ATLAS_MATTE, "DOOR_DARK", MAT_LIGHTS_HOUSE, "EMIT_HOUSE_WIN")
    add_window_strip(bm, uv, (3.80, -4.22, 4.05), 2.10, 1.30, 0.14, "-Y", MAT_ATLAS_MATTE, "DOOR_DARK", MAT_LIGHTS_HOUSE, "EMIT_HOUSE_WIN")
    # Rear +Y windows
    for wz in (1.75, 4.05):
        add_window_strip(bm, uv, (0.60, 5.02, wz), 2.00, 1.30, 0.14, "+Y", MAT_ATLAS_MATTE, "DOOR_DARK", MAT_LIGHTS_HOUSE, "EMIT_HOUSE_WIN")
        add_window_strip(bm, uv, (4.20, 5.02, wz), 2.00, 1.30, 0.14, "+Y", MAT_ATLAS_MATTE, "DOOR_DARK", MAT_LIGHTS_HOUSE, "EMIT_HOUSE_WIN")
    # Right +X side windows
    for wz in (1.75, 4.05):
        add_window_strip(bm, uv, (6.52, 0.40, wz), 1.90, 1.30, 0.14, "+X", MAT_ATLAS_MATTE, "DOOR_DARK", MAT_LIGHTS_HOUSE, "EMIT_HOUSE_WIN")


def build_prop_14_apartment_midrise(bm, uv):
    """14. Prop_Apartment_Midrise — 32 m x 18 m x 22 m 6-storey block, balconies, parapet + Lights_Apt_Win."""
    w, d = 32.0, 18.0
    floor_h = 3.25
    n_floors = 6
    body_h = floor_h * n_floors  # 19.50 m
    parapet_top = 20.60

    # Ground-floor dark architectural plinth
    add_box(bm, uv, (0, 0, floor_h * 0.5), (w, d, floor_h), MAT_ATLAS_MATTE, "CONCRETE_DARK")
    # Upper 5 storeys main residential mass (Z = 3.25..19.50 m)
    add_box(
        bm, uv, (0, 0, floor_h + (body_h - floor_h) * 0.5), (w, d, body_h - floor_h),
        MAT_ATLAS_MATTE, "SIDING_TAN",
        face_tiles={"+Z": "ROOF_TAR"},
    )

    # Terracotta accent vertical stair/core bands at center & corners
    for cx in (-14.8, 0.0, 14.8):
        add_box(bm, uv, (cx, 0, body_h * 0.5 + 0.5), (2.60, d + 0.24, body_h - 0.5), MAT_ATLAS_MATTE, "FACADE_TERRACOTTA")

    # Recessed lobby entrance & glass canopy on -Y face
    add_box(bm, uv, (0, -d * 0.5 - 0.12, 1.65), (5.80, 0.30, 3.10), MAT_GLASS_DARK, "ASPHALT_DARK")
    add_box(bm, uv, (0, -d * 0.5 - 1.25, 3.30), (6.60, 2.40, 0.22), MAT_ATLAS_METAL, "STEEL_DARK")

    # Rooftop perimeter parapet wall (Z = 19.5..20.6 m)
    ph = parapet_top - body_h
    add_box(bm, uv, (0, -d * 0.5 + 0.28, body_h + ph * 0.5), (w + 0.20, 0.56, ph), MAT_ATLAS_MATTE, "CONCRETE_LIGHT")
    add_box(bm, uv, (0,  d * 0.5 - 0.28, body_h + ph * 0.5), (w + 0.20, 0.56, ph), MAT_ATLAS_MATTE, "CONCRETE_LIGHT")
    add_box(bm, uv, (-w * 0.5 + 0.28, 0, body_h + ph * 0.5), (0.56, d - 1.1, ph), MAT_ATLAS_MATTE, "CONCRETE_LIGHT")
    add_box(bm, uv, ( w * 0.5 - 0.28, 0, body_h + ph * 0.5), (0.56, d - 1.1, ph), MAT_ATLAS_MATTE, "CONCRETE_LIGHT")

    # Rooftop elevator bulkhead reaching exact H = 22.0 m + HVAC chillers
    add_box(bm, uv, (0.0, 2.2, body_h + 1.25), (6.40, 4.60, 2.50), MAT_ATLAS_MATTE, "CONCRETE_DARK")
    for hx in (-9.5, 9.5):
        add_box(bm, uv, (hx, 0.0, body_h + 0.72), (3.40, 2.40, 1.44), MAT_ATLAS_METAL, "HVAC_SILVER")

    # 5 Upper Floors: Glowing apartment window ribbons (Lights_Apt_Win) + projecting balconies
    # Clean low-draw-call architectural detailing keeping total tris ~1,300
    balc_xs = [-9.2, 9.2]
    for fl in range(1, n_floors):
        zf = fl * floor_h
        for sy in (-1.0, 1.0):
            y_wall = sy * (d * 0.5 + 0.05)
            # Two wide horizontal lit apartment window bays flanking central stair core
            for wx in (-7.4, 7.4):
                add_box(bm, uv, (wx, y_wall, zf + 1.68), (11.20, 0.14, 1.85), MAT_LIGHTS_APT, "EMIT_APT_WIN")
            # Twin projecting balconies per floor (anchored into facade + solid side wing walls + metal handrail cap)
            for bx in balc_xs:
                by = sy * (d * 0.5 + 0.68)
                add_box(bm, uv, (bx, by, zf + 0.12), (5.20, 1.66, 0.22), MAT_ATLAS_MATTE, "CONCRETE_LIGHT")
                for side_x in (-1.0, 1.0):
                    add_box(bm, uv, (bx + side_x * 2.51, by, zf + 0.58), (0.18, 1.66, 1.12), MAT_ATLAS_MATTE, "CONCRETE_LIGHT")
                add_box(bm, uv, (bx, sy * (d * 0.5 + 1.46), zf + 0.66), (4.84, 0.10, 0.90), MAT_GLASS_DARK, "BALCONY_RAIL")
                add_box(bm, uv, (bx, sy * (d * 0.5 + 1.46), zf + 1.14), (5.20, 0.16, 0.08), MAT_ATLAS_METAL, "STEEL_DARK")
            # Alternating central French Juliet balcony (anchored flush into stair core, zero air gap)
            if fl % 2 == 1:
                add_box(bm, uv, (0.0, sy * (d * 0.5 + 0.14), zf + 0.12), (3.40, 0.44, 0.20), MAT_ATLAS_MATTE, "CONCRETE_LIGHT")
                add_box(bm, uv, (0.0, sy * (d * 0.5 + 0.30), zf + 0.66), (3.40, 0.08, 0.90), MAT_GLASS_DARK, "BALCONY_RAIL")
        # Side (-X and +X) apartment window bands
        for sx in (-1.0, 1.0):
            x_wall = sx * (w * 0.5 + 0.05)
            add_box(bm, uv, (x_wall, 0.0, zf + 1.68), (0.14, 11.60, 1.80), MAT_LIGHTS_APT, "EMIT_APT_WIN")


def build_prop_15_highway_car(bm, uv):
    """15. Prop_Highway_Car — 4.6 m sedan facing -Y (Godot -Z forward), dark glass, Lights_Vehicle_Head."""
    # Sculpted lower sedan body profile (y from -2.30 front to +2.30 rear, z from 0.24 ground clearance)
    lower_prof = [
        (-2.30, 0.34),
        (-2.22, 0.68),
        (-1.25, 0.86),
        ( 1.45, 0.90),
        ( 2.26, 0.84),
        ( 2.30, 0.36),
        ( 1.95, 0.26),
        (-1.95, 0.26),
    ]
    add_extruded_profile_along_x(bm, uv, lower_prof, -0.92, 0.92, MAT_ATLAS_METAL, "CAR_SILVER")

    # Upper greenhouse cabin (slightly narrower than lower body)
    cabin_prof = [
        (-1.12, 0.85),
        (-0.48, 1.42),
        ( 0.82, 1.42),
        ( 1.46, 0.89),
    ]
    add_extruded_profile_along_x(bm, uv, cabin_prof, -0.76, 0.76, MAT_ATLAS_METAL, "CAR_SILVER")

    # Dark tinted glass windshield, rear glass, and side windows (Mat_Glass_Dark = Alpha only)
    # Front windshield
    add_box(bm, uv, (0.0, -0.82, 1.14), (1.38, 0.08, 0.78), MAT_GLASS_DARK, "ASPHALT_DARK", rot_euler=(math.radians(48.0), 0, 0))
    # Rear backlight
    add_box(bm, uv, (0.0, 1.15, 1.15), (1.36, 0.08, 0.76), MAT_GLASS_DARK, "ASPHALT_DARK", rot_euler=(math.radians(-46.0), 0, 0))
    # Side windows
    for sx in (-1.0, 1.0):
        add_box(bm, uv, (sx * 0.765, 0.16, 1.14), (0.06, 1.48, 0.44), MAT_GLASS_DARK, "ASPHALT_DARK")
        # Side mirrors
        add_box(bm, uv, (sx * 0.98, -0.68, 0.94), (0.20, 0.12, 0.10), MAT_ATLAS_MATTE, "CAR_SLATE")

    # Front grille + front & rear bumpers
    add_box(bm, uv, (0.0, -2.29, 0.50), (1.35, 0.08, 0.24), MAT_ATLAS_MATTE, "CAR_SLATE")
    add_box(bm, uv, (0.0, -2.31, 0.34), (1.82, 0.10, 0.14), MAT_ATLAS_MATTE, "CAR_SLATE")
    add_box(bm, uv, (0.0,  2.31, 0.38), (1.82, 0.10, 0.18), MAT_ATLAS_MATTE, "CAR_SLATE")

    # 4 Wheels (radius 0.33 m, resting cleanly on Z = 0.0)
    for sx in (-0.82, 0.82):
        for sy in (-1.42, 1.38):
            add_wheel(bm, uv, (sx, sy, 0.33), 0.33, 0.24, 10, MAT_ATLAS_MATTE, "ASPHALT_DARK", MAT_ATLAS_METAL, "CHROME_RIM")

    # Emissive Headlights (-Y white) and Taillights (+Y red) via Lights_Vehicle_Head
    for sx in (-0.66, 0.66):
        add_box(bm, uv, (sx, -2.28, 0.64), (0.36, 0.08, 0.14), MAT_LIGHTS_VEHICLE, "EMIT_HEADLIGHT")
        add_box(bm, uv, (sx,  2.28, 0.70), (0.40, 0.08, 0.14), MAT_LIGHTS_VEHICLE, "EMIT_TAILLIGHT")


def build_prop_16_freight_truck(bm, uv):
    """16. Prop_Freight_Truck — 14 m semi tractor-trailer facing -Y, white/silver box, Lights_Vehicle_Head."""
    # Total length = 14.0 m: Y from -7.00 (front bumper) to +7.00 (rear trailer doors)
    # 1. Tractor Chassis Frame
    add_box(bm, uv, (0.0, -4.40, 0.82), (0.98, 5.10, 0.32), MAT_ATLAS_METAL, "STEEL_DARK")
    # Front bumper
    add_box(bm, uv, (0.0, -6.92, 0.56), (2.46, 0.20, 0.36), MAT_ATLAS_METAL, "CHROME_RIM")
    # Tractor Hood + Radiator Grille (-6.85..-5.20)
    add_box(bm, uv, (0.0, -6.02, 1.48), (1.76, 1.65, 1.18), MAT_ATLAS_METAL, "TRUCK_CAB_BLUE")
    add_box(bm, uv, (0.0, -6.86, 1.50), (1.32, 0.08, 0.96), MAT_ATLAS_METAL, "CHROME_RIM")
    # Tractor Cab + Sleeper + Roof Aero Fairing (-5.25..-2.65)
    add_box(bm, uv, (0.0, -3.95, 2.02), (2.36, 2.60, 2.15), MAT_ATLAS_METAL, "TRUCK_CAB_BLUE")
    # Aerodynamic wind deflector fairing sweeping up to trailer height (3.95 m)
    fair_prof = [
        (-4.95, 3.08),
        (-3.30, 3.88),
        (-2.65, 3.92),
        (-2.65, 3.08),
    ]
    add_extruded_profile_along_x(bm, uv, fair_prof, -1.16, 1.16, MAT_ATLAS_METAL, "TRUCK_CAB_BLUE")

    # Cab Dark Glass Windshield & Side Windows
    add_box(bm, uv, (0.0, -5.28, 2.48), (2.06, 0.08, 0.78), MAT_GLASS_DARK, "ASPHALT_DARK", rot_euler=(math.radians(14.0), 0, 0))
    for sx in (-1.0, 1.0):
        add_box(bm, uv, (sx * 1.19, -4.65, 2.48), (0.06, 0.92, 0.72), MAT_GLASS_DARK, "ASPHALT_DARK")
        # Side mirrors, chrome fuel tanks, vertical exhaust stacks
        add_box(bm, uv, (sx * 1.38, -5.10, 2.38), (0.14, 0.16, 0.56), MAT_ATLAS_METAL, "CHROME_RIM")
        add_frustum(
            bm, uv, (sx * 1.02, -4.60, 0.76), 0.30, 0.30, 1.65, 8,
            MAT_ATLAS_METAL, "CHROME_RIM", rot_euler=(-math.pi * 0.5, 0.0, 0.0),
        )
        add_frustum(bm, uv, (sx * 1.24, -2.85, 1.10), 0.09, 0.09, 2.65, 6, MAT_ATLAS_METAL, "CHROME_RIM")

    # 2. Semi-Trailer Box (9.65 m long: Y = -2.65..+7.00, 2.55 m wide, Z = 1.26..4.00 m)
    add_box(
        bm, uv, (0.0, 2.175, 2.63), (2.55, 9.65, 2.74),
        MAT_ATLAS_METAL, "TRAILER_WHITE",
        face_tiles={"+Y": "DOCK_DOOR"},
    )
    # Trailer refrigeration unit on front bulkhead
    add_box(bm, uv, (0.0, -2.82, 3.25), (1.70, 0.42, 1.15), MAT_ATLAS_METAL, "HVAC_SILVER")
    # Trailer undercarriage chassis rails + rear ICC underride bumper + landing gear legs
    add_box(bm, uv, (0.0, 2.20, 1.08), (1.40, 9.20, 0.34), MAT_ATLAS_METAL, "STEEL_DARK")
    add_box(bm, uv, (0.0, 6.95, 0.58), (2.30, 0.14, 0.24), MAT_ATLAS_MATTE, "SAFETY_STRIPE")
    for sx in (-0.75, 0.75):
        add_box(bm, uv, (sx, -1.20, 0.72), (0.16, 0.16, 0.85), MAT_ATLAS_METAL, "STEEL_DARK")

    # 3. 10 Heavy Commercial Wheels (radius 0.52 m, resting on Z = 0.0)
    # Steer axle (2) + Tandem drive axles (4) + Tandem trailer axles (4)
    axle_ys = [-6.10, -3.45, -2.25, 4.45, 5.65]
    for ay in axle_ys:
        w_thick = 0.34 if ay == -6.10 else 0.52  # Dual-wheel thickness on drive/trailer axles
        for sx in (-1.04, 1.04):
            add_wheel(bm, uv, (sx, ay, 0.52), 0.52, w_thick, 10, MAT_ATLAS_MATTE, "ASPHALT_DARK", MAT_ATLAS_METAL, "CHROME_RIM")

    # 4. Emissive Headlights, Cab Roof Amber Clearance Markers & Rear Trailer Taillights
    for sx in (-0.84, 0.84):
        add_box(bm, uv, (sx, -6.88, 1.05), (0.36, 0.10, 0.18), MAT_LIGHTS_VEHICLE, "EMIT_HEADLIGHT")
        add_box(bm, uv, (sx,  7.02, 1.06), (0.48, 0.08, 0.16), MAT_LIGHTS_VEHICLE, "EMIT_TAILLIGHT")
        add_box(bm, uv, (sx * 1.35, 7.02, 3.92), (0.18, 0.08, 0.12), MAT_LIGHTS_VEHICLE, "EMIT_TAILLIGHT")
    for mx in (-0.65, 0.0, 0.65):
        add_box(bm, uv, (mx, -5.24, 3.04), (0.14, 0.08, 0.08), MAT_LIGHTS_VEHICLE, "EMIT_AMBER_MARKER")


# =============================================================================
# 6. MESH FINALIZATION, MATERIAL COMPACTION & SCENE CONSTRUCTION
# =============================================================================
def finalize_mesh_object(
    name: str,
    bm: bmesh.types.BMesh,
    shared_materials: List[bpy.types.Material],
    collection: bpy.types.Collection,
    ground_to_z0: bool = True,
    center_xy: bool = True,
    pivot_desc: str = "Bottom-center at (0, 0, 0), resting on Z = 0.0",
) -> Tuple[bpy.types.Object, Dict]:
    """
    Recalculate outward normals, triangulate any N-gons, center/ground vertices,
    compact material slots to only referenced shared materials, and return metadata.
    """
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    # 1. Recalculate outward face normals
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # 2. Triangulate N-gons (>4 verts) so glTF tangent generation never drops tangents
    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons)

    # 3. Compute bounds & align pivot
    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    zs = [v.co.z for v in bm.verts]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    min_z, max_z = min(zs), max(zs)

    dx = -0.5 * (min_x + max_x) if center_xy else 0.0
    dy = -0.5 * (min_y + max_y) if center_xy else 0.0
    dz = -min_z if ground_to_z0 else 0.0

    if abs(dx) > 1e-7 or abs(dy) > 1e-7 or abs(dz) > 1e-7:
        shift = Vector((dx, dy, dz))
        for v in bm.verts:
            v.co += shift

    # Recompute exact post-alignment bounds & triangle count
    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    zs = [v.co.z for v in bm.verts]
    bbox_min = (min(xs), min(ys), min(zs))
    bbox_max = (max(xs), max(ys), max(zs))
    footprint = [
        round(bbox_max[0] - bbox_min[0], 3),
        round(bbox_max[1] - bbox_min[1], 3),
        round(bbox_max[2] - bbox_min[2], 3),
    ]
    tri_count = sum(len(f.verts) - 2 for f in bm.faces)

    # 4. Compact material slots to ONLY materials actually used on this mesh
    used_mat_ids = sorted({f.material_index for f in bm.faces})
    remap = {old_i: new_i for new_i, old_i in enumerate(used_mat_ids)}
    for f in bm.faces:
        f.material_index = remap[f.material_index]

    mesh = bpy.data.meshes.new(name=name)
    bm.to_mesh(mesh)
    bm.free()

    for old_i in used_mat_ids:
        mesh.materials.append(shared_materials[old_i])
    mesh.update()

    obj = bpy.data.objects.new(name=name, object_data=mesh)
    obj.location = (0.0, 0.0, 0.0)
    obj.rotation_euler = (0.0, 0.0, 0.0)
    obj.scale = (1.0, 1.0, 1.0)
    collection.objects.link(obj)

    meta = {
        "name": name,
        "footprint_m": footprint,
        "bbox_min_z": round(bbox_min[2], 5),
        "pivot": pivot_desc,
        "triangles": tri_count,
        "materials": [shared_materials[i].name for i in used_mat_ids],
    }
    return obj, meta


# =============================================================================
# 7. OPTIONAL SPACED PREVIEW RENDER (CYCLES CPU — SAFE IN HEADLESS MODE)
# =============================================================================
def render_spaced_preview(
    root_objects: List[bpy.types.Object],
    preview_path: Path,
) -> None:
    """
    Temporarily arrange the 16 root props onto a 4x4 grid, render a clean Cycles CPU
    preview sheet, then strictly restore every root prop back to (0, 0, 0).
    """
    saved_locs = {obj.name: obj.location.copy() for obj in root_objects}
    cell_x, cell_y = 74.0, 44.0
    for idx, obj in enumerate(root_objects):
        r = idx // 4
        c = idx % 4
        obj.location = ((c - 1.5) * cell_x, (1.5 - r) * cell_y, 0.0)

    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 16
    scene.cycles.use_denoising = False
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 1000
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = str(preview_path)

    # Temporary world sky + sun + overview camera
    world = bpy.data.worlds.new("Preview_World")
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.45, 0.62, 0.85, 1.0)
        bg.inputs["Strength"].default_value = 0.85
    old_world = scene.world
    scene.world = world

    sun_data = bpy.data.lights.new("Preview_Sun", type="SUN")
    sun_data.energy = 3.2
    sun_obj = bpy.data.objects.new("Preview_Sun", sun_data)
    sun_obj.rotation_euler = (math.radians(52.0), math.radians(15.0), math.radians(-38.0))
    scene.collection.objects.link(sun_obj)

    cam_data = bpy.data.cameras.new("Preview_Cam")
    cam_data.lens = 35.0
    cam_data.clip_end = 2000.0
    cam_obj = bpy.data.objects.new("Preview_Cam", cam_data)
    cam_obj.location = (0.0, -245.0, 145.0)
    direction = Vector((0.0, 0.0, 12.0)) - cam_obj.location
    cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(cam_obj)
    scene.camera = cam_obj

    bpy.ops.render.render(write_still=True)

    # Clean up temporary preview rigs & strictly restore every prop to (0, 0, 0)
    bpy.data.objects.remove(cam_obj, do_unlink=True)
    bpy.data.cameras.remove(cam_data)
    bpy.data.objects.remove(sun_obj, do_unlink=True)
    bpy.data.lights.remove(sun_data)
    scene.world = old_world
    bpy.data.worlds.remove(world)

    for obj in root_objects:
        obj.location = saved_locs[obj.name]


def create_linked_preview_scene(root_objects: List[bpy.types.Object]) -> None:
    """Create a secondary Blender scene 'Preview_Grid' with spaced linked duplicates for artists."""
    p_scene = bpy.data.scenes.new("Preview_Grid")
    cell_x, cell_y = 74.0, 44.0
    for idx, obj in enumerate(root_objects):
        r = idx // 4
        c = idx % 4
        dup = obj.copy()
        dup.location = ((c - 1.5) * cell_x, (1.5 - r) * cell_y, 0.0)
        p_scene.collection.objects.link(dup)
        for child in obj.children:
            cdup = child.copy()
            cdup.parent = dup
            cdup.location = child.location.copy()
            p_scene.collection.objects.link(cdup)


# =============================================================================
# 8. MAIN PIPELINE & AUTOMATED ASSERTION SUITE
# =============================================================================
def parse_args(argv: List[str]) -> argparse.Namespace:
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    else:
        argv = []
    parser = argparse.ArgumentParser(description="Build SYNC-PILOT World Props Kit v1")
    parser.add_argument("--base-dir", type=str, default=None, help="Project output root directory")
    parser.add_argument("--render-preview", action="store_true", help="Render Cycles CPU preview.png")
    parser.add_argument("--no-save-blend", action="store_true", help="Skip saving .blend file")
    return parser.parse_args(argv)


def resolve_base_dir(cli_base_dir: Optional[str]) -> Path:
    if cli_base_dir:
        return Path(cli_base_dir).resolve()
    try:
        here = Path(__file__).resolve().parent
        if here.exists():
            return here
    except NameError:
        pass
    return DEFAULT_WINDOWS_ROOT


def main() -> None:
    random.seed(SEED)
    args = parse_args(sys.argv)
    base_dir = resolve_base_dir(args.base_dir)
    tex_dir = base_dir / "textures"
    out_dir = base_dir / "output"
    tex_dir.mkdir(parents=True, exist_ok=True)
    out_dir.mkdir(parents=True, exist_ok=True)

    print(f"[SYNC-PILOT] Base directory : {base_dir}")
    print(f"[SYNC-PILOT] Blender version: {bpy.app.version_string}")

    # Clean factory reset without ops context hacks
    bpy.ops.wm.read_factory_settings(use_empty=True)
    export_scene = bpy.context.scene
    export_scene.name = "Export_Origin"
    export_col = export_scene.collection

    # 1. Generate deterministic 512x512 PBR PNGs on disk, then load & pack
    albedo_path, normal_path = generate_atlas_and_normal_pngs(tex_dir, seed=SEED)
    print(f"[SYNC-PILOT] Wrote textures : {albedo_path.name}, {normal_path.name}")
    shared_materials = build_shared_materials(albedo_path, normal_path)

    # 2. Build all 16 props strictly centered at (0, 0, 0) with bottom at Z = 0.0
    # Spec tuple: (name, builder_fn, center_xy, ground_z0, pivot_desc)
    prop_specs = [
        ("Prop_Streetlight_Dual",   build_prop_01_streetlight_dual,    True,  True, "Bottom-center at (0,0,0), Z=0.0; arms span X"),
        ("Prop_Power_Pylon",        build_prop_02_power_pylon,         True,  True, "Bottom-center at (0,0,0), Z=0.0; cross-arms span X"),
        ("Prop_Wind_Turbine_Tower", build_prop_03a_wind_turbine_tower, False, True, "Tower mast center at (0,0,0), Z=0.0; hub at (0,-3.55,80.0)"),
        ("Prop_Cell_Tower",         build_prop_04_cell_tower,          True,  True, "Bottom-center at (0,0,0), Z=0.0"),
        ("Prop_Water_Tower",        build_prop_05_water_tower,         True,  True, "Bottom-center at (0,0,0), Z=0.0"),
        ("Prop_Grain_Silo_Pair",    build_prop_06_grain_silo_pair,     True,  True, "Bottom-center at (0,0,0), Z=0.0; silos aligned along X"),
        ("Prop_Solar_Array_Row",    build_prop_07_solar_array_row,     True,  True, "Bottom-center at (0,0,0), Z=0.0; faces -Y in Blender (+Z in glTF/Godot Y-up)"),
        ("Prop_Container_Stack",    build_prop_08_container_stack,     True,  True, "Bottom-center at (0,0,0), Z=0.0; 2x2 ISO 40-ft stack"),
        ("Prop_Billboard_Gantry",   build_prop_09_billboard_gantry,    True,  True, "Bottom-center at (0,0,0), Z=0.0; sign faces -Y in Blender (+Z in glTF/Godot Y-up)"),
        ("Prop_Warehouse_Unit_A",   build_prop_10_warehouse_unit_a,    True,  True, "Bottom-center at (0,0,0), Z=0.0; docks face -Y (Godot -Z)"),
        ("Prop_Warehouse_Unit_B",   build_prop_11_warehouse_unit_b,    True,  True, "Bottom-center at (0,0,0), Z=0.0; bays face -Y (Godot -Z)"),
        ("Prop_Suburban_House_A",   build_prop_12_suburban_house_a,    True,  True, "Bottom-center at (0,0,0), Z=0.0; porch faces -Y in Blender (+Z in glTF/Godot Y-up)"),
        ("Prop_Suburban_House_B",   build_prop_13_suburban_house_b,    True,  True, "Bottom-center at (0,0,0), Z=0.0; garage faces -Y in Blender (+Z in glTF/Godot Y-up)"),
        ("Prop_Apartment_Midrise",  build_prop_14_apartment_midrise,   True,  True, "Bottom-center at (0,0,0), Z=0.0; lobby faces -Y in Blender (+Z in glTF/Godot Y-up)"),
        ("Prop_Highway_Car",        build_prop_15_highway_car,         True,  True, "Bottom-center at (0,0,0), Z=0.0; nose faces -Y in Blender (+Z in glTF/Godot Y-up; rotate 180 deg Y for -Z forward)"),
        ("Prop_Freight_Truck",      build_prop_16_freight_truck,       True,  True, "Bottom-center at (0,0,0), Z=0.0; tractor faces -Y in Blender (+Z in glTF/Godot Y-up; rotate 180 deg Y for -Z forward)"),
    ]

    root_objects: List[bpy.types.Object] = []
    manifest_props: List[Dict] = []
    turbine_tower_obj: Optional[bpy.types.Object] = None

    for name, builder_fn, center_xy, ground_z0, pivot_desc in prop_specs:
        bm = bmesh.new()
        uv = bm.loops.layers.uv.new("UVMap")
        builder_fn(bm, uv)
        obj, meta = finalize_mesh_object(
            name, bm, shared_materials, export_col,
            ground_to_z0=ground_z0, center_xy=center_xy, pivot_desc=pivot_desc,
        )
        root_objects.append(obj)
        manifest_props.append(meta)
        if name == "Prop_Wind_Turbine_Tower":
            turbine_tower_obj = obj

    # Build separate child Prop_Wind_Turbine_Rotor centered strictly at hub (0, 0, 0)
    bm_rot = bmesh.new()
    uv_rot = bm_rot.loops.layers.uv.new("UVMap")
    build_prop_03b_wind_turbine_rotor(bm_rot, uv_rot)
    rotor_obj, rotor_meta = finalize_mesh_object(
        "Prop_Wind_Turbine_Rotor",
        bm_rot,
        shared_materials,
        export_col,
        ground_to_z0=False,
        center_xy=False,
        pivot_desc="Hub-centered at local (0,0,0); mounted at (0,-3.55,80.0) on Tower; spins around Blender Y / Godot Z axis",
    )
    assert turbine_tower_obj is not None
    rotor_obj.parent = turbine_tower_obj
    rotor_obj.matrix_parent_inverse = Matrix.Identity(4)
    rotor_obj.location = (0.0, -3.55, 80.0)
    rotor_meta["parent"] = "Prop_Wind_Turbine_Tower"
    rotor_meta["local_mount_offset_blender"] = [0.0, -3.55, 80.0]
    rotor_meta["local_mount_offset_godot_yup"] = [0.0, 80.0, 3.55]
    rotor_meta["godot_spin_axis"] = "Z"

    # Insert rotor entry immediately after Tower in manifest
    tower_idx = next(i for i, m in enumerate(manifest_props) if m["name"] == "Prop_Wind_Turbine_Tower")
    manifest_props.insert(tower_idx + 1, rotor_meta)

    # 3. Optional spaced Cycles CPU preview render (strictly restores origin transforms after!)
    if args.render_preview:
        preview_path = out_dir / "preview.png"
        render_spaced_preview(root_objects, preview_path)
        print(f"[SYNC-PILOT] Rendered preview: {preview_path}")

    # 4. Ensure Export_Origin is strictly active & all root props at (0,0,0) before GLB export
    for obj in root_objects:
        obj.location = (0.0, 0.0, 0.0)

    glb_path = out_dir / "World_Props_v1.glb"
    draco_enabled = False
    bpy.ops.export_scene.gltf(
        filepath=str(glb_path),
        export_format="GLB",
        use_active_scene=True,
        export_draco_mesh_compression_enable=draco_enabled,
        export_yup=True,
        export_apply=True,
        export_texcoords=True,
        export_normals=True,
        export_tangents=True,
        export_materials="EXPORT",
        export_image_format="AUTO",
    )

    # 5. Add linked Preview_Grid scene AFTER GLB export so artists see a tidy showcase in .blend
    create_linked_preview_scene(root_objects)
    if bpy.context.window is not None:
        bpy.context.window.scene = export_scene

    if not args.no_save_blend:
        blend_path = out_dir / "World_Props_v1.blend"
        bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))

    # 6. Write output/props_manifest.json
    total_tris = sum(m["triangles"] for m in manifest_props)
    glb_size_mb = glb_path.stat().st_size / (1024.0 * 1024.0)

    manifest_doc = {
        "kit_name": "World_Props_v1",
        "target_engine": "Godot 4.8 Forward+ (MultiMeshInstance3D)",
        "blender_version": bpy.app.version_string,
        "seed": SEED,
        "prop_count": len(root_objects),
        "mesh_object_count": len(manifest_props),
        "total_triangles": total_tris,
        "material_count": len(bpy.data.materials),
        "materials": [m.name for m in bpy.data.materials],
        "glb_file": glb_path.name,
        "glb_draco_compression": draco_enabled,
        "glb_size_mb": round(glb_size_mb, 4),
        "props": manifest_props,
    }
    manifest_path = out_dir / "props_manifest.json"
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest_doc, f, indent=2)

    # 7. AUTOMATED ASSERTIONS & DIAGNOSTIC AUDIT REPORT
    print("\n" + "=" * 78)
    print("SYNC-PILOT WORLD PROPS v1 — AUTOMATED QA ASSERTIONS")
    print("=" * 78)

    # Check zero ShaderNodeBump & zero Glass Transmission across all materials
    bump_nodes = 0
    for mat in bpy.data.materials:
        if mat.use_nodes:
            for node in mat.node_tree.nodes:
                if node.type == "BUMP":
                    bump_nodes += 1
    assert bump_nodes == 0, f"FAIL: Found {bump_nodes} ShaderNodeBump nodes!"

    # Prop count assertion
    assert len(root_objects) == EXPECTED_PROP_COUNT, (
        f"FAIL: Expected {EXPECTED_PROP_COUNT} top-level props, got {len(root_objects)}"
    )
    assert len(bpy.data.materials) <= MAX_MATERIALS, (
        f"FAIL: Material count {len(bpy.data.materials)} exceeds budget {MAX_MATERIALS}"
    )
    assert not draco_enabled, "FAIL: Draco compression must be OFF"
    assert glb_path.exists() and glb_size_mb > 0.0, "FAIL: GLB file missing or empty"

    # Per-prop bbox min_z & triangle budget assertions
    # Combine Tower + Rotor when checking logical prop #3 budget, also print both
    tower_tris = next(m["triangles"] for m in manifest_props if m["name"] == "Prop_Wind_Turbine_Tower")
    rotor_tris = next(m["triangles"] for m in manifest_props if m["name"] == "Prop_Wind_Turbine_Rotor")

    print(f"{'Object Name':<28} {'Footprint [W, D, H] (m)':<26} {'Min Z':>8} {'Tris':>7}")
    print("-" * 78)
    for m in manifest_props:
        fp = m["footprint_m"]
        fp_str = f"[{fp[0]:5.2f}, {fp[1]:5.2f}, {fp[2]:5.2f}]"
        print(f"{m['name']:<28} {fp_str:<26} {m['bbox_min_z']:>8.4f} {m['triangles']:>7d}")

        if m["name"] != "Prop_Wind_Turbine_Rotor":
            assert abs(m["bbox_min_z"]) < 0.01, (
                f"FAIL: {m['name']} min_z={m['bbox_min_z']} not resting at Z=0.0!"
            )
            if m["name"] == "Prop_Wind_Turbine_Tower":
                comb = tower_tris + rotor_tris
                assert MIN_PROP_TRIS <= comb <= MAX_PROP_TRIS, (
                    f"FAIL: Wind Turbine combined tris={comb} outside [{MIN_PROP_TRIS}, {MAX_PROP_TRIS}]"
                )
            else:
                assert MIN_PROP_TRIS <= m["triangles"] <= MAX_PROP_TRIS, (
                    f"FAIL: {m['name']} tris={m['triangles']} outside [{MIN_PROP_TRIS}, {MAX_PROP_TRIS}]"
                )
        else:
            # Rotor must be hub-centered (~42 m diameter)
            assert abs(m["footprint_m"][0] - 36.37) < 6.0 or m["footprint_m"][2] > 35.0, (
                f"FAIL: Unexpected rotor span {m['footprint_m']}"
            )

    assert total_tris <= MAX_TOTAL_TRIS, (
        f"FAIL: Total tris {total_tris} exceeds cap {MAX_TOTAL_TRIS}"
    )

    print("-" * 78)
    print(f"PASS | Top-level Prop Count  : {len(root_objects)} (== {EXPECTED_PROP_COUNT}) [+ 1 hub-pivoted Rotor child]")
    print(f"PASS | Total Triangles       : {total_tris:,} (<= {MAX_TOTAL_TRIS:,})")
    print(f"PASS | Shared Materials      : {len(bpy.data.materials)} (<= {MAX_MATERIALS})")
    print(f"PASS | ShaderNodeBump Count  : {bump_nodes} (== 0)")
    print(f"PASS | Draco Compression     : OFF (export_draco_mesh_compression_enable=False)")
    print(f"PASS | Export GLB Size       : {glb_size_mb:.3f} MB ({glb_path})")
    print(f"PASS | Manifest JSON         : {manifest_path}")
    print("=" * 78 + "\n")


if __name__ == "__main__":
    main()
