# SPDX-License-Identifier: GPL-3.0-only
# generate native iDrive fault memory screens
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

TITLE = "Fault memory"
HOME, UNIT, CONFIRM, RESULT, DETAIL = 100, 110, 130, 132, 200
DETAIL_ACTION, DETAIL_COMBINED, CLEAR_ACTION = 400, 420, 480
# a pressed unit row tells the page its row, then opens the one unit screen
SELECT_ACTION, SELECT_COMBINED, SEARCH_ACTION = 470, 471, 479
# text models start here, clear of the first start notice's ids
TEXT_BASE = 30
UNIT_TITLE = "Control unit"
TEXTS = [TITLE, UNIT_TITLE, "Search for control units", "Read fault memory", "Read again", "Clear fault memory ...",
         "Clear fault memory and freeze-frame data?", "This cannot be undone.", "A fault still present comes back.",
         "Cancel", "Clear now", "Back to unit", "Faults not listed here are cleared too."]
BOOL_PROPERTIES = {"enabled": "1", "selectable": "2", "visible": "3"}
# a state property: the screen uses the whole width, without the menu on the left
WIDE_STATE = 24


def element(parent, tag, **attrs):
    return ET.SubElement(parent, tag, {key: str(value) for key, value in attrs.items()})


def properties(node, **values):
    props = element(node, "properties")
    for name, value in values.items():
        element(props, "property", id=BOOL_PROPERTIES[name], value=str(value).lower())


def target(state):
    return 500 + state


class Layout:
    def __init__(self):
        self.root = ET.Element("pluginApps")
        app = element(self.root, "pluginApp", applicationType="VehicleInformation", applicationWeight=207, text=TITLE)
        element(app, "entryButton", id=1, action=target(HOME), model=TEXT_BASE)
        self.actions = element(app, "actions")
        self.models = element(app, "models")
        for index in range(len(TEXTS)):
            element(self.models, "textIdModel", id=index + TEXT_BASE, textId=index + 1, preinst="false")
        element(self.actions, "raAction", id=475)
        again = element(element(self.actions, "combinedAction", id=477), "actions")
        element(again, "raAction", id=476)
        element(again, "hmiAction", id=478, target=HOME)
        # a pressed fault row tells the page its row, then opens the detail screen
        actions = element(element(self.actions, "combinedAction", id=DETAIL_COMBINED), "actions")
        element(actions, "raAction", id=DETAIL_ACTION)
        element(actions, "hmiAction", id=440, target=DETAIL)
        self.events = element(app, "events")
        self.states = element(app, "hmiStates")

    def state(self, state, title, parent=None):
        element(self.actions, "hmiAction", id=target(state), target=state)
        element(self.events, "focusEvent", id=9000 + state, target=state)
        node = element(self.states, "hmiState", id=state, textModel=TEXTS.index(title) + TEXT_BASE, text=title)
        if parent is not None:
            node.set("parentId", str(parent))
        return state, element(node, "components")

    def row(self, screen, slot, text="", action=None, hidden=False):
        state, rows = screen
        component = 1000 + state * 24 + slot
        model = TEXTS.index(text) + TEXT_BASE if text else component + 10000
        if not text:
            element(self.models, "raDataModel", id=model)
        tag = "button" if action is not None else "label"
        widget = element(rows, tag, id=component, model=model, text=text)
        if action is not None:
            widget.set("action", str(action))
        if hidden:
            properties(widget, enabled=False, visible=False, **({"selectable": False} if action is None else {}))
        elif action is None:
            properties(widget, selectable=False)

    def home(self):
        screen = self.state(HOME, TITLE)
        self.row(screen, 0, "Read fault memory", 475)
        select = element(element(self.actions, "combinedAction", id=SELECT_COMBINED), "actions")
        element(select, "raAction", id=SELECT_ACTION)
        element(select, "hmiAction", id=472, target=UNIT)
        self.faults(screen, SELECT_COMBINED, slot=1)
        element(self.actions, "raAction", id=SEARCH_ACTION)
        self.row(screen, 2, "Search for control units", SEARCH_ACTION)
        self.row(screen, 3, hidden=True)

    def faults(self, screen, action=None, slot=0):
        # a Richtext list wraps each row over as many lines as its text needs
        state, rows = screen
        component = 1000 + state * 24 + slot
        element(self.models, "raListModel", id=component + 10000, modelType="Richtext")
        widget = element(rows, "list", id=component, model=component + 10000)
        if action is None:
            properties(widget, selectable=False)
        else:
            widget.set("action", str(action))

    def unit(self):
        screen = self.state(UNIT, UNIT_TITLE, HOME)
        self.row(screen, 19)
        self.faults(screen, DETAIL_COMBINED)
        self.row(screen, 15, hidden=True)
        self.row(screen, 17, "Read again", 477)
        self.row(screen, 18, "Clear fault memory ...", target(CONFIRM))

    def detail(self):
        # leave the parent unset so Back follows iDrive history to the originating list
        node = self.state(DETAIL, TITLE)
        element(element(self.states.find(f"hmiState[@id='{DETAIL}']"), "properties"), "property", id=WIDE_STATE,
                value="3")
        self.faults(node)

    def clear(self):
        state, unit_page, title = CONFIRM, UNIT, UNIT_TITLE
        screen = self.state(state, title, unit_page)
        self.row(screen, 0, "Clear fault memory and freeze-frame data?")
        # the page writes the chosen unit's name here
        self.row(screen, 1)
        # the list shows pending and confirmed faults only; the clear takes every stored record
        self.row(screen, 2, "Faults not listed here are cleared too.")
        self.row(screen, 3, "This cannot be undone.")
        self.row(screen, 4, "A fault still present comes back.")
        self.row(screen, 5, "Cancel", target(unit_page))
        combined = 490
        action = element(self.actions, "combinedAction", id=combined)
        actions = element(action, "actions")
        element(actions, "raAction", id=CLEAR_ACTION)
        element(actions, "hmiAction", id=495, target=RESULT)
        self.row(screen, 6, "Clear now", combined)
        result = self.state(RESULT, title, unit_page)
        self.row(result, 0)
        self.row(result, 1, hidden=True)
        self.row(result, 2, "Back to unit", target(unit_page))


def write(output):
    layout = Layout()
    layout.home()
    layout.unit()
    layout.clear()
    layout.detail()
    sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tools" / "build"))
    from first_start_notice import add_notice
    add_notice(layout.root)
    header = '<?xml version="1.0" encoding="UTF-8"?>\n<!-- SPDX-License-Identifier: GPL-3.0-only -->\n'
    header += "<!-- native fault memory screens -->\n"
    body = ET.tostring(layout.root, encoding="unicode").replace(" />", "/>")
    output.write_bytes((header + body + "\n").encode("utf-8"))


if __name__ == "__main__":
    write(Path(sys.argv[1]))
