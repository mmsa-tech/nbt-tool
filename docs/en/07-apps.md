[← Language-pack scripts](06-language-tools.md) · **Apps** · [README](../../README.md)

# 🩺 iDrive apps

<img src="../img/en_tab4_apps.png" width="820">

This tab puts pages on the NBT that open straight from the iDrive menu. The main one is **Fault memory**: the faults
of every control unit in the car, with descriptions. In the car it needs neither ENET nor an OBD adapter: the NBT asks the
units itself over the MOST bus.

> ⚠️ Checked in a car **only with the N20 engine** (BMW X3 F25). Other engines are not checked. Also covered by PC tests and the NBT emulator.

> Based on myNBT-iD4-Apps by Kamil Bugla (Kammelleon), https://github.com/Kammelleon (GPL-3.0).
> The fault reader `nbt_faults` and the MOST link are MMSA TECH's own code.

## Installing

1. [SSH access / NBT](01-ssh.md) tab: SSH must be open.
2. Apps → **Check state**: shows whether the app is installed and how much room the NBT has.
3. Tick Fault memory → **INSTALL SELECTED ON THE NBT**. The app takes about 7.5 MB.
4. **REBOOT NBT**, or switch the car off and lock it for 15 min.
5. In iDrive: **Vehicle information → Fault memory**.

| State | Meaning |
|---|---|
| installed ✔ | the files are in place, the page has not started yet |
| working ✔ | the page has already started properly |
| old version | the NBT has another version of the files: install again |
| incomplete | the copy was cut short: install again |
| turned itself off | the start failed and the guard disabled the page: save «App logs» and install again |

## Apps only in the test branch

The branch `nbt-tool-apps` also has these pages (from myNBT-iD4-Apps, ids 216–228):

| App | Shows |
|---|---|
| Performance | rpm, speed, torque, coolant and oil temperatures |
| Acceleration Timer | 0–100, 100–200, 80–120 km/h times, last and best |
| Trip and Fuel | fuel use, range, trip averages, battery |
| Temperatures | coolant, engine and gearbox oil, charge air |
| Tuning Health | boost, rail pressure and lambda against targets, temperatures |
| xDrive | read-only: DSC function, transfer case request, front axle torque. Cars: X3 F25, X5 F15 / 5 series F10, X5 F15 2016, 4 series F32 / 3 series GT F34; others show Unsupported |
| Engine (N20) | per cylinder: misfires and ignition angle; VANOS, Valvetronic valve lift, mixture corrections |

They need the engine chosen on the tab; the default is N20 (MEVD17.2.4).

## Engine (N20)

iDrive → Vehicle information → **Engine**. Read only from the DME (16 values, each about every 2 s, the misfire
counters every 5 s):

- **Cylinders 1–4**: misfire counter and ignition angle. A red bar under a cylinder means it alone has the most
  misfires; amber means its ignition angle is 3° or more below the others (the DME is retarding it, for example
  for knock). The line under the table says the same in words.
- **VANOS** intake and exhaust and the Valvetronic **valve lift**: actual and target.
- **Mixture corrections**: adaptation and lambda controller in percent (+ means the DME adds fuel).

The DIDs come from the MEVD17.2.4 (N20) table. The N26 / N20 MEVD17.2.5 table has no VANOS and the N55 lacks
some values; those fields show "n/a". `--` means not received yet or too old. In split screen the right column
is hidden.

## Cluster temperatures: oil and coolant in the instrument cluster

The line "Oil 97°  H2O 92°" at the bottom right of a **6WA** cluster, under the rev counter. **Not checked in a car**, only
in the emulator.

- **Switch on:** Vehicle information → Cluster temperatures → **On**. From then on it starts by itself with the NBT.
- **Test picture** shows a sample (102 and 95) for 10 seconds, also while the app is off.
- **The head-up display** does not show the values; nothing has to be switched off there.
- **A route comes first:** while BMW's navigation or the phone (nbt-aacp) guides, the values go and come back after it.
- No fresh value for 5 seconds: dashes.
- The app writes nothing to control units: the temperatures come from iDrive's own data.
- Other clusters (6WB, a 6WA with one line for the street) may not show the values.

![The cluster and the head-up display in the emulator](../img/cluster_temperatures.png)

## Plugin ids

Every iDrive plugin has an id. Ours start at 500: **xDrive mode is 500, Fault memory is 501, Cluster temperatures is 502**.
The **"Plugin ids"** button shows which ids are taken on this NBT, by which plugin, and which are free. It only reads.

Equal ids do not disturb the NBT itself: iDrive does not use the id of normal plugins (seen in iDrive's code, checked in
the emulator). The Apps tab still refuses an app whose id another plugin already has.

## Overview of the units

<img src="../img/idrive_fault_overview.png" width="820">

The first time, press the **magnifier**: the NBT asks 108 addresses and remembers the units that answered (up to ~2.5 min).
After that **⟳** is enough: it reads only the units found. Search again if units in the car were replaced.

The total number of faults is at the top. Below are the units: those with active faults first (red), then stored ones
(yellow), then units that refused the read (grey). All units without faults share the last row.

| Side button | Action |
|---|---|
| ▲ ▼ | choose a row (blue frame) |
| → | open the chosen unit or fault |
| ⟳ | read the faults again |
| 🔍 magnifier | find which units the car has |
| 🗑 bin | clear this unit's faults (unit screen only) |

The controller chooses a side button, and the button moves the row on the page.

## Faults of a unit

<img src="../img/idrive_fault_unit.png" width="820">

- **ACTIVE**: the fault is present now.
- **STORED**: it happened earlier and is kept in memory, but is not present now.

The full text of the chosen fault is at the bottom. **→** opens it on its own screen:

<img src="../img/idrive_fault_detail.png" width="820">

The same code means different things in different units, so the text is looked up by the pair «unit version + code». A green
dot: the text is for exactly this unit version. A yellow dot: that version is not in the database, so the text comes from a
similar unit and may differ. The texts are in English.

In split screen the rows get narrower:

<img src="../img/idrive_fault_split.png" width="820">

## Clearing faults

1. Open the unit and press the **bin**.
2. Confirm with **Clear now** within 60 s (Cancel comes first).

Clearing works only if:

- the engine is off, the speed is 0, and these readings are fresh (at most 5 s old);
- the unit was read without a communication error in the last 5 min;
- at least 60 s have passed since the previous clear.

> ⚠️ This erases **all** faults of the chosen unit together with the data stored about them, and cannot be undone. Take a
> photo of the list first. If the problem is still there, the fault comes back.

The unit is read again after clearing. Other units are not changed.

## Safety

- The units get only three requests: unit version (`22 F1 50`), read faults (`19 02 0C`) and clear (`14 FF FF FF`), the last
  one only after a confirmation. The app does not touch coding or firmware.
- Before installing, the program checks that the NBT software has every iDrive function needed, that the app's id is not used
  by another plugin and that at least 20 MB stay free. If not, nothing is written.
- Every file is verified with `cksum`. BMW's files on the NBT are not changed.
- Fault memory and xDrive mode share one lock: they never talk to the units at the same time.
- If the page did not start properly, it turns itself off at the next start.

## What goes on the NBT

```
/var/opt/hmi/data/rw/Plugins/FaultCodes/
  libFaultCodes.so           the iDrive page
  nbt_faults                 fault reader (MOST)
  nbt_log                    page log
  faults.db                  descriptions: 413 unit versions, 85 thousand texts (7.2 MB)
  dtc-texts.txt              unit addresses and names
  FaultCodes.xml / .manifest the page and the plugin description
  FaultCodes_ALL_*.zip       texts and images
```

«Remove selected» deletes this whole folder; after the NBT restarts the page is gone from the menu.

## Code and tests

| | |
|---|---|
| `app/apps_mode.py` | the Apps tab |
| `app/plugin_ids.py` | plugin ids: taken and free |
| `app/apps_src/apps/fault-codes/page/` | the iDrive page |
| `app/apps_src/apps/fault-codes/reader/nbt_faults.c` | the fault reader on the NBT |
| `app/apps_src/apps/fault-codes/texts/` | the description database and its format |
| `app/apps_src/tools/emulator/` | a copy of the [BMW-NBT-Emulator](https://github.com/DAviS0d/BMW-NBT-Emulator) image with the app and a demo car |
| `test_reader_host.py` · `test_page_pc.py` · `test_page_layout.py` · `test_apps_mode.py` | reader · page and clearing · layout · tab tests |

How to build and run the tests: [05-build.md](05-build.md). Licenses: [NOTICE.md](../../NOTICE.md).
The iDrive screens above come from the emulator; the car and its faults are made up.
