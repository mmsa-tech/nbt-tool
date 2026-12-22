# SPDX-License-Identifier: GPL-3.0-only
# generate the fault memory screens: drawn overview, unit and detail screens with ▲ ▼ buttons on the left,
# native confirmation and result screens for a clear
from pathlib import Path
import io
import sys
import xml.etree.ElementTree as ET

from PIL import Image, ImageDraw, ImageFont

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

# the drawn screens are 1016 pixels wide; with iDrive's split screen 680 are left, and what does not fit there has a
# narrow twin (SPLIT) or is left out (FULL)
WIDTH, SPLIT_WIDTH = 1016, 680
BOTH, FULL, SPLIT = 0, 1, 2
ROWS = 4
HOME_TOP, HOME_STEP, HOME_HEIGHT = 92, 70, 64
UNIT_TOP, UNIT_STEP, UNIT_HEIGHT = 46, 56, 50
DOT = 16
STRIPE_WIDTH = 6
BADGE_WIDTH, BADGE_HEIGHT = 112, 32
DIGIT_WIDTH, DIGIT_HEIGHT = 38, 66
TOOLBAR = 40
# slots every drawn screen has
MESSAGE = 0                                     # a line of its own when there is nothing else to show
# home: how many faults, then rows
COUNT, HEADLINE, SUBLINE = 1, 3, 4              # 1..2: the digits
ACTIVE_DOT, ACTIVE, STORED_DOT, STORED = 5, 6, 7, 8
# rows of home and unit: + 7 * row
ROW_FIRST, ROW_SLOTS = 10, 7
FRAME, FRAME_SPLIT, STRIPE, NAME, KIND, BADGE, VALUE = 0, 1, 2, 3, 4, 5, 6
# unit: its state, the whole text of the chosen fault in two lines, and the same for the split screen
STATE, TEXT, TEXT_SPLIT, RULE = 1, 2, 4, 6
TEXT_LINES = 2
# detail
UNIT_NAME, UNIT_KIND, LINES, LINES_SPLIT, CODE, CODE_BADGE, SURE_DOT, SURE = 1, 2, 3, 6, 10, 16, 17, 18
LINE_COUNT, CODE_DIGITS = 3, 6

# installed images
IMAGE_NONE, IMAGE_RED, IMAGE_AMBER, IMAGE_GREEN, IMAGE_GRAY = 1, 2, 3, 4, 5
STRIPE_RED, STRIPE_AMBER, STRIPE_GREEN, STRIPE_GRAY = 6, 7, 8, 9
BADGE_ACTIVE, BADGE_STORED = 20, 21
HOME_ROW, HOME_CHOSEN, UNIT_ROW, UNIT_CHOSEN = 22, 23, 24, 25      # + 4: the same for the split screen
IMAGE_RULE = 30
IMAGE_DIGIT = 40                                # 40..55: 0..F
ICON_UP, ICON_DOWN, ICON_OPEN, ICON_READ, ICON_SEARCH, ICON_CLEAR = 10, 11, 12, 13, 14, 15
ICON_MODEL = 60                                 # + icon - ICON_UP

WHITE, LIGHT, RED, AMBER, GREEN, MUTED = "#f2f4f7", "#81c4ff", "#ee3b42", "#ffb03b", "#53c98a", "#536675"
LINE, FILL, CHOSEN = "#30404e", "#0b151e", "#12283a"
FONT = ROOT / "platform/sport-page/panel/fonts/SairaCondensed-Bold.ttf"
SMOOTH = 4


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


def frame(width, height, fill, edge=None):
    image = Image.new("RGBA", (width * SMOOTH, height * SMOOTH))
    ImageDraw.Draw(image).rounded_rectangle((0, 0, width * SMOOTH - 1, height * SMOOTH - 1), 8 * SMOOTH, fill, edge,
                                            2 * SMOOTH if edge else 0)
    return image.resize((width, height), Image.LANCZOS)


def lettering(text, size, color, width, height, edge=None):
    image = Image.new("RGBA", (width * SMOOTH, height * SMOOTH))
    draw = ImageDraw.Draw(image)
    if edge:
        draw.rounded_rectangle((SMOOTH, SMOOTH, (width - 1) * SMOOTH, (height - 1) * SMOOTH), 6 * SMOOTH, None, edge,
                               2 * SMOOTH)
    draw.text((width * SMOOTH / 2, height * SMOOTH / 2), text, color, ImageFont.truetype(str(FONT), size * SMOOTH),
              anchor="mm")
    return image.resize((width, height), Image.LANCZOS)


def images():
    drawn = {IMAGE_NONE: Image.new("RGBA", (DOT, DOT))}
    for index, color in enumerate((RED, AMBER, GREEN, MUTED)):
        dot = Image.new("RGBA", (DOT * SMOOTH, DOT * SMOOTH))
        ImageDraw.Draw(dot).ellipse((SMOOTH, SMOOTH, (DOT - 1) * SMOOTH, (DOT - 1) * SMOOTH), color)
        drawn[IMAGE_RED + index] = dot.resize((DOT, DOT), Image.LANCZOS)
        drawn[STRIPE_RED + index] = Image.new("RGBA", (STRIPE_WIDTH, 40), color)
    for index, text, color in ((BADGE_ACTIVE, "ACTIVE", RED), (BADGE_STORED, "STORED", AMBER)):
        drawn[index] = lettering(text, 24, color, BADGE_WIDTH, BADGE_HEIGHT, color)
    for split, width in ((0, WIDTH), (4, SPLIT_WIDTH)):
        for index, height in ((HOME_ROW, HOME_HEIGHT), (UNIT_ROW, UNIT_HEIGHT)):
            drawn[index + split] = frame(width, height, FILL)
            drawn[index + 1 + split] = frame(width, height, CHOSEN, LIGHT)
    drawn[IMAGE_RULE] = Image.new("RGBA", (WIDTH, 2), LINE)
    for digit in range(16):
        drawn[IMAGE_DIGIT + digit] = lettering("%X" % digit, 78, WHITE, DIGIT_WIDTH, DIGIT_HEIGHT)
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

    # a drawn element: in both layouts, at its own place in the split one when it has one, or in only one of them
    def placed(self, screen, slot, tag, x, y, w, h, where=BOTH, split_x=None, image=IMAGE_NONE):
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
        split_screen.position(props, 20, split_screen.HIDDEN if where == SPLIT else x,
                              split_screen.HIDDEN if where == FULL else x if split_x is None else split_x)
        split_screen.position(props, 21, y, y)

    def toolbar(self, screen, buttons):
        state, _ = screen
        node = self.states.find(f"toolbarHmiState[@id='{state}']")
        bar = element(node, "toolbarComponents")
        for index, (kind, action) in enumerate(buttons):
            element(bar, "button", id=component(state, TOOLBAR + index), action=action,
                    imageModel=ICON_MODEL + kind - ICON_UP)

    # the frame, the colored stripe and the badge of a row; returns the slot its other parts count from and its top
    def drawn_row(self, screen, row, top, step, height, badge_x):
        slot, y = ROW_FIRST + ROW_SLOTS * row, top + step * row
        self.placed(screen, slot + FRAME, "image", 0, y, WIDTH, height, FULL)
        self.placed(screen, slot + FRAME_SPLIT, "image", 0, y, SPLIT_WIDTH, height, SPLIT)
        self.placed(screen, slot + STRIPE, "image", 8, y + (height - 40) // 2, STRIPE_WIDTH, 40)
        self.placed(screen, slot + BADGE, "image", badge_x, y + (height - BADGE_HEIGHT) // 2, BADGE_WIDTH,
                    BADGE_HEIGHT, FULL)
        return slot, y + (height - 40) // 2

    def home(self):
        screen = self.state(HOME, TITLE, toolbar=True)
        self.placed(screen, MESSAGE, "label", 8, 22, SPLIT_WIDTH - 16, 40)
        for digit in range(2):
            self.placed(screen, COUNT + digit, "image", 4 + digit * DIGIT_WIDTH, 8, DIGIT_WIDTH, DIGIT_HEIGHT)
        self.placed(screen, HEADLINE, "label", 96, 2, 520, 40)
        self.placed(screen, SUBLINE, "label", 96, 42, 560, 40)
        for dot, x in ((ACTIVE_DOT, 660), (STORED_DOT, 836)):
            self.placed(screen, dot, "image", x, 14, DOT, DOT, FULL)
            self.placed(screen, dot + 1, "label", x + 16, 2, 160, 40, FULL)
        for row in range(ROWS):
            slot, y = self.drawn_row(screen, row, HOME_TOP, HOME_STEP, HOME_HEIGHT, 736)
            self.placed(screen, slot + NAME, "label", 28, y, 402, 40)
            self.placed(screen, slot + KIND, "label", 430, y, 304, 40, FULL)
            self.placed(screen, slot + VALUE, "label", 848, y, 166, 40, split_x=508)
        self.toolbar(screen, ((ICON_UP, UP), (ICON_DOWN, DOWN), (ICON_OPEN, OPEN_UNIT_COMBINED), (ICON_READ, READ),
                              (ICON_SEARCH, SEARCH)))

    def unit(self):
        screen = self.state(UNIT, UNIT_TITLE, HOME, toolbar=True)
        self.placed(screen, MESSAGE, "label", 8, 0, SPLIT_WIDTH - 16, 40)
        self.placed(screen, STATE, "label", 690, 0, 320, 40, FULL)
        for row in range(ROWS):
            slot, y = self.drawn_row(screen, row, UNIT_TOP, UNIT_STEP, UNIT_HEIGHT, 894)
            self.placed(screen, slot + NAME, "label", 28, y, 152, 40)
            self.placed(screen, slot + KIND, "label", 172, y, 716, 40, FULL)
            self.placed(screen, slot + VALUE, "label", 172, y, 502, 40, SPLIT)
        self.placed(screen, RULE, "image", 0, 278, WIDTH, 2, FULL, image=IMAGE_RULE)
        for line in range(TEXT_LINES):
            self.placed(screen, TEXT + line, "label", 8, 286 + 42 * line, WIDTH - 16, 40, FULL)
            self.placed(screen, TEXT_SPLIT + line, "label", 8, 286 + 42 * line, SPLIT_WIDTH - 16, 40, SPLIT)
        self.toolbar(screen, ((ICON_UP, UP), (ICON_DOWN, DOWN), (ICON_OPEN, OPEN_DETAIL_COMBINED), (ICON_READ, READ),
                              (ICON_CLEAR, target(CONFIRM))))

    def detail(self):
        # no parent: Back follows iDrive history to the unit screen
        screen = self.state(DETAIL, "Fault", toolbar=True)
        self.placed(screen, MESSAGE, "label", 8, 22, SPLIT_WIDTH - 16, 40)
        for digit in range(CODE_DIGITS):
            self.placed(screen, CODE + digit, "image", 4 + digit * DIGIT_WIDTH, 6, DIGIT_WIDTH, DIGIT_HEIGHT)
        self.placed(screen, CODE_BADGE, "image", 256, 23, BADGE_WIDTH, BADGE_HEIGHT)
        self.placed(screen, UNIT_NAME, "label", 560, 0, 450, 40, FULL)
        self.placed(screen, UNIT_KIND, "label", 560, 38, 450, 40, FULL)
        for line in range(LINE_COUNT):
            self.placed(screen, LINES + line, "label", 8, 84 + 40 * line, WIDTH - 16, 40, FULL)
            self.placed(screen, LINES_SPLIT + line, "label", 8, 84 + 40 * line, SPLIT_WIDTH - 16, 40, SPLIT)
        self.placed(screen, SURE_DOT, "image", 8, 236, DOT, DOT)
        self.placed(screen, SURE, "label", 34, 224, SPLIT_WIDTH - 40, 40)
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
