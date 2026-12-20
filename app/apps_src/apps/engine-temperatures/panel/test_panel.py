# SPDX-License-Identifier: GPL-3.0-only
# verify the built Temperatures layout, its single flag action and every installed image
import io
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
from zipfile import ZipFile

from PIL import Image

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "platform/sport-page/panel"), str(ROOT / "tools/build")]
from layout_check import check_places

PAYLOAD = ROOT / "build/engine-temperatures/page/payload"


def check_layout(images):
    tree = ET.parse(PAYLOAD / "Temperatures.xml")
    nodes = tree.findall(".//*[@id]")
    ids = [node.get("id") for node in nodes if node.tag != "property"]
    assert len(set(ids)) == len(ids)
    models = {int(m.get("id")): int(m.get("imageId")) for m in tree.findall(".//imageIdModel")}
    assert models.pop(30) == 56892
    states = tree.findall(".//toolbarHmiState")
    assert [len(s.findall("components/image")) for s in states] == [36]
    assert [b.get("action") for b in states[0].findall("toolbarComponents/button")] == ["21"]
    assert states[0].find(".//button[@action='21']").get("imageModel") == "30"
    assert set(models) == set(range(200, 236))
    assert check_places(tree, models, images) == set(models) - {200, 205, 210, 215, 219, *range(221, 232)}


def check_images(images):
    assert set(images) == set(range(55000, 55355))
    for base, count, tilt, red in ((55045, 40, 6, 26), (55086, 40, 6, 37),
                                   (55127, 40, 6, 27), (55168, 30, 4, 22),
                                   (55229, 40, 6, 26), (55270, 40, 6, 37), (55311, 40, 6, 27)):
        strip = images[base]
        pitch = (strip.width - tilt + 3) / count
        for level in range(count+1):
            for i in range(count):
                x = int((i+.5)*pitch + (tilt-3)/2)
                color = "3a1216" if i >= red else "1a1f27"
                if i < level:
                    color = "e7222e" if i >= red else "2f8ae0" if count == 40 and i < 13 else "f2f4f7"
                expected = (*bytes.fromhex(color), 255)
                assert images[base+level].getpixel((x, strip.height//2)) == expected, (base, level, i)
    for base, size in ((55001, 12), (55013, 12), (55025, 12), (55199, 13), (55212, 14)):
        assert len({images[base+i].tobytes() for i in range(size)}) == size
        assert not images[base+11].getbbox()
    assert not images[55037].getbbox() and not images[55227].getbbox()
    assert all(images[i].getbbox() for i in range(55038, 55045))
    for metric, imperial in ((55000, 55352), (55228, 55353), (55226, 55354)):
        assert images[metric].size == images[imperial].size
        assert images[metric].tobytes() != images[imperial].tobytes()
    alpha = images[55000].getchannel("A")
    assert images[55000].size == (1024, 374) and alpha.histogram()[0] > 0.95 * 1024 * 374
    assert not any(alpha.crop(box).getbbox() for box in ((0, 0, 1024, 4), (0, 370, 1024, 374), (0, 0, 4, 374)))


def main():
    archive = PAYLOAD / "Temperatures_ALL_Images.zip"
    assert archive.stat().st_size < 900000
    with ZipFile(archive) as db:
        assert len(db.namelist()) == 355 and db.testzip() is None
        images = {int(Path(n).stem): Image.open(io.BytesIO(db.read(n))).convert("RGBA") for n in db.namelist()}
    check_layout(images)
    check_images(images)
    print(len(images), "installed images verified")


if __name__ == "__main__":
    main()
