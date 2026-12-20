# SPDX-License-Identifier: GPL-3.0-only
# place the four C-rendered panel previews in the factory frame
from PIL import Image

from test_png import PREFIX, STATES


def main():
    with Image.open("build/backdrop.png") as original:
        backdrop = original.convert("RGBA")
    assert backdrop.size == (1280, 480)
    for state in STATES:
        bare = PREFIX + state + ".png"
        with Image.open(bare) as panel:
            assert panel.mode == "RGBA" and panel.size == (1024, 374)
            result = backdrop.copy()
            result.alpha_composite(panel, (128, 80))
            result.convert("RGB").save("docs/images/" + bare.split("/", 1)[1])


if __name__ == "__main__":
    main()
