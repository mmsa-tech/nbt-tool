# SPDX-License-Identifier: GPL-3.0-only
"""
The ids of the iDrive plugins on an NBT: which are taken, by whom, and which are free.

The id is <pluginAppConnector><id> in a plugin's manifest. For normal plugins iDrive does not use it (seen in
HmiMain3D's code and in the emulator: equal ids and ids up to 999999 all load), so a double id is a warning, not a
fault. MMSA TECH's own plugins are numbered from 500 up; most others known use 211-228.
Only reads the manifests, nothing is written.
"""
import re

from nbt_i18n import T

PLUGINS = "/var/opt/hmi/data/rw/Plugins"
STOCK = ("/opt/hmi/data/ro/Plugins", "/opt/hmi/data/ro/app/hmisettings/Plugins")
FIRST_OWN = 500
OWN = {"NbtXdMode": 500, "FaultCodes": 501, "ClusterTemps": 502}
MARK = "@@NBTID "


def script(plugins=PLUGINS, stock=STOCK):
    # cat, not grep -o: the NBT's grep lacks many options
    folders = " ".join("%s/*/*.manifest" % d for d in (plugins,) + tuple(stock))
    return ("for f in %s; do if [ -f \"$f\" ]; then echo \"%s$f\"; cat \"$f\"; echo; fi; done; echo '%sEND'"
            % (folders, MARK, MARK))


def parse(text, plugins=PLUGINS):
    """[(id or None, folder, stock)] sorted by id; None when the listing is cut short (nothing can be said then)"""
    blocks = text.replace("\r", "").split(MARK)[1:]
    if not blocks or blocks[-1].strip() != "END":
        return None
    found = []
    for block in blocks[:-1]:
        path, _, body = block.partition("\n")
        body = re.sub(r"<!--.*?-->", "", body, flags=re.S)
        connector = re.search(r"<pluginAppConnector\b.*?</pluginAppConnector>", body, re.S)
        number = re.search(r"<id>\s*(\d+)\s*</id>", connector.group(0) if connector else body)
        found.append((int(number.group(1)) if number else None, path.strip().split("/")[-2],
                      not path.strip().startswith(plugins + "/")))
    return sorted(found, key=lambda item: (item[0] is None, item[0] or 0, item[1]))


def read(sh, plugins=PLUGINS, stock=STOCK):
    code, out, _ = sh.run(script(plugins, stock), quiet=True, timeout=60)
    return parse(out.decode("utf-8", "replace"), plugins)


def users(found, number, plugin):
    """the other plugins that have this id"""
    return [folder for etch, folder, _ in found or () if etch == number and folder != plugin]


def free(found, count=5):
    # the ids of our own plugins stay reserved for them, installed or not
    taken = {etch for etch, _, _ in found or ()} | set(OWN.values())
    numbers, n = [], FIRST_OWN
    while len(numbers) < count:
        if n not in taken:
            numbers.append(n)
        n += 1
    return numbers


def show(found, log):
    """the list in the log; returns one line for the window"""
    if found is None:
        text = T("Не вдалося прочитати номери плагінів на NBT.")
        log("⚠ " + text)
        return text
    log(T("Номери плагінів на NBT:"))
    if not found:
        log(T("  плагінів немає"))
    for etch, folder, stock in found:
        note = T(" (штатний BMW)") if stock else ""
        log("  %-6s %s%s" % (T("немає") if etch is None else etch, folder, note))
    numbers = [etch for etch, _, _ in found if etch is not None]
    for etch in sorted({n for n in numbers if numbers.count(n) > 1}):
        log(T("  Номер %d мають одразу: %s. NBT це не заважає.")
            % (etch, ", ".join(folder for n, folder, _ in found if n == etch)))
    spare = ", ".join(str(n) for n in free(found))
    log(T("Вільні номери для нових додатків: %s і далі.") % spare)
    taken = ", ".join(str(n) for n in sorted(set(numbers))) or T("немає")
    return T("Зайняті номери: %s. Вільні: %s і далі.") % (taken, spare)
