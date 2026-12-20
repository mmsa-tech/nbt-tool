# SPDX-License-Identifier: GPL-3.0-only
# the Acceleration images and their model positions
from pathlib import Path

from PIL import Image, ImageDraw
from draw import frame, font, glyphs, label, split_frame, spread, track, OFF, WHITE, GRAY, SCALE, LIGHT, RED
from sport_panel import Panel as SportPanel

INTERVALS = ("0–100", "100–200", "80–120")
# imperial: the same three result slots, the last one the quarter mile
IMPERIAL = ("0–60", "60–130", "¼ MILE")
AXES = {"KM/H": ((0, 25), (100, 25), (80, 10)), "MPH": ((0, 15), (60, 17.5), (0, 40))}
STATUS = (("WAITING", GRAY), ("READY", GRAY), ("RUNNING", LIGHT),
          ("DONE", WHITE), ("DONE · NEW BEST", WHITE), ("ABORTED", RED))


def backdrop(unit="KM/H"):
    image = frame()
    label(image, unit, 646, 117, 20, 2)
    label(image, "SPEED TRACE", 18, 228, 15, 3)
    for text, x in (("LAST", 878), ("BEST", 971)):
        label(image, text, x, 38, 16, 3)
    label(image, unit + " · SECONDS", 763, 362, 14, 2, SCALE)
    for line in [(18, 334, 693, 334)] + [(763, y, 1020, y) for y in range(52, 341, 96)]:
        ImageDraw.Draw(image).line(line, (255, 255, 255, 36))
    return image


def split_backdrop(unit="KM/H"):
    image = split_frame()
    first = "0–60" if unit == "MPH" else "0–100"
    label(image, f"{first} {unit}", 142, 21, 20, 3)
    label(image, unit, 620, 114, 20, 2)
    spread(image, speeds(AXES[unit][0], unit), 18, 662, 172, 15, 1, False)
    for text, right in (("LAST", 480), ("BEST", 662)):
        label(image, text, right - font(16).getlength(text) - 9, 214, 16, 3)
    label(image, first, 18, 266, 26, 3, WHITE)
    return image


# five evenly spaced speeds from start in steps, the last with its unit
def speeds(scale, unit):
    start, step = scale
    return [f"{start+i*step:g}" for i in range(4)] + [f"{start+4*step:g} {unit}"]


def caption(text, color, width, spacing=3, right=False):
    image = Image.new("RGBA", (width, 26))
    x = width - font(20).getlength(text) - spacing*len(text) if right else 0
    label(image, text, x, 21, 20, spacing, color)
    return image


def fractions():
    for digit in "0123456789 ":
        image = Image.new("RGBA", (115, 118))
        if digit != " ":
            ImageDraw.Draw(image).text((0, 114), "."+digit, WHITE, font=font(118, "Bold"), anchor="ls")
            label(image, "S", 91, 114, 22, 2)
        yield image


def axis(texts):
    image = Image.new("RGBA", (676, 22))
    spread(image, texts, 0, 676, 16, 15, 1, False)
    return image


def columns():
    for color in (OFF, "#2f8ae0", LIGHT):
        for height in ([3] if color == OFF else range(6, 97, 6)):
            image = Image.new("RGBA", (24, 96))
            ImageDraw.Draw(image).rectangle((0, 96-height, 23, 95), color)
            yield image


def seconds(color):
    face = font(46, "Bold")
    for value in range(122):
        image = Image.new("RGBA", (66, 46))
        if value < 121:
            ImageDraw.Draw(image).text((65, 42), str(value), color, font=face, anchor="rs")
        yield image.resize((55, 46))
    for value in range(11):
        image = Image.new("RGBA", (36, 46))
        x, text, anchor = (0, f".{value}", "ls") if value < 10 else (35, "\u2212", "rs")
        ImageDraw.Draw(image).text((x, 42), text, color, font=face, anchor=anchor)
        yield image.resize((30, 46))


def results(panel):
    panel.add(55705, (caption(t, c, 76, 1) for t in INTERVALS for c in (GRAY, WHITE)))
    panel.add(55988, (caption(t, c, 76, 1) for t in IMPERIAL for c in (GRAY, WHITE)))
    panel.add(55711, seconds(WHITE))
    panel.add(55844, seconds(LIGHT))
    for i in range(3):
        y = 114 + 96*i
        panel.place(237+i, 55705+2*i+int(i == 0), 763, y-21)
        for j, base in enumerate((55711, 55844)):
            model = 240+4*i+2*j
            panel.place(model, base+121, 844+90*j, y-42)
            panel.place(model+1, base+132, 899+90*j, y-42)


# the images the page shows instead when the units are imperial
def imperial(panel):
    panel.add(55980, [backdrop("MPH"), split_backdrop("MPH")])
    panel.add(55982, (caption(t if "MILE" in t else t+" MPH", GRAY, 200) for t in IMPERIAL))
    panel.add(55985, (axis(speeds(scale, "MPH")) for scale in AXES["MPH"]))


def elapsed(panel, model):
    for i in range(2):
        panel.place(model+i, 55012 if i else 55001, 18+i*56, 0)
        panel.place(model+2+i, 55621 if i else 55611, 74+i*56, 0)


def generate(panel):
    # the whole-second digits and the speed digits match the Boost page
    panel.add(55001, glyphs(56, 118))
    panel.add(55017, glyphs(30, 64))
    panel.add(55600, [backdrop()])
    panel.place(200, 55600, 0, 0)
    panel.add(55602, (caption(t+" KM/H", GRAY, 200) for t in INTERVALS))
    imperial(panel)
    panel.place(201, 55602, 142, 0)
    panel.add(55605, (caption(t, c, 230, right=True) for t, c in STATUS))
    panel.place(202, 55605, 464, 0)
    panel.add(55611, fractions())
    elapsed(panel, 203)
    for i in range(3):
        panel.place(207+i, 55028 if i else 55027, 608-i*30, 57)
    panel.add(55622, track([WHITE]*34+[LIGHT]*6, 683, 34, 8, 3))
    panel.place(210, 55622, 14, 136)
    panel.add(55663, (axis(speeds(scale, "KM/H")) for scale in AXES["KM/H"]))
    panel.place(211, 55663, 18, 177)
    panel.add(55666, (axis(["0", f"{s/2:g}", f"{s} S"]) for s in (5, 10, 20, 30, 60, 120)))
    panel.place(212, 55666, 18, 340)
    panel.add(55672, columns())
    for i in range(24):
        panel.place(213+i, 55672, 18+round(i*652/23), 238)
    results(panel)


# 0–100 stays in front there, whichever run the full layout shows
def beside_split_screen(panel):
    panel.split = True
    panel.add(55100, [split_backdrop()])
    panel.place(258, 55100, 0, 0)
    elapsed(panel, 252)
    panel.place(256, 55605, 435, 0)
    panel.move(range(207, 210), -26, -3)
    panel.add(55101, track([WHITE]*34+[LIGHT]*6, 648, 30, 8, 3))
    panel.place(257, 55101, 14, 124)
    for i, dy in enumerate((152, 128)):
        panel.move([240+4*i, 241+4*i], -449, dy)
        panel.move([242+4*i, 243+4*i], -357, dy)
    panel.move([238], -745, 128)


class Panel(SportPanel):
    def __init__(self):
        super().__init__(Path(__file__).resolve().parents[1] / "page/template.xml")
        generate(self)
        beside_split_screen(self)

    def generate(self, target):
        return self.save(target)
