#!/usr/bin/env python3
"""
build_challenge_strip.py — Standalone deterministic Blender 5.2+/5.3.1+ generator
for SYNC-PILOT Airport #3: Challenge_Strip_v1 (Elevated Coastal-Cliff & Mountain-Valley Strip).

Outputs (under BASE_DIR = C:\AI_Specialist\Challenge_Strip_v1 by default):
  - specs.json                            (authoritative JSBSim & Godot airfield specs)
  - textures/*.png                        (512x1024 procedural RGBA & Normal maps on disk)
  - output/Challenge_Strip_v1.glb         (uncompressed glTF 2.0, Draco OFF, Y-up)
  - output/challenge_strip_colliders.json (Godot (X, Z=-Y_Blender) AABBs + Y_up elevations)

Physics Datum Note:
  - Runway 09/27 top surface sits strictly at Z_Blender = Y_Godot = +0.105 m.
  - Coastal ocean plane (Water_Ocean_Coastal, 24 km x 24 km) sits at Z = -48.0 m so
    existing JSBSim flat-Earth sea-level spawn logic works with ZERO physics hacks.

Usage (headless):
  blender --background --python C:\AI_Specialist\Challenge_Strip_v1\build_challenge_strip.py
"""

import argparse
import json
import math
import struct
import sys
from pathlib import Path
from typing import Dict, List, Tuple

import bmesh
import bpy
import numpy as np
from mathutils import Vector

# ==============================================================================
# 1. DETERMINISTIC CONFIGURATION & HARD CONSTRAINTS
# ==============================================================================
SEED = 20260414
DEFAULT_BASE_DIR = Path(r"C:\AI_Specialist\Challenge_Strip_v1")

RWY_LEN = 1600.0
RWY_WID = 30.0
RWY_Z_TOP = 0.105
SHOULDER_W = 10.0
SHOULDER_Z = 0.090
APRON_Z = 0.080
OCEAN_Z = -48.0
OCEAN_SIZE = 24_000.0

MAX_MATERIALS = 10
MAX_TRIANGLES = 120_000
MAX_GLB_MB = 16.0

STRUCT_TILES = {
    "timber_wall":  (0, 0), "corrugated":   (1, 0),
    "lighthouse":   (0, 1), "windsock":     (1, 1),
    "pier_wood":    (0, 2), "dark_steel":   (1, 2),
    "tower_stucco": (0, 3), "papi_yellow":  (1, 3),
}

UV_GREEN = [(0.2, 0.15), (0.8, 0.15), (0.8, 0.35), (0.2, 0.35)]
UV_RED = [(0.2, 0.65), (0.8, 0.65), (0.8, 0.85), (0.2, 0.85)]


def parse_args() -> Path:
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--out-dir", type=str, default=str(DEFAULT_BASE_DIR))
    args, _ = parser.parse_known_args(argv)
    return Path(args.out_dir)


def struct_uv_rect(name: str, pad: float = 0.02) -> Tuple[float, float, float, float]:
    col, row = STRUCT_TILES[name]
    return (col * 0.5 + pad, row * 0.25 + pad, (col + 1) * 0.5 - pad, (row + 1) * 0.25 - pad)


# ==============================================================================
# 2. PROCEDURAL 512x1024 TEXTURES ON DISK (NO ShaderNodeBump)
# ==============================================================================
def _box_blur(arr: np.ndarray, passes: int = 2) -> np.ndarray:
    out = arr.astype(np.float32, copy=True)
    for _ in range(passes):
        out = (
            out
            + np.roll(out, 1, axis=0) + np.roll(out, -1, axis=0)
            + np.roll(out, 1, axis=1) + np.roll(out, -1, axis=1)
            + np.roll(np.roll(out, 1, axis=0), 1, axis=1)
            + np.roll(np.roll(out, 1, axis=0), -1, axis=1)
            + np.roll(np.roll(out, -1, axis=0), 1, axis=1)
            + np.roll(np.roll(out, -1, axis=0), -1, axis=1)
        ) / 9.0
    return out


def _height_to_normal_rgba(height: np.ndarray, strength: float) -> np.ndarray:
    dx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * strength
    dy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * strength
    nz = np.ones_like(height, dtype=np.float32)
    inv_len = 1.0 / np.sqrt(dx * dx + dy * dy + nz * nz)
    rgba = np.ones((height.shape[0], height.shape[1], 4), dtype=np.float32)
    rgba[..., 0] = np.clip((-dx * inv_len) * 0.5 + 0.5, 0.0, 1.0)
    rgba[..., 1] = np.clip((-dy * inv_len) * 0.5 + 0.5, 0.0, 1.0)
    rgba[..., 2] = np.clip((nz * inv_len) * 0.5 + 0.5, 0.0, 1.0)
    return rgba


def _save_rgba_png(name: str, rgba: np.ndarray, filepath: Path, non_color: bool = False) -> bpy.types.Image:
    h, w, _ = rgba.shape
    img = bpy.data.images.new(name=name, width=w, height=h, alpha=True, float_buffer=False)
    img.pixels.foreach_set(np.ascontiguousarray(rgba, dtype=np.float32).ravel())
    img.filepath_raw = str(filepath)
    img.file_format = "PNG"
    img.save()
    img.filepath = str(filepath)
    img.reload()
    img.colorspace_settings.name = "Non-Color" if non_color else "sRGB"
    return img


def _draw_7seg_digit(arr: np.ndarray, ch: str, x0: int, y0: int, w: int, h: int, t: int, col: Tuple[float, float, float]):
    segs = {"0": "abcdef", "2": "abged", "7": "abc", "9": "abcfgd"}[ch]
    mid = y0 + h // 2
    if "a" in segs: arr[y0 + h - t:y0 + h, x0:x0 + w, :3] = col
    if "d" in segs: arr[y0:y0 + t, x0:x0 + w, :3] = col
    if "g" in segs: arr[mid - t // 2:mid + t // 2, x0:x0 + w, :3] = col
    if "f" in segs: arr[mid:y0 + h, x0:x0 + t, :3] = col
    if "e" in segs: arr[y0:mid + t // 2, x0:x0 + t, :3] = col
    if "b" in segs: arr[mid:y0 + h, x0 + w - t:x0 + w, :3] = col
    if "c" in segs: arr[y0:mid + t // 2, x0 + w - t:x0 + w, :3] = col


def generate_all_textures(tex_dir: Path, rng: np.random.Generator) -> Dict[str, bpy.types.Image]:
    tex_dir.mkdir(parents=True, exist_ok=True)
    W, H = 512, 1024
    yy, xx = np.mgrid[0:H, 0:W]
    images: Dict[str, bpy.types.Image] = {}

    # 1) Runway Worn Asphalt + Modular ICAO Markings (512 x 1024)
    asp_h = _box_blur(rng.random((H, W), dtype=np.float32), passes=5) * 0.55 + _box_blur(rng.random((H, W), dtype=np.float32), passes=2) * 0.45
    rwy = np.ones((H, W, 4), dtype=np.float32)
    dist_c = np.abs((xx - W * 0.5) / (W * 0.5))
    base_v = np.clip(0.145 + (asp_h - 0.5) * 0.06 - 0.025 * np.exp(-((dist_c / 0.28) ** 2)), 0.08, 0.24)
    rwy[..., 0], rwy[..., 1], rwy[..., 2] = base_v * 0.98, base_v * 1.00, base_v * 1.04
    white = (0.91, 0.91, 0.89)
    rwy[:, 14:26, :3] = white
    rwy[:, W - 26:W - 14, :3] = white
    rwy[32:172, W // 2 - 7:W // 2 + 7, :3] = white
    rwy[235:355, W // 2 - 6:W // 2 + 6, :3] = white
    for dy in range(42):
        hs = max(6, 42 - dy)
        rwy[350 + dy, W // 2 - hs:W // 2 + hs, :3] = white
    rwy[405:418, 26:W - 26, :3] = white

    for k in range(8):
        kx0 = 40 + k * 56 + (12 if k >= 4 else 0)
        rwy[432:520, kx0:kx0 + 30, :3] = white
        rwy[734:822, kx0:kx0 + 30, :3] = white
    _draw_7seg_digit(rwy, "0", 168, 540, 74, 110, 16, white)
    _draw_7seg_digit(rwy, "9", 270, 540, 74, 110, 16, white)
    _draw_7seg_digit(rwy, "2", 168, 842, 74, 110, 16, white)
    _draw_7seg_digit(rwy, "7", 270, 842, 74, 110, 16, white)
    rwy[668:714, 92:156, :3] = white; rwy[668:714, W - 156:W - 92, :3] = white; rwy[655:720, 165:W - 165, :3] *= 0.80
    rwy[968:1014, 92:156, :3] = white; rwy[968:1014, W - 156:W - 92, :3] = white; rwy[955:1020, 165:W - 165, :3] *= 0.80

    images["runway_albedo"] = _save_rgba_png("Tex_Runway_Asphalt_RGBA", rwy, tex_dir / "tex_runway_asphalt_rgba.png", False)
    images["runway_normal"] = _save_rgba_png("Tex_Runway_Asphalt_Normal", _height_to_normal_rgba(asp_h, 4.0), tex_dir / "tex_runway_asphalt_normal.png", True)

    # 2) Cliff Strata Normal Map (512 x 1024)
    strata = 0.45 * np.sin((yy / H) * 28.0 * 2.0 * np.pi + 0.8 * np.sin((xx / W) * 4.0 * np.pi)) + 0.25 * np.sin((yy / H) * 62.0 * 2.0 * np.pi) + 0.30 * _box_blur(rng.random((H, W), dtype=np.float32), passes=3)
    images["cliff_normal"] = _save_rgba_png("Tex_Cliff_Strata_Normal", _height_to_normal_rgba(strata, 4.8), tex_dir / "tex_cliff_strata_normal.png", True)

    # 3) Weathered Concrete Apron Albedo + Normal (512 x 1024)
    ch = _box_blur(rng.random((H, W), dtype=np.float32), passes=4) * 0.72 + _box_blur(rng.random((H, W), dtype=np.float32), passes=2) * 0.28
    joint = ((xx % 128) < 3) | ((yy % 128) < 3)
    ch_j = _box_blur(np.where(joint, ch - 0.32, ch), passes=1)
    conc = np.ones((H, W, 4), dtype=np.float32)
    cv = np.clip(0.56 + (ch - 0.5) * 0.14 - np.where(joint, 0.16, 0.0), 0.24, 0.74)
    conc[..., 0], conc[..., 1], conc[..., 2] = cv * 1.01, cv * 0.99, cv * 0.95
    images["concrete_albedo"] = _save_rgba_png("Tex_Concrete_Apron_RGBA", conc, tex_dir / "tex_concrete_apron_rgba.png", False)
    images["concrete_normal"] = _save_rgba_png("Tex_Concrete_Apron_Normal", _height_to_normal_rgba(ch_j, 3.2), tex_dir / "tex_concrete_apron_normal.png", True)

    # 4) Airfield Structures 2x4 Atlas (512 x 1024)
    st = np.ones((H, W, 4), dtype=np.float32)
    TW, TH = 256, 256
    ly, lx = np.mgrid[0:TH, 0:TW]
    grain = (_box_blur(rng.random((TH, TW), dtype=np.float32), passes=2) - 0.5) * 0.09
    def put_tile(name, arr3):
        col, row = STRUCT_TILES[name]
        st[row*TH:(row+1)*TH, col*TW:(col+1)*TW, :3] = np.clip(arr3, 0.0, 1.0)
    t_wood = np.stack([0.46 + grain, 0.31 + grain*0.7, 0.20 + grain*0.5], axis=-1); t_wood[(ly % 24) < 2] *= 0.62; put_tile("timber_wall", t_wood)
    rib = 0.08 * np.sin((lx / 12.0) * 2.0 * np.pi); put_tile("corrugated", np.stack([0.52+rib+grain*0.4, 0.55+rib+grain*0.4, 0.59+rib+grain*0.4], axis=-1))
    t_lh = np.ones((TH, TW, 3), dtype=np.float32); t_lh[((ly // 52) % 2) == 0] = [0.80, 0.11, 0.10]; t_lh[((ly // 52) % 2) != 0] = [0.94, 0.94, 0.92]; put_tile("lighthouse", t_lh)
    t_ws = np.ones((TH, TW, 3), dtype=np.float32); t_ws[((lx // 52) % 2) == 0] = [0.95, 0.36, 0.05]; t_ws[((lx // 52) % 2) != 0] = [0.96, 0.96, 0.95]; put_tile("windsock", t_ws)
    t_pier = np.stack([0.39 + grain, 0.34 + grain*0.8, 0.28 + grain*0.6], axis=-1); t_pier[(lx % 20) < 2] *= 0.58; put_tile("pier_wood", t_pier)
    put_tile("dark_steel", np.stack([0.16 + grain*0.3, 0.19 + grain*0.3, 0.23 + grain*0.3], axis=-1))
    t_stuc = np.stack([0.82 + grain*0.4, 0.81 + grain*0.4, 0.78 + grain*0.4], axis=-1); t_stuc[(ly % 64) < 4] *= 0.85; put_tile("tower_stucco", t_stuc)
    put_tile("papi_yellow", np.stack([0.92 + grain*0.3, 0.74 + grain*0.3, 0.08 + grain*0.2], axis=-1))
    images["struct_albedo"] = _save_rgba_png("Tex_Airfield_Structures_RGBA", st, tex_dir / "tex_airfield_structures_rgba.png", False)

    # 5) Coastal Ocean Wave Normal (512 x 1024)
    ur, vr = (xx / W) * 2.0 * np.pi, (yy / H) * 2.0 * np.pi
    wave = 0.35*np.sin(ur*6.0 + vr*4.0) + 0.25*np.sin(ur*11.0 - vr*9.0) + 0.20*np.cos(ur*3.0 + vr*14.0) + 0.20*_box_blur(rng.random((H, W), dtype=np.float32), passes=4)
    images["ocean_normal"] = _save_rgba_png("Tex_Ocean_Wave_Normal", _height_to_normal_rgba(wave, 2.5), tex_dir / "tex_ocean_wave_normal.png", True)

    # 6) Runway Threshold Green / End Red Signal Emissive (512 x 1024)
    sig = np.ones((H, W, 4), dtype=np.float32)
    sig[:H // 2, :, :3] = [0.05, 1.00, 0.28]
    sig[H // 2:, :, :3] = [1.00, 0.06, 0.03]
    images["signal_emissive"] = _save_rgba_png("Tex_Runway_Signals_RGBA", sig, tex_dir / "tex_runway_signals_rgba.png", False)

    return images


# ==============================================================================
# 3. 10 SHARED PBR MATERIALS (NO ShaderNodeBump, ALPHA-ONLY GLASS)
# ==============================================================================
def _set_bsdf(bsdf, name, val):
    if name in bsdf.inputs:
        bsdf.inputs[name].default_value = val


def _make_mat(name, base_color, metallic, roughness, color_img=None, normal_img=None, normal_strength=0.5, use_vcolor=False, alpha=1.0, emission_color=None, emission_strength=0.0, emission_from_color_img=False):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); out.location = (400, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled"); bsdf.location = (80, 0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    _set_bsdf(bsdf, "Base Color", base_color)
    _set_bsdf(bsdf, "Metallic", metallic)
    _set_bsdf(bsdf, "Roughness", roughness)
    _set_bsdf(bsdf, "Transmission Weight", 0.0)
    _set_bsdf(bsdf, "Alpha", alpha)
    if alpha < 0.999:
        if hasattr(mat, "surface_render_method"): mat.surface_render_method = "BLENDED"
        if hasattr(mat, "blend_method"):
            try: mat.blend_method = "BLEND"
            except Exception: pass

    if use_vcolor:
        vcol = nt.nodes.new("ShaderNodeVertexColor"); vcol.location = (-280, 180); vcol.layer_name = "Col"
        nt.links.new(vcol.outputs["Color"], bsdf.inputs["Base Color"])
    elif color_img is not None:
        tex = nt.nodes.new("ShaderNodeTexImage"); tex.location = (-360, 180); tex.image = color_img
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        if emission_from_color_img and emission_strength > 0.0:
            nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
            _set_bsdf(bsdf, "Emission Strength", emission_strength)

    if emission_color is not None and not emission_from_color_img and emission_strength > 0.0:
        _set_bsdf(bsdf, "Emission Color", emission_color)
        _set_bsdf(bsdf, "Emission Strength", emission_strength)

    if normal_img is not None:
        ntex = nt.nodes.new("ShaderNodeTexImage"); ntex.location = (-420, -180); ntex.image = normal_img
        nmap = nt.nodes.new("ShaderNodeNormalMap"); nmap.location = (-140, -180)
        nmap.inputs["Strength"].default_value = normal_strength
        nt.links.new(ntex.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def create_materials(images: Dict[str, bpy.types.Image]) -> Dict[str, bpy.types.Material]:
    mats = {
        "runway":      _make_mat("Mat_Runway_Asphalt",      (0.15, 0.15, 0.16, 1.0), 0.00, 0.78, color_img=images["runway_albedo"],   normal_img=images["runway_normal"],   normal_strength=0.55),
        "terrain":     _make_mat("Mat_Cliff_Terrain",       (1.00, 1.00, 1.00, 1.0), 0.00, 0.88, normal_img=images["cliff_normal"],   normal_strength=0.70, use_vcolor=True),
        "concrete":    _make_mat("Mat_Concrete_Apron",      (0.56, 0.55, 0.52, 1.0), 0.00, 0.76, color_img=images["concrete_albedo"], normal_img=images["concrete_normal"], normal_strength=0.50),
        "structures":  _make_mat("Mat_Airfield_Structures", (0.80, 0.80, 0.80, 1.0), 0.18, 0.52, color_img=images["struct_albedo"],   normal_img=images["concrete_normal"], normal_strength=0.30),
        "ocean":       _make_mat("Mat_Water_Ocean",         (0.03, 0.16, 0.26, 1.0), 0.00, 0.06, normal_img=images["ocean_normal"],   normal_strength=0.40),
        "glass":       _make_mat("Mat_Airfield_Glass",      (0.09, 0.16, 0.22, 1.0), 0.16, 0.08, alpha=0.65),
        "lights_edge": _make_mat("Lights_Runway_Edge",      (1.00, 0.96, 0.86, 1.0), 0.00, 0.12, emission_color=(1.00, 0.95, 0.84, 1.0), emission_strength=10.0),
        "lights_sig":  _make_mat("Lights_Runway_Threshold", (1.00, 1.00, 1.00, 1.0), 0.00, 0.12, color_img=images["signal_emissive"], emission_strength=12.0, emission_from_color_img=True),
        "lights_atc":  _make_mat("Lights_ATC_Cab",          (1.00, 0.88, 0.62, 1.0), 0.00, 0.15, emission_color=(1.00, 0.84, 0.56, 1.0), emission_strength=4.5),
        "lights_beac": _make_mat("Lights_Beacon_White",     (1.00, 0.99, 0.94, 1.0), 0.00, 0.08, emission_color=(1.00, 0.98, 0.92, 1.0), emission_strength=18.0),
    }
    assert len(mats) <= MAX_MATERIALS
    return mats


# ==============================================================================
# 4. ANALYTICAL COASTAL-CLIFF & VALLEY HEIGHTFIELD
# ==============================================================================
def _smoothstep(e0: float, e1: float, x: float) -> float:
    t = max(0.0, min(1.0, (x - e0) / max(e1 - e0, 1e-6)))
    return t * t * (3.0 - 2.0 * t)


def _fbm2(x: float, y: float) -> float:
    return (
        0.50 * math.sin(x * 0.0018 + 0.4) * math.cos(y * 0.0021 - 0.3)
        + 0.28 * math.sin(x * 0.0043 - y * 0.0031 + 1.1)
        + 0.14 * math.cos(x * 0.0091 + y * 0.0077 - 0.7)
        + 0.08 * math.sin(x * 0.0190 - y * 0.0165 + 2.3)
    )


def terrain_elevation(x: float, y: float) -> float:
    n_val = _fbm2(x, y)
    coast_x = -860.0 + 36.0 * math.sin(y * 0.0045) + 18.0 * math.cos(y * 0.011)
    if -180.0 <= y <= 240.0:
        coast_x = min(coast_x, -860.0)
    cliff_t = _smoothstep(coast_x - 95.0, coast_x, x)
    base_z = -56.0 + 56.0 * cliff_t
    if 0.05 < cliff_t < 0.96:
        base_z += (2.6 * math.sin(cliff_t * 5.0 * math.pi) + 2.2 * n_val) * math.sin(cliff_t * math.pi)

    dx_lh, dy_lh = x + 1020.0, y + 290.0
    d_lh = math.hypot(dx_lh, dy_lh)
    if d_lh < 155.0:
        ang_lh = math.atan2(dy_lh, dx_lh)
        # Asymmetric rocky headland promontory (flat -12 m top plateau for lighthouse, craggy ribs & east saddle)
        asym = 1.0 + 0.19 * math.sin(ang_lh * 3.0 + 0.8) + 0.12 * math.cos(ang_lh * 5.0 - 0.5)
        asym += 0.10 * (math.cos(ang_lh) * 1.0) # elongate slightly east toward cliff wall
        eff_d = d_lh / max(0.68, asym)
        # Keep top plateau (r < 22 m) flat at -12 m so tower & keeper house stay grounded
        prom_t = 1.0 - _smoothstep(24.0, 128.0, eff_d)
        rib = 4.2 * math.sin(ang_lh * 7.0 + n_val * 2.4) * prom_t * (1.0 - prom_t) * 4.0
        shelf = 2.4 * math.sin(prom_t * 3.0 * math.pi) * (1.0 - _smoothstep(0.82, 0.99, prom_t))
        base_z = max(base_z, -56.0 + 44.0 * prom_t + (rib + shelf + 3.2 * n_val * (1.0 - prom_t) * prom_t * 4.0) * (1.0 - _smoothstep(0.0, 26.0, d_lh) * 0.0 if d_lh > 24.0 else 0.0))

    d_harb = math.hypot(x + 1135.0, (y - 380.0) / 1.25)
    if d_harb < 130.0:
        base_z = max(base_z, -56.0 + 10.2 * (1.0 - _smoothstep(48.0, 125.0, d_harb)))

    if x > -720.0:
        east_w = _smoothstep(-720.0, 1100.0, x)
        valley_half = 380.0 + 0.14 * max(0.0, x - 860.0)
        flank_d = abs(y) - valley_half
        if flank_d > 0.0:
            rt = _smoothstep(0.0, 1650.0, flank_d)
            raw_h = (225.0 * rt + 55.0 * max(0.0, n_val + 0.35) * rt) * east_w
            terrace = 4.5 * math.sin((raw_h / 35.0) * 2.0 * math.pi) * _smoothstep(12.0, 45.0, raw_h)
            base_z = max(base_z, min(278.0, raw_h + terrace))
        if x > 900.0 and abs(y) <= valley_half:
            vf = _smoothstep(900.0, 1500.0, x) * (1.0 - _smoothstep(0.0, valley_half, abs(y)) * 0.3)
            max_vz = max(0.0, 0.018 * (x - 860.0) - 2.0)
            base_z = max(base_z, min((5.0 + 9.0 * (n_val * 0.5 + 0.5)) * vf, max_vz))

    d_pad = math.hypot(max(0.0, abs(x) - 855.0), max(0.0, -145.0 - y, y - 225.0))
    if d_pad < 45.0:
        base_z = base_z * _smoothstep(0.0, 45.0, d_pad) if x >= -855.0 else min(0.0, base_z)
    return base_z


def terrain_vertex_color(x: float, y: float, z: float, nz: float) -> Tuple[float, float, float, float]:
    if z <= -45.5: return (0.17, 0.18, 0.19, 1.0)
    if nz < 0.72:
        s = 0.5 + 0.5 * math.sin(z * 0.55 + x * 0.008)
        return (0.25 + 0.16*s, 0.24 + 0.12*s, 0.22 + 0.07*s, 1.0)
    if z > 185.0:
        t = _smoothstep(185.0, 260.0, z)
        return (0.35 + 0.20*t, 0.36 + 0.19*t, 0.32 + 0.21*t, 1.0)
    if z > 65.0:
        t = _smoothstep(65.0, 185.0, z)
        return (0.20 + 0.12*t, 0.30 + 0.04*t, 0.17 + 0.10*t, 1.0)
    v = 0.04 * math.sin(x * 0.007) * math.cos(y * 0.009)
    return (0.24 + v, 0.35 + v, 0.19 + v * 0.5, 1.0)


# ==============================================================================
# 5. BMESH PRIMITIVES & SCENE BUILDERS
# ==============================================================================
def new_bm(use_vcolor: bool = False) -> bmesh.types.BMesh:
    bm = bmesh.new()
    bm.loops.layers.uv.verify()
    if use_vcolor:
        bm.loops.layers.color.new("Col")
    return bm


def add_poly(bm, pts, custom_uvs=None, color=(1.0, 1.0, 1.0, 1.0), per_vert_colors=None):
    verts = [bm.verts.new(p) for p in pts]
    face = bm.faces.new(verts)
    uv_layer = bm.loops.layers.uv.verify()
    col_layer = bm.loops.layers.color.get("Col")
    if custom_uvs is not None:
        for loop, uv in zip(face.loops, custom_uvs):
            loop[uv_layer].uv = uv
        face.tag = True
    if col_layer is not None:
        for idx, loop in enumerate(face.loops):
            loop[col_layer] = per_vert_colors[idx] if per_vert_colors is not None else color


def _tile_uv(tile):
    if tile is None: return None
    u0, v0, u1, v1 = struct_uv_rect(tile)
    return [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]


def add_box(bm, cx, cy, z0, sx, sy, sz, tile=None, color=(1.0, 1.0, 1.0, 1.0), cap_bottom=True, cap_top=True, custom_uv=None):
    hx, hy, z1 = sx*0.5, sy*0.5, z0 + sz
    v0, v1, v2, v3 = (cx-hx, cy-hy, z0), (cx+hx, cy-hy, z0), (cx+hx, cy+hy, z0), (cx-hx, cy+hy, z0)
    v4, v5, v6, v7 = (cx-hx, cy-hy, z1), (cx+hx, cy-hy, z1), (cx+hx, cy+hy, z1), (cx-hx, cy+hy, z1)
    uv = custom_uv if custom_uv is not None else _tile_uv(tile)
    for f in ([v0, v1, v5, v4], [v1, v2, v6, v5], [v2, v3, v7, v6], [v3, v0, v4, v7]):
        add_poly(bm, f, uv, color)
    if cap_bottom: add_poly(bm, [v3, v2, v1, v0], uv, color)
    if cap_top:    add_poly(bm, [v4, v5, v6, v7], uv, color)


def add_cylinder(bm, cx, cy, z0, r_bot, r_top, height, segs=16, tile=None, color=(1.0, 1.0, 1.0, 1.0), cap_bottom=False, cap_top=True, custom_uv=None):
    z1 = z0 + height
    bot = [(cx + r_bot*math.cos(2*math.pi*i/segs), cy + r_bot*math.sin(2*math.pi*i/segs), z0) for i in range(segs)]
    top = [(cx + r_top*math.cos(2*math.pi*i/segs), cy + r_top*math.sin(2*math.pi*i/segs), z1) for i in range(segs)]
    uv_rect = struct_uv_rect(tile) if tile else None
    for i in range(segs):
        ni = (i + 1) % segs
        if custom_uv is not None: uvs = custom_uv
        elif uv_rect is not None:
            u0, v0, u1, v1 = uv_rect
            ua, ub = u0 + (u1-u0)*(i/segs), u0 + (u1-u0)*((i+1)/segs)
            uvs = [(ua, v0), (ub, v0), (ub, v1), (ua, v1)]
        else: uvs = None
        add_poly(bm, [bot[i], bot[ni], top[ni], top[i]], uvs, color)
    if cap_bottom: add_poly(bm, list(reversed(bot)), None, color)
    if cap_top:
        if custom_uv is not None: add_poly(bm, top, [custom_uv[0]]*segs, color)
        elif uv_rect is not None:
            u0, v0, u1, v1 = uv_rect
            add_poly(bm, top, [(0.5*(u0+u1), 0.5*(v0+v1))]*segs, color)
        else: add_poly(bm, top, None, color)


def add_strut(bm, p0, p1, radius=0.12, tile=None, color=(1.0, 1.0, 1.0, 1.0)):
    vp0, vp1 = Vector(p0), Vector(p1)
    d = vp1 - vp0
    if d.length < 1e-4: return
    u = d.normalized()
    up = Vector((0.0, 0.0, 1.0)) if abs(u.z) < 0.92 else Vector((1.0, 0.0, 0.0))
    right = u.cross(up).normalized() * radius
    fwd = right.cross(u).normalized() * radius
    offs = [right + fwd, right - fwd, -right - fwd, -right + fwd]
    v0, v1 = [tuple(vp0 + o) for o in offs], [tuple(vp1 + o) for o in offs]
    uv = _tile_uv(tile)
    for i in range(4):
        ni = (i + 1) % 4
        add_poly(bm, [v0[i], v0[ni], v1[ni], v1[i]], uv, color)


def commit_bm(bm: bmesh.types.BMesh, name: str, mat: bpy.types.Material, uv_scale: float = 12.0, weld_smooth: bool = False) -> bpy.types.Object:
    if weld_smooth:
        bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=0.05)
        for f in bm.faces:
            f.smooth = True
    bm.normal_update()
    uv_layer = bm.loops.layers.uv.verify()
    inv_s = 1.0 / max(uv_scale, 0.01)
    for face in bm.faces:
        if face.tag: continue
        n = face.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in face.loops:
            co = loop.vert.co
            u, v = (co.x*inv_s, co.y*inv_s) if (az >= ax and az >= ay) else ((co.y*inv_s, co.z*inv_s) if ax >= ay else (co.x*inv_s, co.z*inv_s))
            loop[uv_layer].uv = (u, v)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(mat)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def _rock_noise(x: float, y: float, z: float, seed: float) -> float:
    return (
        0.48 * math.sin(x * 0.095 + z * 0.14 + seed)
        + 0.30 * math.cos(y * 0.115 - z * 0.22 + seed * 1.7)
        + 0.22 * math.sin((x - y) * 0.18 + z * 0.31 - seed * 0.8)
    )


def build_all_geometry(mats: Dict[str, bpy.types.Material]) -> Tuple[List[bpy.types.Object], List[Dict]]:
    colliders: List[Dict] = []

    # 1) High-detail smooth-shaded Terrain, Cliffs, Organic Basalt Sea Stacks & Valley Ridges
    bm_terr = new_bm(use_vcolor=True)
    xs = list(np.linspace(-2200.0, -1350.0, 14, endpoint=False)) + list(np.linspace(-1350.0, -760.0, 70, endpoint=False)) + list(np.linspace(-760.0, 860.0, 28, endpoint=False)) + list(np.linspace(860.0, 2200.0, 22, endpoint=False)) + list(np.linspace(2200.0, 4600.0, 20))
    ys = list(np.linspace(-2800.0, -520.0, 26, endpoint=False)) + list(np.linspace(-520.0, -160.0, 28, endpoint=False)) + list(np.linspace(-160.0, 240.0, 24, endpoint=False)) + list(np.linspace(240.0, 560.0, 26, endpoint=False)) + list(np.linspace(560.0, 2800.0, 26))
    Z = np.array([[terrain_elevation(float(x), float(y)) for x in xs] for y in ys], dtype=np.float32)
    for j in range(len(ys) - 1):
        for i in range(len(xs) - 1):
            p00, p10 = (float(xs[i]), float(ys[j]), float(Z[j, i])), (float(xs[i+1]), float(ys[j]), float(Z[j, i+1]))
            p11, p01 = (float(xs[i+1]), float(ys[j+1]), float(Z[j+1, i+1])), (float(xs[i]), float(ys[j+1]), float(Z[j+1, i]))
            n_est = (Vector(p10) - Vector(p00)).cross(Vector(p01) - Vector(p00)).normalized()
            add_poly(bm_terr, [p00, p10, p11, p01], per_vert_colors=[terrain_vertex_color(*p, n_est.z) for p in (p00, p10, p11, p01)])

    # Organic displaced stratified basalt sea stacks (24 radial x 12 vertical rings, rounded craggy crowns)
    for idx_s, (sname, sx, sy, sr, z_top) in enumerate([
        ("SeaStack_SW1", -1140.0, -175.0, 24.0, -21.0), ("SeaStack_SW2", -1290.0, -340.0, 34.0, -16.0),
        ("SeaStack_SW3", -1080.0, -490.0, 28.0, -20.0), ("SeaStack_NW1", -1110.0, +165.0, 22.0, -23.0),
        ("SeaStack_NW2", -1240.0, +255.0, 30.0, -18.0), ("SeaStack_W_FarS", -1520.0, -260.0, 36.0, -15.0),
        ("SeaStack_W_FarN", -1480.0, +290.0, 32.0, -19.0),
    ]):
        seed = idx_s * 2.13 + 0.7
        n_rad, n_v = 24, 12
        rings = []
        min_x = min_y = float("inf")
        max_x = max_y = max_z = float("-inf")
        for t in range(n_v):
            f = t / float(n_v - 1)
            zt = -56.0 + f * (z_top + 56.0)
            # Taper organically into sea-eroded waist + craggy stepped basalt shoulder + rounded summit
            profile = (1.0 - 0.56 * (f ** 1.15)) * (0.94 + 0.12 * math.sin(f * 3.1 * math.pi + seed))
            ring = []
            for k in range(n_rad):
                ang = (2.0 * math.pi * k / n_rad) + f * 0.18
                base_r = sr * profile
                crag = 1.0 + 0.24 * math.sin(ang * 3.0 + seed) + 0.14 * math.cos(ang * 5.0 - seed * 1.4)
                crag += 0.12 * _rock_noise(sx + math.cos(ang) * base_r, sy + math.sin(ang) * base_r, zt, seed)
                r_k = base_r * crag * (1.0 - 0.35 * max(0.0, f - 0.80) * 5.0)
                px = sx + r_k * math.cos(ang)
                py = sy + r_k * math.sin(ang)
                pz = zt + (1.6 * math.sin(ang * 2.0 + seed) if t == n_v - 1 else 0.0)
                min_x, max_x = min(min_x, px), max(max_x, px)
                min_y, max_y = min(min_y, py), max(max_y, py)
                max_z = max(max_z, pz)
                ring.append((px, py, pz))
            rings.append(ring)
        for t in range(n_v - 1):
            ra, rb = rings[t], rings[t + 1]
            col_r = (0.16, 0.17, 0.18, 1.0) if t < 2 else (0.24 + 0.015 * t, 0.23 + 0.012 * t, 0.22 + 0.01 * t, 1.0)
            for k in range(n_rad):
                nk = (k + 1) % n_rad
                add_poly(bm_terr, [ra[k], ra[nk], rb[nk], rb[k]], color=col_r)
        # Tapered irregular craggy peak cap
        apex_z = max_z + 1.8
        apex = (sx + 2.0 * math.sin(seed), sy + 2.0 * math.cos(seed), apex_z)
        top_r = rings[-1]
        for k in range(n_rad):
            nk = (k + 1) % n_rad
            add_poly(bm_terr, [top_r[k], top_r[nk], apex], color=(0.24, 0.28, 0.20, 1.0))
        # Update ONLY coastal rock collider to match sculpted basalt stack bounds
        colliders.append({
            "name": sname, "category": "sea_stack",
            "x_min": round(min_x, 2), "z_min": round(-max_y, 2),
            "x_max": round(max_x, 2), "z_max": round(-min_y, 2),
            "y_min": OCEAN_Z, "y_max": round(apex_z, 2), "height": round(apex_z - OCEAN_Z, 2),
        })

    colliders.extend([
        {"name": "Cliff_Wall_WestFace", "category": "cliff_wall", "x_min": -955.0, "z_min": -240.0, "x_max": -855.0, "z_max": 180.0, "y_min": OCEAN_Z, "y_max": 0.0, "height": 48.0},
        {"name": "Promontory_Lighthouse_Rock", "category": "cliff_wall", "x_min": -1130.0, "z_min": 180.0, "x_max": -910.0, "z_max": 400.0, "y_min": OCEAN_Z, "y_max": -12.0, "height": 36.0},
        {"name": "Ridge_North_ValleyFlank", "category": "mountain_ridge", "x_min": -200.0, "z_min": -2800.0, "x_max": 4600.0, "z_max": -450.0, "y_min": 0.0, "y_max": 278.0, "height": 278.0},
        {"name": "Ridge_South_ValleyFlank", "category": "mountain_ridge", "x_min": -200.0, "z_min": 450.0, "x_max": 4600.0, "z_max": 2800.0, "y_min": 0.0, "y_max": 278.0, "height": 278.0},
    ])

    # 2) Runway 09/27 (strictly Z = 0.105 m) + Gravel Shoulders + Edge/Threshold/PAPI/Windsock
    bm_rwy, bm_ledge, bm_lsig, bm_rstr = new_bm(), new_bm(), new_bm(), new_bm()
    hw = RWY_WID * 0.5
    def add_strip(x0, x1, v0, v1, rev=False):
        pts = [(x0, -hw, RWY_Z_TOP), (x1, -hw, RWY_Z_TOP), (x1, +hw, RWY_Z_TOP), (x0, +hw, RWY_Z_TOP)]
        uvs = [(0.0, v1), (0.0, v0), (1.0, v0), (1.0, v1)] if rev else [(1.0, v0), (1.0, v1), (0.0, v1), (0.0, v0)]
        add_poly(bm_rwy, pts, uvs)
    add_strip(-800.0, -720.0, 0.21, 0.408, False)
    add_strip(-720.0, -560.0, 0.422, 0.700, False)
    for k in range(20):
        add_strip(-560.0 + k*56.0, -504.0 + k*56.0, 0.015, 0.195, False)
    add_strip(+560.0, +720.0, 0.722, 0.995, True)
    add_strip(+720.0, +800.0, 0.21, 0.408, True)

    gravel = (0.34, 0.33, 0.30, 1.0)
    add_box(bm_terr, 0.0, -(hw + SHOULDER_W*0.5), 0.0, RWY_LEN + 40.0, SHOULDER_W, SHOULDER_Z, color=gravel, cap_bottom=False)
    add_box(bm_terr, 0.0, +(hw + SHOULDER_W*0.5), 0.0, RWY_LEN + 40.0, SHOULDER_W, SHOULDER_Z, color=gravel, cap_bottom=False)
    add_box(bm_terr, -810.0, 0.0, 0.0, 20.0, RWY_WID, SHOULDER_Z, color=gravel, cap_bottom=False)
    add_box(bm_terr, +810.0, 0.0, 0.0, 20.0, RWY_WID, SHOULDER_Z, color=gravel, cap_bottom=False)

    for lx in range(-780, 781, 60):
        for sy in (-16.5, +16.5):
            add_cylinder(bm_rstr, float(lx), sy, SHOULDER_Z, 0.20, 0.16, 0.30, 6, tile="papi_yellow")
            add_cylinder(bm_ledge, float(lx), sy, SHOULDER_Z + 0.30, 0.36, 0.24, 0.44, 8)
    for tx in (-720.0, +720.0):
        for ty in (-14.0, -10.5, -7.0, -3.5, +3.5, +7.0, +10.5, +14.0):
            add_box(bm_lsig, tx, ty, RWY_Z_TOP, 0.64, 0.64, 0.34, custom_uv=UV_GREEN, cap_bottom=False)
    for ex in (-800.0, +800.0):
        for ey in (-13.0, -8.5, -4.0, +4.0, +8.5, +13.0):
            add_box(bm_lsig, ex, ey, RWY_Z_TOP, 0.64, 0.64, 0.34, custom_uv=UV_RED, cap_bottom=False)
    for idx_p in range(4):
        py = -28.0 - idx_p * 6.5
        add_box(bm_rstr, -650.0, py, 0.0, 1.35, 1.55, 0.58, tile="papi_yellow", cap_bottom=False)
        add_box(bm_rstr, -650.68, py, 0.14, 0.12, 1.25, 0.34, tile="dark_steel")
        if idx_p < 2: add_box(bm_lsig, -650.76, py, 0.18, 0.08, 0.96, 0.26, custom_uv=UV_RED)
        else:         add_box(bm_ledge, -650.76, py, 0.18, 0.08, 0.96, 0.26)
    for wx, wy in [(-260.0, -42.0), (218.0, 48.0)]:
        add_cylinder(bm_rstr, wx, wy, 0.0, 0.12, 0.08, 6.2, 8, tile="tower_stucco")
        c0 = [(wx + 0.42*math.cos(2*math.pi*i/10), wy - 0.35, 6.0 + 0.42*math.sin(2*math.pi*i/10)) for i in range(10)]
        c1 = [(wx + 0.16*math.cos(2*math.pi*i/10), wy - 3.05, 5.75 + 0.16*math.sin(2*math.pi*i/10)) for i in range(10)]
        u0, v0, u1, v1 = struct_uv_rect("windsock")
        for i in range(10):
            ni = (i + 1) % 10
            add_poly(bm_rstr, [c0[i], c0[ni], c1[ni], c1[i]], [(u0, v0), (u0, v1), (u1, v1), (u1, v0)])
        add_cylinder(bm_lsig, wx, wy, 6.2, 0.12, 0.09, 0.22, 8, custom_uv=UV_RED)

    # 3) Apron, Terminal Lodge, 2 Arched Hangars, 18 m ATC Tower, Fuel Island, Guardrail, Lighthouse & Harbor
    bm_conc, bm_str, bm_gls, bm_atc, bm_beac = new_bm(), new_bm(), new_bm(), new_bm(), new_bm()
    add_box(bm_conc, 0.0, 110.0, 0.0, 480.0, 130.0, APRON_Z, cap_bottom=False)
    for tx in (-180.0, +180.0):
        add_box(bm_conc, tx, 30.0, 0.0, 16.0, 30.0, 0.085, cap_bottom=False)

    # Terminal Lodge
    lx, ly = 0.0, 148.0
    add_box(bm_conc, lx, ly, APRON_Z, 42.0, 22.0, 0.35, cap_bottom=False)
    add_box(bm_str, lx, ly, 0.43, 38.0, 18.0, 5.2, tile="timber_wall", cap_bottom=False)
    add_box(bm_atc, lx, ly - 8.65, 1.1, 31.0, 0.3, 3.6)
    add_box(bm_gls, lx, ly - 9.04, 0.9, 32.0, 0.14, 4.0)
    add_poly(bm_str, [(lx-21.0, ly-11.5, 5.5), (lx+21.0, ly-11.5, 5.5), (lx+21.0, ly, 8.4), (lx-21.0, ly, 8.4)], _tile_uv("dark_steel"))
    add_poly(bm_str, [(lx+21.0, ly+11.5, 5.5), (lx-21.0, ly+11.5, 5.5), (lx-21.0, ly, 8.4), (lx+21.0, ly, 8.4)], _tile_uv("dark_steel"))
    for cx_p in (-16.0, -8.0, 0.0, 8.0, 16.0):
        add_cylinder(bm_str, cx_p, ly - 10.6, 0.43, 0.18, 0.18, 5.1, 6, tile="dark_steel")
    colliders.append({"name": "Terminal_Regional_Lodge", "category": "building", "x_min": -21.0, "z_min": -160.0, "x_max": 21.0, "z_max": -136.0, "y_min": 0.0, "y_max": 8.5, "height": 8.5})

    # 2 Arched Hangars
    for h_idx, hx in enumerate((-145.0, +145.0), start=1):
        hy, hw_h, hd_h, wall_h, arch_h = 142.0, 32.0, 26.0, 5.8, 4.8
        add_box(bm_str, hx - hw_h*0.5 + 0.35, hy, APRON_Z, 0.7, hd_h, wall_h, tile="corrugated", cap_bottom=False)
        add_box(bm_str, hx + hw_h*0.5 - 0.35, hy, APRON_Z, 0.7, hd_h, wall_h, tile="corrugated", cap_bottom=False)
        add_box(bm_str, hx, hy + hd_h*0.5 - 0.35, APRON_Z, hw_h, 0.7, wall_h, tile="corrugated", cap_bottom=False)
        add_box(bm_str, hx, hy - hd_h*0.5 + 0.6, APRON_Z, hw_h - 2.4, 0.45, wall_h - 0.4, tile="dark_steel", cap_bottom=False)
        ax_pts = [hx + (hw_h*0.52)*math.cos(math.pi*(1.0 - i/12.0)) for i in range(13)]
        az_pts = [APRON_Z + wall_h + arch_h*math.sin(math.pi*(1.0 - i/12.0)) for i in range(13)]
        y0_h, y1_h = hy - hd_h*0.52, hy + hd_h*0.52
        for i in range(12):
            add_poly(bm_str, [(ax_pts[i], y0_h, az_pts[i]), (ax_pts[i+1], y0_h, az_pts[i+1]), (ax_pts[i+1], y1_h, az_pts[i+1]), (ax_pts[i], y1_h, az_pts[i])], _tile_uv("corrugated"))
        add_poly(bm_str, [(ax_pts[i], y0_h, az_pts[i]) for i in range(12, -1, -1)])
        add_poly(bm_str, [(ax_pts[i], y1_h, az_pts[i]) for i in range(13)])
        add_box(bm_atc, hx, y0_h - 0.15, wall_h + 0.2, 12.0, 0.25, 0.30)
        colliders.append({"name": f"Hangar_Arched_{h_idx}", "category": "hangar", "x_min": hx-17.0, "z_min": -(hy+14.0), "x_max": hx+17.0, "z_max": -(hy-14.0), "y_min": 0.0, "y_max": round(wall_h+arch_h+0.1, 2), "height": round(wall_h+arch_h+0.1, 2)})

    # 18 m ATC Control Tower
    tx, ty = -65.0, 150.0
    add_box(bm_str, tx, ty, APRON_Z, 7.6, 7.6, 3.8, tile="tower_stucco", cap_bottom=False)
    add_cylinder(bm_str, tx, ty, 3.88, 3.2, 2.5, 9.2, 8, tile="tower_stucco")
    add_cylinder(bm_str, tx, ty, 13.08, 2.5, 4.2, 0.9, 8, tile="dark_steel")
    add_cylinder(bm_atc, tx, ty, 13.98, 3.4, 3.9, 2.1, 8)
    add_cylinder(bm_gls, tx, ty, 13.98, 4.1, 4.65, 2.2, 8, cap_top=False)
    add_cylinder(bm_str, tx, ty, 16.18, 4.85, 4.3, 0.65, 8, tile="dark_steel")
    add_cylinder(bm_str, tx, ty, 16.83, 0.16, 0.08, 1.17, 6, tile="dark_steel")
    colliders.append({"name": "ATC_Control_Tower_18m", "category": "tower", "x_min": tx-5.0, "z_min": -(ty+5.0), "x_max": tx+5.0, "z_max": -(ty-5.0), "y_min": 0.0, "y_max": 18.0, "height": 18.0})

    # Fuel Pump Island
    fx, fy = 72.0, 118.0
    add_box(bm_conc, fx, fy, APRON_Z, 18.0, 8.5, 0.28, cap_bottom=False)
    for dy_t in (-2.0, +2.0): add_box(bm_str, fx + 4.5, fy + dy_t, 0.55, 6.2, 1.8, 1.8, tile="tower_stucco")
    add_box(bm_str, fx - 4.2, fy, 4.6, 8.5, 7.2, 0.45, tile="dark_steel")
    add_box(bm_atc, fx - 4.2, fy, 4.50, 6.5, 4.0, 0.10)
    for sx in (-7.2, -1.2):
        for sy in (-2.6, +2.6): add_cylinder(bm_str, fx + sx, fy + sy, 0.36, 0.16, 0.16, 4.3, 6, tile="papi_yellow")
    colliders.append({"name": "Fuel_Pump_Island", "category": "building", "x_min": fx-9.0, "z_min": -(fy+4.5), "x_max": fx+9.0, "z_max": -(fy-4.5), "y_min": 0.0, "y_max": 5.1, "height": 5.1})

    # Cliff-Edge Guardrail
    for y0_g, y1_g in [(-145.0, -38.0), (+38.0, +218.0)]:
        add_strut(bm_str, (-855.0, y0_g, 0.95), (-855.0, y1_g, 0.95), 0.06, tile="papi_yellow")
        add_strut(bm_str, (-855.0, y0_g, 0.50), (-855.0, y1_g, 0.50), 0.05, tile="dark_steel")
        py = y0_g
        while py <= y1_g + 0.1:
            add_cylinder(bm_str, -855.0, py, 0.0, 0.08, 0.07, 1.05, 6, tile="dark_steel")
            py += 12.0

    # Coastal Lighthouse at (-1020, -290, Z_base=-12.0) — smooth tower + hemispherical cupola dome + gallery rails
    lhx, lhy, lhz = -1020.0, -290.0, -12.0
    add_cylinder(bm_conc, lhx, lhy, lhz - 2.0, 8.5, 7.6, 3.2, 24, cap_top=True)
    add_cylinder(bm_str, lhx, lhy, lhz + 1.2, 5.2, 3.1, 21.0, 28, tile="lighthouse")
    add_cylinder(bm_str, lhx, lhy, lhz + 22.2, 3.2, 4.1, 0.8, 24, tile="dark_steel")
    for rk in range(12):
        ang = 2.0 * math.pi * rk / 12.0
        add_cylinder(bm_str, lhx + 3.95 * math.cos(ang), lhy + 3.95 * math.sin(ang), lhz + 23.0, 0.08, 0.08, 1.05, 6, tile="dark_steel")
    add_cylinder(bm_beac, lhx, lhy, lhz + 23.2, 1.6, 1.6, 2.4, 20)
    add_cylinder(bm_gls, lhx, lhy, lhz + 23.0, 2.8, 2.8, 2.8, 24, cap_top=False)
    # Smooth curved hemispherical cupola dome (replaces faceted cone)
    dome_segs, dome_rings = 24, 6
    uv_ds = _tile_uv("dark_steel")
    d_base_z = lhz + 25.8
    d_prev = [(lhx + 3.1 * math.cos(2*math.pi*k/dome_segs), lhy + 3.1 * math.sin(2*math.pi*k/dome_segs), d_base_z) for k in range(dome_segs)]
    for ri in range(1, dome_rings + 1):
        phi = (math.pi * 0.5) * (ri / float(dome_rings))
        rr = max(0.15, 3.1 * math.cos(phi))
        zz = d_base_z + 2.65 * math.sin(phi)
        d_cur = [(lhx + rr * math.cos(2*math.pi*k/dome_segs), lhy + rr * math.sin(2*math.pi*k/dome_segs), zz) for k in range(dome_segs)]
        for k in range(dome_segs):
            nk = (k + 1) % dome_segs
            add_poly(bm_str, [d_prev[k], d_prev[nk], d_cur[nk], d_cur[k]], uv_ds)
        d_prev = d_cur
    add_cylinder(bm_str, lhx, lhy, lhz + 28.4, 0.14, 0.05, 1.4, 8, tile="dark_steel")
    add_box(bm_str, lhx + 12.0, lhy - 4.0, lhz, 10.5, 7.5, 4.2, tile="tower_stucco", cap_bottom=False)
    add_box(bm_str, lhx + 12.0, lhy - 4.0, lhz + 4.2, 11.4, 8.4, 1.2, tile="dark_steel")
    add_box(bm_atc, lhx + 12.0, lhy - 7.80, lhz + 1.4, 5.0, 0.12, 1.6)
    colliders.append({"name": "Lighthouse_Coastal_Beacon", "category": "lighthouse", "x_min": lhx-8.5, "z_min": -(lhy+8.5), "x_max": lhx+18.0, "z_max": -(lhy-8.5), "y_min": lhz, "y_max": round(lhz+29.8, 2), "height": 29.8})

    # Fishing Pier & Harbor at (-1250, +380, Z=-48.0)
    px, py, pz = -1250.0, 380.0, OCEAN_Z
    add_box(bm_conc, px + 95.0, py, pz - 4.0, 52.0, 74.0, 6.2, cap_bottom=False)
    add_box(bm_str, px + 18.0, py, pz + 1.65, 105.0, 11.5, 0.45, tile="pier_wood")
    add_box(bm_str, px - 28.0, py - 24.0, pz + 1.65, 10.0, 48.0, 0.45, tile="pier_wood")
    for pil_x in range(int(px - 30), int(px + 66), 12):
        for pil_y in (py - 4.8, py + 4.8): add_cylinder(bm_str, float(pil_x), pil_y, pz - 5.0, 0.35, 0.32, 7.6, 6, tile="pier_wood")
    add_box(bm_str, px + 102.0, py - 18.0, pz + 2.2, 16.0, 11.0, 5.2, tile="timber_wall", cap_bottom=False)
    add_box(bm_str, px + 102.0, py - 18.0, pz + 7.4, 17.2, 12.2, 1.4, tile="dark_steel")
    add_box(bm_str, px + 104.0, py + 16.0, pz + 2.2, 14.0, 10.0, 4.8, tile="corrugated", cap_bottom=False)
    for lamp_x in (px - 26.0, px + 12.0, px + 48.0, px + 76.0):
        add_cylinder(bm_str, lamp_x, py + 5.0, pz + 2.0, 0.12, 0.08, 4.8, 6, tile="dark_steel")
        add_box(bm_atc, lamp_x, py + 4.6, pz + 6.7, 0.55, 0.45, 0.25)
    for bx, by in [(px - 12.0, py + 11.5), (px + 18.0, py + 11.5), (px - 17.0, py - 22.0)]:
        add_box(bm_str, bx, by, pz - 0.3, 12.0, 4.2, 1.6, tile="tower_stucco")
        add_box(bm_str, bx + 1.5, by, pz + 1.3, 4.2, 3.0, 2.2, tile="tower_stucco")
        add_box(bm_gls, bx + 1.5, by, pz + 2.2, 4.28, 3.08, 0.95)
    colliders.append({"name": "Harbor_Fishing_Pier", "category": "harbor", "x_min": px-36.0, "z_min": -(py+42.0), "x_max": px+122.0, "z_max": -(py-50.0), "y_min": OCEAN_Z, "y_max": round(OCEAN_Z+8.8, 2), "height": 8.8})

    # 4) Separate 24 km x 24 km Ocean Plane strictly at Z = -48.0 m
    bm_oc = new_bm()
    hs, step = OCEAN_SIZE * 0.5, OCEAN_SIZE / 16.0
    for j in range(16):
        for i in range(16):
            x0, x1, y0, y1 = -hs + i*step, -hs + (i+1)*step, -hs + j*step, -hs + (j+1)*step
            add_poly(bm_oc, [(x0, y0, OCEAN_Z), (x1, y0, OCEAN_Z), (x1, y1, OCEAN_Z), (x0, y1, OCEAN_Z)], [(i*4.0, j*4.0), ((i+1)*4.0, j*4.0), ((i+1)*4.0, (j+1)*4.0), (i*4.0, (j+1)*4.0)])

    objs = [
        commit_bm(bm_terr,  "Terrain_Cliff_Valley",           mats["terrain"],    45.0, weld_smooth=True),
        commit_bm(bm_rwy,   "Runway_09_27_Surface",           mats["runway"],     30.0),
        commit_bm(bm_conc,  "Apron_Concrete_And_Pads",        mats["concrete"],   16.0),
        commit_bm(bm_str,   "Airfield_Structures_And_Landmarks", mats["structures"], 8.0),
        commit_bm(bm_rstr,  "Runway_PAPI_Windsock",           mats["structures"],  6.0),
        commit_bm(bm_gls,   "Airfield_Glass_Curtain",         mats["glass"],       8.0),
        commit_bm(bm_oc,    "Water_Ocean_Coastal",            mats["ocean"],     120.0),
        commit_bm(bm_ledge, "Lights_Runway_Edge",             mats["lights_edge"], 4.0),
        commit_bm(bm_lsig,  "Lights_Runway_Threshold",        mats["lights_sig"],  4.0),
        commit_bm(bm_atc,   "Lights_ATC_Cab",                 mats["lights_atc"],  6.0),
        commit_bm(bm_beac,  "Lights_Beacon_White",            mats["lights_beac"], 4.0),
    ]
    return objs, colliders


# ==============================================================================
# 6. SELF-AUDIT, SPECS.JSON & UNCOMPRESSED GLB EXPORT
# ==============================================================================
def verify_glb_no_draco(glb_path: Path) -> None:
    data = glb_path.read_bytes()
    magic, ver, _ = struct.unpack_from("<4sII", data, 0)
    assert magic == b"glTF" and ver == 2
    clen, ctype = struct.unpack_from("<I4s", data, 12)
    assert ctype == b"JSON"
    gj = json.loads(data[20:20 + clen].decode("utf-8"))
    assert "KHR_draco_mesh_compression" not in gj.get("extensionsUsed", [])
    assert "KHR_draco_mesh_compression" not in gj.get("extensionsRequired", [])


def export_uncompressed_glb(glb_path: Path) -> None:
    glb_path.parent.mkdir(parents=True, exist_ok=True)
    valid_props = set(bpy.ops.export_scene.gltf.get_rna_type().properties.keys())
    kwargs = {
        "filepath": str(glb_path), "export_format": "GLB", "export_yup": True, "export_apply": True,
        "export_materials": "EXPORT", "export_image_format": "AUTO", "export_normals": True,
        "export_texcoords": True, "export_attributes": True, "export_tangents": False,
        "export_draco_mesh_compression_enable": False,
    }
    bpy.ops.export_scene.gltf(**{k: v for k, v in kwargs.items() if k in valid_props})


def run_self_audit(objects, glb_path: Path) -> None:
    total_tris = fw_viol = fe_viol = 0
    rwy_err = oc_err = 0.0
    for obj in objects:
        if obj.type != "MESH": continue
        mesh = obj.data
        mesh.calc_loop_triangles()
        total_tris += len(mesh.loop_triangles)
        mw = obj.matrix_world
        for v in mesh.vertices:
            co = mw @ v.co
            if obj.name == "Runway_09_27_Surface": rwy_err = max(rwy_err, abs(co.z - RWY_Z_TOP))
            elif obj.name == "Water_Ocean_Coastal": oc_err = max(oc_err, abs(co.z - OCEAN_Z))
            else:
                if co.x < -820.0 and abs(co.y) < (90.0 + 0.12 * (-800.0 - co.x)):
                    if co.z > 0.025 * (-800.0 - co.x) + 1e-3: fw_viol += 1
                if co.x > 820.0 and abs(co.y) < (90.0 + 0.12 * (co.x - 800.0)):
                    if co.z > 0.025 * (co.x - 800.0) + 1e-3: fe_viol += 1

    mat_count = len(bpy.data.materials)
    bump_nodes = sum(1 for m in bpy.data.materials if m.use_nodes for n in m.node_tree.nodes if n.type == "BUMP")
    trans_glass = sum(1 for m in bpy.data.materials if m.use_nodes for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED" and "Transmission Weight" in n.inputs and n.inputs["Transmission Weight"].default_value > 1e-4)
    glb_mb = glb_path.stat().st_size / (1024.0 * 1024.0)
    verify_glb_no_draco(glb_path)

    print("\n" + "=" * 74)
    print("SELF-AUDIT REPORT — Challenge_Strip_v1")
    print("=" * 74)
    print(f"Runway Z_top Error : {rwy_err:.6f} m (target 0.105 m)")
    print(f"Ocean Z Error      : {oc_err:.6f} m (target -48.0 m)")
    print(f"Funnel Violations  : Rwy09_West={fw_viol} | Rwy27_East={fe_viol}")
    print(f"Triangles / Mats   : {total_tris:,} / {MAX_TRIANGLES:,} tris | {mat_count} / {MAX_MATERIALS} mats (Bump={bump_nodes}, Transm={trans_glass})")
    print(f"GLB File Size      : {glb_mb:.3f} MB / {MAX_GLB_MB:.2f} MB (Draco OFF verified)")
    print("=" * 74 + "\n")

    assert rwy_err < 1e-4 and oc_err < 1e-4 and fw_viol == 0 and fe_viol == 0
    assert total_tris <= MAX_TRIANGLES and mat_count <= MAX_MATERIALS and bump_nodes == 0 and trans_glass == 0 and glb_mb <= MAX_GLB_MB


def write_specs(base_dir: Path) -> None:
    specs = {
        "airport_id": "Challenge_Strip_v1", "icao_placeholder": "SPCS",
        "datum_note": "Runway top strictly at Z_Blender = Y_Godot = +0.105 m; ocean at Z = -48.0 m for zero-hack JSBSim flat-Earth spawn.",
        "runway": {
            "designators": ["09", "27"], "length_m": RWY_LEN, "width_m": RWY_WID, "shoulder_width_m": SHOULDER_W,
            "center_godot": [0.0, RWY_Z_TOP, 0.0], "rwy09_threshold_godot": [-800.0, RWY_Z_TOP, 0.0],
            "rwy27_threshold_godot": [800.0, RWY_Z_TOP, 0.0], "papi_rwy09_godot": [-650.0, 0.0, 28.0],
        },
        "environment": {"ocean_elevation_m": OCEAN_Z, "ocean_span_m": [OCEAN_SIZE, OCEAN_SIZE], "ocean_mesh_name": "Water_Ocean_Coastal", "ocean_material_name": "Mat_Water_Ocean"},
        "landmarks": {"lighthouse_godot": [-1020.0, -12.0, 290.0], "fishing_harbor_godot": [-1250.0, OCEAN_Z, -380.0]},
    }
    (base_dir / "specs.json").write_text(json.dumps(specs, indent=2), encoding="utf-8")


def main() -> None:
    base_dir = parse_args()
    tex_dir, out_dir = base_dir / "textures", base_dir / "output"
    out_dir.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    images = generate_all_textures(tex_dir, np.random.default_rng(SEED))
    mats = create_materials(images)
    objs, colliders = build_all_geometry(mats)
    colliders.sort(key=lambda c: c["name"])
    (out_dir / "challenge_strip_colliders.json").write_text(json.dumps(colliders, indent=2), encoding="utf-8")
    write_specs(base_dir)
    glb_path = out_dir / "Challenge_Strip_v1.glb"
    export_uncompressed_glb(glb_path)
    run_self_audit(objs, glb_path)


if __name__ == "__main__":
    main()
