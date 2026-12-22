"""Real-time webcam detection page."""
import customtkinter as ctk

from config import COLORS as C
from core.video_processor import CameraWorker, list_cameras
from modules.ui_kit import (Card, ImagePanel, Page, StatusBadge, button, label, notify, option_menu, section_title)
from utils.file_utils import save_detection_image


class WebcamPage(Page):
    def __init__(self, master, app):
        super().__init__(master, app, "Live Webcam Detection", "Real-time fire and smoke monitoring", scroll=False)
        self.worker, self._seq, self._last_frame = None, -1, None
        self.cam_values = ["Camera 0"]

        wrap = ctk.CTkFrame(self.body, fg_color="transparent")
        wrap.pack(fill="both", expand=True)
        wrap.columnconfigure(0, weight=1)
        wrap.columnconfigure(1, weight=0)
        wrap.rowconfigure(0, weight=1)
        self.view = ImagePanel(wrap, "Live Feed", 480, "Camera is off — press Start")
        self.view.grid(row=0, column=0, sticky="nsew", padx=6, pady=4)

        side = Card(wrap, width=300)
        side.grid(row=0, column=1, sticky="ns", padx=6, pady=4)
        side.grid_propagate(False)
        section_title(side, "Controls").pack(anchor="w", padx=18, pady=(16, 6))
        label(side, "Camera device", 12, color=C["text2"]).pack(anchor="w", padx=18)
        row = ctk.CTkFrame(side, fg_color="transparent")
        row.pack(fill="x", padx=18, pady=(2, 8))
        self.cam_menu = option_menu(row, self.cam_values, width=170)
        self.cam_menu.pack(side="left")
        self.cam_menu.set(f"Camera {int(app.settings.get('camera_index'))}")
        button(row, "⟳", self.scan, "outline", width=40).pack(side="left", padx=6)
        self.btn_start = button(side, "▶  Start Webcam", self.start, width=264)
        self.btn_start.pack(padx=18, pady=4)
        self.btn_pause = button(side, "⏸  Pause Detection", self.toggle_pause, "secondary", width=264, state="disabled")
        self.btn_pause.pack(padx=18, pady=4)
        self.btn_stop = button(side, "⏹  Stop Webcam", self.stop, "danger", width=264, state="disabled")
        self.btn_stop.pack(padx=18, pady=4)
        self.btn_shot = button(side, "📸  Capture Screenshot", self.shot, "outline", width=264, state="disabled")
        self.btn_shot.pack(padx=18, pady=4)

        section_title(side, "Live Status").pack(anchor="w", padx=18, pady=(16, 6))
        self.badge = StatusBadge(side, "OFFLINE", width=200)
        self.badge.pack(anchor="w", padx=18)
        self.badge.configure(fg_color=C["secondary"])
        self.lbl_status = label(side, "—", 12, color=C["text2"])
        self.lbl_status.pack(anchor="w", padx=18, pady=(6, 0))
        self.lbl_fps = label(side, "FPS: 0.0", 13, "bold")
        self.lbl_fps.pack(anchor="w", padx=18, pady=(8, 0))
        self.lbl_counts = label(side, "Fire: 0   Smoke: 0   Confidence: —", 12)
        self.lbl_counts.pack(anchor="w", padx=18, pady=2)
        label(side, "Alert log", 12, color=C["text2"]).pack(anchor="w", padx=18, pady=(10, 0))
        self.log = ctk.CTkTextbox(side, height=120, fg_color=C["bg"], text_color=C["text"], corner_radius=8,
                                  font=ctk.CTkFont(size=11))
        self.log.pack(fill="x", padx=18, pady=(2, 14))
        self.log.configure(state="disabled")
        self.after(100, self._poll)

    def scan(self):
        self.app.run_bg(list_cameras, self._scanned)

    def _scanned(self, cams, err):
        if err or not cams:
            notify(self.app, "No cameras found", "No working camera device was detected. Check that a webcam is "
                   "connected and not used by another application.", "warn")
            return
        self.cam_values = [f"Camera {i}" for i in cams]
        self.cam_menu.configure(values=self.cam_values)
        self.cam_menu.set(self.cam_values[0])

    def start(self):
        if self.worker and self.worker.is_alive():
            return
        if not self.app.require_model():
            return
        idx = int(self.cam_menu.get().split()[-1])
        self.app.settings.set("camera_index", idx)
        self.worker = CameraWorker(idx, self.app.detector, self.app.alerts)
        self.worker.start()
        self._seq = -1
        self.btn_start.configure(state="disabled")
        self.btn_pause.configure(state="normal", text="⏸  Pause Detection")
        self.btn_stop.configure(state="normal")
        self.btn_shot.configure(state="normal")
        self.badge.set_level("PAUSED", "STARTING…")

    def toggle_pause(self):
        if not self.worker:
            return
        if self.worker.paused:
            self.worker.resume()
            self.btn_pause.configure(text="⏸  Pause Detection")
        else:
            self.worker.pause()
            self.btn_pause.configure(text="▶  Resume Detection")

    def stop(self):
        if self.worker:
            self.worker.stop()
        self.btn_stop.configure(state="disabled")

    def shot(self):
        if self._last_frame is None:
            return
        try:
            p = save_detection_image(self._last_frame, self.app.settings.get("screenshot_dir"), "webcam_screenshot")
            self.app.toast("Screenshot saved", p, "ok")
        except Exception as exc:
            self.app.error("Could not save screenshot", exc)

    def _poll(self):
        w = self.worker
        if w:
            snap = w.snapshot()
            if snap and snap["seq"] != self._seq and self.winfo_ismapped():
                self._seq = snap["seq"]
                self._last_frame = snap["frame"]
                self.view.set_frame(snap["frame"])
                self.badge.set_level(snap["level"])
                self.lbl_status.configure(text=snap["status"])
                self.lbl_fps.configure(text=f"FPS: {snap['fps']:.1f}")
                c = f"{snap['conf'] * 100:.0f}%" if snap["conf"] else "—"
                self.lbl_counts.configure(text=f"Fire: {snap['fire']}   Smoke: {snap['smoke']}   Confidence: {c}")
                if snap["level"] != "PAUSED":
                    self.app.set_status(snap["level"], f"Webcam: {snap['status']}")
            while not w.events.empty():
                e = w.events.get()
                self.log.configure(state="normal")
                self.log.insert("end", f"{e['timestamp'][11:]}  {e['level']}  {e['type']} {e['confidence'] * 100:.0f}%\n")
                self.log.see("end")
                self.log.configure(state="disabled")
            if not w.is_alive():
                self._finished(w)
        self.after(30, self._poll)

    def _finished(self, w):
        self.worker = None
        self.btn_start.configure(state="normal")
        self.btn_pause.configure(state="disabled", text="⏸  Pause Detection")
        self.btn_stop.configure(state="disabled")
        self.btn_shot.configure(state="disabled")
        self.badge.configure(text="OFFLINE", fg_color=C["secondary"])
        self.lbl_fps.configure(text="FPS: 0.0")
        self.view.clear()
        self.app.set_status("NORMAL", "Webcam stopped")
        if w.error:
            notify(self.app, "Webcam error", w.error, "error")

    def on_close(self):
        if self.worker:
            self.worker.stop()
            self.worker.join(timeout=5)
