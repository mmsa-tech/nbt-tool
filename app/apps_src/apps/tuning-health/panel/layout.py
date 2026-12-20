# SPDX-License-Identifier: GPL-3.0-only
# installed Health glyphs, levels, target positions and captions
from pathlib import Path
import re

from PIL import Image, ImageDraw
from draw import BLUE, LIGHT, RED, WHITE, font, frame, label, split_frame, spread, track
from sport_panel import Panel as SportPanel

ROWS = (("BOOST", ("0.00", "1.00", "2.00")), ("RAIL PRESSURE", ("0", "100", "200")),
        ("LAMBDA", ("0.60", "1.00", "1.40")))
SCALES = Path(__file__).resolve().parents[1] / "page/scales.inc"
TEMPS = re.findall(r'SCALE\(\w+, "([^"]+)", (\d+), (\d+), (\d+)\)', SCALES.read_text())
assert len(TEMPS) == 3
MODELS, CELLS = (32, 46, 58), (4, 3, 3)
PSI = ("0", "14.5", "29")


def fahrenheit(text):
    return str(round(int(text) * 1.8 + 32))


# psi and Fahrenheit relabel the boost and temperature scales; the bars keep their metric ranges
def backdrop(psi=False, hot=False):
    image = frame()
    label(image, "ACTUAL AGAINST TARGET", 146, 16, 20, 3)
    for i, (name, scale) in enumerate(ROWS):
        y = 44 + 112*i
        label(image, name, 18, y, 18, 3)
        if i != 2:
            label(image, "PSI" if psi and i == 0 else "BAR", 177, y+62, 22, 2)
        label(image, "TARGET", 275, y+6, 18, 2)
        label(image, "DIFF", 578, y+6, 18, 2)
        spread(image, PSI if psi and i == 0 else scale, 275, 696, y+68, 15, 1, False)
    for i, (name, *scale) in enumerate(TEMPS):
        y = 72 + 116*i
        label(image, name, 763, y, 18, 3)
        label(image, "\u00b0F" if hot else "\u00b0C", 1005, y, 20)
        spread(image, [fahrenheit(t) for t in scale] if hot else scale, 763, 1020, y+46, 14, 0)
    return image


def split_backdrop(psi=False):
    image = split_frame()
    label(image, "ACTUAL AGAINST TARGET", 146, 16, 20, 3)
    for i, (name, scale) in enumerate(ROWS):
        y = 90 + 114*i
        label(image, name, 18, y-2, 20, 3)
        if i != 2:
            label(image, "PSI" if psi and i == 0 else "BAR", 438, y, 20, 2)
        label(image, "TARGET", 514, y-2, 18, 2)
        spread(image, PSI if psi and i == 0 else scale, 18, 662, y+48, 15, 1, False)
    return image


def glyphs(pitch, size, color):
    face = font(size, "Bold")
    for char in "0123456789\u2212 +n/a" + "0123456789":
        image = Image.new("RGBA", (pitch+pitch//2, size+4))
        draw = ImageDraw.Draw(image)
        draw.text((pitch//2, size-4), char, color, font=face, anchor="ms")
        yield image


def numerals(pitch, size, color):
    for i, image in enumerate(glyphs(pitch, size, color)):
        if i >= 16:
            ImageDraw.Draw(image).text((pitch+pitch//6, size-4), ".", color, font=font(size, "Bold"), anchor="ms")
        yield image


def markers(span):
    for k in range(-1, 101):
        image = Image.new("RGBA", (span+13, 34))
        if k >= 0:
            x = 6 + round(span*k/100)
            ImageDraw.Draw(image).polygon([(x+3, 0), (x+5, 0), (x-3, 33), (x-5, 33)], WHITE)
        yield image


def messages():
    for text, color in (("", WHITE), ("ON TARGET", LIGHT), ("OUT OF TOLERANCE", RED)):
        image = Image.new("RGBA", (250, 26))
        label(image, text, 250-font(20).getlength(text)-3*len(text), 20, 20, 3, color)
        yield image
    for text in ("", "max"):
        image = Image.new("RGBA", (45, 24))
        label(image, text, 0, 20, 18, 1, LIGHT)
        yield image


class Panel(SportPanel):
    def __init__(self):
        super().__init__(Path(__file__).resolve().parents[1] / "page/template.xml")

    def cells(self, model, base, count, right, y, pitch, decimal):
        for i in range(count):
            x = right - (i+1)*pitch - (pitch//3 if decimal and i >= 2 else 0)
            self.place(model+i, base + (10 if i == 0 else 11), x, y)

    # the differences and the temperatures have no room there
    def beside_split_screen(self):
        self.split = True
        self.add(55373, [split_backdrop()])
        self.place(90, 55373, 0, 0)
        self.add(55374, track([BLUE]*15 + ["#2f8ae0"]*15, 648, 22, 5, 3))
        self.add(55405, track([RED]*30, 648, 22, 5, 3))
        self.add(55436, markers(644))
        for i, (m, n) in enumerate(zip(MODELS, CELLS)):
            self.move(range(m, m+n), 264, 2*i-16)
            self.move(range(m+n, m+2*n), 260, 2*i+36)
            self.place(84+i, 55374, 16, 100+114*i)
            self.place(87+i, 55436, 12, 94+114*i)
        self.move([82], -37, 0)
        self.move([83], 219, 12)

    def generate(self, target):
        self.add(55000, [backdrop()])
        self.place(31, 55000, 0, 0)
        self.add(55001, numerals(34, 72, WHITE))
        self.add(55027, numerals(12, 24, WHITE))
        self.add(55053, numerals(12, 24, RED))
        self.add(55079, numerals(28, 60, WHITE))
        self.add(55105, track([BLUE]*15 + ["#2f8ae0"]*15, 426, 22, 5, 3))
        self.add(55136, track([RED]*30, 426, 22, 5, 3))
        self.add(55167, markers(421))
        for i, color in enumerate((BLUE, LIGHT, RED)):
            self.add(55269+33*i, track([color]*32, 257, 14, 0, 2))
        self.add(55368, messages())
        for i in range(3):
            y, m, n = 44 + 112*i, MODELS[i], CELLS[i]
            self.cells(m, 55001, n, 166, y-6, 34, i != 1)
            self.cells(m+n, 55027, n, 402, y-14, 12, i != 1)
            self.cells(m+2*n, 55027, 4, 696, y-14, 12, i != 1)
            self.place(m+2*n+4, 55105, 273, y+19)
            self.place(m+2*n+5, 55167, 269, y+13)
            self.cells(70+4*i, 55079, 3, 1001, 16+116*i, 28, False)
            self.place(73+4*i, 55269, 763, 89+116*i)
        self.place(82, 55368, 449, 0)
        self.place(83, 55371, 409, 30)
        self.beside_split_screen()
        # page/models.hpp: psi, Fahrenheit, both; then split screen in psi
        self.add(55600, [backdrop(True), backdrop(False, True), backdrop(True, True), split_backdrop(True)])
        return self.save(target)
