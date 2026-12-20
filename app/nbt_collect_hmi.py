# SPDX-License-Identifier: GPL-3.0-only
"""
NBT HMI menu-text collector (MMSA TECH) — READ ONLY.

Downloads the HMI menu text database so we can see the format of the on-screen menu labels
(the clickable buttons: Язык, Телефон, Настройки, ...):
  - /opt/hmi/data/ro/bmw/db/text.db     (~3.9 MB, the menu text store)
  - /opt/hmi/data/ro/version_textdb.txt (version marker)

It only READS (cat). Nothing on the head unit is written, moved, mounted or restarted.
Result: nbt_hmi_<date>/text.db (+ version_textdb.txt), zipped next to it.

Run:  .venv\\Scripts\\python nbt_collect_hmi.py [IP] [password]
"""
import sys
import zipfile
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mediabt_fix

HOST = sys.argv[1] if len(sys.argv) > 1 else mediabt_fix.DEFAULT_HOST
PASSWORD = sys.argv[2] if len(sys.argv) > 2 else mediabt_fix.DEFAULT_PASSWORD
FILES = ["/opt/hmi/data/ro/bmw/db/text.db", "/opt/hmi/data/ro/version_textdb.txt"]

out = Path(__file__).resolve().parent / ("nbt_hmi_" + datetime.now().strftime("%Y%m%d-%H%M%S"))
out.mkdir(parents=True)


def log(text):
    print(text, flush=True)


sh = mediabt_fix.NbtShell(HOST, 22, "root", PASSWORD, log)
sh.connect()
for path in FILES:
    log("")
    log("Читання %s …" % path)
    code, text = sh.text("if [ -f %s ]; then echo yes; else echo no; fi" % path, quiet=True)
    if not text.strip().endswith("yes"):
        log("  немає такого файлу на магнітолі — пропускаю")
        continue
    data = sh.read_file(path)
    (out / Path(path).name).write_bytes(data)
    log("  отримано %.2f МБ -> %s" % (len(data) / 1048576, Path(path).name))
sh.close()

archive = out.with_suffix(".zip")
with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
    for item in out.iterdir():
        if item.is_file():
            z.write(item, item.name)
print("\nDONE: %s" % archive)
