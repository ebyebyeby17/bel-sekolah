"""Tab 3: Auto-OFF (shutdown/restart/sleep terjadwal) dan Auto-ON (bangun otomatis)."""
import tkinter as tk
from tkinter import ttk

from .. import scheduler as sch
from .. import winsys
from .dialogs import PowerTaskDialog
from .widgets import DaysField, TimeField, confirm, make_tree, selected_id

AUTO_ON_TEXT = (
    "Penting dipahami: aplikasi TIDAK bisa menyalakan PC yang mati total (Shutdown, status S5), "
    "karena saat itu aplikasi tidak berjalan. Pilihan yang realistis:\n"
    "  A. Sleep/Hibernate + Wake Timer (paling mudah): atur Auto-OFF dengan aksi 'Tidur (Sleep)', lalu buat "
    "jadwal bangun di bawah. Windows akan membangunkan PC pada jam tersebut. Butuh listrik tetap tersambung.\n"
    "  B. BIOS/UEFI 'RTC Alarm' / 'Resume by RTC' / 'Power On By RTC': bisa menyalakan PC dari mati total. "
    "Diatur manual di BIOS (tekan Del/F2 saat PC baru menyala). Tidak semua motherboard punya.\n"
    "  C. BIOS 'Restore on AC Power Loss = Power On': PC menyala sendiri saat listrik masuk. Cocok jika "
    "stopkontak memakai timer listrik.\n"
    "  D. Wake-on-LAN: PC dinyalakan dari perangkat lain di jaringan yang sama (butuh dukungan kartu jaringan).\n"
    "Panduan lengkap ada di file docs/AUTO-ON.md."
)


class PowerTab(ttk.Frame):
    def __init__(self, master, app):
        super().__init__(master, padding=8)
        self.app, self.db = app, app.db

        off = ttk.LabelFrame(self, text=" Auto-OFF: matikan, restart, atau sleep terjadwal ", padding=6)
        off.pack(fill="both", expand=True)
        self.tree = make_tree(off, ("aksi", "jam", "hari", "cd", "aktif"),
                              ("Aksi", "Jam", "Hari", "Hitung mundur", "Aktif"), (200, 70, 160, 110, 60), height=5)
        self.tree.bind("<Double-1>", lambda e: self.edit())
        bar = ttk.Frame(off)
        bar.pack(fill="x", pady=(6, 0))
        for text, cmd in (("+ Tambah", self.add), ("Ubah", self.edit), ("Hapus", self.delete),
                          ("Uji hitung mundur (tanpa mematikan)", self.simulate)):
            ttk.Button(bar, text=text, command=cmd).pack(side="left", padx=(0, 4))

        on = ttk.LabelFrame(self, text=" Auto-ON: menyalakan atau membangunkan PC ", padding=6)
        on.pack(fill="both", expand=True, pady=(8, 0))
        ttk.Label(on, text=AUTO_ON_TEXT, wraplength=1000, justify="left").pack(anchor="w")
        row = ttk.Frame(on)
        row.pack(fill="x", pady=(8, 0))
        ttk.Label(row, text="Bangunkan PC dari Sleep pukul").pack(side="left")
        s = self.db.get_settings()
        self.wake_time = TimeField(row, s.get("wake_time", "06:30"))
        self.wake_time.pack(side="left", padx=6)
        self.wake_days = DaysField(on, s.get("wake_days", "1111110"))
        self.wake_days.pack(anchor="w", pady=(4, 0))
        bar2 = ttk.Frame(on)
        bar2.pack(fill="x", pady=(6, 0))
        for text, cmd in (("Buat / perbarui jadwal bangun", self.create_wake),
                          ("Hapus jadwal bangun", self.delete_wake),
                          ("Izinkan wake timer (power plan)", self.allow_timers),
                          ("Cek status", self.check)):
            ttk.Button(bar2, text=text, command=cmd).pack(side="left", padx=(0, 4))
        self.out = tk.Text(on, height=5, wrap="word", font=("Consolas", 9))
        self.out.pack(fill="both", expand=True, pady=(6, 0))
        self.refresh()

    def refresh(self):
        self.tree.delete(*self.tree.get_children())
        for t in self.db.list_power_tasks():
            self.tree.insert("", "end", iid=str(t["id"]), values=(
                winsys.ACTION_LABEL.get(t["action"], t["action"]), t["time"], sch.days_text(t["days"]),
                f"{t['countdown_sec']} detik", "Ya" if t["enabled"] else "Tidak"))

    def _log(self, ok, text):
        self.out.insert("end", ("✔ " if ok else "✖ ") + (text or "(tidak ada keluaran)") + "\n\n")
        self.out.see("end")

    def add(self):
        if PowerTaskDialog(self.winfo_toplevel(), self.db).run():
            self.refresh()

    def edit(self):
        tid = selected_id(self.tree)
        if tid:
            task = next(t for t in self.db.list_power_tasks() if t["id"] == tid)
            if PowerTaskDialog(self.winfo_toplevel(), self.db, task).run():
                self.refresh()

    def delete(self):
        tid = selected_id(self.tree)
        if tid and confirm(self.winfo_toplevel(), "Hapus", "Hapus jadwal Auto-OFF terpilih?"):
            self.db.delete_power_task(tid)
            self.refresh()

    def simulate(self):
        self.app.run_power_countdown({"action": "shutdown", "countdown_sec": 10}, dry_run=True)

    def create_wake(self):
        try:
            t = self.wake_time.get()
        except ValueError as e:
            self._log(False, str(e))
            return
        d = self.wake_days.get()
        self.db.set_many({"wake_time": t, "wake_days": d})
        ok, out = winsys.create_wake_task(t, d)
        self._log(ok, f"Jadwal bangun {t} ({sch.days_text(d)}): {out}")
        if not ok:
            self._log(False, "Coba jalankan aplikasi sebagai Administrator, atau buat manual lewat "
                             "Task Scheduler (lihat docs/AUTO-ON.md).")

    def delete_wake(self):
        self._log(*winsys.delete_wake_task())

    def allow_timers(self):
        self._log(*winsys.allow_wake_timers())

    def check(self):
        ok, out = winsys.query_wake_task()
        self._log(ok, "Tugas bangun:\n" + out)
        ok, out = winsys.list_wake_timers()
        self._log(ok, "powercfg /waketimers:\n" + out)
