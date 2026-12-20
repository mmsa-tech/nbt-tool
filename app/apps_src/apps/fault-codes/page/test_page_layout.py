# SPDX-License-Identifier: GPL-3.0-only
# verify fault row actions and native Back routes in the generated description
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import xml.etree.ElementTree as ET

import page_layout


class DetailRoutes(unittest.TestCase):
    def test_list_history(self):
        with TemporaryDirectory() as folder:
            xml = Path(folder) / "FaultCodes.xml"
            page_layout.write(xml)
            root = ET.parse(xml).getroot()
        states = {int(node.get("id")): node for node in root.iter("hmiState")}
        actions = {node.get("id"): node.find("actions") for node in root.iter("combinedAction")}
        self.assertEqual([state for state in states if state >= 200], [200])
        self.assertNotIn("parentId", states[200].attrib)
        for origin in range(110, 120):
            page = (origin - 110) % 5
            self.assertEqual(states[origin].get("parentId"), str(origin - 1 if page else 100))
            rows = states[origin].find("components")
            for slot in range(4 if page == 4 else 15):
                button = rows.find(f"button[@id='{1000 + origin * 24 + slot}']")
                action = actions[button.get("action")]
                self.assertEqual([part.tag for part in action], ["raAction", "hmiAction"])
                self.assertEqual(action[0].get("id"), str(400 + slot))
                self.assertEqual(action[1].get("target"), "200")


if __name__ == "__main__":
    unittest.main()
