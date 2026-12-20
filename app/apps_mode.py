# SPDX-License-Identifier: GPL-3.0-only
"""
iDrive apps for a plain NBT: the engine behind NBT Tool's "Додатки" tab. Everything goes over SSH (opened on tab 1).

The pages are myNBT-iD4-Apps by Kamil Bugla (Kammelleon), https://github.com/Kammelleon (GPL-3.0), built by
apps_src/build_all.py into apps/<Plugin>/ with apps/apps.json (sizes, POSIX cksums, framework imports). The MOST
reader and the fault reader nbt_faults are MMSA TECH's own.

Install follows myNBT's order: the NBT's own framework libraries must export every symbol the page imports; 'armed'
and the manifest go first, every file is written as <name>.tmp and checked with cksum, then moved into place, the
manifest last; the start guard is reset and 'armed' is written at the end. A page whose start is not proven turns
itself off, and a restart of iDrive alone in the same boot does that too, so the NBT is restarted only as a whole:
by the diagnostic reset (tab 1, ENET) or by a sleep cycle of the car. Never /sbin/shutdown, never slay HmiMain3D.

Faults: nbt_faults reads every unit of dtc-texts.txt (22 F1 50, 19 02 0C) and clears one unit (14 FF FF FF) only
after the DME has just said 0 rpm and 0 km/h.
"""
import json
import struct
import time
from datetime import datetime
from pathlib import Path

from nbt_i18n import T
from mediabt_fix import NbtShell, FixError, parse_cksum

ATTRIBUTION = "Based on myNBT-iD4-Apps by Kamil Bugla (Kammelleon), https://github.com/Kammelleon"
PLUGINS = "/var/opt/hmi/data/rw/Plugins"
FRAMEWORK_DIR = "/opt/hmi/lib"
FRAMEWORK = ("libAppFramework.A.so", "libCoreFramework.A.so")
LIBS = "LD_LIBRARY_PATH=/opt/sys/lib:/lib:/usr/lib:/boot/lib "
FAULT_TOOL_DIR = "/fs/ram3/nbt-faults-tool"
GUARD = ("armed", "attempt", "attempt.tmp", "disabled", "disabled.tmp", "proven", "proven.tmp", "displayed",
         "displayed.tmp", "active", "active.tmp")
SCAN_TIMEOUT = 660.0
OWN_ETCH = {211: "NbtXdMode"}
DEFAULT_ENGINE = "MEVD1724"            # N20 (Misha's car); "" keeps the N55 values the pages have built in
ENGINES = {"MEVD1724": "N20 (MEVD17.2.4)", "MEVD1725": "N26 / N20 (MEVD17.2.5)", "MEVD172": "N55 (MEVD17.2)",
           "MEVD172Y": "N55 (MEVD17.2 Y)", "MSD87": "N63 / N74 (MSD87)", "MSV90": "S55 / N55 (MSV90)",
           "D72N47A0": "N47 diesel", "D73N57A0": "N57 diesel", "D73N57E0": "N57 diesel (E0)"}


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


def parse_faults(text):
    """nbt_faults output -> {units: [{unit, state, count, variant, faults: [...], more, clear}], end}"""
    units, order, end = {}, [], None
    for line in text.splitlines():
        parts = line.strip().split(" ", 4)
        if parts[0] == "unit" and len(parts) >= 5:
            u = parts[1]
            if u not in units:
                order.append(u)
            units[u] = dict(units.get(u, {}), unit=u, state=parts[2], count=int(parts[3]) if parts[3].isdigit() else 0,
                            variant=parts[4], faults=[], more=0)
        elif parts[0] == "fault" and len(parts) >= 4 and parts[1] in units:
            units[parts[1]]["faults"].append({"code": parts[2], "status": parts[3],
                                              "text": parts[4] if len(parts) > 4 else ""})
        elif parts[0] == "more" and len(parts) >= 3 and parts[1] in units:
            units[parts[1]]["more"] = int(parts[2]) if parts[2].isdigit() else 0
        elif parts[0] == "clear" and len(parts) >= 3:
            units.setdefault(parts[1], {"unit": parts[1], "faults": []})["clear"] = parts[2]
            if parts[1] not in order:
                order.append(parts[1])
        elif parts[0] == "end":
            end = " ".join(parts[1:])
    return {"units": [units[u] for u in order], "end": end}


UNIT_NAMES_CACHE = {}


def unit_names():
    """address -> name from the 'A' lines of the bundled dtc-texts.txt"""
    if not UNIT_NAMES_CACHE:
        path = resource("apps/FaultCodes/dtc-texts.txt")
        if path.exists():
            for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
                if line.startswith("A ") and "|" in line:
                    address, _, name = line[2:].partition("|")
                    UNIT_NAMES_CACHE[address.strip().upper()] = name.strip()
    return UNIT_NAMES_CACHE


STATE_TEXT = {"ok": "відповів", "no-reply": "не відповів", "incomplete": "відповідь неповна", "busy": "зайнято"}
CLEAR_TEXT = {"cleared": "стерто", "unknown": "блок не підтвердив", "blocked-engine": "заблоковано: двигун працює",
              "blocked-moving": "заблоковано: машина рухається",
              "blocked-unknown": "заблоковано: DME не сказав оберти / швидкість"}


def outcome_text(value, table):
    if value.startswith("refused-"):
        return T("відмова %s") % value[len("refused-"):]
    return T(table.get(value, value))


def fault_lines(report):
    names = unit_names()
    lines = []
    for unit in report["units"]:
        u = unit["unit"]
        state = unit.get("state", "")
        if state == "no-reply":
            continue
        head = "%s %s" % (u, names.get(u, ""))
        if "clear" in unit:
            c = unit["clear"]
            lines.append("%s — %s" % (head, outcome_text(c, CLEAR_TEXT)))
        if not state:
            continue
        status = outcome_text(state, STATE_TEXT)
        lines.append("%s · SW %s · %s · %s" % (head, unit.get("variant", "-"), status,
                                              T("помилок: %d") % unit.get("count", 0)))
        for f in unit["faults"]:
            lines.append("    %s  [%s]  %s" % (f["code"], f["status"], f["text"] or T("(немає опису)")))
        if unit.get("more"):
            lines.append("    " + T("…і ще %d") % unit["more"])
    return lines


class AppsMode:
    """All operations return a dict for the GUI: success, message, apps (state per plugin), faults."""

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
        code, out, _ = sh.run("cat > '%s' && cksum '%s'" % (path, path), stdin=blob, quiet=True)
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

    def _etch_conflicts(self, sh, app):
        code, out, _ = sh.run("for f in %s/*/*.manifest; do echo \"$f $(grep -o '<id>[0-9]*</id>' \"$f\")\"; done"
                              % PLUGINS, quiet=True)
        conflicts = []
        for line in out.decode("utf-8", "replace").splitlines():
            parts = line.split()
            if len(parts) == 2 and parts[1].startswith("<id>"):
                folder = parts[0].split("/")[-2]
                etch = int(parts[1][4:-5])
                if etch == app["etch"] and folder != app["plugin"]:
                    conflicts.append(folder)
        return conflicts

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

    def status(self):
        sh = self._shell()
        try:
            states = self._states(sh)
        finally:
            sh.close()
        return {"success": True, "message": T("Стан додатків прочитано."), "apps": states}

    def install(self):
        chosen = [p for p in self.ctx.get("plugins", []) if p in self.apps]
        if not chosen:
            return {"success": False, "message": T("Не вибрано жодного додатка.")}
        engine = self.ctx.get("engine", DEFAULT_ENGINE)
        payloads = {p: self._payload(self.apps[p]) for p in chosen}
        sh = self._shell()
        try:
            for p in chosen:
                conflicts = self._etch_conflicts(sh, self.apps[p])
                if conflicts:
                    raise FixError(T("%s: номер Etch %d уже зайнятий плагіном %s. Нічого не встановлено.")
                                   % (self.apps[p]["name"], self.apps[p]["etch"], ", ".join(conflicts)))
            self._framework_check(sh, [self.apps[p] for p in chosen])
            for p in chosen:
                self._install_one(sh, self.apps[p], payloads[p], engine)
            states = self._states(sh)
        finally:
            sh.close()
        ok = all(states.get(p) == "installed" for p in chosen)
        message = (T("Встановлено: %s. Тепер перезавантаж NBT (кнопка нижче, потрібен ENET) або заглуши машину й "
                     "закрий її на 15 хв. Після старту iDrive: Меню → додатки.") % ", ".join(
                         self.apps[p]["name"] for p in chosen)) if ok else T("Після встановлення файли не на місці.")
        return {"success": ok, "message": message, "apps": states, "reboot": ok}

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
            states = self._states(sh)
        finally:
            sh.close()
        ok = all(states.get(p) == "absent" for p in chosen)
        return {"success": ok, "apps": states, "reboot": ok,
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

    # -- faults of every unit
    def _fault_tool(self, sh):
        """the installed FaultCodes copy, else a copy in RAM (gone after a restart)"""
        d = "%s/FaultCodes" % PLUGINS
        code, _, _ = sh.run("test -x '%s/nbt_faults' && test -f '%s/dtc-texts.txt'" % (d, d), quiet=True)
        states = self._states(sh)
        if code == 0 and states.get("FaultCodes") in ("installed", "proven", "disabled"):
            return d
        files = self._payload(self.apps["FaultCodes"])
        sh.run("mkdir -p '%s'" % FAULT_TOOL_DIR, check=True, quiet=True)
        for name in ("nbt_faults", "dtc-texts.txt"):
            self._upload(sh, "%s/%s" % (FAULT_TOOL_DIR, name), files[name])
        sh.run("chmod 755 '%s/nbt_faults'" % FAULT_TOOL_DIR, check=True, quiet=True)
        return FAULT_TOOL_DIR

    def _faults(self, verb):
        sh = self._shell()
        try:
            d = self._fault_tool(sh)
            self.log(T("Опитую блоки (до кількох хвилин; блоки, яких немає в машині, мовчать)…"))
            code, out, _ = sh.run(LIBS + "'%s/nbt_faults' '%s' %s" % (d, d, verb), timeout=SCAN_TIMEOUT, quiet=True)
        finally:
            sh.close()
        if code is None:
            raise FixError(T("nbt_faults не відповів за %d с.") % SCAN_TIMEOUT)
        report = parse_faults(out.decode("utf-8", "replace"))
        if report["end"] is None:
            raise FixError(T("nbt_faults не запустився на NBT (код %s).") % code)
        return report

    def scan(self):
        units = self.ctx.get("units")
        report = self._faults("scan" + (" " + ",".join(units) if units else ""))
        answered = [u for u in report["units"] if u.get("state") and u["state"] != "no-reply"]
        total = sum(u.get("count", 0) + u.get("more", 0) for u in answered)
        lines = fault_lines(report)
        for line in lines:
            self.log(line)
        end = report["end"]
        if end == "busy":
            return {"success": False, "faults": report, "fault_lines": lines,
                    "message": T("Зараз машину читає сторінка в iDrive. Вийди з неї і спробуй ще раз.")}
        return {"success": end == "done", "faults": report, "fault_lines": lines,
                "message": T("Блоків відповіло: %d · помилок: %d.") % (len(answered), total) if end == "done"
                else T("Читання перервано: %s") % end}

    def clear(self):
        units = [u for u in self.ctx.get("units", []) if len(u) == 2]
        if not units:
            return {"success": False, "message": T("Немає блоків для стирання.")}
        merged = {"units": [], "end": "done"}
        for u in units:
            report = self._faults("clear-now " + u)
            merged["units"] += report["units"]
            if report["end"] != "done":
                merged["end"] = report["end"]
                break
            outcome = next((x.get("clear") for x in report["units"] if x["unit"] == u and "clear" in x), "")
            if outcome.startswith("blocked"):
                merged["end"] = "blocked"
                break
        lines = fault_lines(merged)
        for line in lines:
            self.log(line)
        cleared = sum(1 for x in merged["units"] if x.get("clear") == "cleared")
        if merged["end"] == "blocked":
            message = T("Стирання заблоковано: двигун має бути заглушений, машина стоїть (запалювання увімкнене).")
        elif merged["end"] == "busy":
            message = T("Зараз машину читає сторінка в iDrive. Вийди з неї і спробуй ще раз.")
        else:
            message = T("Стерто в %d з %d блоків. Нижче — що лишилось після повторного читання.") % (cleared, len(units))
        return {"success": merged["end"] == "done", "faults": merged, "fault_lines": lines, "message": message}


OPERATIONS = {"status": "status", "install": "install", "uninstall": "uninstall", "logs": "logs", "scan": "scan",
              "clear": "clear"}


def run_operation(name, ctx, log):
    """Entry point for the GUI thread. ctx: ssh {host, port, user, password}, plugins, engine, units."""
    started = time.monotonic()
    try:
        result = getattr(AppsMode(ctx, log), OPERATIONS[name])()
    except FixError as exc:
        log("✖ " + str(exc))
        result = {"success": False, "message": str(exc)}
    except Exception as exc:
        log("✖ %s: %s" % (type(exc).__name__, exc))
        result = {"success": False, "message": T("Помилка: %s") % exc}
    log(T("Час: %.1f с") % (time.monotonic() - started))
    result.update({"operation": name, "time": datetime.now().isoformat(timespec="seconds")})
    return result
