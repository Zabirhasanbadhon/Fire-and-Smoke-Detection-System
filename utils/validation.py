"""Input validation helpers."""
from datetime import datetime
from pathlib import Path

import cv2

from config import IMAGE_EXT, VIDEO_EXT
from utils.file_utils import ascii_video_path, read_image


def validate_image(path):
    p = Path(path)
    if not p.is_file():
        return False, "The selected file does not exist."
    if p.suffix.lower() not in IMAGE_EXT:
        return False, f"Unsupported image format. Use: {', '.join(IMAGE_EXT)}"
    try:
        if read_image(p) is None:
            return False, "The image is corrupted or cannot be decoded."
    except Exception as exc:
        return False, f"Could not read image: {exc}"
    return True, "OK"


def validate_video(path):
    p = Path(path)
    if not p.is_file():
        return False, "The selected file does not exist."
    if p.suffix.lower() not in VIDEO_EXT:
        return False, f"Unsupported video format. Use: {', '.join(VIDEO_EXT)}"
    try:
        cap = cv2.VideoCapture(ascii_video_path(p))
    except OSError as exc:
        return False, f"Could not read video: {exc}"
    try:
        ok = cap.isOpened() and cap.read()[0]
    finally:
        cap.release()
    return (True, "OK") if ok else (False, "The video is corrupted or cannot be opened.")


def to_float(text, lo, hi, label):
    try:
        v = float(str(text).strip())
    except ValueError:
        raise ValueError(f"{label} must be a number.")
    if not lo <= v <= hi:
        raise ValueError(f"{label} must be between {lo} and {hi}.")
    return v


def parse_date(text, label="Date"):
    text = (text or "").strip()
    if not text:
        return None
    try:
        return datetime.strptime(text, "%Y-%m-%d").strftime("%Y-%m-%d")
    except ValueError:
        raise ValueError(f"{label} must use the format YYYY-MM-DD.")
