[← Building](05-build.md) · **Language-pack scripts** · [Apps →](07-apps.md)

# 🧰 Language packs: unpack, translate, build

How the Ukrainian pack was made: what it started from, which scripts unpack and pack `text.db`,
and how to change the translation yourself.

## 1. The original

`localization/factory/bmw/text.db` is the factory file from an F25, NBT_M15392A:

```
path on the NBT  /fs/sda0/opt/hmi/data/ro/bmw/db/text.db
size             3 910 403 bytes
cksum            3977605546
```

> Before working on another car, compare its `text.db` cksum with this one. If it differs, build the translation from
> **that car's** file (section 5).

## 2. Format

<img src="../img/en_textdb_format.svg" width="900">

- **Header** `DE CA FB AD`; from `0x20` a table of 256 pointers (u32, big-endian) to the slot descriptors.
- **Descriptor**, 24 bytes: `22000001 · offset · DEADBEEF · 0 · FFFFFFFF · 256`.
- **Payload**: `mode=1`, `size` (BE), then the unpacked size (LE) and an NRV2/UCL-family LZ bit stream.
  The decoder was recovered from `HmiMain3D` (function at `0x08d49cac`).
- **Slot text**: UTF-16LE with a BOM, first line `10`, then `key⇥text`, 15 669 keys.

| Slot | Language | Language-name keys |
|---|---|---|
| 2 | English UK | 3744 · 27320 · 69648 · 83856 |
| 17 | Русский | 3816 · 27376 · 69696 |
| 28 | Čeština | — (the first, experimental variant) |

## 3. Unpack

```
cd localization
python scripts/nbt_textdb.py factory/bmw/text.db --output slots
→ slots/slot-00.txt … slot-32.txt (UTF-8) + slots/inventory.json (offsets, sizes, sha256)
```

`nbt_textdb.py` has everything needed for the format: `decompress()`, `compress()`, `blocks()`, `replace_slot()`.

## 4. The translation

| File | Contents |
|---|---|
| `translation/worklist.json` | **6 585** unique strings, each with its list of keys (13 789 keys in all) |
| `translation/uk_idx/0000…0021.tsv` | the translation: `index⇥Ukrainian text`, where index is the position in `worklist.json`. **6 233** strings translated |
| `EXTRA_EN2UK` in `build_textdb.py` | extra entries for keys that the Czech slot kept in English |
| `translation/uk_batches/` | the first translation batches (texts only), kept for history |

Rules: placeholders (`%s`, `%d`, `%1`…) must match the original, or the key stays untranslated.
No TAB / CR / LF inside a text. Keep lengths reasonable, because the NBT screens are narrow.

## 5. Pack (build)

```
cd localization
python scripts/build_textdb.py
→ build/text_uk_slot17_multi.db   3910403  cksum 662512501
→ build/text_uk_inplace_v3.db     3910403  cksum 3696255821
```

What `build_textdb.py` does:

1. Unpacks the factory file and takes the slot text (17 or 2).
2. Applies the translation by key, checking placeholders.
3. For slot 17, renames «Русский» → «Українська» in the other languages' slots where it fits.
4. Compresses with its own packer (`compress2`), **de-duplicates** identical payloads and lays the file out at
   **exactly the factory size**. If it does not fit, it stops with `TOO BIG`.
5. Checks that **every other language is unchanged**, byte for byte, and prints the cksum.

The build is **reproducible**: the same inputs give byte-identical `.db` files to the ones in `app/`
(checked 2026-12-20). Check it yourself:

```
python -m unittest scripts/test_textdb.py
→ 7 tests: compress ↔ decompress, truncated / trailing data, all 33 languages, identical to app/
```

If the cksum changes, update `PROFILES` in `app/textdb_loc.py` and rebuild the exe.

## 6. BMW i

`app/text_bmwi_uk_slot17.db` and `text_bmwi_uk_slot2.db` were built in 1.3.6 from a BMW i database (3 896 933 bytes,
cksum 2033237895). Keys were matched to the BMW translation, and 1 423 strings stayed in the original language.
The BMW i factory database and the scripts of that build are not in the repo (that work was done separately; see `app/HANDOFF_1.3.6.md`).

To change single lines in a ready BMW i file, its factory database is not needed (slot, then line numbers of `worklist.json`):

```
python scripts/update_db.py ../app/text_bmwi_uk_slot17.db build/text_bmwi_uk_slot17.db 17 131 2601
```

Move the old cksums to `older` of the profile in `app/textdb_loc.py`, so that the app knows a translation installed before.

For another factory BMW database (not in the repo itself) the build is a full one, from its own file:

```
python scripts/build_textdb.py <text.db> bmw_100162018
```

## Early scripts

`scripts/history/` holds the first assemblers (`assemble_*.py`) and an experiment writing straight into the IFS firmware image
(`patch_textdb_inplace.py`). See `scripts/history/README.md`.

The full technical write-up (the compression step by step, every slot, manual install without the app, a new-car checklist) is in Ukrainian:
**[../uk/reference/text_db_localization.md](../uk/reference/text_db_localization.md)**.
