"""
textures.py — High-resolution (2048x2048) procedural PBR liveries, panel-line
roughness/normal maps, USAF Block 50 ("WW" Wild Weasel) tactical stencils,
clear dichroic holographic HUD symbology RGBA, and crisp MFD + amber DED atlases.
All maps are cached as PNGs under .tex_cache/ and packed into Blender 5.2+ for
100% Cycles + glTF 2.0 / GLB parity.
"""
from __future__ import annotations

from pathlib import Path
import numpy as np
import bpy

from blender_core import heightfield_to_normal_rgba, pack_numpy_image

CACHE_DIR = Path(__file__).resolve().parent / ".tex_cache"

# Minimal 5x7 crisp bitmap font for authentic USAF stencils & amber DED telemetry
_FONT_5X7: dict[str, list[str]] = {
    "W": ["10001", "10001", "10001", "10101", "10101", "11011", "10001"],
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    "U": ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "C": ["01111", "10000", "10000", "10000", "10000", "10000", "01111"],
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    "I": ["11111", "00100", "00100", "00100", "00100", "00100", "11111"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "V": ["10001", "10001", "10001", "10001", "10001", "01010", "00100"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "P": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "M": ["10001", "11011", "10101", "10001", "10001", "10001", "10001"],
    "0": ["01110", "10001", "10011", "10101", "11001", "10001", "01110"],
    "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
    "2": ["01110", "10001", "00001", "00110", "01000", "10000", "11111"],
    "3": ["11110", "00001", "00001", "01110", "00001", "00001", "11110"],
    "4": ["00010", "00110", "01010", "10010", "11111", "00010", "00010"],
    "5": ["11111", "10000", "11110", "00001", "00001", "10001", "01110"],
    "6": ["01110", "10000", "11110", "10001", "10001", "10001", "01110"],
    "8": ["01110", "10001", "10001", "01110", "10001", "10001", "01110"],
    "9": ["01110", "10001", "10001", "01111", "00001", "00001", "01110"],
    "-": ["00000", "00000", "00000", "11111", "00000", "00000", "00000"],
    ":": ["00000", "00100", "00100", "00000", "00100", "00100", "00000"],
    ".": ["00000", "00000", "00000", "00000", "00000", "01100", "01100"],
    " ": ["00000"] * 7,
}


def _draw_text(
    img: np.ndarray,
    text: str,
    x0: int,
    y0: int,
    scale: int,
    color: tuple[float, float, float],
    alpha_val: float | None = None,
) -> None:
    """Stamp crisp bitmap text into an RGBA image (y0 = bottom of text in Blender UV coords)."""
    h, w, _ = img.shape
    cx = x0
    for ch in text.upper():
        glyph = _FONT_5X7.get(ch, _FONT_5X7[" "])
        for r_idx, row in enumerate(glyph):
            # Flip vertically so text reads right-side up in Blender bottom-left UV origin
            ry = y0 + (6 - r_idx) * scale
            for c_idx, bit in enumerate(row):
                if bit == "1":
                    rx = cx + c_idx * scale
                    y_s, y_e = max(0, ry), min(h, ry + scale)
                    x_s, x_e = max(0, rx), min(w, rx + scale)
                    if y_e > y_s and x_e > x_s:
                        img[y_s:y_e, x_s:x_e, :3] = color
                        if alpha_val is not None:
                            img[y_s:y_e, x_s:x_e, 3] = alpha_val
        cx += 6 * scale


def _draw_usaf_star_bar(img: np.ndarray, cx: int, cy: int, radius: int, color: tuple[float, float, float]) -> None:
    """Stamp a crisp low-vis USAF Star-and-Bar national insignia at (cx, cy)."""
    h, w, _ = img.shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    dx = xx - cx
    dy = yy - cy
    rr = np.sqrt(dx * dx + dy * dy)

    # Outer ring
    ring = (rr <= radius * 1.05) & (rr >= radius * 0.84)
    img[ring, :3] = color

    # Side bars (left & right of circle)
    bar_x = (np.abs(dx) >= radius * 0.92) & (np.abs(dx) <= radius * 2.15)
    bar_outer = bar_x & (np.abs(dy) <= radius * 0.34)
    bar_inner = bar_x & (np.abs(dy) <= radius * 0.14)
    img[bar_outer, :3] = color
    # Slight tonal inset inside horizontal bar
    img[bar_inner, :3] = np.array(color) * 1.45

    # 5-pointed star inside circle
    ang = np.arctan2(dy, dx) - 0.5 * np.pi
    star_r = radius * (0.44 + 0.38 * np.cos(5.0 * ang) ** 2)
    # Approximate crisp star mask
    sector = ((ang + np.pi) % (2.0 * np.pi / 5.0)) - (np.pi / 5.0)
    r_edge = radius * 0.32 / np.maximum(np.cos(sector * 2.1), 0.25)
    star_mask = rr <= np.minimum(r_edge, radius * 0.80)
    img[star_mask, :3] = color


def _build_airframe_top_maps(
    variant: str = "USAF_BLOCK50",
    size: int = 2048,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Generate synchronized 2048x2048 planar top-view PBR maps:
      - Albedo (2-tone USAF Compass Ghost / Gunship Grey camo, per-panel tonal
        modulation, airflow oil streaks, Vulcan gun soot, UARRSI chevrons, wing
        walkway borders, and low-vis USAF Star-and-Bar insignia).
      - Roughness (0.34-0.68 satin lacquer with matte panel grime & oil streaks).
      - Tangent-space Normal (crisp skin panel lines, access hatches, flush rivets).
    UV convention: U = (Y + 7.515) / 15.030 (0=tail, 1=nose), V = (X + 4.725) / 9.450 (0=port, 1=stbd).
    """
    rng = np.random.default_rng(1604)
    u = np.linspace(0.0, 1.0, size, endpoint=False, dtype=np.float32)
    v = np.linspace(0.0, 1.0, size, endpoint=False, dtype=np.float32)
    uu, vv = np.meshgrid(u, v)  # shape (size, size): axis0 = V (X), axis1 = U (Y)

    # Palette selection (calibrated for Blender 5.2+ AgX medium-high contrast)
    v_up = variant.upper()
    if v_up == "HAVE_GLASS_V":
        c_dark = np.array([0.056, 0.060, 0.066], dtype=np.float32)
        c_mid = np.array([0.082, 0.088, 0.096], dtype=np.float32)
        c_mark = np.array([0.030, 0.032, 0.036], dtype=np.float32)
    elif v_up == "AGGRESSOR":
        c_dark = np.array([0.065, 0.115, 0.175], dtype=np.float32)
        c_mid = np.array([0.215, 0.238, 0.265], dtype=np.float32)
        c_mark = np.array([0.025, 0.032, 0.042], dtype=np.float32)
    else:  # USAF_BLOCK50 authentic 2-tone FS 36118 Gunship Grey + FS 36270 Neutral Grey
        c_dark = np.array([0.095, 0.106, 0.120], dtype=np.float32)   # FS 36118 upper dorsal/wing
        c_mid = np.array([0.178, 0.192, 0.208], dtype=np.float32)    # FS 36270 forebody/flanks
        c_mark = np.array([0.048, 0.054, 0.062], dtype=np.float32)   # Low-vis dark stencil grey

    # 1. Authentic F-16C Two-Tone Camouflage Mask (softly feathered spray edge)
    # Dark FS 36118 covers dorsal spine, upper wings, upper stabilators, and aft turtledeck;
    # Lighter FS 36270 wraps around the forebody LERX sides & nose shoulder.
    dist_cl = np.abs(vv - 0.5)  # 0 at centerline, 0.5 at wingtip
    camo_wave = 0.025 * np.sin(uu * 18.0) + 0.015 * np.cos(vv * 24.0)
    # Darker across upper fuselage back of cockpit (U < 0.72) and across wings (|X| > 1.25 -> dist_cl > 0.13)
    in_dark_spine = (uu < 0.74 + camo_wave) & (dist_cl < 0.095 + 0.015 * np.sin(uu * 14.0))
    in_dark_wing = (uu < 0.58 - 0.55 * np.maximum(dist_cl - 0.12, 0.0) + camo_wave) & (dist_cl > 0.125)
    in_dark_tail = (uu < 0.19 + camo_wave)
    mask_raw = (in_dark_spine | in_dark_wing | in_dark_tail).astype(np.float32)
    # Softly feather spray demarcation (8-pixel smooth pass)
    for _ in range(6):
        mask_raw = 0.25 * (
            np.roll(mask_raw, 2, 0) + np.roll(mask_raw, -2, 0) + np.roll(mask_raw, 2, 1) + np.roll(mask_raw, -2, 1)
        )

    albedo = np.zeros((size, size, 4), dtype=np.float32)
    albedo[..., 3] = 1.0
    for c in range(3):
        albedo[..., c] = c_mid[c] * (1.0 - mask_raw) + c_dark[c] * mask_raw

    # 2. Per-Panel Tonal Modulation & Crisp Aircraft Panel-Seam / Rivet Heightfield
    h_field = np.zeros((size, size), dtype=np.float32)
    rough = np.full((size, size), 0.44, dtype=np.float32)

    # Irregular real-world aerospace skin panel grid (longitudinal frames + spanwise ribs)
    u_lines = [int(size * p) for p in np.linspace(0.06, 0.92, 24)]
    v_lines = [int(size * p) for p in np.linspace(0.04, 0.96, 20)]

    # Shift each individual panel's albedo slightly (+/- 6%) and roughness (+/- 0.07)
    for i in range(len(v_lines) - 1):
        for j in range(len(u_lines) - 1):
            tone_shift = float(rng.uniform(-0.055, 0.055))
            r_shift = float(rng.uniform(-0.065, 0.075))
            vs, ve = v_lines[i], v_lines[i + 1]
            us, ue = u_lines[j], u_lines[j + 1]
            albedo[vs:ve, us:ue, :3] *= (1.0 + tone_shift)
            rough[vs:ve, us:ue] += r_shift

    # Subtle airflow weathering & grime streaks trailing aft (-U direction)
    streak_seed = rng.normal(0.0, 1.0, size=(size, 64)).astype(np.float32)
    streak_map = np.repeat(streak_seed, size // 64, axis=1)
    # Blur heavily along U (airflow axis) and lightly across V
    for _ in range(5):
        streak_map = 0.4 * streak_map + 0.3 * np.roll(streak_map, 8, 1) + 0.3 * np.roll(streak_map, -8, 1)
    streak_dark = np.clip(streak_map * 0.06, -0.04, 0.06)
    albedo[..., :3] *= (1.0 - streak_dark[..., None])
    rough += streak_dark * 1.4

    # Engraved panel seam lines + subtle dark grime wash inside seams + flush rivets
    for ul in u_lines:
        h_field[:, ul : ul + 2] -= 0.42
        albedo[:, max(0, ul - 1) : min(size, ul + 3), :3] *= 0.78
        rough[:, max(0, ul - 1) : min(size, ul + 3)] += 0.14
        # Rivet dots adjacent to panel line
        for rv in range(8, size - 8, 12):
            h_field[rv : rv + 2, max(0, ul - 5) : max(0, ul - 3)] -= 0.18
            h_field[rv : rv + 2, min(size - 2, ul + 4) : min(size, ul + 6)] -= 0.18
    for vl in v_lines:
        h_field[vl : vl + 2, :] -= 0.38
        albedo[max(0, vl - 1) : min(size, vl + 3), :, :3] *= 0.80
        rough[max(0, vl - 1) : min(size, vl + 3), :] += 0.12
        for ru in range(8, size - 8, 12):
            h_field[max(0, vl - 5) : max(0, vl - 3), ru : ru + 2] -= 0.18
            h_field[min(size - 2, vl + 4) : min(size, vl + 6), ru : ru + 2] -= 0.18

    # 3. Authentic Tactical Markings & Service Weathering
    # 3a. M61A1 20mm Vulcan Cannon Gun-Gas Soot Plume on Port LERX (Y ~ 2.90 -> U=0.693, X ~ -0.85 -> V=0.41)
    u_gun, v_gun = 0.695, 0.412
    du_g = u_gun - uu
    dv_g = vv - v_gun
    gun_soot = np.exp(-((du_g - 0.035) ** 2) / 0.0018 - (dv_g ** 2) / 0.00018) * (du_g > -0.005)
    albedo[..., :3] *= (1.0 - 0.55 * gun_soot[..., None])
    rough += 0.25 * gun_soot

    # 3b. UARRSI Aerial Refueling Slipway Guide Lines behind cockpit (Y ~ 0.90 -> U=0.56, V=0.50)
    u_ref = int(size * 0.555)
    v_cl = size // 2
    albedo[v_cl - 22 : v_cl + 22, u_ref - 4 : u_ref + 4, :3] = c_mark
    albedo[v_cl - 22 : v_cl - 16, u_ref - 85 : u_ref + 25, :3] = c_mark
    albedo[v_cl + 16 : v_cl + 22, u_ref - 85 : u_ref + 25, :3] = c_mark

    # 3c. Wing Root Tactical Walkway / "NO STEP" Stencil Lines (Port & Starboard)
    for sgn in (-1, 1):
        v_in = int(size * (0.50 + sgn * 0.145))
        v_out = int(size * (0.50 + sgn * 0.245))
        vs, ve = min(v_in, v_out), max(v_in, v_out)
        u_s, u_e = int(size * 0.34), int(size * 0.51)
        # Perimeter dashed box
        albedo[vs : vs + 4, u_s:u_e, :3] = c_mark
        albedo[ve - 4 : ve, u_s:u_e, :3] = c_mark
        albedo[vs:ve, u_s : u_s + 4, :3] = c_mark
        albedo[vs:ve, u_e - 4 : u_e, :3] = c_mark

    # 3d. Low-Vis USAF Star-and-Bar National Insignia on Port Upper Wing (X=-2.85 -> V=0.198, Y=-1.35 -> U=0.410)
    _draw_usaf_star_bar(albedo, cx=int(size * 0.410), cy=int(size * 0.205), radius=int(size * 0.026), color=tuple(c_mark))

    # Fine satin lacquer micro-grain
    micro = rng.normal(0.0, 0.015, size=(size, size)).astype(np.float32)
    h_field += micro

    # Build Roughness RGBA image (G channel drives glTF roughness cleanly)
    rough_clamped = np.clip(rough, 0.30, 0.78)
    rough_rgba = np.ones((size, size, 4), dtype=np.float32)
    rough_rgba[..., 0] = rough_clamped
    rough_rgba[..., 1] = rough_clamped
    rough_rgba[..., 2] = rough_clamped

    normal_rgba = heightfield_to_normal_rgba(h_field, strength=2.6)
    return np.clip(albedo, 0.0, 1.0), rough_rgba, normal_rgba


def _build_tail_side_maps(variant: str = "USAF_BLOCK50", size: int = 1024) -> tuple[np.ndarray, np.ndarray]:
    """
    1024x1024 Vertical Stabilizer side-projected livery & normal map:
      - Authentic USAF 35th FW ("WW" Misawa Wild Weasel Block 50) upper fin stripe
      - Crisp low-vis "WW" squadron code & "AF 91-352" tail serial
      - Riveted rudder hinge & vertical fin structural panel lines
    UV convention: U = (Y + 7.515)/15.030, V = (Z - 0.50)/4.60.
    """
    rng = np.random.default_rng(1605)
    v_up = variant.upper()
    if v_up == "HAVE_GLASS_V":
        base = np.array([0.064, 0.068, 0.074], dtype=np.float32)
        stripe = np.array([0.032, 0.035, 0.040], dtype=np.float32)
        accent = np.array([0.62, 0.48, 0.08], dtype=np.float32)
        ink = np.array([0.022, 0.024, 0.028], dtype=np.float32)
    elif v_up == "AGGRESSOR":
        base = np.array([0.095, 0.145, 0.210], dtype=np.float32)
        stripe = np.array([0.035, 0.045, 0.062], dtype=np.float32)
        accent = np.array([0.78, 0.22, 0.12], dtype=np.float32)
        ink = np.array([0.025, 0.030, 0.038], dtype=np.float32)
    else:
        base = np.array([0.118, 0.130, 0.146], dtype=np.float32)
        stripe = np.array([0.038, 0.042, 0.050], dtype=np.float32)
        accent = np.array([0.72, 0.54, 0.06], dtype=np.float32)  # Authentic Misawa yellow fin band border
        ink = np.array([0.032, 0.036, 0.042], dtype=np.float32)

    albedo = np.ones((size, size, 4), dtype=np.float32)
    albedo[..., :3] = base
    h_field = rng.normal(0.0, 0.015, size=(size, size)).astype(np.float32)

    # Panel lines across vertical fin
    for pos in range(64, size, 96):
        h_field[pos : pos + 2, :] -= 0.36
        h_field[:, pos : pos + 2] -= 0.36
        albedo[pos : pos + 2, :, :3] *= 0.82
        albedo[:, pos : pos + 2, :3] *= 0.82

    # Upper tail fin squadron flash band (Z ~ 4.45 - 4.78 m -> V ~ 0.86 - 0.93)
    v_b0, v_b1 = int(size * 0.855), int(size * 0.925)
    albedo[v_b0:v_b1, :, :3] = stripe
    albedo[v_b0 - 8 : v_b0, :, :3] = accent
    albedo[v_b1 : v_b1 + 8, :, :3] = accent

    # Squadron Code "WW" (Wild Weasel) & Serial "AF 91-352" on mid-fin
    # Fin sits at Y in [-6.35, -3.12] -> U in [0.078, 0.292], Z in [2.2, 5.09] -> V in [0.37, 1.00]
    _draw_text(albedo, "WW", x0=int(size * 0.132), y0=int(size * 0.650), scale=9, color=tuple(ink))
    _draw_text(albedo, "AF 91-352", x0=int(size * 0.118), y0=int(size * 0.585), scale=3, color=tuple(ink))

    # Subtle vertical weathering streaks
    albedo[..., :3] *= (1.0 - np.clip(rng.normal(0.0, 0.02, size=(1, size, 1)), -0.02, 0.03))
    return np.clip(albedo, 0.0, 1.0), heightfield_to_normal_rgba(h_field, strength=2.2)


def _make_hud_symbology_rgba(size: int = 1024) -> np.ndarray:
    """
    1024x1024 crystal-clear holographic F-16 WAR HUD glass RGBA texture:
      - Clear dichroic glass (alpha = 0.045) so pilot sees straight through!
      - Sharp glowing emerald-green pitch ladder, flight path marker (FPM),
        airspeed/altitude tape boxes, heading carat scale, and gun cross.
    """
    img = np.zeros((size, size, 4), dtype=np.float32)
    img[..., :3] = [0.04, 0.25, 0.10]
    img[..., 3] = 0.045  # Nearly crystal clear dichroic combiner glass!

    green = (0.14, 1.0, 0.34)
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    cx, cy = size * 0.5, size * 0.5

    def _stamp(mask: np.ndarray) -> None:
        img[mask, :3] = green
        img[mask, 3] = 0.95

    # Flight Path Marker (FPM) circle + wings + top tail
    r_fpm = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
    _stamp((np.abs(r_fpm - 24.0) < 3.0))
    _stamp((np.abs(yy - cy) < 3.0) & (np.abs(xx - cx) >= 24.0) & (np.abs(xx - cx) <= 58.0))
    _stamp((np.abs(xx - cx) < 3.0) & (yy >= cy + 24.0) & (yy <= cy + 48.0))

    # Artificial Horizon & Pitch Ladder (+/-5, +/-10, +/-15 deg)
    _stamp((np.abs(yy - cy) < 2.5) & (np.abs(xx - cx) >= 95.0) & (np.abs(xx - cx) <= 245.0))
    for dy in (-180, -90, 90, 180):
        # Solid bars above horizon, dashed below
        is_bar = (np.abs(yy - (cy + dy)) < 2.5) & (np.abs(xx - cx) >= 80.0) & (np.abs(xx - cx) <= 165.0)
        if dy < 0:
            is_bar &= (((xx.astype(np.int32) // 14) % 2) == 0)
        _stamp(is_bar)
        # End ticks pointing toward horizon
        t_dir = -1.0 if dy > 0 else 1.0
        _stamp(
            (np.abs(np.abs(xx - cx) - 80.0) < 2.5)
            & ((yy - (cy + dy)) * t_dir >= 0.0)
            & ((yy - (cy + dy)) * t_dir <= 18.0)
        )

    # Airspeed (Left) & Altitude (Right) digital tape frames
    for bx in (155, size - 255):
        _stamp((np.abs(yy - (cy - 28)) < 2.5) & (xx >= bx) & (xx <= bx + 100))
        _stamp((np.abs(yy - (cy + 28)) < 2.5) & (xx >= bx) & (xx <= bx + 100))
        _stamp((np.abs(xx - bx) < 2.5) & (yy >= cy - 28) & (yy <= cy + 28))
        _stamp((np.abs(xx - (bx + 100)) < 2.5) & (yy >= cy - 28) & (yy <= cy + 28))
    _draw_text(img, "340", 168, int(cy - 14), 4, green, alpha_val=0.95)
    _draw_text(img, "12500", size - 252, int(cy - 14), 3, green, alpha_val=0.95)

    # Heading scale across top + Gun Cross
    _stamp((np.abs(yy - (size - 130)) < 2.5) & (xx >= 260) & (xx <= size - 260))
    for tx in range(280, size - 260, 48):
        _stamp((np.abs(xx - tx) < 2.5) & (yy >= size - 130) & (yy <= size - 110))
    _draw_text(img, "090", int(cx - 32), size - 100, 4, green, alpha_val=0.95)
    _stamp((np.abs(xx - cx) < 2.5) & (np.abs(yy - (cy + 140)) < 16.0))
    _stamp((np.abs(yy - (cy + 140)) < 2.5) & (np.abs(xx - cx) < 16.0))

    return img


def _make_ded_amber_atlas(w: int = 512, h: int = 256) -> np.ndarray:
    """Crisp amber F-16C Block 50 Data Entry Display (DED) telemetry screen."""
    img = np.zeros((h, w, 4), dtype=np.float32)
    img[..., :3] = [0.025, 0.012, 0.004]
    img[..., 3] = 1.0
    amber = (1.0, 0.58, 0.06)
    _draw_text(img, "UHF 305.50   STPT 01", 28, 195, 3, amber)
    _draw_text(img, "VHF 124.80   MAN  04", 28, 145, 3, amber)
    _draw_text(img, "IFF M3 4210  TILS ON", 28, 95, 3, amber)
    _draw_text(img, "14:22:08     NAV  OK", 28, 45, 3, amber)
    return img


def _make_titanium_nozzle_normal(size: int = 512) -> np.ndarray:
    rng = np.random.default_rng(1602)
    streaks = rng.normal(0.0, 0.055, size=(size, 1)).astype(np.float32)
    fine = rng.normal(0.0, 0.02, size=(size, size)).astype(np.float32)
    h = np.repeat(streaks, size, axis=1) + 0.5 * fine
    x = np.linspace(0.0, 1.0, size, endpoint=False)
    h += 0.10 * np.sin(2.0 * np.pi * x * 16.0)[None, :]
    return heightfield_to_normal_rgba(h, strength=2.6)


def _make_tire_tread_normal(size: int = 512) -> np.ndarray:
    rng = np.random.default_rng(1603)
    y = np.linspace(0.0, 1.0, size, endpoint=False)
    x = np.linspace(0.0, 1.0, size, endpoint=False)
    xx, yy = np.meshgrid(x, y)
    ribs = np.cos(2.0 * np.pi * xx * 7.0)
    h = np.where(ribs > -0.40, 0.28, -0.28).astype(np.float32)
    h += rng.normal(0.0, 0.025, size=(size, size)).astype(np.float32)
    return heightfield_to_normal_rgba(h, strength=2.8)


def _make_cockpit_mfd_atlas(size: int = 1024) -> np.ndarray:
    """1024x1024 F-16C Block 50 dual-MFD tactical avionics atlas (FCR Radar + HSD/ADI)."""
    img = np.zeros((size, size, 4), dtype=np.float32)
    img[..., 3] = 1.0
    img[..., :3] = [0.012, 0.028, 0.015]
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    green = np.array([0.12, 0.98, 0.30], dtype=np.float32)
    cyan = np.array([0.10, 0.88, 0.98], dtype=np.float32)
    amber = np.array([1.0, 0.65, 0.08], dtype=np.float32)

    border = (xx < 16) | (xx > size - 17) | (yy < 16) | (yy > size - 17) | (np.abs(xx - size * 0.5) < 6)
    img[border, :3] = [0.05, 0.06, 0.05]

    # Left: FCR Air-to-Air Radar
    cx1, cy1 = size * 0.25, size * 0.18
    r1 = np.sqrt((xx - cx1) ** 2 + (yy - cy1) ** 2)
    ang1 = np.degrees(np.arctan2(xx - cx1, yy - cy1))
    in_left = (xx > 26) & (xx < size * 0.5 - 22) & (yy > 36) & (yy < size - 36)
    for rad in (140, 280, 420, 560):
        img[in_left & (np.abs(r1 - rad) < 3.0) & (np.abs(ang1) < 60.0), :3] = green * 0.78
    img[in_left & (r1 < 590) & ((np.abs(ang1 - 60.0) < 0.75) | (np.abs(ang1 + 60.0) < 0.75)), :3] = green
    for bx, by, col in [(cx1 - 75, cy1 + 320, amber), (cx1 + 88, cy1 + 450, amber), (cx1 + 18, cy1 + 220, cyan)]:
        img[(np.abs(xx - bx) < 10) & (np.abs(yy - by) < 10), :3] = col

    # Right: HSD Tactical Map + Compass Ring
    cx2, cy2 = size * 0.75, size * 0.48
    r2 = np.sqrt((xx - cx2) ** 2 + (yy - cy2) ** 2)
    in_right = (xx > size * 0.5 + 22) & (xx < size - 26) & (yy > 36) & (yy < size - 36)
    img[in_right & (np.abs(r2 - 195.0) < 3.5), :3] = cyan
    img[in_right & (np.abs(r2 - 105.0) < 2.2), :3] = cyan * 0.55
    img[in_right & (np.abs(yy - cy2) < 3.0) & (np.abs(xx - cx2) < 155), :3] = green
    for dy in (-100, -50, 50, 100):
        img[in_right & (np.abs(yy - (cy2 + dy)) < 2.5) & (np.abs(xx - cx2) < 72) & (np.abs(xx - cx2) > 22), :3] = green * 0.85

    for k in range(5):
        pos = 135 + k * 185
        for side_x in (40, size // 2 - 48, size // 2 + 40, size - 48):
            img[(np.abs(xx - side_x) < 14) & (np.abs(yy - pos) < 6), :3] = green * 0.82
    return img


def build_all_textures(variant: str = "USAF_BLOCK50") -> dict[str, bpy.types.Image]:
    """Generate and pack all high-res procedural PBR, livery, HUD, and cockpit textures."""
    top_alb, top_rgh, top_nrm = _build_airframe_top_maps(variant=variant, size=2048)
    tail_alb, tail_nrm = _build_tail_side_maps(variant=variant, size=1024)
    return {
        "Tex_Airframe_Top_Albedo": pack_numpy_image("Tex_Airframe_Top_Albedo", top_alb, colorspace="sRGB", cache_dir=CACHE_DIR),
        "Tex_Airframe_Top_Rough": pack_numpy_image("Tex_Airframe_Top_Rough", top_rgh, colorspace="Non-Color", cache_dir=CACHE_DIR),
        "Tex_Airframe_Top_Normal": pack_numpy_image("Tex_Airframe_Top_Normal", top_nrm, colorspace="Non-Color", cache_dir=CACHE_DIR),
        "Tex_Tail_Side_Albedo": pack_numpy_image("Tex_Tail_Side_Albedo", tail_alb, colorspace="sRGB", cache_dir=CACHE_DIR),
        "Tex_Tail_Side_Normal": pack_numpy_image("Tex_Tail_Side_Normal", tail_nrm, colorspace="Non-Color", cache_dir=CACHE_DIR),
        "Tex_Nozzle_Normal": pack_numpy_image("Tex_Nozzle_Normal", _make_titanium_nozzle_normal(512), colorspace="Non-Color", cache_dir=CACHE_DIR),
        "Tex_Tire_Normal": pack_numpy_image("Tex_Tire_Normal", _make_tire_tread_normal(512), colorspace="Non-Color", cache_dir=CACHE_DIR),
        "Tex_Cockpit_MFD": pack_numpy_image("Tex_Cockpit_MFD", _make_cockpit_mfd_atlas(1024), colorspace="sRGB", cache_dir=CACHE_DIR),
        "Tex_Cockpit_DED": pack_numpy_image("Tex_Cockpit_DED", _make_ded_amber_atlas(512, 256), colorspace="sRGB", cache_dir=CACHE_DIR),
        "Tex_HUD_Symbology": pack_numpy_image("Tex_HUD_Symbology", _make_hud_symbology_rgba(1024), colorspace="sRGB", cache_dir=CACHE_DIR),
    }
