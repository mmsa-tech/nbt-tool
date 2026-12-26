# Cluster temperatures

Oil and coolant temperature in the 6WA instrument cluster (BMW X3 F25), by itself at every start of the head unit.
Not checked in a car: only in an emulator that runs the head unit's and the cluster's own software (006_041).

- `page/`: the iDrive page (plugin id 502). It takes `engine.temperature` and `navigation.guidanceStatus` from CDS, writes
  them once a second to `/fs/ram3/cluster-temps.values` and keeps `nbt_dials` running while the switch is on.
- `program/nbt_dials.c`: the MOST side; `program/dials.c`: all decisions, tested on a PC (`program/test_dials.c`).

## Where the values stand

The cluster's areas `TopFrame` and `ComingStreet`, asked for by name (function block 82, function 201). Measured in the
emulator, for fields the head unit can write to:

| Field | On the cluster | On the head-up display |
|---|---|---|
| `GuidingIcon` (arrow) | centre, 126 x 126 | the same picture |
| `Distance` + `Unit` | left of the mileage, 3 digits | the same |
| `LaneGuidance` | over the mileage | the same |
| `ComingStreet` | right of the mileage, **two lines** | **one line** |
| steering wheel list (function block CA) | right, over the rev counter's edge | when the cluster's other processor opens it there |

So the line starts with 33 spaces: the cluster wraps the values into its second line, on the head-up display they stand
beyond its edge. No colour is visible on one display only (all 256 tried).

## Test

    python -m ziglang cc -O1 -I../.. -o test_dials program/test_dials.c program/dials.c && ./test_dials
