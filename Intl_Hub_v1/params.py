"""
params.py - Single Source of Truth loader and surface/boundary helper functions (v2.0).
Every builder module and audit_pass1.py reads directly from PARAMS and these helpers.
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
    return (
        center_x - 0.5 * size_x,
        center_x + 0.5 * size_x,
        center_y - 0.5 * size_y,
        center_y + 0.5 * size_y,
    )


def service_road_inner_bounds() -> Tuple[float, float, float, float]:
    s = ZONES["site"]
    hw = 0.5 * s["width_x"] - s["service_road_inset"] - s["service_road_width"]
    hd = 0.5 * s["depth_y"] - s["service_road_inset"] - s["service_road_width"]
    return (-hw, hw, -hd, hd)


def service_road_outer_bounds() -> Tuple[float, float, float, float]:
    s = ZONES["site"]
    hw = 0.5 * s["width_x"] - s["service_road_inset"]
    hd = 0.5 * s["depth_y"] - s["service_road_inset"]
    return (-hw, hw, -hd, hd)


def fence_bounds() -> Tuple[float, float, float, float]:
    s = ZONES["site"]
    hw = 0.5 * s["width_x"] - s["fence_margin"]
    hd = 0.5 * s["depth_y"] - s["fence_margin"]
    return (-hw, hw, -hd, hd)


def surroundings_elevation_z(x: float, y: float) -> float:
    """Smooth countryside terrain elevation Z(x,y) around the 1200x620m airport perimeter.
    Guaranteed strictly <= surroundings_edge inside the flat airport pad + buffer ring,
    rising smoothly into rolling hills in the far field so no camera sees a sharp world edge.
    """
    s = ZONES["site"]
    sur = ZONES["surroundings"]
    hx = 0.5 * s["width_x"]
    hy = 0.5 * s["depth_y"]
    dx = max(0.0, abs(x) - hx)
    dy = max(0.0, abs(y) - hy)
    dist = math.hypot(dx, dy)
    z0 = Z_LAYERS["surroundings_edge"]
    buf = sur["flat_buffer_m"]
    if dist <= buf:
        return z0
    # Keep corridor around the northern access highway gently graded
    hw_clear = abs(x - sur["highway_x_center"]) < 65.0 and y > hy
    cross_clear = abs(y - sur["cross_highway_y"]) < 55.0
    ramp = min(1.0, (dist - buf) / 1800.0)
    smooth = ramp * ramp * (3.0 - 2.0 * ramp)
    # Multi-frequency rolling hill relief across 25.6 km horizon skirt
    w1 = 0.55 + 0.45 * math.sin(x * 0.0008 + 0.6) * math.cos(y * 0.0009 - 0.3)
    w2 = 0.50 + 0.50 * math.sin((x + y) * 0.0017)
    h = sur["max_hill_height_m"] * smooth * (0.65 * w1 + 0.35 * w2)
    if hw_clear or cross_clear:
        h *= 0.05
    return z0 + h


def terminal_roof_z(y: float) -> float:
    """Airfoil-camber sweeping terminal roof upper surface Z(y)."""
    t = ZONES["terminal"]
    cy = t["center"][1]
    y_min = cy - 0.5 * t["depth_y"] - t["airside_overhang_y"]
    y_max = cy + 0.5 * t["depth_y"] + t["landside_overhang_y"]
    u = max(0.0, min(1.0, (y - y_min) / (y_max - y_min)))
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
    return z_top + (z_bot - z_top) * t


def jet_bridge_endpoints(gate_index: int) -> Tuple[Tuple[float, float, float], Tuple[float, float, float]]:
    jb = ZONES["jet_bridges"]
    gx = jb["x_positions"][gate_index]
    p0 = (gx + jb["rotunda_x_offset"], jb["rotunda_y"], jb["rotunda_z"])
    p1 = (gx + jb["cab_x_offset"], jb["cab_y"], jb["cab_z"])
    return p0, p1


def atc_cab_cant_deg() -> float:
    atc = ZONES["atc_tower"]
    dr = atc["cab_top_radius"] - atc["cab_bottom_radius"]
    return math.degrees(math.atan2(dr, atc["cab_height"]))
