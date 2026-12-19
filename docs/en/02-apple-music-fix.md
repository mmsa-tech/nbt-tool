[← SSH](01-ssh.md) · **iPhone · Apple Music FIX** · [Ukrainian language →](03-ukrainian.md)

# 🎵 iPhone · Apple Music FIX

<img src="../img/en_tab1.png" width="820">

## The problem

Over Bluetooth, the NBT sees the iPhone as an iPod (**iAP** protocol) and switches on its own "iPod player"
(`/fs/btipod`). Apple Music then starts at the **first song in alphabetical order** every time. This happens only on BMW.

## The fix

The `io-fs-media_BT` driver loads `/opt/conn/lib/iofs-mediabt.so`. A **57-byte patch in 2 places** makes it
**ignore the phone's `iap` capability**. The iPhone then works as a plain Bluetooth **A2DP/AVRCP** player
(`/fs/avrcp0`), and Apple Music resumes where it stopped.

| | Size | SHA-256 | cksum |
|---|---|---|---|
| original | 96 772 | `0ec8c8f0…6b0652` | 658015005 |
| patched | 96 772 | `54570c11…18cd5` | 3036674109 |

What you lose: cover art and track lists in the cluster (they come over iAP).

The same patch is published on its own: [mmsa-tech/nbt-iphone-bt-audio-fix](https://github.com/mmsa-tech/nbt-iphone-bt-audio-fix).

## Buttons

| Button | What it does |
|---|---|
| **Check Apple Music FIX** | State of the library on disk (original / patched / unknown), whether a RAM copy is active, whether a backup exists |
| **Current driver** | `qdbc -d mme` queries to the media database: which sources are available and what plays now (`/fs/btipod` = bad, `/fs/avrcp` = good) |
| **Install Apple Music FIX in RAM** | A test until reboot: a patched copy in `/fs/ram3/noiap`, the driver restarted on it. The disk is not touched |
| **INSTALL (PERMANENT)** | The 5 steps below |
| **Restore stock driver** | Puts `iofs-mediabt.so.orig` back (or the PC backup if it is missing) |

## Install: 5 steps

1. Read the library from the NBT and compare it with the **known original** (size + SHA-256 + cksum). Any other version: do nothing.
2. Save the original to the PC (`backups\`).
3. Patch on the PC: only the 2 known places, then check the SHA-256 of the result.
4. Upload to the NBT's RAM and check the cksum.
5. `mount -uw /fs/sda0` → the original stays as `iofs-mediabt.so.orig` → replace with `mv` → final cksum → `mount -ur`.

After the install, restart the head unit: hold the iDrive power button for about 30 s.

Code: `app/mediabt_fix.py`. It also holds `NbtShell`, the SSH transport used by every tab.
