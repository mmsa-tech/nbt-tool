# SPDX-License-Identifier: GPL-3.0-only
# generate the fault memory screens: drawn overview, unit and detail screens with ▲ ▼ buttons on the left,
# native confirmation and result screens for a clear
from pathlib import Path
import io
import sys
import xml.etree.ElementTree as ET

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools" / "build"))
import split_screen

TITLE = "Fault memory"
HOME, UNIT, CONFIRM, RESULT, DETAIL = 100, 110, 130, 132, 200
UP, DOWN = 481, 482
READ, SEARCH = 475, 479
OPEN_UNIT, OPEN_UNIT_COMBINED = 470, 471
OPEN_DETAIL, OPEN_DETAIL_COMBINED = 400, 420
CLEAR_ACTION = 480
# text models start here, clear of the first start notice's ids
TEXT_BASE = 30
UNIT_TITLE = "Control unit"
TEXTS = [TITLE, UNIT_TITLE, "Clear fault memory and freeze-frame data?", "This cannot be undone.",
         "A fault still present comes back.", "Cancel", "Clear now", "Back to unit",
         "Faults not listed here are cleared too.", "Fault"]
BOOL_PROPERTIES = {"enabled": "1", "selectable": "2", "visible": "3"}
# what a toolbar state of a drawn page carries, as the Sport pages have it
TOOLBAR_STATE = 13

# the drawn screens: a status line and six rows of 670 pixels, which fit split screen too;
# the full layout adds a column on the right
ROWS, ROW_TOP, ROW_STEP, ROW_WIDTH, ROW_HEIGHT = 6, 46, 54, 670, 50
PANEL_X, PANEL_WIDTH, PANEL_LINES = 702, 310, 6
DOT = 16
# slots of a drawn screen
STATUS = 0
BAR, MARK, NAME, VALUE = 1, 2, 3, 4          # + 4 * row
PANEL = 30                                     # 30..35: the right column
DIVIDER = 36
TOOLBAR = 40
# detail slots
DETAIL_LINES, DETAIL_LINE_COUNT = 1, 3          # 1..3: the description
DETAIL_STATUS = 5
BITS = 10                                      # mark 10 + 2 * bit, its name 11 + 2 * bit
BIT_COUNT = 5

# installed images
IMAGE_ROW, IMAGE_ROW_CHOSEN, IMAGE_NONE, IMAGE_RED, IMAGE_AMBER, IMAGE_BLUE, IMAGE_GRAY = 1, 2, 3, 4, 5, 6, 7
IMAGE_DIVIDER, IMAGE_ROW_EMPTY = 8, 9
ICON_UP, ICON_DOWN, ICON_OPEN, ICON_READ, ICON_SEARCH, ICON_CLEAR = 10, 11, 12, 13, 14, 15
ICON_MODEL = 60                                 # + icon - ICON_UP

WHITE, GRAY, LIGHT, RED, AMBER, LINE, FILL, MUTED = ("#f2f4f7", "#8f99a6", "#81c4ff", "#e7222e", "#ffb65b",
                                                     "#30404e", "#0e1a26", "#536675")


def component(state, slot):
    return 1000 + state * 64 + slot


def model(state, slot):
    return component(state, slot) + 10000


def element(parent, tag, **attrs):
    return ET.SubElement(parent, tag, {key: str(value) for key, value in attrs.items()})


def properties(node, **values):
    props = element(node, "properties")
    for name, value in values.items():
        element(props, "property", id=BOOL_PROPERTIES[name], value=str(value).lower())
    return props


def target(state):
    return 500 + state


def icon(kind):
    image = Image.new("RGBA", (48, 48))
    draw = ImageDraw.Draw(image)
    w = 4
    if kind == ICON_UP:
        draw.line((12, 30, 24, 18, 36, 30), WHITE, w, joint="curve")
    elif kind == ICON_DOWN:
        draw.line((12, 18, 24, 30, 36, 18), WHITE, w, joint="curve")
    elif kind == ICON_OPEN:
        draw.line((10, 24, 36, 24), WHITE, w)
        draw.line((26, 14, 36, 24, 26, 34), WHITE, w, joint="curve")
    elif kind == ICON_READ:
        draw.arc((10, 10, 38, 38), 40, 340, WHITE, w)
        draw.polygon(((40, 8), (40, 22), (27, 18)), WHITE)
    elif kind == ICON_SEARCH:
        draw.ellipse((9, 9, 31, 31), None, WHITE, w)
        draw.line((28, 28, 39, 39), WHITE, w + 1)
    elif kind == ICON_CLEAR:
        draw.line((11, 14, 37, 14), WHITE, w)
        draw.line((20, 9, 28, 9), WHITE, w)
        draw.line((14, 17, 16, 39, 32, 39, 34, 17), WHITE, w, joint="curve")
    return image


def images():
    rows = Image.new("RGBA", (ROW_WIDTH, ROW_HEIGHT))
    ImageDraw.Draw(rows).line((0, ROW_HEIGHT - 1, ROW_WIDTH, ROW_HEIGHT - 1), LINE)
    chosen = Image.new("RGBA", (ROW_WIDTH, ROW_HEIGHT))
    ImageDraw.Draw(chosen).rounded_rectangle((0, 0, ROW_WIDTH - 1, ROW_HEIGHT - 1), 4, FILL, LIGHT, 2)
    drawn = {IMAGE_ROW: rows, IMAGE_ROW_CHOSEN: chosen, IMAGE_NONE: Image.new("RGBA", (DOT, DOT))}
    for index, color in ((IMAGE_RED, RED), (IMAGE_AMBER, AMBER), (IMAGE_BLUE, LIGHT), (IMAGE_GRAY, MUTED)):
        dot = Image.new("RGBA", (DOT, DOT))
        ImageDraw.Draw(dot).ellipse((1, 1, DOT - 2, DOT - 2), color)
        drawn[index] = dot
    divider = Image.new("RGBA", (2, 360))
    ImageDraw.Draw(divider).line((0, 0, 0, 360), LINE, 2)
    drawn[IMAGE_DIVIDER] = divider
    drawn[IMAGE_ROW_EMPTY] = Image.new("RGBA", (ROW_WIDTH, ROW_HEIGHT))
    for kind in range(ICON_UP, ICON_CLEAR + 1):
        drawn[kind] = icon(kind)
    for index, image in sorted(drawn.items()):
        stream = io.BytesIO()
        image.save(stream, "PNG", optimize=True)
        yield index, stream.getvalue()


class Layout:
    def __init__(self):
        self.root = ET.Element("pluginApps")
        app = element(self.root, "pluginApp", applicationType="VehicleInformation", applicationWeight=207, text=TITLE)
        element(app, "entryButton", id=1, action=target(HOME), model=TEXT_BASE)
        self.actions = element(app, "actions")
        self.models = element(app, "models")
        for index in range(len(TEXTS)):
            element(self.models, "textIdModel", id=index + TEXT_BASE, textId=index + 1, preinst="false")
        for kind in range(ICON_UP, ICON_CLEAR + 1):
            element(self.models, "imageIdModel", id=ICON_MODEL + kind - ICON_UP, imageId=kind)
        for action in (READ, SEARCH, UP, DOWN):
            element(self.actions, "raAction", id=action)
        self.combined(OPEN_UNIT_COMBINED, OPEN_UNIT, 472, UNIT)
        self.combined(OPEN_DETAIL_COMBINED, OPEN_DETAIL, 440, DETAIL)
        self.events = element(app, "events")
        self.states = element(app, "hmiStates")

    def combined(self, combined, press, move, state):
        actions = element(element(self.actions, "combinedAction", id=combined), "actions")
        element(actions, "raAction", id=press)
        element(actions, "hmiAction", id=move, target=state)

    def state(self, state, title, parent=None, toolbar=False):
        element(self.actions, "hmiAction", id=target(state), target=state)
        element(self.events, "focusEvent", id=9000 + state, target=state)
        node = element(self.states, "toolbarHmiState" if toolbar else "hmiState", id=state,
                       textModel=TEXTS.index(title) + TEXT_BASE, text=title)
        if parent is not None:
            node.set("parentId", str(parent))
        if toolbar:
            element(element(node, "properties"), "property", id=24, value=TOOLBAR_STATE)
        return state, element(node, "components")

    # a drawn element: the same place in both layouts, or only in the full one
    def placed(self, screen, slot, tag, x, y, w, h, full_only=False, image=None):
        state, items = screen
        widget = element(items, tag, id=component(state, slot), model=model(state, slot))
        if tag == "image":
            element(self.models, "imageIdModel", id=model(state, slot), imageId=image)
        else:
            element(self.models, "raDataModel", id=model(state, slot))
        props = element(widget, "properties")
        for key, value in ((1, "true"), (2, "false"), (3, "true"), (9, w), (10, h)):
            element(props, "property", id=key, value=value)
        if tag == "image":
            element(props, "property", id=39, value=0)
        split_screen.position(props, 20, x, split_screen.HIDDEN if full_only else x)
        split_screen.position(props, 21, y, y)

    def toolbar(self, screen, buttons):
        state, _ = screen
        node = self.states.find(f"toolbarHmiState[@id='{state}']")
        bar = element(node, "toolbarComponents")
        for index, (kind, action) in enumerate(buttons):
            element(bar, "button", id=component(state, TOOLBAR + index), action=action,
                    imageModel=ICON_MODEL + kind - ICON_UP)

    # a status line, six rows of a mark and two texts, and the right column of the full layout
    def rows(self, screen, name_x, name_width, value_x, value_width):
        self.placed(screen, STATUS, "label", 8, 0, ROW_WIDTH - 8, 40)
        for row in range(ROWS):
            y = ROW_TOP + row * ROW_STEP
            self.placed(screen, BAR + 4 * row, "image", 0, y, ROW_WIDTH, ROW_HEIGHT, image=IMAGE_ROW)
            self.placed(screen, MARK + 4 * row, "image", 14, y + (ROW_HEIGHT - DOT) // 2, DOT, DOT, image=IMAGE_NONE)
            self.placed(screen, NAME + 4 * row, "label", name_x, y + 5, name_width, 40)
            self.placed(screen, VALUE + 4 * row, "label", value_x, y + 5, value_width, 40)
        self.placed(screen, DIVIDER, "image", PANEL_X - 14, 6, 2, 360, full_only=True, image=IMAGE_DIVIDER)
        for line in range(PANEL_LINES):
            self.placed(screen, PANEL + line, "label", PANEL_X, 4 + line * 56, PANEL_WIDTH, 40, full_only=True)

    def home(self):
        screen = self.state(HOME, TITLE, toolbar=True)
        self.rows(screen, 40, 472, 520, 145)
        self.toolbar(screen, ((ICON_UP, UP), (ICON_DOWN, DOWN), (ICON_OPEN, OPEN_UNIT_COMBINED), (ICON_READ, READ),
                              (ICON_SEARCH, SEARCH)))

    def unit(self):
        screen = self.state(UNIT, UNIT_TITLE, HOME, toolbar=True)
        # a fault row: its code, then the start of its description
        self.rows(screen, 40, 150, 196, ROW_WIDTH - 204)
        self.toolbar(screen, ((ICON_UP, UP), (ICON_DOWN, DOWN), (ICON_OPEN, OPEN_DETAIL_COMBINED), (ICON_READ, READ),
                              (ICON_CLEAR, target(CONFIRM))))

    def detail(self):
        # no parent: Back follows iDrive history to the unit screen
        screen = self.state(DETAIL, "Fault", toolbar=True)
        self.placed(screen, STATUS, "label", 8, 0, ROW_WIDTH, 40)
        for line in range(DETAIL_LINE_COUNT):
            self.placed(screen, DETAIL_LINES + line, "label", 8, 48 + line * 42, ROW_WIDTH, 40)
        self.placed(screen, DETAIL_STATUS, "label", 8, 182, ROW_WIDTH, 40)
        for bit in range(BIT_COUNT):
            x, y = 8 + (bit % 2) * 335, 230 + (bit // 2) * 44
            self.placed(screen, BITS + 2 * bit, "image", x, y + 12, DOT, DOT, image=IMAGE_NONE)
            self.placed(screen, BITS + 2 * bit + 1, "label", x + 26, y, 300, 40)
        self.toolbar(screen, ((ICON_UP, UP), (ICON_DOWN, DOWN)))

    def row(self, screen, slot, text="", action=None, hidden=False):
        state, rows = screen
        model_id = TEXTS.index(text) + TEXT_BASE if text else model(state, slot)
        if not text:
            element(self.models, "raDataModel", id=model_id)
        tag = "button" if action is not None else "label"
        widget = element(rows, tag, id=component(state, slot), model=model_id, text=text)
        if action is not None:
            widget.set("action", str(action))
        if hidden:
            properties(widget, enabled=False, visible=False, **({"selectable": False} if action is None else {}))
        elif action is None:
            properties(widget, selectable=False)

    def clear(self):
        screen = self.state(CONFIRM, UNIT_TITLE, UNIT)
        self.row(screen, 0, "Clear fault memory and freeze-frame data?")
        # the page writes the chosen unit's name here
        self.row(screen, 1)
        # the list shows pending and confirmed faults only; the clear takes every stored record
        self.row(screen, 2, "Faults not listed here are cleared too.")
        self.row(screen, 3, "This cannot be undone.")
        self.row(screen, 4, "A fault still present comes back.")
        self.row(screen, 5, "Cancel", target(UNIT))
        actions = element(element(self.actions, "combinedAction", id=490), "actions")
        element(actions, "raAction", id=CLEAR_ACTION)
        element(actions, "hmiAction", id=495, target=RESULT)
        self.row(screen, 6, "Clear now", 490)
        result = self.state(RESULT, UNIT_TITLE, UNIT)
        self.row(result, 0)
        self.row(result, 1, hidden=True)
        self.row(result, 2, "Back to unit", target(UNIT))


def write(output):
    layout = Layout()
    layout.home()
    layout.unit()
    layout.clear()
    layout.detail()
    from first_start_notice import add_notice
    add_notice(layout.root)
    header = '<?xml version="1.0" encoding="UTF-8"?>\n<!-- SPDX-License-Identifier: GPL-3.0-only -->\n'
    header += "<!-- fault memory screens -->\n"
    body = ET.tostring(layout.root, encoding="unicode").replace(" />", "/>")
    output.write_bytes((header + body + "\n").encode("utf-8"))


if __name__ == "__main__":
    write(Path(sys.argv[1]))
