"""Formulir (dialog) modern: bel, profil/event, jadwal Auto-OFF, pratinjau jadwal."""
import datetime as dt
import tkinter as tk
from tkinter import filedialog

from .. import db as dbmod
from .. import scheduler as sch
from ..audio import PlayRequest
from . import kit
from .kit import P
from .theme import BULAN, HARI

ACTIONS = [("shutdown", "Matikan"), ("restart", "Mulai ulang"), ("sleep", "Tidur"), ("hibernate", "Hibernasi")]


def _err(sheet, msg):
    kit.alert(sheet, "Periksa isian", msg)


# ---------------------------------------------------------------- bel
def bell_dialog(parent, app, profile, bell=None):
    db = app.db
    b = dict(bell or {})
    s = kit.Sheet(parent, ("Ubah bel" if bell else "Tambah bel") + f": {profile['name']}", width=700)
    rows = kit.Rows(s.body, bg=P["bg"])
    name = rows.row("Nama bel", control=lambda p: kit.TextField(p, b.get("name", "Bel Masuk"), width=300)).widget
    time = rows.row("Jam", "Ketik langsung, gulir roda mouse, atau klik ikon jam.",
                    control=lambda p: kit.TimeField(p, b.get("time") or profile.get("start_time") or "07:00")).widget
    days = rows.row("Hari", control=lambda p: kit.DayChips(
        p, b.get("days", "1111111" if profile["kind"] == "event" else "1111100")), stack=True).widget

    audio_opts = lambda: [(a["id"], a["name"]) for a in db.list_audio()]
    opts = audio_opts()
    cur_audio = b.get("audio_id") or (opts[0][0] if opts else None)

    def audio_row(p):
        f = tk.Frame(p, bg=P["surface"])
        sel = kit.Select(f, opts, cur_audio, width=230)
        sel.pack(side="left")

        def add_file():
            path = filedialog.askopenfilename(parent=s, title="Pilih file bel",
                                              filetypes=[("Audio", "*.mp3 *.wav")])
            if path:
                new_id = dbmod.import_audio_file(db, path)
                sel.set_options(audio_opts(), new_id)
        kit.Button(f, icon="plus", kind="secondary", height=40, command=add_file).pack(side="left", padx=(6, 0))
        f.sel = sel
        return f
    audio = rows.row("Suara", "Tombol + untuk menambah file MP3/WAV baru.", control=audio_row).widget.sel

    mode_box = {}

    def mode_changed(v):
        for w in rep.winfo_children():
            w.destroy()
        if v == "once":
            kit.wrap_label(rep, "Diputar satu kali sampai selesai.", P["surface"], P["muted"], px=14).pack(fill="x")
            return
        line = tk.Frame(rep, bg=P["surface"])
        line.pack(anchor="w")
        if v == "count":
            mode_box["count"] = kit.Stepper(line, int(b.get("repeat_count") or 3), 2, 50, unit="kali")
            mode_box["count"].pack(side="left")
        else:
            mode_box["dur"] = kit.Stepper(line, float(b.get("duration_min") or 1), 0.5, 30, step=0.5, decimals=1,
                                          unit="menit")
            mode_box["dur"].pack(side="left")
        tk.Label(line, text="jeda", bg=P["surface"], fg=P["muted"], font=kit.F("regular", 15)).pack(side="left",
                                                                                                   padx=(18, 8))
        mode_box["gap"] = kit.Stepper(line, float(b.get("gap_sec") if b.get("gap_sec") is not None else 2), 0, 60,
                                      unit="detik")
        mode_box["gap"].pack(side="left")

    mode = rows.row("Cara putar", control=lambda p: kit.Segmented(
        p, [("once", "1 kali"), ("count", "Ulang beberapa kali"), ("duration", "Ulang selama")],
        b.get("play_mode", "once"), command=mode_changed), stack=True).widget
    rep = tk.Frame(mode.master, bg=P["surface"])
    rep.pack(fill="x", pady=(10, 0))
    mode_changed(mode.get())
    vol = rows.row("Volume file", "Volume Windows diatur terpisah di Sistem & Keamanan.",
                   control=lambda p: kit.Slider(p, int(b.get("volume") or 100), 10, 100, width=200)).widget
    active = rows.row("Aktif", "Matikan untuk melewati bel ini tanpa menghapusnya.",
                      control=lambda p: kit.Switch(p, bool(b.get("enabled", 1)))).widget

    def values():
        m = mode.get()
        cnt = mode_box["count"].get() if m == "count" else int(b.get("repeat_count") or 1)
        dur = mode_box["dur"].get() if m == "duration" else float(b.get("duration_min") or 1)
        gap = mode_box["gap"].get() if m != "once" else float(b.get("gap_sec") or 2)
        return m, cnt, dur, gap

    def test():
        a = db.get_audio(audio.get()) if audio.get() else None
        if not a:
            _err(s, "Pilih suara dulu.")
            return
        m, cnt, dur, gap = values()
        app.player.play(PlayRequest(title=f"Tes: {name.get()}", path=db.audio_path(a["filename"]), mode=m,
                                    count=cnt, duration_min=dur, gap_sec=gap, volume=vol.get(), source="tes"))

    def ok():
        if not name.get():
            return _err(s, "Nama bel tidak boleh kosong.")
        if days.get() == "0000000":
            return _err(s, "Pilih minimal satu hari.")
        if not audio.get():
            return _err(s, "Pilih suara bel (atau tambah file dengan tombol +).")
        time._normalize()
        m, cnt, dur, gap = values()
        s.result = db.save_bell({"id": b.get("id"), "profile_id": profile["id"], "name": name.get(),
                                 "time": time.get(), "days": days.get(), "audio_id": audio.get(), "play_mode": m,
                                 "repeat_count": cnt, "duration_min": dur, "gap_sec": gap, "volume": vol.get(),
                                 "enabled": int(active.get())})
        s.destroy()

    s.buttons("Simpan", ok, extra=(("Tes bunyi", "play", test), ("Hentikan", "stop", app.player.stop)))
    return s.run()


# ---------------------------------------------------------------- profil / event
def profile_dialog(parent, db, kind, profile=None):
    p0 = dict(profile or {})
    ev = kind == "event"
    s = kit.Sheet(parent, ("Ubah " if profile else "Tambah ") + ("event khusus" if ev else "jadwal reguler"),
                  width=680)
    rows = kit.Rows(s.body, bg=P["bg"])
    name = rows.row("Nama", control=lambda p: kit.TextField(
        p, p0.get("name", "Ujian Semester" if ev else "Jadwal Baru"), width=300)).widget
    if ev:
        start = rows.row("Mulai", control=lambda p: kit.DateField(p, p0.get("start_date"))).widget
        end = rows.row("Selesai", control=lambda p: kit.DateField(p, p0.get("end_date"))).widget

        def toggle_window(on):
            if on:
                win_rows.pack(fill="x", after=use_win.master)
            else:
                win_rows.pack_forget()
        use_win = rows.row("Hanya pada jam tertentu", "Matikan bila event berlaku sepanjang hari.",
                           control=lambda p: kit.Switch(p, bool(p0.get("start_time")),
                                                        command=lambda v: toggle_window(v))).widget
        win_rows = tk.Frame(rows.body, bg=P["surface"], padx=16, pady=0)
        line = tk.Frame(win_rows, bg=P["surface"])
        line.pack(anchor="w", pady=(0, 14))
        tk.Label(line, text="Dari", bg=P["surface"], fg=P["muted"], font=kit.F("regular", 15)).pack(side="left")
        t_start = kit.TimeField(line, p0.get("start_time") or "07:00")
        t_start.pack(side="left", padx=(8, 18))
        tk.Label(line, text="sampai", bg=P["surface"], fg=P["muted"], font=kit.F("regular", 15)).pack(side="left")
        t_end = kit.TimeField(line, p0.get("end_time") or "12:00")
        t_end.pack(side="left", padx=(8, 0))
        toggle_window(use_win.get())
        mode = rows.row("Aturan terhadap jadwal reguler", control=lambda p: kit.Segmented(
            p, [("override", "Ganti bel reguler"), ("merge", "Tambahkan ke reguler")], p0.get("mode", "override")),
            stack=True).widget
        prio = rows.row("Prioritas", "Jika dua event bertumpuk, angka lebih besar yang dipakai.",
                        control=lambda p: kit.Stepper(p, int(p0.get("priority") or 10), 1, 99)).widget
    active = rows.row("Aktif", control=lambda p: kit.Switch(p, bool(p0.get("enabled", 1)))).widget
    note = rows.row("Catatan", control=lambda p: kit.TextField(p, p0.get("note") or "", width=300)).widget

    def ok():
        if not name.get():
            return _err(s, "Nama tidak boleh kosong.")
        data = {"id": p0.get("id"), "name": name.get(), "kind": kind, "enabled": int(active.get()),
                "note": note.get(), "mode": "override", "priority": 0}
        if ev:
            if end.get() < start.get():
                return _err(s, "Tanggal selesai tidak boleh sebelum tanggal mulai.")
            st = et = ""
            if use_win.get():
                t_start._normalize()
                t_end._normalize()
                st, et = t_start.get(), t_end.get()
                if et <= st:
                    return _err(s, "Jam selesai harus setelah jam mulai.")
            data.update(start_date=start.get(), end_date=end.get(), start_time=st, end_time=et,
                        mode=mode.get(), priority=prio.get())
        s.result = db.save_profile(data)
        s.destroy()

    s.buttons("Simpan", ok)
    return s.run()


# ---------------------------------------------------------------- Auto-OFF
def power_dialog(parent, db, task=None):
    t = dict(task or {})
    s = kit.Sheet(parent, ("Ubah" if task else "Tambah") + " jadwal Auto-OFF", width=680)
    rows = kit.Rows(s.body, bg=P["bg"])
    action = rows.row("Aksi", "Pilih Tidur agar PC bisa dibangunkan otomatis besok (lihat Auto-ON).",
                      control=lambda p: kit.Segmented(p, ACTIONS, t.get("action", "shutdown")), stack=True).widget
    time = rows.row("Jam", control=lambda p: kit.TimeField(p, t.get("time", "15:30"))).widget
    days = rows.row("Hari", control=lambda p: kit.DayChips(p, t.get("days", "1111100")), stack=True).widget
    cd = rows.row("Hitung mundur", "Waktu untuk membatalkan sebelum PC mati.",
                  control=lambda p: kit.Stepper(p, int(t.get("countdown_sec") or 30), 10, 300, step=5,
                                                unit="detik")).widget
    active = rows.row("Aktif", control=lambda p: kit.Switch(p, bool(t.get("enabled", 1)))).widget

    def ok():
        if days.get() == "0000000":
            return _err(s, "Pilih minimal satu hari.")
        time._normalize()
        s.result = db.save_power_task({"id": t.get("id"), "action": action.get(), "time": time.get(),
                                       "days": days.get(), "countdown_sec": cd.get(), "enabled": int(active.get())})
        s.destroy()

    s.buttons("Simpan", ok)
    return s.run()


# ---------------------------------------------------------------- pratinjau
def preview_dialog(parent, app):
    s = kit.Sheet(parent, "Pratinjau jadwal per tanggal", width=700)
    top = tk.Frame(s.body, bg=P["bg"])
    top.pack(fill="x", pady=(0, 10))
    holder = tk.Frame(s.body, bg=P["bg"])
    holder.pack(fill="x")

    def show(iso):
        for w in holder.winfo_children():
            w.destroy()
        d = dt.date.fromisoformat(iso)
        occ = app.engine.occurrences_for(d)
        tk.Label(holder, text=f"{HARI[d.weekday()]}, {d.day} {BULAN[d.month - 1]} {d.year}: {len(occ)} bel",
                 bg=P["bg"], fg=P["muted"], font=kit.F("medium", 14), anchor="w").pack(fill="x", pady=(0, 6))
        card = kit.Card(holder, bg=P["bg"])
        card.pack(fill="x")
        if not occ:
            kit.wrap_label(card.body, "Tidak ada bel pada tanggal ini (hari libur atau semua bel nonaktif).",
                           P["surface"], P["muted"], px=15).pack(fill="x", padx=16, pady=16)
        for i, o in enumerate(occ):
            if i:
                tk.Frame(card.body, bg=P["line"], height=1).pack(fill="x", padx=(16, 0))
            bb = o.bell
            kit.ListRow(card.body, bb["name"], f"{o.profile['name']}  ·  "
                        f"{sch.mode_text(bb['play_mode'], bb['repeat_count'], bb['duration_min'])}  ·  "
                        f"{bb.get('audio_name') or 'tanpa suara'}", lead=o.when.strftime("%H:%M")).pack(fill="x")
        s.after(50, s.scroll._update)

    kit.DateField(top, None, command=show, bg=P["bg"]).pack(side="left")
    show(dt.date.today().isoformat())
    s.buttons(cancel_text="Tutup")
    return s.run()
