# SPDX-License-Identifier: GPL-3.0-only
"""The program's own pop-up windows, on a real screen:  .venv\\Scripts\\python.exe -B test_dialogs.py

Real windows and keys; the car is absent (127.0.0.x), nothing leaves this PC."""
import json
import os
import socket
import sys
import tempfile
import threading
import time

os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="nbt-dialog-test-")
import nbt_dialog
import nbt_i18n
import nbt_tool

FAILED = []


def check(name, good):
    print(("PASS " if good else "FAIL ") + name)
    if not good:
        FAILED.append(name)


def answer(show, act):
    """open a window, act on it from the event loop, -> what it returned"""
    seen = {}

    def go():
        seen["window"] = nbt_dialog._open[-1]
        act(nbt_dialog._open[-1])
    root.after(250, go)
    guard = root.after(6000, lambda: nbt_dialog._open and (FAILED.append("stuck"), nbt_dialog.dismiss()))
    result = show()
    root.after_cancel(guard)
    return result


def texts(widget):
    out = []
    for child in widget.winfo_children():
        if isinstance(child, (nbt_tool.ctk.CTkLabel, nbt_tool.ctk.CTkButton)):
            out.append(child.cget("text"))
        else:
            out += texts(child)
    return out


def key(name):
    return lambda d: d.top.event_generate(name)


root = nbt_tool.ctk.CTk()
app = nbt_tool.NbtToolWindow(root, ui_language="uk")
app._later = lambda *a: None
root.update()
box = nbt_dialog


def ask(**kw):
    return box.askokcancel("Питання", "Текст", parent=root, **kw)


check("Enter is yes", answer(ask, key("<Return>")) is True)
check("Esc is no", answer(ask, key("<Escape>")) is False)
check("a click on the button is yes", answer(ask, lambda d: d.yes.invoke()) is True)
check("a click on the other one is no", answer(ask, lambda d: d.no.invoke()) is False)


def careful(d):
    d.top.event_generate("<Return>")
    root.after(200, lambda: d.close("still open"))


check("Enter does nothing in a dangerous question", answer(lambda: ask(danger=True), careful) == "still open")
check("the program's X answers no and leaves the program open",
      answer(ask, lambda d: app.close()) is False and root.winfo_exists())
place = {}


def look(d):
    root.geometry("+40+30")
    root.update()
    place["ok"] = (d.shade.winfo_rootx(), d.shade.winfo_width()) == (root.winfo_rootx(), root.winfo_width()) \
        and root.winfo_rootx() < d.top.winfo_rootx() < root.winfo_rootx() + root.winfo_width() \
        and d.top.grab_status() == "local"
    d.close()


answer(ask, look)
check("over the program, moves with it, keeps the rest blocked", place["ok"])
check("nothing is left behind", not nbt_dialog._open and root.grab_current() is None)

# --- every tab has the red reboot button, the lowest one on the page
for page, title in zip(app.tabs.pages, app.tab_keys):
    app.tabs.select(app.tabs.pages.index(page))
    root.update()
    found = []

    def walk(widget):
        for child in widget.winfo_children():
            if isinstance(child, nbt_tool.Button):
                found.append(child)
            walk(child)
    walk(page)
    lowest = max(found, key=lambda b: b.winfo_rooty())
    check("%s: red reboot button at the bottom, the page fits (%d of %d)" % (title, page.winfo_reqheight(), page.winfo_height()),
          lowest.cget("text") == "ПЕРЕЗАВАНТАЖИТИ NBT" and lowest.cget("text_color") == nbt_tool.DANGER_TXT
          and page.winfo_reqheight() <= max(page.winfo_height(), 796 * app.scale))

# --- what is wrong with the link
server = socket.socket()
server.bind(("127.0.0.4", 6801))
server.listen(5)
link = nbt_tool.link_problem
check("port 22 refuses: SSH is closed", link("ssh_closed", "127.0.0.4", False) == "ssh_closed")
check("no answer, the gateway answers: the NBT is silent", link("no_answer", "127.0.0.4", False) == "silent")
check("no answer, no gateway: no car", link("no_answer", "127.0.0.6", False) == "no_car")
STATE = {}


def relay():
    info = socket.socket()
    info.bind(("127.0.0.4", nbt_tool.vpn_link.INFO_PORT))
    info.listen(5)
    while True:
        client = info.accept()[0]
        client.sendall(json.dumps(dict({"app": "x", "protocol": 1, "access": "allowed", "hsfz": True}, **STATE)).encode() + b"\n")
        client.close()


threading.Thread(target=relay, daemon=True).start()
time.sleep(0.2)
for state, want in (("closed", "ssh_closed"), ("unreachable", "silent"), ("open", None)):
    STATE["ssh"] = state
    check("over VPN, port 22 is %s: %s" % (state, want), link("lost", "127.0.0.4", True) == want)
check("over VPN, nobody answers", link("lost", "127.0.0.6", True) == "no_vpn")

# --- pressed for real: SSH refuses on 127.0.0.4 (nothing listens on port 22 there)
app.values["gateway"].set("127.0.0.4")
app.values["hu_ip"].set("127.0.0.4")
shown = []
real = box.Dialog.show
box.Dialog.show = lambda self: (shown.append(texts(self.top)), self.shade.destroy(), self.close(True)) and True
for index, start in ((1, lambda: app.start_fix("check")), (2, lambda: app.start_loc("check")),
                     (3, lambda: app.start_xd("detect")), (4, lambda: app.start_apps("status"))):
    app.tabs.select(index)
    shown.clear()
    start()
    end = time.monotonic() + 20
    while (app.busy or not shown) and time.monotonic() < end:
        root.update()
        time.sleep(0.01)
    if len(shown) != 1:
        print("    ", shown, app.lines[-3:])
    check("%s with SSH closed: one window, leads to the SSH tab" % app.tab_keys[index],
          len(shown) == 1 and shown[0][0] == "SSH закритий" and app.tabs.select() == 0)
box.Dialog.show = real
for title, text in nbt_tool.LINK_WINDOWS.values():
    check("English: " + title, title in nbt_i18n.EN and text in nbt_i18n.EN)
app.close()
print("%d failed" % len(FAILED))
sys.exit(1 if FAILED else 0)
