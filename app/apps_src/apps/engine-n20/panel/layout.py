# SPDX-License-Identifier: GPL-3.0-only
# the Engine N20 panel: a drawn frame with captions, four cylinder marks, and iDrive labels for the readings
from pathlib import Path
import io
import xml.etree.ElementTree as ET

from PIL import Image, ImageDraw

from draw import label, WHITE, GRAY, LIGHT, RED
from first_start_notice import with_notice
from sport_panel import Panel as SportPanel
from unit_settings import add_settings
import split_screen

AMBER, LINE = "#ffb65b", "#30404e"
FRAME, SPLIT_FRAME, MARK = 56000, 56001, 56010
FRAME_MODEL, MARK_MODEL, TEXT_MODEL = 31, 32, 200
# the cylinder table on the left stays in split screen, the camshaft and mixture column on the right does not
COLUMNS = (150, 230, 310, 390)
CYLINDER_WIDTH = 76
MISFIRE_Y, IGNITION_Y, STATUS_Y = 92, 152, 214
FUEL_Y = (278, 326)
RIGHT_X, ACTUAL_X, TARGET_X = 506, 728, 866
ROWS_Y = (62, 122, 182)
LABEL_HEIGHT = 40
# engine.hpp: misfires 0..3, ignition 4..7, VANOS intake 8, 9, exhaust 10, 11, valve lift 12, 13,
# mixture 14, lambda controller 15, the status line 16
TEXTS = 17


def cylinders(image):
    draw = ImageDraw.Draw(image)
    label(image, "CYLINDER", 20, 34, 20, 2, GRAY)
    for i, x in enumerate(COLUMNS):
        label(image, str(i + 1), x + 4, 34, 24, 0, WHITE)
    label(image, "MISFIRES", 20, MISFIRE_Y + 28, 20, 2, GRAY)
    label(image, "IGNITION °", 20, IGNITION_Y + 28, 20, 2, GRAY)
    for y in (MISFIRE_Y - 8, IGNITION_Y - 8, STATUS_Y - 8):
        draw.line((20, y, 470, y), LINE)
    label(image, "MIXTURE ADAPTATION %", 20, FUEL_Y[0] + 28, 18, 1, GRAY)
    label(image, "LAMBDA CONTROL %", 20, FUEL_Y[1] + 28, 18, 1, GRAY)
    draw.line((20, FUEL_Y[0] - 8, 470, FUEL_Y[0] - 8), LINE)


def backdrop(split):
    image = Image.new("RGBA", (split_screen.WIDTH - 10 if split else 1016, 366))
    cylinders(image)
    if split:
        return image
    draw = ImageDraw.Draw(image)
    draw.line((488, 14, 488, 352), LINE)
    label(image, "ACTUAL", ACTUAL_X, 34, 20, 2, GRAY)
    label(image, "TARGET", TARGET_X, 34, 20, 2, GRAY)
    for y, title in zip(ROWS_Y, ("VANOS INTAKE °", "VANOS EXHAUST °", "VALVE LIFT mm")):
        label(image, title, RIGHT_X, y + 28, 20, 2, GRAY)
        draw.line((RIGHT_X, y - 8, 1006, y - 8), LINE)
    draw.line((RIGHT_X, 46, RIGHT_X + 60, 46), LIGHT, 3)
    return image


def marks():
    for color in (None, AMBER, RED):
        image = Image.new("RGBA", (CYLINDER_WIDTH - 16, 6))
        if color:
            ImageDraw.Draw(image).rounded_rectangle((0, 0, CYLINDER_WIDTH - 17, 5), 2, color)
        yield image


# where each label of engine.hpp goes: x, y, width, and whether split screen keeps it
def places():
    for x in COLUMNS:
        yield x, MISFIRE_Y, CYLINDER_WIDTH, True
    for x in COLUMNS:
        yield x, IGNITION_Y, CYLINDER_WIDTH, True
    for y in ROWS_Y:
        yield ACTUAL_X, y, 130, False
        yield TARGET_X, y, 130, False
    yield 330, FUEL_Y[0], 140, True
    yield 330, FUEL_Y[1], 140, True
    yield 20, STATUS_Y, 450, True


class Panel(SportPanel):
    def __init__(self):
        super().__init__(Path(__file__).resolve().parents[1] / "page/template.xml")

    def labels(self):
        models = self.tree.find(".//models")
        for i, (x, y, w, split) in enumerate(places()):
            ET.SubElement(models, "raDataModel", id=str(TEXT_MODEL + i))
            widget = ET.SubElement(self.items, "label", id=str(1000 + i), model=str(TEXT_MODEL + i))
            props = ET.SubElement(widget, "properties")
            for key, value in ((1, "true"), (2, "false"), (3, "true"), (9, w), (10, LABEL_HEIGHT)):
                ET.SubElement(props, "property", id=str(key), value=str(value))
            split_screen.position(props, 20, x + 4, x + 4 if split else split_screen.HIDDEN)
            split_screen.position(props, 21, y + 8, y + 8)

    def generate(self, target):
        self.add(FRAME, [backdrop(False)])
        self.add(SPLIT_FRAME, [backdrop(True)])
        self.add(MARK, marks())
        self.place(FRAME_MODEL, FRAME, 0, 0)
        for i, x in enumerate(COLUMNS):
            self.place(MARK_MODEL + i, MARK, x, 46)
        self.split = True
        self.place(FRAME_MODEL + 100, SPLIT_FRAME, 0, 0)
        for i, x in enumerate(COLUMNS):
            self.move([MARK_MODEL + i], 0, 0)
        return self.save(target)

    # the images, then the labels over them
    def save(self, target):
        self.widgets()
        self.labels()
        add_settings(self.tree.getroot())
        target.write_bytes(with_notice(self.tree.getroot()))
        for index, image in self.images.items():
            stream = io.BytesIO()
            image.save(stream, "PNG", optimize=True)
            yield index, stream.getvalue()
