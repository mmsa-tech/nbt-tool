# SPDX-License-Identifier: GPL-3.0-only
# build the fault memory reader for QNX x86
import argparse
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SOURCES = ("main.cpp", "scan.cpp", "protocol.cpp", "most_wire.cpp", "most_transport.cpp", "most_callbacks.cpp",
           "hsfz.cpp", "files.cpp", "records.cpp", "texts.cpp")
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "tools/build"))
import qnx_toolchain as qnx
from session_log import build_session_log


def main():
    parser = argparse.ArgumentParser(description="Build the standalone QNX nbt_faults reader")
    parser.add_argument("--out", type=Path, default=ROOT / "build/fault-codes/reader")
    out = parser.parse_args().out.resolve()
    if ROOT / "build" not in out.parents:
        parser.error("--out must be under build/ in the repository")
    out.mkdir(parents=True, exist_ok=True)
    qnx.use_toolchain()
    for name in ("TMP", "TEMP", "TMPDIR"):
        os.environ[name] = str(out)
    most = ROOT / "platform/most-dsi"
    sources = [HERE / name for name in SOURCES] + [most / "dsi_client.cpp", most / "most/client.cpp"]
    binary = out / "nbt_faults"
    command = [qnx.tool("qcc"), *qnx.CXX_FLAGS, "-I" + most.as_posix(), "-I" + ROOT.as_posix(),
               *(source.as_posix() for source in sources), "-o", binary.as_posix(), "-lsocket", "-lm"]
    subprocess.run(command, cwd=out, check=True)
    print(f"Built {binary} ({binary.stat().st_size} bytes)")
    build_session_log(out / "nbt_log")


if __name__ == "__main__":
    main()
