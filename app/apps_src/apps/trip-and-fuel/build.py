# SPDX-License-Identifier: GPL-3.0-only
# build the Trip and Fuel page and its two QNX programs
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "build/trip-and-fuel"
NAME = "TripAndFuel"
sys.path.insert(0, str(ROOT / "tools/build"))
sys.path.insert(0, str(ROOT / "platform/sport-page/panel"))
sys.path.insert(0, str(HERE / "panel"))
from layout import Panel
import qnx_toolchain as qnx
from idrive_page import write_texts, build_images, build_library, write_symbols
from session_log import build_session_log

PROGRAMS = ("nbt_sport", "nbt_trip", "nbt_log")


def page(args, stage):
    shared = ROOT / "platform/sport-page"
    files = ("page.cpp", "visit.cpp", "subscriptions.cpp", "reports.cpp", "tick.cpp", "settings.cpp")
    sources = [HERE / "page/entry.cpp", *(shared / f for f in files)]
    library = stage / f"lib{NAME}.so"
    nm, providers = build_library(args, library, sources)
    write_symbols(library, nm, providers, stage / "symbols.txt")
    build_images(stage / f"{NAME}_ALL_Images.zip", Panel().generate(stage / f"{NAME}.xml"))
    shutil.copyfile(HERE / f"page/{NAME}.manifest", stage / f"{NAME}.manifest")
    write_texts(stage / f"{NAME}_ALL_Texts.zip", ("Trip and Fuel", "Trip and Fuel"), stage / f"{NAME}.xml")


def trip_program(binary):
    sources = [HERE / "reader/nbt_trip.cpp", ROOT / "platform/most-link/most_link.c"]
    qnx.compile_program(binary, sources, [qnx.DSI_LIB])


def package(stage, folder):
    payload = folder / "payload"
    payload.mkdir(exist_ok=True)
    with ZipFile(folder / f"{NAME}.zip", "w") as archive:
        for path in sorted(stage.iterdir()):
            if path.name != "symbols.txt":
                info = ZipInfo(f"{NAME}/" + path.name)
                info.create_system = 3
                info.external_attr = (0o100755 if path.name in PROGRAMS else 0o100644) << 16
                archive.writestr(info, path.read_bytes(), compress_type=ZIP_DEFLATED)
            path.replace(payload / path.name)


def main():
    parser = argparse.ArgumentParser()
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--hu", type=Path, help="root of the extracted NBT filesystem")
    source.add_argument("--fw", type=Path, default=qnx.HMI_LIBS_DIR, help="two Classic framework libraries")
    args = parser.parse_args()
    args.sdp = qnx.sdp_root()
    args.fw = (args.hu / "opt/hmi/lib" if args.hu else args.fw).resolve()
    qnx.use_toolchain()
    folder = OUT / "page"
    folder.mkdir(exist_ok=True, parents=True)
    os.environ["TMP"] = os.environ["TEMP"] = str(folder)
    reader = [ROOT / "platform/sport-reader/build.py", "--files", HERE / "reader/files.cpp", "--out", OUT / "reader"]
    subprocess.run([sys.executable, "-B", *reader], cwd=ROOT, check=True)
    with tempfile.TemporaryDirectory(dir=folder) as temp:
        stage = Path(temp)
        page(args, stage)
        shutil.copyfile(OUT / "reader/nbt_sport", stage / "nbt_sport")
        build_session_log(stage / "nbt_log")
        trip_program(stage / "nbt_trip")
        package(stage, folder)
    print(folder / f"{NAME}.zip")


if __name__ == "__main__":
    main()
