# SPDX-License-Identifier: GPL-3.0-only
# build nbt_log, the program that writes a page's log to files; for the test on QNX: session_log.py <folder>
from pathlib import Path
import subprocess
import sys

import qnx_toolchain as qnx

REPOSITORY = Path(__file__).resolve().parents[2]
SHORT_TIMES = ["-DTICK_MS=50", "-DFIRST_SAVE_MS=300", "-DSAVE_MS=1000", "-DQUIET_SAVE_MS=500", "-DDISK_RETRY_MS=500"]


def compile_c(binary, sources, options=()):
    defines = [o for o in options if o.startswith("-D")]
    qnx.compile_program(binary, [REPOSITORY / "platform/session-log" / name for name in sources], defines=defines)


def build_session_log(binary, options=()):
    compile_c(binary, ("nbt_log.c", "lines.c", "disk.c"), options)


if __name__ == "__main__":
    folder = Path(sys.argv[1]).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    qnx.use_toolchain()
    build_session_log(folder / "nbt_log", SHORT_TIMES)
    compile_c(folder / "test_feed", ("test_feed.c",))
