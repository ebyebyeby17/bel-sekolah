"""Perakit aplikasi: menghubungkan database, penjadwal, pemutar audio, dan tampilan."""
import logging
import queue
import time
import tkinter as tk
from logging.handlers import RotatingFileHandler

from . import config, security, winsys
from .audio import BellPlayer
from .db import Database, seed_defaults
from .scheduler import SchedulerEngine
from .ui import fonts
from .ui.main_screen import MainScreen
from .ui.settings import SettingsWindow, setup_style
from .ui.widgets import CountdownDialog, ask_pin, error

log = logging.getLogger("belsekolah")


def setup_logging():
    handler = RotatingFileHandler(config.LOG_PATH, maxBytes=1_000_000, backupCount=3, encoding="utf-8")
    logging.basicConfig(level=logging.INFO, handlers=[handler, logging.StreamHandler()],
                        format="%(asctime)s %(levelname)s [%(threadName)s] %(name)s: %(message)s")


class BellApp:
    def __init__(self):
        winsys.enable_dpi_awareness()
        fonts.register_private_fonts()
        self.db = Database()
        seed_defaults(self.db)
        self.ui_queue = queue.Queue()
        self.player = BellPlayer(self.db)
        self.engine = SchedulerEngine(self.db, self.player, self.ui_queue)
        self.settings_win = None

        self.root = tk.Tk()
        self.root.title(config.APP_NAME)
        self.root.geometry("1280x720")
        setup_style(self.root)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close_request)
        # Pintasan keyboard: Ctrl+Shift+S buka pengaturan, F11 layar penuh (keduanya tetap butuh PIN bila aktif)
        self.root.bind("<Control-Shift-S>", lambda e: self.open_settings())
        self.root.bind("<Control-Shift-s>", lambda e: self.open_settings())
        self.root.bind("<F11>", lambda e: self._guarded(self.toggle_fullscreen))

        self._set_icon()
        self.screen = MainScreen(self.root, self)
        s = self.db.get_settings()
        self._fullscreen = bool(s.get("fullscreen", True))
        self.apply_window_settings()
        if s.get("autostart") and not winsys.is_autostart_enabled():
            winsys.set_autostart(True)

        self.player.start()
        self.engine.start()
        self.root.after(250, self._poll_queue)
        self.root.after(10_000, self._watchdog)
        log.info("Aplikasi dimulai. Data: %s", config.DATA_DIR)

    # ------------------------------------------------------------ jendela
    def _set_icon(self):
        """Ikon jendela = logo sekolah (berlaku untuk semua jendela & dialog)."""
        try:
            import os
            from PIL import Image, ImageTk
            path = os.path.join(config.RESOURCE_DIR, "assets", "logo_default.png")
            im = Image.open(path).convert("RGBA")
            im.thumbnail((64, 64))
            self._icon = ImageTk.PhotoImage(im)
            self.root.iconphoto(True, self._icon)
        except Exception:  # noqa: BLE001
            log.debug("Ikon jendela tidak dipasang", exc_info=True)

    def run(self):
        self.root.mainloop()

    def is_fullscreen(self):
        return self._fullscreen

    def apply_window_settings(self):
        s = self.db.get_settings()
        self.root.attributes("-fullscreen", self._fullscreen)
        kiosk = bool(s.get("kiosk_mode")) and self._fullscreen
        self.root.attributes("-topmost", kiosk and self.settings_win is None)
        winsys.keep_awake(bool(s.get("keep_awake")))
        self._kiosk = kiosk
        if kiosk:
            self._reassert_topmost()

    def _reassert_topmost(self):
        # Pastikan layar jam tetap di atas jendela/pop-up lain selama mode kiosk.
        if not getattr(self, "_kiosk", False):
            return
        if self.settings_win is None and not self.root.grab_current():
            self.root.attributes("-topmost", True)
            self.root.lift()
        self.root.after(5000, self._reassert_topmost)

    def toggle_theme(self):
        current = self.screen.mode
        self.db.set("theme_mode", "dark" if current == "light" else "light")
        self.screen.apply_settings()

    def toggle_fullscreen(self):
        self._fullscreen = not self._fullscreen
        self.apply_window_settings()
        self.screen.apply_settings()

    # ------------------------------------------------------------ PIN & pengaturan
    def check_pin(self, parent=None):
        stored = self.db.get("pin_hash")
        if not stored:
            return True
        self.root.attributes("-topmost", False)
        pin = ask_pin(parent or self.root)
        if pin is None:
            return False
        if security.verify_pin(pin, stored):
            return True
        error(parent or self.root, "PIN salah", "PIN yang dimasukkan salah.")
        log.warning("Percobaan PIN salah")
        return False

    def _guarded(self, fn):
        if self.check_pin():
            fn()
        else:
            self.apply_window_settings()

    def open_settings(self):
        if self.settings_win is not None:
            self.settings_win.win.lift()
            return
        if not self.check_pin():
            self.apply_window_settings()
            return
        self.root.attributes("-topmost", False)
        self.settings_win = SettingsWindow(self)

    def on_settings_changed(self, values):
        """Dipanggil jendela pengaturan setiap kali ada pengaturan yang berubah."""
        if "autostart" in values:
            winsys.set_autostart(bool(values["autostart"]))
        if "fullscreen" in values:
            self._fullscreen = bool(values["fullscreen"])
        self.apply_window_settings()
        self.screen.apply_settings()

    def settings_closed(self):
        self.settings_win = None
        self.apply_window_settings()
        self.screen.apply_settings()
        self.screen.canvas.focus_set()

    # ------------------------------------------------------------ keluar
    def _on_close_request(self):
        # Alt+F4 / tombol X: diabaikan di mode kiosk, minta PIN di mode lain.
        if getattr(self, "_kiosk", False):
            return
        if self.check_pin():
            self.quit_app()

    def quit_app(self, confirmed=False):
        if not confirmed:
            from .ui import kit
            parent = self.settings_win.win if self.settings_win else self.root
            if not kit.confirm(parent, "Tutup aplikasi?", "Bel tidak akan berbunyi sampai aplikasi dibuka lagi.",
                               "Tutup aplikasi", danger=True):
                return
        log.info("Aplikasi ditutup oleh pengguna")
        self.engine.stop()
        self.player.shutdown()
        winsys.keep_awake(False)
        self.root.destroy()

    # ------------------------------------------------------------ pesan dari thread lain
    def _poll_queue(self):
        try:
            while True:
                kind, payload = self.ui_queue.get_nowait()
                if kind == "power":
                    self.run_power_countdown(payload)
        except queue.Empty:
            pass
        self.root.after(250, self._poll_queue)

    def run_power_countdown(self, task, dry_run=False):
        action = task["action"]
        label = winsys.ACTION_LABEL.get(action, action)
        title = f"{'[UJI] ' if dry_run else ''}{label}"

        def go():
            if dry_run:
                return
            self.db.add_history(f"Daya: {action}", "Auto-OFF", "", "dijalankan", "")
            self.player.stop()
            ok, out = winsys.power_action(action)
            if not ok:
                self.db.add_history(f"Daya: {action}", "Auto-OFF", "", "gagal", out)

        def cancel():
            if not dry_run:
                self.db.add_history(f"Daya: {action}", "Auto-OFF", "", "dibatalkan", "dibatalkan pengguna")

        self.root.attributes("-topmost", False)
        parent = self.settings_win.win if self.settings_win else self.root
        CountdownDialog(parent, title, task.get("countdown_sec", 30), go, cancel)

    def _watchdog(self):
        """Jika thread penjadwal/pemutar mati karena kesalahan tak terduga, hidupkan lagi."""
        if not self.engine.is_alive() or time.monotonic() - self.engine.heartbeat > 30:
            log.error("Penjadwal tidak merespons, dijalankan ulang")
            self.engine.stop()
            last = self.engine.last_check
            self.engine = SchedulerEngine(self.db, self.player, self.ui_queue)
            self.engine.last_check = last
            self.engine.start()
        if not self.player.is_alive():
            log.error("Pemutar audio mati, dijalankan ulang")
            self.player = BellPlayer(self.db)
            self.engine.player = self.player
            self.player.start()
        self.root.after(10_000, self._watchdog)
