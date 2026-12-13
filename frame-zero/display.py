#!/usr/bin/python
# -*- coding:utf-8 -*-
import logging
import os
import sys
import time

from PIL import Image, ImageDraw, ImageFont

picdir = os.path.join(
    os.path.dirname(os.path.dirname(os.path.realpath(__file__))), "pic"
)
libdir = os.path.join(
    os.path.dirname(os.path.dirname(os.path.realpath(__file__))), "lib"
)
if os.path.exists(libdir):
    sys.path.append(libdir)

from waveshare_epd import epd9in7e

logging.basicConfig(level=logging.DEBUG)

try:
    logging.info("epd9in7e Display")
    epd = epd9in7e.EPD()

    logging.info("init and Clear")
    epd.init()
    epd.Clear()

    font24 = ImageFont.truetype(os.path.join(picdir, "Font.ttc"), 24)
    font40 = ImageFont.truetype(os.path.join(picdir, "Font.ttc"), 40)

    # Read BMP file
    logging.info("read bmp file")
    epd.init()
    Himage = Image.open(os.path.join(picdir, "9.7.bmp")).convert("RGB")
    if Himage.size != (epd.width, epd.height):
        Himage = Himage.resize((epd.width, epd.height))
    epd.display(epd.getbuffer(Himage))
    time.sleep(3)

    
    logging.info("Clear...")
    epd.init()
    epd.Clear()

    logging.info("Goto Sleep...")
    epd.sleep()

    logging.info("close 5V, Module enters 0 power consumption ...")
    epd.EPD_END()

except IOError as e:
    logging.info(e)

except KeyboardInterrupt:
    logging.info("ctrl + c:")
    epd9in7e.epdconfig.module_exit(cleanup=True)
    exit()
