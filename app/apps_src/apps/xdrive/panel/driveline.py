# SPDX-License-Identifier: GPL-3.0-only
# static plan view of the axles, differentials and transfer case
from PIL import Image, ImageDraw, ImageFilter

from draw import BLUE, LIGHT, RED, label

STEEL = "#8493a3"
EDGE = "#495969"
DARK = "#111921"


def tire():
    wheel = Image.new("RGBA", (144, 328))
    draw = ImageDraw.Draw(wheel)
    draw.rounded_rectangle((1, 1, 142, 326), 28, "#0e1115", "#5a6776", 3)
    for x in range(8, 136):
        light = round(19 + 24 * (1 - abs(x-71)/64))
        draw.line((x, 20, x, 308), (light, light+4, light+9))
    for x in (24, 58, 84, 118):
        draw.line((x, 4, x, 323), "#090e15", 6)
        draw.line((x+4, 5, x+4, 322), "#3c4651", 2)
    for y in range(14, 304, 21):
        for x, end, dy in ((4, 23, 10), (28, 54, -6), (87, 113, 6), (120, 139, -10)):
            draw.line((x, y, end, y+dy), "#101419", 5)
            draw.line((x, y+3, end, y+3+dy), "#464e59", 2)
    return wheel


def axle(draw, y):
    for r, color in ((8, EDGE), (6, DARK), (2, STEEL)):
        draw.line((58, y, 262, y), color, r*4)
    for x in (58, 247):
        draw.rounded_rectangle((x, y-15, x+14, y+15), 3, DARK, EDGE)
        draw.line((x+6, y-14, x+6, y+14), LIGHT, 2)
    for x in (81, 225):
        draw.rectangle((x, y-6, x+14, y+6), DARK, STEEL)
        for i in range(3):
            draw.line((x+3+4*i, y-5, x+3+4*i, y+5), EDGE, 2)
    draw.rounded_rectangle((132, y-13, 188, y+13), 5, DARK, STEEL)
    draw.ellipse((140, y-20, 180, y+20), "#202d39", STEEL, 2)
    draw.ellipse((146, y-14, 174, y+14), DARK, EDGE)
    draw.ellipse((154, y-6, 166, y+6), "#4e7395", LIGHT)


def driveline():
    image = Image.new("RGBA", (320, 374))
    draw = ImageDraw.Draw(image)
    for x, color in zip((10, 48, 86), (LIGHT, BLUE, RED)):
        draw.polygon([(x+2, 6), (x+35, 6), (x+33, 11), (x, 11)], color)
    label(image, "FRONT", 135, 32, 15, 2)
    label(image, "REAR", 139, 359, 15, 2)
    draw.line((160, 39, 160, 340), "#324150", 1)
    for y in (80, 292):
        draw.ellipse((122, y-38, 198, y+38), outline="#233342")
    draw.rounded_rectangle((152, 86, 168, 291), 4, DARK, STEEL)
    draw.line((160, 90, 160, 288), "#5b7490", 3)
    for y in (113, 124, 211, 256):
        draw.rounded_rectangle((148, y, 172, y+7), 2, DARK, STEEL)
    for y in (80, 292):
        axle(draw, y)
    draw.polygon([(139, 143), (177, 143), (181, 154), (196, 170), (195, 188), (172, 201),
                  (147, 201), (133, 186), (133, 155)], "#152230", STEEL)
    draw.rounded_rectangle((141, 150, 171, 192), 6, DARK, EDGE)
    for y in range(156, 190, 6):
        draw.line((146, y, 166, y), STEEL, 2)
    draw.ellipse((175, 167, 191, 183), DARK, LIGHT)
    draw.line((146, 145, 171, 145), LIGHT, 2)
    wheel = tire().resize((36, 82), Image.Resampling.LANCZOS)
    for x in (22, 262):
        for y in (39, 251):
            image.alpha_composite(wheel, (x, y))
    glow = image.filter(ImageFilter.GaussianBlur(14))
    return Image.alpha_composite(glow, image)
