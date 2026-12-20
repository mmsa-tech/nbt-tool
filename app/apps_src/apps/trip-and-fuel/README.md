<!-- SPDX-License-Identifier: GPL-3.0-only -->
<!-- display units, CDS limits and the cluster's trip distance and verification of the Trip and Fuel page -->

# Trip and Fuel for NBT Classic

Open **Vehicle information > Trip and Fuel**. Press the flag to request fresh readings or Back to return to Vehicle information.
The page uses CDS on any engine. When CDS gives no road speed, its copy of the standard reader asks the engine
control unit, with the tables chosen in Apps Manager.
The trip distance is not in CDS, so a second program, `nbt_trip`, asks the instrument cluster for it.

![Trip and Fuel with simulated CDS readings in QEMU](../../docs/images/trip-and-fuel.png)

## Readings

A dash means missing, invalid or expired data. Each visit starts empty. Road speed expires at 2.2 seconds, the latest
counter sample at 1.5 seconds. The other fields expire at 5 seconds. Both averages use the second trip computer
value and require unit 1. **DISTANCE** is the distance since the trip computer was reset, the one these averages
cover. Opening the page does not reset it.

With iDrive's split screen on, consumption, tank, range, average consumption and distance stay. The consumption bar
has one color there.

| CDS property | Accepted values and display |
| --- | --- |
| engine.consumption | Whole counts from 0 to 65535. Rates up to 999.9, with the bar full at 20. |
| driving.speedActual | 0 to 400 km/h. The rate needs fresh speed even at a stop. |
| sensors.fuel | Range 0 to 3000 km, level 0 to 99 L, reserve flag 0 or 1. |
| driving.averageConsumption | averageConsumption2 from 0 to 99.9 L/100 km. |
| driving.averageSpeed | averageSpeed2 from 0 to 400 km/h, rounded to whole km/h. |
| driving.odometer | 0 to 999999 whole km. Not shown: it moves the trip distance on during a visit. |
| sensors.temperatureExterior | -60 to 70 degrees Celsius. Light blue at or below 3 degrees. |
| sensors.battery | 0 to 100 percent starter battery charge. 255 means unavailable. |
| sensors.temperatureInterior | -60 to 90 degrees Celsius. |

The counter requests one sample per second. The calculation follows the phone trip overlay at its default
fuel scale. Across the latest six samples, each increase wraps modulo 65536. After at least two seconds,
the sum divided by elapsed seconds and multiplied by 0.0036 gives L/h, assuming one microlitre per count.
From 5 km/h the page divides L/h by speed and multiplies by 100 for L/100 km. A bad sample, a gap of more
than 1.5 seconds, a step above 150 L/h (with 300 ms allowed for delivery jitter) or above 60000 counts starts the window again. The consumption bar lights one segment per 0.5 unit. When the units match,
the part up to the trip average lights blue and any excess lights white.

## Trip distance

After the first panel of each visit the page starts `nbt_trip`. It registers as a MOST client, sends one Get for
BordcomputerTravelData (E0/00 function 511) to the cluster at 0101 and exits with the answer. This is the function
behind iDrive's own trip computer page. Without an answer it asks again after two seconds, three times at most,
and it never runs longer than 15 seconds. Nothing is sent while the page is closed.

The big-endian answer holds a zero word, hours, minutes (one byte), whole kilometres and a word of unknown meaning.
FFFE and FFFF count as missing. The program leaves `T1 <monotonic_ms> <km>` in `/fs/ram3/trip-and-fuel-distance`.
The page accepts only a record written since the visit began and then adds the kilometres the odometer gains.
Without an answer the distance stays a dash. The result or the reason goes to `/fs/ram3/trip-and-fuel-reader.log`.

The tank bar has a fixed 0 to 80 L scale, labelled in litres, because the tank capacity is unknown.
The first five segments are red. The reserve flag adds **RESERVE** next to the litres.
Range comes directly from CDS.

## Verification

The odometer and cabin temperature have no vehicle samples yet. Kilometres and degrees Celsius are assumptions.
Compare the distance with iDrive's trip computer page.
Check the counter scale against measured consumption and confirm the average speed unit, battery percentage,
reserve flag, ranges and update intervals. The page log at `/fs/ram3/trip-and-fuel-page.log` records the first
complete text for each additional property per load except the odometer, including the average unit codes, plus speed availability,
GET timeouts and silent properties after a visit of at least ten seconds. Compare these readings with the
instruments. A single counter value cannot establish the fuel scale.

The [Sport page](../../platform/sport-page/README.md) provides the 150 ms refresh, startup guard and first
display proof. The plugin uses Etch 223 and installs in `/var/opt/hmi/data/rw/Plugins/TripAndFuel`.
See [LICENSE.md](LICENSE.md) for Saira Condensed and the noncommercial terms of the two programs.

## Build and check

Use QNX SDP 6.5 for x86, the Classic libraries in `local/hmi-libs`, Python with Pillow and Node.
Run the host suite in `tools/test/run_host_tests.sh` and these commands from the repository root.

```sh
python -B apps/trip-and-fuel/build.py
python -B apps/trip-and-fuel/panel/test_panel.py
node apps/trip-and-fuel/installer/stage.js
node tools/test/sport_package.js trip-and-fuel
npm test
```

In Classic QEMU, simulate driving, a stop, reserve and missing values through the CDS callbacks.
Check the digits and both bars against the installed images, then leave with Back and reopen the page.
