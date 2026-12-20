"""Cases for check_rules.py: a clean tree passes and every broken rule is reported.

SPDX-License-Identifier: GPL-3.0-only

  python tools/check/test_check_rules.py
"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_rules  # noqa: E402

CLEAN = {
    "platform/clock/clock.h": "// SPDX-License-Identifier: GPL-3.0-only\n// time\nlong now_ms(void);\n",
    "platform/idrive/startup_guard.hpp": "// SPDX-License-Identifier: GPL-3.0-only\n// the startup guard\n",
    "apps/gauges/page/window/window.h": "// SPDX-License-Identifier: GPL-3.0-only\n// the window\n"
                                        '#include "platform/clock/clock.h"\n',
    "apps/gauges/page/window/policy.c": '#include "apps/gauges/page/window/window.h"\n'
                                        '#include "apps/gauges/page/window/rect.h"\n'
                                        "// QNX printf drops non-ASCII bytes from the format string\n"
                                        "static int paused;  // under lock\nint f(void)\n{\n    return paused;\n}\n",
    "apps/gauges/reader/usb.c": '#include "apps/gauges/page/window/window.h"\n#include "apps/gauges/ram_files.h"\n'
                                "struct s {\n    int a;\n};\n",
    "apps/gauges/ram_files.h": '// SPDX-License-Identifier: GPL-3.0-only\n// the app\'s own files\n#define RAM3_G "/fs/ram3/g"\n',
    "apps/gauges/page/flag.c": '#include "apps/gauges/ram_files.h"\nint y = sizeof(RAM3_G);  // "/fs/ram3/y"\n'
                               '/* and "/fs/ram3/z"\n   over two lines */\nint z;\n',
    "platform/most-dsi/most/client.cpp": "// --- foreign code keeps its shape (2026-11-06) ---\n" * 3,
    "apps/gauges/reader/most.hpp": '#include "platform/most-dsi/most/client.hpp"\n',
    "apps/gauges/page/page.cpp": '#include "platform/idrive/startup_guard.hpp"\n',
    "apps/gauges/page/part_x.inc": "// SPDX-License-Identifier: GPL-3.0-only\n// part of x.cpp's translation unit\n\n"
                                   "namespace {\nint f()\n{\n    return 1;\n}\n}  // namespace\n",
    "apps/gauges/reader/system.c": "#include <time.h>\n#include <mbedtls/ssl.h>  // TLS\n#include <stdio.h> /* io */\n",
    "apps/gauges/reader/hidden.c": '/* old: \n#include "apps/timer/page/clock.h" */\nint x;\n',
}

BROKEN = {
    "platform/clock/x.c": ('#include "clock.h"\n', "include without the full path"),
    "platform/clock/y.c": ('#include "apps/gauges/page/window/window.h"\n', "include goes up a layer"),
    "apps/timer/cross.c": ('#include "apps/gauges/reader/reader.h"\n', "an app includes another app"),
    "apps/timer/angle.c": ("#include <apps/gauges/reader/reader.h>\n", "an app includes another app"),
    "apps/timer/bom.c": ('﻿#include "apps/gauges/reader/reader.h"\n', "an app includes another app"),
    "apps/timer/other.c": ('#include "vendor/x/x.h"\n', "include outside the layers"),
    "apps/gauges/x.c": ('#include "apps/gauges/reader/transport.h"\n', "private header of another module"),
    "apps/a/long.c": ("int x;\n" * 151, "file of 151 lines"),
    "apps/a/wide.c": ("int " + "x" * 120 + ";\n", "line of 125 columns"),
    "apps/a/func.c": ("void f(void)\n{\n" + "    g();\n" * 49 + "}\n", "function of 51 lines"),
    "apps/a/block.c": ("// one\n// two\n// three\nint x;\n", "comment longer than 2 lines"),
    "apps/a/date.c": ("int x;  // since 2026-12-08\n", "date in a comment"),
    "apps/a/car.c": ("// car-tested on the F11\nint x;\n", "test or request record"),
    "apps/a/model.c": ("// accepted by iOS 27 on the F07\nint x;\n", "car a change was tried on"),
    "apps/a/user.c": ("int x;  // (user 2026-11-06) wanted\n", "test or request record"),
    "apps/a/history.c": ("// previously in the reader\nint x;\n", "history in a comment"),
    "apps/a/banner.c": ("// --- volume ---\nint x;\n", "decoration in a comment"),
    "apps/a/arrow.c": ("// turn -> rotary\nint x;\n", "decoration in a comment"),
    "apps/a/filler.c": ("// simply ensure it is closed\nint x;\n", "filler word"),
    "apps/a/todo.c": ("// TODO split\nint x;\n", "TODO without an issue number"),
    "apps/a/ram3.c": ('int x = open("/fs/ram3/nbt-x", 0);\n', "/fs/ram3 path outside ram_files.h"),
    "apps/a/retell.c": ("/* this function opens the pipe */\nint x;\n", "comment retells the code"),
    "apps/a/nospace.c": ('#include"platform/clock/clock.h"\n', "write includes as"),
    "apps/a/dots.c": ('#include "platform/idrive/../clock/clock.h"\n', "include with a .. in its path"),
    "apps/a/parent.c": ("#include <../../platform/clock.h>\n", "include with a .. in its path"),
    "apps/a/upper.c": ("#include <Platform/clock/clock.h>\n", "layer paths are written in lower case"),
    "apps/a/dot.c": ("#include <./Platform/clock/clock.h>\n", "layer paths are written in lower case"),
    "apps/a/gap.c": ('#include/**/"platform/clock/clock.h"\n', "write includes as"),
    "apps/a/cont.c": ('#include \\\n"platform/clock/clock.h"\n', "write includes as"),
    "apps/a/junk.c": ("#include <time.h> /* ok */ junk\n", "write includes as"),
    "apps/a/macro.c": ("#define HEADER <platform/clock/clock.h>\n#include HEADER\n", "write includes as"),
}


def run(files):
    with tempfile.TemporaryDirectory() as root:
        check_rules.ROOT = Path(root).resolve()
        for name, text in files.items():
            path = check_rules.ROOT / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        return {name: check_rules.check_file(check_rules.ROOT / name) for name in files}


def found_by_folder_walk():
    """A .inc part under a scanned folder is checked like any other source."""
    with tempfile.TemporaryDirectory() as root:
        check_rules.ROOT = Path(root).resolve()
        part = check_rules.ROOT / "apps/timer/page/part.inc"
        part.parent.mkdir(parents=True)
        part.write_text('#include "apps/gauges/page/clock.h"\n')
        problems = [p for f in check_rules.source_files([check_rules.ROOT / "apps"]) for p in check_rules.check_file(f)]
    return any(p.startswith("apps/timer/page/part.inc:1: an app includes another app") for p in problems)


def main():
    failed = 0
    if not found_by_folder_walk():
        failed += 1
        print("FAIL folder walk: apps/timer/page/part.inc not checked")
    for name, problems in run(CLEAN).items():
        if problems:
            failed += 1
            print("FAIL clean %s: %s" % (name, problems))
    for name, problems in run({n: t for n, (t, _) in BROKEN.items()}).items():
        wanted = BROKEN[name][1]
        if not any(wanted in p for p in problems):
            failed += 1
            print("FAIL %s: wanted '%s', got %s" % (name, wanted, problems))
    print("%d cases, %d failed" % (len(CLEAN) + len(BROKEN) + 1, failed))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
