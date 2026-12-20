# SPDX-License-Identifier: GPL-3.0-only
"""Ukrainian localization for recognized BMW and BMW i NBT text databases."""
import sys
import time
import uuid
from datetime import datetime
from pathlib import Path

from nbt_i18n import T
from mediabt_fix import NbtShell, FixError, backup_directory, parse_cksum, fmt

# Each profile describes one verified factory database and its derived files.
# Paths are restricted to these profiles. Unknown databases are never written.
VARIANTS = {
    "slot17": "Українська замість «Русский»",
    "slot2": "Українська замість «English UK»",
}
PROFILES = {
    "bmw": {
        "name": "BMW", "size": 3910403, "factory": "3977605546",
        "variants": {
            "slot17": ("text_uk_slot17_multi.db", "708759471"),
            "slot2": ("text_uk_inplace_v3.db", "809060586"),
        },
    },
    "bmwi": {
        "name": "BMW i", "size": 3896933, "factory": "2033237895",
        "variants": {
            "slot17": ("text_bmwi_uk_slot17.db", "1523555345"),
            "slot2": ("text_bmwi_uk_slot2.db", "1714953944"),
        },
    },
}

_CRC_TABLE = None


def posix_cksum(data):
    global _CRC_TABLE
    if _CRC_TABLE is None:
        table = []
        for n in range(256):
            crc = n << 24
            for _ in range(8):
                crc = ((crc << 1) ^ 0x04C11DB7) if crc & 0x80000000 else crc << 1
                crc &= 0xffffffff
            table.append(crc)
        _CRC_TABLE = table
    crc = 0
    for byte in data:
        crc = ((crc << 8) & 0xffffffff) ^ _CRC_TABLE[((crc >> 24) ^ byte) & 255]
    length = len(data)
    while length:
        crc = ((crc << 8) & 0xffffffff) ^ _CRC_TABLE[((crc >> 24) ^ (length & 255)) & 255]
        length >>= 8
    return str(~crc & 0xffffffff)


def resource(name):
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent)) / name


def load_variant(key, profile="bmw"):
    p = PROFILES[profile]
    filename, checksum = p["variants"][key]
    path = resource(filename)
    if not path.is_file():
        raise FixError(T("Вбудований файл перекладу не знайдено (%s).") % filename)
    data = path.read_bytes()
    if len(data) != p["size"] or posix_cksum(data) != checksum:
        raise FixError(T("Вбудований файл перекладу пошкоджено (%s). Нічого не надіслано.") % filename)
    return data, T(VARIANTS[key]), checksum


def textdb_backup_dir():
    path = backup_directory().parent / "textdb_backups"
    path.mkdir(parents=True, exist_ok=True)
    return path


def paths(profile):
    relative = "/opt/hmi/data/ro/%s/db/text.db" % profile
    disk = "/fs/sda0" + relative
    return disk, disk + ".orig", "/fs/sda0/repository/istep" + relative


def classify(profile, value):
    p = PROFILES[profile]
    if value == (p["factory"], p["size"]):
        return "orig"
    for _, checksum in p["variants"].values():
        if value == (checksum, p["size"]):
            return "installed"
    return "other"


class TextDbLoc:
    def __init__(self, shell: NbtShell, log, variant="slot17"):
        self.sh, self.log, self.variant = shell, log, variant

    def _checksum(self, path):
        return self.sh.cksum(path).get(path)

    def _detect(self):
        found = []
        unknown = []
        for profile in PROFILES:
            disk, _, _ = paths(profile)
            if not self.sh.exists(disk):
                continue
            value = self._checksum(disk)
            if value is None:
                raise FixError("Не вдалося прочитати контрольну суму %s." % disk)
            state = classify(profile, value)
            self.log("%s: %s · %s" % (PROFILES[profile]["name"], fmt(value), state))
            if state == "other":
                unknown.append("%s (%s)" % (disk, fmt(value)))
            else:
                found.append((profile, value, state))
        if len(found) > 1:
            raise FixError("Знайдено кілька підтримуваних баз. Автоматичну заміну зупинено.")
        if found and unknown:
            raise FixError("Знайдено також невідому базу. Автоматичну заміну зупинено: " + "; ".join(unknown))
        if not found:
            detail = "; ".join(unknown) or "файлів BMW / BMW i не знайдено"
            raise FixError("Невідома база. Встановлення заблоковано. " + detail)
        return found[0]

    def _backup_state(self, profile):
        _, original, istep = paths(profile)
        p = PROFILES[profile]
        expected = (p["factory"], p["size"])
        for path, state in ((original, "ok"), (istep, "istep")):
            if self.sh.exists(path):
                if self._checksum(path) == expected:
                    self.log("✔ Перевірена заводська копія: " + path)
                    return state
                self.log("⚠ Копія не відповідає заводській базі: " + path)
        return "missing"

    def _save_local(self, profile, disk, expected):
        data = self.sh.read_file(disk)
        if (posix_cksum(data), len(data)) != expected:
            raise FixError("Копія з NBT не пройшла перевірку. Нічого не замінено.")
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        name = "text_%s_%s_%s_%s_%s.db" % (
            self.sh.host.replace(":", "_"), profile, expected[0], stamp, uuid.uuid4().hex[:8])
        dest = textdb_backup_dir() / name
        with dest.open("xb") as f:
            f.write(data)
        saved = dest.read_bytes()
        if (posix_cksum(saved), len(saved)) != expected:
            raise FixError("Копія на ПК не пройшла перевірку. Нічого не замінено.")
        self.log("✔ Перевірена копія на ПК: %s" % dest)

    def _mount_rw(self):
        self.sh.run("mount -uw /fs/sda0", check=True)

    def _mount_ro(self):
        try:
            code, _, _ = self.sh.run("sync; cd /; mount -ur /fs/sda0", timeout=30)
        except Exception:
            code = None
        if code != 0:
            self.log("⚠ Не вдалося повернути /fs/sda0 у режим лише читання.")
            return False
        return True

    def _replace(self, disk, expected_current, data, expected_new):
        stage = disk + ".new_" + uuid.uuid4().hex
        try:
            code, text = self.sh.text(
                "cat > %s && chmod 775 %s && cksum %s" % (stage, stage, stage),
                stdin=data, timeout=180)
            if code != 0 or parse_cksum(text).get(stage) != expected_new:
                raise FixError("Завантажений файл не пройшов перевірку.")
            if self._checksum(disk) != expected_current:
                raise FixError("Поточна база змінилася під час операції. Заміна зупинена.")
            self.sh.run("mv -f %s %s" % (stage, disk), check=True)
            if self._checksum(disk) != expected_new:
                raise FixError("Контрольна сума після заміни не збігається. Перевірте стан NBT.")
        finally:
            try:
                self.sh.run("rm -f " + stage, quiet=True)
            except Exception:
                self.log("⚠ Не вдалося прибрати тимчасовий файл " + stage)

    def check(self):
        profile, _, state = self._detect()
        backup = self._backup_state(profile)
        return {"success": True, "state": state, "backup": backup,
                "profile": profile, "message": "Визначено %s." % PROFILES[profile]["name"]}

    def install(self):
        profile, current, state = self._detect()
        p = PROFILES[profile]
        disk, original, _ = paths(profile)
        data, label, checksum = load_variant(self.variant, profile)
        target = (checksum, p["size"])
        if current == target:
            return {"success": True, "state": "installed", "profile": profile,
                    "backup": self._backup_state(profile), "message": "Ця локалізація вже встановлена."}
        self._save_local(profile, disk, current)
        factory = (p["factory"], p["size"])
        self._mount_rw()
        try:
            if current == factory and not self.sh.exists(original):
                self.sh.run("cp %s %s" % (disk, original), check=True)
                if self._checksum(original) != factory:
                    raise FixError("Заводський бекап не пройшов перевірку. Заміна зупинена.")
            if self._backup_state(profile) == "missing":
                raise FixError("Немає перевіреної заводської копії для відкату. Заміна зупинена.")
            self._replace(disk, current, data, target)
        finally:
            if not self._mount_ro():
                raise FixError("Не вдалося повернути розділ у режим лише читання. Перевірте NBT.")
        return {"success": True, "state": "installed", "restart": True, "profile": profile,
                "backup": self._backup_state(profile), "variant": label,
                "message": "Українська встановлена (%s). За потреби перезапустіть HMI." % label}

    def revert(self):
        profile, current, state = self._detect()
        p = PROFILES[profile]
        disk, original, istep = paths(profile)
        factory = (p["factory"], p["size"])
        backup = self._backup_state(profile)
        if state == "orig":
            return {"success": True, "state": "orig", "profile": profile,
                    "backup": backup, "message": "Заводська база вже встановлена."}
        if backup == "missing":
            raise FixError("Правильного заводського бекапу немає. Нічого не змінено.")
        source = original if backup == "ok" else istep
        data = self.sh.read_file(source)
        if (posix_cksum(data), len(data)) != factory:
            raise FixError("Бекап не пройшов перевірку. Нічого не змінено.")
        self._save_local(profile, disk, current)
        self._mount_rw()
        try:
            self._replace(disk, current, data, factory)
        finally:
            if not self._mount_ro():
                raise FixError("Не вдалося повернути розділ у режим лише читання. Перевірте NBT.")
        return {"success": True, "state": "orig", "restart": True, "profile": profile,
                "backup": backup, "message": "Заводську базу повернено. За потреби перезапустіть HMI."}

    def restart_hmi(self):
        self.sh.run("slay -f HmiMain3D", timeout=20)
        time.sleep(3)
        _, listing = self.sh.text("pidin ar | grep HmiMain3D | grep -v grep", timeout=20)
        if "HmiMain3D" not in listing:
            time.sleep(4)
            _, listing = self.sh.text("pidin ar | grep HmiMain3D | grep -v grep", timeout=20)
        if "HmiMain3D" not in listing:
            raise FixError("HmiMain3D не запустився. Перевірте магнітолу.")
        return {"success": True, "state": None, "message": "HMI перезапущено."}


def run_operation(name, host, port, user, password, log, variant="slot17"):
    started = time.monotonic()
    shell = None
    try:
        shell = NbtShell(host, port, user, password, log)
        shell.connect()
        result = getattr(TextDbLoc(shell, log, variant), name)()
    except Exception as exc:
        log("✖ %s" % exc)
        result = {"success": False, "state": None, "message": str(exc)}
    finally:
        if shell is not None:
            try:
                shell.close()
            except Exception:
                pass
    log(T("Час: %.1f с") % (time.monotonic() - started))
    result.update({"operation": name, "host": host, "time": datetime.now().isoformat(timespec="seconds")})
    return result
