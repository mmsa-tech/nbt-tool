# SPDX-License-Identifier: GPL-3.0-only
# decode and validate the PNGs from the C renderer using the host standard library
import struct
import zlib

PREFIX = "build/boost-sport-power-"
STATES = ("ready", "recording", "complete", "comparison")


def decode(name):
    with open(PREFIX + name + ".png", "rb") as file:
        png = file.read()
    assert 57 < len(png) < 128 * 1024
    assert png[:8] == b"\x89PNG\r\n\x1a\n"
    cursor, chunks = 8, []
    while cursor < len(png):
        size = struct.unpack_from(">I", png, cursor)[0]
        body = png[cursor + 4:cursor + 8 + size]
        crc = struct.unpack_from(">I", png, cursor + 8 + size)[0]
        assert crc == zlib.crc32(body)
        chunks.append((body[:4], body[4:]))
        cursor += size + 12
    assert cursor == len(png)
    assert [kind for kind, _ in chunks] == [b"IHDR", b"IDAT", b"IEND"]
    assert struct.unpack(">IIBBBBB", chunks[0][1]) == (1024, 374, 8, 6, 0, 0, 0)
    data = zlib.decompress(chunks[1][1])
    stride = 4097
    assert len(data) == stride * 374
    assert not any(data[::stride])

    def alpha(x, y):
        return data[y * stride + 4 * x + 4]

    assert all(alpha(x, y) == 0 for x, y in ((0, 0), (1023, 0), (0, 373), (1023, 373), (640, 16)))
    assert alpha(56, 292) > 0
    alphas = b"".join(data[y + 4:y + stride:4] for y in range(0, len(data), stride))
    assert alphas.count(b"\xff") and alphas.count(b"\0") > len(alphas) * .8
    return data


if __name__ == "__main__":
    frames = [decode(name) for name in STATES + ("stress",)]
    assert len(set(frames)) == len(frames)
    ROW = 1024 * 4 + 1
    TILE = 32 * 41 * 4
    frame = decode("braking")
    with open("build/power/art.bin", "rb") as source:
        digits = zlib.decompress(source.read())[ROW * 374:]
    for i, index in enumerate((10, 1, 4, 2)):
        start = 270 * ROW + 1 + (957 - 32 * (4 - i)) * 4
        tile = b"".join(frame[pos:pos + 128] for pos in range(start, start + 41 * ROW, ROW))
        assert tile == digits[index * TILE:(index + 1) * TILE] and any(tile)
    print("Decoded six RGBA frames and verified the signed power tiles")
