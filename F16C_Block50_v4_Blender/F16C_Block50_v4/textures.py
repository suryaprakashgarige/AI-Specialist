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
    """Stamp a crisp low-vis USAF Star-and-Bar national insignia at (cx, cy).
    Top-wing orientation: bars run spanwise (V / axis0), single star point aims nose (+U / axis1).
    """
    h, w, _ = img.shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    dx = xx - cx  # along +U (nose direction = right)
    dy = yy - cy  # along +V (spanwise direction = vertical)
    rr = np.sqrt(dx * dx + dy * dy)

    # Outer ring
    ring = (rr <= radius * 1.05) & (rr >= radius * 0.84)
    img[ring, :3] = color

    # Side bars extending spanwise (along dy / V, perpendicular to fuselage axis)
    bar_y = (np.abs(dy) >= radius * 0.90) & (np.abs(dy) <= radius * 2.20)
    bar_outer = bar_y & (np.abs(dx) <= radius * 0.34)
    bar_inner = bar_y & (np.abs(dx) <= radius * 0.13)
    img[bar_outer, :3] = color
    img[bar_inner, :3] = np.clip(np.array(color) * 1.65, 0.0, 1.0)

    # Exact 5-pointed star whose apex points forward toward +dx (+U / nose)
    ang = np.arctan2(dy, dx)
    sector = ((ang + np.pi / 5.0) % (2.0 * np.pi / 5.0)) - (np.pi / 5.0)
    r_inner = radius * 0.31
    r_outer = radius * 0.80
    # Segment between outer vertex (0, r_outer) and inner valley (pi/5, r_inner)
    alpha_seg = np.abs(sector)
    x_v, y_v = r_outer, 0.0
    x_i, y_i = r_inner * np.cos(np.pi / 5.0), r_inner * np.sin(np.pi / 5.0)
    denom = (y_i - y_v) * np.cos(alpha_seg) - (x_i - x_v) * np.sin(alpha_seg)
    r_edge = (x_v * y_i - y_v * x_i) / np.maximum(np.abs(denom), 1e-4)
    img[rr <= np.minimum(r_edge, r_outer), :3] = color


def _smooth_noise_2d(rng: np.random.Generator, size: int, grid: int = 32) -> np.ndarray:
    """Generate smooth isotropic bilinear-upsampled paint mottling (compresses cleanly!)."""
    low = rng.normal(0.0, 1.0, size=(grid, grid)).astype(np.float32)
    # Bilinear upsample via np.interp in 2 passes (pure NumPy, zero striped repeats)
    xs = np.linspace(0, grid - 1, size, dtype=np.float32)
    i0 = np.floor(xs).astype(np.int32)
    i1 = np.minimum(i0 + 1, grid - 1)
    fx = xs - i0
    tmp = low[:, i0] * (1.0 - fx)[None, :] + low[:, i1] * fx[None, :]
    out = tmp[i0, :] * (1.0 - fx)[:, None] + tmp[i1, :] * fx[:, None]
    return out


def _build_airframe_top_maps(
    variant: str = "USAF_BLOCK50",
    size: int = 2048,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Generate synchronized 2048x2048 planar top-view PBR maps:
      - Albedo: authentic matte/satin 2-tone USAF FS 36118 Gunship Grey + FS 36270
        Neutral Grey with smooth spray demarcation, staggered real-world F-16C
        panel hatches, subtle isotropic weathering, Vulcan soot, UARRSI guides,
        wing walkway borders, and properly oriented USAF Star-and-Bar insignia.
      - Roughness: 0.48-0.76 matte-satin radar-absorbent paint (zero stainless sheen!).
      - Tangent-space Normal: clean crisp panel lines + selective hatches (low noise -> compact GLB).
    UV convention: U = (Y + 7.515) / 15.030 (0=tail, 1=nose), V = (X + 4.725) / 9.450 (0=port, 1=stbd).
    """
    rng = np.random.default_rng(1604)
    u = np.linspace(0.0, 1.0, size, endpoint=False, dtype=np.float32)
    v = np.linspace(0.0, 1.0, size, endpoint=False, dtype=np.float32)
    uu, vv = np.meshgrid(u, v)

    v_up = variant.upper()
    if v_up == "HAVE_GLASS_V":
        c_dark = np.array([0.088, 0.094, 0.102], dtype=np.float32)
        c_mid = np.array([0.125, 0.132, 0.142], dtype=np.float32)
        c_mark = np.array([0.036, 0.039, 0.044], dtype=np.float32)
    elif v_up == "AGGRESSOR":
        c_dark = np.array([0.085, 0.140, 0.215], dtype=np.float32)
        c_mid = np.array([0.245, 0.270, 0.300], dtype=np.float32)
        c_mark = np.array([0.030, 0.038, 0.050], dtype=np.float32)
    else:  # USAF_BLOCK50 realistic FS 36118 Gunship Grey + FS 36270 Neutral Grey (matched to linear lower/radome)
        c_dark = np.array([0.195, 0.210, 0.228], dtype=np.float32)   # FS 36118 (~0.031 lin)
        c_mid = np.array([0.285, 0.302, 0.324], dtype=np.float32)    # FS 36270 (~0.066 lin)
        c_mark = np.array([0.068, 0.075, 0.088], dtype=np.float32)   # Crisp low-vis charcoal stencil

    # 1. Authentic F-16C Two-Tone Camouflage Mask (softly feathered spray edge)
    dist_cl = np.abs(vv - 0.5)
    camo_wave = 0.018 * np.sin(uu * 16.0) + 0.012 * np.cos(vv * 22.0)
    in_dark_spine = (uu < 0.77 + camo_wave) & (dist_cl < 0.095 + 0.012 * np.sin(uu * 12.0))
    in_dark_wing = (uu < 0.60 - 0.45 * np.maximum(dist_cl - 0.12, 0.0) + camo_wave) & (dist_cl > 0.115)
    in_dark_tail = (uu < 0.22 + camo_wave)
    mask_raw = (in_dark_spine | in_dark_wing | in_dark_tail).astype(np.float32)
    for _ in range(10):
        mask_raw = 0.25 * (
            np.roll(mask_raw, 3, 0) + np.roll(mask_raw, -3, 0) + np.roll(mask_raw, 3, 1) + np.roll(mask_raw, -3, 1)
        )

    albedo = np.zeros((size, size, 4), dtype=np.float32)
    albedo[..., 3] = 1.0
    for c in range(3):
        albedo[..., c] = c_mid[c] * (1.0 - mask_raw) + c_dark[c] * mask_raw

    # 2. Smooth Isotropic Paint Mottling & Touch-Up Variation (NO horizontal streaks!)
    mottle_macro = _smooth_noise_2d(rng, size, grid=14)
    mottle_med = _smooth_noise_2d(rng, size, grid=40)
    paint_var = np.clip(0.055 * mottle_macro + 0.030 * mottle_med, -0.09, 0.09)
    albedo[..., :3] *= (1.0 + paint_var[..., None])

    h_field = np.zeros((size, size), dtype=np.float32)
    rough = np.full((size, size), 0.60, dtype=np.float32) - 0.055 * mottle_macro + 0.035 * mottle_med

    # 3. Authentic Staggered F-16C Structural Panel Layout (non-uniform stations, NOT checkerboard!)
    def _seam_u(u_pos: float, v0: float, v1: float, depth: float = 0.20, shade: float = 0.90) -> None:
        ix = max(0, min(size - 2, int(u_pos * size)))
        y0, y1 = max(0, int(v0 * size)), min(size, int(v1 * size))
        h_field[y0:y1, ix : ix + 2] -= depth
        albedo[y0:y1, max(0, ix - 1) : min(size, ix + 3), :3] *= shade
        rough[y0:y1, max(0, ix - 1) : min(size, ix + 3)] += 0.07

    def _seam_v(v_pos: float, u0: float, u1: float, depth: float = 0.18, shade: float = 0.91) -> None:
        iy = max(0, min(size - 2, int(v_pos * size)))
        x0, x1 = max(0, int(u0 * size)), min(size, int(u1 * size))
        h_field[iy : iy + 2, x0:x1] -= depth
        albedo[max(0, iy - 1) : min(size, iy + 3), x0:x1, :3] *= shade
        rough[max(0, iy - 1) : min(size, iy + 3), x0:x1] += 0.06

    def _hatch(u0: float, u1: float, v0: float, v1: float, tone: float = 1.04) -> None:
        x0, x1 = max(0, int(u0 * size)), min(size, int(u1 * size))
        y0, y1 = max(0, int(v0 * size)), min(size, int(v1 * size))
        albedo[y0:y1, x0:x1, :3] *= tone
        _seam_u(u0, v0, v1, 0.19, 0.87)
        _seam_u(u1, v0, v1, 0.19, 0.87)
        _seam_v(v0, u0, u1, 0.19, 0.87)
        _seam_v(v1, u0, u1, 0.19, 0.87)

    # Fuselage frame bulkheads (authentic irregular spacing, centerline only!)
    for uf in (0.09, 0.145, 0.215, 0.295, 0.365, 0.445, 0.515, 0.580, 0.640, 0.710, 0.785, 0.845):
        _seam_u(uf, 0.36, 0.64, depth=0.17, shade=0.91)
    # Fuselage shoulder / LERX longitudinal chine seams
    for vs in (0.375, 0.425, 0.575, 0.625):
        _seam_v(vs, 0.11, 0.74, depth=0.15, shade=0.92)
    # Subtle dorsal avionics access panels & fuel cell hatches (slightly staggered tonal patches)
    for hatch_args in [
        (0.530, 0.575, 0.470, 0.530, 0.94),  # UARRSI refueling surround
        (0.455, 0.505, 0.440, 0.495, 1.05),
        (0.390, 0.440, 0.505, 0.560, 0.95),
        (0.305, 0.355, 0.450, 0.550, 1.04),
        (0.225, 0.285, 0.460, 0.540, 0.96),
        (0.650, 0.695, 0.395, 0.435, 0.93),  # Gun bay door port LERX
        (0.650, 0.695, 0.565, 0.605, 1.04),
    ]:
        _hatch(*hatch_args)

    # Wing spar & rib panel seams (symmetric Port & Starboard, angled along 40-deg sweep!)
    for sgn in (-1.0, 1.0):
        for v_rib in (0.145, 0.215, 0.295, 0.365):
            vv_r = 0.5 + sgn * v_rib
            _seam_v(vv_r, 0.25, 0.52, depth=0.14, shade=0.92)
        # Flaperon & LEF spanwise hinge seams drawn following real wing sweep
        for s_frac in (0.20, 0.54, 0.75):
            for k in range(0, 620, 2):
                ax = 1.28 + (k / 620.0) * 3.35
                y_le = 1.750 - ax * np.tan(np.radians(40.0))
                chord = 3.751 + ((ax - 1.250) / (4.675 - 1.250)) * (1.120 - 3.751)
                y_pt = y_le - s_frac * chord
                uu_p = (y_pt + 7.515) / 15.030
                vv_p = (sgn * ax + 4.725) / 9.450
                ix, iy = int(uu_p * size), int(vv_p * size)
                if 1 <= ix < size - 2 and 1 <= iy < size - 2:
                    h_field[iy - 1 : iy + 1, ix : ix + 2] -= 0.20
                    albedo[iy - 1 : iy + 1, ix : ix + 2, :3] *= 0.87

    # 4. Authentic Tactical Markings & Service Weathering
    # 4a. M61A1 20mm Vulcan Cannon Gun-Gas Soot Plume on Port LERX
    u_gun, v_gun = 0.695, 0.412
    du_g = u_gun - uu
    dv_g = vv - v_gun
    gun_soot = np.exp(-((du_g - 0.032) ** 2) / 0.0016 - (dv_g ** 2) / 0.00018) * (du_g > -0.004)
    albedo[..., :3] *= (1.0 - 0.58 * gun_soot[..., None])
    rough += 0.20 * gun_soot

    # 4b. UARRSI Aerial Refueling Slipway Guide Lines behind cockpit
    u_ref = int(size * 0.556)
    v_cl = size // 2
    albedo[v_cl - 22 : v_cl + 22, u_ref - 4 : u_ref + 4, :3] = c_mark
    albedo[v_cl - 22 : v_cl - 16, u_ref - 85 : u_ref + 25, :3] = c_mark
    albedo[v_cl + 16 : v_cl + 22, u_ref - 85 : u_ref + 25, :3] = c_mark

    # 4c. Wing Root Tactical Walkway / "NO STEP" Borders (Port & Starboard)
    for sgn in (-1, 1):
        v_in = int(size * (0.50 + sgn * 0.145))
        v_out = int(size * (0.50 + sgn * 0.235))
        vs, ve = min(v_in, v_out), max(v_in, v_out)
        u_s, u_e = int(size * 0.35), int(size * 0.50)
        albedo[vs : vs + 4, u_s:u_e, :3] = c_mark
        albedo[ve - 4 : ve, u_s:u_e, :3] = c_mark
        albedo[vs:ve, u_s : u_s + 4, :3] = c_mark
        albedo[vs:ve, u_e - 4 : u_e, :3] = c_mark

    # 4d. Low-Vis USAF Star-and-Bar on Port Upper Wing (bars spanwise, star points forward!)
    _draw_usaf_star_bar(albedo, cx=int(size * 0.408), cy=int(size * 0.218), radius=int(size * 0.025), color=tuple(c_mark))

    # Very subtle low-amplitude paint stipple (keeps PNG compact & avoids aliasing shimmer)
    rough_clamped = np.clip(rough, 0.48, 0.78)
    rough_rgba = np.ones((size, size, 4), dtype=np.float32)
    rough_rgba[..., 0] = rough_clamped
    rough_rgba[..., 1] = rough_clamped
    rough_rgba[..., 2] = rough_clamped

    normal_rgba = heightfield_to_normal_rgba(h_field, strength=1.25)
    return np.clip(albedo, 0.0, 1.0), rough_rgba, normal_rgba


def _build_tail_side_maps(variant: str = "USAF_BLOCK50", size: int = 1024) -> tuple[np.ndarray, np.ndarray]:
    """
    1024x1024 Split-Side Vertical Stabilizer livery & normal map:
      - Upper half (v in [0.52..0.98]): Starboard (+X), u = (Y + 7.515) / 5.00
      - Lower half (v in [0.02..0.48]): Port (-X), reversed u so text reads L->R on BOTH sides!
      - Authentic 35th FW ("WW" Misawa Wild Weasel Block 50) yellow-bordered black fin flash
      - Crisp low-vis "WW" squadron code & "AF 91-352" tail serial inside fin trapezoid
    """
    rng = np.random.default_rng(1605)
    v_up = variant.upper()
    if v_up == "HAVE_GLASS_V":
        base = np.array([0.095, 0.102, 0.112], dtype=np.float32)
        stripe = np.array([0.032, 0.035, 0.040], dtype=np.float32)
        accent = np.array([0.74, 0.56, 0.08], dtype=np.float32)
        ink = np.array([0.024, 0.027, 0.032], dtype=np.float32)
    elif v_up == "AGGRESSOR":
        base = np.array([0.110, 0.165, 0.240], dtype=np.float32)
        stripe = np.array([0.035, 0.045, 0.062], dtype=np.float32)
        accent = np.array([0.82, 0.22, 0.12], dtype=np.float32)
        ink = np.array([0.025, 0.030, 0.038], dtype=np.float32)
    else:
        base = np.array([0.235, 0.252, 0.275], dtype=np.float32)     # Matches FS 36118/36270 (~0.045 lin)
        stripe = np.array([0.065, 0.072, 0.082], dtype=np.float32)
        accent = np.array([0.84, 0.64, 0.08], dtype=np.float32)
        ink = np.array([0.032, 0.036, 0.044], dtype=np.float32)

    albedo = np.ones((size, size, 4), dtype=np.float32)
    albedo[..., :3] = base
    mottle = _smooth_noise_2d(rng, size, grid=24)
    albedo[..., :3] *= (1.0 + np.clip(0.045 * mottle, -0.06, 0.06))[..., None]
    h_field = np.zeros((size, size), dtype=np.float32)

    # Draw BOTH Port (is_port=True -> v in [0.02, 0.48]) and Starboard (v in [0.52, 0.98])
    for is_port, v_base in ((True, 0.02), (False, 0.52)):
        v_span = 0.46
        v_px0, v_px1 = int(v_base * size), int((v_base + v_span) * size)

        def _vy(z_m: float) -> int:
            vt = max(0.0, min(1.0, (z_m - 2.10) / 3.05))
            return int((v_base + v_span * vt) * size)

        def _ux(y_m: float) -> int:
            ut = max(0.0, min(1.0, (y_m - (-7.515)) / 5.00))
            return int(((1.0 - ut) if is_port else ut) * size)

        # Panel lines & subtle tonal bands
        for z_line in (2.55, 3.05, 3.55, 4.05, 4.48):
            py = _vy(z_line)
            h_field[max(0, py) : min(size, py + 2), :] -= 0.16
            albedo[max(0, py) : min(size, py + 2), :, :3] *= 0.90
        for y_line in (-6.25, -5.65, -5.05, -4.45):
            px = _ux(y_line)
            h_field[v_px0:v_px1, max(0, px) : min(size, px + 2)] -= 0.16
            albedo[v_px0:v_px1, max(0, px) : min(size, px + 2), :3] *= 0.90

        # Upper Misawa 35th FW fin flash band (Z in [4.54, 4.86] m)
        vb0, vb1 = _vy(4.54), _vy(4.86)
        albedo[vb0:vb1, :, :3] = stripe
        albedo[vb0 - 4 : vb0, :, :3] = accent
        albedo[vb1 : vb1 + 4, :, :3] = accent

        # Crisp centered "WW" & "AF 91-352" reading LEFT->RIGHT identically on BOTH sides!
        # At Z = 3.65..4.15, fin spans Y = [-6.35..-5.20]; at Z = 3.05..3.45, Y = [-6.05..-4.55]
        ww_w = 2 * 6 * 9  # 108 px (~0.53 m)
        ww_cx = (_ux(-5.78) + _ux(-5.65)) // 2
        ww_y0 = _vy(3.72)
        _draw_text(albedo, "WW", x0=ww_cx - ww_w // 2, y0=ww_y0, scale=9, color=tuple(ink))

        ser_w = 9 * 6 * 3  # 162 px (~0.79 m)
        ser_cx = _ux(-5.30)
        ser_y0 = _vy(3.26)
        _draw_text(albedo, "AF 91-352", x0=ser_cx - ser_w // 2, y0=ser_y0, scale=3, color=tuple(ink))

    return np.clip(albedo, 0.0, 1.0), heightfield_to_normal_rgba(h_field, strength=1.2)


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


def _make_nozzle_ceramic_albedo(w: int = 256, h: int = 256) -> np.ndarray:
    """Heat-sooted GE F110 ceramic stave gradient: dark carbon near flameholder -> dusty warm grey at exit."""
    rng = np.random.default_rng(1611)
    u = np.linspace(0.0, 1.0, w, dtype=np.float32)
    v = np.linspace(0.0, 1.0, h, dtype=np.float32)
    uu, vv = np.meshgrid(u, v)
    soot = 0.55 + 0.45 * (0.5 * np.sin(np.pi * np.clip(uu * 0.92 + 0.05, 0.0, 1.0)) + 0.5 * np.sin(np.pi * np.clip(vv * 0.92 + 0.05, 0.0, 1.0)))
    streak = _smooth_noise_2d(rng, w, grid=24) * 0.08
    val = np.clip(0.32 * soot + streak, 0.10, 0.46)
    img = np.ones((h, w, 4), dtype=np.float32)
    img[..., 0] = val * 1.05
    img[..., 1] = val * 0.97
    img[..., 2] = val * 0.87
    return img


def _make_backup_gauges_atlas(size: int = 256) -> np.ndarray:
    """Crisp circular analog backup instruments: artificial horizon (ADI), altimeter, airspeed."""
    img = np.zeros((size, size, 4), dtype=np.float32)
    img[..., 3] = 1.0
    img[..., :3] = [0.025, 0.028, 0.032]
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    cx, cy = size * 0.5, size * 0.5
    dx, dy = xx - cx, yy - cy
    rr = np.sqrt(dx * dx + dy * dy)
    # ADI sky/ground ball + white horizon line + degree ticks + aircraft W-symbol
    inside = rr <= size * 0.44
    img[inside & (dy >= 0), :3] = [0.10, 0.34, 0.62]
    img[inside & (dy < 0), :3] = [0.34, 0.20, 0.09]
    img[inside & (np.abs(dy) < 3.0), :3] = [0.92, 0.94, 0.95]
    img[inside & (np.abs(dy) < 2.5) & (np.abs(dx) < size * 0.22), :3] = [0.98, 0.72, 0.08]
    ring = (rr >= size * 0.42) & (rr <= size * 0.48)
    img[ring, :3] = [0.58, 0.60, 0.64]
    for ang_deg in range(0, 360, 30):
        ar = np.radians(ang_deg)
        nx, ny = np.cos(ar), np.sin(ar)
        proj = dx * nx + dy * ny
        perp = np.abs(-dx * ny + dy * nx)
        img[(proj >= size * 0.35) & (proj <= size * 0.42) & (perp < 2.0), :3] = [0.90, 0.92, 0.94]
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
        "Tex_Nozzle_Ceramic": pack_numpy_image("Tex_Nozzle_Ceramic", _make_nozzle_ceramic_albedo(256, 256), colorspace="sRGB", cache_dir=CACHE_DIR),
        "Tex_Tire_Normal": pack_numpy_image("Tex_Tire_Normal", _make_tire_tread_normal(512), colorspace="Non-Color", cache_dir=CACHE_DIR),
        "Tex_Cockpit_MFD": pack_numpy_image("Tex_Cockpit_MFD", _make_cockpit_mfd_atlas(1024), colorspace="sRGB", cache_dir=CACHE_DIR),
        "Tex_Cockpit_DED": pack_numpy_image("Tex_Cockpit_DED", _make_ded_amber_atlas(512, 256), colorspace="sRGB", cache_dir=CACHE_DIR),
        "Tex_Backup_Gauges": pack_numpy_image("Tex_Backup_Gauges", _make_backup_gauges_atlas(256), colorspace="sRGB", cache_dir=CACHE_DIR),
        "Tex_HUD_Symbology": pack_numpy_image("Tex_HUD_Symbology", _make_hud_symbology_rgba(1024), colorspace="sRGB", cache_dir=CACHE_DIR),
    }
