"""Tab 4: Sistem, kiosk, keamanan PIN, dan penjagaan volume."""
import tkinter as tk
from tkinter import ttk

from .. import security, winsys
from .widgets import ask_pin, error, info


class SystemTab(ttk.Frame):
    def __init__(self, master, app):
        super().__init__(master, padding=12)
        self.app, self.db = app, app.db
        s = self.db.get_settings()
        self.v = {k: tk.IntVar(value=int(bool(s.get(k)))) for k in
                  ("autostart", "fullscreen", "kiosk_mode", "keep_awake", "volume_guard", "volume_restore")}
        self.vol_min = tk.IntVar(value=int(s.get("volume_min", 80)))
        self.grace = tk.IntVar(value=int(s.get("grace_sec", 60)))

        g1 = ttk.LabelFrame(self, text=" Saat Windows menyala & tampilan ", padding=8)
        g1.pack(fill="x")
        for key, text in (("autostart", "Jalankan otomatis saat login Windows"),
                          ("fullscreen", "Buka langsung dalam layar penuh"),
                          ("kiosk_mode", "Mode kiosk: selalu di atas jendela lain & tombol tutup dinonaktifkan"),
                          ("keep_awake", "Cegah PC & monitor tidur/mati selama aplikasi berjalan")):
            ttk.Checkbutton(g1, text=text, variable=self.v[key]).pack(anchor="w", pady=2)
        ttk.Label(g1, foreground="#666", text="Tips: atur juga Windows agar login otomatis (netplwiz) supaya "
                                              "aplikasi langsung jalan tanpa mengetik kata sandi.").pack(anchor="w")

        g2 = ttk.LabelFrame(self, text=" Audio saat bel berbunyi ", padding=8)
        g2.pack(fill="x", pady=(8, 0))
        ttk.Checkbutton(g2, text="Auto-unmute & naikkan volume Windows bila terlalu kecil",
                        variable=self.v["volume_guard"]).pack(anchor="w")
        row = ttk.Frame(g2)
        row.pack(anchor="w", pady=4)
        ttk.Label(row, text="Volume minimal:").pack(side="left")
        ttk.Scale(row, from_=20, to=100, variable=self.vol_min, length=220,
                  command=lambda v: self.vlbl.config(text=f"{int(float(v))}%")).pack(side="left", padx=6)
        self.vlbl = ttk.Label(row, text=f"{self.vol_min.get()}%")
        self.vlbl.pack(side="left")
        ttk.Checkbutton(g2, text="Kembalikan volume semula setelah bel selesai",
                        variable=self.v["volume_restore"]).pack(anchor="w")

        g3 = ttk.LabelFrame(self, text=" Penjadwal ", padding=8)
        g3.pack(fill="x", pady=(8, 0))
        row = ttk.Frame(g3)
        row.pack(anchor="w")
        ttk.Label(row, text="Toleransi keterlambatan bel (detik):").pack(side="left")
        ttk.Spinbox(row, from_=10, to=600, width=6, textvariable=self.grace).pack(side="left", padx=6)
        ttk.Label(g3, foreground="#666", text="Jika PC lag/baru bangun dari sleep, bel yang terlambat tidak "
                                              "lebih dari nilai ini tetap dibunyikan. Lebih dari itu dicatat "
                                              "'terlewati' di Riwayat.").pack(anchor="w")

        g4 = ttk.LabelFrame(self, text=" Keamanan ", padding=8)
        g4.pack(fill="x", pady=(8, 0))
        self.pin_lbl = ttk.Label(g4)
        self.pin_lbl.pack(side="left")
        ttk.Button(g4, text="Atur / ganti PIN", command=self.set_pin).pack(side="left", padx=8)
        ttk.Button(g4, text="Hapus PIN", command=self.clear_pin).pack(side="left")
        self._pin_text()

        ttk.Button(self, text="💾  Simpan pengaturan sistem", command=self.save).pack(anchor="e", pady=(12, 0))

    def _pin_text(self):
        on = bool(self.db.get("pin_hash"))
        self.pin_lbl.config(text="PIN: AKTIF (menu & keluar dikunci)" if on else "PIN: belum diatur (menu terbuka bebas)")

    def set_pin(self):
        top = self.winfo_toplevel()
        p1 = ask_pin(top, "PIN baru", "Masukkan PIN baru (4–12 angka)")
        if p1 is None:
            return
        if not (4 <= len(p1) <= 12):
            error(top, "PIN", "PIN harus 4–12 angka.")
            return
        p2 = ask_pin(top, "Ulangi PIN", "Ketik ulang PIN yang sama")
        if p1 != p2:
            error(top, "PIN", "PIN tidak sama. Silakan ulangi.")
            return
        self.db.set("pin_hash", security.hash_pin(p1))
        self._pin_text()
        info(top, "PIN", "PIN tersimpan. Catat PIN ini di tempat aman.\n"
                         "Jika lupa, jalankan 'reset_pin.bat' di folder aplikasi (lihat README bagian 'Lupa PIN').")

    def clear_pin(self):
        self.db.set("pin_hash", "")
        self._pin_text()

    def save(self):
        values = {k: bool(v.get()) for k, v in self.v.items()}
        values["volume_min"] = int(self.vol_min.get())
        try:
            values["grace_sec"] = max(10, int(self.grace.get()))
        except (tk.TclError, ValueError):
            values["grace_sec"] = 60
        self.db.set_many(values)
        ok = winsys.set_autostart(values["autostart"])
        self.app.apply_window_settings()
        if not ok:
            error(self.winfo_toplevel(), "Auto-start", "Gagal mengatur auto-start di registry Windows.")
        else:
            info(self.winfo_toplevel(), "Tersimpan", "Pengaturan sistem disimpan.")
