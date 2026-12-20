<!-- SPDX-License-Identifier: GPL-3.0-only -->
<!-- operation, timing accuracy, reader sharing and verification of the Acceleration page -->

# Acceleration Timer for NBT Classic

Open **Vehicle information → Acceleration**. The header reads **Acceleration**. The flag requests fresh readings and Back
returns to Vehicle information. The app installs into its own folder and can stay installed next to
[Performance](../boost-sport/README.md) and Boost and Torque. Results stay in memory while the plugin is loaded.

![Acceleration page in iDrive with simulated speed](../../docs/images/acceleration-timer.png)

The preview is a QEMU frame with simulated CDS speed. iDrive draws the header and toolbar.
The PC build renders Saira Condensed Bold and Medium under the
[SIL Open Font License 1.1](../../platform/sport-page/panel/fonts/OFL.txt).

## What the page shows

The large digits show elapsed seconds for the foreground run and hold the finished time. Road speed is the latest
valid whole-km/h reading. The right column keeps the last and quickest completed times for each interval. The
segmented strip shows progress through the displayed speed interval. The chart plots the sampled speed against
time since the lower crossing, relative to the interval limits. An aborted run keeps its partial trace and leaves
the large timer blank. A missing speed appears as a dash.

Stop and hold 0 km/h for at least one sampled second until the page reads **READY**, then drive through
100 km/h to time a launch. Rolling timing starts on the upward crossing of 80 or 100 km/h and ends at 120 or
200 km/h respectively. Use a closed course for performance runs. The intervals can overlap. The oldest active
run gets the large timer, and a completed run can hold it for one second before an overlapping run takes over.
WAITING means no interval has started and the launch is unarmed. READY clears the trace and shows 0.0 s.
An aborted attempt leaves the last and best completed results available in the table.

With iDrive's split screen on, the large timer, the status and the strip always show the 0 to 100 km/h run. The
last and best results of 0–100 and 100–200 stand below. 80–120 and the speed trace have no room there, but all
three intervals are still timed.

The strip follows current speed across 40 segments. The chart samples the stored trace at evenly spaced
times, interpolating between retained points. Up to 24 columns fill the smallest scale that fits the run
(5, 10, 20, 30, 60 or 120 seconds). The newest column lights up in pale blue while timing.

## Timing and accuracy

The timer uses monotonic CDS delivery timestamps, or the fallback reader's speed timestamps when the N55-only DME
fallback is built in (it is off by default).
It interpolates each crossing between adjacent valid samples in integer milliseconds.
The launch uses the last zero-speed sample as the lower crossing, so actual motion can
begin anywhere between that sample and the first positive one. Last and best are stored in milliseconds, with
the page rounding to the nearest tenth of a second. Best compares the stored durations, so two displayed
times can tie while one has a shorter estimate.

At a 200 ms sample cadence each crossing is bracketed by about 0.2 s. Linear interpolation can narrow the
estimate when speed changes smoothly. The two brackets alone can contribute up to about 0.4 s of timing error
at that cadence if the true crossings lie at the less favorable ends. Display rounding adds up to 0.05 s.
Whole-km/h quantization is more consequential when acceleration is slow. For example, a 0.5 km/h rounding
error at 2 km/h per second shifts a crossing estimate by 0.25 s. A few tenths is a reasonable working
expectation in smooth runs with fresh samples. Irregular spacing, repeated readings and latency in the speed
feed can increase the error. A drive against a synchronized reference is needed to measure actual error,
signal latency and cadence, as well as chart readability and rendering cost on the head unit.

An interval aborts after a sample gap over 650 ms. The same gap breaks the standstill needed to arm.
CDS requests 200 ms change notifications, but a steady zero can be silent. While the page is focused it asks
for a speed that stayed quiet for 300 ms, so a standstill keeps producing samples inside the gap.
The display can still show speed for 2.2 seconds. Cached readings never extend a run.
A missing or out-of-range reading (outside 0–350 km/h) also breaks the bracket. A drop
of 4 km/h from the peak, a return to zero, two seconds without a higher speed, or a run beyond 120 seconds
ends the attempt. The four-km/h threshold leaves room for whole-km/h jitter. The bounded trace retains both
ends and thins older samples for long runs.

## Lifecycle, reader and isolation

* `libAccelerationTimer.so` loads as one Etch 217 plugin with one toolbar state. It uses the same
  [Sport page](../../platform/sport-page) as Performance: CDS subscriptions three seconds after the start at the
  earliest, a refresh every 150 ms while focused, the startup guard and the first-display proof. Its markers and
  files live in `/var/opt/hmi/data/rw/Plugins/AccelerationTimer`. The app creates no WAL window.
* With the N55-only DME fallback built in (off by default), when CDS leaves a reading missing for 2.2 s, the page
  starts its own copy of
  [nbt_sport](../../platform/sport-reader/README.md) from its own folder. The copy reads its own want and reply
  files (`/fs/ram3/acceleration-timer-*`) and takes the one reader lock that Performance's copy and Boost and
  Torque's `nbt_boost` take too, so only one reader polls the MOST tunnel at a time. Only one page is on
  screen, and a page withdraws its demand on focus loss. A reader still held by the page just left exits after ten
  seconds without demand; the page retries its start up to six times per visit, 6.5 s apart, and keeps
  using CDS in the meantime. The S3 record carries a refusal mask and four timestamped raw values.
  The page scales speed and skips refused fields for this visit. Other reads continue.
* Uninstalling Performance or Boost and Torque removes only their folders. This app keeps its own reader copy and
  works when it is the only one installed.

## Build and check from the repository root

Use QNX SDP 6.5 for x86, Python with Pillow, Node and the two Classic framework libraries in `local/hmi-libs`.

```sh
python -B apps/acceleration-timer/build.py
python -B apps/acceleration-timer/panel/test_panel.py
node apps/acceleration-timer/installer/stage.js
node tools/test/sport_package.js acceleration-timer
node tools/test/sport_package.js both
npm test
```

The C and C++ tests in `tools/test/run_host_tests.sh` check interpolated crossings, aborts, overlapping runs,
trace thinning, scale changes, rounding, model selection, arming on the page and the 300 ms speed question.
The panel test checks the state, its single flag action and every installed image with Pillow.
In QEMU, feed simulated speed through the CDS callbacks, including a sampled stop, a launch through 200 km/h and
a slowing run. Check the lit segments, trace columns, result digits and the return via Back.

Use [Apps Manager](../../manager/README.md) with `build/payload/acceleration-timer`.

## Recovery

Recovery works as for [Performance](../boost-sport/README.md#recovery-and-first-hardware-verification): the shared
guard disables the app after an unfinished start or a second load in one head unit boot, a USB drive with
`disable_aacp.txt` vetoes loading, and a reinstall makes the new library prove its start and first display again.

See [LICENSE.md](LICENSE.md) for the noncommercial restriction on the linked diagnostic reader.
