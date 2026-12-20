# SPDX-License-Identifier: GPL-3.0-only
# verify the built Trip and Fuel layout, its single flag action and every installed image
import io
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
from zipfile import ZipFile

from PIL import Image

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "platform/sport-page/panel"), str(ROOT / "tools/build")]
from layout_check import check_places

PAYLOAD = ROOT / "build/trip-and-fuel/page/payload"


def check_layout(images):
    tree = ET.parse(PAYLOAD / "TripAndFuel.xml")
    nodes = tree.findall(".//*[@id]")
    ids = [node.get("id") for node in nodes if node.tag != "property"]
    assert len(set(ids)) == len(ids)
    models = {int(m.get("id")): int(m.get("imageId")) for m in tree.findall(".//imageIdModel")}
    assert models.pop(30) == 56892
    states = tree.findall(".//toolbarHmiState")
    assert [len(s.findall("components/image")) for s in states] == [52]
    assert [b.get("action") for b in states[0].findall("toolbarComponents/button")] == ["21"]
    assert states[0].find(".//button[@action='21']").get("imageModel") == "30"
    assert set(models) == set(range(31, 83))
    assert check_places(tree, models, images) == {*range(32, 37), 38, 39, *range(41, 45), 46, 47, 48, *range(52, 58), 69, 70, 71,
                                                         72, 73, 74, 76, 81, 82}


def check_images(images):
    for lit in range(41):
        for i in range(40):
            x = 9+17*i
            tank = ("e7222e" if i < 5 else "f2f4f7") if i < lit else ("3a1216" if i < 5 else "1a1f27")
            assert images[55097+lit].getpixel((x, 10)) == (*bytes.fromhex(tank), 255)
            x2 = round(9+16.05*i)
            assert images[56042+lit].getpixel((x2, 10)) == (*bytes.fromhex(tank), 255)
            assert images[56001+lit].getpixel((x2, 10)) == (*bytes.fromhex("81c4ff" if i < lit else "1a1f27"), 255)
            for blue in range(lit+1):
                expected = "81c4ff" if i < blue else "f2f4f7" if i < lit else "1a1f27"
                bar = images[55138+lit*(lit+1)//2+blue]
                assert bar.getpixel((x, 10)) == (*bytes.fromhex(expected), 255)
    for base in (55001, 55024, 55047, 55070):
        assert all(images[base+i].getbbox() for i in range(11)) and not images[base+11].getbbox()
        assert all(images[base+i].getbbox() for i in range(12, 22)) and not images[base+22].getbbox()
    check_units(images)
    assert images[55000].size == (1024, 374)
    assert images[55000].getchannel("A").histogram()[0] > 0.94 * 1024 * 374


# one caption image per unit, each set of one size, and scales for every consumption and fuel unit
def check_units(images):
    for first, count in ((57000, 2), (57002, 2), (57004, 4), (57008, 2), (57010, 2), (57012, 4), (57016, 4),
                         (57020, 3), (57023, 3), (57026, 3)):
        group = [images[first+i] for i in range(count)]
        assert len({image.size for image in group}) == 1 and all(image.getbbox() for image in group)
    assert images[57005].tobytes() == images[57006].tobytes()
    assert len({images[i].tobytes() for i in range(57012, 57016)}) == 4
    assert len({images[i].tobytes() for i in range(57020, 57023)}) == 3


def main():
    archive = PAYLOAD / "TripAndFuel_ALL_Images.zip"
    assert archive.stat().st_size < 900000
    with ZipFile(archive) as db:
        assert len(db.namelist()) == 1111 and db.testzip() is None
        images = {int(Path(n).stem): Image.open(io.BytesIO(db.read(n))).convert("RGBA") for n in db.namelist()}
    check_layout(images)
    check_images(images)
    print(len(images), "installed images verified")


if __name__ == "__main__":
    main()
