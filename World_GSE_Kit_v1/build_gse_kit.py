#!/usr/bin/env python3
"""
build_gse_kit.py — Standalone deterministic Blender 5.2+/5.3.1+ generator
for SYNC-PILOT 8-Vehicle Airport Ground Support Equipment Kit (World_GSE_Kit_v1).

Outputs (under BASE_DIR = C:\AI_Specialist\World_GSE_Kit_v1 by default):
  - textures/*.png                (512x512 crisp livery/metal/tire PNGs on disk)
  - output/World_GSE_Kit_v1.glb   (uncompressed glTF 2.0, Draco OFF, Y-up)
  - output/gse_manifest.json      (vehicle names, [L, W, H] m, tris, wheel nodes)

Coordinate & Orientation Convention:
  - Each vehicle is its own top-level object centered at (0, 0, 0), resting flush at Z = 0.0000 m,
    facing -Y in Blender (+Z in Godot).
  - Each wheel is a child object of its vehicle with local origin at the axle center
    (wx, wy, R) in Blender / (wx, R, -wy) in Godot so wheel.rotate_x(delta) spins cleanly.

Usage (headless):
  blender --background --python C:\AI_Specialist\World_GSE_Kit_v1\build_gse_kit.py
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
# 1. DETERMINISTIC CONFIGURATION & HARD BUDGETS
# ==============================================================================
SEED = 20260413
DEFAULT_BASE_DIR = Path(r"C:\AI_Specialist\World_GSE_Kit_v1")

MAX_MATERIALS = 8
MAX_TRIANGLES = 28_000
MAX_GLB_MB = 6.0

ATLAS_TILES = {
    "white":       (0, 0), "arff_lime":   (1, 0), "arff_red":    (2, 0), "gse_yellow":  (3, 0),
    "airline_blu": (0, 1), "gse_orange":  (1, 1), "dark_trim":   (2, 1), "hazard_band": (3, 1),
    "checker":     (0, 2), "lug_red":     (1, 2), "lug_navy":    (2, 2), "lug_teal":    (3, 2),
    "lug_mustard": (0, 3), "arff_side":   (1, 3), "bus_side":    (2, 3), "grille":      (3, 3),
}

MAT_ORDER = ["livery", "metal", "rubber", "glass", "head", "tail", "amber", "red_strobe"]
MAT_TO_SLOT = {k: i for i, k in enumerate(MAT_ORDER)}


def parse_args() -> Path:
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--out-dir", type=str, default=str(DEFAULT_BASE_DIR))
    args, _ = parser.parse_known_args(argv)
    return Path(args.out_dir)


def tile_uv_rect(tile_name: str, pad: float = 0.02) -> Tuple[float, float, float, float]:
    col, row = ATLAS_TILES[tile_name]
    return (col * 0.25 + pad, row * 0.25 + pad, (col + 1) * 0.25 - pad, (row + 1) * 0.25 - pad)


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
    S, T = 512, 128
    yy, xx = np.mgrid[0:S, 0:S]
    ly, lx = np.mgrid[0:T, 0:T]
    images: Dict[str, bpy.types.Image] = {}

    # 1) 4x4 GSE Livery Atlas (512x512 RGBA)
    atlas = np.ones((S, S, 4), dtype=np.float32)
    micro = (_box_blur(rng.random((S, S), dtype=np.float32), passes=2) - 0.5) * 0.025

    def fill_tile(name: str, rgb: Tuple[float, float, float]):
        col, row = ATLAS_TILES[name]
        y0, y1, x0, x1 = row*T, (row+1)*T, col*T, (col+1)*T
        for c in range(3):
            atlas[y0:y1, x0:x1, c] = np.clip(rgb[c] + micro[y0:y1, x0:x1], 0.0, 1.0)

    fill_tile("white",       (0.90, 0.91, 0.92))
    fill_tile("arff_lime",   (0.76, 0.87, 0.14))
    fill_tile("arff_red",    (0.78, 0.11, 0.11))
    fill_tile("gse_yellow",  (0.92, 0.72, 0.08))
    fill_tile("airline_blu", (0.11, 0.30, 0.55))
    fill_tile("gse_orange",  (0.90, 0.36, 0.07))
    fill_tile("dark_trim",   (0.15, 0.17, 0.20))

    for lname, lrgb in [
        ("lug_red", (0.72, 0.14, 0.17)), ("lug_navy", (0.12, 0.22, 0.44)),
        ("lug_teal", (0.10, 0.48, 0.46)), ("lug_mustard", (0.80, 0.58, 0.12)),
    ]:
        fill_tile(lname, lrgb)
        col, row = ATLAS_TILES[lname]
        y0, y1, x0, x1 = row*T, (row+1)*T, col*T, (col+1)*T
        rib = np.where((lx % 16) < 3, -0.06, 0.0)
        for c in range(3):
            atlas[y0:y1, x0:x1, c] = np.clip(atlas[y0:y1, x0:x1, c] + rib, 0.0, 1.0)

    col, row = ATLAS_TILES["hazard_band"]
    y0, y1, x0, x1 = row*T, (row+1)*T, col*T, (col+1)*T
    diag = ((lx + ly) // 16) % 2 == 0
    th = np.ones((T, T, 3), dtype=np.float32)
    th[diag] = [0.85, 0.12, 0.10]; th[~diag] = [0.95, 0.95, 0.93]; th[(ly < 10) | (ly >= T - 10)] = [0.12, 0.13, 0.15]
    atlas[y0:y1, x0:x1, :3] = th

    col, row = ATLAS_TILES["checker"]
    y0, y1, x0, x1 = row*T, (row+1)*T, col*T, (col+1)*T
    chk = ((lx // 16) + (ly // 16)) % 2 == 0
    tc = np.zeros((T, T, 3), dtype=np.float32); tc[chk] = [0.95, 0.77, 0.06]; tc[~chk] = [0.08, 0.09, 0.10]
    atlas[y0:y1, x0:x1, :3] = tc

    col, row = ATLAS_TILES["arff_side"]
    y0, y1, x0, x1 = row*T, (row+1)*T, col*T, (col+1)*T
    ta = np.ones((T, T, 3), dtype=np.float32) * np.array([0.76, 0.87, 0.14], dtype=np.float32)
    ta[(ly >= 42) & (ly < 72)] = [0.80, 0.10, 0.10]
    ta[((ly >= 37) & (ly < 42)) | ((ly >= 72) & (ly < 77))] = [0.95, 0.96, 0.96]
    ta[(lx % 32) < 2] *= 0.82
    atlas[y0:y1, x0:x1, :3] = ta

    col, row = ATLAS_TILES["bus_side"]
    y0, y1, x0, x1 = row*T, (row+1)*T, col*T, (col+1)*T
    tb = np.ones((T, T, 3), dtype=np.float32) * np.array([0.90, 0.91, 0.92], dtype=np.float32)
    tb[(ly >= 34) & (ly < 64)] = [0.11, 0.30, 0.55]
    tb[(ly >= 64) & (ly < 72)] = [0.90, 0.70, 0.14]
    tb[ly < 18] = [0.22, 0.25, 0.29]
    atlas[y0:y1, x0:x1, :3] = tb

    col, row = ATLAS_TILES["grille"]
    y0, y1, x0, x1 = row*T, (row+1)*T, col*T, (col+1)*T
    tg = np.ones((T, T, 3), dtype=np.float32) * np.array([0.11, 0.12, 0.14], dtype=np.float32)
    tg[(ly % 12) < 4] = [0.26, 0.28, 0.31]; tg[(lx % 32) < 3] = [0.18, 0.20, 0.23]
    atlas[y0:y1, x0:x1, :3] = tg

    images["livery_atlas"] = _save_rgba_png("Tex_GSE_Livery_Atlas", atlas, tex_dir / "tex_gse_livery_atlas.png", False)

    # 2) Vehicle Panel Normal Map
    p_h = _box_blur(rng.random((S, S), dtype=np.float32), passes=5) * 0.25
    p_h = _box_blur(np.where(((xx % 128) < 2) | ((yy % 128) < 2), p_h - 0.18, p_h), passes=1)
    images["panel_normal"] = _save_rgba_png("Tex_Vehicle_Panel_Normal", _height_to_normal_rgba(p_h, 2.2), tex_dir / "tex_vehicle_panel_normal.png", True)

    # 3) Brushed Aluminum / Bare Metal Albedo + Normal Map (fine directional satin grain, no pebbled foil noise)
    streak = _box_blur(rng.random((S, S), dtype=np.float32), passes=2)
    brushed = sum(np.roll(streak, k, 1) for k in range(-7, 8)) / 15.0
    m_rgba = np.ones((S, S, 4), dtype=np.float32)
    val = np.clip(0.78 + (brushed - 0.5) * 0.10, 0.64, 0.90)
    m_rgba[..., 0], m_rgba[..., 1], m_rgba[..., 2] = val, val*1.01, val*1.03
    images["metal_albedo"] = _save_rgba_png("Tex_Metal_Brushed_RGBA", m_rgba, tex_dir / "tex_metal_brushed_rgba.png", False)
    images["metal_normal"] = _save_rgba_png("Tex_Metal_Brushed_Normal", _height_to_normal_rgba(brushed, 0.70), tex_dir / "tex_metal_brushed_normal.png", True)

    # 4) Rubber Tire Tread Albedo + Normal Map
    rubber = np.ones((S, S, 4), dtype=np.float32)
    t_h = 0.70 + np.where((xx % 64) < 12, -0.25, 0.0) + np.where(((yy + np.abs((xx % 64) - 32)) % 32) < 9, -0.30, 0.0) + _box_blur(rng.random((S, S), dtype=np.float32), passes=2) * 0.10
    rc = np.clip(0.11 + (t_h - 0.5) * 0.05, 0.06, 0.18)
    rubber[..., 0], rubber[..., 1], rubber[..., 2] = rc, rc*1.02, rc*1.05
    images["tire_albedo"] = _save_rgba_png("Tex_Tire_Tread_RGBA", rubber, tex_dir / "tex_tire_tread_rgba.png", False)
    images["tire_normal"] = _save_rgba_png("Tex_Tire_Tread_Normal", _height_to_normal_rgba(t_h, 5.2), tex_dir / "tex_tire_tread_normal.png", True)

    return images


# ==============================================================================
# 3. 8 SHARED PBR MATERIALS (NO ShaderNodeBump, ALPHA-ONLY GLASS)
# ==============================================================================
def _set_bsdf(bsdf, name, val):
    if name in bsdf.inputs:
        bsdf.inputs[name].default_value = val


def _make_mat(name, base_color, metallic, roughness, color_img=None, normal_img=None, normal_strength=0.4, alpha=1.0, emission_color=None, emission_strength=0.0):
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
        if hasattr(mat, "surface_render_method"):
            mat.surface_render_method = "BLENDED"
        if hasattr(mat, "blend_method"):
            try: mat.blend_method = "BLEND"
            except Exception: pass
    if color_img is not None:
        tex = nt.nodes.new("ShaderNodeTexImage"); tex.location = (-360, 180); tex.image = color_img
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    if emission_color is not None and emission_strength > 0.0:
        _set_bsdf(bsdf, "Emission Color", emission_color)
        _set_bsdf(bsdf, "Emission Strength", emission_strength)
    if normal_img is not None:
        ntex = nt.nodes.new("ShaderNodeTexImage"); ntex.location = (-420, -180); ntex.image = normal_img
        nmap = nt.nodes.new("ShaderNodeNormalMap"); nmap.location = (-140, -180)
        nmap.inputs["Strength"].default_value = normal_strength
        nt.links.new(ntex.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def create_materials(images: Dict[str, bpy.types.Image]) -> List[bpy.types.Material]:
    mats = [
        _make_mat("Mat_GSE_Livery",      (0.90, 0.91, 0.92, 1.0), 0.12, 0.36, color_img=images["livery_atlas"], normal_img=images["panel_normal"], normal_strength=0.35),
        _make_mat("Mat_Bare_Metal",      (0.76, 0.77, 0.79, 1.0), 0.86, 0.24, color_img=images["metal_albedo"], normal_img=images["metal_normal"], normal_strength=0.14),
        _make_mat("Mat_Rubber_Tire",     (0.11, 0.11, 0.12, 1.0), 0.00, 0.84, color_img=images["tire_albedo"],  normal_img=images["tire_normal"],  normal_strength=0.65),
        _make_mat("Mat_Vehicle_Glass",   (0.06, 0.11, 0.16, 1.0), 0.15, 0.06, alpha=0.68),
        _make_mat("Lights_Vehicle_Head", (0.96, 0.98, 1.00, 1.0), 0.00, 0.12, emission_color=(0.95, 0.98, 1.00, 1.0), emission_strength=8.0),
        _make_mat("Lights_Vehicle_Tail", (0.95, 0.08, 0.06, 1.0), 0.00, 0.15, emission_color=(1.00, 0.06, 0.04, 1.0), emission_strength=6.0),
        _make_mat("Lights_Amber_Beacon", (1.00, 0.62, 0.04, 1.0), 0.00, 0.12, emission_color=(1.00, 0.58, 0.02, 1.0), emission_strength=10.0),
        _make_mat("Lights_Red_Strobe",   (1.00, 0.05, 0.04, 1.0), 0.00, 0.10, emission_color=(1.00, 0.04, 0.03, 1.0), emission_strength=12.0),
    ]
    assert len(mats) <= MAX_MATERIALS
    return mats


# ==============================================================================
# 4. BMESH HARD-SURFACE BUILDER (EXACT OUTWARD CCW + HIERARCHICAL WHEELS)
# ==============================================================================
class VehicleBuilder:
    def __init__(self, name: str, mats: List[bpy.types.Material]):
        self.name = name
        self.mats = mats
        self.bm = bmesh.new()
        self.bm.loops.layers.uv.verify()
        self.wheels: List[Tuple[str, Tuple[float, float, float], bmesh.types.BMesh]] = []

    def add_poly(self, mat_key: str, pts, custom_uvs=None, target_bm=None, smooth: bool = False):
        bm = self.bm if target_bm is None else target_bm
        verts = [bm.verts.new(p) for p in pts]
        face = bm.faces.new(verts)
        face.material_index = MAT_TO_SLOT[mat_key]
        face.smooth = smooth
        if custom_uvs is not None:
            uv_layer = bm.loops.layers.uv.verify()
            for loop, uv in zip(face.loops, custom_uvs):
                loop[uv_layer].uv = uv
            face.tag = True

    def add_face_verts(self, mat_key: str, verts, custom_uvs=None, target_bm=None, smooth: bool = True):
        bm = self.bm if target_bm is None else target_bm
        face = bm.faces.new(verts)
        face.material_index = MAT_TO_SLOT[mat_key]
        face.smooth = smooth
        if custom_uvs is not None:
            uv_layer = bm.loops.layers.uv.verify()
            for loop, uv in zip(face.loops, custom_uvs):
                loop[uv_layer].uv = uv
            face.tag = True

    def _finish_bm(self, bm: bmesh.types.BMesh, name: str) -> bpy.types.Object:
        bm.normal_update()
        uv_layer = bm.loops.layers.uv.verify()
        for face in bm.faces:
            if face.tag:
                continue
            n = face.normal
            ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
            for loop in face.loops:
                co = loop.vert.co
                u, v = (co.x*0.5, co.y*0.5) if (az >= ax and az >= ay) else ((co.y*0.5, co.z*0.5) if ax >= ay else (co.x*0.5, co.z*0.5))
                loop[uv_layer].uv = (u, v)
        mesh = bpy.data.meshes.new(name)
        bm.to_mesh(mesh)
        bm.free()
        for m in self.mats:
            mesh.materials.append(m)
        mesh.update()
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        return obj

    def finalize(self) -> bpy.types.Object:
        root = self._finish_bm(self.bm, self.name)
        for wname, loc, wbm in self.wheels:
            wobj = self._finish_bm(wbm, wname)
            wobj.parent = root
            wobj.location = loc
        return root


def _quad_uv(tile):
    if tile is None: return None
    u0, v0, u1, v1 = tile_uv_rect(tile)
    return [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]


def add_box(vb: VehicleBuilder, mat_key, cx, cy, z0, sx, sy, sz, tile=None, tile_side=None, tile_front=None, tile_top=None):
    hx, hy, z1 = sx*0.5, sy*0.5, z0 + sz
    v0, v1, v2, v3 = (cx-hx, cy-hy, z0), (cx+hx, cy-hy, z0), (cx+hx, cy+hy, z0), (cx-hx, cy+hy, z0)
    v4, v5, v6, v7 = (cx-hx, cy-hy, z1), (cx+hx, cy-hy, z1), (cx+hx, cy+hy, z1), (cx-hx, cy+hy, z1)
    uv_def, uv_side, uv_front, uv_top = _quad_uv(tile), _quad_uv(tile_side or tile), _quad_uv(tile_front or tile), _quad_uv(tile_top or tile)
    vb.add_poly(mat_key, [v0, v1, v5, v4], uv_front)
    vb.add_poly(mat_key, [v1, v2, v6, v5], uv_side)
    vb.add_poly(mat_key, [v2, v3, v7, v6], uv_def)
    vb.add_poly(mat_key, [v3, v0, v4, v7], uv_side)
    vb.add_poly(mat_key, [v3, v2, v1, v0], uv_def)
    vb.add_poly(mat_key, [v4, v5, v6, v7], uv_top)


def add_side_panels(vb, mat_key, half_x, cy, z0, sy, sz, thickness=0.03, tile=None):
    for side in (-1.0, 1.0):
        add_box(vb, mat_key, side*(half_x + thickness*0.4), cy, z0, thickness, sy, sz, tile=tile, tile_side=tile)


def add_beveled_box(vb, mat_key, cx, cy, z0, sx, sy, sz, bevel=0.06, tile=None, tile_side=None, tile_top=None):
    b = min(bevel, sx*0.22, sy*0.22, sz*0.22)
    if b <= 0.005:
        add_box(vb, mat_key, cx, cy, z0, sx, sy, sz, tile=tile, tile_side=tile_side, tile_top=tile_top)
        return
    hx, hy, z1 = sx*0.5, sy*0.5, z0 + sz
    def oct_r(rx, ry, z):
        return [(cx-rx+b, cy-ry, z), (cx+rx-b, cy-ry, z), (cx+rx, cy-ry+b, z), (cx+rx, cy+ry-b, z),
                (cx+rx-b, cy+ry, z), (cx-rx+b, cy+ry, z), (cx-rx, cy+ry-b, z), (cx-rx, cy-ry+b, z)]
    r0, r1, r2, r3 = oct_r(hx-b, hy-b, z0), oct_r(hx, hy, z0+b), oct_r(hx, hy, z1-b), oct_r(hx-b, hy-b, z1)
    uv_def, uv_side = _quad_uv(tile), _quad_uv(tile_side or tile)
    for ra, rb, is_mid in [(r0, r1, False), (r1, r2, True), (r2, r3, False)]:
        for i in range(8):
            ni = (i + 1) % 8
            vb.add_poly(mat_key, [ra[i], ra[ni], rb[ni], rb[i]], uv_side if (is_mid and i in (2, 6)) else uv_def)
    if tile_top or tile:
        u0, v0, u1, v1 = tile_uv_rect(tile_top or tile)
        uc, vc, ur, vr = 0.5*(u0+u1), 0.5*(v0+v1), 0.48*(u1-u0), 0.48*(v1-v0)
        cap_uv = [(uc + ur*((p[0]-cx)/max(hx,1e-4)), vc + vr*((p[1]-cy)/max(hy,1e-4))) for p in r3]
        vb.add_poly(mat_key, r3, cap_uv)
        vb.add_poly(mat_key, list(reversed(r0)), list(reversed(cap_uv)))
    else:
        vb.add_poly(mat_key, r3)
        vb.add_poly(mat_key, list(reversed(r0)))


def add_profile_extrude(vb, mat_key, pts_yz, half_w, bevel_x=0.06, tile=None, tile_side=None, tile_top=None):
    n = len(pts_yz)
    cy_c, cz_c = sum(p[0] for p in pts_yz)/n, sum(p[1] for p in pts_yz)/n
    inset = []
    for y, z in pts_yz:
        dy, dz = y - cy_c, z - cz_c
        l = math.hypot(dy, dz)
        sc = max(0.88, (l - bevel_x*0.75)/max(l, 1e-4))
        inset.append((cy_c + dy*sc, cz_c + dz*sc))
    x_in = max(0.02, half_w - bevel_x)
    rings = [[(-half_w, y, z) for y, z in inset], [(-x_in, y, z) for y, z in pts_yz],
             [(+x_in, y, z) for y, z in pts_yz], [(+half_w, y, z) for y, z in inset]]
    uv_def, uv_top = _quad_uv(tile), _quad_uv(tile_top or tile)
    for r_i in range(3):
        ra, rb = rings[r_i], rings[r_i+1]
        for i in range(n):
            ni = (i + 1) % n
            dy_s, dz_s = pts_yz[ni][0] - pts_yz[i][0], pts_yz[ni][1] - pts_yz[i][1]
            is_top = (r_i == 1 and dy_s < -0.1 and abs(dz_s) < abs(dy_s)*0.5)
            vb.add_poly(mat_key, [ra[i], ra[ni], rb[ni], rb[i]], uv_top if is_top else uv_def)
    y_min, y_max = min(p[0] for p in pts_yz), max(p[0] for p in pts_yz)
    z_min, z_max = min(p[1] for p in pts_yz), max(p[1] for p in pts_yz)
    st = tile_side or tile
    if st:
        u0, v0, u1, v1 = tile_uv_rect(st)
        uv_cap = [(u0 + (u1-u0)*((y-y_min)/max(y_max-y_min,1e-4)), v0 + (v1-v0)*((z-z_min)/max(z_max-z_min,1e-4))) for y, z in inset]
        vb.add_poly(mat_key, rings[3], uv_cap)
        vb.add_poly(mat_key, list(reversed(rings[0])), list(reversed(uv_cap)))
    else:
        vb.add_poly(mat_key, rings[3])
        vb.add_poly(mat_key, list(reversed(rings[0])))


def add_cylinder_z(vb, mat_key, cx, cy, z0, r_bot, r_top, height, segs=12, tile=None):
    z1 = z0 + height
    bot = [(cx + r_bot*math.cos(2*math.pi*i/segs), cy + r_bot*math.sin(2*math.pi*i/segs), z0) for i in range(segs)]
    top = [(cx + r_top*math.cos(2*math.pi*i/segs), cy + r_top*math.sin(2*math.pi*i/segs), z1) for i in range(segs)]
    bot_v = [vb.bm.verts.new(p) for p in bot]
    top_v = [vb.bm.verts.new(p) for p in top]
    uv = _quad_uv(tile)
    for i in range(segs):
        ni = (i + 1) % segs
        vb.add_face_verts(mat_key, [bot_v[i], bot_v[ni], top_v[ni], top_v[i]], uv, smooth=True)
    c_uv = [(0.5*(tile_uv_rect(tile)[0]+tile_uv_rect(tile)[2]), 0.5*(tile_uv_rect(tile)[1]+tile_uv_rect(tile)[3]))]*segs if tile else None
    vb.add_poly(mat_key, list(reversed(bot)), c_uv, smooth=False)
    vb.add_poly(mat_key, top, c_uv, smooth=False)


def add_cylinder_y(vb, mat_key, cx, y0, y1, cz, rx, rz, segs=20, tile=None, dome_end=0.0):
    r0 = [(cx + rx*math.cos(2*math.pi*i/segs), y0, cz + rz*math.sin(2*math.pi*i/segs)) for i in range(segs)]
    r1 = [(cx + rx*math.cos(2*math.pi*i/segs), y1, cz + rz*math.sin(2*math.pi*i/segs)) for i in range(segs)]
    r0_v = [vb.bm.verts.new(p) for p in r0]
    r1_v = [vb.bm.verts.new(p) for p in r1]
    uv_rect = tile_uv_rect(tile) if tile else None
    for i in range(segs):
        ni = (i + 1) % segs
        if uv_rect:
            u0, v0, u1, v1 = uv_rect
            ua, ub = u0 + (u1-u0)*(i/segs), u0 + (u1-u0)*((i+1)/segs)
            uvs = [(ua, v0), (ub, v0), (ub, v1), (ua, v1)]
        else:
            uvs = [(i/segs*2.0, 0.0), ((i+1)/segs*2.0, 0.0), ((i+1)/segs*2.0, 2.0), (i/segs*2.0, 2.0)]
        vb.add_face_verts(mat_key, [r0_v[i], r1_v[i], r1_v[ni], r0_v[ni]], uvs, smooth=True)
    if dome_end > 0.01:
        # Multi-ring smooth ellipsoidal dished heads sharing boundary vertices with the barrel.
        # Use uniform planar (x, z) UVs so brushed-metal normal maps never pinch or dimple at the dome.
        thetas = (math.radians(20.0), math.radians(40.0), math.radians(60.0), math.radians(76.0))
        def _dome_uv(v):
            co = v.co
            return ((co.x - cx) * 0.28, (co.z - cz) * 0.28)
        for end_y, base_rv, sign in [(y0, r0_v, -1.0), (y1, r1_v, +1.0)]:
            prev_rv = base_rv
            for th in thetas:
                ct, st = math.cos(th), math.sin(th)
                curr_y = end_y + sign * dome_end * st
                curr_rv = [vb.bm.verts.new((cx + rx*ct*math.cos(2*math.pi*i/segs), curr_y, cz + rz*ct*math.sin(2*math.pi*i/segs))) for i in range(segs)]
                for i in range(segs):
                    ni = (i + 1) % segs
                    vs = [prev_rv[i], curr_rv[i], curr_rv[ni], prev_rv[ni]] if sign > 0 else [prev_rv[ni], curr_rv[ni], curr_rv[i], prev_rv[i]]
                    vb.add_face_verts(mat_key, vs, [_dome_uv(v) for v in vs], smooth=True)
                prev_rv = curr_rv
            tip_v = vb.bm.verts.new((cx, end_y + sign*dome_end, cz))
            for i in range(segs):
                ni = (i + 1) % segs
                vs = [prev_rv[i], tip_v, prev_rv[ni]] if sign > 0 else [prev_rv[ni], tip_v, prev_rv[i]]
                vb.add_face_verts(mat_key, vs, [_dome_uv(v) for v in vs], smooth=True)
    else:
        vb.add_poly(mat_key, list(reversed(r1)), smooth=False)
        vb.add_poly(mat_key, r0, smooth=False)


def add_strut(vb, mat_key, p0, p1, radius=0.05, tile=None):
    vp0, vp1 = Vector(p0), Vector(p1)
    d = vp1 - vp0
    if d.length < 1e-4: return
    u = d.normalized()
    up = Vector((0.0, 0.0, 1.0)) if abs(u.z) < 0.92 else Vector((1.0, 0.0, 0.0))
    right = u.cross(up).normalized() * radius
    fwd = right.cross(u).normalized() * radius
    offs = [right + fwd, right - fwd, -right - fwd, -right + fwd]
    v0, v1 = [tuple(vp0 + o) for o in offs], [tuple(vp1 + o) for o in offs]
    uv = _quad_uv(tile)
    for i in range(4):
        ni = (i + 1) % 4
        vb.add_poly(mat_key, [v0[i], v0[ni], v1[ni], v1[i]], uv)


def add_wheel_child(vb: VehicleBuilder, wname, wx, wy, radius, width, segs=20, outward_sign=1.0):
    assert segs % 4 == 0, "Wheel segs must be divisible by 4 for exact Z=0.0000 tire contact!"
    wbm = bmesh.new(); wbm.loops.layers.uv.verify()
    hw, r_sh, r_rim, r_hub, x_tr = width*0.5, radius*0.92, radius*0.56, radius*0.24, width*0.40
    prof = [(-hw*0.78, r_rim), (-hw, r_sh), (-x_tr, radius), (+x_tr, radius), (+hw, r_sh), (+hw*0.78, r_rim)]
    rings = [[wbm.verts.new((xp, rp*math.cos(2*math.pi*i/segs), rp*math.sin(2*math.pi*i/segs))) for i in range(segs)] for xp, rp in prof]
    for p_i in range(len(prof) - 1):
        ra, rb = rings[p_i], rings[p_i+1]
        for i in range(segs):
            ni = (i + 1) % segs
            ua, ub = i/segs*2.0, (i+1)/segs*2.0
            vb.add_face_verts("rubber", [ra[i], ra[ni], rb[ni], rb[i]], [(ua, p_i*0.25), (ub, p_i*0.25), (ub, (p_i+1)*0.25), (ua, (p_i+1)*0.25)], target_bm=wbm, smooth=True)
    for side in (-1.0, 1.0):
        xe = side*hw*0.78
        xd = side*(hw*0.44 if side*outward_sign > 0 else hw*0.62)
        xc = side*hw*0.68
        re = [(xe, r_rim*math.cos(2*math.pi*i/segs), r_rim*math.sin(2*math.pi*i/segs)) for i in range(segs)]
        rd = [(xd, r_hub*math.cos(2*math.pi*i/segs), r_hub*math.sin(2*math.pi*i/segs)) for i in range(segs)]
        rc = [(xc, r_hub*0.75*math.cos(2*math.pi*i/segs), r_hub*0.75*math.sin(2*math.pi*i/segs)) for i in range(segs)]
        for i in range(segs):
            ni = (i + 1) % segs
            if side > 0:
                vb.add_poly("metal", [re[i], re[ni], rd[ni], rd[i]], target_bm=wbm)
                vb.add_poly("metal", [rd[i], rd[ni], rc[ni], rc[i]], target_bm=wbm)
            else:
                vb.add_poly("metal", [re[ni], re[i], rd[i], rd[ni]], target_bm=wbm)
                vb.add_poly("metal", [rd[ni], rd[i], rc[i], rc[ni]], target_bm=wbm)
        vb.add_poly("metal", rc if side > 0 else list(reversed(rc)), target_bm=wbm)
    vb.wheels.append((wname, (wx, wy, radius), wbm))


def add_wheel_well_tub(vb, wx, wy, r_wheel, w_wheel, half_w_body):
    r_arch = r_wheel + 0.08
    z_top = r_wheel + r_arch
    x_in = wx - w_wheel*0.58 if wx > 0 else wx + w_wheel*0.58
    add_box(vb, "livery", x_in, wy, r_wheel*0.45, 0.06, r_arch*2.02, r_arch*1.12, tile="dark_trim")
    add_box(vb, "livery", (wx + x_in)*0.5, wy, z_top, abs(half_w_body - abs(x_in)) + 0.02, r_arch*2.02, 0.05, tile="dark_trim")


def add_mirrors_and_wipers(vb, cab_hw, y_ws, z_ws_bot, z_mir):
    for side in (-1.0, 1.0):
        p0 = (side*cab_hw, y_ws + 0.25, z_mir)
        p1 = (side*(cab_hw + 0.16), y_ws + 0.14, z_mir + 0.04)
        add_strut(vb, "metal", p0, p1, radius=0.016)
        add_beveled_box(vb, "livery", p1[0], p1[1], p1[2] - 0.14, 0.06, 0.10, 0.26, bevel=0.012, tile="dark_trim")
    for sx in (-cab_hw*0.42, cab_hw*0.18):
        add_strut(vb, "metal", (sx, y_ws - 0.02, z_ws_bot + 0.04), (sx + 0.38, y_ws - 0.01, z_ws_bot + 0.22), radius=0.013)


def add_head_tail_lights(vb, hw, y_front, y_rear, z_head, z_tail):
    for side in (-1.0, 1.0):
        lx = side * (hw - 0.28)
        add_box(vb, "head", lx, y_front - 0.02, z_head, 0.34, 0.05, 0.16)
        add_box(vb, "tail", lx, y_rear + 0.02, z_tail, 0.32, 0.05, 0.16)


def add_beacon(vb, mat_key, cx, cy, z_base, r=0.095, h=0.17):
    add_cylinder_z(vb, "livery", cx, cy, z_base, r*1.15, r*1.05, 0.05, segs=10, tile="dark_trim")
    add_cylinder_z(vb, mat_key, cx, cy, z_base + 0.05, r, r*0.85, h, segs=10)


# ==============================================================================
# 5. ALL 8 REALISTIC AIRPORT GSE VEHICLES (CENTERED (0,0,0), Z=0.0, FACING -Y)
# ==============================================================================
def build_1_jet_fuel_tanker(mats):
    vb = VehicleBuilder("GSE_Jet_Fuel_Tanker", mats)
    hw, r_w, w_w = 2.55*0.5, 0.52, 0.34
    for nl, nr, ay in [("FL", "FR", -4.45), ("ML", "MR", -1.85), ("RL1", "RR1", 3.05), ("RL2", "RR2", 4.45)]:
        add_wheel_child(vb, f"Wheel_{nl}", +(hw-0.19), ay, r_w, w_w, 20, +1.0)
        add_wheel_child(vb, f"Wheel_{nr}", -(hw-0.19), ay, r_w, w_w, 20, -1.0)
        add_wheel_well_tub(vb, +(hw-0.19), ay, r_w, w_w, hw)
        add_wheel_well_tub(vb, -(hw-0.19), ay, r_w, w_w, hw)
    add_box(vb, "livery", 0.0, -3.20, 0.52, 1.30, 5.10, 0.34, tile="dark_trim")
    add_box(vb, "livery", 0.0, -5.56, 0.42, 2.48, 0.38, 0.68, tile="dark_trim")
    add_cylinder_z(vb, "metal", 0.0, -1.85, 0.86, 0.52, 0.52, 0.18, 12)
    add_box(vb, "livery", 0.0, +1.95, 0.88, 1.40, 7.50, 0.32, tile="dark_trim")
    add_profile_extrude(vb, "livery", [(-5.68, 1.12), (-3.45, 1.12), (-3.45, 2.86), (-5.28, 2.86), (-5.68, 1.82)], hw-0.05, 0.07, "white", "white", "white")
    add_box(vb, "livery", 0.0, -3.65, 0.52, 2.38, 0.36, 0.60, tile="dark_trim")
    add_box(vb, "livery", 0.0, -5.69, 1.16, 1.78, 0.05, 0.52, tile="grille")
    add_profile_extrude(vb, "glass", [(-5.66, 1.84), (-5.45, 1.84), (-5.18, 2.68), (-5.32, 2.68)], hw-0.16, 0.02)
    add_side_panels(vb, "glass", hw-0.06, -4.45, 1.84, 1.35, 0.80, 0.03)
    add_mirrors_and_wipers(vb, hw-0.05, -5.58, 1.84, 2.24)
    add_beacon(vb, "amber", 0.0, -4.45, 2.86, 0.11, 0.20)
    add_cylinder_y(vb, "metal", 0.0, -2.55, +5.15, 2.12, 1.22, 0.95, 36, dome_end=0.32)
    add_side_panels(vb, "livery", 1.22, +1.30, 1.94, 7.10, 0.36, 0.03, tile="hazard_band")
    for sy in (-1.20, 0.80, 2.60, 4.40):
        add_box(vb, "livery", 0.0, sy, 1.15, 1.85, 0.24, 0.42, tile="dark_trim")
    add_box(vb, "metal", 0.0, +1.30, 3.06, 0.72, 6.80, 0.06)
    for side in (-1.0, 1.0):
        add_strut(vb, "metal", (side*0.42, -2.0, 3.33), (side*0.42, +4.6, 3.33), 0.022)
        for py in (-2.0, 0.2, 2.4, 4.6):
            add_strut(vb, "metal", (side*0.42, py, 3.04), (side*0.42, py, 3.33), 0.020)
    add_beveled_box(vb, "livery", 0.0, +0.55, 0.46, 2.42, 2.65, 1.02, 0.04, "gse_orange", "gse_orange")
    add_box(vb, "metal", +1.22, +0.15, 0.62, 0.06, 1.25, 0.72)
    add_cylinder_y(vb, "rubber", +1.10, +0.95, +1.55, 0.92, 0.34, 0.34, 20)
    add_box(vb, "livery", 0.0, +5.58, 0.46, 2.48, 0.28, 0.38, tile="dark_trim")
    add_beacon(vb, "amber", 0.0, +5.10, 3.08, 0.10, 0.18)
    add_head_tail_lights(vb, hw-0.08, -5.73, +5.73, 0.62, 0.60)
    return vb.finalize()


def build_2_pushback_tug(mats):
    vb = VehicleBuilder("GSE_Pushback_Tug", mats)
    hw, r_w, w_w = 1.50, 0.46, 0.42
    for nl, nr, ay in [("FL", "FR", -1.48), ("RL", "RR", +1.48)]:
        add_wheel_child(vb, f"Wheel_{nl}", +(hw-0.22), ay, r_w, w_w, 20, +1.0)
        add_wheel_child(vb, f"Wheel_{nr}", -(hw-0.22), ay, r_w, w_w, 20, -1.0)
        add_wheel_well_tub(vb, +(hw-0.22), ay, r_w, w_w, hw)
        add_wheel_well_tub(vb, -(hw-0.22), ay, r_w, w_w, hw)
    add_profile_extrude(vb, "livery", [(-2.60, 0.28), (+0.25, 0.28), (+0.25, 1.12), (-0.85, 1.12), (-1.20, 1.48), (-2.18, 1.48), (-2.60, 0.92)], 0.98, 0.08, "gse_yellow", "gse_yellow", "gse_yellow")
    for side in (-1.0, 1.0):
        add_beveled_box(vb, "livery", side*1.23, -2.32, 0.28, 0.54, 0.52, 0.78, 0.04, "gse_yellow")
        add_beveled_box(vb, "livery", side*1.23, -1.48, 0.98, 0.54, 1.14, 0.20, 0.04, "gse_yellow")
        add_beveled_box(vb, "livery", side*1.09, +0.02, 0.28, 0.82, 1.82, 0.84, 0.05, "gse_yellow")
        add_beveled_box(vb, "livery", side*1.09, +1.48, 0.98, 0.82, 1.14, 0.20, 0.04, "gse_yellow")
        add_beveled_box(vb, "livery", side*1.09, +2.32, 0.28, 0.82, 0.56, 0.84, 0.05, "gse_yellow")
        add_box(vb, "livery", side*1.09, +2.59, 0.36, 0.72, 0.04, 0.65, tile="hazard_band")
        add_box(vb, "metal", side*0.62, +1.35, 0.32, 0.14, 1.65, 0.30)
    add_beveled_box(vb, "livery", 0.0, -2.56, 0.22, 2.94, 0.18, 0.30, 0.04, "dark_trim")
    add_box(vb, "livery", 0.0, -2.60, 0.56, 1.70, 0.04, 0.28, tile="grille")
    add_profile_extrude(vb, "glass", [(-2.46, 0.98), (-1.15, 0.98), (-1.24, 1.44), (-2.14, 1.44)], 0.92, 0.02)
    add_strut(vb, "metal", (-0.45, -2.38, 1.04), (+0.05, -2.26, 1.26), 0.014)
    add_beacon(vb, "amber", -0.82, -1.65, 1.47, 0.09, 0.14)
    add_beacon(vb, "amber", +0.82, -1.65, 1.47, 0.09, 0.14)
    add_head_tail_lights(vb, hw-0.12, -2.60, +2.60, 0.64, 0.82)
    return vb.finalize()


def build_3_baggage_tractor_train(mats):
    vb = VehicleBuilder("GSE_Baggage_Tractor_Train", mats)
    for nl, nr, ay in [("Tug_FL", "Tug_FR", -5.05), ("Tug_RL", "Tug_RR", -3.45)]:
        add_wheel_child(vb, f"Wheel_{nl}", +0.64, ay, 0.30, 0.22, 16, +1.0)
        add_wheel_child(vb, f"Wheel_{nr}", -0.64, ay, 0.30, 0.22, 16, -1.0)
    add_box(vb, "livery", 0.0, -4.30, 0.22, 0.98, 2.75, 0.42, tile="dark_trim")
    add_profile_extrude(vb, "livery", [(-5.70, 0.64), (-2.90, 0.64), (-2.90, 1.04), (-4.70, 1.04), (-5.20, 0.92), (-5.70, 0.78)], 0.77, 0.05, "gse_orange", "gse_orange", "gse_orange")
    add_beveled_box(vb, "livery", 0.0, -4.25, 0.24, 1.50, 0.92, 0.42, 0.03, "gse_orange")
    add_box(vb, "livery", 0.0, -5.66, 0.22, 1.48, 0.14, 0.44, tile="dark_trim")
    add_beveled_box(vb, "livery", 0.0, -4.05, 1.84, 1.40, 1.65, 0.09, 0.02, "white")
    for sx in (-0.64, +0.64):
        add_strut(vb, "metal", (sx, -4.82, 0.98), (sx, -4.72, 1.86), 0.032)
        add_strut(vb, "metal", (sx, -3.28, 1.02), (sx, -3.28, 1.86), 0.032)
    add_box(vb, "glass", 0.0, -4.77, 1.04, 1.24, 0.05, 0.78)
    add_box(vb, "livery", 0.0, -3.85, 1.04, 1.10, 0.45, 0.42, tile="dark_trim")
    add_beacon(vb, "amber", 0.0, -4.05, 1.92, 0.08, 0.13)
    add_head_tail_lights(vb, 0.76, -5.70, -2.90, 0.66, 0.76)

    cart_centers, cart_len, cart_hw = [-0.45, +3.85], 3.55, 0.825
    lug_tiles = ["lug_red", "lug_navy", "lug_teal", "lug_mustard"]
    add_strut(vb, "metal", (0.0, -2.92, 0.48), (0.0, cart_centers[0] - cart_len*0.5, 0.50), 0.045)
    add_strut(vb, "metal", (0.0, cart_centers[0] + cart_len*0.5, 0.50), (0.0, cart_centers[1] - cart_len*0.5, 0.50), 0.045)
    for c_idx, cy in enumerate(cart_centers, start=1):
        for nl, nr, dy in [(f"Cart{c_idx}_FL", f"Cart{c_idx}_FR", -1.25), (f"Cart{c_idx}_RL", f"Cart{c_idx}_RR", +1.25)]:
            add_wheel_child(vb, f"Wheel_{nl}", +(cart_hw-0.12), cy+dy, 0.22, 0.16, 16, +1.0)
            add_wheel_child(vb, f"Wheel_{nr}", -(cart_hw-0.12), cy+dy, 0.22, 0.16, 16, -1.0)
        add_beveled_box(vb, "metal", 0.0, cy, 0.48, cart_hw*2.0, cart_len, 0.12, 0.02)
        add_box(vb, "livery", 0.0, cy - cart_len*0.5 + 0.04, 0.60, cart_hw*1.92, 0.07, 1.28, tile="white")
        add_box(vb, "livery", 0.0, cy + cart_len*0.5 - 0.04, 0.60, cart_hw*1.92, 0.07, 1.28, tile="white")
        add_beveled_box(vb, "metal", 0.0, cy, 1.88, cart_hw*2.04, cart_len+0.08, 0.08, 0.02)
        for sx in (-cart_hw+0.05, +cart_hw-0.05):
            add_strut(vb, "metal", (sx, cy - cart_len*0.47, 0.80), (sx, cy + cart_len*0.47, 0.80), 0.025)
            for dy in (-cart_len*0.46, 0.0, +cart_len*0.46):
                add_strut(vb, "metal", (sx, cy+dy, 0.58), (sx, cy+dy, 1.90), 0.028)
        for s_i in range(8):
            row, col = s_i // 4, s_i % 4
            sx_l = -0.34 if (col % 2 == 0) else +0.34
            sy_l = cy - 1.15 + (col // 2)*1.15 + (0.45 if row == 1 else 0.0)
            add_beveled_box(vb, "livery", sx_l, sy_l, 0.60 + row*0.44, 0.54, 0.76, 0.40, 0.04, lug_tiles[(c_idx*3+s_i)%4])
        if c_idx == 2:
            for side in (-1.0, 1.0):
                add_box(vb, "tail", side*(cart_hw-0.18), cy + cart_len*0.5 + 0.02, 0.52, 0.18, 0.04, 0.10)
    return vb.finalize()


def build_4_catering_truck(mats):
    vb = VehicleBuilder("GSE_Catering_Truck", mats)
    hw, r_w, w_w = 2.55*0.5, 0.50, 0.32
    for nl, nr, ay in [("FL", "FR", -3.15), ("RL", "RR", +2.55)]:
        add_wheel_child(vb, f"Wheel_{nl}", +(hw-0.19), ay, r_w, w_w, 20, +1.0)
        add_wheel_child(vb, f"Wheel_{nr}", -(hw-0.19), ay, r_w, w_w, 20, -1.0)
        add_wheel_well_tub(vb, +(hw-0.19), ay, r_w, w_w, hw)
        add_wheel_well_tub(vb, -(hw-0.19), ay, r_w, w_w, hw)
    add_box(vb, "livery", 0.0, 0.0, 0.52, 1.48, 8.85, 0.34, tile="dark_trim")
    add_box(vb, "livery", 0.0, -4.42, 0.42, 2.48, 0.34, 0.66, tile="dark_trim")
    add_box(vb, "livery", 0.0, +4.48, 0.44, 2.48, 0.24, 0.36, tile="dark_trim")
    for ox in (-1.08, 1.08):
        for oy in (-1.80, +3.75):
            add_box(vb, "livery", ox, oy, 0.28, 0.18, 0.18, 0.58, tile="gse_yellow")
    add_profile_extrude(vb, "livery", [(-4.58, 1.08), (-2.40, 1.08), (-2.40, 2.56), (-4.24, 2.56), (-4.58, 1.72)], hw-0.05, 0.07, "white", "white", "white")
    add_box(vb, "livery", 0.0, -4.59, 1.12, 1.72, 0.04, 0.48, tile="grille")
    add_profile_extrude(vb, "glass", [(-4.56, 1.74), (-4.38, 1.74), (-4.16, 2.42), (-4.28, 2.42)], hw-0.16, 0.02)
    add_side_panels(vb, "glass", hw-0.06, -3.40, 1.74, 1.32, 0.68, 0.03)
    add_mirrors_and_wipers(vb, hw-0.05, -4.50, 1.74, 2.12)
    for sx in (-0.72, +0.72):
        add_strut(vb, "metal", (sx, -1.65, 0.86), (sx, +3.25, 1.54), 0.085)
        add_strut(vb, "metal", (sx, +3.25, 0.86), (sx, -1.65, 1.54), 0.085)
    add_strut(vb, "metal", (-0.32, +0.20, 0.86), (-0.32, +1.95, 1.52), 0.075)
    add_strut(vb, "metal", (+0.32, +0.20, 0.86), (+0.32, +1.95, 1.52), 0.075)
    add_beveled_box(vb, "livery", 0.0, +0.90, 1.52, 2.54, 6.20, 2.10, 0.06, "white", "bus_side", "white")
    add_box(vb, "metal", -0.25, -3.35, 2.66, 1.95, 2.30, 0.12)
    for sx in (-1.18, +0.68):
        add_strut(vb, "metal", (sx, -4.45, 3.52), (sx, -2.20, 3.52), 0.025)
        for py in (-4.45, -3.35, -2.25):
            add_strut(vb, "metal", (sx, py, 2.74), (sx, py, 3.52), 0.022)
    add_box(vb, "metal", 0.0, +4.30, 1.52, 2.40, 0.60, 0.10)
    for sx in (-1.16, +1.16):
        add_strut(vb, "metal", (sx, +4.00, 2.45), (sx, +4.56, 2.45), 0.024)
        add_strut(vb, "metal", (sx, +4.56, 1.58), (sx, +4.56, 2.45), 0.024)
    add_beveled_box(vb, "livery", +0.45, -1.75, 3.56, 1.10, 0.65, 0.09, 0.02, "dark_trim")
    add_beacon(vb, "amber", +0.85, -3.30, 2.56, 0.09, 0.16)
    add_head_tail_lights(vb, hw-0.10, -4.60, +4.60, 0.58, 0.60)
    return vb.finalize()


def build_5_arff_fire_truck(mats):
    vb = VehicleBuilder("GSE_ARFF_Fire_Truck", mats)
    hw, r_w, w_w = 1.50, 0.66, 0.46
    for nl, nr, ay in [("FL", "FR", -3.45), ("ML", "MR", +1.45), ("RL", "RR", +3.25)]:
        add_wheel_child(vb, f"Wheel_{nl}", +(hw-0.24), ay, r_w, w_w, 20, +1.0)
        add_wheel_child(vb, f"Wheel_{nr}", -(hw-0.24), ay, r_w, w_w, 20, -1.0)
        add_wheel_well_tub(vb, +(hw-0.24), ay, r_w, w_w, hw)
        add_wheel_well_tub(vb, -(hw-0.24), ay, r_w, w_w, hw)
    add_box(vb, "livery", 0.0, 0.0, 0.68, 1.75, 10.40, 0.50, tile="dark_trim")
    add_beveled_box(vb, "livery", 0.0, -5.06, 0.58, 2.94, 0.68, 0.84, 0.05, "dark_trim")
    add_beveled_box(vb, "livery", 0.0, -1.00, 0.62, 2.96, 3.20, 0.82, 0.05, "arff_lime")
    add_beveled_box(vb, "livery", 0.0, +4.72, 0.62, 2.96, 1.36, 0.82, 0.05, "arff_lime")
    add_profile_extrude(vb, "livery", [(-5.36, 1.44), (+5.40, 1.44), (+5.40, 3.16), (-2.85, 3.26), (-4.10, 3.20), (-5.28, 2.04)], hw, 0.09, "arff_lime", "arff_side", "arff_lime")
    add_profile_extrude(vb, "glass", [(-5.26, 2.06), (-4.96, 2.06), (-3.96, 3.12), (-4.14, 3.12)], hw-0.16, 0.03)
    add_side_panels(vb, "glass", hw-0.02, -3.55, 2.08, 1.70, 0.92, 0.03)
    add_box(vb, "livery", 0.0, -5.36, 1.46, 1.96, 0.06, 0.48, tile="grille")
    for ly in (-1.20, +0.60, +2.60):
        add_side_panels(vb, "metal", hw-0.01, ly, 1.62, 1.38, 1.12, 0.03)
    add_cylinder_z(vb, "metal", 0.0, -3.25, 3.22, 0.34, 0.28, 0.24, 12)
    add_box(vb, "livery", 0.0, -3.25, 3.44, 0.42, 0.56, 0.30, tile="arff_red")
    add_strut(vb, "metal", (0.0, -3.45, 3.58), (0.0, -4.55, 3.72), 0.085)
    add_cylinder_z(vb, "metal", 0.0, -5.42, 0.96, 0.16, 0.14, 0.22, 10)
    add_strut(vb, "metal", (0.0, -5.42, 1.12), (0.0, -5.75, 1.24), 0.055)
    add_box(vb, "red_strobe", 0.0, -4.05, 3.22, 2.10, 0.26, 0.18)
    add_beacon(vb, "red_strobe", -1.15, +5.10, 3.16, 0.11, 0.22)
    add_beacon(vb, "red_strobe", +1.15, +5.10, 3.16, 0.11, 0.22)
    add_mirrors_and_wipers(vb, hw, -5.12, 2.08, 2.52)
    add_head_tail_lights(vb, hw-0.14, -5.40, +5.40, 0.86, 1.54)
    return vb.finalize()


def build_6_followme_van(mats):
    vb = VehicleBuilder("GSE_FollowMe_Van", mats)
    hw, r_w, w_w = 2.02*0.5, 0.36, 0.25
    for nl, nr, ay in [("FL", "FR", -1.42), ("RL", "RR", +1.38)]:
        add_wheel_child(vb, f"Wheel_{nl}", +(hw-0.14), ay, r_w, w_w, 20, +1.0)
        add_wheel_child(vb, f"Wheel_{nr}", -(hw-0.14), ay, r_w, w_w, 20, -1.0)
        add_wheel_well_tub(vb, +(hw-0.14), ay, r_w, w_w, hw)
        add_wheel_well_tub(vb, -(hw-0.14), ay, r_w, w_w, hw)
    add_box(vb, "livery", 0.0, -0.02, 0.28, 1.40, 4.55, 0.28, tile="dark_trim")
    add_beveled_box(vb, "livery", 0.0, -2.20, 0.26, 1.98, 0.44, 0.56, 0.04, "dark_trim")
    add_beveled_box(vb, "livery", 0.0, +2.20, 0.26, 1.98, 0.44, 0.56, 0.04, "dark_trim")
    add_beveled_box(vb, "livery", 0.0, -0.02, 0.28, 2.00, 1.88, 0.54, 0.04, "gse_yellow")
    add_profile_extrude(vb, "livery", [(-2.38, 0.80), (+2.38, 0.80), (+2.38, 1.72), (+1.92, 1.82), (-0.82, 1.82), (-1.45, 1.26), (-2.30, 1.14), (-2.38, 0.96)], hw, 0.07, "gse_yellow", "gse_yellow", "checker")
    add_box(vb, "livery", 0.0, +0.55, 1.81, 1.80, 2.66, 0.03, tile="checker", tile_top="checker")
    add_box(vb, "livery", 0.0, -1.86, 1.19, 1.78, 0.72, 0.03, tile="checker", tile_top="checker")
    add_side_panels(vb, "livery", hw-0.01, +0.10, 0.90, 3.10, 0.22, 0.025, tile="checker")
    add_box(vb, "livery", 0.0, -2.39, 0.80, 1.24, 0.04, 0.26, tile="grille")
    add_profile_extrude(vb, "glass", [(-1.46, 1.27), (-1.32, 1.27), (-0.78, 1.76), (-0.90, 1.76)], hw-0.14, 0.02)
    add_side_panels(vb, "glass", hw-0.02, +0.58, 1.26, 2.75, 0.46, 0.03)
    add_box(vb, "glass", 0.0, +2.37, 1.24, 1.62, 0.04, 0.44)
    add_box(vb, "livery", 0.0, -0.15, 1.84, 1.56, 0.30, 0.07, tile="dark_trim")
    add_box(vb, "amber", -0.52, -0.15, 1.91, 0.48, 0.26, 0.16)
    add_box(vb, "amber", +0.52, -0.15, 1.91, 0.48, 0.26, 0.16)
    add_box(vb, "red_strobe", 0.0, -0.15, 1.91, 0.40, 0.24, 0.16)
    add_beveled_box(vb, "livery", 0.0, +0.92, 1.84, 1.22, 0.10, 0.31, 0.02, "dark_trim")
    add_box(vb, "amber", 0.0, +0.97, 1.90, 1.06, 0.03, 0.18)
    add_mirrors_and_wipers(vb, hw, -1.42, 1.28, 1.40)
    add_head_tail_lights(vb, hw-0.12, -2.40, +2.40, 0.84, 0.90)
    return vb.finalize()


def build_7_belt_loader(mats):
    vb = VehicleBuilder("GSE_Belt_Loader", mats)
    hw, r_w, w_w = 1.05, 0.38, 0.26
    for nl, nr, ay in [("FL", "FR", -1.90), ("RL", "RR", +1.70)]:
        add_wheel_child(vb, f"Wheel_{nl}", +(hw-0.16), ay, r_w, w_w, 20, +1.0)
        add_wheel_child(vb, f"Wheel_{nr}", -(hw-0.16), ay, r_w, w_w, 20, -1.0)
        add_wheel_well_tub(vb, +(hw-0.16), ay, r_w, w_w, hw)
        add_wheel_well_tub(vb, -(hw-0.16), ay, r_w, w_w, hw)
    add_beveled_box(vb, "livery", 0.0, -0.12, 0.34, 1.44, 5.40, 0.44, 0.04, "dark_trim")
    for side in (-1.0, 1.0):
        add_beveled_box(vb, "livery", side*0.84, -0.10, 0.34, 0.40, 2.55, 0.74, 0.04, "gse_yellow")
        add_beveled_box(vb, "livery", side*0.84, -2.62, 0.34, 0.40, 0.56, 0.68, 0.04, "gse_yellow")
        add_beveled_box(vb, "livery", side*0.84, +2.38, 0.34, 0.40, 0.52, 0.68, 0.04, "gse_yellow")
        add_box(vb, "livery", side*0.84, -1.90, 0.82, 0.40, 0.90, 0.14, tile="gse_yellow")
        add_box(vb, "livery", side*0.84, +1.70, 0.82, 0.40, 0.90, 0.14, tile="gse_yellow")
    add_box(vb, "livery", 0.0, -2.92, 0.34, 2.06, 0.16, 0.34, tile="dark_trim")
    add_box(vb, "livery", 0.0, +2.68, 0.34, 2.06, 0.16, 0.34, tile="dark_trim")
    add_beveled_box(vb, "livery", +0.62, -1.55, 0.94, 0.80, 1.50, 0.32, 0.03, "white")
    add_box(vb, "glass", +0.62, -2.28, 1.24, 0.72, 0.05, 0.58)
    add_beveled_box(vb, "livery", +0.62, -1.55, 1.82, 0.82, 1.52, 0.08, 0.02, "white")
    for cx_p in (+0.26, +0.98):
        add_strut(vb, "metal", (cx_p, -2.26, 1.22), (cx_p, -2.26, 1.84), 0.026)
        add_strut(vb, "metal", (cx_p, -0.84, 1.22), (cx_p, -0.84, 1.84), 0.026)
    add_beacon(vb, "amber", +0.62, -1.55, 1.90, 0.085, 0.14)

    bx, y_br, z_br, y_bf, z_bf, hb = -0.26, +3.90, 0.78, -3.90, 2.66, 0.48
    p_fb_l, p_fb_r = (bx-hb, y_bf, z_bf-0.24), (bx+hb, y_bf, z_bf-0.24)
    p_rb_l, p_rb_r = (bx-hb, y_br, z_br-0.24), (bx+hb, y_br, z_br-0.24)
    p_ft_l, p_ft_r = (bx-hb, y_bf, z_bf),      (bx+hb, y_bf, z_bf)
    p_rt_l, p_rt_r = (bx-hb, y_br, z_br),      (bx+hb, y_br, z_br)
    vb.add_poly("metal", [p_fb_l, p_rb_l, p_rt_l, p_ft_l])
    vb.add_poly("metal", [p_rb_r, p_fb_r, p_ft_r, p_rt_r])
    vb.add_poly("metal", [p_rb_l, p_fb_l, p_fb_r, p_rb_r])
    vb.add_poly("metal", [p_fb_r, p_fb_l, p_ft_l, p_ft_r])
    vb.add_poly("metal", [p_rb_l, p_rb_r, p_rt_r, p_rt_l])
    hbb = hb - 0.08
    vb.add_poly("rubber", [(bx-hbb, y_bf, z_bf+0.02), (bx+hbb, y_bf, z_bf+0.02), (bx+hbb, y_br, z_br+0.02), (bx-hbb, y_br, z_br+0.02)], [(0,0),(1,0),(1,8),(0,8)])
    for side in (-1.0, 1.0):
        rx = bx + side*(hb - 0.02)
        add_strut(vb, "metal", (rx, y_br, z_br+0.18), (rx, y_bf, z_bf+0.18), 0.022)
        for frac in (0.05, 0.35, 0.65, 0.95):
            py, pz = y_br + frac*(y_bf-y_br), z_br + frac*(z_bf-z_br)
            add_strut(vb, "metal", (rx, py, pz), (rx, py, pz+0.18), 0.020)
    for sx in (bx-0.36, bx+0.36):
        add_strut(vb, "metal", (sx, -1.60, 0.76), (sx, -1.85, 2.02), 0.055)
        add_strut(vb, "metal", (sx, +1.95, 0.76), (sx, +2.05, 1.12), 0.050)
    add_head_tail_lights(vb, hw-0.10, -2.99, +2.75, 0.56, 0.56)
    return vb.finalize()


def build_8_passenger_bus(mats):
    vb = VehicleBuilder("GSE_Passenger_Bus", mats)
    hw, r_w, w_w = 3.10*0.5, 0.50, 0.34
    for nl, nr, ay in [("FL", "FR", -4.10), ("RL", "RR", +4.10)]:
        add_wheel_child(vb, f"Wheel_{nl}", +(hw-0.19), ay, r_w, w_w, 20, +1.0)
        add_wheel_child(vb, f"Wheel_{nr}", -(hw-0.19), ay, r_w, w_w, 20, -1.0)
        add_wheel_well_tub(vb, +(hw-0.19), ay, r_w, w_w, hw)
        add_wheel_well_tub(vb, -(hw-0.19), ay, r_w, w_w, hw)
    add_box(vb, "livery", 0.0, 0.0, 0.32, 2.10, 13.50, 0.34, tile="dark_trim")
    add_beveled_box(vb, "livery", 0.0, -5.85, 0.32, 3.08, 2.10, 0.78, 0.05, "bus_side", "bus_side")
    add_beveled_box(vb, "livery", 0.0,  0.00, 0.32, 3.08, 6.96, 0.78, 0.05, "bus_side", "bus_side")
    add_beveled_box(vb, "livery", 0.0, +5.85, 0.32, 3.08, 2.10, 0.78, 0.05, "bus_side", "bus_side")
    add_profile_extrude(vb, "livery", [(-6.90, 1.08), (+6.90, 1.08), (+6.90, 2.84), (+6.62, 2.92), (-6.50, 2.92), (-6.86, 2.52), (-6.90, 1.40)], hw, 0.07, "white", "white", "white")
    add_box(vb, "glass", 0.0, -6.90, 1.20, 2.82, 0.04, 1.44)
    add_box(vb, "glass", 0.0, +6.90, 1.24, 2.74, 0.04, 1.38)
    add_side_panels(vb, "glass", hw-0.01, 0.0, 1.18, 12.60, 1.42, 0.03)
    for py in (-5.20, -2.55, -0.75, +0.75, +2.55, +5.20):
        add_side_panels(vb, "livery", hw+0.01, py, 1.14, 0.16, 1.50, 0.025, tile="dark_trim")
    add_side_panels(vb, "livery", hw-0.01, 0.0, 2.66, 13.10, 0.16, 0.025, tile="airline_blu")
    add_beveled_box(vb, "livery", 0.0, -2.60, 2.92, 1.75, 2.80, 0.23, 0.05, "white")
    add_beveled_box(vb, "livery", 0.0, +2.60, 2.92, 1.75, 2.80, 0.23, 0.05, "white")
    add_beacon(vb, "amber", 0.0, -6.10, 2.92, 0.095, 0.16)
    add_beacon(vb, "amber", 0.0, +6.10, 2.92, 0.095, 0.16)
    add_box(vb, "livery", 0.0, -6.91, 0.44, 1.65, 0.04, 0.46, tile="grille")
    add_mirrors_and_wipers(vb, hw, -6.88, 1.20, 2.15)
    add_head_tail_lights(vb, hw-0.18, -6.91, +6.91, 0.62, 0.72)
    return vb.finalize()


# ==============================================================================
# 6. SELF-AUDIT, MANIFEST & UNCOMPRESSED GLB EXPORT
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


def audit_and_write_manifest(roots: List[bpy.types.Object], glb_path: Path, manifest_path: Path) -> None:
    bpy.context.view_layer.update()
    manifest = []
    total_tris = 0

    for root in roots:
        objs = [root] + list(root.children)
        v_tris = 0
        bmin, bmax = [float("inf")]*3, [float("-inf")]*3
        for o in objs:
            o.data.calc_loop_triangles()
            v_tris += len(o.data.loop_triangles)
            mw = o.matrix_world
            for vert in o.data.vertices:
                co = mw @ vert.co
                bmin[0], bmax[0] = min(bmin[0], co.x), max(bmax[0], co.x)
                bmin[1], bmax[1] = min(bmin[1], co.y), max(bmax[1], co.y)
                bmin[2], bmax[2] = min(bmin[2], co.z), max(bmax[2], co.z)
        total_tris += v_tris
        assert abs(bmin[2]) < 0.002, f"{root.name} not flush at Z=0: min_z={bmin[2]}"
        manifest.append({
            "name": root.name,
            "dimensions_L_W_H_m": [round(bmax[1]-bmin[1], 3), round(bmax[0]-bmin[0], 3), round(bmax[2]-bmin[2], 3)],
            "blender_bbox_min": [round(x, 4) for x in bmin],
            "blender_bbox_max": [round(x, 4) for x in bmax],
            "triangles": v_tris,
            "wheel_nodes": [ch.name for ch in root.children],
            "forward_axis_blender": "-Y",
            "forward_axis_godot": "+Z",
        })

    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    mat_count = len(bpy.data.materials)
    bump_nodes = sum(1 for m in bpy.data.materials if m.use_nodes for n in m.node_tree.nodes if n.type == "BUMP")
    trans_glass = sum(
        1 for m in bpy.data.materials if m.use_nodes
        for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"
        and "Transmission Weight" in n.inputs and n.inputs["Transmission Weight"].default_value > 1e-4
    )
    glb_mb = glb_path.stat().st_size / (1024.0 * 1024.0)
    verify_glb_no_draco(glb_path)

    print("\n" + "=" * 74)
    print("SELF-AUDIT REPORT — World_GSE_Kit_v1 (8 Airport GSE Vehicles)")
    print("=" * 74)
    for m in manifest:
        print(f"  {m['name']:28s} LxWxH={m['dimensions_L_W_H_m']} min_z={m['blender_bbox_min'][2]:.4f} tris={m['triangles']:>5,} wheels={len(m['wheel_nodes'])}")
    print("-" * 74)
    print(f"Total Triangles    : {total_tris:,} / {MAX_TRIANGLES:,}")
    print(f"Materials          : {mat_count} / {MAX_MATERIALS} (ShaderNodeBump={bump_nodes}, TransmGlass={trans_glass})")
    print(f"GLB File Size      : {glb_mb:.3f} MB / {MAX_GLB_MB:.2f} MB (Draco OFF verified)")
    print("=" * 74 + "\n")

    assert total_tris <= MAX_TRIANGLES
    assert mat_count <= MAX_MATERIALS and bump_nodes == 0 and trans_glass == 0
    assert glb_mb <= MAX_GLB_MB


def main() -> None:
    base_dir = parse_args()
    tex_dir, out_dir = base_dir / "textures", base_dir / "output"
    out_dir.mkdir(parents=True, exist_ok=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    np_rng = np.random.default_rng(SEED)

    images = generate_all_textures(tex_dir, np_rng)
    mats = create_materials(images)

    roots = [
        build_1_jet_fuel_tanker(mats),
        build_2_pushback_tug(mats),
        build_3_baggage_tractor_train(mats),
        build_4_catering_truck(mats),
        build_5_arff_fire_truck(mats),
        build_6_followme_van(mats),
        build_7_belt_loader(mats),
        build_8_passenger_bus(mats),
    ]

    glb_path = out_dir / "World_GSE_Kit_v1.glb"
    manifest_path = out_dir / "gse_manifest.json"
    export_uncompressed_glb(glb_path)
    audit_and_write_manifest(roots, glb_path, manifest_path)


if __name__ == "__main__":
    main()
