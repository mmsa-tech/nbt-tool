# SPDX-License-Identifier: GPL-3.0-only
# the Temperatures backdrop, status labels, segmented tracks and digit positions
from pathlib import Path

from PIL import Image, ImageDraw

from draw import frame, font, glyphs, label, split_frame, spread, track, WHITE, LIGHT, RED
from sport_panel import Panel as SportPanel

ROWS = (("COOLANT", 118), ("OIL", 151), ("GEARBOX", 121))
STATES = (("", WHITE), ("WARMING", WHITE), ("READY", LIGHT), ("TOO HOT", RED))
# axis labels of the temperature bars and the charge air bar
SCALES = {"°C": (["40", "70", "100", "130", "160"], ["0", "30", "60", "90"]),
          "°F": (["104", "158", "212", "266", "320"], ["32", "86", "140", "194"])}


def backdrop(unit="°C"):
    bars, air = SCALES[unit]
    image = frame()
    label(image, "ENGINE AND GEARBOX", 142, 17, 20, 3)
    for i, (name, _) in enumerate(ROWS):
        y = 66 + 111*i
        label(image, name, 18, y, 20, 3)
        label(image, unit, 674, y, 20)
        spread(image, bars, 18, 694, y+52, 15, 1)
    label(image, "WARM AFTER", 763, 73, 18, 3)
    label(image, "MIN", 989, 73, 20)
    label(image, "CHARGE AIR", 763, 189, 18, 3)
    label(image, unit, 1003, 189, 20)
    spread(image, air, 763, 1020, 237, 15, 1)
    label(image, "ENGINE", 763, 283, 18, 3)
    return image


def split_backdrop(unit="°C"):
    image = split_frame()
    label(image, "ENGINE AND GEARBOX", 142, 17, 20, 3)
    for i, (name, _) in enumerate(ROWS):
        label(image, name, 18, 74+90*i, 20, 3)
        label(image, unit, 640, 74+90*i, 20)
    spread(image, SCALES[unit][0], 18, 662, 308, 15, 1)
    label(image, "CHARGE AIR", 18, 360, 18, 3)
    label(image, unit, 256, 360, 20)
    label(image, "ENGINE", 340, 360, 18, 3)
    return image


def caption(text, color, large=False):
    image = Image.new("RGBA", (256, 50) if large else (110, 24))
    if large:
        ImageDraw.Draw(image).text((0, 44), text or "−", color, font=font(44, "Bold"), anchor="ls")
    else:
        label(image, text, 0, 20, 17, 2, color)
    return image


def symbols(chars, width, size, color=WHITE):
    for char in chars:
        image = Image.new("RGBA", (width, size))
        ImageDraw.Draw(image).text((width//2, size-4), char, color, font=font(size, "Bold"), anchor="ms")
        yield image


def digits(panel, model, base, right, y, width, count=3):
    for i in range(count):
        panel.place(model+i, base+(11 if i else 10), right-(i+1)*width, y)


def segments(red):
    return ["#2f8ae0" if c < 79 else WHITE if c < red else RED for c in range(40, 160, 3)]


def rows(panel):
    for i, (_, red) in enumerate(ROWS):
        y = 66 + 111*i
        model, base = 201+5*i, 55045+41*i
        digits(panel, model, 55001, 669, y-60, 30)
        panel.place(model+3, 55037, (131, 76, 133)[i], y-20)
        colors = segments(red)
        panel.add(base, track(colors, 682, 22, 6, 3, colors.index(RED)))
        panel.place(model+4, base, 15, y+13)


def details(panel):
    panel.add(55199, symbols("0123456789− :", 22, 46))
    digits(panel, 221, 55199, 983, 31, 22, 5)
    panel.add(55212, symbols("0123456789− +.", 10, 19))
    panel.add(55226, (caption(t, WHITE) for t in ("°C/MIN", "")))
    for i in range(5):
        panel.place(226+i, 55223, 229+i*10, 273)
    panel.place(231, 55227, 286, 268)


# the warm-up time and the oil trend have no room there
def beside_split_screen(panel):
    panel.split = True
    panel.add(55228, [split_backdrop()])
    panel.place(235, 55228, 0, 0)
    for i, (_, red) in enumerate(ROWS):
        panel.move(range(201+5*i, 204+5*i), -35, 8-21*i)
        panel.move([204+5*i], 0, 8-21*i)
        panel.add(55229+41*i, track(segments(red), 650, 22, 6, 3, segments(red).index(RED)))
        panel.place(232+i, 55229+41*i, 15, 83+90*i)
    panel.move(range(216, 219), -748, 171)
    panel.move([220], -330, 28)


# the same page in Fahrenheit: backdrops with Fahrenheit scales and the trend unit
def fahrenheit(panel):
    panel.add(55352, [backdrop("°F"), split_backdrop("°F")])
    panel.add(55354, [caption("°F/MIN", WHITE)])


class Panel(SportPanel):
    def __init__(self):
        super().__init__(Path(__file__).resolve().parents[1] / "page/template.xml")

    def generate(self, target):
        self.add(55000, [backdrop()])
        self.place(200, 55000, 0, 0)
        self.add(55001, glyphs(30, 64))
        self.add(55013, glyphs(28, 60))
        self.add(55025, symbols("0123456789− ", 28, 60, RED))
        self.add(55037, (caption(t, c) for t, c in STATES))
        self.add(55041, (caption(t, WHITE if t == "READY" else c, True) for t, c in STATES))
        rows(self)
        digits(self, 216, 55013, 998, 133, 28)
        self.add(55168, track([WHITE]*22+[RED]*8, 257, 16, 4, 3, 22))
        self.place(219, 55168, 763, 204)
        self.place(220, 55041, 763, 288)
        details(self)
        beside_split_screen(self)
        fahrenheit(self)
        return self.save(target)
