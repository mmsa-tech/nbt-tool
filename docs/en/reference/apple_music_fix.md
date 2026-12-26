[← iPhone · Apple Music FIX](../02-apple-music-fix.md) · 🇺🇦 [Українською](../../uk/reference/apple_music_fix.md)

# Apple Music FIX: how it works and how to install it by hand

NBT Tool does all of this with buttons: see [iPhone · Apple Music FIX](../02-apple-music-fix.md). This page explains the
reason and the patch, and shows the same steps by hand, with PuTTY and the small script
[tools/patch_mediabt.py](../../../tools/patch_mediabt.py).

On the **original BMW NBT** head unit (F-series, 2013–2016, QNX 6.5 on x86), an iPhone connected by Bluetooth with Apple
Music does not continue what was playing. Every time the phone connects (after the car has been asleep, after Bluetooth
off/on), the head unit starts playback from **the first song of the library in alphabetical order**, whatever was playing
on the phone before. Android phones, and the same iPhone in other cars, do not have this problem.

The page explains why it happens. A small, checked patch makes the NBT treat the iPhone as an
ordinary Bluetooth player, the same way it treats an Android phone.

> **Status:** tested on a BMW X3 F25 LCI (facelift), 2016, with the original NBT and an iPhone 16 Pro Max, December 2026. Read the
> [disclaimer](#disclaimer) first.

## Why it happens

The NBT has a special mode for Apple devices: **iPod over Bluetooth (iAP over Bluetooth)**.

1. When a phone connects, the Bluetooth audio driver (`io-fs-media_BT`, library `/opt/conn/lib/iofs-mediabt.so`)
   describes the phone to the media application. For an iPhone the description contains
   `<iap status="supported"/>`, for other phones `<iap status="not_supported"/>`.
2. With `supported`, the media application does not use the normal Bluetooth player (`/fs/avrcp0`). It uses the stock
   iPod driver (`io-fs-media -dipod … mount=/fs/btipod`, package `IPOD_IAP_BT` in `/opt/mm/bin/Media.cfg`), which
   controls the iPhone's library itself and starts playback from the top of its list.
3. With `not_supported`, the phone is a plain Bluetooth player (A2DP/AVRCP): the head unit just presses *Play*, and the
   phone continues where it stopped.

Simply stopping the iPod driver does not help: the media application still sees `iap supported`, waits for the iPod
driver and plays nothing (calls still work). The decision has to be changed where it is made: in the description.

## What the patch changes

In `iofs-mediabt.so`, the function `readCapabilitiesFromCache` builds the description from the capability list of the
Bluetooth stack: `MEDIA_CAPABILITY_IAP` + `MEDIA_CAPABILITY_STATUS_SUPPORTED` becomes `<iap status="supported"/>`.

The patch (57 bytes in two places, file size unchanged):

- after the capability name has been lowercased, if it is exactly `iap`, its first letter becomes `x`. The description
  then says `<xap status="supported"/>`, which the media application ignores, so the iPhone is a plain Bluetooth player;
- the helper code sits in place of a log message for "capability status string too short", which never happens; that
  case now skips the capability without the log line, as before;
- nothing else changes: all other capabilities, browsing, calls, metadata are untouched.

| Offset | Original | Patched |
|---|---|---|
| `0x65C9` (52 bytes) | `52528b5508…e9e3000000` | `e912010000ff742404e8a5ddffff83c4048b4424048138696170007503c60078c3` + `cc` × 19 |
| `0x6694` (5 bytes) | `e8e3dcffff` | `e835ffffff` |

| File | Size | `cksum` on the NBT | SHA-256 |
|---|---|---|---|
| original | 96772 | `658015005` | `0ec8c8f004cc804419ce689a3529793a2f3b41c8ccc107c700209e027c6b0652` |
| patched | 96772 | `3036674109` | `54570c11bf9435a259a3053247fb76665fe551d1f11e7e1376d7a7e865d18cd5` |

**Only patch a file with exactly these values.** Another NBT software level (I-Stufe) may have a different library;
the script refuses it and writes nothing.

## What you get, and what you lose

- ✅ The iPhone continues the song that was playing, like any Bluetooth player.
- ✅ Title, artist, next / previous from iDrive and the steering wheel, calls: as before.
- ❌ No album covers over Bluetooth (they came from the iPod mode).
- ❌ No track lists in the instrument cluster / iDrive browsing of the iPhone's library: only the current track and
  next / previous, as with other phones.

CarPlay / Android Auto projects that work over USB are not affected.

## Requirements

- BMW with the **original NBT** (not NBT Evo, not CIC).
- **SSH root access** to the NBT. It is closed from the factory and has to be unlocked once. One of the methods:
  through the debug serial port (UART) of the head unit's Jacinto board,
  [guide](https://github.com/valinet/nbt-android-auto/blob/main/docs/SSH-ACCESS-SERIAL.md) (not tested by us).
  NBT Tool opens it over ENET: [SSH](../01-ssh.md).
- A Windows laptop with an **ENET cable** (the NBT answers at `169.254.199.99`), ignition on.
- [PuTTY](https://www.putty.org/) (`putty.exe` and `plink.exe`) and [Python 3](https://www.python.org/downloads/).

The NBT's shell has no `head`, `sync`, `chown` and no working `scp`/`sftp`: files are copied with `plink` and `cat`
below. Never run `shutdown` on the NBT.

In the commands, replace `PASSWORD` with your NBT root password. In Windows `cmd`, keep the quotes around it.

## 1. Get your library from the car

In `cmd` on the laptop, in the `tools` folder, where `patch_mediabt.py` is:

```bat
"C:\Program Files\PuTTY\plink.exe" -ssh root@169.254.199.99 -pw "PASSWORD" "cat /opt/conn/lib/iofs-mediabt.so" > iofs-mediabt.so
```

## 2. Patch it on the laptop

```bat
python patch_mediabt.py iofs-mediabt.so
```

It checks the file, writes `iofs-mediabt-noiap.so` and checks the result. Keep `iofs-mediabt.so` as your backup.

## 3. Upload it to RAM and test (nothing is changed on disk)

```bat
"C:\Program Files\PuTTY\plink.exe" -ssh root@169.254.199.99 -pw "PASSWORD" "mkdir -p /fs/ram3/noiap; cat > /fs/ram3/noiap/iofs-mediabt.so; chmod 755 /fs/ram3/noiap/iofs-mediabt.so; cksum /fs/ram3/noiap/iofs-mediabt.so" < iofs-mediabt-noiap.so
```

It must print `3036674109 96772`. Switch **Bluetooth off on the iPhone**, then:

```bat
"C:\Program Files\PuTTY\plink.exe" -ssh root@169.254.199.99 -pw "PASSWORD" "export PATH=/boot/bin:/bin:/usr/bin:/opt/sys/bin LD_LIBRARY_PATH=/boot/lib:/lib:/opt/sys/lib:/opt/conn/lib:/opt/share/lib:/lib/graphics:/opt/hmi/lib; ln -sP /fs/ram3/noiap/iofs-mediabt.so /opt/conn/lib/iofs-mediabt.so; slay -f -Q io-fs-media_BT; sleep 5; pidin ar | grep io-fs-media_BT | grep -v grep || /opt/conn/bin/io-fs-media_BT -cattrs=16,maps=128,files=2k,pages=16,bundles=1,wads=0 -c meta=500k -d mediabt,verbose=5,nowplaying=1000; sleep 2; echo ---; pidin ar | grep io-fs-media_BT | grep -v grep"
```

`ln -sP` points the library's path to the patched copy in RAM (forgotten at the next restart), and the Bluetooth
audio driver is restarted with it. Pause a song in the middle of a playlist, switch Bluetooth on again and check that the
same song continues. A restart of the head unit undoes the test.

## 4. Install permanently

The patched file is taken from RAM, where step 3 put it. If the head unit has been restarted since, run the first
(upload) command of step 3 again.

In PuTTY (`root@169.254.199.99`), one line at a time:

```sh
mount -uw /fs/sda0
cd /fs/sda0/opt/conn/lib && cksum iofs-mediabt.so && cp iofs-mediabt.so iofs-mediabt.so.orig && cp /fs/ram3/noiap/iofs-mediabt.so iofs-mediabt.so.new && chmod 775 iofs-mediabt.so.new && cksum iofs-mediabt.so.orig iofs-mediabt.so.new
```

Check: `iofs-mediabt.so.orig` = `658015005`, `iofs-mediabt.so.new` = `3036674109`. Only then:

```sh
cd /fs/sda0/opt/conn/lib && mv -f iofs-mediabt.so.new iofs-mediabt.so && cksum iofs-mediabt.so; cd /; mount -ur /fs/sda0
```

- `mount -uw` / `mount -ur` switch the system partition to read-write and back (it is read-only after every restart
  anyway).
- The file has a second hard link elsewhere in the system, so it is replaced with `mv` (a new file under this name)
  instead of being overwritten; the other name keeps the original.
- The original stays next to it as `iofs-mediabt.so.orig`.

Then restart the head unit (see [Restarting the head unit](#restarting-the-head-unit)).

## 5. Check

With the iPhone connected by Bluetooth and playing:

```sh
cksum /opt/conn/lib/iofs-mediabt.so; qdbc -d mme 'select ccid,msid from nowplaying where ccid=1;'; qdbc -d mme 'select msid,mountpath from mediastores where available=1;'
```

The checksum must be `3036674109`, and the `msid` playing on `ccid 1` must be the one with `/fs/avrcp0` (not
`/fs/btipod`). The iPod driver still finds the iPhone (`/fs/btipod` is listed); the media application just no longer
uses it.

## Undo

```sh
mount -uw /fs/sda0 && cd /fs/sda0/opt/conn/lib && cp iofs-mediabt.so.orig iofs-mediabt.so.new && chmod 775 iofs-mediabt.so.new && mv -f iofs-mediabt.so.new iofs-mediabt.so && cksum iofs-mediabt.so; cd /; mount -ur /fs/sda0
```

It must print `658015005`; then [restart the head unit](#restarting-the-head-unit). Without the `.orig` file: `python patch_mediabt.py
iofs-mediabt-noiap.so --revert` makes the original again from the patched file. A software update of the NBT (I-Stufe)
also brings the original back; the patch then has to be applied again.

## Restarting the head unit

Never use `shutdown` on the NBT: on some units it left the head unit unable to start until the car battery was
disconnected.

Hold the iDrive power button for about 30 s, or do an ECU reset from diagnostics (ISTA,
Tool32 `STEUERGERAETE_RESET`, E-Sys).

## Disclaimer

Unofficial, not affiliated with BMW AG, Harman or Apple. You change your head unit **at your own risk**, without any
warranty. Do it with the car parked. The script contains no BMW or Harman software: only the bytes the patch changes,
applied to your own file.

## License

[MIT](../../../tools/LICENSE) for the script and this page. The rest of NBT Tool is under GPL-3.0.
