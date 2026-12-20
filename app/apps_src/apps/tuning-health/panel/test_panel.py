# SPDX-License-Identifier: GPL-3.0-only
# verify the built Health layout, its single flag action and every installed image
import io
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
from zipfile import ZipFile

from PIL import Image

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "platform/sport-page/panel"), str(ROOT / "tools/build")]
from layout_check import check_places

PAYLOAD = ROOT / "build/tuning-health/page/payload"


def check_layout(images):
    tree = ET.parse(PAYLOAD / "TuningHealth.xml")
    nodes = tree.findall(".//*[@id]")
    ids = [node.get("id") for node in nodes if node.tag != "property"]
    assert len(set(ids)) == len(ids)
    models = {int(m.get("id")): int(m.get("imageId")) for m in tree.findall(".//imageIdModel")}
    assert models.pop(30) == 56892
    states = tree.findall(".//toolbarHmiState")
    assert [len(s.findall("components/image")) for s in states] == [60]
    assert [b.get("action") for b in states[0].findall("toolbarComponents/button")] == ["21"]
    assert states[0].find(".//button[@action='21']").get("imageModel") == "30"
    assert set(models) == set(range(31, 91))
    assert check_places(tree, models, images) == set(models) - {31, *range(40, 46), *range(52, 58), *range(64, 82)}


def check_images(images):
    for base in (55001, 55027, 55053, 55079):
        assert len({images[base+i].tobytes() for i in range(26)}) == 26
        assert not images[base+11].getbbox()
    for base, colors in [(55105, ["16588e"]*15+["2f8ae0"]*15), (55136, ["e7222e"]*30),
                         (55374, ["16588e"]*15+["2f8ae0"]*15), (55405, ["e7222e"]*30),
                         (55269, ["16588e"]*32), (55302, ["81c4ff"]*32), (55335, ["e7222e"]*32)]:
        for level in range(len(colors)+1):
            image = images[base+level]
            for i, color in enumerate(colors):
                x = int((i+.5)*image.width/len(colors))
                expected = bytes.fromhex(color if i < level else "1a1f27")
                assert image.getpixel((x, image.height//2)) == (*expected, 255), (base, level, i)
    assert not images[55167].getbbox()
    for i in range(101):
        assert images[55168+i].getpixel((6+round(421*i/100), 17)) == (242, 244, 247, 255)
        assert images[55437+i].getpixel((6+round(644*i/100), 17)) == (242, 244, 247, 255)
    assert not images[55368].getbbox() and not images[55371].getbbox()
    assert images[55000].size == (1024, 374)
    assert images[55000].getchannel("A").histogram()[0] > 0.9*1024*374
    looks = [images[i] for i in (55000, 55600, 55601, 55602)]
    assert len({image.size for image in looks}) == 1 and len({image.tobytes() for image in looks}) == 4
    assert images[55603].size == images[55373].size and images[55603].tobytes() != images[55373].tobytes()


def main():
    archive = PAYLOAD / "TuningHealth_ALL_Images.zip"
    assert archive.stat().st_size < 900000
    with ZipFile(archive) as db:
        assert len(db.namelist()) == 542 and db.testzip() is None
        images = {int(Path(n).stem): Image.open(io.BytesIO(db.read(n))).convert("RGBA") for n in db.namelist()}
    check_layout(images)
    check_images(images)
    print(len(images), "installed images verified")


if __name__ == "__main__":
    main()
