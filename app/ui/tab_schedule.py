"""Tab 1: Jadwal Harian & Event."""
import datetime as dt
import tkinter as tk
from tkinter import ttk

from .. import scheduler as sch
from ..audio import PlayRequest
from .dialogs import BellDialog, ProfileDialog
from .widgets import DateField, confirm, error, info, make_modal, make_tree, selected_id


def profile_status(p, active_id, today):
    if not p["enabled"]:
        return "Nonaktif"
    if p["kind"] == "regular":
        return "★ AKTIF" if p["id"] == active_id else "Cadangan"
    sd, ed = sch.parse_date(p.get("start_date")), sch.parse_date(p.get("end_date"))
    if sd and today < sd:
        return "Akan datang"
    if ed and today > ed:
        return "Selesai"
    return "▶ Berlangsung"


class ScheduleTab(ttk.Frame):
    def __init__(self, master, app):
        super().__init__(master, padding=8)
        self.app, self.db = app, app.db

        top = ttk.Frame(self)
        top.pack(fill="both", expand=True)

        left = ttk.LabelFrame(top, text=" ① Profil jadwal & event ", padding=6)
        left.pack(side="left", fill="both", expand=True, padx=(0, 6))
        self.ptree = make_tree(left, ("nama", "jenis", "periode", "jam", "aturan", "status"),
                               ("Nama", "Jenis", "Tanggal", "Jam", "Aturan", "Status"),
                               (150, 70, 160, 90, 80, 95))
        self.ptree.bind("<<TreeviewSelect>>", lambda e: self.refresh_bells())
        self.ptree.bind("<Double-1>", lambda e: self.edit_profile())
        bar = ttk.Frame(left)
        bar.pack(fill="x", pady=(6, 0))
        for text, cmd in (("+ Reguler", lambda: self.add_profile("regular")),
                          ("+ Event khusus", lambda: self.add_profile("event")),
                          ("Ubah", self.edit_profile), ("Duplikat", self.duplicate_profile),
                          ("Hapus", self.delete_profile)):
            ttk.Button(bar, text=text, command=cmd).pack(side="left", padx=(0, 4))
        ttk.Button(left, text="★ Jadikan jadwal reguler aktif", command=self.set_active)\
            .pack(fill="x", pady=(4, 0))

        right = ttk.LabelFrame(top, text=" ② Bel dalam profil terpilih ", padding=6)
        right.pack(side="left", fill="both", expand=True)
        self.btree = make_tree(right, ("jam", "nama", "hari", "audio", "mode", "aktif"),
                               ("Jam", "Nama bel", "Hari", "Audio", "Mode", "Aktif"),
                               (60, 160, 110, 120, 110, 50))
        self.btree.bind("<Double-1>", lambda e: self.edit_bell())
        bar2 = ttk.Frame(right)
        bar2.pack(fill="x", pady=(6, 0))
        for text, cmd in (("+ Tambah bel", self.add_bell), ("Ubah", self.edit_bell), ("Hapus", self.delete_bell),
                          ("▶ Tes bunyi", self.test_bell), ("■ Stop", self.app.player.stop)):
            ttk.Button(bar2, text=text, command=cmd).pack(side="left", padx=(0, 4))

        bottom = ttk.LabelFrame(self, text=" Pemeriksaan otomatis (bentrok & kelengkapan) ", padding=6)
        bottom.pack(fill="x", pady=(8, 0))
        self.warn = tk.Text(bottom, height=4, wrap="word", font=("Segoe UI", 10), relief="flat")
        self.warn.pack(side="left", fill="x", expand=True)
        ttk.Button(bottom, text="Pratinjau jadwal\nper tanggal…", command=self.preview)\
            .pack(side="right", padx=(8, 0))
        self.refresh()

    # ------------------------------------------------------------ data
    def refresh(self):
        keep = selected_id(self.ptree)
        self.ptree.delete(*self.ptree.get_children())
        s = self.db.get_settings()
        today = dt.date.today()
        profiles = self.db.list_profiles()
        for p in profiles:
            if p["kind"] == "event":
                period = f"{_d(p['start_date'])} – {_d(p['end_date'])}"
                hours = f"{p['start_time']}–{p['end_time']}" if p.get("start_time") else "Sepanjang hari"
                rule = "Ganti" if p["mode"] == "override" else "Tambah"
                rule += f" (P{p['priority']})"
            else:
                period, hours, rule = "Setiap minggu", "-", "Dasar"
            self.ptree.insert("", "end", iid=str(p["id"]), values=(
                p["name"], "Event" if p["kind"] == "event" else "Reguler", period, hours, rule,
                profile_status(p, s.get("active_regular_id"), today)))
        if keep and self.ptree.exists(str(keep)):
            self.ptree.selection_set(str(keep))
        elif profiles:
            self.ptree.selection_set(str(profiles[0]["id"]))
        self.refresh_bells()
        self.refresh_warnings(profiles)

    def refresh_bells(self):
        self.btree.delete(*self.btree.get_children())
        pid = selected_id(self.ptree)
        if not pid:
            return
        for b in self.db.list_bells(pid):
            self.btree.insert("", "end", iid=str(b["id"]), values=(
                b["time"], b["name"], sch.days_text(b["days"]), b.get("audio_name") or "⚠ belum dipilih",
                sch.mode_text(b["play_mode"], b["repeat_count"], b["duration_min"]),
                "Ya" if b["enabled"] else "Tidak"))

    def refresh_warnings(self, profiles=None):
        profiles = profiles or self.db.list_profiles()
        by = {}
        for b in self.db.list_bells():
            by.setdefault(b["profile_id"], []).append(b)
        warns = sch.validate(profiles, by)
        self.warn.configure(state="normal")
        self.warn.delete("1.0", "end")
        self.warn.insert("end", "\n".join("⚠ " + w for w in warns) if warns else "✔ Tidak ada masalah ditemukan.")
        self.warn.configure(state="disabled")

    def _profile(self):
        pid = selected_id(self.ptree)
        return self.db.get_profile(pid) if pid else None

    # ------------------------------------------------------------ aksi profil
    def add_profile(self, kind):
        pid = ProfileDialog(self.winfo_toplevel(), self.db, kind).run()
        if pid:
            if kind == "regular" and not self.db.get("active_regular_id"):
                self.db.set("active_regular_id", pid)
            self.refresh()
            self.ptree.selection_set(str(pid))

    def edit_profile(self):
        p = self._profile()
        if p and ProfileDialog(self.winfo_toplevel(), self.db, p["kind"], p).run():
            self.refresh()

    def duplicate_profile(self):
        p = self._profile()
        if p:
            new_id = self.db.duplicate_profile(p["id"])
            self.refresh()
            self.ptree.selection_set(str(new_id))

    def delete_profile(self):
        p = self._profile()
        if not p:
            return
        n = len(self.db.list_bells(p["id"]))
        if confirm(self.winfo_toplevel(), "Hapus profil", f"Hapus '{p['name']}' beserta {n} bel di dalamnya?"):
            self.db.delete_profile(p["id"])
            if self.db.get("active_regular_id") == p["id"]:
                regs = [x for x in self.db.list_profiles() if x["kind"] == "regular"]
                self.db.set("active_regular_id", regs[0]["id"] if regs else 0)
            self.refresh()

    def set_active(self):
        p = self._profile()
        if not p:
            return
        if p["kind"] != "regular":
            info(self.winfo_toplevel(), "Jadwal aktif",
                 "Event aktif otomatis sesuai rentang tanggalnya. Pilih profil berjenis Reguler.")
            return
        self.db.set("active_regular_id", p["id"])
        self.refresh()

    # ------------------------------------------------------------ aksi bel
    def add_bell(self):
        p = self._profile()
        if not p:
            info(self.winfo_toplevel(), "Tambah bel", "Pilih profil di kolom kiri terlebih dahulu.")
            return
        if BellDialog(self.winfo_toplevel(), self.app, p).run():
            self.refresh()

    def edit_bell(self):
        p, bid = self._profile(), selected_id(self.btree)
        if p and bid and BellDialog(self.winfo_toplevel(), self.app, p, self.db.get_bell(bid)).run():
            self.refresh()

    def delete_bell(self):
        bid = selected_id(self.btree)
        if bid and confirm(self.winfo_toplevel(), "Hapus bel", "Hapus bel terpilih?"):
            self.db.delete_bell(bid)
            self.refresh()

    def test_bell(self):
        bid = selected_id(self.btree)
        if not bid:
            return
        b = next((x for x in self.db.list_bells() if x["id"] == bid), None)
        if not b or not b.get("audio_file"):
            error(self.winfo_toplevel(), "Tes bunyi", "Bel ini belum memiliki file audio.")
            return
        self.app.player.play(PlayRequest(
            title=f"Tes: {b['name']}", path=self.db.audio_path(b["audio_file"]), mode=b["play_mode"],
            count=b["repeat_count"], gap_sec=b["gap_sec"], duration_min=b["duration_min"],
            volume=b["volume"], source="tes"))

    # ------------------------------------------------------------ pratinjau
    def preview(self):
        win = tk.Toplevel(self.winfo_toplevel())
        win.title("Pratinjau jadwal final per tanggal")
        top = ttk.Frame(win, padding=10)
        top.pack(fill="x")
        ttk.Label(top, text="Tanggal:").pack(side="left")
        df = DateField(top)
        df.pack(side="left", padx=6)
        tree_holder = ttk.Frame(win, padding=(10, 0, 10, 10))
        tree_holder.pack(fill="both", expand=True)
        tree = make_tree(tree_holder, ("jam", "bel", "profil", "mode", "audio"),
                         ("Jam", "Bel", "Dari profil", "Mode", "Audio"), (60, 200, 160, 110, 140), height=16)

        def show():
            try:
                d = dt.date.fromisoformat(df.get())
            except ValueError as e:
                error(win, "Tanggal", str(e))
                return
            tree.delete(*tree.get_children())
            for i, o in enumerate(self.app.engine.occurrences_for(d)):
                b = o.bell
                tree.insert("", "end", iid=str(i), values=(
                    o.when.strftime("%H:%M"), b["name"], o.profile["name"],
                    sch.mode_text(b["play_mode"], b["repeat_count"], b["duration_min"]),
                    b.get("audio_name") or "-"))

        ttk.Button(top, text="Tampilkan", command=show).pack(side="left")
        ttk.Button(top, text="Tutup", command=win.destroy).pack(side="right")
        show()
        make_modal(win, self.winfo_toplevel())


def _d(iso):
    d = sch.parse_date(iso)
    return d.strftime("%d/%m/%Y") if d else "?"
