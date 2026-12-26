# SPDX-License-Identifier: GPL-3.0-only
"""Ukrainian language with one and with several text.db, without a car:  .venv\\Scripts\\python.exe -B test_textdb.py

The real window and the real pop-up windows with a fake NBT disk behind them. The factory BMW file comes from
localization/factory; the other factory files are optional: NBT_TEST_BMWI_DB=<factory BMW i text.db>."""
import os
import re
import sys
import tempfile
import time
import zipfile
from pathlib import Path

os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="nbt-textdb-test-")
import nbt_dialog
import nbt_i18n
import nbt_tool
import textdb_loc

FAILED = []
BMW, BMWI = (textdb_loc.paths(p)[0] for p in ("bmw", "bmwi"))
UK = {p: textdb_loc.load_variant("slot17", p)[0] for p in ("bmw", "bmwi")}
FACTORY = {"bmw": next((Path(__file__).resolve().parent.parent / "localization" / "factory").rglob("text.db")).read_bytes()}
if os.environ.get("NBT_TEST_BMWI_DB"):
    FACTORY["bmwi"] = Path(os.environ["NBT_TEST_BMWI_DB"]).read_bytes()
else:                                            # the checksum of the factory file is all the program looks at
    FACTORY["bmwi"] = bytes(textdb_loc.PROFILES["bmwi"]["size"])
    textdb_loc.PROFILES["bmwi"].update(factory=textdb_loc.posix_cksum(FACTORY["bmwi"]))
# the other BMW version is not in the repo: NBT_TEST_BMW_A_DB=<its factory file>, or a stand-in with its own checksum
SECOND = textdb_loc.PROFILES["bmw_a"]
if os.environ.get("NBT_TEST_BMW_A_DB"):
    FACTORY_A = Path(os.environ["NBT_TEST_BMW_A_DB"]).read_bytes()
else:
    FACTORY_A = bytes(SECOND["size"])
    SECOND.update(factory=textdb_loc.posix_cksum(FACTORY_A))
HMI = "159793 /opt/hmi/bin/zipped/HmiMain3D -c -ro -rw -sp -vp -cp -iba1 -iba2 -h -z"


def check(name, good):
    print(("PASS " if good else "FAIL ") + name)
    if not good:
        FAILED.append(name)


class FakeNbt:
    files, commands, hmi = {}, [], HMI

    def __init__(self, host, *args):
        self.host = host

    def connect(self):
        pass

    close = connect

    def exists(self, path):
        return path in self.files

    def cksum(self, *paths):
        return {p: (textdb_loc.posix_cksum(self.files[p]), len(self.files[p])) for p in paths if p in self.files}

    def read_file(self, path):
        return self.files[path]

    def text(self, command, stdin=None, **kw):
        self.commands.append(command)
        if command.startswith("pidin"):
            return 0, self.hmi
        path = command.split()[2]
        self.files[path] = stdin
        return 0, "%s %d %s\n" % (textdb_loc.posix_cksum(stdin), len(stdin), path)

    def run(self, command, **kw):
        self.commands.append(command)
        words = command.split()
        if words[0] == "cp":
            self.files[words[2]] = self.files[words[1]]
        elif words[0] == "mv":
            self.files[words[3]] = self.files.pop(words[2])
        elif words[0] == "rm":
            self.files.pop(words[2], None)
        return 0, b"", ""


textdb_loc.NbtShell = FakeNbt
root = nbt_tool.ctk.CTk()
app = nbt_tool.NbtToolWindow(root, ui_language="uk")
app._offer_reboot = lambda result: None
app.values["gateway"].set("127.0.0.1")
app.tabs.select(2)
root.update()
SHOWN = []
REAL = nbt_dialog.Dialog.show


def disk(**bases):
    FakeNbt.files = {textdb_loc.folder_paths(p)[0]: data for p, data in bases.items()}
    FakeNbt.commands = []


def press(operation, act=None):
    """a click on the button: "yes" to the usual question, act(window) in the choice window"""
    SHOWN.clear()

    def show(self):
        SHOWN.append(self)
        root.after(150, (lambda: act(self)) if self.options else lambda: self.close(True))
        guard = root.after(8000, lambda: (FAILED.append("a window is stuck"), self.close()))
        answer = REAL(self)
        root.after_cancel(guard)
        return answer
    nbt_dialog.Dialog.show = show
    app.start_loc(operation)
    end = time.monotonic() + 30
    while (app.busy or not app.events.empty()) and time.monotonic() < end:
        root.update()
        time.sleep(0.01)
    return app.result


def pick(profile):
    def act(window):
        STATE["yes_before"] = window.yes.cget("state")
        STATE["labels"] = {k: b.cget("text") for k, b in window.options.items()}
        STATE["enabled"] = {k: b.cget("state") for k, b in window.options.items()}
        window.top.event_generate("<Return>")    # nothing is picked: Enter must not answer
        root.update()
        STATE["open"] = bool(window.top.winfo_exists())
        window.options[profile].invoke()
        window.yes.invoke()
    return act


STATE = {}
choices = lambda: sum(bool(w.options) for w in SHOWN)
writes = lambda: [c for c in FakeNbt.commands if re.match(r"mv|cp|mount -uw|cat >", c)]

disk(bmw=FACTORY["bmw"])
result = press("install")
check("one database: installed without a choice", result["success"] and choices() == 0 and FakeNbt.files[BMW] == UK["bmw"])

# the second BMW version lies in the same folder; the checksum tells them apart
disk(bmw=FACTORY_A)
result = press("check")
check("second BMW database: known, factory", result["success"] and (result["profile"], result["state"]) == ("bmw_a", "orig"))
for variant in ("slot2", "slot17"):
    app.loc_variant.set(variant)
    result = press("install")
    check("  %s: gets its own Ukrainian, not the other one's" % variant, result["success"] and choices() == 0
          and FakeNbt.files[BMW] == textdb_loc.load_variant(variant, "bmw_a")[0] and len(FakeNbt.files[BMW]) == 3906901)
check("  its factory copy is kept", FakeNbt.files[BMW + ".orig"] == FACTORY_A)
FakeNbt.files[BMW + ".orig"] = FACTORY["bmw"]
result = press("revert")
check("  the factory copy of the other version is refused", not result["success"]
      and FakeNbt.files[BMW] == textdb_loc.load_variant("slot17", "bmw_a")[0])
FakeNbt.files[BMW + ".orig"] = FACTORY_A
result = press("revert")
check("  back to factory", result["success"] and FakeNbt.files[BMW] == FACTORY_A)
disk(bmw=FACTORY_A, bmwi=FACTORY["bmwi"])
result = press("install", pick("bmw_a"))
check("  beside a BMW i one: asked, only it is changed", result["success"] and choices() == 1
      and "ro/bmw/db" in STATE["labels"]["bmw_a"] and "ймовірно" in STATE["labels"]["bmw_a"]
      and FakeNbt.files[BMW] == textdb_loc.load_variant("slot17", "bmw_a")[0] and FakeNbt.files[BMWI] == FACTORY["bmwi"])

# Ukrainian of an earlier version on the NBT. Its file is not in the program any more: the checksum stands for it
for profile in ("bmw", "bmwi"):
    path, old = textdb_loc.paths(profile)[0], bytes([7]) * textdb_loc.PROFILES[profile]["size"]
    known = textdb_loc.PROFILES[profile]["older"]
    textdb_loc.PROFILES[profile]["older"] = known + (textdb_loc.posix_cksum(old),)
    disk(**{profile: old})
    result = press("check")
    check("%s: earlier Ukrainian is known, an update is offered" % profile, result["success"]
          and result["state"] == "installed" and "попередньої версії" in app.loc_message.get())
    result = press("install")
    check("  without a factory copy it is not touched", not result["success"] and FakeNbt.files[path] == old)
    FakeNbt.files[path + ".orig"] = FACTORY[profile]
    result = press("install")
    check("  updated, the factory copy stays", result["success"] and FakeNbt.files[path] == UK[profile]
          and FakeNbt.files[path + ".orig"] == FACTORY[profile])
    disk(**{profile: old})
    FakeNbt.files[path + ".orig"] = FACTORY[profile]
    result = press("revert")
    check("  or taken back to factory", result["success"] and FakeNbt.files[path] == FACTORY[profile])
    textdb_loc.PROFILES[profile]["older"] = known

for profile, other in (("bmw", "bmwi"), ("bmwi", "bmw")):
    path, rest = textdb_loc.paths(profile)[0], textdb_loc.paths(other)[0]
    disk(**FACTORY)
    result = press("install", pick(profile))
    check("two databases, %s picked: only it is changed" % profile, result["success"] and choices() == 1
          and FakeNbt.files[path] == UK[profile] and FakeNbt.files[rest] == FACTORY[other]
          and not any(rest in c for c in writes()))
    check("  the factory copy is kept on the NBT and the PC", FakeNbt.files[path + ".orig"] == FACTORY[profile]
          and any(f.read_bytes() == FACTORY[profile] for f in textdb_loc.textdb_backup_dir().glob("*_%s_*" % profile)))
    check("  nothing picked in advance, Enter waits", STATE["yes_before"] == "disabled" and STATE["open"])
    check("  the hint is on bmw only", "ймовірно" in STATE["labels"]["bmw"] and "ймовірно" not in STATE["labels"]["bmwi"])
    result = press("check")
    check("  check shows both", result["success"] and result["state"] == "several" and choices() == 0
          and "ro/bmw/" in app.loc_message.get() and "ro/bmwi/" in app.loc_message.get())
    result = press("revert", pick(profile))
    check("  back to factory", result["success"] and FakeNbt.files[path] == FACTORY[profile]
          and FakeNbt.files[rest] == FACTORY[other])

disk(**FACTORY)
press("install", lambda window: window.close())
check("cancelled: nothing written", not writes() and FakeNbt.files == {BMW: FACTORY["bmw"], BMWI: FACTORY["bmwi"]}
      and not app.busy and "Нічого не змінено" in app.loc_message.get())

disk(bmw=FACTORY["bmw"], bmwi=b"someone else's")
result = press("install", pick("bmw"))
check("an unknown one is shown, cannot be picked, does not stop the known one", result["success"]
      and STATE["enabled"] == {"bmw": "normal", "bmwi": "disabled"} and FakeNbt.files[BMWI] == b"someone else's")
disk(bmw=b"a", bmwi=b"b")
result = press("install")
check("only unknown ones: refused, nothing written", not result["success"] and choices() == 0 and not writes())
disk(bmw=FACTORY["bmw"], bmwi=b"x")
loc = textdb_loc.TextDbLoc(FakeNbt("x"), lambda line: None, profile="bmwi")
try:
    loc.install()
    refused = False
except textdb_loc.FixError:
    refused = True
check("an unknown database is refused by the engine too", refused and not writes())

# --- save to the desktop -------------------------------------------------------------------------------
DESK = Path(tempfile.mkdtemp(prefix="nbt-desktop-test-"))
check("the real desktop is found", textdb_loc.desktop_dir().is_dir())
textdb_loc.desktop_dir = lambda: DESK


def save():
    before = set(DESK.iterdir())
    result = press("save")
    new = [d for d in DESK.iterdir() if d not in before]
    STATE["on the desktop"] = [d.name for d in new]
    return result, {n: z.read(n) for d in new for z in [zipfile.ZipFile(d)] for n in z.namelist()}


odd = b"another version" * 1000
disk(bmw=odd)
app.loc_state.put("Заводський (сток)")
kept = dict(FakeNbt.files)
result, files = save()
name = "text_bmw_%s.db" % textdb_loc.posix_cksum(odd)
check("save: an unknown database is copied whole, without a question", result["success"] and not SHOWN
      and files.get(name) == odd and set(files) == {name, "info.txt"})
check("  the NBT is only read, the state line stays", FakeNbt.files == kept and not FakeNbt.commands
      and app.loc_state.key == "Заводський (сток)" and not app.busy)
check("  one zip, no folder", len(STATE["on the desktop"]) == 1 and re.fullmatch(r"NBT_text_db_\d{8}-\d{6}\.zip", STATE["on the desktop"][0]))
check("  info.txt has the path and the sum", BMW.encode() in files["info.txt"])
time.sleep(1.1)                                  # the folder's name has seconds
disk(bmw=odd, mini=b"mini")
FakeNbt.files[BMW + ".orig"] = odd
FakeNbt.files[textdb_loc.paths("bmw")[2]] = FACTORY["bmw"]
result, files = save()
check("save: the differing istep copy and MINI too, an equal .orig once", result["success"] and len(files) == 4
      and files.get("text_bmw_istep_3977605546.db") == FACTORY["bmw"] and b"mini" in files.values())
time.sleep(1.1)
FakeNbt.read_file, real_read = (lambda self, path: self.files[path][:-1]), FakeNbt.read_file
result, files = save()
FakeNbt.read_file = real_read
check("save: a cut transfer is refused and leaves nothing on the desktop", not result["success"] and not STATE["on the desktop"])
disk()
result, files = save()
check("save: nothing on the NBT", not result["success"] and not files)
disk(bmw=odd)
result = press("install")
check("the refusal names the button", "Зберегти базу" in result["message"] and not writes())

brand = textdb_loc.brand_from_process
check("brand: none given is bmw, a value is read, a bare option or no process says nothing",
      (brand(HMI), brand(HMI + " -brand=bmwi"), brand(HMI + " -brand -h"), brand("")) == ("bmw", "bmwi", None, None))
source = (Path(__file__).resolve().parent / "textdb_loc.py").read_text(encoding="utf-8")
source += nbt_tool.Path(nbt_tool.__file__).read_text(encoding="utf-8").split("def _base_line")[1].split("# ---- tab 4")[0]
for text in ("Яку базу змінити?", "На NBT кілька баз", "Базу не вибрано. Нічого не змінено.", "заводська", "українська",
             "невідома, змінювати не можна", "iDrive, ймовірно, читає цю", "Вибрана база: %s", "Копіюю %s (%.1f МБ)…",
             "Переклад із попередньої версії. Щоб оновити, натисни «ЗАЛИТИ УКРАЇНСЬКУ».",
             "Збережено баз: %d. Архів на робочому столі: %s", "На NBT не знайдено жодного text.db."):
    check("English: " + text, text in nbt_i18n.EN and text in source)
app.close()
print("%d failed" % len(FAILED))
sys.exit(1 if FAILED else 0)
