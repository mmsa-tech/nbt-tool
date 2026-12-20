# SPDX-License-Identifier: GPL-3.0-only
# verify the built Classic layout, its default state and every installed image
import io
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
from zipfile import ZipFile

from PIL import Image

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "platform/sport-page/panel"), str(ROOT / "tools/build")]
from layout_check import check_places

PAYLOAD = ROOT / "build/boost-sport/page/payload"


def check_layout(images):
    tree = ET.parse(PAYLOAD / "BoostSport.xml")
    nodes = tree.findall(".//*[@id]")
    ids = [node.get("id") for node in nodes if node.tag != "property"]
    assert len(set(ids)) == len(ids)
    assert not tree.findall(".//raImageModel")
    models = {int(m.get("id")): int(m.get("imageId")) for m in tree.findall(".//imageIdModel")}
    assert models.pop(30) == 56892
    states = tree.findall(".//toolbarHmiState")
    assert [len(s.findall("components/image")) for s in states] == [31]
    assert [b.get("action") for b in states[0].findall("toolbarComponents/button")] == ["21"]
    assert states[0].find(".//button[@action='21']").get("imageModel") == "30"
    assert set(models) == set(range(31, 62))
    assert check_places(tree, models, images) == set(models) - {31, 51, 52, 55, 56}


def check_levels(images, base, colors, tilt, gap, rpm=False):
    for level in range(len(colors)+1):
        image = images[base+level]
        pitch = (image.width-tilt+gap) / len(colors)
        for i, color in enumerate(colors):
            x = int((i+.5)*pitch + (tilt-gap)/2)
            off = "3a1216" if rpm and i >= 30 else "1a1f27"
            expected = bytes.fromhex(color if i < level else off)
            assert image.getpixel((x, image.height//2)) == (*expected, 255), (base, level, i)


def check_tracks(images):
    check_levels(images, 55100, ["f2f4f7"]*22 + ["81c4ff"]*8 + ["e7222e"]*10, 8, 3, True)
    check_levels(images, 55300, ["16588e"]*15 + ["2f8ae0"]*15, 6, 3)
    check_levels(images, 55401, ["f2f4f7"]*22 + ["81c4ff"]*8 + ["e7222e"]*10, 8, 3, True)
    check_levels(images, 55442, ["16588e"]*15 + ["2f8ae0"]*15, 6, 3)
    for base, color in zip((55200, 55233, 55266), ("16588e", "81c4ff", "e7222e")):
        check_levels(images, base, [color]*32, 0, 2)


# backdrops for each mix of units, lb-ft captions in the same places as NM and lb-ft scales as wide as Nm
def check_imperial(images):
    for metric, first, count in ((55000, 55500, 3), (55400, 55503, 3), (55041, 55506, 4)):
        looks = [images[metric]] + [images[first+i] for i in range(count)]
        assert len({image.size for image in looks}) == 1 and len({image.tobytes() for image in looks}) == count+1
    for i in range(4):
        assert abs(images[55041+i].getbbox()[0] - images[55506+i].getbbox()[0]) <= 2
    for i in range(8):
        assert images[55164+i].size == images[55510+i].size and images[55477+i].size == images[55518+i].size


def main():
    archive = PAYLOAD / "BoostSport_ALL_Images.zip"
    assert archive.stat().st_size < 900000
    with ZipFile(archive) as db:
        assert len(db.namelist()) == 351 and db.testzip() is None
        images = {int(Path(n).stem): Image.open(io.BytesIO(db.read(n))).convert("RGBA") for n in db.namelist()}
    check_layout(images)
    check_tracks(images)
    for base in (55001, 55017, 55029, 55045):
        assert all(images[base+i].getbbox() for i in range(11))
        x, y, right, bottom = images[base+10].getbbox()
        assert right-x > 2*(bottom-y)
        assert not images[base+11].getbbox()
    for base, width in ((55013, 56), (55041, 36)):
        starts = [images[base+i].getbbox()[0] for i in range(4)]
        assert starts == [starts[0]+width*i for i in range(4)]
    assert len({images[i].tobytes() for i in range(55160, 55172)}) == 12
    check_imperial(images)
    # the full-size image carries captions only: a filled edge would show against iDrive's background
    alpha = images[55000].getchannel("A")
    assert images[55000].size == (1024, 374) and alpha.histogram()[0] > 0.95 * 1024 * 374
    assert not any(alpha.crop(box).getbbox() for box in ((0, 0, 1024, 4), (0, 370, 1024, 374), (0, 0, 4, 374)))
    print(len(images), "installed images verified")


if __name__ == "__main__":
    main()
