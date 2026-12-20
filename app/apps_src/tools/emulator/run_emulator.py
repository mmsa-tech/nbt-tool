# SPDX-License-Identifier: GPL-3.0-only
"""Start BMW-NBT-Emulator's own viewer with the image make_emulator_image.py built.

    py -3 tools/emulator/run_emulator.py --emulator <BMW-NBT-Emulator folder> [viewer options, e.g. --smoke-test 120]

The viewer is the emulator's own program: it is only told to boot our copy instead of its original image.
Nothing in the emulator folder is changed.
"""
import argparse
import os
import sys
from pathlib import Path

OUTPUT = "outputs/mmsa-apps/nbt_mmsa_apps.ifs"


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--emulator", type=Path, required=True, help="the BMW-NBT-Emulator folder")
    args, rest = parser.parse_known_args()
    emulator = args.emulator.resolve()
    image = emulator / OUTPUT
    runner = emulator / "work/graphics-port/hmi-runner"
    if not image.is_file():
        raise SystemExit("no image yet: run make_emulator_image.py first (%s)" % image)
    if not (runner / "viewer.py").is_file():
        raise SystemExit("not a BMW-NBT-Emulator folder: %s" % emulator)
    os.chdir(emulator)
    sys.path.insert(0, str(runner))
    import viewer
    viewer.DEFAULT_IFS = image
    viewer.DEFAULT_PROFILE_FILES = (image,) + tuple(viewer.DEFAULT_PROFILE_FILES[1:])
    sys.argv = [str(runner / "viewer.py"), "--original", *rest]
    viewer.main()


if __name__ == "__main__":
    main()
