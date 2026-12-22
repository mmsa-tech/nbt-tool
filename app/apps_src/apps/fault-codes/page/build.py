# SPDX-License-Identifier: GPL-3.0-only
# build the fault memory page, its native iDrive resources, MMSA TECH's nbt_faults reader and the fault texts
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
APP = HERE.parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "tools" / "build"))
from idrive_page import build
from page_layout import TEXTS, images, write
from session_log import build_session_log
import qnx_toolchain as qnx


def programs(args, staging):
    reader = staging / "nbt_faults"
    lib = qnx.sdp_root() / "qnx6/x86/lib"
    qnx.compile_program(reader, [APP / "reader/nbt_faults.c", ROOT / "platform/most-link/most_link.c"],
                        [qnx.DSI_LIB, lib / "libsocket.so.2"])
    shutil.copyfile(APP / "texts/dtc-texts.txt", staging / "dtc-texts.txt")
    shutil.copyfile(APP / "texts/faults.db", staging / "faults.db")
    build_session_log(staging / "nbt_log")
    return ("nbt_faults", "nbt_log")


if __name__ == "__main__":
    qnx.use_toolchain()
    build(HERE, "FaultCodes", ["entry.cpp", "page.cpp", "draw.cpp", "screen_calls.cpp", "operations.cpp",
                              "records.cpp", "reader.cpp", "subscriptions.cpp", "timers.cpp"], TEXTS, images(),
          layout=write, programs=programs)
