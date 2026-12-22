from pathlib import Path

APP_NAME = "ZaBir HaSan"
APP_FULL_NAME = "Fire and Smoke Detection System"
APP_VERSION = "1.0.0"

BASE_DIR = Path(__file__).resolve().parent
ASSETS_DIR = BASE_DIR / "assets"
SOUNDS_DIR = ASSETS_DIR / "sounds"
MODELS_DIR = BASE_DIR / "models"
DB_PATH = BASE_DIR / "database" / "fireguard.db"
REPORTS_DIR = BASE_DIR / "reports"
DETECTIONS_DIR = BASE_DIR / "detections"
DEFAULT_MODEL_PATH = MODELS_DIR / "fire_smoke_best.pt"

# Class mapping required by the project specification.
CLASS_NAMES = {0: "Fire", 1: "Smoke"}

IMAGE_EXT = (".jpg", ".jpeg", ".png", ".bmp")
VIDEO_EXT = (".mp4", ".avi", ".mov", ".mkv", ".wmv", ".flv", ".m4v")

FONT_FAMILY = "Segoe UI"

COLORS = {
    "bg": "#F8F6F2",
    "bg_alt": "#EFE9E2",
    "sidebar": "#3B2923",
    "sidebar_hover": "#53392F",
    "sidebar_text": "#E8DDD6",
    "primary": "#795548",
    "primary_dark": "#5D4037",
    "secondary": "#A1887F",
    "card": "#FFFFFF",
    "text": "#33251F",
    "text2": "#8D817A",
    "border": "#E7E0D8",
    "fire": "#D84315",
    "smoke": "#D69E36",
    "normal": "#558B62",
    "emergency": "#8E0000",
}

DEFAULT_SETTINGS = {
    "model_path": str(DEFAULT_MODEL_PATH),
    "conf_threshold": 0.40,
    "iou_threshold": 0.45,
    "camera_index": 0,
    "alarm_enabled": True,
    "alarm_volume": 0.8,
    "alert_cooldown": 10,        # seconds between alerts for one source/session
    "alert_min_conf": 0.50,      # alert sensitivity: minimum confidence that raises an alert
    "auto_save_evidence": True,
    "screenshot_dir": str(DETECTIONS_DIR),
    "report_dir": str(REPORTS_DIR),
}

DISCLAIMER = ("Fire and Smoke Detection System is an AI-assisted monitoring and early-warning tool. It is not a replacement "
              "for certified fire alarms, smoke detectors, or emergency safety systems.")

MODEL_SETUP_TEXT = (
    "No trained fire/smoke model is loaded.\n\n"
    "Fire and Smoke Detection System does not fake detections: a custom-trained YOLO11 model with the classes\n"
    "    0 = Fire   and   1 = Smoke\n"
    "is required.\n\n"
    "How to obtain one:\n"
    "1. Download a labelled fire & smoke dataset in YOLO format (e.g. from Roboflow Universe or Kaggle).\n"
    "2. Train YOLO11:\n"
    "      yolo detect train model=yolo11n.pt data=data.yaml epochs=100 imgsz=640\n"
    "3. Copy runs/detect/train/weights/best.pt to  models/fire_smoke_best.pt\n"
    "   (or use 'Load Model File' in Model Management to select it).\n"
    "4. Optionally click 'Evaluate' with your data.yaml to store mAP / precision / recall."
)


def ensure_dirs():
    for d in (ASSETS_DIR, SOUNDS_DIR, ASSETS_DIR / "icons", ASSETS_DIR / "images", ASSETS_DIR / "fonts",
              MODELS_DIR, DB_PATH.parent, REPORTS_DIR, DETECTIONS_DIR):
        d.mkdir(parents=True, exist_ok=True)
