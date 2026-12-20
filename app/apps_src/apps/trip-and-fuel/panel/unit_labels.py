# SPDX-License-Identifier: GPL-3.0-only
# Trip and Fuel's unit captions and scale numbers, one image for each unit (page/models.hpp picks them)
from PIL import Image

from draw import font, label, spread, SCALE

# first image, its texts in page/models.hpp order, the image width
CAPTIONS = ((57000, ("L", "GAL"), 44), (57002, ("KM", "MI"), 30), (57004, ("L/100 KM", "MPG", "MPG", "KM/L"), 90),
            (57008, ("KM/H", "MPH"), 52), (57010, ("°C", "°F"), 21))
# the consumption bar runs from 0 to 20 l/100 km and the tank bar from 0 to 80 litres
ECONOMY = {282.481: "UK", 235.215: "US", 100: "KM/L"}
GALLON = (4.54609, 3.785411784)


def caption(text, width):
    image = Image.new("RGBA", (width, 25))
    assert font(20).getlength(text) <= width
    label(image, text, 0, 21, 20)
    return image


def even(texts, width):
    image = Image.new("RGBA", (width, 22))
    spread(image, texts, 0, width, 17, 15, 1, False)
    return image


# numbers under the bar where their values fall, the ends kept inside it
def marks(pairs, width):
    image = Image.new("RGBA", (width, 22))
    face = font(15)
    for fraction, text in pairs:
        size = face.getlength(text) + len(text) - 1
        label(image, text, min(max(0, fraction*width - size/2), width - size), 17, 15, 1, SCALE)
    return image


def economy_scales(width):
    yield even(["0", "5", "10", "15", "20+"], width)
    for factor in ECONOMY:
        yield marks([(l100/20, f"{factor/l100:.1f}".rstrip("0").rstrip(".") if factor == 100 else
                      str(round(factor/l100))) for l100 in (5, 10, 15, 20)], width)


def tank_scales(width):
    yield even(["0", "20", "40", "60", "80 L"], width)
    for gallon in GALLON:
        top = int(80 / gallon) // 5 * 5
        yield marks([(g*gallon/80, f"{g} GAL" if g == top else str(g)) for g in range(0, top+1, 5)], width)


def add(panel):
    for first, texts, width in CAPTIONS:
        panel.add(first, (caption(text, width) for text in texts))
    panel.add(57012, economy_scales(683))
    panel.add(57016, economy_scales(644))
    panel.add(57020, tank_scales(683))
    panel.add(57023, tank_scales(644))
    for model, image, x, baseline in ((72, 57000, 150, 187), (73, 57002, 676, 187), (74, 57004, 105, 346),
                                      (75, 57008, 340, 346), (76, 57002, 659, 346), (77, 57010, 1003, 78),
                                      (78, 57010, 1003, 310)):
        panel.place(model, image, x, baseline-21)
    panel.place(79, 57012, 18, 116)
    panel.place(80, 57020, 18, 225)


def add_split(panel):
    panel.place(81, 57016, 18, 116)
    panel.place(82, 57023, 18, 233)
    panel.move([72], 0, 8)
    panel.move([73], -42, 8)
    panel.move([74], 101, -6)
    panel.move([76], -25, -6)
