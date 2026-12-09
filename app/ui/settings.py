"""Jendela Pengaturan: menu samping + halaman berisi kartu (gaya macOS/GNOME).

Perubahan langsung tersimpan begitu diubah (tanpa tombol Simpan), lalu muncul tanda "Tersimpan".
Formulir yang membuat data baru (bel, event, jadwal daya) tetap memakai dialog Simpan/Batal.
"""
import tkinter as tk
from tkinter import ttk

from . import fonts, graphics, kit
from .kit import P
from .theme import palette, resolve_mode

NAV = [("schedule", "Jadwal & Event", "bell"), ("audio", "Audio", "note"), ("power", "Auto ON/OFF", "power"),
       ("system", "Sistem & Keamanan", "lock"), ("display", "Tampilan", "palette"),
       ("history", "Riwayat", "history"), ("exit", "Keluar", "exit")]
TITLES = {"history": "Riwayat & Diagnostik"}


def setup_style(root):
    """Gaya ttk minimal (masih dipakai oleh beberapa elemen bawaan seperti scrollbar sistem)."""
    st = ttk.Style(root)
    if "vista" in st.theme_names():
        st.theme_use("vista")


class SettingsWindow:
    def __init__(self, app, page="schedule"):
        self.app = app
        s = app.db.get_settings()
        kit.use(palette(s.get("color_preset"), resolve_mode(s.get("theme_mode", "light"))))
        root = app.root
        self.win = tk.Toplevel(root)
        self.win.title("Pengaturan")
        self.win.configure(bg=P["bg"])
        sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
        w, h = min(1180, sw - 40), min(820, sh - 60)
        self.win.geometry(f"{w}x{h}+{(sw - w) // 2}+{max(0, (sh - h) // 2 - 10)}")
        self.win.minsize(820, 560)
        self.win.transient(root)
        self.win.attributes("-topmost", True)
        self.win.protocol("WM_DELETE_WINDOW", self.close)
        self.win.bind("<Escape>", lambda e: self.close())

        side_w = 236 if w >= 1000 else 210
        self.side = tk.Frame(self.win, bg=P["bg"], width=side_w)
        self.side.pack(side="left", fill="y")
        self.side.pack_propagate(False)
        tk.Frame(self.win, bg=P["line"], width=1).pack(side="left", fill="y")
        self.main = tk.Frame(self.win, bg=P["bg"])
        self.main.pack(side="left", fill="both", expand=True)

        head = tk.Frame(self.side, bg=P["bg"], padx=18, pady=18)
        head.pack(fill="x")
        tk.Label(head, text="Pengaturan", bg=P["bg"], fg=P["ink"], font=kit.F("semibold", 22), anchor="w").pack(fill="x")
        tk.Label(head, text=s.get("school_name", ""), bg=P["bg"], fg=P["muted"], font=kit.F("regular", 14),
                 anchor="w").pack(fill="x")
        self.nav_items = {}
        for key, label, icon in NAV:
            if key == "exit":
                tk.Frame(self.side, bg=P["bg"]).pack(fill="both", expand=True)
            item = _NavItem(self.side, label, icon, lambda k=key: self.show(k), side_w - 20)
            item.pack(padx=10, pady=1, anchor="w")
            self.nav_items[key] = item
        tk.Frame(self.side, bg=P["bg"], height=12).pack()

        top = tk.Frame(self.main, bg=P["bg"], padx=28, pady=16)
        top.pack(fill="x")
        self.title = tk.Label(top, text="", bg=P["bg"], fg=P["ink"], font=kit.F("semibold", 28), anchor="w")
        self.title.pack(side="left")
        kit.Button(top, "Selesai", kind="primary", command=self.close, bg=P["bg"]).pack(side="right")
        self.scroll = kit.Scroll(self.main, P["bg"])
        self.scroll.pack(fill="both", expand=True, padx=(28, 6), pady=(0, 10))
        self.page = None
        self.win.focus_force()
        self.show(page)

    # ------------------------------------------------------------ navigasi
    def show(self, key):
        from . import pages
        self.page = key
        for k, item in self.nav_items.items():
            item.set_selected(k == key)
        self.title.configure(text=TITLES.get(key) or dict((k, l) for k, l, _ in NAV)[key])
        for w in self.scroll.inner.winfo_children():
            w.destroy()
        body = tk.Frame(self.scroll.inner, bg=P["bg"])
        body.pack(fill="x", padx=(0, 18), pady=(0, 24))
        getattr(pages, f"page_{key}")(self, body)
        self.scroll.to_top()

    def refresh(self):
        if self.page:
            y = self.scroll.cv.yview()[0]
            self.show(self.page)
            self.win.update_idletasks()
            self.scroll.cv.yview_moveto(y)

    # ------------------------------------------------------------ simpan
    def save(self, **values):
        """Simpan pengaturan langsung, terapkan, lalu tampilkan tanda Tersimpan."""
        self.app.db.set_many(values)
        rebuild = any(k in values for k in ("theme_mode", "color_preset"))
        self.app.on_settings_changed(values)
        if rebuild:
            page = self.page
            self.win.destroy()
            self.app.settings_win = SettingsWindow(self.app, page)
            kit.toast(self.app.settings_win.main, "Tersimpan")
        else:
            kit.toast(self.main, "Tersimpan")

    def close(self):
        try:
            self.win.destroy()
        finally:
            self.app.settings_closed()


class _NavItem(kit._Canvas):
    def __init__(self, master, label, icon, command, width):
        self.label, self.icon, self.command = label, icon, command
        self.w, self.h = width, 42
        self.selected = self.hover = self.focus = False
        super().__init__(master, width, self.h, P["bg"], takefocus=1, cursor=kit.HAND)
        self.bind("<Button-1>", lambda e: command())
        self.bind("<Return>", lambda e: command())
        self.bind("<space>", lambda e: command())
        self.bind("<Enter>", lambda e: self._s(hover=True))
        self.bind("<Leave>", lambda e: self._s(hover=False))
        self.bind("<FocusIn>", lambda e: self._s(focus=True))
        self.bind("<FocusOut>", lambda e: self._s(focus=False))
        self.draw()

    def _s(self, **kw):
        for k, v in kw.items():
            setattr(self, k, v)
        self.draw()

    def set_selected(self, v):
        self._s(selected=v)

    def draw(self):
        self.clear()
        if self.selected:
            fill, fg = P["brand"], P["on_brand"]
        elif self.hover:
            fill, fg = P["field_hover"], P["ink"]
        else:
            fill, fg = None, P["ink"]
        if fill:
            self.pic(graphics.rrect(self.w, self.h, 10, fill, None), 0, 0)
        if self.focus and not self.selected:
            self.pic(graphics.rrect(self.w, self.h, 10, None, None, P["brand"], 2), 0, 0)
        self.pic(graphics.glyph(self.icon, 20, fg), 26, self.h / 2, "center")
        self.create_text(46, self.h / 2, text=fonts.ellipsize("medium", 15, self.label, self.w - 56), anchor="w",
                         fill=fg, font=kit.F("semibold" if self.selected else "medium", 15))
