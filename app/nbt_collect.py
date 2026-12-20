# SPDX-License-Identifier: GPL-3.0-only
"""
NBT read-only info collector (MMSA TECH).

Connects to the head unit over SSH and ONLY READS: system info, process list, mounts, full file listing,
and copies of language / HMI / config files. Nothing on the head unit is written, moved, mounted or restarted.

Commands used on the NBT: uname, pidin, mount (no arguments = list only), df, ls, cksum, cat, env.
Result: folder  nbt_dump_<date>  +  the same as a .zip next to this script.

Run:  .venv\\Scripts\\python nbt_collect.py [IP] [password]
"""
import re
import sys
import time
import zipfile
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mediabt_fix                                     # same SSH client as the NBT Tool (old QNX sshd support)

HOST = sys.argv[1] if len(sys.argv) > 1 else mediabt_fix.DEFAULT_HOST
PASSWORD = sys.argv[2] if len(sys.argv) > 2 else mediabt_fix.DEFAULT_PASSWORD

SKIP_TOP = {"dev", "proc", "net"}                       # device nodes, kernel info, other QNX nodes on the network
INTERESTING = re.compile(
    r"(lang|language|locale|translat|_ru[._]|ru_ru|rus|_uk[._]|uk_ua|ukr|_en[._]|en_gb|en_us|\.lng$|\.qm$|\.ts$|"
    r"\.po$|\.mo$|\.str$|\.txt$|\.xml$|\.cfg$|\.conf$|\.ini$|\.json$|\.properties$|\.csv$|\.ttf$|\.otf$|font)",
    re.IGNORECASE)
MAX_FILE = 8 * 1024 * 1024          # one file copied at most 8 MB
MAX_TOTAL = 400 * 1024 * 1024       # all copies together at most 400 MB

out = Path(__file__).resolve().parent / ("nbt_dump_" + datetime.now().strftime("%Y%m%d-%H%M%S"))
(out / "files").mkdir(parents=True)
log_file = (out / "collect_log.txt").open("w", encoding="utf-8")


def log(text):
    print(text, flush=True)
    log_file.write(text + "\n")
    log_file.flush()


sh = mediabt_fix.NbtShell(HOST, 22, "root", PASSWORD, log)
sh.connect()


def save(name, command, timeout=120):
    log("> " + command)
    code, data, err = sh.run(command, quiet=True, timeout=timeout)
    (out / name).write_bytes(data + (("\n--- stderr ---\n" + err).encode() if err.strip() else b""))
    log("  %s: %d bytes%s" % (name, len(data), "" if code == 0 else " (exit %s)" % code))
    return data.decode("utf-8", "replace")


# ---- 1. system ------------------------------------------------------------------------------------
save("01_uname.txt", "uname -a")
save("02_pidin_info.txt", "pidin info")
save("03_processes.txt", "pidin ar")
save("04_mounts.txt", "mount")
save("05_df.txt", "df -k")
save("06_env.txt", "env")
top = save("07_root.txt", "ls -la /")

# ---- 2. full listing of every top-level directory (except /dev /proc /net) -------------------------
entries = []        # (path, size)
for line in top.splitlines():
    parts = line.split()
    if len(parts) < 9 or parts[0][0] not in "dl":
        continue
    name = parts[-1] if parts[0][0] == "d" else parts[parts.index("->") - 1] if "->" in parts else parts[-1]
    if name in (".", "..") or name in SKIP_TOP:
        continue
    text = save("10_ls_%s.txt" % name.replace("/", "_"), "ls -lR /%s/" % name, timeout=900)
    directory = "/" + name
    for row in text.splitlines():
        if row.endswith(":") and row.startswith("/"):
            directory = row[:-1]
            continue
        cols = row.split(None, 8)
        if len(cols) == 9 and cols[0].startswith("-") and cols[4].isdigit():
            entries.append((directory.rstrip("/") + "/" + cols[8], int(cols[4])))
log("files in listing: %d" % len(entries))

# ---- 3. copy language / HMI / config files (read with cat) -----------------------------------------
COPY_FROM = ("/opt/", "/etc/", "/fs/sda0/", "/boot/", "/usr/", "/lib/", "/hbsystem/", "/fs/mmc", "/fs/etfs")
picked = sorted({(p, s) for p, s in entries if INTERESTING.search(p.rsplit("/", 1)[-1]) and 0 < s <= MAX_FILE
                 and p.startswith(COPY_FROM) and not p.endswith((".jar", ".so"))})
(out / "20_picked_files.txt").write_text("\n".join("%10d  %s" % (s, p) for p, s in picked), encoding="utf-8")
log("candidate files to copy: %d (%.1f MB)" % (len(picked), sum(s for _, s in picked) / 1048576))
total = 0
for number, (path, size) in enumerate(picked, 1):
    if number % 100 == 0:
        log("  ... %d / %d" % (number, len(picked)))
    if total + size > MAX_TOTAL:
        log("limit %d MB reached, rest skipped (see 20_picked_files.txt)" % (MAX_TOTAL // 1048576))
        break
    code, data, err = sh.run("cat '%s'" % path, quiet=True, timeout=120)
    if code != 0:
        log("  skip %s (%s)" % (path, err.strip()[:80]))
        continue
    target = out / "files" / path.lstrip("/")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    total += len(data)
log("copied %.1f MB" % (total / 1048576))

sh.close()
log_file.close()
archive = out.with_suffix(".zip")
with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
    for path in out.rglob("*"):
        if path.is_file():
            z.write(path, path.relative_to(out.parent))
print("\nDONE: %s  (%.1f MB)" % (archive, archive.stat().st_size / 1048576))
time.sleep(0.1)
