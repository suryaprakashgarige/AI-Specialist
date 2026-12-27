"""
textures.py — Synthesizes deterministic numpy PBR maps (airframe panel-seam &
rivet normal map, brushed titanium nozzle normal map, rubber tire tread normal,
and 1024x1024 F-16C Block 50 MFD/ICP cockpit display texture).
Caches PNGs to .tex_cache/ and packs all images for Blender 5.2+ Cycles & GLB.
"""
from __future__ import annotations

from pathlib import Path
import numpy as np
import bpy

from blender_core import heightfield_to_normal_rgba, pack_numpy_image

CACHE_DIR = Path(__file__).resolve().parent / ".tex_cache"


def _make_airframe_panel_normal(size: int = 512) -> np.ndarray:
    """Seamless aircraft aluminum/composite skin panel seams + subtle rivet dimples + micro-grain."""
    rng = np.random.default_rng(1601)
    y = np.linspace(0.0, 1.0, size, endpoint=False)
    x = np.linspace(0.0, 1.0, size, endpoint=False)
    xx, yy = np.meshgrid(x, y)

    # Fine isotropic paint micro-grain (subtle metallic sheen variation)
    h = rng.normal(0.0, 0.012, size=(size, size)).astype(np.float32)
    # Mild box blur for realistic satin lacquer
    h = 0.25 * (np.roll(h, 1, 0) + np.roll(h, -1, 0) + np.roll(h, 1, 1) + np.roll(h, -1, 1))

    # Crisp panel seam grooves (4x4 tileable grid)
    seam_w = 2
    for step in (0, size // 4, size // 2, (3 * size) // 4):
        h[step : step + seam_w, :] -= 0.28
        h[:, step : step + seam_w] -= 0.24

    # Flush rivet rows beside panel seams
    rivet_step = size // 32
    for base in (0, size // 4, size // 2, (3 * size) // 4):
        for r in range(rivet_step // 2, size, rivet_step):
            for offset in (5, size // 4 - 5):
                rr = (base + offset) % size
                h[rr, r] -= 0.14
                h[r, rr] -= 0.14

    # Subtle oil-canning wave
    h += 0.015 * np.sin(2.0 * np.pi * xx * 4.0) * np.sin(2.0 * np.pi * yy * 4.0)
    return heightfield_to_normal_rgba(h, strength=1.8)


def _make_titanium_nozzle_normal(size: int = 512) -> np.ndarray:
    """Anisotropic brushed titanium / carbon-composite exhaust petal striations."""
    rng = np.random.default_rng(1602)
    streaks = rng.normal(0.0, 0.06, size=(size, 1)).astype(np.float32)
    fine = rng.normal(0.0, 0.02, size=(size, size)).astype(np.float32)
    h = np.repeat(streaks, size, axis=1) + 0.5 * fine
    # Add longitudinal rib ridges for F110 turkey feathers
    x = np.linspace(0.0, 1.0, size, endpoint=False)
    h += 0.08 * np.sin(2.0 * np.pi * x * 12.0)[None, :]
    return heightfield_to_normal_rgba(h, strength=2.4)


def _make_tire_tread_normal(size: int = 512) -> np.ndarray:
    """Circumferential ribbed aircraft tire grooves (high-speed fighter tires use straight ribs)."""
    rng = np.random.default_rng(1603)
    y = np.linspace(0.0, 1.0, size, endpoint=False)
    x = np.linspace(0.0, 1.0, size, endpoint=False)
    xx, yy = np.meshgrid(x, y)
    # 5 circumferential drainage grooves
    ribs = np.cos(2.0 * np.pi * xx * 6.0)
    h = np.where(ribs > -0.45, 0.25, -0.25).astype(np.float32)
    h += rng.normal(0.0, 0.025, size=(size, size)).astype(np.float32)
    return heightfield_to_normal_rgba(h, strength=2.6)


def _make_cockpit_mfd_atlas(size: int = 1024) -> np.ndarray:
    """
    1024x1024 crisp F-16C Block 50 dual-MFD + ICP tactical avionics texture:
    Left half: FCR Air-to-Air BVR Radar scope (range rings, sweep, bullseye).
    Right half: HSD / ADI Tactical Situation + Attitude ladder.
    """
    img = np.zeros((size, size, 4), dtype=np.float32)
    img[..., 3] = 1.0
    # Deep matte dark-green CRT/LCD bezel background
    img[..., 0] = 0.015
    img[..., 1] = 0.032
    img[..., 2] = 0.018

    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    green = np.array([0.12, 0.96, 0.28], dtype=np.float32)
    cyan = np.array([0.10, 0.85, 0.95], dtype=np.float32)
    amber = np.array([0.98, 0.65, 0.08], dtype=np.float32)

    # Outer bezel frame & OSB button tick marks
    border = (xx < 18) | (xx > size - 19) | (yy < 18) | (yy > size - 19)
    img[border, :3] = [0.06, 0.07, 0.06]
    # Center divider
    img[(np.abs(xx - size * 0.5) < 6), :3] = [0.06, 0.07, 0.06]

    # --- LEFT PANEL: FCR Radar Scope ---
    cx1, cy1 = size * 0.25, size * 0.22
    r1 = np.sqrt((xx - cx1) ** 2 + (yy - cy1) ** 2)
    ang1 = np.degrees(np.arctan2(xx - cx1, yy - cy1))
    in_left = (xx > 30) & (xx < size * 0.5 - 24) & (yy > 40) & (yy < size - 40)
    for rad in (140, 280, 420, 560):
        ring_mask = in_left & (np.abs(r1 - rad) < 3.0) & (np.abs(ang1) < 60.0)
        img[ring_mask, :3] = green * 0.75
    # Azimuth cone borders (+/- 60 deg)
    az_mask = in_left & (r1 < 580) & ((np.abs(ang1 - 60.0) < 0.7) | (np.abs(ang1 + 60.0) < 0.7))
    img[az_mask, :3] = green
    # Ownship reticle + 3 synthetic radar contacts
    for bx, by, col in [(cx1 - 70, cy1 + 310, amber), (cx1 + 85, cy1 + 430, amber), (cx1 + 15, cy1 + 210, cyan)]:
        blip = (np.abs(xx - bx) < 9) & (np.abs(yy - by) < 9)
        img[blip, :3] = col

    # --- RIGHT PANEL: Tactical Attitude & HSD Compass ---
    cx2, cy2 = size * 0.75, size * 0.50
    r2 = np.sqrt((xx - cx2) ** 2 + (yy - cy2) ** 2)
    in_right = (xx > size * 0.5 + 24) & (xx < size - 30) & (yy > 40) & (yy < size - 40)
    compass = in_right & (np.abs(r2 - 190.0) < 3.5)
    img[compass, :3] = cyan
    # Horizon line & pitch ladder bars
    horiz = in_right & (np.abs(yy - cy2) < 3.0) & (np.abs(xx - cx2) < 150)
    img[horiz, :3] = green
    for dy in (-100, -50, 50, 100):
        rung = in_right & (np.abs(yy - (cy2 + dy)) < 2.5) & (np.abs(xx - cx2) < 70) & (np.abs(xx - cx2) > 22)
        img[rung, :3] = green * 0.85
    # OSB label blocks along perimeter
    for k in range(5):
        pos = 140 + k * 185
        for side_x in (42, size // 2 - 52, size // 2 + 42, size - 52):
            tab = (np.abs(xx - side_x) < 14) & (np.abs(yy - pos) < 6)
            img[tab, :3] = green * 0.80

    return img


def build_all_textures() -> dict[str, bpy.types.Image]:
    """Generate and pack all procedural PBR and avionics textures."""
    return {
        "Tex_Airframe_Normal": pack_numpy_image(
            "Tex_Airframe_Normal", _make_airframe_panel_normal(512), colorspace="Non-Color", cache_dir=CACHE_DIR
        ),
        "Tex_Nozzle_Normal": pack_numpy_image(
            "Tex_Nozzle_Normal", _make_titanium_nozzle_normal(512), colorspace="Non-Color", cache_dir=CACHE_DIR
        ),
        "Tex_Tire_Normal": pack_numpy_image(
            "Tex_Tire_Normal", _make_tire_tread_normal(512), colorspace="Non-Color", cache_dir=CACHE_DIR
        ),
        "Tex_Cockpit_MFD": pack_numpy_image(
            "Tex_Cockpit_MFD", _make_cockpit_mfd_atlas(1024), colorspace="sRGB", cache_dir=CACHE_DIR
        ),
    }
