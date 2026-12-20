# SPDX-License-Identifier: GPL-3.0-only
"""Pack what the CI build needs and cannot be public into one encrypted archive.

The archive holds local/QNX650 (the x86 part of the QNX SDP 6.5.0), local/qnxconfig (its license) and
local/hmi-libs (the head unit's two framework libraries). Upload it somewhere private and set the repository secrets
TOOLCHAIN_URL and TOOLCHAIN_KEY (.github/workflows/build.yml). Needs openssl and tar on PATH (Git Bash has both).

usage: python tools/ci/pack_toolchain.py --hmi-libs <folder> --out <file.enc>   (asks for the password)
"""
import argparse
import getpass
import os
from pathlib import Path
import shutil
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "build"))
import qnx_toolchain as qnx  # noqa: E402

REPOSITORY = qnx.REPOSITORY
STAGE = REPOSITORY / "build" / "ci-toolchain"
HMI_LIBS = ("libAppFramework.A.so", "libCoreFramework.A.so")
HOST = Path("host/win32/x86")  # the CI build runs on Windows
REQUIRED = ("QNX650/host/win32/x86/usr/bin/qcc.exe", "QNX650/host/win32/x86/usr/bin/ntox86-g++.exe",
            "QNX650/host/win32/x86/usr/bin/ntox86-nm.exe", "QNX650/target/qnx6/x86/lib/libc.so.3",
            "QNX650/target/qnx6/x86/lib/libcpp-ne.so.4", "QNX650/target/qnx6/usr/include/stdio.h",
            "qnxconfig/license/licenses") + tuple("hmi-libs/" + name for name in HMI_LIBS)
OTHER_TARGETS = ("ntoarm", "ntomips", "ntoppc", "ntosh", "arm-", "mips-", "powerpc-", "sh-")


def keep_host(path):
    """Host tools for x86 targets only: no IDE, no Photon, no compilers for other processors."""
    parts = path.parts
    if parts[:2] in (("usr", "qde"), ("usr", "photon")) or parts[:1] == ("unsupported",):
        return False
    return not any(part.startswith(OTHER_TARGETS) for part in parts)


def copy_tree(source, target, keep=lambda path: True):
    if not source.is_dir():
        raise SystemExit("missing folder: %s" % source)
    for item in source.rglob("*"):
        relative = item.relative_to(source)
        if item.is_file() and keep(relative):
            destination = target / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(item, destination)


def stage(hmi_libs):
    if STAGE.exists():
        shutil.rmtree(STAGE)
    local = STAGE / "local"
    sdp = qnx.sdp_root()
    copy_tree(sdp / HOST, local / "QNX650" / HOST, keep_host)
    for part in ("x86", "usr/include", "etc"):
        copy_tree(sdp / "target/qnx6" / part, local / "QNX650/target/qnx6" / part)
    copy_tree(qnx.license_root() / "license", local / "qnxconfig/license")
    for name in HMI_LIBS:
        (local / "hmi-libs").mkdir(parents=True, exist_ok=True)
        shutil.copy2(hmi_libs / name, local / "hmi-libs" / name)
    missing = [name for name in REQUIRED if not (local / name).exists()]
    if missing:
        raise SystemExit("the staged toolchain lacks: " + ", ".join(missing))
    return local


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--hmi-libs", type=Path, required=True, help="folder with the two framework libraries")
    parser.add_argument("--out", type=Path, required=True, help="the encrypted archive to write")
    parser.add_argument("--stage-only", action="store_true", help="copy into build/ci-toolchain and stop")
    args = parser.parse_args()
    local = stage(args.hmi_libs)
    print("staged %s" % local)
    if args.stage_only:
        return
    password = getpass.getpass("Archive password: ")
    if not password or password != getpass.getpass("Again: "):
        raise SystemExit("passwords are empty or differ")
    tar = subprocess.Popen(["tar", "-cz", "-C", str(STAGE), "local"], stdout=subprocess.PIPE)
    environment = dict(os.environ, TOOLCHAIN_KEY=password)
    subprocess.run(["openssl", "enc", "-aes-256-cbc", "-pbkdf2", "-iter", "200000", "-salt",
                    "-pass", "env:TOOLCHAIN_KEY", "-out", str(args.out)], stdin=tar.stdout, env=environment, check=True)
    if tar.wait():
        raise SystemExit("tar failed")
    print("wrote %s (%d MB)" % (args.out, args.out.stat().st_size // 1_000_000))


if __name__ == "__main__":
    main()
