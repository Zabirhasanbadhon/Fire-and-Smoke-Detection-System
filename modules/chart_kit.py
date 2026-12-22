"""Matplotlib charts in the White & Brown style. All charts use real database records."""
import io

import numpy as np
import pandas as pd
from matplotlib.figure import Figure

from config import COLORS as C

FIRE, SMOKE, BROWN, SEC = C["fire"], C["smoke"], C["primary"], C["secondary"]
LEVEL_COLORS = {"WARNING": SMOKE, "CRITICAL": FIRE, "EMERGENCY": C["emergency"]}


def _prep(df):
    d = df.copy()
    d["ts"] = pd.to_datetime(d["timestamp"])
    d["is_fire"] = d["fire_count"] > 0
    d["is_smoke"] = d["smoke_count"] > 0
    return d


def _style(ax):
    ax.set_facecolor("white")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(C["border"])
    ax.tick_params(colors=C["text2"], labelsize=8)
    ax.grid(axis="y", color=C["bg_alt"], lw=0.8)
    ax.set_axisbelow(True)


def _empty(ax, msg="No detection records yet"):
    ax.clear()
    ax.axis("off")
    ax.text(0.5, 0.5, msg, ha="center", va="center", color=C["text2"], fontsize=10, transform=ax.transAxes)


def _legend(ax):
    leg = ax.legend(frameon=False, fontsize=8, loc="best")
    for t in leg.get_texts():
        t.set_color(C["text"])


def _trend(ax, df, kind, n, fmt):
    if df.empty:
        return _empty(ax)
    d = _prep(df)
    today = pd.Timestamp.today().normalize()
    if kind == "D":
        idx = pd.date_range(end=today, periods=n, freq="D")
        d["b"] = d.ts.dt.normalize()
    elif kind == "W":
        idx = pd.date_range(end=today - pd.Timedelta(days=today.weekday()), periods=n, freq="7D")
        d["b"] = d.ts.dt.normalize() - pd.to_timedelta(d.ts.dt.weekday, unit="D")
    else:
        idx = pd.date_range(end=today.replace(day=1), periods=n, freq="MS")
        d["b"] = d.ts.dt.to_period("M").dt.start_time
    fire = d[d.is_fire].groupby("b").size().reindex(idx, fill_value=0)
    smoke = d[d.is_smoke].groupby("b").size().reindex(idx, fill_value=0)
    _style(ax)
    x = np.arange(len(idx))
    if kind == "D":
        ax.bar(x - 0.2, fire.values, 0.4, color=FIRE, label="Fire")
        ax.bar(x + 0.2, smoke.values, 0.4, color=SMOKE, label="Smoke")
    else:
        for s, col, lab in ((fire, FIRE, "Fire"), (smoke, SMOKE, "Smoke")):
            ax.plot(x, s.values, color=col, marker="o", ms=4, lw=2, label=lab)
            ax.fill_between(x, s.values, color=col, alpha=0.12)
    step = max(1, len(idx) // 7)
    ax.set_xticks(x[::step])
    ax.set_xticklabels(list(idx.strftime(fmt))[::step])
    ax.yaxis.get_major_locator().set_params(integer=True)
    _legend(ax)


def draw_daily(ax, data):
    _trend(ax, data["det"], "D", 14, "%d %b")


def draw_weekly(ax, data):
    _trend(ax, data["det"], "W", 8, "%d %b")


def draw_monthly(ax, data):
    _trend(ax, data["det"], "M", 12, "%b %y")


def draw_totals(ax, data):
    df, normal = data["det"], data.get("normal", 0)
    if df.empty and not normal:
        return _empty(ax)
    d = _prep(df) if not df.empty else None
    vals = [int(d.is_fire.sum()) if d is not None else 0, int(d.is_smoke.sum()) if d is not None else 0,
            int(normal)]
    _style(ax)
    bars = ax.bar(["Fire", "Smoke", "Normal frames"], vals, color=[FIRE, SMOKE, C["normal"]], width=0.55)
    for b, v in zip(bars, vals):
        ax.text(b.get_x() + b.get_width() / 2, v, str(v), ha="center", va="bottom", fontsize=9, color=C["text"])


def draw_fire_vs_smoke(ax, data):
    df = data["det"]
    if df.empty:
        return _empty(ax)
    d = _prep(df)
    fire, smoke = int(d.is_fire.sum()), int(d.is_smoke.sum())
    if fire + smoke == 0:
        return _empty(ax)
    ax.pie([fire, smoke], labels=["Fire", "Smoke"], colors=[FIRE, SMOKE], autopct="%1.0f%%", pctdistance=0.79, startangle=90,
           wedgeprops=dict(width=0.42, edgecolor="white"), textprops=dict(color=C["text"], fontsize=9))
    ax.axis("equal")


def draw_sources(ax, data):
    df = data["det"]
    if df.empty:
        return _empty(ax)
    d = _prep(df)
    g = d.groupby("source").agg(fire=("is_fire", "sum"), smoke=("is_smoke", "sum"))
    _style(ax)
    x = np.arange(len(g))
    ax.bar(x - 0.2, g.fire.values, 0.4, color=FIRE, label="Fire")
    ax.bar(x + 0.2, g.smoke.values, 0.4, color=SMOKE, label="Smoke")
    ax.set_xticks(x)
    ax.set_xticklabels(g.index)
    ax.yaxis.get_major_locator().set_params(integer=True)
    _legend(ax)


def draw_confidence(ax, data):
    df = data["det"]
    if df.empty:
        return _empty(ax)
    _style(ax)
    ax.hist(df["confidence"] * 100, bins=range(0, 101, 10), color=BROWN, edgecolor="white")
    ax.set_xlabel("Confidence (%)", fontsize=8, color=C["text2"])
    ax.yaxis.get_major_locator().set_params(integer=True)


def draw_alert_freq(ax, data):
    al = data.get("alerts")
    if al is None or al.empty:
        return _empty(ax, "No alerts generated yet")
    a = al.copy()
    a["day"] = pd.to_datetime(a["timestamp"]).dt.normalize()
    idx = pd.date_range(end=pd.Timestamp.today().normalize(), periods=14, freq="D")
    _style(ax)
    bottom = np.zeros(len(idx))
    for lvl, col in LEVEL_COLORS.items():
        v = a[a.level == lvl].groupby("day").size().reindex(idx, fill_value=0).values
        if v.sum():
            ax.bar(np.arange(len(idx)), v, bottom=bottom, color=col, label=lvl.title(), width=0.6)
            bottom += v
    step = 2
    ax.set_xticks(np.arange(len(idx))[::step])
    ax.set_xticklabels(list(idx.strftime("%d %b"))[::step])
    ax.yaxis.get_major_locator().set_params(integer=True)
    _legend(ax)


def draw_timeline(ax, data):
    df = data["det"]
    if df.empty:
        return _empty(ax)
    d = _prep(df)
    _style(ax)
    for flag, y, col, name in ((d.is_fire, 1, FIRE, "Fire"), (d.is_smoke, 0, SMOKE, "Smoke")):
        sub = d[flag]
        if len(sub):
            ax.scatter(sub.ts, [y] * len(sub), s=30 + sub.confidence * 120, color=col, alpha=0.7, label=name)
    ax.set_yticks([0, 1])
    ax.set_yticklabels(["Smoke", "Fire"])
    ax.set_ylim(-0.6, 1.6)
    ax.tick_params(axis="x", labelrotation=20)
    ax.grid(axis="x", color=C["bg_alt"], lw=0.6)


def render_png(draw_fn, data, size=(6.4, 3.0)):
    """Render a chart to PNG bytes (used for PDF reports)."""
    fig = Figure(figsize=size, dpi=150, facecolor="white")
    fig.set_layout_engine("tight")
    draw_fn(fig.add_subplot(111), data)
    buf = io.BytesIO()
    fig.savefig(buf, format="png")
    buf.seek(0)
    return buf


# ----------------------------------------------------------------- tk widget
def make_chart_card_class():
    """Defer tkinter imports so report generation works without a display."""
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
    from modules.ui_kit import Card, label

    class ChartCard(Card):
        def __init__(self, master, title, draw_fn, height=280):
            super().__init__(master)
            self.draw_fn = draw_fn
            label(self, title, 14, "bold").pack(anchor="w", padx=16, pady=(12, 0))
            self.fig = Figure(figsize=(5, 2.8), dpi=100, facecolor="white")
            self.canvas = FigureCanvasTkAgg(self.fig, master=self)
            w = self.canvas.get_tk_widget()
            w.configure(height=height, bg="white", highlightthickness=0)
            w.pack(fill="both", expand=True, padx=10, pady=(4, 12))

        def refresh(self, data):
            self.fig.clear()
            try:
                self.fig.set_layout_engine("tight")
            except Exception:
                pass
            ax = self.fig.add_subplot(111)
            try:
                self.draw_fn(ax, data)
            except Exception as exc:
                _empty(ax, f"Chart unavailable ({exc})")
            self.canvas.draw_idle()

    return ChartCard


ChartCard = None


def get_chart_card():
    global ChartCard
    if ChartCard is None:
        ChartCard = make_chart_card_class()
    return ChartCard
