"""Reusable White & Brown styled widgets for FireGuard AI."""
import tkinter as tk
from tkinter import ttk

import customtkinter as ctk
import cv2
from PIL import Image

from config import COLORS as C, FONT_FAMILY
from core.detector import level_color


# CTkFrame requests a 200x200 default size, which inflates content-sized frames. Default to 1x1 so that
# frames shrink to their children; explicit width/height arguments are still honoured.
_orig_frame_init = ctk.CTkFrame.__init__


def _frame_init(self, master, width=1, height=1, *args, **kwargs):
    _orig_frame_init(self, master, width, height, *args, **kwargs)


ctk.CTkFrame.__init__ = _frame_init


def font(size=13, weight="normal"):
    return ctk.CTkFont(family=FONT_FAMILY, size=size, weight=weight)


def apply_ttk_style():
    s = ttk.Style()
    s.theme_use("clam")
    s.configure("FG.Treeview", background=C["card"], fieldbackground=C["card"], foreground=C["text"],
                rowheight=32, borderwidth=0, font=(FONT_FAMILY, 10))
    s.configure("FG.Treeview.Heading", background=C["primary"], foreground="white", relief="flat",
                font=(FONT_FAMILY, 10, "bold"), padding=8)
    s.map("FG.Treeview", background=[("selected", C["secondary"])], foreground=[("selected", "white")])
    s.map("FG.Treeview.Heading", background=[("active", C["primary_dark"])])
    s.configure("FG.Vertical.TScrollbar", background=C["secondary"], troughcolor=C["bg_alt"], borderwidth=0,
                arrowcolor="white")


# ------------------------------------------------------------------ basic widgets
class Card(ctk.CTkFrame):
    def __init__(self, master, **kw):
        kw.setdefault("fg_color", C["card"])
        kw.setdefault("corner_radius", 16)
        kw.setdefault("border_width", 1)
        kw.setdefault("border_color", C["border"])
        super().__init__(master, **kw)


def button(master, text, command=None, kind="primary", width=140, height=38, **kw):
    styles = {
        "primary": dict(fg_color=C["primary"], hover_color=C["primary_dark"], text_color="white"),
        "secondary": dict(fg_color=C["secondary"], hover_color=C["primary"], text_color="white"),
        "outline": dict(fg_color="transparent", hover_color=C["bg_alt"], text_color=C["primary"],
                        border_width=1, border_color=C["primary"]),
        "danger": dict(fg_color=C["fire"], hover_color="#BF360C", text_color="white"),
    }
    st = styles[kind]
    st.update(kw)
    return ctk.CTkButton(master, text=text, command=command, width=width, height=height, corner_radius=10,
                         font=font(13, "bold"), **st)


def entry(master, width=200, placeholder="", **kw):
    return ctk.CTkEntry(master, width=width, height=36, corner_radius=8, fg_color="white",
                        border_color=C["border"], text_color=C["text"], placeholder_text=placeholder,
                        placeholder_text_color=C["text2"], font=font(13), **kw)


def option_menu(master, values, command=None, width=170, **kw):
    return ctk.CTkOptionMenu(master, values=values, command=command, width=width, height=36, corner_radius=8,
                             fg_color=C["primary"], button_color=C["primary_dark"],
                             button_hover_color=C["primary_dark"], dropdown_fg_color=C["card"],
                             dropdown_text_color=C["text"], dropdown_hover_color=C["bg_alt"],
                             text_color="white", font=font(13), **kw)


def slider(master, from_, to, command=None, **kw):
    return ctk.CTkSlider(master, from_=from_, to=to, command=command, progress_color=C["primary"],
                         button_color=C["primary_dark"], button_hover_color=C["primary"],
                         fg_color=C["bg_alt"], **kw)


def switch(master, text, **kw):
    return ctk.CTkSwitch(master, text=text, progress_color=C["primary"], button_color="white",
                         button_hover_color=C["bg_alt"], fg_color=C["secondary"], text_color=C["text"],
                         font=font(13), **kw)


def label(master, text, size=13, weight="normal", color=None, **kw):
    return ctk.CTkLabel(master, text=text, font=font(size, weight), text_color=color or C["text"], **kw)


def section_title(master, text):
    return label(master, text, 16, "bold")


class StatusBadge(ctk.CTkLabel):
    def __init__(self, master, text="NORMAL", **kw):
        kw.setdefault("width", 120)
        kw.setdefault("height", 30)
        super().__init__(master, text=text, corner_radius=14, text_color="white", font=font(13, "bold"),
                         fg_color=C["normal"], **kw)

    def set_level(self, level, text=None):
        color = C["secondary"] if level == "PAUSED" else level_color(level)
        self.configure(text=text or level, fg_color=color)


class StatCard(Card):
    def __init__(self, master, title, value="0", accent=None, sub=""):
        super().__init__(master)
        bar = ctk.CTkFrame(self, width=5, corner_radius=3, fg_color=accent or C["primary"])
        bar.pack(side="left", fill="y", padx=(12, 0), pady=14)
        box = ctk.CTkFrame(self, fg_color="transparent")
        box.pack(side="left", fill="both", expand=True, padx=14, pady=12)
        label(box, title, 12, color=C["text2"]).pack(anchor="w")
        self.value = label(box, value, 26, "bold", color=accent or C["primary"])
        self.value.pack(anchor="w")
        self.sub = label(box, sub, 11, color=C["text2"])
        self.sub.pack(anchor="w")

    def set(self, value, sub=None):
        self.value.configure(text=str(value))
        if sub is not None:
            self.sub.configure(text=sub)


class Page(ctk.CTkFrame):
    """Base page: title header + (scrollable) body."""

    def __init__(self, master, app, title, subtitle="", scroll=True):
        super().__init__(master, fg_color=C["bg"], corner_radius=0)
        self.app = app
        head = ctk.CTkFrame(self, fg_color="transparent")
        head.pack(fill="x", padx=30, pady=(24, 8))
        txt = ctk.CTkFrame(head, fg_color="transparent")
        txt.pack(side="left")
        label(txt, title, 26, "bold").pack(anchor="w")
        if subtitle:
            label(txt, subtitle, 13, color=C["text2"]).pack(anchor="w")
        self.header_right = ctk.CTkFrame(head, fg_color="transparent")
        self.header_right.pack(side="right")
        if scroll:
            self.body = ctk.CTkScrollableFrame(self, fg_color=C["bg"], corner_radius=0,
                                               scrollbar_button_color=C["secondary"],
                                               scrollbar_button_hover_color=C["primary"])
        else:
            self.body = ctk.CTkFrame(self, fg_color=C["bg"], corner_radius=0)
        self.body.pack(fill="both", expand=True, padx=(22, 12), pady=(0, 14))

    def on_show(self):
        pass

    def on_hide(self):
        pass

    def on_close(self):
        pass

    def on_model_changed(self):
        pass


class ImagePanel(Card):
    """Card that displays an OpenCV (BGR) frame scaled to fit."""

    def __init__(self, master, title, height=360, placeholder="No image loaded"):
        super().__init__(master)
        label(self, title, 14, "bold").pack(anchor="w", padx=16, pady=(12, 4))
        self.holder = ctk.CTkFrame(self, fg_color=C["bg_alt"], corner_radius=10, height=height)
        self.holder.pack(fill="both", expand=True, padx=14, pady=(0, 14))
        self.holder.pack_propagate(False)
        self.placeholder = placeholder
        self._blank = ctk.CTkImage(Image.new("RGBA", (1, 1), (0, 0, 0, 0)), size=(1, 1))
        self._img = self._blank
        self.label = ctk.CTkLabel(self.holder, text=placeholder, text_color=C["text2"], font=font(13),
                                  image=self._blank, compound="center")
        self.label.place(relx=0.5, rely=0.5, anchor="center")
        self._last, self._last_size, self._job = None, (0, 0), None
        self.holder.bind("<Configure>", self._on_resize)

    def _on_resize(self, event):
        if self._last is None or (event.width, event.height) == self._last_size:
            return
        if self._job:
            self.after_cancel(self._job)
        self._job = self.after(120, lambda: self.set_frame(self._last) if self._last is not None else None)

    def clear(self):
        self._last = None
        self._img = self._blank
        self.label.configure(image=self._blank, text=self.placeholder)

    def set_frame(self, bgr):
        self._last = bgr
        self._last_size = (self.holder.winfo_width(), self.holder.winfo_height())
        try:
            sc = self.holder._get_widget_scaling()
        except Exception:
            sc = 1.0
        w = max(int(self.holder.winfo_width() / sc) - 16, 50)
        h = max(int(self.holder.winfo_height() / sc) - 16, 50)
        ih, iw = bgr.shape[:2]
        s = min(w / iw, h / ih)
        nw, nh = max(1, int(iw * s)), max(1, int(ih * s))
        small = cv2.resize(bgr, (nw, nh), interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_LINEAR)
        pil = Image.fromarray(cv2.cvtColor(small, cv2.COLOR_BGR2RGB))
        img = ctk.CTkImage(light_image=pil, dark_image=pil, size=(nw, nh))
        self.label.configure(image=img, text="")
        self._img = img


class DataTable(ctk.CTkFrame):
    """Styled Treeview with scrollbar. Rows are (iid, values, tag)."""

    def __init__(self, master, columns, widths=None, height=10, selectmode="extended"):
        super().__init__(master, fg_color=C["card"], corner_radius=12, border_width=1, border_color=C["border"])
        self.columns = columns
        self.tree = ttk.Treeview(self, columns=columns, show="headings", style="FG.Treeview", height=height,
                                 selectmode=selectmode)
        sb = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview, style="FG.Vertical.TScrollbar")
        self.tree.configure(yscrollcommand=sb.set)
        for i, col in enumerate(columns):
            self.tree.heading(col, text=col)
            self.tree.column(col, width=(widths[i] if widths else 110), anchor="w", stretch=True)
        self.tree.tag_configure("Fire", foreground=C["fire"])
        self.tree.tag_configure("Smoke", foreground="#A87912")
        self.tree.tag_configure("Fire + Smoke", foreground=C["emergency"])
        self.tree.tag_configure("odd", background="#FBF9F6")
        self.tree.pack(side="left", fill="both", expand=True, padx=(6, 0), pady=6)
        sb.pack(side="right", fill="y", pady=6, padx=(0, 4))

    def set_rows(self, rows):
        self.tree.delete(*self.tree.get_children())
        for iid, values, tag in rows:
            self.tree.insert("", "end", iid=str(iid), values=values, tags=(tag,) if tag else ())

    def selected_ids(self):
        return list(self.tree.selection())

    def bind_double(self, fn):
        self.tree.bind("<Double-1>", lambda e: fn())


# ------------------------------------------------------------------ dialogs
_toasts = []


def show_toast(root, title, message, level="info", duration=6000):
    color = {"fire": C["fire"], "smoke": C["smoke"], "ok": C["normal"], "info": C["primary"]}.get(level, C["primary"])
    if level in ("CRITICAL", "EMERGENCY"):
        color = level_color(level)
    elif level == "WARNING":
        color = C["smoke"]
    t = ctk.CTkToplevel(root)
    t.overrideredirect(True)
    t.attributes("-topmost", True)
    f = ctk.CTkFrame(t, fg_color=C["card"], border_color=color, border_width=2, corner_radius=14)
    f.pack(fill="both", expand=True)
    ctk.CTkFrame(f, width=8, fg_color=color, corner_radius=4).pack(side="left", fill="y", padx=(10, 0), pady=12)
    box = ctk.CTkFrame(f, fg_color="transparent")
    box.pack(side="left", fill="both", expand=True, padx=12, pady=10)
    label(box, title, 14, "bold", color=color).pack(anchor="w")
    ctk.CTkLabel(box, text=message, font=font(12), text_color=C["text"], justify="left", wraplength=290,
                 anchor="w").pack(anchor="w")
    t.update_idletasks()
    w, h = 360, max(f.winfo_reqheight(), 80)
    offset = sum(x[1] + 10 for x in _toasts if x[0].winfo_exists())
    x = root.winfo_rootx() + root.winfo_width() - w - 24
    y = root.winfo_rooty() + root.winfo_height() - h - 40 - offset
    t.geometry(f"{w}x{h}+{x}+{y}")
    entry_ = (t, h)
    _toasts.append(entry_)

    def close(_=None):
        if entry_ in _toasts:
            _toasts.remove(entry_)
        if t.winfo_exists():
            t.destroy()

    for wdg in (t, f, box):
        wdg.bind("<Button-1>", close)
    t.after(duration, close)


def _dialog(root, title, message, buttons, icon_color, width=440):
    d = ctk.CTkToplevel(root)
    d.title(title)
    d.configure(fg_color=C["bg"])
    d.transient(root)
    d.resizable(False, False)
    card = Card(d)
    card.pack(fill="both", expand=True, padx=14, pady=14)
    head = ctk.CTkFrame(card, fg_color="transparent")
    head.pack(fill="x", padx=20, pady=(18, 6))
    ctk.CTkFrame(head, width=6, height=26, fg_color=icon_color, corner_radius=3).pack(side="left", padx=(0, 10))
    label(head, title, 17, "bold").pack(side="left")
    ctk.CTkLabel(card, text=message, font=font(13), text_color=C["text"], justify="left", wraplength=width - 70,
                 anchor="w").pack(fill="x", padx=24, pady=(4, 14))
    row = ctk.CTkFrame(card, fg_color="transparent")
    row.pack(anchor="e", padx=20, pady=(0, 18))
    result = {"v": False}

    def mk(text, val, kind):
        def cb():
            result["v"] = val
            d.destroy()
        button(row, text, cb, kind, width=110).pack(side="left", padx=5)

    for text, val, kind in buttons:
        mk(text, val, kind)
    d.update_idletasks()
    x = root.winfo_rootx() + (root.winfo_width() - width) // 2
    y = root.winfo_rooty() + (root.winfo_height() - d.winfo_reqheight()) // 3
    d.geometry(f"{width}x{d.winfo_reqheight()}+{max(x, 0)}+{max(y, 0)}")
    d.after(150, lambda: (d.lift(), d.focus_force(), d.grab_set()) if d.winfo_exists() else None)
    root.wait_window(d)
    return result["v"]


def confirm(root, title, message, yes="Yes", danger=False):
    return _dialog(root, title, message, [("Cancel", False, "outline"), (yes, True, "danger" if danger else "primary")],
                   C["fire"] if danger else C["primary"])


def notify(root, title, message, kind="info"):
    color = {"error": C["fire"], "warn": C["smoke"], "ok": C["normal"]}.get(kind, C["primary"])
    _dialog(root, title, message, [("OK", True, "primary")], color)


def detail_dialog(root, title, rows, image_bgr=None):
    d = ctk.CTkToplevel(root)
    d.title(title)
    d.configure(fg_color=C["bg"])
    d.transient(root)
    card = Card(d)
    card.pack(fill="both", expand=True, padx=14, pady=14)
    label(card, title, 18, "bold").pack(anchor="w", padx=20, pady=(16, 8))
    for k, v in rows:
        r = ctk.CTkFrame(card, fg_color="transparent")
        r.pack(fill="x", padx=20, pady=1)
        label(r, k, 12, color=C["text2"], width=130, anchor="w").pack(side="left")
        ctk.CTkLabel(r, text=str(v), font=font(12, "bold"), text_color=C["text"], wraplength=360, justify="left",
                     anchor="w").pack(side="left", fill="x")
    if image_bgr is not None:
        h, w = image_bgr.shape[:2]
        s = min(500 / w, 300 / h, 1.0)
        pil = Image.fromarray(cv2.cvtColor(cv2.resize(image_bgr, (int(w * s), int(h * s))), cv2.COLOR_BGR2RGB))
        img = ctk.CTkImage(pil, pil, size=pil.size)
        lbl = ctk.CTkLabel(card, text="", image=img)
        lbl.image = img
        lbl.pack(padx=20, pady=12)
    button(card, "Close", d.destroy, "outline", width=100).pack(anchor="e", padx=20, pady=(4, 16))
    d.update_idletasks()
    d.geometry(f"+{root.winfo_rootx() + 150}+{root.winfo_rooty() + 80}")
    d.after(150, lambda: d.lift() if d.winfo_exists() else None)
