# Fault texts

- `dtc-texts.txt`: the addresses to ask and the units' names (`A` lines) and our own texts (`C` lines).
- `faults.db`: texts by control unit variant and code, English only. Built by `make_db.py` from the files named there.
- `de-en.txt`: parts of German texts translated by hand, used by `make_db.py`: German, tab, English.

## faults.db

Little-endian, no padding. The reader searches it in place, so every table is sorted by its first word.

| Part | Content |
| --- | --- |
| head, 32 bytes | `NBTFDB1\n`, then six u32: keys, lists, offset of the texts, size of the texts, 0, 0 |
| keys, 12 bytes each | u32 address << 24 \| diagnostic index (`FFFFFF`: any variant of the address); u32 number of its list; u32 text: the variant's name |
| lists, 8 bytes each | u32 offset of the list's rows in the file; u32 number of rows |
| rows, 8 bytes each | u32 code, the top bit set when the text may belong to another variant; u32 text |
| texts | zero-terminated ASCII, at most 160 bytes; a text is its offset here, 0 is the empty one |

The file ends with the texts; one of another size is not used.
