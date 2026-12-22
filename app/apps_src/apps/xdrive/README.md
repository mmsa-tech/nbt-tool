<!-- SPDX-License-Identifier: GPL-3.0-only -->
<!-- DSC, transfer case requests and reported front axle torque in Classic iDrive -->

# xDrive

Select **xDrive** in Apps Manager and open **Vehicle information > xDrive** in iDrive.
The page reads the transfer case function in DSC, the LMV request and the front axle torque reported by LMV.
It cannot switch the drive mode or clear faults. The axle drawing is a fixed illustration.

![xDrive with three independent readbacks](../../docs/images/xdrive.png)

## Reading the display

| Field | Source | Meaning |
| --- | --- | --- |
| DSC / LMV function | DSC `DBE1` | `01` ON or `00` OFF for the transfer case function in DSC. Other values show Unknown. |
| LMV request | LMV `4002`, byte 3 | Requested operation. `20` means apply the target. `E8` remains Unknown. |
| Source ECU status | LMV `4002`, byte 4 | `01` normal, `0F` invalid. Other codes retain their hex value. |
| Front torque | LMV `4003`, bytes 1 and 2 | LMV's estimate in Nm. The unsigned big-endian value has a 2500 Nm offset. |
| Torque quality | LMV `4003`, byte 3 | Only valid permanent (`01`, `02`) or temporary (`09`, `0A`) values show a number. |

Byte numbers start at one after the diagnostic response header. The source ECU status belongs to the torque
request. The actual torque estimate has its own quality field. A source status of `0F` therefore leaves a
separate valid estimate visible. Dashes mean unavailable, including calibration values and readings outside
the display range of −2500 to 9999 Nm. Zero is a valid reading.

Other LMV requests include `28` open, `70` rear target, `60` through `62` fallback, `80` initialization,
`E0` standby and `FF` invalid. A request does not establish clutch position. OFF applies only to the transfer
case function. Neither OFF nor a reading of zero confirms rear-wheel drive or the state of stability control.

## Data path

The page checks the three diagnostic indices on each visit. Live readings require one of these complete
combinations, the same list xDrive mode uses:

| Car | DSC | LMV | EGS |
| --- | --- | --- | --- |
| X3 F25 | `0F1620` | `0F1480` | `0F14B0` |
| X5 F15, 5 series F10 | `0F1BD0` | `0F1480` | `0F14B0` |
| X5 F15 2016 | `0F1BD0` | `0F1480` | `0F14B8` |
| 4 series F32, 3 series GT F34 | `0F1860` | `0F1480` | `0F14B0` |

Other combinations show Unsupported. Missing or refused identification
prevents live requests.

The [Sport reader](../../platform/sport-reader/README.md) polls the [fixed channels](reader/files.cpp)
in turn. It shares the other pages' lock. Samples arrive at different times. Each live field expires
independently after 1800 ms. A refusal stops polling that field for the visit. Re-entry clears the screen.
The [startup and display guards](../../platform/sport-page/README.md) apply to this page.

**Save logs** in the Manager collects the diagnostic reader log and page log. The six low bits of
`fresh` mark the DSC, LMV and EGS indices, DSC function, LMV request and LMV actual torque, in that order.
An unset bit means the logged raw value is unavailable or expired. Timestamps use monotonic milliseconds.
The page logs changes to status and reported torque. It does not record every requested torque variation
or request a VIN.

## Build and check

From the repository root with the usual QNX toolchain, framework libraries and Pillow installed, run

```sh
python -B apps/xdrive/build.py
python -B apps/xdrive/panel/test_panel.py
node apps/xdrive/installer/stage.js
node tools/test/sport_package.js xdrive
npm test
```

The host suite checks identification, channel widths, independent expiry, refusals, quality, signed Nm
and page re-entry. The Manager's QNX suite checks installation and removal.

## References

The [LMV_01 tables](https://github.com/emdzej/ediabasx-docs-sgbd/blob/b644de8fbfbb4b207f57794e3c7894dc1dc58627/docs/sgbd/lmv_01.md)
define separate qualifiers for the request, its source ECU and actual torque. They do not define `E8`.
The [NBTxDrive compatibility table](https://github.com/SFGtoha/NBTxDrive/blob/7786a73a76b6005d507289051fd15ffe06c772f0/COMPATIBILITY.md)
lists the same combination of controller indices.
