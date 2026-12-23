# SPDX-License-Identifier: GPL-3.0-only
"""
iDrive apps for a plain NBT: the engine behind NBT Tool's "Додатки" tab. Everything goes over SSH (opened on tab 1).

The pages are myNBT-iD4-Apps by Kamil Bugla (Kammelleon), https://github.com/Kammelleon (GPL-3.0), built by
apps_src/build_all.py into apps/<Plugin>/ with apps/apps.json (sizes, POSIX cksums, framework imports). The MOST
reader and the Fault memory page's reader nbt_faults are MMSA TECH's own.

Install follows myNBT's order: the NBT's own framework libraries must export every symbol the page imports; 'armed'
and the manifest go first, every file is written as <name>.tmp and checked with cksum, then moved into place, the
manifest last; the start guard is reset and 'armed' is written at the end. A page whose start is not proven turns
itself off, and a restart of iDrive alone in the same boot does that too, so the NBT is restarted only as a whole:
by the diagnostic reset (tab 1, ENET) or by a sleep cycle of the car. Never /sbin/shutdown, never slay HmiMain3D.
"""
import json
import struct
import time
from datetime import datetime
from pathlib import Path

from nbt_i18n import T
from mediabt_fix import NbtShell, FixError, parse_cksum, wait_for_disk
import plugin_ids

# Based on myNBT-iD4-Apps by Kamil Bugla (Kammelleon), https://github.com/Kammelleon
PLUGINS = "/var/opt/hmi/data/rw/Plugins"
FRAMEWORK_DIR = "/opt/hmi/lib"
FRAMEWORK = ("libAppFramework.A.so", "libCoreFramework.A.so")
GUARD = ("armed", "attempt", "attempt.tmp", "disabled", "disabled.tmp", "proven", "proven.tmp", "displayed",
         "displayed.tmp", "active", "active.tmp")
DEFAULT_ENGINE = "MEVD1724"            # N20 (Misha's car); "" keeps the N55 values the pages have built in
ENGINES = {"MEVD1724": "N20 (MEVD17.2.4)", "MEVD1725": "N26 / N20 (MEVD17.2.5)", "MEVD172": "N55 (MEVD17.2)",
           "MEVD172Y": "N55 (MEVD17.2 Y)", "MSD87": "N63 / N74 (MSD87)", "MSV90": "S55 / N55 (MSV90)",
           "D72N47A0": "N47 diesel", "D73N57A0": "N57 diesel", "D73N57E0": "N57 diesel (E0)"}


# free space the NBT keeps after an install: other mods (CarPlay, Android Auto) and iDrive itself need room too
SPACE_RESERVE_KB = 20 * 1024
SPACE_SCRIPT = ("df -k %s/. /fs/ram3/. 2>/dev/null; echo '##'; du -sk %s/* 2>/dev/null; echo '##'; "
                "pidin info 2>/dev/null" % (PLUGINS, PLUGINS))


def parse_df(text):
    """(total, used, available) in KB per line of df -k that has them, in the order df printed them"""
    found = []
    for line in text.splitlines():
        numbers = [int(t) for t in line.split() if t.isdigit()]
        if len(numbers) >= 3 and not line.lower().startswith("filesystem"):
            found.append(tuple(numbers[:3]))
    return found


def parse_du(text):
    """plugin folder name -> KB, from du -sk lines"""
    sizes = {}
    for line in text.splitlines():
        parts = line.split(None, 1)
        if len(parts) == 2 and parts[0].isdigit():
            sizes[parts[1].rstrip("/").split("/")[-1]] = int(parts[0])
    return sizes


def parse_memory(text):
    """(free, total) MB from pidin info's FreeMem:<free>Mb/<total>Mb, or None"""
    import re
    match = re.search(r"FreeMem:\s*(\d+)\s*([KMG])b?\s*/\s*(\d+)\s*([KMG])b?", text, re.I)
    if not match:
        return None
    scale = {"k": 1 / 1024, "m": 1, "g": 1024}
    free, total = (int(match.group(i)) * scale[match.group(i + 1).lower()] for i in (1, 3))
    return int(free), int(total)


def resource(name):
    import sys
    base = getattr(sys, "_MEIPASS", None)
    root = Path(base) if base else Path(__file__).resolve().parent
    return root / name


def posix_cksum(data):
    table = []
    for i in range(256):
        c = i << 24
        for _ in range(8):
            c = ((c << 1) ^ 0x04C11DB7) & 0xFFFFFFFF if c & 0x80000000 else (c << 1) & 0xFFFFFFFF
        table.append(c)
    crc = 0
    for byte in data:
        crc = ((crc << 8) & 0xFFFFFFFF) ^ table[((crc >> 24) ^ byte) & 0xFF]
    n = len(data)
    while n > 0:
        crc = ((crc << 8) & 0xFFFFFFFF) ^ table[((crc >> 24) ^ (n & 0xFF)) & 0xFF]
        n >>= 8
    return ~crc & 0xFFFFFFFF


def elf_exports(data):
    """the defined global/weak dynamic symbols of a 32-bit little-endian ELF library"""
    if data[:4] != b"\x7fELF" or data[4] != 1 or data[5] != 1:
        raise FixError(T("Бібліотека iDrive на NBT — не ELF x86."))
    shoff, = struct.unpack_from("<I", data, 32)
    shentsize, shnum = struct.unpack_from("<HH", data, 46)
    sections = [struct.unpack_from("<10I", data, shoff + i * shentsize) for i in range(shnum)]
    dynsym = next((s for s in sections if s[1] == 11), None)
    if not dynsym:
        raise FixError(T("Бібліотека iDrive на NBT без таблиці символів."))
    strings = sections[dynsym[6]]
    names = set()
    for pos in range(dynsym[4], dynsym[4] + dynsym[5], 16):
        name, _, _, info, _, shndx = struct.unpack_from("<IIIBBH", data, pos)
        if shndx and info >> 4 in (1, 2) and name:
            start = strings[4] + name
            names.add(data[start:data.index(b"\0", start)].decode("latin1"))
    return names


def load_index():
    path = resource("apps/apps.json")
    if not path.exists():
        raise FixError(T("Вбудований список додатків не знайдено (apps/apps.json)."))
    return json.loads(path.read_text(encoding="utf-8"))


class AppsMode:
    """All operations return a dict for the GUI: success, message, apps (state per plugin)."""

    def __init__(self, ctx, log):
        self.ctx, self.log = ctx, log
        self.index = load_index()
        self.apps = {app["plugin"]: app for app in self.index["apps"]}

    def _shell(self):
        c = self.ctx["ssh"]
        sh = NbtShell(c["host"], c["port"], c["user"], c["password"], self.log)
        sh.connect()
        return sh

    def _local(self, plugin, name):
        path = resource("apps/%s/%s" % (plugin, name))
        if not path.exists():
            raise FixError(T("Вбудований файл додатка не знайдено (%s).") % (plugin + "/" + name))
        return path.read_bytes()

    def _payload(self, app):
        files = {}
        for f in app["files"]:
            blob = self._local(app["plugin"], f["name"])
            if len(blob) != f["size"] or posix_cksum(blob) != f["cksum"]:
                raise FixError(T("Вбудований файл %s пошкоджено. Нічого не надіслано.") % f["name"])
            files[f["name"]] = blob
        return files

    def _upload(self, sh, path, blob):
        want = (str(posix_cksum(blob)), len(blob))
        code, out, _ = sh.run("cat > '%s' && cksum '%s'" % (path, path), stdin=blob, quiet=True,
                              timeout=60 + len(blob) // 50000)      # the fault texts are 7 MB
        got = parse_cksum(out.decode("utf-8", "replace")).get(path)
        if code != 0 or got != want:
            raise FixError(T("Файл %s не пройшов перевірку після завантаження (%s замість %s).") % (path, got, want))
        return want

    # -- what is on the NBT
    def _states(self, sh):
        script = []
        for plugin, app in self.apps.items():
            d = "%s/%s" % (PLUGINS, plugin)
            names = " ".join("'%s'" % f["name"] for f in app["files"])
            script.append("echo '@@ %s'; if [ -d '%s' ]; then cd '%s' && ls -a; echo '##'; cksum %s 2>/dev/null; "
                          "cd /; fi" % (plugin, d, d, names))
        code, out, _ = sh.run("; ".join(script), quiet=True, timeout=60)
        states = {}
        for block in out.decode("utf-8", "replace").split("@@ ")[1:]:
            plugin, _, rest = block.partition("\n")
            plugin = plugin.strip()
            listing, _, sums = rest.partition("##")
            names = set(listing.split())
            app = self.apps.get(plugin)
            if not app:
                continue
            if not names:
                states[plugin] = "absent"
                continue
            got = {}
            for line in sums.strip().splitlines():
                p = line.split()
                if len(p) == 3 and p[0].isdigit():
                    got[p[2]] = (int(p[0]), int(p[1]))
            files = app["files"]
            manifest = plugin + ".manifest"
            if not all(f["name"] in got for f in files) or manifest not in names:
                states[plugin] = "partial"
            elif any(got[f["name"]] != (f["cksum"], f["size"]) for f in files):
                states[plugin] = "outdated"
            elif "disabled" in names:
                states[plugin] = "disabled"
            elif "armed" not in names:
                states[plugin] = "partial"
            else:
                states[plugin] = "proven" if "proven" in names else "installed"
        return states

    def _framework_check(self, sh, apps):
        available = set()
        for name in FRAMEWORK:
            code, out, _ = sh.run("cat '%s/%s'" % (FRAMEWORK_DIR, name), quiet=True, timeout=120)
            if code != 0 or not out:
                raise FixError(T("Не вдалося прочитати %s з NBT.") % name)
            available |= elf_exports(out)
        for app in apps:
            missing = [s for s in app["framework"] if s not in available]
            if missing:
                raise FixError(T("%s не підходить до прошивки цієї NBT: немає %d функцій iDrive (%s). Нічого не "
                                 "встановлено.") % (app["name"], len(missing), ", ".join(missing[:3])))
            self.log(T("✔ %s: прошивка NBT має всі %d функції iDrive.") % (app["name"], len(app["framework"])))

    # -- room on the NBT: read always, an install that would leave less than the reserve stops before writing
    def _space(self, sh, chosen=()):
        code, out, _ = sh.run(SPACE_SCRIPT, quiet=True, timeout=60)
        df, du, info = (out.decode("utf-8", "replace").split("##") + ["", ""])[:3]
        disks, sizes, memory = parse_df(df), parse_du(du), parse_memory(info)
        if sizes:
            ours = set(self.apps) | set(plugin_ids.OWN)
            listed = ", ".join("%s %d %s%s" % (name, kb, T("КБ"), "" if name in ours else T(" (чужий)"))
                               for name, kb in sorted(sizes.items(), key=lambda item: -item[1]))
            self.log(T("Плагіни на NBT: %s") % listed)
        if memory:
            self.log(T("Оперативна пам'ять NBT: вільно %d МБ з %d МБ.") % memory)
        if len(disks) != 2:
            self.log(T("⚠ Не вдалося прочитати вільне місце на NBT (df). Перевірку місця пропущено."))
            return None
        (total, used, free), ram = disks
        self.log(T("Місце для додатків iDrive: вільно %.1f МБ з %.1f МБ; /fs/ram3: вільно %.1f МБ.")
                 % (free / 1024, total / 1024, ram[2] / 1024))
        need = 0
        for plugin in chosen:
            size = sum(f["size"] for f in self.apps[plugin]["files"])
            # a reinstall replaces the files already there
            need += max(0, (size + 1023) // 1024 - sizes.get(plugin, 0))
        left = free - need
        if chosen and left < SPACE_RESERVE_KB:
            raise FixError(T("На NBT замало місця: після встановлення лишиться %.1f МБ, а треба щонайменше "
                             "%d МБ запасу. Нічого не встановлено.") % (left / 1024, SPACE_RESERVE_KB // 1024))
        if chosen:
            self.log(T("✔ Місця досить: після встановлення лишиться %.1f МБ.") % (left / 1024))
        return left

    def status(self):
        sh = self._shell()
        try:
            states = self._states(sh)
            self._space(sh)
            plugin_ids.show(plugin_ids.read(sh, PLUGINS), self.log)
        finally:
            sh.close()
        return {"success": True, "message": T("Стан додатків прочитано."), "apps": states}

    def ids(self):
        """which plugin ids are taken on this NBT and which are free"""
        sh = self._shell()
        try:
            found = plugin_ids.read(sh, PLUGINS)
        finally:
            sh.close()
        return {"success": found is not None, "message": plugin_ids.show(found, self.log)}

    def install(self):
        chosen = [p for p in self.ctx.get("plugins", []) if p in self.apps]
        if not chosen:
            return {"success": False, "message": T("Не вибрано жодного додатка.")}
        engine = self.ctx.get("engine", DEFAULT_ENGINE)
        payloads = {p: self._payload(self.apps[p]) for p in chosen}
        sh = self._shell()
        try:
            found = plugin_ids.read(sh, PLUGINS)
            if found is None:
                raise FixError(T("Не вдалося прочитати номери плагінів на NBT.") + " " + T("Нічого не встановлено."))
            for p in chosen:
                conflicts = plugin_ids.users(found, self.apps[p]["etch"], p)
                if conflicts:
                    raise FixError(T("%s: номер Etch %d уже зайнятий плагіном %s. Нічого не встановлено.")
                                   % (self.apps[p]["name"], self.apps[p]["etch"], ", ".join(conflicts)))
                self.log(T("✔ %s: номер %d не зайнятий іншим плагіном.") % (self.apps[p]["name"], self.apps[p]["etch"]))
            self._framework_check(sh, [self.apps[p] for p in chosen])
            self._space(sh, chosen)
            for p in chosen:
                self._install_one(sh, self.apps[p], payloads[p], engine)
            wait_for_disk(self.log)
            states = self._states(sh)
        finally:
            sh.close()
        ok = all(states.get(p) == "installed" for p in chosen)
        message = (T("Встановлено: %s. З'явиться після перезавантаження NBT: Інформація про авто → Fault memory.") % ", ".join(
                         self.apps[p]["name"] for p in chosen)) if ok else T("Після встановлення файли не на місці.")
        return {"success": ok, "message": message, "apps": states, "restart": ok}

    def _install_one(self, sh, app, files, engine):
        plugin, d = app["plugin"], "%s/%s" % (PLUGINS, app["plugin"])
        manifest = plugin + ".manifest"
        self.log(T("—— %s → %s") % (app["name"], d))
        sh.run("mkdir -p '%s' && chmod 0755 '%s'" % (d, d), check=True, quiet=True)
        # armed and the manifest go first: a copy cut short leaves a folder iDrive does not load
        sh.run("cd '%s' && rm -f armed '%s'" % (d, manifest), check=True, quiet=True)
        order = [n for n in files if n != manifest] + [manifest]
        for name in order:
            want = self._upload(sh, "%s/%s.tmp" % (d, name), files[name])
            execute = next(f["exec"] for f in app["files"] if f["name"] == name) or name.endswith(".so")
            sh.run("cd '%s' && chmod %s '%s.tmp' && mv -f '%s.tmp' '%s'" % (d, "0755" if execute else "0644", name,
                                                                           name, name), check=True, quiet=True)
            self.log("  %-32s cksum %s %d ✔" % (name, want[0], want[1]))
        sh.run("cd '%s' && rm -f %s" % (d, " ".join(GUARD)), check=True, quiet=True)
        channels = (app.get("channels") or {}).get(engine) if engine else None
        if channels:
            self._upload(sh, d + "/channels.tmp", channels.encode("ascii"))
            sh.run("cd '%s' && mv -f channels.tmp channels" % d, check=True, quiet=True)
            self.log(T("  таблиця двигуна: %s") % ENGINES.get(engine, engine))
        elif app.get("channels") is not None:
            sh.run("rm -f '%s/channels'" % d, quiet=True)
            self.log(T("  таблиця двигуна: вбудована (N55)"))
        self._upload(sh, d + "/armed.tmp", b"1\n")
        sh.run("cd '%s' && mv -f armed.tmp armed" % d, check=True, quiet=True)
        self.log(T("✔ %s встановлено і ввімкнено.") % app["name"])

    def uninstall(self):
        chosen = [p for p in self.ctx.get("plugins", []) if p in self.apps]
        if not chosen:
            return {"success": False, "message": T("Не вибрано жодного додатка.")}
        sh = self._shell()
        try:
            for p in chosen:
                d = "%s/%s" % (PLUGINS, p)
                # the manifest first: iDrive stops loading the page before its files go
                sh.run("rm -f '%s/armed' '%s/%s.manifest'" % (d, d, p), quiet=True)
                sh.run("rm -rf '%s' '/mnt/share/nbt-logs-%s'" % (d, self.apps[p]["log"]), quiet=True)
                self.log(T("✔ %s видалено.") % self.apps[p]["name"])
            wait_for_disk(self.log)
            states = self._states(sh)
        finally:
            sh.close()
        ok = all(states.get(p) == "absent" for p in chosen)
        return {"success": ok, "apps": states, "restart": ok,
                "message": T("Видалено. iDrive перестане показувати сторінку після перезавантаження NBT.") if ok
                else T("Папка додатка лишилась на NBT.")}

    def logs(self):
        """the apps' logs (RAM and the last sessions on disk) into one text for the GUI to save"""
        chosen = [p for p in self.ctx.get("plugins", []) if p in self.apps] or list(self.apps)
        sh = self._shell()
        parts = []
        try:
            for p in chosen:
                name = self.apps[p]["log"]
                ram = ["/fs/ram3/%s-page.log.old" % name, "/fs/ram3/%s-page.log" % name, "/fs/ram3/%s-reader.log" % name]
                code, out, _ = sh.run("for f in %s /mnt/share/nbt-logs-%s/*; do [ -f \"$f\" ] && { echo \"=== $f\"; "
                                      "cat \"$f\"; }; done" % (" ".join(ram), name), quiet=True, timeout=60)
                text = out.decode("utf-8", "replace")
                if text.strip():
                    parts.append("##### %s\n%s" % (p, text))
        finally:
            sh.close()
        return {"success": True, "logs": "\n".join(parts),
                "message": T("Журнали додатків прочитано (%d).") % len(parts) if parts else
                T("Журналів додатків на NBT немає.")}

OPERATIONS = {"status": "status", "ids": "ids", "install": "install", "uninstall": "uninstall", "logs": "logs"}


def run_operation(name, ctx, log):
    """Entry point for the GUI thread. ctx: ssh {host, port, user, password}, plugins, engine."""
    started = time.monotonic()
    try:
        result = getattr(AppsMode(ctx, log), OPERATIONS[name])()
    except FixError as exc:
        log("✖ " + str(exc))
        result = {"success": False, "message": str(exc), "link": getattr(exc, "link", None)}
    except Exception as exc:
        log("✖ %s: %s" % (type(exc).__name__, exc))
        result = {"success": False, "message": T("Помилка: %s") % exc}
    log(T("Час: %.1f с") % (time.monotonic() - started))
    result.update({"operation": name, "time": datetime.now().isoformat(timespec="seconds")})
    return result
