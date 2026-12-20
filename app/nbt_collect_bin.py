# SPDX-License-Identifier: GPL-3.0-only
"""
NBT HMI binary collector (MMSA TECH) — READ ONLY.

Downloads the HMI program and the small pack/unpack tools, so the text.db menu-text format
(its compression) can be reverse-engineered off-car.

Each file is fetched individually with 'cat' (read only) — the same proven method as the text.db
collector. HmiMain3D is read through /opt (its runtime view), because on disk it is packed and loaded
into RAM by ziploader. Nothing on the head unit is written, moved, mounted or restarted.
Result: nbt_bin_<date>/<files>, zipped next to it.

Run:  .venv\\Scripts\\python nbt_collect_bin.py [IP] [password]
"""
import sys
import zipfile
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mediabt_fix

HOST = sys.argv[1] if len(sys.argv) > 1 else mediabt_fix.DEFAULT_HOST
PASSWORD = sys.argv[2] if len(sys.argv) > 2 else mediabt_fix.DEFAULT_PASSWORD

# runtime (/opt, /bin) path first, then the raw /fs/sda0 path as a fallback
FILES = [
    ("HmiMain3D", ["/opt/hmi/bin/zipped/HmiMain3D", "/fs/sda0/opt/hmi/bin/zipped/HmiMain3D"]),
    ("ziploader", ["/opt/sys/bin/ziploader", "/fs/sda0/opt/sys/bin/ziploader"]),
    ("inflator", ["/bin/inflator", "/fs/sda0/bin/inflator"]),
    ("libzzip.so", ["/opt/conn/lib/browser/libzzip.so", "/fs/sda0/opt/conn/lib/browser/libzzip.so"]),
    ("mod_compress.so", ["/opt/car/lib/mod_compress.so", "/fs/sda0/opt/car/lib/mod_compress.so"]),
]

out = Path(__file__).resolve().parent / ("nbt_bin_" + datetime.now().strftime("%Y%m%d-%H%M%S"))
out.mkdir(parents=True)


def log(text):
    print(text, flush=True)


def fetch(name, candidates):
    """Read the first readable candidate with cat (no [ -f ] test: ziploader nodes are not regular files)."""
    for path in candidates:
        code, data, err = sh.run("cat %s" % path, quiet=True, binary=True, timeout=600)
        if code == 0 and data:
            (out / name).write_bytes(data)
            log("  %s: %.2f МБ з %s" % (name, len(data) / 1048576, path))
            return True
        log("  %s: %s — %s" % (name, path, (err.strip()[:60] or "порожньо/код %s" % code)))
    return False


sh = mediabt_fix.NbtShell(HOST, 22, "root", PASSWORD, log)
sh.connect()
# HmiMain3D: locate the real on-disk file first (find works on the real /fs/sda0 dir, unlike the /opt symlink)
log("")
log("Пошук HmiMain3D …")
code, listing = sh.text(r"find /fs/sda0/opt/hmi/bin -type f -name 'HmiMain3D*' 2>/dev/null", quiet=True, timeout=120)
hmi_paths = [p.strip() for p in listing.splitlines() if p.strip().startswith("/")]
for p in hmi_paths:
    log("  знайдено: " + p)
FILES[0] = ("HmiMain3D", hmi_paths + FILES[0][1])
saved = 0
for name, candidates in FILES:
    log("")
    if fetch(name, candidates):
        saved += 1
    else:
        log("%s: не вдалося прочитати за жодним шляхом" % name)
sh.close()

if saved == 0:
    raise SystemExit("Нічого не завантажено. Напиши мені.")
archive = out.with_suffix(".zip")
with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
    for item in out.iterdir():
        if item.is_file():
            z.write(item, item.name)
print("\nDONE (%d файлів): %s" % (saved, archive))
print("Надішли файл: %s" % archive.name)
