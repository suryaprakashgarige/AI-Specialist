"""
textures.py - Deterministic procedural PBR texture & crisp decal generator.
Writes cached RGBA/RGB PNGs to .tex_cache/ using pure Python+numpy+zlib (zero external deps),
loads them into Blender with explicit sRGB / Non-Color colorspace, and calls img.pack()
to guarantee Blender 5.2+ stability and full glTF 2.0 export parity.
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
    """Write HxWx4 uint8 array (top-down row order) to a valid PNG file."""
    h, w, c = rgba_u8.shape
    assert c == 4
    raw = b"".join(b"\x00" + rgba_u8[y].tobytes() for y in range(h))
    compressed = zlib.compress(raw, level=6)

    def chunk(tag: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", compressed) + chunk(b"IEND", b"")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(png)


def _tileable_fbm(size: int, seed: int, octaves: int = 4) -> np.ndarray:
    """Fast seamless periodic value-noise fBm in [0, 1]."""
    rng = np.random.default_rng(seed)
    out = np.zeros((size, size), dtype=np.float32)
    amp = 0.5
    freq = 4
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
    """Convert periodic 2D heightfield in [0,1] into tangent-space RGB normal map (uint8 RGBA)."""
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
    n = 512
    fbm = _tileable_fbm(n, seed=101, octaves=5)
    fine = _tileable_fbm(n, seed=102, octaves=3)
    # Subtle airfield mowing bands along X
    y_idx = np.linspace(0.0, 8.0 * np.pi, n, endpoint=False)[:, None]
    mow = 0.5 + 0.5 * np.sin(y_idx)
    # sRGB calibrated to map cleanly into deep natural airfield green under AgX (~0.045..0.09 linear)
    r = 0.17 + 0.06 * fbm + 0.025 * mow - 0.02 * fine
    g = 0.27 + 0.09 * fbm + 0.035 * mow - 0.02 * fine
    b = 0.12 + 0.04 * fbm + 0.012 * mow
    rgba = np.ones((n, n, 4), dtype=np.float32)
    rgba[..., 0] = np.clip(r, 0.0, 1.0)
    rgba[..., 1] = np.clip(g, 0.0, 1.0)
    rgba[..., 2] = np.clip(b, 0.0, 1.0)
    return (rgba * 255.0).astype(np.uint8)


def _make_grass_normal() -> np.ndarray:
    h = 0.6 * _tileable_fbm(512, seed=103, octaves=5) + 0.4 * _tileable_fbm(512, seed=104, octaves=3)
    return _height_to_normal_rgba(h, strength=1.8)


def _make_asphalt_albedo() -> np.ndarray:
    n = 512
    coarse = _tileable_fbm(n, seed=201, octaves=5)
    rng = np.random.default_rng(202)
    grain = rng.normal(0.0, 0.028, (n, n)).astype(np.float32)
    # Deep weathered asphalt in sRGB (~0.16..0.22 sRGB => ~0.024..0.040 linear under AgX)
    base = 0.18 + 0.05 * coarse + grain
    rgba = np.ones((n, n, 4), dtype=np.float32)
    rgba[..., 0] = np.clip(base, 0.05, 0.40)
    rgba[..., 1] = np.clip(base * 1.01, 0.05, 0.40)
    rgba[..., 2] = np.clip(base * 1.04, 0.05, 0.42)
    return (rgba * 255.0).astype(np.uint8)


def _make_asphalt_normal() -> np.ndarray:
    n = 512
    rng = np.random.default_rng(203)
    h = 0.45 * _tileable_fbm(n, seed=204, octaves=5) + 0.55 * rng.random((n, n)).astype(np.float32)
    return _height_to_normal_rgba(h, strength=1.6)


def _make_concrete_albedo() -> np.ndarray:
    n = 512
    fbm = _tileable_fbm(n, seed=301, octaves=5)
    rng = np.random.default_rng(302)
    speck = rng.normal(0.0, 0.016, (n, n)).astype(np.float32)
    base = 0.52 + 0.08 * fbm + speck
    # 4x4 expansion-joint slab grid (represents 8m tile -> 2m/4m concrete apron bays)
    joint = np.zeros((n, n), dtype=np.float32)
    step = n // 2
    for k in range(0, n, step):
        joint[k : k + 3, :] = 1.0
        joint[:, k : k + 3] = 1.0
    base = base * (1.0 - 0.42 * joint)
    rgba = np.ones((n, n, 4), dtype=np.float32)
    rgba[..., 0] = np.clip(base * 1.01, 0.1, 0.85)
    rgba[..., 1] = np.clip(base * 1.00, 0.1, 0.85)
    rgba[..., 2] = np.clip(base * 0.96, 0.1, 0.82)
    return (rgba * 255.0).astype(np.uint8)


def _make_concrete_normal() -> np.ndarray:
    n = 512
    h = 0.4 * _tileable_fbm(n, seed=303, octaves=4)
    step = n // 2
    for k in range(0, n, step):
        h[k : k + 3, :] = 0.0
        h[:, k : k + 3] = 0.0
    return _height_to_normal_rgba(h, strength=2.2)


def _make_corrugated_normal() -> np.ndarray:
    n = 512
    x = np.linspace(0.0, 16.0 * 2.0 * np.pi, n, endpoint=False)[None, :]
    h = np.broadcast_to(0.5 + 0.5 * np.sin(x), (n, n)).copy().astype(np.float32)
    return _height_to_normal_rgba(h, strength=2.4)


def _make_chainlink_rgba() -> np.ndarray:
    """Crisp 512x512 diamond chain-link security fence RGBA texture (true alpha cutouts)."""
    n = 512
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32) / n
    cells = 14.0
    d1 = np.abs(((xx + yy) * cells) % 1.0 - 0.5)
    d2 = np.abs(((xx - yy) * cells) % 1.0 - 0.5)
    wire_mask = (d1 < 0.075) | (d2 < 0.075)
    rgba = np.zeros((n, n, 4), dtype=np.float32)
    rgba[wire_mask, 0] = 0.62
    rgba[wire_mask, 1] = 0.64
    rgba[wire_mask, 2] = 0.67
    rgba[wire_mask, 3] = 1.0
    return (rgba * 255.0).astype(np.uint8)


# Minimal 5x7 crisp bitmap font for runway numbers & gate stencils
_FONT_5X7 = {
    "0": ["01110", "10001", "10011", "10101", "11001", "10001", "01110"],
    "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
    "2": ["01110", "10001", "00001", "00110", "01000", "10000", "11111"],
    "3": ["01110", "10001", "00001", "00110", "00001", "10001", "01110"],
    "4": ["00010", "00110", "01010", "10010", "11111", "00010", "00010"],
    "5": ["11111", "10000", "11110", "00001", "00001", "10001", "01110"],
    "7": ["11111", "00001", "00010", "00100", "01000", "01000", "01000"],
    "9": ["01110", "10001", "10001", "01111", "00001", "10001", "01110"],
    "G": ["01110", "10001", "10000", "10111", "10001", "10001", "01110"],
    " ": ["00000", "00000", "00000", "00000", "00000", "00000", "00000"],
}


def _make_text_decal_rgba(text: str, fg=(0.94, 0.94, 0.92), bg=(0.0, 0.0, 0.0, 0.0), w: int = 1024, h: int = 1024) -> np.ndarray:
    rgba = np.zeros((h, w, 4), dtype=np.float32)
    rgba[..., 0] = bg[0]
    rgba[..., 1] = bg[1]
    rgba[..., 2] = bg[2]
    rgba[..., 3] = bg[3]
    chars = list(text)
    cols = len(chars) * 6 - 1
    rows = 7
    pad_x = int(w * 0.10)
    pad_y = int(h * 0.12)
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


def build_all_textures() -> Dict[str, object]:
    """Synthesize (or load cached) all packed PBR maps and crisp 1024x1024 runway/gate decals."""
    tex = {
        "grass_albedo": _load_or_build("Tex_Grass_Albedo", "grass_albedo_512.png", "sRGB", _make_grass_albedo),
        "grass_normal": _load_or_build("Tex_Grass_Normal", "grass_normal_512.png", "Non-Color", _make_grass_normal),
        "asphalt_albedo": _load_or_build("Tex_Asphalt_Albedo", "asphalt_albedo_512.png", "sRGB", _make_asphalt_albedo),
        "asphalt_normal": _load_or_build("Tex_Asphalt_Normal", "asphalt_normal_512.png", "Non-Color", _make_asphalt_normal),
        "concrete_albedo": _load_or_build("Tex_Concrete_Albedo", "concrete_albedo_512.png", "sRGB", _make_concrete_albedo),
        "concrete_normal": _load_or_build("Tex_Concrete_Normal", "concrete_normal_512.png", "Non-Color", _make_concrete_normal),
        "corrugated_normal": _load_or_build("Tex_Corrugated_Normal", "corrugated_normal_512.png", "Non-Color", _make_corrugated_normal),
        "chainlink_rgba": _load_or_build("Tex_Chainlink_RGBA", "chainlink_rgba_512.png", "sRGB", _make_chainlink_rgba),
        "rwy_09": _load_or_build("Tex_RWY_09", "rwy_09_1024.png", "sRGB", lambda: _make_text_decal_rgba("09")),
        "rwy_27": _load_or_build("Tex_RWY_27", "rwy_27_1024.png", "sRGB", lambda: _make_text_decal_rgba("27")),
    }
    for g in range(1, 6):
        key = f"gate_{g}"
        tex[key] = _load_or_build(
            f"Tex_Gate_{g}",
            f"gate_{g}_1024.png",
            "sRGB",
            lambda gg=g: _make_text_decal_rgba(f"G{gg}", fg=(0.98, 0.78, 0.08), bg=(0.08, 0.08, 0.09, 0.92)),
        )
    return tex
