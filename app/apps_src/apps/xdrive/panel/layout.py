# SPDX-License-Identifier: GPL-3.0-only
# the drivetrain illustration and the six independent readbacks in both iDrive layouts
from pathlib import Path

from PIL import Image, ImageDraw

from draw import font, label, WHITE, LIGHT, GRAY, RED
from driveline import driveline
from sport_panel import Panel as SportPanel

AMBER = "#ffb65b"
MUTED = "#536675"
LINE = "#30404e"
FUNCTION = (("No data", GRAY), ("ON", LIGHT), ("OFF", AMBER), ("Unknown", AMBER), ("Unsupported", AMBER))
TARGET = (("No data", GRAY), ("Apply target", WHITE), ("Open request", WHITE), ("Rear target", WHITE),
          ("Fallback", RED), ("Standby", GRAY), ("Starting", GRAY), ("Unknown", AMBER), ("Invalid", AMBER))
SOURCE = (("No data", GRAY), ("Normal", WHITE), ("Invalid", AMBER), ("Other", GRAY))
QUALITY = (("No data", GRAY), ("Valid", LIGHT), ("Temporary", WHITE), ("Unavailable", AMBER))
FIELDS = ((356, 44, 2), (356, 134, 2), (356, 224, 2), (21, 224, 2),
          (90, 304, 6), (308, 304, 6), (526, 304, 6))


def frame(unit="Nm"):
    image = Image.new("RGBA", (672, 374))
    draw = ImageDraw.Draw(image)
    draw.line((325, 14, 325, 265), LINE)
    draw.line((20, 286, 652, 286), MUTED)
    label(image, "FRONT TORQUE", 20, 34, 24, 3, WHITE)
    draw.line((20, 48, 295, 48), LINE)
    draw.line((20, 48, 82, 48), LIGHT, 3)
    face = font(36 if unit == "Nm" else 30, "Bold")
    assert 249 + face.getlength(unit) < 320
    label(image, unit, 249, 149, 36 if unit == "Nm" else 30, 0, LIGHT)
    label(image, "LMV estimate", 20, 180, 22, 1)
    label(image, "TORQUE QUALITY", 20, 214, 18, 2, GRAY)
    for y, title in ((34, "DSC / LMV FUNCTION"), (124, "LMV REQUEST"), (214, "SOURCE ECU STATUS")):
        label(image, title, 355, y, 20, 2, GRAY)
    for y in (95, 185):
        draw.line((355, y, 652, y), LINE)
    for x, name in ((20, "DSC"), (238, "LMV"), (456, "EGS")):
        label(image, name, x, 334, 23, 2, GRAY)
    for x, y, count in FIELDS[:4]:
        draw.rounded_rectangle((x-2, y, x+43, y+37), 4, "#111b24", LINE)
    return image


def labels(items, width, size):
    face = font(size, "Bold")
    for title, color in items:
        image = Image.new("RGBA", (width, 50))
        assert face.getlength(title) < width
        ImageDraw.Draw(image).text((0, 40), title, color, font=face, anchor="ls")
        yield image


def digits(chars, width, height, size, baseline, color):
    face = font(size, "Bold")
    for char in chars:
        image = Image.new("RGBA", (width, height))
        draw = ImageDraw.Draw(image)
        box = draw.textbbox((width//2, baseline), char, font=face, anchor="ms")
        draw.text((width//2, baseline), char, color, font=face, anchor="ms")
        if char != " ":
            assert box[0] >= -2 and box[1] >= 0 and box[2] <= width+2 and box[3] <= height
        yield image


class Panel(SportPanel):
    def __init__(self):
        super().__init__(Path(__file__).resolve().parents[1] / "page/template.xml")

    def generate(self, target):
        self.add(55000, [driveline(), frame()])
        self.place(200, 55000, 0, 0)
        self.place(201, 55001, 340, 0)
        for i, (base, items) in enumerate(((55002, FUNCTION), (55007, TARGET), (55016, SOURCE), (55020, QUALITY))):
            self.add(base, labels(items, 217 if i == 3 else 235, 36 if i == 3 else 40))
            x, y, _ = FIELDS[i]
            self.place(202+i, base, 340+x+59, y-7)
        self.add(55024, digits("0123456789ABCDEF-", 21, 40, 32, 30, WHITE))
        self.add(55041, digits("0123456789− ", 46, 99, 92, 91, WHITE))
        for i in range(5):
            self.place(206+i, 55052 if i < 2 else 55051, 348+i*46, 58)
        model = 211
        for x, y, count in FIELDS:
            for i in range(count):
                self.place(model, 55040, 340+x+21*i, y)
                model += 1
        # the readings panel with torque in pound-feet
        self.add(55053, [frame("lb-ft")])
        self.split = True
        self.move(range(201, model), -331, 0)
        return self.save(target)
