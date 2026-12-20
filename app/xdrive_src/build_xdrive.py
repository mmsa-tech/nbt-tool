# SPDX-License-Identifier: GPL-3.0-only
"""Rebuild xDrive mode for NBT_Tool: the helper nbt_xdrive and the iDrive plugin NbtXdMode -> ..\\xdrive\\

    py -3 build_xdrive.py               car build -> ..\\xdrive\\ (what NBT_Tool installs)
    py -3 build_xdrive.py --emulator    plugin for the emulator (logs to /dev/ser1) -> .\\emulator\\
    python3 build_xdrive.py --test      Linux only: also the host test programs, then runs the tests

Compiler: Zig 0.15.2 - "pip install ziglang==0.15.2" (or set NBT_ZIG to a zig.exe).
Links against the car's libraries kept here: libsys_dsi_base.so.2 (/opt/sys/lib, NBT_M15392A) and
hmi-libs\\libAppFramework.A.so, libCoreFramework.A.so (emulator image, NBT 003_009_004).
Freestanding (no QNX SDK): the C functions resolve at load time from the NBT's libc.
"""
import os
import subprocess
import sys
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
TEXTS = {1: "xDrive mode", 4: "xDrive OFF (RWD)", 5: "xDrive ON (AWD)", 7: "Refresh"}   # the page stays English
LANGS = ["de", "en-UK", "en-US", "es-US", "es-ES", "fr-FR", "fr-CA", "it", "pt", "ru", "cs"]
PLUGIN_FLAGS = ["-target", "x86-linux-gnu", "-mcpu=pentium4", "-mstackrealign", "-ffreestanding", "-fno-builtin",
                "-fno-stack-protector", "-fno-exceptions", "-fno-rtti", "-fno-sized-deallocation",
                "-fno-threadsafe-statics", "-fno-use-cxa-atexit", "-g0", "-nostdlib", "-fPIC", "-O2", "-shared",
                "-fvisibility=hidden", "-fno-unwind-tables", "-fno-asynchronous-unwind-tables", "-Wall",
                "-Wl,--hash-style=sysv", "-Wl,-z,norelro", "-Wl,--allow-shlib-undefined", "-Wl,-s",
                "-Wl,-soname,libNbtXdMode.so"]
HELPER_CC = ["-target", "x86-freestanding-none", "-c", "-mcpu=pentium4", "-mstackrealign", "-ffreestanding",
             "-fno-builtin", "-fno-stack-protector", "-fno-pic", "-O2", "-Wall", "-fno-asynchronous-unwind-tables",
             "-fno-unwind-tables"]
HELPER_LD = ["-m", "elf_i386", "-e", "_start", "--dynamic-linker=/usr/lib/ldqnx.so.2", "--hash-style=sysv",
             "-z", "norelro", "--no-rosegment", "-z", "noseparate-code", "-z", "nognustack",
             "--image-base=0x8048000", "--allow-shlib-undefined", "--no-as-needed", "-s"]


def zig():
    if os.environ.get("NBT_ZIG"):
        return [os.environ["NBT_ZIG"]]
    return [sys.executable, "-m", "ziglang"]


def run(args):
    print(" ".join(map(str, args)))
    subprocess.run([str(a) for a in args], check=True)


def helper(build):
    build.mkdir(exist_ok=True)
    run(zig() + ["cc", "-target", "x86-linux-gnu", "-nostdlib", "-shared", "-fPIC", "-w", "-Wl,-soname,libc.so.3",
                 "-o", build / "libc.so.3", HERE / "test" / "libc_stub.c"])
    run(zig() + ["cc"] + HELPER_CC + ["-o", build / "nbt_xdrive.o", HERE / "nbt_xdrive.c"])
    run(zig() + ["ld.lld"] + HELPER_LD + ["-o", build / "nbt_xdrive", build / "nbt_xdrive.o", build / "libc.so.3",
                                         HERE / "libsys_dsi_base.so.2"])
    return (build / "nbt_xdrive").read_bytes()


def plugin(out, emulator):
    tree = ET.parse(HERE / "NbtXdMode.xml")
    ids = [int(e.attrib["id"]) for e in tree.iter() if "id" in e.attrib and e.tag != "property"]
    assert len(ids) == len(set(ids)), "duplicate ids in NbtXdMode.xml"
    run(zig() + ["c++"] + (["-DNBT_XD_EMULATOR"] if emulator else []) + PLUGIN_FLAGS + [
        "-o", out / "libNbtXdMode.so", HERE / "xdrive_plugin.cpp",
        HERE / "hmi-libs" / "libAppFramework.A.so", HERE / "hmi-libs" / "libCoreFramework.A.so"])
    for name in ("NbtXdMode.xml", "NbtXdMode.manifest"):
        (out / name).write_bytes((HERE / name).read_bytes())
    with zipfile.ZipFile(out / "NbtXdMode_ALL_Texts.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for lang in LANGS:
            z.writestr(lang + ".txt", "100000=" + lang + "\n" + "".join("%d=%s\n" % kv for kv in sorted(TEXTS.items())))
    with zipfile.ZipFile(out / "NbtXdMode_ALL_Images.zip", "w"):
        pass


def tests():
    t = HERE / "test"
    run(zig() + ["cc", "-target", "x86-linux-musl", "-static", "-O2", "-Wall", "-DMOST_HOST", "-o",
                 t / "nbt_xdrive_host", HERE / "nbt_xdrive.c", t / "fake_car.c"])
    run(zig() + ["c++", "-O2", "-Wall", "-DNBT_XD_HOSTTEST", '-DNBT_XD_HELPER="%s"' % (t / "fake_helper.sh"),
                 "-o", t / "plugin_host", HERE / "xdrive_plugin.cpp"])
    run([sys.executable, t / "test_helper.py"])
    run([sys.executable, t / "test_plugin.py"])


def main():
    emulator = "--emulator" in sys.argv
    out = HERE / "emulator" if emulator else HERE.parent / "xdrive"
    out.mkdir(exist_ok=True)
    plugin(out, emulator)
    if not emulator:
        data = helper(HERE / "build")
        (out / "nbt_xdrive").write_bytes(data)
        print("built", out / "nbt_xdrive", len(data), "bytes")
    print("built", out / "libNbtXdMode.so", (out / "libNbtXdMode.so").stat().st_size, "bytes,",
          "emulator" if emulator else "car", "build")
    if "--test" in sys.argv:
        tests()


if __name__ == "__main__":
    main()
