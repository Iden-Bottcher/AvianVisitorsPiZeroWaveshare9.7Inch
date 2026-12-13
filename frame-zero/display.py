#!/usr/bin/python
# -*- coding:utf-8 -*-

import logging
import os
import sys
import time
from pathlib import Path

from PIL import Image

script_dir = Path(__file__).resolve().parent
picdir = script_dir.parent / "pic"
epd_libdir = (
    script_dir.parent
    / "vendor"
    / "9.7inch_e-Paper_E"
    / "example"
    / "RaspberryPi_JetsonNano"
    / "python"
    / "lib"
)
epd_driver = epd_libdir / "waveshare_epd" / "epd9in7e.py"
if not epd_driver.is_file():
    raise ImportError(f"Waveshare driver not found at {epd_driver}")
sys.path.insert(0, str(epd_libdir))

from waveshare_epd import epd9in7e


ACT_PATH = script_dir / "6-color.act"
PNG_PATH = (
    Path(sys.argv[1]).resolve()
    if len(sys.argv) > 1
    else script_dir / "frame.png"
)

try:
    LANCZOS = Image.Resampling.LANCZOS
except AttributeError:
    LANCZOS = Image.LANCZOS


def load_act_colors(path):
    """Load the six unique RGB colors from an Adobe Color Table file."""
    data = path.read_bytes()

    if len(data) not in (768, 772):
        raise ValueError(
            f"{path} is {len(data)} bytes; expected a 768- or 772-byte ACT file"
        )

    # ACT files can have an optional 4-byte trailer with the number of colors.
    count = 256
    if len(data) == 772:
        stored_count = int.from_bytes(data[768:770], "big")
        if stored_count:
            count = stored_count

    colors = []
    seen = set()

    for i in range(count):
        color = tuple(data[i * 3 : i * 3 + 3])
        if color not in seen:
            colors.append(color)
            seen.add(color)

    if len(colors) != 6:
        raise ValueError(
            f"Expected 6 unique colors in {path}, found {len(colors)}"
        )

    return colors


def dither_image(image, colors):
    """Quantize an RGB Pillow image to the ACT palette with Atkinson dithering."""
    if not colors:
        raise ValueError("Cannot dither with an empty palette")

    rgb_image = image.convert("RGB")
    width, height = rgb_image.size
    try:
        pixels = rgb_image.get_flattened_data()
    except AttributeError:
        pixels = rgb_image.getdata()
    working = [list(pixel) for pixel in pixels]
    output = []
    offsets = (
        (1, 0),
        (2, 0),
        (-1, 1),
        (0, 1),
        (1, 1),
        (0, 2),
    )

    for y in range(height):
        for x in range(width):
            index = y * width + x
            current = working[index]
            nearest = min(
                colors,
                key=lambda color: sum(
                    (current[channel] - color[channel]) ** 2
                    for channel in range(3)
                ),
            )
            output.append(nearest)

            error = tuple(
                current[channel] - nearest[channel]
                for channel in range(3)
            )
            for dx, dy in offsets:
                target_x = x + dx
                target_y = y + dy
                if 0 <= target_x < width and 0 <= target_y < height:
                    target = working[target_y * width + target_x]
                    for channel in range(3):
                        target[channel] += error[channel] / 8

    # The Waveshare example passes an RGB Pillow image to epd.getbuffer().
    result = Image.new("RGB", rgb_image.size)
    result.putdata(output)
    return result


logging.basicConfig(level=logging.DEBUG)
epd = None
initialized = False

try:
    logging.info("Initialize 9.7-inch E6 display")
    epd = epd9in7e.EPD()

    logging.info("Load six-color table")
    colors = load_act_colors(ACT_PATH)

    logging.info("Initialize and clear display")
    epd.init()
    initialized = True
    epd.Clear()

    logging.info("Load PNG and apply Atkinson dithering")
    with Image.open(PNG_PATH) as source:
        image = source.convert("RGB")

    if image.size != (epd.width, epd.height):
        logging.warning(
            "Resizing image from %s to %s",
            image.size,
            (epd.width, epd.height),
        )
        image = image.resize((epd.width, epd.height), LANCZOS)

    image = dither_image(image, colors)

    logging.info("Display image")
    epd.init()
    epd.display(epd.getbuffer(image))

except (IOError, OSError, ValueError) as e:
    logging.exception("Display failed: %s", e)

except KeyboardInterrupt:
    logging.info("Interrupted")

finally:
    if epd is not None:
        try:
            if initialized:
                logging.info("Go to sleep")
                epd.sleep()
        except (IOError, OSError, ValueError) as e:
            logging.exception("Could not put display to sleep: %s", e)
        finally:
            logging.info("Close display connection")
            epd.EPD_END()
