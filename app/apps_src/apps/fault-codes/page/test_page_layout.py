# SPDX-License-Identifier: GPL-3.0-only
# verify the generated description: drawn home, unit and detail screens with their toolbar, the native clear
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import xml.etree.ElementTree as ET

import page_layout as p


class Layout(unittest.TestCase):
    def setUp(self):
        with TemporaryDirectory() as folder:
            xml = Path(folder) / "FaultCodes.xml"
            p.write(xml)
            self.root = ET.parse(xml).getroot()
        self.states = {int(node.get("id")): node for node in self.root.iter() if node.tag in ("hmiState", "toolbarHmiState", "popupHmiState")}
        self.combined = {node.get("id"): [(a.tag, a.get("id"), a.get("target")) for a in node.find("actions")]
                         for node in self.root.iter("combinedAction")}
        self.models = {node.get("id"): node for node in self.root.find("pluginApp/models")}
        self.images = dict(p.images())

    def toolbar(self, state):
        return [(b.get("action"), b.get("imageModel")) for b in self.states[state].find("toolbarComponents")]

    def test_states(self):
        self.assertEqual(sorted(s for s in self.states if s != 11), [100, 110, 130, 132, 200])
        for state in (100, 110, 200):
            self.assertEqual(self.states[state].tag, "toolbarHmiState")
        self.assertEqual(self.states[110].get("parentId"), "100")
        self.assertNotIn("parentId", self.states[200].attrib)

    def test_toolbars(self):
        icon = lambda kind: str(p.ICON_MODEL + kind - p.ICON_UP)
        self.assertEqual(self.toolbar(100), [("481", icon(p.ICON_UP)), ("482", icon(p.ICON_DOWN)),
                                             ("471", icon(p.ICON_OPEN)), ("475", icon(p.ICON_READ)),
                                             ("479", icon(p.ICON_SEARCH))])
        self.assertEqual(self.combined["471"], [("raAction", "470", None), ("hmiAction", "472", "110")])
        self.assertEqual(self.toolbar(110)[2][0], "420")
        self.assertEqual(self.combined["420"], [("raAction", "400", None), ("hmiAction", "440", "200")])
        self.assertEqual(self.toolbar(110)[4][0], str(500 + 130))
        self.assertEqual([action for action, _ in self.toolbar(200)], ["481", "482"])

    def test_drawn_rows(self):
        items = {int(c.get("id")): c for c in self.states[100].find("components")}
        for row in range(p.ROWS):
            bar = items[p.component(100, p.BAR + 4 * row)]
            self.assertEqual(bar.tag, "image")
            self.assertEqual(self.models[bar.get("model")].tag, "imageIdModel")
            self.assertEqual(items[p.component(100, p.NAME + 4 * row)].tag, "label")
        # the right column leaves split screen, the rows stay
        panel = items[p.component(100, p.PANEL)].find("properties/property[@id='20']")
        values = [a.get("value") for a in panel.iter("assignment")]
        self.assertEqual(values, [str(p.PANEL_X), str(p.split_screen.HIDDEN), str(p.PANEL_X)])
        row = items[p.component(100, p.NAME)].find("properties/property[@id='20']")
        self.assertIsNone(row.find("condition"))

    def test_images(self):
        for image in (p.IMAGE_ROW, p.IMAGE_ROW_CHOSEN, p.IMAGE_ROW_EMPTY, p.IMAGE_NONE, p.IMAGE_RED, p.IMAGE_AMBER,
                      p.IMAGE_BLUE, p.IMAGE_GRAY, p.IMAGE_DIVIDER, *range(p.ICON_UP, p.ICON_CLEAR + 1)):
            self.assertIn(image, self.images)
        used = {int(m.get("imageId")) for m in self.models.values() if m.tag == "imageIdModel"}
        self.assertTrue(used <= set(self.images))

    def test_ids_match_the_page(self):
        ids = (Path(__file__).parent / "layout_ids.hpp").read_text()
        for name, value in (("home", 100), ("unit_base", 110), ("detail", 200), ("up_action", 481),
                            ("down_action", 482), ("open_unit_action", 470), ("detail_action", 400),
                            ("image_row_empty", 9), ("panel_slot", p.PANEL), ("bits_slot", p.BITS)):
            self.assertIn(f"{name} = {value}", ids)
        self.assertIn("1000 + state * 64 + slot", ids)

    def test_clear(self):
        confirm = self.states[130].find("components")
        self.assertEqual(self.combined["490"], [("raAction", "480", None), ("hmiAction", "495", "132")])
        self.assertEqual(confirm[5].get("action"), str(500 + 110))
        self.assertEqual(confirm[6].get("action"), "490")


if __name__ == "__main__":
    unittest.main()
