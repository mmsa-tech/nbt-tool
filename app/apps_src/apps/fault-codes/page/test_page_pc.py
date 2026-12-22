# SPDX-License-Identifier: GPL-3.0-only
"""The page's tests on a Windows PC: records, clear permission and what the screens show.

    py -3 -B test_page_pc.py        (needs: pip install ziglang==0.15.2)
"""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import sys
import tempfile

PAGE = Path(__file__).resolve().parent
ROOT = PAGE.parents[2]
TESTS = {
    "test_records_host": ["records"],
    "test_permission_host": [],
    "test_screens_host": ["page", "draw", "screen_calls", "operations", "records"],
}


def run(name, work):
    program = work / (name + ".exe")
    sources = [PAGE / (part + ".cpp") for part in (name, *TESTS[name])]
    shim = ["-include", str(PAGE / "test_windows.h"), "-I", str(work)] if name == "test_screens_host" else []
    built = subprocess.run([sys.executable, "-m", "ziglang", "c++", "-target", "x86_64-windows-gnu", "-std=gnu++11",
                            "-Wall", "-Wextra", "-UNDEBUG", *shim, "-I", str(ROOT), "-o", str(program),
                            *map(str, sources)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if built.returncode:
        return name, False, built.stderr
    try:
        done = subprocess.run([str(program)], cwd=work, capture_output=True, text=True, timeout=20)
    except subprocess.TimeoutExpired as hung:
        return name, False, "no end within 20 s\n%s" % hung.stdout
    return name, not done.returncode, done.stdout + done.stderr


def main():
    with tempfile.TemporaryDirectory() as folder:
        work = Path(folder)
        # no shared memory on the PC: the log opens none there
        (work / "sys").mkdir()
        (work / "sys/mman.h").write_text("")
        with ThreadPoolExecutor() as pool:
            results = list(pool.map(lambda name: run(name, work), TESTS))
    for name, good, output in results:
        print("PASS" if good else "FAIL", name, "" if good else "\n" + output[-6000:])
    return 0 if all(good for _, good, _ in results) else 1


if __name__ == "__main__":
    sys.exit(main())
