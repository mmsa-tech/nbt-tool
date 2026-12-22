# SPDX-License-Identifier: GPL-3.0-only
"""PC test of nbt_faults with a fake car (test_fake_car.h), its output read by the page's own parser.

    py -3.13 -B apps/fault-codes/reader/test_reader_host.py
"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
APP = HERE.parent


def build(work):
    env = dict(os.environ, ZIG_GLOBAL_CACHE_DIR=str(work / "zig"), ZIG_LOCAL_CACHE_DIR=str(work / "zig"))
    zig = [sys.executable, "-m", "ziglang"]
    subprocess.run(zig + ["cc", "-target", "x86_64-windows-gnu", "-O1", "-Wall", "-DFAULTS_HOST", "-I", str(ROOT),
                          "-o", str(work / "reader.exe"), str(HERE / "nbt_faults.c")], check=True, env=env)
    subprocess.run(zig + ["c++", "-target", "x86_64-windows-gnu", "-std=gnu++11", "-Wall", "-I", str(ROOT), "-o",
                          str(work / "parse.exe"), str(APP / "page/test_parse_host.cpp"),
                          str(APP / "page/records.cpp")], check=True, env=env)


def run(work, args, car="", lock="", clear="", codes=""):
    env = dict(os.environ, FAKE_CAR=car, FAKE_LOCK=lock, FAKE_CLEAR=clear, FAKE_CODES=codes)
    (work / "fake-requests.txt").unlink(missing_ok=True)
    subprocess.run([str(work / "reader.exe"), str(work)] + args, cwd=work, env=env)
    kind = args[0]
    parse = [str(work / "parse.exe"), str(work / "fault-codes.result"), kind, args[-1]]
    if kind == "clear":
        parse.append(args[1])
    out = subprocess.run(parse, cwd=work, capture_output=True, text=True).stdout
    requests = (work / "fake-requests.txt").read_text().splitlines() if (work / "fake-requests.txt").exists() else []
    return out, requests


def main():
    work = Path(tempfile.mkdtemp(prefix="nbt_faults_"))
    failures = []

    def check(name, ok, detail=""):
        print(("PASS " if ok else "FAIL ") + name + ("" if ok else "\n" + detail))
        if not ok:
            failures.append(name)

    try:
        build(work)
        shutil.copyfile(APP / "texts/dtc-texts.txt", work / "dtc-texts.txt")
        shutil.copyfile(APP / "texts/faults.db", work / "faults.db")
        car = "12:2,29:0,18:R,63:1,01:45,00:1"
        out, req = run(work, ["read", "7"], car)
        check("read without a list searches every address", sum(1 for r in req if r.endswith("22 F1 50")) == 108, out)
        check("only answering units listed, NBT first", out.splitlines()[1].startswith("slot 0 unit 63"), out)
        check("six units, the junction box 00 too", out.count("slot ") == 6 and "unit 00 state 1 count 1" in out and "valid 1 ending 0" in out, out)
        check("names from the texts", "unit 29 state 1 count 0 omitted 0 name Stability control (DSC)" in out, out)
        check("refusal kept", "unit 18 state 3" in out, out)
        check("40 of 45 faults and 5 omitted", "unit 01 state 1 count 40 omitted 5" in out, out)
        units = (work / "units").read_text().split()
        check("units file written", units == ["63", "00", "01", "12", "18", "29"], str(units))
        check("only read services sent", all(r.split()[1] in ("22", "19") for r in req), str(set(req)))
        out, req = run(work, ["read", "8"], "12:0,29:0")
        check("next read asks only the listed units", len(req) <= 2 * 6 and not any(r.startswith("02 ") for r in req),
              str(req))
        check("listed unit that is silent shows no reply", "unit 63 state 2" in out and "unit 18 state 2" in out, out)
        out, req = run(work, ["search", "9"], "12:1")
        check("search renews the list", (work / "units").read_text().split() == ["12"], out)
        out, req = run(work, ["read", "10"], car, lock="busy")
        check("busy lock: units reported busy, nothing sent over MOST", "state 5" in out and
              all(r.startswith("63 ") for r in req), out + str(req))
        out, req = run(work, ["clear", "29", "999999999", "11"], car)
        check("clear sent once and the unit read again", req.count("29 14 FF FF FF") == 1 and "outcome cleared" in out
              and "unit 29 state 1" in out, out + str(req))
        out, req = run(work, ["clear", "29", "500", "12"], car)
        check("late clear not sent", not any(" 14 " in r for r in req) and "blocked-late" in out, out + str(req))
        out, req = run(work, ["clear", "29", "999999999", "13"], car, lock="busy")
        check("clear with the lock held not sent", not any(" 14 " in r for r in req) and "blocked-busy" in out, out)
        out, req = run(work, ["clear", "29", "999999999", "14"], car, clear="refuse")
        check("refused clear reported", "outcome refused-22" in out, out)
        out, req = run(work, ["clear", "F4", "999999999", "15"], car)
        check("unit outside 00..EF refused", not req, out)
        out, req = run(work, ["clear", "00", "999999999", "16"], car)
        check("clear of unit 00", req.count("00 14 FF FF FF") == 1 and "outcome cleared" in out, out)
        out, req = run(work, ["search", "17"], "12:2,13:1", codes="138205,002A63")
        check("a known variant is named", "type 12 [MEVD17.2.4 N20]" in out, out)
        check("text of this variant", "fault 12 138205 2 Active air-flap control (AKKS), system: Position deviation "
              "detected" in out, out)
        check("code the variant does not have is marked", "fault 12 002A63 1 Oxygen sensor heat" in out, out)
        check("unknown variant: the address's text, marked", "type 13 []" in out and "fault 13 138205 1 " in out, out)
        out, req = run(work, ["search", "18"], "12:1", codes="FFFFF0")
        check("unknown code has no text", "fault 12 FFFFF0 0 \n" in out, out)
        whole = (work / "faults.db").read_bytes()
        (work / "faults.db").write_bytes(whole[:-1])
        out, req = run(work, ["search", "19"], "12:1", codes="119301")
        check("a cut database is not used", "valid 1" in out and "fault 12 119301 2" not in out, out)
        (work / "faults.db").unlink()
        out, req = run(work, ["search", "20"], "12:1", codes="119001")
        check("without the database: our own texts", "fault 12 119001 1 Fuel rail pressure sensor shorted" in out, out)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    print("%d failed" % len(failures))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
