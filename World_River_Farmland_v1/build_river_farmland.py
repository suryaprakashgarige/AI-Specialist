#!/usr/bin/env python3
"""
build_river_farmland.py — Standalone deterministic Blender 5.2+/5.3.1+ generator
for SYNC-PILOT South/SE/SW Meandering River, 3 Hero Bridges & Farmland Patchwork.

Outputs (under BASE_DIR = C:\AI_Specialist\World_River_Farmland_v1 by default):
  - textures/*.png                      (512x512 procedural RGBA & Normal maps on disk)
  - output/World_River_Farmland_v1.glb  (uncompressed glTF 2.0, Draco OFF, Y-up)
  - output/water_metadata.json          (river spline & pond outlines in Godot coords)

Usage (headless):
  blender --background --python C:\AI_Specialist\World_River_Farmland_v1\build_river_farmland.py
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
SEED = 20260412
DEFAULT_BASE_DIR = Path(r"C:\AI_Specialist\World_River_Farmland_v1")

AIRPORT_X = 1750.0
AIRPORT_Y = 450.0
RWY_Y = -240.0

MAX_MATERIALS = 6
MAX_TRIANGLES = 45_000
MAX_GLB_MB = 8.0

Z_FARMLAND = 0.008
Z_WATER = 0.015
Z_RAMP_MIN = 0.03
Z_BRIDGE_DECK = 10.5

COL_CONCRETE = (0.58, 0.57, 0.54, 1.0)
COL_CONCRETE_DARK = (0.44, 0.43, 0.41, 1.0)
COL_ASPHALT = (0.14, 0.145, 0.155, 1.0)

RIVER_CTRL_PTS = [
    (-13000.0, -1620.0), (-11500.0, -1620.0), ( -9400.0, -1980.0),
    ( -7200.0, -1420.0), ( -5200.0, -1680.0), ( -3500.0, -2180.0),
    ( -1850.0, -1480.0), (     0.0, -1580.0), ( +1750.0, -1340.0),
    ( +3550.0, -2140.0), ( +5400.0, -1540.0), ( +7600.0, -1960.0),
    ( +9600.0, -1460.0), (+11500.0, -1720.0), (+13000.0, -1720.0),
]

POND_SPECS = [
    ("Water_Pond_01", -1650.0, -3180.0, 145.0,  82.0,  0.35),
    ("Water_Pond_02",  1680.0, -3040.0, 160.0,  94.0, -0.42),
    ("Water_Pond_03", -3950.0,  2180.0, 130.0,  76.0,  0.25),
]


def parse_args() -> Path:
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--out-dir", type=str, default=str(DEFAULT_BASE_DIR))
    args, _ = parser.parse_known_args(argv)
    return Path(args.out_dir)


# ==============================================================================
# 2. CATMULL-ROM RIVER SPLINE & WIDTH PROFILE
# ==============================================================================
def _catmull_rom_2d(p0, p1, p2, p3, t: float) -> Tuple[float, float]:
    t2, t3 = t * t, t * t * t
    x = 0.5 * ((2*p1[0]) + (-p0[0] + p2[0])*t + (2*p0[0] - 5*p1[0] + 4*p2[0] - p3[0])*t2 + (-p0[0] + 3*p1[0] - 3*p2[0] + p3[0])*t3)
    y = 0.5 * ((2*p1[1]) + (-p0[1] + p2[1])*t + (2*p0[1] - 5*p1[1] + 4*p2[1] - p3[1])*t2 + (-p0[1] + 3*p1[1] - 3*p2[1] + p3[1])*t3)
    return (x, y)


def sample_river_spline(samples_per_seg: int = 16) -> List[Dict]:
    raw_pts = []
    for i in range(len(RIVER_CTRL_PTS) - 3):
        p0, p1, p2, p3 = RIVER_CTRL_PTS[i:i + 4]
        for k in range(samples_per_seg):
            raw_pts.append(_catmull_rom_2d(p0, p1, p2, p3, k / float(samples_per_seg)))
    raw_pts.append(RIVER_CTRL_PTS[-2])
    raw_pts[0] = (-11500.0, raw_pts[0][1])
    raw_pts[-1] = (11500.0, raw_pts[-1][1])

    spine, arc = [], 0.0
    for i, (x, y) in enumerate(raw_pts):
        if i > 0:
            arc += math.hypot(x - raw_pts[i - 1][0], y - raw_pts[i - 1][1])
        if i == 0 or i == len(raw_pts) - 1:
            tx, ty = 1.0, 0.0
        else:
            dx, dy = raw_pts[i + 1][0] - raw_pts[i - 1][0], raw_pts[i + 1][1] - raw_pts[i - 1][1]
            tl = math.hypot(dx, dy)
            tx, ty = dx / tl, dy / tl
        nx, ny = -ty, tx
        ox_w = math.exp(-((x + 3500.0) / 950.0) ** 2)
        ox_e = math.exp(-((x - 3550.0) / 950.0) ** 2)
        gentle = 16.0 * math.sin(x * 0.00075 + 0.6) + 10.0 * math.cos(x * 0.0014)
        width = max(92.0, min(218.0, 116.0 + gentle + 92.0 * ox_w + 96.0 * ox_e))
        bank_l = max(16.0, min(34.0, 20.0 + 11.0 * ox_w + 9.0 * ox_e + 3.0 * math.sin(arc * 0.002)))
        bank_r = max(16.0, min(34.0, 20.0 + 9.0 * ox_w + 12.0 * ox_e - 3.0 * math.sin(arc * 0.002)))
        spine.append({"x": x, "y": y, "s": arc, "tx": tx, "ty": ty, "nx": nx, "ny": ny, "width": width, "bank_l": bank_l, "bank_r": bank_r})
    return spine


def query_river_at_x(spine: List[Dict], x_q: float) -> Dict:
    for i in range(len(spine) - 1):
        a, b = spine[i], spine[i + 1]
        if a["x"] <= x_q <= b["x"]:
            t = (x_q - a["x"]) / max(b["x"] - a["x"], 1e-6)
            return {
                "x": x_q,
                "y": a["y"] + t * (b["y"] - a["y"]),
                "width": a["width"] + t * (b["width"] - a["width"]),
                "bank_l": a["bank_l"] + t * (b["bank_l"] - a["bank_l"]),
                "bank_r": a["bank_r"] + t * (b["bank_r"] - a["bank_r"]),
            }
    return spine[0] if x_q < spine[0]["x"] else spine[-1]


# ==============================================================================
# 3. PROCEDURAL 512x512 TEXTURES ON DISK (ShaderNodeNormalMap ONLY)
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

    # 1) Farmland Tiled Plow-Furrow Normal Map
    furrow_wave = 0.55 * np.sin((yy / S) * 32.0 * 2.0 * np.pi) + 0.15 * np.sin((yy / S) * 64.0 * 2.0 * np.pi)
    soil_clods = _box_blur(rng.random((S, S), dtype=np.float32), passes=3) * 0.35
    furrow_h = (furrow_wave * 0.5 + 0.5) * 0.72 + soil_clods * 0.28
    images["furrow_normal"] = _save_rgba_png(
        "Tex_Farmland_Furrow_Normal", _height_to_normal_rgba(furrow_h, 4.5),
        tex_dir / "tex_farmland_furrow_normal.png", non_color=True,
    )

    # 2) Sandy/Gravel Riverbank Albedo + Normal Map
    gravel_n = _box_blur(rng.random((S, S), dtype=np.float32), passes=2)
    pebble_n = _box_blur(rng.random((S, S), dtype=np.float32), passes=5)
    v_grad = yy / float(S - 1)
    t1 = np.clip(v_grad / 0.55, 0.0, 1.0)
    t2 = np.clip((v_grad - 0.55) / 0.45, 0.0, 1.0)
    grain = (gravel_n - 0.5) * 0.14 + (pebble_n - 0.5) * 0.10
    bank_rgba = np.ones((S, S, 4), dtype=np.float32)
    bank_rgba[..., 0] = np.clip((0.31*(1-t1) + 0.58*t1)*(1-t2) + 0.42*t2 + grain, 0.12, 0.78)
    bank_rgba[..., 1] = np.clip((0.27*(1-t1) + 0.52*t1)*(1-t2) + 0.43*t2 + grain, 0.12, 0.74)
    bank_rgba[..., 2] = np.clip((0.21*(1-t1) + 0.41*t1)*(1-t2) + 0.32*t2 + grain*0.85, 0.10, 0.65)
    images["bank_albedo"] = _save_rgba_png("Tex_River_Bank_RGBA", bank_rgba, tex_dir / "tex_river_bank_rgba.png", non_color=False)
    images["bank_normal"] = _save_rgba_png("Tex_River_Bank_Normal", _height_to_normal_rgba(gravel_n*0.55 + pebble_n*0.45, 3.8), tex_dir / "tex_river_bank_normal.png", non_color=True)

    # 3) Water Ripple Normal Map
    u_r, v_r = (xx / S) * 2.0 * np.pi, (yy / S) * 2.0 * np.pi
    rip = 0.35*np.sin(u_r*6.0 + v_r*2.0) + 0.25*np.sin(u_r*11.0 - v_r*5.0) + 0.20*np.cos(u_r*4.0 + v_r*9.0) + 0.20*_box_blur(rng.random((S, S), dtype=np.float32), passes=4)
    images["water_normal"] = _save_rgba_png("Tex_Water_Ripple_Normal", _height_to_normal_rgba(rip, 2.2), tex_dir / "tex_water_ripple_normal.png", non_color=True)

    # 4) Bridge Structural Concrete Normal Map
    c_base = _box_blur(rng.random((S, S), dtype=np.float32), passes=4)
    c_fine = _box_blur(rng.random((S, S), dtype=np.float32), passes=2) * 0.30
    c_h = _box_blur(np.where(((xx % 128) < 3) | ((yy % 128) < 3), c_base*0.70 + c_fine - 0.28, c_base*0.70 + c_fine), passes=1)
    images["concrete_normal"] = _save_rgba_png("Tex_Bridge_Concrete_Normal", _height_to_normal_rgba(c_h, 3.4), tex_dir / "tex_bridge_concrete_normal.png", non_color=True)
    return images


# ==============================================================================
# 4. 6 SHARED MATERIALS (NO ShaderNodeBump, DEDICATED Mat_Water_River)
# ==============================================================================
def _set_bsdf(bsdf, name, val):
    if name in bsdf.inputs:
        bsdf.inputs[name].default_value = val


def _make_mat(name, base_color, metallic, roughness, color_img=None, normal_img=None, normal_strength=0.5, use_vcolor=False, emission_color=None, emission_strength=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); out.location = (400, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled"); bsdf.location = (80, 0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    _set_bsdf(bsdf, "Base Color", base_color)
    _set_bsdf(bsdf, "Metallic", metallic)
    _set_bsdf(bsdf, "Roughness", roughness)
    _set_bsdf(bsdf, "Transmission Weight", 0.0)

    if use_vcolor:
        vcol = nt.nodes.new("ShaderNodeVertexColor")
        vcol.location = (-280, 180)
        vcol.layer_name = "Col"
        nt.links.new(vcol.outputs["Color"], bsdf.inputs["Base Color"])
    elif color_img is not None:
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


def create_materials(images: Dict[str, bpy.types.Image]) -> Dict[str, bpy.types.Material]:
    mats = {
        "water":    _make_mat("Mat_Water_River",     (0.06, 0.24, 0.30, 1.0), 0.0,  0.06, normal_img=images["water_normal"],    normal_strength=0.35),
        "bank":     _make_mat("Mat_River_Bank",      (0.55, 0.50, 0.40, 1.0), 0.0,  0.88, color_img=images["bank_albedo"],      normal_img=images["bank_normal"], normal_strength=0.55),
        "farmland": _make_mat("Mat_Farmland_Crops",  (1.0,  1.0,  1.0,  1.0), 0.0,  0.86, normal_img=images["furrow_normal"],   normal_strength=0.72, use_vcolor=True),
        "concrete": _make_mat("Mat_Bridge_Concrete", (1.0,  1.0,  1.0,  1.0), 0.0,  0.76, normal_img=images["concrete_normal"], normal_strength=0.50, use_vcolor=True),
        "steel":    _make_mat("Mat_Bridge_Steel",    (0.34, 0.38, 0.43, 1.0), 0.82, 0.30),
        "lights":   _make_mat("Lights_Bridge_LEDs",  (1.0,  0.94, 0.82, 1.0), 0.0,  0.15, emission_color=(1.0, 0.92, 0.78, 1.0), emission_strength=6.0),
    }
    assert len(mats) <= MAX_MATERIALS
    return mats


# ==============================================================================
# 5. BMESH HELPERS (OUTWARD CCW, VERTEX COLOR LAYER "Col")
# ==============================================================================
def new_bm(use_vcolor: bool = False) -> bmesh.types.BMesh:
    bm = bmesh.new()
    bm.loops.layers.uv.verify()
    if use_vcolor:
        bm.loops.layers.color.new("Col")
    return bm


def add_poly(bm, pts, custom_uvs=None, color=(1.0, 1.0, 1.0, 1.0)):
    verts = [bm.verts.new(p) for p in pts]
    face = bm.faces.new(verts)
    uv_layer = bm.loops.layers.uv.verify()
    col_layer = bm.loops.layers.color.get("Col")
    if custom_uvs is not None:
        for loop, uv in zip(face.loops, custom_uvs):
            loop[uv_layer].uv = uv
        face.tag = True
    if col_layer is not None:
        for loop in face.loops:
            loop[col_layer] = color


def add_box(bm, cx, cy, z0, sx, sy, sz, color=(1.0, 1.0, 1.0, 1.0), cap_bottom=True, cap_top=True):
    hx, hy, z1 = sx * 0.5, sy * 0.5, z0 + sz
    v0, v1, v2, v3 = (cx-hx, cy-hy, z0), (cx+hx, cy-hy, z0), (cx+hx, cy+hy, z0), (cx-hx, cy+hy, z0)
    v4, v5, v6, v7 = (cx-hx, cy-hy, z1), (cx+hx, cy-hy, z1), (cx+hx, cy+hy, z1), (cx-hx, cy+hy, z1)
    for f in ([v0, v1, v5, v4], [v1, v2, v6, v5], [v2, v3, v7, v6], [v3, v0, v4, v7]):
        add_poly(bm, f, color=color)
    if cap_bottom:
        add_poly(bm, [v3, v2, v1, v0], color=color)
    if cap_top:
        add_poly(bm, [v4, v5, v6, v7], color=color)


def add_cylinder(bm, cx, cy, z0, r_bot, r_top, height, segs=10, color=(1.0, 1.0, 1.0, 1.0), cap_bottom=False, cap_top=True):
    z1 = z0 + height
    bot = [(cx + r_bot*math.cos(2*math.pi*i/segs), cy + r_bot*math.sin(2*math.pi*i/segs), z0) for i in range(segs)]
    top = [(cx + r_top*math.cos(2*math.pi*i/segs), cy + r_top*math.sin(2*math.pi*i/segs), z1) for i in range(segs)]
    for i in range(segs):
        ni = (i + 1) % segs
        add_poly(bm, [bot[i], bot[ni], top[ni], top[i]], color=color)
    if cap_bottom:
        add_poly(bm, list(reversed(bot)), color=color)
    if cap_top:
        add_poly(bm, top, color=color)


def add_strut(bm, p0, p1, radius=0.25, color=(1.0, 1.0, 1.0, 1.0)):
    v_p0, v_p1 = Vector(p0), Vector(p1)
    d = v_p1 - v_p0
    if d.length < 1e-4:
        return
    u = d.normalized()
    up = Vector((0.0, 0.0, 1.0)) if abs(u.z) < 0.92 else Vector((1.0, 0.0, 0.0))
    right = u.cross(up).normalized() * radius
    fwd = right.cross(u).normalized() * radius
    offs = [right + fwd, right - fwd, -right - fwd, -right + fwd]
    v0 = [tuple(v_p0 + o) for o in offs]
    v1 = [tuple(v_p1 + o) for o in offs]
    for i in range(4):
        ni = (i + 1) % 4
        add_poly(bm, [v0[i], v0[ni], v1[ni], v1[i]], color=color)


def commit_bm(bm: bmesh.types.BMesh, name: str, mat: bpy.types.Material, uv_scale: float = 12.0) -> bpy.types.Object:
    bm.normal_update()
    uv_layer = bm.loops.layers.uv.verify()
    inv_s = 1.0 / max(uv_scale, 0.01)
    for face in bm.faces:
        if face.tag:
            continue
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


# ==============================================================================
# 6. SCENE BUILDERS (RIVER, BANKS, 3 BRIDGES, FARMLAND, IRRIGATION PONDS)
# ==============================================================================
def build_river_and_banks(spine, mats):
    bm_w = new_bm(use_vcolor=False)
    bm_b = new_bm(use_vcolor=False)
    n = len(spine)
    v_fracs = [-1.0, -0.5, 0.0, 0.5, 1.0]
    w_rows = [
        [((st["x"] + st["nx"]*(vf*st["width"]*0.5), st["y"] + st["ny"]*(vf*st["width"]*0.5), Z_WATER), (st["s"]/48.0, 0.5*(vf+1.0))) for vf in v_fracs]
        for st in spine
    ]
    for i in range(n - 1):
        for j in range(len(v_fracs) - 1):
            p00, u00 = w_rows[i][j]
            p10, u10 = w_rows[i+1][j]
            p11, u11 = w_rows[i+1][j+1]
            p01, u01 = w_rows[i][j+1]
            add_poly(bm_w, [p00, p10, p11, p01], [u00, u10, u11, u01])

    for side in (-1.0, 1.0):
        b_rows = []
        for st in spine:
            hw = st["width"] * 0.5
            bw = st["bank_l"] if side > 0 else st["bank_r"]
            profile = [(hw - 2.5, 0.002, 0.00), (hw + 0.5, 0.017, 0.18), (hw + bw*0.45, 0.040, 0.58), (hw + bw, 0.004, 1.00)]
            b_rows.append([((st["x"] + st["nx"]*(side*d), st["y"] + st["ny"]*(side*d), z), (st["s"]/28.0, vb)) for d, z, vb in profile])
        for i in range(n - 1):
            for j in range(3):
                p00, u00 = b_rows[i][j]
                p10, u10 = b_rows[i+1][j]
                p11, u11 = b_rows[i+1][j+1]
                p01, u01 = b_rows[i][j+1]
                if side > 0:
                    add_poly(bm_b, [p00, p10, p11, p01], [u00, u10, u11, u01])
                else:
                    add_poly(bm_b, [p01, p11, p10, p00], [u01, u11, u10, u00])
    return bm_w, bm_b


def build_bridge_deck_and_ramps(bm_c, bm_s, bm_l, bx, y_center, deck_half_len, ramp_len, deck_w, pier_offsets_y, add_median=False):
    y_deck_s, y_deck_n = y_center - deck_half_len, y_center + deck_half_len
    y_ramp_s, y_ramp_n = y_deck_s - ramp_len, y_deck_n + ramp_len

    def z_prof(y):
        if y_deck_s <= y <= y_deck_n:
            return Z_BRIDGE_DECK
        t = max(0.0, min(1.0, (y - y_ramp_s) / ramp_len if y < y_deck_s else (y_ramp_n - y) / ramp_len))
        return Z_RAMP_MIN + (Z_BRIDGE_DECK - Z_RAMP_MIN) * (0.5 - 0.5 * math.cos(math.pi * t))

    ys = [y_ramp_s + ramp_len*(i/10.0) for i in range(10)] + [y_deck_s + (2.0*deck_half_len)*(i/14.0) for i in range(14)] + [y_deck_n + ramp_len*(i/10.0) for i in range(11)]
    hw, road_hw, girder_d = deck_w * 0.5, deck_w * 0.5 - 0.75, 1.45

    for i in range(len(ys) - 1):
        y0, y1 = ys[i], ys[i+1]
        z0, z1 = z_prof(y0), z_prof(y1)
        zb0, zb1 = max(Z_RAMP_MIN, z0 - girder_d), max(Z_RAMP_MIN, z1 - girder_d)
        add_poly(bm_c, [(bx-road_hw, y0, z0+0.02), (bx+road_hw, y0, z0+0.02), (bx+road_hw, y1, z1+0.02), (bx-road_hw, y1, z1+0.02)], color=COL_ASPHALT)
        add_poly(bm_c, [(bx-hw*0.85, y0, zb0), (bx-hw, y0, z0), (bx-hw, y1, z1), (bx-hw*0.85, y1, zb1)], color=COL_CONCRETE)
        add_poly(bm_c, [(bx+hw, y0, z0), (bx+hw*0.85, y0, zb0), (bx+hw*0.85, y1, zb1), (bx+hw, y1, z1)], color=COL_CONCRETE)
        add_poly(bm_c, [(bx+hw*0.85, y0, zb0), (bx-hw*0.85, y0, zb0), (bx-hw*0.85, y1, zb1), (bx+hw*0.85, y1, zb1)], color=COL_CONCRETE_DARK)
        for side in (-1.0, 1.0):
            xl, xr = (bx-hw, bx-road_hw) if side < 0 else (bx+road_hw, bx+hw)
            add_poly(bm_c, [(xl, y0, z0+1.05), (xr, y0, z0+1.05), (xr, y1, z1+1.05), (xl, y1, z1+1.05)], color=COL_CONCRETE)
            add_poly(bm_c, [(xl, y0, z0), (xl, y0, z0+1.05), (xl, y1, z1+1.05), (xl, y1, z1)], color=COL_CONCRETE)
            add_poly(bm_c, [(xr, y0, z0+1.05), (xr, y0, z0), (xr, y1, z1), (xr, y1, z1+1.05)], color=COL_CONCRETE)
        if add_median:
            add_poly(bm_c, [(bx-0.35, y0, z0+0.95), (bx+0.35, y0, z0+0.95), (bx+0.35, y1, z1+0.95), (bx-0.35, y1, z1+0.95)], color=COL_CONCRETE)

    for ay in (y_deck_s, y_deck_n):
        add_box(bm_c, bx, ay, Z_RAMP_MIN, deck_w + 2.4, 9.0, Z_BRIDGE_DECK - girder_d - Z_RAMP_MIN + 0.4, color=COL_CONCRETE_DARK, cap_bottom=False)
    pier_x = max(3.8, hw * 0.62)
    for dy in pier_offsets_y:
        py, pz = y_center + dy, z_prof(y_center + dy)
        if pz > 2.6:
            for sx in (-pier_x, pier_x):
                add_cylinder(bm_c, bx + sx, py, 0.0, 1.45, 1.25, pz - girder_d + 0.1, segs=10, color=COL_CONCRETE)
            add_box(bm_c, bx, py, pz - girder_d - 0.75, deck_w * 0.88, 2.4, 1.1, color=COL_CONCRETE_DARK)

    y_lamp = y_ramp_s + 24.0
    while y_lamp <= y_ramp_n - 20.0:
        zl = z_prof(y_lamp)
        for side in (-1.0, 1.0):
            px = bx + side * (hw - 0.35)
            add_cylinder(bm_s, px, y_lamp, zl + 0.95, 0.16, 0.10, 7.6, segs=6)
            add_strut(bm_s, (px, y_lamp, zl + 8.35), (px - side*1.8, y_lamp, zl + 8.65), radius=0.08)
            add_box(bm_l, px - side*1.8, y_lamp, zl + 8.48, 0.90, 0.55, 0.18)
        y_lamp += 42.0
    return y_ramp_s, y_ramp_n


def build_three_bridges(spine, mats):
    bm_c = new_bm(use_vcolor=True)
    bm_s = new_bm(use_vcolor=False)
    bm_l = new_bm(use_vcolor=False)
    meta = []

    # West Cable-Stayed Hero Bridge (X=-3200, Pylons 48 m)
    rw = query_river_at_x(spine, -3200.0)
    wy = rw["y"]
    y_s, y_n = build_bridge_deck_and_ramps(bm_c, bm_s, bm_l, -3200.0, wy, max(145.0, rw["width"]*0.5 + 48.0), 175.0, 16.5, [-125.0, -72.0, 72.0, 125.0])
    pylon_h = 48.0
    for py_off in (-72.0, 72.0):
        py = wy + py_off
        for side in (-1.0, 1.0):
            add_box(bm_c, -3200.0 + side*9.8, py, 0.0, 2.8, 3.6, 13.0, color=COL_CONCRETE, cap_bottom=False)
            add_strut(bm_c, (-3200.0 + side*9.6, py, 12.5), (-3200.0 + side*2.2, py, pylon_h), radius=1.35, color=COL_CONCRETE)
        add_box(bm_c, -3200.0, py, pylon_h - 3.2, 6.4, 3.2, 3.2, color=COL_CONCRETE)
        add_box(bm_c, -3200.0, py, 28.0, 14.5, 2.4, 2.2, color=COL_CONCRETE_DARK)
        add_box(bm_l, -3200.0, py, pylon_h, 1.4, 1.4, 0.9)
        for dir_y in (-1.0, 1.0):
            for k in range(1, 7):
                pz = 26.5 + k * 3.2
                frac = (pz - 12.5) / (pylon_h - 12.5)
                px_off = 9.6 + frac * (2.2 - 9.6)
                for side in (-1.0, 1.0):
                    add_strut(bm_s, (-3200.0 + side*px_off, py, pz), (-3200.0 + side*8.1, py + dir_y*k*11.2, Z_BRIDGE_DECK + 0.6), radius=0.14)
    meta.append({"name": "Bridge_West_CableStayed", "type": "cable_stayed", "blender_x": -3200.0, "blender_y_center": round(wy, 2), "blender_y_span": [round(y_s, 2), round(y_n, 2)], "max_height_m": pylon_h + 0.9, "min_dist_from_rwy_axis_m": round(min(abs(y_s - RWY_Y), abs(y_n - RWY_Y)), 2)})

    # Center Highway Bridge (X=0, 26 m wide)
    rc = query_river_at_x(spine, 0.0)
    cy = rc["y"]
    y_s, y_n = build_bridge_deck_and_ramps(bm_c, bm_s, bm_l, 0.0, cy, max(115.0, rc["width"]*0.5 + 42.0), 175.0, 26.0, [-95.0, -48.0, 0.0, 48.0, 95.0], add_median=True)
    add_box(bm_c, 0.0, 0.5*(-500.0 + y_n), 0.0, 26.0, (-500.0 - y_n), Z_RAMP_MIN, color=COL_ASPHALT, cap_bottom=False)
    add_box(bm_c, 0.0, 0.5*(y_s - 3900.0), 0.0, 26.0, (y_s + 3900.0), Z_RAMP_MIN, color=COL_ASPHALT, cap_bottom=False)
    meta.append({"name": "Bridge_Center_Highway", "type": "prestressed_girder", "blender_x": 0.0, "blender_y_center": round(cy, 2), "blender_y_span": [round(y_s, 2), round(y_n, 2)], "max_height_m": Z_BRIDGE_DECK + 8.7, "min_dist_from_rwy_axis_m": round(min(abs(y_s - RWY_Y), abs(y_n - RWY_Y)), 2)})

    # East Tied-Arch / Truss Landmark Bridge (X=+3600)
    re = query_river_at_x(spine, 3600.0)
    ey = re["y"]
    y_s, y_n = build_bridge_deck_and_ramps(bm_c, bm_s, bm_l, 3600.0, ey, max(150.0, re["width"]*0.5 + 48.0), 175.0, 16.5, [-135.0, -82.0, 82.0, 135.0])
    arch_half, arch_rise, segs = 82.0, 21.0, 16
    arch_l = [(3600.0 - 8.2, ey + (-1.0 + 2.0*i/segs)*arch_half, Z_BRIDGE_DECK + arch_rise*(1.0 - (-1.0 + 2.0*i/segs)**2)) for i in range(segs + 1)]
    arch_r = [(3600.0 + 8.2, ey + (-1.0 + 2.0*i/segs)*arch_half, Z_BRIDGE_DECK + arch_rise*(1.0 - (-1.0 + 2.0*i/segs)**2)) for i in range(segs + 1)]
    for i in range(segs):
        add_strut(bm_s, arch_l[i], arch_l[i+1], radius=0.65)
        add_strut(bm_s, arch_r[i], arch_r[i+1], radius=0.65)
        if arch_l[i][2] >= 16.5 and arch_l[i+1][2] >= 16.5:
            add_strut(bm_s, arch_l[i], arch_r[i], radius=0.35)
            add_strut(bm_s, arch_l[i], arch_r[i+1], radius=0.28)
            add_strut(bm_s, arch_r[i], arch_l[i+1], radius=0.28)
    for i in range(1, segs):
        add_strut(bm_s, arch_l[i], (3600.0 - 8.2, arch_l[i][1], Z_BRIDGE_DECK + 0.5), radius=0.14)
        add_strut(bm_s, arch_r[i], (3600.0 + 8.2, arch_r[i][1], Z_BRIDGE_DECK + 0.5), radius=0.14)
    add_box(bm_l, 3600.0, ey, Z_BRIDGE_DECK + arch_rise + 0.5, 1.4, 1.4, 0.8)
    meta.append({"name": "Bridge_East_ArchTruss", "type": "tied_arch_truss", "blender_x": 3600.0, "blender_y_center": round(ey, 2), "blender_y_span": [round(y_s, 2), round(y_n, 2)], "max_height_m": Z_BRIDGE_DECK + arch_rise + 1.3, "min_dist_from_rwy_axis_m": round(min(abs(y_s - RWY_Y), abs(y_n - RWY_Y)), 2)})

    objs = [
        commit_bm(bm_c, "Bridges_Concrete_Decks", mats["concrete"], uv_scale=10.0),
        commit_bm(bm_s, "Bridges_Steel_Structures", mats["steel"], uv_scale=8.0),
        commit_bm(bm_l, "Lights_Bridge_LEDs", mats["lights"], uv_scale=4.0),
    ]
    return objs, meta


def _parcel_blocked(pts_2d, spine):
    xs, ys = [p[0] for p in pts_2d], [p[1] for p in pts_2d]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    if x1 >= -AIRPORT_X - 60.0 and x0 <= AIRPORT_X + 60.0 and y1 >= -AIRPORT_Y - 60.0 and y0 <= AIRPORT_Y + 60.0:
        return True
    if y0 < 980.0 and y1 > 860.0 and x1 > -4300.0 and x0 < 4300.0:
        return True
    if x0 < 55.0 and x1 > -55.0:
        return True
    for bx in (-3200.0, 3600.0):
        if x0 < bx + 55.0 and x1 > bx - 55.0 and y0 < -1450.0 and y1 > -2450.0:
            return True
    avoid_boxes = [
        (-2860.0, -2090.0, -1010.0, -500.0),
        (-3980.0, -3620.0, -1330.0, -970.0),
        ( 2090.0,  3360.0, -1100.0, -500.0),
        ( 4360.0,  4840.0, -1170.0, -790.0),
    ]
    for _, pcx, pcy, prx, pry, _ in POND_SPECS:
        r_pad = max(prx, pry) * 1.25 + 35.0
        avoid_boxes.append((pcx - r_pad, pcx + r_pad, pcy - r_pad, pcy + r_pad))
    for ax0, ax1, ay0, ay1 in avoid_boxes:
        if x1 > ax0 and x0 < ax1 and y1 > ay0 and y0 < ay1:
            return True
    cx, cy = sum(xs)/len(xs), sum(ys)/len(ys)
    check_pts = pts_2d + [(cx, cy)] + [(0.5*(pts_2d[i][0]+pts_2d[(i+1)%4][0]), 0.5*(pts_2d[i][1]+pts_2d[(i+1)%4][1])) for i in range(4)]
    for px, py in check_pts:
        rq = query_river_at_x(spine, px)
        if abs(py - rq["y"]) < (rq["width"]*0.5 + max(rq["bank_l"], rq["bank_r"]) + 55.0):
            return True
    return False


def build_farmland_and_ponds(spine, bm_banks, mats, rng):
    bm_farm = new_bm(use_vcolor=True)
    crop_palette = [
        (0.32, 0.25, 0.19, 1.0), (0.56, 0.49, 0.31, 1.0),
        (0.35, 0.39, 0.24, 1.0), (0.27, 0.36, 0.23, 1.0), (0.24, 0.22, 0.19, 1.0),
    ]
    zone_grids = [
        ([-1720, -1120, -540, -60, 60, 560, 1140, 1740], [-1260, -890, -530]),
        ([-5350, -4550, -3720, -2880, -2060, -1220, -460, 460, 1280, 2120, 2960, 3820, 4640, 5420], [-4160, -3560, -2960, -2400]),
        ([-5560, -4720, -3880, -3060, -2260], [1340, 1980, 2640, 3280]),
        ([2260, 3080, 3900, 4740, 5560], [1340, 1980, 2640, 3280]),
    ]

    parcel_count = 0
    for x_edges, y_edges in zone_grids:
        nx_g, ny_g = len(x_edges), len(y_edges)
        nodes = [[None]*nx_g for _ in range(ny_g)]
        for j in range(ny_g):
            for i in range(nx_g):
                jx = rng.uniform(-55.0, 55.0) if (0 < i < nx_g - 1) else rng.uniform(-18.0, 18.0)
                jy = rng.uniform(-42.0, 42.0) if (0 < j < ny_g - 1) else rng.uniform(-14.0, 14.0)
                px, py = x_edges[i] + jx, y_edges[j] + jy
                if y_edges[0] < 0 and py > -525.0: py = -525.0
                if y_edges[0] > 1000 and py < 1320.0: py = 1320.0
                nodes[j][i] = (px, py)
        for j in range(ny_g - 1):
            for i in range(nx_g - 1):
                if parcel_count >= 62:
                    break
                if rng.random() < 0.14 and y_edges[0] < -2000: continue
                if rng.random() < 0.25 and y_edges[0] > 1000: continue
                raw_q = [nodes[j][i], nodes[j][i+1], nodes[j+1][i+1], nodes[j+1][i]]
                cx, cy = sum(p[0] for p in raw_q)*0.25, sum(p[1] for p in raw_q)*0.25
                quad = []
                for px, py in raw_q:
                    dx, dy = px - cx, py - cy
                    l = math.hypot(dx, dy)
                    sc = max(0.84, (l - 12.0) / max(l, 1.0))
                    quad.append((cx + dx*sc, cy + dy*sc))
                if _parcel_blocked(quad, spine): continue
                xs, ys = [p[0] for p in quad], [p[1] for p in quad]
                if (max(xs) - min(xs)) < 250.0 or (max(ys) - min(ys)) < 220.0: continue
                ang = math.radians(rng.choice([0.0, 18.0, 38.0, 72.0, 90.0]))
                ca, sa = math.cos(ang), math.sin(ang)
                uvs = [(((p[0]-cx)*ca - (p[1]-cy)*sa)/48.0, ((p[0]-cx)*sa + (p[1]-cy)*ca)/48.0) for p in quad]
                bc = crop_palette[(parcel_count + rng.randint(0, 2)) % len(crop_palette)]
                tv = rng.uniform(-0.025, 0.025)
                col = (max(0.1, min(0.8, bc[0]+tv)), max(0.1, min(0.8, bc[1]+tv)), max(0.1, min(0.8, bc[2]+tv)), 1.0)
                add_poly(bm_farm, [(p[0], p[1], Z_FARMLAND) for p in quad], custom_uvs=uvs, color=col)
                parcel_count += 1

    pond_objs, pond_meta = [], []
    for pname, pcx, pcy, rx, ry, rot in POND_SPECS:
        bm_p = new_bm(use_vcolor=False)
        segs, ca, sa = 28, math.cos(rot), math.sin(rot)
        r_in, r_mid, r_out, outline_g = [], [], [], []
        for i in range(segs):
            a = 2.0 * math.pi * i / segs
            mod = 1.0 + 0.16*math.sin(2.0*a + 0.5) + 0.08*math.cos(3.0*a)
            lx, ly = rx*mod*math.cos(a), ry*mod*math.sin(a)
            wx, wy = pcx + lx*ca - ly*sa, pcy + lx*sa + ly*ca
            r_in.append((wx, wy, Z_WATER))
            outline_g.append([round(wx, 2), round(Z_WATER, 3), round(-wy, 2)])
            mx, my = (rx*mod + 4.5)*math.cos(a), (ry*mod + 4.5)*math.sin(a)
            r_mid.append((pcx + mx*ca - my*sa, pcy + mx*sa + my*ca, 0.032))
            ox, oy = (rx*mod + 12.0)*math.cos(a), (ry*mod + 12.0)*math.sin(a)
            r_out.append((pcx + ox*ca - oy*sa, pcy + ox*sa + oy*ca, 0.005))
        center_pt = (pcx, pcy, Z_WATER)
        for i in range(segs):
            ni = (i + 1) % segs
            add_poly(bm_p, [center_pt, r_in[i], r_in[ni]])
            p0, p1 = (r_in[i][0], r_in[i][1], 0.002), (r_in[ni][0], r_in[ni][1], 0.002)
            u0, u1 = i*0.5, (i+1)*0.5
            add_poly(bm_banks, [p0, r_mid[i], r_mid[ni], p1], [(u0, 0.0), (u0, 0.5), (u1, 0.5), (u1, 0.0)])
            add_poly(bm_banks, [r_mid[i], r_out[i], r_out[ni], r_mid[ni]], [(u0, 0.5), (u0, 1.0), (u1, 1.0), (u1, 0.5)])
        pond_objs.append(commit_bm(bm_p, pname, mats["water"], uv_scale=30.0))
        pond_meta.append({"name": pname, "godot_center": [round(pcx, 2), round(Z_WATER, 3), round(-pcy, 2)], "approx_radii_m": [rx, ry], "outline_godot_xyz": outline_g})

    farm_obj = commit_bm(bm_farm, "Farmland_Parcels", mats["farmland"], uv_scale=42.0)
    return farm_obj, pond_objs, pond_meta, parcel_count


# ==============================================================================
# 7. SELF-AUDIT & UNCOMPRESSED GLB + WATER METADATA EXPORT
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
        "export_attributes": True,
        "export_tangents": False,
        "export_draco_mesh_compression_enable": False,
    }
    bpy.ops.export_scene.gltf(**{k: v for k, v in kwargs.items() if k in valid_props})


def run_self_audit(objects, glb_path: Path, bridge_meta, parcel_count: int) -> None:
    total_tris = pad_viol = river_viol = br_viol = 0
    river_max_y_c = float("-inf")
    min_x = min_y = min_z = float("inf")
    max_x = max_y = max_z = float("-inf")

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
            if abs(x) <= AIRPORT_X and abs(y) <= AIRPORT_Y:
                pad_viol += 1
            if obj.name in ("Water_River_Main", "River_Banks") and abs(x) < 2000.0:
                river_max_y_c = max(river_max_y_c, y)
                if y >= -900.0:
                    river_viol += 1
            if "Bridge" in obj.name:
                ax, dy = abs(x), abs(y - RWY_Y)
                if ax > 1500.0 and dy < (150.0 + 0.15 * (ax - 1500.0)):
                    br_viol += 1

    mat_count = len(bpy.data.materials)
    bump_nodes = sum(1 for m in bpy.data.materials if m.use_nodes for n in m.node_tree.nodes if n.type == "BUMP")
    glb_mb = glb_path.stat().st_size / (1024.0 * 1024.0)
    verify_glb_no_draco(glb_path)
    west_br = [b for b in bridge_meta if b["name"] == "Bridge_West_CableStayed"][0]

    print("\n" + "=" * 74)
    print("SELF-AUDIT REPORT — World_River_Farmland_v1")
    print("=" * 74)
    print(f"Blender Version          : {bpy.app.version_string}")
    print(f"World BBox (m)           : X=[{min_x:.2f}, {max_x:.2f}], Y=[{min_y:.2f}, {max_y:.2f}], Z=[{min_z:.2f}, {max_z:.2f}]")
    print(f"Total Triangles          : {total_tris:,} / {MAX_TRIANGLES:,}")
    print(f"Materials                : {mat_count} / {MAX_MATERIALS} (ShaderNodeBump={bump_nodes})")
    print(f"Farmland Parcels         : {parcel_count} (target 45-65)")
    print(f"River Max Y (|X|<2000)   : {river_max_y_c:.2f} m (must be < -900.0 m) | Violations={river_viol}")
    print(f"West Bridge |Y+240| min  : {west_br['min_dist_from_rwy_axis_m']:.2f} m (must be > 1000.0 m)")
    print(f"Bridge ICAO Funnel Hits  : {br_viol} | Airport Pad Hits: {pad_viol}")
    print(f"GLB File Size            : {glb_mb:.3f} MB / {MAX_GLB_MB:.2f} MB (Draco OFF verified)")
    print("=" * 74 + "\n")

    assert total_tris <= MAX_TRIANGLES
    assert mat_count <= MAX_MATERIALS and bump_nodes == 0
    assert 45 <= parcel_count <= 65
    assert pad_viol == 0 and river_viol == 0 and river_max_y_c < -900.0
    assert br_viol == 0 and west_br["min_dist_from_rwy_axis_m"] > 1000.0
    assert glb_mb <= MAX_GLB_MB


def main() -> None:
    base_dir = parse_args()
    tex_dir, out_dir = base_dir / "textures", base_dir / "output"
    out_dir.mkdir(parents=True, exist_ok=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    np_rng = np.random.default_rng(SEED)
    py_rng = random.Random(SEED)

    images = generate_all_textures(tex_dir, np_rng)
    mats = create_materials(images)
    spine = sample_river_spline(samples_per_seg=16)

    bm_water, bm_banks = build_river_and_banks(spine, mats)
    farm_obj, pond_objs, pond_meta, parcel_count = build_farmland_and_ponds(spine, bm_banks, mats, py_rng)
    water_obj = commit_bm(bm_water, "Water_River_Main", mats["water"], uv_scale=40.0)
    banks_obj = commit_bm(bm_banks, "River_Banks", mats["bank"], uv_scale=24.0)
    bridge_objs, bridge_meta = build_three_bridges(spine, mats)

    all_objs = [water_obj, banks_obj, farm_obj] + pond_objs + bridge_objs

    water_meta = {
        "coordinate_system": "Godot 4.8 Forward+ (X = X_Blender, Y_up = Z_Blender, Z = -Y_Blender)",
        "water_material_name": "Mat_Water_River",
        "water_mesh_objects": ["Water_River_Main"] + [p["name"] for p in pond_meta],
        "water_elevation_y_up_m": Z_WATER,
        "river_total_arc_length_m": round(spine[-1]["s"], 2),
        "river_width_range_m": [round(min(s["width"] for s in spine), 2), round(max(s["width"] for s in spine), 2)],
        "river_spline_godot": [
            {
                "x": round(s["x"], 2), "y": round(Z_WATER, 3), "z": round(-s["y"], 2),
                "arc_m": round(s["s"], 2), "width_m": round(s["width"], 2),
                "tangent_xz": [round(s["tx"], 5), round(-s["ty"], 5)],
                "left_normal_xz": [round(s["nx"], 5), round(-s["ny"], 5)],
            }
            for s in spine
        ],
        "irrigation_ponds": pond_meta,
        "bridges": [
            {
                "name": b["name"], "type": b["type"], "godot_x": b["blender_x"],
                "godot_z_center": round(-b["blender_y_center"], 2),
                "godot_z_span": [round(-b["blender_y_span"][1], 2), round(-b["blender_y_span"][0], 2)],
                "deck_y_up_m": Z_BRIDGE_DECK, "max_height_y_up_m": round(b["max_height_m"], 2),
            }
            for b in bridge_meta
        ],
    }
    (out_dir / "water_metadata.json").write_text(json.dumps(water_meta, indent=2), encoding="utf-8")

    glb_path = out_dir / "World_River_Farmland_v1.glb"
    export_uncompressed_glb(glb_path)
    run_self_audit(all_objs, glb_path, bridge_meta, parcel_count)


if __name__ == "__main__":
    main()
