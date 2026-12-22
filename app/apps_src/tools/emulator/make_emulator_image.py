# SPDX-License-Identifier: GPL-3.0-only
"""Put the iDrive apps into a separate copy of a BMW-NBT-Emulator image, to look at the pages on the PC.

    py -3.13 -B tools/emulator/make_emulator_image.py --emulator <BMW-NBT-Emulator folder>
    py -3 tools/emulator/run_emulator.py --emulator <BMW-NBT-Emulator folder>

The emulator (https://github.com/DAviS0d/BMW-NBT-Emulator, PolyForm Strict, not part of this project) runs the
original NBT HMI in QEMU without a car: no MOST, CAN or diagnostics. Its own repack tool is called from its own folder;
none of its code is copied here. Its images are never changed: the copy goes to <emulator>/outputs/mmsa-apps/.

What the copy holds:
  - every app of app/apps/ as NBT Tool installs it (its files, channels of the engine table, 'armed')
    under /opt/mmsa/Plugins; at boot they are copied to a RAM disk that /var/opt/hmi/data/rw/Plugins points to;
  - /fs/ram3 on the same RAM disk (the pages exchange their files there);
  - FaultCodes gets a demo nbt_faults built with -DFAULTS_DEMO (reader/test_fake_car.h): a fixed demo car with real
    fault codes. It never talks to a control unit; it exists only in this copy, never in app/apps/.
The readers of the other apps need libraries the emulator does not have, so those pages show no data.

Programs that need a library the emulator's image does not have (the data readers: libsys_dsi_base, libsocket.so.2)
are left out: they could not start there anyway, and the image has little room.

Size: the emulator's NBT start fails (a crash before the splash screen) when the image grows too much: with all seven
apps added to the emulator's image as it is (+3.8 MB) it did. That image carries about 5 MB of old payloads its own
repacks left behind, so the copy is first rewritten compactly (compact_image): every file once, in directory order,
programs and libraries on 4 KiB boundaries. --apps still picks the apps to add, e.g. --apps FaultCodes,XDrive.
Layout: OpenQNX sys/image.h and sys/startup.h (startup header, image header, dirents, additive checksums).
"""
import argparse
import hashlib
import importlib
import json
import shutil
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]                      # app/apps_src
APPS = ROOT.parent / "apps"                 # app/apps (built by build_all.py)
sys.path.insert(0, str(ROOT / "tools" / "build"))

BASES = {"original": "work/bridge-v2/ifs/walthread_keyboard_dma_v2_prio.ifs",
         "native": "work/bridge-v2/ifs/walthread_keyboard_dma_v2_native.ifs"}
OUTPUT = "outputs/mmsa-apps/nbt_mmsa_apps.ifs"
IMAGE_DIR = "opt/mmsa/Plugins"
ANCHOR = b"echo HMI_ORIGINAL_RUN_TEST;"
BOOT = (b"/boot/bin/mkdir -p /fs/sda1/mmsa/Plugins /fs/sda1/mmsa/ram3; "
        b"/boot/bin/cp -R /" + IMAGE_DIR.encode() + b"/* /fs/sda1/mmsa/Plugins/; "
        b"/boot/bin/ln -sP /fs/sda1/mmsa/Plugins /var/opt/hmi/data/rw/Plugins; "
        b"/boot/bin/ln -sP /fs/sda1/mmsa/ram3 /fs/ram3; "
        b"/boot/bin/ls -lR /var/opt/hmi/data/rw/Plugins/; echo MMSA_APPS_READY; "
        # 40 s later, in the serial log: the guard files the pages wrote and whether HmiMain3D loaded them
        b"(/boot/bin/sleep 40; /boot/bin/ls -l /var/opt/hmi/data/rw/Plugins/*/; /boot/bin/ls -l /fs/ram3/; "
        b"/boot/bin/pidin -p HmiMain3D mem; echo MMSA_APPS_CHECK) & ")


def patch_startup(data):
    """the boot script with BOOT before the HMI starts; records as QNX startup scripts keep them: u16 size first"""
    out, offset, patched = bytearray(), 0, 0
    while offset + 4 <= len(data):
        size = struct.unpack_from("<H", data, offset)[0]
        if not size:
            out += data[offset:]
            break
        if size < 4 or offset + size > len(data):
            raise ValueError("unexpected boot script record at %d" % offset)
        record = data[offset:offset + size]
        if ANCHOR in record:
            if record.count(ANCHOR) != 1 or b"MMSA_APPS_READY" in record:
                raise ValueError("the boot script is not the one this tool knows")
            record = bytearray(record.replace(ANCHOR, BOOT + ANCHOR))
            record += b"\0" * (-len(record) % 4)
            if len(record) > 0xFFFF:
                raise ValueError("boot script record too long")
            struct.pack_into("<H", record, 0, len(record))
            patched += 1
        out += record
        offset += size
    if patched != 1:
        raise ValueError("the HMI start was not found in the boot script")
    return bytes(out)


def checksum32(data, start, end):
    """additive 32-bit checksum of little-endian words; a valid startup or image sums to 0"""
    return sum(struct.unpack_from("<%dI" % ((end - start) // 4), data, start)) & 0xFFFFFFFF


def compact_image(data, find_imagefs):
    """the same image without unreferenced payload bytes; every file's bytes, metadata and inode are kept.

    Files whose inode has a high flag bit (the boot program procnto, ELF files mkifs prepared to run in place) stay at
    their offsets: their code is laid out for that address. Every other file moves into the gaps between them (first
    fit, largest first; ELF files on 4 KiB boundaries), the rest after them; the directory goes last."""
    if data[:4] != b"\xeb\x7e\xff\x00" or struct.unpack_from("<HH", data, 8) != (256, 3) or data[6] & 0x1E:
        raise ValueError("not an uncompressed little-endian x86 QNX image")
    ram_size, startup_size, stored_size, _, fs_size = struct.unpack_from("<5I", data, 28)
    inventory = find_imagefs(data)
    base = inventory["header_offset"]
    if base != startup_size or stored_size != base + fs_size or fs_size != inventory["image_size"]:
        raise ValueError("unexpected startup/imagefs layout")
    if checksum32(data, 0, startup_size) or checksum32(data, base, stored_size):
        raise ValueError("image checksum invalid")
    mount_end = data.index(b"\0", base + 88) + 1
    header_end = mount_end + (-(mount_end - base) % 4)
    files = {e["dirent_offset"]: e for e in inventory["entries"] if e["type"] == "file"}
    fixed = sorted((e for e in files.values() if e["inode"] & 0xE0000000), key=lambda e: e["absolute_offset"])
    movable = sorted((e for e in files.values() if not e["inode"] & 0xE0000000), key=lambda e: -e["size"])
    gaps, start = [], header_end
    for entry in fixed:
        if entry["absolute_offset"] < start:
            raise ValueError("overlapping fixed files")
        gaps.append([start, entry["absolute_offset"]])
        start = entry["absolute_offset"] + entry["size"]
    tail = start
    place = {}
    for entry in movable:
        payload = data[entry["absolute_offset"]:entry["absolute_offset"] + entry["size"]]
        align = 4096 if payload[:4] == b"\x7fELF" else 4
        for gap in gaps:
            at = gap[0] + (-gap[0] % align)
            if at + len(payload) <= gap[1]:
                gap[0] = at + len(payload)
                break
        else:
            at = tail + (-tail % align)
            tail = at + len(payload)
        place[entry["dirent_offset"]] = at
    out = bytearray(data[:header_end])
    out += b"\0" * (tail - header_end)
    for entry in files.values():
        at = place.get(entry["dirent_offset"], entry["absolute_offset"])
        out[at:at + entry["size"]] = data[entry["absolute_offset"]:entry["absolute_offset"] + entry["size"]]
    out += b"\0" * (-len(out) % 4)
    dir_start = len(out)
    cursor = base + inventory["dir_offset"]
    while True:
        size = struct.unpack_from("<H", data, cursor)[0]
        if not size:
            break
        record = bytearray(data[cursor:cursor + size])
        if cursor in place:
            struct.pack_into("<I", record, 24, place[cursor] - base)
        out += record
        cursor += size
    out += b"\0" * 4                                               # directory end
    hdr_dir_size = len(out) - base
    out += b"\0" * 4                                               # imagefs trailer: checksum word
    new_stored = len(out)
    struct.pack_into("<3I", out, base + 8, new_stored - base, hdr_dir_size, dir_start - base)
    struct.pack_into("<I", out, new_stored - 4, -checksum32(out, base, new_stored) & 0xFFFFFFFF)
    struct.pack_into("<I", out, 28, ram_size + new_stored - stored_size)
    struct.pack_into("<I", out, 36, new_stored)
    struct.pack_into("<I", out, 44, new_stored - base)
    struct.pack_into("<I", out, base - 4, 0)
    struct.pack_into("<I", out, base - 4, -checksum32(out, 0, base) & 0xFFFFFFFF)
    out = bytes(out + data[stored_size:])
    # every file must come back byte for byte, with the same entry; fixed files at the same offset
    again = {e["path"]: e for e in find_imagefs(out)["entries"]}
    for entry in inventory["entries"]:
        new = again.get(entry["path"])
        if new is None or new["inode"] != entry["inode"] or new["mode"] != entry["mode"]:
            raise ValueError("entry changed: " + entry["path"])
        if entry["type"] != "file":
            continue
        if (out[new["absolute_offset"]:new["absolute_offset"] + new["size"]]
                != data[entry["absolute_offset"]:entry["absolute_offset"] + entry["size"]]):
            raise ValueError("file changed: " + entry["path"])
        if entry["inode"] & 0xE0000000 and new["absolute_offset"] != entry["absolute_offset"]:
            raise ValueError("fixed file moved: " + entry["path"])
    if checksum32(out, 0, base) or checksum32(out, base, new_stored):
        raise ValueError("compacted checksum invalid")
    return out


def cksum(data):
    """POSIX cksum, as apps.json records it"""
    crc = 0
    for byte in data:
        crc = _step(crc, byte)
    n = len(data)
    while n:
        crc = _step(crc, n & 0xFF)
        n >>= 8
    return ~crc & 0xFFFFFFFF


def _step(crc, byte):
    crc ^= byte << 24
    for _ in range(8):
        crc = (crc << 1) ^ 0x04C11DB7 if crc & 0x80000000 else crc << 1
    return crc & 0xFFFFFFFF


def needed(data):
    """DT_NEEDED of a 32-bit ELF, or None for any other file"""
    if data[:4] != b"\x7fELF" or data[4] != 1:
        return None
    shoff, = struct.unpack_from("<I", data, 0x20)
    shentsize, shnum = struct.unpack_from("<HH", data, 0x2E)
    sections = [struct.unpack_from("<10I", data, shoff + i * shentsize) for i in range(shnum)]
    names = []
    for section in sections:
        if section[1] != 6:                             # SHT_DYNAMIC
            continue
        strings = sections[section[6]][4]
        for offset in range(section[4], section[4] + section[5], 8):
            tag, value = struct.unpack_from("<iI", data, offset)
            if tag == 1:
                start = strings + value
                names.append(data[start:data.index(b"\0", start)].decode())
    return names


def demo_texts(data):
    """faults.db with the demo car's units only: the whole file would make the image too big to start"""
    wanted = {0x120F1810, 0x180F14B0, 0x190F1480, 0x290F1060, 0x630F1A30, 0x40FFFFFF}
    key_count, _, text_base, _ = struct.unpack_from("<4I", data, 8)
    keys = [key for key in struct.iter_unpack("<3I", data[32:32 + 12 * key_count]) if key[0] in wanted]
    texts, moved = bytearray(1), {0: 0}

    def move(offset):
        if offset not in moved:
            moved[offset] = len(texts)
            texts.extend(data[text_base + offset:data.index(0, text_base + offset) + 1])
        return moved[offset]

    heads, lists, rows, at = b"", b"", b"", 32 + 20 * len(keys)
    for index, (key, number, name) in enumerate(keys):
        start, count = struct.unpack_from("<2I", data, 32 + 12 * key_count + 8 * number)
        heads += struct.pack("<3I", key, index, move(name))
        lists += struct.pack("<2I", at + len(rows), count)
        rows += b"".join(struct.pack("<2I", code, move(text))
                         for code, text in struct.iter_unpack("<2I", data[start:start + 8 * count]))
    head = struct.pack("<6I", len(keys), len(keys), at + len(rows), len(texts), 0, 0)
    return data[:8] + head + heads + lists + rows + bytes(texts)


def demo_reader(work):
    import qnx_toolchain as qnx
    qnx.use_toolchain()
    target = work / "nbt_faults_demo"
    qnx.compile_program(target, [ROOT / "apps/fault-codes/reader/nbt_faults.c"],
                        defines=["-DFAULTS_HOST", "-DFAULTS_DEMO"])
    return target


def stage(work, engine, demo, chosen, libraries, overrides=None):
    """app/apps as NBT Tool installs it, checked against apps.json"""
    index = json.loads((APPS / "apps.json").read_text(encoding="utf-8"))
    known = [app["plugin"] for app in index["apps"]]
    unknown = sorted(set(chosen or ()) - set(known))
    if unknown:
        raise SystemExit("unknown app %s; the apps are: %s" % (", ".join(unknown), ", ".join(known)))
    files, names, skipped = {}, [], []
    for app in index["apps"]:
        plugin = app["plugin"]
        if chosen and plugin not in chosen:
            continue
        folder = work / "Plugins" / plugin
        folder.mkdir(parents=True)
        for item in app["files"]:
            source = APPS / plugin / item["name"]
            data = source.read_bytes()
            if len(data) != item["size"] or cksum(data) != item["cksum"]:
                raise SystemExit("%s/%s does not match apps.json: run build_all.py" % (plugin, item["name"]))
            if demo is not None and plugin == "FaultCodes" and item["name"] == "nbt_faults":
                data = demo.read_bytes()
            if demo is not None and plugin == "FaultCodes" and item["name"] == "faults.db":
                data = demo_texts(data)
            if overrides and "%s/%s" % (plugin, item["name"]) in overrides:
                data = overrides["%s/%s" % (plugin, item["name"])].read_bytes()
            missing = [name for name in needed(data) or () if name not in libraries]
            if missing:
                skipped.append("%s/%s (%s)" % (plugin, item["name"], ", ".join(missing)))
                continue
            (folder / item["name"]).write_bytes(data)
        channels = (app.get("channels") or {}).get(engine)
        if channels:
            (folder / "channels").write_bytes(channels.encode("ascii"))
        (folder / "armed").write_bytes(b"1\n")
        for path in sorted(folder.iterdir()):
            files["%s/%s/%s" % (IMAGE_DIR, plugin, path.name)] = path
        names.append(plugin)
    return files, names, skipped


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--emulator", type=Path, required=True, help="the BMW-NBT-Emulator folder")
    parser.add_argument("--base", choices=sorted(BASES), default="original",
                        help="the emulator image to copy (default: original)")
    parser.add_argument("--engine", default="MEVD1724", help="engine table for the channels file (default N20)")
    parser.add_argument("--apps", help="comma-separated plugin names (default: all), e.g. FaultCodes,XDrive")
    parser.add_argument("--override", action="append", default=[], metavar="PLUGIN/FILE=HOST_FILE",
                        help="experiments only: put another file in the copy, e.g. XDrive/XDrive.xml=test.xml")
    parser.add_argument("--no-demo", action="store_true", help="keep the real nbt_faults (it finds no units)")
    args = parser.parse_args()
    emulator = args.emulator.resolve()
    source = emulator / BASES[args.base]
    tools = emulator / "tools"
    if not source.is_file() or not (tools / "repack_nbt_ifs.py").is_file():
        raise SystemExit("not a BMW-NBT-Emulator folder with its image: %s" % emulator)
    output = emulator / OUTPUT
    work = ROOT / "build" / "emulator"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)

    sys.path.insert(0, str(tools))
    inspect = importlib.import_module("inspect_nbt_ifs")
    repack = importlib.import_module("repack_nbt_ifs").repack
    data = source.read_bytes()
    entries = inspect.find_imagefs(data)["entries"]
    libraries = {e["path"].rsplit("/", 1)[-1] for e in entries if e["path"].startswith(("boot/lib/", "usr/lib/", "lib/"))}

    chosen = [name.strip() for name in args.apps.split(",") if name.strip()] if args.apps else None
    demo = None if args.no_demo or (chosen and "FaultCodes" not in chosen) else demo_reader(work)
    overrides = {}
    for spec in args.override:
        name, _, host = spec.partition("=")
        if not host or not Path(host).is_file():
            raise SystemExit("--override needs PLUGIN/FILE=HOST_FILE: %s" % spec)
        overrides[name] = Path(host).resolve()
    files, names, skipped = stage(work, args.engine, demo, chosen, libraries, overrides)

    entry = next(e for e in entries if e["path"] == "proc/boot/.startupscript")
    compact = work / "compact.ifs"
    compact.write_bytes(compact_image(data, inspect.find_imagefs))
    print("compacted the emulator's image: %.1f MB freed" % ((len(data) - compact.stat().st_size) / 1e6))
    script = work / "startupscript.bin"
    script.write_bytes(patch_startup(data[entry["absolute_offset"]:entry["absolute_offset"] + entry["size"]]))

    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_name(output.stem + ".new.ifs")
    temporary.unlink(missing_ok=True)
    manifest = repack(compact, temporary, {"proc/boot/.startupscript": script}, files, add_mode=0o755)
    compact.unlink()
    temporary.replace(output)
    manifest.update(output=str(output), base=args.base, apps=names, demo_fault_reader=demo is not None,
                    engine=args.engine)
    output.with_suffix(".manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print("apps: %s" % ", ".join(names))
    print("demo fault reader: %s" % ("yes" if demo else "no"))
    print("left out, cannot start in the emulator: %s" % (", ".join(skipped) or "none"))
    print("image: %s (%+.1f MB against the emulator's image)" % (output, (output.stat().st_size - len(data)) / 1e6))
    print("SHA-256: %s" % hashlib.sha256(output.read_bytes()).hexdigest())
    print("start it: py -3 \"%s\" --emulator \"%s\"" % (HERE / "run_emulator.py", emulator))


if __name__ == "__main__":
    main()
