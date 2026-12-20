# SPDX-License-Identifier: GPL-3.0-only
# verify the generated description: one units list on home, one unit screen, its clear and the fault detail
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import xml.etree.ElementTree as ET

import page_layout


class Layout(unittest.TestCase):
    def setUp(self):
        with TemporaryDirectory() as folder:
            xml = Path(folder) / "FaultCodes.xml"
            page_layout.write(xml)
            self.root = ET.parse(xml).getroot()
        self.states = {int(node.get("id")): node for node in self.root.iter("hmiState")}
        self.combined = {node.get("id"): [(a.tag, a.get("id"), a.get("target")) for a in node.find("actions")]
                         for node in self.root.iter("combinedAction")}

    def component(self, state, slot):
        return self.states[state].find("components").find(f"*[@id='{1000 + state * 24 + slot}']")

    def test_states(self):
        self.assertEqual(sorted(self.states), [100, 110, 130, 132, 200])
        self.assertEqual(self.states[110].get("parentId"), "100")
        self.assertNotIn("parentId", self.states[200].attrib)

    def test_home_list_opens_the_unit_screen(self):
        units = self.component(100, 1)
        self.assertEqual(units.tag, "list")
        self.assertEqual(self.combined[units.get("action")], [("raAction", "470", None), ("hmiAction", "472", "110")])
        self.assertEqual(self.component(100, 0).get("action"), "475")
        self.assertEqual(self.component(100, 2).get("action"), "479")

    def test_unit_screen(self):
        faults = self.component(110, 0)
        self.assertEqual(self.combined[faults.get("action")], [("raAction", "400", None), ("hmiAction", "440", "200")])
        self.assertEqual(self.component(110, 18).get("action"), str(500 + 130))

    def test_clear_goes_through_one_action(self):
        now = self.component(130, 6)
        self.assertEqual(self.combined[now.get("action")], [("raAction", "480", None), ("hmiAction", "495", "132")])
        self.assertEqual(self.component(130, 5).get("action"), str(500 + 110))
        # the unit's name is drawn by the page
        self.assertEqual(self.component(130, 1).get("text"), "")

    def test_ids_unique(self):
        for tag in ("button", "label", "list"):
            ids = [node.get("id") for node in self.root.iter(tag)]
            self.assertEqual(len(ids), len(set(ids)))
        actions = [node.get("id") for node in self.root.iter() if node.tag in ("raAction", "hmiAction", "combinedAction")]
        self.assertEqual(len(actions), len(set(actions)))


if __name__ == "__main__":
    unittest.main()
