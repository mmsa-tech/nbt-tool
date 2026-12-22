<!-- SPDX-License-Identifier: GPL-3.0-only -->
# iDrive apps

The «Apps» page (NBT Tool 1.5.0). It works over SSH only (opened on the first page).

> Based on myNBT-iD4-Apps by Kamil Bugla (Kammelleon), https://github.com/Kammelleon

> ⚠️ Not yet validated in a car. The first time, install one app (Temperatures), restart the NBT and check that it
> shows up and works. Only then the rest.

## The apps

| App | Shows |
|---|---|
| Performance | rpm, speed, torque, coolant and oil temperatures |
| Acceleration Timer | 0–100, 100–200, 80–120 km/h times, last and best |
| Trip and Fuel | fuel use, range, trip averages, battery |
| Temperatures | coolant, engine and gearbox oil, charge air |
| Tuning Health | boost, rail pressure and lambda against targets, temperatures |
| xDrive | read-only: DSC function, transfer case request, front axle torque. Cars: X3 F25, X5 F15 / 5 series F10, X5 F15 2016, 4 series F32 / 3 series GT F34; others show Unsupported |
| Engine (N20) | per cylinder: misfires and ignition angle; VANOS, Valvetronic valve lift, mixture corrections |
| Fault memory | faults of every control unit on its own iDrive page: an overview of units, faults with texts, clearing one unit at a time |

The iDrive pages come from myNBT-iD4-Apps (GPL-3.0). The link to the car (MOST) and the fault reader `nbt_faults` are
written anew, so the apps carry none of myNBT's PolyForm code. Licenses: [NOTICE.md](../../NOTICE.md).

## Installing

1. «SSH access / NBT» page: SSH is open.
2. «Apps» → «Check state»: each app shows whether it is already there.
3. Tick the apps, pick the engine (default **N20 (MEVD17.2.4)**) → «Install selected on the NBT».
4. The program:
   - reads the NBT's own iDrive libraries and checks they have every function the pages need;
   - checks that the Etch id is not used by another plugin;
   - removes `armed` and the manifest, copies every file with a cksum check, the manifest last;
   - resets the start guard and writes `armed`.
5. **Restart the NBT**: «Restart the NBT (ENET)» (needs ENET), or switch the car off and lock it for 15 min.
   Do not restart iDrive alone: a page that starts a second time in the same boot turns itself off.

A page that did not start properly turns itself off (state «turned itself off»). Install it again and send the
«App logs».

## Room on the NBT

"Check status" and every install read the free space on the NBT (`df -k` for the plugin folder and `/fs/ram3`),
the size of each plugin in the Plugins folder, other people's too (CarPlay / Android Auto mods, for example), and
the free memory (`pidin info`). All of it goes to the tab's log. An install that would leave less than 20 MB free
stops before the first write. Other plugins are only counted, never changed. When the `df` output cannot be read,
the log warns and the install goes on as before.

> The `df` and `pidin` output of a real NBT has not been checked yet; the check will be tuned to it.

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

## Fault memory: every unit

1. iDrive → Vehicle information → Fault memory → **Search for control units**.
   The NBT asks all 108 addresses of the list in turn. Units the car does not have stay silent. Up to ~2.5 min.
   The icons on the left work as on xDrive: ▲ ▼ choose, → open, ⟳ read, magnifier search.
2. The overview shows how many faults there are, how many are active now (red dot) and stored (amber).
   Units with active faults come first, then those with stored ones, then those that did not answer (grey).
   All units without faults share the last row; → lists them. The list of units is kept, so **⟳** then asks only those units (a few seconds each).
3. ▲ ▼ choose a unit (blue frame), → shows its faults marked ACTIVE or STORED, with the whole text of the chosen
   one below. → again opens the fault: its code, ACTIVE or STORED, and the full text.
   A green dot at the bottom: the text is for this version of the unit; amber: for a similar unit, it may differ.
4. The bin on the unit screen clears that unit only: confirmation, engine off, car still. The unit is read again.
5. In split screen the rows get narrower and the texts on the right are hidden.

Texts are English, from `faults.db` (7.2 MB): 413 unit versions, looked up by unit version and code.

Search again after control units were changed in the car.

## Checking in the emulator (no car)

The pages can be looked at on the PC in [BMW-NBT-Emulator](https://github.com/DAviS0d/BMW-NBT-Emulator).
Get it separately, with its firmware, as its README says. The emulator itself is not changed: the script makes
a separate copy of its image with our apps in the emulator's `outputs/mmsa-apps` folder.

1. Build the copy (Windows cmd, in `app/apps_src`, safe):
   `py -3.13 -B tools/emulator/make_emulator_image.py --emulator "<emulator folder>"`
2. Start the emulator with it (Windows cmd, same folder, safe):
   `py -3 tools/emulator/run_emulator.py --emulator "<emulator folder>"`

The emulator has no car (MOST, CAN, diagnostics), so only screens, buttons and navigation can be checked.
Boost, temperatures and other data stay empty. In this copy Fault memory runs with a demo car
(8 made-up units with real fault codes), so the unit list, faults and descriptions show.
The demo reader exists only in the emulator copy; it is never installed in a car.

Good to know:
- The apps are under **Vehicle information**, at the bottom of the list.
- The "keep the head unit on" notice and the 2-minute check come at every start: the emulator's app folder is new
  each time. In the emulator the check starts a few minutes late.
- The programs that read car data are left out of the copy: the emulator lacks the libraries they need.
- The emulator's image sits close to the memory limit the NBT starts with, so the script first drops old unused bytes
  from the copy (~4.7 MB) and leaves the system programs where they are.
  To add only some apps: `--apps FaultCodes,XDrive`.

## Safety

- The page writes nothing to the car's control units: it only copies the app files to the NBT.
- The pages and `nbt_xdrive` share one lock: two of them never talk to the units at once.
- Removal: the manifest first (iDrive stops loading the page), then the folder.
