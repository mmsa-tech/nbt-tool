# SPDX-License-Identifier: GPL-3.0-only
"""The program's own pop-up windows instead of the Windows message boxes.

Same names as in tkinter.messagebox, so the window calls them the same way: showinfo, showerror, askokcancel.
choose() asks to pick one of several.
A window in the program's style opens over the darkened program and waits for an answer. Esc is "no"; Enter is
"yes" except in a dangerous question (danger=True), where only a click on the button counts."""
import ctypes
import os
import tkinter as tk
import tkinter.font

import customtkinter as ctk

from nbt_i18n import T

ORANGE, ORANGE_HOVER, ORANGE_INK = "#F0592A", "#FF6B3D", "#1A0A04"
RED, RED_HOVER = "#C93A2C", "#DE4A3A"
CARD, EDGE, TILE, INK, TEXT = "#17171B", "#3A3A42", "#202026", "#ECECEF", "#C9C9CF"
WIDTH = 520
_open = []                                       # the window on screen now, if any
_fonts = {}
_picked = {}                                     # one variable per program window, kept for the same reason as fonts


def _font(root, name):
    """Made once and kept until the program ends. A font dropped with its window could be cleaned up by Python in
    a worker thread, and that call into Tk froze the program."""
    if (root, name) not in _fonts:
        families = set(tkinter.font.families(root))
        head, body = "Exo 2" if "Exo 2" in families else "Segoe UI", "Inter" if "Inter" in families else "Segoe UI"
        _fonts[root, name] = ctk.CTkFont(*{"title": (head, 21, "bold"), "text": (body, 13), "yes": (head, 16, "bold"),
                                           "no": (head, 16)}[name])
    return _fonts[root, name]


def _own(window, owner):
    """Tell Windows that the window belongs to the owner: it then stays above it and is minimised and restored with it.

    Tk's transient() does not do that for a window without a frame. Without it another program could push the window
    under the darkened program, which then took no clicks and had nothing to answer."""
    if os.name != "nt":
        return
    user32 = ctypes.WinDLL("user32")
    setter = getattr(user32, "SetWindowLongPtrW", user32.SetWindowLongW)
    setter.argtypes, setter.restype = (ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p), ctypes.c_void_p
    setter(int(window.wm_frame(), 16), -8, int(owner.wm_frame(), 16))       # GWLP_HWNDPARENT


class _Window(tk.Toplevel):
    """Without a frame of its own. CustomTkinter calls the two methods when the screen scale changes."""

    def __init__(self, root, colour):
        super().__init__(root, bg=colour)
        self.withdraw()
        self.overrideredirect(True)
        self.transient(root)

    def block_update_dimensions_event(self):
        pass

    def unblock_update_dimensions_event(self):
        pass


class Dialog:
    def __init__(self, root, title, text, yes, no=None, danger=False, error=False, options=()):
        self.root, self.answer = root, False
        accent, hover, ink = (RED, RED_HOVER, "#FFFFFF") if danger or error else (ORANGE, ORANGE_HOVER, ORANGE_INK)
        self.shade = _Window(root, "#000000")
        self.shade.attributes("-alpha", 0.6)
        self.top = _Window(root, CARD)
        card = ctk.CTkFrame(self.top, fg_color=CARD, border_color=EDGE, border_width=2, corner_radius=0)
        card.pack(fill="both", expand=True)
        tk.Frame(card, bg=accent, width=6, bd=0, highlightthickness=0).pack(side="left", fill="y")
        inner = ctk.CTkFrame(card, fg_color="transparent")
        inner.pack(fill="both", expand=True, padx=24, pady=(18, 20))
        ctk.CTkLabel(inner, text=title, font=_font(root, "title"), text_color=INK, anchor="w",
                     justify="left", wraplength=WIDTH - 60).pack(fill="x")
        ctk.CTkLabel(inner, text=text, font=_font(root, "text"), text_color=TEXT, anchor="w", justify="left",
                     wraplength=WIDTH - 60, width=WIDTH - 60).pack(fill="x", pady=(10, 20))
        self.options = {}
        if options:
            if root not in _picked:
                _picked[root] = tk.StringVar(root)
            self.picked = _picked[root]
            self.picked.set("")
        for value, label, enabled in options:
            button = ctk.CTkRadioButton(inner, text=label, value=value, variable=self.picked, font=_font(root, "text"),
                                        text_color=INK, text_color_disabled="#77777F", fg_color=accent, hover_color=hover,
                                        border_color=EDGE, radiobutton_width=20, radiobutton_height=20,
                                        border_width_unchecked=2, border_width_checked=6,
                                        state="normal" if enabled else "disabled",
                                        command=lambda: self.yes.configure(state="normal"))
            button.pack(fill="x", anchor="w", pady=(0, 14))
            self.options[value] = button
        row = ctk.CTkFrame(inner, fg_color="transparent")
        row.pack(fill="x")
        self.yes = ctk.CTkButton(row, text=yes, command=lambda: self.close(True), font=_font(root, "yes"), height=42, width=150,
                                 corner_radius=4, fg_color=accent, hover_color=hover, text_color=ink)
        self.yes.pack(side="right")
        if options:
            self.yes.configure(state="disabled")  # nothing is picked in advance
        if no:
            self.no = ctk.CTkButton(row, text=no, command=self.close, font=_font(root, "no"), height=42, width=150,
                                    corner_radius=4, fg_color="transparent", hover_color=TILE, border_color=EDGE,
                                    border_width=2, text_color=INK)
            self.no.pack(side="right", padx=(0, 10))
        self.top.bind("<Escape>", lambda e: self.close())
        if not danger:
            self.top.bind("<Return>", lambda e: self.yes.invoke())
        self.follow = root.bind("<Configure>", self._place, add="+")
        self.back = root.bind("<FocusIn>", self._front, add="+")

    def _place(self, event=None):
        """Over the program, also when it is moved or resized."""
        if event is not None and event.widget is not self.root:
            return
        x, y, w, h = self.root.winfo_rootx(), self.root.winfo_rooty(), self.root.winfo_width(), self.root.winfo_height()
        self.shade.geometry("%dx%d+%d+%d" % (w, h, x, y))
        width, height = self.top.winfo_reqwidth(), self.top.winfo_reqheight()
        self.top.geometry("%dx%d+%d+%d" % (width, height, x + (w - width) // 2, y + max(0, (h - height) // 2)))

    def _front(self, event):
        """The program was opened again from the taskbar: the keys go to the window that waits for an answer."""
        if event.widget is self.root and _open and _open[-1] is self and self.top.winfo_exists():
            self.top.lift(self.shade)
            self.top.focus_force()

    def close(self, answer=False):
        self.answer = answer
        self.top.destroy()

    def show(self):
        before = self.root.focus_get()
        _open.append(self)
        try:
            self.top.update_idletasks()
            self._place()
            self.shade.deiconify()
            self.top.deiconify()
            _own(self.shade, self.root)
            _own(self.top, self.shade)
            self.top.lift(self.shade)
            self.top.grab_set()                  # nothing behind it can be pressed
            self.top.focus_force()
            self.root.wait_window(self.top)
        finally:
            _open.remove(self)
            try:
                self.root.unbind("<Configure>", self.follow)
                self.root.unbind("<FocusIn>", self.back)
                self.shade.destroy()
                if before is not None and before.winfo_exists():
                    before.focus_set()
            except tk.TclError:
                pass                             # the program itself is gone
        return self.answer


def dismiss():
    """The program's own X while a window is open: answer "no" to it. True if there was one."""
    if not _open:
        return False
    _open[-1].close()
    return True


def showinfo(title, text, parent):
    Dialog(parent, title, text, T("Зрозуміло")).show()


def showerror(title, text, parent):
    Dialog(parent, title, text, T("Зрозуміло"), error=True).show()


def askokcancel(title, text, parent, yes=None, no=None, danger=False, error=False):
    return Dialog(parent, title, text, yes or T("Продовжити"), no or T("Скасувати"), danger, error).show()


def choose(title, text, options, parent, yes, danger=False):
    """options: (value, label, can be picked). -> the picked value, None after "no"."""
    dialog = Dialog(parent, title, text, yes, T("Скасувати"), danger, options=options)
    return (dialog.picked.get() or None) if dialog.show() else None
