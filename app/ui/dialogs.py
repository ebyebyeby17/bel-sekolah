"""Formulir tambah/ubah: profil jadwal/event, bel, dan tugas daya."""
import os
import tkinter as tk
from tkinter import filedialog, ttk

from .. import db as dbmod
from ..audio import PlayRequest
from ..winsys import ACTION_LABEL
from .widgets import DateField, DaysField, TimeField, error, make_modal


class FormDialog:
    def __init__(self, parent, title):
        self.parent = parent
        self.result = None
        self.win = tk.Toplevel(parent)
        self.win.title(title)
        self.win.resizable(False, False)
        self.body = ttk.Frame(self.win, padding=16)
        self.body.pack(fill="both", expand=True)
        self._row = 0

    def add(self, label, widget):
        ttk.Label(self.body, text=label).grid(row=self._row, column=0, sticky="nw", pady=6, padx=(0, 12))
        widget.grid(row=self._row, column=1, sticky="w", pady=6)
        self._row += 1
        return widget

    def note(self, text):
        ttk.Label(self.body, text=text, foreground="#666", wraplength=460, justify="left")\
            .grid(row=self._row, column=1, sticky="w")
        self._row += 1

    def run(self, extra_buttons=()):
        bar = ttk.Frame(self.win, padding=(16, 0, 16, 16))
        bar.pack(fill="x")
        for text, cmd in extra_buttons:
            ttk.Button(bar, text=text, command=cmd).pack(side="left", padx=(0, 6))
        ttk.Button(bar, text="Simpan", command=self._ok).pack(side="right")
        ttk.Button(bar, text="Batal", command=self.win.destroy).pack(side="right", padx=6)
        self.win.bind("<Escape>", lambda e: self.win.destroy())
        make_modal(self.win, self.parent)
        self.parent.wait_window(self.win)
        return self.result

    def _ok(self):
        try:
            self.result = self.collect()
        except ValueError as e:
            error(self.win, "Periksa isian", str(e))
            return
        if self.result is not None:
            self.win.destroy()

    def collect(self):
        raise NotImplementedError


class ProfileDialog(FormDialog):
    def __init__(self, parent, db, kind, profile=None):
        is_event = kind == "event"
        super().__init__(parent, ("Ubah " if profile else "Tambah ") + ("Event Khusus" if is_event else "Profil Reguler"))
        self.db, self.kind, self.p = db, kind, profile or {}
        p = self.p
        self.name = tk.StringVar(value=p.get("name", "Event Baru" if is_event else "Jadwal Baru"))
        self.add("Nama", ttk.Entry(self.body, textvariable=self.name, width=36, font=("Segoe UI", 12)))
        if is_event:
            self.start = self.add("Tanggal mulai", DateField(self.body, p.get("start_date")))
            self.end = self.add("Tanggal selesai", DateField(self.body, p.get("end_date")))
            self.use_window = tk.IntVar(value=1 if p.get("start_time") else 0)
            self.add("Rentang jam", ttk.Checkbutton(self.body, text="Hanya berlaku pada jam tertentu",
                                                    variable=self.use_window))
            self.t_start = self.add("  Dari jam", TimeField(self.body, p.get("start_time") or "07:00"))
            self.t_end = self.add("  Sampai jam", TimeField(self.body, p.get("end_time") or "12:00"))
            self.mode = tk.StringVar(value=p.get("mode", "override"))
            box = ttk.Frame(self.body)
            ttk.Radiobutton(box, text="GANTI bel reguler pada rentang tsb. (override)",
                            value="override", variable=self.mode).pack(anchor="w")
            ttk.Radiobutton(box, text="TAMBAHKAN ke bel reguler (merge)",
                            value="merge", variable=self.mode).pack(anchor="w")
            self.add("Aturan", box)
            self.prio = tk.IntVar(value=int(p.get("priority") or 10))
            self.add("Prioritas", ttk.Spinbox(self.body, from_=1, to=99, width=5, textvariable=self.prio))
            self.note("Jika dua event bertumpuk di tanggal yang sama, prioritas lebih besar yang menang. "
                      "Event selalu mengalahkan jadwal reguler.")
        self.enabled = tk.IntVar(value=int(p.get("enabled", 1)))
        self.add("Status", ttk.Checkbutton(self.body, text="Aktif", variable=self.enabled))
        self.note_var = tk.StringVar(value=p.get("note") or "")
        self.add("Catatan", ttk.Entry(self.body, textvariable=self.note_var, width=36))

    def collect(self):
        name = self.name.get().strip()
        if not name:
            raise ValueError("Nama tidak boleh kosong.")
        data = {"id": self.p.get("id"), "name": name, "kind": self.kind, "enabled": self.enabled.get(),
                "note": self.note_var.get().strip(), "mode": "override", "priority": 0}
        if self.kind == "event":
            sd, ed = self.start.get(), self.end.get()
            if ed < sd:
                raise ValueError("Tanggal selesai tidak boleh sebelum tanggal mulai.")
            st = et = ""
            if self.use_window.get():
                st, et = self.t_start.get(), self.t_end.get()
                if et <= st:
                    raise ValueError("Jam selesai harus setelah jam mulai.")
            data.update(start_date=sd, end_date=ed, start_time=st, end_time=et,
                        mode=self.mode.get(), priority=int(self.prio.get()))
        return self.db.save_profile(data)


class BellDialog(FormDialog):
    MODES = (("once", "1x — putar sekali"), ("count", "Ulang sejumlah putaran"),
             ("duration", "Ulang selama sekian menit"))

    def __init__(self, parent, app, profile, bell=None):
        super().__init__(parent, f"{'Ubah' if bell else 'Tambah'} Bel — {profile['name']}")
        self.app, self.db, self.profile, self.b = app, app.db, profile, bell or {}
        b = self.b
        default_days = "1111111" if profile["kind"] == "event" else "1111100"
        self.name = tk.StringVar(value=b.get("name", "Bel Masuk"))
        self.add("Nama bel", ttk.Entry(self.body, textvariable=self.name, width=34, font=("Segoe UI", 12)))
        self.time = self.add("Jam", TimeField(self.body, b.get("time", profile.get("start_time") or "07:00")))
        self.days = self.add("Hari", DaysField(self.body, b.get("days", default_days)))

        af = ttk.Frame(self.body)
        self.audio_var = tk.StringVar()
        self.audio_cb = ttk.Combobox(af, textvariable=self.audio_var, state="readonly", width=30)
        self.audio_cb.pack(side="left")
        ttk.Button(af, text="Tambah file…", command=self._import).pack(side="left", padx=6)
        self.add("File audio", af)
        self._load_audio(b.get("audio_id"))

        self.mode = tk.StringVar(value=b.get("play_mode", "once"))
        mf = ttk.Frame(self.body)
        for val, text in self.MODES:
            ttk.Radiobutton(mf, text=text, value=val, variable=self.mode, command=self._toggle)\
                .pack(anchor="w")
        self.add("Mode putar", mf)
        self.count = tk.IntVar(value=int(b.get("repeat_count") or 3))
        self.duration = tk.DoubleVar(value=float(b.get("duration_min") or 1))
        self.gap = tk.DoubleVar(value=float(b.get("gap_sec") if b.get("gap_sec") is not None else 2))
        self.count_sb = self.add("Jumlah putaran", ttk.Spinbox(self.body, from_=2, to=50, width=6,
                                                               textvariable=self.count))
        self.dur_sb = self.add("Durasi (menit)", ttk.Spinbox(self.body, from_=0.5, to=30, increment=0.5,
                                                             width=6, textvariable=self.duration))
        self.gap_sb = self.add("Jeda antar putaran (detik)", ttk.Spinbox(self.body, from_=0, to=60, width=6,
                                                                         textvariable=self.gap))
        self.volume = tk.IntVar(value=int(b.get("volume") or 100))
        vf = ttk.Frame(self.body)
        ttk.Scale(vf, from_=10, to=100, variable=self.volume, length=220,
                  command=lambda v: self.vol_lbl.config(text=f"{int(float(v))}%")).pack(side="left")
        self.vol_lbl = ttk.Label(vf, text=f"{self.volume.get()}%")
        self.vol_lbl.pack(side="left", padx=6)
        self.add("Volume file", vf)
        self.enabled = tk.IntVar(value=int(b.get("enabled", 1)))
        self.add("Status", ttk.Checkbutton(self.body, text="Aktif", variable=self.enabled))
        self._toggle()

    def _load_audio(self, select_id=None):
        self.audio_list = self.db.list_audio()
        self.audio_cb["values"] = [a["name"] for a in self.audio_list]
        for a in self.audio_list:
            if a["id"] == select_id:
                self.audio_var.set(a["name"])
                return
        if self.audio_list and not self.audio_var.get():
            self.audio_var.set(self.audio_list[0]["name"])

    def _import(self):
        path = filedialog.askopenfilename(parent=self.win, title="Pilih file bel",
                                          filetypes=[("Audio", "*.mp3 *.wav"), ("Semua file", "*.*")])
        if path:
            new_id = dbmod.import_audio_file(self.db, path)
            self._load_audio(new_id)

    def _toggle(self):
        m = self.mode.get()
        self.count_sb.configure(state="normal" if m == "count" else "disabled")
        self.dur_sb.configure(state="normal" if m == "duration" else "disabled")
        self.gap_sb.configure(state="disabled" if m == "once" else "normal")

    def _audio(self):
        name = self.audio_var.get()
        return next((a for a in self.audio_list if a["name"] == name), None)

    def collect(self):
        name = self.name.get().strip()
        if not name:
            raise ValueError("Nama bel tidak boleh kosong.")
        days = self.days.get()
        if days == "0000000":
            raise ValueError("Pilih minimal satu hari.")
        a = self._audio()
        if not a:
            raise ValueError("Pilih file audio (atau tambahkan lewat 'Tambah file…').")
        try:
            count, dur, gap = int(self.count.get()), float(self.duration.get()), float(self.gap.get())
        except (tk.TclError, ValueError):
            raise ValueError("Jumlah putaran, durasi, dan jeda harus berupa angka.")
        if self.mode.get() == "count" and not 1 <= count <= 50:
            raise ValueError("Jumlah putaran 1–50.")
        if self.mode.get() == "duration" and not 0.1 <= dur <= 60:
            raise ValueError("Durasi 0,1–60 menit.")
        return self.db.save_bell({
            "id": self.b.get("id"), "profile_id": self.profile["id"], "name": name,
            "time": self.time.get(), "days": days, "audio_id": a["id"], "play_mode": self.mode.get(),
            "repeat_count": count, "duration_min": dur, "gap_sec": max(0.0, gap),
            "volume": int(self.volume.get()), "enabled": self.enabled.get()})

    def test(self):
        a = self._audio()
        if not a:
            error(self.win, "Tes bunyi", "Pilih file audio dulu.")
            return
        try:
            count, dur, gap = int(self.count.get()), float(self.duration.get()), float(self.gap.get())
        except (tk.TclError, ValueError):
            count, dur, gap = 1, 1, 2
        self.app.player.play(PlayRequest(
            title=f"Tes: {self.name.get()}", path=self.db.audio_path(a["filename"]), mode=self.mode.get(),
            count=count, duration_min=dur, gap_sec=gap, volume=int(self.volume.get()), source="tes"))

    def run(self):
        return super().run(extra_buttons=(("▶ Tes bunyi", self.test), ("■ Stop", self.app.player.stop)))


class PowerTaskDialog(FormDialog):
    def __init__(self, parent, db, task=None):
        super().__init__(parent, ("Ubah" if task else "Tambah") + " Jadwal Auto-OFF")
        self.db, self.t = db, task or {}
        t = self.t
        self.action = tk.StringVar(value=ACTION_LABEL[t.get("action", "shutdown")])
        self.add("Aksi", ttk.Combobox(self.body, values=list(ACTION_LABEL.values()), state="readonly",
                                      textvariable=self.action, width=26))
        self.time = self.add("Jam", TimeField(self.body, t.get("time", "15:30")))
        self.days = self.add("Hari", DaysField(self.body, t.get("days", "1111100")))
        self.cd = tk.IntVar(value=int(t.get("countdown_sec") or 30))
        self.add("Hitung mundur (detik)", ttk.Spinbox(self.body, from_=10, to=300, width=6, textvariable=self.cd))
        self.enabled = tk.IntVar(value=int(t.get("enabled", 1)))
        self.add("Status", ttk.Checkbutton(self.body, text="Aktif", variable=self.enabled))
        self.note("Pilih 'Tidur (Sleep)' jika ingin PC bisa dibangunkan otomatis besok pagi "
                  "lewat jadwal bangun (lihat bagian Auto-ON).")

    def collect(self):
        action = next(k for k, v in ACTION_LABEL.items() if v == self.action.get())
        if self.days.get() == "0000000":
            raise ValueError("Pilih minimal satu hari.")
        return self.db.save_power_task({"id": self.t.get("id"), "action": action, "time": self.time.get(),
                                        "days": self.days.get(), "countdown_sec": int(self.cd.get()),
                                        "enabled": self.enabled.get()})


def audio_exists(db, a):
    return bool(a and os.path.exists(db.audio_path(a["filename"])))
