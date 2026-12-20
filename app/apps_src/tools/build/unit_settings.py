# SPDX-License-Identifier: GPL-3.0-only
# OPTION > Settings > Units in a page's iDrive description; the ids match platform/sport-page/units.hpp
import xml.etree.ElementTree as ET

# above the image models and image components of every Sport page
BUTTON, OPEN, BUTTON_TEXT, STATE, TITLE = 900, 901, 902, 903, 904
RADIOS, ACTIONS, TICKS, RADIO_TEXTS = (905, 906, 907), (908, 909, 910), (911, 912, 913), (914, 915, 916)
FOCUS = 917
TEXTS = {
    90: "Settings",
    91: "Units",
    92: "Automatic (as in iDrive)",
    93: "Metric",
    94: "Imperial",
}


def ids():
    return {BUTTON, OPEN, BUTTON_TEXT, STATE, TITLE, FOCUS, *RADIOS, *ACTIONS, *TICKS, *RADIO_TEXTS}


def has_settings(root):
    return any(state.get("id") == str(STATE) for state in root.iter("hmiState"))


def text_model(models, model, text):
    ET.SubElement(models, "textIdModel", id=str(model), textId=str(text), preinst="false")


def add_settings(root, page="10"):
    app = root.find("pluginApp")
    used = {node.get("id") for node in app.iter() if node.tag != "property"}
    taken = used & {str(i) for i in ids()}
    if taken:
        raise ValueError(f"ids of the units settings are taken: {sorted(taken)}")
    shown = next(state for state in app.find("hmiStates") if state.get("id") == page)
    options = ET.SubElement(shown, "optionComponents")
    ET.SubElement(options, "button", id=str(BUTTON), action=str(OPEN), model=str(BUTTON_TEXT), text=TEXTS[90])
    actions, models = app.find("actions"), app.find("models")
    ET.SubElement(actions, "hmiAction", id=str(OPEN), target=str(STATE))
    for action in ACTIONS:
        ET.SubElement(actions, "raAction", id=str(action))
    text_model(models, BUTTON_TEXT, 90)
    text_model(models, TITLE, 91)
    for tick in TICKS:
        ET.SubElement(models, "raBoolModel", id=str(tick))
    for model, text in zip(RADIO_TEXTS, (92, 93, 94)):
        text_model(models, model, text)
    ET.SubElement(app.find("events"), "focusEvent", id=str(FOCUS), target=str(STATE))
    state = ET.SubElement(app.find("hmiStates"), "hmiState", id=str(STATE), parentId=page, textModel=str(TITLE),
                          text=TEXTS[91])
    components = ET.SubElement(state, "components")
    for radio, action, tick, model, text in zip(RADIOS, ACTIONS, TICKS, RADIO_TEXTS, (92, 93, 94)):
        ET.SubElement(components, "radiobutton", id=str(radio), action=str(action), model=str(tick),
                      textModel=str(model), text=TEXTS[text])
