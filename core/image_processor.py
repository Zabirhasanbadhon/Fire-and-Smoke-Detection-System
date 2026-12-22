"""Image-file detection workflow."""
import csv
from pathlib import Path

from utils.file_utils import read_image, write_image
from utils.validation import validate_image


def load_image(path):
    ok, msg = validate_image(path)
    if not ok:
        raise ValueError(msg)
    return read_image(path)


def analyse_image(detector, alerts, path, image):
    """Run detection, count the frame, raise alert if needed. Returns (result, alert_info)."""
    session = alerts.start_session("Image", Path(path).name)
    try:
        result = detector.detect(image)
        session.count(result)
        info = alerts.process(session, result, result.annotated, force=True)
    finally:
        alerts.end_session(session)
    return result, info


def save_annotated(path, result):
    write_image(path, result.annotated)


def export_result_csv(path, result, source_name):
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["File", "Status", "Fire objects", "Smoke objects", "Inference (ms)"])
        w.writerow([source_name, result.status_text, result.fire_count, result.smoke_count,
                    round(result.inference_ms, 1)])
        w.writerow([])
        w.writerow(["Class", "Confidence (%)", "x1", "y1", "x2", "y2"])
        for d in result.detections:
            w.writerow([d.label, round(d.confidence * 100, 1), *d.box])
