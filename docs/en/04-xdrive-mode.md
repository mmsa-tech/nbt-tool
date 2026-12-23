[← Ukrainian language](03-ukrainian.md) · **xDrive mode** · [Building →](05-build.md)

# ⚙️ xDrive mode

<img src="../img/en_tab3_xd.png" width="820">

Temporarily **switch the front axle off** (xDrive OFF = RWD) and **back to stock** (xDrive ON = AWD) on an
F-series xDrive car with a plain NBT. Switch from the PC, or straight from the iDrive menu: **Settings → xDrive mode**.

> ✅ Checked in a car: BMW X3 F25, NBT Tool 1.4.1 — reading, switching OFF (RWD) and back ON (AWD).

> Track / private ground only. Without the front axle the car behaves differently, and DSC warnings may show in the cluster.

## The iDrive page (since 1.4.3)

<img src="../img/idrive_xdrive_mode.png" width="820">

Screenshot from the NBT emulator with test data. Mode and status at the top, under them speed, selector, engine speed,
car and the DSC / LMV codes. The check mark shows the active mode. When switching is not allowed, the top line says why.

> ⚠️ The new page is checked in the emulator, not in a car yet. Switching and the safety checks are the same as in 1.4.1.
> If xDrive mode is already installed, install it again and reboot the NBT to get the new page.

## What changed in 1.4.0

| | before 1.4.0 («Drift mode») | 1.4.0 («xDrive mode») |
|---|---|---|
| Path to the DSC | ENET → ZGW (HSFZ TCP 6801) | **the NBT's own MOST** → diagnosis tunnel 06.F0 |
| Needed in the car | an OBD plug (510 Ω between pins 8 and 16) or an ENET cable | **nothing** |
| Checks | DSC profile | **DSC + LMV + EGS** from the list, 0 km/h, P, engine running, read-back |

## What happens on a press

<img src="../img/en_xdrive_sequence.svg" width="900">

1. The iDrive plugin (or NBT_Tool over SSH) starts the **`nbt_xdrive`** program on the NBT.
2. `nbt_xdrive` connects to `DSYSMOSTServer` (DSI) and registers as a client. In the MOST registry it looks for the device
   with key **06F0**, which is the diagnosis tunnel.
3. UDS goes through the tunnel as `63 F0 31 01 0F 0B <ecu> <length> <request>`. The car's gateway passes it on to that ECU.
4. Reading comes first:

| What | ECU | Request | Why |
|---|---|---|---|
| software id | DSC 0x29, LMV 0x19, EGS 0x18 | `22 F1 50` | the combination must be on the verified list |
| mode | DSC | `22 DB E1` | 01 = AWD, 00 = RWD |
| transfer case | LMV | `22 40 02` | 3rd byte: 20 = AWD, 28 / 70 / E8 = RWD |
| speed | DME 0x12 | `01 0D` | must be 0 |
| rpm | DME | `01 0C` | the engine must run |
| selector | EGS | `22 DA 27` | the exact "P" record: `62 DA 27 00 01 00 00 00 00` |

5. If **everything** is fine and was read within 3 s: write `2E DB E1 00` (RWD) or `2E DB E1 01` (AWD) to the DSC.
6. Read-back: DBE1 + 4002 must show the new mode. Otherwise the status is "Written, read-back differs".

**Any failed check → no write.** An ECU that does not answer, a moving car, not in P, engine off, a car not on the list:
the page shows the reason.

## Verified cars

| Car | DSC | LMV | EGS |
|---|---|---|---|
| X3 F25 | 0F1620 | 0F1480 | 0F14B0 |
| X5 F15 / 5er F10 | 0F1BD0 | 0F1480 | 0F14B0 |
| X5 F15 2016 | 0F1BD0 | 0F1480 | 0F14B8 |
| 4er F32 / 3er GT F34 | 0F1860 | 0F1480 | 0F14B0 |

Taken from the NBTxDrive compatibility list (without the 40e hybrid). An unknown combination is **read only**.
To add a car, send the three numbers shown by «Identify car».

## The NBT_Tool tab

| Button | What it does |
|---|---|
| **Identify car** | `nbt_xdrive check`. Works **before** the install too: the program is copied to `/fs/ram3` (RAM) for the check |
| **xDrive OFF (RWD)** / **xDrive ON (AWD)** | `nbt_xdrive rwd` / `awd` over SSH; the NBT does every check |
| **INSTALL XDRIVE MODE ON THE NBT** | check first → files to `Plugins/NbtXdMode/*.new` → cksum each → one-line `mv` → the old `NbtDrift` is removed → 12 s for the disk and cksum again → the app offers to reboot the NBT over ENET |
| **Plugin log** | `tail /fs/ram3/nbt-xdmode.log` |
| **Remove from NBT** | Only while the car is in AWD; it leaves the menu after the NBT is rebooted |

## Files on the NBT

```
/var/opt/hmi/data/rw/Plugins/NbtXdMode/
  libNbtXdMode.so            iDrive plugin (bmw::PluginApp)
  nbt_xdrive                 the program (QNX x86, ~15 KB)
  NbtXdMode.xml / .manifest  plugin page and description
  NbtXdMode_ALL_Texts.zip    texts (English)
/fs/ram3/nbt-xdmode.log      log (RAM, gone after a restart)
/fs/ram3/nbt_xdrive.lock     one run at a time
```

`nbt_xdrive` stops itself after 25 s. The iDrive page reads the car at most once every 10 s.

## Code and tests

| | |
|---|---|
| `app/xdrive_src/nbt_xdrive.c` | the program on the NBT (C, freestanding, Zig) |
| `app/xdrive_src/xdrive_plugin.cpp` | the iDrive plugin |
| `app/xdrive_src/build_xdrive.py` | build (`--test` also runs the tests on Linux) |
| `app/xdrive_src/test/fake_car.c` | simulated MOST server and car: DSC / LMV / EGS / DME, segments, NRCs, "response pending", silent ECUs |
| `test_helper.py` · `test_plugin.py` · `test_tool_e2e.py` | 26 program scenarios · 6 plugin · the tab over real SSH |
| `app/xdrive_mode.py` | the NBT_Tool tab |

Details and origins: `app/xdrive_src/THIRD_PARTY.txt`.
