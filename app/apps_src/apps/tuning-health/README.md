<!-- SPDX-License-Identifier: GPL-3.0-only -->
<!-- interpreting the Health comparisons and checking their sources -->

# Tuning Health

Open **Vehicle information > Health** on Classic iDrive. The DIDs and scales come from the engine control unit table that
**Detect control units** finds in the Apps Manager, or that you choose there. Values the table lacks show as
unavailable. Without a channels file the page uses the N55B30 MEVD17.2 values.

![Health with all three comparisons on target](../../docs/images/tuning-health.png)

The white marker shows the target. The 30 segments show the actual value. Both clip at the scale ends.
The digits keep the full decoded range, from 10 up without decimals. A red bar and red difference flag a difference above the working
tolerance in either direction. The thresholds are 0.15 bar for boost, 15 bar for rail pressure and 0.05 for
lambda. **ON TARGET** requires all three comparisons within tolerance. **OUT OF TOLERANCE** requires all
three available and at least one outside tolerance. The status stays blank while a comparison is incomplete.

Temperature bars have 32 segments. They turn red at 60 °C for charge air, 150 °C for oil and 117 °C for
coolant. These working thresholds do not establish safe operating limits.

With iDrive's split screen on, the three comparisons and the status stay. The differences and the temperatures are
hidden.

## Signals and precision

| Reading | Source | Decoding and display |
|---|---|---|
| Boost actual | DME `4205` | U16 × 0.078125 hPa absolute, measured before the throttle |
| Boost target | DME `4AB0` | U16 × 0.0390625 hPa absolute |
| Ambient | DME `4201` | U16 × 0.0390625 hPa absolute, polled every 10 s at nominal cadence |
| Rail actual and target | DME `58EF` and `4AC4` | U16 × 0.005 bar, filtered actual, rounded to whole bar |
| Lambda actual and target | DME `582C` and `5816` | U16 ÷ 4096, rounded to 0.01 |
| Charge air | DME `580F` | U8 × 0.75 − 48 °C, rounded to 1 °C |
| Oil and coolant | Page `SportData` | Independent CDS validity bits and whole °C, accepted from −40 to 200 °C |

Boost subtracts cached ambient pressure and displays gauge pressure to 0.01 bar. Boost difference subtracts
the two absolute pressures directly. For example, 1000 hPa ambient, 2200 hPa actual and 2250 hPa target display
as 1.20 bar, 1.25 bar and −0.05 bar. All differences are calculated before rounding, so they can differ from
subtraction of the display digits. At `4AB0` raw 65535, **max** marks the 2559.96 hPa absolute encoding ceiling.
The difference then compares actual with that ceiling. The true request may be higher.

The displayed precision describes rounding. Signal accuracy depends on the DME, sensors, calibration and filtering.
The slow diagnostic link gives a sustained-load and thermal view. A drive with a passenger observing and a faster
independent log can check firmware support, the boost ceiling, agreement under load, the effective sample cadence
and readability. Short pressure or mixture excursions can fall between polls. These readings cannot certify a tune.

## Sampling and expiry

The [Sport page](../../platform/sport-page/README.md) updates changed images every 150 ms. Its
[reader](../../platform/sport-reader/README.md) requests one DID at a time from ECU 0x12, at least
250 ms apart. Rail and lambda stay in rotation. Boost channels become due 1.65 s after each reply,
charge air after 3 s and ambient after 10 s. Actual intervals include reader rotation and response time.

A dash means missing, invalid or expired. Boost actual and target expire after 5 and 7.5 s respectively,
ambient after 30 s, rail after 3.75 and 5 s, lambda after 3.75 and 7.5 s and charge air after 10 s.
A difference requires fresh replies at most 600 ms apart. Boost difference can remain available without
ambient pressure. A refused DID shows **n/a** for the visit. A reader still running on re-entry retains
its refusals. Positive samples start afresh on each visit.

Oil and coolant use the page's CDS temperature parser and validity flags. The screen subscribes once via
the timestamped feed for `engine.temperature` so it can expire each reading after 3 s. The default page
display would retain it for 5 s. A missing or invalid field clears immediately.

## Checking signals

Boost target, both rail pressures, both lambda readings and charge air need vehicle verification.
Boost actual and ambient use the Boost and torque conversions. Oil and coolant use Performance's CDS fields.
Check firmware support and scaling against an independent log before interpreting the comparisons.

Use Apps Manager to save `tuning-health-page.log` and `tuning-health-reader.log`. The page records the
first complete temperature message, silence, refusals and each DID's first sample and subsequent samples
at least 10 s apart. Each line gives monotonic milliseconds, raw value, decoded units and running raw
minimum and maximum since plugin load. Pressure units for boost and ambient are 5/128 hPa, rail units
are 0.005 bar, lambda units are 1/4096 and charge air units are quarter degrees Celsius.
The reader records the first raw value, ECU, width and response time per DID and reports negative replies.

## Build and check

Use QNX SDP 6.5 for x86, Python with Pillow, Node and the Classic framework libraries in `local/hmi-libs`.
Run from the repository root.

```sh
python -B apps/tuning-health/build.py
python -B apps/tuning-health/panel/test_panel.py
node apps/tuning-health/installer/stage.js
node tools/test/sport_package.js tuning-health
npm test
tools/test/run_host_tests.sh
```

Use [Apps Manager](../../manager/README.md) with `build/payload/tuning-health`.
See [LICENSE.md](LICENSE.md) for the diagnostic reader's noncommercial restriction.
