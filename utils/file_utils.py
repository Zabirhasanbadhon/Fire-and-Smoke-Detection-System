"""File helpers (unicode-safe image IO, opening paths, safe names)."""
import os
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np


def read_image(path):
    data = np.fromfile(str(path), dtype=np.uint8)
    return cv2.imdecode(data, cv2.IMREAD_COLOR)


def write_image(path, img):
    ext = Path(path).suffix or ".jpg"
    ok, buf = cv2.imencode(ext, img)
    if not ok:
        raise IOError(f"Could not encode image as {ext}")
    buf.tofile(str(path))


def save_detection_image(img, directory, prefix="detection"):
    d = Path(directory)
    d.mkdir(parents=True, exist_ok=True)
    path = d / f"{safe_name(prefix)}_{datetime.now():%Y%m%d_%H%M%S_%f}.jpg"
    write_image(path, img)
    return str(path)


def safe_name(text):
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", str(text)).strip("_") or "file"


def open_path(path):
    path = str(path)
    if not os.path.exists(path):
        raise FileNotFoundError(path)
    if sys.platform.startswith("win"):
        os.startfile(path)  # noqa
    elif sys.platform == "darwin":
        subprocess.Popen(["open", path])
    else:
        subprocess.Popen(["xdg-open", path])


def fmt_time(seconds):
    seconds = max(0, int(seconds))
    return f"{seconds // 3600:02d}:{seconds % 3600 // 60:02d}:{seconds % 60:02d}"


def ascii_video_path(path):
    """OpenCV on Windows cannot open paths with non-ASCII characters; copy such files to a temp ASCII path."""
    import shutil
    import tempfile
    path = str(path)
    try:
        path.encode("ascii")
        return path
    except UnicodeEncodeError:
        dst = Path(tempfile.gettempdir()) / "fireguard_video" / ("v_" + str(abs(hash(path))) + Path(path).suffix)
        dst.parent.mkdir(parents=True, exist_ok=True)
        if not dst.exists():
            shutil.copyfile(path, dst)
        return str(dst)
