# SPDX-License-Identifier: GPL-3.0-only
"""Build every iDrive app for NBT Tool and put the files NBT Tool installs into app/apps/<Plugin>/.

    py -3.13 -B build_all.py            all apps
    py -3.13 -B build_all.py fault-codes     one app (its folder name under apps/)

Needs Zig (pip install ziglang==0.15.2), Pillow and the local QNX 6.5 SDK (see tools/build/qnx_toolchain.py).
Each binary is checked: every import must come from a library the NBT has. app/apps/apps.json lists the files,
their sizes and POSIX cksums; NBT Tool checks them before and after copying.
"""
import json
from pathlib import Path
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "apps"
sys.path.insert(0, str(HERE / "tools/build"))
import qnx_toolchain as qnx
from imports_check import check, needed

LOG_NAMES = {"fault-codes": "fault-codes"}
# folder, plugin, build output; the Etch connector id is in the manifest
APPS = [
    ("fault-codes", "FaultCodes", "build/fault-codes/payload"),
]


# the libraries a program or page may need, all present on the NBT
NBT_LIBS = {"libc.so.3", "libm.so.2", "libsocket.so.2", "libsys_dsi_base.so.2", "libcpp-ne.so.4",
            "libAppFramework.A.so", "libCoreFramework.A.so"}


def posix_cksum(data):
    crc = 0
    for byte in data:
        crc ^= byte << 24
        for _ in range(8):
            crc = (crc << 1) ^ 0x04C11DB7 if crc & 0x80000000 else crc << 1
            crc &= 0xFFFFFFFF
    length = len(data)
    while length:
        crc ^= (length & 0xFF) << 24
        for _ in range(8):
            crc = (crc << 1) ^ 0x04C11DB7 if crc & 0x80000000 else crc << 1
            crc &= 0xFFFFFFFF
        length >>= 8
    return (~crc) & 0xFFFFFFFF


def build(folder):
    script = HERE / "apps" / folder / ("page/build.py" if folder == "fault-codes" else "build.py")
    extra = ["--out", str(HERE / "build/fault-codes")] if folder == "fault-codes" else []
    subprocess.run([sys.executable, "-B", str(script), *extra], cwd=HERE, check=True)


def verify(payload):
    sdk = qnx.sdp_root() / "qnx6/x86/lib"
    providers = [sdk / "libc.so.3", sdk / "libm.so.2", sdk / "libsocket.so.2", sdk / "libcpp-ne.so.4", qnx.DSI_LIB,
                 qnx.HMI_LIBS_DIR / "libAppFramework.A.so", qnx.HMI_LIBS_DIR / "libCoreFramework.A.so"]
    for path in sorted(payload.iterdir()):
        data = path.read_bytes()
        if data[:4] != b"\x7fELF":
            continue
        check(path, providers)
        extra = set(needed(data)) - NBT_LIBS
        if extra:
            raise SystemExit("%s needs libraries the NBT lacks: %s" % (path, ", ".join(sorted(extra))))


def stage(folder, plugin, built):
    payload = HERE / built
    verify(payload)
    target = OUT / plugin
    if target.exists():
        shutil.rmtree(target)
    target.mkdir(parents=True)
    files = []
    for path in sorted(payload.iterdir()):
        if path.name == "symbols.txt":
            continue
        data = path.read_bytes()
        shutil.copyfile(path, target / path.name)
        files.append({"name": path.name, "size": len(data), "cksum": posix_cksum(data),
                      "exec": data[:4] == b"\x7fELF" and not path.name.endswith(".so")})
    manifest = (payload / (plugin + ".manifest")).read_text(encoding="utf-8")
    etch = int(manifest.split("<id>")[1].split("</id>")[0])
    info = json.loads((HERE / "apps" / folder / "app.json").read_text(encoding="utf-8"))
    # the page imports that the NBT's own framework libraries must export (checked on the car before install)
    framework = sorted(line.split()[1] for line in (payload / "symbols.txt").read_text(encoding="ascii").splitlines()
                       if line.split()[0] in ("libAppFramework.A.so", "libCoreFramework.A.so"))
    return {"folder": folder, "plugin": plugin, "name": info["name"], "description": info["description"],
            "etch": etch, "log": LOG_NAMES[folder], "files": files, "framework": framework,
            "channels": None}


def main():
    qnx.use_toolchain()
    wanted = sys.argv[1:] or [folder for folder, _, _ in APPS]
    index_path = OUT / "apps.json"
    index = json.loads(index_path.read_text(encoding="utf-8")) if index_path.exists() else {"apps": []}
    entries = {entry["plugin"]: entry for entry in index["apps"]}
    for folder, plugin, built in APPS:
        if folder in wanted:
            build(folder)
            entries[plugin] = stage(folder, plugin, built)
    order = [plugin for _, plugin, _ in APPS]
    index = {"upstream": (HERE / "UPSTREAM_COMMIT.txt").read_text(encoding="ascii").strip(),
             "apps": [entries[p] for p in order if p in entries]}
    index_path.write_text(json.dumps(index, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print("apps ready in", OUT)


if __name__ == "__main__":
    main()
