"""
params.py - Single source of truth for Frostspine World geometry, terrain
heightmap interpolation, coordinate transforms, and landmark specifications.

Coordinate System (Blender +Y Forward / +X Right / +Z Up):
  - 1.0 BU = 1.0 km horizontal (1:1000 scale, matching source HTML S = 61.44).
  - X = e - S / 2.0  (East: -30.72 .. +30.72)
  - Y = n - S / 2.0  (North: -30.72 .. +30.72)
  - Z = sea_level_z + (alt_m / 1000.0) * V
  - Diorama plinth bottom sits at Z = 0.000 exactly (for ground contact QA).
"""
from __future__ import annotations

import math
import struct
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent
ASSETS_DIR = PROJECT_ROOT / "assets"
REFS_DIR = PROJECT_ROOT / "refs"
OUTPUT_DIR = PROJECT_ROOT / "output"

PARAMS: dict[str, Any] = {
    "grid_size": 512,
    "world_span": 61.44,
    "vertical_exaggeration": 1.5,
    "sea_level_z": 1.20,
    "plinth_bottom_z": 0.0,
    "water_surface_lift": 0.004,
    "heightmap_min_m": -263.0,
    "heightmap_max_m": 7638.0,
    "default_terrain_step": 1,   # 1 = full 512x512 hero LOD0, 2 = 256x256 game LOD
    "terrain_chunk_grid": 8,     # 8x8 = 64 seamless terrain chunks (LOD0/LOD1/LOD2)
    "default_tree_count": 3800,  # lush multi-tier conifers + broadleafs (fast builder)
    "airfields": [
        {"name": "PortAurora", "label": "Port Aurora (A320)", "e": 18.5, "n": 26.0, "length": 3.0, "width": 0.16, "class": "major", "aircraft": "A320"},
        {"name": "Kingsvale", "label": "Kingsvale (DA40)", "e": 30.0, "n": 38.5, "length": 1.3, "width": 0.14, "class": "regional", "aircraft": "DA40"},
        {"name": "Dustfall", "label": "Dustfall Strip", "e": 47.0, "n": 24.0, "length": 1.3, "width": 0.13, "class": "desert", "aircraft": "DA40"},
        {"name": "Skyhold", "label": "Skyhold Alpine", "e": 43.0, "n": 54.0, "length": 1.6, "width": 0.15, "class": "alpine", "aircraft": "DA40"},
        {"name": "GullIsland", "label": "Gull Island", "e": 8.0, "n": 28.0, "length": 0.9, "width": 0.12, "class": "island", "aircraft": "none"},
    ],
    "floating_isles": [
        {"name": "Main", "e": 33.0, "n": 31.0, "radius": 1.10, "abs_y": 4.6, "waterfall_h": 2.4},
        {"name": "High", "e": 34.8, "n": 32.4, "radius": 0.60, "abs_y": 5.4, "waterfall_h": 2.1},
        {"name": "Low", "e": 31.6, "n": 32.6, "radius": 0.45, "abs_y": 4.0, "waterfall_h": 1.8},
    ],
    "sky_temple": {
        "e": 55.0,
        "n": 53.0,
        "base_w": 1.50,
        "base_d": 1.10,
        "col_h": 0.72,
        "cols_x": 5,
        "cols_y": 3,
    },
    "airship_wreck": {
        "e": 58.0,
        "n": 9.0,
        "lift": 0.15,
        "hull_length": 2.60,
        "hull_radius": 0.42,
        "pitch_rad": 0.25,
        "yaw_rad": -0.35,
    },
    "lighthouse": {
        "e": 17.0,
        "n": 12.0,
        "islet_radius": 0.42,
        "tower_r_bot": 0.16,
        "tower_r_top": 0.10,
        "tower_h": 0.92,
        "lantern_h": 0.20,
        "beam_len": 4.4,
        "beam_r": 0.42,
        "beam_yaw_rad": -2.42,   # sweep southwest out over the open sea
    },
    "great_bridge": {
        "e": 13.35,
        "n": 33.8,
        "span": 4.20,
        "deck_y": 0.56,
        "deck_width": 0.30,
        "tower_x": 0.95,
        "tower_h": 1.42,
        "cable_sag_y": 0.66,
        "cable_peak_y": 1.38,
    },
    "dam": {
        "e": 27.0,
        "n": 32.8,
        "lift": 0.08,
        "span": 1.85,
        "height": 0.56,
        "thickness": 0.20,
        "arch_depth": 0.18,
    },
    "volcano": {
        "e": 6.0,
        "n": 13.0,
        "crater_r": 0.48,
        "plume_height": 3.4,
        "plume_drift_x": 3.2,
    },
}

_HEIGHT_CACHE: list[float] | None = None
_RAW_HEIGHT_CACHE: list[int] | None = None


def load_heightmap(use_eroded: bool = True) -> list[float]:
    """Load eroded 512x512 float32 heightmap if baked, else raw Int16 heightmap."""
    global _HEIGHT_CACHE, _RAW_HEIGHT_CACHE
    eroded_path = ASSETS_DIR / "baked" / "eroded_height_512.f32"
    m = PARAMS["grid_size"]
    if use_eroded and eroded_path.exists():
        if _HEIGHT_CACHE is None:
            raw = eroded_path.read_bytes()
            expected = m * m * 4
            if len(raw) != expected:
                raise ValueError(f"eroded_height_512.f32 size {len(raw)} != expected {expected}")
            _HEIGHT_CACHE = list(struct.unpack(f"<{m * m}f", raw))
        return _HEIGHT_CACHE
    if _RAW_HEIGHT_CACHE is None:
        raw = (ASSETS_DIR / "heightmap_512.bin").read_bytes()
        expected = m * m * 2
        if len(raw) != expected:
            raise ValueError(f"heightmap_512.bin size {len(raw)} != expected {expected}")
        _RAW_HEIGHT_CACHE = list(struct.unpack(f"<{m * m}h", raw))
    return _RAW_HEIGHT_CACHE  # type: ignore[return-value]


def alt_meters(e: float, n: float) -> float:
    """Bilinear terrain elevation in meters matching HTML alt(e, n) exactly."""
    h_data = load_heightmap()
    m = PARAMS["grid_size"]
    s = PARAMS["world_span"]
    x = min(max(e / s * m - 0.5, 0.0), m - 1.001)
    y = min(max(n / s * m - 0.5, 0.0), m - 1.001)
    c = int(x)
    r = int(y)
    a = x - c
    b = y - r
    i = r * m + c
    h00 = h_data[i]
    h10 = h_data[i + 1]
    h01 = h_data[i + m]
    h11 = h_data[i + m + 1]
    return (h00 * (1.0 - a) + h10 * a) * (1.0 - b) + (h01 * (1.0 - a) + h11 * a) * b


def world_xy(e: float, n: float) -> tuple[float, float]:
    """Convert map coordinates (East km, North km) to Blender (X, Y)."""
    half = PARAMS["world_span"] * 0.5
    return (e - half, n - half)


def terrain_z(e: float, n: float, clamp_sea: bool = False) -> float:
    """Convert terrain elevation at (e, n) to Blender Z (with plinth sea_level_z offset)."""
    h_m = alt_meters(e, n)
    if clamp_sea:
        h_m = max(0.0, h_m)
    return PARAMS["sea_level_z"] + (h_m / 1000.0) * PARAMS["vertical_exaggeration"]


def world_pos(e: float, n: float, lift: float = 0.0, clamp_sea: bool = True) -> tuple[float, float, float]:
    """Return Blender (X, Y, Z) at map position (e, n) grounded on terrain/sea + lift."""
    x, y = world_xy(e, n)
    return (x, y, terrain_z(e, n, clamp_sea=clamp_sea) + lift)


def abs_pos(e: float, n: float, abs_y: float) -> tuple[float, float, float]:
    """Return Blender (X, Y, Z) for landmarks positioned at absolute height above sea level."""
    x, y = world_xy(e, n)
    return (x, y, PARAMS["sea_level_z"] + abs_y)


def local_min_max_z(e: float, n: float, half_e: float, half_n: float, samples: int = 5) -> tuple[float, float]:
    """Sample min and max terrain Z across a rectangular footprint centered at (e, n)."""
    zs = []
    for ix in range(samples):
        fe = e - half_e + (2.0 * half_e * ix / max(1, samples - 1))
        for iy in range(samples):
            fn = n - half_n + (2.0 * half_n * iy / max(1, samples - 1))
            zs.append(terrain_z(fe, fn, clamp_sea=True))
    return (min(zs), max(zs))


def expected_max_z() -> float:
    """Exact theoretical Z_max of the terrain mesh (highest peak + sea_level_z)."""
    return PARAMS["sea_level_z"] + (PARAMS["heightmap_max_m"] / 1000.0) * PARAMS["vertical_exaggeration"]
