#!/usr/bin/env python3
"""
patch_mediabt.py - BMW NBT: play an iPhone over Bluetooth as a plain Bluetooth player (no "iPod over Bluetooth").

Patches YOUR OWN copy of /opt/conn/lib/iofs-mediabt.so, taken from your own head unit.
No BMW/Harman code is included in this script: it only contains the few bytes it changes.

Usage:
    python patch_mediabt.py iofs-mediabt.so                  -> writes iofs-mediabt-noiap.so
    python patch_mediabt.py iofs-mediabt-noiap.so --revert   -> writes iofs-mediabt-orig.so

The script refuses to touch any file that is not exactly the known version (checked by SHA-256),
so it cannot damage an unknown software level by mistake.

License: MIT (see LICENSE). No warranty. Use on your own car at your own risk.
"""
import hashlib
import sys
from pathlib import Path

SIZE = 96772
SHA_ORIG = "0ec8c8f004cc804419ce689a3529793a2f3b41c8ccc107c700209e027c6b0652"
SHA_PATCHED = "54570c11bf9435a259a3053247fb76665fe551d1f11e7e1376d7a7e865d18cd5"
CKSUM_ORIG = "658015005"      # what `cksum` prints on the head unit
CKSUM_PATCHED = "3036674109"

# (file offset, original bytes, patched bytes)
PATCHES = [
    # readCapabilitiesFromCache: the never-used "status string too short" log block becomes
    #   jmp <next capability>  +  a small helper: lowercase the capability name, and if it is "iap", make it "xap"
    (0x65C9,
     "52528b55088b8280000000ffb0180900008d83adaeffff5068d30000008d83b8bbffff506a0252e8b7d5ffff83c420e9e3000000",
     "e912010000ff742404e8a5ddffff83c4048b4424048138696170007503c60078c3cccccccccccccccccccccccccccccccccccccc"),
    # the call that lowercases the capability name now goes through the helper above
    (0x6694, "e8e3dcffff", "e835ffffff"),
]


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    revert = "--revert" in sys.argv
    if len(args) != 1:
        print(__doc__)
        return 2

    src = Path(args[0])
    data = bytearray(src.read_bytes())
    want_in, want_out = (SHA_PATCHED, SHA_ORIG) if revert else (SHA_ORIG, SHA_PATCHED)

    if len(data) != SIZE or sha256(data) != want_in:
        print("ERROR: this is not the expected file.")
        print("  size %d (expected %d), sha256 %s" % (len(data), SIZE, sha256(data)))
        print("  expected sha256 %s" % want_in)
        print("  Your NBT software level may be different. Nothing was written.")
        return 1

    for off, orig_hex, new_hex in PATCHES:
        frm, to = (bytes.fromhex(new_hex), bytes.fromhex(orig_hex)) if revert else \
                  (bytes.fromhex(orig_hex), bytes.fromhex(new_hex))
        assert data[off:off + len(frm)] == frm
        data[off:off + len(to)] = to

    if sha256(data) != want_out:
        print("ERROR: result check failed. Nothing was written.")
        return 1

    dst = src.with_name("iofs-mediabt-orig.so" if revert else "iofs-mediabt-noiap.so")
    dst.write_bytes(data)
    print("OK: wrote %s" % dst)
    print("    sha256 %s" % want_out)
    print("    cksum on the head unit must show: %s %d" % (CKSUM_ORIG if revert else CKSUM_PATCHED, SIZE))
    return 0


if __name__ == "__main__":
    sys.exit(main())
