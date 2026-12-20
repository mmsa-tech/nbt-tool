<!-- SPDX-License-Identifier: GPL-3.0-only -->
<!-- building a Classic iDrive app with one Sport screen -->
# Sport page

Use `apps/acceleration-timer` as a small example. Build `page/entry.cpp` with this folder's
`page.cpp`, `visit.cpp`, `subscriptions.cpp`, `reports.cpp` and `tick.cpp`, and put `nbt_log` next to the library with
`build_session_log` from `tools/build/session_log.py`. Export `pluginAppInfo` with
`sport_page::create<YourScreen>` and `sport_page::destroy`. Give the app its own manifest, connector id,
library, install directory, `page/template.xml` and text and image archives. Keep state 10, focus event 20
and refresh action 21. Define `sport_page::files` with `SPORT_PAGE_FILES` and the app's `ram_files.h`
(want, DID, loaded, page log and reader log). For the packaged `nbt_sport` reader define `sport::files`
in `reader/files.cpp` with matching paths, a DID temporary file and the common lock. DME fallback defaults off.
A screen with its own channel table also links `reader/files.cpp` into the page and builds it with
`-DSPORT_PAGE_CHANNELS=sport::channelCount`, as `apps/engine-temperatures/build.py` does: the page accepts only
a reply record with exactly that many channels. The raw sample limit defaults to 65535. Pages that read
up to four bytes per field can use `-DSPORT_PAGE_RAW_LIMIT=0xFFFFFFFFu` and check each field before use.

## Screen

Derive a default-constructible class from `sport_page::Screen` in `screen.hpp`. The page owns one instance.
Return a contiguous model range with `first()` and `count()`. Fill every slot of `ids` in model order.
`blank(ids)` must reproduce the installed defaults before entry and on faults. Each 150 ms tick calls
`expire(now_ms)` then `select(data, ids)`. Check `data.valid` before using a reading.
`readings()` returns a mask of `SPORT_RPM`, `SPORT_KMH`, `SPORT_NM`, `SPORT_COOLANT` and `SPORT_OIL`
(default `SPORT_ALL`, zero for none). Either temperature selects one shared property.
`speed(stamp_ms, kmh, valid)` gets individual speed samples. Reserve `timing() == true` for timers
(300 ms quiet speed polling and extended blank retries).

Return the path of a short program from `program()` to have the page start it once per visit, after the first panel.
Its messages go to the reader log. Name it under `programs` in `sportPaths`, so Apps Manager checks and installs it.

Return pointers to stable `Feed` entries from `feed(i)`, starting at zero and ending at null or eight entries.
Use distinct additional property names. For example, `{"sensors.fuel", 700, 900, true}` requests 700 ms
notifications, a GET after 900 ms of quiet and first-text logging. Subscriptions start on a live tick at least
3 s after creation and stay registered. A 5 s GET timeout pauses polling until a callback, refresh or re-entry.
The first ambiguous reply after timeout or blur with a pending GET only settles the request.

Clear feed state in `enter()` on each visit. In `deliver(i, text, stamp_ms)`, store values and monotonic
timestamps under the page lock. Text lasts only for the call and is null for incomplete or non-ASCII input
(159 characters maximum). Invalidate bad or expired values. Include `platform/sport-page/value.hpp` and use
`sport_page::cds::thousandths(text, "fuel", "range", value)` or pass `"odometer", 0` for a scalar.
Success sets an `int64_t` from up to six decimals, rounding ties away from zero. Failure leaves it unchanged.
Log with `note` only: it never waits ([session log](../session-log/README.md)). Once per load the page logs each opted-in feed's first complete text (up to 120 characters) and reports
each feed silent at the end of a visit lasting at least 10 s without a delivery.

## Screen DIDs

Define `sport::channels` and `sport::channelCount` in the app's `reader/files.cpp` as in the
[reader contract](../sport-reader/README.md). Use the same channel order on both sides.
The page reads the reader's `S3` record before `expire` and asks for demand after applying the panel
on each shown tick. These calls run under the page lock.

```cpp
virtual unsigned wantedDids(uint64_t) const { return 0; }
virtual void didReply(unsigned, unsigned, uint64_t) {}
virtual void didRefused(unsigned) {}
```

Return a mask of due channels from `wantedDids(now_ms)`. Bit `1u << i` selects channel index `i`.
`didReply(i, raw, reply_ms)` delivers a requested sample once per newer timestamp in this visit,
even if the raw number repeats. `didRefused(i)` arrives once per requested refused channel per visit.
Clear cached data in `enter()`. Keep each reply time and apply age and conversion rules in the screen.
A missing record gives no callback. A reader still running on re-entry retains its refusals.

For example, with charge air at index 0 and gearbox oil at index 1, keep air in every round and ask
for oil only when its last good reply is at least five seconds old. Set `oil_ms` to zero on entry and
update it from `didReply` after validating oil. The reader rotates only through requested channels.

```cpp
unsigned wantedDids(uint64_t now_ms) const {
    return recent(now_ms, oil_ms, 5000) ? 1u : 3u;
}
```

The page combines screen demand with any missing CDS fields when `SPORT_DME_FALLBACK=1`.
That option requires the four fallback channels first. Screen demand works independently of it.
The default screen with fallback off creates no demand file and launches no reader. The page refreshes
nonzero demand every tick and withdraws it on blur, close or zero demand. It makes at most six start
attempts per visit, at least 6.5 seconds apart, while the reader is absent and demand continues.

## Images and startup

In `panel/layout.py`, use `Panel.add` for installed PNG ids and `Panel.place` for model ids, initial images
and positions inside 1024 by 374. `ImageSet<first, last>` and `copy` map the chosen archive ids to slots.
Only changed ids go to `updateModel`. Classic draws the first 60 images of a page and leaves out the rest, also
when some are outside the screen. `tools/build/idrive_page.py` requires that, XML under 100,000 bytes, at most
240 components and 240 models, and an image ZIP under 900,000 bytes.

iDrive's split screen leaves the left 690 pixels. After `Panel.split = True`, `place` adds images for that layout
only and `move` gives an image of the full layout its place there. What has no place in a layout is hidden in it.
iDrive switches between both by itself, so the page's code updates all images and knows nothing about it.

Install with `armed`. USB disable markers or `disabled` block startup. A same-boot reload, an unproven
`attempt` or interrupted first display (`active` without `displayed`) disables the app on the next load.
While an app without `proven` runs its first two minutes, `platform/idrive/notice.hpp` asks the driver in an iDrive
popup to leave the head unit on. Several new apps share one popup. `tools/build/first_start_notice.py` adds it to
every page's description and takes the ids 6 to 9 and 11 to 18.

The page proves startup after 120 s (`proven`) and first display after 20 s of stable drawing (`displayed`).
A clean early exit from the page clears the display attempt. Proofs belong to the installed library.

Run `tools/test/run_host_tests.sh`, each app's `build.py`, `panel/test_panel.py` and `installer/stage.js`,
then `node tools/test/sport_package.js both`, `npm test`, `python -B tools/check/check_rules.py` and
`python -B tools/check/check_rules.py platform/sport-page`. Verify simulated CDS updates in Classic QEMU.
