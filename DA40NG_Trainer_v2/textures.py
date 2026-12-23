"""
textures.py - Blender 5.2+ rock-solid procedural PBR & G1000 texture synthesizer.
FIXES v1 BUGS:
1. Uses full 2D np.meshgrid(u, v) so zero NumPy boolean-mask broadcasting errors can occur.
2. Encodes valid 8-bit RGBA PNG files via pure stdlib (zlib + struct) to .tex_cache/*.png,
   then loads via bpy.data.images.load() and packs via img.pack() — completely eliminating
   Blender 5.2's black-pixel bug on unsaved in-memory Blender image buffers!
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
    """Write an (H, W, 4) float32 [0,1] image (OpenGL bottom-up UV origin) to a standard top-down PNG."""
    h, w, c = rgba_float.shape
    assert c == 4
    # Flip vertically because Blender image pixels are bottom-to-top while PNG scanlines are top-to-bottom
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
    nx = -dx
    ny = -dy
    nz = np.ones_like(height)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-12)
    rgb = np.stack([nx * inv_len * 0.5 + 0.5, ny * inv_len * 0.5 + 0.5, nz * inv_len * 0.5 + 0.5], axis=-1)
    rgba = np.ones((*height.shape, 4), dtype=np.float32)
    rgba[..., :3] = np.clip(rgb, 0.0, 1.0)
    return rgba


def _uv_grid(w: int, h: int) -> tuple[np.ndarray, np.ndarray]:
    """Return full (h, w) U and V coordinate arrays so all boolean masks match img shape exactly."""
    u1 = np.linspace(0.0, 1.0, w, dtype=np.float32)
    v1 = np.linspace(0.0, 1.0, h, dtype=np.float32)
    return np.meshgrid(u1, v1)


def _build_livery_albedo(w: int, h: int) -> np.ndarray:
    """
    1024x1024 DA40 NG pearl white composite livery (#F2F4F7) with crisp aerospace cobalt blue (#124E96)
    and slate silver (#8C98A4) swooping cheatlines, subtle composite cowl/boom panel seams,
    inspection access doors, and subtle dark canopy sill frit border.
    u: 0=nose -> 1=tail; v: 0=starboard side, 0.25=top crown, 0.5=port side, 0.75=belly.
    """
    U, V = _uv_grid(w, h)
    pearl = _srgb_hex("#F2F4F7")
    cobalt = _srgb_hex("#124E96")
    silver = _srgb_hex("#8C98A4")
    seam = np.array([0.62, 0.65, 0.69], dtype=np.float32)
    dark_trim = np.array([0.08, 0.09, 0.11], dtype=np.float32)

    img = np.ones((h, w, 4), dtype=np.float32)
    img[..., :3] = pearl

    # Distance from left/right fuselage waterline (v=0.0, 0.5, 1.0)
    side_dist = np.minimum(np.minimum(V, np.abs(V - 0.5)), 1.0 - V)
    # Upper vs lower half indicator (upper: v in [0, 0.5], lower: v in [0.5, 1.0])
    is_lower = V > 0.50

    # Dynamic DA40 NG sweeping side accent ribbon rising gracefully along tail boom
    t_u = np.clip((U - 0.06) / 0.88, 0.0, 1.0)
    stripe_center = 0.025 + 0.058 * np.power(t_u, 1.30)
    cobalt_w = 0.024 - 0.011 * t_u
    cobalt_mask = (~is_lower) & (np.abs(side_dist - stripe_center) < cobalt_w) & (U > 0.06) & (U < 0.95)
    silver_mask = (~is_lower) & (np.abs(side_dist - (stripe_center - cobalt_w - 0.009)) < 0.0085) & (U > 0.08) & (U < 0.93)
    lower_accent = is_lower & (side_dist < 0.028 * (1.0 - 0.5 * t_u)) & (U > 0.12) & (U < 0.88)

    img[cobalt_mask, :3] = cobalt
    img[silver_mask, :3] = silver
    img[lower_accent, :3] = silver * 0.88 + pearl * 0.12

    # Crisp cowling split seam & aft tail-boom inspection panel lines
    for su in (0.045, 0.155, 0.48, 0.66, 0.82, 0.92):
        m = np.abs(U - su) < 0.0013
        img[m, :3] = img[m, :3] * 0.72 + seam * 0.28

    # Horizontal cowling split line (upper/lower cowl latch seam)
    cowl_split = (U < 0.155) & (side_dist < 0.003)
    img[cowl_split, :3] = seam * 0.68

    # Oil inspection door on upper cowl + avionics access hatch on tail boom
    hatch1 = (U > 0.075) & (U < 0.125) & (np.abs(V - 0.18) < 0.032)
    h1_edge = hatch1 & ((np.abs(U - 0.075) < 0.0022) | (np.abs(U - 0.125) < 0.0022) | (np.abs(V - 0.148) < 0.0022) | (np.abs(V - 0.212) < 0.0022))
    img[h1_edge, :3] = seam * 0.62

    hatch2 = (U > 0.68) & (U < 0.74) & (np.abs(side_dist - 0.04) < 0.022)
    h2_edge = hatch2 & ((np.abs(U - 0.68) < 0.0020) | (np.abs(U - 0.74) < 0.0020) | (np.abs(side_dist - 0.018) < 0.0020) | (np.abs(side_dist - 0.062) < 0.0020))
    img[h2_edge, :3] = seam * 0.65

    # Subtle dark anti-glare / canopy coaming accent right in front of windshield
    anti_glare = (U > 0.145) & (U < 0.185) & (np.abs(V - 0.25) < 0.075)
    img[anti_glare, :3] = dark_trim

    return img


def _build_wing_albedo(w: int, h: int) -> np.ndarray:
    """1024x1024 wing livery: pearl white composite + cobalt/silver wingtip stripes + non-slip boarding walk + panel seams."""
    U, V = _uv_grid(w, h)
    pearl = _srgb_hex("#F2F4F7")
    cobalt = _srgb_hex("#124E96")
    silver = _srgb_hex("#8C98A4")
    grip = np.array([0.10, 0.11, 0.13], dtype=np.float32)

    img = np.ones((h, w, 4), dtype=np.float32)
    img[..., :3] = pearl

    # Non-slip black boarding wing-walk mat near inboard upper wing skin (v in [0, 0.5] is upper skin)
    walk_mask = (U > 0.04) & (U < 0.135) & (V > 0.14) & (V < 0.44)
    walk_border = (U > 0.036) & (U < 0.139) & (V > 0.136) & (V < 0.444) & (~walk_mask)
    img[walk_mask, :3] = grip
    img[walk_border, :3] = silver

    # Swept aerospace cobalt + silver wingtip speed chevron
    tip_cobalt = (U > 0.855) & (U < 0.945)
    tip_silver = (U > 0.820) & (U <= 0.850)
    img[tip_cobalt, :3] = cobalt
    img[tip_silver, :3] = silver

    # Subtle composite spar & inspection bay lines
    for su in (0.18, 0.36, 0.56, 0.78):
        m = np.abs(U - su) < 0.0012
        img[m, :3] *= 0.88
    for sv in (0.16, 0.36, 0.64, 0.84):
        m = np.abs(V - sv) < 0.0012
        img[m, :3] *= 0.90
    return img


def _build_carbon_albedo(w: int, h: int) -> np.ndarray:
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
    shade = np.where(twill, 0.075 + 0.065 * fiber_x, 0.040 + 0.050 * fiber_y)
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[..., 0] = shade
    rgba[..., 1] = shade * 1.03
    rgba[..., 2] = shade * 1.07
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
    U, V = _uv_grid(w, h)
    grooves = np.zeros((h, w), dtype=np.float32)
    for gv in (0.28, 0.39, 0.50, 0.61, 0.72):
        grooves += np.exp(-((V - gv) / 0.016) ** 2)
    sipes = 0.14 * np.sin(2.0 * math.pi * U * 40.0) * (np.abs(V - 0.5) > 0.25)
    height = 1.0 - np.clip(grooves, 0.0, 1.0) * 0.85 + sipes
    return _height_to_normal(height, strength=2.6)


def _build_leather_normal(w: int, h: int) -> np.ndarray:
    rng = np.random.default_rng(4040)
    noise = rng.standard_normal((h, w)).astype(np.float32)
    fy = np.fft.fftfreq(h)[:, None]
    fx = np.fft.fftfreq(w)[None, :]
    freq = np.sqrt(fx * fx + fy * fy)
    filt = np.exp(-((freq - 0.09) / 0.06) ** 2) + 0.45 * np.exp(-((freq - 0.20) / 0.08) ** 2)
    smooth = np.fft.ifft2(np.fft.fft2(noise) * filt).real
    smooth = (smooth - smooth.min()) / (smooth.max() - smooth.min() + 1e-8)
    return _height_to_normal(smooth.astype(np.float32), strength=1.35)


def _build_metal_normal(w: int, h: int) -> np.ndarray:
    rng = np.random.default_rng(7070)
    streaks = rng.standard_normal((h, 16)).astype(np.float32)
    streaks_full = np.repeat(streaks, w // 16, axis=1)
    fine = rng.standard_normal((h, w)).astype(np.float32) * 0.15
    height = streaks_full * 0.5 + fine
    height = (height - height.min()) / (height.max() - height.min() + 1e-8)
    return _height_to_normal(height.astype(np.float32), strength=0.80)


def _build_g1000_screen(w: int, h: int, is_pfd: bool = True) -> np.ndarray:
    """Crisp 1024x512 G1000 NXi starter avionics display (PFD synthetic vision or MFD EIS + moving map)."""
    U, V = _uv_grid(w, h)
    img = np.ones((h, w, 4), dtype=np.float32)

    if is_pfd:
        sky = V >= 0.52
        sky_col = np.array([0.08, 0.34, 0.72], dtype=np.float32)
        gnd_col = np.array([0.36, 0.24, 0.12], dtype=np.float32)
        for ch in range(3):
            img[..., ch] = np.where(sky, sky_col[ch] * (0.72 + 0.35 * (1.0 - V)), gnd_col[ch] * (0.68 + 0.48 * V))
        # Horizon line & bank arc
        img[np.abs(V - 0.52) < 0.005, :3] = [0.96, 0.98, 1.0]
        r_arc = np.sqrt(((U - 0.5) * 1.8) ** 2 + (V - 0.52) ** 2)
        bank_arc = (V > 0.58) & (np.abs(r_arc - 0.30) < 0.005) & (np.abs(U - 0.5) < 0.16)
        img[bank_arc, :3] = [0.95, 0.96, 0.98]
        # Pitch ladder
        for pv, hw in ((0.38, 0.075), (0.45, 0.045), (0.59, 0.045), (0.66, 0.075)):
            m = (np.abs(V - pv) < 0.004) & (np.abs(U - 0.5) < hw)
            img[m, :3] = [0.95, 0.95, 0.96]
        # Yellow flight director chevron
        chev = (np.abs((V - 0.52) + 0.35 * np.abs(U - 0.5)) < 0.009) & (np.abs(U - 0.5) < 0.078)
        img[chev, :3] = [1.0, 0.86, 0.06]
        # Airspeed & Altitude tapes
        tape_l = (U > 0.11) & (U < 0.23) & (V > 0.20) & (V < 0.85)
        tape_r = (U > 0.77) & (U < 0.89) & (V > 0.20) & (V < 0.85)
        img[tape_l | tape_r, :3] = [0.04, 0.05, 0.07]
        # Green/Yellow airspeed arc
        spd_green = (U > 0.218) & (U < 0.230) & (V > 0.30) & (V < 0.72)
        spd_yellow = (U > 0.218) & (U < 0.230) & (V >= 0.72) & (V < 0.81)
        img[spd_green, :3] = [0.10, 0.88, 0.30]
        img[spd_yellow, :3] = [0.96, 0.84, 0.08]
        ticks = ((tape_l & (U > 0.195) & (U < 0.215)) | (tape_r & (U > 0.775) & (U < 0.798))) & ((np.floor(V * 46) % 2) == 0)
        img[ticks, :3] = [0.88, 0.92, 0.96]
        # Digital readout boxes on tapes
        read_box = ((U > 0.12) & (U < 0.22) | (U > 0.78) & (U < 0.88)) & (np.abs(V - 0.52) < 0.042)
        img[read_box, :3] = [0.01, 0.015, 0.02]
        # HSI compass rose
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
        route = map_area & (np.abs((V - 0.18) - 0.85 * (U - 0.42)) < 0.007)
        img[route, :3] = [0.96, 0.22, 0.94]
        rmap = np.sqrt(((U - 0.62) * 1.7) ** 2 + (V - 0.48) ** 2)
        img[map_area & (np.abs(rmap - 0.26) < 0.005), :3] = [0.35, 0.82, 0.94]
        # Left Engine EIS strip
        eis = (U <= 0.235) & (V > 0.08) & (V < 0.90)
        img[eis, :3] = [0.025, 0.032, 0.042]
        for bv, fill in ((0.78, 0.185), (0.65, 0.190), (0.52, 0.155), (0.39, 0.165), (0.26, 0.170), (0.15, 0.150)):
            img[(U > 0.035) & (U < 0.205) & (np.abs(V - bv) < 0.020), :3] = [0.14, 0.16, 0.18]
            img[(U > 0.035) & (U < fill) & (np.abs(V - bv) < 0.013), :3] = [0.12, 0.90, 0.34]

    # Top NAV/COM bar & bottom softkey bar
    top_bar = V >= 0.90
    bot_bar = V <= 0.085
    img[top_bar | bot_bar, :3] = [0.02, 0.025, 0.035]
    # Active COM/NAV green frequency highlights in top bar
    freq_hi = top_bar & (((U > 0.05) & (U < 0.18)) | ((U > 0.82) & (U < 0.95))) & (V > 0.925) & (V < 0.975)
    img[freq_hi, :3] = [0.12, 0.85, 0.36]
    # Softkey vertical dividers
    sk_div = bot_bar & (((U * 12.0) % 1.0) < 0.05)
    img[sk_div, :3] = [0.42, 0.48, 0.55]
    return img


def _load_or_build_blender(name: str, width: int, height: int, colorspace: str, builder_fn):
    import bpy

    if name in bpy.data.images:
        return bpy.data.images[name]

    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    key = hashlib.md5(f"{name}_{width}x{height}_v2_png".encode()).hexdigest()[:10]
    png_path = CACHE_DIR / f"{name}_{key}.png"

    if not png_path.exists():
        rgba = builder_fn(width, height).astype(np.float32)
        _write_png_rgba(png_path, rgba)

    img = bpy.data.images.load(str(png_path), check_existing=True)
    img.name = name
    img.colorspace_settings.name = colorspace
    img.pack()
    return img


def generate_all_textures() -> dict:
    """Generate PNGs on disk, load into Blender 5.2+, set colorspace, and pack cleanly."""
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
    }


def self_test_textures_offline() -> bool:
    """Offline pre-flight smoke test (no bpy required): runs every texture builder & validates PNG output + non-black pixels."""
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
    ]
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    for name, w, h, fn in tests:
        arr = fn(w, h)
        assert arr.shape == (h, w, 4), f"{name}: bad shape {arr.shape}"
        assert float(arr[..., :3].mean()) > 0.03, f"{name}: suspiciously dark mean={arr[..., :3].mean()}"
        tmp = CACHE_DIR / f"_selftest_{name}.png"
        _write_png_rgba(tmp, arr)
        assert tmp.stat().st_size > 500, f"{name}: empty PNG"
        tmp.unlink()
    return True


if __name__ == "__main__":
    assert self_test_textures_offline()
    print("[TEXTURES SELF-TEST] All 9 procedural PBR/G1000 PNG builders passed with 0 broadcasting errors.")
