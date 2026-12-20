# SPDX-License-Identifier: GPL-3.0-only
# fixed-size tiles and PNG framing for the standalone renderers
from pathlib import Path
import struct
import sys
import zlib

from PIL import ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "platform/sport-page/panel"))
from draw import GRAY, LIGHT, WHITE, font, glyphs, track


def label(image, text, x, y, size, color=WHITE, align=0):
    face = font(size)
    left, top, right, bottom = face.getbbox(text)
    origin = round(x - left - align * (right - left)), round(y - (top + bottom) / 2)
    ImageDraw.Draw(image).text(origin, text, color, font=face)


def digit(index, size):
    return list(glyphs(*size))[index]


def strip(width, height, count, tilt, on):
    tiles = track([LIGHT] * count, width, height, tilt, 2)
    return list(tiles)[-1] if on else next(tiles)


def header(width, height):
    chunk = struct.pack(">4sIIBBBBB", b"IHDR", width, height, 8, 6, 0, 0, 0)
    return bytes.fromhex("89504e470d0a1a0a0000000d") + chunk + struct.pack(">I", zlib.crc32(chunk))
