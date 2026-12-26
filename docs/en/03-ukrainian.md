[← Apple Music FIX](02-apple-music-fix.md) · **Ukrainian language** · [xDrive mode →](04-xdrive-mode.md)

# 🇺🇦 Ukrainian language

<img src="../img/en_tab2_loc.png" width="820">

## The idea

All of the NBT's interface texts live in one file, **`text.db`**: 33 languages, one "slot" per language.
There is no Ukrainian slot. NBT Tool **replaces one language**, and the other 32 stay as they are:

| Variant | Slot | What you get in the car | File | cksum |
|---|---|---|---|---|
| **«Русский» → Ukrainian** (recommended) | 17 | Settings → Language → «Українська» (the name is changed in 5 list languages) | `text_uk_slot17_multi.db` | 662512501 |
| «English UK» → Ukrainian | 2 | choose «English UK» → Ukrainian interface | `text_uk_inplace_v3.db` | 3696255821 |

Both files are **exactly the size** of the factory one (3 910 403 bytes), so the replacement is a simple file swap,
with nothing moving inside the firmware image.

## Profiles: BMW and BMW i

The app identifies the database by path, size and cksum. No VIN is needed.

| Profile | Path on the NBT | Factory size | Factory cksum |
|---|---|---|---|
| BMW | `/fs/sda0/opt/hmi/data/ro/bmw/db/text.db` | 3 910 403 | 3977605546 |
| BMW (without 4 tyre pressure messages) | the same | 3 906 901 | 100162018 |
| BMW i | `/fs/sda0/opt/hmi/data/ro/bmwi/db/text.db` | 3 896 933 | 2033237895 |

An unknown database (another software version, someone else's translation) is **never written**.

**Two databases at once** (both `bmw` and `bmwi`): the app lists them with their state and asks which one to change. Nothing is
picked in advance, only the picked one changes. A mark shows which one iDrive probably reads (from the `-brand` option of
`HmiMain3D`); it is only a hint: a BMW takes `bmw`, a BMW i takes `bmwi`. ⚠️ Checked on a PC, not yet in a car.

> ✅ Validated in a BMW i. Its `ro/` has two folders, `bmwi` and `mini`, each with its own `text.db`; the HMI of a BMW i reads `bmwi`, and that is the one the app replaces.

## Buttons

| Button | What it does |
|---|---|
| **Check state** | Profile, database state (factory / Ukrainian / other), whether a backup exists (`text.db.orig` or the factory copy in `istep`) |
| **Save the database to the desktop** | Copies `text.db` (and `.orig` / `istep` when they differ) into the archive `NBT_text_db_<date>.zip`. Reads only, checked by cksum. For cars with an unknown database |
| **FLASH UKRAINIAN** | The install below |
| **Restore stock** | Writes the verified factory copy back, the same safe way |
| **REBOOT NBT** | ECU Reset `11 01` over ENET, as on tab 1: the NBT reboots as a whole (~1–2 min) and reads the new texts |

## How it is installed

<img src="../img/en_localization_pipeline.svg" width="900">

1. The embedded translation file is checked (size + cksum) **before** connecting.
2. The current `text.db` is read from the NBT and saved to the PC (`textdb_backups\`; host, profile, CRC and time in the name).
   The copy is re-checked from the PC disk.
3. `mount -uw /fs/sda0`. If there is no `.orig` yet, it is made from the factory database. An existing `.orig` is never overwritten.
4. The file is sent as `text.db.<random suffix>` → cksum → `mv` into place. It must be `mv`, not writing into the file:
   the factory copy `/fs/sda0/repository/istep/…/text.db` is a hard link to the same inode and stays intact.
5. `mount -ur` (in `finally`, so it runs even after an error) → the app offers to reboot the NBT over ENET.
   The iDrive process (`HmiMain3D`) is never stopped on its own. Without a reboot the change appears after the car has slept.

Then in iDrive: **Settings → Language → «Українська»** (or «English UK» for the second variant).

## How the translation itself was made

The `text.db` format, unpacking, translating and building: **[06-language-tools.md](06-language-tools.md)**.
The full technical write-up (compression, every slot, manual install without the app) is in Ukrainian:
**[../uk/reference/text_db_localization.md](../uk/reference/text_db_localization.md)**.

Code: `app/textdb_loc.py`.
