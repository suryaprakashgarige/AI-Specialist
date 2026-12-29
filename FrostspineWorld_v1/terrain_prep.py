"""
terrain_prep.py - Vectorized NumPy terrain erosion, horizon-based AO, biome splat,
depth/foam, procedural ashlar masonry, runway markings, multi-scale detail normals,
and soft-particle texture baker for Frostspine World v2.0.

Runs cleanly inside Blender Python (uses bpy only to decode colormap_2048.jpg,
zero Pillow dependency) and writes byte-exact PNGs via struct/zlib.
"""
from __future__ import annotations

import json
import math
import struct
import zlib
from pathlib import Path

import numpy as np

from params import ASSETS_DIR, PARAMS, load_heightmap

BAKED_DIR = ASSETS_DIR / "baked"


# ---------------------------------------------------------------------------
# Pure-stdlib byte-exact PNG writer (RGBA / RGB / Grayscale 8-bit)
# ---------------------------------------------------------------------------
def _png_chunk(tag: bytes, data: bytes) -> bytes:
    return struct.pack("!I", len(data)) + tag + data + struct.pack("!I", zlib.crc32(tag + data) & 0xFFFFFFFF)


def write_png_rgba(path: Path, rgba_u8: np.ndarray) -> None:
    """Write an (H, W, 4) uint8 array with row 0 = TOP of image to PNG."""
    h, w, c = rgba_u8.shape
    assert c == 4 and rgba_u8.dtype == np.uint8
    raw = np.empty((h, w * 4 + 1), dtype=np.uint8)
    raw[:, 0] = 0
    raw[:, 1:] = rgba_u8.reshape(h, w * 4)
    ihdr = struct.pack("!IIBBBBB", w, h, 8, 6, 0, 0, 0)
    idat = zlib.compress(raw.tobytes(), level=5)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + _png_chunk(b"IHDR", ihdr) + _png_chunk(b"IDAT", idat) + _png_chunk(b"IEND", b""))


def write_png_rgb(path: Path, rgb_u8: np.ndarray) -> None:
    """Write an (H, W, 3) uint8 array with row 0 = TOP of image to PNG."""
    h, w, c = rgb_u8.shape
    assert c == 3 and rgb_u8.dtype == np.uint8
    raw = np.empty((h, w * 3 + 1), dtype=np.uint8)
    raw[:, 0] = 0
    raw[:, 1:] = rgb_u8.reshape(h, w * 3)
    ihdr = struct.pack("!IIBBBBB", w, h, 8, 2, 0, 0, 0)
    idat = zlib.compress(raw.tobytes(), level=5)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + _png_chunk(b"IHDR", ihdr) + _png_chunk(b"IDAT", idat) + _png_chunk(b"IEND", b""))


def _flip_v_u8(arr: np.ndarray) -> np.ndarray:
    """Convert row-0=South array into PNG row-0=North (top) image orientation."""
    return np.ascontiguousarray(arr[::-1])


# ---------------------------------------------------------------------------
# Vectorized math / noise / resampling helpers
# ---------------------------------------------------------------------------
def _smoothstep(a: float, b: float, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - a) / max(1e-6, b - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _catmull_rom_axis(a: np.ndarray, n: int, axis: int) -> np.ndarray:
    m = a.shape[axis]
    t = np.clip(np.linspace(0.0, 1.0, n, dtype=np.float32) * m - 0.5, 0.0, m - 1.0001)
    i = np.floor(t).astype(np.int32)
    f = t - i
    w0 = ((-0.5 * f + 1.0) * f - 0.5) * f
    w1 = (1.5 * f - 2.5) * f * f + 1.0
    w2 = ((-1.5 * f + 2.0) * f + 0.5) * f
    w3 = (0.5 * f - 0.5) * f * f
    out = np.zeros(a.shape[:axis] + (n,) + a.shape[axis + 1 :], dtype=np.float32)
    shape = [1] * a.ndim
    shape[axis] = n
    for k, w in ((-1, w0), (0, w1), (1, w2), (2, w3)):
        idx = np.clip(i + k, 0, m - 1)
        out += np.take(a, idx, axis=axis) * w.reshape(shape)
    return out


def _bicubic_resize(a: np.ndarray, n: int) -> np.ndarray:
    return _catmull_rom_axis(_catmull_rom_axis(a, n, 0), n, 1)


def _box_blur(a: np.ndarray, radius: int, passes: int = 2) -> np.ndarray:
    out = a.astype(np.float32).copy()
    k = 2 * radius + 1
    for _ in range(passes):
        p = np.pad(out, radius, mode="edge")
        cs = np.pad(p, ((0, 0), (1, 0)), mode="constant").cumsum(axis=1)
        out = (cs[:, k:] - cs[:, :-k]) / float(k)
        p = out
        cs = np.pad(p, ((1, 0), (0, 0)), mode="constant").cumsum(axis=0)
        out = (cs[k:, :] - cs[:-k, :]) / float(k)
    return out


def _periodic_value_noise(n: int, cells: int, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    g = rng.random((cells, cells), dtype=np.float32)
    t = np.linspace(0.0, float(cells), n, endpoint=False, dtype=np.float32)
    i0 = np.floor(t).astype(np.int32) % cells
    i1 = (i0 + 1) % cells
    f = t - np.floor(t)
    f = f * f * (3.0 - 2.0 * f)
    fx = f[None, :]
    fy = f[:, None]
    v00 = g[i0[:, None], i0[None, :]]
    v10 = g[i0[:, None], i1[None, :]]
    v01 = g[i1[:, None], i0[None, :]]
    v11 = g[i1[:, None], i1[None, :]]
    return (v00 * (1.0 - fx) + v10 * fx) * (1.0 - fy) + (v01 * (1.0 - fx) + v11 * fx) * fy


def _periodic_fbm(n: int, base_cells: int, octaves: int, seed: int, ridged: bool = False, gain: float = 0.5) -> np.ndarray:
    out = np.zeros((n, n), dtype=np.float32)
    amp = 1.0
    tot = 0.0
    for o in range(octaves):
        v = _periodic_value_noise(n, base_cells * (2 ** o), seed + o * 17)
        if ridged:
            v = (1.0 - np.abs(v * 2.0 - 1.0)) ** 2
        out += v * amp
        tot += amp
        amp *= gain
    return out / max(1e-6, tot)


def _height_to_normal_rgba(h: np.ndarray, strength: float, wrap: bool = False) -> np.ndarray:
    if wrap:
        dx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.5 * strength
        dy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 0.5 * strength
    else:
        dx = np.gradient(h, axis=1) * strength
        dy = np.gradient(h, axis=0) * strength
    nx = -dx
    ny = -dy
    nz = np.ones_like(h)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    rgb = np.stack([(nx * inv_len) * 0.5 + 0.5, (ny * inv_len) * 0.5 + 0.5, (nz * inv_len) * 0.5 + 0.5], axis=-1)
    return np.clip(rgb * 255.0 + 0.5, 0, 255).astype(np.uint8)


# ---------------------------------------------------------------------------
# Masked hydraulic + thermal erosion
# ---------------------------------------------------------------------------
def _erode_masked(h: np.ndarray, protect: np.ndarray, seed: int = 42) -> np.ndarray:
    """Fast vectorized droplet hydraulic erosion + thermal talus relaxation masked by (1 - protect)."""
    rng = np.random.default_rng(seed)
    n = h.shape[0]
    work = h.astype(np.float32).copy()
    erode_w = np.clip(1.0 - protect, 0.0, 1.0).astype(np.float32)

    drops = 42000
    batches = 4
    steps = 44
    for _ in range(batches):
        x = rng.random(drops, dtype=np.float32) * (n - 3) + 1.0
        y = rng.random(drops, dtype=np.float32) * (n - 3) + 1.0
        dx = np.zeros(drops, dtype=np.float32)
        dy = np.zeros(drops, dtype=np.float32)
        sed = np.zeros(drops, dtype=np.float32)
        vel = np.ones(drops, dtype=np.float32)
        water = np.ones(drops, dtype=np.float32)
        delta = np.zeros(n * n, dtype=np.float32)

        for _s in range(steps):
            c = x.astype(np.int32)
            r = y.astype(np.int32)
            fx = x - c
            fy = y - r
            h00 = work[r, c]
            h10 = work[r, c + 1]
            h01 = work[r + 1, c]
            h11 = work[r + 1, c + 1]
            gx = (h10 - h00) * (1.0 - fy) + (h11 - h01) * fy
            gy = (h01 - h00) * (1.0 - fx) + (h11 - h10) * fx
            old = (h00 * (1.0 - fx) + h10 * fx) * (1.0 - fy) + (h01 * (1.0 - fx) + h11 * fx) * fy

            dx = dx * 0.22 - gx * 0.78
            dy = dy * 0.22 - gy * 0.78
            ln = np.sqrt(dx * dx + dy * dy) + 1e-6
            dx /= ln
            dy /= ln

            nx = np.clip(x + dx, 1.0, n - 2.001)
            ny = np.clip(y + dy, 1.0, n - 2.001)
            nc = nx.astype(np.int32)
            nr = ny.astype(np.int32)
            nfx = nx - nc
            nfy = ny - nr
            new_h = (
                (work[nr, nc] * (1.0 - nfx) + work[nr, nc + 1] * nfx) * (1.0 - nfy)
                + (work[nr + 1, nc] * (1.0 - nfx) + work[nr + 1, nc + 1] * nfx) * nfy
            )
            diff = new_h - old
            cap = np.maximum(-diff, 0.8) * vel * water * 0.42
            dep_mask = (sed > cap) | (diff > 0.0)
            dep = np.where(dep_mask, np.where(diff > 0.0, np.minimum(diff, sed), (sed - cap) * 0.28), -(cap - sed) * 0.22)
            dep = np.clip(dep, -14.0, 14.0)
            sed -= dep
            vel = np.sqrt(np.maximum(vel * vel - diff * 0.08, 0.1))
            water *= 0.96

            idx0 = r * n + c
            np.add.at(delta, idx0, dep * (1.0 - fx) * (1.0 - fy))
            np.add.at(delta, idx0 + 1, dep * fx * (1.0 - fy))
            np.add.at(delta, idx0 + n, dep * (1.0 - fx) * fy)
            np.add.at(delta, idx0 + n + 1, dep * fx * fy)

            x, y = nx, ny

        work += delta.reshape(n, n) * erode_w

    # Thermal talus smoothing on steep slopes (prevents unnatural spikes)
    talus = 36.0
    for _ in range(5):
        padded = np.pad(work, 1, mode="edge")
        avg_n = (padded[:-2, 1:-1] + padded[2:, 1:-1] + padded[1:-1, :-2] + padded[1:-1, 2:]) * 0.25
        diff_t = work - avg_n
        steep = np.abs(diff_t) > talus
        work -= np.where(steep, (diff_t - np.sign(diff_t) * talus) * 0.22, 0.0) * erode_w

    # Blend back strictly respecting protection mask & gentle amplitude cap
    delta_total = np.clip(work - h, -160.0, 120.0)
    return h + delta_total * erode_w


# ---------------------------------------------------------------------------
# Horizon-based Ambient Occlusion (16 compass directions)
# ---------------------------------------------------------------------------
def _compute_horizon_ao(h_m: np.ndarray, world_span: float, v_ex: float) -> np.ndarray:
    n = h_m.shape[0]
    cell_m = (world_span * 1000.0) / (n - 1)
    h_scaled = h_m * v_ex
    dirs = 16
    radii = (2, 5, 10, 20, 36, 56)
    occ = np.zeros((n, n), dtype=np.float32)

    ys = np.arange(n, dtype=np.int32)[:, None]
    xs = np.arange(n, dtype=np.int32)[None, :]
    for d in range(dirs):
        ang = 2.0 * math.pi * d / dirs
        cx = math.cos(ang)
        sy = math.sin(ang)
        max_sin = np.zeros((n, n), dtype=np.float32)
        for rad in radii:
            ox = np.clip(xs + int(round(cx * rad)), 0, n - 1)
            oy = np.clip(ys + int(round(sy * rad)), 0, n - 1)
            dh = h_scaled[oy, ox] - h_scaled
            dist = rad * cell_m
            sin_elev = dh / np.sqrt(dh * dh + dist * dist + 1e-6)
            max_sin = np.maximum(max_sin, sin_elev)
        occ += np.clip(max_sin, 0.0, 1.0)

    ao = 1.0 - (occ / float(dirs)) * 1.18
    # Add fine local concavity boost for gully/canyon crispness
    lap = h_scaled - _box_blur(h_scaled, radius=2, passes=1)
    ao += np.clip(lap / 180.0, -0.14, 0.08)
    return np.clip(ao, 0.28, 1.0).astype(np.float32)


# ---------------------------------------------------------------------------
# Procedural Ashlar Stone, Runway Markings, Waterfall & Soft Cloud Textures
# ---------------------------------------------------------------------------
def _bake_ashlar_stone(out_albedo: Path, out_normal: Path, size: int = 512) -> None:
    y, x = np.mgrid[0:size, 0:size].astype(np.float32) / size
    rows = 8
    cols = 4
    row_i = np.floor(y * rows).astype(np.int32)
    x_shift = (x * cols + (row_i % 2) * 0.5) % cols
    col_i = np.floor(x_shift).astype(np.int32)
    fy = (y * rows) % 1.0
    fx = x_shift % 1.0

    # Recessed mortar channels
    edge_y = np.minimum(fy, 1.0 - fy)
    edge_x = np.minimum(fx, 1.0 - fx)
    mortar = 1.0 - _smoothstep(0.025, 0.065, np.minimum(edge_x * 1.6, edge_y))

    rng = np.random.default_rng(101)
    tile_tint = rng.uniform(0.86, 1.10, (rows, cols)).astype(np.float32)
    var = tile_tint[row_i % rows, col_i % cols]
    grain = _periodic_fbm(size, 16, 4, seed=77)
    fine = _periodic_fbm(size, 64, 3, seed=91)

    height = (1.0 - mortar * 0.72) + (grain - 0.5) * 0.16 + (fine - 0.5) * 0.08
    base = np.clip(var * (0.84 + grain * 0.20) - mortar * 0.26, 0.25, 1.0)
    rgb = np.stack([base * 0.96, base * 0.94, base * 0.89], axis=-1)
    write_png_rgb(out_albedo, np.clip(rgb * 255.0, 0, 255).astype(np.uint8))
    write_png_rgb(out_normal, _height_to_normal_rgba(height, strength=7.5, wrap=True))


# Minimal crisp 5x7 bitmap font for painted runway numbers (0-9)
_FONT_5X7 = {
    "0": ["01110", "10001", "10011", "10101", "11001", "10001", "01110"],
    "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
    "2": ["01110", "10001", "00001", "00110", "01000", "10000", "11111"],
    "3": ["11110", "00001", "00001", "01110", "00001", "00001", "11110"],
    "4": ["00010", "00110", "01010", "10010", "11111", "00010", "00010"],
    "5": ["11111", "10000", "11110", "00001", "00001", "10001", "01110"],
    "6": ["01110", "10000", "11110", "10001", "10001", "10001", "01110"],
    "7": ["11111", "00001", "00010", "00100", "01000", "01000", "01000"],
    "8": ["01110", "10001", "10001", "01110", "10001", "10001", "01110"],
    "9": ["01110", "10001", "10001", "01111", "00001", "00010", "01100"],
}


def _stamp_text(canvas: np.ndarray, text: str, cx: int, cy: int, scale_x: int, scale_y: int, upside_down: bool = False) -> None:
    if upside_down:
        text = text[::-1]
    glyph_w = 5 * scale_x
    gap = 2 * scale_x
    total_w = len(text) * glyph_w + max(0, len(text) - 1) * gap
    x0 = cx - total_w // 2
    y0 = cy - (7 * scale_y) // 2
    for idx, ch in enumerate(text):
        rows = _FONT_5X7[ch]
        if upside_down:
            rows = [r[::-1] for r in rows[::-1]]
        gx = x0 + idx * (glyph_w + gap)
        for ry, row in enumerate(rows):
            for rx, bit in enumerate(row):
                if bit == "1":
                    px0 = gx + rx * scale_x
                    py0 = y0 + ry * scale_y
                    canvas[max(0, py0) : py0 + scale_y, max(0, px0) : px0 + scale_x] = 0.94


def _bake_runway_texture(out_path: Path, w: int = 512, h: int = 2048) -> None:
    # Base asphalt grain + tire skid darkening near touchdown zones
    grain = _periodic_fbm(w, 32, 4, seed=33)
    asphalt = np.tile(grain, (h // w, 1))
    base = 0.085 + (asphalt - 0.5) * 0.032

    # Longitudinal tire rubber wear streaks
    xs = np.linspace(-1.0, 1.0, w, dtype=np.float32)[None, :]
    ys = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
    skid_x = np.exp(-((xs - 0.0) / 0.34) ** 2)
    skid_y = np.exp(-((ys - 0.21) / 0.09) ** 2) + np.exp(-((ys - 0.79) / 0.09) ** 2)
    base -= skid_x * skid_y * 0.035
    base = np.clip(base, 0.04, 0.20)

    paint = np.zeros((h, w), dtype=np.float32)

    # Edge stripes
    paint[:, 22:36] = 0.92
    paint[:, w - 36 : w - 22] = 0.92

    # Threshold piano keys (both ends: South=bottom=36, North=top=18)
    for y_start, y_end in ((42, 178), (h - 178, h - 42)):
        for kx in (64, 114, 164, w - 186, w - 136, w - 86):
            paint[y_start:y_end, kx : kx + 22] = 0.95

    # Runway designator numbers ("36" at South end facing North, "18" at North end facing South)
    _stamp_text(paint, "18", w // 2, 265, scale_x=18, scale_y=16, upside_down=True)
    _stamp_text(paint, "36", w // 2, h - 265, scale_x=18, scale_y=16, upside_down=False)

    # Aiming point bars (twin wide rectangles)
    for ay in (430, h - 550):
        paint[ay : ay + 120, 110:176] = 0.95
        paint[ay : ay + 120, w - 176 : w - 110] = 0.95

    # Touchdown zone markers
    for ty in (610, 725, h - 645, h - 760):
        for off in (110, 146, w - 166, w - 130):
            paint[ty : ty + 52, off : off + 20] = 0.90

    # Dashed centerline (kept strictly clear of painted runway numbers)
    cy = 370
    while cy < h - 410:
        paint[cy : cy + 72, w // 2 - 9 : w // 2 + 9] = 0.94
        cy += 136

    r = np.clip(base * (1.0 - paint) + 0.91 * paint, 0.0, 1.0)
    g = np.clip((base + 0.004) * (1.0 - paint) + 0.91 * paint, 0.0, 1.0)
    b = np.clip((base + 0.010) * (1.0 - paint) + 0.88 * paint, 0.0, 1.0)
    rgb = np.stack([r, g, b], axis=-1)
    write_png_rgb(out_path, np.clip(rgb * 255.0, 0, 255).astype(np.uint8))


def _bake_soft_particle_textures() -> None:
    # 1. Vertical frothy waterfall flow streak ribbon (RGBA)
    n = 256
    ys = np.linspace(0.0, 1.0, n, dtype=np.float32)[:, None]
    xs = np.linspace(-1.0, 1.0, n, dtype=np.float32)[None, :]
    noise_hi = _periodic_fbm(n, 8, 4, seed=55)
    # Stretch vertically for fast-falling water streaks
    streaks = 0.55 + 0.45 * _periodic_value_noise(n, 16, 12)
    streaks = streaks * 0.5 + np.roll(streaks, 3, axis=0) * 0.3 + np.roll(streaks, 9, axis=0) * 0.2
    edge_fade = np.clip(1.0 - (np.abs(xs) / 0.88) ** 2.4, 0.0, 1.0)
    top_foam = np.exp(-((ys - 0.04) / 0.08) ** 2) * 0.65
    bot_fade = _smoothstep(0.0, 0.22, 1.0 - ys)
    alpha = np.clip((edge_fade * (0.40 + 0.55 * streaks * noise_hi + top_foam)) * bot_fade, 0.0, 0.92)
    col_r = np.clip(0.76 + top_foam * 0.24 + streaks * 0.14, 0.0, 1.0)
    col_g = np.clip(0.90 + top_foam * 0.10 + streaks * 0.08, 0.0, 1.0)
    col_b = np.clip(0.97 + streaks * 0.03, 0.0, 1.0)
    rgba_wf = np.clip(np.stack([col_r, col_g, col_b, alpha], axis=-1) * 255.0, 0, 255).astype(np.uint8)
    write_png_rgba(BAKED_DIR / "waterfall_streak_256.png", rgba_wf)

    # 2. Soft Gaussian FBM cloud / plume / mist / dust puff (RGBA)
    yy, xx = np.mgrid[-1.0:1.0:256j, -1.0:1.0:256j].astype(np.float32)
    rad = np.sqrt(xx * xx + yy * yy)
    fbm_c = _periodic_fbm(n, 4, 4, seed=211)
    falloff = np.clip(1.0 - _smoothstep(0.28, 0.95, rad + (fbm_c - 0.5) * 0.35), 0.0, 1.0)
    val = np.clip(0.84 + fbm_c * 0.16, 0.0, 1.0)
    rgba_c = np.clip(np.stack([val, val, val, falloff ** 1.4], axis=-1) * 255.0, 0, 255).astype(np.uint8)
    write_png_rgba(BAKED_DIR / "cloud_puff_256.png", rgba_c)


# ---------------------------------------------------------------------------
# Master bake runner
# ---------------------------------------------------------------------------
def bake_all_terrain_assets(force: bool = False) -> dict:
    BAKED_DIR.mkdir(parents=True, exist_ok=True)
    meta_path = BAKED_DIR / "baked_meta.json"
    required = (
        "eroded_height_512.f32",
        "erosion_normal_1024.png",
        "baked_ao_1024.png",
        "splat_masks_1024.png",
        "foam_depth_1024.png",
        "terrain_albedo_baked_2048.png",
        "terrain_rough_1024.png",
        "detail_rock_normal_512.png",
        "detail_micro_normal_512.png",
        "water_normal_512.png",
        "stone_ashlar_albedo_512.png",
        "stone_ashlar_normal_512.png",
        "runway_markings_512x2048.png",
        "waterfall_streak_256.png",
        "cloud_puff_256.png",
        "baked_meta.json",
    )
    if not force and all((BAKED_DIR / f).exists() for f in required):
        return json.loads(meta_path.read_text(encoding="utf-8"))

    import bpy

    print("[PREP] Loading source heightmap & colormap...")
    m = PARAMS["grid_size"]
    s = PARAMS["world_span"]
    v_ex = PARAMS["vertical_exaggeration"]
    h512 = np.array(load_heightmap(), dtype=np.float32).reshape(m, m)

    # Decode colormap_2048.jpg via Blender (row 0 = South/bottom)
    col_path = ASSETS_DIR / "colormap_2048.jpg"
    im = bpy.data.images.load(str(col_path), check_existing=True)
    tw, th = im.size
    buf = np.empty(tw * th * 4, dtype=np.float32)
    im.pixels.foreach_get(buf)
    col2048 = buf.reshape(th, tw, 4)[..., :3].copy()
    bpy.data.images.remove(im)

    # Downsample colormap 2048 -> 1024 by 2x2 box average (row 0 = South)
    col1024 = col2048.reshape(1024, 2, 1024, 2, 3).mean(axis=(1, 3))

    # 1. Bicubic upsample heightmap 512 -> 1024
    print("[PREP] Upsampling heightmap 512 -> 1024 & building protection mask...")
    h1024_base = _bicubic_resize(h512, 1024)
    es = np.linspace(0.0, s, 1024, dtype=np.float32)[None, :]
    ns = np.linspace(0.0, s, 1024, dtype=np.float32)[:, None]

    # Water detection from colormap (inland lakes & rivers painted blue)
    blue_excess = col1024[..., 2] - np.maximum(col1024[..., 0], col1024[..., 1] * 0.85)
    water_mask = _smoothstep(0.08, 0.22, blue_excess)
    coast_protect = 1.0 - _smoothstep(45.0, 220.0, h1024_base)
    protect = np.maximum(coast_protect, _box_blur(water_mask, radius=4, passes=1))

    # Protect all 5 airfield footprints + Sky Temple + Great Bridge abutments
    for af in PARAMS["airfields"]:
        de = np.abs(es - af["e"])
        dn = np.abs(ns - af["n"])
        p_af = (1.0 - _smoothstep(af["width"] * 3.0, af["width"] * 3.0 + 0.9, de)) * (
            1.0 - _smoothstep(af["length"] * 0.5 + 0.4, af["length"] * 0.5 + 1.2, dn)
        )
        protect = np.maximum(protect, p_af)
    st = PARAMS["sky_temple"]
    protect = np.maximum(protect, 1.0 - _smoothstep(1.2, 2.2, np.sqrt((es - st["e"]) ** 2 + (ns - st["n"]) ** 2)))
    br = PARAMS["great_bridge"]
    protect = np.maximum(protect, 1.0 - _smoothstep(1.8, 3.0, np.sqrt((es - br["e"]) ** 2 + (ns - br["n"]) ** 2)))
    protect = np.clip(protect, 0.0, 1.0).astype(np.float32)

    # 2. Run masked hydraulic & thermal erosion + ridged alpine micro-relief
    print("[PREP] Running masked hydraulic + thermal erosion (168,000 droplets)...")
    h1024_eroded = _erode_masked(h1024_base, protect, seed=42)

    # Compute slope of eroded terrain for alpine micro-ridges
    cell_m = (s * 1000.0) / 1023.0
    gy, gx = np.gradient(h1024_eroded * v_ex, cell_m)
    slope = np.sqrt(gx * gx + gy * gy)
    ridge_detail = (_periodic_fbm(1024, 32, 4, seed=314, ridged=True) - 0.5) * 28.0
    rock_mask = _smoothstep(0.28, 0.72, slope)
    h1024_detail = h1024_eroded + ridge_detail * rock_mask * (1.0 - protect)

    # Save 512x512 eroded heightmap for chunk meshes (keeps exact outer bbox Z_min/Z_max!)
    h512_eroded = h1024_eroded.reshape(512, 2, 512, 2).mean(axis=(1, 3)).astype(np.float32)
    # Re-anchor exact global min/max so specs.json dimensions_m stay tight
    h512_eroded = np.clip(h512_eroded, float(PARAMS["heightmap_min_m"]), float(PARAMS["heightmap_max_m"]))
    h512_eroded.tofile(BAKED_DIR / "eroded_height_512.f32")

    # 3. Bake tangent-space delta erosion normal map (only high-freq delta so base normals don't double-tilt)
    print("[PREP] Baking erosion normal map & 16-ray horizon AO...")
    h_delta = h1024_detail - _box_blur(h1024_base, radius=3, passes=1)
    erosion_norm = _height_to_normal_rgba(h_delta * 0.045, strength=2.6, wrap=False)
    write_png_rgb(BAKED_DIR / "erosion_normal_1024.png", _flip_v_u8(erosion_norm))

    # 4. Bake 16-direction Horizon-Based Ambient Occlusion
    ao1024 = _compute_horizon_ao(h1024_eroded, s, v_ex)
    ao_u8 = np.clip(ao1024 * 255.0 + 0.5, 0, 255).astype(np.uint8)
    write_png_rgb(BAKED_DIR / "baked_ao_1024.png", _flip_v_u8(np.stack([ao_u8, ao_u8, ao_u8], axis=-1)))

    # 5. Biome Splat Masks (R=Rock/Cliff, G=Snow, B=Desert/Sand/Canyon, A=Salt/Alpine Barren)
    lum = col1024[..., 0] * 0.299 + col1024[..., 1] * 0.587 + col1024[..., 2] * 0.114
    sat = col1024.max(axis=-1) - col1024.min(axis=-1)
    snow_m = np.maximum(
        _smoothstep(0.72, 0.88, lum) * (1.0 - _smoothstep(0.08, 0.20, sat)),
        _smoothstep(3800.0, 5200.0, h1024_eroded) * (1.0 - _smoothstep(0.45, 0.85, slope)),
    ) * (1.0 - water_mask)
    sand_m = np.clip(_smoothstep(0.05, 0.24, col1024[..., 0] - col1024[..., 2]) * _smoothstep(0.08, 0.28, col1024[..., 0] - col1024[..., 1] * 0.65), 0.0, 1.0)
    salt_m = np.clip(_smoothstep(0.55, 0.72, lum) * _smoothstep(2400.0, 4200.0, h1024_eroded) * (1.0 - snow_m) * (1.0 - water_mask), 0.0, 1.0)
    rock_m = np.clip(np.maximum(rock_mask, _smoothstep(0.42, 0.68, slope)) * (1.0 - snow_m * 0.65), 0.0, 1.0)

    splat_rgba = np.clip(np.stack([rock_m, snow_m, sand_m, salt_m], axis=-1) * 255.0 + 0.5, 0, 255).astype(np.uint8)
    write_png_rgba(BAKED_DIR / "splat_masks_1024.png", _flip_v_u8(splat_rgba))

    # 6. Depth & Shoreline Foam Map (R=ocean depth, G=organic foam band, B=inland lakes)
    depth = np.clip(-h1024_base / 263.0, 0.0, 1.0)
    foam_noise = _periodic_fbm(1024, 24, 3, seed=505)
    shore_band = np.exp(-((np.maximum(0.0, -h1024_base)) / 24.0) ** 1.4) * (h1024_base < 10.0).astype(np.float32)
    foam = np.clip(shore_band * (0.52 + 0.68 * foam_noise) * (1.0 - _smoothstep(2.0, 10.0, h1024_base)), 0.0, 1.0)
    foam_rgba = np.clip(np.stack([depth, foam, water_mask, np.ones_like(depth)], axis=-1) * 255.0 + 0.5, 0, 255).astype(np.uint8)
    write_png_rgba(BAKED_DIR / "foam_depth_1024.png", _flip_v_u8(foam_rgba))

    # Detect alpine Salt Lake exact water altitude & bounds
    sl_mask = (es >= 44.5) & (es <= 52.5) & (ns >= 51.0) & (ns <= 59.0) & (water_mask > 0.55)
    salt_lake_alt_m = float(np.median(h1024_base[sl_mask])) if sl_mask.any() else 4343.0
    if sl_mask.any():
        sl_n = ns[:, 0][sl_mask.any(axis=1)]
        sl_e = es[0, :][sl_mask.any(axis=0)]
        salt_lake_bounds = [float(sl_e.min()), float(sl_e.max()), float(sl_n.min()), float(sl_n.max())]
    else:
        salt_lake_bounds = [45.0, 52.0, 52.0, 58.0]

    # 7. Baked 2048 Albedo (richer contrast + baked AO + rock strata darkening for GLB/Unity parity)
    print("[PREP] Baking 2048 AO-shaded albedo & roughness maps...")
    ao2048 = np.repeat(np.repeat(ao1024, 2, axis=0), 2, axis=1)
    rock2048 = np.repeat(np.repeat(rock_m, 2, axis=0), 2, axis=1)
    snow2048 = np.repeat(np.repeat(snow_m, 2, axis=0), 2, axis=1)
    # Apply subtle rich contrast curve without crushing shadows or blowing snow
    albedo = np.clip(col2048 ** 1.08, 0.0, 1.0)
    # Slightly darken steep cliff rock with cool slate tint
    cliff_col = np.array([0.19, 0.19, 0.21], dtype=np.float32)[None, None, :]
    albedo = albedo * (1.0 - rock2048[..., None] * 0.36) + cliff_col * (rock2048[..., None] * 0.36)
    # Protect crisp cool-tinted snow highlights
    snow_col = np.array([0.84, 0.87, 0.92], dtype=np.float32)[None, None, :]
    albedo = albedo * (1.0 - snow2048[..., None] * 0.35) + snow_col * (snow2048[..., None] * 0.35)
    # Multiply gentle horizon AO (keep snow bright!)
    ao_strength = 0.55 * (1.0 - snow2048 * 0.55)
    albedo *= 1.0 - (1.0 - ao2048[..., None]) * ao_strength[..., None]
    write_png_rgb(BAKED_DIR / "terrain_albedo_baked_2048.png", _flip_v_u8(np.clip(albedo * 255.0 + 0.5, 0, 255).astype(np.uint8)))

    # 8. Roughness map (snow 0.36, shoreline wet 0.30, rock 0.85, forest/sand 0.88)
    wet_m = (1.0 - _smoothstep(0.0, 35.0, np.abs(h1024_base))) * (1.0 - water_mask)
    rough = 0.86 - snow_m * 0.50 - wet_m * 0.42 + sand_m * 0.06
    rough_u8 = np.clip(rough * 255.0 + 0.5, 0, 255).astype(np.uint8)
    write_png_rgb(BAKED_DIR / "terrain_rough_1024.png", _flip_v_u8(np.stack([rough_u8, rough_u8, rough_u8], axis=-1)))

    # 9. Seamless multi-scale detail normals, water ripples, ashlar masonry, runway & soft particles
    print("[PREP] Baking seamless rock/micro/water normals, ashlar stone, runway markings & soft particles...")
    rock_h = _periodic_fbm(512, 8, 5, seed=808, ridged=True)
    strata = np.sin(np.linspace(0.0, 24.0 * math.pi, 512, dtype=np.float32)[:, None] + rock_h * 4.5) * 0.14
    write_png_rgb(BAKED_DIR / "detail_rock_normal_512.png", _height_to_normal_rgba(rock_h + strata, strength=5.5, wrap=True))

    micro_h = _periodic_fbm(512, 24, 4, seed=909, ridged=False)
    write_png_rgb(BAKED_DIR / "detail_micro_normal_512.png", _height_to_normal_rgba(micro_h, strength=4.2, wrap=True))

    # Multi-directional ocean ripple normal
    yy, xx = np.mgrid[0:512, 0:512].astype(np.float32) / 512.0 * (2.0 * math.pi)
    wave_h = (
        np.sin(xx * 3.0 + yy * 2.0) * 0.25
        + np.sin(xx * 7.0 - yy * 5.0) * 0.16
        + np.sin(-xx * 11.0 + yy * 13.0) * 0.10
        + (_periodic_fbm(512, 16, 4, seed=612) - 0.5) * 0.65
    )
    write_png_rgb(BAKED_DIR / "water_normal_512.png", _height_to_normal_rgba(wave_h, strength=2.6, wrap=True))

    _bake_ashlar_stone(BAKED_DIR / "stone_ashlar_albedo_512.png", BAKED_DIR / "stone_ashlar_normal_512.png", size=512)
    _bake_runway_texture(BAKED_DIR / "runway_markings_512x2048.png", w=512, h=2048)
    _bake_soft_particle_textures()

    meta = {
        "salt_lake_alt_m": round(salt_lake_alt_m, 2),
        "salt_lake_bounds": [round(x, 3) for x in salt_lake_bounds],
        "eroded_min_m": round(float(h512_eroded.min()), 2),
        "eroded_max_m": round(float(h512_eroded.max()), 2),
        "ao_min": round(float(ao1024.min()), 3),
        "ao_mean": round(float(ao1024.mean()), 3),
    }
    meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(f"[PREP] Done! {meta}")
    return meta


if __name__ == "__main__":
    bake_all_terrain_assets(force=True)
