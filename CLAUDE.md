# Working rules (owner: Misha, MMSA TECH)

- Always reply in Ukrainian. Misha does not read code: explain plainly and give ready-to-use results.
- Process: check the real files first, then show the list of planned changes, and write code only after Misha says «так» / «роби».
- Commands for Misha: one command per code block, say where it runs (Windows cmd / PowerShell / NBT shell) and whether it is safe.
- Every new version: bump VERSION in app/nbt_tool.py, add an entry to app/CHANGELOG.txt, update build.bat names.
  A project archive is named <Name>_<version>_project.zip and its top folder carries the same version.
- .bat files must keep CRLF line endings (see .gitattributes), or cmd closes the window at once.
- The app ships as one exe (PyInstaller onefile, app/build.bat). GitHub Actions runs the same build.bat on push to main (app/**) and uploads the exe as the NBT_Tool_exe artifact; keep build.bat CI-safe (%PAUSE%). GUI text goes through nbt_i18n.T(); add the English entry for every new Ukrainian string.
- Never put the NBT root password, VINs or other personal data into new files, logs or commit messages.
- Car safety: never write to a control unit or the NBT without a verified original (size + cksum) and a backup; xDrive writes only through nbt_xdrive with all its checks.
- NBT: never stop HmiMain3D, never run /sbin/shutdown. Restart it only as a whole: ENET reset (11 01) or the car's sleep. The only stock process the app restarts is io-fs-media_BT (Apple Music test in RAM).
- Validated in a car: xDrive mode 1.4.1 on BMW X3 F25 (reading and switching OFF/ON, 2026-12-21); 1.4.2 ENET reboot after a change, same car (2026-12-22). Fault memory: only with the N20 engine, BMW X3 F25 (Misha, 2026-12-25); other engines not checked.

## Map
- app/ the Windows app; app/xdrive_src/ NBT helper + iDrive plugin (Zig build, tests in test/).
- app/apps/ built iDrive apps (Fault memory), app/apps_src/ their sources (build_all.py, needs NBT_QNX_SDK); tab: app/apps_mode.py.
  Plugin (Etch) ids: ours from 500 (app/plugin_ids.py OWN: xDrive mode 500, Fault memory 501, Cluster temperatures 502); next free 503.
- localization/ factory text.db, unpack/build scripts, translation (build: python localization/scripts/build_textdb.py).
- docs/uk, docs/en: per-feature docs; docs/img/make_diagrams.py draws the diagrams.
