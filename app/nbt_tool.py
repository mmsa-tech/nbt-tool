# SPDX-License-Identifier: GPL-3.0-only
"""NBT tool by MMSA TECH — iDrive-style UI (CustomTkinter).

Menu "SSH доступ / NBT": open SSH on the original BMW NBT over ENET (runs the nbt_ssh_open engine).
Menu "iPhone · Apple Music": the iofs-mediabt fix over SSH (mediabt_fix).
Menu "Українська мова": Ukrainian text.db (textdb_loc).  Menu "xDrive mode": xdrive_mode.
Menu "Додатки": iDrive apps, now Fault memory (from myNBT-iD4-Apps by Kamil Bugla) (apps_mode).
No network actions occur on startup.
"""
import contextlib
import json
import os
import queue
import re
import socket
import subprocess
import sys
import tempfile
import threading
import time
import tkinter as tk
from tkinter import font as tkfont
from datetime import datetime
from pathlib import Path
from tkinter import filedialog

if __name__ == "__main__" and len(sys.argv) >= 3 and sys.argv[1] == "--nbt-worker":
    # Child process for tab-1 actions: run the engine straight away, before any GUI import
    # (customtkinter, fonts, ...), so every click starts faster. Same behaviour as worker_entry() below.
    import traceback
    import nbt_net as _net
    with open(sys.argv[2], "w", encoding="utf-8", buffering=1) as _stream, \
            contextlib.redirect_stdout(_stream), contextlib.redirect_stderr(_stream):
        try:
            import nbt_ssh_open as _engine
            _net.install(_engine)                  # gateway discovery over every adapter
            _code = _engine.main(sys.argv[3:])
        except Exception:
            traceback.print_exc()
            _code = 2
    sys.exit(_code if isinstance(_code, int) else 0)

import customtkinter as ctk

from nbt_ssh_open import ipv4, positive_float, main as run_cli
from nbt_i18n import T, language, set_language, load_language, save_language
import mediabt_fix
import nbt_dialog as messagebox
import nbt_net
import textdb_loc
import xdrive_mode
import apps_mode
import enet_diag
import vpn_link

VERSION = "1.6.8"
HERE = Path(globals().get("__file__") or sys.executable).resolve().parent

ACTIONS = {
    "discover": ("Пошук шлюзу ENET", "--discover"),
    "check": ("Перевірка NBT", "--check"),
    "probe": ("Перевірка SSH на порту 22", "--probe-only"),
    "open": ("Відкриття SSH", "--open"),
}
FIX_ACTIONS = {
    "install": "Встановлення Apple Music FIX",
    "check": "Перевірка стану Apple Music FIX",
    "ram_test": "Встановлення Apple Music FIX у RAM",
    "media": "Що підключено",
    "revert": "Відкат Apple Music FIX",
}
XD_ACTIONS = {
    "detect": "Визначення машини",
    "rwd": "xDrive OFF (RWD)",
    "awd": "xDrive ON (AWD)",
    "install": "Встановлення xDrive mode",
    "uninstall": "Видалення xDrive mode",
    "log": "Лог плагіна",
}
APPS_ACTIONS = {
    "status": "Стан додатків",
    "ids": "Номери плагінів",
    "install": "Встановлення додатків",
    "uninstall": "Видалення додатків",
    "logs": "Журнали додатків",
}
VPN_ERRORS = {
    "busy": "До машини вже підключений інший ПК. Закрий там програму діагностики, зачекай 10 с і спробуй ще раз.",
    "protocol": "Програма e.d.s://remote іншої версії, вони не сумісні. Онови обидві.",
    "no_bmw": "e.d.s://remote не бачить BMW F-серії. Перевір кабель і запалювання біля машини.",
    "no_ssh": "e.d.s://remote не знає IP магнітоли, тому порт 22 не передається. Зупини там прокид портів, натисни "
              "«Знайти автомобіль» і запусти його знову.",
    "mismatch": "e.d.s://remote веде не на ту магнітолу. Зупини там прокид портів, впиши IP магнітоли %s і запусти "
                "знову.",
}
LOC_ACTIONS = {
    "install": "Встановлення української",
    "check": "Перевірка локалізації",
    "revert": "Повернення заводського text.db",
    "save": "Збереження бази на робочий стіл",
}

# ---- iDrive palette (design variant 2) ------------------------------------------------------------
BG = "#0E0E10"          # app background
PANEL = "#17171B"       # card background
LINE = "#2C2C33"        # card borders / separators
TILE = "#202026"        # list buttons / tiles
TILE_HOVER = "#2A2A31"
FIELD = "#0B0B0D"       # inputs / log background
INK = "#ECECEF"         # primary text
INK2 = "#C9C9CF"        # secondary text
MUT = "#A4A4AD"         # muted text
DISABLED = "#6A6A72"
OUTLINE = "#3A3A42"
DESIGN_WIDTH, DESIGN_HEIGHT = 1300, 930     # window size at 100 %; every page fits it without scrolling
BORDER = 2               # CustomTkinter drops 1 px borders once the UI is scaled below 100 %
ACCENT = "#F0592A"      # orange
ACCENT_HOVER = "#FF6B3D"
ACCENT_INK = "#1A0A04"  # text on orange
ACCENT_OFF = "#3A2219"  # orange button while disabled
NAV_A = "#A8361A"       # selected menu row gradient
NAV_B = "#C2401A"
NAV_HOVER = "#1C1C21"
DANGER_TXT = "#FF9A85"
WARN_BG = "#1E1612"
WARN_LINE = "#4A2A1C"
WARN_INK = "#E8D3C9"
WARN_MARK = "#FF8A5C"
# compatibility names used by the logic below
ACCENT_AC = ACCENT_HOVER
GREEN = ACCENT
RED = DANGER_TXT
# log colours (all >= 4.5:1 on FIELD)
C_OK = "#6BD99A"
C_ERR = "#FF8A7A"
C_WARN = "#F3C567"
C_HEAD = "#FFB08F"
C_CMD = "#C9B6FF"
C_DIM = "#7D7D86"
# status dot colours
D_OK = "#6BD99A"
D_RED = "#FF6B5B"
D_AMBER = "#F3B23B"
D_GREY = "#5A5A63"

FONT_FILES = ("Exo2-Regular.ttf", "Exo2-Bold.ttf", "Inter-Regular.ttf", "Inter-Bold.ttf",
              "JetBrainsMono-Regular.ttf")


UI_FACTOR = None
# Ctrl+C / Ctrl+A on any keyboard layout: Windows keycodes are VK_C / VK_A, X11 ones differ (38 is VK_UP on Windows)
COPY_KEYCODES = (67,) if sys.platform.startswith("win") else (54,)
SELECT_ALL_KEYCODES = (65,) if sys.platform.startswith("win") else (38,)
# the same keys in the input fields: Tk itself knows them only by their Latin letters
FIELD_KEYS = {86: "<<Paste>>", 67: "<<Copy>>", 88: "<<Cut>>", 65: "<<SelectAll>>"} \
    if sys.platform.startswith("win") else {55: "<<Paste>>", 54: "<<Copy>>", 53: "<<Cut>>", 38: "<<SelectAll>>"}


def prepare_scaling():
    """Pick the UI scale ONCE, before the main window exists (CustomTkinter applies a scale change to an
    existing window asynchronously and resets its size - that made 1.3.1/1.3.2 jump). Call before ctk.CTk()."""
    global UI_FACTOR
    try:
        ctk.ScalingTracker.activate_high_dpi_awareness()     # same DPI mode the CTk window will use
    except Exception:
        pass
    sw = sh = None
    if sys.platform.startswith("win"):
        try:                                   # no extra Tk interpreter just to read the screen size
            import ctypes
            user32 = ctypes.windll.user32
            dpi = user32.GetDpiForSystem() / 96.0
            sw, sh = user32.GetSystemMetrics(0) / dpi, user32.GetSystemMetrics(1) / dpi
        except Exception:
            sw = sh = None
    if not sw or not sh:
        probe = tk.Tk()
        probe.withdraw()
        try:
            dpi = probe.winfo_fpixels("1i") / 96.0 if sys.platform.startswith("win") else 1.0
            sw, sh = probe.winfo_screenwidth() / dpi, probe.winfo_screenheight() / dpi
        finally:
            probe.destroy()
    UI_FACTOR = max(0.6, min(1.0, (sh - 90) / DESIGN_HEIGHT, (sw - 40) / DESIGN_WIDTH))
    if UI_FACTOR < 0.995:
        ctk.set_widget_scaling(UI_FACTOR)
    return UI_FACTOR


def load_fonts():
    """Register the bundled OFL fonts for this process (Windows: private, nothing is installed)."""
    base = Path(getattr(sys, "_MEIPASS", None) or HERE) / "fonts"
    for name in FONT_FILES:
        path = base / name
        if path.exists():
            try:
                if sys.platform.startswith("win"):
                    # private to this process, but enumerable, so tkinter.font.families() sees it
                    ctk.FontManager.windows_load_font(str(path), private=True, enumerable=True)
                else:
                    ctk.FontManager.load_font(str(path))
            except Exception:
                pass


# ---- engine helpers (logic unchanged) ---------------------------------------------------------------
def build_arguments(action, values):
    if action not in ACTIONS:
        raise ValueError(T("Невідома операція"))
    args = [ACTIONS[action][1]]
    names = {"gateway": T("Шлюз ZGW"), "hu_ip": "IP NBT"}
    for key, flag in (("gateway", "--gateway"), ("hu_ip", "--hu-ip")):
        value = values[key].strip()
        if not value:
            continue
        try:
            value = ipv4(value)
        except ValueError as exc:
            raise ValueError(T("Некоректний IPv4 у полі «%s»") % names[key]) from exc
        args.extend([flag, value])
    vpn = values.get("vpn", "off")
    if vpn != "off":
        args.extend(["--vpn", vpn])
    if vpn == "on" and action != "discover" and not values["gateway"].strip():
        raise ValueError(T("Впиши адресу ПК біля машини в поле «ENET ШЛЮЗ»: її показує e.d.s://remote."))
    if action == "probe" and vpn != "on" and not values["hu_ip"].strip():
        raise ValueError(T("IP NBT ще невідомий. Натисни «Знайти автомобіль» — він визначиться автоматично."))
    for key, flag in (("timeout", "--timeout"), ("pending", "--pending-timeout"), ("wait", "--wait")):
        args.extend([flag, str(positive_float(values[key]))])
    return args


def supported_nbt_result(result):
    btlds = [entry for entry in result.get("identity", []) if entry.startswith("BTLD_")]
    return result.get("supported_nbt") is True \
        and result.get("btld_number") == "00001275" and len(btlds) == 1 \
        and result.get("btld_full") == btlds[0] \
        and re.fullmatch(r"BTLD_00001275_\d{3}_\d{3}_\d{3}", btlds[0]) is not None


def ssh_port_state(host, timeout=2.5):
    """'open' (SSH banner), 'closed' (refused), 'unknown' (no answer). Read-only: no login, no commands."""
    try:
        with socket.create_connection((host, 22), timeout=timeout) as sock:
            sock.settimeout(timeout)
            try:
                banner = sock.recv(256)
            except OSError:
                return "unknown"
            return "open" if banner.startswith(b"SSH-") else "unknown"
    except ConnectionRefusedError:
        return "closed"
    except OSError:
        return "unknown"


LINK_WINDOWS = {
    "ssh_closed": ("SSH закритий", "SSH закритий. Перевір SSH та відкрий його заново на вкладці «SSH доступ / NBT».\n\n"
                   "SSH закривається після кожного перезавантаження NBT."),
    "silent": ("NBT не відповідає", "Автомобіль на зв'язку, але NBT не відповідає. Якщо вона щойно перезавантажилась, "
               "зачекай 1–2 хвилини, потім відкрий SSH заново."),
    "no_car": ("Не знайдено автомобіль", "Перевір ENET-кабель та з'єднання з автомобілем. Запалювання має бути "
               "ввімкнене."),
    "no_vpn": ("Не знайдено автомобіль", "ПК біля машини не відповідає. Перевір VPN і що там запущено e.d.s://remote, "
               "а також ENET-кабель та з'єднання з автомобілем."),
}
REBOOT_NOTE = "Після перезавантаження SSH закриється. Щоб знову працювати з NBT, відкрий його заново на вкладці " \
              "«SSH доступ / NBT»."


def link_problem(kind, gateway, vpn):
    """-> key of LINK_WINDOWS or None. kind: what the SSH connection ran into (mediabt_fix.LinkError). Only
    knocks on ports: nothing is sent to the car."""
    if vpn:
        info = vpn_link.read_info(gateway) if gateway else None
        if info is None:
            return "no_vpn"
        if info.get("access") != "allowed":
            return None
        if info.get("hsfz") is not True:
            return "no_car"
        return {"closed": "ssh_closed", "unreachable": "silent"}.get(info.get("ssh"))
    if kind == "ssh_closed":
        return kind
    try:
        socket.create_connection((gateway or enet_diag.discover_zgw(lambda line: None), 6801), timeout=2.5).close()
        return "silent"
    except (OSError, mediabt_fix.FixError):
        return "no_car"


def explain_link(result, connection):
    """In the worker thread, after an operation over SSH: the window then says what is wrong with the link."""
    if result.get("link"):
        try:
            result["link"] = link_problem(result["link"], connection.get("gateway"), connection.get("vpn"))
        except Exception:
            result["link"] = None
    return result


def explain_search(action, code, result, arguments):
    """The same for the first tab, where diagnostics comes before SSH."""
    if action == "discover":
        lost = not result.get("gateways")
    else:
        lost = result.get("ssh_port") == "unknown" or (code not in (0, 3) and "ssh_port" not in result)
    if not lost or result.get("vpn_error"):
        return
    vpn = "on" in arguments or result.get("vpn") == "remote"
    if action == "discover":
        result["link"] = "no_vpn" if vpn else "no_car"
        return
    gateway = result.get("gateway") or (arguments[arguments.index("--gateway") + 1] if "--gateway" in arguments else "")
    problem = link_problem("no_answer", gateway, vpn)
    # diagnostics works: a refused unlock or a wrong NBT has its own text in the log
    if problem in ("no_car", "no_vpn") or (problem == "silent" and result.get("ssh_port") == "unknown"
                                           and result.get("vpn") != "no_remote"):
        result["link"] = problem


def worker(action, arguments, events):
    """Child CLI owns networking/logging. Worker never touches Tk widgets."""
    try:
        interpreter = Path(sys.executable)
        if interpreter.name.lower() == "pythonw.exe":
            interpreter = interpreter.with_name("python.exe")
        with tempfile.TemporaryDirectory(prefix="nbt-ssh-gui-") as temp:
            report = Path(temp) / "result.json"
            output = Path(temp) / "worker.log"
            output.touch()
            if getattr(sys, "frozen", False):
                command = [sys.executable, "--nbt-worker", str(output)]
            else:
                command = [str(interpreter), "-u", str(HERE / "nbt_tool.py"), "--nbt-worker", str(output)]
            command += arguments + ["--json", str(report)]
            environment = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
            with subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT, env=environment,
                                  creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)) as process:
                with output.open("r", encoding="utf-8", errors="replace") as stream:
                    while True:
                        line = stream.readline()
                        if line:
                            events.put(("line", line.rstrip("\r\n")))
                        elif process.poll() is not None:
                            for tail in stream.read().splitlines():
                                events.put(("line", tail))
                            break
                        else:
                            time.sleep(0.05)
                code = process.wait()
            if report.exists():
                result = json.loads(report.read_text(encoding="utf-8"))
            else:
                result = {"success": False, "error": T("Процес не повернув звіт; дивіться журнал"), "action": action}
            host = result.get("hu_ip") or (arguments[arguments.index("--hu-ip") + 1] if "--hu-ip" in arguments else "")
            # the engine reports the port itself; knock here only if it stopped before that
            # (after a failed "open" the window runs "probe" by itself)
            if host and action in ("check", "probe") and "ssh_port" not in result \
                    and result.get("vpn") in (None, "cable"):
                result["ssh_port"] = ssh_port_state(host)
                events.put(("line", "SSH port 22 on %s: %s" % (host, result["ssh_port"])))
            explain_search(action, code, result, arguments)
            events.put(("done", (action, code, result)))
    except Exception as exc:
        events.put(("done", (action, 2, {"success": False, "error": str(exc), "action": action})))


def fix_worker(operation, connection, events):
    def log(line):
        events.put(("line", line))
    try:
        result = mediabt_fix.run_operation(operation, connection["host"], connection["port"], connection["user"],
                                           connection["password"], log)
    except Exception as exc:                     # the UI must always get its *_done event
        log("✖ %s: %s" % (type(exc).__name__, exc))
        result = {"success": False, "state": None, "message": str(exc)}
    events.put(("fix_done", (operation, explain_link(result, connection))))


def loc_worker(operation, connection, variant, profile, events):
    def log(line):
        events.put(("line", line))
    try:
        result = textdb_loc.run_operation(operation, connection["host"], connection["port"], connection["user"],
                                          connection["password"], log, variant, profile)
    except Exception as exc:                     # the UI must always get its *_done event
        log("✖ %s: %s" % (type(exc).__name__, exc))
        result = {"success": False, "state": None, "message": str(exc)}
    events.put(("loc_done", (operation, explain_link(result, connection))))


def xd_worker(operation, ctx, events):
    def log(line):
        events.put(("line", line))
    try:
        result = xdrive_mode.run_operation(operation, ctx, log)
    except Exception as exc:                     # the UI must always get its *_done event
        log("✖ %s: %s" % (type(exc).__name__, exc))
        result = {"success": False, "state": None, "message": str(exc)}
    events.put(("xd_done", (operation, explain_link(result, ctx["ssh"]))))


def apps_worker(operation, ctx, events):
    def log(line):
        events.put(("line", line))
    try:
        result = apps_mode.run_operation(operation, ctx, log)
    except Exception as exc:
        log("✖ %s: %s" % (type(exc).__name__, exc))
        result = {"success": False, "message": str(exc)}
    events.put(("apps_done", (operation, explain_link(result, ctx["ssh"]))))


NBT_DIAG = 0x63          # NBT diagnostic address behind the ZGW


def reboot_worker(gateway, events):
    """UDS ECU Reset to the NBT over ENET: 11 01 hard reset (full reboot, like a power cycle).
    11 02 key-off-on only simulates an ignition cycle and 11 03 soft reset restarts the software,
    so 11 03 is used only if the NBT refuses 11 01."""
    def log(line):
        events.put(("line", line))
    result = {"success": False, "message": ""}
    try:
        result["link"] = "no_car"                # until the gateway has taken the connection
        gw = gateway or enet_diag.discover_zgw(log)
        h = enet_diag.Hsfz(gw)
        del result["link"]
        try:
            for sub in (0x01, 0x03):
                log("ENET %s · NBT 0x%02X ← 11 %02X" % (gw, NBT_DIAG, sub))
                try:
                    r = h.request(NBT_DIAG, (0x11, sub), p2=4.0)
                except enet_diag.DiagError as exc:
                    log("  %s" % exc)
                    result = {"success": True, "message": T("NBT не відповів до перезавантаження — команду "
                                                            "надіслано, найімовірніше вже рестартує.")}
                    break
                log("  → " + r.hex(" ").upper())
                if r[:2] == bytes((0x51, sub)):
                    result = {"success": True, "message": T("NBT підтвердив reset (51 01) — перезавантажується. "
                                                            "SSH і статуси перевір через 1–2 хв.").replace(
                                                                "51 01", "51 %02X" % sub)}
                    break
                if sub == 0x01:
                    log(T("NBT відхилив 11 01 (%s), пробую soft reset 11 03.") % r.hex(" ").upper())
                    continue
                result = {"success": False, "message": T("NBT відхилив reset: %s") % r.hex(" ").upper()}
        finally:
            h.close()
    except Exception as exc:
        result = {"success": False, "message": str(exc), "link": result.get("link")}
    events.put(("reboot_done", (result,)))


class LText(tk.StringVar):
    """StringVar that remembers its untranslated text, so a language switch re-renders it."""

    def __init__(self, master, key="", *args):
        super().__init__(master)
        self.key, self.args = key, args
        self.render()

    def put(self, key, *args):
        self.key, self.args = key, args
        self.render()

    def render(self):
        text = T(self.key) if self.key else ""
        super().set(text % self.args if self.args else text)


class Button(ctk.CTkButton):
    """CTkButton that also swaps its fill colour when disabled (CTk keeps it by default) and keeps its size.

    A CTkButton whose text needs more room than its width / height asks Tk for the small size on every colour
    change and grows back a moment later, so the page around it jumps. Here the size always fits the text."""

    def __init__(self, master, off_color=None, **kw):
        super().__init__(master, **kw)
        self._on_color = kw.get("fg_color", TILE)
        self._off_color = off_color or self._on_color
        self._least = (self._desired_width, self._desired_height)
        self._fit()

    def _fit(self):
        if self._text_label is None:
            return
        scale = self._get_widget_scaling()
        edge = max(self._border_width + 1, self._border_spacing)
        width = max(self._least[0], self._text_label.winfo_reqwidth() / scale + 2 * max(self._corner_radius, edge))
        height = max(self._least[1], self._text_label.winfo_reqheight() / scale + 2 * edge)
        self.grid_propagate(False)
        if (width, height) != (self._desired_width, self._desired_height):
            super().configure(width=width, height=height)

    def configure(self, require_redraw=False, **kw):
        if "state" in kw:
            if kw["state"] == self._state and len(kw) == 1:
                return None
            if self._off_color != self._on_color:
                kw["fg_color"] = self._off_color if kw["state"] == "disabled" else self._on_color
        result = super().configure(require_redraw, **kw)
        if "text" in kw:
            self._fit()
        return result

    config = configure


class NavItem(tk.Canvas):
    """iDrive-style menu row: orange gradient when selected, drawn on a canvas."""

    def __init__(self, master, scale, font, command):
        self.scale = scale
        super().__init__(master, width=1, height=int(54 * scale), bg=BG, highlightthickness=0, bd=0, cursor="hand2")
        self.font, self.command = font, command
        self.text, self.selected, self.hover, self.enabled = "", False, False, True
        self.bind("<Configure>", lambda e: self.draw())
        self.bind("<Enter>", lambda e: self._hover(True))
        self.bind("<Leave>", lambda e: self._hover(False))
        self.bind("<Button-1>", lambda e: self.enabled and self.command())

    def configure(self, cnf=None, **kw):
        if "text" in kw:
            self.text = kw.pop("text")
            self.draw()
        return super().configure(cnf, **kw) if (cnf or kw) else None

    config = configure

    def cget(self, key):
        return self.text if key == "text" else super().cget(key)

    def _hover(self, value):
        if self.hover == value:
            return
        self.hover = value
        if not self.selected and self.enabled:        # hover does not change a selected / disabled row
            self.draw()

    def set(self, selected=None, enabled=None):
        before = (self.selected, self.enabled)
        if selected is not None:
            self.selected = selected
        if enabled is not None:
            self.enabled = enabled
        if (self.selected, self.enabled) != before:
            self.draw()

    def draw(self):
        w, h = max(self.winfo_width(), 2), max(self.winfo_height(), 2)
        look = (w, h, self.selected, self.hover and self.enabled and not self.selected, self.enabled, self.text)
        if look == getattr(self, "_drawn", None):
            return
        self._drawn = look
        self.delete("all")
        if self.selected:
            a, b = [tuple(int(c[i:i + 2], 16) for i in (1, 3, 5)) for c in (NAV_A, NAV_B)]
            end = tuple(int(BG[i:i + 2], 16) for i in (1, 3, 5))
            for x in range(0, w, 2):
                t = x / w
                if t < 0.6:
                    k, c0, c1 = t / 0.6, a, b
                else:
                    k, c0, c1 = (t - 0.6) / 0.4, b, end
                col = "#%02x%02x%02x" % tuple(int(c0[i] + (c1[i] - c0[i]) * k) for i in range(3))
                self.create_rectangle(x, 0, x + 2, h, fill=col, width=0)
            colour = "#FFFFFF"
        else:
            if self.hover and self.enabled:
                self.create_rectangle(0, 0, w, h, fill=NAV_HOVER, width=0)
            colour = INK2 if self.enabled else DISABLED
        self.create_text(int(22 * self.scale), h // 2, text=self.text, anchor="w", fill=colour, font=self.font)


class Nav:
    """Minimal ttk.Notebook replacement: select(i), tab(i, text=...), tab(i, 'text'), index('end')."""

    def __init__(self, owner):
        self.owner, self.items, self.pages, self.titles, self.current = owner, [], [], [], 0

    def add(self, item, page, title):
        self.items.append(item)
        self.pages.append(page)
        self.titles.append(title)

    def select(self, index=None):
        if index is None:
            return self.current
        self.current = index
        for i, (item, page) in enumerate(zip(self.items, self.pages)):
            item.set(selected=(i == index))
            if i == index:
                page.grid()
            else:
                page.grid_remove()

    def tab(self, index, option=None, **kw):
        if option == "text":
            return self.items[index].text
        if "text" in kw:
            self.items[index].configure(text=kw["text"])
            self.titles[index].configure(text=kw["text"])

    def index(self, what):
        return len(self.items) if what == "end" else self.current

    def set_enabled(self, enabled):
        for i, item in enumerate(self.items):
            item.set(enabled=enabled or i == self.current)


class NbtToolWindow:
    def __init__(self, root, runner=worker, ui_language=None):
        set_language(load_language() if ui_language is None else ui_language)
        self.root = root
        self.runner = runner
        self.events = queue.Queue()
        self.busy = False
        self.updating = False
        self.auto_hu_ip = False
        self.opening = False                     # "open SSH" was pressed and has not succeeded yet
        self.validated_context = None
        self.vpn = tk.BooleanVar(value=False)    # work through e.d.s://remote; then "IP NBT" holds its address
        self.vpn_refused = ""                    # gateway for which the user has unticked it by hand
        self.real_hu_ip = ""                     # what the NBT itself reports
        self.vpn_banner = LText(root, "")
        self.vpn_note = LText(root, "")
        self.result = None
        self.lines = []
        self.thread = None
        self.translated = []            # (widget, key, option)
        self.op_seq = 0                 # bumps on every tab-1 action / edit: stale follow-ups are dropped
        self.later_job = None
        self.icon_job = None
        self.wrapped = []               # (label, parent, margin) for _autowrap
        self.inputs, self.action_buttons, self.fix_buttons = [], [], []
        self.loc_buttons, self.loc_inputs = [], []
        self.loc_variant = tk.StringVar(value="slot17")
        self.xd_buttons = []
        self.xd_kind = None
        self.values = {key: tk.StringVar(value=value) for key, value in {
            "gateway": "", "hu_ip": "", "timeout": "10", "pending": "30", "wait": "30"}.items()}
        self.fix = {key: tk.StringVar(value=value) for key, value in {
            "host": mediabt_fix.DEFAULT_HOST, "port": str(mediabt_fix.DEFAULT_PORT),
            "user": mediabt_fix.DEFAULT_USER, "password": mediabt_fix.DEFAULT_PASSWORD}.items()}
        self.fix_host_edited = False
        self.show_password = tk.BooleanVar(value=False)
        self.nbt_status = LText(root, "Не перевірено")
        self.ssh_status = LText(root, "Не перевірено")
        self.phase = LText(root, "Готово")
        self.fix_state = LText(root, "Не перевірено")
        self.fix_backup = LText(root, "")
        self.fix_media = LText(root, "Натисни «Поточний драйвер»")
        self.fix_message = LText(root, "Натисни «Встановити Apple Music FIX» — програма все зробить сама і запише кожен крок у журнал.")
        self.loc_state = LText(root, "Не перевірено")
        self.loc_backup = LText(root, "")
        self.loc_message = LText(root, "Залий українську локалізацію: бекап робиться автоматично, відкат — у будь-який момент.")
        self.xd_state = LText(root, "Машину не визначено")
        self.xd_car = tk.StringVar(value="")
        self.xd_reason = LText(root, "")
        self.ssh_target = LText(root, "")
        self.xd_plugin = LText(root, "")
        self.xd_message = LText(root, "")
        self.apps_buttons = []
        self.apps_checks = {}
        self.apps_state_vars = {}
        self.apps_engine = tk.StringVar(value=apps_mode.ENGINES[apps_mode.DEFAULT_ENGINE])
        self.apps_message = LText(root, "Вибери додатки і натисни «Перевірити стан».")
        self.status_bar = LText(root, "Готово")
        self._style()
        self._build()
        self._update_open_button()
        self._set_status_dots()
        for key in ("gateway", "hu_ip"):
            self.values[key].trace_add("write", lambda *u, k=key: self._parameters_changed(k))
        self.fix["host"].trace_add("write", lambda *u: self._fix_host_changed())
        for var in (self.values["hu_ip"], self.fix["port"], self.fix["user"]):
            var.trace_add("write", lambda *u: self._sync_ssh_target())
        self._sync_ssh_target()
        # Tk picks its own, more exact binding for Ctrl + a Latin letter, so nothing is done twice
        root.bind_class("Entry", "<Control-Key>", self._field_key)
        self._set_icon()
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.after_id = root.after(80, self.pump)

    # ---- styling ---------------------------------------------------------------------------------
    def _style(self):
        """Scale is decided ONCE, before any widget exists, from the screen size - never changed at runtime
        (runtime rescaling in CustomTkinter is asynchronous and made 1.3.1/1.3.2 jump)."""
        self.root.title("NBT tool · by MMSA TECH · " + VERSION)
        try:
            dpi = float(ctk.ScalingTracker.get_window_scaling(self.root))
        except Exception:
            dpi = 1.0
        sw = self.root.winfo_screenwidth() / dpi            # screen in Windows "logical" pixels
        sh = self.root.winfo_screenheight() / dpi
        factor = UI_FACTOR if UI_FACTOR else 1.0           # set by prepare_scaling() before the window existed
        self.ui_factor = factor
        self.scale = dpi * factor
        width = int(min(DESIGN_WIDTH, sw - 40))          # use the screen width: wider log, same height
        height = int(DESIGN_HEIGHT * factor)
        self.root.geometry("%dx%d+%d+%d" % (width, height, max(0, int((sw - width) // 2)),
                                            max(0, int((sh - 50 - height) // 2))))
        self.root.minsize(int(1000 * factor), int(620 * factor))
        self.root.configure(fg_color=BG) if isinstance(self.root, ctk.CTk) else self.root.configure(bg=BG)
        families = set(tkfont.families(self.root))
        exo = "Exo 2" if "Exo 2" in families else "Segoe UI"
        inter = "Inter" if "Inter" in families else "Segoe UI"
        mono = "JetBrains Mono" if "JetBrains Mono" in families else "Consolas"
        self.font_families = (exo, inter, mono)
        F = ctk.CTkFont
        self.F = {
            "brand": F(exo, 32, "bold"), "title": F(exo, 28, "bold"), "by": F(inter, 10), "head": F(exo, 13, "bold"),
            "big": F(exo, 21, "bold"), "mode": F(exo, 34, "bold"), "btn": F(exo, 16), "btnb": F(exo, 17, "bold"),
            "seg": F(exo, 15, "bold"), "body": F(inter, 13), "bodyb": F(inter, 14, "bold"), "small": F(inter, 12),
            "field": F(inter, 12, "bold"), "mono": F(mono, 13), "monos": F(mono, 12),
        }
        self.nav_font = tkfont.Font(self.root, family=exo, size=-int(19 * self.scale))
        self.log_font = (mono, max(8, round(10 * self.ui_factor)))
        self.dot_font = (inter, 12)

    def tr(self, widget, key, option="text"):
        self.translated.append((widget, key, option))
        widget.configure(**{option: T(key)})
        return widget

    # ---- small widget factories ------------------------------------------------------------------
    def _card(self, parent, title_key=None):
        card = ctk.CTkFrame(parent, fg_color=PANEL, border_color=LINE, border_width=BORDER, corner_radius=6)
        inner = ctk.CTkFrame(card, fg_color="transparent")
        inner.pack(fill="both", expand=True, padx=16, pady=(11, 13))
        if title_key:
            self.tr(ctk.CTkLabel(inner, font=self.F["head"], text_color=MUT, anchor="w"), title_key).pack(
                anchor="w", pady=(0, 8))
        return card, inner

    def _label(self, parent, kind="hint", variable=None, wrap=True):
        fonts = {"hint": self.F["body"], "val": self.F["bodyb"], "big": self.F["big"], "mono": self.F["mono"],
                 "mode": self.F["mode"], "field": self.F["field"]}
        colours = {"hint": MUT, "val": INK, "big": INK, "mono": INK2, "mode": INK, "field": MUT}
        kw = dict(font=fonts[kind], text_color=colours[kind], anchor="w", justify="left")
        if variable is not None:
            kw["textvariable"] = variable
        label = ctk.CTkLabel(parent, **kw)
        if wrap:
            self._autowrap(label, parent)
        return label

    def _autowrap(self, label, parent, margin=4):
        """Wrap text to the real width of the card (the page column is resizable)."""
        label.configure(wraplength=440)
        self.wrapped.append((label, parent, margin))

        def resize(event):
            width = int(event.width / self.scale) - margin
            if width > 60 and abs(width - getattr(label, "_wrap_now", 0)) > 3:
                label._wrap_now = width
                label.configure(wraplength=width)
        parent.bind("<Configure>", resize, add="+")

    def _hint(self, parent, key):
        return self.tr(self._label(parent), key)

    def _field(self, parent, label_key, variable, combobox=False, show=None, width=None):
        wrap = ctk.CTkFrame(parent, fg_color="transparent")
        self.tr(self._label(wrap, "field", wrap=False), label_key).pack(anchor="w")
        if combobox:
            ctl = self._combo(wrap, variable)
        else:
            ctl = ctk.CTkEntry(wrap, textvariable=variable, font=self.F["mono"], fg_color=FIELD, border_color=LINE,
                               border_width=BORDER, corner_radius=4, text_color=INK, height=38,
                               width=int(width * 13) if width else 140, show=show or "")
        ctl.pack(fill="x", pady=(4, 0))
        return wrap, ctl

    def _combo(self, parent, variable, values=()):
        return ctk.CTkComboBox(parent, variable=variable, values=list(values), font=self.F["mono"],
                               dropdown_font=self.F["mono"], fg_color=FIELD, border_color=LINE, border_width=BORDER,
                               corner_radius=4, button_color=TILE, button_hover_color=TILE_HOVER,
                               dropdown_fg_color=PANEL, dropdown_hover_color=TILE_HOVER, dropdown_text_color=INK,
                               text_color=INK, text_color_disabled=DISABLED, height=38)

    def _button(self, parent, kind, key, command, strip=False):
        """kind: list (iDrive menu row), primary (orange), secondary (outline), danger (outline, red text),
        small (log toolbar). Returns (holder_to_place, button)."""
        if kind == "list":
            kw = dict(fg_color=TILE, hover_color=TILE_HOVER, text_color=INK, font=self.F["btn"], height=42,
                      corner_radius=4, anchor="w", border_spacing=14)
        elif kind == "primary":
            kw = dict(fg_color=ACCENT, hover_color=ACCENT_HOVER, text_color=ACCENT_INK, font=self.F["btnb"],
                      height=48, corner_radius=4, off_color=ACCENT_OFF, text_color_disabled="#8A6A5E")
        elif kind in ("secondary", "danger"):
            kw = dict(fg_color="transparent", hover_color=TILE, border_color=OUTLINE, border_width=BORDER,
                      text_color=DANGER_TXT if kind == "danger" else INK, font=self.F["btn"], height=38,
                      corner_radius=4)
        else:
            kw = dict(fg_color="transparent", hover_color=TILE, border_color=OUTLINE, border_width=BORDER,
                      text_color=INK2, font=self.F["small"], height=28, width=40, corner_radius=4)
        kw.setdefault("text_color_disabled", DISABLED)
        if strip:
            holder = ctk.CTkFrame(parent, fg_color=TILE, corner_radius=4, height=kw["height"])
            tk.Frame(holder, bg=ACCENT, width=4, height=1, bd=0, highlightthickness=0).pack(side="left", fill="y")
            button = Button(holder, command=command, **kw)
            button.pack(side="left", fill="x", expand=True)
        else:
            holder = button = Button(parent, command=command, **kw)
        self.tr(button, key)
        return holder, button

    def _dot(self, parent, big=False):
        return tk.Label(parent, text="●", bg=PANEL, fg=D_GREY, font=(self.font_families[1], 15 if big else 11))

    def _row(self, parent, **pack):
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", **pack)
        return row

    def _warning(self, parent, key=None, variable=None):
        box = ctk.CTkFrame(parent, fg_color=WARN_BG, border_color=WARN_LINE, border_width=BORDER, corner_radius=4)
        ctk.CTkLabel(box, text="!", font=self.F["big"], text_color=WARN_MARK, width=18).pack(
            side="left", anchor="n", padx=(14, 8), pady=10)
        text = ctk.CTkLabel(box, font=self.F["body"], text_color=WARN_INK, anchor="w", justify="left",
                            textvariable=variable)
        self._autowrap(text, box, margin=72)
        if key:
            self.tr(text, key)
        text.pack(side="left", fill="x", expand=True, padx=(0, 14), pady=12)
        return box

    def _status_row(self, parent, name, label_key, variable):
        row = self._row(parent, pady=3)
        dot = self._dot(row)
        dot.pack(side="left")
        self.status_dots[name] = dot
        self.tr(ctk.CTkLabel(row, font=self.F["head"], text_color=MUT, width=120, anchor="w"), label_key).pack(
            side="left", padx=(8, 8))
        ctk.CTkLabel(row, textvariable=variable, font=self.F["bodyb"], text_color=INK, anchor="w").pack(side="left")

    # ---- layout ----------------------------------------------------------------------------------
    def _build(self):
        self.status_dots = {}
        outer = ctk.CTkFrame(self.root, fg_color=BG, corner_radius=0)
        outer.pack(fill="both", expand=True)

        # header: NBT TOOL · version · by MMSA TECH · UA/EN
        header = ctk.CTkFrame(outer, fg_color=BG, corner_radius=0, height=64)
        header.pack(fill="x", padx=24, pady=(12, 10))
        ctk.CTkLabel(header, text="NBT TOOL", font=self.F["brand"], text_color=INK).pack(side="left")
        ctk.CTkLabel(header, text="   %s  ·  " % VERSION, font=self.F["small"], text_color=MUT).pack(
            side="left", pady=(10, 0))
        ctk.CTkLabel(header, text="by ", font=self.F["by"], text_color=MUT).pack(side="left", pady=(11, 0))
        ctk.CTkLabel(header, text="MMSA TECH", font=self.F["small"], text_color=MUT).pack(side="left", pady=(10, 0))
        self.language_value = tk.StringVar(value="UA" if language() == "uk" else "EN")
        self.language_box = ctk.CTkSegmentedButton(
            header, values=["UA", "EN"], variable=self.language_value, command=self.change_language,
            font=self.F["seg"], fg_color=PANEL, selected_color=ACCENT, selected_hover_color=ACCENT_HOVER,
            unselected_color=PANEL, unselected_hover_color=TILE, text_color=INK, text_color_disabled=DISABLED,
            corner_radius=5, height=38, width=132)
        self.language_box.pack(side="right")
        self.vpn_badge = ctk.CTkLabel(header, textvariable=self.vpn_banner, font=self.F["bodyb"], height=38,
                                      fg_color=ACCENT, text_color=ACCENT_INK, corner_radius=5)
        ctk.CTkFrame(outer, fg_color=LINE, height=1, corner_radius=0).pack(fill="x")

        body = ctk.CTkFrame(outer, fg_color=BG, corner_radius=0)
        body.pack(fill="both", expand=True, padx=(0, 20), pady=(14, 0))
        body.columnconfigure(1, weight=3, uniform="main")
        body.columnconfigure(2, weight=2, uniform="main")
        body.rowconfigure(0, weight=1)

        # left: iDrive main menu
        nav = ctk.CTkFrame(body, fg_color=BG, corner_radius=0, width=270)
        nav.grid(row=0, column=0, sticky="nsew", padx=(0, 18))
        nav.pack_propagate(False)
        self.tr(ctk.CTkLabel(nav, font=self.F["body"], text_color=MUT, anchor="w"), "Головне меню").pack(
            anchor="w", padx=22, pady=(2, 10))
        self.tabs = Nav(self)
        self.tab_keys = ["SSH доступ / NBT", "iPhone · Apple Music FIX", "Українська мова", "xDrive mode", "Додатки"]
        builders = (self._build_ssh_tab, self._build_fix_tab, self._build_loc_tab, self._build_xd_tab,
                    self._build_apps_tab)
        for index, (key, builder) in enumerate(zip(self.tab_keys, builders)):
            item = NavItem(nav, self.scale, self.nav_font, command=lambda i=index: self.tabs.select(i))
            item.configure(text=T(key))
            item.pack(fill="x", pady=(0, 4))
            page = ctk.CTkFrame(body, fg_color=BG, corner_radius=0)
            page.grid(row=0, column=1, sticky="nsew", padx=(0, 18))
            title = ctk.CTkLabel(page, text=T(key), font=self.F["title"], text_color=INK, anchor="w")
            title.pack(fill="x", pady=(0, 8))
            self.tabs.add(item, page, title)
            builder(page)
        self.ssh_tab, self.fix_tab, self.loc_tab, self.xd_tab, self.apps_tab = self.tabs.pages
        self._build_log(body)
        self.body = body
        self.tabs.select(0)

        bottom = ctk.CTkFrame(outer, fg_color=BG, corner_radius=0)
        bottom.pack(fill="x", padx=24, pady=(10, 12), side="bottom", before=body)
        self.progress = ctk.CTkProgressBar(bottom, mode="determinate", width=170, height=6, corner_radius=3,
                                           fg_color=TILE, progress_color=TILE)
        self.progress.pack(side="left")
        self.progress.set(0)
        ctk.CTkLabel(bottom, textvariable=self.status_bar, font=self.F["small"], text_color=MUT).pack(
            side="left", padx=12)

    def _build_log(self, parent):
        wrap = ctk.CTkFrame(parent, fg_color=PANEL, border_color=LINE, border_width=BORDER, corner_radius=6)
        wrap.grid(row=0, column=2, sticky="nsew", pady=(0, 2))
        head = ctk.CTkFrame(wrap, fg_color="transparent")
        head.pack(fill="x", padx=14, pady=(12, 8))
        self.tr(ctk.CTkLabel(head, font=self.F["head"], text_color=MUT), "ЖУРНАЛ").pack(side="left")
        for key, cmd in (("Зберегти", self.save_log), ("Очистити", self.clear_log), ("Копіювати", self.copy_log)):
            self._button(head, "small", key, cmd)[0].pack(side="right", padx=(6, 0))
        self.save_result_button = Button(head, command=self.save_result)   # kept internally, not shown
        box = tk.Frame(wrap, bg=FIELD)
        box.pack(fill="both", expand=True, padx=14, pady=(0, 14))
        self.log_text = tk.Text(box, wrap="word", font=self.log_font, bg=FIELD, fg=INK2,
                                insertbackground=FIELD, selectbackground="#7A2E16", selectforeground="#FFFFFF",
                                inactiveselectbackground="#3A2219", borderwidth=0, highlightthickness=0,
                                padx=12, pady=10, cursor="xterm", spacing1=1, spacing3=2)
        sb = ctk.CTkScrollbar(box, command=self.log_text.yview, fg_color=FIELD, button_color=TILE,
                              button_hover_color=TILE_HOVER, width=12)
        self.log_text.configure(yscrollcommand=sb.set)
        self.log_text.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.log_text.tag_configure("line", lmargin2=72)
        self.log_text.tag_configure("ok", foreground=C_OK)
        self.log_text.tag_configure("err", foreground=C_ERR)
        self.log_text.tag_configure("warn", foreground=C_WARN)
        self.log_text.tag_configure("head", foreground=C_HEAD)
        self.log_text.tag_configure("cmd", foreground=C_CMD)
        self.log_text.tag_configure("time", foreground=C_DIM)
        self._readonly(self.log_text, whole_log=True)
        self._append_log(T("Під'єднай ENET-кабель. Почни зі «Знайти автомобіль» або введи IP шлюзу вручну."))

    # ---- tab 1 ------------------------------------------------------------------------------------
    def _build_ssh_tab(self, page):
        gw, inner = self._card(page, "ENET ШЛЮЗ (ZGW)")
        gw.pack(fill="x", pady=(0, 10))
        row = self._row(inner)
        row.columnconfigure(0, weight=1)
        self.gateway_box = self._combo(row, self.values["gateway"])
        self.gateway_box.grid(row=0, column=0, sticky="ew", padx=(0, 10))
        holder, self.scan_button = self._button(row, "list", "ЗНАЙТИ АВТОМОБІЛЬ", lambda: self.start("discover"),
                                                strip=True)
        holder.grid(row=0, column=1, sticky="ew")
        self.action_buttons.append(self.scan_button)
        self.inputs.append(self.gateway_box)
        vpn_row = self._row(inner, pady=(8, 0))
        vpn_box = ctk.CTkCheckBox(vpn_row, variable=self.vpn, command=self._vpn_clicked, font=self.F["body"],
                                  text_color=INK, text_color_disabled=DISABLED, fg_color=ACCENT,
                                  hover_color=TILE_HOVER, border_color=OUTLINE, checkmark_color=ACCENT_INK,
                                  checkbox_width=18, checkbox_height=18, corner_radius=3, border_width=BORDER)
        self.tr(vpn_box, "Через VPN").pack(side="left")
        self.tr(ctk.CTkLabel(vpn_row, font=self.F["small"], text_color=MUT, anchor="w"),
                "працює лише з e.d.s://remote").pack(side="left", padx=(10, 0))
        self.inputs.append(vpn_box)

        det, inner = self._card(page, "ЗНАЙДЕНИЙ NBT")
        det.pack(fill="x", pady=(0, 10))
        self._status_row(inner, "nbt", "NBT", self.nbt_status)
        self._status_row(inner, "ssh", "СТАТУС SSH", self.ssh_status)

        ops, inner = self._card(page, "SSH")
        ops.pack(fill="x")
        fields = self._row(inner, pady=(0, 10))
        fields.columnconfigure(0, weight=3)
        fields.columnconfigure(3, weight=2)
        ipwrap, self.hu_entry = self._field(fields, "IP NBT", self.values["hu_ip"])
        ipwrap.grid(row=0, column=0, sticky="ew")
        pw, port = self._field(fields, "Порт", self.fix["port"], width=5)
        pw.grid(row=0, column=1, sticky="ew", padx=(10, 0))
        uw, user = self._field(fields, "Логін", self.fix["user"], width=7)
        uw.grid(row=0, column=2, sticky="ew", padx=(10, 0))
        passw, self.password_entry = self._field(fields, "Пароль", self.fix["password"], show="•", width=8)
        passw.grid(row=0, column=3, sticky="ew", padx=(10, 0))
        self.inputs += [self.hu_entry, port, user, self.password_entry]
        under = self._row(inner, pady=(0, 8))
        ctk.CTkLabel(under, textvariable=self.vpn_note, font=self.F["small"], text_color=WARN_MARK, height=20,
                     anchor="w").pack(side="left")
        show = ctk.CTkCheckBox(under, variable=self.show_password, command=self._toggle_password,
                               font=self.F["small"], text_color=MUT, text_color_disabled=DISABLED,
                               fg_color=ACCENT, hover_color=TILE_HOVER, border_color=OUTLINE,
                               checkmark_color=ACCENT_INK, checkbox_width=16, checkbox_height=16,
                               corner_radius=3, border_width=BORDER)
        self.tr(show, "показати пароль")
        show.pack(side="right")
        self.inputs.append(show)
        pair = self._row(inner, pady=(0, 8))
        pair.columnconfigure((0, 1), weight=1, uniform="c")
        for i, (action, key) in enumerate((("check", "ЗЧИТАТИ IP NBT"), ("probe", "ПЕРЕВІРИТИ SSH"))):
            holder, b = self._button(pair, "list", key, lambda a=action: self.start(a))
            holder.grid(row=0, column=i, sticky="ew", padx=(0, 5) if i == 0 else (5, 0))
            self.action_buttons.append(b)
        holder, self.open_button = self._button(inner, "primary", "ВІДКРИТИ SSH", lambda: self.start("open"))
        holder.pack(fill="x", pady=(0, 8))
        self.action_buttons.append(self.open_button)
        holder, self.copy_button = self._button(inner, "secondary", "КОПІЮВАТИ SSH-ДАНІ", self.copy_ssh_details)
        holder.pack(fill="x", pady=(0, 8))
        holder, self.reboot_button = self._button(inner, "danger", "ПЕРЕЗАВАНТАЖИТИ NBT", self.start_reboot)
        holder.pack(fill="x")
        self.action_buttons.append(self.reboot_button)

    # ---- tab 2 ------------------------------------------------------------------------------------
    def _build_fix_tab(self, page):
        self.fix_inputs = []
        st, inner = self._card(page, "СТАН Apple Music FIX")
        st.pack(fill="x", pady=(0, 10))
        r1 = self._row(inner)
        self.fix_dot = self._dot(r1, big=True)
        self.fix_dot.pack(side="left")
        self._label(r1, "big", self.fix_state, wrap=False).pack(side="left", padx=(8, 0))
        self._label(r1, "val", self.fix_backup, wrap=False).pack(side="right")
        r2 = self._row(inner, pady=(8, 0))
        self.media_dot = self._dot(r2)
        self.media_dot.pack(side="left", anchor="n", pady=(2, 0))
        self.tr(ctk.CTkLabel(r2, font=self.F["head"], text_color=MUT), "Телефон:").pack(
            side="left", anchor="n", padx=(8, 8))
        lbl = self._label(r2, "val", self.fix_media, wrap=False)
        self._autowrap(lbl, inner, margin=110)
        lbl.pack(side="left", fill="x")

        ops, inner = self._card(page, "ОПЕРАЦІЇ Apple Music FIX")
        ops.pack(fill="x")
        for op, key in (("check", "Перевірити Apple Music FIX"), ("media", "Поточний драйвер"),
                        ("ram_test", "Встановити Apple Music FIX у RAM (до перезавантаження)")):
            holder, b = self._button(inner, "list", key, lambda o=op: self.start_fix(o))
            holder.pack(fill="x", pady=(0, 6))
            self.fix_buttons.append(b)
        holder, self.install_button = self._button(inner, "primary", "ВСТАНОВИТИ Apple Music FIX (ПОСТІЙНО)",
                                                   lambda: self.start_fix("install"))
        holder.pack(fill="x", pady=(4, 8))
        self.fix_buttons.append(self.install_button)
        holder, b = self._button(inner, "danger", "Повернути сток драйвер", lambda: self.start_fix("revert"))
        holder.pack(fill="x")
        self.fix_buttons.append(b)
        holder, b = self._button(inner, "danger", "ПЕРЕЗАВАНТАЖИТИ NBT", self.start_reboot)
        holder.pack(fill="x", pady=(8, 0))
        self.fix_buttons.append(b)
        self._label(inner, "hint", self.fix_message).pack(anchor="w", fill="x", pady=(10, 0))
        self._ssh_note(page)

    # ---- tab 3 ------------------------------------------------------------------------------------
    def _build_loc_tab(self, page):
        var, inner = self._card(page, "ЩО ЗАМІНИТИ УКРАЇНСЬКОЮ")
        var.pack(fill="x", pady=(0, 10))
        for value, key in (("slot17", "Українську замість «Русский» (рекомендовано)"),
                           ("slot2", "Українську замість «English UK»")):
            rb = ctk.CTkRadioButton(inner, variable=self.loc_variant, value=value, font=self.F["body"],
                                    text_color=INK, text_color_disabled=DISABLED, fg_color=ACCENT,
                                    hover_color=ACCENT_HOVER, border_color=OUTLINE, radiobutton_width=18,
                                    radiobutton_height=18, border_width_unchecked=2, border_width_checked=6)
            self.tr(rb, key)
            rb.pack(fill="x", anchor="w", pady=(0, 8))
            self.loc_inputs.append(rb)
        self._hint(inner, "Усі інші мови лишаються. Жертвуємо лише однією — тією, яку вибереш тут.").pack(
            anchor="w", fill="x")
        self._hint(inner, "BMW або BMW i визначається автоматично. Якщо на NBT є обидві бази, програма спитає, яку змінити.").pack(
            anchor="w", fill="x", pady=(4, 0))

        st, inner = self._card(page, "СТАН")
        st.pack(fill="x", pady=(0, 10))
        r1 = self._row(inner)
        self.loc_dot = self._dot(r1, big=True)
        self.loc_dot.pack(side="left")
        self._label(r1, "big", self.loc_state, wrap=False).pack(side="left", padx=(8, 0))
        self._label(r1, "val", self.loc_backup, wrap=False).pack(side="right")

        ops, inner = self._card(page, "ОПЕРАЦІЇ")
        ops.pack(fill="x")
        holder, b = self._button(inner, "list", "Перевірити стан", lambda: self.start_loc("check"))
        holder.pack(fill="x", pady=(0, 6))
        self.loc_buttons.append(b)
        holder, b = self._button(inner, "list", "Зберегти базу на робочий стіл", lambda: self.start_loc("save"))
        holder.pack(fill="x", pady=(0, 6))
        self.loc_buttons.append(b)
        holder, self.loc_install_button = self._button(inner, "primary", "ЗАЛИТИ УКРАЇНСЬКУ",
                                                       lambda: self.start_loc("install"))
        holder.pack(fill="x", pady=(0, 8))
        self.loc_buttons.append(self.loc_install_button)
        holder, b = self._button(inner, "danger", "Повернути сток", lambda: self.start_loc("revert"))
        holder.pack(fill="x")
        self.loc_buttons.append(b)
        holder, b = self._button(inner, "danger", "ПЕРЕЗАВАНТАЖИТИ NBT", self.start_reboot)
        holder.pack(fill="x", pady=(8, 0))
        self.loc_buttons.append(b)
        self._label(inner, "hint", self.loc_message).pack(anchor="w", fill="x", pady=(10, 0))
        self._ssh_note(page)

    def _ssh_note(self, page):
        """One line under the cards: which NBT the SSH tab points at (the connection lives on tab 1)."""
        label = ctk.CTkLabel(page, textvariable=self.ssh_target, font=self.F["small"], text_color=MUT, anchor="w",
                             justify="left")
        self._autowrap(label, page, margin=8)
        label.pack(fill="x", pady=(8, 0))

    # ---- tab 4 ------------------------------------------------------------------------------------
    def _build_xd_tab(self, page):
        self._warning(page, "Перемикання йде через саму NBT (MOST), без ENET і без заглушки в OBD. Тільки стоячи, "
                            "у P, із заведеним двигуном. Трек / приватна територія.").pack(fill="x", pady=(0, 10))

        car, inner = self._card(page, "АВТОМОБІЛЬ")
        car.pack(fill="x", pady=(0, 10))
        r1 = self._row(inner)
        self.xd_dot = self._dot(r1, big=True)
        self.xd_dot.pack(side="left")
        state = self._label(r1, "big", self.xd_state, wrap=False)
        self._autowrap(state, inner, margin=40)
        state.pack(side="left", padx=(8, 0), fill="x")
        self.xd_reason_label = ctk.CTkLabel(inner, textvariable=self.xd_reason, font=self.F["body"],
                                               text_color=DANGER_TXT, anchor="w", justify="left")
        self._autowrap(self.xd_reason_label, inner)
        self.xd_car_label = self._label(inner, "mono", self.xd_car)
        self.xd_car_label.configure(height=100)          # room for the 5-6 car lines: page height stays put
        self.xd_car_label.pack(anchor="nw", pady=(4, 8), fill="x")
        holder, b = self._button(inner, "list", "Визначити машину", lambda: self.start_xd("detect"))
        holder.pack(fill="x")
        self.xd_buttons.append(b)

        ctl, inner = self._card(page, "ПЕРЕМИКАННЯ З PC (ЧЕРЕЗ NBT ПО SSH)")
        ctl.pack(fill="x", pady=(0, 10))
        pair = self._row(inner)
        pair.columnconfigure((0, 1), weight=1, uniform="d")
        for i, (op, key, strip) in enumerate((("rwd", "xDrive OFF (RWD)", True), ("awd", "xDrive ON (AWD)", False))):
            holder, b = self._button(pair, "list", key, lambda o=op: self.start_xd(o), strip=strip)
            holder.grid(row=0, column=i, sticky="ew", padx=(0, 5) if i == 0 else (5, 0))
            self.xd_buttons.append(b)
        self._hint(inner, "NBT перед записом сама перевіряє: машина в списку перевірених, 0 км/год, P, двигун "
                          "працює. Після запису режим читається назад.").pack(anchor="w", fill="x", pady=(8, 0))

        plg, inner = self._card(page)
        plg.pack(fill="x")
        row = self._row(inner, pady=(0, 8))
        self.tr(ctk.CTkLabel(row, font=self.F["head"], text_color=MUT, anchor="w"), "ПЛАГІН НА NBT").pack(side="left")
        self._label(row, "val", self.xd_plugin, wrap=False).pack(side="right")
        holder, self.xd_install_button = self._button(inner, "primary", "ВСТАНОВИТИ XDRIVE MODE НА NBT",
                                                         lambda: self.start_xd("install"))
        holder.pack(fill="x")
        self.xd_buttons.append(self.xd_install_button)
        row = self._row(inner, pady=(8, 0))
        row.columnconfigure((0, 1), weight=1, uniform="p")
        for i, (op, kind, key) in enumerate((("log", "secondary", "Лог плагіна"),
                                             ("uninstall", "danger", "Видалити з NBT"))):
            holder, b = self._button(row, kind, key, lambda o=op: self.start_xd(o))
            holder.grid(row=0, column=i, sticky="ew", padx=(0, 5) if i == 0 else (5, 0))
            self.xd_buttons.append(b)
        holder, b = self._button(inner, "danger", "ПЕРЕЗАВАНТАЖИТИ NBT", self.start_reboot)
        holder.pack(fill="x", pady=(8, 0))
        self.xd_buttons.append(b)
        self._label(inner, "hint", self.xd_message).pack(anchor="w", fill="x", pady=(8, 0))

    # ---- tab 5: iDrive apps ----------------------------------------------------------------------
    def _build_apps_tab(self, page):
        try:
            index = apps_mode.load_index()["apps"]
        except Exception:
            index = []
        apps, inner = self._card(page, "ДОДАТКИ iDRIVE")
        apps.pack(fill="x", pady=(0, 10))
        grid = self._row(inner)
        grid.columnconfigure((0, 1), weight=1, uniform="a")
        for i, app in enumerate(index):
            cell = ctk.CTkFrame(grid, fg_color="transparent")
            cell.grid(row=i // 2, column=i % 2, sticky="ew", pady=(0, 4))
            var = tk.BooleanVar(value=len(index) == 1)
            box = ctk.CTkCheckBox(cell, text=app["name"], variable=var, font=self.F["body"], text_color=INK,
                                  text_color_disabled=DISABLED, fg_color=ACCENT, hover_color=ACCENT_HOVER,
                                  border_color=OUTLINE, checkbox_width=18, checkbox_height=18, border_width=2)
            box.pack(side="left")
            state = LText(self.root, "")
            ctk.CTkLabel(cell, textvariable=state, font=self.F["small"], text_color=MUT).pack(side="left", padx=(6, 0))
            self.apps_checks[app["plugin"]] = var
            self.apps_state_vars[app["plugin"]] = state
            self.apps_buttons.append(box)
        if any(app.get("channels") for app in index):         # only apps that read engine values need the engine
            row = self._row(inner, pady=(6, 0))
            self.tr(ctk.CTkLabel(row, font=self.F["body"], text_color=MUT, anchor="w"), "Двигун:").pack(side="left")
            combo = self._combo(row, self.apps_engine,
                                list(apps_mode.ENGINES.values()) + [T("Вбудована таблиця (N55)")])
            combo.pack(side="left", padx=(8, 0), fill="x", expand=True)
            self.apps_buttons.append(combo)
        pair = self._row(inner, pady=(8, 0))
        pair.columnconfigure((0, 1, 2), weight=1, uniform="b")
        for i, (op, key) in enumerate((("status", "Перевірити стан"), ("ids", "Номери плагінів"),
                                       ("logs", "Журнали додатків"))):
            holder, b = self._button(pair, "list", key, lambda o=op: self.start_apps(o))
            holder.grid(row=0, column=i, sticky="ew", padx=((0, 5), (5, 5), (5, 0))[i])
            self.apps_buttons.append(b)
        holder, b = self._button(inner, "primary", "ВСТАНОВИТИ ВИБРАНІ НА NBT", lambda: self.start_apps("install"))
        holder.pack(fill="x", pady=(8, 0))
        self.apps_buttons.append(b)
        holder, b = self._button(inner, "danger", "Видалити вибрані", lambda: self.start_apps("uninstall"))
        holder.pack(fill="x", pady=(8, 0))
        self.apps_buttons.append(b)
        holder, b = self._button(inner, "danger", "ПЕРЕЗАВАНТАЖИТИ NBT", self.start_reboot)
        holder.pack(fill="x", pady=(8, 0))
        self.apps_buttons.append(b)
        self._label(inner, "hint", self.apps_message).pack(anchor="w", fill="x", pady=(8, 0))
        # Fault memory: Based on myNBT-iD4-Apps by Kamil Bugla (Kammelleon), https://github.com/Kammelleon
        # (GPL-3.0 section 7(b)). The line must stay in README and NOTICE.md, and in any legal notice shown here.
        self._ssh_note(page)

    def _apps_engine_table(self):
        chosen = self.apps_engine.get()
        return next((k for k, v in apps_mode.ENGINES.items() if v == chosen), "")

    def start_apps(self, operation):
        if self.busy:
            return
        ssh = {key: var.get().strip() for key, var in self.fix.items()}
        ssh["password"] = self.fix["password"].get()
        ssh.update(self._way())
        try:
            ipv4(ssh["host"])
        except ValueError:
            messagebox.showerror(T("Перевірте параметри"), T("Некоректний IPv4 (Host NBT)."), parent=self.root)
            return
        if not ssh["port"].isdigit() or not 0 < int(ssh["port"]) < 65536:
            messagebox.showerror(T("Перевірте параметри"), T("Некоректний порт"), parent=self.root)
            return
        plugins = [p for p, var in self.apps_checks.items() if var.get()]
        ctx = {"ssh": ssh, "plugins": plugins, "engine": self._apps_engine_table()}
        if operation in ("install", "uninstall") and not plugins:
            messagebox.showinfo(T("Додатки"), T("Постав галочку біля потрібних додатків."), parent=self.root)
            return
        names = ", ".join(p for p in plugins)
        if operation == "install" and not messagebox.askokcancel(T("Встановити додатки"), T(
                "Встановити на NBT: %s?\n\nПрограма перевірить, що прошивка NBT має всі потрібні функції iDrive, "
                "завантажить файли з перевіркою контрольних сум і ввімкне сторінки. Потім NBT треба перезавантажити. "
                "Додатки ще не перевірені в машині.") % names + self._vpn_warning(), parent=self.root,
                yes=T("Встановити")):
            return
        if operation == "uninstall" and not messagebox.askokcancel(T("Видалити додатки"), T(
                "Видалити з NBT: %s?") % names, parent=self.root, yes=T("Видалити"), danger=True):
            return
        if operation == "logs":
            ctx["plugins"] = plugins
        self.result = None
        self.save_result_button.configure(state="disabled")
        self.apps_message.put(APPS_ACTIONS[operation] + "…")
        self.status_bar.put(APPS_ACTIONS[operation] + "…")
        self._append_log("")
        self._append_log("—— %s ——" % T(APPS_ACTIONS[operation]))
        self._set_busy(True)
        self.thread = threading.Thread(target=apps_worker, args=(operation, ctx, self.events), daemon=True)
        self.thread.start()

    def finish_apps(self, operation, result):
        self._set_busy(False)
        self.result = result
        self.save_result_button.configure(state="normal")
        for plugin, state in (result.get("apps") or {}).items():
            if plugin in self.apps_state_vars:
                self.apps_state_vars[plugin].put({"absent": "немає", "installed": "встановлено ✔",
                                                  "proven": "працює ✔", "outdated": "стара версія",
                                                  "partial": "неповний", "disabled": "вимкнувся сам"}.get(state, state))
        self._append_log(("✔ " if result.get("success") else "✖ ") + result.get("message", ""))
        self.apps_message.put("%s", result.get("message", ""))
        if operation == "logs" and result.get("logs"):
            path = filedialog.asksaveasfilename(parent=self.root, title=T("Зберегти журнал"), defaultextension=".txt",
                                                initialfile="NBT_apps_logs_%s.txt" % datetime.now().strftime(
                                                    "%Y%m%d-%H%M"), filetypes=[(T("Текст"), "*.txt")])
            if path:
                try:
                    Path(path).write_text(result["logs"], encoding="utf-8")
                except OSError as exc:
                    messagebox.showerror(T("Помилка збереження"), str(exc), parent=self.root)
        self.status_bar.put("Готово")
        self._after_operation(result)

    # ---- generic helpers -------------------------------------------------------------------------
    def _toggle_password(self):
        self.password_entry.configure(show="" if self.show_password.get() else "•")

    def _fix_host_changed(self):
        if not self.updating:
            self.fix_host_edited = True

    def _sync_ssh_target(self):
        host = self.values["hu_ip"].get().strip()
        previous, self.updating = self.updating, True
        try:
            self.fix["host"].set(host or mediabt_fix.DEFAULT_HOST)
        finally:
            self.updating = previous
        self.ssh_target.put("SSH: %s:%s · %s — " + "налаштовується на вкладці «SSH доступ / NBT».",
                            host or mediabt_fix.DEFAULT_HOST, self.fix["port"].get().strip(),
                            self.fix["user"].get().strip())

    def _set_icon(self):
        icon = Path(getattr(sys, "_MEIPASS", None) or HERE) / "nbt_tool.ico"
        if sys.platform.startswith("win") and icon.exists():
            # CustomTkinter sets its own icon ~200 ms after start; ours goes after it
            self.icon_job = self.root.after(300, lambda: self.root.iconbitmap(str(icon)))

    def _set_status_dots(self):
        nbt = self.nbt_status.key
        ssh = self.ssh_status.key
        self.status_dots["nbt"].configure(fg=D_OK if nbt == "BTLD 00001275" else
                                          D_AMBER if nbt in ("Перевірка…", "Потрібна перевірка", "Перезавантаження…") else D_GREY)
        self.status_dots["ssh"].configure(fg=D_OK if ssh == "відкрито" else D_RED if ssh == "закрито" else
                                          D_AMBER if ssh in ("Перевірка…", "Немає відповіді") else D_GREY)

    # -- work through a VPN
    def _vpn_mode(self):
        if self.vpn.get():
            return "on"
        gateway = self.values["gateway"].get().strip()
        return "off" if gateway and gateway == self.vpn_refused else "auto"

    def _show_vpn(self):
        gateway = self.values["gateway"].get().strip()
        shown = bool(self.vpn_badge.winfo_manager())
        if self.vpn.get():
            self.vpn_banner.put("  ПРАЦЮЮ ЧЕРЕЗ VPN · %s  ", gateway or "?")
            if not shown:
                self.vpn_badge.pack(side="right", padx=(0, 16))
        elif shown:
            self.vpn_badge.pack_forget()
        if self.vpn.get() and self.real_hu_ip and self.values["hu_ip"].get().strip() == gateway:
            self.vpn_note.put("через VPN, справжня адреса NBT %s", self.real_hu_ip)
        else:
            self.vpn_note.put("")
        if not self.busy:                        # through a VPN the program fills this field itself
            self.hu_entry.configure(state="disabled" if self.vpn.get() else "normal")

    def _vpn_clicked(self):
        """Ticked or unticked by hand: the address of the other way is of no use, so test the new one."""
        on = self.vpn.get()
        gateway = self.values["gateway"].get().strip()
        known = bool(gateway)
        self.vpn_refused = "" if on else gateway
        self.updating = True
        try:
            if on and not known:
                self.values["gateway"].set(vpn_link.load_address())
            self.values["hu_ip"].set("" if on else self.real_hu_ip)
        finally:
            self.updating = False
        self.auto_hu_ip = True
        self._forget_check()
        self._append_log(T("«Через VPN» увімкнено.") if on else T("«Через VPN» вимкнено."))
        if known:
            self.start("check")

    def _way(self):
        return {"gateway": self.values["gateway"].get().strip(), "vpn": self.vpn.get()}

    def _vpn_warning(self):
        return "\n\n" + T("Ти працюєш через VPN, а файл великий. Надійніше робити це з кабелем біля машини. "
                          "Якщо продовжуєш, не вимикай VPN і не закривай програму до кінця.") if self.vpn.get() else ""

    def _parameters_changed(self, key):
        if self.updating or self.busy:
            return
        if key == "gateway":
            self.vpn_refused = self.real_hu_ip = ""
        if key == "hu_ip":
            self.auto_hu_ip = False
        elif key == "gateway" and self.auto_hu_ip:
            self.updating = True
            try:
                self.values["hu_ip"].set("")
                self.auto_hu_ip = False
            finally:
                self.updating = False
        self._forget_check()

    def _forget_check(self):
        self.op_seq += 1
        self._cancel_later()
        self.result = None
        self.validated_context = None
        self._update_open_button()
        self._show_vpn()
        self.nbt_status.put("Потрібна перевірка")
        self.ssh_status.put("Не перевірено")
        self.phase.put("Параметри змінено")
        self._set_status_dots()

    def _set_busy(self, busy):
        self.busy = busy
        for w in self.inputs + self.action_buttons + self.fix_buttons + self.fix_inputs \
                + self.loc_buttons + self.loc_inputs + self.xd_buttons + self.apps_buttons + [self.copy_button]:
            if w is self.open_button and not busy:
                continue                              # _update_open_button() decides: no orange flash
            w.configure(state="disabled" if busy else "normal")
        self.language_box.configure(state="disabled" if busy else "normal")
        if busy:
            self.progress.configure(mode="indeterminate", progress_color=ACCENT)
            self.progress.start()
        else:
            self.progress.stop()
            self.progress.configure(mode="determinate", progress_color=TILE)
            self.progress.set(0)
        self._update_open_button()
        self._show_vpn()
        self._set_status_dots()

    def change_language(self, event=None):
        if self.busy:
            self.language_value.set("UA" if language() == "uk" else "EN")
            return
        selected = "uk" if self.language_value.get() in ("UA", "Українська") else "en"
        set_language(selected)
        for widget, key, option in self.translated:
            try:
                widget.configure(**{option: T(key)})
            except tk.TclError:
                pass
        for index, key in enumerate(self.tab_keys):
            self.tabs.tab(index, text=T(key))
        for menu, widget, whole_log in getattr(self, "context_menus", ()):
            self._fill_menu(menu, widget, whole_log)
        for var in (self.nbt_status, self.ssh_status, self.phase, self.fix_state, self.fix_backup,
                    self.fix_media, self.fix_message, self.loc_state, self.loc_backup, self.loc_message,
                    self.xd_state, self.xd_plugin, self.xd_message, self.status_bar,
                    self.xd_reason, self.ssh_target, self.apps_message, self.vpn_banner, self.vpn_note,
                    *self.apps_state_vars.values()):
            var.render()

    def _connection_context(self):
        return (self.values["gateway"].get().strip(), self.values["hu_ip"].get().strip())

    def _update_open_button(self):
        allowed = not self.busy and self.validated_context == self._connection_context()
        self.open_button.configure(state="normal" if allowed else "disabled")

    # ---- log -------------------------------------------------------------------------------------
    def _append_lines(self, lines):
        at_end = self.log_text.yview()[1] > 0.985
        for line in lines:
            self._append_log(line, scroll=False)
        if at_end:
            self.log_text.see("end")

    def _append_log(self, line, scroll=True):
        line = re.sub(r"^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d[.,]\d+\s+", "", line)   # drop engine's own timestamp
        stamp = datetime.now().strftime("%H:%M:%S")
        self.lines.append(("%s  %s" % (stamp, line)) if line else "")
        stripped = line.lstrip()
        low = stripped.lower()
        if stripped.startswith(("✖", "!")) or "error" in low or "stop:" in low or "refused" in low \
                or "unavailable" in low or "не вдал" in low or "помилк" in low:
            tag = "err"
        elif stripped.startswith("⚠") or "warn" in low:
            tag = "warn"
        elif stripped.startswith("✔") or "opened" in low or "passed" in low or "verified" in low \
                or "complete" in low or "перевірено" in low:
            tag = "ok"
        elif stripped.startswith(("▶", "——")):
            tag = "head"
        elif stripped.startswith("$ "):
            tag = "cmd"
        else:
            tag = ""
        at_end = scroll and self.log_text.yview()[1] > 0.985
        if line:
            self.log_text.insert("end", stamp + "  ", ("time", "line"),
                                 line + "\n", (tag, "line") if tag else ("line",))
        else:
            self.log_text.insert("end", "\n", ("line",))
        if at_end:
            self.log_text.see("end")

    def clear_log(self):
        self.lines = []
        self.log_text.delete("1.0", "end")

    def copy_log(self):
        self.root.clipboard_clear()
        self.root.clipboard_append("\n".join(self.lines))
        self.status_bar.put("Журнал скопійовано")

    @staticmethod
    def _field_key(event):
        """Ctrl+V / C / X / A in every input field, whatever the keyboard layout."""
        action = FIELD_KEYS.get(event.keycode)
        if action:
            event.widget.event_generate(action)
            return "break"
        return None

    def _readonly(self, widget, whole_log=False):
        def key(event):
            control = event.state & 0x4
            if control and (event.keycode in COPY_KEYCODES or event.keysym == "Copy"):
                self._copy(widget)
                return "break"
            if control and event.keycode in SELECT_ALL_KEYCODES:
                widget.tag_add("sel", "1.0", "end-1c")
                return "break"
            if event.keysym in ("Left", "Right", "Up", "Down", "Prior", "Next", "Home", "End") or \
                    event.keysym.startswith(("Shift", "Control")):
                return None
            return "break"
        widget.bind("<Key>", key)
        for seq in ("<<Paste>>", "<<Cut>>", "<<Clear>>", "<Button-2>"):
            widget.bind(seq, lambda e: "break")
        menu = tk.Menu(widget, tearoff=0, bg=PANEL, fg=INK, activebackground=ACCENT, activeforeground="white",
                       borderwidth=0)
        self.context_menus = getattr(self, "context_menus", [])
        self.context_menus.append((menu, widget, whole_log))
        self._fill_menu(menu, widget, whole_log)
        widget.bind("<Button-3>", lambda e: menu.tk_popup(e.x_root, e.y_root))

    def _fill_menu(self, menu, widget, whole_log):
        menu.delete(0, "end")
        menu.add_command(label=T("Копіювати"), command=lambda: self._copy(widget))
        menu.add_command(label=T("Виділити все"), command=lambda: widget.tag_add("sel", "1.0", "end-1c"))
        if whole_log:
            menu.add_command(label=T("Копіювати весь журнал"), command=self.copy_log)

    def _copy(self, widget):
        try:
            text = widget.get("sel.first", "sel.last")
        except tk.TclError:
            text = widget.get("1.0", "end-1c")
        self.root.clipboard_clear()
        self.root.clipboard_append(text)

    def pump(self):
        """Main-thread only: drain worker events. Rescheduled in finally, so one bad event never stops it."""
        handlers = {"done": self.finish, "fix_done": self.finish_fix, "loc_done": self.finish_loc,
                    "xd_done": self.finish_xd, "reboot_done": self.finish_reboot,
                    "apps_done": self.finish_apps}
        try:
            lines = []
            for _ in range(400):
                try:
                    kind, data = self.events.get_nowait()
                except queue.Empty:
                    break
                if kind == "line":
                    lines.append(data)
                    continue
                if lines:
                    self._append_lines(lines)
                    lines = []
                try:
                    handlers[kind](*data)
                except Exception as exc:
                    self._append_log("✖ UI: %s: %s" % (type(exc).__name__, exc))
                    if self.busy:
                        self._set_busy(False)
                    self.status_bar.put("Готово")
            if lines:
                self._append_lines(lines)
        finally:
            try:
                self.after_id = self.root.after(40 if self.busy else 250, self.pump)
            except tk.TclError:
                pass                                 # window already destroyed

    # ---- tab 1 actions ---------------------------------------------------------------------------
    def start(self, action):
        if self.busy:
            return
        self.op_seq += 1
        self._cancel_later()
        if action == "open" and self.validated_context != self._connection_context():
            messagebox.showerror(T("Спочатку перевірте NBT"),
                                 T("Натисни «Зчитати IP NBT». Відкриття SSH потребує підтвердженого BTLD 00001275."),
                                 parent=self.root)
            return
        vpn = self.vpn.get()
        if action == "probe" and not vpn and not self.values["hu_ip"].get().strip():
            messagebox.showinfo(T("Стан SSH"),
                                T("IP NBT ще невідомий. Натисни «Знайти автомобіль» або введи IP вручну."),
                                parent=self.root)
            return
        values = {key: var.get() for key, var in self.values.items()}
        # "check" has just confirmed this NBT, its IP and the closed port: open without reading it all again
        checked = action == "open" and self.ssh_status.key == "закрито" and all(self.validated_context) \
            and (not vpn or bool(self.real_hu_ip))
        if action == "discover":
            self.vpn_refused = ""
        if action in ("check", "open") and self.auto_hu_ip and not checked:
            values["hu_ip"] = ""
        if vpn:                                    # the field holds the VPN address, the engine wants the NBT's own
            values["hu_ip"] = self.real_hu_ip if checked or action == "probe" else ""
            if action == "discover" and not values["gateway"].strip():
                values["gateway"] = vpn_link.load_address()
        values["vpn"] = "on" if vpn else "off" if checked or action in ("discover", "probe") \
            else self._vpn_mode()                  # checked without the box: port 22 has just answered this PC
        try:
            arguments = build_arguments(action, values)
            if checked:
                arguments.append("--checked")
        except ValueError as exc:
            messagebox.showerror(T("Перевірте параметри"), str(exc), parent=self.root)
            return
        if not getattr(sys, "frozen", False) and not (HERE / "nbt_ssh_open.py").exists() \
                and not (HERE / "nbt_ssh_open.pyc").exists():
            messagebox.showerror(T("Скрипт відсутній"), T("Розмістіть nbt_ssh_open.py поряд з інтерфейсом"),
                                 parent=self.root)
            return
        self.result = None
        if action != "probe":                      # a probe may only finish what "open" began
            self.opening = action == "open"
        self.kept_context = self.validated_context if action in ("open", "probe") else None
        self.validated_context = None
        self.save_result_button.configure(state="disabled")
        if action in ("discover", "check"):        # open / probe leave the found-NBT line as it is
            self.nbt_status.put("Не перевірено" if action == "discover" else "Перевірка…")
        self.ssh_status.put("Не перевірено" if action == "discover" else "Перевірка…")
        self.phase.put(ACTIONS[action][0] + "…")
        self._append_log("")
        self._append_log("—— %s ——" % T(ACTIONS[action][0]))
        self.status_bar.put(ACTIONS[action][0] + "…")
        self._set_busy(True)
        self.thread = threading.Thread(target=self.runner, args=(action, arguments, self.events), daemon=True)
        self.thread.start()

    def finish(self, action, code, result):
        self._set_busy(False)
        self.result = dict(result, exit_code=code)
        self.save_result_button.configure(state="normal")
        self.updating = True
        try:
            gateways = result.get("gateways", [])
            if gateways:
                self.gateway_box.configure(values=gateways)
                if len(gateways) == 1:
                    self.values["gateway"].set(gateways[0])
            if result.get("gateway"):
                self.values["gateway"].set(result["gateway"])
            way = result.get("vpn")
            if way == "remote" and not self.vpn.get():
                self.vpn.set(True)
                self._append_log("⚠ " + T("Машина підключена до іншого ПК: галочку «Через VPN» увімкнено."))
            elif way == "cable" and self.vpn.get():
                self.vpn.set(False)
                self._append_log("⚠ " + T("Машина підключена кабелем до цього ПК: галочку «Через VPN» знято."))
            if result.get("hu_ip"):
                self.real_hu_ip = result["hu_ip"]
                self.auto_hu_ip = self.auto_hu_ip or way == "remote" or not self.values["hu_ip"].get().strip()
                # a relay that leads to another head unit must not be used by the other tabs
                host = "" if result.get("vpn_error") else result.get("ssh_host") or result["hu_ip"]
                self.values["hu_ip"].set(host)
                if host and not self.fix_host_edited:
                    self.fix["host"].set(host)
            if way == "remote" and result.get("ssh_host"):
                vpn_link.save_address(result["ssh_host"])
        finally:
            self.updating = False
        self._show_vpn()
        supported = supported_nbt_result(result)
        if action in ("discover", "check"):
            self.nbt_status.put("BTLD 00001275" if supported else "Не перевірено")
            self.validated_context = self._connection_context() if action == "check" and code in (0, 3) \
                and supported else None
        else:
            self.validated_context = getattr(self, "kept_context", None)
        self._update_open_button()
        verified = code == 0 and result.get("success") is True and result.get("ssh_banner_verified") is True
        port = result.get("ssh_port")
        if verified or port == "open":
            self.ssh_status.put("відкрито")
        elif port == "closed":
            self.ssh_status.put("закрито")
        elif action == "discover":
            self.ssh_status.put("Не перевірено")
        else:
            self.ssh_status.put("Немає відповіді")
        if action == "discover":
            self.phase.put("Пошук завершено" if gateways else "Шлюз не знайдено")
            if len(gateways) > 1 and self.vpn.get():
                remote = [g for g in gateways if not vpn_link.on_cable(g)]
                chosen = remote[0] if len(remote) == 1 else next(
                    (g for g in remote if g == vpn_link.load_address()), None)
            else:
                chosen = gateways[0] if len(gateways) == 1 else next(
                    (g for g in gateways if g.startswith("169.254.")), None)
            if chosen:
                self.updating = True
                try:
                    self.values["gateway"].set(chosen)
                finally:
                    self.updating = False
                text = T("Знайдено шлюз: %s") % chosen
                self._append_log(T("Шлюз знайдено — одразу зчитую IP NBT і стан SSH (тільки читання)."))
                self._later(200, "check")
            elif gateways:
                text = T("Знайдено кілька шлюзів. Вибери потрібний у полі «ENET ШЛЮЗ».")
                messagebox.showinfo(T("Кілька шлюзів ENET"),
                                    T("Знайдено кілька шлюзів ENET. Виберіть IP ZGW зі списку «ENET ШЛЮЗ» або введіть вручну."),
                                    parent=self.root)
            else:
                text = T("Машину через VPN не знайдено. Впиши в поле «ENET ШЛЮЗ» адресу, яку показує e.d.s://remote, "
                         "і натисни «Зчитати IP NBT».") if self.vpn.get() else \
                    T("Шлюз ENET не знайдено. Перевір підключення або вкажи IPv4 шлюзу.") + " " + \
                    T("Якщо машина підключена до іншого ПК, постав галочку «Через VPN».")
        elif verified:
            self.phase.put("Готово")
            text = (T("SSH уже був доступний; команди активації не надсилалися.") if result.get("already_open")
                    else T("Порт 22 повернув коректний банер SSH."))
        elif result.get("vpn_error"):
            self.phase.put("Зупинено")
            text = T(VPN_ERRORS[result["vpn_error"]])
            if "%s" in text:
                text = text % (result.get("hu_ip") or "?")
        elif result.get("vpn") == "no_remote" and (code == 3 or self.vpn.get()):
            self.phase.put("Перевірку завершено")
            text = T("За адресою шлюзу немає e.d.s://remote, тому SSH до NBT звідси недоступний. Запусти e.d.s://remote "
                     "на ПК біля машини, натисни там «Запустити прокид портів» і повтори пошук.")
        elif code == 3 and action == "check":
            self.phase.put("Перевірку завершено")
            if not supported:
                text = T("Підтримуваний BTLD не підтверджено. Активацію SSH заблоковано.")
            elif port == "closed":
                text = T("BTLD 00001275 перевірено. Можна натиснути «Відкрити SSH».")
            elif self._vpn_mode() == "off":
                text = T("NBT з цього ПК недоступна. Якщо машина підключена до іншого ПК, постав галочку «Через VPN».")
            elif self.vpn.get():
                text = T("Діагностика працює, але порт 22 NBT не відповідає навіть біля машини. Перевір там IP "
                         "магнітоли в e.d.s://remote або зачекай, поки NBT завантажиться.")
            else:
                text = T("BTLD 00001275 перевірено, але порт 22 NBT не відповідає. Перевір кабель ENET і повтори "
                         "перевірку.")
        elif action == "probe":
            self.phase.put("Готово")
            text = T("SSH закрито.") if port == "closed" else T("Стан SSH: %s") % (port or "?")
        else:
            self.phase.put("Зупинено")
            text = result.get("error") or T("SSH не підтверджено; дивіться журнал")
        if action == "open" and not (verified or port == "open") and self.values["hu_ip"].get().strip() \
                and not result.get("vpn_error"):
            self._later(3000, "probe")                 # sshd may need a few seconds
        self._append_log(T("Результат: ") + text)
        self.status_bar.put("Готово")
        self._set_status_dots()
        if self.opening and (verified or port == "open"):
            self.opening = False
            messagebox.showinfo(T("SSH відкрито"), T("SSH відкрито до перезавантаження NBT.\n\nПісля кожного "
                                                     "перезавантаження його потрібно відкривати заново."),
                                parent=self.root)
        self._show_link(result.get("link"))

    def _later(self, delay, action):
        """Run a follow-up tab-1 action later, unless anything changed meanwhile (new action, edited
        address, window closed)."""
        self._cancel_later()
        seq = self.op_seq
        context = self._connection_context()

        def go():
            self.later_job = None
            if seq == self.op_seq and not self.busy and context == self._connection_context():
                if action != "probe" or self.values["hu_ip"].get().strip():
                    self.start(action)
        self.later_job = self.root.after(delay, go)

    def _cancel_later(self):
        if getattr(self, "later_job", None):
            try:
                self.root.after_cancel(self.later_job)
            except tk.TclError:
                pass
            self.later_job = None

    def copy_ssh_details(self):
        host = self.values["hu_ip"].get().strip() or self.fix["host"].get().strip() or mediabt_fix.DEFAULT_HOST
        details = "Host: %s\nPort: %s\nUser: %s\nPassword: %s" % (
            host, self.fix["port"].get().strip(), self.fix["user"].get().strip(), self.fix["password"].get())
        self.root.clipboard_clear()
        self.root.clipboard_append(details)
        self.status_bar.put("SSH-дані скопійовано")
        self._append_log(T("SSH-дані скопійовано в буфер обміну."))

    # ---- tab 2 actions ---------------------------------------------------------------------------
    def start_fix(self, operation):
        if self.busy:
            return
        connection = {key: var.get().strip() for key, var in self.fix.items()}
        connection["password"] = self.fix["password"].get()
        connection.update(self._way())
        try:
            ipv4(connection["host"])
        except ValueError:
            messagebox.showerror(T("Перевірте параметри"), T("Некоректний IPv4 у полі «%s»") % "Host",
                                 parent=self.root)
            return
        if not connection["port"].isdigit() or not 0 < int(connection["port"]) < 65536:
            messagebox.showerror(T("Перевірте параметри"), T("Некоректний порт"), parent=self.root)
            return
        prompts = {
            "install": ("Встановити Apple Music FIX",
                        "Програма прочитає бібліотеку з NBT, збереже копію на ПК і на NBT, пропатчить, перевірить "
                        "контрольні суми й замінить файл.\n\nМашина має стояти, запалювання ввімкнене, стабільне "
                        "живлення.\n\nПродовжити?"),
            "ram_test": ("Встановлення Apple Music FIX у RAM",
                         "Диск NBT не змінюється: патчена копія працює з RAM до перезапуску магнітоли.\n\n"
                         "Спочатку ВИМКНИ Bluetooth на iPhone, потім натисни «Встановити». Драйвер BT-аудіо буде перезапущено."),
            "revert": ("Відкат", "Повернути оригінальну бібліотеку на NBT?"),
        }
        if operation in prompts and not messagebox.askokcancel(
                T(prompts[operation][0]), T(prompts[operation][1]), parent=self.root,
                yes=T("Повернути" if operation == "revert" else "Встановити"), danger=operation == "revert"):
            return
        self.result = None
        self.save_result_button.configure(state="disabled")
        self.previous_fix_state = (self.fix_state.key,) + tuple(self.fix_state.args)
        self.previous_fix_dot = self.fix_dot.cget("fg")
        if operation == "media":
            self.media_dot.configure(fg=D_AMBER)
            self.fix_media.put("Виконується…")
        else:
            self.fix_state.put("Виконується…")
            self.fix_dot.configure(fg=D_AMBER)
        self.fix_message.put(FIX_ACTIONS[operation] + "…")
        self.status_bar.put(FIX_ACTIONS[operation] + "…")
        self._append_log("")
        self._append_log("—— %s · %s ——" % (T(FIX_ACTIONS[operation]), connection["host"]))
        self._set_busy(True)
        self.thread = threading.Thread(target=fix_worker, args=(operation, connection, self.events), daemon=True)
        self.thread.start()

    def finish_fix(self, operation, result):
        self._set_busy(False)
        self.result = result
        self.save_result_button.configure(state="normal")
        state = result.get("state")
        if operation == "media":
            if result.get("success"):
                self.fix_media.put("%s", result.get("message", ""))
            else:
                self.fix_media.put("Помилка")
                self.fix_message.put("%s", result.get("message", ""))
            colour = {"a2dp": D_OK, "ipod_bt": D_RED, "none": D_GREY}.get(result.get("media"), D_AMBER)
            self.media_dot.configure(fg=colour if result.get("success") else D_RED)
            self.fix_state.put(self.previous_fix_state[0], *self.previous_fix_state[1:])
            self.fix_dot.configure(fg=self.previous_fix_dot)
            self._append_log(("✔ " if result.get("success") else "✖ ") + result.get("message", ""))
            self.status_bar.put("Готово")
            self._after_operation(result)
            return
        if result.get("success"):
            self.fix_state.put({"patched": "Apple Music FIX встановлено", "original": "Оригінал (без Apple Music FIX)",
                                "unknown": "Невідома версія"}.get(state, "Готово"))
            if state == "original" and result.get("ram_test"):
                self.fix_state.put("Тест Apple Music FIX у RAM активний")
            self.fix_dot.configure(fg=D_OK if state == "patched" or result.get("ram_test") else
                                   D_RED if state == "unknown" else D_GREY)
            self._append_log("✔ " + result.get("message", ""))
        else:
            self.fix_state.put("Помилка")
            self.fix_dot.configure(fg=D_RED)
            self._append_log("✖ " + T("Зупинено. Подробиці вище в журналі."))
        backup = result.get("backup")
        if backup:
            self.fix_backup.put({"ok": "Бекап на NBT: є ✔", "missing": "Бекап на NBT: немає",
                                 "bad": "Бекап на NBT: пошкоджений ✖"}[backup])
        self.fix_message.put("%s", result.get("message", ""))
        self.status_bar.put("Готово")
        self._after_operation(result)

    # ---- tab 3 actions ---------------------------------------------------------------------------
    def start_loc(self, operation, profile=None):
        """profile: the database picked in _choose_base, after the question below was already answered"""
        if self.busy:
            return
        connection = {key: var.get().strip() for key, var in self.fix.items()}
        connection["password"] = self.fix["password"].get()
        connection.update(self._way())
        try:
            ipv4(connection["host"])
        except ValueError:
            messagebox.showerror(T("Перевірте параметри"), T("Некоректний IPv4 у полі «%s»") % "Host",
                                 parent=self.root)
            return
        if not connection["port"].isdigit() or not 0 < int(connection["port"]) < 65536:
            messagebox.showerror(T("Перевірте параметри"), T("Некоректний порт"), parent=self.root)
            return
        variant = self.loc_variant.get()
        which = T("«Русский»") if variant == "slot17" else T("«English UK»")
        prompts = {
            "install": ("Залити українську",
                        "Програма перевірить базу й заводську копію, збереже поточний text.db на ПК "
                        "і замінить файл після перевірки. Мова %s стане українською; решта "
                        "мов лишаться.\n\nМашина має стояти, запалювання ввімкнене, стабільне живлення.\n\nПродовжити?"),
            "revert": ("Повернути сток", "Повернути заводський text.db на NBT?"),
        }
        if operation in prompts and profile is None:
            title, body = prompts[operation]
            body = ((T(body) % which) if "%s" in body else T(body)) + self._vpn_warning()
            if not messagebox.askokcancel(T(title), body, parent=self.root,
                                          yes=T("Повернути" if operation == "revert" else "Встановити"),
                                          danger=operation == "revert"):
                return
        self.result = None
        self.save_result_button.configure(state="disabled")
        if operation not in ("check", "save"):
            self.loc_state.put("Виконується…")
            self.loc_dot.configure(fg=D_AMBER)
        self.loc_message.put(LOC_ACTIONS[operation] + "…")
        self.status_bar.put(LOC_ACTIONS[operation] + "…")
        self._append_log("")
        self._append_log("—— %s · %s ——" % (T(LOC_ACTIONS[operation]), connection["host"]))
        self._set_busy(True)
        self.thread = threading.Thread(target=loc_worker, args=(operation, connection, variant, profile, self.events),
                                       daemon=True)
        self.thread.start()

    def finish_loc(self, operation, result):
        self._set_busy(False)
        self.result = result
        self.save_result_button.configure(state="normal")
        if result.get("choose"):
            self._choose_base(operation, result["choose"])
            return
        if operation == "save":                  # only a copy: the state shown above stays as it was
            self._append_log(("✔ " if result.get("success") else "✖ ") + result.get("message", ""))
            self.loc_message.put("%s", result.get("message", ""))
            self.status_bar.put("Готово")
            self._after_operation(result)
            return
        state = result.get("state")
        if state == "several":
            self._show_bases(result["bases"])
            self._append_log("✔ " + result["message"])
            self.loc_message.put("%s", "\n".join([self._base_line(b) for b in result["bases"]] + [result["message"]]))
            self.status_bar.put("Готово")
            return
        if result.get("success"):
            state_key = {"installed": "Українська встановлена", "orig": "Заводський (сток)",
                         "other": "Інший text.db"}.get(state, "Готово")
            profile = result.get("profile")
            if profile in textdb_loc.PROFILES:
                self.loc_state.put("%s · %s", textdb_loc.PROFILES[profile]["name"], T(state_key))
            else:
                self.loc_state.put(state_key)
            self.loc_dot.configure(fg=D_OK if state == "installed" else
                                   D_GREY if state == "orig" else D_AMBER)
            self._append_log("✔ " + result.get("message", ""))
        else:
            self.loc_state.put("Помилка")
            self.loc_dot.configure(fg=D_RED)
            self._append_log("✖ " + T("Зупинено. Подробиці вище в журналі."))
        backup = result.get("backup")
        if backup:
            self.loc_backup.put({"ok": "Бекап на NBT: є ✔", "istep": "Бекап: заводська копія istep ✔",
                                 "missing": "Бекап на NBT: немає"}[backup])
        self.loc_message.put("%s", result.get("message", ""))
        self.status_bar.put("Готово")
        self._after_operation(result)

    @staticmethod
    def _base_line(base):
        """BMW i · ro/bmwi/db/text.db · factory"""
        state = T({"installed": "українська", "orig": "заводська"}.get(base["state"], "невідома, змінювати не можна"))
        line = "%s · ro/%s/db/text.db · %s" % (textdb_loc.PROFILES[base["profile"]]["name"],
                                                  textdb_loc.PROFILES[base["profile"]]["folder"], state)
        return line + (" · " + T("iDrive, ймовірно, читає цю") if base["active"] else "")

    def _show_bases(self, bases):
        self.loc_state.put("На NBT кілька баз")
        self.loc_dot.configure(fg=D_OK if any(b["state"] == "installed" for b in bases) else D_GREY)
        backups = [b["backup"] for b in bases if b.get("backup") and b["state"] != "other"]
        if backups:
            self.loc_backup.put("Бекап на NBT: немає" if "missing" in backups else
                                "Бекап: заводська копія istep ✔" if "istep" in backups else "Бекап на NBT: є ✔")

    def _choose_base(self, operation, bases):
        """Several databases on the NBT: nothing is written until one is picked."""
        self._show_bases(bases)
        self.status_bar.put("Готово")
        text = T("На NBT кілька баз text.db. Українську покаже лише та, яку читає iDrive цієї машини: BMW бере bmw, "
                 "BMW i бере bmwi. Зміниться тільки вибрана база.")
        if not any(b["active"] for b in bases):
            text += "\n\n" + T("Яку з них читає iDrive, визначити не вдалося.")
        picked = messagebox.choose(T("Яку базу змінити?"), text,
                                   [(b["profile"], self._base_line(b), b["state"] != "other") for b in bases],
                                   parent=self.root, yes=T("Повернути" if operation == "revert" else "Встановити"),
                                   danger=operation == "revert")
        if picked is None:
            self.loc_message.put("Базу не вибрано. Нічого не змінено.")
            self._append_log(T("Базу не вибрано. Нічого не змінено."))
            return
        self.start_loc(operation, picked)

    # ---- tab 4: xDrive mode ------------------------------------------------------------------------
    def start_xd(self, operation):
        if self.busy:
            return
        ssh = {key: var.get().strip() for key, var in self.fix.items()}
        ssh["password"] = self.fix["password"].get()
        ssh.update(self._way())
        try:
            ipv4(ssh["host"])
        except ValueError:
            messagebox.showerror(T("Перевірте параметри"), T("Некоректний IPv4 (Host NBT)."), parent=self.root)
            return
        if not ssh["port"].isdigit() or not 0 < int(ssh["port"]) < 65536:
            messagebox.showerror(T("Перевірте параметри"), T("Некоректний порт"), parent=self.root)
            return
        prompts = {
            "rwd": ("xDrive OFF (RWD)", "Вимкнути передній привід (xDrive OFF)?\n\nNBT спершу перевірить: машина в "
                    "списку перевірених, швидкість 0, P, двигун працює. Зміна поведінки машини — тільки трек / "
                    "приватна територія. Можливі попередження DSC на приладці."),
            "install": ("Встановити xDrive mode", "Програма прочитає блоки машини через NBT, завантажить плагін на NBT, "
                        "перевірить контрольні суми, прибере старий Drift mode і запропонує перезавантажити NBT."
                        "\n\nПродовжити?"),
            "uninstall": ("Видалити з NBT", "Видалити плагін xDrive mode з NBT?"),
        }
        if operation in prompts:
            title, body = prompts[operation]
            if not messagebox.askokcancel(T(title), T(body), parent=self.root,
                                          yes=T({"rwd": "Вимкнути", "install": "Встановити"}.get(operation, "Видалити")),
                                          danger=operation != "install"):
                return
        self.result = None
        self.save_result_button.configure(state="disabled")
        self.xd_message.put(XD_ACTIONS[operation] + "…")
        self.status_bar.put(XD_ACTIONS[operation] + "…")
        self._append_log("")
        self._append_log("—— %s ——" % T(XD_ACTIONS[operation]))
        self._set_busy(True)
        ctx = {"ssh": ssh}
        self.thread = threading.Thread(target=xd_worker, args=(operation, ctx, self.events), daemon=True)
        self.thread.start()

    def finish_xd(self, operation, result):
        self._set_busy(False)
        self.result = result
        self.save_result_button.configure(state="normal")
        kind = result.get("kind")
        if kind:
            self.xd_kind = kind
            self.xd_state.put({"verified": "Підтримується", "readonly": "Тільки читання — машини немає в списку",
                               "unsupported": "Блоки не відповіли", "nolink": "Немає зв'язку з машиною"}[kind])
            self.xd_dot.configure(fg={"verified": D_OK, "readonly": D_AMBER, "unsupported": D_RED,
                                      "nolink": D_RED}[kind])
        if result.get("car_lines"):
            self.xd_car.set("\n".join(result["car_lines"]))
        plugin = result.get("plugin")
        if plugin:
            self.xd_plugin.put({"installed": "Плагін на NBT: встановлено ✔", "absent": "Плагін на NBT: немає",
                                   "partial": "Плагін на NBT: неповний — встанови ще раз"}[plugin])
        self._append_log(("✔ " if result.get("success") else "✖ ") + result.get("message", ""))
        if result.get("success"):
            self.xd_reason.put("")
            self.xd_reason_label.pack_forget()
            self.xd_car_label.configure(height=100)
            self.xd_message.put("%s", result.get("message", ""))
        else:
            self.xd_reason.put("Причина: %s", result.get("message", "") or T("дивіться журнал"))
            self.xd_reason_label.pack(anchor="w", fill="x", before=self.xd_car_label)
            self.xd_car_label.configure(height=56)        # the reason line takes the room: page height stays
            self.xd_message.put("")
            if operation == "detect" and not kind:
                self.xd_state.put("Машину не визначено")
                self.xd_dot.configure(fg=D_RED)
        self.status_bar.put("Готово")
        self._after_operation(result)

    # ---- files -----------------------------------------------------------------------------------
    def save_log(self):
        path = filedialog.asksaveasfilename(parent=self.root, title=T("Зберегти журнал"), defaultextension=".txt",
                                            initialfile="NBT_log_%s.txt" % datetime.now().strftime("%Y%m%d-%H%M"),
                                            filetypes=[(T("Текст"), "*.txt")])
        if not path:
            return
        try:
            Path(path).write_text("\n".join(self.lines) + "\n", encoding="utf-8")
        except OSError as exc:
            messagebox.showerror(T("Помилка збереження"), str(exc), parent=self.root)

    def save_result(self):
        if self.result is None:
            return
        path = filedialog.asksaveasfilename(parent=self.root, title=T("Зберегти звіт"), defaultextension=".json",
                                            initialfile="NBT_result.json", filetypes=[("JSON", "*.json")])
        if not path:
            return
        try:
            Path(path).write_text(json.dumps(self.result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        except OSError as exc:
            messagebox.showerror(T("Помилка збереження"), str(exc), parent=self.root)

    def _after_operation(self, result):
        self._show_link(result.get("link"))
        self._offer_reboot(result)

    def _show_link(self, problem):
        """SSH is closed or the car is not there: a window says so and leads to the first tab."""
        if problem not in LINK_WINDOWS:
            return
        if self.ssh_status.key == "відкрито":    # no longer true: the first tab must read everything again
            self.ssh_status.put("Потрібна перевірка")
            self._set_status_dots()
        title, text = LINK_WINDOWS[problem]
        if self.tabs.select() == 0:
            messagebox.showerror(T(title), T(text), parent=self.root)
        elif messagebox.askokcancel(T(title), T(text), parent=self.root, yes=T("Вкладка SSH"), no=T("Закрити"),
                                    error=True):
            self.tabs.select(0)

    def _offer_reboot(self, result):
        """After a change that iDrive picks up at its next start. HmiMain3D is never stopped on its own."""
        if not (result.get("success") and result.get("restart")):
            return
        if messagebox.askokcancel(T("Перезавантажити NBT"), result.get("message", "") + "\n\n" + T(
                "Перезавантажити NBT зараз через ENET? Займає ~1–2 хв, музика й навігація на цей час вимкнуться."
                "\n\nЯкщо ні — зміни з'являться, коли машина засне й прокинеться.") + "\n\n" + T(REBOOT_NOTE),
                parent=self.root, yes=T("Перезавантажити"), no=T("Пізніше"), danger=True):
            self.start_reboot(confirmed=True)

    def start_reboot(self, confirmed=False):
        if self.busy:
            return
        gateway = self.values["gateway"].get().strip()
        try:
            if gateway:
                ipv4(gateway)
        except ValueError:
            messagebox.showerror(T("Перевірте параметри"), T("Некоректний IPv4 у полі «%s»") % T("Шлюз ZGW"),
                                 parent=self.root)
            return
        if not confirmed and not messagebox.askokcancel(T("Перезавантажити NBT"), T(
                "NBT отримає по діагностиці (ENET) команду ECU Reset 11 01 (hard reset) і повністю "
                "перезавантажиться, як після відключення живлення. Займає ~1–2 хв, музика й навігація на цей "
                "час вимкнуться.\n\nПродовжити?") + "\n\n" + T(REBOOT_NOTE), parent=self.root,
                yes=T("Перезавантажити"), danger=True):
            return
        self._append_log("")
        self._append_log("—— %s ——" % T("Перезавантаження NBT"))
        self.status_bar.put("Перезавантаження…")
        self._set_busy(True)
        self.thread = threading.Thread(target=reboot_worker, args=(gateway, self.events), daemon=True)
        self.thread.start()

    def finish_reboot(self, result):
        self._set_busy(False)
        self._append_log(("✔ " if result.get("success") else "✖ ") + result.get("message", ""))
        if result.get("success"):
            self.validated_context = None
            self.nbt_status.put("Перезавантаження…")
            self.ssh_status.put("Не перевірено")
            self._update_open_button()
            self._set_status_dots()
        self.status_bar.put("Готово")
        if result.get("link"):
            self._show_link("no_vpn" if self.vpn.get() else result["link"])
        elif not result.get("success"):              # the button is on several tabs: say it where the user is
            messagebox.showerror(T("NBT не перезавантажено"), result.get("message", "") + "\n\n" + T(
                "Зроби це вручну: дай машині заснути або утримуй кнопку живлення iDrive ~30 с. Ніколи не "
                "використовуй на NBT команду shutdown."), parent=self.root)

    def close(self):
        if messagebox.dismiss():
            return
        if self.busy:
            messagebox.showinfo(T("Операція виконується"),
                                T("Дочекайтеся завершення мережевої операції, перш ніж закривати вікно."),
                                parent=self.root)
            return
        for job in (self.after_id, self.later_job, self.icon_job):
            if job:
                try:
                    self.root.after_cancel(job)
                except tk.TclError:
                    pass
        self.root.destroy()


def worker_entry(output, arguments):
    with Path(output).open("w", encoding="utf-8", buffering=1) as stream:
        with contextlib.redirect_stdout(stream), contextlib.redirect_stderr(stream):
            try:
                import nbt_ssh_open
                nbt_net.install(nbt_ssh_open)      # gateway discovery over every adapter
                return run_cli(arguments)
            except Exception:
                import traceback
                traceback.print_exc()
                return 2


def main(argv=None):
    arguments = list(sys.argv[1:] if argv is None else argv)
    if arguments and arguments[0] == "--nbt-worker":
        if len(arguments) < 3:
            return 2
        return worker_entry(arguments[1], arguments[2:])
    if arguments and arguments[0] in ("--selftest", "--fix-cli") and sys.stdout is not None:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if arguments and arguments[0] == "--selftest":
        import platform
        interpreter = tk.Tcl()
        print("NBT tool", VERSION, "| Python", platform.python_version(), platform.architecture()[0])
        print("Tcl", interpreter.eval("info patchlevel"), "| mediabt patch sizes:",
              [len(bytes.fromhex(p[1])) for p in mediabt_fix.PATCHES])
        sums = []
        for name in xdrive_mode.PLUGIN_FILES:
            path = xdrive_mode.resource("xdrive/" + name)
            sums.append("%s=%s" % (name, xdrive_mode.posix_cksum(path.read_bytes()) if path.exists() else "MISSING"))
        lib = xdrive_mode.resource("xdrive/libNbtXdMode.so")
        car = lib.exists() and b"/fs/ram3/nbt-xdmode.log" in lib.read_bytes()
        print("xDrive plugin:", "car build" if car else "NOT the car build", "|", " ".join(sums))
        fonts = Path(getattr(sys, "_MEIPASS", None) or HERE) / "fonts"
        print("UI: customtkinter", ctk.__version__, "| fonts:",
              " ".join("%s=%s" % (n, "ok" if (fonts / n).exists() else "MISSING") for n in FONT_FILES),
              "| icon:", "ok" if (fonts.parent / "nbt_tool.ico").exists() else "MISSING")
        problems = [n for n in FONT_FILES if not (fonts / n).exists()]
        if not (fonts.parent / "nbt_tool.ico").exists():
            problems.append("nbt_tool.ico")
        if not car or "MISSING" in " ".join(sums):
            problems.append("xDrive plugin")
        try:
            apps_bad = []
            for app in apps_mode.load_index()["apps"]:
                for f in app["files"]:
                    path = apps_mode.resource("apps/%s/%s" % (app["plugin"], f["name"]))
                    if not path.exists() or apps_mode.posix_cksum(path.read_bytes()) != f["cksum"]:
                        apps_bad.append(app["plugin"] + "/" + f["name"])
            print("iDrive apps:", len(apps_mode.load_index()["apps"]), "| bad files:", " ".join(apps_bad) or "none")
            if apps_bad:
                problems.append("iDrive apps")
        except Exception as exc:
            print("iDrive apps: MISSING", exc)
            problems.append("iDrive apps")
        variants = []
        for profile in textdb_loc.PROFILES:
            for key in textdb_loc.VARIANTS:
                try:
                    textdb_loc.load_variant(key, profile)
                    variants.append("%s/%s=ok" % (profile, key))
                except Exception as exc:
                    variants.append("%s/%s=MISSING" % (profile, key))
                    problems.append("text.db %s/%s (%s)" % (profile, key, exc))
        try:
            import paramiko
            ssh = "paramiko %s" % paramiko.__version__
        except Exception as exc:
            ssh = "paramiko MISSING"
            problems.append("paramiko (%s)" % exc)
        print("Ukrainian text.db:", " ".join(variants), "|", ssh)
        print("SELFTEST", "OK" if not problems else "FAILED: " + "; ".join(problems))
        return 0 if not problems else 1
    if arguments and arguments[0] == "--fix-cli" and len(arguments) == 6:
        result = mediabt_fix.run_operation(arguments[1], arguments[2], int(arguments[3]), arguments[4], arguments[5],
                                           lambda line: print(line, flush=True))
        print(json.dumps(result, ensure_ascii=False))
        return 0 if result.get("success") else 1
    load_fonts()
    ctk.set_appearance_mode("dark")
    prepare_scaling()
    root = ctk.CTk()
    NbtToolWindow(root)
    root.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
