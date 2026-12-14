"""Build the ok-spa application icon from the official Silver Palace app artwork.

Source artwork: Silver Palace iOS app icon (Elementa Games, App Store id 6758292278).
The derived icon identifies this unofficial project. The artwork itself belongs to
its respective rights holder and is not covered by the repository's AGPL-3.0 license.

Usage:
    .\\.venv\\Scripts\\python.exe tools\\make_icon.py path\\to\\silverpalace_appicon.png
"""
from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

SIZE = 1024
BADGE_TEXT = "ok-spa"
FONT_CANDIDATES = (
    r"C:\Windows\Fonts\seguisb.ttf",
    r"C:\Windows\Fonts\segoeuib.ttf",
    r"C:\Windows\Fonts\arialbd.ttf",
)
ICO_SIZES = (16, 24, 32, 48, 64, 128, 256)


def rounded_mask(size: int, radius: int) -> Image.Image:
    scale = 4
    mask = Image.new("L", (size * scale, size * scale), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        (0, 0, size * scale - 1, size * scale - 1), radius=radius * scale, fill=255
    )
    return mask.resize((size, size), Image.LANCZOS)


def load_font(size: int) -> ImageFont.FreeTypeFont:
    for candidate in FONT_CANDIDATES:
        if Path(candidate).exists():
            return ImageFont.truetype(candidate, size)
    return ImageFont.load_default()


def build(src: Path) -> Image.Image:
    art = Image.open(src).convert("RGB").resize((SIZE, SIZE), Image.LANCZOS).convert("RGBA")
    radius = int(SIZE * 0.225)
    art.putalpha(rounded_mask(SIZE, radius))

    # Thin silver rim so the rounded icon stands out on both light and dark backgrounds.
    rim = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    inset = 14
    ImageDraw.Draw(rim).rounded_rectangle(
        (inset, inset, SIZE - inset - 1, SIZE - inset - 1),
        radius=radius - inset,
        outline=(255, 255, 255, 150),
        width=8,
    )
    art.alpha_composite(rim)

    font = load_font(92)
    probe = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    bbox = probe.textbbox((0, 0), BADGE_TEXT, font=font)
    text_w, text_h = bbox[2] - bbox[0], bbox[3] - bbox[1]
    pad_x, pad_y, margin = 40, 24, 52
    bw, bh = text_w + pad_x * 2, text_h + pad_y * 2
    bx0, by0 = SIZE - margin - bw, SIZE - margin - bh
    bx1, by1 = bx0 + bw, by0 + bh

    badge = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    shadow = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle(
        (bx0, by0 + 10, bx1, by1 + 10), radius=bh // 2, fill=(8, 4, 18, 140)
    )
    badge.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(18)))

    draw = ImageDraw.Draw(badge)
    draw.rounded_rectangle((bx0, by0, bx1, by1), radius=bh // 2, fill=(26, 18, 44, 236))
    draw.rounded_rectangle(
        (bx0, by0, bx1, by1), radius=bh // 2, outline=(255, 255, 255, 90), width=3
    )
    draw.text(
        (bx0 + pad_x - bbox[0], by0 + pad_y - bbox[1]),
        BADGE_TEXT,
        font=font,
        fill=(250, 244, 255, 255),
    )
    art.alpha_composite(badge)
    return art


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="official Silver Palace app icon (square image)")
    parser.add_argument("--out", type=Path, default=Path(__file__).resolve().parents[1] / "icons")
    args = parser.parse_args()

    if not args.source.exists():
        parser.error(f"source artwork not found: {args.source}")
    args.out.mkdir(parents=True, exist_ok=True)

    master = build(args.source)
    png = master.resize((512, 512), Image.LANCZOS)
    png.save(args.out / "icon.png", optimize=True)

    frames = [master.resize((s, s), Image.LANCZOS) for s in ICO_SIZES]
    frames[-1].save(args.out / "icon.ico", format="ICO", sizes=[(s, s) for s in ICO_SIZES])
    print(f"wrote {args.out / 'icon.png'} (512x512) and {args.out / 'icon.ico'} ({len(ICO_SIZES)} sizes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
