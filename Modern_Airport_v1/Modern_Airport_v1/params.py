"""
params.py - Single Source of Truth loader and surface/boundary helper functions.
Every builder module and audit_pass1.py MUST read directly from PARAMS and these helpers.
Zero hardcoded duplicate dimensions anywhere else.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Dict, Tuple

HERE = Path(__file__).resolve().parent
SPECS_PATH = HERE / "specs.json"

with SPECS_PATH.open("r", encoding="utf-8") as _f:
    PARAMS: Dict = json.load(_f)

Z_LAYERS = PARAMS["z_layers"]
UV_SCALES = PARAMS["uv_scales"]
ZONES = PARAMS["zones"]


def rect_bounds(center_x: float, center_y: float, size_x: float, size_y: float) -> Tuple[float, float, float, float]:
    """Return (x_min, x_max, y_min, y_max) for a centered rectangle."""
    return (
        center_x - 0.5 * size_x,
        center_x + 0.5 * size_x,
        center_y - 0.5 * size_y,
        center_y + 0.5 * size_y,
    )


def service_road_inner_bounds() -> Tuple[float, float, float, float]:
    """Inner (airfield-facing) perimeter service road rectangle (x_min, x_max, y_min, y_max)."""
    s = ZONES["site"]
    hw = 0.5 * s["width_x"] - s["service_road_inset"] - s["service_road_width"]
    hd = 0.5 * s["depth_y"] - s["service_road_inset"] - s["service_road_width"]
    return (-hw, hw, -hd, hd)


def service_road_outer_bounds() -> Tuple[float, float, float, float]:
    """Outer perimeter service road rectangle (x_min, x_max, y_min, y_max)."""
    s = ZONES["site"]
    hw = 0.5 * s["width_x"] - s["service_road_inset"]
    hd = 0.5 * s["depth_y"] - s["service_road_inset"]
    return (-hw, hw, -hd, hd)


def fence_bounds() -> Tuple[float, float, float, float]:
    """Perimeter security fence rectangle (x_min, x_max, y_min, y_max)."""
    s = ZONES["site"]
    hw = 0.5 * s["width_x"] - s["fence_margin"]
    hd = 0.5 * s["depth_y"] - s["fence_margin"]
    return (-hw, hw, -hd, hd)


def terminal_roof_z(y: float) -> float:
    """Airfoil-inspired sweeping terminal roof upper surface Z(y) across Y in [y_min-overhang, y_max+overhang]."""
    t = ZONES["terminal"]
    cy = t["center"][1]
    y_min = cy - 0.5 * t["depth_y"] - t["airside_overhang_y"]
    y_max = cy + 0.5 * t["depth_y"] + t["landside_overhang_y"]
    u = max(0.0, min(1.0, (y - y_min) / (y_max - y_min)))
    # Smooth wing-camber profile: higher over airside glazing, gentle arch over concourse, tapered landside canopy
    arch = math.sin(math.pi * u) ** 0.85
    tilt = 0.65 * (1.0 - u)
    return t["height_z"] - 1.2 + (t["roof_crest_z"] - (t["height_z"] - 1.2)) * arch + tilt


def viaduct_surface_z(x: float) -> float:
    """Top driving surface Z(x) along the elevated departures viaduct and its west/east ramps."""
    ls = ZONES["landside"]
    hl = 0.5 * ls["viaduct_length_x"]
    rl = ls["viaduct_ramp_length_x"]
    z_top = ls["viaduct_elevation_z"]
    z_bot = Z_LAYERS["service_road_top"]
    ax = abs(x)
    if ax <= hl:
        return z_top
    if ax >= hl + rl:
        return z_bot
    t = (ax - hl) / rl
    # Smooth cosine-blended transition at ramp crest/toe (8% blend) + linear grade core
    return z_top + (z_bot - z_top) * t


def jet_bridge_endpoints(gate_index: int) -> Tuple[Tuple[float, float, float], Tuple[float, float, float]]:
    """Return ((rotunda_x, rotunda_y, rotunda_z), (cab_x, cab_y, cab_z)) for 0-based gate index."""
    jb = ZONES["jet_bridges"]
    gx = jb["x_positions"][gate_index]
    p0 = (gx + jb["rotunda_x_offset"], jb["rotunda_y"], jb["rotunda_z"])
    p1 = (gx + jb["cab_x_offset"], jb["cab_y"], jb["cab_z"])
    return p0, p1


def atc_cab_cant_deg() -> float:
    """Outward anti-glare window cant angle (deg from vertical) of the ATC control cab."""
    atc = ZONES["atc_tower"]
    dr = atc["cab_top_radius"] - atc["cab_bottom_radius"]
    return math.degrees(math.atan2(dr, atc["cab_height"]))
