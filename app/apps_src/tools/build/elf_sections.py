# SPDX-License-Identifier: GPL-3.0-only
# section names of a 32-bit little-endian ELF file
import struct


def section_names(data):
    if data[:4] != b"\x7fELF" or data[4] != 1:
        raise ValueError("not a 32-bit ELF file")
    offset, = struct.unpack_from("<I", data, 0x20)
    entry_size, count, names_index = struct.unpack_from("<HHH", data, 0x2E)
    headers = [struct.unpack_from("<IIIIIIIIII", data, offset + i * entry_size) for i in range(count)]
    table = headers[names_index][4]
    names = []
    for header in headers:
        start = table + header[0]
        names.append(data[start:data.index(b"\0", start)].decode("ascii"))
    return [name for name in names if name]
