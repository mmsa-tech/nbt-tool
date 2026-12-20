# SPDX-License-Identifier: GPL-3.0-only
# build every app and stage it for the installer app: the pages, their readers, then build/payload/
# usage: python tools/build/build_manager_payload.py [--hmi-libs local/hmi-libs]
import argparse
from pathlib import Path
import shutil
import subprocess
import sys

REPOSITORY = Path(__file__).resolve().parents[2]
BOOST_AND_TORQUE = REPOSITORY / "apps" / "boost-and-torque"
BUILD = REPOSITORY / "build" / "boost-and-torque"


def run(*command):
    print("+", " ".join(str(part) for part in command), flush=True)
    subprocess.run([str(part) for part in command], cwd=REPOSITORY, check=True)


def stage_identify():
    built = REPOSITORY / "build/ecu-identify"
    target = REPOSITORY / "build/payload/identify"
    run(sys.executable, "-B", REPOSITORY / "platform/ecu-identify/build.py", "--out", built)
    target.mkdir(parents=True)
    shutil.copyfile(built / "nbt_identify", target / "nbt_identify")


def main():
    parser = argparse.ArgumentParser(description="Build the apps and stage them for the installer app.")
    parser.add_argument("--hmi-libs", type=Path, default=REPOSITORY / "local" / "hmi-libs",
                        help="folder with libAppFramework.A.so and libCoreFramework.A.so from the head unit")
    args = parser.parse_args()
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPOSITORY, text=True).strip()
    (REPOSITORY / "build" / "manager-bundles.json").unlink(missing_ok=True)
    # only what this run stages may end up in the installer
    shutil.rmtree(REPOSITORY / "build" / "payload", ignore_errors=True)
    run(sys.executable, BOOST_AND_TORQUE / "page" / "build.py", "--fw", args.hmi_libs, "--out", BUILD / "page")
    run(sys.executable, "-B", BOOST_AND_TORQUE / "reader" / "build.py", "--out", BUILD / "reader")
    run("node", "manager/tools/stage_payload.js", "boost-and-torque", BUILD / "page", BUILD / "reader" / "nbt_boost",
        BUILD / "reader" / "nbt_log")
    for app in ("boost-sport", "acceleration-timer", "trip-and-fuel", "g-force", "engine-temperatures",
                "tuning-health", "xdrive"):
        run(sys.executable, "-B", REPOSITORY / "apps" / app / "build.py", "--fw", args.hmi_libs)
        run("node", f"apps/{app}/installer/stage.js")
    stage_identify()
    faults = REPOSITORY / "build" / "fault-codes"
    run(sys.executable, "-B", REPOSITORY / "apps/fault-codes/reader/build.py", "--out", faults / "reader")
    run(sys.executable, "-B", REPOSITORY / "apps/fault-codes/page/build.py", "--fw", args.hmi_libs, "--out", faults / "page")
    run("node", "manager/tools/stage_payload.js", "fault-codes", faults / "page", faults / "reader" / "nbt_faults",
        faults / "reader" / "nbt_log", REPOSITORY / "apps/fault-codes/texts/dtc-texts.txt")
    run("node", "manager/tools/verify_payload.js", revision)


if __name__ == "__main__":
    main()
