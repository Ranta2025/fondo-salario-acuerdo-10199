"""Generate the application icon (PNG and Windows ICO) with the app's own palette.

A gold coin divided in shares, with one share moved out: the fund that is distributed. Small sizes are drawn
on their own, with fewer and thicker details, so that the icon is still clear in the taskbar.

Run from the repository root:  .venv/bin/python packaging/make_icon.py
Requires Pillow (already present in the development virtual environment).
"""

from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

PRIMARY = "#0f4c5c"
PRIMARY_LIGHT = "#1b6f84"
PRIMARY_DARK = "#0a3642"
ACCENT = "#f0b429"
ACCENT_DARK = "#b97f0d"
ACCENT_LIGHT = "#fbe09a"
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "src" / "fondo_salario" / "assets"
MASTER = 1024
SIZES = (16, 20, 24, 32, 40, 48, 64, 128, 256)
SMALL = 40  # up to this size: no peso sign, no rim
SHARE = (-78, 6)  # angles of the share that is moved out, clockwise from three o'clock


def background(margin: int) -> Image.Image:
    """Rounded square with a soft vertical gradient."""
    top, bottom = Image.new("RGB", (1, 1), PRIMARY_LIGHT), Image.new("RGB", (1, 1), PRIMARY)
    column = Image.new("RGB", (1, MASTER))
    for y in range(MASTER):
        column.paste(Image.blend(top, bottom, min(1.0, y / (MASTER * 0.75))), (0, y))
    mask = Image.new("L", (MASTER, MASTER), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        (margin, margin, MASTER - margin, MASTER - margin), radius=220, fill=255
    )
    img = Image.new("RGBA", (MASTER, MASTER), (0, 0, 0, 0))
    img.paste(column.resize((MASTER, MASTER)), (0, 0), mask)
    return img


def draw_icon(small: bool) -> Image.Image:
    img = background(0 if small else 24)
    draw = ImageDraw.Draw(img)
    radius = 380 if small else 330
    cx, cy = MASTER // 2 - 30, MASTER // 2 + 30
    start, end = SHARE
    middle = math.radians((start + end) / 2)
    away = 105 if small else 78
    share = (cx + away * math.cos(middle), cy + away * math.sin(middle))

    def circle(center: tuple[float, float], r: float) -> tuple[float, float, float, float]:
        return center[0] - r, center[1] - r, center[0] + r, center[1] + r

    draw.pieslice(circle((cx, cy), radius), end, start + 360, fill=ACCENT_DARK if not small else ACCENT)
    draw.pieslice(circle(share, radius), start, end, fill=ACCENT_LIGHT)
    if small:
        return img
    draw.pieslice(circle((cx, cy), radius - 26), end, start + 360, fill=ACCENT)
    draw.arc(circle((cx, cy), radius - 62), end + 6, start + 354, fill=ACCENT_LIGHT, width=16)
    font = ImageFont.truetype(FONT, 400)
    left, top, right, bottom = draw.textbbox((0, 0), "$", font=font)
    draw.text((cx - 55 - (left + right) / 2, cy + 25 - (top + bottom) / 2), "$", font=font, fill=PRIMARY_DARK)
    return img


def main() -> None:
    ASSETS.mkdir(parents=True, exist_ok=True)
    large, small = draw_icon(False), draw_icon(True)
    images = [(small if size <= SMALL else large).resize((size, size), Image.LANCZOS) for size in SIZES]
    images[-1].save(ASSETS / "icon.png", optimize=True)
    images[-1].save(
        ASSETS / "icon.ico", format="ICO", sizes=[(s, s) for s in SIZES], append_images=images[:-1]
    )
    print(f"Icon written to {ASSETS / 'icon.png'} and {ASSETS / 'icon.ico'}")


if __name__ == "__main__":
    main()
