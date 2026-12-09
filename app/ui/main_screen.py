"""Layar utama: mengumpulkan keadaan aplikasi, menyusun tampilan (layout.py), lalu menggambar
ke kanvas (render.py). Juga menangani mouse & keyboard untuk tombol di layar."""
import datetime as dt
import os
import time
import tkinter as tk

from .. import config, volume
from . import layout
from .graphics import FlipCards
from .render import TkRenderer
from .theme import format_date, palette, resolve_mode

DEFAULT_LOGO = os.path.join(config.RESOURCE_DIR, "assets", "logo_default.png")


def logo_path(settings):
    v = settings.get("logo_file") or ""
    if v == "none":
        return None
    if v and v != "default" and os.path.exists(config.LOGO_PATH):
        return config.LOGO_PATH
    return DEFAULT_LOGO if os.path.exists(DEFAULT_LOGO) else None


def _windows_animations_on():
    """Hormati pengaturan Windows 'Show animations' (setara prefers-reduced-motion)."""
    if not config.IS_WINDOWS:
        return True
    try:
        import ctypes
        val = ctypes.c_int(1)
        ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(val), 0)  # SPI_GETCLIENTAREAANIMATION
        return bool(val.value)
    except Exception:  # noqa: BLE001
        return True


class MainScreen:
    def __init__(self, root, app):
        self.root = root
        self.app = app
        self.canvas = tk.Canvas(root, highlightthickness=0, bd=0)
        self.canvas.pack(fill="both", expand=True)
        self.renderer = TkRenderer(self.canvas)
        self.flip = FlipCards()
        self.controls = {}
        self.focus = None
        self.hover = None
        self.phase = 0.0
        self._vol = (None, None)
        self._vol_at = 0.0
        self._err = (None, 0.0)
        self._after = None
        c = self.canvas
        c.bind("<Configure>", lambda e: self.redraw())
        c.bind("<Motion>", self._on_motion)
        c.bind("<Leave>", lambda e: self._set_hover(None))
        c.bind("<Button-1>", self._on_click)
        for seq in ("<Tab>", "<Shift-Tab>", "<ISO_Left_Tab>"):
            try:
                c.bind(seq, self._on_tab)
            except tk.TclError:  # ISO_Left_Tab hanya ada di Linux
                pass
        c.bind("<Return>", self._on_activate)
        c.bind("<space>", self._on_activate)
        c.bind("<Escape>", lambda e: self._set_focus(None))
        self.apply_settings()
        self.canvas.focus_set()
        self._tick()

    # ------------------------------------------------------------ pengaturan
    def apply_settings(self):
        self.s = self.app.db.get_settings()
        self.mode = resolve_mode(self.s.get("theme_mode", "light"))
        self.pal = palette(self.s.get("color_preset"), self.mode)
        from . import kit
        kit.use(self.pal)  # dialog PIN & hitung mundur ikut tema layar
        self.flip.anim = bool(self.s.get("animations", True)) and _windows_animations_on()
        self.flip.reset()
        self.logo = logo_path(self.s)
        self.logo_mtime = os.path.getmtime(self.logo) if self.logo else 0
        self.renderer.clear()
        self.redraw()

    # ------------------------------------------------------------ keadaan
    def _state(self, now):
        s, eng = self.s, self.app.engine
        if time.monotonic() - self._vol_at > 5:
            self._vol = volume.get_status()
            self._vol_at = time.monotonic()
        prof = eng.active_profile(now)
        st = dict(now=now, school_name=s.get("school_name", ""), subtitle=s.get("school_subtitle", ""),
                  logo=self.logo, logo_mtime=self.logo_mtime,
                  date_text=format_date(now, s.get("date_format", "long")),
                  show_seconds=s.get("show_seconds", True),
                  profile_kind=prof["kind"] if prof else None, profile_name=prof["name"] if prof else None,
                  volume=self._vol, guard=s.get("volume_guard"), vol_min=int(s.get("volume_min", 80)),
                  focus=self.focus, hover=self.hover, phase=self.phase, motion=self.flip.anim,
                  version=f"{config.APP_NAME} v{config.VERSION}")
        ps = self.app.player.state
        if ps:
            rem = max(0, ps["deadline"] - time.monotonic()) if ps.get("deadline") else None
            st["playing"] = dict(ps, remaining=rem)
        nxt = eng.next_occurrence(now)
        if nxt:
            st["next"] = dict(name=nxt.bell["name"], when=nxt.when, profile=nxt.profile["name"])
        st["has_bells"] = eng.has_bells()
        st["error_text"] = self._recent_error()
        return st

    def _recent_error(self):
        text, at = self._err
        if time.monotonic() - at < 5:
            return text
        text = None
        for h in self.app.db.list_history(5):
            if h["status"] == "gagal":
                try:
                    age = dt.datetime.now() - dt.datetime.strptime(h["ts"], "%Y-%m-%d %H:%M:%S")
                except ValueError:
                    continue
                if age < dt.timedelta(minutes=15):
                    text = f"Bel \"{h['bell_name']}\" pukul {h['ts'][11:16]} gagal: {h['detail']}. Cek tab Audio."
                break
        self._err = (text, time.monotonic())
        return text

    # ------------------------------------------------------------ gambar
    def redraw(self):
        W, H = self.canvas.winfo_width(), self.canvas.winfo_height()
        if W < 50 or H < 50:
            return False
        ops, self.controls, animating = layout.build(self._state(dt.datetime.now()), W, H, self.pal, self.flip)
        self.renderer.draw(ops, self.pal["bg"])
        if self.focus and self.focus not in self.controls:
            self.focus = None
        return animating

    def _tick(self):
        animating = False
        try:
            animating = self.redraw()
        except Exception:
            import logging
            logging.getLogger(__name__).exception("Gagal menggambar layar")
        if animating:
            self.phase += 0.35
            delay = 33
        else:
            delay = 1000 - dt.datetime.now().microsecond // 1000 + 5
        self._after = self.root.after(delay, self._tick)

    # ------------------------------------------------------------ input
    def _hit(self, x, y):
        for name, (x0, y0, x1, y1) in self.controls.items():
            if x0 <= x <= x1 and y0 <= y <= y1:
                return name
        return None

    def _set_hover(self, name):
        if name != self.hover:
            self.hover = name
            self.canvas.configure(cursor="hand2" if name else "")
            self.redraw()

    def _set_focus(self, name):
        self.focus = name
        self.redraw()

    def _on_motion(self, e):
        self._set_hover(self._hit(e.x, e.y))

    def _on_click(self, e):
        self.canvas.focus_set()
        name = self._hit(e.x, e.y)
        if name:
            self.activate(name)

    def _on_tab(self, e):
        order = [n for n in ("menu", "stop", "theme") if n in self.controls]
        if order:
            back = e.keysym == "ISO_Left_Tab" or (e.state & 0x1)
            i = order.index(self.focus) if self.focus in order else (0 if back else -1)
            self._set_focus(order[(i + (-1 if back else 1)) % len(order)])
        return "break"

    def _on_activate(self, e):
        if self.focus:
            self.activate(self.focus)
        return "break"

    def activate(self, name):
        if name == "menu":
            self.app.open_settings()
        elif name == "theme":
            self.app.toggle_theme()
        elif name == "stop":
            self.app.player.stop()
