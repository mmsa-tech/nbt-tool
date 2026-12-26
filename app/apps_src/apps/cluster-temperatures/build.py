# SPDX-License-Identifier: GPL-3.0-only
# build the Cluster temperatures page and nbt_dials, the program that draws in the instrument cluster
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tools/build"))
from idrive_page import build
from session_log import build_session_log
import qnx_toolchain as qnx


def programs(args, staging):
    lib = qnx.sdp_root() / "qnx6/x86/lib"
    sources = [HERE / "program" / name for name in ("nbt_dials.c", "dials.c")]
    qnx.compile_program(staging / "nbt_dials", [*sources, ROOT / "platform/most-link/most_link.c"],
                        [qnx.DSI_LIB, lib / "libsocket.so.2"])
    build_session_log(staging / "nbt_log")
    return ("nbt_dials", "nbt_log")


if __name__ == "__main__":
    qnx.use_toolchain()
    sys.argv += ["--out", str(ROOT / "build/cluster-temperatures")]
    build(HERE / "page", "ClusterTemps", ["page.cpp"], ("Cluster temperatures",), None,
          layout=lambda xml: shutil.copyfile(HERE / "page/ClusterTemps.xml", xml), programs=programs)
