<div align="center">

# 🔥 Fire & Smoke Detection System

> **A premium desktop AI early-warning platform** — real YOLO11 inference, live analytics, and a polished White & Brown interface. Built with Python, CustomTkinter, OpenCV, Ultralytics YOLO11, and SQLite.

</div>

---

## ✨ Overview

Fire & Smoke Detection System is a **desktop fire & smoke detection suite** that combines a refined, modern UI with a real computer-vision pipeline. It doesn't fake results — every detection comes from a trained YOLO11 model with `fire` and `smoke` classes. Without a valid model, the app shows clear setup instructions instead of inventing output.


---

## 🧭 Feature Highlights

| Area | What you get |
|---|---|
| **Dashboard** | Live status, detection counters, and quick-access tiles |
| **Detection Modes** | Image, webcam, and video file inference |
| **Alerts** | NORMAL / WARNING / CRITICAL / EMERGENCY banners + alarm sound |
| **History** | Filterable event log backed by SQLite |
| **Analytics** | Trends, breakdowns, and detection statistics |
| **Reports** | Export to **PDF, CSV, and Excel** |
| **Model Management** | Load, validate, and evaluate custom models |
| **Settings** | Persistent configuration (cooldown, min confidence, etc.) |
| **Evidence** | Frames saved to `detections/`, reports to `reports/` |

---

## 🎨 Design

- **Palette:** Warm white surfaces with rich brown accents — clean, calm, and legible under stress.
- **Layout:** 10 dedicated pages with consistent spacing, clear typography, and a persistent navigation rail.
- **Feedback:** Alert banners, sound cues, and status chips that make system state obvious at a glance.

---

## 🛠️ Windows Installation

```bat
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
:: place your trained model at models\fire_smoke_best.pt
python main.py
```

- **Python 3.10+** required.
- For **GPU inference**, install the CUDA build of PyTorch first → [pytorch.org](https://pytorch.org).

---

## 🧠 The Model (Required)

Detection is **real YOLO11 inference only**. You need a custom model with:

```
class 0 = Fire
class 1 = Smoke
```

Generic models (e.g. `yolo11n.pt`) are **rejected** — they contain no fire/smoke classes. Without a model, the app displays setup instructions and **never fabricates results**.

### Train Your Own

1. **Get a dataset** — YOLO-format fire & smoke data (Roboflow Universe, Kaggle, …) with a `data.yaml` listing `fire` and `smoke`.
2. **Train:**
   ```bash
   yolo detect train model=yolo11n.pt data=data.yaml epochs=100 imgsz=640
   ```
3. **Deploy:** Copy `runs/detect/train/weights/best.pt` → `models/fire_smoke_best.pt` (or use **Model Management → Load Model File**).
4. **Evaluate (optional):** **Model Management → Evaluate** stores precision / recall / mAP for the model.

---

## ✅ Verification Performed

The full GUI was exercised under a virtual display with a stand-in detector:

- All **10 pages** rendered and navigable
- **Image / video / webcam** workflows — including camera release and the no-camera error path
- **Alert banner + acknowledge** flow
- **History filters**
- **PDF / CSV / Excel** export
- **Settings persistence**
- **Model validation rules** — fire/smoke accepted; COCO, corrupted, empty, and missing files rejected

> Real YOLO inference quality depends on the model you train.

---

## 📝 Notes

- **Alerts:** `NORMAL` / `WARNING` (smoke) / `CRITICAL` (fire) / `EMERGENCY` (both). Cooldown and minimum confidence are configurable; for videos, cooldown uses **video time**. Evidence frames → `detections/`, reports → `reports/`.
- **Dashboard counters:** "Fire/Smoke detections" counts stored detection events (one per alert/image); "Normal frames" counts analysed frames with no detection.
- **Webcam behavior:** Keeps running when you switch pages and is released when you press **Stop** or close the app.
- **Path caveat:** Video paths with non-ASCII characters can fail on Windows OpenCV builds — use a plain path if a video won't open.

---

## 🚀 Quick Start Checklist

- [ ] Install Python 3.10+
- [ ] Create & activate venv
- [ ] `pip install -r requirements.txt`
- [ ] Train or obtain a fire/smoke YOLO11 model
- [ ] Place it at `models/fire_smoke_best.pt`
- [ ] Run `python main.py`

---
## 👨‍💻 Developer

<p align="center">
  <b>Zabir Hasan</b>
  <br />
  Python Developer | Machine Learning Enthusiast
  <br />
  🌐 <a href="https://www.zabirhasan.com">www.zabirhasan.com</a>
</p>
