"""Generate the application icon (PNG and Windows ICO) with the app's own palette.

Run from the repository root:  .venv/bin/python packaging/make_icon.py
Requires Pillow (already present in the development virtual environment).
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

PRIMARY = "#0f4c5c"
PRIMARY_DARK = "#0a3642"
ACCENT = "#e3a419"
ACCENT_DARK = "#b07c0c"
ACCENT_LIGHT = "#f7d982"
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "src" / "fondo_salario" / "assets"
MASTER = 1024


def draw_icon() -> Image.Image:
    img = Image.new("RGBA", (MASTER, MASTER), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    # Rounded square background in the deep teal of the palette
    draw.rounded_rectangle((32, 32, MASTER - 32, MASTER - 32), radius=230, fill=PRIMARY)
    draw.rounded_rectangle(
        (64, 64, MASTER - 64, MASTER - 64), radius=200, outline=PRIMARY_DARK, width=18
    )
    # Big golden coin in the middle
    cx, cy = MASTER // 2, MASTER // 2
    draw.ellipse((cx - 330, cy - 330, cx + 330, cy + 330), fill=ACCENT_DARK)
    draw.ellipse((cx - 306, cy - 306, cx + 306, cy + 306), fill=ACCENT)
    draw.ellipse((cx - 246, cy - 246, cx + 246, cy + 246), outline=ACCENT_LIGHT, width=22)
    # Peso sign stamped on the coin, in the teal of the background
    font = ImageFont.truetype(FONT, 520)
    text = "$"
    left, top, right, bottom = draw.textbbox((0, 0), text, font=font)
    draw.text(
        (cx - (left + right) / 2, cy - (top + bottom) / 2),
        text,
        font=font,
        fill=PRIMARY_DARK,
    )
    return img


def main() -> None:
    ASSETS.mkdir(parents=True, exist_ok=True)
    master = draw_icon()
    master.resize((256, 256), Image.LANCZOS).save(ASSETS / "icon.png")
    master.save(
        ASSETS / "icon.ico",
        format="ICO",
        sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )
    print(f"Icon written to {ASSETS / 'icon.png'} and {ASSETS / 'icon.ico'}")


if __name__ == "__main__":
    main()
