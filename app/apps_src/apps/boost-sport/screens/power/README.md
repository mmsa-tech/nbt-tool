<!-- SPDX-License-Identifier: GPL-3.0-only -->
<!-- Power screen operation, signal limits and build steps -->

# Power and torque

The blue curve shows engine torque in Nm on the left axis. The orange curve shows metric horsepower in PS on
the right axis. The sidebar shows the current RPM, torque and calculated PS. A vertical guide and hollow dots
mark the latest paired operating point within the chart, while filled dots and sidebar captions mark the
highest sampled torque and power of the displayed pull. The solid curves show the live pull during recording
and the last complete pull afterward. Dashed curves show the best completed values per bin when there is a
comparison to display.

## What goes into a pull

- Feed each new request once to `power_sample`, using its monotonic millisecond stamp and the `SPORT_RPM` and
  `SPORT_NM` validity bits. Duplicate and older stamps are ignored. The most recent valid RPM and torque are paired
  once if their request stamps are within 220 ms. That covers one typical 200 ms interval with a small allowance
  for jitter. Unmatched readings can still show independently for 220 ms. An out-of-range reading invalidates its
  field. Accepted readings are 0–9999 rpm and −999–2000 Nm. PS shows a dash while a pair is unavailable.
- Accelerate through one gear with steady high load. Recording starts after three consecutive, nondecreasing
  pairs at or above 55% of the configured torque scale spanning at least 150 rpm. The initial qualifying pairs
  are included. A fraction of the configured scale adapts the threshold to different engines using the
  torque signal as a proxy for load.
- Once recording starts, torque can fall to 45% of scale and RPM can retreat up to 120 from its highest observed
  value. The lower hold threshold accommodates torque taper, and the RPM allowance absorbs small dips. A lower torque,
  a larger retreat, a forward jump above 750 rpm, leaving the RPM range, a pair gap above 550 ms, or more than
  650 ms without a 25 rpm advance ends a pull. A timeout is evaluated on the next sample. The pull must cover
  at least 1500 rpm and populate at least five bins to replace the last result. This filters short throttle blips
  and sparsely sampled bursts.
- Each 250 rpm bin retains the highest measured Nm and PS independently, with the original RPM for each.
  At roughly 20 samples per pull, this width keeps most observations while merging near-duplicates. Straight
  segments interpolate between points up to 750 rpm apart. Longer intervals stay blank. Best values are the
  independent per-bin maxima across complete pulls since initialization, so the two best traces can combine
  several passes.

## Accuracy and scales

The torque is the ECU's calculated whole-Nm reading. RPM is also supplied in whole units. PS is
`Nm × rpm / 7023.5`, rounded to the nearest whole PS with integer arithmetic. The conversion contributes at
most half a PS of rounding. The timing window describes request stamps. The inputs can already contain held
values and do not expose sensor timestamps. ECU torque estimation, timing skew and sparse sampling can all
shift the reported peaks. The peak captions report the highest sampled values at their observed RPM.

Pass the parsed `scales.cfg` values to `power_init`. The chart starts at 1000 rpm and uses the same
supported upper RPM and Nm scales as the main panel, with 8000 rpm and 600 Nm as fallbacks. The PS ceiling is
75% of the power implied by maximum configured torque at maximum configured RPM, rounded up to 100 PS.
This budgets room for torque to taper as RPM rises. The chart clips at its limits while numeric readings and
peak captions retain their values.

A drive can establish whether the configured torque scale reliably qualifies a pull, whether the timing and
drop tolerances separate pulls and shifts, and how closely the ECU readings and peaks agree with a synchronized
reference. Frame time and glance readability also need verification on the head unit. `PowerState` is plain data
owned by the caller. The rendering function reuses a single set of buffers and is intended for serial calls
from the painter. The module has no painter or page wiring.

## Build and verification

On Windows, run from the worktree root. Pillow is loaded from `build/deps`. The QNX compiler scratch directory
is under `build/power`. The screen uses the shared PNG encoder.

```powershell
$env:PYTHONPATH = "$PWD\build\deps"
$env:NBT_QNX650 = 'C:\QNX650'
python -B apps/boost-sport/screens/power/build.py
python -B apps/boost-sport/screens/power/build.py --host-art

$env:DOCKER_CONFIG = "$PWD\build\docker"
$env:MSYS_NO_PATHCONV = '1'
Copy-Item C:/QNX650/target/qnx6/usr/include/zlib.h,C:/QNX650/target/qnx6/usr/include/zconf.h build/power
docker run --rm -v "${PWD}:/src" -w /src qnx-open-host sh -c 'sh apps/boost-sport/screens/power/test_host.sh'
python -B apps/boost-sport/screens/power/previews.py
python -B tools/check/check_rules.py
```

The container includes the zlib runtime and Python's zlib module. The staged headers supply its missing C
headers. The host checks replay a timestamped synthetic pull, exercise pairing and pull boundaries, and render
256 stress frames over all 32 scale combinations. The replay fixture is generated test data. The bare PNGs are
under `build/` and the four factory-framed previews are under `docs/images/`.
