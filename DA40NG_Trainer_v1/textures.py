"""
textures.py - Deterministic numpy procedural PBR & decal texture synthesizer.
All textures are max 1024x1024, packed via img.pack(), with optional .tex_cache/ disk caching.
"""
from __future__ import annotations

import hashlib
import math
from pathlib import Path

import bpy
import numpy as np

CACHE_DIR = Path(__file__).resolve().parent / ".tex_cache"


def _srgb_hex_to_float(hex_str: str) -> tuple[float, float, float]:
    h = hex_str.lstrip("#")
    return (int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0)


def _height_to_normal(height: np.ndarray, strength: float = 1.0) -> np.ndarray:
    """Convert periodic 2D heightfield in [0,1] to OpenGL tangent-space RGB normal map."""
    dx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * 0.5 * strength
    dy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * 0.5 * strength
    nx = -dx
    ny = -dy
    nz = np.ones_like(height)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-12)
    rgb = np.stack([nx * inv_len * 0.5 + 0.5, ny * inv_len * 0.5 + 0.5, nz * inv_len * 0.5 + 0.5], axis=-1)
    rgba = np.ones((*height.shape, 4), dtype=np.float32)
    rgba[..., :3] = np.clip(rgb, 0.0, 1.0)
    return rgba


def _load_or_build(name: str, width: int, height: int, colorspace: str, builder_fn) -> bpy.types.Image:
    if name in bpy.data.images:
        return bpy.data.images[name]

    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    key = hashlib.md5(f"{name}_{width}x{height}_v1".encode()).hexdigest()[:10]
    cache_path = CACHE_DIR / f"{name}_{key}.npy"

    if cache_path.exists():
        rgba = np.load(cache_path)
    else:
        rgba = builder_fn(width, height).astype(np.float32)
        np.save(cache_path, rgba)

    img = bpy.data.images.new(name=name, width=width, height=height, alpha=True, float_buffer=False)
    img.pixels.foreach_set(rgba.ravel())
    img.colorspace_settings.name = colorspace
    img.pack()
    return img


def _build_livery_albedo(w: int, h: int) -> np.ndarray:
    """
    1024x1024 fuselage livery texture:
    u in [0,1] runs nose (0) -> tail (1); v in [0,1] wraps around circumference (0=right, 0.25=top, 0.5=left, 0.75=bottom).
    Pearl white (#F2F4F7) base + swept aerospace cobalt blue (#124E96) & slate silver (#8C98A4) cheatlines + panel seams.
    """
    u = np.linspace(0.0, 1.0, w, dtype=np.float32)[None, :]
    v = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]

    pearl = np.array(_srgb_hex_to_float("#F2F4F7"), dtype=np.float32)
    cobalt = np.array(_srgb_hex_to_float("#124E96"), dtype=np.float32)
    silver = np.array(_srgb_hex_to_float("#8C98A4"), dtype=np.float32)
    seam_col = np.array([0.52, 0.55, 0.59], dtype=np.float32)

    img = np.ones((h, w, 4), dtype=np.float32)
    img[..., :3] = pearl

    # Distance from left/right fuselage waterline (v=0.0, 0.5, 1.0 are sides)
    side_dist = np.minimum(np.minimum(v, np.abs(v - 0.5)), 1.0 - v)
    # Swept dynamic cheatline rising slightly toward tail boom
    curve_center = 0.032 + 0.055 * np.power(np.clip((u - 0.08) / 0.88, 0.0, 1.0), 1.35)
    stripe_mask_cobalt = (np.abs(side_dist - curve_center) < (0.022 - 0.011 * u)) & (u > 0.05) & (u < 0.96)
    stripe_mask_silver = (np.abs(side_dist - (curve_center - 0.026)) < 0.0085) & (u > 0.09) & (u < 0.94)

    img[stripe_mask_cobalt, :3] = cobalt
    img[stripe_mask_silver, :3] = silver

    # Subtle cowl & tail-boom panel seams and inspection hatches
    for seam_u in (0.04, 0.145, 0.42, 0.62, 0.78, 0.90):
        m = np.abs(u - seam_u) < 0.0014
        img[:, m[0], :3] = img[:, m[0], :3] * 0.72 + seam_col * 0.28

    # Lower cowl oil access door outline & tail avionics hatch
    hatch1 = (u > 0.08) & (u < 0.125) & (np.abs(side_dist - 0.12) < 0.035)
    hatch1_edge = hatch1 & (
        (np.abs(u - 0.08) < 0.002) | (np.abs(u - 0.125) < 0.002)
        | (np.abs(side_dist - 0.085) < 0.002) | (np.abs(side_dist - 0.155) < 0.002)
    )
    img[hatch1_edge, :3] = seam_col * 0.65

    # Tail cone cobalt accent tip
    tail_band = (u > 0.86) & (side_dist < 0.18)
    img[tail_band, :3] = cobalt * 0.92 + pearl * 0.08
    return img


def _build_wing_albedo(w: int, h: int) -> np.ndarray:
    """1024x1024 wing livery: pearl white composite + wingtip cobalt/silver chevron + dark non-slip wing walk."""
    u = np.linspace(0.0, 1.0, w, dtype=np.float32)[None, :]   # span 0 (root) -> 1 (tip)
    v = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]   # chord wrap (0.0-0.5 upper, 0.5-1.0 lower)

    pearl = np.array(_srgb_hex_to_float("#F2F4F7"), dtype=np.float32)
    cobalt = np.array(_srgb_hex_to_float("#124E96"), dtype=np.float32)
    silver = np.array(_srgb_hex_to_float("#8C98A4"), dtype=np.float32)
    grip = np.array([0.14, 0.15, 0.17], dtype=np.float32)

    img = np.ones((h, w, 4), dtype=np.float32)
    img[..., :3] = pearl

    # Non-slip boarding wing-walk strip near inboard upper wing skin
    walk_mask = (u > 0.03) & (u < 0.14) & (v > 0.12) & (v < 0.43)
    img[walk_mask, :3] = grip

    # Outboard wingtip cobalt & silver speed stripes
    tip_cobalt = (u > 0.86) & (u < 0.96)
    tip_silver = (u > 0.82) & (u <= 0.855)
    img[:, tip_cobalt[0], :3] = cobalt
    img[:, tip_silver[0], :3] = silver

    # Subtle composite spar & inspection panel lines
    for su in (0.18, 0.36, 0.56, 0.78):
        m = np.abs(u - su) < 0.0012
        img[:, m[0], :3] *= 0.88
    for sv in (0.18, 0.38, 0.62, 0.82):
        m = np.abs(v - sv) < 0.0012
        img[m[:, 0], :, :3] *= 0.90
    return img


def _build_carbon_albedo(w: int, h: int) -> np.ndarray:
    """Periodic 2x2 twill carbon-fiber matte weave albedo."""
    x = np.arange(w, dtype=np.float32)[None, :]
    y = np.arange(h, dtype=np.float32)[:, None]
    cell = 16.0
    ix = np.floor(x / cell).astype(np.int32)
    iy = np.floor(y / cell).astype(np.int32)
    fx = (x % cell) / cell
    fy = (y % cell) / cell

    twill = ((ix + iy) % 4) < 2
    fiber_x = 0.5 + 0.5 * np.sin(math.pi * fx)
    fiber_y = 0.5 + 0.5 * np.sin(math.pi * fy)
    shade = np.where(twill, 0.045 + 0.055 * fiber_x, 0.025 + 0.042 * fiber_y)

    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[..., 0] = shade
    rgba[..., 1] = shade * 1.03
    rgba[..., 2] = shade * 1.08
    return rgba


def _build_carbon_normal(w: int, h: int) -> np.ndarray:
    x = np.arange(w, dtype=np.float32)[None, :]
    y = np.arange(h, dtype=np.float32)[:, None]
    cell = 16.0
    ix = np.floor(x / cell).astype(np.int32)
    iy = np.floor(y / cell).astype(np.int32)
    fx = (x % cell) / cell
    fy = (y % cell) / cell
    twill = ((ix + iy) % 4) < 2
    height = np.where(twill, np.sin(math.pi * fx) * 0.75, np.sin(math.pi * fy) * 0.55)
    return _height_to_normal(height, strength=1.8)


def _build_tire_normal(w: int, h: int) -> np.ndarray:
    """Periodic circumferential aviation tire ribs + micro shoulder sipes."""
    u = np.linspace(0.0, 1.0, w, dtype=np.float32)[None, :]
    v = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
    # 5 circumferential aircraft tire grooves along v
    grooves = np.zeros((h, w), dtype=np.float32)
    for gv in (0.28, 0.39, 0.50, 0.61, 0.72):
        grooves += np.exp(-((v - gv) / 0.018) ** 2)
    sipes = 0.15 * np.sin(2.0 * math.pi * u * 36.0) * (np.abs(v - 0.5) > 0.25)
    height = 1.0 - np.clip(grooves, 0.0, 1.0) * 0.85 + sipes
    return _height_to_normal(height, strength=2.4)


def _build_leather_normal(w: int, h: int) -> np.ndarray:
    rng = np.random.default_rng(4040)
    # Multi-octave periodic value noise via FFT filtering
    noise = rng.standard_normal((h, w)).astype(np.float32)
    fy = np.fft.fftfreq(h)[:, None]
    fx = np.fft.fftfreq(w)[None, :]
    freq = np.sqrt(fx * fx + fy * fy)
    filt = np.exp(-((freq - 0.08) / 0.06) ** 2) + 0.4 * np.exp(-((freq - 0.18) / 0.08) ** 2)
    smooth = np.fft.ifft2(np.fft.fft2(noise) * filt).real
    smooth = (smooth - smooth.min()) / (smooth.max() - smooth.min() + 1e-8)
    return _height_to_normal(smooth.astype(np.float32), strength=1.2)


def _build_metal_normal(w: int, h: int) -> np.ndarray:
    rng = np.random.default_rng(7070)
    # Anisotropic brushed stainless streaks along U
    streaks = rng.standard_normal((h, 16)).astype(np.float32)
    streaks_full = np.repeat(streaks, w // 16, axis=1)
    fine = rng.standard_normal((h, w)).astype(np.float32) * 0.15
    height = streaks_full * 0.5 + fine
    height = (height - height.min()) / (height.max() - height.min() + 1e-8)
    return _height_to_normal(height.astype(np.float32), strength=0.75)


def _build_g1000_screen(w: int, h: int, is_pfd: bool = True) -> np.ndarray:
    """Crisp 1024x512 G1000 NXi starter avionics display (PFD synthetic horizon or MFD moving map/EIS)."""
    u = np.linspace(0.0, 1.0, w, dtype=np.float32)[None, :]
    v = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
    img = np.ones((h, w, 4), dtype=np.float32)

    if is_pfd:
        # Synthetic vision sky/ground split at horizon v=0.52
        sky = v >= 0.52
        img[..., :3] = np.where(
            sky[..., None],
            np.array([0.08, 0.28, 0.62], dtype=np.float32) * (0.75 + 0.35 * (1.0 - v))[..., None],
            np.array([0.28, 0.19, 0.10], dtype=np.float32) * (0.7 + 0.5 * v)[..., None],
        )
        # Horizon line
        img[(np.abs(v - 0.52) < 0.005)[:, 0], :, :3] = np.array([0.95, 0.98, 1.0], dtype=np.float32)
        # Pitch ladder ticks
        for pv in (0.38, 0.45, 0.59, 0.66):
            m = (np.abs(v - pv) < 0.004) & (np.abs(u - 0.5) < 0.08)
            img[m, :3] = np.array([0.95, 0.95, 0.95], dtype=np.float32)
        # Yellow flight director chevron
        chev = (np.abs((v - 0.52) + 0.35 * np.abs(u - 0.5)) < 0.008) & (np.abs(u - 0.5) < 0.075)
        img[chev, :3] = np.array([1.0, 0.86, 0.05], dtype=np.float32)
        # Airspeed tape (left) & Altitude tape (right)
        tape_l = (u > 0.12) & (u < 0.23) & (v > 0.20) & (v < 0.85)
        tape_r = (u > 0.77) & (u < 0.88) & (v > 0.20) & (v < 0.85)
        img[tape_l | tape_r, :3] = np.array([0.04, 0.05, 0.07], dtype=np.float32)
        # Speed/Alt tick marks
        ticks = ((tape_l & (u > 0.205)) | (tape_r & (u < 0.795))) & ((np.floor(v * 45) % 2) == 0)
        img[ticks, :3] = np.array([0.85, 0.90, 0.95], dtype=np.float32)
        # HSI compass rose ring at bottom center
        r_hsi = np.sqrt(((u - 0.5) * 1.8) ** 2 + (v - 0.22) ** 2)
        hsi_bg = r_hsi < 0.17
        hsi_ring = (r_hsi > 0.155) & (r_hsi < 0.168)
        img[hsi_bg, :3] = np.array([0.03, 0.04, 0.06], dtype=np.float32)
        img[hsi_ring, :3] = np.array([0.85, 0.92, 0.98], dtype=np.float32)
        # Magenta CDI needle
        cdi = (np.abs(u - 0.5) < 0.004) & (r_hsi < 0.14)
        img[cdi, :3] = np.array([0.95, 0.22, 0.92], dtype=np.float32)
    else:
        # MFD: Left Engine EIS strip + Right topographic moving map
        img[..., :3] = np.array([0.04, 0.07, 0.05], dtype=np.float32)
        # Terrain contour bands on right map area
        map_area = (u > 0.24) & (v > 0.08) & (v < 0.90)
        topo = np.sin(u * 14.0 + v * 6.0) * np.cos(v * 11.0 - u * 5.0)
        map_col = np.stack([0.06 + 0.14 * np.clip(topo, 0, 1), 0.15 + 0.18 * np.clip(topo + 0.4, 0, 1), 0.08 + 0.04 * np.clip(-topo, 0, 1)], axis=-1)
        img[map_area, :3] = map_col[map_area]
        # Flight plan magenta route line
        route = map_area & (np.abs((v - 0.18) - 0.85 * (u - 0.42)) < 0.006)
        img[route, :3] = np.array([0.95, 0.20, 0.92], dtype=np.float32)
        # Range ring
        rmap = np.sqrt(((u - 0.62) * 1.7) ** 2 + (v - 0.48) ** 2)
        ring = map_area & (np.abs(rmap - 0.26) < 0.005)
        img[ring, :3] = np.array([0.35, 0.78, 0.88], dtype=np.float32)
        # Left EIS dark panel + green gauge bars (Load %, RPM, Fuel Flow, Oil Temp)
        eis = (u <= 0.23) & (v > 0.08) & (v < 0.90)
        img[eis, :3] = np.array([0.03, 0.04, 0.05], dtype=np.float32)
        for bv, fill in ((0.76, 0.17), (0.62, 0.18), (0.48, 0.14), (0.34, 0.15), (0.20, 0.16)):
            bar_bg = (u > 0.04) & (u < 0.20) & (np.abs(v - bv) < 0.018)
            bar_fg = (u > 0.04) & (u < fill) & (np.abs(v - bv) < 0.012)
            img[bar_bg, :3] = np.array([0.14, 0.16, 0.18], dtype=np.float32)
            img[bar_fg, :3] = np.array([0.12, 0.88, 0.34], dtype=np.float32)

    # Top NAV/COM bar & bottom softkey legend bar
    top_bar = v >= 0.90
    bot_bar = v <= 0.08
    img[(top_bar | bot_bar)[:, 0], :, :3] = np.array([0.02, 0.025, 0.035], dtype=np.float32)
    # Softkey dividers
    softkey_div = bot_bar & ((np.floor(u * 12) % 1 == 0) & ((u * 12) % 1 < 0.04))
    img[softkey_div, :3] = np.array([0.45, 0.50, 0.55], dtype=np.float32)
    return img


def generate_all_textures() -> dict[str, bpy.types.Image]:
    """Generate and pack all compact (<= 1024x1024) textures."""
    return {
        "livery_albedo": _load_or_build("Tex_DA40_Livery_Albedo", 1024, 1024, "sRGB", _build_livery_albedo),
        "wing_albedo": _load_or_build("Tex_DA40_Wing_Albedo", 1024, 1024, "sRGB", _build_wing_albedo),
        "carbon_albedo": _load_or_build("Tex_Carbon_Weave_Albedo", 512, 512, "sRGB", _build_carbon_albedo),
        "carbon_normal": _load_or_build("Tex_Carbon_Weave_Normal", 512, 512, "Non-Color", _build_carbon_normal),
        "tire_normal": _load_or_build("Tex_Tire_Tread_Normal", 512, 512, "Non-Color", _build_tire_normal),
        "leather_normal": _load_or_build("Tex_Charcoal_Leather_Normal", 512, 512, "Non-Color", _build_leather_normal),
        "metal_normal": _load_or_build("Tex_Brushed_Metal_Normal", 512, 512, "Non-Color", _build_metal_normal),
        "g1000_pfd": _load_or_build("Tex_G1000_PFD", 1024, 512, "sRGB", lambda w, h: _build_g1000_screen(w, h, True)),
        "g1000_mfd": _load_or_build("Tex_G1000_MFD", 1024, 512, "sRGB", lambda w, h: _build_g1000_screen(w, h, False)),
    }
