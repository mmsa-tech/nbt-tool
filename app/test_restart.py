# SPDX-License-Identifier: GPL-3.0-only
"""Restart after a change, without a car:  .venv\\Scripts\\python.exe -B test_restart.py

The real window with a fake NBT behind it: the xDrive tab talks to a fake shell, the reset goes over a real TCP
connection to a fake ZGW on 127.0.0.1:6801. Checks that nothing stops HmiMain3D, that files are synced before a reset
is offered, and that the reset is sent only after a yes."""
import socket
import struct
import sys
import threading
import time
from pathlib import Path

import mediabt_fix
import nbt_tool
import textdb_loc
import xdrive_mode

FAILED = []
DIALOGS, ANSWER = [], {"yes": True}
COMMANDS = []
RESETS = []


def check(name, good):
    print(("PASS " if good else "FAIL ") + name)
    if not good:
        FAILED.append(name)


def dialog(kind):
    def show(title, body, **kw):
        DIALOGS.append((kind, title, body))
        return ANSWER["yes"] or body.startswith(("Програма", "Видалити"))     # only the reboot is refused
    return show


for kind in ("askokcancel", "showinfo", "showerror"):
    setattr(nbt_tool.messagebox, kind, dialog(kind))


class FakeShell:
    """keeps the plugin folder as a dict; answers only what xDrive install / uninstall ask"""
    files = {}
    IDS = "@@NBTID /var/opt/hmi/data/rw/Plugins/Aacp/Aacp.manifest\n<id>211</id>\n@@NBTID END\n"
    HELPER = ("XD VERSION 1.0\nXD DSC 0F1620\nXD LMV 0F1480\nXD EGS 0F14B0\nXD STATUS Verified\nXD MODE AWD\n")

    def __init__(self, *args):
        pass

    def connect(self):
        pass

    def close(self):
        pass

    def cksum(self, *paths):
        return {p: (xdrive_mode.posix_cksum(self.files[p]), len(self.files[p])) for p in paths if p in self.files}

    def run(self, command, stdin=None, **kw):
        COMMANDS.append(command)
        if command.split()[0].rstrip(";") == "sync":
            return 126, b"", ""                  # a real NBT has no such command
        out = ""
        if command.startswith("cat > "):
            path = command.split()[2]
            self.files[path] = stdin
            out = "%s %d %s\n" % (xdrive_mode.posix_cksum(stdin), len(stdin), path)
        elif command.startswith("cd ") and " mv -f " in command:
            folder = command.split()[1]
            for part in command.split(" && ")[1:]:
                old, new = part.split()[2:]
                self.files[folder + "/" + new] = self.files.pop(folder + "/" + old)
        elif command.startswith("rm -rf "):
            for path in [p for p in self.files if p.startswith(xdrive_mode.PLUGIN_DIR)]:
                del self.files[path]
        elif command.startswith("ls " + xdrive_mode.PLUGIN_DIR):
            out = "\n".join(p.split("/")[-1] for p in self.files if p.startswith(xdrive_mode.PLUGIN_DIR)) + "\n---\n"
        elif command.endswith(" check"):
            out = self.HELPER
        elif command.startswith("for f in "):
            out = self.IDS
        return 0, out.encode(), b""


def fake_zgw():
    server = socket.socket()
    server.bind(("127.0.0.1", 6801))
    server.listen(2)

    def serve():
        while True:
            try:
                conn, _ = server.accept()
            except OSError:
                return
            data = conn.recv(100)
            if len(data) >= 10:
                RESETS.append(data[6:])
                conn.sendall(struct.pack(">IH", 4, 1) + bytes((0x63, 0xF4, 0x51, data[9])))
    threading.Thread(target=serve, daemon=True).start()
    return server


def settle(app, seconds=15):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        app.root.update()
        if not app.busy and app.events.empty():
            return
        time.sleep(0.02)
    raise SystemExit("the window is still busy after %d s" % seconds)


def main():
    here = Path(__file__).resolve().parent
    sources = "".join((here / n).read_text(encoding="utf-8") for n in ("nbt_tool.py", "textdb_loc.py", "xdrive_mode.py"))
    check("no slay of HmiMain3D in the sources", "slay" not in sources and "restart_hmi" not in sources)
    check("textdb has no HMI restart", not hasattr(textdb_loc.TextDbLoc, "restart_hmi"))
    for key in ("Перезавантажити NBT (ENET)", "NBT не перезавантажено", "Видалити плагін xDrive mode з NBT?"):
        check("English text: " + key, key in nbt_tool.T.__globals__["EN"])

    xdrive_mode.NbtShell = FakeShell
    mediabt_fix.DISK_WAIT = 0
    waits = []
    real_wait = xdrive_mode.wait_for_disk
    xdrive_mode.wait_for_disk = lambda log: (waits.append(len(COMMANDS)), real_wait(log))
    root = nbt_tool.ctk.CTk()
    root.withdraw()
    app = nbt_tool.NbtToolWindow(root)
    app.values["gateway"].set("127.0.0.1")
    server = fake_zgw()

    app.start_xd("install")
    settle(app)
    check("install: plugin files in place", all(xdrive_mode.PLUGIN_DIR + "/" + n in FakeShell.files
                                                for n in xdrive_mode.PLUGIN_FILES))
    moved = [i for i, c in enumerate(COMMANDS) if " mv -f " in c]
    check("install: waits for the disk after the files are in place", bool(moved and waits and waits[-1] > moved[-1]))
    check("install: reboot offered once, says that SSH closes", sum(nbt_tool.REBOOT_NOTE in d[2] for d in DIALOGS) == 1)
    check("install: yes sends one 11 01 to the NBT", RESETS == [bytes((0xF4, 0x63, 0x11, 0x01))])

    def log_text():
        return "\n".join(app.lines)
    check("install: ids listed, no clash", "211" in log_text() and "Aacp" in log_text() and "⚠ Номер" not in log_text())
    ids, FakeShell.IDS = FakeShell.IDS, FakeShell.IDS.replace("211", "500")
    ANSWER["yes"] = False
    app.start_xd("install")
    settle(app)
    check("install: a taken id warns and goes on", "⚠ Номер 500" in log_text() and app.result["success"])
    FakeShell.IDS = ids
    del waits[1:]

    app.start_xd("uninstall")
    settle(app)
    check("uninstall: files gone, disk waited for", not any(p.startswith(xdrive_mode.PLUGIN_DIR) for p in FakeShell.files)
          and len(waits) == 2)
    check("uninstall: no sends no reset", len(RESETS) == 1)

    ANSWER["yes"] = True
    app.start_xd("install")
    settle(app)
    del RESETS[1:]
    awd = FakeShell.HELPER
    FakeShell.HELPER = awd.replace("MODE AWD", "MODE unknown\nXD DBE1 00\nXD QUALIFIER 60")
    app.start_xd("uninstall")
    settle(app)
    check("uninstall with DSC 00 and the engine off: refused, files stay", app.result["success"] is False
          and "xDrive ON" in app.result["message"] and xdrive_mode.PLUGIN_DIR + "/nbt_xdrive" in FakeShell.files)
    FakeShell.HELPER = awd
    for operation, state in (("install", "installed"), ("revert", "orig")):
        app.finish_loc(operation, {"success": True, "restart": True, "state": state, "profile": "bmw",
                                   "backup": "ok", "message": "text.db " + operation})
        settle(app)
    check("text.db install and revert: reset after a yes", len(RESETS) == 3)
    app.finish_fix("install", {"success": True, "restart": True, "state": "patched", "message": "fix"})
    settle(app)
    app.finish_apps("install", {"success": True, "restart": True, "message": "apps"})
    settle(app)
    check("Apple Music FIX and the apps offer the reset too", len(RESETS) == 5)
    del RESETS[3:]
    app.finish_loc("check", {"success": True, "state": "orig", "profile": "bmw", "message": "check"})
    app.finish_loc("install", {"success": False, "restart": True, "message": "failed"})
    settle(app)
    check("no reset after a check or a failure", len(RESETS) == 3)

    server.close()
    DIALOGS.clear()
    app.start_reboot(confirmed=True)
    settle(app)
    check("reset impossible: a window says so", [d[1] for d in DIALOGS] == [nbt_tool.T("Не знайдено автомобіль")])
    check("no sync: the NBT has none", not any("sync" in c for c in COMMANDS)
          and not any('"sync' in (here / n).read_text(encoding="utf-8") for n in ("mediabt_fix.py", "textdb_loc.py")))
    check("nothing sent to the NBT stops a process", not any("slay" in c or "shutdown" in c for c in COMMANDS))
    app.close()
    print("%d failed" % len(FAILED))
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
