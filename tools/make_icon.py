"""Generate multi-size aviation PFD icon (`tools/sync_pilot.ico` & `tools/sync_pilot.png`)."""

from __future__ import annotations

from pathlib import Path
from PIL import Image, ImageDraw

OUT_DIR = Path(__file__).resolve().parent


def make_icon(size: int = 512) -> Image.Image:
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    pad = int(size * 0.04)
    radius = int(size * 0.22)
    # Dark navy rounded squircle backdrop
    draw.rounded_rectangle(
        [pad, pad, size - pad, size - pad],
        radius=radius,
        fill=(11, 18, 32, 255),
        outline=(56, 189, 248, 235),
        width=max(4, size // 42),
    )

    # Inner circular Artificial Horizon (ADI)
    cx, cy = size // 2, size // 2
    r = int(size * 0.34)
    adi = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    ad = ImageDraw.Draw(adi)
    # Sky top half, earth bottom half, slightly banked (+8 deg)
    ad.pieslice([cx - r, cy - r, cx + r, cy + r], start=172, end=352, fill=(24, 98, 178, 255))
    ad.pieslice([cx - r, cy - r, cx + r, cy + r], start=352, end=532, fill=(116, 66, 30, 255))
    # Horizon line
    import math
    ang = math.radians(-8.0)
    dx, dy = math.cos(ang) * r, math.sin(ang) * r
    ad.line([(cx - dx, cy - dy), (cx + dx, cy + dy)], fill=(235, 248, 255, 255), width=max(3, size // 80))
    # ADI rim
    ad.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(148, 212, 250, 230), width=max(3, size // 75))
    img = Image.alpha_composite(img, adi)
    draw = ImageDraw.Draw(img)

    # Crisp amber aircraft reticle (fixed wings + center dot)
    w = max(5, size // 34)
    amber = (250, 198, 38, 255)
    wing_span = int(size * 0.22)
    gap = int(size * 0.055)
    tick = int(size * 0.055)
    draw.line([(cx - wing_span, cy), (cx - gap, cy), (cx - gap, cy + tick)], fill=amber, width=w, joint="curve")
    draw.line([(cx + wing_span, cy), (cx + gap, cy), (cx + gap, cy + tick)], fill=amber, width=w, joint="curve")
    dot_r = max(4, size // 38)
    draw.ellipse([cx - dot_r, cy - dot_r, cx + dot_r, cy + dot_r], fill=amber)

    # Subtle cyan bank triangle at top of ADI
    tri = int(size * 0.045)
    ty = cy - r - max(3, size // 70)
    draw.polygon([(cx, ty + tri), (cx - tri, ty - tri // 2), (cx + tri, ty - tri // 2)], fill=(56, 189, 248, 255))

    return img


def main() -> None:
    master = make_icon(512)
    png_path = OUT_DIR / "sync_pilot.png"
    ico_path = OUT_DIR / "sync_pilot.ico"
    master.save(png_path, format="PNG")
    master.save(ico_path, format="ICO", sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)])
    print(f"[OK] Generated {ico_path} and {png_path}")


if __name__ == "__main__":
    main()
