[← xDrive mode](04-xdrive-mode.md) · **Building** · [Language-pack scripts →](06-language-tools.md)

# 🛠 Building

## The exe (Windows)

1. **Python 3.13** (exactly 3.13). Check: `py -3.13 --version`. If it is missing: python.org → Windows installer (64-bit), tick «Add python.exe to PATH».
2. Put the `app` folder on a path without Cyrillic, e.g. `C:\NBT_Tool`.
3. Double-click **`build.bat`**. The first run needs internet: paramiko, customtkinter and pyinstaller go into a separate
   `.venv` folder, and the system Python is not touched. It takes 1–3 min.
4. Result: **`dist\NBT_Tool_1.6.6.exe`** (one file, PyInstaller onefile). At the end the bat runs the self-test:

```
NBT_Tool_1.6.6.exe --selftest
→ xDrive plugin: car build | … · Ukrainian text.db: bmw/slot17=ok … · SELFTEST OK
```

> `build.bat` must have Windows line endings (CRLF), or its window closes at once. The repo pins this in `.gitattributes`.

## Test without a car

Checks that the NBT is rebooted over ENET after a change only on a yes, and that nothing stops iDrive
(from the `app` folder, after the first `build.bat`; port 6801 must be free):

```
.venv\Scripts\python.exe -B test_restart.py
→ 0 failed
```

## The Fault memory app

Already built, in `app/apps/`. Rebuild only if `apps_src` changed. Unlike xDrive mode it needs a local QNX 6.5 SDK
(path in the `NBT_QNX_SDK` variable), which is not in the repository:

```
pip install ziglang==0.15.2 pillow
py -3 app\apps_src\build_all.py                                          # → app\apps\
py -3 app\apps_src\apps\fault-codes\reader\test_reader_host.py           # fault reader test
py -3 app\apps_src\apps\fault-codes\page\test_page_pc.py                 # page and clearing tests
py -3 app\apps_src\apps\fault-codes\page\test_page_layout.py             # layout test
py -3 app\test_apps_mode.py                                             # Apps tab test
```

## The xDrive mode plugin and nbt_xdrive

They are already built in `app/xdrive/`. Rebuild only after changing `xdrive_src`:

```
pip install ziglang==0.15.2
py -3 app\xdrive_src\build_xdrive.py            # for the car → app\xdrive\
py -3 app\xdrive_src\build_xdrive.py --emulator # plugin for the emulator → xdrive_src\emulator\
python3 app/xdrive_src/build_xdrive.py --test   # Linux: also runs the simulation tests
```

No QNX SDK is needed: the code is built freestanding, and the NBT supplies the libc functions at load time.
Linking uses libraries taken from the NBT: `xdrive_src/libsys_dsi_base.so.2`, `xdrive_src/hmi-libs/*.so`.

## Language packs

See [06-language-tools.md](06-language-tools.md). In short:

```
cd localization
python scripts/build_textdb.py   → build/text_uk_slot17_multi.db, build/text_uk_inplace_v3.db
```
