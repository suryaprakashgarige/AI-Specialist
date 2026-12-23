"""
textures.py (Airbus_A320neo_v2) - Pure-stdlib PNG writer -> .tex_cache/*.png -> bpy.data.images.load() -> img.pack().
ZERO unsaved in-memory image buffer black-texture hazards in Blender 5.2+ LTS!
All NumPy masks broadcast cleanly across (h, w, 4).
Synthesizes 12 high-resolution PBR & Airbus A320neo glass-cockpit textures:
  1. Fuselage orthographic airline livery (2048x1024: pearl white #F4F6F9, navy #0E3B7C, cyan #2D8CEB, silver #9AA5B1,
     passenger window belt, L1/L2/R1/R2 doors, overwing exits, cargo doors, radome seam, panel lines)
  2. Vertical tail fin airline livery (1024x1024: swept navy/cyan/silver tail logo swoosh)
  3. Wing & Sharklet livery (1024x1024: light composite grey-white corogard spar box, inspection lines, painted Sharklets)
  4. Woven matte carbon fan blade albedo (512x512)
  5. Woven carbon normal map (512x512 Non-Color)
  6. Vulcanized aircraft tire tread normal map (512x512 Non-Color)
  7. Brushed titanium/stainless normal map (512x512 Non-Color)
  8. Charcoal cockpit fabric/suede normal map (512x512 Non-Color)
  9. Airbus EIS2 Primary Flight Display - PFD (512x512 sRGB)
 10. Airbus EIS2 Navigation Display - ND (512x512 sRGB)
 11. Airbus Engine/Warning Display - Upper ECAM (512x512 sRGB)
 12. Airbus System Display - Lower ECAM (512x512 sRGB)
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


def _build_fuselage_livery(w: int, h: int) -> np.ndarray:
    """
    2048x1024 Orthographic Side-Profile Airbus A320neo Livery:
    U = 0.0 (nose radome apex, y=+18.00) -> 1.0 (APU exhaust lip, y=-19.57)
    V = 0.0 (fuselage belly, z=-2.07)    -> 1.0 (fuselage crown, z=+2.07)
    """
    U, V = _uv_grid(w, h)
    pearl = _srgb_hex("#F4F6F9")
    navy = _srgb_hex("#0E3B7C")
    cyan = _srgb_hex("#2D8CEB")
    silver = _srgb_hex("#9AA5B1")
    belly_grey = _srgb_hex("#D9DFE6")
    seam = np.array([0.52, 0.56, 0.61], dtype=np.float32)
    dark_seal = np.array([0.08, 0.09, 0.11], dtype=np.float32)

    img = np.ones((h, w, 4), dtype=np.float32)
    img[..., :3] = pearl

    # Subtle satin light-silver lower belly fairing tone (V < 0.24)
    belly_curve = 0.22 + 0.08 * np.power(np.clip((U - 0.72) / 0.28, 0.0, 1.0), 1.4)
    img[V < belly_curve, :3] = belly_grey

    # Crisp aerospace swept airline cheatline (navy + cyan + silver) flowing below window line and swooping up into tail!
    t_aft = np.clip((U - 0.66) / 0.34, 0.0, 1.0)
    line_v = 0.435 + 0.215 * np.power(t_aft, 1.75) - 0.025 * np.exp(-((U - 0.06) / 0.07) ** 2)
    # Start airline cheatline cleanly aft of radome seam (U > 0.044) so radome stays radar-clean pearl white!
    navy_band = (np.abs(V - line_v) < (0.032 + 0.028 * t_aft)) & (U > 0.044) & (U < 0.975)
    cyan_band = (np.abs(V - (line_v + 0.038 + 0.025 * t_aft)) < (0.012 + 0.012 * t_aft)) & (U > 0.065) & (U < 0.965)
    silv_band = (np.abs(V - (line_v - 0.040 - 0.022 * t_aft)) < 0.010) & (U > 0.085) & (U < 0.955)

    img[navy_band, :3] = navy
    img[cyan_band, :3] = cyan
    img[silv_band, :3] = silver

    # Deep navy aft fuselage wrap blending seamlessly into painted vertical tail
    aft_swoop = (U > 0.76) & (V > (0.48 + 0.18 * (1.0 - np.clip((U - 0.76) / 0.24, 0.0, 1.0))))
    img[aft_swoop, :3] = navy

    # Crisp razor-thin 17 mm satin-grey radome latch seam at y = 16.72 -> U = (18.0 - 16.72) / 37.57 = 0.0341
    rad_seam = np.abs(U - 0.0341) < 0.00045
    img[rad_seam, :3] = seam * 0.85

    # Subtle radome lightning diverter strips radiating forward
    for v_div in (0.33, 0.40, 0.46):
        div_m = (U > 0.008) & (U < 0.032) & (np.abs(V - v_div) < 0.0014)
        img[div_m, :3] = silver * 0.85

    # Crisp L1/R1 (u~0.145) and L2/R2 (u~0.790) cabin entry doors + twin over-wing emergency exits (u~0.445, 0.485)
    def draw_door(u_c: float, half_u: float, v_bot: float, v_top: float, border: float = 0.0016):
        box = (np.abs(U - u_c) < half_u) & (V > v_bot) & (V < v_top)
        edge = box & (
            (np.abs(np.abs(U - u_c) - half_u) < border)
            | (np.abs(V - v_bot) < border * 2.2)
            | (np.abs(V - v_top) < border * 2.2)
        )
        img[edge, :3] = dark_seal * 0.45 + seam * 0.55
        # Small silver door window & handle recess
        win = (np.abs(U - u_c) < half_u * 0.34) & (V > (v_top - 0.115)) & (V < (v_top - 0.045))
        img[win, :3] = [0.05, 0.07, 0.10]

    draw_door(0.142, 0.013, 0.355, 0.775)   # L1 / R1 Forward entry door
    draw_door(0.785, 0.013, 0.405, 0.795)   # L2 / R2 Aft cabin door
    draw_door(0.452, 0.009, 0.440, 0.700)   # Overwing Emergency Exit 1
    draw_door(0.488, 0.009, 0.440, 0.700)   # Overwing Emergency Exit 2

    # Forward & Aft Lower Cargo Doors (starboard/port subtle outline)
    for uc_c in (0.255, 0.660):
        cbox = (np.abs(U - uc_c) < 0.022) & (V > 0.155) & (V < 0.345)
        cedge = cbox & ((np.abs(np.abs(U - uc_c) - 0.022) < 0.0013) | (np.abs(V - 0.155) < 0.003) | (np.abs(V - 0.345) < 0.003))
        img[cedge, :3] = seam * 0.78

    # Subtle pressurized fuselage frame & skin panel lines
    for su in np.linspace(0.08, 0.92, 18):
        m = (np.abs(U - su) < 0.0007) & (V > 0.12) & (V < 0.92)
        img[m, :3] = img[m, :3] * 0.92 + seam * 0.08

    # Subtle passenger window backing shadow strip (3D recessed frames & dark glass overlay this belt!)
    win_centers = list(np.linspace(0.178, 0.422, 16)) + list(np.linspace(0.518, 0.750, 15))
    for wu in win_centers:
        du = (U - wu) / 0.0046
        dv = (V - 0.592) / 0.036
        r2 = du * du + dv * dv
        img[r2 < 1.0, :3] = [0.035, 0.048, 0.072]
        img[(r2 >= 1.0) & (r2 < 1.38), :3] = silver * 0.85

    return img


def _build_tail_livery(w: int, h: int) -> np.ndarray:
    """1024x1024 Vertical Stabilizer Livery: U=0 (root) -> 1 (tip), V=0 (LE) -> 0.5 (TE)."""
    U, V = _uv_grid(w, h)
    navy = _srgb_hex("#0E3B7C")
    cyan = _srgb_hex("#2D8CEB")
    silver = _srgb_hex("#9AA5B1")
    pearl = _srgb_hex("#F4F6F9")

    img = np.ones((h, w, 4), dtype=np.float32)
    img[..., :3] = navy

    # Swept aerodynamic white + cyan + silver diagonal tail emblem swoosh
    chord_pos = np.where(V <= 0.5, V * 2.0, (1.0 - V) * 2.0)  # 0 at LE -> 1 at TE
    swoosh = chord_pos - 0.62 * U
    img[(swoosh > -0.14) & (swoosh < 0.06), :3] = cyan
    img[(swoosh >= 0.06) & (swoosh < 0.14), :3] = pearl
    img[(swoosh >= 0.14) & (swoosh < 0.20), :3] = silver
    # Clean bright white leading-edge anti-erosion accent
    img[chord_pos < 0.055, :3] = silver * 0.85 + pearl * 0.15
    return img


def _build_wing_livery(w: int, h: int) -> np.ndarray:
    """1024x1024 Wing & Sharklet Livery: U=0 (root) -> 1 (Sharklet tip), V=0..0.5 (upper), 0.5..1.0 (lower)."""
    U, V = _uv_grid(w, h)
    wing_white = _srgb_hex("#E6EBF0")
    corogard = _srgb_hex("#BFC7D0")
    navy = _srgb_hex("#0E3B7C")
    cyan = _srgb_hex("#2D8CEB")
    no_step = _srgb_hex("#C9362C")

    img = np.ones((h, w, 4), dtype=np.float32)
    img[..., :3] = wing_white

    # Realistic Airbus corogard metallic-grey center spar box on upper wing
    box = (U > 0.04) & (U < 0.82) & (V > 0.11) & (V < 0.36)
    img[box, :3] = corogard

    # Crisp red no-step warning border lines on upper flaps/aileron bay
    nostep = (U > 0.08) & (U < 0.78) & (np.abs(V - 0.365) < 0.0035)
    img[nostep, :3] = no_step

    # Painted Navy + Cyan A320neo Sharklet (U > 0.85)
    img[U > 0.86, :3] = navy
    img[(U > 0.835) & (U <= 0.86), :3] = cyan

    # Subtle rib & access panel seams
    for su in np.linspace(0.10, 0.80, 10):
        img[np.abs(U - su) < 0.0011, :3] *= 0.91
    for sv in (0.11, 0.36, 0.64, 0.89):
        img[np.abs(V - sv) < 0.0012, :3] *= 0.92
    return img


def _build_carbon_albedo(w: int, h: int) -> np.ndarray:
    x = np.arange(w, dtype=np.float32)[None, :]
    y = np.arange(h, dtype=np.float32)[:, None]
    cell = 16.0
    ix, iy = np.floor(x / cell).astype(np.int32), np.floor(y / cell).astype(np.int32)
    fx, fy = (x % cell) / cell, (y % cell) / cell
    twill = ((ix + iy) % 4) < 2
    shade = np.where(twill, 0.072 + 0.058 * (0.5 + 0.5 * np.sin(math.pi * fx)), 0.040 + 0.046 * (0.5 + 0.5 * np.sin(math.pi * fy)))
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[..., 0], rgba[..., 1], rgba[..., 2] = shade, shade * 1.03, shade * 1.08
    return rgba


def _build_carbon_normal(w: int, h: int) -> np.ndarray:
    x = np.arange(w, dtype=np.float32)[None, :]
    y = np.arange(h, dtype=np.float32)[:, None]
    cell = 16.0
    ix, iy = np.floor(x / cell).astype(np.int32), np.floor(y / cell).astype(np.int32)
    fx, fy = (x % cell) / cell, (y % cell) / cell
    twill = ((ix + iy) % 4) < 2
    height = np.where(twill, np.sin(math.pi * fx) * 0.78, np.sin(math.pi * fy) * 0.58)
    return _height_to_normal(height, strength=1.9)


def _build_tire_normal(w: int, h: int) -> np.ndarray:
    U, V = _uv_grid(w, h)
    grooves = np.zeros((h, w), dtype=np.float32)
    for gv in (0.24, 0.34, 0.44, 0.56, 0.66, 0.76):
        grooves += np.exp(-((V - gv) / 0.014) ** 2)
    sipes = 0.12 * np.sin(2.0 * math.pi * U * 48.0) * (np.abs(V - 0.5) > 0.28)
    return _height_to_normal(1.0 - np.clip(grooves, 0.0, 1.0) * 0.88 + sipes, strength=2.6)


def _build_metal_normal(w: int, h: int) -> np.ndarray:
    rng = np.random.default_rng(3201)
    streaks = np.repeat(rng.standard_normal((h, 16)).astype(np.float32), w // 16, axis=1)
    height = streaks * 0.55 + rng.standard_normal((h, w)).astype(np.float32) * 0.14
    height = (height - height.min()) / (height.max() - height.min() + 1e-8)
    return _height_to_normal(height.astype(np.float32), strength=0.85)


def _build_fabric_normal(w: int, h: int) -> np.ndarray:
    rng = np.random.default_rng(3202)
    noise = rng.standard_normal((h, w)).astype(np.float32)
    fy, fx = np.fft.fftfreq(h)[:, None], np.fft.fftfreq(w)[None, :]
    freq = np.sqrt(fx * fx + fy * fy)
    filt = np.exp(-((freq - 0.10) / 0.06) ** 2) + 0.45 * np.exp(-((freq - 0.22) / 0.08) ** 2)
    smooth = np.fft.ifft2(np.fft.fft2(noise) * filt).real
    smooth = (smooth - smooth.min()) / (smooth.max() - smooth.min() + 1e-8)
    return _height_to_normal(smooth.astype(np.float32), strength=1.35)


def _build_airbus_pfd(w: int, h: int) -> np.ndarray:
    """512x512 Airbus EIS2 Primary Flight Display (PFD): blue/brown ADI, FMA bar, speed/alt tapes, heading tape."""
    U, V = _uv_grid(w, h)
    img = np.ones((h, w, 4), dtype=np.float32)
    img[..., :3] = [0.02, 0.025, 0.035]

    # Central ADI attitude ball
    adi = (U > 0.24) & (U < 0.72) & (V > 0.25) & (V < 0.80)
    sky = adi & (V >= 0.525)
    gnd = adi & (V < 0.525)
    img[sky, :3] = [0.08, 0.44, 0.86]
    img[gnd, :3] = [0.46, 0.28, 0.10]
    img[adi & (np.abs(V - 0.525) < 0.006), :3] = [0.96, 0.98, 1.0]
    # Pitch ladder & Airbus yellow/black reference wings + green flight director cross
    for pv, hw in ((0.38, 0.07), (0.45, 0.045), (0.60, 0.045), (0.67, 0.07)):
        img[adi & (np.abs(V - pv) < 0.004) & (np.abs(U - 0.48) < hw), :3] = [0.95, 0.96, 0.98]
    img[adi & (np.abs(V - 0.525) < 0.008) & (np.abs(U - 0.48) < 0.14) & (np.abs(U - 0.48) > 0.04), :3] = [1.0, 0.86, 0.06]
    img[adi & ((np.abs(U - 0.48) < 0.006) & (np.abs(V - 0.525) < 0.13) | (np.abs(V - 0.525) < 0.005) & (np.abs(U - 0.48) < 0.13)), :3] = [0.10, 0.94, 0.24]

    # Airspeed tape (left) & Altitude tape (right) + V/S bar
    spd_t = (U > 0.04) & (U < 0.19) & (V > 0.22) & (V < 0.82)
    alt_t = (U > 0.77) & (U < 0.92) & (V > 0.22) & (V < 0.82)
    img[spd_t | alt_t, :3] = [0.12, 0.14, 0.18]
    ticks = ((spd_t & (U > 0.15)) | (alt_t & (U < 0.81))) & ((np.floor(V * 38) % 2) == 0)
    img[ticks, :3] = [0.92, 0.95, 0.98]
    img[(spd_t | alt_t) & (np.abs(V - 0.525) < 0.025), :3] = [1.0, 0.85, 0.08]
    # Magenta managed target bug
    img[(U > 0.175) & (U < 0.205) & (np.abs(V - 0.64) < 0.015), :3] = [0.95, 0.18, 0.92]

    # Top Flight Mode Annunciator (FMA) 5-column boxes (MAN FLX / SRS / RWY / A/THR)
    fma = V > 0.84
    img[fma, :3] = [0.03, 0.035, 0.045]
    img[(np.abs(V - 0.84) < 0.005) | (fma & (np.abs((U * 5.0) % 1.0) < 0.025)), :3] = [0.55, 0.60, 0.66]
    img[fma & (V > 0.90) & (V < 0.96) & (((U > 0.04) & (U < 0.16)) | ((U > 0.43) & (U < 0.57)) | ((U > 0.83) & (U < 0.96))), :3] = [0.12, 0.90, 0.30]

    # Bottom Heading Tape
    hdg = (V > 0.04) & (V < 0.17) & (U > 0.18) & (U < 0.78)
    img[hdg, :3] = [0.11, 0.13, 0.17]
    img[hdg & (V > 0.13) & ((np.floor(U * 48) % 2) == 0), :3] = [0.90, 0.93, 0.96]
    img[(np.abs(U - 0.48) < 0.007) & (V > 0.14) & (V < 0.21), :3] = [1.0, 0.86, 0.06]
    return img


def _build_airbus_nd(w: int, h: int) -> np.ndarray:
    """512x512 Airbus EIS2 Navigation Display (ND): compass arc, green active flight plan, range rings, weather radar."""
    U, V = _uv_grid(w, h)
    img = np.ones((h, w, 4), dtype=np.float32)
    img[..., :3] = [0.015, 0.020, 0.028]

    cx, cy = 0.50, 0.18
    dx, dy = U - cx, V - cy
    r = np.sqrt(dx * dx + dy * dy)
    ang = np.arctan2(dy, dx)

    # Dashed cyan/white range rings & outer compass rose arc
    for rr in (0.24, 0.44, 0.64):
        ring = (np.abs(r - rr) < 0.005) & (V > 0.16)
        img[ring, :3] = [0.78, 0.84, 0.90]
    ticks = (r > 0.64) & (r < 0.68) & (V > 0.16) & (np.abs(np.sin(ang * 24.0)) < 0.14)
    img[ticks, :3] = [0.90, 0.94, 0.98]

    # Subtle green/amber weather radar return cell on right quadrant
    wx = np.exp(-(((U - 0.72) / 0.10) ** 2 + ((V - 0.56) / 0.08) ** 2))
    img[(wx > 0.35) & (r < 0.62), :3] = [0.06, 0.42, 0.12]
    img[(wx > 0.72) & (r < 0.62), :3] = [0.75, 0.58, 0.06]

    # Active green Airbus flight plan route + magenta waypoint diamonds
    route = (V > 0.18) & (V < 0.80) & (np.abs((U - 0.50) - 0.22 * (V - 0.18)) < 0.008)
    img[route, :3] = [0.10, 0.94, 0.30]
    for wu, wv in ((0.57, 0.50), (0.63, 0.76)):
        img[(np.abs(U - wu) + np.abs(V - wv)) < 0.024, :3] = [0.96, 0.22, 0.94]

    # Yellow Airbus aircraft symbol at bottom center
    ac = ((np.abs(U - 0.50) < 0.008) & (np.abs(V - 0.18) < 0.045)) | ((np.abs(V - 0.18) < 0.008) & (np.abs(U - 0.50) < 0.050))
    img[ac, :3] = [1.0, 0.86, 0.06]

    # Corner GS/TAS & Waypoint readouts
    img[(V > 0.88) & (V < 0.95) & (((U > 0.04) & (U < 0.26)) | ((U > 0.74) & (U < 0.96))), :3] = [0.12, 0.88, 0.36]
    return img


def _build_airbus_ecam(w: int, h: int, upper: bool = True) -> np.ndarray:
    """512x512 Airbus Upper E/WD (N1, EGT, N2, FF gauges + checklist) or Lower SD (Hyd/Elec/Bleed synoptic)."""
    U, V = _uv_grid(w, h)
    img = np.ones((h, w, 4), dtype=np.float32)
    img[..., :3] = [0.015, 0.020, 0.026]

    if upper:
        # Twin Engine 1 & Engine 2 N1 and EGT circular arcs
        for cx in (0.28, 0.62):
            for cy, rad, col in ((0.80, 0.11, [0.12, 0.94, 0.34]), (0.56, 0.095, [0.12, 0.94, 0.34])):
                r = np.sqrt((U - cx) ** 2 + (V - cy) ** 2)
                ang = np.arctan2(V - cy, U - cx)
                arc = (r > rad - 0.014) & (r < rad) & (ang > -0.6)
                img[arc, :3] = [0.85, 0.88, 0.92]
                needle = (r < rad) & (np.abs((U - cx) * math.sin(0.9) - (V - cy) * math.cos(0.9)) < 0.008) & (((U - cx) * math.cos(0.9) + (V - cy) * math.sin(0.9)) > 0)
                img[needle, :3] = col
        # Divider line & green T.O. Memo checklist lines in lower third
        img[np.abs(V - 0.34) < 0.005, :3] = [0.55, 0.60, 0.68]
        for lv in (0.26, 0.20, 0.14, 0.08):
            img[(U > 0.06) & (U < 0.44) & (np.abs(V - lv) < 0.012), :3] = [0.12, 0.88, 0.34]
        img[(U > 0.78) & (U < 0.94) & (V > 0.46) & (V < 0.86), :3] = [0.08, 0.14, 0.18]
        img[(U > 0.80) & (U < 0.92) & (np.abs(V - 0.72) < 0.018), :3] = [0.12, 0.90, 0.34]
    else:
        # Lower ECAM System Display (F/CTL & Hydraulic synoptic diagram)
        img[(np.abs(U - 0.50) < 0.008) & (V > 0.22) & (V < 0.86), :3] = [0.75, 0.80, 0.86]
        img[(np.abs(V - 0.56) < 0.008) & (U > 0.14) & (U < 0.86), :3] = [0.75, 0.80, 0.86]
        for bx in (0.22, 0.50, 0.78):
            box = (np.abs(U - bx) < 0.08) & (np.abs(V - 0.74) < 0.055)
            img[box, :3] = [0.06, 0.22, 0.14]
            img[box & (np.abs(V - 0.74) < 0.014), :3] = [0.12, 0.92, 0.36]
        img[np.abs(V - 0.18) < 0.005, :3] = [0.55, 0.60, 0.68]
        img[(V > 0.06) & (V < 0.13) & (((U > 0.08) & (U < 0.32)) | ((U > 0.62) & (U < 0.90))), :3] = [0.12, 0.88, 0.34]
    return img


def _load_or_build_blender(name: str, width: int, height: int, colorspace: str, builder_fn):
    import bpy

    if name in bpy.data.images:
        return bpy.data.images[name]
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    key = hashlib.md5(f"{name}_{width}x{height}_a320neo_v2".encode()).hexdigest()[:10]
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
        "fuselage_livery": _load_or_build_blender("Tex_A320_Fuselage_Albedo", 2048, 1024, "sRGB", _build_fuselage_livery),
        "tail_livery": _load_or_build_blender("Tex_A320_Tail_Albedo", 1024, 1024, "sRGB", _build_tail_livery),
        "wing_livery": _load_or_build_blender("Tex_A320_Wing_Albedo", 1024, 1024, "sRGB", _build_wing_livery),
        "carbon_albedo": _load_or_build_blender("Tex_A320_Carbon_Albedo", 512, 512, "sRGB", _build_carbon_albedo),
        "carbon_normal": _load_or_build_blender("Tex_A320_Carbon_Normal", 512, 512, "Non-Color", _build_carbon_normal),
        "tire_normal": _load_or_build_blender("Tex_A320_Tire_Normal", 512, 512, "Non-Color", _build_tire_normal),
        "metal_normal": _load_or_build_blender("Tex_A320_Metal_Normal", 512, 512, "Non-Color", _build_metal_normal),
        "fabric_normal": _load_or_build_blender("Tex_A320_Fabric_Normal", 512, 512, "Non-Color", _build_fabric_normal),
        "screen_pfd": _load_or_build_blender("Tex_A320_PFD", 512, 512, "sRGB", _build_airbus_pfd),
        "screen_nd": _load_or_build_blender("Tex_A320_ND", 512, 512, "sRGB", _build_airbus_nd),
        "screen_ecam_upper": _load_or_build_blender("Tex_A320_ECAM_Upper", 512, 512, "sRGB", lambda w, h: _build_airbus_ecam(w, h, True)),
        "screen_ecam_lower": _load_or_build_blender("Tex_A320_ECAM_Lower", 512, 512, "sRGB", lambda w, h: _build_airbus_ecam(w, h, False)),
    }


def self_test_textures_offline() -> bool:
    tests = [
        ("fuselage_livery", 2048, 1024, _build_fuselage_livery),
        ("tail_livery", 1024, 1024, _build_tail_livery),
        ("wing_livery", 1024, 1024, _build_wing_livery),
        ("carbon_albedo", 512, 512, _build_carbon_albedo),
        ("carbon_normal", 512, 512, _build_carbon_normal),
        ("tire_normal", 512, 512, _build_tire_normal),
        ("metal_normal", 512, 512, _build_metal_normal),
        ("fabric_normal", 512, 512, _build_fabric_normal),
        ("screen_pfd", 512, 512, _build_airbus_pfd),
        ("screen_nd", 512, 512, _build_airbus_nd),
        ("screen_ecam_upper", 512, 512, lambda w, h: _build_airbus_ecam(w, h, True)),
        ("screen_ecam_lower", 512, 512, lambda w, h: _build_airbus_ecam(w, h, False)),
    ]
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    for name, w, h, fn in tests:
        arr = fn(w, h)
        assert arr.shape == (h, w, 4), f"{name}: bad shape {arr.shape}"
        assert float(arr[..., :3].mean()) > 0.025, f"{name}: dark mean"
        tmp = CACHE_DIR / f"_selftest_{name}.png"
        _write_png_rgba(tmp, arr)
        assert tmp.stat().st_size > 400
        tmp.unlink()
    return True


if __name__ == "__main__":
    assert self_test_textures_offline()
    print("[TEXTURES SELF-TEST A320neo v2] All 12 procedural PNG builders passed.")
