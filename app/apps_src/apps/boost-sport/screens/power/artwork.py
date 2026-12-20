# SPDX-License-Identifier: GPL-3.0-only
# pack the chart background and reusable Sport artwork for the C renderer
from pathlib import Path
import sys
import zlib

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from screen_art import GRAY, WHITE, digit, header, label, strip


WIDTH, HEIGHT = 1024, 374
LEFT, RIGHT, TOP, BOTTOM = 55, 729, 32, 292
BAR_X, BAR_Y, BAR_TILT = 815, 103, 9
BAR_W, BAR_H = 191, 12
DIGIT_W, DIGIT_H = 32, 41
TEXT_W, TEXT_H = 10, 18
CHARACTERS = "0123456789-@N mPS"
BLUE, ORANGE = (78, 196, 255), (255, 170, 77)
GRID = (102, 120, 144, 71)


def background():
    image = Image.new("RGBA", (WIDTH, HEIGHT))
    draw = ImageDraw.Draw(image)
    for i in range(6):
        y = BOTTOM - (BOTTOM - TOP) * i // 5
        draw.line((LEFT, y, RIGHT, y), fill=GRID)
    draw.line((LEFT, TOP, LEFT, BOTTOM), fill=(132, 152, 175, 148))
    draw.line((RIGHT, TOP, RIGHT, BOTTOM), fill=(132, 152, 175, 148))
    draw.line((787, 11, 787, 353), fill=(132, 152, 175, 114))
    for y in (135, 243, 331):
        draw.line((815, y, 1006, y), fill=GRID)
    label(image, "Nm", 47, 13, 16, BLUE, 1)
    label(image, "PS", 738, 13, 16, ORANGE)
    label(image, "rpm", (LEFT + RIGHT) / 2, 326, 14, GRAY, .5)
    for title, unit, y in (("ENGINE SPEED", "rpm", 13), ("TORQUE", "Nm", 151), ("POWER", "PS", 254)):
        label(image, title, 815, y, 16, GRAY)
        label(image, unit, 969, y + 40, 20, WHITE)
    draw.line((55, 347, 75, 347), fill=BLUE, width=2)
    draw.line((153, 347, 173, 347), fill=ORANGE, width=2)
    label(image, "Torque", 82, 347, 15, GRAY)
    label(image, "Power", 180, 347, 15, GRAY)
    return image


def caption(text, width, height, size, color):
    image = Image.new("RGBA", (width, height))
    label(image, text, width / 2, height / 2, size, color, .5)
    return image


def generate(folder):
    line = WIDTH * 4
    raw = background().tobytes()
    pixels = bytearray(b"".join(b"\0" + raw[i:i + line] for i in range(0, len(raw), line)))
    header_len = len(pixels)
    definitions = {}

    def add(name, images):
        definitions[name] = len(pixels)
        for image in images:
            pixels.extend(image.tobytes())

    add("DIGITS", (digit(i, (DIGIT_W, DIGIT_H)) for i in range(12)))
    add("TEXT", (caption(c, TEXT_W, TEXT_H, 15, GRAY) for c in CHARACTERS))
    add("BARS", (strip(BAR_W, BAR_H, 25, BAR_TILT, on) for on in (False, True)))
    add("STATUS", (caption(s, 191, 24, 16, c) for s, c in
                   (("Ready", GRAY), ("Recording pull", (95, 255, 138)), ("Pull complete", WHITE))))
    add("HINT", (caption("Accelerate in one gear", 320, 26, 19, GRAY),))
    add("BEST_LABEL", (caption("Best", 43, 22, 15, GRAY),))
    add("PEAK_LABEL", (caption("Peak", 35, 18, 15, GRAY),))
    stream = zlib.compress(pixels, 9)
    (folder / "art.bin").write_bytes(stream)
    lines = ["// SPDX-License-Identifier: GPL-3.0-only", "// generated chart dimensions and artwork offsets"]
    names = ("LEFT", "RIGHT", "TOP", "BOTTOM", "BAR_X", "BAR_Y", "BAR_TILT", "BAR_W", "BAR_H",
             "DIGIT_W", "DIGIT_H", "TEXT_W", "TEXT_H")
    lines.extend("#define %s %d" % (name, globals()[name]) for name in names)
    lines.extend("#define %s %d" % item for item in definitions.items())
    lines.extend([f"#define ROW_BYTES {line + 1}", f"#define IMAGE_BYTES {header_len}",
                  f"#define ART_BYTES {len(stream)}", f"#define PIXEL_BYTES {len(pixels)}",
                  f'#define CHARACTERS "{CHARACTERS}"', "#ifdef POWER_ENCODER",
                  "extern const unsigned char sport_power_art[ART_BYTES];",
                  "static const unsigned char png_header[33] = {"])
    png = header(WIDTH, HEIGHT)
    lines.extend("    " + ", ".join(map(str, png[i:i + 12])) + "," for i in range(0, len(png), 12))
    lines.extend(["};", "#endif"])
    (folder / "power_art.h").write_text("\n".join(lines) + "\n", encoding="ascii")
