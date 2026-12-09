"""Jendela Pengaturan Lanjutan (dibuka dari tombol ≡)."""
import tkinter as tk
from tkinter import ttk

from .tab_audio import AudioTab
from .tab_display import DisplayTab
from .tab_history import HistoryTab
from .tab_power import PowerTab
from .tab_schedule import ScheduleTab
from .tab_system import SystemTab


def setup_style(root):
    st = ttk.Style(root)
    if "vista" in st.theme_names():
        st.theme_use("vista")
    st.configure(".", font=("Segoe UI", 11))
    st.configure("Treeview", rowheight=30, font=("Segoe UI", 11))
    st.configure("Treeview.Heading", font=("Segoe UI", 11, "bold"))
    st.configure("TNotebook.Tab", padding=(14, 8), font=("Segoe UI", 11, "bold"))
    st.configure("TButton", padding=(10, 6))
    st.configure("Big.TButton", font=("Segoe UI", 14, "bold"), padding=(20, 14))


class SettingsWindow:
    def __init__(self, app):
        self.app = app
        root = app.root
        self.win = tk.Toplevel(root)
        self.win.title("Pengaturan: Bel Sekolah Otomatis")
        sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
        w, h = min(1280, sw - 40), min(860, sh - 60)
        self.win.geometry(f"{w}x{h}+{(sw - w) // 2}+{max(0, (sh - h) // 2 - 10)}")
        self.win.minsize(900, 600)
        self.win.transient(root)
        self.win.attributes("-topmost", True)
        self.win.protocol("WM_DELETE_WINDOW", self.close)
        self.win.bind("<Escape>", lambda e: self.close())

        nb = self.nb = ttk.Notebook(self.win)
        nb.pack(fill="both", expand=True, padx=8, pady=(8, 0))
        self.tabs = {}
        for key, title, cls in (("schedule", "① Jadwal & Event", ScheduleTab),
                                ("audio", "② Audio", AudioTab),
                                ("power", "③ Auto ON/OFF", PowerTab),
                                ("system", "④ Sistem & Keamanan", SystemTab),
                                ("display", "⑤ Tampilan", DisplayTab),
                                ("history", "⑥ Riwayat & Diagnostik", HistoryTab)):
            tab = cls(nb, app)
            nb.add(tab, text=title)
            self.tabs[key] = tab
        exit_tab = ttk.Frame(nb, padding=30)
        nb.add(exit_tab, text="⑦ Keluar")
        self._build_exit(exit_tab)
        nb.bind("<<NotebookTabChanged>>", lambda e: self._on_tab(nb))

        bar = ttk.Frame(self.win, padding=8)
        bar.pack(fill="x")
        ttk.Button(bar, text="Tutup pengaturan & kembali ke layar jam", command=self.close).pack(side="right")
        self.win.focus_force()

    def _on_tab(self, nb):
        tab = nb.nametowidget(nb.select())
        if hasattr(tab, "refresh"):
            tab.refresh()

    def _build_exit(self, f):
        ttk.Label(f, text="Pilih tindakan:", font=("Segoe UI", 14, "bold")).pack(anchor="w", pady=(0, 16))
        fs = self.app.is_fullscreen()
        ttk.Button(f, style="Big.TButton",
                   text="Keluar dari layar penuh (mode jendela)" if fs else "Kembali ke layar penuh",
                   command=lambda: (self.close(), self.app.toggle_fullscreen())).pack(fill="x", pady=6)
        ttk.Button(f, style="Big.TButton", text="Tutup aplikasi (bel TIDAK akan berbunyi)",
                   command=self.app.quit_app).pack(fill="x", pady=6)
        ttk.Button(f, style="Big.TButton", text="Batal", command=self.close).pack(fill="x", pady=6)

    def close(self):
        try:
            self.win.destroy()
        finally:
            self.app.settings_closed()
