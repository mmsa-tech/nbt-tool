# SPDX-License-Identifier: GPL-3.0-only
"""Build faults.db: fault texts by control unit variant and code, English only (format: README.md).

    py -3.13 -B apps/fault-codes/texts/make_db.py "<folder with bmw.sqlite.gz and faults.tsv.gz>"

bmw.sqlite.gz   routing: address + diagnostic index (22 F1 50) -> variant; dtc: variant + code -> German text
faults.tsv.gz   address, code, up to three "English|German" texts, the most common first, no variant
The English text of a variant's code is, in this order:
  1. the one whose German is the variant's German text
  2. the German text put together from its parts, learned from all pairs above and from de-en.txt
  3. the one whose German has most words in common with it; under half of them it is marked as approximate
A code or variant the first file does not have gets the address's most common text, marked as approximate.
"""
import argparse
import collections
import gzip
import json
from pathlib import Path
import re
import shutil
import sqlite3
import struct
import tempfile
import unicodedata

HERE = Path(__file__).resolve().parent
VARIANTS = HERE.parents[2] / "platform/ecu-identify/variants.json"
MAGIC = b"NBTFDB1\n"
ANY = 0xFFFFFF          # the list of an address, whatever its variant
NEAR = 0x80000000       # the text may belong to another variant
TEXT_BYTES = 160
UDS_INDEX = 0xF0000     # older units have shorter indexes and other services
SEPARATOR = re.compile(r"(\s*:\s*(?=\D)|\s+-+\s+|\s*[\[\]]\s*|\s*,\s+|\s*\(|\)\s*|;\s+|\.\s+)")
UNIT_PREFIX = re.compile(r"^\s*[A-Za-z0-9_./ -]{2,14}:\s+")
OWN_PREFIX = re.compile(r"^(?:DME ?2?|DDE ?2?|EGS|DSC): +(?=\S)")
CODE_LIKE = re.compile(r"[A-Z0-9_./ -]+|0x[0-9A-Fa-f]+")


def umlauts(text):
    return text.replace("ae", "ä").replace("oe", "ö").replace("ue", "ü")


def plain(text):
    return re.sub(r"[^a-z0-9äöüß]+", "", umlauts(UNIT_PREFIX.sub("", text).lower()))


def words(text):
    return set(re.findall(r"[a-zäöüß]{3,}|\d+", UNIT_PREFIX.sub("", text).lower()))


def alike(a, b):
    a, b = words(a), words(b)
    return len(a & b) / max(1, len(a | b))


def parts(text):
    text = text.replace("&gt;", ">").replace("&lt;", "<")
    found = SEPARATOR.split(re.sub(r"\s+", " ", text).strip().rstrip("."))
    return [p.strip() for p in found[0::2]], found[1::2]


def part_key(text):
    return re.sub(r"\s+", " ", umlauts(text.strip().replace("_", " ").lower()).replace("ß", "ss"))


class Parts:
    """German text parts and their English, learned from pairs that are cut the same way"""
    def __init__(self, pairs):
        seen = collections.defaultdict(collections.Counter)
        for english, german in sorted(set(pairs)):
            (a, cuts_a), (b, cuts_b) = parts(german), parts(english)
            if [c.strip() for c in cuts_a] == [c.strip() for c in cuts_b]:
                for x, y in zip(a, b):
                    if x and y:
                        seen[part_key(x)][y] += 1
        self.known = {}
        for german, choices in seen.items():
            english, _ = choices.most_common(1)[0]
            same = sum(n for text, n in choices.items() if text.lower() == english.lower())
            if same / sum(choices.values()) >= .45:
                self.known[german] = english
        for line in (HERE / "de-en.txt").read_text(encoding="utf-8").splitlines():
            if line and line[0] != "#":
                german, english = line.split("\t")
                self.known[part_key(german)] = english

    def english(self, german):
        found, cuts = parts(german)
        out = ""
        for i, part in enumerate(found):
            if part:
                key = part_key(part)
                if not re.search(r"[A-Za-zÄÖÜäöü]{3}", part) or CODE_LIKE.fullmatch(part):
                    out += part
                elif key in self.known:
                    out += self.known[key]
                else:
                    return None
            if i < len(cuts):
                out += cuts[i]
        return out


def printable(text):
    for a, b in (("’", "'"), ("‘", "'"), ("“", '"'), ("”", '"'), ("–", "-"), ("‐", "-"), ("°", " deg "), ("²", "2"),
                 ("Ä", "Ae"), ("Ö", "Oe"), ("Ü", "Ue"), ("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        text = text.replace(a, b)
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    text = OWN_PREFIX.sub("", re.sub(r"\s+", " ", re.sub(r"[^ -~]", " ", text)).strip())
    text = text[:1].upper() + text[1:]
    if len(text) > TEXT_BYTES:
        text = text[:TEXT_BYTES - 3].rsplit(" ", 1)[0].rstrip(" ,:") + "..."
    return text


def load(folder):
    pairs = {}
    for line in gzip.open(folder / "faults.tsv.gz").read().decode("utf-8").splitlines()[1:]:
        address, code, *texts = line.split("\t")
        pairs[int(address, 16), int(code, 16)] = [(t.split("|") + [""])[:2] for t in texts]
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp) / "bmw.sqlite"
        with gzip.open(folder / "bmw.sqlite.gz") as packed, open(path, "wb") as out:
            shutil.copyfileobj(packed, out, 1 << 20)
        db = sqlite3.connect(path)
        routes = [(int(a, 16), int(i, 16), s) for s, a, i in db.execute(
            "select sgbd, diag_address, sgbd_index from routing where sgbd_index is not null and diag_address is not null")]
        routes = sorted(r for r in set(routes) if r[1] >= UDS_INDEX and r[0] < 0xF0)
        wanted = {s for _, _, s in routes}
        german = collections.defaultdict(dict)
        # FORTTEXTE (fault memory) before IORTTEXTE (info memory)
        for s, code, text in db.execute("select sgbd, code, location_text from dtc order by source_table, rowid"):
            if s in wanted and re.fullmatch(r"0x[0-9A-Fa-f]{1,6}", code or "") and (text or "").strip():
                german[s].setdefault(int(code, 16), text.strip())
        db.close()
    return pairs, routes, german


def build(folder):
    pairs, routes, german = load(folder)
    learned = Parts([tuple(p) for texts in pairs.values() for p in texts if p[1]])
    counts, kinds, lists = collections.Counter(), {}, {}
    for address, code in pairs:
        lists.setdefault((address, ANY), {})[code] = (printable(pairs[address, code][0][0]), True)
    for address, index, variant in routes:
        out, tally = {}, collections.Counter()
        for code, text in german[variant].items():
            if code in (0, 0xFFFF, 0xFFFFFF):
                continue
            choices = pairs.get((address, code), [])
            same = next((e for e, g in choices if plain(g) == plain(text)), None)
            whole = None if same else learned.english(text)
            near = max(choices, key=lambda p: alike(p[1], text), default=None)
            if same or whole:
                out[code] = (printable(same or whole), False)
            elif near:
                out[code] = (printable(near[0]), alike(near[1], text) < .5)
            else:
                tally["none"] += 1
                continue
            tally["same" if same else "parts" if whole else "near" if out[code][1] else "close"] += 1
        if out:
            lists[address, index] = out
            kinds[variant] = tally
            counts.update(tally)
    return lists, {(a, i): s for a, i, s in routes}, kinds, counts


def names():
    known = {}
    for v in json.loads(VARIANTS.read_text(encoding="utf-8"))["variants"]:
        known[int(v["ecu"], 16), int(v["index"], 16)] = (v["name"] + " " + v.get("engine", "")).strip()
    return known


def write(path, lists, variants):
    shown = names()
    texts, offsets = bytearray(b"\0"), {"": 0}

    def text(value):
        if value not in offsets:
            offsets[value] = len(texts)
            texts.extend(value.encode("ascii") + b"\0")
        return offsets[value]

    blocks, places, records, heads = {}, [], bytearray(), []
    for key in sorted(set(lists) | set(variants)):
        rows = lists.get(key, {})
        block = b"".join(struct.pack("<II", c | (NEAR if near else 0), text(t)) for c, (t, near) in sorted(rows.items()))
        if block not in blocks:
            blocks[block] = len(places)
            places.append((len(records), len(rows)))
            records += block
        name = "" if key[1] == ANY else shown.get(key) or variants[key].upper()
        heads.append(struct.pack("<III", key[0] << 24 | key[1], blocks[block], text(printable(name)[:23])))
    base = 32 + 12 * len(heads) + 8 * len(places)
    data = MAGIC + struct.pack("<6I", len(heads), len(places), base + len(records), len(texts), 0, 0)
    data += b"".join(heads) + b"".join(struct.pack("<II", base + o, n) for o, n in places) + records + texts
    path.write_bytes(data)
    print(f"{path.name}: {len(data):,} bytes, {len(heads)} keys, {len(places)} lists, {len(offsets):,} texts")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("source", type=Path)
    parser.add_argument("--out", type=Path, default=HERE / "faults.db")
    args = parser.parse_args()
    lists, variants, kinds, counts = build(args.source)
    write(args.out, lists, variants)
    print("all variants:", dict(counts))
    for name in ("mevd1724", "gsb231", "lmv_01", "dsc_01", "nbt"):
        print(name, dict(kinds.get(name, {})))


if __name__ == "__main__":
    main()
