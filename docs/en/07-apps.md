<!-- SPDX-License-Identifier: GPL-3.0-only -->
# iDrive apps and faults of all units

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
| xDrive | read-only: DSC function, transfer case request, front axle torque |
| Fault memory | faults of the DME and of the NBT itself in iDrive, with texts, and clearing |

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

## Faults of all units

- «Read faults of all units»: the NBT asks all ~108 addresses of the list in turn (`22 F1 50` software version,
  `19 02 0C` faults). Units the car does not have stay silent. Takes up to a few minutes. The result goes to the log.
- «Clear the faults found»: only the units with faults. Before each unit `nbt_faults` asks the DME for rpm and speed and
  clears (`14 FF FF FF`) only at 0 rpm and 0 km/h. The unit is read again afterwards.
- If an iDrive page that reads the car is open, NBT Tool says «busy». Leave the page.

## Safety

- The only write is the fault memory clear command. No coding, nothing else.
- The pages, `nbt_xdrive` and `nbt_faults` share one lock: two of them never talk to the units at once.
- Removal: the manifest first (iDrive stops loading the page), then the folder.
