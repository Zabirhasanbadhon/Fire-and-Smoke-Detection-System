"""Background workers: webcam and video-file detection (threads, safe resource release)."""
import queue
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

import cv2

from config import DETECTIONS_DIR
from utils.file_utils import ascii_video_path, fmt_time


def open_camera(index):
    cap = cv2.VideoCapture(int(index), cv2.CAP_DSHOW) if sys.platform.startswith("win") else cv2.VideoCapture(int(index))
    try:
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
    except Exception:
        pass
    return cap


def list_cameras(max_index=5):
    found = []
    for i in range(max_index):
        cap = open_camera(i)
        try:
            if cap.isOpened() and cap.read()[0]:
                found.append(i)
        finally:
            cap.release()
    return found


class _Worker(threading.Thread):
    def __init__(self):
        super().__init__(daemon=True)
        self._stop_evt = threading.Event()
        self._active = threading.Event()
        self._active.set()
        self._lock = threading.Lock()
        self._snap = None
        self._seq = 0
        self.events = queue.Queue()
        self.error = None
        self.state = "starting"

    def pause(self):
        self._active.clear()

    def resume(self):
        self._active.set()

    @property
    def paused(self):
        return not self._active.is_set()

    def stop(self):
        self._stop_evt.set()
        self._active.set()

    def snapshot(self):
        with self._lock:
            return self._snap

    def _publish(self, **snap):
        with self._lock:
            self._seq += 1
            snap["seq"] = self._seq
            self._snap = snap


class CameraWorker(_Worker):
    def __init__(self, index, detector, alerts):
        super().__init__()
        self.index, self.detector, self.alerts = index, detector, alerts

    def run(self):
        cap = open_camera(self.index)
        if not cap.isOpened():
            self.error = f"Camera {self.index} is unavailable or in use by another application."
            self.state = "error"
            cap.release()
            return
        session = self.alerts.start_session("Webcam", f"Camera {self.index}")
        self.state = "running"
        fps, last, fails = 0.0, time.perf_counter(), 0
        try:
            while not self._stop_evt.is_set():
                ok, frame = cap.read()
                if not ok:
                    fails += 1
                    if fails > 30:
                        self.error = "Camera stream lost."
                        break
                    time.sleep(0.03)
                    continue
                fails = 0
                if self._active.is_set():
                    res = self.detector.detect(frame)
                    session.count(res)
                    info = self.alerts.process(session, res, res.annotated)
                    if info:
                        self.events.put(info)
                    img, level, status = res.annotated, res.level, res.status_text
                    fire, smoke, conf = res.fire_count, res.smoke_count, res.max_conf()
                else:
                    img, level, status, fire, smoke, conf = frame, "PAUSED", "Detection paused", 0, 0, 0.0
                now = time.perf_counter()
                inst = 1.0 / max(now - last, 1e-6)
                fps = inst if fps == 0 else 0.9 * fps + 0.1 * inst
                last = now
                self._publish(frame=img, fps=fps, level=level, status=status, fire=fire, smoke=smoke, conf=conf)
        except Exception as exc:
            self.error = str(exc)
        finally:
            cap.release()
            self.alerts.end_session(session)
            self.state = "error" if self.error else "stopped"


class VideoWorker(_Worker):
    def __init__(self, path, detector, alerts, stride=1, record=True):
        super().__init__()
        self.path, self.detector, self.alerts = Path(path), detector, alerts
        self.stride, self.record = max(1, int(stride)), record
        self.output_path = None
        self.event_list = []
        self.totals = {}

    def run(self):
        cap = cv2.VideoCapture(ascii_video_path(self.path))
        if not cap.isOpened():
            self.error, self.state = "The video could not be opened.", "error"
            return
        src_fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
        total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        w, h = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        writer = None
        if self.record:
            self.output_path = DETECTIONS_DIR / f"processed_{datetime.now():%Y%m%d_%H%M%S}.mp4"
            DETECTIONS_DIR.mkdir(parents=True, exist_ok=True)
            writer = cv2.VideoWriter(str(self.output_path), cv2.VideoWriter_fourcc(*"mp4v"), src_fps, (w, h))
            if not writer.isOpened():
                writer, self.output_path = None, None
        session = self.alerts.start_session("Video", self.path.name)
        self.state = "running"
        idx, last_res, fps, last_t = 0, None, 0.0, time.perf_counter()
        completed = False
        try:
            while not self._stop_evt.is_set():
                if not self._active.is_set():
                    self.state = "paused"
                    time.sleep(0.05)
                    continue
                self.state = "running"
                ok, frame = cap.read()
                if not ok:
                    completed = True
                    break
                idx += 1
                pos = idx / src_fps
                if (idx - 1) % self.stride == 0 or last_res is None:
                    last_res = self.detector.detect(frame)
                    session.count(last_res)
                    img = last_res.annotated
                    info = self.alerts.process(session, last_res, img, now=pos)
                    if info:
                        info["video_time"] = fmt_time(pos)
                        self.event_list.append(info)
                        self.events.put(info)
                else:
                    img = self.detector.draw(frame, last_res.detections)
                if writer is not None:
                    writer.write(img)
                now = time.perf_counter()
                inst = 1.0 / max(now - last_t, 1e-6)
                fps = inst if fps == 0 else 0.9 * fps + 0.1 * inst
                last_t = now
                self._publish(frame=img, fps=fps, idx=idx, total=total, pos=pos, level=last_res.level,
                              status=last_res.status_text, fire=last_res.fire_count, smoke=last_res.smoke_count)
        except Exception as exc:
            self.error = str(exc)
        finally:
            cap.release()
            if writer is not None:
                writer.release()
            self.totals = {"file": self.path.name, "frames_read": idx, "frames_analysed": session.frames,
                           "fire_frames": session.fire, "smoke_frames": session.smoke,
                           "normal_frames": session.normal, "duration_sec": round(idx / src_fps, 1)}
            self.alerts.end_session(session)
            self.state = "error" if self.error else ("completed" if completed else "stopped")
