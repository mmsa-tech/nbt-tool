# SPDX-License-Identifier: GPL-3.0-only
# build the identification reader: the Sport reader with the table in files.cpp
# usage: python platform/ecu-identify/build.py --out build/ecu-identify
import argparse
from pathlib import Path
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def main():
    parser = argparse.ArgumentParser(description="Build nbt_identify")
    parser.add_argument("--out", type=Path, default=ROOT / "build" / "ecu-identify")
    args = parser.parse_args()
    out = args.out.resolve()
    reader = [ROOT / "platform/sport-reader/build.py", "--files", HERE / "files.cpp", "--out", out]
    subprocess.run([sys.executable, "-B", *[str(part) for part in reader]], cwd=ROOT, check=True)
    shutil.copyfile(out / "nbt_sport", out / "nbt_identify")
    print(f"Built {out / 'nbt_identify'}")


if __name__ == "__main__":
    main()
