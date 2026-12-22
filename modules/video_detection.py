"""Video file detection page."""
import json
import shutil
from pathlib import Path
from tkinter import filedialog

import cv2
import customtkinter as ctk

from config import COLORS as C, VIDEO_EXT
from core.video_processor import VideoWorker
from modules.ui_kit import (Card, DataTable, ImagePanel, Page, StatusBadge, button, label, notify, option_menu,
                            section_title, switch)
from utils.file_utils import ascii_video_path, fmt_time
from utils.validation import validate_video


class VideoPage(Page):
    def __init__(self, master, app):
        super().__init__(master, app, "Video Detection", "Analyze recorded videos frame by frame", scroll=False)
        self.path, self.worker, self._seq, self._shown_state = None, None, -1, None
        self.events = []

        bar = Card(self.body)
        bar.pack(fill="x", padx=6, pady=(0, 8))
        r = ctk.CTkFrame(bar, fg_color="transparent")
        r.pack(fill="x", padx=14, pady=10)
        button(r, "📂  Upload Video", self.browse, width=140).pack(side="left", padx=3)
        self.btn_play = button(r, "▶  Start", self.start, "secondary", width=100, state="disabled")
        self.btn_play.pack(side="left", padx=3)
        self.btn_pause = button(r, "⏸  Pause", self.toggle_pause, "outline", width=100, state="disabled")
        self.btn_pause.pack(side="left", padx=3)
        self.btn_stop = button(r, "⏹  Stop", self.stop, "danger", width=90, state="disabled")
        self.btn_stop.pack(side="left", padx=3)
        label(r, "Analyze every", 12, color=C["text2"]).pack(side="left", padx=(14, 4))
        self.stride = option_menu(r, ["1", "2", "3", "5", "10"], width=70)
        self.stride.pack(side="left")
        label(r, "frame(s)", 12, color=C["text2"]).pack(side="left", padx=4)
        self.rec = switch(r, "Record processed video")
        self.rec.select()
        self.rec.pack(side="left", padx=12)

        main = ctk.CTkFrame(self.body, fg_color="transparent")
        main.pack(fill="both", expand=True)
        main.columnconfigure(0, weight=1)
        main.rowconfigure(0, weight=1)
        self.view = ImagePanel(main, "Video Preview", 360, "Upload a video to begin")
        self.view.grid(row=0, column=0, sticky="nsew", padx=6)

        side = Card(main, width=330)
        side.grid(row=0, column=1, sticky="ns", padx=6)
        side.grid_propagate(False)
        section_title(side, "Analysis").pack(anchor="w", padx=16, pady=(14, 4))
        self.badge = StatusBadge(side, "IDLE", width=170)
        self.badge.pack(anchor="w", padx=16)
        self.badge.configure(fg_color=C["secondary"])
        self.lbl_file = label(side, "No file", 12, color=C["text2"], wraplength=290, justify="left")
        self.lbl_file.pack(anchor="w", padx=16, pady=(6, 0))
        self.lbl_prog = label(side, "Frame 0 / 0", 12)
        self.lbl_prog.pack(anchor="w", padx=16, pady=(8, 0))
        self.bar = ctk.CTkProgressBar(side, progress_color=C["primary"], fg_color=C["bg_alt"], height=10)
        self.bar.set(0)
        self.bar.pack(fill="x", padx=16, pady=4)
        self.lbl_fps = label(side, "Processing FPS: 0.0", 12)
        self.lbl_fps.pack(anchor="w", padx=16)
        self.lbl_ev = label(side, "Fire events: 0     Smoke events: 0", 12, "bold")
        self.lbl_ev.pack(anchor="w", padx=16, pady=(6, 6))
        self.table = DataTable(side, ("Time", "Type", "Conf."), (90, 90, 60), height=7)
        self.table.pack(fill="both", expand=True, padx=12, pady=4)
        self.btn_export = button(side, "📤  Export Processed Video", self.export_video, "outline", width=290,
                                 state="disabled")
        self.btn_export.pack(padx=16, pady=(6, 3))
        self.btn_sum = button(side, "📝  Save Summary", self.save_summary, "outline", width=290, state="disabled")
        self.btn_sum.pack(padx=16, pady=(3, 14))
        self.after(100, self._poll)

    def browse(self):
        if self.worker:
            return
        p = filedialog.askopenfilename(title="Select video",
                                       filetypes=[("Videos", " ".join(f"*{e}" for e in VIDEO_EXT)), ("All", "*.*")])
        if not p:
            return
        ok, msg = validate_video(p)
        if not ok:
            notify(self.app, "Invalid video", msg, "error")
            return
        self.path = p
        cap = cv2.VideoCapture(ascii_video_path(p))
        okf, frame = cap.read()
        cap.release()
        if okf:
            self.view.set_frame(frame)
        self.lbl_file.configure(text=Path(p).name)
        self.btn_play.configure(state="normal")
        self.table.set_rows([])
        self.events = []
        self.bar.set(0)
        self.lbl_prog.configure(text="Frame 0 / 0")
        self.lbl_ev.configure(text="Fire events: 0     Smoke events: 0")
        self.btn_export.configure(state="disabled")
        self.btn_sum.configure(state="disabled")

    def start(self):
        if not self.path or self.worker or not self.app.require_model():
            return
        self.events = []
        self.table.set_rows([])
        self.worker = VideoWorker(self.path, self.app.detector, self.app.alerts, int(self.stride.get()),
                                  bool(self.rec.get()))
        self.worker.start()
        self._seq = -1
        self.btn_play.configure(state="disabled")
        self.btn_pause.configure(state="normal", text="⏸  Pause")
        self.btn_stop.configure(state="normal")
        self.btn_export.configure(state="disabled")
        self.btn_sum.configure(state="disabled")

    def toggle_pause(self):
        if not self.worker:
            return
        if self.worker.paused:
            self.worker.resume()
            self.btn_pause.configure(text="⏸  Pause")
        else:
            self.worker.pause()
            self.btn_pause.configure(text="▶  Resume")

    def stop(self):
        if self.worker:
            self.worker.stop()

    def _poll(self):
        w = self.worker
        if w:
            snap = w.snapshot()
            if snap and snap["seq"] != self._seq and self.winfo_ismapped():
                self._seq = snap["seq"]
                self.view.set_frame(snap["frame"])
                self.badge.set_level(snap["level"])
                tot = snap["total"] or 0
                self.lbl_prog.configure(text=f"Frame {snap['idx']} / {tot or '?'}   •   {fmt_time(snap['pos'])}")
                self.bar.set(min(1.0, snap["idx"] / tot) if tot else 0)
                self.lbl_fps.configure(text=f"Processing FPS: {snap['fps']:.1f}")
                self.app.set_status(snap["level"], f"Video: {snap['status']}")
            while not w.events.empty():
                e = w.events.get()
                self.events.append(e)
                self.table.tree.insert("", "end", values=(e["video_time"], e["type"], f"{e['confidence'] * 100:.0f}%"),
                                       tags=(e["type"],))
                fire = sum("Fire" in x["type"] for x in self.events)
                smoke = sum("Smoke" in x["type"] for x in self.events)
                self.lbl_ev.configure(text=f"Fire events: {fire}     Smoke events: {smoke}")
            if not w.is_alive():
                self._finished(w)
        self.after(30, self._poll)

    def _finished(self, w):
        self.finished_worker, self.worker = w, None
        self.btn_play.configure(state="normal")
        self.btn_pause.configure(state="disabled", text="⏸  Pause")
        self.btn_stop.configure(state="disabled")
        self.btn_sum.configure(state="normal")
        if w.output_path and Path(w.output_path).exists():
            self.btn_export.configure(state="normal")
        self.badge.configure(text=w.state.upper(), fg_color=C["secondary"] if w.state != "completed" else C["normal"])
        if w.state == "completed":
            self.bar.set(1)
        if w.error:
            notify(self.app, "Video error", w.error, "error")
        else:
            self.app.toast("Video analysis " + w.state, f"{len(w.event_list)} detection event(s) recorded.", "ok")

    def export_video(self):
        w = getattr(self, "finished_worker", None)
        if not w or not w.output_path:
            return
        p = filedialog.asksaveasfilename(defaultextension=".mp4", initialfile=f"processed_{Path(self.path).stem}.mp4",
                                         filetypes=[("MP4 video", "*.mp4")])
        if p:
            try:
                shutil.copyfile(w.output_path, p)
                self.app.toast("Video exported", p, "ok")
            except Exception as exc:
                self.app.error("Could not export video", exc)

    def save_summary(self):
        w = getattr(self, "finished_worker", None)
        if not w:
            return
        p = filedialog.asksaveasfilename(defaultextension=".json", initialfile=f"summary_{Path(self.path).stem}.json",
                                         filetypes=[("JSON", "*.json")])
        if p:
            try:
                data = dict(w.totals, events=[{k: e[k] for k in ("video_time", "timestamp", "type", "level",
                                                                   "confidence", "screenshot")} for e in w.event_list])
                Path(p).write_text(json.dumps(data, indent=2), encoding="utf-8")
                self.app.toast("Summary saved", p, "ok")
            except Exception as exc:
                self.app.error("Could not save summary", exc)

    def on_close(self):
        if self.worker:
            self.worker.stop()
            self.worker.join(timeout=5)
