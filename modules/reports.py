"""PDF / CSV report generation (builder is GUI-independent)."""
import io
import os
from datetime import date, datetime, timedelta
from pathlib import Path
from xml.sax.saxutils import escape

from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Image as RLImage
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from config import APP_FULL_NAME, APP_VERSION, DISCLAIMER
from modules.chart_kit import draw_confidence, draw_daily, draw_fire_vs_smoke, draw_totals, render_png
from utils import export_utils
from utils.image_utils import make_logo
from utils.validation import parse_date

BROWN, DARK, LIGHT = colors.HexColor("#795548"), colors.HexColor("#33251F"), colors.HexColor("#F8F6F2")


class ReportBuilder:
    def __init__(self, db):
        self.db = db

    def generate(self, out_dir, date_from, date_to, include_charts=True, evidence=6):
        det = self.db.detections_df(date_from=date_from, date_to=date_to)
        alerts = self.db.alerts_df(date_from=date_from, date_to=date_to)
        stats_normal = self.db.stats()["normal"]
        out_dir = Path(out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        path = out_dir / f"Fire and Smoke Detection System_Report_{datetime.now():%Y%m%d_%H%M%S}.pdf"

        ss = getSampleStyleSheet()
        h1 = ParagraphStyle("h1", parent=ss["Title"], textColor=BROWN, fontSize=20, alignment=0)
        h2 = ParagraphStyle("h2", parent=ss["Heading2"], textColor=BROWN, spaceBefore=12)
        body = ParagraphStyle("b", parent=ss["BodyText"], textColor=DARK, fontSize=9)
        small = ParagraphStyle("s", parent=body, fontSize=7.5, textColor=colors.HexColor("#8D817A"))
        cell = ParagraphStyle("c", parent=body, fontSize=7.5, leading=9)

        logo = io.BytesIO()
        make_logo(96).save(logo, format="PNG")
        logo.seek(0)
        head = Table([[RLImage(logo, 14 * mm, 14 * mm),
                       [Paragraph("Fire and Smoke Detection System", h1), Paragraph("Fire &amp; Smoke Detection Report", body)]]],
                     colWidths=[18 * mm, 150 * mm])
        head.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
        story = [head, Spacer(1, 6)]
        rng = f"{date_from or 'beginning'} to {date_to or 'today'}"
        story.append(Paragraph(f"Generated: {datetime.now():%Y-%m-%d %H:%M}  |  Period: {rng}  |  v{APP_VERSION}", small))

        fire = int((det.fire_count > 0).sum()) if len(det) else 0
        smoke = int((det.smoke_count > 0).sum()) if len(det) else 0
        both = int(((det.fire_count > 0) & (det.smoke_count > 0)).sum()) if len(det) else 0
        avg = f"{det.confidence.mean() * 100:.1f}%" if len(det) else "—"
        src = ", ".join(f"{k}: {v}" for k, v in det.source.value_counts().items()) if len(det) else "—"
        story.append(Paragraph("Detection Summary", h2))
        rows = [["Total detection records", len(det)], ["Fire detections", fire], ["Smoke detections", smoke],
                ["Fire + smoke together", both], ["Average confidence", avg], ["Alerts generated", len(alerts)],
                ["Detection sources", src]]
        t = Table([[Paragraph(str(a), body), Paragraph(str(b), body)] for a, b in rows], colWidths=[60 * mm, 110 * mm])
        t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#E7E0D8")),
                               ("BACKGROUND", (0, 0), (0, -1), LIGHT)]))
        story.append(t)

        data = {"det": det, "alerts": alerts, "normal": stats_normal}
        if include_charts and len(det):
            story.append(Paragraph("Statistics", h2))
            for fn in (draw_totals, draw_daily, draw_fire_vs_smoke, draw_confidence):
                story.append(RLImage(render_png(fn, data), 150 * mm, 70 * mm))

        story.append(Paragraph("Detection Records", h2))
        if len(det):
            lim = det.head(150)
            tr = [["ID", "Timestamp", "Type", "Conf.", "Source", "File / Camera"]]
            for r in lim.itertuples():
                tr.append([r.id, r.timestamp, r.detection_type, f"{r.confidence * 100:.0f}%", r.source,
                           Paragraph(escape(str(r.source_name)), cell)])
            tb = Table(tr, repeatRows=1, colWidths=[12 * mm, 34 * mm, 26 * mm, 14 * mm, 20 * mm, 64 * mm])
            tb.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), BROWN), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                                    ("FONTSIZE", (0, 0), (-1, -1), 7.5),
                                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT]),
                                    ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#E7E0D8"))]))
            story.append(tb)
            if len(det) > 150:
                story.append(Paragraph(f"Showing 150 of {len(det)} records. Export CSV for the full list.", small))
        else:
            story.append(Paragraph("No detection records exist for this period.", body))

        if evidence and len(det):
            imgs = [r for r in det.sort_values("confidence", ascending=False).itertuples()
                    if r.screenshot_path and os.path.exists(r.screenshot_path)][:evidence]
            if imgs:
                story.append(Paragraph("Evidence Images", h2))
                cells = []
                for r in imgs:
                    try:
                        w, h = PILImage.open(r.screenshot_path).size
                        iw = 80 * mm
                        cells.append([RLImage(r.screenshot_path, iw, iw * h / w),
                                      Paragraph(f"#{r.id} {r.detection_type} {r.confidence * 100:.0f}% — {r.timestamp}", small)])
                    except Exception:
                        continue
                for i in range(0, len(cells), 2):
                    pair = cells[i:i + 2]
                    row = [c for c in pair] + [""] * (2 - len(pair))
                    story.append(Table([row], colWidths=[85 * mm, 85 * mm]))
                    story.append(Spacer(1, 4))

        story += [Spacer(1, 10), Paragraph(escape(DISCLAIMER), small)]

        def footer(canvas, doc):
            canvas.saveState()
            canvas.setFont("Helvetica", 7)
            canvas.setFillColor(colors.HexColor("#8D817A"))
            canvas.drawString(20 * mm, 10 * mm, APP_FULL_NAME)
            canvas.drawRightString(190 * mm, 10 * mm, f"Page {doc.page}")
            canvas.restoreState()

        SimpleDocTemplate(str(path), pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=16 * mm,
                          bottomMargin=18 * mm, title="Fire and Smoke Detection System Report").build(story, onFirstPage=footer,
                                                                                   onLaterPages=footer)
        return str(path)


def build_page_class():
    import customtkinter as ctk
    from tkinter import filedialog
    from config import COLORS as C
    from modules.ui_kit import Card, Page, button, entry, label, notify, section_title, switch
    from utils.file_utils import open_path

    class ReportsPage(Page):
        def __init__(self, master, app):
            super().__init__(master, app, "Reports", "Generate PDF reports and export detection data")
            self.builder = ReportBuilder(app.db)
            card = Card(self.body)
            card.pack(fill="x", padx=6, pady=6)
            section_title(card, "Report Options").pack(anchor="w", padx=18, pady=(14, 6))
            r = ctk.CTkFrame(card, fg_color="transparent")
            r.pack(fill="x", padx=18, pady=4)
            label(r, "From", 12, color=C["text2"]).pack(side="left")
            self.d_from = entry(r, 120)
            self.d_from.pack(side="left", padx=(6, 16))
            label(r, "To", 12, color=C["text2"]).pack(side="left")
            self.d_to = entry(r, 120)
            self.d_to.pack(side="left", padx=6)
            self.d_from.insert(0, (date.today() - timedelta(days=30)).isoformat())
            self.d_to.insert(0, date.today().isoformat())
            label(r, "(YYYY-MM-DD, blank = no limit)", 11, color=C["text2"]).pack(side="left", padx=8)
            r2 = ctk.CTkFrame(card, fg_color="transparent")
            r2.pack(fill="x", padx=18, pady=8)
            self.sw_charts = switch(r2, "Include charts")
            self.sw_charts.select()
            self.sw_charts.pack(side="left", padx=(0, 20))
            self.sw_evid = switch(r2, "Include evidence images")
            self.sw_evid.select()
            self.sw_evid.pack(side="left")
            r3 = ctk.CTkFrame(card, fg_color="transparent")
            r3.pack(fill="x", padx=18, pady=(4, 8))
            label(r3, "Save to", 12, color=C["text2"]).pack(side="left")
            self.out = entry(r3, 420)
            self.out.pack(side="left", padx=8)
            button(r3, "Browse", self.pick_dir, "outline", width=90).pack(side="left")
            r4 = ctk.CTkFrame(card, fg_color="transparent")
            r4.pack(fill="x", padx=18, pady=(8, 18))
            self.btn_pdf = button(r4, "📄  Generate PDF Report", self.make_pdf, width=200)
            self.btn_pdf.pack(side="left", padx=3)
            button(r4, "📊  Export History CSV", self.make_csv, "secondary", width=190).pack(side="left", padx=3)
            button(r4, "📁  Open Reports Folder", self.open_dir, "outline", width=190).pack(side="left", padx=3)
            self.status = label(self.body, "", 12, color=C["text2"])
            self.status.pack(anchor="w", padx=12, pady=6)

        def on_show(self):
            self.out.delete(0, "end")
            self.out.insert(0, self.app.settings.get("report_dir"))

        def pick_dir(self):
            d = filedialog.askdirectory(title="Report directory")
            if d:
                self.out.delete(0, "end")
                self.out.insert(0, d)

        def _range(self):
            return parse_date(self.d_from.get(), "From date"), parse_date(self.d_to.get(), "To date")

        def make_pdf(self):
            try:
                a, b = self._range()
            except ValueError as exc:
                notify(self.app, "Invalid date", str(exc), "warn")
                return
            out = self.out.get().strip() or self.app.settings.get("report_dir")
            self.btn_pdf.configure(state="disabled", text="Generating…")
            ch, ev = bool(self.sw_charts.get()), 6 if self.sw_evid.get() else 0
            self.app.run_bg(lambda: self.builder.generate(out, a, b, ch, ev), self._pdf_done)

        def _pdf_done(self, path, err):
            self.btn_pdf.configure(state="normal", text="📄  Generate PDF Report")
            if err:
                self.app.error("Report generation failed", err)
                return
            self.status.configure(text=f"Report saved: {path}")
            self.app.toast("Report ready", path, "ok")
            try:
                open_path(path)
            except Exception:
                pass

        def make_csv(self):
            try:
                a, b = self._range()
            except ValueError as exc:
                notify(self.app, "Invalid date", str(exc), "warn")
                return
            df = self.app.db.detections_df(date_from=a, date_to=b)
            if df.empty:
                notify(self.app, "Nothing to export", "No records in this date range.", "warn")
                return
            p = filedialog.asksaveasfilename(defaultextension=".csv", initialfile="detection_report.csv",
                                             initialdir=self.out.get() or None, filetypes=[("CSV", "*.csv")])
            if p:
                try:
                    export_utils.export_csv(df, p)
                    self.status.configure(text=f"CSV saved: {p}")
                    self.app.toast("CSV exported", p, "ok")
                except Exception as exc:
                    self.app.error("Export failed", exc)

        def open_dir(self):
            try:
                open_path(self.out.get() or self.app.settings.get("report_dir"))
            except Exception as exc:
                self.app.error("Could not open folder", exc)

    return ReportsPage


def get_reports_page():
    return build_page_class()
