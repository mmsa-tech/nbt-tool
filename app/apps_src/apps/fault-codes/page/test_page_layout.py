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
        x = lambda slot: items[p.component(100, slot)].find("properties/property[@id='20']")
        for row in range(p.ROWS):
            slot = p.ROW_FIRST + p.ROW_SLOTS * row
            for part, tag in ((p.FRAME, "image"), (p.STRIPE, "image"), (p.BADGE, "image"), (p.NAME, "label")):
                item = items[p.component(100, slot + part)]
                self.assertEqual(item.tag, tag)
                self.assertEqual(self.models[item.get("model")].tag, "imageIdModel" if tag == "image" else "raDataModel")
            # the wide frame leaves split screen, the narrow one comes, the name stays
            values = [[a.get("value") for a in x(slot + part).iter("assignment")] for part in (p.FRAME, p.FRAME_SPLIT)]
            self.assertEqual(values, [["0", "2000", "0"], ["2000", "0", "2000"]])
            self.assertIsNone(x(slot + p.NAME).find("condition"))

    def test_everything_fits(self):
        """inside the page in the full layout, and left of the split screen in the other one"""
        value = lambda c, key: c.find(f"properties/property[@id='{key}']")
        for state in (100, 110, 200):
            for c in self.states[state].find("components"):
                left, width = value(c, 20), int(value(c, 9).get("value"))
                split = [a.get("value") for a in left.iter("assignment")][1:2] or [left.get("value")]
                bottom = int(value(c, 21).get("value")) + int(value(c, 10).get("value"))
                self.assertLessEqual(bottom, 374, c.get("id"))
                for edge, limit in ((left.get("value"), 1024), (split[0], 690)):
                    if edge != "2000":
                        self.assertLessEqual(int(edge) + width, limit, c.get("id"))

    def test_images(self):
        used = {int(m.get("imageId")) for m in self.models.values() if m.tag == "imageIdModel"}
        needed = {*range(p.IMAGE_NONE, p.STRIPE_GRAY + 1), *range(p.ICON_UP, p.ICON_CLEAR + 1),
                  *range(p.BADGE_ACTIVE, p.IMAGE_RULE + 1), *range(p.IMAGE_DIGIT, p.IMAGE_DIGIT + 16)}
        self.assertEqual(needed, set(self.images))
        self.assertTrue(used <= needed)

    def test_ids_match_the_page(self):
        ids = (Path(__file__).parent / "layout_ids.hpp").read_text()
        for name, value in (("home", 100), ("unit_base", 110), ("detail", 200), ("up_action", 481),
                            ("down_action", 482), ("open_unit_action", 470), ("detail_action", 400),
                            ("rows_shown", p.ROWS), ("row_first", p.ROW_FIRST), ("row_slots", p.ROW_SLOTS),
                            ("frame_split_slot", p.FRAME_SPLIT), ("stripe_slot", p.STRIPE), ("name_slot", p.NAME),
                            ("kind_slot", p.KIND), ("badge_slot", p.BADGE), ("value_slot", p.VALUE),
                            ("headline_slot", p.HEADLINE), ("subline_slot", p.SUBLINE), ("stored_slot", p.STORED),
                            ("text_slot", p.TEXT), ("text_split_slot", p.TEXT_SPLIT), ("text_lines", p.TEXT_LINES),
                            ("lines_slot", p.LINES), ("lines_split_slot", p.LINES_SPLIT), ("line_count", p.LINE_COUNT),
                            ("code_slot", p.CODE), ("code_badge_slot", p.CODE_BADGE), ("sure_slot", p.SURE),
                            ("image_none", p.IMAGE_NONE),
                            ("image_gray", p.IMAGE_GRAY), ("stripe_gray", p.STRIPE_GRAY),
                            ("badge_active", p.BADGE_ACTIVE), ("badge_stored", p.BADGE_STORED),
                            ("home_row", p.HOME_ROW), ("unit_row", p.UNIT_ROW),
                            ("image_digit", p.IMAGE_DIGIT)):
            self.assertRegex(ids, rf"\b{name} = {value}\b")
        self.assertIn("1000 + state * 64 + slot", ids)

    def test_clear(self):
        confirm = self.states[130].find("components")
        self.assertEqual(self.combined["490"], [("raAction", "480", None), ("hmiAction", "495", "132")])
        self.assertEqual(confirm[5].get("action"), str(500 + 110))
        self.assertEqual(confirm[6].get("action"), "490")


if __name__ == "__main__":
    unittest.main()
