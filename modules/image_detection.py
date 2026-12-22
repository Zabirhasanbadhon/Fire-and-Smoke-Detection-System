"""Image detection page."""
from pathlib import Path
from tkinter import filedialog

import customtkinter as ctk

from config import COLORS as C, IMAGE_EXT
from core import image_processor as ip
from modules.ui_kit import (Card, DataTable, ImagePanel, Page, StatusBadge, button, label, notify, section_title)
from utils.file_utils import open_path


class ImageDetectionPage(Page):
    def __init__(self, master, app):
        super().__init__(master, app, "Image Detection", "Upload an image and detect fire and smoke with the YOLO11 model")
        self.path, self.image, self.result = None, None, None

        bar = Card(self.body)
        bar.pack(fill="x", pady=(0, 10), padx=6)
        inner = ctk.CTkFrame(bar, fg_color="transparent")
        inner.pack(fill="x", padx=14, pady=12)
        button(inner, "📂  Browse Image", self.browse).pack(side="left", padx=4)
        self.btn_run = button(inner, "🔍  Run Detection", self.run, "secondary", state="disabled")
        self.btn_run.pack(side="left", padx=4)
        self.btn_save = button(inner, "💾  Save Analyzed", self.save, "outline", state="disabled")
        self.btn_save.pack(side="left", padx=4)
        self.btn_export = button(inner, "📤  Export Result", self.export, "outline", state="disabled")
        self.btn_export.pack(side="left", padx=4)
        self.file_lbl = label(inner, "No image selected", 12, color=C["text2"])
        self.file_lbl.pack(side="left", padx=12)

        row = ctk.CTkFrame(self.body, fg_color="transparent")
        row.pack(fill="both", expand=True)
        row.columnconfigure((0, 1), weight=1, uniform="p")
        self.left = ImagePanel(row, "Original Image", 380)
        self.right = ImagePanel(row, "Analyzed Image", 380, "Run detection to see results")
        self.left.grid(row=0, column=0, sticky="nsew", padx=6)
        self.right.grid(row=0, column=1, sticky="nsew", padx=6)

        res = Card(self.body)
        res.pack(fill="x", pady=10, padx=6)
        top = ctk.CTkFrame(res, fg_color="transparent")
        top.pack(fill="x", padx=16, pady=(14, 4))
        section_title(top, "Detection Result").pack(side="left")
        self.badge = StatusBadge(top, "NO RESULT", width=150)
        self.badge.pack(side="right")
        self.badge.configure(fg_color=C["secondary"])
        self.summary = label(res, "Select an image and run detection.", 13, color=C["text2"], justify="left")
        self.summary.pack(anchor="w", padx=16, pady=(0, 6))
        self.table = DataTable(res, ("Class", "Confidence", "Box (x1, y1, x2, y2)"), (120, 120, 300), height=4)
        self.table.pack(fill="x", padx=14, pady=(0, 14))

    def browse(self):
        p = filedialog.askopenfilename(title="Select image",
                                       filetypes=[("Images", " ".join(f"*{e}" for e in IMAGE_EXT)), ("All", "*.*")])
        if not p:
            return
        try:
            img = ip.load_image(p)
        except Exception as exc:
            notify(self.app, "Invalid image", str(exc), "error")
            return
        self.path, self.image, self.result = p, img, None
        self.file_lbl.configure(text=Path(p).name)
        self.left.set_frame(img)
        self.right.clear()
        self.table.set_rows([])
        self.summary.configure(text="Image loaded. Click 'Run Detection'.")
        self.badge.configure(text="NO RESULT", fg_color=C["secondary"])
        self.btn_run.configure(state="normal")
        self.btn_save.configure(state="disabled")
        self.btn_export.configure(state="disabled")

    def run(self):
        if self.image is None or not self.app.require_model():
            return
        self.btn_run.configure(state="disabled", text="Analyzing…")
        self.app.run_bg(lambda: ip.analyse_image(self.app.detector, self.app.alerts, self.path, self.image),
                        self._done)

    def _done(self, out, err):
        self.btn_run.configure(state="normal", text="🔍  Run Detection")
        if err:
            self.app.error("Detection failed", err)
            return
        res, _info = out
        self.result = res
        self.right.set_frame(res.annotated)
        self.badge.set_level(res.level)
        self.summary.configure(
            text=f"{res.status_text}   •   Fire objects: {res.fire_count}   •   Smoke objects: {res.smoke_count}"
                 f"   •   Inference: {res.inference_ms:.0f} ms")
        self.table.set_rows([(i, (d.label, f"{d.confidence * 100:.1f}%", str(d.box)), d.label)
                             for i, d in enumerate(res.detections)])
        self.btn_save.configure(state="normal")
        self.btn_export.configure(state="normal")
        self.app.set_status(res.level, f"Image: {Path(self.path).name}")

    def save(self):
        if not self.result:
            return
        p = filedialog.asksaveasfilename(defaultextension=".jpg", initialfile=f"analyzed_{Path(self.path).stem}.jpg",
                                         filetypes=[("JPEG", "*.jpg"), ("PNG", "*.png")])
        if p:
            try:
                ip.save_annotated(p, self.result)
                self.app.toast("Image saved", p, "ok")
            except Exception as exc:
                self.app.error("Could not save image", exc)

    def export(self):
        if not self.result:
            return
        p = filedialog.asksaveasfilename(defaultextension=".csv", initialfile=f"result_{Path(self.path).stem}.csv",
                                         filetypes=[("CSV", "*.csv")])
        if p:
            try:
                ip.export_result_csv(p, self.result, Path(self.path).name)
                self.app.toast("Result exported", p, "ok")
            except Exception as exc:
                self.app.error("Could not export result", exc)
