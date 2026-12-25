# SPDX-License-Identifier: GPL-3.0-only
"""Ctrl+V / C / X / A in every input field with the English and the Ukrainian keyboard layout (Windows only):
.venv\\Scripts\\python.exe -B test_fields.py

The key presses go to a real window. The clipboard of the user is not touched: each action is only counted."""
import ctypes
import sys

import nbt_tool

FAILED = []
KEYS = {"<<Paste>>": 86, "<<Copy>>": 67, "<<Cut>>": 88, "<<SelectAll>>": 65}
user32 = ctypes.windll.user32
user32.ActivateKeyboardLayout.restype = user32.GetKeyboardLayout.restype = ctypes.c_void_p
user32.ActivateKeyboardLayout.argtypes = (ctypes.c_void_p, ctypes.c_uint)
installed = (ctypes.c_void_p * 32)()
layouts = {(h or 0) & 0xFFFF: h for h in installed[:user32.GetKeyboardLayoutList(32, installed)]}


def check(name, good):
    print(("PASS " if good else "FAIL ") + name)
    if not good:
        FAILED.append(name)


def fields(widget):
    for child in widget.winfo_children():
        if child.winfo_class() == "Entry":
            yield child
        yield from fields(child)


root = nbt_tool.ctk.CTk()
app = nbt_tool.NbtToolWindow(root, ui_language="uk")
root.update()
entries, seen = list(fields(root)), []


def front(entry):
    """a field on another tab gets no keys until its tab is shown"""
    for index, page in enumerate(app.tabs.pages):
        if str(entry).startswith(str(page) + ".") and app.tabs.select() != index:
            app.tabs.select(index)
    root.update()


for entry in entries:
    for action in KEYS:
        entry.bind(action, lambda ev, a=action: (seen.append((ev.widget, a)), "break")[1])
check("the window has its fields (%d)" % len(entries), len(entries) >= 5)
before = user32.GetKeyboardLayout(0)
for language, name in ((0x409, "English"), (0x422, "Ukrainian")):
    if language not in layouts:
        print("SKIP %s: this layout is not installed" % name)
        continue
    user32.ActivateKeyboardLayout(layouts[language], 0)
    root.update()
    symbols = []
    bad = []
    for entry in entries:
        front(entry)
        entry.focus_force()
        root.update()
        entry.bind("<Key>", lambda ev: symbols.append(ev.keysym))
        for action, code in KEYS.items():
            seen.clear()
            entry.event_generate("<KeyPress>", keycode=code, state=4)
            root.update()
            if seen != [(entry, action)]:
                bad.append((str(entry)[-30:], action, len(seen)))
    print("     %s: keys arrive as %s" % (name, sorted(set(symbols))))
    check("%s layout: each key acts exactly once in every field %s" % (name, bad[:3] or ""), not bad)
# real text, still in the last layout; the clipboard is replaced inside this process only
root.tk.eval("proc ::tk::GetSelection {w {sel PRIMARY}} {return 10.20.30.40}")
app.values["hu_ip"].set("old")
for entry in entries:
    entry.unbind("<<Paste>>")
    entry.unbind("<<SelectAll>>")
    front(entry)
    entry.focus_force()
    for code in (KEYS["<<SelectAll>>"], KEYS["<<Paste>>"]):
        entry.event_generate("<KeyPress>", keycode=code, state=4)
    root.update()
check("the pasted text replaces the old one, once, in every field", all(x.get() == "10.20.30.40" for x in entries))
user32.ActivateKeyboardLayout(before, 0)
seen.clear()
entries[0].event_generate("<KeyPress>", keycode=66, state=4)
root.update()
check("another Ctrl key does nothing", not seen)
app.close()
print("%d failed" % len(FAILED))
sys.exit(1 if FAILED else 0)
