# SPDX-License-Identifier: GPL-3.0-only
"""Ukrainian localization for recognized BMW and BMW i NBT text databases."""
import ctypes
import os
import re
import sys
import time
import uuid
import zipfile
from datetime import datetime
from pathlib import Path

from nbt_i18n import T
from mediabt_fix import NbtShell, FixError, backup_directory, parse_cksum, fmt

# Each profile describes one verified factory database and its derived files. Two profiles may share a folder of the
# NBT: the same database of two software versions; the checksum tells which one it is.
# Paths are restricted to these folders. Unknown databases are never written.
VARIANTS = {
    "slot17": "Українська замість «Русский»",
    "slot2": "Українська замість «English UK»",
}
PROFILES = {
    "bmw": {
        "name": "BMW", "folder": "bmw", "size": 3910403, "factory": "3977605546",
        "variants": {
            "slot17": ("text_uk_slot17_multi.db", "662512501"),
            "slot2": ("text_uk_inplace_v3.db", "3696255821"),
        },
        "older": ("708759471", "809060586"),         # our own files of 1.3.6 - 1.6.6: can be updated and taken back
    },
    "bmw_a": {                                                             # 4 tyre pressure messages fewer than "bmw"
        "name": "BMW", "folder": "bmw", "size": 3906901, "factory": "100162018",
        "variants": {
            "slot17": ("text_bmw_100162018_uk_slot17.db", "2250643155"),
            "slot2": ("text_bmw_100162018_uk_slot2.db", "1515105451"),
        },
        "older": (),
    },
    "bmwi": {
        "name": "BMW i", "folder": "bmwi", "size": 3896933, "factory": "2033237895",
        "variants": {
            "slot17": ("text_bmwi_uk_slot17.db", "1257450840"),
            "slot2": ("text_bmwi_uk_slot2.db", "1180402354"),
        },
        "older": ("1523555345", "1714953944"),
    },
}

# "Save to the desktop" only reads, so it takes every brand folder iDrive knows, supported or not.
BRANDS = ("bmw", "bmwi", "mini", "rr")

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


def desktop_dir():
    """The user's desktop, also when OneDrive has moved it."""
    if os.name == "nt":
        buffer = ctypes.create_unicode_buffer(260)
        if ctypes.windll.shell32.SHGetFolderPathW(None, 0x10, None, 0, buffer) == 0 and Path(buffer.value).is_dir():
            return Path(buffer.value)
    return Path.home() / "Desktop"


def paths(profile):
    return folder_paths(PROFILES[profile]["folder"])


def folder_paths(folder):
    relative = "/opt/hmi/data/ro/%s/db/text.db" % folder
    disk = "/fs/sda0" + relative
    return disk, disk + ".orig", "/fs/sda0/repository/istep" + relative


def recognise(folder, value):
    """-> (profile, state) of the database found in this folder; an unknown one gets the folder's first profile."""
    known = [profile for profile, p in PROFILES.items() if p["folder"] == folder]
    for profile in known:
        state = classify(profile, value)
        if state != "other":
            return profile, state
    return known[0], "other"


def classify(profile, value):
    p = PROFILES[profile]
    if value == (p["factory"], p["size"]):
        return "orig"
    for _, checksum in p["variants"].values():
        if value == (checksum, p["size"]):
            return "installed"
    if is_older(profile, value):
        return "installed"
    return "other"


def is_older(profile, value):
    """Ukrainian from an earlier version of the program."""
    p = PROFILES[profile]
    return value in [(checksum, p["size"]) for checksum in p["older"]]


def brand_from_process(line):
    """The database folder iDrive reads, from the HmiMain3D command line, or None when it cannot be told.

    The program takes -brand=bmw|mini|bmwi|rr and falls back to bmw. The NBT may list the options without their
    values, so a bare -brand says nothing."""
    if "HmiMain3D" not in line:
        return None
    if "-brand" not in line:
        return "bmw"
    found = re.search(r"-brand[= ]([a-z]+)", line)
    return found.group(1) if found else None


class ChoiceNeeded(Exception):
    """Several databases on the NBT: the user picks the one to change."""

    def __init__(self, bases):
        super().__init__(T("На NBT кілька баз text.db. Вибери, яку змінювати."))
        self.bases = bases


class TextDbLoc:
    def __init__(self, shell: NbtShell, log, variant="slot17", profile=None):
        self.sh, self.log, self.variant, self.profile = shell, log, variant, profile

    def _checksum(self, path):
        return self.sh.cksum(path).get(path)

    def _scan(self):
        """Every BMW / BMW i database on the disk: [{"profile", "value", "state", "active"}]"""
        bases = []
        for folder in dict.fromkeys(p["folder"] for p in PROFILES.values()):
            disk, _, _ = folder_paths(folder)
            if not self.sh.exists(disk):
                continue
            value = self._checksum(disk)
            if value is None:
                raise FixError("Не вдалося прочитати контрольну суму %s." % disk)
            profile, state = recognise(folder, value)
            self.log("%s: %s · %s" % (PROFILES[profile]["name"], fmt(value), state))
            bases.append({"profile": profile, "value": value, "state": state, "active": False})
        if not any(b["state"] != "other" for b in bases):
            detail = "; ".join("%s (%s)" % (paths(b["profile"])[0], fmt(b["value"])) for b in bases)
            raise FixError("Невідома база. Встановлення заблоковано. " + (detail or "файлів BMW / BMW i не знайдено") +
                           (" " + T("Її можна зберегти кнопкою «Зберегти базу на робочий стіл».") if bases else ""))
        if len(bases) > 1:
            active = self._active_brand()
            for base in bases:
                base["active"] = PROFILES[base["profile"]]["folder"] == active
        return bases

    def _active_brand(self):
        """Only a hint for the user, so a failure here stops nothing."""
        try:
            _, line = self.sh.text("pidin ar | grep HmiMain3D | grep -v grep", quiet=True)
        except Exception:
            return None
        return brand_from_process(line)

    def _detect(self):
        """The database to change: the only one, or the one the user picked."""
        bases = self._scan()
        if self.profile is None:
            if len(bases) > 1:
                raise ChoiceNeeded(bases)
            base = bases[0]
        else:
            base = next((b for b in bases if b["profile"] == self.profile and b["state"] != "other"), None)
            if base is None:
                raise FixError(T("Вибраної бази вже немає або вона невідома. Нічого не змінено."))
            self.log(T("Вибрана база: %s") % paths(self.profile)[0])
        return base["profile"], base["value"], base["state"]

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
            code, _, _ = self.sh.run("cd /; mount -ur /fs/sda0", timeout=30)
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
        bases = self._scan()
        for base in bases:
            base["backup"] = self._backup_state(base["profile"])
        if len(bases) > 1:
            return {"success": True, "state": "several", "bases": bases,
                    "message": T("На NBT кілька баз text.db. Перед записом програма спитає, яку змінювати.")}
        profile, state, backup = bases[0]["profile"], bases[0]["state"], bases[0]["backup"]
        message = "Визначено %s." % PROFILES[profile]["name"]
        if is_older(profile, bases[0]["value"]):
            message += " " + T("Переклад із попередньої версії. Щоб оновити, натисни «ЗАЛИТИ УКРАЇНСЬКУ».")
        return {"success": True, "state": state, "backup": backup, "profile": profile, "message": message}

    def save(self):
        """Copy the databases of this NBT into one zip on the desktop, unknown ones too. Reads only, the NBT disk is not touched.

        The .orig and istep copies are taken as well when they differ from the current file: one of them may be the
        factory database of a car whose text.db was changed before."""
        found, listed = [], []
        for brand in BRANDS:
            for kind, path in zip(("", "_orig", "_istep"), folder_paths(brand)):
                if not self.sh.exists(path):
                    continue
                value = self._checksum(path)
                if value is None:
                    raise FixError("Не вдалося прочитати контрольну суму %s." % path)
                listed.append((path, value))
                if not any(value == v for _, _, v in found):
                    found.append(("text_%s%s_%s.db" % (brand, kind, value[0]), path, value))
        if not found:
            raise FixError(T("На NBT не знайдено жодного text.db."))
        archive = desktop_dir() / ("NBT_text_db_%s.zip" % datetime.now().strftime("%Y%m%d-%H%M%S"))
        files = {"info.txt": "".join("%s  %s\n" % (fmt(value), path) for path, value in listed).encode("utf-8")}
        for name, path, value in found:
            self.log(T("Копіюю %s (%.1f МБ)…") % (path, value[1] / 1e6))
            data = self.sh.read_file(path)
            if (posix_cksum(data), len(data)) != value:
                raise FixError(T("Копія %s не збіглася з файлом на NBT. Спробуй ще раз.") % path)
            files[name] = data
            self.log("✔ %s · %s" % (name, fmt(value)))
        # nothing is on the desktop until every file has come over whole
        archive.parent.mkdir(parents=True, exist_ok=True)
        try:
            with zipfile.ZipFile(archive, "x", zipfile.ZIP_DEFLATED) as z:
                for name, data in files.items():
                    z.writestr(name, data)
            with zipfile.ZipFile(archive) as z:
                whole = {name: z.read(name) for name in z.namelist()} == files
        except zipfile.BadZipFile:
            whole = False
        if not whole:
            raise FixError(T("Копія на ПК не пройшла перевірку: %s") % archive)
        return {"success": True, "state": None, "saved": str(archive),
                "message": T("Збережено баз: %d. Архів на робочому столі: %s") % (len(found), archive.name)}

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
                "message": T("Українська встановлена (%s). З'явиться після перезавантаження NBT.") % T(label)}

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
                "backup": backup, "message": T("Заводську базу повернено. З'явиться після перезавантаження NBT.")}


def run_operation(name, host, port, user, password, log, variant="slot17", profile=None):
    started = time.monotonic()
    shell = None
    try:
        shell = NbtShell(host, port, user, password, log)
        shell.connect()
        result = getattr(TextDbLoc(shell, log, variant, profile), name)()
    except ChoiceNeeded as choice:
        log(str(choice))
        result = {"success": False, "state": None, "message": str(choice), "choose": choice.bases}
    except Exception as exc:
        log("✖ %s" % exc)
        result = {"success": False, "state": None, "message": str(exc), "link": getattr(exc, "link", None)}
    finally:
        if shell is not None:
            try:
                shell.close()
            except Exception:
                pass
    log(T("Час: %.1f с") % (time.monotonic() - started))
    result.update({"operation": name, "host": host, "time": datetime.now().isoformat(timespec="seconds")})
    return result
