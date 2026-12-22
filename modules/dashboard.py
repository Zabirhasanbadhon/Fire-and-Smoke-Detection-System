"""Dashboard page."""
import customtkinter as ctk

from config import COLORS as C
from core.detector import level_color
from modules.chart_kit import (draw_daily, draw_fire_vs_smoke, draw_monthly, draw_totals, draw_weekly,
                               get_chart_card)
from modules.ui_kit import Card, DataTable, Page, StatCard, StatusBadge, button, label, section_title


class DashboardPage(Page):
    def __init__(self, master, app):
        super().__init__(master, app, "Dashboard", "Overview of fire and smoke monitoring activity")
        button(self.header_right, "⟳  Refresh", self.refresh, "outline", width=110).pack()
        ChartCard = get_chart_card()

        grid = ctk.CTkFrame(self.body, fg_color="transparent")
        grid.pack(fill="x")
        defs = [("sessions", "Detection Sessions", C["primary"]), ("fire", "Fire Detections", C["fire"]),
                ("smoke", "Smoke Detections", C["smoke"]), ("normal", "Normal Frames", C["normal"]),
                ("alerts", "Alerts Generated", C["primary_dark"]), ("model", "Active Model", C["secondary"])]
        self.cards = {}
        for i, (key, title, col) in enumerate(defs):
            c = StatCard(grid, title, "0", col)
            c.grid(row=i // 3, column=i % 3, sticky="nsew", padx=6, pady=6)
            self.cards[key] = c
        for i in range(3):
            grid.columnconfigure(i, weight=1, uniform="s")

        row = ctk.CTkFrame(self.body, fg_color="transparent")
        row.pack(fill="x", pady=4)
        row.columnconfigure(0, weight=3)
        row.columnconfigure(1, weight=2)
        st = Card(row)
        st.grid(row=0, column=0, sticky="nsew", padx=6)
        section_title(st, "Current Detection Status").pack(anchor="w", padx=18, pady=(14, 6))
        self.badge = StatusBadge(st, "NORMAL", width=160, height=36)
        self.badge.pack(anchor="w", padx=18)
        self.status_detail = label(st, "", 12, color=C["text2"])
        self.status_detail.pack(anchor="w", padx=18, pady=(6, 0))
        self.model_lbl = label(st, "", 12)
        self.model_lbl.pack(anchor="w", padx=18, pady=(8, 0))
        self.last_lbl = label(st, "", 12)
        self.last_lbl.pack(anchor="w", padx=18, pady=(2, 14))
        qa = Card(row)
        qa.grid(row=0, column=1, sticky="nsew", padx=6)
        section_title(qa, "Quick Access").pack(anchor="w", padx=18, pady=(14, 8))
        qg = ctk.CTkFrame(qa, fg_color="transparent")
        qg.pack(fill="x", padx=14, pady=(0, 14))
        for i, (txt, key) in enumerate([("🖼  Image", "image"), ("📷  Webcam", "webcam"), ("🎞  Video", "video"),
                                        ("📄  Reports", "reports")]):
            button(qg, txt, lambda k=key: app.show_page(k), "secondary" if i % 3 else "primary",
                   width=120).grid(row=i // 2, column=i % 2, padx=5, pady=5)

        charts = ctk.CTkFrame(self.body, fg_color="transparent")
        charts.pack(fill="both", expand=True, pady=4)
        charts.columnconfigure((0, 1), weight=1, uniform="c")
        spec = [("Fire and Smoke Detection Statistics", draw_totals), ("Daily Detection Activity", draw_daily),
                ("Weekly Detection Overview", draw_weekly), ("Monthly Detection Trends", draw_monthly),
                ("Fire vs Smoke Comparison", draw_fire_vs_smoke)]
        self.charts = []
        for i, (t, fn) in enumerate(spec):
            c = ChartCard(charts, t, fn)
            c.grid(row=i // 2, column=i % 2, sticky="nsew", padx=6, pady=6)
            self.charts.append(c)

        rec = ctk.CTkFrame(self.body, fg_color="transparent")
        rec.pack(fill="x", pady=4)
        rec.columnconfigure((0, 1), weight=1, uniform="r")
        c1, c2 = Card(rec), Card(rec)
        c1.grid(row=0, column=0, sticky="nsew", padx=6)
        c2.grid(row=0, column=1, sticky="nsew", padx=6)
        section_title(c1, "Recent Detection Activities").pack(anchor="w", padx=16, pady=(12, 4))
        self.t_det = DataTable(c1, ("Time", "Type", "Conf.", "Source"), (130, 90, 60, 90), height=6)
        self.t_det.pack(fill="x", padx=12, pady=(0, 12))
        section_title(c2, "Recent Alerts").pack(anchor="w", padx=16, pady=(12, 4))
        self.t_al = DataTable(c2, ("Time", "Level", "Type", "Status"), (130, 90, 90, 90), height=6)
        self.t_al.pack(fill="x", padx=12, pady=(0, 12))

    def on_show(self):
        self.refresh()

    def on_model_changed(self):
        self.refresh()

    def refresh(self):
        try:
            s = self.app.db.stats()
            det = self.app.db.detections_df()
            data = {"det": det, "alerts": self.app.db.alerts_df(), "normal": s["normal"]}
            for k in ("sessions", "fire", "smoke", "normal", "alerts"):
                self.cards[k].set(s[k])
            self.cards["alerts"].set(s["alerts"], f"{s['unack']} unacknowledged")
            ld = self.app.loader
            self.cards["model"].value.configure(text=ld.info.get("name", "None") if ld.ready else "Not loaded",
                                                font=ctk.CTkFont(size=18, weight="bold"))
            self.cards["model"].sub.configure(text=ld.status_text[:40])
            self.model_lbl.configure(text=f"Model status:  {ld.status_text}")
            self.last_lbl.configure(text=f"Last detection:  {s['last'] or '—'}")
            level, detail = self.app.status
            self.badge.set_level(level)
            self.status_detail.configure(text=detail)
            for c in self.charts:
                c.refresh(data)
            self.t_det.set_rows([(r["id"], (r["timestamp"], r["detection_type"], f"{r['confidence'] * 100:.0f}%",
                                            r["source"]), r["detection_type"]) for r in self.app.db.recent_detections(6)])
            self.t_al.set_rows([(r["id"], (r["timestamp"], r["level"], r["detection_type"],
                                           "Acknowledged" if r["acknowledged"] else "Active"), r["detection_type"])
                                for r in self.app.db.recent_alerts(6)])
        except Exception as exc:
            self.app.error("Dashboard could not be refreshed", exc)
