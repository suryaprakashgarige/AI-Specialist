#!/usr/bin/env python3
"""
build_city_north.py — Standalone deterministic Blender 5.2+/5.3.1+ generator
for SYNC-PILOT North / Landside Urban Corridor (World_City_North_v1).

Outputs (under BASE_DIR = C:\AI_Specialist\World_City_North_v1 by default):
  - textures/*.png                  (512x512 procedural RGBA & Normal maps)
  - output/World_City_North_v1.glb  (uncompressed glTF 2.0, Draco OFF, Y-up)
  - output/city_north_colliders.json (Godot AABBs: [name, x_min, z_min, x_max, z_max, height])

Usage (headless):
  blender --background --python C:\AI_Specialist\World_City_North_v1\build_city_north.py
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
from mathutils import Vector

# ==============================================================================
# 1. DETERMINISTIC CONFIGURATION & HARD CONSTRAINTS
# ==============================================================================
SEED = 20260410
DEFAULT_BASE_DIR = Path(r"C:\AI_Specialist\World_City_North_v1")

MIN_ALLOWED_Y = 450.0  # Strict ICAO / landside fence line (zero vertices Y < 450 m)
AIRPORT_PAD_X = 1750.0
AIRPORT_PAD_Y = 450.0

MAX_TRIANGLES = 85_000
MAX_MESH_NODES = 60
MAX_MATERIALS = 10
MAX_GLB_MB = 12.0

NS_HWY_X = 0.0
EW_HWY_Y = 920.0
RAIL_X = 160.0
RAIL_Z = 9.0
OVERPASS_Z = 7.2

Z_ROAD_BOULEVARD = 0.04
Z_PLAZA_SLAB = 0.05
Z_RAMP_MIN = 0.04


def parse_args() -> Path:
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--out-dir", type=str, default=str(DEFAULT_BASE_DIR))
    args, _ = parser.parse_known_args(argv)
    return Path(args.out_dir)


# ==============================================================================
# 2. PROCEDURAL 512x512 TEXTURE GENERATOR (NUMPY -> PNG ON DISK)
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
        "Tex_Concrete_Normal", _height_to_normal_rgba(panel_h, 3.2),
        tex_dir / "tex_concrete_normal.png", non_color=True,
    )

    # 2) Asphalt Aggregate Tangent-Space Normal Map
    coarse_a = _box_blur(rng.random((S, S), dtype=np.float32), passes=4)
    med_a = _box_blur(rng.random((S, S), dtype=np.float32), passes=2)
    asphalt_h = coarse_a * 0.55 + med_a * 0.45 + 0.08 * np.sin((xx / S) * 4.0 * np.pi)
    images["asphalt_normal"] = _save_rgba_png(
        "Tex_Asphalt_Normal", _height_to_normal_rgba(asphalt_h, 4.2),
        tex_dir / "tex_asphalt_normal.png", non_color=True,
    )

    # 3) Architectural Glass Curtain-Wall Grid (sleek blue-slate, minimal tile speckle)
    glass = np.zeros((S, S, 4), dtype=np.float32)
    cw, rh = S // 8, S // 8
    cx_mod, ry_mod = xx % cw, yy % rh
    pv = rng.uniform(-0.015, 0.015, size=(8, 8)).astype(np.float32)[yy // rh, xx // cw]
    is_mullion = (cx_mod < 4) | (cx_mod >= cw - 3) | (ry_mod < 5) | (ry_mod >= rh - 4)
    is_spandrel = (ry_mod >= 5) & (ry_mod < 15)
    glass[..., 0] = np.clip(0.085 + pv, 0.05, 0.14)
    glass[..., 1] = np.clip(0.135 + pv * 1.1, 0.09, 0.20)
    glass[..., 2] = np.clip(0.205 + pv * 1.2, 0.14, 0.28)
    glass[..., 3] = 0.88
    glass[is_spandrel] = [0.06, 0.08, 0.11, 0.98]
    glass[is_mullion] = [0.20, 0.22, 0.25, 1.00]
    images["tower_glass"] = _save_rgba_png(
        "Tex_Tower_Glass_RGBA", glass, tex_dir / "tex_tower_glass_rgba.png", non_color=False,
    )

    # 4) Mid-Rise Office / Hotel Precast + Window Grid (RGBA, muted architectural stone)
    mid = np.zeros((S, S, 4), dtype=np.float32)
    mcw, mrh = S // 8, S // 6
    mcx, mry = xx % mcw, yy % mrh
    m_var = rng.uniform(-0.015, 0.015, size=(6, 8)).astype(np.float32)[np.minimum(yy // mrh, 5), xx // mcw]
    mid[..., 0] = np.clip(0.41 + m_var, 0.32, 0.50)
    mid[..., 1] = np.clip(0.40 + m_var, 0.31, 0.49)
    mid[..., 2] = np.clip(0.38 + m_var, 0.29, 0.47)
    mid[..., 3] = 1.0
    in_win = (mcx >= 7) & (mcx < mcw - 7) & (mry >= 18) & (mry < mrh - 14)
    mid[in_win] = [0.07, 0.11, 0.17, 1.0]
    mid[in_win & (np.abs(mcx - mcw // 2) <= 1)] = [0.22, 0.24, 0.27, 1.0]
    images["midrise_facade"] = _save_rgba_png(
        "Tex_Midrise_Facade_RGBA", mid, tex_dir / "tex_midrise_facade_rgba.png", non_color=False,
    )

    # 5) Structured Floor-Aligned Night Office Window Bands (zero TV-static noise)
    lit = np.zeros((S, S, 4), dtype=np.float32)
    lcw, lrh = S // 16, S // 16
    lcx, lry = xx % lcw, yy % lrh
    lx, ly = xx // lcw, yy // lrh
    on_grid = np.zeros((16, 16), dtype=bool)
    t_grid = np.zeros((16, 16), dtype=np.float32)
    b_grid = np.ones((16, 16), dtype=np.float32)
    for row in range(16):
        if row in (0, 15) or rng.random() < 0.34:
            continue
        col = int(rng.integers(0, 3))
        while col < 15:
            span = int(rng.integers(2, 6))
            if rng.random() < 0.44:
                temp = float(rng.random())
                bright = float(rng.uniform(0.55, 0.90))
                for c in range(col, min(16, col + span)):
                    on_grid[row, c] = True
                    t_grid[row, c] = temp
                    b_grid[row, c] = bright
            col += span + int(rng.integers(2, 5))
    on_mask = on_grid[ly, lx]
    t_map = t_grid[ly, lx]
    b_map = b_grid[ly, lx]
    active = (lcx >= 4) & (lcx < lcw - 4) & (lry >= 7) & (lry < lrh - 7) & on_mask
    lit[..., 0] = 0.04
    lit[..., 1] = 0.06
    lit[..., 2] = 0.08
    lit[..., 3] = 0.0
    r_c = np.where(t_map < 0.62, 1.00, np.where(t_map < 0.88, 0.96, 0.82))
    g_c = np.where(t_map < 0.62, 0.80, np.where(t_map < 0.88, 0.90, 0.90))
    b_c = np.where(t_map < 0.62, 0.48, np.where(t_map < 0.88, 0.76, 1.00))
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
    normal_strength: float = 0.6,
    use_alpha_from_img: bool = False,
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
    _set_bsdf_input(bsdf, "Alpha", 1.0)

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
        "concrete": _make_pbr_material("Mat_Concrete_Infra", (0.24, 0.235, 0.225, 1.0), 0.0, 0.82, normal_img=images["concrete_normal"], normal_strength=0.55),
        "glass": _make_pbr_material("Mat_Tower_Facade_Glass", (0.10, 0.15, 0.22, 1.0), 0.22, 0.14, color_img=images["tower_glass"], normal_img=images["concrete_normal"], normal_strength=0.22, use_alpha_from_img=True),
        "midrise": _make_pbr_material("Mat_Midrise_Facade", (0.41, 0.40, 0.38, 1.0), 0.05, 0.56, color_img=images["midrise_facade"], normal_img=images["concrete_normal"], normal_strength=0.40),
        "industrial": _make_pbr_material("Mat_Industrial_Cladding", (0.26, 0.28, 0.31, 1.0), 0.30, 0.58, normal_img=images["concrete_normal"], normal_strength=0.45),
        "plaza": _make_pbr_material("Mat_Plaza_Landscape", (0.13, 0.19, 0.13, 1.0), 0.0, 0.88, normal_img=images["concrete_normal"], normal_strength=0.35),
        "steel": _make_pbr_material("Mat_Steel_Rail", (0.26, 0.29, 0.33, 1.0), 0.80, 0.32),
        "lights_windows": _make_pbr_material("Lights_Tower_Windows", (0.95, 0.85, 0.65, 1.0), 0.0, 0.18, color_img=images["lights_windows"], use_alpha_from_img=True, emission_strength=2.2, emission_from_color_img=True),
        "lights_leds": _make_pbr_material("Lights_Interchange_LEDs", (1.0, 0.94, 0.82, 1.0), 0.0, 0.15, emission_color=(1.0, 0.92, 0.78, 1.0), emission_strength=5.5),
        "lights_red": _make_pbr_material("Lights_Aviation_Red", (1.0, 0.04, 0.02, 1.0), 0.0, 0.10, emission_color=(1.0, 0.03, 0.01, 1.0), emission_strength=14.0),
    }
    assert len(mats) <= MAX_MATERIALS
    return mats


# ==============================================================================
# 4. BMESH BUCKET MANAGER & VERIFIED OUTWARD-CCW PRIMITIVES
# ==============================================================================
class DistrictMeshBank:
    def __init__(self, materials: Dict[str, bpy.types.Material]):
        self.materials = materials
        self.bms: Dict[Tuple[str, str], bmesh.types.BMesh] = {}
        self.uv_scales = {
            "asphalt": 10.0, "concrete": 10.0, "glass": 14.0, "midrise": 14.0,
            "industrial": 12.0, "plaza": 16.0, "steel": 8.0,
            "lights_windows": 16.0, "lights_leds": 4.0, "lights_red": 2.0,
        }
        self.colliders: List[List] = []

    def get_bm(self, bucket: str, mat_key: str) -> bmesh.types.BMesh:
        key = (bucket, mat_key)
        if key not in self.bms:
            self.bms[key] = bmesh.new()
        return self.bms[key]

    def add_collider(self, name: str, x_min: float, y_min_b: float, x_max: float, y_max_b: float, height: float) -> None:
        z_min_g, z_max_g = -y_max_b, -y_min_b
        assert x_min < x_max and z_min_g < z_max_g
        assert y_min_b >= MIN_ALLOWED_Y - 1e-4, f"Collider {name} violates Y >= {MIN_ALLOWED_Y}: {y_min_b}"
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
            # All primitives enforce exact outward CCW winding; do NOT call recalc_face_normals
            # on open ribbons/window shells where normal-flip heuristics can invert single-sided quads.
            bm.normal_update()
            apply_box_uvs(bm, scale=self.uv_scales.get(mat_key, 12.0))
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


def apply_box_uvs(bm: bmesh.types.BMesh, scale: float = 12.0) -> None:
    uv_layer = bm.loops.layers.uv.verify()
    inv_s = 1.0 / max(scale, 0.001)
    for face in bm.faces:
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


def add_box(bm, cx, cy, z0, sx, sy, sz, cap_bottom=True, cap_top=True):
    hx, hy, z1 = sx * 0.5, sy * 0.5, z0 + sz
    v0 = bm.verts.new((cx - hx, cy - hy, z0))
    v1 = bm.verts.new((cx + hx, cy - hy, z0))
    v2 = bm.verts.new((cx + hx, cy + hy, z0))
    v3 = bm.verts.new((cx - hx, cy + hy, z0))
    v4 = bm.verts.new((cx - hx, cy - hy, z1))
    v5 = bm.verts.new((cx + hx, cy - hy, z1))
    v6 = bm.verts.new((cx + hx, cy + hy, z1))
    v7 = bm.verts.new((cx - hx, cy + hy, z1))
    for f in ((v0, v1, v5, v4), (v1, v2, v6, v5), (v2, v3, v7, v6), (v3, v0, v4, v7)):
        bm.faces.new(f)
    if cap_bottom:
        bm.faces.new((v3, v2, v1, v0))
    if cap_top:
        bm.faces.new((v4, v5, v6, v7))


def _chamfer_ring_2d(sx: float, sy: float, chamfer: float):
    hx, hy = sx * 0.5, sy * 0.5
    c = min(chamfer, hx * 0.45, hy * 0.45)
    if c <= 0.05:
        return [(-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy)]
    return [
        (-hx + c, -hy), (hx - c, -hy), (hx, -hy + c), (hx, hy - c),
        (hx - c, hy), (-hx + c, hy), (-hx, hy - c), (-hx, -hy + c),
    ]


def add_chamfered_prism(
    bm, cx, cy, z0, sx, sy, sz, chamfer=0.0, twist_deg=0.0, taper=1.0,
    segs_z=1, slant_dx=0.0, slant_dy=0.0, cap_bottom=False, cap_top=True,
):
    base_ring = _chamfer_ring_2d(sx, sy, chamfer)
    n = len(base_ring)
    rings_v, rings_c = [], []
    for s in range(segs_z + 1):
        t = s / float(segs_z)
        ang = math.radians(twist_deg * t)
        ca, sa = math.cos(ang), math.sin(ang)
        sc = 1.0 + (taper - 1.0) * t
        rv, rc = [], []
        for px, py in base_ring:
            rx = (px * ca - py * sa) * sc
            ry = (px * sa + py * ca) * sc
            zl = z0 + sz * t
            if s == segs_z and (slant_dx != 0.0 or slant_dy != 0.0):
                zl += (rx / max(sx * 0.5, 1.0)) * slant_dx + (ry / max(sy * 0.5, 1.0)) * slant_dy
            co = Vector((cx + rx, cy + ry, zl))
            rv.append(bm.verts.new(co))
            rc.append(co)
        rings_v.append(rv)
        rings_c.append(rc)
    for s in range(segs_z):
        r0, r1 = rings_v[s], rings_v[s + 1]
        for i in range(n):
            ni = (i + 1) % n
            bm.faces.new((r0[i], r0[ni], r1[ni], r1[i]))
    if cap_bottom:
        bm.faces.new(list(reversed(rings_v[0])))
    if cap_top:
        bm.faces.new(rings_v[-1])
    return rings_c


def add_window_shell(bm, cx, cy, z0, sx, sy, sz, chamfer=0.0, offset=0.10, twist_deg=0.0, taper=1.0, segs_z=1):
    add_chamfered_prism(
        bm, cx, cy, z0, sx + 2.0 * offset, sy + 2.0 * offset, sz,
        chamfer=chamfer, twist_deg=twist_deg, taper=taper, segs_z=segs_z,
        cap_bottom=False, cap_top=False,
    )


def add_cylinder(bm, cx, cy, z0, r_bot, r_top, height, segs=8, cap_bottom=False, cap_top=True):
    z1 = z0 + height
    bot = [bm.verts.new((cx + r_bot * math.cos(2*math.pi*i/segs), cy + r_bot * math.sin(2*math.pi*i/segs), z0)) for i in range(segs)]
    top = [bm.verts.new((cx + r_top * math.cos(2*math.pi*i/segs), cy + r_top * math.sin(2*math.pi*i/segs), z1)) for i in range(segs)]
    for i in range(segs):
        ni = (i + 1) % segs
        bm.faces.new((bot[i], bot[ni], top[ni], top[i]))
    if cap_bottom:
        bm.faces.new(list(reversed(bot)))
    if cap_top:
        bm.faces.new(top)


def add_strut(bm, p0: Vector, p1: Vector, radius: float = 0.42):
    d = p1 - p0
    if d.length < 1e-4:
        return
    u = d.normalized()
    up = Vector((0.0, 0.0, 1.0)) if abs(u.z) < 0.92 else Vector((1.0, 0.0, 0.0))
    right = u.cross(up).normalized() * radius
    fwd = right.cross(u).normalized() * radius
    # Exact outward-normal ordering around +u
    offs = [right + fwd, right - fwd, -right - fwd, -right + fwd]
    v0 = [bm.verts.new(p0 + o) for o in offs]
    v1 = [bm.verts.new(p1 + o) for o in offs]
    for i in range(4):
        ni = (i + 1) % 4
        bm.faces.new((v0[i], v0[ni], v1[ni], v1[i]))


def add_swept_deck(bm_road, bm_conc, pts: List[Vector], width: float, max_depth=1.15, barrier_h=0.95, barrier_w=0.55, min_z_floor=Z_RAMP_MIN):
    n = len(pts)
    if n < 2:
        return
    half_w = width * 0.5
    road_half = half_w - barrier_w
    rights: List[Vector] = []
    for i in range(n):
        t = pts[1] - pts[0] if i == 0 else (pts[-1] - pts[-2] if i == n - 1 else pts[i + 1] - pts[i - 1])
        txy = Vector((t.x, t.y, 0.0))
        txy = txy.normalized() if txy.length > 1e-5 else Vector((0.0, 1.0, 0.0))
        rights.append(Vector((txy.y, -txy.x, 0.0)))

    r_l, r_r = [], []
    for i, p in enumerate(pts):
        r = rights[i]
        zt = max(p.z, min_z_floor + 0.015)
        r_l.append(bm_road.verts.new((p.x - r.x*road_half, p.y - r.y*road_half, zt)))
        r_r.append(bm_road.verts.new((p.x + r.x*road_half, p.y + r.y*road_half, zt)))
    for i in range(n - 1):
        bm_road.faces.new((r_l[i], r_r[i], r_r[i+1], r_l[i+1]))

    c_tl, c_tr, c_bl, c_br = [], [], [], []
    for i, p in enumerate(pts):
        r = rights[i]
        zt = max(p.z - 0.01, min_z_floor + 0.005)
        zb = max(min_z_floor, p.z - max_depth)
        c_tl.append(bm_conc.verts.new((p.x - r.x*half_w, p.y - r.y*half_w, zt)))
        c_tr.append(bm_conc.verts.new((p.x + r.x*half_w, p.y + r.y*half_w, zt)))
        c_bl.append(bm_conc.verts.new((p.x - r.x*half_w*0.84, p.y - r.y*half_w*0.84, zb)))
        c_br.append(bm_conc.verts.new((p.x + r.x*half_w*0.84, p.y + r.y*half_w*0.84, zb)))
    for i in range(n - 1):
        bm_conc.faces.new((c_bl[i], c_tl[i], c_tl[i+1], c_bl[i+1]))
        bm_conc.faces.new((c_tr[i], c_br[i], c_br[i+1], c_tr[i+1]))
        bm_conc.faces.new((c_br[i], c_bl[i], c_bl[i+1], c_br[i+1]))
    bm_conc.faces.new((c_tl[0], c_bl[0], c_br[0], c_tr[0]))
    bm_conc.faces.new((c_tr[-1], c_br[-1], c_bl[-1], c_tl[-1]))

    # Left-to-right ordered Jersey barriers so both sides have verified outward normals
    if barrier_h > 0.05:
        for side in (-1.0, 1.0):
            if side < 0.0:
                l_b_off, r_b_off = -half_w, -road_half
                l_t_off, r_t_off = -half_w + 0.08, -road_half - 0.12
            else:
                l_b_off, r_b_off = road_half, half_w
                l_t_off, r_t_off = road_half + 0.12, half_w - 0.08
            lb, rb, lt, rt = [], [], [], []
            for i, p in enumerate(pts):
                r = rights[i]
                zb = max(p.z - 0.01, min_z_floor + 0.005)
                zt = zb + barrier_h
                lb.append(bm_conc.verts.new((p.x + r.x*l_b_off, p.y + r.y*l_b_off, zb)))
                rb.append(bm_conc.verts.new((p.x + r.x*r_b_off, p.y + r.y*r_b_off, zb)))
                lt.append(bm_conc.verts.new((p.x + r.x*l_t_off, p.y + r.y*l_t_off, zt)))
                rt.append(bm_conc.verts.new((p.x + r.x*r_t_off, p.y + r.y*r_t_off, zt)))
            for i in range(n - 1):
                bm_conc.faces.new((lt[i], rt[i], rt[i+1], lt[i+1]))
                bm_conc.faces.new((lb[i], lt[i], lt[i+1], lb[i+1]))
                bm_conc.faces.new((rt[i], rb[i], rb[i+1], rt[i+1]))
            bm_conc.faces.new((lt[0], lb[0], rb[0], rt[0]))
            bm_conc.faces.new((rt[-1], rb[-1], lb[-1], lt[-1]))


def add_streetlamp(bank: DistrictMeshBank, bucket: str, x, y, z_base, arm_dx, arm_dy, pole_h=10.0):
    bm_st = bank.get_bm(bucket, "steel")
    bm_led = bank.get_bm(bucket, "lights_leds")
    add_cylinder(bm_st, x, y, z_base, 0.18, 0.11, pole_h, segs=6)
    p0 = Vector((x, y, z_base + pole_h - 0.25))
    p1 = Vector((x + arm_dx, y + arm_dy, z_base + pole_h + 0.15))
    if abs(arm_dx) > 0.05 or abs(arm_dy) > 0.05:
        add_strut(bm_st, p0, p1, radius=0.09)
    add_box(bm_led, p1.x, p1.y, p1.z - 0.18, 0.95, 0.55, 0.18)


def add_aviation_beacon(bank: DistrictMeshBank, bucket: str, x, y, z_top):
    add_cylinder(bank.get_bm(bucket, "lights_red"), x, y, z_top, 0.65, 0.45, 1.05, segs=8, cap_bottom=True, cap_top=True)


def cubic_bezier(p0: Vector, p1: Vector, p2: Vector, p3: Vector, steps: int) -> List[Vector]:
    pts = []
    for i in range(steps + 1):
        t = i / float(steps)
        mt = 1.0 - t
        pts.append((mt**3)*p0 + 3*(mt**2)*t*p1 + 3*mt*(t**2)*p2 + (t**3)*p3)
    return pts


def add_split_ns_road(bm_road, bx: float, y_min: float, y_max: float, road_w: float, ew_roads: List[Tuple[float, float]]):
    intervals = [(y_min, y_max)]
    for ew_y, ew_w in ew_roads:
        c0, c1 = ew_y - ew_w * 0.5, ew_y + ew_w * 0.5
        next_iv = []
        for a, b in intervals:
            if b <= c0 or a >= c1:
                next_iv.append((a, b))
            else:
                if a < c0:
                    next_iv.append((a, c0))
                if b > c1:
                    next_iv.append((c1, b))
        intervals = next_iv
    for a, b in intervals:
        if b - a > 1.0:
            add_box(bm_road, bx, 0.5 * (a + b), 0.0, road_w, b - a, Z_ROAD_BOULEVARD, cap_bottom=False)


# ==============================================================================
# 5. ZONES 1–5
# ==============================================================================
def overpass_profile_z(y: float) -> float:
    if y <= 730.0 or y >= 1110.0:
        return 0.055
    if 885.0 <= y <= 955.0:
        return OVERPASS_Z
    t = (y - 730.0) / 155.0 if y < 885.0 else (1110.0 - y) / 155.0
    return 0.055 + (OVERPASS_Z - 0.055) * (0.5 - 0.5 * math.cos(math.pi * t))


def build_zone1_interchange(bank: DistrictMeshBank) -> None:
    bucket = "Z1_Interchange"
    bm_road = bank.get_bm(bucket, "asphalt")
    bm_conc = bank.get_bm(bucket, "concrete")

    bridge_pts = [Vector((NS_HWY_X, 730.0 + i*(380.0/28.0), overpass_profile_z(730.0 + i*(380.0/28.0)))) for i in range(29)]
    add_swept_deck(bm_road, bm_conc, bridge_pts, width=26.0, max_depth=1.25, barrier_h=1.0)
    for py in (795.0, 845.0, 892.0, 948.0, 995.0, 1045.0):
        pz = overpass_profile_z(py)
        if pz > 1.8:
            for px in (-8.0, 8.0):
                add_cylinder(bm_conc, px, py, Z_RAMP_MIN, 1.35, 1.25, pz - 1.20 - Z_RAMP_MIN, segs=10)
            add_box(bm_conc, 0.0, py, pz - 1.95, 22.0, 2.2, 1.15)
    bank.add_collider("Interchange_NS_Overpass", -13.5, 730.0, 13.5, 1110.0, OVERPASS_Z + 1.0)

    ramp_specs = [
        ("Ramp_SW_Slip", Vector((-13.0, 745.0, overpass_profile_z(745.0))), Vector((-25.0, 865.0, 0.06)), Vector((-85.0, 907.0, 0.06)), Vector((-215.0, 907.0, 0.06)), 10.5, 18, False),
        ("Ramp_NW_Trumpet_Loop", Vector((-195.0, 933.0, 0.06)), Vector((-185.0, 1085.0, 3.8)), Vector((-55.0, 1095.0, 5.2)), Vector((-13.0, 995.0, overpass_profile_z(995.0))), 10.5, 22, True),
        ("Ramp_SW_Inner_Loop", Vector((-13.0, 860.0, overpass_profile_z(860.0))), Vector((-125.0, 845.0, 5.4)), Vector((-155.0, 780.0, 2.6)), Vector((-145.0, 907.0, 0.06)), 9.5, 22, True),
        ("Ramp_NE_Slip_ClearRail", Vector((13.0, 1085.0, overpass_profile_z(1085.0))), Vector((22.0, 975.0, 0.06)), Vector((70.0, 933.0, 0.06)), Vector((126.0, 933.0, 0.06)), 10.0, 18, False),
        ("Ramp_SE_Slip_ClearRail", Vector((126.0, 907.0, 0.06)), Vector((70.0, 907.0, 0.06)), Vector((22.0, 865.0, 0.06)), Vector((13.0, 755.0, overpass_profile_z(755.0))), 10.0, 18, False),
    ]
    for r_name, p0, p1, p2, p3, rw, steps, is_elev in ramp_specs:
        pts = cubic_bezier(p0, p1, p2, p3, steps)
        for p in pts:
            p.z = max(p.z, 0.055)
        add_swept_deck(bm_road, bm_conc, pts, width=rw, max_depth=0.95, barrier_h=0.85)
        if is_elev:
            xs, ys, zs = [p.x for p in pts], [p.y for p in pts], [p.z for p in pts]
            bank.add_collider(r_name, min(xs) - rw*0.5, min(ys) - rw*0.5, max(xs) + rw*0.5, max(ys) + rw*0.5, max(zs) + 0.9)
            for idx in range(3, len(pts) - 2, 4):
                pp = pts[idx]
                if pp.z > 2.0 and not (900.0 <= pp.y <= 940.0):
                    add_cylinder(bm_conc, pp.x, pp.y, Z_RAMP_MIN, 0.95, 0.85, pp.z - 0.90 - Z_RAMP_MIN, segs=8)

    for ly in range(740, 1110, 45):
        lz = overpass_profile_z(float(ly))
        add_streetlamp(bank, bucket, -12.8, float(ly), lz, 2.2, 0.0, pole_h=9.0)
        add_streetlamp(bank, bucket, 12.8, float(ly), lz, -2.2, 0.0, pole_h=9.0)
    for lx in (-200.0, -135.0, -75.0, 75.0, 125.0):
        add_streetlamp(bank, bucket, lx, 905.5, Z_ROAD_BOULEVARD, 0.0, 2.2, pole_h=10.5)
        add_streetlamp(bank, bucket, lx, 934.5, Z_ROAD_BOULEVARD, 0.0, -2.2, pole_h=10.5)


def build_zone2_metro_viaduct(bank: DistrictMeshBank) -> None:
    bucket = "Z2_MetroViaduct"
    bm_conc = bank.get_bm(bucket, "concrete")
    bm_steel = bank.get_bm(bucket, "steel")
    bm_glass = bank.get_bm(bucket, "glass")
    bm_led = bank.get_bm(bucket, "lights_leds")

    y_start, y_end = 450.0, 4600.0
    viaduct_w = 10.4
    deck_bottom = RAIL_Z - 1.45

    y = y_start
    while y < y_end - 1e-3:
        y2 = min(y + 400.0, y_end)
        cy, sy = 0.5 * (y + y2), y2 - y
        add_box(bm_conc, RAIL_X, cy, deck_bottom, viaduct_w, sy, 1.45)
        add_box(bm_conc, RAIL_X - viaduct_w*0.5 + 0.35, cy, RAIL_Z, 0.70, sy, 1.15)
        add_box(bm_conc, RAIL_X + viaduct_w*0.5 - 0.35, cy, RAIL_Z, 0.70, sy, 1.15)
        add_box(bm_conc, RAIL_X, cy, RAIL_Z, 0.80, sy, 0.35)
        for rx in (-3.2, -1.7, 1.7, 3.2):
            add_box(bm_steel, RAIL_X + rx, cy, RAIL_Z, 0.16, sy, 0.22)
        y = y2

    pier_ys = []
    py = 460.0
    while py <= 4585.0:
        if 900.0 <= py <= 940.0:
            pier_ys.extend([896.0, 944.0])
        else:
            pier_ys.append(py)
        py += 40.0
    for p_y in sorted(set(pier_ys)):
        add_cylinder(bm_conc, RAIL_X, p_y, Z_RAMP_MIN, 1.35, 1.25, deck_bottom - 0.85 - Z_RAMP_MIN, segs=8)
        add_box(bm_conc, RAIL_X, p_y, deck_bottom - 0.90, 9.2, 2.2, 0.90)

    # Terminal-Edge Station Platform Canopy centered at (X=160, Y=474), Y in [452, 496]
    st_cy, st_len, st_w = 474.0, 44.0, 22.0
    add_box(bm_conc, RAIL_X, st_cy, RAIL_Z - 1.5, st_w, st_len, 1.65)
    add_box(bm_glass, RAIL_X - st_w*0.5 + 0.25, st_cy, RAIL_Z + 0.15, 0.30, st_len - 2.0, 4.2)
    add_box(bm_glass, RAIL_X + st_w*0.5 - 0.25, st_cy, RAIL_Z + 0.15, 0.30, st_len - 2.0, 4.2)
    add_box(bm_conc, RAIL_X + 12.5, st_cy, Z_RAMP_MIN, 7.0, 16.0, RAIL_Z - Z_RAMP_MIN)
    add_box(bm_glass, RAIL_X + 12.5, st_cy, RAIL_Z, 6.6, 15.6, 4.0)

    arc_segs = 8
    cx_pts, cz_top, cz_bot = [], [], []
    for i in range(arc_segs + 1):
        ang = math.pi * (0.15 + 0.70 * (i / float(arc_segs)))
        cx_pts.append(RAIL_X - math.cos(ang) * 14.5)
        cz = RAIL_Z + 4.4 + math.sin(ang) * 3.1
        cz_top.append(cz)
        cz_bot.append(cz - 0.25)

    y0_st, y1_st = st_cy - st_len * 0.5, st_cy + st_len * 0.5
    for i in range(arc_segs):
        bm_glass.faces.new((
            bm_glass.verts.new((cx_pts[i], y0_st, cz_top[i])),
            bm_glass.verts.new((cx_pts[i+1], y0_st, cz_top[i+1])),
            bm_glass.verts.new((cx_pts[i+1], y1_st, cz_top[i+1])),
            bm_glass.verts.new((cx_pts[i], y1_st, cz_top[i])),
        ))
        bm_glass.faces.new((
            bm_glass.verts.new((cx_pts[i+1], y0_st, cz_bot[i+1])),
            bm_glass.verts.new((cx_pts[i], y0_st, cz_bot[i])),
            bm_glass.verts.new((cx_pts[i], y1_st, cz_bot[i])),
            bm_glass.verts.new((cx_pts[i+1], y1_st, cz_bot[i+1])),
        ))

    for ry in (454.0, 464.0, 474.0, 484.0, 494.0):
        for i in range(arc_segs):
            add_strut(bm_steel, Vector((cx_pts[i], ry, cz_bot[i] - 0.12)), Vector((cx_pts[i+1], ry, cz_bot[i+1] - 0.12)), radius=0.26)
        add_cylinder(bm_steel, RAIL_X - 9.8, ry, RAIL_Z + 0.1, 0.32, 0.28, 5.2, segs=6)
        add_cylinder(bm_steel, RAIL_X + 9.8, ry, RAIL_Z + 0.1, 0.32, 0.28, 5.2, segs=6)

    add_box(bm_led, RAIL_X - 7.8, st_cy, RAIL_Z + 5.1, 0.45, st_len - 4.0, 0.20)
    add_box(bm_led, RAIL_X + 7.8, st_cy, RAIL_Z + 5.1, 0.45, st_len - 4.0, 0.20)
    for ly in range(560, 4560, 120):
        add_streetlamp(bank, bucket, RAIL_X, float(ly), RAIL_Z + 0.2, 0.0, 0.0, pole_h=6.5)

    bank.add_collider("Metro_Station_TerminalEdge", RAIL_X - 14.5, 451.0, RAIL_X + 16.5, 497.0, 16.6)
    bank.add_collider("Metro_Viaduct_MainLine", RAIL_X - 5.5, 497.0, RAIL_X + 5.5, 4600.0, RAIL_Z + 1.2)


def build_airport_hotel(bank: DistrictMeshBank, bucket: str, name: str, cx: float, cy: float, height: float, flip_x: float):
    bm_glass = bank.get_bm(bucket, "glass")
    bm_conc = bank.get_bm(bucket, "concrete")
    bm_ind = bank.get_bm(bucket, "industrial")
    bm_plaza = bank.get_bm(bucket, "plaza")
    bm_win = bank.get_bm(bucket, "lights_windows")
    bm_led = bank.get_bm(bucket, "lights_leds")

    add_box(bm_plaza, cx, cy, 0.0, 106.0, 82.0, Z_PLAZA_SLAB, cap_bottom=False)
    add_box(bm_conc, cx, cy, Z_PLAZA_SLAB, 74.0, 46.0, 8.5, cap_bottom=False)
    add_box(bm_conc, cx, cy - 28.0, 5.2, 26.0, 11.0, 1.0)
    add_box(bm_led, cx, cy - 28.0, 5.0, 22.0, 1.2, 0.20)

    main_h = height - 8.5
    add_chamfered_prism(bm_glass, cx - 8.0*flip_x, cy + 4.0, 8.5, 54.0, 22.0, main_h, chamfer=4.0)
    add_window_shell(bm_win, cx - 8.0*flip_x, cy + 4.0, 10.5, 54.0, 22.0, main_h - 3.5, chamfer=4.0, offset=0.10)
    wing_h = main_h * 0.78
    add_chamfered_prism(bm_glass, cx + 18.0*flip_x, cy - 8.0, 8.5, 22.0, 34.0, wing_h, chamfer=3.0)
    add_window_shell(bm_win, cx + 18.0*flip_x, cy - 8.0, 10.5, 22.0, 34.0, wing_h - 3.0, chamfer=3.0, offset=0.10)

    add_box(bm_conc, cx - 8.0*flip_x, cy + 4.0, height, 54.4, 22.4, 1.2)
    add_box(bm_ind, cx - 22.0*flip_x, cy + 4.0, height + 1.2, 16.0, 12.0, 3.6)
    hx, hy = cx + 6.0*flip_x, cy + 4.0
    add_cylinder(bm_conc, hx, hy, height + 1.2, 8.5, 8.5, 0.65, segs=12)
    # Dark asphalt helipad deck + subtle perimeter LED markers (fixes blown-out white glowing disc on Shot 12)
    add_cylinder(bank.get_bm(bucket, "asphalt"), hx, hy, height + 1.85, 7.6, 7.6, 0.06, segs=16)
    for k in range(12):
        ang = (float(k) / 12.0) * math.tau
        add_box(bm_led, hx + math.cos(ang) * 7.2, hy + math.sin(ang) * 7.2, height + 1.91, 0.45, 0.45, 0.10)
    add_box(bm_conc, hx - 2.0, hy, height + 1.91, 0.65, 4.6, 0.05)
    add_box(bm_conc, hx + 2.0, hy, height + 1.91, 0.65, 4.6, 0.05)
    add_box(bm_conc, hx, hy, height + 1.91, 4.0, 0.65, 0.05)
    add_aviation_beacon(bank, bucket, cx - 22.0*flip_x, cy + 4.0, height + 4.8)
    bank.add_collider(name, cx - 37.0, cy - 28.0, cx + 37.0, cy + 24.0, height + 5.8)


def build_zone3_logistics_hotels(bank: DistrictMeshBank) -> None:
    bucket = "Z3_LogisticsHotels"
    bm_road = bank.get_bm(bucket, "asphalt")
    bm_conc = bank.get_bm(bucket, "concrete")
    bm_ind = bank.get_bm(bucket, "industrial")
    bm_steel = bank.get_bm(bucket, "steel")
    bm_led = bank.get_bm(bucket, "lights_leds")

    add_box(bm_road, -680.0, 690.0, 0.0, 920.0, 18.0, Z_ROAD_BOULEVARD, cap_bottom=False)
    add_box(bm_road, 700.0, 690.0, 0.0, 920.0, 18.0, Z_ROAD_BOULEVARD, cap_bottom=False)
    for bx in (-980.0, -450.0, 450.0, 960.0):
        add_split_ns_road(bm_road, bx, 490.0, 900.0, 16.0, [(690.0, 18.0)])
        for ly in (530.0, 640.0, 770.0, 855.0):
            add_streetlamp(bank, bucket, bx + 9.5, ly, Z_ROAD_BOULEVARD, -2.0, 0.0, pole_h=9.0)

    build_airport_hotel(bank, bucket, "Hotel_West_AirportGrand", -310.0, 585.0, 38.0, 1.0)
    build_airport_hotel(bank, bucket, "Hotel_East_AeroPlaza", 330.0, 585.0, 42.0, -1.0)

    px, py, pw, pd = -595.0, 585.0, 110.0, 62.0
    add_box(bm_road, px, py, 0.0, pw + 18.0, pd + 18.0, Z_ROAD_BOULEVARD, cap_bottom=False)
    for level in range(5):
        zl = Z_ROAD_BOULEVARD + level * 3.6
        add_box(bm_conc, px, py, zl, pw, pd, 1.15, cap_bottom=(level > 0))
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            add_box(bm_conc, px + sx*pw*0.44, py + sy*pd*0.42, Z_ROAD_BOULEVARD, 9.0, 9.0, 20.5, cap_bottom=False)
    for cx_col in range(-45, 46, 18):
        add_box(bm_conc, px + cx_col, py - pd*0.47, Z_ROAD_BOULEVARD, 1.2, 1.2, 18.0, cap_bottom=False)
        add_box(bm_conc, px + cx_col, py + pd*0.47, Z_ROAD_BOULEVARD, 1.2, 1.2, 18.0, cap_bottom=False)
    bank.add_collider("Parking_Deck_MultiStorey", px - pw*0.5, py - pd*0.5, px + pw*0.5, py + pd*0.5, 20.5)

    for name, fx, fy, fw, fd, fh in [
        ("Freight_Terminal_W1", -840.0, 580.0, 145.0, 74.0, 14.5),
        ("Freight_Terminal_W2", -790.0, 795.0, 175.0, 72.0, 15.5),
        ("Freight_Terminal_E1",  790.0, 580.0, 160.0, 74.0, 14.0),
        ("Freight_Terminal_E2",  830.0, 795.0, 165.0, 76.0, 16.0),
    ]:
        add_box(bm_conc, fx, fy, 0.0, fw + 34.0, fd + 28.0, Z_PLAZA_SLAB, cap_bottom=False)
        add_box(bm_ind, fx, fy, Z_PLAZA_SLAB, fw, fd, fh, cap_bottom=False)
        add_box(bm_conc, fx, fy, Z_PLAZA_SLAB + fh, fw*0.78, fd*0.26, 2.2)
        add_box(bm_steel, fx, fy - fd*0.5 - 3.5, 5.2, fw*0.85, 7.0, 0.55)
        add_box(bm_led, fx, fy - fd*0.5 - 2.0, 5.0, fw*0.80, 0.8, 0.18)
        bank.add_collider(name, fx - fw*0.5, fy - fd*0.5, fx + fw*0.5, fy + fd*0.5, fh + 2.3)

    fpx, fpy = 565.0, 785.0
    add_box(bm_road, fpx, fpy, 0.0, 110.0, 78.0, 0.045, cap_bottom=False)
    add_box(bm_steel, fpx - 12.0, fpy - 8.0, 6.6, 46.0, 24.0, 1.3)
    add_box(bm_led, fpx - 12.0, fpy - 8.0, 6.42, 42.0, 18.0, 0.16)
    for sx in (-26.0, -12.0, 2.0):
        for sy in (-15.0, -1.0):
            add_box(bm_conc, fpx + sx, fpy + sy, 0.045, 1.0, 1.0, 6.6, cap_bottom=False)
            add_box(bm_ind, fpx + sx, fpy + sy, 0.045, 1.8, 3.2, 2.2, cap_bottom=False)
    add_box(bm_ind, fpx + 28.0, fpy + 14.0, 0.045, 28.0, 22.0, 6.5, cap_bottom=False)
    bank.add_collider("Fueling_Service_Plaza", fpx - 36.0, fpy - 22.0, fpx + 42.0, fpy + 26.0, 8.0)


def _overlaps_corridors(cx: float, cy: float, sx: float, sy: float) -> bool:
    hx, hy = sx * 0.5 + 16.0, sy * 0.5 + 16.0
    if cx - hx < 42.0 and cx + hx > -42.0:
        return True
    if cx - hx < 188.0 and cx + hx > 132.0:
        return True
    if cy - hy < 1140.0 and cx - hx < 160.0 and cx + hx > -230.0:
        return True
    return False


def build_zone4_tech_park(bank: DistrictMeshBank, py_rng: random.Random) -> None:
    bucket = "Z4_TechPark"
    bm_road = bank.get_bm(bucket, "asphalt")
    bm_plaza = bank.get_bm(bucket, "plaza")
    bm_mid = bank.get_bm(bucket, "midrise")
    bm_glass = bank.get_bm(bucket, "glass")
    bm_conc = bank.get_bm(bucket, "concrete")
    bm_ind = bank.get_bm(bucket, "industrial")
    bm_win = bank.get_bm(bucket, "lights_windows")

    ew_ys = [1220.0, 1520.0, 1820.0, 2080.0]
    ew_spec = [(y, 18.0) for y in ew_ys]
    for by in ew_ys:
        add_box(bm_road, -760.0, by, 0.0, 1440.0, 18.0, Z_ROAD_BOULEVARD, cap_bottom=False)
        add_box(bm_road, 840.0, by, 0.0, 1280.0, 18.0, Z_ROAD_BOULEVARD, cap_bottom=False)
    for bx in (-1240.0, -820.0, -400.0, 460.0, 880.0, 1280.0):
        add_split_ns_road(bm_road, bx, 1070.0, 2090.0, 18.0, ew_spec)
        for ly in range(1140, 2060, 180):
            add_streetlamp(bank, bucket, bx + 10.0, float(ly), Z_ROAD_BOULEVARD, -2.2, 0.0, pole_h=9.5)

    lot_xs = [-1360, -1040, -610, -240, 315, 670, 1080, 1390]
    lot_ys = [1140, 1370, 1670, 1955]
    idx = 0
    for gy in lot_ys:
        for gx in lot_xs:
            cx = float(gx) + py_rng.uniform(-16.0, 16.0)
            cy = float(gy) + py_rng.uniform(-14.0, 14.0)
            sx = py_rng.uniform(48.0, 80.0)
            sy = py_rng.uniform(42.0, 68.0)
            if _overlaps_corridors(cx, cy, sx, sy):
                continue
            idx += 1
            height = py_rng.uniform(18.0, 52.0)
            style = idx % 4
            facade_bm = bm_glass if (idx % 3 == 0) else bm_mid
            add_box(bm_plaza, cx, cy, 0.0, sx + 20.0, sy + 18.0, Z_PLAZA_SLAB, cap_bottom=False)

            if style == 0:
                w1, d1, w2, d2 = sx, sy*0.48, sx*0.46, sy
                add_box(facade_bm, cx, cy + sy*0.26, Z_PLAZA_SLAB, w1, d1, height, cap_bottom=False)
                add_window_shell(bm_win, cx, cy + sy*0.26, 3.0, w1, d1, height - 4.5, offset=0.09)
                h2 = height * 0.78
                add_box(facade_bm, cx - sx*0.27, cy, Z_PLAZA_SLAB, w2, d2, h2, cap_bottom=False)
                add_window_shell(bm_win, cx - sx*0.27, cy, 3.0, w2, d2, h2 - 4.0, offset=0.09)
                add_box(bm_ind, cx, cy + sy*0.26, Z_PLAZA_SLAB + height, w1*0.35, d1*0.45, 3.2)
            elif style == 1:
                pod_h = min(10.5, height * 0.35)
                add_box(bm_conc, cx, cy, Z_PLAZA_SLAB, sx, sy, pod_h, cap_bottom=False)
                add_chamfered_prism(facade_bm, cx, cy, Z_PLAZA_SLAB + pod_h, sx*0.72, sy*0.72, height - pod_h, chamfer=4.0)
                add_window_shell(bm_win, cx, cy, Z_PLAZA_SLAB + pod_h + 1.5, sx*0.72, sy*0.72, height - pod_h - 3.0, chamfer=4.0, offset=0.09)
                add_box(bm_ind, cx, cy, Z_PLAZA_SLAB + height, sx*0.29, sy*0.29, 3.0)
            elif style == 2:
                wd = sy * 0.36
                add_box(facade_bm, cx, cy - sy*0.30, Z_PLAZA_SLAB, sx, wd, height, cap_bottom=False)
                add_window_shell(bm_win, cx, cy - sy*0.30, 3.0, sx, wd, height - 4.0, offset=0.09)
                hb = height * 0.85
                add_box(facade_bm, cx, cy + sy*0.30, Z_PLAZA_SLAB, sx, wd, hb, cap_bottom=False)
                add_window_shell(bm_win, cx, cy + sy*0.30, 3.0, sx, wd, hb - 4.0, offset=0.09)
                add_box(bm_glass, cx, cy, 4.0, sx*0.32, sy*0.34, hb*0.72)
            else:
                mid_h = height * 0.45
                add_box(bm_conc, cx, cy, Z_PLAZA_SLAB, sx*0.65, sy*0.68, mid_h, cap_bottom=False)
                add_chamfered_prism(facade_bm, cx, cy, Z_PLAZA_SLAB + mid_h, sx, sy, height - mid_h, chamfer=3.5)
                add_window_shell(bm_win, cx, cy, Z_PLAZA_SLAB + mid_h + 1.2, sx, sy, height - mid_h - 2.6, chamfer=3.5, offset=0.09)
                add_box(bm_conc, cx, cy, Z_PLAZA_SLAB + height, sx + 0.6, sy + 0.6, 1.1)

            bank.add_collider(f"TechPark_Block_{idx:02d}", cx - sx*0.5, cy - sy*0.5, cx + sx*0.5, cy + sy*0.5, height + 3.2)


def build_hero_diagrid_tower(bank: DistrictMeshBank, bucket: str, cx: float, cy: float) -> None:
    bm_glass = bank.get_bm(bucket, "glass")
    bm_steel = bank.get_bm(bucket, "steel")
    bm_conc = bank.get_bm(bucket, "concrete")
    bm_plaza = bank.get_bm(bucket, "plaza")
    bm_win = bank.get_bm(bucket, "lights_windows")
    bm_led = bank.get_bm(bucket, "lights_leds")

    base_w, shaft_h, spire_h = 56.0, 180.0, 30.0
    total_h = shaft_h + spire_h
    add_box(bm_plaza, cx, cy, 0.0, 96.0, 96.0, Z_PLAZA_SLAB, cap_bottom=False)
    add_chamfered_prism(bm_conc, cx, cy, Z_PLAZA_SLAB, 68.0, 68.0, 12.0, chamfer=10.0)

    tiers = 10
    rings = add_chamfered_prism(
        bm_glass, cx, cy, 12.0, base_w, base_w, shaft_h - 12.0,
        chamfer=11.0, twist_deg=42.0, taper=0.62, segs_z=tiers, slant_dx=9.5, slant_dy=4.0,
    )
    add_window_shell(bm_win, cx, cy, 16.0, base_w, base_w, shaft_h - 24.0, chamfer=11.0, offset=0.12, twist_deg=40.0, taper=0.64, segs_z=tiers)

    n_ring = len(rings[0])
    for t in range(tiers):
        r0, r1 = rings[t], rings[t + 1]
        for i in range(n_ring):
            ni = (i + 1) % n_ring
            p00 = Vector((cx + (r0[i].x - cx)*1.018, cy + (r0[i].y - cy)*1.018, r0[i].z))
            p01 = Vector((cx + (r0[ni].x - cx)*1.018, cy + (r0[ni].y - cy)*1.018, r0[ni].z))
            p10 = Vector((cx + (r1[i].x - cx)*1.018, cy + (r1[i].y - cy)*1.018, r1[i].z))
            p11 = Vector((cx + (r1[ni].x - cx)*1.018, cy + (r1[ni].y - cy)*1.018, r1[ni].z))
            add_strut(bm_steel, p00, p11, radius=0.42)
            add_strut(bm_steel, p01, p10, radius=0.42)
            if t % 2 == 1:
                add_strut(bm_steel, p10, p11, radius=0.38)

    add_chamfered_prism(bm_led, cx, cy, shaft_h - 6.0, base_w*0.65, base_w*0.65, 2.2, chamfer=7.0)
    add_cylinder(bm_steel, cx, cy, shaft_h - 2.0, 2.4, 0.35, spire_h + 2.0, segs=8)
    add_aviation_beacon(bank, bucket, cx, cy, total_h)
    add_aviation_beacon(bank, bucket, cx - 14.0, cy, shaft_h + 5.0)
    add_aviation_beacon(bank, bucket, cx + 14.0, cy, shaft_h + 10.0)
    bank.add_collider("Hero_Apex_Diagrid_210m", cx - 34.0, cy - 34.0, cx + 34.0, cy + 34.0, total_h + 1.0)


def build_skybridge_twins(bank: DistrictMeshBank, bucket: str, cx: float, cy: float, height: float = 156.0) -> None:
    bm_glass = bank.get_bm(bucket, "glass")
    bm_conc = bank.get_bm(bucket, "concrete")
    bm_steel = bank.get_bm(bucket, "steel")
    bm_plaza = bank.get_bm(bucket, "plaza")
    bm_win = bank.get_bm(bucket, "lights_windows")
    bm_led = bank.get_bm(bucket, "lights_leds")

    add_box(bm_plaza, cx, cy, 0.0, 120.0, 74.0, Z_PLAZA_SLAB, cap_bottom=False)
    for side in (-1.0, 1.0):
        tx = cx + side * 30.0
        add_chamfered_prism(bm_conc, tx, cy, Z_PLAZA_SLAB, 42.0, 42.0, 11.0, chamfer=5.0)
        add_chamfered_prism(bm_glass, tx, cy, 11.0, 36.0, 36.0, height - 11.0, chamfer=6.0)
        add_window_shell(bm_win, tx, cy, 14.0, 36.0, 36.0, height - 18.0, chamfer=6.0, offset=0.11)
        add_chamfered_prism(bm_steel, tx, cy, height, 24.0, 24.0, 8.0, chamfer=4.0)
        add_cylinder(bm_steel, tx, cy, height + 8.0, 0.85, 0.25, 14.0, segs=6)
        add_aviation_beacon(bank, bucket, tx, cy, height + 22.0)

    add_box(bm_steel, cx, cy, 102.0, 26.0, 16.0, 2.2)
    add_box(bm_glass, cx, cy, 104.2, 25.0, 14.8, 9.5)
    add_box(bm_steel, cx, cy, 113.7, 26.0, 16.0, 1.8)
    add_box(bm_led, cx, cy, 101.6, 24.0, 15.2, 0.45)
    bank.add_collider("Tower_Skybridge_Twins", cx - 51.0, cy - 22.0, cx + 51.0, cy + 22.0, height + 23.0)


def build_skyline_tower(bank: DistrictMeshBank, bucket: str, name: str, cx, cy, sx, sy, height, arch):
    bm_glass = bank.get_bm(bucket, "glass")
    bm_mid = bank.get_bm(bucket, "midrise")
    bm_conc = bank.get_bm(bucket, "concrete")
    bm_steel = bank.get_bm(bucket, "steel")
    bm_plaza = bank.get_bm(bucket, "plaza")
    bm_win = bank.get_bm(bucket, "lights_windows")
    bm_led = bank.get_bm(bucket, "lights_leds")

    add_box(bm_plaza, cx, cy, 0.0, sx + 22.0, sy + 22.0, Z_PLAZA_SLAB, cap_bottom=False)
    pod_h = 10.0
    add_box(bm_conc, cx, cy, Z_PLAZA_SLAB, sx + 6.0, sy + 6.0, pod_h, cap_bottom=False)
    top_z = height

    if arch == 0:
        h1, h2, h3 = (height - pod_h)*0.48, (height - pod_h)*0.34, (height - pod_h)*0.18
        add_chamfered_prism(bm_glass, cx, cy, pod_h, sx, sy, h1, chamfer=4.0)
        add_window_shell(bm_win, cx, cy, pod_h + 2.0, sx, sy, h1 - 3.5, chamfer=4.0, offset=0.11)
        z2 = pod_h + h1
        add_chamfered_prism(bm_glass, cx, cy, z2, sx*0.78, sy*0.78, h2, chamfer=4.5)
        add_window_shell(bm_win, cx, cy, z2 + 1.5, sx*0.78, sy*0.78, h2 - 3.0, chamfer=4.5, offset=0.11)
        z3 = z2 + h2
        add_chamfered_prism(bm_glass, cx, cy, z3, sx*0.56, sy*0.56, h3, chamfer=4.0)
        add_window_shell(bm_win, cx, cy, z3 + 1.0, sx*0.56, sy*0.56, h3 - 2.0, chamfer=4.0, offset=0.11)
        add_box(bm_led, cx, cy, height - 1.5, sx*0.58, sy*0.58, 1.4)
        sp_h = 16.0 if height >= 120.0 else 9.0
        add_cylinder(bm_steel, cx, cy, height, 1.0, 0.25, sp_h, segs=6)
        top_z = height + sp_h
    elif arch == 1:
        slant = min(18.0, height * 0.12)
        shaft = height - pod_h - slant
        add_chamfered_prism(bm_glass, cx, cy, pod_h, sx, sy, shaft, chamfer=5.5, slant_dx=slant)
        add_window_shell(bm_win, cx, cy, pod_h + 2.5, sx, sy, shaft - slant*0.6 - 3.0, chamfer=5.5, offset=0.11)
        add_box(bm_steel, cx + sx*0.28, cy, height - slant*0.45, sx*0.35, sy*0.55, 3.0)
        add_box(bm_led, cx + sx*0.44, cy, height - slant*0.25, 0.9, sy*0.65, 1.6)
        top_z = height
    elif arch == 2:
        add_chamfered_prism(bm_glass, cx, cy, pod_h, sx, sy, height - pod_h, chamfer=7.5, taper=0.72, segs_z=2)
        add_window_shell(bm_win, cx, cy, pod_h + 3.0, sx, sy, height - pod_h - 7.0, chamfer=7.5, offset=0.11, taper=0.74, segs_z=2)
        add_chamfered_prism(bm_led, cx, cy, height - 3.5, sx*0.66, sy*0.66, 2.2, chamfer=5.0)
        add_chamfered_prism(bm_steel, cx, cy, height, sx*0.52, sy*0.52, 5.5, chamfer=4.0)
        top_z = height + 5.5
    else:
        body_h = height - pod_h
        add_box(bm_mid, cx, cy, pod_h, sx, sy*0.56, body_h, cap_bottom=False)
        add_box(bm_glass, cx, cy, pod_h, sx*0.56, sy, body_h + 4.0, cap_bottom=False)
        add_window_shell(bm_win, cx, cy, pod_h + 2.5, sx*0.56, sy, body_h - 1.0, offset=0.11)
        add_box(bm_conc, cx, cy, height + 4.0, sx*0.46, sy*0.46, 3.5)
        top_z = height + 7.5

    add_aviation_beacon(bank, bucket, cx, cy, top_z)
    bank.add_collider(name, cx - sx*0.5 - 3.0, cy - sy*0.5 - 3.0, cx + sx*0.5 + 3.0, cy + sy*0.5 + 3.0, top_z + 1.1)


def build_zone5_downtown_skyline(bank: DistrictMeshBank, py_rng: random.Random) -> None:
    bucket = "Z5_DowntownSkyline"
    bm_road = bank.get_bm(bucket, "asphalt")
    ew_ys = [2480.0, 2820.0, 3160.0, 3500.0, 3840.0, 4140.0]
    ew_spec = [(y, 20.0) for y in ew_ys]
    for by in ew_ys:
        add_box(bm_road, -680.0, by, 0.0, 1260.0, 20.0, Z_ROAD_BOULEVARD, cap_bottom=False)
        add_box(bm_road, 750.0, by, 0.0, 1080.0, 20.0, Z_ROAD_BOULEVARD, cap_bottom=False)
    for bx in (-1120.0, -720.0, -360.0, 380.0, 760.0, 1140.0):
        add_split_ns_road(bm_road, bx, 2440.0, 4180.0, 20.0, ew_spec)
        for ly in range(2560, 4100, 220):
            add_streetlamp(bank, bucket, bx + 11.0, float(ly), Z_ROAD_BOULEVARD, -2.5, 0.0, pole_h=10.5)

    build_hero_diagrid_tower(bank, bucket, -210.0, 3290.0)
    build_skybridge_twins(bank, bucket, 545.0, 3330.0, 156.0)

    tower_plan = [
        ("Tower_Central_Blade_184m",    -520.0, 3340.0, 52.0, 46.0, 184.0, 1),
        ("Tower_NorthStar_Crown_172m",  -200.0, 3660.0, 50.0, 50.0, 172.0, 0),
        ("Tower_EastBank_Obelisk_168m",  310.0, 3020.0, 48.0, 48.0, 168.0, 2),
        ("Tower_Meridian_Plaza_158m",   -540.0, 2980.0, 54.0, 46.0, 158.0, 3),
        ("Tower_Horizon_One_148m",       320.0, 3680.0, 46.0, 44.0, 148.0, 1),
        ("Tower_Pacific_Exchange_142m", -220.0, 2940.0, 48.0, 44.0, 142.0, 2),
        ("Tower_WestGate_134m",         -880.0, 3310.0, 48.0, 44.0, 134.0, 0),
        ("Tower_Citadel_East_128m",      920.0, 3320.0, 46.0, 46.0, 128.0, 2),
        ("Tower_Commerce_South_122m",   -210.0, 2640.0, 46.0, 42.0, 122.0, 3),
        ("Tower_Liberty_Spire_118m",     560.0, 2660.0, 46.0, 44.0, 118.0, 0),
        ("Tower_Vanguard_North_114m",   -550.0, 3700.0, 44.0, 44.0, 114.0, 1),
        ("Tower_Summit_East_110m",       910.0, 2980.0, 46.0, 42.0, 110.0, 3),
        ("Tower_Grand_Avenue_106m",     -900.0, 2980.0, 46.0, 44.0, 106.0, 2),
        ("Tower_Crown_North_102m",       580.0, 3690.0, 44.0, 42.0, 102.0, 0),
        ("Tower_HarborView_W_96m",      -920.0, 3660.0, 44.0, 40.0,  96.0, 1),
        ("Tower_MetroPoint_E_92m",       930.0, 3660.0, 44.0, 42.0,  92.0, 2),
        ("Tower_SouthPortal_W_88m",     -550.0, 2630.0, 46.0, 40.0,  88.0, 3),
        ("Tower_Gateway_East_84m",       310.0, 2630.0, 44.0, 40.0,  84.0, 0),
        ("Tower_ParkSide_NW_80m",       -540.0, 3990.0, 44.0, 40.0,  80.0, 2),
        ("Tower_Skyline_NE_76m",         320.0, 4010.0, 42.0, 40.0,  76.0, 1),
        ("Tower_EdgeTower_West_72m",   -1210.0, 3150.0, 42.0, 40.0,  72.0, 3),
        ("Tower_EdgeTower_East_68m",    1210.0, 3160.0, 42.0, 38.0,  68.0, 0),
    ]
    for name, cx, cy, sx, sy, h, arch in tower_plan:
        assert not _overlaps_corridors(cx, cy, sx, sy), f"Tower {name} overlaps corridor!"
        jx = cx + py_rng.uniform(-6.0, 6.0)
        jy = cy + py_rng.uniform(-6.0, 6.0)
        build_skyline_tower(bank, bucket, name, jx, jy, sx, sy, h, arch)


# ==============================================================================
# 6. SELF-AUDIT & UNCOMPRESSED GLB + COLLIDER EXPORT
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
    bad_y_verts = pad_viol_verts = 0

    for obj in objects:
        if obj.type != "MESH":
            continue
        mesh = obj.data
        mesh.calc_loop_triangles()
        total_tris += len(mesh.loop_triangles)
        mw = obj.matrix_world
        for v in mesh.vertices:
            co = mw @ v.co
            min_x, max_x = min(min_x, co.x), max(max_x, co.x)
            min_y, max_y = min(min_y, co.y), max(max_y, co.y)
            min_z, max_z = min(min_z, co.z), max(max_z, co.z)
            if co.y < MIN_ALLOWED_Y - 1e-4:
                bad_y_verts += 1
            if (-AIRPORT_PAD_X <= co.x <= AIRPORT_PAD_X) and (-AIRPORT_PAD_Y <= co.y < AIRPORT_PAD_Y - 1e-4):
                pad_viol_verts += 1

    mesh_count = sum(1 for o in bpy.data.objects if o.type == "MESH")
    mat_count = len(bpy.data.materials)
    bump_nodes = sum(
        1 for m in bpy.data.materials if m.use_nodes
        for n in m.node_tree.nodes if n.type == "BUMP"
    )
    trans_glass = sum(
        1 for m in bpy.data.materials if m.use_nodes
        for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"
        and "Transmission Weight" in n.inputs and n.inputs["Transmission Weight"].default_value > 1e-4
    )
    glb_size_mb = glb_path.stat().st_size / (1024.0 * 1024.0)
    verify_glb_no_draco(glb_path)

    colliders = json.loads(collider_path.read_text(encoding="utf-8"))
    for c in colliders:
        assert len(c) == 6 and c[1] < c[3] and c[2] < c[4] and c[5] > 0.0
        assert c[4] <= -MIN_ALLOWED_Y + 1e-2

    print("\n" + "=" * 72)
    print("SELF-AUDIT REPORT — World_City_North_v1")
    print("=" * 72)
    print(f"Blender Version  : {bpy.app.version_string}")
    print(f"World BBox (m)   : X=[{min_x:.2f}, {max_x:.2f}], Y=[{min_y:.2f}, {max_y:.2f}], Z=[{min_z:.2f}, {max_z:.2f}]")
    print(f"Total Triangles  : {total_tris:,} / {MAX_TRIANGLES:,}")
    print(f"Mesh Nodes       : {mesh_count} / {MAX_MESH_NODES}")
    print(f"Materials        : {mat_count} / {MAX_MATERIALS}")
    print(f"ShaderNodeBump   : {bump_nodes} | Transmission Glass: {trans_glass}")
    print(f"Verts Y < 450 m  : {bad_y_verts} | Airport Pad Hits: {pad_viol_verts}")
    print(f"GLB File Size    : {glb_size_mb:.2f} MB / {MAX_GLB_MB:.2f} MB (Draco OFF)")
    print(f"Colliders Count  : {len(colliders)} AABBs -> {collider_path}")
    print("=" * 72 + "\n")

    assert total_tris <= MAX_TRIANGLES
    assert mesh_count <= MAX_MESH_NODES
    assert mat_count <= MAX_MATERIALS
    assert bump_nodes == 0 and trans_glass == 0
    assert bad_y_verts == 0 and pad_viol_verts == 0
    assert glb_size_mb <= MAX_GLB_MB


def main() -> None:
    base_dir = parse_args()
    tex_dir, out_dir = base_dir / "textures", base_dir / "output"
    out_dir.mkdir(parents=True, exist_ok=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    py_rng = random.Random(SEED)
    np_rng = np.random.default_rng(SEED)

    images = generate_all_textures(tex_dir, np_rng)
    materials = create_materials(images)
    bank = DistrictMeshBank(materials)

    build_zone1_interchange(bank)
    build_zone2_metro_viaduct(bank)
    build_zone3_logistics_hotels(bank)
    build_zone4_tech_park(bank, py_rng)
    build_zone5_downtown_skyline(bank, py_rng)

    objects = bank.finalize_to_scene()
    collider_path = out_dir / "city_north_colliders.json"
    bank.colliders.sort(key=lambda row: row[0])
    collider_path.write_text(json.dumps(bank.colliders, indent=2), encoding="utf-8")

    glb_path = out_dir / "World_City_North_v1.glb"
    export_uncompressed_glb(glb_path)
    run_self_audit(objects, glb_path, collider_path)


if __name__ == "__main__":
    main()
