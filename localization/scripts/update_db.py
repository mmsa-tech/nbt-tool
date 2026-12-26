#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Put changed translations into a ready Ukrainian text.db, when its factory file is not at hand (BMW i).

    python scripts/update_db.py ../app/text_bmwi_uk_slot17.db build/text_bmwi_uk_slot17.db 17 131 2601

The numbers after the slot are lines of worklist.json; their text is taken from uk_idx. The size stays the same and
every other text is compared with the file before the change."""
import os
import struct
import sys

from build_textdb import blocks, compress2, load_translation, ph, posix_cksum, serialize, slot_map


def update(source, target, slot, numbers):
    data = open(source, "rb").read()
    records = blocks(data)
    by = {b["slot"]: b for b in records}
    work, uk = load_translation()
    old, new = slot_map(by[slot]["text"]), {}
    for number in numbers:
        for key in work[number]["keys"]:
            if key in old:
                if ph(old[key]) != ph(uk[number]):
                    raise SystemExit("placeholders differ in key " + key)
                new[key] = uk[number]
    lines = by[slot]["text"].split("\n")
    for i, line in enumerate(lines[1:], 1):
        key = line.partition("\t")[0]
        if key in new:
            lines[i] = key + "\t" + new[key]
    text = "\n".join(lines)
    packed = compress2(b"\xff\xfe" + text.encode("utf-16le"))
    payload = {b["slot"]: data[b["payload_offset"]:b["payload_offset"] + 8 + b["compressed_size"]] for b in records}
    payload[slot] = struct.pack(">II", 1, len(packed)) + packed
    result, used = serialize(by, payload, len(data))
    check = {b["slot"]: b["text"] for b in blocks(result)}
    assert check[slot] == text and all(check[s] == by[s]["text"] for s in by if s != slot) and len(check) == len(by)
    os.makedirs(os.path.dirname(target) or ".", exist_ok=True)
    open(target, "wb").write(result)
    print(target, len(result), "cksum", posix_cksum(result), "changed", sum(old[k] != new[k] for k in new), "free", len(data) - used)


if __name__ == "__main__":
    update(sys.argv[1], sys.argv[2], int(sys.argv[3]), [int(n) for n in sys.argv[4:]])
