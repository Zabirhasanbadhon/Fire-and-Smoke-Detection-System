"""Alert management: levels, cooldown, evidence, DB records, alarm sound, sessions."""
import time
import wave as wavemod
from datetime import datetime

import numpy as np

from config import SOUNDS_DIR
from core.detector import level_for
from database.database import now_str
from utils.file_utils import save_detection_image


class Session:
    """Counts frames for one image / webcam run / video run and holds alert cooldown state."""

    def __init__(self, source, name):
        self.source, self.name = source, name
        self.started_at = now_str()
        self.frames = self.normal = self.fire = self.smoke = 0
        self.last_alert = None

    def count(self, result):
        self.frames += 1
        if result.fire_count:
            self.fire += 1
        if result.smoke_count:
            self.smoke += 1
        if not result.detections:
            self.normal += 1


def _ensure_alarm_file():
    path = SOUNDS_DIR / "alarm.wav"
    if not path.exists():
        SOUNDS_DIR.mkdir(parents=True, exist_ok=True)
        sr, dur = 22050, 1.2
        t = np.linspace(0, dur, int(sr * dur), False)
        freq = np.where((t * 3) % 1 < 0.5, 900.0, 650.0)
        sig = 0.45 * np.sin(2 * np.pi * np.cumsum(freq) / sr)
        with wavemod.open(str(path), "wb") as f:
            f.setnchannels(1)
            f.setsampwidth(2)
            f.setframerate(sr)
            f.writeframes((sig * 32767).astype("<i2").tobytes())
    return path


class AlertManager:
    def __init__(self, db, settings):
        self.db, self.settings = db, settings
        self.listeners = []
        self._sound = None
        self._chan = None
        self._audio_failed = False

    def add_listener(self, fn):
        self.listeners.append(fn)

    # ------------------------------------------------------------ sessions
    def start_session(self, source, name):
        return Session(source, name)

    def end_session(self, session):
        if session.frames > 0:
            try:
                self.db.add_session(session)
            except Exception as exc:
                print("Could not save session:", exc)

    # ------------------------------------------------------------ alerting
    def process(self, session, result, frame, now=None, force=False):
        """Evaluate a detection result. Returns alert info dict if an alert was raised."""
        min_conf = float(self.settings.get("alert_min_conf"))
        fire = [d for d in result.detections if d.label == "Fire" and d.confidence >= min_conf]
        smoke = [d for d in result.detections if d.label == "Smoke" and d.confidence >= min_conf]
        if not fire and not smoke:
            return None
        now = time.monotonic() if now is None else now
        cooldown = float(self.settings.get("alert_cooldown"))
        if not force and session.last_alert is not None and now - session.last_alert < cooldown:
            return None
        session.last_alert = now

        level = level_for(len(fire), len(smoke))
        dtype = "Fire + Smoke" if fire and smoke else ("Fire" if fire else "Smoke")
        conf = max(d.confidence for d in fire + smoke)
        path = ""
        if self.settings.get("auto_save_evidence"):
            try:
                path = save_detection_image(frame, self.settings.get("screenshot_dir"),
                                            f"{session.source}_{dtype.replace(' + ', '_')}")
            except Exception as exc:
                print("Could not save evidence:", exc)
        ts = now_str()
        det_id = self.db.add_detection(ts, dtype, conf, len(fire), len(smoke), session.source, session.name, path)
        alert_id = self.db.add_alert(ts, level, dtype, conf, session.source, session.name, path, det_id)
        self.play_alarm()
        info = {"id": alert_id, "detection_id": det_id, "timestamp": ts, "level": level, "type": dtype,
                "confidence": conf, "source": session.source, "name": session.name, "screenshot": path}
        for fn in list(self.listeners):
            try:
                fn(info)
            except Exception as exc:
                print("Alert listener error:", exc)
        return info

    # ------------------------------------------------------------ sound
    def _init_audio(self):
        if self._sound is not None or self._audio_failed:
            return self._sound is not None
        try:
            import pygame
            pygame.mixer.init()
            self._sound = pygame.mixer.Sound(str(_ensure_alarm_file()))
        except Exception as exc:
            print("Alarm sound unavailable:", exc)
            self._audio_failed = True
        return self._sound is not None

    def play_alarm(self, force=False):
        if not (force or self.settings.get("alarm_enabled")) or not self._init_audio():
            return
        try:
            self._sound.set_volume(float(self.settings.get("alarm_volume")))
            if self._chan is None or not self._chan.get_busy():
                self._chan = self._sound.play()
        except Exception as exc:
            print("Alarm error:", exc)

    def shutdown(self):
        try:
            import pygame
            if pygame.mixer.get_init():
                pygame.mixer.quit()
        except Exception:
            pass
