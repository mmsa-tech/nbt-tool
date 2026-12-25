# SPDX-License-Identifier: GPL-3.0-only
"""
xDrive mode (xDrive ON = AWD / xDrive OFF = RWD) for F-series xDrive cars with a plain NBT: the engine behind
NBT_Tool's "xDrive mode" tab. Everything goes over SSH to the NBT (opened on tab 1): no ENET diagnostics, no OBD plug.

On the NBT the helper nbt_xdrive talks to the DSC / LMV / EGS through the NBT's MOST diagnosis tunnel (the way of
SFGtoha/NBTxDrive; helper written anew, see xdrive_src/nbt_xdrive.c) and enforces every safety check itself:
verified DSC+LMV+EGS software combination, 0 km/h, selector in P, engine running, mode read back after the write.
This module only starts it and shows what it says:
  * before the plugin is installed the helper is copied to /fs/ram3 (RAM, gone after a restart) for the check;
  * the iDrive plugin "xDrive mode" (Settings) runs the same helper from its own folder.
Install also removes the old 1.3.x plugin NbtDrift (it needed the OBD plug).
iDrive loads or drops the plugin at the next start of the NBT. This module never stops HmiMain3D: the GUI offers the
diagnostic reset over ENET (result "restart").
"""
import time
from datetime import datetime
from pathlib import Path

from nbt_i18n import T
from mediabt_fix import NbtShell, FixError, parse_cksum, wait_for_disk
import plugin_ids

PLUGINS = "/var/opt/hmi/data/rw/Plugins"
PLUGIN_DIR = PLUGINS + "/NbtXdMode"
OLD_PLUGIN_DIR = PLUGINS + "/NbtDrift"
HELPER = "nbt_xdrive"
TEMP_HELPER = "/fs/ram3/nbt_xdrive_tool"
PLUGIN_LOG = "/fs/ram3/nbt-xdmode.log"
PLUGIN_FILES = ("libNbtXdMode.so", "nbt_xdrive", "NbtXdMode.manifest", "NbtXdMode.xml", "NbtXdMode_ALL_Texts.zip",
                "NbtXdMode_ALL_Images.zip")
EXECUTABLE = ("libNbtXdMode.so", "nbt_xdrive")
LIBS = "LD_LIBRARY_PATH=/opt/sys/lib:/lib:/usr/lib "
HELPER_TIMEOUT = 40.0                  # the helper stops itself after 25 s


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
    return str(~crc & 0xFFFFFFFF)


def parse_helper(text):
    """helper output -> dict: XD keys (last value wins), 'actions' list, 'ui' dict."""
    info = {"actions": [], "ui": {}, "errors": []}
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("UI_"):
            key, _, value = line.partition(" ")
            info["ui"][key[3:].lower()] = value
        elif line.startswith("XD "):
            key, _, value = line[3:].partition(" ")
            if key == "ACTION":
                info["actions"].append(value)
            elif key == "ERROR":
                info["errors"].append(value)
            info[key] = value
    return info


def car_lines(info):
    ids = "DSC %s · LMV %s · EGS %s" % (info.get("DSC", "?"), info.get("LMV", "?"), info.get("EGS", "?"))
    lines = [ids]
    status = info.get("STATUS")
    if status:
        lines.append(T("Профіль: %s") % (info["PROFILE"] if status == "Verified" and info.get("PROFILE")
                                         else {"Diagnostic only": T("немає в списку перевірених (тільки читання)"),
                                               "Identification failed": T("блок не відповів")}.get(status, status)))
    if "MODE" in info:
        mode = {"AWD": "xDrive ON (AWD)", "RWD": "xDrive OFF (RWD)"}.get(info["MODE"], T("невідомий"))
        lines.append(T("Режим: %s  (DSC %s, LMV %s)") % (mode, info.get("DBE1", "--"), info.get("QUALIFIER", "--")))
    if "SPEED" in info:
        rpm = info.get("RPM", "?")
        engine = T("невідомо") if rpm == "?" else T("заглушений") if rpm == "0" else T("%s об/хв") % rpm
        park = {"1": "P", "0": T("не P")}.get(info.get("PARK"), "?")
        lines.append(T("Швидкість %s км/год · селектор %s · двигун %s") % (info["SPEED"], park, engine))
    return lines


def kind_of(info):
    if info.get("errors") and "STATUS" not in info:
        return "nolink"
    return {"Verified": "verified", "Diagnostic only": "readonly"}.get(info.get("STATUS"), "unsupported")


def maybe_rwd(info):
    """RWD, or DSC still holds the RWD value while the mode reads "unknown" (LMV answers 60 with the engine off).
    Without the plugin the car could not be switched back from iDrive. Only this program's own verified cars."""
    return info.get("MODE") == "RWD" or (info.get("DBE1") == "00" and kind_of(info) == "verified")


BLOCKED = {
    "a control unit did not answer": "блок DSC / LMV / EGS не відповів",
    "this car is not on the verified list": "цієї машини немає в списку перевірених",
    "speed unknown": "швидкість невідома",
    "car is moving": "машина рухається",
    "selector unknown": "положення селектора невідоме",
    "select P": "увімкни P",
    "engine state unknown": "стан двигуна невідомий",
    "start the engine": "заведи двигун",
    "mode unknown": "поточний режим невідомий",
    "car is not in AWD now": "машина зараз не в AWD",
    "readings too slow, try again": "дані прийшли надто повільно, спробуй ще раз",
}


class XDriveMode:
    """All operations return a dict for the GUI: success, message, car_lines, kind, plugin."""

    def __init__(self, ctx, log):
        self.ctx, self.log = ctx, log

    def _shell(self):
        c = self.ctx["ssh"]
        sh = NbtShell(c["host"], c["port"], c["user"], c["password"], self.log)
        sh.connect()
        return sh

    def _plugin_state(self, sh):
        code, out, _ = sh.run("ls %s 2>/dev/null; echo ---; ls -d %s 2>/dev/null" % (PLUGIN_DIR, OLD_PLUGIN_DIR),
                              quiet=True)
        files, _, old = out.decode("utf-8", "replace").partition("---")
        names = set(files.split())
        state = "installed" if all(n in names for n in PLUGIN_FILES) else "partial" if names else "absent"
        return state, bool(old.strip())

    def _local(self, name):
        path = resource("xdrive/" + name)
        if not path.exists():
            raise FixError(T("Вбудований файл xDrive mode не знайдено (%s).") % name)
        return path.read_bytes()

    def _upload(self, sh, path, blob):
        want = (posix_cksum(blob), len(blob))
        code, out, _ = sh.run("cat > %s && cksum %s" % (path, path), stdin=blob, quiet=True)
        got = parse_cksum(out.decode("utf-8", "replace")).get(path)
        if code != 0 or got != want:
            raise FixError(T("Файл %s не пройшов перевірку після завантаження (%s замість %s).") % (path, got, want))
        return want

    def _helper(self, sh, verb, plugin):
        """Run the helper (the plugin's own copy, else a temporary one in RAM) -> parsed output."""
        if plugin == "installed":
            path = PLUGIN_DIR + "/" + HELPER
        else:
            path = TEMP_HELPER
            self._upload(sh, path, self._local(HELPER))
            sh.run("chmod 755 " + path, check=True, quiet=True)
        code, out, _ = sh.run(LIBS + path + " " + verb, timeout=HELPER_TIMEOUT)
        if code is None:
            raise FixError(T("nbt_xdrive не відповів за %d с.") % HELPER_TIMEOUT)
        info = parse_helper(out.decode("utf-8", "replace"))
        info["exit"] = code
        if "VERSION" not in info:
            raise FixError(T("nbt_xdrive не запустився на NBT (код %s).") % code)
        return info

    def _result(self, ok, message, info=None, plugin=None):
        return {"success": ok, "message": message, "plugin": plugin,
                "kind": kind_of(info) if info else None, "car_lines": car_lines(info) if info else None}

    def _no_link(self, info):
        if info["exit"] == 5:
            return T("Інша перевірка вже йде (кнопка в iDrive?). Спробуй за кілька секунд.")
        if info["exit"] == 6:
            return T("nbt_xdrive не встиг за 25 с: блоки відповідають надто повільно.")
        return T("NBT не бачить діагностичного каналу MOST. Увімкни запалювання і спробуй ще раз.")

    # -- detect: what the car is and what is on the NBT
    def detect(self):
        sh = self._shell()
        try:
            plugin, old = self._plugin_state(sh)
            info = self._helper(sh, "check", plugin)
        finally:
            sh.close()
        if old:
            self.log(T("На NBT ще стоїть старий плагін NbtDrift — «Встановити» його прибере."))
        if info["exit"] in (4, 5, 6):
            return self._result(False, self._no_link(info), info, plugin)
        msg = {"verified": T("Машина в списку перевірених. Можна встановлювати xDrive mode і перемикати."),
               "readonly": T("Блоки прочитано, але такої комбінації DSC / LMV / EGS немає в списку перевірених: "
                             "перемикання заблоковано. Надішли ці три номери, щоб додати машину."),
               "unsupported": T("Блок DSC / LMV / EGS не відповів: xDrive тут не визначено.")}[kind_of(info)]
        return self._result(kind_of(info) != "unsupported", msg, info, plugin)

    # -- switch from the laptop (through the NBT)
    def _switch(self, verb):
        sh = self._shell()
        try:
            plugin, _ = self._plugin_state(sh)
            info = self._helper(sh, verb, plugin)
        finally:
            sh.close()
        if info["exit"] in (4, 5, 6) and not info["actions"]:
            return self._result(False, self._no_link(info), info, plugin)
        action = info["actions"][-1] if info["actions"] else ""
        want = "xDrive OFF (RWD)" if verb == "rwd" else "xDrive ON (AWD)"
        if action == "accepted":
            return self._result(True, T("%s увімкнено, read-back підтвердив.") % want, info, plugin)
        if action == "already":
            return self._result(True, T("Машина вже в режимі %s.") % want, info, plugin)
        if action.startswith("blocked"):
            reason = action[len("blocked"):].strip()
            return self._result(False, T("Заблоковано: %s.") % T(BLOCKED.get(reason, reason)), info, plugin)
        if action == "unconfirmed":
            return self._result(False, T("DSC прийняв запис, але read-back показує інший режим. Перевір ще раз "
                                         "«Визначити машину»."), info, plugin)
        if action.startswith("refused"):
            return self._result(False, T("DSC відмовив (%s).") % action[len("refused"):].strip(), info, plugin)
        return self._result(False, T("DSC не відповів на запис. Натисни «Визначити машину», щоб побачити режим."),
                            info, plugin)

    def rwd(self):
        return self._switch("rwd")

    def awd(self):
        return self._switch("awd")

    # -- the plugin on the NBT
    def install(self):
        files = {name: self._local(name) for name in PLUGIN_FILES}
        if b"/fs/ram3/nbt-xdmode.log" not in files["libNbtXdMode.so"]:
            raise FixError(T("Вбудований libNbtXdMode.so — не автомобільна збірка. Нічого не надіслано."))
        sh = self._shell()
        try:
            plugin, old = self._plugin_state(sh)
            info = self._helper(sh, "check", plugin)
            if info["exit"] in (4, 5, 6):
                return self._result(False, self._no_link(info) + " " + T("Нічого не встановлено."), info, plugin)
            if kind_of(info) == "unsupported":
                return self._result(False, T("Блоки не відповіли — встановлення зупинено."), info, plugin)
            if old and maybe_rwd(info):
                return self._result(False, T("Машина в RWD або режим невідомий (DSC %s). Спершу заведи двигун і "
                                                   "натисни «xDrive ON (AWD)», потім встановлюй.") % info.get("DBE1", "--"),
                                    info, plugin)
            found = plugin_ids.read(sh, PLUGINS)
            plugin_ids.show(found, self.log)
            number = plugin_ids.OWN["NbtXdMode"]
            same = plugin_ids.users(found, number, "NbtXdMode")
            if same:                                      # iDrive does not use the id: a warning is enough
                self.log(T("⚠ Номер %d уже має плагін %s. NBT це не заважає, встановлення триває.")
                         % (number, ", ".join(same)))
            sh.run("mkdir -p %s" % PLUGIN_DIR, check=True)
            staged = []
            try:
                for name, blob in files.items():              # 1) every file to <name>.new, each verified
                    tmp = "%s/%s.new" % (PLUGIN_DIR, name)
                    staged.append(tmp)
                    want = self._upload(sh, tmp, blob)
                    self.log("  %-26s cksum %s %d ✔" % (name, want[0], want[1]))
                sh.run("chmod 755 " + " ".join("%s/%s.new" % (PLUGIN_DIR, n) for n in EXECUTABLE), check=True,
                       quiet=True)
            except Exception:
                try:
                    sh.run("rm -f " + " ".join(staged), quiet=True)   # nothing half-installed is left behind
                except Exception:
                    pass
                raise
            # 2) all verified: put them in place with one command (short window, no half-set on a dropped link)
            sh.run("cd %s && " % PLUGIN_DIR + " && ".join("mv -f %s.new %s" % (n, n) for n in files),
                   check=True, quiet=True)
            if old:
                sh.run("rm -rf %s" % OLD_PLUGIN_DIR)
                self.log(T("Старий плагін NbtDrift видалено."))
            sh.run("rm -f %s" % TEMP_HELPER, quiet=True)
            wait_for_disk(self.log)                      # a reset follows: everything must be on the disk
            sums = sh.cksum(*("%s/%s" % (PLUGIN_DIR, n) for n in files))
            for name, blob in files.items():
                if sums.get("%s/%s" % (PLUGIN_DIR, name)) != (posix_cksum(blob), len(blob)):
                    raise FixError(T("Файл %s після встановлення не збігається. Встанови ще раз.") % name)
            plugin, old = self._plugin_state(sh)
        finally:
            sh.close()
        ok = plugin == "installed" and not old
        note = "" if kind_of(info) == "verified" else " " + T("Машини немає в списку перевірених: у меню буде тільки "
                                                               "читання.")
        result = self._result(ok, (T("xDrive mode встановлено. Після перезавантаження NBT: Налаштування → "
                                     "xDrive mode.") + note) if ok else T("Після встановлення файли не на місці."),
                              info, plugin)
        result["restart"] = ok
        return result

    def uninstall(self):
        sh = self._shell()
        try:
            plugin, old = self._plugin_state(sh)
            if plugin != "absent":
                info = self._helper(sh, "check", plugin)
                if maybe_rwd(info):
                    return self._result(False, T("Машина в RWD або режим невідомий (DSC %s). Спершу заведи двигун і "
                                                       "натисни «xDrive ON (AWD)», потім видаляй.") % info.get("DBE1", "--"),
                                        info, plugin)
            sh.run("rm -rf %s %s" % (PLUGIN_DIR, OLD_PLUGIN_DIR))
            plugin, old = self._plugin_state(sh)
            if plugin != "absent" or old:
                raise FixError(T("Папка плагіна лишилась на NBT."))
            wait_for_disk(self.log)
        finally:
            sh.close()
        result = self._result(True, T("xDrive mode видалено. Зникне з меню після перезавантаження NBT."),
                              plugin="absent")
        result["restart"] = True
        return result

    def log_view(self):
        sh = self._shell()
        try:
            plugin, _ = self._plugin_state(sh)
            sh.run("tail -80 %s 2>&1" % PLUGIN_LOG)
        finally:
            sh.close()
        return self._result(True, T("Лог плагіна — у журналі нижче."), plugin=plugin)


OPERATIONS = {"detect": "detect", "rwd": "rwd", "awd": "awd", "install": "install", "uninstall": "uninstall",
              "log": "log_view"}


def run_operation(name, ctx, log):
    """Entry point for the GUI thread. ctx: ssh {host, port, user, password}."""
    started = time.monotonic()
    try:
        result = getattr(XDriveMode(ctx, log), OPERATIONS[name])()
    except FixError as exc:
        log("✖ " + str(exc))
        result = {"success": False, "message": str(exc), "link": getattr(exc, "link", None)}
    except Exception as exc:
        log("✖ %s: %s" % (type(exc).__name__, exc))
        result = {"success": False, "message": T("Помилка: %s") % exc}
    log(T("Час: %.1f с") % (time.monotonic() - started))
    result.update({"operation": name, "time": datetime.now().isoformat(timespec="seconds")})
    return result
