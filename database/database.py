"""SQLite database layer (thread-safe, parameterised queries only)."""
import json
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

import pandas as pd

SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at TEXT, ended_at TEXT, source TEXT, name TEXT,
    total_frames INTEGER DEFAULT 0, normal_frames INTEGER DEFAULT 0,
    fire_frames INTEGER DEFAULT 0, smoke_frames INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS detections(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL, detection_type TEXT NOT NULL, confidence REAL,
    fire_count INTEGER DEFAULT 0, smoke_count INTEGER DEFAULT 0,
    source TEXT, source_name TEXT, screenshot_path TEXT, alert_status TEXT DEFAULT 'Active');
CREATE TABLE IF NOT EXISTS alerts(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL, level TEXT, detection_type TEXT, confidence REAL,
    source TEXT, source_name TEXT, screenshot_path TEXT,
    acknowledged INTEGER DEFAULT 0, detection_id INTEGER);
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS models(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT, path TEXT UNIQUE, loaded_at TEXT, size_mb REAL, classes TEXT,
    precision REAL, recall REAL, map50 REAL, map5095 REAL, active INTEGER DEFAULT 0);
CREATE INDEX IF NOT EXISTS idx_det_ts ON detections(timestamp);
CREATE INDEX IF NOT EXISTS idx_alert_ts ON alerts(timestamp);
"""


def now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class Database:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        with self.connect() as c:
            c.executescript(SCHEMA)

    @contextmanager
    def connect(self):
        with self._lock:
            conn = sqlite3.connect(str(self.path), timeout=15)
            conn.row_factory = sqlite3.Row
            try:
                yield conn
                conn.commit()
            except Exception:
                conn.rollback()
                raise
            finally:
                conn.close()

    def execute(self, sql, params=()):
        with self.connect() as c:
            return c.execute(sql, params).lastrowid

    def query(self, sql, params=()):
        with self.connect() as c:
            return [dict(r) for r in c.execute(sql, params).fetchall()]

    def scalar(self, sql, params=(), default=0):
        with self.connect() as c:
            row = c.execute(sql, params).fetchone()
        return default if row is None or row[0] is None else row[0]

    # ---------------------------------------------------------------- writes
    def add_session(self, s):
        return self.execute(
            "INSERT INTO sessions(started_at,ended_at,source,name,total_frames,normal_frames,fire_frames,smoke_frames)"
            " VALUES(?,?,?,?,?,?,?,?)",
            (s.started_at, now_str(), s.source, s.name, s.frames, s.normal, s.fire, s.smoke))

    def add_detection(self, timestamp, detection_type, confidence, fire_count, smoke_count, source,
                      source_name, screenshot_path, alert_status="Active"):
        return self.execute(
            "INSERT INTO detections(timestamp,detection_type,confidence,fire_count,smoke_count,source,"
            "source_name,screenshot_path,alert_status) VALUES(?,?,?,?,?,?,?,?,?)",
            (timestamp, detection_type, float(confidence), int(fire_count), int(smoke_count), source,
             source_name, screenshot_path, alert_status))

    def add_alert(self, timestamp, level, detection_type, confidence, source, source_name, screenshot_path,
                  detection_id):
        return self.execute(
            "INSERT INTO alerts(timestamp,level,detection_type,confidence,source,source_name,screenshot_path,"
            "acknowledged,detection_id) VALUES(?,?,?,?,?,?,?,0,?)",
            (timestamp, level, detection_type, float(confidence), source, source_name, screenshot_path,
             detection_id))

    def delete_detections(self, ids):
        with self.connect() as c:
            c.executemany("DELETE FROM detections WHERE id=?", [(int(i),) for i in ids])

    def acknowledge_alerts(self, ids=None):
        with self.connect() as c:
            if ids is None:
                rows = c.execute("SELECT id, detection_id FROM alerts WHERE acknowledged=0").fetchall()
            else:
                rows = [c.execute("SELECT id, detection_id FROM alerts WHERE id=?", (int(i),)).fetchone()
                        for i in ids]
            for r in rows:
                if r is None:
                    continue
                c.execute("UPDATE alerts SET acknowledged=1 WHERE id=?", (r["id"],))
                if r["detection_id"]:
                    c.execute("UPDATE detections SET alert_status='Acknowledged' WHERE id=?",
                              (r["detection_id"],))
            return len([r for r in rows if r is not None])

    def clear_acknowledged_alerts(self):
        with self.connect() as c:
            return c.execute("DELETE FROM alerts WHERE acknowledged=1").rowcount

    # ---------------------------------------------------------------- reads
    def stats(self):
        return {
            "sessions": self.scalar("SELECT COUNT(*) FROM sessions"),
            "fire": self.scalar("SELECT COUNT(*) FROM detections WHERE fire_count>0"),
            "smoke": self.scalar("SELECT COUNT(*) FROM detections WHERE smoke_count>0"),
            "normal": self.scalar("SELECT SUM(normal_frames) FROM sessions"),
            "alerts": self.scalar("SELECT COUNT(*) FROM alerts"),
            "unack": self.scalar("SELECT COUNT(*) FROM alerts WHERE acknowledged=0"),
            "last": self.scalar("SELECT MAX(timestamp) FROM detections", default=None),
        }

    @staticmethod
    def _range(col, date_from, date_to, where, params):
        if date_from:
            where.append(f"{col} >= ?")
            params.append(f"{date_from} 00:00:00")
        if date_to:
            where.append(f"{col} <= ?")
            params.append(f"{date_to} 23:59:59")

    def detections_df(self, search=None, dtype=None, date_from=None, date_to=None):
        where, params = [], []
        if search:
            like = f"%{search}%"
            where.append("(CAST(id AS TEXT)=? OR source_name LIKE ? OR source LIKE ? OR detection_type LIKE ?)")
            params += [search, like, like, like]
        if dtype and dtype != "All":
            where.append("detection_type=?")
            params.append(dtype)
        self._range("timestamp", date_from, date_to, where, params)
        sql = "SELECT * FROM detections" + (" WHERE " + " AND ".join(where) if where else "") + \
              " ORDER BY timestamp DESC, id DESC"
        with self.connect() as c:
            return pd.read_sql_query(sql, c, params=params)

    def alerts_df(self, date_from=None, date_to=None):
        where, params = [], []
        self._range("timestamp", date_from, date_to, where, params)
        sql = "SELECT * FROM alerts" + (" WHERE " + " AND ".join(where) if where else "") + \
              " ORDER BY timestamp DESC, id DESC"
        with self.connect() as c:
            return pd.read_sql_query(sql, c, params=params)

    def recent_detections(self, n=8):
        return self.query("SELECT * FROM detections ORDER BY timestamp DESC, id DESC LIMIT ?", (n,))

    def recent_alerts(self, n=8):
        return self.query("SELECT * FROM alerts ORDER BY timestamp DESC, id DESC LIMIT ?", (n,))

    def get_detection(self, det_id):
        rows = self.query("SELECT * FROM detections WHERE id=?", (int(det_id),))
        return rows[0] if rows else None

    # ---------------------------------------------------------------- models
    def register_model(self, name, path, size_mb, classes):
        with self.connect() as c:
            c.execute(
                "INSERT INTO models(name,path,loaded_at,size_mb,classes) VALUES(?,?,?,?,?) "
                "ON CONFLICT(path) DO UPDATE SET name=excluded.name, loaded_at=excluded.loaded_at, "
                "size_mb=excluded.size_mb, classes=excluded.classes",
                (name, str(path), now_str(), size_mb, classes))
            c.execute("UPDATE models SET active=0")
            c.execute("UPDATE models SET active=1 WHERE path=?", (str(path),))

    def update_model_metrics(self, path, precision, recall, map50, map5095):
        self.execute("UPDATE models SET precision=?, recall=?, map50=?, map5095=? WHERE path=?",
                     (precision, recall, map50, map5095, str(path)))

    def list_models(self):
        return self.query("SELECT * FROM models ORDER BY active DESC, loaded_at DESC")

    def get_model(self, path):
        rows = self.query("SELECT * FROM models WHERE path=?", (str(path),))
        return rows[0] if rows else None

    def info(self):
        size = self.path.stat().st_size / 1024 if self.path.exists() else 0
        return {"path": str(self.path), "size_kb": round(size, 1),
                "detections": self.scalar("SELECT COUNT(*) FROM detections"),
                "alerts": self.scalar("SELECT COUNT(*) FROM alerts"),
                "sessions": self.scalar("SELECT COUNT(*) FROM sessions")}


class Settings:
    """Persistent key/value settings stored in SQLite."""

    def __init__(self, db: Database, defaults: dict):
        self.db, self.defaults = db, dict(defaults)
        self._cache = dict(defaults)
        for r in db.query("SELECT key, value FROM settings"):
            try:
                self._cache[r["key"]] = json.loads(r["value"])
            except (ValueError, TypeError):
                pass

    def get(self, key):
        return self._cache.get(key, self.defaults.get(key))

    def set(self, key, value):
        self._cache[key] = value
        self.db.execute("INSERT INTO settings(key,value) VALUES(?,?) "
                        "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, json.dumps(value)))

    def set_many(self, mapping: dict):
        for k, v in mapping.items():
            self.set(k, v)

    def reset(self):
        self.set_many(self.defaults)
