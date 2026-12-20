# SPDX-License-Identifier: GPL-3.0-only
"""In-place overwrite of opt/hmi/data/ro/bmw/db/text.db inside a QNX IFS.

Unlike repack_nbt_ifs.py this does NOT append or rebuild the directory: the
image keeps the exact same size, layout and offsets. Only the bytes of text.db
are overwritten (the replacement MUST be the same size) and the imagefs additive
checksum word is corrected. This is the minimal possible change, to test whether
the firmware boots with an edited text.db when nothing else in the image moves.

Run from the repo root so that tools/inspect_nbt_ifs.py is importable:
    python tools\\patch_textdb_inplace.py <source.ifs> --textdb <new_text.db> --output <out.ifs>
"""
import argparse
import struct
import sys
from pathlib import Path

from inspect_nbt_ifs import find_imagefs

TARGET = 'opt/hmi/data/ro/bmw/db/text.db'


def checksum32(data, start, end):
    if (end - start) % 4:
        raise ValueError('Checksum region must be word aligned')
    view = memoryview(data)[start:end]
    try:
        words = view.cast('I')
        try:
            return sum(words) & 0xffffffff
        finally:
            words.release()
    finally:
        view.release()


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('source', type=Path)
    ap.add_argument('--textdb', type=Path, required=True, help='replacement text.db (must be same size)')
    ap.add_argument('--output', type=Path, required=True, help='new .ifs path (must not exist)')
    a = ap.parse_args()

    if a.output.exists():
        sys.exit('Output already exists; choose a new path.')
    data = bytearray(a.source.read_bytes())
    inv = find_imagefs(bytes(data))
    base = inv['header_offset']
    image_size = inv['image_size']
    end = base + image_size
    if image_size % 4:
        sys.exit('imagefs size is not word aligned; unsupported.')
    if end > len(data):
        sys.exit('imagefs extends past end of file; unsupported.')

    ents = [e for e in inv['entries'] if e['path'] == TARGET and e['type'] == 'file']
    if len(ents) != 1:
        sys.exit(f'Expected exactly one {TARGET}; found {len(ents)}.')
    e = ents[0]
    off = e['absolute_offset']
    size = e['size']

    new = a.textdb.read_bytes()
    if len(new) != size:
        sys.exit(f'Replacement must be the SAME size for in-place: '
                 f'new={len(new)} vs original={size} (diff {len(new)-size:+d}).')

    # Confirm the imagefs currently checksums to zero and that the LAST dword of
    # the imagefs is the correction word (so adjusting it is safe, not data).
    cw = end - 4
    orig_cw = struct.unpack_from('<I', data, cw)[0]
    before_total = checksum32(data, base, end)
    struct.pack_into('<I', data, cw, 0)
    s0 = checksum32(data, base, end)
    derived = (-s0) & 0xffffffff
    if before_total != 0 or derived != orig_cw:
        struct.pack_into('<I', data, cw, orig_cw)
        sys.exit('Safety check failed: last dword is not the imagefs checksum '
                 f'(before_total={before_total}, derived=0x{derived:08x}, '
                 f'orig=0x{orig_cw:08x}). Aborting without changes.')
    struct.pack_into('<I', data, cw, orig_cw)  # restore

    # Overwrite text.db in place, then fix the checksum correction word.
    data[off:off + size] = new
    struct.pack_into('<I', data, cw, 0)
    s = checksum32(data, base, end)
    struct.pack_into('<I', data, cw, (-s) & 0xffffffff)
    if checksum32(data, base, end) != 0:
        sys.exit('Internal error: checksum not zero after correction.')

    a.output.write_bytes(data)
    print('OK: in-place patch written.')
    print(f'  text.db offset=0x{off:x} size={size}')
    print(f'  imagefs [0x{base:x}..0x{end:x}) checksum corrected; file size unchanged ({len(data)} bytes)')


if __name__ == '__main__':
    main()
