"""YOLO11 model loading and validation. Never fabricates detections."""
import threading
from pathlib import Path

import numpy as np

from config import CLASS_NAMES


class ModelLoader:
    def __init__(self):
        self.model = None
        self.path = None
        self.info = {}
        self.class_map = {}
        self.error = None
        self.loading = False
        self._lock = threading.RLock()

    @property
    def ready(self):
        return self.model is not None and bool(self.class_map)

    @property
    def status_text(self):
        if self.loading:
            return "Loading model…"
        if self.ready:
            return f"Loaded: {self.info.get('name', '')}"
        return self.error or "No model loaded"

    def unload(self):
        with self._lock:
            self.model, self.class_map, self.info = None, {}, {}

    def load(self, path):
        """Return (ok, message). On failure the previous model is kept unloaded."""
        with self._lock:
            self.loading = True
            try:
                return self._load(Path(path))
            finally:
                self.loading = False

    def _fail(self, msg):
        self.model, self.class_map, self.info = None, {}, {}
        self.error = msg
        return False, msg

    def _load(self, p):
        if not p.is_file():
            return self._fail(f"Model file not found: {p}")
        if p.suffix.lower() != ".pt":
            return self._fail("Model must be a YOLO11 .pt file.")
        if p.stat().st_size < 1024:
            return self._fail("Model file is empty or corrupted.")
        try:
            from ultralytics import YOLO
        except ImportError:
            return self._fail("The 'ultralytics' package is not installed (pip install ultralytics).")
        try:
            model = YOLO(str(p))
        except Exception as exc:
            return self._fail(f"Model file is corrupted or incompatible: {exc}")
        if getattr(model, "task", "detect") != "detect":
            return self._fail("Model is not an object-detection model.")

        names = {int(k): str(v) for k, v in dict(model.names).items()}
        cmap = {}
        for k, n in names.items():
            low = n.lower()
            if "fire" in low or "flame" in low:
                cmap[k] = "Fire"
            elif "smoke" in low:
                cmap[k] = "Smoke"
        if not cmap:
            generic = all(n.isdigit() or n.lower().startswith(("class", "label")) for n in names.values())
            if generic and len(names) == 2:
                cmap = dict(CLASS_NAMES)
            else:
                return self._fail("This model has no Fire/Smoke classes (found: "
                                  f"{', '.join(names.values())}). A custom-trained fire & smoke model is required.")
        try:  # warm-up also validates that inference works
            model.predict(np.zeros((64, 64, 3), np.uint8), verbose=False)
        except Exception as exc:
            return self._fail(f"Model failed a test inference: {exc}")

        try:
            params = sum(x.numel() for x in model.model.parameters())
        except Exception:
            params = None
        try:
            import torch
            device = "CUDA GPU" if torch.cuda.is_available() else "CPU"
        except Exception:
            device = "CPU"
        self.model, self.class_map, self.path, self.error = model, cmap, str(p), None
        self.info = {"name": p.name, "path": str(p), "size_mb": round(p.stat().st_size / 1048576, 2),
                     "task": getattr(model, "task", "detect"), "classes": ", ".join(names.values()),
                     "parameters": params, "device": device}
        return True, f"Model '{p.name}' loaded successfully."

    def evaluate(self, data_yaml, conf, iou):
        """Run Ultralytics validation; returns dict of metrics."""
        if not self.ready:
            raise RuntimeError("No model loaded.")
        with self._lock:
            res = self.model.val(data=str(data_yaml), conf=conf, iou=iou, verbose=False, plots=False)
        b = res.box
        return {"precision": float(b.mp), "recall": float(b.mr), "map50": float(b.map50),
                "map5095": float(b.map)}
