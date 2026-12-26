<div align="center">

# NBT Tool

**A Windows app for the BMW NBT head unit (F-series): SSH, iPhone / Apple Music, Ukrainian language, xDrive mode, iDrive apps**

`1.6.8` · by **MMSA TECH** · English | [Українська](README.uk.md)

<img src="docs/img/en_tab0.png" alt="NBT Tool — main window" width="900">

</div>

---

## What it is

NBT Tool is a single Windows `.exe`. It does on a **BMW NBT** head unit (plain NBT, not EVO) what normally takes E-Sys,
PuTTY, WinSCP and manual shell commands:

| | Feature | What it does | Details |
|---|---|---|---|
| 🔑 | **SSH access / NBT** | Finds the car over ENET, opens SSH on the NBT (UDS FD2E → FD2F → FDAC), verifies port 22, reboots the NBT | [docs/en/01-ssh.md](docs/en/01-ssh.md) |
| 🎵 | **iPhone · Apple Music FIX** | Patches `iofs-mediabt.so` so the iPhone plays as plain Bluetooth audio, and Apple Music no longer restarts at the first song | [docs/en/02-apple-music-fix.md](docs/en/02-apple-music-fix.md) |
| 🇺🇦 | **Ukrainian language** | Ukrainian in place of «Русский» or «English UK» in `text.db`, with a backup, cksum checks and a revert. BMW and BMW i | [docs/en/03-ukrainian.md](docs/en/03-ukrainian.md) |
| ⚙️ | **xDrive mode** | Front axle off / on (RWD / AWD) from the PC or straight from the iDrive menu, with no OBD plug | [docs/en/04-xdrive-mode.md](docs/en/04-xdrive-mode.md) |
| 🩺 | **Apps** | Installs iDrive apps. Now: **Fault memory** — faults of every control unit of the car with descriptions, right in iDrive | [docs/en/07-apps.md](docs/en/07-apps.md) |

Also: [building the exe](docs/en/05-build.md) · [language-pack scripts](docs/en/06-language-tools.md) ·
[changelog (UA)](app/CHANGELOG.txt)

## How it all connects

<img src="docs/img/en_architecture.svg" alt="Architecture" width="900">

- The first tab talks to the **ZGW** gateway over ENET (HSFZ, TCP 6801) and opens SSH on the NBT.
- Every other tab works **over SSH only**, using paramiko built into the exe. No PuTTY, plink or separate Python is needed.
- xDrive mode and Fault memory need no ENET: the `nbt_xdrive` and `nbt_faults` programs on the NBT reach the control units over the **MOST** bus.

## Screenshots

### Program windows

| SSH access / NBT | iPhone · Apple Music FIX |
|---|---|
| <img src="docs/img/en_tab0.png" width="440"> | <img src="docs/img/en_tab1.png" width="440"> |
| **Ukrainian language** | **xDrive mode** |
| <img src="docs/img/en_tab2_loc.png" width="440"> | <img src="docs/img/en_tab3_xd.png" width="440"> |
| **Apps** | **Pop-up windows** |
| <img src="docs/img/en_tab4_apps.png" width="440"> | <img src="docs/img/en_popup.png" width="440"> |

> The windows are from app 1.6.2. Where a window shows
> the state after an operation, a simulation from the tests or a test folder stood in for the car. The pop-up is put together from two captures.

### Apps in iDrive

**Fault memory** — the faults of every control unit right on the NBT screen. [Details](docs/en/07-apps.md)

| Main screen: all units | One unit: its faults |
|---|---|
| <img src="docs/img/idrive_fault_overview.png" width="440"> | <img src="docs/img/idrive_fault_unit.png" width="440"> |

> Taken in the NBT emulator; the car and its faults are made up.

## Quick start

1. **Build the exe** (once): Python 3.13 → double-click `app\build.bat` → `app\dist\NBT_Tool_1.6.8.exe`. See [05-build](docs/en/05-build.md).
2. **Connect the ENET cable** to the OBD port, switch the ignition on, close E-Sys / ISTA.
3. **SSH access / NBT** tab → «FIND CAR» → «OPEN SSH».
4. Then use any tab. Every operation writes each step to the log on the right, which you can copy or save.

## Remote work over a VPN

The car can be connected to another PC, while NBT Tool runs on yours. The "Over VPN" box on the first tab is for that.

It needs **[e.d.s://remote](https://github.com/mmsa-tech/e.d.s-remote)**, my other program, for the PC at the car: it passes the
car's ports on over any VPN. [Download](https://github.com/mmsa-tech/e.d.s-remote/releases/latest) · how to use it with NBT Tool:
[docs/en/01-ssh.md](docs/en/01-ssh.md#over-a-vpn). **Tested in a real car.** Over an ENET cable everything works without it.

## Safety: how the app protects the car

- **Nothing changes unless the file on the NBT is exactly the expected one.** Size, cksum and SHA-256 are checked first.
- **Every upload is verified** with POSIX `cksum` before it is moved into place with `mv`.
- **The backup always comes first:** the original goes to the PC (`backups\`, `textdb_backups\`) and to the NBT (`.orig`).
- **`/fs/sda0` always goes back to read-only**, even after an error.
- **xDrive mode** writes to the DSC only on a verified car, at 0 km/h, in P, with the engine running. The mode is read back after the write.
- **Fault memory** only reads. It clears one unit at a time after a confirmation, with the engine off and the car standing.

## Repository layout

```
app/                      the program (what goes into the exe)
  nbt_tool.py             window: menu, tabs, log
  nbt_ssh_open.py         SSH opening over ENET (UDS + seed/key)
  vpn_link.py             work over a VPN: the link to e.d.s://remote
  nbt_dialog.py           the program's own pop-up windows
  enet_diag.py            HSFZ: ZGW discovery, NBT reboot
  mediabt_fix.py          Apple Music FIX + the NbtShell SSH transport
  textdb_loc.py           Ukrainian language (BMW / BMW i)
  xdrive_mode.py          xDrive mode (over SSH)
  xdrive/                 iDrive plugin + nbt_xdrive (embedded in the exe)
  xdrive_src/             plugin and nbt_xdrive sources, builder, car-free tests
  apps_mode.py            Apps tab (over SSH)
  plugin_ids.py           ids of the iDrive plugins
  apps/                   built iDrive apps (embedded in the exe)
  apps_src/               Fault memory sources, builder, tests, emulator image
  text_*.db               ready Ukrainian databases (embedded in the exe)
  test_restart.py         test of the NBT reboot without a car
  build.bat               exe build
localization/             language packs
  factory/bmw/text.db     factory NBT_M15392A database (original, 33 languages)
  scripts/                nbt_textdb.py (unpack / pack), build_textdb.py (build), tests
  translation/            worklist.json, uk_idx/*.tsv (the translation)
docs/                     documentation UA / EN, diagrams, screenshots
tools/                    the Apple Music FIX patch as a small script, for installing by hand (MIT)
```

## Validation status

| Part | Status |
|---|---|
| SSH opener | ✅ tested on 30+ cars |
| Apple Music FIX | ✅ validated on an F25 X3 2016, NBT_M15392A |
| Ukrainian language | ✅ checked on BMW and BMW i with NBT systems |
| xDrive mode (over MOST) | ✅ checked in a car: BMW X3 F25, reading and switching OFF (RWD) / ON (AWD) |
| Work over a VPN with [e.d.s://remote](https://github.com/mmsa-tech/e.d.s-remote) | ✅ tested in a real car |
| Apps: Fault memory | ⚠️ checked in a car only with the N20 engine (BMW X3 F25); other engines not checked |

## Credits

- Fault memory: Based on myNBT-iD4-Apps by Kamil Bugla (Kammelleon), https://github.com/Kammelleon (GPL-3.0). Details: [NOTICE.md](NOTICE.md).
- [gediz/bmw-unified-db](https://github.com/gediz/bmw-unified-db): the control unit variants and fault codes behind the Fault memory texts (`faults.db`).
- [valinet/nbt-aacp](https://github.com/valinet/nbt-aacp): the iDrive plugin mechanism (`bmw::PluginApp`).
- [SFGtoha/NBTxDrive](https://github.com/SFGtoha/NBTxDrive) (and [iDriveDeck](https://github.com/inotbarnacle/iDriveDeck)): diagnostics through the MOST tunnel 06.F0. nbt_xdrive itself is new code.
- [DAviS0d/BMW-NBT-Emulator](https://github.com/DAviS0d/BMW-NBT-Emulator): the NBT emulator for the PC by [davisod](https://github.com/DAviS0d) and [JEtsKi](https://github.com/JEtsKi8271). We check the iDrive pages and take the screenshots in it. NBT Tool contains none of its code.
- SSH reference: [docs/en/reference/ssh_unlock_spec.md](docs/en/reference/ssh_unlock_spec.md).

---

<sub>Licensed under GPL-3.0-only, without any warranty. This software changes vehicle software: use it at your own risk,
with stable power and only on your own car. xDrive OFF is for the track / private ground only.</sub>
