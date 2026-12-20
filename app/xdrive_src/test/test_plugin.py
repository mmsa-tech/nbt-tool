# SPDX-License-Identifier: GPL-3.0-only
"""Host test of the plugin's helper call and parsing (xdrive_plugin.cpp built with -DNBT_XD_HOSTTEST)."""
import os
import subprocess
import sys
from pathlib import Path

PLUGIN = Path(__file__).resolve().parent / "plugin_host"
FAILED = []


def case(name, op, want, **env):
    e = {k: v for k, v in os.environ.items() if not k.startswith("FAKE_")}
    e.update({k: str(v) for k, v in env.items()})
    out = subprocess.run([str(PLUGIN), str(op)], env=e, capture_output=True, text=True, timeout=60).stdout
    lines = dict(l.split(None, 1) for l in out.splitlines() if l.split(None, 1)[0] in ("MODE", "STATUS", "CAR")
                 and len(l.split(None, 1)) == 2)
    bad = [k for k, v in want.items() if v not in lines.get(k, "")]
    print(("ok   " if not bad else "FAIL ") + name)
    if bad:
        FAILED.append(name)
        print(out)


case("page read", 0, {"MODE": "xDrive: ON (AWD)", "STATUS": "Ready", "CAR": "X3 F25"})
case("xDrive OFF", 1, {"MODE": "OFF (RWD)", "STATUS": "RWD engaged"})
case("xDrive ON", 2, {"MODE": "ON (AWD)", "STATUS": "AWD restored"}, FAKE_MODE="RWD")
case("blocked not in P", 1, {"STATUS": "Blocked: select P", "CAR": "not P"}, FAKE_PARK=0)
case("no tunnel", 0, {"STATUS": "No connection to the car"}, FAKE_NOTUNNEL=1)
case("helper missing", 0, {"MODE": "unknown", "STATUS": "Helper gave no answer"}, FAKE_HELPER_MISSING=1)
print("\n%d failed" % len(FAILED) if FAILED else "\nall passed")
sys.exit(1 if FAILED else 0)
