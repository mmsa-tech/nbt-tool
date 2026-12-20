<!-- SPDX-License-Identifier: GPL-3.0-only -->
<!-- licensing for the fault memory package -->
# Fault memory license

The page and installer use the GNU General Public License version 3 (`GPL-3.0-only`). See
[LICENSE-GPL-3.0.txt](../../LICENSE-GPL-3.0.txt) and [NOTICE.md](../../NOTICE.md#nbt-id4-apps-parts) for the applicable
terms.

The Apps Manager installs the GPL page, its manifest and resources, and the fault description table. The
`nbt_faults` reader builds with the MOST and DSI client in `platform/most-dsi/`, which is under the
[PolyForm Noncommercial License 1.0.0](../../LICENSE-PolyForm-Noncommercial-1.0.0.md). The reader is for
noncommercial use and conveyance.

The [fault description dictionary][fault-dictionary] in `apps/fault-codes/texts/dtc-texts.txt` comes from
biofotis's fork under GPL-3.0-only. Copyright JayJay3071 and the NBT Android Auto contributors, with the
additional permission in the [upstream notice][fault-notice]. The reader's HSFZ framing follows biofotis's
GPL-3.0-only [`src/idrive/dtc/nbt_dtc.c`][fault-hsfz], lines 36 and 60?134.

[fault-dictionary]: https://github.com/biofotis/nbt-android-auto/blob/5c6fd0f/src/idrive/dtc/dtc-own-texts.txt
[fault-notice]: https://github.com/biofotis/nbt-android-auto/blob/5c6fd0f/NOTICE.md
[fault-hsfz]: https://github.com/biofotis/nbt-android-auto/blob/5c6fd0f/src/idrive/dtc/nbt_dtc.c
