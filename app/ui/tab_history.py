"""Tab 6: Riwayat bel & diagnostik."""
import csv
import datetime as dt
import os
import platform
import sys
import time
import tkinter as tk
from tkinter import filedialog, ttk

from .. import config, volume, winsys
from .widgets import confirm, info, make_tree

STATUS_ICON = {"berhasil": "✔", "diputar": "▶", "gagal": "✖", "terlewati": "⏭", "dihentikan": "■",
               "tes": "♪", "dijadwalkan": "⏻", "dibatalkan": "↩", "dijalankan": "⏻"}


class HistoryTab(ttk.Frame):
    def __init__(self, master, app):
        super().__init__(master, padding=8)
        self.app, self.db = app, app.db
        self.filter = tk.StringVar(value="Semua")
        top = ttk.Frame(self)
        top.pack(fill="x", pady=(0, 6))
        ttk.Label(top, text="Tampilkan:").pack(side="left")
        cb = ttk.Combobox(top, values=["Semua", "berhasil", "gagal", "terlewati", "dihentikan"],
                          textvariable=self.filter, state="readonly", width=12)
        cb.pack(side="left", padx=6)
        cb.bind("<<ComboboxSelected>>", lambda e: self.refresh())
        for text, cmd in (("Muat ulang", self.refresh), ("Ekspor CSV…", self.export),
                          ("Hapus riwayat > 90 hari", self.purge)):
            ttk.Button(top, text=text, command=cmd).pack(side="left", padx=(0, 4))
        self.tree = make_tree(self, ("ts", "bel", "profil", "mode", "status", "detail"),
                              ("Waktu", "Bel", "Profil", "Mode", "Status", "Keterangan"),
                              (150, 170, 130, 100, 100, 260), height=12)
        diag = ttk.LabelFrame(self, text=" Diagnostik ", padding=6)
        diag.pack(fill="x", pady=(8, 0))
        self.diag = tk.Text(diag, height=7, font=("Consolas", 9), wrap="word")
        self.diag.pack(fill="x")
        self.refresh()

    def refresh(self):
        self.tree.delete(*self.tree.get_children())
        f = self.filter.get()
        for h in self.db.list_history(800):
            if f != "Semua" and h["status"] != f:
                continue
            self.tree.insert("", "end", iid=str(h["id"]), values=(
                h["ts"], h["bell_name"], h["profile_name"], h["play_mode"],
                f"{STATUS_ICON.get(h['status'], '')} {h['status']}", h["detail"] or ""))
        self._diag()

    def _diag(self):
        lvl, muted = volume.get_status()
        eng = self.app.engine
        alive = eng.is_alive() and time.monotonic() - eng.heartbeat < 10
        size = os.path.getsize(config.DB_PATH) / 1024 if os.path.exists(config.DB_PATH) else 0
        lines = [
            f"Versi aplikasi    : {config.VERSION}   |   Python {sys.version.split()[0]}   |   {platform.platform()}",
            f"Folder data       : {config.DATA_DIR}  (database {size:.0f} KB)",
            f"Penjadwal         : {'BERJALAN' if alive else 'BERMASALAH'}   cek terakhir {eng.last_check}",
            f"Pemutar audio     : {self.app.player.backend_name}   thread {'aktif' if self.app.player.is_alive() else 'MATI'}",
            f"Volume Windows    : {'-' if lvl is None else str(lvl) + '%'}   {'(MUTE)' if muted else ''}",
            f"Auto-start        : {'aktif' if winsys.is_autostart_enabled() else 'tidak aktif'}",
            f"Waktu sistem      : {dt.datetime.now():%Y-%m-%d %H:%M:%S}  (pastikan jam Windows benar & sinkron)",
            f"Log teknis        : {config.LOG_PATH}",
        ]
        self.diag.configure(state="normal")
        self.diag.delete("1.0", "end")
        self.diag.insert("end", "\n".join(lines))
        self.diag.configure(state="disabled")

    def export(self):
        path = filedialog.asksaveasfilename(parent=self.winfo_toplevel(), defaultextension=".csv",
                                            initialfile=f"riwayat_bel_{dt.date.today()}.csv",
                                            filetypes=[("CSV", "*.csv")])
        if not path:
            return
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f, delimiter=";")
            w.writerow(["Waktu", "Bel", "Profil", "Mode", "Status", "Keterangan"])
            for h in self.db.list_history(100000):
                w.writerow([h["ts"], h["bell_name"], h["profile_name"], h["play_mode"], h["status"], h["detail"]])
        info(self.winfo_toplevel(), "Ekspor", f"Riwayat disimpan ke:\n{path}")

    def purge(self):
        if confirm(self.winfo_toplevel(), "Hapus riwayat", "Hapus riwayat yang lebih tua dari 90 hari?"):
            self.db.purge_history(90)
            self.refresh()
