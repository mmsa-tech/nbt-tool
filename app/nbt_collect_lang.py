# SPDX-License-Identifier: GPL-3.0-only
"""
NBT language-text collector (MMSA TECH) — READ ONLY.

Downloads the on-screen menu text bundles needed to build a Ukrainian translation:
  - Czech  (cs.zip/txt) : the bundle we will overwrite with Ukrainian  (the target)
  - Russian(ru.zip/txt) : reference, so the translation matches what is on screen now
  - cs.zip/config.xml and the swe1/.info. descriptor

It runs ONE command on the head unit: 'tar -c ...' streamed to the PC. tar only reads; nothing on the
head unit is written, moved, mounted or restarted. Result: nbt_lang_<date>.tar (+ unpacked folder).

Run:  .venv\\Scripts\\python nbt_collect_lang.py [IP] [password]
"""
import sys
import tarfile
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mediabt_fix

HOST = sys.argv[1] if len(sys.argv) > 1 else mediabt_fix.DEFAULT_HOST
PASSWORD = sys.argv[2] if len(sys.argv) > 2 else mediabt_fix.DEFAULT_PASSWORD
SWE1 = "/mnt/data/iba.nbt/swe1"
WANT = ["cs.zip/txt", "cs.zip/config.xml", "ru.zip/txt", ".info."]

out = Path(__file__).resolve().parent / ("nbt_lang_" + datetime.now().strftime("%Y%m%d-%H%M%S"))
out.mkdir(parents=True)
tar_path = out.with_suffix(".tar")


def log(text):
    print(text, flush=True)


sh = mediabt_fix.NbtShell(HOST, 22, "root", PASSWORD, log)
sh.connect()

# sanity: make sure the language folder is there and list the languages present (read-only)
code, listing = sh.text("ls -1 %s" % SWE1, quiet=True)
log("Мови на магнітолі: " + " ".join(listing.split()))
if "cs.zip" not in listing:
    sh.close()
    raise SystemExit("На цій магнітолі немає cs.zip (чеської). Напиши мені — підберемо іншу мову.")

command = "cd %s && tar -cf - %s" % (SWE1, " ".join(WANT))
log("")
log("Завантаження текстів (tar, лише читання)… це кілька хвилин.")
log("$ " + command)
code, data, err = sh.run(command, quiet=True, binary=True, timeout=1800)
sh.close()

if not data:
    raise SystemExit("Нічого не завантажено. stderr: " + err.strip())
tar_path.write_bytes(data)
log("Отримано %.1f МБ -> %s" % (len(data) / 1048576, tar_path.name))

# unpack locally and count, so you can see it worked
count = 0
try:
    with tarfile.open(tar_path) as archive:
        for member in archive.getmembers():
            if member.isfile():
                count += 1
        archive.extractall(out)
    log("У архіві %d файлів, розпаковано в %s" % (count, out.name))
except tarfile.TarError as exc:
    log("Архів отримано, але розпакувати тут не вдалося (%s). Надішли сам .tar — я відкрию." % exc)

print("\nDONE: %s" % tar_path)
time.sleep(0.1)
