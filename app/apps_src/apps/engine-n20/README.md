<!-- SPDX-License-Identifier: GPL-3.0-only -->
<!-- what the Engine N20 page shows and where its values come from -->

# Engine N20

Open **Vehicle information > Engine** on Classic iDrive. Read only: the page asks the DME (0x12) for 16 DIDs
through the shared `nbt_sport` reader and the head unit's MOST diagnostic tunnel (`platform/most-link`).

| Field | DIDs (MEVD17.2.4) | Shown |
|---|---|---|
| Misfire counters, cylinders 1-4 | 4B23, 4B32, 4B31, 4B25 | whole counts, asked every 5 s, stale after 20 s |
| Ignition angle, cylinders 1-4 | 4A49, 4A4D, 4A4A, 4A4C | ° crank, 0.1 per unit |
| VANOS intake actual / target | 59F3 / 59F7 | ° crank, 0.1 per unit |
| VANOS exhaust actual / target | 59F1 / 59F5 | ° crank, 0.1 per unit |
| Valve lift actual / target | 4602 / 4603 | mm, 0.001 per unit |
| Mixture adaptation, lambda controller | 5807, 5806 | factor shown as a correction in percent |

The DIDs and scales come from the MEVD17.2.4 description in the EdiabasX SGBD reference
(https://emdzej.github.io/ediabasx-docs-sgbd/sgbd/mevd1724), through `platform/ecu-profiles`. An install writes
the channels file of the chosen engine; without one the page uses the MEVD17.2.4 table it has built in.
A value the table lacks shows `n/a`; one not received or older than 5 s shows `--`.

A cylinder gets a red bar when it alone has the most misfires, and an amber bar when its ignition angle is
3° or more under the mean of the others. The logic is in `page/engine.hpp`, tested by `page/test_engine_host.cpp`.
Values are iDrive labels; the frame, captions and bars are drawn by `panel/layout.py`. In split screen the right
column is hidden.
