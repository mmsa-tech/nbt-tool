# SPDX-License-Identifier: GPL-3.0-only
# every required import of a QNX binary must come from a library the NBT has; weak ones may stay open
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from elf_symbols import dynamic_symbols


def bindings(data):
    shoff, = struct.unpack_from('<I', data, 32)
    shnum, = struct.unpack_from('<H', data, 48)
    sections = [struct.unpack_from('<10I', data, shoff + i * 40) for i in range(shnum)]
    table = next(s for s in sections if s[1] == 11)
    strings = sections[table[6]]
    found = {}
    for pos in range(table[4], table[4] + table[5], 16):
        name, _, _, info, _, section = struct.unpack_from('<IIIBBH', data, pos)
        if name and section == 0:
            start = strings[4] + name
            found[data[start:data.index(b'\0', start)].decode('ascii')] = 'weak' if info >> 4 == 2 else 'global'
    return found


def check(binary, libraries):
    data = Path(binary).read_bytes()
    provided = set()
    for lib in libraries:
        provided |= dynamic_symbols(Path(lib).read_bytes())[1]
    missing = sorted(n for n, b in bindings(data).items() if b == 'global' and n not in provided)
    if missing:
        raise SystemExit('%s: imports no NBT library provides: %s' % (binary, ', '.join(missing)))
    return len(bindings(data))


if __name__ == '__main__':
    print(check(sys.argv[1], sys.argv[2:]), 'imports resolved')


def needed(data):
    """the DT_NEEDED library names of an ELF file"""
    shoff, = struct.unpack_from('<I', data, 32)
    shnum, = struct.unpack_from('<H', data, 48)
    sections = [struct.unpack_from('<10I', data, shoff + i * 40) for i in range(shnum)]
    dynamic = next((s for s in sections if s[1] == 6), None)
    if not dynamic:
        return []
    strings = sections[dynamic[6]]
    names = []
    for pos in range(dynamic[4], dynamic[4] + dynamic[5], 8):
        tag, value = struct.unpack_from('<iI', data, pos)
        if tag == 0:
            break
        if tag == 1:
            start = strings[4] + value
            names.append(data[start:data.index(b'\0', start)].decode('ascii'))
    return names
