"""Alert management page."""
import customtkinter as ctk

from config import COLORS as C
from modules.ui_kit import (Card, DataTable, Page, StatusBadge, button, confirm, label, notify, section_title, slider,
                            switch)


class AlertsPage(Page):
    def __init__(self, master, app):
        super().__init__(master, app, "Alerts", "Alert levels, history and configuration", scroll=False)
        s = app.settings
        cfg = Card(self.body)
        cfg.pack(fill="x", padx=6, pady=(0, 8))
        r = ctk.CTkFrame(cfg, fg_color="transparent")
        r.pack(fill="x", padx=16, pady=12)
        self.sw = switch(r, "Alarm sound", command=self._sound)
        self.sw.pack(side="left", padx=(0, 24))
        if s.get("alarm_enabled"):
            self.sw.select()
        col = ctk.CTkFrame(r, fg_color="transparent")
        col.pack(side="left", padx=10)
        self.l_sens = label(col, "", 12)
        self.l_sens.pack(anchor="w")
        self.sl_sens = slider(col, 0.1, 0.95, self._sens, width=220)
        self.sl_sens.pack()
        col2 = ctk.CTkFrame(r, fg_color="transparent")
        col2.pack(side="left", padx=24)
        self.l_cool = label(col2, "", 12)
        self.l_cool.pack(anchor="w")
        self.sl_cool = slider(col2, 1, 120, self._cool, width=220)
        self.sl_cool.pack()
        self.badge = StatusBadge(r, "NO ACTIVE ALERTS", width=180)
        self.badge.pack(side="right")

        legend = label(self.body, "NORMAL: nothing detected   •   WARNING: smoke   •   CRITICAL: fire   •   "
                       "EMERGENCY: fire and smoke together", 12, color=C["text2"])
        legend.pack(anchor="w", padx=10, pady=2)

        self.table = DataTable(self.body, ("ID", "Date & Time", "Level", "Type", "Conf.", "Source", "Camera / File", "Status"),
                               (50, 140, 100, 100, 60, 80, 170, 110), height=14)
        self.table.pack(fill="both", expand=True, padx=6, pady=4)
        foot = ctk.CTkFrame(self.body, fg_color="transparent")
        foot.pack(fill="x", padx=6, pady=8)
        button(foot, "✔ Acknowledge Selected", self.ack_sel, width=190).pack(side="left", padx=3)
        button(foot, "✔ Acknowledge All", self.ack_all, "secondary", width=160).pack(side="left", padx=3)
        button(foot, "🗑 Clear Acknowledged", self.clear, "danger", width=180).pack(side="left", padx=3)
        button(foot, "🔔 Test Alarm", lambda: app.alerts.play_alarm(force=True), "outline", width=120).pack(side="right", padx=3)

    def on_show(self):
        s = self.app.settings
        self.sl_sens.set(float(s.get("alert_min_conf")))
        self.sl_cool.set(float(s.get("alert_cooldown")))
        self._sens(self.sl_sens.get(), save=False)
        self._cool(self.sl_cool.get(), save=False)
        self.refresh()

    def _sound(self):
        self.app.settings.set("alarm_enabled", bool(self.sw.get()))

    def _sens(self, v, save=True):
        self.l_sens.configure(text=f"Alert sensitivity — min. confidence: {v * 100:.0f}%")
        if save:
            self.app.settings.set("alert_min_conf", round(float(v), 2))

    def _cool(self, v, save=True):
        self.l_cool.configure(text=f"Alert cooldown: {int(v)} s")
        if save:
            self.app.settings.set("alert_cooldown", int(v))

    def refresh(self):
        try:
            df = self.app.db.alerts_df()
            self.table.set_rows([(r.id, (r.id, r.timestamp, r.level, r.detection_type, f"{r.confidence * 100:.0f}%",
                                         r.source, r.source_name, "Acknowledged" if r.acknowledged else "ACTIVE"),
                                  r.detection_type) for r in df.itertuples()])
            active = df[df.acknowledged == 0] if len(df) else df
            if len(active):
                self.badge.set_level(active.iloc[0]["level"], f"{len(active)} ACTIVE")
            else:
                self.badge.configure(text="NO ACTIVE ALERTS", fg_color=C["normal"])
        except Exception as exc:
            self.app.error("Could not load alerts", exc)

    def ack_sel(self):
        ids = self.table.selected_ids()
        if not ids:
            notify(self.app, "Nothing selected", "Select one or more alerts first.", "warn")
            return
        self.app.db.acknowledge_alerts(ids)
        self.refresh()

    def ack_all(self):
        self.app.db.acknowledge_alerts(None)
        self.refresh()

    def clear(self):
        if confirm(self.app, "Clear acknowledged alerts", "Remove all acknowledged alerts from the alert history?",
                   "Clear", danger=True):
            n = self.app.db.clear_acknowledged_alerts()
            self.refresh()
            self.app.toast("Cleared", f"{n} alert(s) removed.", "ok")
