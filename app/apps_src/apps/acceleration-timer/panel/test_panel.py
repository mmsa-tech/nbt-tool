# SPDX-License-Identifier: GPL-3.0-only
# verify the built Acceleration layout, its single flag action and every installed image
import io
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
from zipfile import ZipFile

from PIL import Image

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "platform/sport-page/panel"), str(ROOT / "tools/build")]
from layout_check import check_places

PAYLOAD = ROOT / "build/acceleration-timer/page/payload"


def check_layout(images):
    tree = ET.parse(PAYLOAD / "AccelerationTimer.xml")
    nodes = tree.findall(".//*[@id]")
    ids = [node.get("id") for node in nodes if node.tag != "property"]
    assert len(set(ids)) == len(ids)
    models = {int(m.get("id")): int(m.get("imageId")) for m in tree.findall(".//imageIdModel")}
    assert models.pop(30) == 56892
    states = tree.findall(".//toolbarHmiState")
    assert [len(s.findall("components/image")) for s in states] == [59]
    assert [b.get("action") for b in states[0].findall("toolbarComponents/button")] == ["21"]
    assert states[0].find(".//button[@action='21']").get("imageModel") == "30"
    assert set(models) == set(range(200, 259))
    assert check_places(tree, models, images) == {207, 208, 209, 238, *range(240, 248), *range(252, 259)}


def check_images(images):
    for base in (55622, 55101):
        strip = images[base]
        pitch = (strip.width - 8 + 3) / 40
        for level in range(41):
            for i, color in enumerate(["f2f4f7"]*34 + ["81c4ff"]*6):
                x = int((i+.5)*pitch + (8-3)/2)
                expected = bytes.fromhex(color if i < level else "1a1f27")
                assert images[base+level].getpixel((x, strip.height//2)) == (*expected, 255), (base, level, i)
    assert images[55672].getbbox() == (0, 93, 24, 96)
    for base in (55672, 55688):
        for i in range(1, 17):
            assert images[base+i].getbbox() == (0, 96-6*i, 24, 96)
    for base in (55711, 55844):
        assert not images[base+121].getbbox()
        assert len({images[base+i].tobytes() for i in range(133)}) == 133
    for base in (55001, 55017):
        assert all(images[base+i].getbbox() for i in range(11)) and not images[base+11].getbbox()
    # the full-size image carries captions only: a filled edge would show against iDrive's background
    alpha = images[55600].getchannel("A")
    assert images[55600].size == (1024, 374) and alpha.histogram()[0] > 0.95 * 1024 * 374
    assert not any(alpha.crop(box).getbbox() for box in ((0, 0, 1024, 4), (0, 370, 1024, 374), (0, 0, 4, 374)))


def main():
    archive = PAYLOAD / "AccelerationTimer_ALL_Images.zip"
    assert archive.stat().st_size < 900000
    with ZipFile(archive) as db:
        assert len(db.namelist()) == 456 and db.testzip() is None
        images = {int(Path(n).stem): Image.open(io.BytesIO(db.read(n))).convert("RGBA") for n in db.namelist()}
    check_layout(images)
    check_images(images)
    # the mph set has the size of the km/h one and other contents
    for metric, imperial in ((55600, 55980), (55100, 55981), (55602, 55982), (55663, 55985), (55705, 55988)):
        assert images[metric].size == images[imperial].size and images[metric] != images[imperial]
    print(len(images), "installed images verified")


if __name__ == "__main__":
    main()
