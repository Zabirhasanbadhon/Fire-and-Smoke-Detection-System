"""Model management page."""
import threading
from pathlib import Path
from tkinter import filedialog

import customtkinter as ctk

from config import COLORS as C, MODEL_SETUP_TEXT
from modules.ui_kit import (Card, DataTable, Page, button, confirm, label, notify, section_title, slider)


class ModelPage(Page):
    def __init__(self, master, app):
        super().__init__(master, app, "Model Management", "Load and configure the custom YOLO11 fire & smoke model")
        top = ctk.CTkFrame(self.body, fg_color="transparent")
        top.pack(fill="x")
        top.columnconfigure((0, 1), weight=1, uniform="m")

        st = Card(top)
        st.grid(row=0, column=0, sticky="nsew", padx=6, pady=6)
        section_title(st, "Active Model").pack(anchor="w", padx=18, pady=(14, 4))
        self.dot = label(st, "●  Not loaded", 15, "bold", color=C["fire"])
        self.dot.pack(anchor="w", padx=18)
        self.info = label(st, "", 12, justify="left", anchor="w", wraplength=420)
        self.info.pack(anchor="w", padx=18, pady=(6, 8))
        r = ctk.CTkFrame(st, fg_color="transparent")
        r.pack(anchor="w", padx=14, pady=(0, 14))
        button(r, "📂 Load Model File", self.browse, width=150).pack(side="left", padx=4)
        button(r, "⟳ Reload", self.reload, "secondary", width=100).pack(side="left", padx=4)
        button(r, "✔ Validate", self.validate, "outline", width=100).pack(side="left", padx=4)

        th = Card(top)
        th.grid(row=0, column=1, sticky="nsew", padx=6, pady=6)
        section_title(th, "Detection Thresholds").pack(anchor="w", padx=18, pady=(14, 4))
        self.l_conf = label(th, "", 12)
        self.l_conf.pack(anchor="w", padx=18)
        self.s_conf = slider(th, 0.05, 0.95, self._conf)
        self.s_conf.pack(fill="x", padx=18, pady=(2, 10))
        self.l_iou = label(th, "", 12)
        self.l_iou.pack(anchor="w", padx=18)
        self.s_iou = slider(th, 0.1, 0.95, self._iou)
        self.s_iou.pack(fill="x", padx=18, pady=(2, 14))

        met = Card(self.body)
        met.pack(fill="x", padx=6, pady=6)
        h = ctk.CTkFrame(met, fg_color="transparent")
        h.pack(fill="x", padx=18, pady=(14, 4))
        section_title(h, "Performance Metrics").pack(side="left")
        self.btn_eval = button(h, "📈 Evaluate with data.yaml", self.evaluate, "outline", width=210)
        self.btn_eval.pack(side="right")
        self.metrics = label(met, "", 13, justify="left", anchor="w")
        self.metrics.pack(anchor="w", padx=18, pady=(0, 14))

        lst = Card(self.body)
        lst.pack(fill="x", padx=6, pady=6)
        section_title(lst, "Registered Models").pack(anchor="w", padx=18, pady=(14, 4))
        self.table = DataTable(lst, ("Name", "Size (MB)", "Last loaded", "mAP50", "Active", "Path"),
                               (150, 80, 140, 70, 60, 330), height=4, selectmode="browse")
        self.table.pack(fill="x", padx=14, pady=(0, 6))
        button(lst, "Set Selected Active", self.activate, width=170).pack(anchor="w", padx=18, pady=(2, 14))

        self.setup = Card(self.body)
        self.setup.pack(fill="x", padx=6, pady=6)
        section_title(self.setup, "Setup Instructions — obtaining a fire & smoke model").pack(anchor="w", padx=18,
                                                                                               pady=(14, 4))
        self.setup_txt = label(self.setup, MODEL_SETUP_TEXT, 12, justify="left", anchor="w")
        self.setup_txt.pack(anchor="w", padx=18, pady=(0, 14))

    def on_show(self):
        s = self.app.settings
        self.s_conf.set(float(s.get("conf_threshold")))
        self.s_iou.set(float(s.get("iou_threshold")))
        self._conf(self.s_conf.get(), False)
        self._iou(self.s_iou.get(), False)
        self.refresh()

    def on_model_changed(self):
        self.refresh()

    def _conf(self, v, save=True):
        self.l_conf.configure(text=f"Confidence threshold: {v:.2f}")
        if save:
            self.app.settings.set("conf_threshold", round(float(v), 2))

    def _iou(self, v, save=True):
        self.l_iou.configure(text=f"IoU threshold: {v:.2f}")
        if save:
            self.app.settings.set("iou_threshold", round(float(v), 2))

    def refresh(self):
        ld = self.app.loader
        if ld.ready:
            i = ld.info
            self.dot.configure(text="●  Loaded and ready", text_color=C["normal"])
            params = f"{i['parameters'] / 1e6:.1f} M" if i.get("parameters") else "n/a"
            self.info.configure(text=f"File: {i['name']}   ({i['size_mb']} MB)\nTask: {i['task']}   •   Device: {i['device']}"
                                     f"   •   Parameters: {params}\nClasses: {i['classes']}\nPath: {i['path']}")
            self.setup.configure(border_color=C["border"], border_width=1)
            self.setup_txt.configure(text=MODEL_SETUP_TEXT.split("\n\n", 2)[2])
            m = self.app.db.get_model(i["path"])
            if m and m.get("map50") is not None:
                self.metrics.configure(text=f"Precision: {m['precision']:.3f}     Recall: {m['recall']:.3f}     "
                                            f"mAP@50: {m['map50']:.3f}     mAP@50-95: {m['map5095']:.3f}")
            else:
                self.metrics.configure(text="No evaluation data yet. Click 'Evaluate' and choose your dataset's data.yaml.")
        else:
            self.dot.configure(text="●  " + (ld.error or "No model loaded"), text_color=C["fire"])
            self.info.configure(text="Detection is disabled until a trained fire/smoke model is loaded.\n"
                                     "See the setup instructions below.")
            self.metrics.configure(text="Metrics are available after a model is loaded and evaluated.")
            self.setup.configure(border_color=C["fire"], border_width=2)
            self.setup_txt.configure(text=MODEL_SETUP_TEXT)
        self.table.set_rows([(m["path"], (m["name"], m["size_mb"], m["loaded_at"],
                                          f"{m['map50']:.3f}" if m["map50"] is not None else "—",
                                          "Yes" if m["active"] else "", m["path"]), None) for m in self.app.db.list_models()])

    def browse(self):
        p = filedialog.askopenfilename(title="Select YOLO11 model", filetypes=[("PyTorch model", "*.pt")])
        if p:
            self.app.load_model(p)

    def reload(self):
        self.app.load_model(self.app.settings.get("model_path"))

    def validate(self):
        ld = self.app.loader
        if ld.ready:
            notify(self.app, "Model valid", f"'{ld.info['name']}' passed validation and test inference.\n"
                   f"Classes: {ld.info['classes']}", "ok")
        else:
            p = Path(self.app.settings.get("model_path"))
            notify(self.app, "Model not available", f"{ld.error or 'No model loaded.'}\n\nConfigured path:\n{p}", "error")

    def activate(self):
        ids = self.table.selected_ids()
        if ids:
            self.app.load_model(ids[0])

    def evaluate(self):
        if not self.app.require_model():
            return
        y = filedialog.askopenfilename(title="Select dataset data.yaml", filetypes=[("YAML", "*.yaml *.yml")])
        if not y:
            return
        self.btn_eval.configure(state="disabled", text="Evaluating…")
        s = self.app.settings

        def work():
            return self.app.loader.evaluate(y, float(s.get("conf_threshold")), float(s.get("iou_threshold")))

        def done(m, err):
            self.btn_eval.configure(state="normal", text="📈 Evaluate with data.yaml")
            if err:
                self.app.error("Evaluation failed", err)
                return
            self.app.db.update_model_metrics(self.app.loader.path, m["precision"], m["recall"], m["map50"], m["map5095"])
            self.refresh()

        self.app.run_bg(work, done)
