"""Settings page."""
from tkinter import filedialog

import customtkinter as ctk

from config import APP_FULL_NAME, APP_VERSION, COLORS as C, DISCLAIMER
from modules.ui_kit import Card, Page, button, confirm, entry, label, notify, option_menu, section_title, slider, switch
from utils.validation import to_float


class SettingsPage(Page):
    def __init__(self, master, app):
        super().__init__(master, app, "Settings", "Preferences are saved and restored on restart")
        button(self.header_right, "💾  Save Settings", self.save, width=150).pack(side="left", padx=4)
        button(self.header_right, "Reset Defaults", self.reset, "outline", width=130).pack(side="left", padx=4)

        def row(card, text):
            r = ctk.CTkFrame(card, fg_color="transparent")
            r.pack(fill="x", padx=18, pady=5)
            label(r, text, 13, color=C["text2"], width=190, anchor="w").pack(side="left")
            return r

        det = Card(self.body)
        det.pack(fill="x", padx=6, pady=6)
        section_title(det, "Detection").pack(anchor="w", padx=18, pady=(14, 4))
        r = row(det, "Model file")
        self.model = entry(r, 420)
        self.model.pack(side="left")
        button(r, "Browse", lambda: self._pick_file(self.model), "outline", width=90).pack(side="left", padx=6)
        r = row(det, "Confidence threshold")
        self.conf = slider(r, 0.05, 0.95, lambda v: self.l_conf.configure(text=f"{v:.2f}"), width=260)
        self.conf.pack(side="left")
        self.l_conf = label(r, "", 12)
        self.l_conf.pack(side="left", padx=10)
        r = row(det, "IoU threshold")
        self.iou = slider(r, 0.1, 0.95, lambda v: self.l_iou.configure(text=f"{v:.2f}"), width=260)
        self.iou.pack(side="left")
        self.l_iou = label(r, "", 12)
        self.l_iou.pack(side="left", padx=10)
        r = row(det, "Camera")
        self.cam = option_menu(r, [f"Camera {i}" for i in range(6)], width=140)
        self.cam.pack(side="left")
        label(det, "", 4).pack()

        al = Card(self.body)
        al.pack(fill="x", padx=6, pady=6)
        section_title(al, "Alarm & Alerts").pack(anchor="w", padx=18, pady=(14, 4))
        r = row(al, "Alarm sound")
        self.alarm = switch(r, "Enabled")
        self.alarm.pack(side="left")
        button(r, "Test", lambda: app.alerts.play_alarm(force=True), "outline", width=70).pack(side="left", padx=16)
        r = row(al, "Alarm volume")
        self.vol = slider(r, 0, 1, lambda v: self.l_vol.configure(text=f"{v * 100:.0f}%"), width=260)
        self.vol.pack(side="left")
        self.l_vol = label(r, "", 12)
        self.l_vol.pack(side="left", padx=10)
        r = row(al, "Alert cooldown (seconds)")
        self.cool = entry(r, 100)
        self.cool.pack(side="left")
        r = row(al, "Alert sensitivity (min conf.)")
        self.sens = slider(r, 0.1, 0.95, lambda v: self.l_sens.configure(text=f"{v:.2f}"), width=260)
        self.sens.pack(side="left")
        self.l_sens = label(r, "", 12)
        self.l_sens.pack(side="left", padx=10)
        r = row(al, "Save evidence frames")
        self.evid = switch(r, "Enabled")
        self.evid.pack(side="left")
        label(al, "", 4).pack()

        st = Card(self.body)
        st.pack(fill="x", padx=6, pady=6)
        section_title(st, "Storage").pack(anchor="w", padx=18, pady=(14, 4))
        r = row(st, "Screenshot directory")
        self.shot = entry(r, 420)
        self.shot.pack(side="left")
        button(r, "Browse", lambda: self._pick_dir(self.shot), "outline", width=90).pack(side="left", padx=6)
        r = row(st, "Report directory")
        self.rep = entry(r, 420)
        self.rep.pack(side="left")
        button(r, "Browse", lambda: self._pick_dir(self.rep), "outline", width=90).pack(side="left", padx=6)
        label(st, "", 4).pack()

        ab = Card(self.body)
        ab.pack(fill="x", padx=6, pady=6)
        section_title(ab, "Database, Theme & About").pack(anchor="w", padx=18, pady=(14, 4))
        self.db_lbl = label(ab, "", 12, justify="left", anchor="w")
        self.db_lbl.pack(anchor="w", padx=18)
        label(ab, "Theme: White & Brown (fixed)  •  Primary #795548  •  Sidebar #3B2923", 12, justify="left").pack(
            anchor="w", padx=18, pady=(6, 0))
        label(ab, f"{APP_FULL_NAME}\nVersion {APP_VERSION}  •  Python, CustomTkinter, OpenCV, YOLO11 (Ultralytics), "
                  f"PyTorch, SQLite", 12, "bold", justify="left").pack(anchor="w", padx=18, pady=(8, 0))
        label(ab, DISCLAIMER, 11, color=C["text2"], justify="left", wraplength=800).pack(anchor="w", padx=18, pady=(6, 16))

    def _pick_file(self, e):
        p = filedialog.askopenfilename(filetypes=[("PyTorch model", "*.pt")])
        if p:
            e.delete(0, "end")
            e.insert(0, p)

    def _pick_dir(self, e):
        p = filedialog.askdirectory()
        if p:
            e.delete(0, "end")
            e.insert(0, p)

    def on_show(self):
        s = self.app.settings
        for e, k in ((self.model, "model_path"), (self.shot, "screenshot_dir"), (self.rep, "report_dir"),
                     (self.cool, "alert_cooldown")):
            e.delete(0, "end")
            e.insert(0, str(s.get(k)))
        for sl, lb, k in ((self.conf, self.l_conf, "conf_threshold"), (self.iou, self.l_iou, "iou_threshold"),
                          (self.vol, self.l_vol, "alarm_volume"), (self.sens, self.l_sens, "alert_min_conf")):
            sl.set(float(s.get(k)))
            lb.configure(text=f"{float(s.get(k)) * (100 if k == 'alarm_volume' else 1):.{0 if k == 'alarm_volume' else 2}f}"
                              + ("%" if k == "alarm_volume" else ""))
        self.cam.set(f"Camera {int(s.get('camera_index'))}")
        (self.alarm.select if s.get("alarm_enabled") else self.alarm.deselect)()
        (self.evid.select if s.get("auto_save_evidence") else self.evid.deselect)()
        i = self.app.db.info()
        self.db_lbl.configure(text=f"Database: {i['path']}  ({i['size_kb']} KB)\nSessions: {i['sessions']}   "
                                   f"Detections: {i['detections']}   Alerts: {i['alerts']}")

    def save(self):
        try:
            cool = to_float(self.cool.get(), 0, 3600, "Alert cooldown")
        except ValueError as exc:
            notify(self.app, "Invalid value", str(exc), "warn")
            return
        s = self.app.settings
        old_model = s.get("model_path")
        s.set_many({"model_path": self.model.get().strip(), "conf_threshold": round(self.conf.get(), 2),
                    "iou_threshold": round(self.iou.get(), 2), "camera_index": int(self.cam.get().split()[-1]),
                    "alarm_enabled": bool(self.alarm.get()), "alarm_volume": round(self.vol.get(), 2),
                    "alert_cooldown": cool, "alert_min_conf": round(self.sens.get(), 2),
                    "auto_save_evidence": bool(self.evid.get()), "screenshot_dir": self.shot.get().strip(),
                    "report_dir": self.rep.get().strip()})
        self.app.toast("Settings saved", "Your preferences were stored.", "ok")
        if self.model.get().strip() != old_model:
            self.app.load_model(self.model.get().strip())

    def reset(self):
        if confirm(self.app, "Reset settings", "Restore all settings to their defaults?", "Reset", danger=True):
            self.app.settings.reset()
            self.on_show()
