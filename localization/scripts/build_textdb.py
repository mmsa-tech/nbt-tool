#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Reusable builder for the Ukrainian NBT text.db variants.

It takes the factory text.db, applies the Ukrainian translation (the idx-keyed
uk_idx/*.tsv map plus the EXTRA_EN2UK supplement for keys that Czech left in
English), rebuilds one language slot, relabels the language name, de-duplicates
identical payloads, and writes a file of exactly the original size so it can be
patched in place.

Variants produced:
  text_uk_slot17_multi.db  -> Ukrainian in slot 17 (was Russian); the language
                              list shows "Українська" where "Русский" was, in
                              the few European slots that fit.
  text_uk_inplace_v3.db    -> Ukrainian in slot 2 (was English UK).
"""
import json
import struct
import sys
import collections
import hashlib
import glob

import os
HERE = os.path.dirname(os.path.abspath(__file__))
LOC = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from nbt_textdb import blocks, decompress  # noqa: E402

ORIG = os.path.join(LOC, "factory", "bmw", "text.db")
OUT = os.path.join(LOC, "build")

# Keys that Czech kept in English fell out of the worklist, so they stayed
# untranslated (and show Russian in the Russian slot). Translate them here.
# Keyboard character tables and single phone-keypad letter groups are left as-is.
EXTRA_EN2UK = {
    "OK": "OK",
    "Hotline": "Гаряча лінія", "Assist hotline": "Гаряча лінія Assist",
    "Concierge Services": "Concierge Services",
    "Stop": "Стоп", "Start": "Старт",
    "Album": "Альбом", "Album:": "Альбом:",
    "Internet": "Інтернет", "TV": "ТБ",
    "Bluetooth menu": "Меню Bluetooth", "Bluetooth info": "Довідка Bluetooth",
    "Bluetooth (audio)": "Bluetooth (аудіо)", "Bluetooth audio": "Bluetooth-аудіо",
    "Bluetooth (tel.)": "Bluetooth (тел.)",
    "Hotspot": "Точка доступу", "Office": "Офіс", "Hybrid": "Гібрид",
    "MW": "СХ", "LW": "ДХ", "Top 50": "Топ-50",
    "Video": "Відео", "Video %0": "Відео %0", "Video CD": "Відео-CD",
    "Audio": "Аудіо", "Audio CD": "Аудіо-CD",
    "USB audio": "USB-аудіо", "USB audio 1": "USB-аудіо 1",
    "Stereo": "Стерео", "Mono": "Моно",
    "Import": "Імпорт", "Export": "Експорт", "Import/export": "Імп./експ. (USB)",
    "Zoom": "Масштаб", "Zoom/pan": "Масштаб/зсув",
    "Touchpad": "Сенсорна панель",
    "Data": "Дані", "Online": "Онлайн", "Online data": "Онлайн-дані",
    "Max.": "Макс.", "min.": "хв", "min": "хв",
    "L: %1": "Л: %1", "R: %2": "П: %2",
    "Teletext": "Телетекст",
    "Intelligent Safety": "Intelligent Safety",
    "Gyro:": "Гіроскоп:", "Gyro drift:": "Дрейф гіроскопа:",
    "Guard:": "Захист:", "Software:": "ПЗ:", "CC:": "Копія:",
    "Trigger %0": "Тригер %0",
    "M Dynamic Mode": "Режим M Dynamic", "M View": "M View",
    "Reset M Drive": "Скинути M Drive",
    "Reset M Drive 1": "Скинути M Drive 1", "Reset M Drive 2": "Скинути M Drive 2",
    "ECO PRO limit": "Межа ECO PRO", "Check Control": "Check Control",
    "Gong": "Гонг", "Gong/PDC": "Гонг/PDC",
    "Side View": "Бічний огляд", "Auto PDC": "Авто PDC",
    "Server": "Сервер", "Podcast": "Подкаст", "Widget": "Віджет",
    "Playlist": "Список відтворення",
    "PIN": "PIN", "PIN:": "PIN:",
    "DAB tuner": "Тюнер DAB",
    "DVD menu": "Меню DVD", "DVD submenu": "Підменю DVD", "DVD audio menu": "Аудіоменю DVD",
    "Blu-ray menu": "Меню Blu-ray", "Blu-ray submenu": "Підменю Blu-ray",
    "Personal Info Management:": "Керування особистими даними:",
    "Personal Information Management:": "Керування особистими даними:",
    "WB - LC": "Погодне радіо", "AUX-L": "AUX-Л", "Text:": "Текст:",
    ">24h": ">24 год",
}

# language-name keys per slot's own endonym (slot -> set of keys holding that name)
RU_NAME_KEYS = {"3816", "27376", "69696"}       # "Русский" in every slot
EN_UK_NAME_KEYS = {"3744", "27320", "69648", "83856"}   # "English UK" in every slot


def compress2(raw, mc=320):
    out = bytearray(struct.pack('<I', len(raw))); ctl = -1; rem = 0

    def bit(v):
        nonlocal ctl, rem
        if not rem:
            ctl = len(out); out.append(0); rem = 8
        rem -= 1; out[ctl] |= v << rem

    def pfx(t):
        tail = [t & 1, 1]; p = t >> 1
        while p != 1:
            b = p & 1; it = (p >> 1) + 1; tail = [it & 1, 0, b] + tail; p = it >> 1
        for v in tail:
            bit(v)

    def em(dist, ln):
        cnt = ln - 1 - int(dist > 0x500); first = cnt >> 1 if cnt <= 3 else 0
        code = 2 * (dist - 1) + (1 - first); bit(0); pfx((code >> 8) + 3); out.append(code & 255)
        if cnt <= 3:
            bit(cnt & 1)
        else:
            bit(0); b = bin(cnt - 2)[3:]
            for i, d in enumerate(b):
                bit(int(d)); bit(int(i == len(b) - 1))

    n = len(raw); ch = collections.defaultdict(list); MD = 1 << 22

    def find(pos):
        if pos + 3 > n:
            return 0, 0
        c = ch.get(raw[pos:pos + 3])
        if not c:
            return 0, 0
        best = 0; bd = 0; lim = n - pos; seen = 0
        for cand in reversed(c):
            d = pos - cand
            if d > MD:
                break
            seen += 1
            if seen > mc:
                break
            if best > 0 and raw[cand + best:cand + best + 1] != raw[pos + best:pos + best + 1]:
                continue
            l = 0
            while l < lim and raw[cand + l] == raw[pos + l]:
                l += 1
            if l >= 3 + int(d > 0x500) and l > best:
                best = l; bd = d
                if l >= lim:
                    break
        return best, bd

    def ins(p):
        if p + 3 <= n:
            ch[raw[p:p + 3]].append(p)

    pos = 0
    while pos < n:
        best, bd = find(pos)
        if best >= 3:
            ins(pos); b2, _ = find(pos + 1)
            if b2 > best:
                bit(1); out.append(raw[pos]); pos += 1; continue
            em(bd, best)
            for p in range(pos + 1, pos + best):
                ins(p)
            pos += best
        else:
            bit(1); out.append(raw[pos]); ins(pos); pos += 1
    bit(0); pfx(0x1000002); out.append(255)
    enc = bytes(out)
    assert decompress(enc) == raw
    return enc


PH = __import__("re").compile(r'%\d+|%[sd]')


def ph(s):
    return sorted(PH.findall(s))


def load_translation():
    work = json.load(open(os.path.join(LOC, "translation", "worklist.json"), encoding="utf-8"))
    idx2uk = {}
    for f in sorted(glob.glob(os.path.join(LOC, "translation", "uk_idx", "*.tsv"))):
        for line in open(f, encoding="utf-8").read().splitlines():
            if not line.strip():
                continue
            i, _, uk = line.partition("\t")
            idx2uk[int(i)] = uk
    return work, idx2uk


def slot_map(slot_text):
    m = {}
    for ln in slot_text.split("\n")[1:]:
        k, _, v = ln.partition("\t")
        m[k] = v
    return m


def ukrainian_slot_text(base_text, en_map, work, idx2uk, name_keys):
    """Return base_text with Ukrainian applied (idx map + extra), language name -> Українська."""
    # key -> uk from idx map (placeholder-checked against the base slot)
    base = slot_map(base_text)
    key2uk = {}
    for i, uk in idx2uk.items():
        if any(c in uk for c in "\t\r\n"):
            continue
        for k in work[i]["keys"]:
            if k in base and ph(base[k]) == ph(uk):
                key2uk[k] = uk
    # extra: uncovered keys whose English value is in the supplement
    for k, bv in base.items():
        if k in key2uk:
            continue
        ev = en_map.get(k, "")
        if ev in EXTRA_EN2UK:
            cand = EXTRA_EN2UK[ev]
            if ph(cand) == ph(bv):            # keep placeholders consistent with this slot
                key2uk[k] = cand
    # language name -> Українська
    for k in name_keys:
        key2uk[k] = "Українська"
    # render
    out = []
    for i, line in enumerate(base_text.split("\n")):
        if i == 0:
            out.append(line); continue
        k, tab, v = line.partition("\t")
        out.append(k + "\t" + key2uk[k] if k in key2uk else line)
    return "\n".join(out)


def relabel_russian(slot_text):
    """In a non-target slot: change the 'Русский' entry name to 'Українська'."""
    out = []
    for i, line in enumerate(slot_text.split("\n")):
        if i == 0:
            out.append(line); continue
        k, tab, v = line.partition("\t")
        out.append(k + "\tУкраїнська" if k in RU_NAME_KEYS else line)
    return "\n".join(out)


def serialize(recs_by_slot, payload_bytes, orig_size):
    """payload_bytes: slot -> full block bytes (mode+size+compressed). Dedups, pads to orig_size."""
    slots = sorted(recs_by_slot)
    ds = 1056; ps = ds + 24 * len(slots)
    pay = bytearray(); om = {}; spo = {}
    for s in slots:
        pb = payload_bytes[s]
        if pb in om:
            spo[s] = om[pb]
        else:
            o = ps + len(pay); om[pb] = o; spo[s] = o; pay += pb
    used = ps + len(pay)
    if used > orig_size:
        raise SystemExit("TOO BIG: %d > %d" % (used, orig_size))
    buf = bytearray(orig_size)
    buf[0:4] = bytes.fromhex('decafbad'); struct.pack_into('>I', buf, 4, 256)
    for i, s in enumerate(slots):
        struct.pack_into('>I', buf, 32 + s * 4, ds + 24 * i)
    for i, s in enumerate(slots):
        struct.pack_into('>6I', buf, ds + 24 * i, 0x22000001, spo[s], 0xdeadbeef, 0, 0xffffffff, 256)
    buf[ps:ps + len(pay)] = pay
    return bytes(buf), used


def build(target_slot, relabel_slots_priority, out_name, factory=ORIG):
    data = open(factory, "rb").read()
    recs = blocks(data)
    by = {b['slot']: b for b in recs}
    orig_size = len(data)
    work, idx2uk = load_translation()
    en_map = slot_map(by[2]['text'])
    name_keys = EN_UK_NAME_KEYS if target_slot == 2 else RU_NAME_KEYS

    # Ukrainian target slot
    uk_text = ukrainian_slot_text(by[target_slot]['text'], en_map, work, idx2uk, name_keys)
    c = compress2(b'\xff\xfe' + uk_text.encode('utf-16le'))
    payload = {b['slot']: (struct.pack('>II', 1, len(c)) + c) if b['slot'] == target_slot
               else data[b['payload_offset']:b['payload_offset'] + 8 + b['compressed_size']]
               for b in recs}

    # optional: relabel the Russian entry in as many other slots as fit
    included = []
    if target_slot == 17:
        def total(pb):
            seen = {}; tot = 1056 + 24 * len(by)
            for s in sorted(by):
                if pb[s] in seen:
                    continue
                seen[pb[s]] = 1; tot += len(pb[s])
            return tot
        for s in relabel_slots_priority:
            if s == 17 or s not in by:
                continue
            txt = by[s]['text']
            if not any(l.split('\t', 1)[0] in RU_NAME_KEYS and l.endswith('Русский') for l in txt.split('\n')):
                continue
            cand = compress2(b'\xff\xfe' + relabel_russian(txt).encode('utf-16le'))
            trial = dict(payload); trial[s] = struct.pack('>II', 1, len(cand)) + cand
            if total(trial) <= orig_size:
                payload = trial; included.append(s)

    buf, used = serialize(by, payload, orig_size)
    os.makedirs(OUT, exist_ok=True)
    out_name = os.path.join(OUT, out_name)
    open(out_name, "wb").write(buf)
    cksum = posix_cksum(buf)
    # verify
    nb = {b['slot']: b for b in blocks(buf)}
    assert nb[target_slot]['text'] == uk_text
    for s in by:
        if s == target_slot or s in included:
            continue
        assert nb[s]['text'] == by[s]['text'], "slot %d changed unexpectedly" % s
    return {"out": out_name, "size": len(buf), "pad": orig_size - used, "cksum": cksum,
            "relabeled": included, "sha": hashlib.sha256(buf).hexdigest()[:16]}


_CRC = None


def posix_cksum(data):
    global _CRC
    if _CRC is None:
        poly = 0x04C11DB7; t = []
        for n in range(256):
            c = n << 24
            for _ in range(8):
                c = ((c << 1) ^ poly) if (c & 0x80000000) else (c << 1); c &= 0xFFFFFFFF
            t.append(c)
        _CRC = t
    crc = 0
    for b in data:
        crc = ((crc << 8) & 0xFFFFFFFF) ^ _CRC[((crc >> 24) ^ b) & 0xFF]
    n = len(data)
    while n > 0:
        crc = ((crc << 8) & 0xFFFFFFFF) ^ _CRC[((crc >> 24) ^ (n & 0xFF)) & 0xFF]; n >>= 8
    return str(~crc & 0xFFFFFFFF)


if __name__ == "__main__":
    EURO = [2, 3, 1, 6, 4, 5, 14, 18, 8, 30, 31, 32, 23, 19, 20, 21, 27, 28, 29]
    if len(sys.argv) > 1:      # another factory text.db: build_textdb.py <text.db> <name> -> text_<name>_uk_slot17.db, .._slot2.db
        for slot, others in ((2, []), (17, EURO)):
            print(build(slot, others, "text_%s_uk_slot%d.db" % (sys.argv[2], slot), sys.argv[1]), flush=True)
        sys.exit()
    r17 = build(17, EURO, "text_uk_slot17_multi.db")
    print("slot17_multi:", r17)
    r2 = build(2, [], "text_uk_inplace_v3.db")
    print("slot2_v3    :", r2)
