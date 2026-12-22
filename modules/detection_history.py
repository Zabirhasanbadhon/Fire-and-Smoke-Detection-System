"""Detection history page."""
import os
from datetime import date, timedelta
from tkinter import filedialog

import customtkinter as ctk

from config import COLORS as C
from modules.ui_kit import Card, DataTable, Page, button, confirm, detail_dialog, entry, label, notify, option_menu
from utils import export_utils
from utils.file_utils import open_path, read_image
from utils.validation import parse_date


class HistoryPage(Page):
    COLS = ("ID", "Date & Time", "Type", "Conf.", "Fire", "Smoke", "Source", "Camera / File", "Alert", "Screenshot")

    def __init__(self, master, app):
        super().__init__(master, app, "Detection History", "Search, filter and export stored detections", scroll=False)
        self.df = None
        bar = Card(self.body)
        bar.pack(fill="x", padx=6, pady=(0, 8))
        r = ctk.CTkFrame(bar, fg_color="transparent")
        r.pack(fill="x", padx=14, pady=12)
        self.search = entry(r, 200, "Search ID, file, source…")
        self.search.pack(side="left", padx=3)
        self.type_menu = option_menu(r, ["All", "Fire", "Smoke", "Fire + Smoke"], width=130)
        self.type_menu.pack(side="left", padx=3)
        self.d_from = entry(r, 110, "From YYYY-MM-DD")
        self.d_from.pack(side="left", padx=3)
        self.d_to = entry(r, 110, "To YYYY-MM-DD")
        self.d_to.pack(side="left", padx=3)
        button(r, "Apply", self.refresh, width=80).pack(side="left", padx=3)
        button(r, "Reset", self.reset, "outline", width=80).pack(side="left", padx=3)
        self.search.bind("<Return>", lambda e: self.refresh())

        self.table = DataTable(self.body, self.COLS, (50, 140, 100, 60, 50, 55, 80, 170, 100, 220), height=16)
        self.table.pack(fill="both", expand=True, padx=6)
        self.table.bind_double(self.details)

        foot = ctk.CTkFrame(self.body, fg_color="transparent")
        foot.pack(fill="x", padx=6, pady=8)
        button(foot, "View Details", self.details, width=120).pack(side="left", padx=3)
        button(foot, "Open Screenshot", self.open_shot, "secondary", width=140).pack(side="left", padx=3)
        button(foot, "Delete Selected", self.delete, "danger", width=130).pack(side="left", padx=3)
        button(foot, "Export Excel", lambda: self.export("xlsx"), "outline", width=120).pack(side="right", padx=3)
        button(foot, "Export CSV", lambda: self.export("csv"), "outline", width=110).pack(side="right", padx=3)
        self.count_lbl = label(foot, "", 12, color=C["text2"])
        self.count_lbl.pack(side="left", padx=14)

    def on_show(self):
        self.refresh()

    def reset(self):
        for e in (self.search, self.d_from, self.d_to):
            e.delete(0, "end")
        self.type_menu.set("All")
        self.refresh()

    def _filters(self):
        return dict(search=self.search.get().strip() or None, dtype=self.type_menu.get(),
                    date_from=parse_date(self.d_from.get(), "From date"), date_to=parse_date(self.d_to.get(), "To date"))

    def refresh(self):
        try:
            self.df = self.app.db.detections_df(**self._filters())
        except ValueError as exc:
            notify(self.app, "Invalid filter", str(exc), "warn")
            return
        except Exception as exc:
            self.app.error("Could not load history", exc)
            return
        rows = [(r.id, (r.id, r.timestamp, r.detection_type, f"{r.confidence * 100:.0f}%", r.fire_count,
                        r.smoke_count, r.source, r.source_name, r.alert_status, r.screenshot_path or "—"),
                 r.detection_type) for r in self.df.itertuples()]
        self.table.set_rows(rows)
        self.count_lbl.configure(text=f"{len(rows)} record(s)" if rows else "No detection records match.")

    def _selected(self):
        ids = self.table.selected_ids()
        if not ids:
            notify(self.app, "Nothing selected", "Select a record first.", "warn")
        return ids

    def details(self):
        ids = self._selected()
        if not ids:
            return
        d = self.app.db.get_detection(ids[0])
        if not d:
            return
        img = None
        if d["screenshot_path"] and os.path.exists(d["screenshot_path"]):
            try:
                img = read_image(d["screenshot_path"])
            except Exception:
                pass
        detail_dialog(self.app, f"Detection #{d['id']}", [
            ("Date & time", d["timestamp"]), ("Type", d["detection_type"]),
            ("Confidence", f"{d['confidence'] * 100:.1f}%"), ("Fire objects", d["fire_count"]),
            ("Smoke objects", d["smoke_count"]), ("Source", d["source"]), ("Camera / file", d["source_name"]),
            ("Alert status", d["alert_status"]), ("Screenshot", d["screenshot_path"] or "—")], img)

    def open_shot(self):
        ids = self._selected()
        if not ids:
            return
        d = self.app.db.get_detection(ids[0])
        try:
            open_path(d["screenshot_path"])
        except Exception:
            notify(self.app, "Screenshot unavailable", "The screenshot file no longer exists.", "warn")

    def delete(self):
        ids = self._selected()
        if ids and confirm(self.app, "Delete records", f"Delete {len(ids)} selected record(s)? This cannot be undone.",
                           "Delete", danger=True):
            try:
                self.app.db.delete_detections(ids)
                self.refresh()
                self.app.toast("Deleted", f"{len(ids)} record(s) removed.", "ok")
            except Exception as exc:
                self.app.error("Delete failed", exc)

    def export(self, kind):
        if self.df is None or self.df.empty:
            notify(self.app, "Nothing to export", "There are no records in the current view.", "warn")
            return
        p = filedialog.asksaveasfilename(defaultextension=f".{kind}", initialfile=f"detection_history.{kind}",
                                         filetypes=[("CSV" if kind == "csv" else "Excel", f"*.{kind}")])
        if not p:
            return
        try:
            (export_utils.export_csv if kind == "csv" else export_utils.export_excel)(self.df, p)
            self.app.toast("Export complete", p, "ok")
        except Exception as exc:
            self.app.error("Export failed", exc)
