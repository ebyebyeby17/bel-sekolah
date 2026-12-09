"""Layar utama full-screen: jam besar, tanggal, logo, status bel."""
import datetime as dt
import math
import os
import tkinter as tk

from .. import config, volume
from .theme import MONO_FAMILY, UI_FAMILY, format_date, pick_family, theme

try:  # Pillow opsional: jika terpasang, logo JPG/PNG diskalakan halus
    from PIL import Image, ImageTk
except Exception:  # noqa: BLE001
    Image = ImageTk = None


class MainScreen:
    def __init__(self, root, app):
        self.root = root
        self.app = app
        self.ui = pick_family(root, UI_FAMILY)
        self.mono = pick_family(root, MONO_FAMILY)
        self._logo_img = None
        self._phase = 0.0
        self._vol_text = ""
        self._build()
        self.apply_settings()
        self._tick_clock()
        self._tick_status()
        self._tick_volume()

    # ------------------------------------------------------------ bangun tampilan
    def _build(self):
        r = self.root
        self.frame = tk.Frame(r)
        self.frame.pack(fill="both", expand=True)

        self.top = tk.Frame(self.frame)
        self.top.pack(fill="x", padx=24, pady=(14, 0))
        self.menu_btn = tk.Label(self.top, text="≡", cursor="hand2", padx=14)
        self.menu_btn.pack(side="left")
        self.menu_btn.bind("<Button-1>", lambda e: self.app.open_settings())
        self.profile_lbl = tk.Label(self.top, padx=14, pady=4)
        self.profile_lbl.pack(side="left", padx=(10, 0))
        self.volume_lbl = tk.Label(self.top, padx=14, pady=4)
        self.volume_lbl.pack(side="right")

        self.center = tk.Frame(self.frame)
        self.center.pack(expand=True)
        self.logo_lbl = tk.Label(self.center)
        self.logo_lbl.pack()
        self.name_lbl = tk.Label(self.center)
        self.name_lbl.pack()
        self.sub_lbl = tk.Label(self.center)
        self.sub_lbl.pack(pady=(0, 10))
        self.date_lbl = tk.Label(self.center)
        self.date_lbl.pack()
        self.clock_lbl = tk.Label(self.center)
        self.clock_lbl.pack()

        self.panel = tk.Frame(self.center, padx=30, pady=14)
        self.panel.pack(pady=(10, 0), fill="x")
        self.status_lbl = tk.Label(self.panel)
        self.status_lbl.pack()
        row = tk.Frame(self.panel)
        row.pack()
        self.bars = tk.Canvas(row, width=120, height=50, highlightthickness=0)
        self.bars.pack(side="left", padx=(0, 12))
        self.bell_lbl = tk.Label(row)
        self.bell_lbl.pack(side="left")
        self.detail_lbl = tk.Label(self.panel)
        self.detail_lbl.pack()
        self.stop_btn = tk.Button(self.panel, text="■  HENTIKAN BEL", relief="flat", cursor="hand2",
                                  command=self.app.player.stop, padx=24, pady=8)

        self.footer = tk.Label(self.frame, anchor="w")
        self.footer.pack(fill="x", side="bottom", padx=24, pady=(0, 10))

        self.bg_widgets = [r, self.frame, self.top, self.center, self.logo_lbl, self.name_lbl,
                           self.sub_lbl, self.date_lbl, self.clock_lbl, self.menu_btn, self.footer]
        self.panel_widgets = [self.panel, row, self.status_lbl, self.bell_lbl, self.detail_lbl, self.bars]

    def apply_settings(self):
        s = self.app.db.get_settings()
        self.s = s
        t = self.t = theme(s.get("theme"))
        sh = self.root.winfo_screenheight()
        px = lambda f: -max(10, int(sh * f))  # ukuran negatif = piksel
        scale = float(s.get("clock_scale") or 1.0)

        for w in self.bg_widgets:
            w.configure(bg=t["bg"])
        for w in self.panel_widgets:
            w.configure(bg=t["panel"])
        self.menu_btn.configure(fg=t["fg"], font=(self.ui, px(0.05), "bold"))
        self.profile_lbl.configure(bg=t["panel"], fg=t["accent"], font=(self.ui, px(0.022), "bold"))
        self.volume_lbl.configure(bg=t["panel"], font=(self.ui, px(0.022), "bold"))
        self.name_lbl.configure(text=s.get("school_name", ""), fg=t["fg"], font=(self.ui, px(0.045), "bold"))
        self.sub_lbl.configure(text=s.get("school_subtitle", ""), fg=t["muted"], font=(self.ui, px(0.024)))
        self.date_lbl.configure(fg=t["fg"], font=(self.ui, px(0.042)))
        self.clock_lbl.configure(fg=t["fg"], font=(self.mono, px(0.20 * scale), "bold"))
        self.status_lbl.configure(fg=t["muted"], font=(self.ui, px(0.02), "bold"))
        self.bell_lbl.configure(fg=t["accent"], font=(self.ui, px(0.05), "bold"))
        self.detail_lbl.configure(fg=t["fg"], font=(self.ui, px(0.026)))
        self.stop_btn.configure(bg=t["alert"], fg="#FFFFFF", activebackground=t["alert"],
                                font=(self.ui, px(0.024), "bold"))
        self.footer.configure(fg=t["muted"], font=(self.ui, px(0.016)))
        self.bars.configure(width=int(sh * 0.11), height=int(sh * 0.055))
        self._load_logo(int(sh * 0.16))

    def _load_logo(self, target_h):
        path = config.LOGO_PATH if self.s.get("logo_file") else ""
        self._logo_img = None
        if path and os.path.exists(path):
            try:
                if Image:
                    im = Image.open(path)
                    ratio = target_h / im.height
                    im = im.resize((max(1, int(im.width * ratio)), target_h), Image.LANCZOS)
                    self._logo_img = ImageTk.PhotoImage(im)
                else:
                    img = tk.PhotoImage(file=path)
                    f = max(1, math.ceil(img.height() / target_h))
                    self._logo_img = img.subsample(f, f) if f > 1 else img
            except Exception:
                self._logo_img = None
        self.logo_lbl.pack_forget()
        if self._logo_img:
            self.logo_lbl.configure(image=self._logo_img, text="")
            self.logo_lbl.pack(before=self.name_lbl, pady=(0, 6))
        else:
            self.logo_lbl.configure(image="")

    # ------------------------------------------------------------ pembaruan berkala
    def _tick_clock(self):
        now = dt.datetime.now()
        fmt = "%H:%M:%S" if self.s.get("show_seconds", True) else "%H:%M"
        self.clock_lbl.configure(text=now.strftime(fmt))
        self.date_lbl.configure(text=format_date(now, self.s.get("date_format", "long")))
        # jadwalkan tepat setelah pergantian detik berikutnya agar jam tidak "melompat"
        self.root.after(1000 - now.microsecond // 1000 + 5, self._tick_clock)

    def _tick_status(self):
        delay = 1000
        try:
            delay = self._update_status()
        except Exception:
            pass
        self.root.after(delay, self._tick_status)

    def _update_status(self):
        t = self.t
        now = dt.datetime.now()
        eng = self.app.engine
        prof = eng.active_profile(now)
        if prof is None:
            self.profile_lbl.configure(text="⚠ Tidak ada jadwal aktif", fg=t["alert"])
        elif prof["kind"] == "event":
            self.profile_lbl.configure(text=f"● Event: {prof['name']}", fg=t["accent"])
        else:
            self.profile_lbl.configure(text=f"● {prof['name']}", fg=t["ok"])

        st = self.app.player.state
        if st:
            self.status_lbl.configure(text="TES BUNYI" if st.get("source") == "tes" else "SEDANG BERBUNYI",
                                      fg=t["alert"])
            self.bell_lbl.configure(text=st.get("title", ""))
            parts = [st.get("mode", "")]
            if st.get("total"):
                parts.append(f"putaran {st.get('iteration', 1)}/{st['total']}")
            if st.get("deadline"):
                import time
                left = max(0, int(st["deadline"] - time.monotonic()))
                parts.append(f"sisa {left // 60:02d}:{left % 60:02d}")
            elif not st.get("total"):
                parts.append(f"putaran ke-{st.get('iteration', 1)}")
            self.detail_lbl.configure(text="  ·  ".join(p for p in parts if p))
            if not self.stop_btn.winfo_ismapped():
                self.stop_btn.pack(pady=(10, 0))
            self._draw_bars(active=True)
            return 120
        if self.stop_btn.winfo_ismapped():
            self.stop_btn.pack_forget()
        nxt = eng.next_occurrence(now)
        if nxt:
            secs = int((nxt.when - now).total_seconds())
            h, rem = divmod(secs, 3600)
            m, s = divmod(rem, 60)
            left = f"{h} jam {m:02d} menit" if h else f"{m:02d}:{s:02d}"
            day = "" if nxt.when.date() == now.date() else \
                ("besok " if nxt.when.date() == now.date() + dt.timedelta(days=1) else nxt.when.strftime("%d/%m "))
            self.status_lbl.configure(text="BEL BERIKUTNYA", fg=t["muted"])
            self.bell_lbl.configure(text=f"{nxt.bell['name']}")
            self.detail_lbl.configure(text=f"{day}pukul {nxt.when:%H:%M}  ·  {left} lagi  ·  {nxt.profile['name']}")
        else:
            self.status_lbl.configure(text="STANDBY", fg=t["muted"])
            self.bell_lbl.configure(text="Tidak ada bel terjadwal")
            self.detail_lbl.configure(text="Atur jadwal lewat tombol ≡")
        self._draw_bars(active=False)
        self.footer.configure(text=f"Ketuk ≡ untuk pengaturan   ·   {config.APP_NAME} v{config.VERSION}"
                                   f"   ·   data tersimpan di komputer ini")
        return 1000

    def _draw_bars(self, active):
        c = self.bars
        c.delete("all")
        w, h = int(c["width"]), int(c["height"])
        n, gap = 6, 5
        bw = (w - gap * (n - 1)) / n
        self._phase += 0.6
        for i in range(n):
            if active:
                lvl = 0.25 + 0.75 * abs(math.sin(self._phase + i * 0.9))
                color = self.t["accent"]
            else:
                lvl = 0.15
                color = self.t["muted"]
            x0 = i * (bw + gap)
            c.create_rectangle(x0, h * (1 - lvl), x0 + bw, h, fill=color, width=0)

    def _tick_volume(self):
        level, muted = volume.get_status()
        t = self.t
        if level is None:
            self.volume_lbl.configure(text="♪ Audio: -", fg=t["muted"])
        elif muted:
            self.volume_lbl.configure(text="♪ MUTE", fg=t["alert"])
        else:
            low = level < int(self.s.get("volume_min", 80)) and self.s.get("volume_guard")
            self.volume_lbl.configure(text=f"♪ Volume {level}%" + (" (dinaikkan saat bel)" if low else ""),
                                      fg=t["fg"])
        self.root.after(5000, self._tick_volume)
