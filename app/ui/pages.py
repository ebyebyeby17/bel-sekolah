"""Isi tiap halaman pengaturan. Satu fungsi per halaman: page_<kunci>(jendela, body)."""
import csv
import datetime as dt
import os
import platform
import shutil
import sys
import time
import tkinter as tk
from tkinter import filedialog

from .. import config, security, volume, winsys
from .. import db as dbmod
from .. import scheduler as sch
from ..audio import PlayRequest
from . import forms, graphics, kit
from .kit import P
from .theme import BULAN, MODE_LABEL, PRESETS

try:
    from PIL import Image, ImageTk
except Exception:  # noqa: BLE001
    Image = ImageTk = None


# ---------------------------------------------------------------- bantuan
def header(body, title, note=None, buttons=()):
    f = tk.Frame(body, bg=P["bg"])
    f.pack(fill="x", pady=(22, 8))
    right = tk.Frame(f, bg=P["bg"])
    right.pack(side="right", anchor="s")
    for text, icon, kind, cmd in buttons:
        kit.Button(right, text, icon=icon, kind=kind, command=cmd, bg=P["bg"], height=38).pack(side="left",
                                                                                          padx=(6, 0))
    left = tk.Frame(f, bg=P["bg"])
    left.pack(side="left", fill="x", expand=True)
    tk.Label(left, text=title, bg=P["bg"], fg=P["ink"], font=kit.F("semibold", 19), anchor="w").pack(fill="x")
    if note:
        kit.wrap_label(left, note, P["bg"], P["muted"], px=14).pack(fill="x")
    return f


def list_card(body):
    card = kit.Card(body, bg=P["bg"])
    card.pack(fill="x")
    return card.body


def sep(parent, first):
    if not first:
        tk.Frame(parent, bg=P["line"], height=1).pack(fill="x", padx=(16, 0))


def empty(parent, title, text, button=None):
    f = tk.Frame(parent, bg=P["surface"], padx=20, pady=22)
    f.pack(fill="x")
    tk.Label(f, text=title, bg=P["surface"], fg=P["ink"], font=kit.F("semibold", 17), anchor="w").pack(fill="x")
    kit.wrap_label(f, text, P["surface"], P["muted"], px=15).pack(fill="x", pady=(2, 0))
    if button:
        text_, icon, cmd = button
        kit.Button(f, text_, icon=icon, kind="primary", command=cmd).pack(anchor="w", pady=(12, 0))


def fmt_date(iso):
    d = sch.parse_date(iso)
    return f"{d.day} {BULAN[d.month - 1][:3]} {d.year}" if d else "?"


# ---------------------------------------------------------------- 1. Jadwal & Event
def page_schedule(sw, body):
    app, db = sw.app, sw.app.db
    s = db.get_settings()
    profiles = db.list_profiles()
    ids = [p["id"] for p in profiles]
    sel = getattr(sw, "sched_sel", None)
    if sel not in ids:
        sel = s.get("active_regular_id") if s.get("active_regular_id") in ids else (ids[0] if ids else None)
    sw.sched_sel = sel
    today = dt.date.today()
    now = dt.datetime.now()

    # status saat ini
    prof = app.engine.active_profile(now)
    nxt = app.engine.next_occurrence(now)
    rows = kit.Rows(body, bg=P["bg"])
    sub = f"Bel berikutnya: {nxt.bell['name']} pukul {nxt.when:%H:%M}" + \
        ("" if nxt.when.date() == today else f" ({fmt_date(nxt.when.date().isoformat())})") if nxt else \
        "Tidak ada bel dalam 7 hari ke depan."
    rows.row(f"Berlaku sekarang: {prof['name']}" if prof else "Belum ada jadwal aktif", sub,
             control=lambda p: kit.Button(p, "Pratinjau per tanggal", icon="calendar",
                                          command=lambda: forms.preview_dialog(sw.win, app)))

    def xl_buttons(p):
        f = tk.Frame(p, bg=P["surface"])
        kit.Button(f, "Ekspor ke Excel", icon="download", command=lambda: xl_export(sw)).pack(side="left")
        kit.Button(f, "Impor dari Excel", icon="folder", command=lambda: xl_import(sw)).pack(side="left", padx=(6, 0))
        return f
    rows.row("Pindahkan jadwal lewat Excel", "Ekspor menghasilkan file Excel yang bisa diubah, lalu diimpor di "
                                             "komputer ini atau komputer lain. Jadwal lama dicadangkan otomatis.",
             control=xl_buttons, stack=True)

    # profil
    def add(kind):
        pid = forms.profile_dialog(sw.win, db, kind)
        if pid:
            if kind == "regular" and not db.get("active_regular_id"):
                db.set("active_regular_id", pid)
            sw.sched_sel = pid
            sw.refresh()

    header(body, "Profil jadwal", "Jadwal reguler dipakai setiap minggu. Event khusus berlaku otomatis pada "
                                  "tanggalnya dan bisa mengganti jadwal reguler.",
           (("Reguler", "plus", "secondary", lambda: add("regular")),
            ("Event khusus", "plus", "secondary", lambda: add("event"))))
    lc = list_card(body)
    if not profiles:
        empty(lc, "Belum ada profil jadwal", "Buat jadwal reguler dulu, lalu tambahkan bel di dalamnya.",
              ("Buat jadwal reguler", "plus", lambda: add("regular")))
    for i, p in enumerate(profiles):
        sep(lc, i == 0)
        n_bells = len(db.list_bells(p["id"]))
        status = _status(p, s.get("active_regular_id"), today)
        if p["kind"] == "event":
            hours = f"{p['start_time']}–{p['end_time']}" if p.get("start_time") else "sepanjang hari"
            rule = "ganti reguler" if p["mode"] == "override" else "tambah ke reguler"
            subtitle = (f"Event  ·  {fmt_date(p['start_date'])} sampai {fmt_date(p['end_date'])}  ·  {hours}  ·  "
                        f"{rule}  ·  prioritas {p['priority']}  ·  {n_bells} bel")
        else:
            subtitle = f"Jadwal reguler  ·  {n_bells} bel"

        def pick(pid=p["id"]):
            sw.sched_sel = pid
            sw.refresh()
        kit.ListRow(lc, p["name"], subtitle, badge=status, on_click=pick, selected=p["id"] == sel).pack(fill="x")

    cur = db.get_profile(sel) if sel else None
    if cur:
        bar = tk.Frame(body, bg=P["bg"])
        bar.pack(fill="x", pady=(8, 0))
        kit.Button(bar, "Ubah", icon="edit", command=lambda: _edit_profile(sw, cur), bg=P["bg"]).pack(side="left")
        kit.Button(bar, "Duplikat", icon="copy", command=lambda: _dup(sw, cur), bg=P["bg"]).pack(side="left", padx=6)
        if cur["kind"] == "regular" and cur["id"] != s.get("active_regular_id"):
            kit.Button(bar, "Jadikan jadwal reguler aktif", icon="check", kind="primary",
                       command=lambda: (db.set("active_regular_id", cur["id"]), sw.refresh()), bg=P["bg"])\
                .pack(side="left")
        kit.Button(bar, "Hapus", icon="trash", kind="danger_ghost", command=lambda: _del_profile(sw, cur),
                   bg=P["bg"]).pack(side="right")

        # bel
        def add_bell():
            if forms.bell_dialog(sw.win, app, cur):
                sw.refresh()
        header(body, f"Bel di {cur['name']}", "Klik baris untuk mengubah. Sakelar untuk menyalakan atau "
                                              "mematikan bel tanpa menghapusnya.",
               (("Tambah bel", "plus", "primary", add_bell),))
        bc = list_card(body)
        bells = db.list_bells(cur["id"])
        if not bells:
            empty(bc, "Belum ada bel", "Tambahkan bel pertama untuk profil ini.", ("Tambah bel", "plus", add_bell))
        for i, b in enumerate(bells):
            sep(bc, i == 0)
            sub = (f"{sch.days_text(b['days'])}  ·  {b.get('audio_name') or 'belum ada suara'}  ·  "
                   f"{sch.mode_text(b['play_mode'], b['repeat_count'], b['duration_min'])}")

            def edit(b=b):
                if forms.bell_dialog(sw.win, app, cur, db.get_bell(b["id"])):
                    sw.refresh()
            row = kit.ListRow(bc, b["name"], sub, lead=b["time"], on_click=edit)
            row.pack(fill="x")
            row.action("play", lambda b=b: _test_bell(app, b))
            row.action("trash", lambda b=b: _del_bell(sw, b))
            row.add_widget(lambda p, b=b: kit.Switch(p, bool(b["enabled"]), command=lambda v, b=b: (
                db.save_bell({**{k: b[k] for k in dbmod.BELL_FIELDS}, "id": b["id"], "enabled": int(v)}),
                kit.toast(sw.main, "Bel " + ("dinyalakan" if v else "dimatikan")))))

    # pemeriksaan
    header(body, "Pemeriksaan otomatis", "Bentrok jam, bel tanpa suara, dan event yang tumpang tindih.")
    by = {}
    for b in db.list_bells():
        by.setdefault(b["profile_id"], []).append(b)
    warns = sch.validate(profiles, by)
    wc = list_card(body)
    if not warns:
        f = tk.Frame(wc, bg=P["surface"], padx=16, pady=14)
        f.pack(fill="x")
        _icon_label(f, "check", P["ok_text"])
        tk.Label(f, text="Semua beres: tidak ada bentrok atau data yang kurang.", bg=P["surface"], fg=P["ink"],
                 font=kit.F("medium", 15)).pack(side="left")
    for i, w in enumerate(warns):
        sep(wc, i == 0)
        f = tk.Frame(wc, bg=P["surface"], padx=16, pady=10)
        f.pack(fill="x")
        _icon_label(f, "warn", P["alert_text"])
        kit.wrap_label(f, w, P["surface"], P["ink"], px=15).pack(side="left", fill="x", expand=True)


def xl_export(sw):
    from .. import transfer
    name = sw.app.db.get("school_name") or "Sekolah"
    safe = "".join(c for c in name if c.isalnum() or c in " -_").strip() or "Sekolah"
    path = filedialog.asksaveasfilename(parent=sw.win, title="Simpan jadwal ke Excel", defaultextension=".xlsx",
                                        initialfile=f"Jadwal Bel {safe}.xlsx", filetypes=[("Excel", "*.xlsx")])
    if not path:
        return
    try:
        st = transfer.export_xlsx(sw.app.db, path)
    except PermissionError:
        kit.alert(sw.win, "Tidak bisa menyimpan", "File sedang dibuka di Excel. Tutup dulu file itu, lalu coba lagi.")
        return
    except Exception as e:  # noqa: BLE001
        kit.alert(sw.win, "Gagal ekspor", str(e))
        return
    folder = os.path.dirname(path)
    msg = (f"Berisi {st['profil']} profil, {st['bel']} bel, dan {st['auto_off']} jadwal Auto-OFF.\n\n"
           f"File suara ({st['suara']}) disalin ke folder \"{os.path.basename(transfer.suara_dir(path))}\" di "
           f"sampingnya. Untuk dipakai di komputer lain, salin file Excel DAN folder suara itu.")
    if kit.confirm(sw.win, "Jadwal diekspor", msg, "Buka folder") and config.IS_WINDOWS:
        os.startfile(folder)


def xl_import(sw, path=None):
    from .. import transfer
    path = path or filedialog.askopenfilename(parent=sw.win, title="Pilih file Excel jadwal",
                                              filetypes=[("Excel", "*.xlsx")])
    if not path:
        return
    plan, errors = transfer.read_xlsx(sw.app.db, path)
    if errors:
        show_import_errors(sw, errors)
        return
    if confirm_import(sw, plan):
        try:
            backup = transfer.apply_plan(sw.app.db, plan)
        except Exception as e:  # noqa: BLE001
            kit.alert(sw.win, "Gagal impor", f"Jadwal tidak diubah. {e}")
            return
        sw.sched_sel = None
        sw.refresh()
        kit.toast(sw.main, "Jadwal diimpor")
        return backup


def show_import_errors(sw, errors):
    s = kit.Sheet(sw.win, "Ada isian yang perlu dibetulkan", width=700)
    kit.wrap_label(s.body, "Belum ada yang diubah. Betulkan baris berikut di Excel, simpan, lalu impor lagi.",
                   P["bg"], P["ink"], px=16, wrap=620).pack(fill="x", pady=(0, 10))
    card = kit.Card(s.body, bg=P["bg"])
    card.pack(fill="x")
    shown = errors[:40]
    for i, e in enumerate(shown):
        sep(card.body, i == 0)
        f = tk.Frame(card.body, bg=P["surface"], padx=16, pady=8)
        f.pack(fill="x")
        _icon_label(f, "warn", P["alert_text"])
        kit.wrap_label(f, e, P["surface"], P["ink"], px=14, wrap=560).pack(side="left", fill="x", expand=True)
    if len(errors) > len(shown):
        tk.Label(s.body, text=f"dan {len(errors) - len(shown)} kesalahan lain.", bg=P["bg"], fg=P["muted"],
                 font=kit.F("regular", 14)).pack(anchor="w", pady=(8, 0))
    s.buttons(cancel_text="Tutup")
    s.run()


def confirm_import(sw, plan):
    regs = sum(1 for p in plan["profiles"] if p["kind"] == "regular")
    evs = len(plan["profiles"]) - regs
    lines = [f"{regs} jadwal reguler dan {evs} event khusus", f"{len(plan['bells'])} bel",
             f"{len(plan['tasks'])} jadwal Auto-OFF"]
    if plan["new_sounds"]:
        lines.append("Suara baru: " + ", ".join(plan["new_sounds"]))
    text = ("Isi file:\n  " + "\n  ".join(lines) + "\n\nSemua jadwal, event, dan Auto-OFF yang ada sekarang "
            "akan diganti. Jadwal sekarang dicadangkan dulu ke folder data\\cadangan. Riwayat, PIN, dan tampilan "
            "tidak berubah.")
    return kit.confirm(sw.win, "Ganti jadwal dengan isi file ini?", text, "Ganti jadwal")


def _icon_label(parent, icon, color):
    c = kit._Canvas(parent, 26, 22, P["surface"])
    c.pic(graphics.glyph(icon, 20, color), 0, 1)
    c.pack(side="left", padx=(0, 8), anchor="n")


def _status(p, active_id, today):
    if not p["enabled"]:
        return ("Nonaktif", P["muted"])
    if p["kind"] == "regular":
        return ("Aktif", P["ok_text"]) if p["id"] == active_id else ("Cadangan", P["muted"])
    sd, ed = sch.parse_date(p.get("start_date")), sch.parse_date(p.get("end_date"))
    if sd and today < sd:
        return ("Akan datang", P["brand"])
    if ed and today > ed:
        return ("Selesai", P["muted"])
    return ("Berlangsung", P["ok_text"])


def _edit_profile(sw, p):
    if forms.profile_dialog(sw.win, sw.app.db, p["kind"], p):
        sw.refresh()


def _dup(sw, p):
    sw.sched_sel = sw.app.db.duplicate_profile(p["id"])
    sw.refresh()


def _del_profile(sw, p):
    db = sw.app.db
    n = len(db.list_bells(p["id"]))
    if kit.confirm(sw.win, "Hapus profil?", f"\"{p['name']}\" beserta {n} bel di dalamnya akan dihapus.",
                   "Hapus", danger=True):
        db.delete_profile(p["id"])
        if db.get("active_regular_id") == p["id"]:
            regs = [x for x in db.list_profiles() if x["kind"] == "regular"]
            db.set("active_regular_id", regs[0]["id"] if regs else 0)
        sw.sched_sel = None
        sw.refresh()


def _del_bell(sw, b):
    if kit.confirm(sw.win, "Hapus bel?", f"Bel \"{b['name']}\" pukul {b['time']} akan dihapus.", "Hapus",
                   danger=True):
        sw.app.db.delete_bell(b["id"])
        sw.refresh()


def _test_bell(app, b):
    if not b.get("audio_file"):
        return
    app.player.play(PlayRequest(title=f"Tes: {b['name']}", path=app.db.audio_path(b["audio_file"]),
                                mode=b["play_mode"], count=b["repeat_count"], gap_sec=b["gap_sec"],
                                duration_min=b["duration_min"], volume=b["volume"], source="tes"))


# ---------------------------------------------------------------- 2. Audio
def page_audio(sw, body):
    app, db = sw.app, sw.app.db

    def add():
        paths = filedialog.askopenfilenames(parent=sw.win, title="Pilih file bel (bisa lebih dari satu)",
                                            filetypes=[("Audio", "*.mp3 *.wav")])
        for p in paths:
            try:
                dbmod.import_audio_file(db, p)
            except OSError as e:
                kit.alert(sw.win, "Gagal menyalin", f"{p}\n{e}")
        if paths:
            sw.refresh()

    def open_folder():
        if config.IS_WINDOWS:
            os.startfile(config.SOUNDS_DIR)
        else:
            kit.alert(sw.win, "Folder audio", config.SOUNDS_DIR)

    header(body, "File suara bel", "File disalin ke folder aplikasi, jadi tetap aman walau file aslinya dipindah. "
                                   "Format MP3 atau WAV.",
           (("Tambah file", "plus", "primary", add), ("Hentikan suara", "stop", "secondary", app.player.stop)))
    lc = list_card(body)
    audios = db.list_audio()
    if not audios:
        empty(lc, "Belum ada file suara", "Tambahkan file MP3 atau WAV untuk dipakai sebagai bel.",
              ("Tambah file", "plus", add))
    for i, a in enumerate(audios):
        sep(lc, i == 0)
        path = db.audio_path(a["filename"])
        size = f"{os.path.getsize(path) / 1024:.0f} KB" if os.path.exists(path) else "file hilang"
        used = db.audio_usage(a["id"])
        row = kit.ListRow(lc, a["name"], f"{a['filename']}  ·  {size}  ·  dipakai {used} bel")
        row.pack(fill="x")
        row.action("play", lambda a=a: app.player.play(PlayRequest(title=f"Tes: {a['name']}",
                                                                   path=db.audio_path(a["filename"]), source="tes")))
        row.action("edit", lambda a=a: _rename(sw, a))
        row.action("trash", lambda a=a, used=used: _del_audio(sw, a, used))
    bar = tk.Frame(body, bg=P["bg"])
    bar.pack(fill="x", pady=(8, 0))
    kit.Button(bar, "Buka folder audio", icon="folder", command=open_folder, bg=P["bg"]).pack(side="left")


def _rename(sw, a):
    name = kit.ask_text(sw.win, "Ganti nama suara", "Nama yang tampil di daftar", a["name"])
    if name:
        sw.app.db.rename_audio(a["id"], name)
        sw.refresh()


def _del_audio(sw, a, used):
    msg = f"File \"{a['name']}\" akan dihapus."
    if used:
        msg += f" File ini dipakai {used} bel; bel tersebut akan kehilangan suaranya."
    if kit.confirm(sw.win, "Hapus file suara?", msg, "Hapus", danger=True):
        sw.app.db.delete_audio(a["id"])
        try:
            os.remove(sw.app.db.audio_path(a["filename"]))
        except OSError:
            pass
        sw.refresh()


# ---------------------------------------------------------------- 3. Auto ON/OFF
METHODS = [
    ("A. Sleep lalu dibangunkan (paling mudah)",
     "Buat jadwal Auto-OFF dengan aksi Tidur, lalu atur jam bangun di atas. Listrik harus tetap tersambung."),
    ("B. Alarm di BIOS (RTC Alarm / Power On By RTC)",
     "Bisa menyalakan PC dari mati total. Diatur di BIOS (tekan Del atau F2 saat PC baru menyala). "
     "Tidak semua motherboard punya."),
    ("C. Menyala saat listrik masuk",
     "Atur BIOS 'Restore on AC Power Loss' ke Power On, lalu pakai timer listrik di stopkontak."),
    ("D. Wake-on-LAN", "PC dinyalakan dari perangkat lain di jaringan yang sama. Perlu dukungan kartu jaringan."),
]


def page_power(sw, body):
    app, db = sw.app, sw.app.db

    def add():
        if forms.power_dialog(sw.win, db):
            sw.refresh()

    header(body, "Matikan otomatis (Auto-OFF)", "Sebelum PC mati, muncul hitung mundur dengan tombol Batalkan.",
           (("Tambah jadwal", "plus", "primary", add),
            ("Uji hitung mundur", "eye", "secondary",
             lambda: app.run_power_countdown({"action": "shutdown", "countdown_sec": 10}, dry_run=True))))
    lc = list_card(body)
    tasks = db.list_power_tasks()
    if not tasks:
        empty(lc, "Belum ada jadwal", "PC tidak akan dimatikan otomatis.", ("Tambah jadwal", "plus", add))
    labels = dict(forms.ACTIONS)
    for i, t in enumerate(tasks):
        sep(lc, i == 0)

        def edit(t=t):
            if forms.power_dialog(sw.win, db, t):
                sw.refresh()
        row = kit.ListRow(lc, labels.get(t["action"], t["action"]),
                          f"{sch.days_text(t['days'])}  ·  hitung mundur {t['countdown_sec']} detik",
                          lead=t["time"], on_click=edit)
        row.pack(fill="x")
        row.action("trash", lambda t=t: (kit.confirm(sw.win, "Hapus jadwal?", "Jadwal Auto-OFF ini akan dihapus.",
                                                     "Hapus", danger=True) and
                                         (db.delete_power_task(t["id"]), sw.refresh())))
        row.add_widget(lambda p, t=t: kit.Switch(p, bool(t["enabled"]), command=lambda v, t=t: (
            db.save_power_task({**t, "enabled": int(v)}), kit.toast(sw.main, "Tersimpan"))))

    s = db.get_settings()
    header(body, "Nyalakan otomatis (Auto-ON)", "Aplikasi tidak bisa menyalakan PC yang mati total, karena saat itu "
                                                "aplikasi tidak berjalan. Yang bisa: membangunkan PC dari Sleep.")
    rows = kit.Rows(body, bg=P["bg"])
    wake_t = rows.row("Bangunkan dari Sleep pukul", control=lambda p: kit.TimeField(p, s.get("wake_time", "06:30"))).widget
    wake_d = rows.row("Pada hari", control=lambda p: kit.DayChips(p, s.get("wake_days", "1111110")), stack=True).widget
    act = rows.custom()
    out = tk.Label(act, text="", bg=P["surface"], fg=P["muted"], font=kit.F("regular", 14), justify="left",
                   anchor="w")

    def show(ok, text):
        out.configure(text=("Berhasil. " if ok else "Gagal. ") + (text or "").strip()[:600],
                      fg=P["ok_text"] if ok else P["alert_text"])
        out.pack(fill="x", pady=(10, 0))
        out.bind("<Configure>", lambda e: out.configure(wraplength=e.width - 4))

    def create():
        wake_t._normalize()
        db.set_many({"wake_time": wake_t.get(), "wake_days": wake_d.get()})
        ok, msg = winsys.create_wake_task(wake_t.get(), wake_d.get())
        show(ok, f"Jadwal bangun {wake_t.get()} ({sch.days_text(wake_d.get())}) dibuat." if ok else
             msg + "  Coba jalankan aplikasi sebagai Administrator.")

    btns = tk.Frame(act, bg=P["surface"])
    btns.pack(anchor="w")
    kit.Button(btns, "Simpan jadwal bangun", icon="check", kind="primary", command=create).pack(side="left")
    kit.Button(btns, "Izinkan wake timer", command=lambda: show(*winsys.allow_wake_timers())).pack(side="left", padx=6)
    kit.Button(btns, "Cek status", command=lambda: show(*winsys.query_wake_task())).pack(side="left")
    kit.Button(act, "Hapus jadwal bangun", icon="trash", kind="danger_ghost",
               command=lambda: show(*winsys.delete_wake_task())).pack(anchor="w", pady=(6, 0))

    header(body, "Cara menyalakan PC otomatis", "Panduan lengkap ada di file docs/AUTO-ON.md di folder aplikasi.")
    rows = kit.Rows(body, bg=P["bg"])
    for title, text in METHODS:
        rows.row(title, text)


# ---------------------------------------------------------------- 4. Sistem & Keamanan
def page_system(sw, body):
    db = sw.app.db
    s = db.get_settings()

    def sw_row(rows, key, title, sub=None):
        rows.row(title, sub, control=lambda p: kit.Switch(p, bool(s.get(key)), command=lambda v: sw.save(**{key: v})))

    header(body, "Saat Windows menyala")
    r = kit.Rows(body, bg=P["bg"])
    sw_row(r, "autostart", "Jalankan otomatis saat login Windows")
    sw_row(r, "fullscreen", "Buka dalam layar penuh")
    sw_row(r, "kiosk_mode", "Mode kiosk", "Layar jam selalu di atas jendela lain dan tidak bisa ditutup dengan Alt+F4.")
    sw_row(r, "keep_awake", "Cegah PC dan monitor tidur", "Selama aplikasi berjalan, Windows tidak masuk mode tidur sendiri.")
    r.row("Login otomatis Windows", "Agar aplikasi langsung tampil tanpa mengetik kata sandi: tekan Win+R, ketik "
                                    "netplwiz, lalu hilangkan centang kata sandi.")

    header(body, "Suara saat bel berbunyi")
    r = kit.Rows(body, bg=P["bg"])
    sw_row(r, "volume_guard", "Nyalakan suara otomatis", "Jika Windows dibisukan atau volumenya kecil, "
                                                         "suara dinyalakan dan dinaikkan saat bel.")
    r.row("Volume minimal saat bel", control=lambda p: kit.Slider(p, int(s.get("volume_min", 80)), 20, 100, width=200,
                                                                 command=lambda v: sw.save(volume_min=v)))
    sw_row(r, "volume_restore", "Kembalikan volume semula setelah bel")

    header(body, "Ketepatan waktu")
    r = kit.Rows(body, bg=P["bg"])
    r.row("Toleransi keterlambatan", "Jika PC tersendat atau baru bangun dari sleep, bel yang terlambat tidak lebih "
                                     "dari waktu ini tetap dibunyikan. Lebih dari itu dicatat terlewati di Riwayat.",
          control=lambda p: kit.Stepper(p, int(s.get("grace_sec", 60)), 10, 600, step=10, unit="detik",
                                        command=lambda v: v != s.get("grace_sec") and sw.save(grace_sec=v)))

    header(body, "Keamanan")
    r = kit.Rows(body, bg=P["bg"])
    has_pin = bool(s.get("pin_hash"))

    def pin_btns(p):
        f = tk.Frame(p, bg=P["surface"])
        kit.Button(f, "Ubah PIN" if has_pin else "Atur PIN", icon="lock", kind="primary",
                   command=lambda: _set_pin(sw)).pack(side="left")
        if has_pin:
            kit.Button(f, "Hapus PIN", kind="danger_ghost", command=lambda: _clear_pin(sw)).pack(side="left", padx=(6, 0))
        return f
    r.row("PIN pengaturan", "Aktif: menu dan tombol keluar dikunci dengan PIN." if has_pin else
          "Belum diatur: siapa pun bisa membuka pengaturan. Jika lupa PIN, jalankan reset_pin.bat.", control=pin_btns)


def _set_pin(sw):
    from .widgets import ask_pin
    p1 = ask_pin(sw.win, "PIN baru", "Masukkan PIN baru (4 sampai 12 angka)")
    if p1 is None:
        return
    if not 4 <= len(p1) <= 12:
        kit.alert(sw.win, "PIN", "PIN harus 4 sampai 12 angka.")
        return
    if ask_pin(sw.win, "Ulangi PIN", "Ketik ulang PIN yang sama") != p1:
        kit.alert(sw.win, "PIN tidak sama", "Silakan ulangi.")
        return
    sw.save(pin_hash=security.hash_pin(p1))
    sw.refresh()


def _clear_pin(sw):
    if kit.confirm(sw.win, "Hapus PIN?", "Pengaturan bisa dibuka siapa pun setelah PIN dihapus.", "Hapus PIN",
                   danger=True):
        sw.save(pin_hash="")
        sw.refresh()


# ---------------------------------------------------------------- 5. Tampilan
def page_display(sw, body):
    db = sw.app.db
    s = db.get_settings()

    def text_saver(key):
        return lambda v: v != db.get(key) and sw.save(**{key: v})

    header(body, "Identitas sekolah")
    r = kit.Rows(body, bg=P["bg"])
    r.row("Nama sekolah", "Tampil di bawah logo.", control=lambda p: kit.TextField(
        p, s.get("school_name", ""), width=320, command=text_saver("school_name")))
    r.row("Baris kedua", "Opsional, misalnya alamat. Kosongkan bila tidak perlu.", control=lambda p: kit.TextField(
        p, s.get("school_subtitle", ""), width=320, command=text_saver("school_subtitle")))
    lf = s.get("logo_file") or ""
    logo_mode = lf if lf in ("", "none") else "custom"

    def logo_ctrl(p):
        f = tk.Frame(p, bg=P["surface"])
        seg = kit.Segmented(f, [("", "Logo bawaan"), ("custom", "Pilihan sendiri"), ("none", "Tanpa logo")], logo_mode,
                            command=lambda v: _logo_mode(sw, v))
        seg.pack(side="left")
        kit.Button(f, "Pilih file...", icon="folder", command=lambda: _choose_logo(sw)).pack(side="left", padx=(8, 0))
        return f
    row = r.row("Logo", "PNG berlatar transparan paling bagus. Latar putih di sudut gambar dihapus otomatis.",
                control=logo_ctrl, stack=True)
    _logo_preview(row, s)

    header(body, "Tampilan layar jam")
    r = kit.Rows(body, bg=P["bg"])
    r.row("Mode", "Bisa juga diganti lewat tombol matahari/bulan di layar jam.", control=lambda p: kit.Segmented(
        p, list(MODE_LABEL.items()), s.get("theme_mode", "light"), command=lambda v: sw.save(theme_mode=v)))
    r.row("Warna identitas", f"{s.get('color_preset', 'Indigo')}. Indigo diambil dari warna logo sekolah.",
          control=lambda p: kit.Swatches(p, [(k, v["ink"]) for k, v in PRESETS.items()], s.get("color_preset", "Indigo"),
                                         command=lambda v: sw.save(color_preset=v)))
    r.row("Format tanggal", control=lambda p: kit.Segmented(
        p, [("long", "Rabu, 9 Desember 2026"), ("short", "Rab, 09/12/2026")], s.get("date_format", "long"),
        command=lambda v: sw.save(date_format=v)))
    r.row("Tampilkan detik", "Jam memakai 3 kartu (jam, menit, detik).", control=lambda p: kit.Switch(
        p, bool(s.get("show_seconds", True)), command=lambda v: sw.save(show_seconds=v)))
    r.row("Animasi", "Kartu terlipat saat angka berganti. Matikan untuk PC yang sangat lambat.",
          control=lambda p: kit.Switch(p, bool(s.get("animations", True)), command=lambda v: sw.save(animations=v)))


def _logo_preview(row, s):
    from .main_screen import logo_path
    path = logo_path(s)
    if not path or not Image:
        return
    try:
        im = graphics.scaled_logo(path, os.path.getmtime(path), 64)
    except OSError:
        return
    c = kit._Canvas(row, im.width, 64, P["surface"])
    c.pic(im, 0, 0)
    c.pack(anchor="w", pady=(10, 0))


def _logo_mode(sw, v):
    if v == "custom" and not os.path.exists(config.LOGO_PATH):
        _choose_logo(sw)
        return
    sw.save(logo_file=v)
    sw.refresh()


def _choose_logo(sw):
    path = filedialog.askopenfilename(parent=sw.win, title="Pilih logo",
                                      filetypes=[("Gambar", "*.png *.jpg *.jpeg *.gif")])
    if not path:
        sw.refresh()
        return
    try:
        if Image:
            im = graphics.remove_corner_white(Image.open(path).convert("RGBA"))
            im.thumbnail((600, 600))
            im.save(config.LOGO_PATH, "PNG")
        else:
            shutil.copy2(path, config.LOGO_PATH)
    except Exception as e:  # noqa: BLE001
        kit.alert(sw.win, "Logo", f"Gambar tidak bisa dibuka: {e}")
        return
    sw.save(logo_file="custom")
    sw.refresh()


# ---------------------------------------------------------------- 6. Riwayat & Diagnostik
STATUS = {"berhasil": ("Berhasil", "ok_text"), "diputar": ("Sedang diputar", "brand"), "gagal": ("Gagal", "alert_text"),
          "terlewati": ("Terlewati", "alert_text"), "dihentikan": ("Dihentikan", "muted"),
          "dijadwalkan": ("Dijadwalkan", "brand"), "dijalankan": ("Dijalankan", "ok_text"),
          "dibatalkan": ("Dibatalkan", "muted")}


def page_history(sw, body):
    app, db = sw.app, sw.app.db
    flt = getattr(sw, "hist_filter", "all")

    def set_filter(v):
        sw.hist_filter = v
        sw.refresh()

    header(body, "Riwayat bel", "Setiap bel yang berbunyi, gagal, atau terlewat tercatat di sini.",
           (("Ekspor CSV", "download", "secondary", lambda: _export(sw)),
            ("Hapus yang lebih dari 90 hari", "trash", "danger_ghost", lambda: _purge(sw))))
    fbar = tk.Frame(body, bg=P["bg"])
    fbar.pack(fill="x", pady=(0, 8))
    kit.Segmented(fbar, [("all", "Semua"), ("berhasil", "Berhasil"), ("gagal", "Gagal"), ("terlewati", "Terlewati")],
                  flt, command=set_filter, bg=P["bg"]).pack(side="left")
    lc = list_card(body)
    hist = [h for h in db.list_history(400) if flt == "all" or h["status"] == flt][:150]
    if not hist:
        empty(lc, "Belum ada riwayat" if flt == "all" else "Tidak ada yang cocok",
              "Riwayat muncul setelah bel pertama berbunyi sesuai jadwal." if flt == "all" else
              "Tidak ada catatan dengan status ini. Pilih Semua untuk melihat seluruh riwayat.")
    for i, h in enumerate(hist):
        sep(lc, i == 0)
        label, color = STATUS.get(h["status"], (h["status"], "muted"))
        ts = h["ts"] or ""
        try:
            t = dt.datetime.strptime(ts, "%Y-%m-%d %H:%M:%S")
            when = f"{t.day} {BULAN[t.month - 1][:3]} {t.year}, {t:%H:%M}"
        except ValueError:
            when = ts
        parts = [when, h["profile_name"] or "", h["play_mode"] or "", h["detail"] or ""]
        kit.ListRow(lc, h["bell_name"] or "-", "  ·  ".join(p for p in parts if p), badge=(label, P[color]))\
            .pack(fill="x")

    header(body, "Diagnostik", "Kirim bagian ini bila meminta bantuan.")
    lvl, muted = volume.get_status()
    eng = app.engine
    alive = eng.is_alive() and time.monotonic() - eng.heartbeat < 10
    size = os.path.getsize(config.DB_PATH) / 1024 if os.path.exists(config.DB_PATH) else 0
    r = kit.Rows(body, bg=P["bg"])
    for k, v in (("Versi aplikasi", f"{config.VERSION}  (Python {sys.version.split()[0]}, {platform.platform()})"),
                 ("Penjadwal", ("Berjalan" if alive else "Bermasalah") + f", cek terakhir {eng.last_check:%H:%M:%S}"
                  if eng.last_check else "Belum berjalan"),
                 ("Pemutar suara", f"{app.player.backend_name}, " + ("aktif" if app.player.is_alive() else "mati")),
                 ("Volume Windows", "tidak terdeteksi" if lvl is None else f"{lvl}%" + (" (dibisukan)" if muted else "")),
                 ("Jalan otomatis", "aktif" if winsys.is_autostart_enabled() else "tidak aktif"),
                 ("Jam Windows", f"{dt.datetime.now():%d-%m-%Y %H:%M:%S}  (pastikan benar)"),
                 ("Folder data", f"{config.DATA_DIR}  (database {size:.0f} KB)")):
        f = r.custom(pady=10)
        tk.Label(f, text=k, bg=P["surface"], fg=P["muted"], font=kit.F("medium", 14), width=16, anchor="w")\
            .pack(side="left", anchor="n")
        kit.wrap_label(f, v, P["surface"], P["ink"], px=14).pack(side="left", fill="x", expand=True)


def _export(sw):
    path = filedialog.asksaveasfilename(parent=sw.win, defaultextension=".csv",
                                        initialfile=f"riwayat_bel_{dt.date.today()}.csv", filetypes=[("CSV", "*.csv")])
    if not path:
        return
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["Waktu", "Bel", "Profil", "Mode", "Status", "Keterangan"])
        for h in sw.app.db.list_history(100000):
            w.writerow([h["ts"], h["bell_name"], h["profile_name"], h["play_mode"], h["status"], h["detail"]])
    kit.toast(sw.main, "Riwayat diekspor")


def _purge(sw):
    if kit.confirm(sw.win, "Hapus riwayat lama?", "Catatan yang lebih tua dari 90 hari akan dihapus.", "Hapus",
                   danger=True):
        sw.app.db.purge_history(90)
        sw.refresh()


# ---------------------------------------------------------------- 7. Keluar
def page_exit(sw, body):
    app = sw.app
    fs = app.is_fullscreen()
    header(body, "Layar", None)
    r = kit.Rows(body, bg=P["bg"])
    r.row("Layar penuh" if fs else "Mode jendela",
          "Keluar dari layar penuh untuk memakai komputer sebentar. Bel tetap berbunyi." if fs else
          "Aplikasi sedang tampil sebagai jendela biasa. Bel tetap berbunyi.",
          control=lambda p: kit.Button(p, "Keluar dari layar penuh" if fs else "Kembali ke layar penuh",
                                       command=lambda: (sw.close(), app.toggle_fullscreen())))
    header(body, "Aplikasi", None)
    r = kit.Rows(body, bg=P["bg"])
    r.row("Tutup aplikasi", "Bel tidak akan berbunyi sampai aplikasi dibuka lagi.",
          control=lambda p: kit.Button(p, "Tutup aplikasi", icon="exit", kind="danger", command=app.quit_app))
