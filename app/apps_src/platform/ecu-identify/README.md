<!-- SPDX-License-Identifier: GPL-3.0-only -->
<!-- what the identification reader reads and how the Manager names the result -->

# Control unit identification

`nbt_identify` is the [Sport reader](../sport-reader/README.md) built with the table in `files.cpp`. It reads
DID F150 (the SGBD index) of the engine (12), gearbox (18), transfer case (19), DSC (29) and dynamics manager (1C).

The Manager copies it to `/fs/ram3/ecu-identify`, runs `--once <mask>` once per control unit and removes it
again. Each run takes the reader lock that the gauge pages share, so a page reading the car makes the detection
stop with a message instead of mixing replies. A unit that does not answer ends only its own run.

`variants.json` names an index: it lists the UDS assignments of the BMW diagnostic group table (T_GRTB). The
list is older than some control unit software, so a car can report an index that is not in it. The Manager then
shows the index itself, and the DID profile has to be picked by hand.
