# SPDX-License-Identifier: GPL-3.0-only
"""Scenario tests of nbt_xdrive against the simulated car (test/fake_car.c). Linux only:
    python build_xdrive.py      (builds test/nbt_xdrive_host)
    python test/test_helper.py
Every blocked case also checks that no write (2E) reached the car."""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HOST = Path(__file__).resolve().parent / "nbt_xdrive_host"
FAILED = []


def run(cmd, **env):
    log = tempfile.NamedTemporaryFile(delete=False).name
    e = {k: v for k, v in os.environ.items() if not k.startswith("FAKE_")}
    e.update({k: str(v) for k, v in env.items()}, FAKE_LOG=log)
    p = subprocess.run([str(HOST)] + cmd.split(), env=e, capture_output=True, text=True, timeout=40)
    reqs = Path(log).read_text()
    os.unlink(log)
    return p.returncode, p.stdout, reqs


def case(name, cmd, rc, must=(), wrote=None, **env):
    code, out, reqs = run(cmd, **env)
    problems = []
    if code != rc:
        problems.append("exit %s, wanted %s" % (code, rc))
    for text in must:
        if text not in out:
            problems.append("missing %r" % text)
    writes = reqs.count("29: 2E DB E1")
    if wrote is not None and writes != wrote:
        problems.append("%d writes, wanted %d" % (writes, wrote))
    print(("ok   " if not problems else "FAIL ") + name + ("" if not problems else ": " + "; ".join(problems)))
    if problems:
        FAILED.append(name)
        print(out)


case("check F25", "check", 0, ["XD STATUS Verified", "XD MODE AWD", "UI_STATUS Ready"], 0)
case("check unknown car is read only", "check", 0, ["Diagnostic only", "UI_STATUS Read only"], 0, FAKE_DSC="0F9999")
case("rwd F25", "rwd", 0, ["XD ACTION accepted", "XD MODE RWD"], 1)
case("awd from RWD", "awd", 0, ["XD ACTION accepted", "XD MODE AWD", "AWD restored"], 1, FAKE_MODE="RWD")
case("rwd when already RWD", "rwd", 0, ["XD ACTION already", "Already RWD"], 0, FAKE_MODE="RWD")
case("rwd from unknown mode", "rwd", 2, ["car is not in AWD now"], 0, FAKE_MODE="ODD")
case("awd from unknown mode", "awd", 0, ["XD ACTION accepted"], 1, FAKE_MODE="ODD")
case("awd when already AWD", "awd", 0, ["XD ACTION already"], 0)
case("rwd unknown car", "rwd", 2, ["not on the verified list"], 0, FAKE_EGS="0F1F20")
case("rwd moving", "rwd", 2, ["car is moving"], 0, FAKE_SPEED=5)
case("awd moving", "awd", 2, ["car is moving"], 0, FAKE_SPEED=5, FAKE_MODE="RWD")
case("rwd not in P", "rwd", 2, ["select P"], 0, FAKE_PARK=0)
case("rwd engine off", "rwd", 2, ["start the engine"], 0, FAKE_RPM=0)
case("rwd DME silent", "rwd", 2, ["speed unknown"], 0, FAKE_SILENT="12")
case("rwd EGS silent", "rwd", 2, ["unit did not answer"], 0, FAKE_SILENT="18")
case("rwd LMV silent", "rwd", 2, ["unit did not answer"], 0, FAKE_SILENT="19")
case("rwd segmented answers", "rwd", 0, ["XD ACTION accepted"], 1, FAKE_SEG=1)
case("rwd with response pending", "rwd", 0, ["XD ACTION accepted"], 1, FAKE_PENDING=1)
case("rwd with other devices talking", "rwd", 0, ["XD ACTION accepted"], 1, FAKE_NOISE=1)
case("rwd DSC keeps its mode", "rwd", 3, ["XD ACTION unconfirmed", "read-back differs"], 1, FAKE_STUCK=1)
case("rwd DSC refuses", "rwd", 3, ["refused NRC 31", "NRC 31"], 1, FAKE_NRC="31")
case("tunnel refuses", "rwd", 2, ["unit did not answer"], 0, FAKE_REFUSE=1)
case("no tunnel", "check", 4, ["no MOST diagnosis tunnel", "UI_STATUS No connection"], 0, FAKE_NOTUNNEL=1)
case("bad command", "drift", 2, ["usage"], 0)

# busy: a live lock blocks, a stale one is taken over
lock = Path("/tmp/nbt_xdrive.lock")
sleeper = subprocess.Popen(["sleep", "30"])
lock.write_text(str(sleeper.pid))
case("busy", "check", 5, ["XD ERROR busy"], 0)
sleeper.kill()
sleeper.wait()
case("stale lock taken over", "check", 0, ["UI_STATUS Ready"], 0)
if lock.exists():
    FAILED.append("lock left behind")
    print("FAIL lock file left behind")

print("\n%d failed" % len(FAILED) if FAILED else "\nall passed")
sys.exit(1 if FAILED else 0)
