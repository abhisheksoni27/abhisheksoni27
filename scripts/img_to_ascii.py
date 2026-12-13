#!/usr/bin/env python3
"""Convert a local portrait image into ascii_art.txt for the profile SVG."""

from __future__ import annotations

import argparse
from pathlib import Path
from PIL import Image, ImageEnhance, ImageOps

CHARS = " .:-=+*#%@"


def image_to_ascii(image_path: Path, width: int = 38, height: int = 24) -> str:
    img = Image.open(image_path).convert("L")
    img = ImageOps.autocontrast(img, cutoff=2)
    img = ImageEnhance.Contrast(img).enhance(1.3)
    img = img.resize((width, height), Image.Resampling.LANCZOS)

    lines: list[str] = []
    for y in range(height):
        row = []
        for x in range(width):
            pixel = img.getpixel((x, y))
            idx = int(pixel / 255 * (len(CHARS) - 1))
            row.append(CHARS[idx])
        lines.append("".join(row).rstrip())
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Convert a headshot to ascii_art.txt.")
    parser.add_argument("image", type=Path, help="Path to local JPG/PNG image")
    parser.add_argument("--width", type=int, default=38)
    parser.add_argument("--height", type=int, default=24)
    parser.add_argument(
        "--out",
        type=Path,
        default=Path(__file__).resolve().parent.parent / "ascii_art.txt",
    )
    args = parser.parse_args()

    ascii_art = image_to_ascii(args.image, width=args.width, height=args.height)
    args.out.write_text(ascii_art, encoding="utf-8")
    print(f"Wrote {args.out}")


if __name__ == "__main__":
    main()
