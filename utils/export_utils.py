"""CSV / Excel export helpers."""
import pandas as pd

HISTORY_COLUMNS = {
    "id": "Detection ID", "timestamp": "Date & Time", "detection_type": "Detection Type",
    "confidence": "Confidence", "fire_count": "Fire Objects", "smoke_count": "Smoke Objects",
    "source": "Source", "source_name": "Camera / File", "screenshot_path": "Screenshot",
    "alert_status": "Alert Status",
}


def _pretty(df):
    out = df.rename(columns=HISTORY_COLUMNS).copy()
    if "Confidence" in out:
        out["Confidence"] = (out["Confidence"] * 100).round(1)
        out = out.rename(columns={"Confidence": "Confidence (%)"})
    return out


def export_csv(df, path):
    _pretty(df).to_csv(path, index=False, encoding="utf-8-sig")


def export_excel(df, path):
    _pretty(df).to_excel(path, index=False, sheet_name="Detections", engine="openpyxl")
