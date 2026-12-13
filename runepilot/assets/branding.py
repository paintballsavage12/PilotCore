"""Custom RunePilot logo and multi-resolution Windows icon (.ico / .png / .svg) generator."""

from __future__ import annotations

import math
from pathlib import Path
from PIL import Image, ImageDraw

LOGO_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256" width="256" height="256">
  <defs>
    <linearGradient id="bgGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#211B2E"/>
      <stop offset="100%" stop-color="#101014"/>
    </linearGradient>
    <linearGradient id="runeGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#A855F7"/>
      <stop offset="100%" stop-color="#7C3AED"/>
    </linearGradient>
    <linearGradient id="edgeGrad" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#C084FC"/>
      <stop offset="100%" stop-color="#6D28D9"/>
    </linearGradient>
  </defs>
  <rect x="12" y="12" width="232" height="232" rx="44" fill="url(#bgGrad)" stroke="url(#edgeGrad)" stroke-width="6"/>
  <polygon points="128,38 206,83 206,173 128,218 50,173 50,83" fill="#181820" stroke="#7C3AED" stroke-width="4"/>
  <polygon points="128,56 188,91 188,165 128,200 68,165 68,91" fill="none" stroke="#A855F7" stroke-opacity="0.35" stroke-width="2"/>
  <path d="M96 78 L138 78 C162 78 174 91 174 111 C174 127 164 139 147 143 L178 182 L148 182 L122 146 L116 146 L116 182 L96 182 Z M116 97 L116 127 L136 127 C147 127 154 121 154 112 C154 103 147 97 136 97 Z" fill="url(#runeGrad)"/>
  <circle cx="128" cy="56" r="5" fill="#22C55E"/>
  <circle cx="188" cy="165" r="4" fill="#A855F7"/>
  <circle cx="68" cy="165" r="4" fill="#A855F7"/>
</svg>
"""


def _draw_logo_image(size: int = 256) -> Image.Image:
    """Render the RunePilot emblem at high resolution with anti-aliasing."""
    scale = 2
    canvas_size = size * scale
    img = Image.new("RGBA", (canvas_size, canvas_size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    pad = int(canvas_size * 0.05)
    radius = int(canvas_size * 0.18)

    # Outer rounded badge
    draw.rounded_rectangle(
        [pad, pad, canvas_size - pad, canvas_size - pad],
        radius=radius,
        fill=(24, 21, 34, 255),
        outline=(124, 58, 237, 255),
        width=max(2, int(canvas_size * 0.025)),
    )

    # Inner hexagon rune stone
    cx, cy = canvas_size / 2, canvas_size / 2
    outer_r = canvas_size * 0.34
    hex_points = [
        (
            cx + outer_r * math.cos(math.radians(60 * i - 90)),
            cy + outer_r * math.sin(math.radians(60 * i - 90)),
        )
        for i in range(6)
    ]
    draw.polygon(hex_points, fill=(16, 16, 20, 255), outline=(168, 85, 247, 255))

    # Stylized angular "R" + compass chevron
    u = canvas_size / 256.0
    stem = [(92 * u, 76 * u), (114 * u, 76 * u), (114 * u, 182 * u), (92 * u, 182 * u)]
    draw.polygon(stem, fill=(168, 85, 247, 255))

    top_bar = [
        (114 * u, 76 * u),
        (154 * u, 76 * u),
        (170 * u, 92 * u),
        (170 * u, 124 * u),
        (154 * u, 140 * u),
        (114 * u, 140 * u),
        (114 * u, 121 * u),
        (146 * u, 121 * u),
        (150 * u, 117 * u),
        (150 * u, 99 * u),
        (146 * u, 95 * u),
        (114 * u, 95 * u),
    ]
    draw.polygon(top_bar, fill=(124, 58, 237, 255))

    leg = [
        (124 * u, 138 * u),
        (146 * u, 138 * u),
        (176 * u, 182 * u),
        (150 * u, 182 * u),
    ]
    draw.polygon(leg, fill=(192, 132, 252, 255))

    # Emerald status beacon at apex
    dot_r = 6 * u
    bx, by = hex_points[0]
    draw.ellipse(
        [bx - dot_r, by - dot_r, bx + dot_r, by + dot_r],
        fill=(34, 197, 94, 255),
    )

    return img.resize((size, size), Image.Resampling.LANCZOS)


def ensure_brand_assets(assets_dir: Path | None = None) -> dict[str, Path]:
    """Generate SVG, PNG, and multi-resolution Windows ICO brand assets if missing."""
    target_dir = assets_dir or Path(__file__).resolve().parent
    target_dir.mkdir(parents=True, exist_ok=True)

    svg_path = target_dir / "runepilot_logo.svg"
    png_path = target_dir / "runepilot_logo.png"
    ico_path = target_dir / "runepilot.ico"

    if not svg_path.exists():
        svg_path.write_text(LOGO_SVG, encoding="utf-8")

    if not png_path.exists() or not ico_path.exists():
        img = _draw_logo_image(256)
        img.save(png_path, format="PNG")
        img.save(
            ico_path,
            format="ICO",
            sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
        )

    return {"svg": svg_path, "png": png_path, "ico": ico_path}
