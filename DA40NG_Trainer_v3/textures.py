"""
textures.py (v3 True DA40 NG) - Pure-stdlib PNG writer -> bpy.data.images.load() -> pack().
Includes:
- Orthographic side-profile fuselage livery (razor-straight cobalt #124E96 + slate silver #8C98A4 cheatlines,
  cowl split & nose baggage hatch, rear gull-wing passenger door seam, static stencil, subtle panel rivets)
- Symmetrical wing livery (clean matte black upper boarding wing-walk, cobalt/silver wingtip chevron)
- Real high-contrast backlit standby instrument dials (ASI knots arc, AI horizon ball, ALT ticks & hands)
- High-contrast G1000 NXi PFD & MFD displays + woven carbon, tire tread, charcoal leather, brushed metal normals.
"""
from __future__ import annotations

import hashlib
import math
import struct
import zlib
from pathlib import Path

import numpy as np

CACHE_DIR = Path(__file__).resolve().parent / ".tex_cache"


def _write_png_rgba(path: Path, rgba_float: np.ndarray) -> None:
    h, w, c = rgba_float.shape
    assert c == 4
    u8 = np.clip(np.rint(rgba_float[::-1, :, :] * 255.0), 0, 255).astype(np.uint8)
    raw_rows = b"".join(b"\x00" + u8[y].tobytes() for y in range(h))
    compressed = zlib.compress(raw_rows, level=6)

    def chunk(tag: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)
    png_bytes = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", compressed) + chunk(b"IEND", b"")
    path.write_bytes(png_bytes)


def _srgb_hex(hex_str: str) -> np.ndarray:
    h = hex_str.lstrip("#")
    return np.array([int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0], dtype=np.float32)


def _height_to_normal(height: np.ndarray, strength: float = 1.0) -> np.ndarray:
    dx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * 0.5 * strength
    dy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * 0.5 * strength
    nx, ny, nz = -dx, -dy, np.ones_like(height)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-12)
    rgb = np.stack([nx * inv_len * 0.5 + 0.5, ny * inv_len * 0.5 + 0.5, nz * inv_len * 0.5 + 0.5], axis=-1)
    rgba = np.ones((*height.shape, 4), dtype=np.float32)
    rgba[..., :3] = np.clip(rgb, 0.0, 1.0)
    return rgba


def _uv_grid(w: int, h: int) -> tuple[np.ndarray, np.ndarray]:
    u1 = np.linspace(0.0, 1.0, w, dtype=np.float32)
    v1 = np.linspace(0.0, 1.0, h, dtype=np.float32)
    return np.meshgrid(u1, v1)


def _build_livery_albedo(w: int, h: int) -> np.ndarray:
    """
    1024x1024 ORTHOGRAPHIC SIDE-PROFILE fuselage livery!
    U = 0 (nose cowl, y=+2.205) -> 1 (tail cone, y=-5.140)
    V = 0 (belly, z=-0.415) -> 1 (canopy crown, z=+0.615)
    Because U, V are exact orthographic (Y, Z) coordinates, the cobalt/silver cheatlines are
    100% laser-straight across the nose, sill, B-pillar, and tail boom — ZERO sawtooth distortion!
    """
    U, V = _uv_grid(w, h)
    pearl = _srgb_hex("#F2F4F7")
    cobalt = _srgb_hex("#124E96")
    silver = _srgb_hex("#8C98A4")
    seam = np.array([0.62, 0.65, 0.69], dtype=np.float32)

    img = np.ones((h, w, 4), dtype=np.float32)
    img[..., :3] = pearl

    # Sweeping aerospace DA40 NG dual cheatline:
    # Starts clean along mid-nose (v=0.45), curves gently down under cockpit sill (v=0.36), then sweeps sleekly up along tail boom (v=0.53)
    t_u = np.clip((U - 0.03) / 0.94, 0.0, 1.0)
    curve_v = 0.43 - 0.075 * np.exp(-((U - 0.28) / 0.16) ** 2) + 0.11 * np.power(t_u, 1.25)
    half_c = 0.044 * (1.0 - 0.72 * t_u) + 0.006
    half_s = 0.017 * (1.0 - 0.62 * t_u) + 0.004

    cobalt_mask = (np.abs(V - curve_v) < half_c) & (U > 0.03) & (U < 0.985)
    silver_mask = (np.abs(V - (curve_v - half_c - half_s - 0.008)) < half_s) & (U > 0.06) & (U < 0.96)
    pinstripe = (np.abs(V - (curve_v + half_c + 0.010)) < 0.0055) & (U > 0.10) & (U < 0.94)

    img[cobalt_mask, :3] = cobalt
    img[silver_mask, :3] = silver
    img[pinstripe, :3] = silver * 0.85 + cobalt * 0.15

    # Crisp cowling split seam (vertical firewall at u=0.158 & horizontal upper/lower cowl seam at v=0.50)
    fw_seam = np.abs(U - 0.158) < 0.0018
    cowl_horiz = (U < 0.158) & (np.abs(V - 0.50) < 0.0022)
    img[fw_seam | cowl_horiz, :3] = img[fw_seam | cowl_horiz, :3] * 0.68 + seam * 0.32

    # Oil inspection door on upper cowl (u in [0.065, 0.125], v in [0.56, 0.68])
    oil_box = (U > 0.065) & (U < 0.125) & (V > 0.56) & (V < 0.68)
    oil_edge = oil_box & ((np.abs(U - 0.065) < 0.0022) | (np.abs(U - 0.125) < 0.0022) | (np.abs(V - 0.56) < 0.0025) | (np.abs(V - 0.68) < 0.0025))
    img[oil_edge, :3] = seam * 0.64

    # Rear passenger gull-wing door seam outline (u in [0.385, 0.515], v in [0.44, 0.92])
    door_box = (U > 0.385) & (U < 0.515) & (V > 0.44) & (V < 0.92)
    door_edge = door_box & ((np.abs(U - 0.385) < 0.0018) | (np.abs(U - 0.515) < 0.0018) | (np.abs(V - 0.44) < 0.0020))
    img[door_edge, :3] = img[door_edge, :3] * 0.65 + seam * 0.35

    # Tail boom avionics / ELT inspection panels
    for su in (0.64, 0.78, 0.90):
        m = (np.abs(U - su) < 0.0014) & (V > 0.25) & (V < 0.75)
        img[m, :3] = img[m, :3] * 0.78 + seam * 0.22

    # Subtle cobalt accent swoosh up base of vertical fin transition
    fin_swoosh = (U > 0.89) & (V > (0.50 + 0.30 * (U - 0.89) / 0.11)) & (V < (0.64 + 0.30 * (U - 0.89) / 0.11))
    img[fin_swoosh, :3] = cobalt

    return img


def _build_wing_albedo(w: int, h: int) -> np.ndarray:
    """
    1024x1024 wing livery (identical on both Left & Right wings thanks to v3 flip_winding!):
    U = 0 (wing root) -> 1 (winglet tip)
    V = 0..0.5 (UPPER wing skin: 0=LE -> 0.5=TE), V = 0.5..1.0 (LOWER wing skin)
    """
    U, V = _uv_grid(w, h)
    pearl = _srgb_hex("#F2F4F7")
    cobalt = _srgb_hex("#124E96")
    silver = _srgb_hex("#8C98A4")
    walk = np.array([0.09, 0.095, 0.105], dtype=np.float32)

    img = np.ones((h, w, 4), dtype=np.float32)
    img[..., :3] = pearl

    # Realistic compact non-slip boarding wing-walk strip on UPPER inboard skin (both wings!)
    # U in [0.055, 0.145] (~0.45 m wide), V in [0.18, 0.44] (mid-chord to rear spar, upper surface ONLY)
    walk_mask = (U > 0.055) & (U < 0.145) & (V > 0.18) & (V < 0.44)
    walk_trim = (U > 0.051) & (U < 0.149) & (V > 0.174) & (V < 0.446) & (~walk_mask)
    img[walk_mask, :3] = walk
    img[walk_trim, :3] = silver

    # Swept aerospace cobalt + silver winglet/wingtip livery band (U in [0.84, 0.96])
    tip_cobalt = (U > 0.865) & (U < 0.955)
    tip_silver = (U > 0.835) & (U <= 0.860)
    img[tip_cobalt, :3] = cobalt
    img[tip_silver, :3] = silver

    # Subtle composite rib & fuel tank access panel lines
    for su in (0.19, 0.34, 0.54, 0.76):
        m = np.abs(U - su) < 0.0012
        img[m, :3] *= 0.90
    for sv in (0.16, 0.37, 0.63, 0.84):
        m = np.abs(V - sv) < 0.0012
        img[m, :3] *= 0.92
    return img


def _build_standby_dial(w: int, h: int, kind: str = "ai") -> np.ndarray:
    """512x512 crisp backlit aviation standby instrument dial (ASI, AI, or ALT) — ZERO blank rings!"""
    U, V = _uv_grid(w, h)
    cx, cy = 0.5, 0.5
    dx, dy = U - cx, V - cy
    r = np.sqrt(dx * dx + dy * dy)
    ang = np.arctan2(dy, dx)  # -pi..pi

    img = np.ones((h, w, 4), dtype=np.float32)
    img[..., :3] = [0.025, 0.030, 0.038]

    if kind == "ai":
        # Standby Attitude Indicator: blue sky / brown earth horizon ball + yellow wings + bank ticks
        ball = r < 0.39
        sky = ball & (V >= 0.50)
        gnd = ball & (V < 0.50)
        img[sky, :3] = [0.09, 0.36, 0.74]
        img[gnd, :3] = [0.38, 0.24, 0.11]
        img[ball & (np.abs(V - 0.50) < 0.010), :3] = [0.96, 0.98, 1.0]
        # Yellow reference aircraft symbol
        wings = (np.abs(V - 0.50) < 0.018) & (np.abs(U - 0.50) < 0.20) & (np.abs(U - 0.50) > 0.04)
        dot = r < 0.028
        img[wings | dot, :3] = [1.0, 0.84, 0.05]
    elif kind == "asi":
        # Airspeed Indicator: green normal arc, yellow caution arc, white radial ticks, white pointer needle
        arc_ring = (r > 0.33) & (r < 0.39)
        img[arc_ring & (ang > -1.8) & (ang < 0.8), :3] = [0.10, 0.85, 0.32]
        img[arc_ring & (ang >= 0.8) & (ang < 1.35), :3] = [0.96, 0.82, 0.08]
        img[arc_ring & (np.abs(ang - 1.38) < 0.08), :3] = [0.95, 0.16, 0.14]
        # Pointer needle at ~105 kt
        needle = (r < 0.35) & (np.abs(dx * math.sin(0.6) - dy * math.cos(0.6)) < 0.014) & ((dx * math.cos(0.6) + dy * math.sin(0.6)) > -0.05)
        img[needle, :3] = [0.96, 0.97, 0.98]
    else:
        # Altimeter: 1000-ft & 100-ft hands + Kollsman baro window
        kollsman = (U > 0.62) & (U < 0.79) & (np.abs(V - 0.50) < 0.055)
        img[kollsman, :3] = [0.14, 0.16, 0.19]
        # Long 100-ft needle & short 1000-ft needle
        n1 = (r < 0.35) & (np.abs(dx * math.sin(1.2) - dy * math.cos(1.2)) < 0.013) & ((dx * math.cos(1.2) + dy * math.sin(1.2)) > -0.04)
        n2 = (r < 0.22) & (np.abs(dx * math.sin(-0.4) - dy * math.cos(-0.4)) < 0.020) & ((dx * math.cos(-0.4) + dy * math.sin(-0.4)) > -0.03)
        img[n1 | n2, :3] = [0.95, 0.97, 0.99]

    # Crisp radial tick marks around outer bezel perimeter
    ticks = (r > 0.38) & (r < 0.46) & ((np.abs(np.sin(ang * 12.0)) < 0.12))
    img[ticks, :3] = [0.92, 0.94, 0.97]
    # Center cap
    img[r < 0.038, :3] = [0.06, 0.07, 0.09]
    return img


def _build_carbon_albedo(w: int, h: int) -> np.ndarray:
    x = np.arange(w, dtype=np.float32)[None, :]
    y = np.arange(h, dtype=np.float32)[:, None]
    cell = 16.0
    ix, iy = np.floor(x / cell).astype(np.int32), np.floor(y / cell).astype(np.int32)
    fx, fy = (x % cell) / cell, (y % cell) / cell
    twill = ((ix + iy) % 4) < 2
    shade = np.where(twill, 0.070 + 0.060 * (0.5 + 0.5 * np.sin(math.pi * fx)), 0.038 + 0.048 * (0.5 + 0.5 * np.sin(math.pi * fy)))
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[..., 0], rgba[..., 1], rgba[..., 2] = shade, shade * 1.03, shade * 1.07
    return rgba


def _build_carbon_normal(w: int, h: int) -> np.ndarray:
    x = np.arange(w, dtype=np.float32)[None, :]
    y = np.arange(h, dtype=np.float32)[:, None]
    cell = 16.0
    ix, iy = np.floor(x / cell).astype(np.int32), np.floor(y / cell).astype(np.int32)
    fx, fy = (x % cell) / cell, (y % cell) / cell
    twill = ((ix + iy) % 4) < 2
    height = np.where(twill, np.sin(math.pi * fx) * 0.75, np.sin(math.pi * fy) * 0.55)
    return _height_to_normal(height, strength=1.8)


def _build_tire_normal(w: int, h: int) -> np.ndarray:
    U, V = _uv_grid(w, h)
    grooves = np.zeros((h, w), dtype=np.float32)
    for gv in (0.28, 0.39, 0.50, 0.61, 0.72):
        grooves += np.exp(-((V - gv) / 0.016) ** 2)
    sipes = 0.14 * np.sin(2.0 * math.pi * U * 40.0) * (np.abs(V - 0.5) > 0.25)
    return _height_to_normal(1.0 - np.clip(grooves, 0.0, 1.0) * 0.85 + sipes, strength=2.6)


def _build_leather_normal(w: int, h: int) -> np.ndarray:
    rng = np.random.default_rng(4040)
    noise = rng.standard_normal((h, w)).astype(np.float32)
    fy, fx = np.fft.fftfreq(h)[:, None], np.fft.fftfreq(w)[None, :]
    freq = np.sqrt(fx * fx + fy * fy)
    filt = np.exp(-((freq - 0.09) / 0.06) ** 2) + 0.45 * np.exp(-((freq - 0.20) / 0.08) ** 2)
    smooth = np.fft.ifft2(np.fft.fft2(noise) * filt).real
    smooth = (smooth - smooth.min()) / (smooth.max() - smooth.min() + 1e-8)
    return _height_to_normal(smooth.astype(np.float32), strength=1.35)


def _build_metal_normal(w: int, h: int) -> np.ndarray:
    rng = np.random.default_rng(7070)
    streaks = np.repeat(rng.standard_normal((h, 16)).astype(np.float32), w // 16, axis=1)
    height = streaks * 0.5 + rng.standard_normal((h, w)).astype(np.float32) * 0.15
    height = (height - height.min()) / (height.max() - height.min() + 1e-8)
    return _height_to_normal(height.astype(np.float32), strength=0.80)


def _build_g1000_screen(w: int, h: int, is_pfd: bool = True) -> np.ndarray:
    U, V = _uv_grid(w, h)
    img = np.ones((h, w, 4), dtype=np.float32)
    if is_pfd:
        sky = V >= 0.52
        sky_col = np.array([0.08, 0.34, 0.72], dtype=np.float32)
        gnd_col = np.array([0.36, 0.24, 0.12], dtype=np.float32)
        for ch in range(3):
            img[..., ch] = np.where(sky, sky_col[ch] * (0.72 + 0.35 * (1.0 - V)), gnd_col[ch] * (0.68 + 0.48 * V))
        img[np.abs(V - 0.52) < 0.005, :3] = [0.96, 0.98, 1.0]
        r_arc = np.sqrt(((U - 0.5) * 1.8) ** 2 + (V - 0.52) ** 2)
        img[(V > 0.58) & (np.abs(r_arc - 0.30) < 0.005) & (np.abs(U - 0.5) < 0.16), :3] = [0.95, 0.96, 0.98]
        for pv, hw in ((0.38, 0.075), (0.45, 0.045), (0.59, 0.045), (0.66, 0.075)):
            img[(np.abs(V - pv) < 0.004) & (np.abs(U - 0.5) < hw), :3] = [0.95, 0.95, 0.96]
        img[(np.abs((V - 0.52) + 0.35 * np.abs(U - 0.5)) < 0.009) & (np.abs(U - 0.5) < 0.078), :3] = [1.0, 0.86, 0.06]
        tape_l = (U > 0.11) & (U < 0.23) & (V > 0.20) & (V < 0.85)
        tape_r = (U > 0.77) & (U < 0.89) & (V > 0.20) & (V < 0.85)
        img[tape_l | tape_r, :3] = [0.04, 0.05, 0.07]
        img[(U > 0.218) & (U < 0.230) & (V > 0.30) & (V < 0.72), :3] = [0.10, 0.88, 0.30]
        img[(U > 0.218) & (U < 0.230) & (V >= 0.72) & (V < 0.81), :3] = [0.96, 0.84, 0.08]
        ticks = ((tape_l & (U > 0.195) & (U < 0.215)) | (tape_r & (U > 0.775) & (U < 0.798))) & ((np.floor(V * 46) % 2) == 0)
        img[ticks, :3] = [0.88, 0.92, 0.96]
        img[((U > 0.12) & (U < 0.22) | (U > 0.78) & (U < 0.88)) & (np.abs(V - 0.52) < 0.042), :3] = [0.01, 0.015, 0.02]
        r_hsi = np.sqrt(((U - 0.5) * 1.8) ** 2 + (V - 0.23) ** 2)
        img[r_hsi < 0.175, :3] = [0.03, 0.04, 0.06]
        img[(r_hsi > 0.160) & (r_hsi < 0.173), :3] = [0.88, 0.93, 0.98]
        img[(np.abs(U - 0.5) < 0.005) & (r_hsi < 0.145), :3] = [0.96, 0.20, 0.94]
    else:
        img[..., :3] = [0.04, 0.07, 0.05]
        map_area = (U > 0.24) & (V > 0.08) & (V < 0.90)
        topo = np.sin(U * 14.0 + V * 6.0) * np.cos(V * 11.0 - U * 5.0)
        img[..., 0] = np.where(map_area, 0.06 + 0.18 * np.clip(topo, 0, 1), img[..., 0])
        img[..., 1] = np.where(map_area, 0.17 + 0.22 * np.clip(topo + 0.4, 0, 1), img[..., 1])
        img[..., 2] = np.where(map_area, 0.08 + 0.06 * np.clip(-topo, 0, 1), img[..., 2])
        img[map_area & (np.abs((V - 0.18) - 0.85 * (U - 0.42)) < 0.007), :3] = [0.96, 0.22, 0.94]
        rmap = np.sqrt(((U - 0.62) * 1.7) ** 2 + (V - 0.48) ** 2)
        img[map_area & (np.abs(rmap - 0.26) < 0.005), :3] = [0.35, 0.82, 0.94]
        eis = (U <= 0.235) & (V > 0.08) & (V < 0.90)
        img[eis, :3] = [0.025, 0.032, 0.042]
        for bv, fill in ((0.78, 0.185), (0.65, 0.190), (0.52, 0.155), (0.39, 0.165), (0.26, 0.170), (0.15, 0.150)):
            img[(U > 0.035) & (U < 0.205) & (np.abs(V - bv) < 0.020), :3] = [0.14, 0.16, 0.18]
            img[(U > 0.035) & (U < fill) & (np.abs(V - bv) < 0.013), :3] = [0.12, 0.90, 0.34]
    top_bar, bot_bar = V >= 0.90, V <= 0.085
    img[top_bar | bot_bar, :3] = [0.02, 0.025, 0.035]
    img[top_bar & (((U > 0.05) & (U < 0.18)) | ((U > 0.82) & (U < 0.95))) & (V > 0.925) & (V < 0.975), :3] = [0.12, 0.85, 0.36]
    img[bot_bar & (((U * 12.0) % 1.0) < 0.05), :3] = [0.42, 0.48, 0.55]
    return img


def _load_or_build_blender(name: str, width: int, height: int, colorspace: str, builder_fn):
    import bpy

    if name in bpy.data.images:
        return bpy.data.images[name]
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    key = hashlib.md5(f"{name}_{width}x{height}_v3_png".encode()).hexdigest()[:10]
    png_path = CACHE_DIR / f"{name}_{key}.png"
    if not png_path.exists():
        _write_png_rgba(png_path, builder_fn(width, height).astype(np.float32))
    img = bpy.data.images.load(str(png_path), check_existing=True)
    img.name = name
    img.colorspace_settings.name = colorspace
    img.pack()
    return img


def generate_all_textures() -> dict:
    return {
        "livery_albedo": _load_or_build_blender("Tex_DA40_Livery_Albedo", 1024, 1024, "sRGB", _build_livery_albedo),
        "wing_albedo": _load_or_build_blender("Tex_DA40_Wing_Albedo", 1024, 1024, "sRGB", _build_wing_albedo),
        "carbon_albedo": _load_or_build_blender("Tex_Carbon_Weave_Albedo", 512, 512, "sRGB", _build_carbon_albedo),
        "carbon_normal": _load_or_build_blender("Tex_Carbon_Weave_Normal", 512, 512, "Non-Color", _build_carbon_normal),
        "tire_normal": _load_or_build_blender("Tex_Tire_Tread_Normal", 512, 512, "Non-Color", _build_tire_normal),
        "leather_normal": _load_or_build_blender("Tex_Charcoal_Leather_Normal", 512, 512, "Non-Color", _build_leather_normal),
        "metal_normal": _load_or_build_blender("Tex_Brushed_Metal_Normal", 512, 512, "Non-Color", _build_metal_normal),
        "g1000_pfd": _load_or_build_blender("Tex_G1000_PFD", 1024, 512, "sRGB", lambda w, h: _build_g1000_screen(w, h, True)),
        "g1000_mfd": _load_or_build_blender("Tex_G1000_MFD", 1024, 512, "sRGB", lambda w, h: _build_g1000_screen(w, h, False)),
        "dial_asi": _load_or_build_blender("Tex_Dial_ASI", 256, 256, "sRGB", lambda w, h: _build_standby_dial(w, h, "asi")),
        "dial_ai": _load_or_build_blender("Tex_Dial_AI", 256, 256, "sRGB", lambda w, h: _build_standby_dial(w, h, "ai")),
        "dial_alt": _load_or_build_blender("Tex_Dial_ALT", 256, 256, "sRGB", lambda w, h: _build_standby_dial(w, h, "alt")),
    }


def self_test_textures_offline() -> bool:
    tests = [
        ("livery_albedo", 1024, 1024, _build_livery_albedo),
        ("wing_albedo", 1024, 1024, _build_wing_albedo),
        ("carbon_albedo", 512, 512, _build_carbon_albedo),
        ("carbon_normal", 512, 512, _build_carbon_normal),
        ("tire_normal", 512, 512, _build_tire_normal),
        ("leather_normal", 512, 512, _build_leather_normal),
        ("metal_normal", 512, 512, _build_metal_normal),
        ("g1000_pfd", 1024, 512, lambda w, h: _build_g1000_screen(w, h, True)),
        ("g1000_mfd", 1024, 512, lambda w, h: _build_g1000_screen(w, h, False)),
        ("dial_asi", 256, 256, lambda w, h: _build_standby_dial(w, h, "asi")),
        ("dial_ai", 256, 256, lambda w, h: _build_standby_dial(w, h, "ai")),
        ("dial_alt", 256, 256, lambda w, h: _build_standby_dial(w, h, "alt")),
    ]
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    for name, w, h, fn in tests:
        arr = fn(w, h)
        assert arr.shape == (h, w, 4), f"{name}: bad shape"
        assert float(arr[..., :3].mean()) > 0.03, f"{name}: dark mean"
        tmp = CACHE_DIR / f"_selftest_{name}.png"
        _write_png_rgba(tmp, arr)
        assert tmp.stat().st_size > 400
        tmp.unlink()
    return True


if __name__ == "__main__":
    assert self_test_textures_offline()
    print("[TEXTURES SELF-TEST v3] All 12 procedural PNG builders passed.")
