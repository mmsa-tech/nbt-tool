# Notices

NBT Tool — Copyright (C) 2026 MMSA TECH

This program is free software: you can redistribute it and/or modify it under the terms of the GNU General Public
License version 3 as published by the Free Software Foundation (`GPL-3.0-only`, see [LICENSE](LICENSE)), with the
additional permission below.

This program is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY; without even the implied
warranty of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. It changes vehicle software: use it at your own risk.

## Which file is under which license

| Part | License |
|---|---|
| MMSA TECH's code, scripts, documentation, diagrams and the Ukrainian translation (`localization/translation/`) | GPL-3.0-only |
| `tools/patch_mediabt.py`, `docs/en/reference/apple_music_fix.md`, `docs/uk/reference/apple_music_fix.md` | MIT, text in [tools/LICENSE](tools/LICENSE) |
| Fonts in `app/fonts/` (Exo 2, Inter, JetBrains Mono) | SIL Open Font License 1.1, texts next to the fonts |
| iDrive app Fault memory in `app/apps_src/` and `app/apps/` from myNBT-iD4-Apps (see below) | GPL-3.0-only, with the attribution below; `faults.db` excepted |
| BMW AG files, listed below | not covered by the GPL: they belong to BMW AG |

A file that carries an `SPDX-License-Identifier` line is under the license named there.

## BMW AG files

These files are BMW AG software or are built from it. They are kept in the repository for development and are not
licensed under the GPL or any other license by MMSA TECH:

- `localization/factory/bmw/text.db`, the factory text database of the NBT;
- `app/text_uk_slot17_multi.db`, `app/text_uk_inplace_v3.db`, `app/text_bmwi_uk_slot17.db`,
  `app/text_bmwi_uk_slot2.db`, `app/text_bmw_100162018_uk_slot17.db`, `app/text_bmw_100162018_uk_slot2.db`: the factory databases with the Ukrainian translation applied;
- `app/xdrive_src/hmi-libs/libAppFramework.A.so`, `app/xdrive_src/hmi-libs/libCoreFramework.A.so` and
  `app/xdrive_src/libsys_dsi_base.so.2`: head unit libraries, used only to link the xDrive plugin and helper.

## Additional permission under GNU GPL version 3 section 7

If you modify this program, or any covered work, by linking or combining it with the libraries of the BMW NBT head
unit (its operating system, iDrive framework and diagnostic libraries, such as `libAppFramework.A.so`,
`libCoreFramework.A.so` and `libsys_dsi_base.so.2`, and the libraries they use), containing parts covered by the terms
of their own licenses, MMSA TECH grants you additional permission to convey the resulting work. Corresponding Source
for a non-source form of such a combination shall not include the source code for the parts of those libraries.

## iDrive app Fault memory (myNBT-iD4-Apps)

Based on myNBT-iD4-Apps by Kamil Bugla (Kammelleon), https://github.com/Kammelleon

The page, the shared platform code and the build tools in `app/apps_src/` are taken from
<https://github.com/Kammelleon/myNBT-iD4-Apps>, branch `xdrive-untested`, commit in `app/apps_src/UPSTREAM_COMMIT.txt`,
under GPL-3.0-only with the author attribution of GNU GPL version 3 section 7(b) above, and changed by MMSA TECH in
December 2026. Copyright (C) 2026 Kamil Bugla (Kammelleon). Their notice is kept as
[app/apps_src/UPSTREAM_NOTICE.md](app/apps_src/UPSTREAM_NOTICE.md). `app/apps/` holds the same app built.

Not taken: myNBT's `platform/most-dsi/` (PolyForm Noncommercial). MMSA TECH wrote its own MOST client
(`app/apps_src/platform/most-link/`, from `nbt_xdrive.c`) and the fault reader `nbt_faults.c`, so the app contains no
PolyForm code.

`app/apps_src/apps/fault-codes/texts/dtc-texts.txt` comes from Fotios (biofotis)'s fork of nbt-android-auto,
<https://github.com/biofotis/nbt-android-auto>, under GPL-3.0-only, Copyright JayJay3071 and the NBT Android Auto
contributors. The HSFZ framing of `nbt_faults` follows the same fork's `src/idrive/dtc/nbt_dtc.c`.

The fault descriptions in `faults.db` were collected from publicly available sources, among them
[gediz/bmw-unified-db](https://github.com/gediz/bmw-unified-db) (its own work is under the MIT license; it lists its
sources in [CREDITS.md](https://github.com/gediz/bmw-unified-db/blob/HEAD/CREDITS.md)). One of the
sources names BMW AG as the owner of the texts. MMSA TECH claims no rights in them and does not license them under the
GPL.

The font `app/apps_src/platform/sport-page/panel/fonts/SairaCondensed-Bold.ttf` is under the SIL Open Font License 1.1,
text next to the font.

## Credits

Methods, not code, come from these projects; the code of NBT Tool is written anew
(details: [app/xdrive_src/THIRD_PARTY.txt](app/xdrive_src/THIRD_PARTY.txt)):

- [SFGtoha/NBTxDrive](https://github.com/SFGtoha/NBTxDrive): the MOST diagnosis tunnel 06.F0, the identifiers DBE1,
  4002 and DA27 and the list of verified DSC / LMV / EGS combinations;
- [inotbarnacle/iDriveDeck](https://github.com/inotbarnacle/iDriveDeck): the switching method NBTxDrive adapted;
- [valinet/nbt-aacp](https://github.com/valinet/nbt-aacp): the iDrive plugin interface (`bmw::PluginApp`).
