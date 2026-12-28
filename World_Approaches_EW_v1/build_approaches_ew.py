#!/usr/bin/env python3
"""
build_approaches_ew.py — Standalone deterministic Blender 5.2+/5.3.1+ generator
for SYNC-PILOT East & West Final-Approach Visual Corridors (World_Approaches_EW_v1).

Outputs (under BASE_DIR = C:\AI_Specialist\World_Approaches_EW_v1 by default):
  - textures/*.png                    (512x512 procedural RGBA & Normal maps on disk)
  - output/World_Approaches_EW_v1.glb (uncompressed glTF 2.0, Draco OFF, Y-up)
  - output/approaches_colliders.json  (Godot AABBs [name, x_min, z_min, x_max, z_max, height] for > 12 m)

Usage (headless):
  blender --background --python C:\AI_Specialist\World_Approaches_EW_v1\build_approaches_ew.py
"""

import argparse
import json
import math
import random
import struct
import sys
from pathlib import Path
from typing import Dict, List, Tuple

import bmesh
import bpy
import numpy as np

# ==============================================================================
# 1. DETERMINISTIC CONFIGURATION & HARD ICAO CONSTRAINTS
# ==============================================================================
SEED = 20260411
DEFAULT_BASE_DIR = Path(r"C:\AI_Specialist\World_Approaches_EW_v1")

RWY_Y = -240.0
RWY_THRESH_X = 1500.0
FENCE_X = 1750.0
FENCE_Y = 450.0
EW_HIGHWAY_Y = 920.0
EW_HIGHWAY_CLEAR_HALF = 35.0  # Keep [885, 955] clear of cross-highway

MAX_TRIANGLES = 90_000
MAX_MESH_NODES = 55
MAX_MATERIALS = 10
MAX_GLB_MB = 12.0

Z_ROAD = 0.04
Z_PLAZA = 0.05

# 3-Band Roof & Turf Atlas (Blender V-bottom convention with 16 px safe mip padding)
BAND_TERRACOTTA = (0.03, 0.30)
BAND_SLATE = (0.37, 0.63)
BAND_TURF = (0.70, 0.97)


def parse_args() -> Path:
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--out-dir", type=str, default=str(DEFAULT_BASE_DIR))
    args, _ = parser.parse_known_args(argv)
    return Path(args.out_dir)


def funnel_half_width(abs_x: float) -> float:
    return 150.0 + 0.15 * (abs_x - 1500.0)


def funnel_z_max(abs_x: float) -> float:
    return max(0.0, 0.02 * (abs_x - 1560.0))


def is_in_alsf_zone(x: float, y: float) -> bool:
    ax = abs(x)
    return (1500.0 <= ax <= 2100.0) and (abs(y - RWY_Y) < 180.0)


def safe_funnel_height_limit(x_min: float, x_max: float, y_min: float, y_max: float, requested_h: float, safety_margin: float = 3.5) -> float:
    min_abs_x = min(abs(x_min), abs(x_max))
    max_abs_x = max(abs(x_min), abs(x_max))
    w_max = funnel_half_width(max_abs_x)
    closest_dy = 0.0 if (y_min <= RWY_Y <= y_max) else min(abs(y_min - RWY_Y), abs(y_max - RWY_Y))
    if closest_dy < w_max + 2.0:
        return min(requested_h, max(0.0, funnel_z_max(min_abs_x) - safety_margin))
    return requested_h


# ==============================================================================
# 2. PROCEDURAL 512x512 TEXTURE GENERATOR (WRITTEN CLEANLY TO DISK)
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


def generate_all_textures(tex_dir: Path, rng: np.random.Generator) -> Dict[str, bpy.types.Image]:
    tex_dir.mkdir(parents=True, exist_ok=True)
    S = 512
    yy, xx = np.mgrid[0:S, 0:S]
    images: Dict[str, bpy.types.Image] = {}

    # 1) Concrete Panel Tangent-Space Normal Map
    base_n = _box_blur(rng.random((S, S), dtype=np.float32), passes=5)
    fine_n = _box_blur(rng.random((S, S), dtype=np.float32), passes=2) * 0.25
    panel_h = base_n * 0.75 + fine_n
    groove = ((xx % 128) < 3) | ((xx % 128) > 125) | ((yy % 128) < 3) | ((yy % 128) > 125)
    panel_h = _box_blur(np.where(groove, panel_h - 0.35, panel_h), passes=1)
    images["concrete_normal"] = _save_rgba_png(
        "Tex_Concrete_Normal", _height_to_normal_rgba(panel_h, 3.0),
        tex_dir / "tex_concrete_normal.png", non_color=True,
    )

    # 2) Asphalt Aggregate Tangent-Space Normal Map
    coarse_a = _box_blur(rng.random((S, S), dtype=np.float32), passes=4)
    med_a = _box_blur(rng.random((S, S), dtype=np.float32), passes=2)
    asphalt_h = coarse_a * 0.55 + med_a * 0.45 + 0.08 * np.sin((yy / S) * 4.0 * np.pi)
    images["asphalt_normal"] = _save_rgba_png(
        "Tex_Asphalt_Normal", _height_to_normal_rgba(asphalt_h, 4.0),
        tex_dir / "tex_asphalt_normal.png", non_color=True,
    )

    # 3) Suburban / Apartment Window-Grid Facade RGBA (muted architectural stone/taupe)
    fac = np.zeros((S, S, 4), dtype=np.float32)
    fcw, frh = S // 8, S // 6
    fcx, fry = xx % fcw, yy % frh
    fvar = rng.uniform(-0.018, 0.018, size=(6, 8)).astype(np.float32)[np.minimum(yy // frh, 5), xx // fcw]
    fac[..., 0] = np.clip(0.48 + fvar, 0.36, 0.58)
    fac[..., 1] = np.clip(0.46 + fvar, 0.35, 0.56)
    fac[..., 2] = np.clip(0.43 + fvar, 0.32, 0.53)
    fac[..., 3] = 1.0
    fac[fry < 6] = [0.36, 0.35, 0.33, 1.0]
    in_win = (fcx >= 10) & (fcx < fcw - 10) & (fry >= 19) & (fry < frh - 13)
    fac[in_win] = [0.08, 0.11, 0.16, 1.0]
    fac[(fcx >= 8) & (fcx < fcw - 8) & (fry >= 15) & (fry < 19)] = [0.56, 0.54, 0.51, 1.0]
    fac[in_win & (np.abs(fcx - fcw // 2) <= 1)] = [0.30, 0.32, 0.35, 1.0]
    images["suburban_facade"] = _save_rgba_png(
        "Tex_Suburban_Facade_RGBA", fac, tex_dir / "tex_suburban_facade_rgba.png", non_color=False,
    )

    # 4) 3-Band Roof & Turf Atlas RGBA (deeper weathered shingles & muted turf)
    atlas = np.zeros((S, S, 4), dtype=np.float32)
    atlas[..., 3] = 1.0
    noise_m = _box_blur(rng.random((S, S), dtype=np.float32), passes=2) * 0.05

    b0 = yy < 171
    tile_rib = 0.03 * np.sin((xx / 16.0) * 2.0 * np.pi)
    tile_row = np.where((yy % 24) < 3, -0.07, 0.0)
    atlas[..., 0] = np.where(b0, np.clip(0.39 + tile_rib + tile_row + noise_m, 0.22, 0.52), atlas[..., 0])
    atlas[..., 1] = np.where(b0, np.clip(0.22 + tile_rib * 0.5 + tile_row * 0.6 + noise_m * 0.5, 0.12, 0.32), atlas[..., 1])
    atlas[..., 2] = np.where(b0, np.clip(0.17 + tile_rib * 0.3 + tile_row * 0.5, 0.09, 0.26), atlas[..., 2])

    b1 = (yy >= 171) & (yy < 342)
    shingle_row = np.where((yy % 22) < 3, -0.05, 0.0)
    shingle_col = np.where(((xx + ((yy // 22) % 2) * 16) % 32) < 2, -0.04, 0.0)
    atlas[..., 0] = np.where(b1, np.clip(0.16 + shingle_row + shingle_col + noise_m, 0.09, 0.25), atlas[..., 0])
    atlas[..., 1] = np.where(b1, np.clip(0.17 + shingle_row + shingle_col + noise_m, 0.10, 0.26), atlas[..., 1])
    atlas[..., 2] = np.where(b1, np.clip(0.19 + shingle_row + shingle_col + noise_m, 0.11, 0.29), atlas[..., 2])

    b2 = yy >= 342
    mow_stripe = np.where(((xx // 32) % 2) == 0, 0.025, -0.02)
    atlas[..., 0] = np.where(b2, np.clip(0.15 + mow_stripe * 0.5 + noise_m * 0.5, 0.09, 0.22), atlas[..., 0])
    atlas[..., 1] = np.where(b2, np.clip(0.26 + mow_stripe + noise_m * 0.6, 0.18, 0.36), atlas[..., 1])
    atlas[..., 2] = np.where(b2, np.clip(0.12 + mow_stripe * 0.4 + noise_m * 0.4, 0.07, 0.19), atlas[..., 2])

    images["roof_turf_atlas"] = _save_rgba_png(
        "Tex_Roof_Turf_Atlas_RGBA", atlas, tex_dir / "tex_roof_turf_atlas_rgba.png", non_color=False,
    )

    # 5) Dark-Blue Photovoltaic Solar Array Grid RGBA
    pv = np.zeros((S, S, 4), dtype=np.float32)
    cell_var = rng.uniform(-0.015, 0.015, size=(16, 8)).astype(np.float32)[yy // 32, xx // 64]
    pv[..., 0] = np.clip(0.035 + cell_var * 0.5, 0.02, 0.08)
    pv[..., 1] = np.clip(0.085 + cell_var * 0.8, 0.05, 0.15)
    pv[..., 2] = np.clip(0.215 + cell_var * 1.2, 0.13, 0.30)
    pv[..., 3] = 1.0
    busbar = ((xx % 32) < 2) | ((yy % 32) < 2)
    frame = ((xx % 128) < 4) | ((xx % 128) > 124) | ((yy % 128) < 4) | ((yy % 128) > 124)
    pv[busbar] = [0.16, 0.21, 0.30, 1.0]
    pv[frame] = [0.38, 0.41, 0.45, 1.0]
    images["solar_pv"] = _save_rgba_png(
        "Tex_Solar_PV_RGBA", pv, tex_dir / "tex_solar_pv_rgba.png", non_color=False,
    )

    # 6) Structured Floor-Aligned Night Window Cutout RGBA (no TV-static speckle)
    lit = np.zeros((S, S, 4), dtype=np.float32)
    lcw, lrh = S // 16, S // 16
    lcx, lry = xx % lcw, yy % lrh
    lx, ly = xx // lcw, yy // lrh
    on_grid = np.zeros((16, 16), dtype=bool)
    t_grid = np.zeros((16, 16), dtype=np.float32)
    b_grid = np.ones((16, 16), dtype=np.float32)
    for row in range(16):
        if row in (0, 15) or rng.random() < 0.32:
            continue
        col = int(rng.integers(0, 4))
        while col < 15:
            span = int(rng.integers(2, 5))
            if rng.random() < 0.46:
                warm = float(rng.random())
                bright = float(rng.uniform(0.55, 0.92))
                for c in range(col, min(16, col + span)):
                    on_grid[row, c] = True
                    t_grid[row, c] = warm
                    b_grid[row, c] = bright
            col += span + int(rng.integers(2, 5))
    on_mask = on_grid[ly, lx]
    t_map = t_grid[ly, lx]
    b_map = b_grid[ly, lx]
    active = (lcx >= 5) & (lcx < lcw - 5) & (lry >= 8) & (lry < lrh - 8) & on_mask
    lit[..., 0] = 0.04
    lit[..., 1] = 0.05
    lit[..., 2] = 0.07
    lit[..., 3] = 0.0
    r_c = np.where(t_map < 0.72, 1.00, 0.95)
    g_c = np.where(t_map < 0.72, 0.80, 0.90)
    b_c = np.where(t_map < 0.72, 0.46, 0.74)
    lit[..., 0] = np.where(active, r_c * b_map, lit[..., 0])
    lit[..., 1] = np.where(active, g_c * b_map, lit[..., 1])
    lit[..., 2] = np.where(active, b_c * b_map, lit[..., 2])
    lit[..., 3] = np.where(active, 0.94, 0.0)
    images["lights_windows"] = _save_rgba_png(
        "Tex_Lights_Windows_RGBA", lit, tex_dir / "tex_lights_windows_rgba.png", non_color=False,
    )

    return images


# ==============================================================================
# 3. SHARED MATERIALS (<= 10, ShaderNodeNormalMap ONLY, ALPHA-ONLY GLASS)
# ==============================================================================
def _set_bsdf_input(bsdf: bpy.types.Node, name: str, value) -> None:
    if name in bsdf.inputs:
        bsdf.inputs[name].default_value = value


def _configure_alpha_blend(mat: bpy.types.Material) -> None:
    if hasattr(mat, "surface_render_method"):
        mat.surface_render_method = "BLENDED"
    if hasattr(mat, "blend_method"):
        try:
            mat.blend_method = "BLEND"
        except Exception:
            pass


def _make_pbr_material(
    name: str,
    base_color: Tuple[float, float, float, float],
    metallic: float = 0.0,
    roughness: float = 0.5,
    color_img: bpy.types.Image = None,
    normal_img: bpy.types.Image = None,
    normal_strength: float = 0.55,
    use_alpha_from_img: bool = False,
    alpha_scalar: float = 1.0,
    emission_color: Tuple[float, float, float, float] = None,
    emission_strength: float = 0.0,
    emission_from_color_img: bool = False,
) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (400, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (80, 0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    _set_bsdf_input(bsdf, "Base Color", base_color)
    _set_bsdf_input(bsdf, "Metallic", metallic)
    _set_bsdf_input(bsdf, "Roughness", roughness)
    _set_bsdf_input(bsdf, "Specular IOR Level", 0.5)
    _set_bsdf_input(bsdf, "Transmission Weight", 0.0)
    _set_bsdf_input(bsdf, "Alpha", alpha_scalar)

    if color_img is not None:
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.location = (-360, 180)
        tex.image = color_img
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        if use_alpha_from_img:
            nt.links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
            _configure_alpha_blend(mat)
        if emission_from_color_img and emission_strength > 0.0:
            nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
            _set_bsdf_input(bsdf, "Emission Strength", emission_strength)

    if alpha_scalar < 0.999:
        _configure_alpha_blend(mat)

    if emission_color is not None and not emission_from_color_img:
        _set_bsdf_input(bsdf, "Emission Color", emission_color)
        _set_bsdf_input(bsdf, "Emission Strength", emission_strength)

    if normal_img is not None:
        ntex = nt.nodes.new("ShaderNodeTexImage")
        ntex.location = (-420, -180)
        ntex.image = normal_img
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.location = (-140, -180)
        nmap.inputs["Strength"].default_value = normal_strength
        nt.links.new(ntex.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def create_materials(images: Dict[str, bpy.types.Image]) -> Dict[str, bpy.types.Material]:
    mats = {
        "asphalt": _make_pbr_material("Mat_Asphalt_Road", (0.11, 0.115, 0.125, 1.0), 0.0, 0.80, normal_img=images["asphalt_normal"], normal_strength=0.65),
        "concrete": _make_pbr_material("Mat_Concrete_Industrial", (0.26, 0.255, 0.245, 1.0), 0.0, 0.82, normal_img=images["concrete_normal"], normal_strength=0.55),
        "facade": _make_pbr_material("Mat_Suburban_Facade", (0.48, 0.46, 0.43, 1.0), 0.04, 0.68, color_img=images["suburban_facade"], normal_img=images["concrete_normal"], normal_strength=0.35),
        "roof_turf": _make_pbr_material("Mat_Roof_Turf_Atlas", (0.35, 0.25, 0.20, 1.0), 0.0, 0.86, color_img=images["roof_turf_atlas"], normal_img=images["concrete_normal"], normal_strength=0.35),
        "solar": _make_pbr_material("Mat_Solar_PV", (0.04, 0.09, 0.22, 1.0), 0.28, 0.22, color_img=images["solar_pv"], normal_img=images["concrete_normal"], normal_strength=0.20),
        "water_glass": _make_pbr_material("Mat_Water_Glass", (0.09, 0.34, 0.42, 1.0), 0.18, 0.08, alpha_scalar=0.82),
        "lights_windows": _make_pbr_material("Lights_Approach_Windows", (0.95, 0.85, 0.65, 1.0), 0.0, 0.18, color_img=images["lights_windows"], use_alpha_from_img=True, emission_strength=2.2, emission_from_color_img=True),
        "lights_leds": _make_pbr_material("Lights_Road_LEDs", (1.0, 0.94, 0.82, 1.0), 0.0, 0.15, emission_color=(1.0, 0.92, 0.78, 1.0), emission_strength=5.5),
        "lights_stadium": _make_pbr_material("Lights_Stadium_Ring", (0.92, 0.97, 1.0, 1.0), 0.0, 0.12, emission_color=(0.90, 0.96, 1.0, 1.0), emission_strength=8.5),
        "lights_red": _make_pbr_material("Lights_Aviation_Red", (1.0, 0.04, 0.02, 1.0), 0.0, 0.10, emission_color=(1.0, 0.03, 0.01, 1.0), emission_strength=14.0),
    }
    assert len(mats) <= MAX_MATERIALS
    return mats


# ==============================================================================
# 4. BMESH BUCKET MANAGER & VERIFIED OUTWARD-CCW PRIMITIVES
# ==============================================================================
class ApproachMeshBank:
    def __init__(self, materials: Dict[str, bpy.types.Material]):
        self.materials = materials
        self.bms: Dict[Tuple[str, str], bmesh.types.BMesh] = {}
        self.uv_scales = {
            "asphalt": 12.0, "concrete": 12.0, "facade": 11.0, "roof_turf": 10.0,
            "solar": 8.0, "water_glass": 16.0, "lights_windows": 12.0,
            "lights_leds": 4.0, "lights_stadium": 8.0, "lights_red": 2.0,
        }
        self.colliders: List[List] = []

    def get_bm(self, bucket: str, mat_key: str) -> bmesh.types.BMesh:
        key = (bucket, mat_key)
        if key not in self.bms:
            bm = bmesh.new()
            bm.loops.layers.uv.verify()
            self.bms[key] = bm
        return self.bms[key]

    def add_collider_if_tall(self, name: str, x_min: float, y_min_b: float, x_max: float, y_max_b: float, height: float) -> None:
        if height <= 12.0:
            return
        z_min_g, z_max_g = -y_max_b, -y_min_b
        assert x_min < x_max and z_min_g < z_max_g
        self.colliders.append([
            name, round(float(x_min), 2), round(float(z_min_g), 2),
            round(float(x_max), 2), round(float(z_max_g), 2), round(float(height), 2),
        ])

    def finalize_to_scene(self) -> List[bpy.types.Object]:
        created: List[bpy.types.Object] = []
        col = bpy.context.scene.collection
        for (bucket, mat_key), bm in sorted(self.bms.items()):
            if len(bm.verts) == 0 or len(bm.faces) == 0:
                bm.free()
                continue
            bm.normal_update()
            # Apply triplanar box UVs only to faces that were not assigned explicit atlas/strip UVs
            uv_layer = bm.loops.layers.uv.verify()
            inv_s = 1.0 / self.uv_scales.get(mat_key, 12.0)
            for face in bm.faces:
                if face.tag:
                    continue
                n = face.normal
                ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
                for loop in face.loops:
                    co = loop.vert.co
                    if az >= ax and az >= ay:
                        u, v = co.x * inv_s, co.y * inv_s
                    elif ax >= ay:
                        u, v = co.y * inv_s, co.z * inv_s
                    else:
                        u, v = co.x * inv_s, co.z * inv_s
                    loop[uv_layer].uv = (u, v)

            mat = self.materials[mat_key]
            obj_name = f"{mat.name}_{bucket}" if mat_key.startswith("lights_") else f"{bucket}_{mat_key}"
            mesh = bpy.data.meshes.new(obj_name)
            bm.to_mesh(mesh)
            bm.free()
            mesh.materials.append(mat)
            mesh.update()
            obj = bpy.data.objects.new(obj_name, mesh)
            col.objects.link(obj)
            created.append(obj)
        return created


def _add_poly(bm: bmesh.types.BMesh, pts: List[Tuple[float, float, float]], custom_uvs: List[Tuple[float, float]] = None) -> None:
    verts = [bm.verts.new(p) for p in pts]
    face = bm.faces.new(verts)
    if custom_uvs is not None:
        uv_layer = bm.loops.layers.uv.verify()
        for loop, uv in zip(face.loops, custom_uvs):
            loop[uv_layer].uv = uv
        face.tag = True


def add_box(bm, cx, cy, z0, sx, sy, sz, cap_bottom=True, cap_top=True, top_band=None):
    hx, hy, z1 = sx * 0.5, sy * 0.5, z0 + sz
    v0 = (cx - hx, cy - hy, z0)
    v1 = (cx + hx, cy - hy, z0)
    v2 = (cx + hx, cy + hy, z0)
    v3 = (cx - hx, cy + hy, z0)
    v4 = (cx - hx, cy - hy, z1)
    v5 = (cx + hx, cy - hy, z1)
    v6 = (cx + hx, cy + hy, z1)
    v7 = (cx - hx, cy + hy, z1)
    uv = None
    if top_band is not None:
        vb0, vb1 = top_band
        u_rep = max(1.0, sx / 14.0)
        uv = [(0.0, vb0), (u_rep, vb0), (u_rep, vb1), (0.0, vb1)]
    for f in ([v0, v1, v5, v4], [v1, v2, v6, v5], [v2, v3, v7, v6], [v3, v0, v4, v7]):
        _add_poly(bm, f, uv)
    if cap_bottom:
        _add_poly(bm, [v3, v2, v1, v0], uv)
    if cap_top:
        _add_poly(bm, [v4, v5, v6, v7], uv)


def add_window_shell(bm, cx, cy, z0, sx, sy, sz, offset=0.09):
    hx, hy, z1 = sx * 0.5 + offset, sy * 0.5 + offset, z0 + sz
    v0 = (cx - hx, cy - hy, z0)
    v1 = (cx + hx, cy - hy, z0)
    v2 = (cx + hx, cy + hy, z0)
    v3 = (cx - hx, cy + hy, z0)
    v4 = (cx - hx, cy - hy, z1)
    v5 = (cx + hx, cy - hy, z1)
    v6 = (cx + hx, cy + hy, z1)
    v7 = (cx - hx, cy + hy, z1)
    for f in ([v0, v1, v5, v4], [v1, v2, v6, v5], [v2, v3, v7, v6], [v3, v0, v4, v7]):
        _add_poly(bm, f)


def add_pitched_house(bank, bucket, cx, cy, sx, sy, wall_h, roof_h, ridge_along_x, band, lit_windows):
    bm_wall = bank.get_bm(bucket, "facade")
    bm_roof = bank.get_bm(bucket, "roof_turf")
    hx, hy = sx * 0.5, sy * 0.5
    z0, z1, zr = Z_PLAZA, Z_PLAZA + wall_h, Z_PLAZA + wall_h + roof_h

    add_box(bm_wall, cx, cy, z0, sx, sy, wall_h, cap_bottom=False, cap_top=False)
    if lit_windows:
        add_window_shell(bank.get_bm(bucket, "lights_windows"), cx, cy, z0 + 1.0, sx, sy, max(1.2, wall_h - 2.0), offset=0.08)

    oh = 0.55
    vb0, vb1 = band
    if ridge_along_x:
        _add_poly(bm_wall, [(cx - hx, cy + hy, z1), (cx - hx, cy - hy, z1), (cx - hx, cy, zr)])
        _add_poly(bm_wall, [(cx + hx, cy - hy, z1), (cx + hx, cy + hy, z1), (cx + hx, cy, zr)])
        u_rep = max(1.0, (sx + 2*oh) / 8.0)
        uv_s = [(0.0, vb0), (u_rep, vb0), (u_rep, vb1), (0.0, vb1)]
        _add_poly(bm_roof, [(cx - hx - oh, cy - hy - oh, z1 - 0.15), (cx + hx + oh, cy - hy - oh, z1 - 0.15), (cx + hx + oh, cy, zr), (cx - hx - oh, cy, zr)], uv_s)
        _add_poly(bm_roof, [(cx + hx + oh, cy + hy + oh, z1 - 0.15), (cx - hx - oh, cy + hy + oh, z1 - 0.15), (cx - hx - oh, cy, zr), (cx + hx + oh, cy, zr)], uv_s)
    else:
        _add_poly(bm_wall, [(cx - hx, cy - hy, z1), (cx + hx, cy - hy, z1), (cx, cy - hy, zr)])
        _add_poly(bm_wall, [(cx + hx, cy + hy, z1), (cx - hx, cy + hy, z1), (cx, cy + hy, zr)])
        u_rep = max(1.0, (sy + 2*oh) / 8.0)
        uv_s = [(0.0, vb0), (u_rep, vb0), (u_rep, vb1), (0.0, vb1)]
        _add_poly(bm_roof, [(cx - hx - oh, cy + hy + oh, z1 - 0.15), (cx - hx - oh, cy - hy - oh, z1 - 0.15), (cx, cy - hy - oh, zr), (cx, cy + hy + oh, zr)], uv_s)
        _add_poly(bm_roof, [(cx + hx + oh, cy - hy - oh, z1 - 0.15), (cx + hx + oh, cy + hy + oh, z1 - 0.15), (cx, cy + hy + oh, zr), (cx, cy - hy - oh, zr)], uv_s)


def add_cylinder(bm, cx, cy, z0, r_bot, r_top, height, segs=12, cap_bottom=False, cap_top=True):
    z1 = z0 + height
    bot = [(cx + r_bot * math.cos(2*math.pi*i/segs), cy + r_bot * math.sin(2*math.pi*i/segs), z0) for i in range(segs)]
    top = [(cx + r_top * math.cos(2*math.pi*i/segs), cy + r_top * math.sin(2*math.pi*i/segs), z1) for i in range(segs)]
    for i in range(segs):
        ni = (i + 1) % segs
        _add_poly(bm, [bot[i], bot[ni], top[ni], top[i]])
    if cap_bottom:
        _add_poly(bm, list(reversed(bot)))
    if cap_top:
        _add_poly(bm, top)


def add_hollow_ring(bm, cx, cy, z0, z1, r_in, r_out, segs=24, r_in_top=None, r_out_top=None):
    r_in_top = r_in if r_in_top is None else r_in_top
    r_out_top = r_out if r_out_top is None else r_out_top
    ib, ob, it, ot = [], [], [], []
    for i in range(segs):
        a = 2.0 * math.pi * i / segs
        ca, sa = math.cos(a), math.sin(a)
        ib.append((cx + r_in * ca, cy + r_in * sa, z0))
        ob.append((cx + r_out * ca, cy + r_out * sa, z0))
        it.append((cx + r_in_top * ca, cy + r_in_top * sa, z1))
        ot.append((cx + r_out_top * ca, cy + r_out_top * sa, z1))
    for i in range(segs):
        ni = (i + 1) % segs
        _add_poly(bm, [ob[i], ob[ni], ot[ni], ot[i]])
        _add_poly(bm, [ib[ni], ib[i], it[i], it[ni]])
        _add_poly(bm, [ot[i], ot[ni], it[ni], it[i]])


def add_streetlamp(bank, bucket, x, y, z_base, arm_dy, pole_h=8.2):
    add_cylinder(bank.get_bm(bucket, "concrete"), x, y, z_base, 0.16, 0.10, pole_h, segs=6)
    add_box(bank.get_bm(bucket, "lights_leds"), x, y + arm_dy, z_base + pole_h - 0.15, 0.70, 1.05, 0.20)


def add_aviation_beacon(bank, bucket, x, y, z_top):
    add_cylinder(bank.get_bm(bucket, "lights_red"), x, y, z_top, 0.55, 0.38, 0.95, segs=8, cap_bottom=True, cap_top=True)


def add_split_ns_road(bm_road, bx, y_min, y_max, road_w, ew_roads):
    intervals = [(y_min, y_max)]
    for ew_y, ew_w in ew_roads:
        c0, c1 = ew_y - ew_w * 0.5, ew_y + ew_w * 0.5
        nxt = []
        for a, b in intervals:
            if b <= c0 or a >= c1:
                nxt.append((a, b))
            else:
                if a < c0:
                    nxt.append((a, c0))
                if b > c1:
                    nxt.append((c1, b))
        intervals = nxt
    for a, b in intervals:
        if b - a > 1.0:
            add_box(bm_road, bx, 0.5 * (a + b), 0.0, road_w, b - a, Z_ROAD, cap_bottom=False)


# ==============================================================================
# 5. WEST & EAST APPROACH CORRIDOR BUILDERS
# ==============================================================================
def build_west_arterials(bank: ApproachMeshBank) -> None:
    bucket = "W1_Arterials"
    bm_road = bank.get_bm(bucket, "asphalt")
    add_box(bm_road, -3900.0, -580.0, 0.0, 4200.0, 16.0, Z_ROAD, cap_bottom=False)
    add_box(bm_road, -3900.0, +100.0, 0.0, 4200.0, 16.0, Z_ROAD, cap_bottom=False)

    ew_cuts = [(-580.0, 16.0), (100.0, 16.0), (EW_HIGHWAY_Y, 30.0)]
    for cx_rd in (-3350.0, -4550.0, -5650.0):
        add_split_ns_road(bm_road, cx_rd, -1350.0, 1120.0, 14.0, ew_cuts)
    add_split_ns_road(bm_road, -2050.0, -1250.0, -440.0, 14.0, ew_cuts)
    add_split_ns_road(bm_road, -2050.0, -40.0, 860.0, 14.0, ew_cuts)

    for lx in range(-5940, -1820, 140):
        add_streetlamp(bank, bucket, float(lx), -589.2, Z_ROAD, +1.8, pole_h=8.2)
        add_streetlamp(bank, bucket, float(lx), +109.2, Z_ROAD, -1.8, pole_h=8.2)


def build_west_landmarks(bank: ApproachMeshBank) -> None:
    bucket = "W3_Landmarks"
    bm_conc = bank.get_bm(bucket, "concrete")
    bm_pv = bank.get_bm(bucket, "solar")
    bm_glass = bank.get_bm(bucket, "water_glass")
    bm_turf = bank.get_bm(bucket, "roof_turf")
    bm_led = bank.get_bm(bucket, "lights_leds")
    bm_road = bank.get_bm(bucket, "asphalt")
    bm_ring = bank.get_bm(bucket, "lights_stadium")

    # Solar Farm Patchwork (X in [-2800, -2150], Y in [-950, -560], 2.5 m tall)
    # Use dark compacted gravel/asphalt yard + dual-pitched dark-blue solar arrays so north & south approaches read dark PV rows, never a white slab
    add_box(bm_road, -2475.0, -755.0, 0.0, 650.0, 390.0, Z_ROAD, cap_bottom=False)
    for x0, x1 in [(-2785.0, -2490.0), (-2460.0, -2165.0)]:
        u_rep = (x1 - x0) / 12.0
        for y0, y1 in [(-938.0, -768.0), (-742.0, -574.0)]:
            y = y0 + 6.0
            while y <= y1 - 5.0:
                _add_poly(bm_pv, [(x0, y - 3.6, 0.95), (x1, y - 3.6, 0.95), (x1, y, 2.35), (x0, y, 2.35)],
                          [(0.0, 0.0), (u_rep, 0.0), (u_rep, 1.0), (0.0, 1.0)])
                _add_poly(bm_pv, [(x1, y + 3.6, 0.95), (x0, y + 3.6, 0.95), (x0, y, 2.35), (x1, y, 2.35)],
                          [(0.0, 0.0), (u_rep, 0.0), (u_rep, 1.0), (0.0, 1.0)])
                y += 11.2
    add_box(bm_conc, -2475.0, -755.0, Z_ROAD, 22.0, 14.0, 3.8, cap_bottom=False)
    add_box(bm_led, -2475.0, -755.0, 4.0, 18.0, 0.6, 0.25)

    # Distribution Hub / Warehouses (X in [-4200, -3400], Y in [+150, +650], 11-14 m)
    add_box(bm_road, -3800.0, 400.0, 0.0, 800.0, 490.0, Z_PLAZA, cap_bottom=False)
    for name, wx, wy, wsx, wsy, wh in [
        ("West_DistHub_W1", -4040.0, 265.0, 230.0, 130.0, 12.8),
        ("West_DistHub_W2", -3765.0, 265.0, 210.0, 130.0, 13.4),
        ("West_DistHub_W3", -3515.0, 265.0, 170.0, 130.0, 11.8),
        ("West_DistHub_N1", -4025.0, 520.0, 240.0, 145.0, 13.8),
        ("West_DistHub_N2", -3745.0, 520.0, 215.0, 145.0, 12.6),
        ("West_DistHub_N3", -3495.0, 520.0, 175.0, 145.0, 13.2),
    ]:
        wh = safe_funnel_height_limit(wx - wsx*0.5, wx + wsx*0.5, wy - wsy*0.5, wy + wsy*0.5, wh)
        add_box(bm_conc, wx, wy, Z_PLAZA, wsx, wsy, wh, cap_bottom=False, cap_top=False)
        add_box(bm_turf, wx, wy, Z_PLAZA + wh - 0.15, wsx + 0.2, wsy + 0.2, 0.15, cap_bottom=False, top_band=BAND_SLATE)
        add_box(bm_turf, wx, wy, Z_PLAZA + wh, wsx * 0.72, wsy * 0.24, 1.4, cap_bottom=False, top_band=BAND_SLATE)
        add_box(bm_glass, wx - wsx * 0.36, wy - wsy * 0.5 - 0.12, 3.2, wsx * 0.24, 0.22, 4.5)
        add_box(bm_led, wx + wsx * 0.10, wy - wsy * 0.5 - 0.35, 5.2, wsx * 0.62, 0.65, 0.30)
        bank.add_collider_if_tall(name, wx - wsx*0.5, wy - wsy*0.5, wx + wsx*0.5, wy + wsy*0.5, wh + 1.45)

    # Open Bowl Stadium / Arena Landmark (X=-3800, Y=-1150, R=110 m, H=24 m + Lights_Stadium_Ring)
    sx, sy = -3800.0, -1150.0
    add_cylinder(bm_conc, sx, sy, 0.0, 132.0, 132.0, Z_PLAZA, segs=32)
    add_box(bm_turf, sx, sy, Z_PLAZA, 108.0, 70.0, 0.06, cap_bottom=False, top_band=BAND_TURF)
    add_box(bm_conc, sx, sy, Z_PLAZA + 0.06, 1.0, 68.0, 0.03, cap_bottom=False)
    add_hollow_ring(bm_conc, sx, sy, Z_PLAZA, 8.5, 64.0, 110.0, segs=32, r_in_top=70.0, r_out_top=110.0)
    add_hollow_ring(bm_conc, sx, sy, 8.5, 16.5, 72.0, 110.0, segs=32, r_in_top=80.0, r_out_top=110.0)
    add_hollow_ring(bm_conc, sx, sy, 16.5, 22.8, 82.0, 110.0, segs=32, r_in_top=90.0, r_out_top=110.0)
    add_hollow_ring(bm_conc, sx, sy, 22.8, 24.0, 76.0, 112.0, segs=32)
    add_hollow_ring(bm_glass, sx, sy, 12.0, 22.4, 110.2, 110.7, segs=32)
    add_hollow_ring(bm_ring, sx, sy, 23.8, 24.6, 75.2, 78.5, segs=32)
    add_hollow_ring(bm_ring, sx, sy, 23.2, 24.0, 111.5, 112.6, segs=32)
    for ang_deg in (40.0, 140.0, 220.0, 320.0):
        a = math.radians(ang_deg)
        px, py = sx + 105.0 * math.cos(a), sy + 105.0 * math.sin(a)
        add_cylinder(bm_conc, px, py, 22.8, 1.4, 0.9, 7.2, segs=8)
        add_box(bm_ring, px, py, 28.8, 7.5, 3.0, 2.2)
        add_aviation_beacon(bank, bucket, px, py, 31.0)
    bank.add_collider_if_tall("West_OpenBowl_Stadium", sx - 112.0, sy - 112.0, sx + 112.0, sy + 112.0, 32.0)


def build_west_residential(bank: ApproachMeshBank, rng: random.Random) -> None:
    bucket = "W2_Residential"
    bm_road = bank.get_bm(bucket, "asphalt")
    bm_turf = bank.get_bm(bucket, "roof_turf")
    bm_conc = bank.get_bm(bucket, "concrete")

    # Local Park Plaza (-2600, +460)
    add_box(bm_turf, -2600.0, 460.0, 0.0, 240.0, 180.0, Z_PLAZA, cap_bottom=False, top_band=BAND_TURF)
    add_box(bm_conc, -2600.0, 460.0, Z_PLAZA, 240.0, 8.0, 0.03, cap_bottom=False)
    add_box(bm_conc, -2600.0, 460.0, Z_PLAZA, 8.0, 180.0, 0.03, cap_bottom=False)
    add_cylinder(bm_conc, -2600.0, 460.0, Z_PLAZA, 16.0, 16.0, 0.06, segs=16)

    clusters = [
        (-3260.0, -2800.0, 165.0, 815.0, 48.0, 44.0),
        (-2420.0, -1870.0, 165.0, 815.0, 48.0, 44.0),
        (-5520.0, -4640.0, 165.0, 815.0, 52.0, 48.0),
        (-4440.0, -3460.0, 695.0, 855.0, 52.0, 46.0),
        (-5480.0, -4320.0, 985.0, 1130.0, 54.0, 48.0),
        (-3260.0, -2860.0, -1340.0, -645.0, 48.0, 44.0),
        (-2110.0, -1860.0, -1240.0, -645.0, 48.0, 44.0),
        (-2760.0, -2180.0, -1380.0, -1010.0, 50.0, 46.0),
        (-5520.0, -4640.0, -1340.0, -645.0, 52.0, 48.0),
        (-4460.0, -4020.0, -940.0, -645.0, 52.0, 46.0),
    ]
    for cx0, cx1, cy0, cy1, stx, sty in clusters:
        ew_streets = []
        sy_rd = cy0 + sty
        while sy_rd < cy1 - 20.0:
            add_box(bm_road, 0.5*(cx0 + cx1), sy_rd, 0.0, cx1 - cx0, 9.0, Z_ROAD, cap_bottom=False)
            ew_streets.append((sy_rd, 9.0))
            sy_rd += sty * 2.0
        sx_rd = cx0 + stx * 2.0
        while sx_rd < cx1 - 20.0:
            add_split_ns_road(bm_road, sx_rd, cy0, cy1, 9.0, ew_streets)
            sx_rd += stx * 3.0

        y = cy0 + sty * 0.5
        while y <= cy1 - sty * 0.4:
            if any(abs(y - ey) < 15.0 for ey, _ in ew_streets):
                y += sty
                continue
            x = cx0 + stx * 0.5
            while x <= cx1 - stx * 0.4:
                if rng.random() < 0.14:
                    x += stx
                    continue
                hx = x + rng.uniform(-4.5, 4.5)
                hy = y + rng.uniform(-3.5, 3.5)
                if (-2735.0 <= hx <= -2465.0 and 355.0 <= hy <= 565.0) or abs(hy - EW_HIGHWAY_Y) < EW_HIGHWAY_CLEAR_HALF + 12.0 or is_in_alsf_zone(hx, hy):
                    x += stx
                    continue
                w, d = rng.uniform(13.0, 21.0), rng.uniform(11.0, 17.0)
                total_h = safe_funnel_height_limit(hx - w*0.5, hx + w*0.5, hy - d*0.5, hy + d*0.5, rng.uniform(6.0, 9.8))
                if total_h < 5.2:
                    x += stx
                    continue
                band = BAND_TERRACOTTA if (rng.random() < 0.58) else BAND_SLATE
                add_pitched_house(bank, bucket, hx, hy, w, d, total_h * 0.64, total_h * 0.36, w >= d, band, rng.random() < 0.55)
                x += stx
            y += sty


def build_east_arterials(bank: ApproachMeshBank) -> None:
    bucket = "E1_Arterials"
    bm_road = bank.get_bm(bucket, "asphalt")
    add_box(bm_road, +3900.0, -580.0, 0.0, 4200.0, 16.0, Z_ROAD, cap_bottom=False)
    add_box(bm_road, +3900.0, +100.0, 0.0, 4200.0, 16.0, Z_ROAD, cap_bottom=False)
    ew_cuts = [(-580.0, 16.0), (100.0, 16.0), (EW_HIGHWAY_Y, 30.0)]
    for cx_rd in (3350.0, 4880.0, 5650.0):
        add_split_ns_road(bm_road, cx_rd, -1250.0, 1180.0, 14.0, ew_cuts)
    add_split_ns_road(bm_road, 2050.0, -1120.0, -440.0, 14.0, ew_cuts)
    add_split_ns_road(bm_road, 2050.0, -40.0, 860.0, 14.0, ew_cuts)

    for lx in range(1860, 5980, 140):
        add_streetlamp(bank, bucket, float(lx), -589.2, Z_ROAD, +1.8, pole_h=8.2)
        add_streetlamp(bank, bucket, float(lx), +109.2, Z_ROAD, -1.8, pole_h=8.2)


def build_east_industrial(bank: ApproachMeshBank) -> None:
    bucket = "E2_Industrial"
    bm_conc = bank.get_bm(bucket, "concrete")
    bm_roof = bank.get_bm(bucket, "roof_turf")
    bm_glass = bank.get_bm(bucket, "water_glass")
    bm_road = bank.get_bm(bucket, "asphalt")
    bm_led = bank.get_bm(bucket, "lights_leds")

    add_box(bm_road, 2725.0, -825.0, 0.0, 1140.0, 16.0, Z_ROAD, cap_bottom=False)
    for sx_rd in (2440.0, 2730.0, 3020.0):
        add_split_ns_road(bm_road, sx_rd, -1045.0, -595.0, 14.0, [(-825.0, 16.0)])

    for name, hx, hy, hsx, hsy, hh in [
        ("East_CargoHall_01", 2295.0, -700.0, 185.0, 110.0, 10.8),
        ("East_CargoHall_02", 2585.0, -700.0, 195.0, 115.0, 11.6),
        ("East_CargoHall_03", 2875.0, -700.0, 195.0, 115.0, 12.8),
        ("East_CargoHall_04", 3165.0, -700.0, 185.0, 115.0, 13.6),
        ("East_CargoHall_05", 2295.0, -945.0, 195.0, 130.0, 12.4),
        ("East_CargoHall_06", 2585.0, -945.0, 200.0, 130.0, 13.2),
        ("East_CargoHall_07", 2875.0, -945.0, 200.0, 130.0, 13.8),
        ("East_CargoHall_08", 3165.0, -945.0, 190.0, 130.0, 11.4),
    ]:
        hh = safe_funnel_height_limit(hx - hsx*0.5, hx + hsx*0.5, hy - hsy*0.5, hy + hsy*0.5, hh)
        add_box(bm_road, hx, hy, 0.0, hsx + 24.0, hsy + 20.0, Z_PLAZA, cap_bottom=False)
        add_box(bm_conc, hx, hy, Z_PLAZA, hsx, hsy, hh, cap_bottom=False, cap_top=False)
        add_box(bm_roof, hx, hy, Z_PLAZA + hh - 0.15, hsx + 0.2, hsy + 0.2, 0.15, cap_bottom=False, top_band=BAND_SLATE)
        add_box(bm_roof, hx, hy, Z_PLAZA + hh, hsx * 0.68, hsy * 0.20, 1.2, cap_bottom=False, top_band=BAND_SLATE)
        add_box(bm_glass, hx - hsx * 0.30, hy + hsy * 0.5 + 0.12, 3.0, hsx * 0.25, 0.22, 4.2)
        add_box(bm_led, hx + hsx * 0.08, hy + hsy * 0.5 + 0.35, 5.0, hsx * 0.60, 0.65, 0.28)
        bank.add_collider_if_tall(name, hx - hsx*0.5, hy - hsy*0.5, hx + hsx*0.5, hy + hsy*0.5, hh + 1.25)


def build_east_apartments(bank: ApproachMeshBank, rng: random.Random) -> None:
    bucket = "E3_Apartments"
    bm_road = bank.get_bm(bucket, "asphalt")
    bm_turf = bank.get_bm(bucket, "roof_turf")
    bm_fac = bank.get_bm(bucket, "facade")
    bm_conc = bank.get_bm(bucket, "concrete")
    bm_win = bank.get_bm(bucket, "lights_windows")

    ew_apts = [380.0, 620.0, 845.0, 995.0]
    for by in ew_apts:
        add_box(bm_road, 3850.0, by, 0.0, 1860.0, 14.0, Z_ROAD, cap_bottom=False)
    ew_cuts = [(y, 14.0) for y in ew_apts] + [(EW_HIGHWAY_Y, 30.0)]
    for bx in (3120.0, 3560.0, 4000.0, 4440.0):
        add_split_ns_road(bm_road, bx, 180.0, 1150.0, 14.0, ew_cuts)
        for ly in (280.0, 500.0, 740.0, 1080.0):
            add_streetlamp(bank, bucket, bx + 8.0, ly, Z_ROAD, 0.0, pole_h=8.5)

    xs = [2990.0, 3260.0, 3440.0, 3720.0, 3880.0, 4160.0, 4320.0, 4620.0]
    ys = [275.0, 500.0, 735.0, 1080.0]
    idx = 0
    for gy in ys:
        for gx in xs:
            cx, cy = gx + rng.uniform(-16.0, 16.0), gy + rng.uniform(-12.0, 12.0)
            if abs(cy - EW_HIGHWAY_Y) < EW_HIGHWAY_CLEAR_HALF + 32.0:
                continue
            sx, sy = rng.uniform(52.0, 78.0), rng.uniform(44.0, 66.0)
            h = safe_funnel_height_limit(cx - sx*0.5, cx + sx*0.5, cy - sy*0.5, cy + sy*0.5, rng.uniform(12.8, 25.6), safety_margin=4.5)
            if h < 12.2:
                continue
            idx += 1
            add_box(bm_turf, cx, cy, 0.0, sx + 22.0, sy + 20.0, Z_PLAZA, cap_bottom=False, top_band=BAND_TURF)

            style = idx % 3
            if style == 0:
                w1, d1, w2, d2 = sx, sy * 0.42, sx * 0.42, sy
                add_box(bm_fac, cx, cy + sy*0.29, Z_PLAZA, w1, d1, h, cap_bottom=False)
                add_window_shell(bm_win, cx, cy + sy*0.29, 2.2, w1, d1, h - 3.6, offset=0.09)
                add_box(bm_conc, cx, cy + sy*0.29, Z_PLAZA + h, w1 + 0.5, d1 + 0.5, 0.9)
                h2 = h * 0.86
                add_box(bm_fac, cx - sx*0.29, cy, Z_PLAZA, w2, d2, h2, cap_bottom=False)
                add_window_shell(bm_win, cx - sx*0.29, cy, 2.2, w2, d2, h2 - 3.6, offset=0.09)
                add_box(bm_conc, cx - sx*0.29, cy, Z_PLAZA + h2, w2 + 0.5, d2 + 0.5, 0.9)
            elif style == 1:
                wd = sy * 0.34
                add_box(bm_fac, cx, cy - sy*0.32, Z_PLAZA, sx, wd, h, cap_bottom=False)
                add_window_shell(bm_win, cx, cy - sy*0.32, 2.2, sx, wd, h - 3.6, offset=0.09)
                add_box(bm_conc, cx, cy - sy*0.32, Z_PLAZA + h, sx + 0.5, wd + 0.5, 0.9)
                h2 = h * 0.90
                add_box(bm_fac, cx, cy + sy*0.32, Z_PLAZA, sx, wd, h2, cap_bottom=False)
                add_window_shell(bm_win, cx, cy + sy*0.32, 2.2, sx, wd, h2 - 3.6, offset=0.09)
                add_box(bm_conc, cx, cy + sy*0.32, Z_PLAZA + h2, sx + 0.5, wd + 0.5, 0.9)
            else:
                add_box(bm_fac, cx, cy + sy*0.30, Z_PLAZA, sx, sy*0.36, h, cap_bottom=False)
                add_window_shell(bm_win, cx, cy + sy*0.30, 2.2, sx, sy*0.36, h - 3.6, offset=0.09)
                add_box(bm_conc, cx, cy + sy*0.30, Z_PLAZA + h, sx + 0.5, sy*0.36 + 0.5, 0.9)
                h_w = h * 0.82
                for side in (-1.0, 1.0):
                    wx = cx + side * sx * 0.34
                    add_box(bm_fac, wx, cy - sy*0.08, Z_PLAZA, sx*0.30, sy*0.64, h_w, cap_bottom=False)
                    add_window_shell(bm_win, wx, cy - sy*0.08, 2.2, sx*0.30, sy*0.64, h_w - 3.4, offset=0.09)

            top_h = Z_PLAZA + h + 0.9
            if h >= 22.0:
                add_box(bm_conc, cx, cy + sy*0.25, top_h, 9.0, 7.0, 2.2)
                add_aviation_beacon(bank, bucket, cx, cy + sy*0.25, top_h + 2.2)
                top_h += 3.2
            bank.add_collider_if_tall(f"East_Apartment_{idx:02d}", cx - sx*0.5, cy - sy*0.5, cx + sx*0.5, cy + sy*0.5, top_h)


def build_east_landmarks(bank: ApproachMeshBank) -> None:
    bucket = "E4_Landmarks"
    bm_conc = bank.get_bm(bucket, "concrete")
    bm_water = bank.get_bm(bucket, "water_glass")
    bm_turf = bank.get_bm(bucket, "roof_turf")
    bm_road = bank.get_bm(bucket, "asphalt")
    bm_led = bank.get_bm(bucket, "lights_leds")

    # Circular Water-Treatment Clarifier Basins (X=+2550, Y=+320, low profile 3 m)
    wx, wy = 2550.0, 320.0
    add_box(bm_road, wx, wy, 0.0, 310.0, 210.0, Z_PLAZA, cap_bottom=False)
    for tx, ty, tr in [
        (wx - 72.0, wy - 42.0, 26.0), (wx - 4.0, wy - 42.0, 26.0),
        (wx - 72.0, wy + 42.0, 26.0), (wx - 4.0, wy + 42.0, 26.0),
        (wx + 62.0, wy - 36.0, 19.0), (wx + 62.0, wy + 36.0, 19.0),
    ]:
        add_hollow_ring(bm_conc, tx, ty, Z_PLAZA, 3.0, r_in=tr - 1.3, r_out=tr, segs=24)
        add_cylinder(bm_water, tx, ty, 0.10, tr - 1.25, tr - 1.25, 2.55, segs=24, cap_bottom=False, cap_top=True)
        add_cylinder(bm_conc, tx, ty, 0.10, 2.2, 2.0, 3.15, segs=10)
        add_box(bm_conc, tx + tr * 0.45, ty, 3.05, tr * 0.92, 1.8, 0.45)
    add_box(bm_conc, wx + 118.0, wy, Z_PLAZA, 36.0, 74.0, 6.5, cap_bottom=False)
    add_box(bm_led, wx + 100.0, wy, 5.2, 0.6, 62.0, 0.35)

    # Municipal Sports Complex (X=+4600, Y=-980)
    mx, my = 4600.0, -980.0
    add_box(bm_turf, mx, my, 0.0, 360.0, 260.0, Z_PLAZA, cap_bottom=False, top_band=BAND_TURF)
    add_box(bm_road, mx - 140.0, my, Z_PLAZA, 68.0, 185.0, 0.02, cap_bottom=False)
    add_box(bm_turf, mx - 18.0, my + 24.0, Z_PLAZA + 0.02, 134.0, 88.0, 0.03, cap_bottom=False, top_band=BAND_TERRACOTTA)
    add_box(bm_turf, mx - 18.0, my + 24.0, Z_PLAZA + 0.05, 108.0, 66.0, 0.03, cap_bottom=False, top_band=BAND_TURF)
    add_box(bm_conc, mx - 18.0, my + 78.0, Z_PLAZA, 92.0, 18.0, 8.5, cap_bottom=False)
    add_box(bm_conc, mx - 18.0, my + 74.0, 10.2, 96.0, 24.0, 1.1)
    for tc_i in range(4):
        add_box(bm_water, mx + 82.0 + (tc_i % 2) * 38.0, my + 12.0 + (tc_i // 2) * 52.0, Z_PLAZA + 0.02, 26.0, 42.0, 0.06, cap_bottom=False)
    add_box(bm_conc, mx + 100.0, my - 72.0, Z_PLAZA, 48.0, 34.0, 7.5, cap_bottom=False)
    for idx_p, (px, py) in enumerate([(mx - 86.0, my - 24.0), (mx + 50.0, my - 24.0), (mx - 86.0, my + 72.0), (mx + 50.0, my + 72.0)], start=1):
        add_cylinder(bm_conc, px, py, Z_PLAZA, 0.65, 0.40, 17.5, segs=6)
        add_box(bm_led, px, py, 17.2, 4.6, 1.8, 1.4)
        add_aviation_beacon(bank, bucket, px, py, 18.6)
        bank.add_collider_if_tall(f"East_Sports_Floodlight_{idx_p}", px - 2.5, py - 2.5, px + 2.5, py + 2.5, 19.6)


# ==============================================================================
# 6. STRICT ICAO OBSTACLE-FREE FUNNEL ASSERTION & GLB EXPORT
# ==============================================================================
def verify_glb_no_draco(glb_path: Path) -> None:
    data = glb_path.read_bytes()
    magic, version, _ = struct.unpack_from("<4sII", data, 0)
    assert magic == b"glTF" and version == 2
    chunk_len, chunk_type = struct.unpack_from("<I4s", data, 12)
    assert chunk_type == b"JSON"
    gltf_json = json.loads(data[20:20 + chunk_len].decode("utf-8"))
    assert "KHR_draco_mesh_compression" not in gltf_json.get("extensionsUsed", [])
    assert "KHR_draco_mesh_compression" not in gltf_json.get("extensionsRequired", [])


def export_uncompressed_glb(glb_path: Path) -> None:
    glb_path.parent.mkdir(parents=True, exist_ok=True)
    valid_props = set(bpy.ops.export_scene.gltf.get_rna_type().properties.keys())
    kwargs = {
        "filepath": str(glb_path),
        "export_format": "GLB",
        "export_yup": True,
        "export_apply": True,
        "export_materials": "EXPORT",
        "export_image_format": "AUTO",
        "export_normals": True,
        "export_texcoords": True,
        "export_tangents": False,
        "export_draco_mesh_compression_enable": False,
    }
    bpy.ops.export_scene.gltf(**{k: v for k, v in kwargs.items() if k in valid_props})


def run_self_audit(objects: List[bpy.types.Object], glb_path: Path, collider_path: Path) -> None:
    total_tris = 0
    min_x = min_y = min_z = float("inf")
    max_x = max_y = max_z = float("-inf")
    pad_viol = alsf_viol = funnel_viol = funnel_checked = 0
    worst_margin_m = float("inf")

    for obj in objects:
        if obj.type != "MESH":
            continue
        mesh = obj.data
        mesh.calc_loop_triangles()
        total_tris += len(mesh.loop_triangles)
        mw = obj.matrix_world
        for v in mesh.vertices:
            co = mw @ v.co
            x, y, z = co.x, co.y, co.z
            min_x, max_x = min(min_x, x), max(max_x, x)
            min_y, max_y = min(min_y, y), max(max_y, y)
            min_z, max_z = min(min_z, z), max(max_z, z)
            ax, dy = abs(x), abs(y - RWY_Y)
            if ax <= FENCE_X and abs(y) <= FENCE_Y:
                pad_viol += 1
            if 1500.0 <= ax <= 2100.0 and dy < 180.0:
                alsf_viol += 1
            if ax > 1500.0 and dy < funnel_half_width(ax):
                funnel_checked += 1
                margin = funnel_z_max(ax) - z
                if margin < worst_margin_m:
                    worst_margin_m = margin
                if margin < -1e-4:
                    funnel_viol += 1

    mesh_count = sum(1 for o in bpy.data.objects if o.type == "MESH")
    mat_count = len(bpy.data.materials)
    bump_nodes = sum(1 for m in bpy.data.materials if m.use_nodes for n in m.node_tree.nodes if n.type == "BUMP")
    trans_glass = sum(
        1 for m in bpy.data.materials if m.use_nodes
        for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"
        and "Transmission Weight" in n.inputs and n.inputs["Transmission Weight"].default_value > 1e-4
    )
    glb_mb = glb_path.stat().st_size / (1024.0 * 1024.0)
    verify_glb_no_draco(glb_path)

    colliders = json.loads(collider_path.read_text(encoding="utf-8"))
    for c in colliders:
        assert len(c) == 6 and c[1] < c[3] and c[2] < c[4] and c[5] > 12.0

    print("\n" + "=" * 74)
    print("SELF-AUDIT REPORT — World_Approaches_EW_v1 (ICAO Funnel Certified)")
    print("=" * 74)
    print(f"Blender Version    : {bpy.app.version_string}")
    print(f"World BBox (m)     : X=[{min_x:.2f}, {max_x:.2f}], Y=[{min_y:.2f}, {max_y:.2f}], Z=[{min_z:.2f}, {max_z:.2f}]")
    print(f"Total Triangles    : {total_tris:,} / {MAX_TRIANGLES:,}")
    print(f"Mesh Nodes         : {mesh_count} / {MAX_MESH_NODES}")
    print(f"Materials          : {mat_count} / {MAX_MATERIALS}")
    print(f"ShaderNodeBump     : {bump_nodes} | Transmission Glass: {trans_glass}")
    print(f"Airport Pad Hits   : {pad_viol} | ALSF-1 Zone Hits: {alsf_viol}")
    print(f"ICAO Funnel Check  : {funnel_checked:,} verts checked | Violations: {funnel_viol} | worst_margin_m = {worst_margin_m:.3f} m")
    print(f"GLB File Size      : {glb_mb:.3f} MB / {MAX_GLB_MB:.2f} MB (Draco OFF verified)")
    print(f"Colliders (>12 m)  : {len(colliders)} AABBs -> {collider_path}")
    print("=" * 74 + "\n")

    assert total_tris <= MAX_TRIANGLES
    assert mesh_count <= MAX_MESH_NODES
    assert mat_count <= MAX_MATERIALS
    assert bump_nodes == 0 and trans_glass == 0
    assert pad_viol == 0 and alsf_viol == 0
    assert funnel_viol == 0 and worst_margin_m > 0.0
    assert glb_mb <= MAX_GLB_MB


def main() -> None:
    base_dir = parse_args()
    tex_dir, out_dir = base_dir / "textures", base_dir / "output"
    out_dir.mkdir(parents=True, exist_ok=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    py_rng = random.Random(SEED)
    np_rng = np.random.default_rng(SEED)

    images = generate_all_textures(tex_dir, np_rng)
    materials = create_materials(images)
    bank = ApproachMeshBank(materials)

    build_west_arterials(bank)
    build_west_landmarks(bank)
    build_west_residential(bank, py_rng)
    build_east_arterials(bank)
    build_east_industrial(bank)
    build_east_apartments(bank, py_rng)
    build_east_landmarks(bank)

    objects = bank.finalize_to_scene()
    collider_path = out_dir / "approaches_colliders.json"
    bank.colliders.sort(key=lambda r: r[0])
    collider_path.write_text(json.dumps(bank.colliders, indent=2), encoding="utf-8")

    glb_path = out_dir / "World_Approaches_EW_v1.glb"
    export_uncompressed_glb(glb_path)
    run_self_audit(objects, glb_path, collider_path)


if __name__ == "__main__":
    main()
