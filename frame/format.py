#!/usr/bin/env python3
"""Convert a 1120x784 PNG to a packed 4-bpp Waveshare E6 framebuffer."""

import argparse
from pathlib import Path

from PIL import Image


WIDTH = 1120
HEIGHT = 784
ACT_PATH = Path(__file__).resolve().with_name("6-color.act")

# Reference RGB values used to identify the six ACT entries.
# The corresponding values are the E6 pixel codes from Waveshare's table.
E6_REFERENCE = (
    ((0, 0, 0), 0),          # black
    ((255, 255, 255), 1),    # white
    ((255, 255, 0), 2),      # yellow
    ((255, 0, 0), 3),        # red
    ((0, 0, 255), 5),        # blue
    ((0, 255, 0), 6),        # green
)


def load_act(path: Path) -> list[tuple[int, int, int]]:
    """Read an Adobe Color Table (ACT), retaining its six unique colors."""
    data = path.read_bytes()

    if len(data) not in (768, 772):
        raise ValueError(
            f"{path} is {len(data)} bytes; expected a 768- or 772-byte ACT file"
        )

    # ACT files may include an optional 4-byte trailer: color count and
    # transparent-color index. A zero count means 256 entries.
    count = 256
    if len(data) == 772:
        stored_count = int.from_bytes(data[768:770], "big")
        if stored_count:
            count = stored_count

    colors = []
    seen = set()

    for i in range(count):
        rgb = tuple(data[i * 3 : i * 3 + 3])
        if rgb not in seen:
            colors.append(rgb)
            seen.add(rgb)

    if len(colors) != 6:
        raise ValueError(
            f"Expected exactly 6 unique colors in {path}, found {len(colors)}"
        )

    return colors


def map_palette_to_e6_codes(
    colors: list[tuple[int, int, int]],
) -> list[int]:
    """Match each ACT color to its nearest E6 reference color."""
    codes = []

    for color in colors:
        _, code = min(
            E6_REFERENCE,
            key=lambda item: sum((a - b) ** 2 for a, b in zip(color, item[0])),
        )
        codes.append(code)

    if len(set(codes)) != 6:
        raise ValueError(
            "ACT colors did not map one-to-one to the six E6 colors. "
            "Check that this is Waveshare's 6-color.act."
        )

    return codes


def convert_png(input_path: Path, output_path: Path) -> None:
    colors = load_act(ACT_PATH)
    e6_codes = map_palette_to_e6_codes(colors)

    with Image.open(input_path) as source:
        if source.size != (WIDTH, HEIGHT):
            raise ValueError(
                f"Expected a {WIDTH}x{HEIGHT} PNG, got "
                f"{source.width}x{source.height}"
            )
        rgb_image = source.convert("RGB")

    # Pillow's custom-palette quantization applies Floyd–Steinberg dithering.
    palette_image = Image.new("P", (1, 1))
    flat_palette = [channel for color in colors for channel in color]
    flat_palette.extend([0] * (768 - len(flat_palette)))
    palette_image.putpalette(flat_palette)

    indexed = rgb_image.quantize(
        palette=palette_image,
        dither=Image.Dither.FLOYDSTEINBERG,
    )

    # Each indexed value identifies an ACT palette entry. Replace it with
    # that color's E6 code, then pack two 4-bit codes into each byte.
    indices = indexed.tobytes()
    if len(indices) % 2:
        raise ValueError("Image has an odd number of pixels; cannot pack 2 per byte")

    packed = bytearray(len(indices) // 2)
    for pixel in range(0, len(indices), 2):
        first_code = e6_codes[indices[pixel]]
        second_code = e6_codes[indices[pixel + 1]]
        packed[pixel // 2] = (first_code << 4) | second_code

    output_path.write_bytes(packed)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Dither a 1120x784 PNG and pack it as a Waveshare E6 framebuffer."
    )
    parser.add_argument("input_png", type=Path)
    parser.add_argument("output_file", type=Path, help="Output raw .bin framebuffer")
    args = parser.parse_args()

    convert_png(args.input_png, args.output_file)
    print(f"Wrote {args.output_file} ({args.output_file.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
