"""Build matching PNG and Windows ICO files from finished square artwork."""
import argparse
from pathlib import Path

from PIL import Image, ImageOps

ICO_SIZES = (16, 24, 32, 48, 64, 128, 256)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('--out', type=Path, default=Path(__file__).resolve().parents[1] / 'icons')
    args = parser.parse_args()
    with Image.open(args.source) as original:
        if original.width != original.height:
            parser.error('Use square artwork to avoid stretching the image.')
        png = ImageOps.exif_transpose(original).convert('RGBA').resize((512, 512), Image.Resampling.LANCZOS)
    profile = png.info.get('icc_profile')
    png.info.clear()
    args.out.mkdir(parents=True, exist_ok=True)
    png.save(args.out / 'icon.png', optimize=True, icc_profile=profile)
    png.save(args.out / 'icon.ico', sizes=[(s, s) for s in ICO_SIZES])
    print(f'Generated PNG and {len(ICO_SIZES)} ICO sizes in {args.out}')


if __name__ == '__main__':
    main()
