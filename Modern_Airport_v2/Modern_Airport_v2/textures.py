"""
textures.py - High-res deterministic procedural PBR texture & decal generator (v2.0).
Synthesizes packed PNGs into .tex_cache/ via pure Python+numpy+zlib (zero external deps):
- 1024x1024 micro-aggregate asphalt, tar-seamed concrete apron, mowed airfield grass,
  patchwork countryside terrain, gravel shoulders, standing-seam roof & corrugated normals,
  feathered touchdown rubber skids, stand oil/fuel stain decals, weathered paint breakup,
  crisp runway 09/27, gate G1-G5, taxiway signs (A, B, C, D, 09-27), and glowing FIDS boards.
"""
from __future__ import annotations

import struct
import zlib
from pathlib import Path
from typing import Dict

import bpy
import numpy as np

HERE = Path(__file__).resolve().parent
TEX_CACHE = HERE / ".tex_cache"


def _write_png_rgba(path: Path, rgba_u8: np.ndarray) -> None:
    h, w, c = rgba_u8.shape
    assert c == 4
    raw = b"".join(b"\x00" + rgba_u8[y].tobytes() for y in range(h))
    compressed = zlib.compress(raw, level=5)

    def chunk(tag: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", compressed) + chunk(b"IEND", b"")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(png)


def _tileable_fbm(size: int, seed: int, octaves: int = 5, base_freq: int = 4) -> np.ndarray:
    rng = np.random.default_rng(seed)
    out = np.zeros((size, size), dtype=np.float32)
    amp = 0.5
    freq = base_freq
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32) / size
    for _ in range(octaves):
        grid = rng.random((freq, freq)).astype(np.float32)
        gx = xx * freq
        gy = yy * freq
        x0 = np.floor(gx).astype(np.int32) % freq
        y0 = np.floor(gy).astype(np.int32) % freq
        x1 = (x0 + 1) % freq
        y1 = (y0 + 1) % freq
        fx = gx - np.floor(gx)
        fy = gy - np.floor(gy)
        sx = fx * fx * (3.0 - 2.0 * fx)
        sy = fy * fy * (3.0 - 2.0 * fy)
        v00 = grid[y0, x0]
        v10 = grid[y0, x1]
        v01 = grid[y1, x0]
        v11 = grid[y1, x1]
        v = (v00 * (1.0 - sx) + v10 * sx) * (1.0 - sy) + (v01 * (1.0 - sx) + v11 * sx) * sy
        out += amp * v
        amp *= 0.5
        freq = min(size, freq * 2)
    out -= out.min()
    out /= max(1e-6, float(out.max()))
    return out


def _height_to_normal_rgba(height: np.ndarray, strength: float = 2.0) -> np.ndarray:
    dx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * 0.5 * strength
    dy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * 0.5 * strength
    nx = -dx
    ny = dy
    nz = np.ones_like(height)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz)
    rgb = np.stack([nx * inv_len * 0.5 + 0.5, ny * inv_len * 0.5 + 0.5, nz * inv_len * 0.5 + 0.5], axis=-1)
    rgba = np.ones((height.shape[0], height.shape[1], 4), dtype=np.float32)
    rgba[..., :3] = np.clip(rgb, 0.0, 1.0)
    return (rgba * 255.0).astype(np.uint8)


def _pack_mr(roughness_01: np.ndarray, metallic_01: float = 0.0) -> np.ndarray:
    """glTF 2.0 compliant MetallicRoughness texture: G = Roughness, B = Metallic."""
    h, w = roughness_01.shape
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[..., 0] = 1.0
    rgba[..., 1] = np.clip(roughness_01, 0.04, 0.99)
    rgba[..., 2] = metallic_01
    return (rgba * 255.0).astype(np.uint8)


def _load_or_build(name: str, filename: str, colorspace: str, builder_fn):
    if name in bpy.data.images:
        img = bpy.data.images[name]
        img.colorspace_settings.name = colorspace
        return img
    path = TEX_CACHE / filename
    if not path.exists():
        rgba = builder_fn()
        _write_png_rgba(path, rgba)
    img = bpy.data.images.load(str(path), check_existing=True)
    img.name = name
    img.colorspace_settings.name = colorspace
    img.pack()
    return img


def _make_grass_albedo() -> np.ndarray:
    n = 1024
    macro = _tileable_fbm(n, seed=101, octaves=5, base_freq=4)
    dry = _tileable_fbm(n, seed=102, octaves=4, base_freq=8)
    y_idx = np.linspace(0.0, 10.0 * np.pi, n, endpoint=False)[:, None]
    mow = 0.5 + 0.5 * np.sin(y_idx)
    # Rich natural airfield turf with subtle dry straw patches & mowing bands
    r = 0.16 + 0.09 * macro + 0.05 * dry + 0.020 * mow
    g = 0.25 + 0.11 * macro + 0.03 * dry + 0.032 * mow
    b = 0.10 + 0.04 * macro + 0.015 * dry + 0.010 * mow
    rgba = np.ones((n, n, 4), dtype=np.float32)
    rgba[..., 0] = np.clip(r, 0.04, 0.55)
    rgba[..., 1] = np.clip(g, 0.06, 0.62)
    rgba[..., 2] = np.clip(b, 0.03, 0.35)
    return (rgba * 255.0).astype(np.uint8)


def _make_grass_normal() -> np.ndarray:
    h = 0.55 * _tileable_fbm(512, seed=103, octaves=5) + 0.45 * _tileable_fbm(512, seed=104, octaves=4, base_freq=16)
    return _height_to_normal_rgba(h, strength=2.2)


def _make_surroundings_albedo() -> np.ndarray:
    """Agricultural patchwork fields, wooded tracts, and earth tones for the 6.4km terrain skirt."""
    n = 1024
    fbm = _tileable_fbm(n, seed=151, octaves=5, base_freq=4)
    rng = np.random.default_rng(152)
    # 8x8 agricultural parcel grid with gentle field color shifts
    grid_n = 8
    yy, xx = np.mgrid[0:n, 0:n]
    gx = (xx * grid_n) // n
    gy = (yy * grid_n) // n
    field_r = rng.uniform(0.14, 0.30, (grid_n, grid_n)).astype(np.float32)
    field_g = rng.uniform(0.20, 0.34, (grid_n, grid_n)).astype(np.float32)
    field_b = rng.uniform(0.09, 0.17, (grid_n, grid_n)).astype(np.float32)
    r = field_r[gy, gx] * (0.75 + 0.5 * fbm)
    g = field_g[gy, gx] * (0.75 + 0.5 * fbm)
    b = field_b[gy, gx] * (0.75 + 0.5 * fbm)
    # Hedgerow borders along parcel edges
    border = ((xx % (n // grid_n)) < 5) | ((yy % (n // grid_n)) < 5)
    r[border] *= 0.55
    g[border] *= 0.65
    b[border] *= 0.55
    rgba = np.ones((n, n, 4), dtype=np.float32)
    rgba[..., 0] = np.clip(r, 0.04, 0.55)
    rgba[..., 1] = np.clip(g, 0.06, 0.58)
    rgba[..., 2] = np.clip(b, 0.03, 0.36)
    return (rgba * 255.0).astype(np.uint8)


def _make_gravel_albedo() -> np.ndarray:
    n = 512
    fbm = _tileable_fbm(n, seed=181, octaves=5, base_freq=8)
    rng = np.random.default_rng(182)
    pebble = rng.normal(0.0, 0.055, (n, n)).astype(np.float32)
    base = 0.34 + 0.12 * fbm + pebble
    rgba = np.ones((n, n, 4), dtype=np.float32)
    rgba[..., 0] = np.clip(base * 1.05, 0.12, 0.65)
    rgba[..., 1] = np.clip(base * 0.99, 0.11, 0.60)
    rgba[..., 2] = np.clip(base * 0.87, 0.09, 0.54)
    return (rgba * 255.0).astype(np.uint8)


def _make_asphalt_albedo() -> np.ndarray:
    n = 1024
    coarse = _tileable_fbm(n, seed=201, octaves=5, base_freq=4)
    med = _tileable_fbm(n, seed=202, octaves=4, base_freq=16)
    rng = np.random.default_rng(203)
    agg = rng.normal(0.0, 0.035, (n, n)).astype(np.float32)
    # Deep charcoal-slate weathered asphalt (sRGB ~0.13..0.22 -> rich dark runway under AgX)
    base = 0.14 + 0.065 * coarse + 0.025 * med + agg
    # Subtle longitudinal tar-crack repairs
    crack = np.abs(med - 0.5) < 0.004
    base[crack] *= 0.55
    rgba = np.ones((n, n, 4), dtype=np.float32)
    rgba[..., 0] = np.clip(base, 0.04, 0.38)
    rgba[..., 1] = np.clip(base * 1.01, 0.04, 0.38)
    rgba[..., 2] = np.clip(base * 1.05, 0.05, 0.40)
    return (rgba * 255.0).astype(np.uint8)


def _make_asphalt_normal() -> np.ndarray:
    n = 1024
    rng = np.random.default_rng(204)
    h = 0.35 * _tileable_fbm(n, seed=205, octaves=5, base_freq=8) + 0.65 * rng.random((n, n)).astype(np.float32)
    return _height_to_normal_rgba(h, strength=2.2)


def _make_asphalt_mr() -> np.ndarray:
    n = 512
    fbm = _tileable_fbm(n, seed=206, octaves=4)
    rough = 0.72 + 0.22 * fbm
    return _pack_mr(rough, metallic_01=0.0)


def _make_concrete_albedo() -> np.ndarray:
    n = 1024
    fbm = _tileable_fbm(n, seed=301, octaves=5, base_freq=4)
    stain = _tileable_fbm(n, seed=302, octaves=4, base_freq=8)
    rng = np.random.default_rng(303)
    speck = rng.normal(0.0, 0.022, (n, n)).astype(np.float32)
    # Calibrated medium-grey weathered apron concrete (sRGB ~0.42..0.54 -> NEVER clips to white!)
    base = 0.43 + 0.09 * fbm - 0.06 * (stain ** 2) + speck
    # 2x2 concrete expansion-joint slabs with dark bituminous tar seams
    step = n // 2
    tar = np.zeros((n, n), dtype=np.float32)
    for k in range(0, n, step):
        tar[k : k + 7, :] = 1.0
        tar[:, k : k + 7] = 1.0
    # Slight slab-to-slab tonal variation
    slab_var = np.ones((n, n), dtype=np.float32)
    slab_var[:step, step:] = 0.96
    slab_var[step:, :step] = 1.03
    base = base * slab_var * (1.0 - 0.62 * tar)
    rgba = np.ones((n, n, 4), dtype=np.float32)
    rgba[..., 0] = np.clip(base * 1.01, 0.08, 0.72)
    rgba[..., 1] = np.clip(base * 1.00, 0.08, 0.72)
    rgba[..., 2] = np.clip(base * 0.96, 0.08, 0.70)
    return (rgba * 255.0).astype(np.uint8)


def _make_concrete_normal() -> np.ndarray:
    n = 1024
    h = 0.45 * _tileable_fbm(n, seed=304, octaves=5, base_freq=8)
    step = n // 2
    for k in range(0, n, step):
        h[k : k + 7, :] = 0.0
        h[:, k : k + 7] = 0.0
    return _height_to_normal_rgba(h, strength=2.6)


def _make_concrete_mr() -> np.ndarray:
    n = 512
    fbm = _tileable_fbm(n, seed=305, octaves=4)
    rough = 0.74 + 0.20 * fbm
    return _pack_mr(rough, metallic_01=0.0)


def _make_skid_rgba() -> np.ndarray:
    """Feathered, multi-streak touchdown rubber tire buildup (replaces sharp grey bars)."""
    n = 512
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32) / n  # xx along runway X, yy across width Y
    # Smooth longitudinal bell curve (heaviest at touchdown, feathers smoothly to 0 at edges)
    lon = np.sin(np.pi * xx) ** 1.6
    # Twin main-gear wheel track Gaussian peaks + fine streak noise
    track1 = np.exp(-((yy - 0.34) / 0.13) ** 2)
    track2 = np.exp(-((yy - 0.66) / 0.13) ** 2)
    center = 0.35 * np.exp(-((yy - 0.50) / 0.07) ** 2)
    rng = np.random.default_rng(401)
    streaks = rng.uniform(0.55, 1.0, (n, 1)).astype(np.float32)
    fbm = _tileable_fbm(n, seed=402, octaves=4, base_freq=8)
    alpha = np.clip(lon * (track1 + track2 + center) * streaks * (0.65 + 0.55 * fbm) * 0.78, 0.0, 0.85)
    rgba = np.zeros((n, n, 4), dtype=np.float32)
    rgba[..., 0] = 0.04
    rgba[..., 1] = 0.04
    rgba[..., 2] = 0.045
    rgba[..., 3] = alpha
    return (rgba * 255.0).astype(np.uint8)


def _make_oil_stain_rgba() -> np.ndarray:
    """Subtle dark hydrocarbon/oil & tire turn-in stain decal centered on each aircraft stand."""
    n = 512
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32) / n
    r = np.sqrt(((xx - 0.5) * 2.1) ** 2 + ((yy - 0.5) * 1.9) ** 2)
    fbm = _tileable_fbm(n, seed=411, octaves=4, base_freq=6)
    mask = np.clip((1.0 - r) * 1.35 * (0.4 + 0.9 * fbm), 0.0, 1.0) ** 1.8
    rgba = np.zeros((n, n, 4), dtype=np.float32)
    rgba[..., 0] = 0.07
    rgba[..., 1] = 0.065
    rgba[..., 2] = 0.06
    rgba[..., 3] = np.clip(mask * 0.58, 0.0, 0.62)
    return (rgba * 255.0).astype(np.uint8)


def _make_weathered_paint(base_rgb, seed: int) -> np.ndarray:
    n = 512
    fbm = _tileable_fbm(n, seed=seed, octaves=5, base_freq=8)
    rng = np.random.default_rng(seed + 1)
    scuff = rng.normal(0.0, 0.025, (n, n)).astype(np.float32)
    wear = 0.82 + 0.22 * fbm + scuff
    rgba = np.ones((n, n, 4), dtype=np.float32)
    for ch in range(3):
        rgba[..., ch] = np.clip(base_rgb[ch] * wear, 0.02, 0.92)
    return (rgba * 255.0).astype(np.uint8)


def _make_corrugated_normal() -> np.ndarray:
    n = 512
    x = np.linspace(0.0, 18.0 * 2.0 * np.pi, n, endpoint=False)[None, :]
    h = np.broadcast_to(0.5 + 0.5 * np.sin(x), (n, n)).copy().astype(np.float32)
    return _height_to_normal_rgba(h, strength=2.6)


def _make_standing_seam_normal() -> np.ndarray:
    """Architectural standing-seam metal roof ribs + cross-panel expansion joints."""
    n = 512
    h = np.full((n, n), 0.2, dtype=np.float32)
    for x in range(0, n, 32):
        h[:, x : x + 4] = 1.0
    for y in range(0, n, 128):
        h[y : y + 2, :] = 0.0
    return _height_to_normal_rgba(h, strength=2.8)


def _make_chainlink_rgba() -> np.ndarray:
    n = 512
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32) / n
    cells = 14.0
    d1 = np.abs(((xx + yy) * cells) % 1.0 - 0.5)
    d2 = np.abs(((xx - yy) * cells) % 1.0 - 0.5)
    wire_mask = (d1 < 0.075) | (d2 < 0.075)
    rgba = np.zeros((n, n, 4), dtype=np.float32)
    rgba[wire_mask, 0] = 0.56
    rgba[wire_mask, 1] = 0.58
    rgba[wire_mask, 2] = 0.61
    rgba[wire_mask, 3] = 1.0
    return (rgba * 255.0).astype(np.uint8)


_FONT_5X7 = {
    "0": ["01110", "10001", "10011", "10101", "11001", "10001", "01110"],
    "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
    "2": ["01110", "10001", "00001", "00110", "01000", "10000", "11111"],
    "3": ["01110", "10001", "00001", "00110", "00001", "10001", "01110"],
    "4": ["00010", "00110", "01010", "10010", "11111", "00010", "00010"],
    "5": ["11111", "10000", "11110", "00001", "00001", "10001", "01110"],
    "7": ["11111", "00001", "00010", "00100", "01000", "01000", "01000"],
    "9": ["01110", "10001", "10001", "01111", "00001", "10001", "01110"],
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "B": ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    "C": ["01110", "10001", "10000", "10000", "10000", "10001", "01110"],
    "D": ["11110", "10001", "10001", "10001", "10001", "10001", "11110"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "G": ["01110", "10001", "10000", "10111", "10001", "10001", "01110"],
    "P": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "-": ["00000", "00000", "00000", "11111", "00000", "00000", "00000"],
    " ": ["00000", "00000", "00000", "00000", "00000", "00000", "00000"],
}


def _make_text_decal_rgba(text: str, fg=(0.90, 0.90, 0.87), bg=(0.0, 0.0, 0.0, 0.0), w: int = 1024, h: int = 1024, border_rgb=None) -> np.ndarray:
    rgba = np.zeros((h, w, 4), dtype=np.float32)
    rgba[..., 0] = bg[0]
    rgba[..., 1] = bg[1]
    rgba[..., 2] = bg[2]
    rgba[..., 3] = bg[3]
    if border_rgb is not None:
        bw = max(6, min(w, h) // 22)
        rgba[:bw, :, :3] = border_rgb
        rgba[-bw:, :, :3] = border_rgb
        rgba[:, :bw, :3] = border_rgb
        rgba[:, -bw:, :3] = border_rgb
        rgba[:bw, :, 3] = 1.0
        rgba[-bw:, :, 3] = 1.0
        rgba[:, :bw, 3] = 1.0
        rgba[:, -bw:, 3] = 1.0
    chars = list(text)
    cols = len(chars) * 6 - 1
    rows = 7
    pad_x = int(w * 0.12)
    pad_y = int(h * 0.18)
    cw = max(1, (w - 2 * pad_x) // cols)
    ch = max(1, (h - 2 * pad_y) // rows)
    ox = (w - cw * cols) // 2
    oy = (h - ch * rows) // 2
    for ci, ch_sym in enumerate(chars):
        glyph = _FONT_5X7.get(ch_sym, _FONT_5X7[" "])
        for r in range(7):
            for c in range(5):
                if glyph[r][c] == "1":
                    x0 = ox + (ci * 6 + c) * cw
                    y0 = oy + r * ch
                    rgba[y0 : y0 + ch, x0 : x0 + cw, 0] = fg[0]
                    rgba[y0 : y0 + ch, x0 : x0 + cw, 1] = fg[1]
                    rgba[y0 : y0 + ch, x0 : x0 + cw, 2] = fg[2]
                    rgba[y0 : y0 + ch, x0 : x0 + cw, 3] = 1.0
    return (rgba * 255.0).astype(np.uint8)


def _make_fids_board_rgba() -> np.ndarray:
    """Glowing Flight Information Display System (FIDS) departure screen for terminal interior."""
    w, h = 512, 256
    rgba = np.zeros((h, w, 4), dtype=np.float32)
    rgba[..., 0] = 0.04
    rgba[..., 1] = 0.08
    rgba[..., 2] = 0.18
    rgba[..., 3] = 1.0
    # Top gold header bar
    rgba[10:42, 12:-12, 0] = 0.95
    rgba[10:42, 12:-12, 1] = 0.72
    rgba[10:42, 12:-12, 2] = 0.08
    # 7 flight timetable rows (cyan/amber/green status blocks)
    for row in range(7):
        y0 = 54 + row * 26
        rgba[y0 : y0 + 14, 18:100, :3] = (0.95, 0.95, 0.95)
        rgba[y0 : y0 + 14, 120:320, :3] = (0.45, 0.85, 1.0)
        rgba[y0 : y0 + 14, 340:410, :3] = (0.98, 0.78, 0.15)
        status_col = (0.15, 0.95, 0.35) if row % 3 != 0 else (0.98, 0.65, 0.10)
        rgba[y0 : y0 + 14, 428:492, :3] = status_col
    return (rgba * 255.0).astype(np.uint8)


def build_all_textures() -> Dict[str, object]:
    tex = {
        "grass_albedo": _load_or_build("Tex_Grass_Albedo", "grass_albedo_1024.png", "sRGB", _make_grass_albedo),
        "grass_normal": _load_or_build("Tex_Grass_Normal", "grass_normal_512.png", "Non-Color", _make_grass_normal),
        "surroundings_albedo": _load_or_build("Tex_Surroundings_Albedo", "surroundings_albedo_1024.png", "sRGB", _make_surroundings_albedo),
        "gravel_albedo": _load_or_build("Tex_Gravel_Albedo", "gravel_albedo_512.png", "sRGB", _make_gravel_albedo),
        "asphalt_albedo": _load_or_build("Tex_Asphalt_Albedo", "asphalt_albedo_1024.png", "sRGB", _make_asphalt_albedo),
        "asphalt_normal": _load_or_build("Tex_Asphalt_Normal", "asphalt_normal_1024.png", "Non-Color", _make_asphalt_normal),
        "asphalt_mr": _load_or_build("Tex_Asphalt_MR", "asphalt_mr_512.png", "Non-Color", _make_asphalt_mr),
        "concrete_albedo": _load_or_build("Tex_Concrete_Albedo", "concrete_albedo_1024.png", "sRGB", _make_concrete_albedo),
        "concrete_normal": _load_or_build("Tex_Concrete_Normal", "concrete_normal_1024.png", "Non-Color", _make_concrete_normal),
        "concrete_mr": _load_or_build("Tex_Concrete_MR", "concrete_mr_512.png", "Non-Color", _make_concrete_mr),
        "skid_rgba": _load_or_build("Tex_Runway_Skid_RGBA", "skid_rgba_512.png", "sRGB", _make_skid_rgba),
        "oil_stain_rgba": _load_or_build("Tex_Apron_OilStain_RGBA", "oil_stain_rgba_512.png", "sRGB", _make_oil_stain_rgba),
        "paint_white_weathered": _load_or_build("Tex_Paint_White_Weathered", "paint_white_512.png", "sRGB", lambda: _make_weathered_paint((0.86, 0.85, 0.82), 501)),
        "paint_yellow_weathered": _load_or_build("Tex_Paint_Yellow_Weathered", "paint_yellow_512.png", "sRGB", lambda: _make_weathered_paint((0.92, 0.70, 0.08), 503)),
        "corrugated_normal": _load_or_build("Tex_Corrugated_Normal", "corrugated_normal_512.png", "Non-Color", _make_corrugated_normal),
        "standing_seam_normal": _load_or_build("Tex_StandingSeam_Normal", "standing_seam_normal_512.png", "Non-Color", _make_standing_seam_normal),
        "chainlink_rgba": _load_or_build("Tex_Chainlink_RGBA", "chainlink_rgba_512.png", "sRGB", _make_chainlink_rgba),
        "rwy_09": _load_or_build("Tex_RWY_09", "rwy_09_1024.png", "sRGB", lambda: _make_text_decal_rgba("09")),
        "rwy_27": _load_or_build("Tex_RWY_27", "rwy_27_1024.png", "sRGB", lambda: _make_text_decal_rgba("27")),
        "sign_09_27": _load_or_build("Tex_Sign_09_27", "sign_09_27.png", "sRGB", lambda: _make_text_decal_rgba("09-27", fg=(0.98, 0.98, 0.98), bg=(0.72, 0.04, 0.04, 1.0), w=512, h=256, border_rgb=(0.95, 0.95, 0.95))),
        "fids_board": _load_or_build("Tex_FIDS_Board", "fids_board.png", "sRGB", _make_fids_board_rgba),
        "gantry_depart": _load_or_build("Tex_Gantry_Depart", "gantry_depart.png", "sRGB", lambda: _make_text_decal_rgba("DEPART", fg=(0.98, 0.98, 0.98), bg=(0.03, 0.32, 0.14, 1.0), w=512, h=192, border_rgb=(0.95, 0.95, 0.95))),
    }
    for letter in ("A", "B", "C", "D"):
        tex[f"sign_{letter}"] = _load_or_build(
            f"Tex_Sign_{letter}",
            f"sign_{letter}.png",
            "sRGB",
            lambda lt=letter: _make_text_decal_rgba(lt, fg=(0.98, 0.80, 0.05), bg=(0.06, 0.06, 0.07, 1.0), w=256, h=256, border_rgb=(0.98, 0.80, 0.05)),
        )
    for g in range(1, 6):
        tex[f"gate_{g}"] = _load_or_build(
            f"Tex_Gate_{g}",
            f"gate_{g}_1024.png",
            "sRGB",
            lambda gg=g: _make_text_decal_rgba(f"G{gg}", fg=(0.98, 0.78, 0.08), bg=(0.08, 0.08, 0.09, 0.92)),
        )
    return tex
