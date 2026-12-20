# SPDX-License-Identifier: GPL-3.0-only
# verify both layouts and compose a preview from installed PNGs and sample bytes
import io
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
from zipfile import ZipFile

from PIL import Image

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "platform/sport-page/panel"), str(ROOT / "tools/build")]
from layout_check import check_places, position
import split_screen

PAYLOAD = ROOT / "build/xdrive/page/payload"


def check():
    archive = PAYLOAD / "XDrive_ALL_Images.zip"
    assert archive.stat().st_size < 900000
    with ZipFile(archive) as db:
        assert len(db.namelist()) == 54 and db.testzip() is None
        images = {int(Path(n).stem): Image.open(io.BytesIO(db.read(n))).convert("RGBA") for n in db.namelist()}
    assert set(images) == set(range(55000, 55054))
    assert images[55001].size == images[55053].size == (672, 374)
    assert images[55001].tobytes() != images[55053].tobytes()
    for start, end, size in ((2, 20, (235, 50)), (20, 24, (217, 50)), (24, 41, (21, 40)), (41, 53, (46, 99))):
        assert {images[55000+i].size for i in range(start, end)} == {size}
    for start, end in ((2, 7), (7, 16), (16, 20), (20, 24), (24, 41), (41, 53)):
        assert len({images[55000+i].tobytes() for i in range(start, end)}) == end-start
    assert images[55052].getbbox() is None
    tree = ET.parse(PAYLOAD / "XDrive.xml")
    nodes = tree.findall(".//*[@id]")
    ids = [node.get("id") for node in nodes if node.tag != "property"]
    assert len(ids) == len(set(ids))
    models = {int(m.get("id")): int(m.get("imageId")) for m in tree.findall(".//imageIdModel")}
    assert models.pop(30) == 56892
    empty = [55000, 55001, 55002, 55007, 55016, 55020] + [55052]*2 + [55051]*3 + [55040]*26
    assert [models[i] for i in range(200, 237)] == empty
    assert check_places(tree, models, images) == set(range(201, 237))
    assert [b.get("action") for b in tree.findall(".//toolbarComponents/button")] == ["21"]
    return tree, images


def preview(tree, images, labels, nm, statuses, split=False):
    screen = Image.new("RGBA", (split_screen.WIDTH if split else 1024, 374), "#070b10")
    selected = [55000, 55001] + labels + [55041 + "0123456789- ".index(x) for x in nm.rjust(5)]
    selected += [55024 + int(x, 16) for x in statuses + "0F1BD00F14800F14B0"]
    for node in tree.findall(".//image"):
        i = int(node.get("model")) - 200
        x, y = (position(node, key, str(int(split))) for key in ("20", "21"))
        if x != split_screen.HIDDEN:
            screen.alpha_composite(images[selected[i]], (x-4, y-8))
    return screen.convert("RGB")


if __name__ == "__main__":
    tree, images = check()
    if "--preview" in sys.argv:
        full = preview(tree, images, [55003, 55008, 55018, 55021], "986", "01200F02")
        full.save(ROOT / "docs/images/xdrive.png")
        split = preview(tree, images, [55004, 55014, 55018, 55021], "0", "00E80F02", True)
        split.save(ROOT / "build/xdrive/split.png")
    print("xDrive full and split layouts and 54 installed images verified")
