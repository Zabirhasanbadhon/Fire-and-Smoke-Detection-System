"""Detector: runs real YOLO inference and draws results."""
import threading
import time
from dataclasses import dataclass, field

import cv2

from config import COLORS

LEVELS = ("NORMAL", "WARNING", "CRITICAL", "EMERGENCY")


def level_for(fire, smoke):
    if fire and smoke:
        return "EMERGENCY"
    if fire:
        return "CRITICAL"
    if smoke:
        return "WARNING"
    return "NORMAL"


def level_color(level):
    return {"NORMAL": COLORS["normal"], "WARNING": COLORS["smoke"], "CRITICAL": COLORS["fire"],
            "EMERGENCY": COLORS["emergency"]}.get(level, COLORS["secondary"])


def _bgr(hex_color):
    h = hex_color.lstrip("#")
    return int(h[4:6], 16), int(h[2:4], 16), int(h[0:2], 16)


BOX_COLORS = {"Fire": _bgr(COLORS["fire"]), "Smoke": _bgr(COLORS["smoke"])}


class ModelNotReadyError(RuntimeError):
    pass


@dataclass
class Detection:
    label: str
    confidence: float
    box: tuple


@dataclass
class DetectionResult:
    detections: list = field(default_factory=list)
    annotated: object = None
    inference_ms: float = 0.0

    @property
    def fire_count(self):
        return sum(d.label == "Fire" for d in self.detections)

    @property
    def smoke_count(self):
        return sum(d.label == "Smoke" for d in self.detections)

    def max_conf(self, label=None):
        c = [d.confidence for d in self.detections if label in (None, d.label)]
        return max(c) if c else 0.0

    @property
    def level(self):
        return level_for(self.fire_count, self.smoke_count)

    @property
    def status_text(self):
        return {"NORMAL": "No fire or smoke detected", "WARNING": "Smoke detected",
                "CRITICAL": "Fire detected", "EMERGENCY": "Fire and smoke detected"}[self.level]


class Detector:
    def __init__(self, loader, settings):
        self.loader, self.settings = loader, settings
        self._lock = threading.Lock()

    @property
    def ready(self):
        return self.loader.ready

    def detect(self, frame, conf=None, iou=None):
        if not self.loader.ready:
            raise ModelNotReadyError("No trained fire/smoke model is loaded.")
        conf = float(self.settings.get("conf_threshold")) if conf is None else conf
        iou = float(self.settings.get("iou_threshold")) if iou is None else iou
        t0 = time.perf_counter()
        with self._lock:
            res = self.loader.model.predict(frame, conf=conf, iou=iou, verbose=False)[0]
        dets = []
        if res.boxes is not None and len(res.boxes):
            xyxy = res.boxes.xyxy.cpu().numpy()
            confs = res.boxes.conf.cpu().numpy()
            clss = res.boxes.cls.cpu().numpy().astype(int)
            for b, c, k in zip(xyxy, confs, clss):
                label = self.loader.class_map.get(int(k))
                if label:
                    dets.append(Detection(label, float(c), tuple(int(v) for v in b)))
        ms = (time.perf_counter() - t0) * 1000
        return DetectionResult(dets, self.draw(frame, dets), ms)

    @staticmethod
    def draw(frame, dets):
        out = frame.copy()
        h, w = out.shape[:2]
        th = max(2, int(min(h, w) / 300))
        scale = max(0.5, min(h, w) / 900)
        for d in dets:
            x1, y1, x2, y2 = d.box
            col = BOX_COLORS.get(d.label, (255, 255, 255))
            cv2.rectangle(out, (x1, y1), (x2, y2), col, th)
            text = f"{d.label} {d.confidence * 100:.0f}%"
            (tw, tht), bl = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, scale, max(1, th - 1))
            ty = max(y1, tht + bl + 2)
            cv2.rectangle(out, (x1, ty - tht - bl - 4), (x1 + tw + 8, ty), col, -1)
            cv2.putText(out, text, (x1 + 4, ty - bl - 1), cv2.FONT_HERSHEY_SIMPLEX, scale, (255, 255, 255),
                        max(1, th - 1), cv2.LINE_AA)
        return out
