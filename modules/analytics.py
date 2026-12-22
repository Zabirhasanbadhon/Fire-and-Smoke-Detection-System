"""Analytics page."""
import customtkinter as ctk
from datetime import date, timedelta

from modules.chart_kit import (draw_alert_freq, draw_confidence, draw_daily, draw_fire_vs_smoke, draw_monthly,
                               draw_sources, draw_timeline, draw_totals, draw_weekly, get_chart_card)
from modules.ui_kit import Page, StatCard, button, label, option_menu
from config import COLORS as C


class AnalyticsPage(Page):
    def __init__(self, master, app):
        super().__init__(master, app, "Analytics", "Insights computed from stored detection records")
        ChartCard = get_chart_card()
        self.range = option_menu(self.header_right, ["All time", "Last 7 days", "Last 30 days", "Last 90 days"],
                                 command=lambda v: self.refresh(), width=150)
        self.range.pack(side="left", padx=4)
        button(self.header_right, "Refresh", self.refresh, "outline", width=90).pack(side="left")

        tot = ctk.CTkFrame(self.body, fg_color="transparent")
        tot.pack(fill="x")
        tot.columnconfigure((0, 1, 2), weight=1, uniform="a")
        self.s_fire = StatCard(tot, "Total Fire Detections", "0", C["fire"])
        self.s_smoke = StatCard(tot, "Total Smoke Detections", "0", C["smoke"])
        self.s_alert = StatCard(tot, "Alerts in Range", "0", C["primary"])
        for i, c in enumerate((self.s_fire, self.s_smoke, self.s_alert)):
            c.grid(row=0, column=i, sticky="nsew", padx=6, pady=6)

        grid = ctk.CTkFrame(self.body, fg_color="transparent")
        grid.pack(fill="both", expand=True)
        grid.columnconfigure((0, 1), weight=1, uniform="c")
        spec = [("Daily Detection Trends (14 days)", draw_daily), ("Weekly Detection Trends (8 weeks)", draw_weekly),
                ("Monthly Detection Trends (12 months)", draw_monthly), ("Fire vs Smoke Distribution", draw_fire_vs_smoke),
                ("Detection Source Comparison", draw_sources), ("Confidence Score Distribution", draw_confidence),
                ("Alert Frequency (14 days)", draw_alert_freq), ("Detection Activity Timeline", draw_timeline),
                ("Detection Totals", draw_totals)]
        self.charts = []
        for i, (t, fn) in enumerate(spec):
            c = ChartCard(grid, t, fn, 290)
            c.grid(row=i // 2, column=i % 2, sticky="nsew", padx=6, pady=6)
            self.charts.append(c)

    def on_show(self):
        self.refresh()

    def refresh(self):
        days = {"All time": None, "Last 7 days": 7, "Last 30 days": 30, "Last 90 days": 90}[self.range.get()]
        d_from = (date.today() - timedelta(days=days)).isoformat() if days else None
        try:
            det = self.app.db.detections_df(date_from=d_from)
            al = self.app.db.alerts_df(date_from=d_from)
            normal = self.app.db.stats()["normal"]
            self.s_fire.set(int((det.fire_count > 0).sum()) if len(det) else 0)
            self.s_smoke.set(int((det.smoke_count > 0).sum()) if len(det) else 0)
            self.s_alert.set(len(al))
            data = {"det": det, "alerts": al, "normal": normal}
            for c in self.charts:
                c.refresh(data)
        except Exception as exc:
            self.app.error("Analytics could not be loaded", exc)
