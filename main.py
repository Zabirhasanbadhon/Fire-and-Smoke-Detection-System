import queue
import sys
import threading
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import customtkinter as ctk

import config
from config import APP_FULL_NAME, APP_NAME, APP_VERSION, COLORS as C
from core.alert_manager import AlertManager
from core.detector import Detector, level_color
from core.model_loader import ModelLoader
from database.database import Database, Settings
from modules import ui_kit
from modules.ui_kit import font, label
from utils.image_utils import make_logo

NAV = [("dashboard", "Dashboard", "▦"), ("image", "Image Detection", "🖼"), ("webcam", "Live Webcam", "📷"),
       ("video", "Video Detection", "🎞"), ("history", "Detection History", "🗂"), ("analytics", "Analytics", "📊"),
       ("alerts", "Alerts", "🔔"), ("reports", "Reports", "📄"), ("models", "Model Management", "🧠"),
       ("settings", "Settings", "⚙")]


def page_factory(key):
    """Import page classes lazily so start-up stays fast."""
    if key == "dashboard":
        from modules.dashboard import DashboardPage as P
    elif key == "image":
        from modules.image_detection import ImageDetectionPage as P
    elif key == "webcam":
        from modules.webcam_detection import WebcamPage as P
    elif key == "video":
        from modules.video_detection import VideoPage as P
    elif key == "history":
        from modules.detection_history import HistoryPage as P
    elif key == "analytics":
        from modules.analytics import AnalyticsPage as P
    elif key == "alerts":
        from modules.alerts import AlertsPage as P
    elif key == "reports":
        from modules.reports import get_reports_page
        P = get_reports_page()
    elif key == "models":
        from modules.model_management import ModelPage as P
    else:
        from modules.settings import SettingsPage as P
    return P


class FireGuardApp(ctk.CTk):
    def __init__(self):
        ctk.set_appearance_mode("light")
        super().__init__(fg_color=C["bg"])
        config.ensure_dirs()
        self.title(APP_FULL_NAME)
        self.geometry("1400x880")
        self.minsize(1150, 720)

        self.db = Database(config.DB_PATH)
        self.settings = Settings(self.db, config.DEFAULT_SETTINGS)
        self.loader = ModelLoader()
        self.detector = Detector(self.loader, self.settings)
        self.alerts = AlertManager(self.db, self.settings)
        self.alerts.add_listener(lambda info: self.post(self._on_alert, info))

        self.status = ("NORMAL", "No detection activity yet")
        self._q = queue.Queue()
        self.pages, self.current = {}, None
        ui_kit.apply_ttk_style()
        self._build()
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.after(40, self._pump)
        self.show_page("dashboard")
        self.load_model(self.settings.get("model_path"), startup=True)

    # ------------------------------------------------------------ thread-safe plumbing
    def post(self, fn, *args):
        self._q.put((fn, args))

    def _pump(self):
        try:
            while True:
                fn, args = self._q.get_nowait()
                try:
                    fn(*args)
                except Exception:
                    traceback.print_exc()
        except queue.Empty:
            pass
        self.after(40, self._pump)

    def run_bg(self, work, done):
        """Run work() in a thread; done(result, error) is called on the Tk thread."""
        def target():
            try:
                res, err = work(), None
            except Exception as exc:
                traceback.print_exc()
                res, err = None, exc
            self.post(done, res, err)
        threading.Thread(target=target, daemon=True).start()

    # ------------------------------------------------------------ UI
    def _build(self):
        sb = ctk.CTkFrame(self, width=250, corner_radius=0, fg_color=C["sidebar"])
        sb.pack(side="left", fill="y")
        sb.pack_propagate(False)
        logo = make_logo(48)
        self._logo = ctk.CTkImage(logo, logo, size=(48, 48))
        head = ctk.CTkFrame(sb, fg_color="transparent")
        head.pack(fill="x", padx=18, pady=(24, 22))
        ctk.CTkLabel(head, text="", image=self._logo).pack(side="left")
        t = ctk.CTkFrame(head, fg_color="transparent")
        t.pack(side="left", padx=10)
        ctk.CTkLabel(t, text="ZaBir HaSan", font=font(19, "bold"), text_color="white").pack(anchor="w")
        ctk.CTkLabel(t, text="Fire & Smoke Detection", font=font(11), text_color=C["secondary"]).pack(anchor="w")
        self.nav = {}
        for key, text, icon in NAV:
            b = ctk.CTkButton(sb, text=f"  {icon}   {text}", anchor="w", height=42, corner_radius=10,
                              fg_color="transparent", hover_color=C["sidebar_hover"], text_color=C["sidebar_text"],
                              font=font(14), command=lambda k=key: self.show_page(k))
            b.pack(fill="x", padx=14, pady=2)
            self.nav[key] = b
        foot = ctk.CTkFrame(sb, fg_color=C["sidebar_hover"], corner_radius=12)
        foot.pack(side="bottom", fill="x", padx=14, pady=16)
        self.model_pill = ctk.CTkLabel(foot, text="● Model: loading…", font=font(12, "bold"),
                                       text_color=C["smoke"], wraplength=200, justify="left")
        self.model_pill.pack(anchor="w", padx=12, pady=(10, 2))
        ctk.CTkLabel(foot, text=f"v{APP_VERSION} — AI early-warning tool only, not a certified safety system.",
                     font=font(10), text_color=C["secondary"], justify="left", wraplength=190,
                     anchor="w").pack(anchor="w", padx=12, pady=(0, 10))
        self.container = ctk.CTkFrame(self, fg_color=C["bg"], corner_radius=0)
        self.container.pack(side="left", fill="both", expand=True)
        self._build_banner()
        self._set_icon()

    def _set_icon(self):
        try:
            ico = config.ASSETS_DIR / "icons" / "fireguard.ico"
            if ico.exists() and sys.platform.startswith("win"):
                self.after(300, lambda: self.iconbitmap(str(ico)))
        except Exception:
            pass

    def _build_banner(self):
        self._banner_alert = None
        self.banner = ctk.CTkFrame(self.container, fg_color=C["fire"], corner_radius=12)
        self.banner_text = ctk.CTkLabel(self.banner, text="", font=font(14, "bold"), text_color="white",
                                        anchor="w", justify="left")
        self.banner_text.pack(side="left", padx=18, pady=12)
        ui_kit.button(self.banner, "Acknowledge", self.ack_banner, "outline", width=120, height=32,
                      text_color="white", border_color="white", hover_color="#00000033").pack(side="right", padx=(6, 14))
        ui_kit.button(self.banner, "View Alerts", lambda: self.show_page("alerts"), "outline", width=110, height=32,
                      text_color="white", border_color="white", hover_color="#00000033").pack(side="right", padx=4)

    def show_banner(self, info):
        self._banner_alert = info
        self.banner.configure(fg_color=level_color(info["level"]))
        self.banner_text.configure(
            text=f"⚠  {info['level']} — {info['type']} detected ({info['confidence'] * 100:.0f}%)   "
                 f"{info['source']}: {info['name']}   {info['timestamp']}")
        cur = self.pages.get(self.current)
        if cur is not None:
            self.banner.pack(fill="x", padx=22, pady=(12, 0), before=cur)
        else:
            self.banner.pack(fill="x", padx=22, pady=(12, 0))

    def ack_banner(self):
        if self._banner_alert:
            try:
                self.db.acknowledge_alerts([self._banner_alert["id"]])
            except Exception as exc:
                self.error("Could not acknowledge alert", exc)
        self._banner_alert = None
        self.banner.pack_forget()
        self.set_status("NORMAL", "Alert acknowledged")
        page = self.pages.get(self.current)
        if page is not None and hasattr(page, "refresh") and self.current in ("alerts", "history", "dashboard"):
            page.refresh()

    def show_page(self, key):
        if self.current:
            self.pages[self.current].on_hide()
            self.pages[self.current].pack_forget()
        if key not in self.pages:
            try:
                self.pages[key] = page_factory(key)(self.container, self)
            except Exception as exc:
                traceback.print_exc()
                self.error(f"Could not open page '{key}'", exc)
                return
        self.current = key
        self.pages[key].pack(fill="both", expand=True)
        for k, b in self.nav.items():
            b.configure(fg_color=C["primary"] if k == key else "transparent")
        self.pages[key].on_show()

    def toast(self, title, message, level="info"):
        ui_kit.show_toast(self, title, message, level)

    def error(self, title, exc):
        ui_kit.notify(self, title, str(exc), "error")

    def set_status(self, level, detail=""):
        self.status = (level, detail)

    # ------------------------------------------------------------ alerts
    def _on_alert(self, info):
        self.show_banner(info)
        self.set_status(info["level"], f"{info['type']} from {info['source']} ({info['name']})")
        self.toast(f"{info['level']} — {info['type']} detected",
                   f"Confidence {info['confidence'] * 100:.0f}%\n{info['source']}: {info['name']}\n{info['timestamp']}",
                   info["level"])
        page = self.pages.get(self.current)
        if page is not None and self.current in ("alerts", "history", "dashboard"):
            try:
                page.refresh()
            except Exception:
                pass

    # ------------------------------------------------------------ model
    def load_model(self, path, startup=False):
        if startup and not Path(path).is_file():
            self.loader.error = "Model file missing — see Model Management"
            self._model_changed(False, self.loader.error, startup)
            return
        self.model_pill.configure(text="● Model: loading…", text_color=C["smoke"])
        self.run_bg(lambda: self.loader.load(path), lambda res, err: self._model_loaded(path, res, err, startup))

    def _model_loaded(self, path, res, err, startup):
        ok, msg = (False, str(err)) if err else res
        if ok:
            try:
                self.db.register_model(self.loader.info["name"], self.loader.path, self.loader.info["size_mb"],
                                       self.loader.info["classes"])
                self.settings.set("model_path", self.loader.path)
            except Exception as exc:
                print("Could not register model:", exc)
        self._model_changed(ok, msg, startup)

    def _model_changed(self, ok, msg, startup):
        self.model_pill.configure(text=("● Model ready" if ok else "● Model not loaded"),
                                  text_color="#9BD3A8" if ok else "#FF9E80")
        for p in self.pages.values():
            p.on_model_changed()
        if not startup:
            self.toast("Model loaded" if ok else "Model error", msg, "ok" if ok else "fire")
        elif not ok and Path(self.settings.get("model_path")).is_file():
            ui_kit.notify(self, "Model error", msg, "error")

    def require_model(self):
        if self.loader.ready:
            return True
        if ui_kit.confirm(self, "No trained model loaded",
                          (self.loader.error or "No model loaded.") + "\n\nA custom YOLO11 fire/smoke model "
                          "(class 0 = Fire, class 1 = Smoke) is required. No fake results are generated.\n\n"
                          "Open Model Management for setup instructions?", "Open"):
            self.show_page("models")
        return False

    # ------------------------------------------------------------ shutdown
    def close(self):
        for p in self.pages.values():
            try:
                p.on_close()
            except Exception:
                traceback.print_exc()
        self.alerts.shutdown()
        self.destroy()


if __name__ == "__main__":
    FireGuardApp().mainloop()
