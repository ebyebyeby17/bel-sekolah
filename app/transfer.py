"""Ekspor & impor jadwal lewat file Excel (.xlsx).

Isi file (satu lembar = satu jenis data, satu baris = satu item):
- Petunjuk     : cara mengisi, dalam bahasa sehari-hari
- Profil       : jadwal reguler & event khusus
- Bel          : semua bel (kolom Profil menunjuk nama di lembar Profil)
- Auto-OFF     : jadwal matikan/sleep otomatis
- Daftar Suara : nama suara yang tersedia (untuk pilihan dropdown)

File suara tidak bisa dimasukkan ke Excel, jadi saat ekspor file suara disalin ke folder
"<nama file> - suara" di samping file Excel. Saat impor, folder itu dibaca otomatis.

Impor bersifat "semua atau tidak sama sekali": jika ada satu baris salah, tidak ada yang diubah,
dan semua kesalahan ditampilkan lengkap dengan nomor barisnya. Sebelum mengganti, jadwal lama
otomatis dicadangkan ke data/cadangan/.
"""
import datetime as dt
import os
import re
import shutil

from . import config
from . import db as dbmod

DAYS = ["Sen", "Sel", "Rab", "Kam", "Jum", "Sab", "Min"]
DAY_FULL = ["senin", "selasa", "rabu", "kamis", "jumat", "sabtu", "minggu"]
MODE_OUT = {"once": "1 kali", "count": "Ulang beberapa kali", "duration": "Ulang selama"}
ACTION_OUT = {"shutdown": "Matikan", "restart": "Mulai ulang", "sleep": "Tidur", "hibernate": "Hibernasi"}

PROFILE_COLS = ["Nama", "Jenis", "Tanggal mulai", "Tanggal selesai", "Jam mulai", "Jam selesai", "Aturan",
                "Prioritas", "Aktif", "Dipakai sekarang", "Catatan"]
BELL_COLS = ["Profil", "Jam", "Nama bel", "Hari", "Suara", "Cara putar", "Jumlah / menit", "Jeda (detik)",
             "Volume (%)", "Aktif"]
POWER_COLS = ["Aksi", "Jam", "Hari", "Hitung mundur (detik)", "Aktif"]

BRAND = "2A1A6E"


# ---------------------------------------------------------------- tulis
def days_out(mask):
    if mask == "1111111":
        return "Setiap hari"
    if mask == "1111100":
        return "Sen-Jum"
    if mask == "1111110":
        return "Sen-Sab"
    return ", ".join(DAYS[i] for i, c in enumerate(mask or "") if c == "1")


def suara_dir(xlsx_path):
    base = os.path.splitext(xlsx_path)[0]
    return base + " - suara"


def export_xlsx(db, path, copy_sounds=True):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.worksheet.datavalidation import DataValidation

    wb = Workbook()
    head_font = Font(bold=True, color="FFFFFF")
    head_fill = PatternFill("solid", fgColor=BRAND)

    def sheet(title, cols, widths, rows, text_cols=(), date_cols=()):
        ws = wb.create_sheet(title)
        ws.append(cols)
        for c in ws[1]:
            c.font, c.fill = head_font, head_fill
            c.alignment = Alignment(vertical="center")
        ws.row_dimensions[1].height = 24
        ws.freeze_panes = "A2"
        for i, w in enumerate(widths):
            ws.column_dimensions[chr(65 + i)].width = w
        for r in rows:
            ws.append(r)
        last = max(200, len(rows) + 100)
        for col in text_cols:      # kolom jam disimpan sebagai teks agar Excel tidak mengubah formatnya
            for r in range(2, last + 1):
                ws[f"{col}{r}"].number_format = "@"
        for col in date_cols:
            for r in range(2, last + 1):
                ws[f"{col}{r}"].number_format = "dd/mm/yyyy"
        return ws

    def dropdown(ws, rng, formula, strict=True, prompt=None):
        dv = DataValidation(type="list", formula1=formula, allow_blank=True, showErrorMessage=strict)
        if strict:
            dv.errorTitle, dv.error = "Pilihan tidak dikenal", "Pilih dari daftar (klik panah di kanan sel)."
        if prompt:
            dv.promptTitle, dv.prompt, dv.showInputMessage = "Petunjuk", prompt, True
        ws.add_data_validation(dv)
        dv.add(rng)

    # Petunjuk
    ws = wb.active
    ws.title = "Petunjuk"
    lines = [
        ("Cara mengisi jadwal bel", True),
        ("", False),
        ("1. Lembar Profil: satu baris = satu jadwal. Jenis Reguler dipakai setiap minggu; Event berlaku pada "
         "tanggal tertentu.", False),
        ("2. Lembar Bel: satu baris = satu bel. Kolom Profil harus sama persis dengan nama di lembar Profil.", False),
        ("3. Jam ditulis 07:00 (jam:menit, 24 jam). Tanggal ditulis 14/12/2026.", False),
        ("4. Hari: Sen-Jum, Sen-Sab, Setiap hari, atau sebut satu per satu, misalnya Sen, Rab, Jum.", False),
        ("5. Cara putar: 1 kali, Ulang beberapa kali (isi Jumlah = berapa kali), atau Ulang selama "
         "(isi Jumlah = berapa menit).", False),
        ("6. Kolom dengan panah (dropdown): klik sel, lalu pilih dari daftar.", False),
        ("7. Suara: pilih dari lembar Daftar Suara. Suara baru: taruh file MP3/WAV di folder "
         "\"<nama file ini> - suara\" di samping file Excel ini.", False),
        ("8. Simpan file, lalu di aplikasi buka Pengaturan > Jadwal & Event > Impor dari Excel.", False),
        ("", False),
        ("Saat impor, jadwal lama diganti seluruhnya, tetapi dicadangkan dulu secara otomatis.", True),
        ("Jika ada isian yang salah, tidak ada yang diubah dan aplikasi menunjukkan baris mana yang perlu dibetulkan.",
         False),
        ("", False),
        (f"Dibuat oleh {config.APP_NAME} v{config.VERSION} pada {dt.datetime.now():%d/%m/%Y %H:%M}.", False),
    ]
    for text, bold in lines:
        ws.append([text])
        ws.cell(ws.max_row, 1).font = Font(bold=bold, size=14 if ws.max_row == 1 else 11)
    ws.column_dimensions["A"].width = 120

    profiles = db.list_profiles()
    active_id = db.get("active_regular_id")
    prow = []
    for p in profiles:
        ev = p["kind"] == "event"
        prow.append([p["name"], "Event" if ev else "Reguler",
                     dt.date.fromisoformat(p["start_date"]) if ev and p.get("start_date") else None,
                     dt.date.fromisoformat(p["end_date"]) if ev and p.get("end_date") else None,
                     p.get("start_time") or None, p.get("end_time") or None,
                     ("Ganti" if p["mode"] == "override" else "Tambah") if ev else None,
                     p["priority"] if ev else None, "Ya" if p["enabled"] else "Tidak",
                     "Ya" if (not ev and p["id"] == active_id) else None, p.get("note") or None])
    ws = sheet("Profil", PROFILE_COLS, [26, 11, 15, 15, 11, 11, 10, 10, 8, 17, 30], prow,
               text_cols=("E", "F"), date_cols=("C", "D"))
    dropdown(ws, "B2:B300", '"Reguler,Event"')
    dropdown(ws, "G2:G300", '"Ganti,Tambah"', prompt="Ganti = bel reguler pada jam event diganti. "
                                                     "Tambah = bel event ditambahkan.")
    dropdown(ws, "I2:I300", '"Ya,Tidak"')
    dropdown(ws, "J2:J300", '"Ya"', prompt="Isi Ya pada SATU jadwal reguler yang dipakai sekarang.")

    names = {p["id"]: p["name"] for p in profiles}
    brow = []
    for b in db.list_bells():
        m = b["play_mode"]
        amount = b["repeat_count"] if m == "count" else (b["duration_min"] if m == "duration" else None)
        brow.append([names.get(b["profile_id"], ""), b["time"], b["name"], days_out(b["days"]),
                     b.get("audio_name") or None, MODE_OUT.get(m, "1 kali"), amount,
                     b["gap_sec"] if m != "once" else None, b["volume"], "Ya" if b["enabled"] else "Tidak"])
    brow.sort(key=lambda r: (r[0], r[1]))
    ws = sheet("Bel", BELL_COLS, [24, 9, 28, 18, 20, 21, 15, 12, 11, 8], brow, text_cols=("B",))
    dropdown(ws, "A2:A1000", "=Profil!$A$2:$A$300")
    dropdown(ws, "D2:D1000", '"Sen-Jum,Sen-Sab,Setiap hari"', strict=False,
             prompt="Pilih, atau ketik sendiri misalnya: Sen, Rab, Jum")
    dropdown(ws, "E2:E1000", "='Daftar Suara'!$A$2:$A$300")
    dropdown(ws, "F2:F1000", '"1 kali,Ulang beberapa kali,Ulang selama"',
             prompt="Ulang beberapa kali: isi Jumlah = berapa kali. Ulang selama: isi Jumlah = berapa menit.")
    dropdown(ws, "J2:J1000", '"Ya,Tidak"')

    trow = [[ACTION_OUT.get(t["action"], t["action"]), t["time"], days_out(t["days"]), t["countdown_sec"],
             "Ya" if t["enabled"] else "Tidak"] for t in db.list_power_tasks()]
    ws = sheet("Auto-OFF", POWER_COLS, [14, 9, 18, 22, 8], trow, text_cols=("B",))
    dropdown(ws, "A2:A200", '"Matikan,Mulai ulang,Tidur,Hibernasi"')
    dropdown(ws, "C2:C200", '"Sen-Jum,Sen-Sab,Setiap hari"', strict=False)
    dropdown(ws, "E2:E200", '"Ya,Tidak"')

    audios = db.list_audio()
    ws = sheet("Daftar Suara", ["Nama suara", "Nama file"], [26, 36], [[a["name"], a["filename"]] for a in audios])

    wb.save(path)
    copied = 0
    if copy_sounds and audios:
        folder = suara_dir(path)
        os.makedirs(folder, exist_ok=True)
        for a in audios:
            src = db.audio_path(a["filename"])
            if os.path.exists(src):
                shutil.copy2(src, os.path.join(folder, a["filename"]))
                copied += 1
    return {"profil": len(prow), "bel": len(brow), "auto_off": len(trow), "suara": copied}


# ---------------------------------------------------------------- baca
def _s(v):
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return str(v).strip()


def parse_time(v):
    if v is None or _s(v) == "":
        return None
    if isinstance(v, dt.datetime):
        return f"{v.hour:02d}:{v.minute:02d}"
    if isinstance(v, dt.time):
        return f"{v.hour:02d}:{v.minute:02d}"
    if isinstance(v, (int, float)) and 0 <= v < 1:      # pecahan hari dari Excel
        mins = round(v * 24 * 60)
        return f"{mins // 60 % 24:02d}:{mins % 60:02d}"
    s = _s(v).replace(".", ":").replace(" ", "")
    m = re.fullmatch(r"(\d{1,2}):(\d{1,2})(:\d{1,2})?", s) or re.fullmatch(r"(\d{1,2})(\d{2})", s)
    if not m:
        raise ValueError
    h, mi = int(m.group(1)), int(m.group(2))
    if not (0 <= h <= 23 and 0 <= mi <= 59):
        raise ValueError
    return f"{h:02d}:{mi:02d}"


def parse_date(v):
    if isinstance(v, dt.datetime):
        return v.date().isoformat()
    if isinstance(v, dt.date):
        return v.isoformat()
    s = _s(v)
    for fmt in ("%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d", "%d/%m/%y", "%d.%m.%Y"):
        try:
            return dt.datetime.strptime(s, fmt).date().isoformat()
        except ValueError:
            pass
    raise ValueError


def _day_index(token):
    t = token.strip().lower().replace("'", "")
    if not t:
        return None
    for i, (short, full) in enumerate(zip(DAYS, DAY_FULL)):
        if t == short.lower() or t == full or (len(t) >= 3 and full.startswith(t)):
            return i
    if t == "ahad":
        return 6
    raise ValueError


def parse_days(v):
    s = _s(v).lower().replace("–", "-").replace("—", "-").replace(" s/d ", "-").replace(" sampai ", "-")
    if not s:
        raise ValueError
    if s in ("setiap hari", "tiap hari", "semua", "semua hari"):
        return "1111111"
    mask = ["0"] * 7
    for part in re.split(r"[,;/]+|\bdan\b", s):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-", 1)
            ia, ib = _day_index(a), _day_index(b)
            if ia is None or ib is None:
                raise ValueError
            i = ia
            while True:
                mask[i] = "1"
                if i == ib:
                    break
                i = (i + 1) % 7
        else:
            i = _day_index(part)
            if i is not None:
                mask[i] = "1"
    if "1" not in mask:
        raise ValueError
    return "".join(mask)


def parse_yes(v, default=True):
    s = _s(v).lower()
    if s == "":
        return default
    if s in ("ya", "y", "yes", "1", "aktif", "true", "benar", "on"):
        return True
    if s in ("tidak", "t", "no", "n", "0", "nonaktif", "false", "off", "tdk"):
        return False
    raise ValueError


def parse_mode(v):
    s = _s(v).lower()
    if s in ("", "1 kali", "1x", "sekali", "1", "satu kali"):
        return "once"
    if "selama" in s or "menit" in s:
        return "duration"
    if s.startswith("ulang") or "kali" in s or s.endswith("x"):
        return "count"
    raise ValueError


def parse_action(v):
    s = _s(v).lower()
    for key, label in ACTION_OUT.items():
        if s in (label.lower(), key):
            return key
    if s in ("shutdown", "mati"):
        return "shutdown"
    if s in ("restart", "ulang"):
        return "restart"
    if s in ("sleep",):
        return "sleep"
    raise ValueError


def _num(v, lo, hi, as_int=True):
    if _s(v) == "":
        return None
    try:
        x = float(_s(v).replace(",", "."))
    except ValueError:
        raise ValueError
    if not lo <= x <= hi:
        raise ValueError
    return int(round(x)) if as_int else x


def _rows(ws, cols):
    """Baca baris sebagai dict berdasarkan judul kolom (urutan kolom boleh berubah)."""
    header = [_s(c.value).lower() for c in ws[1]]
    idx = {}
    for name in cols:
        key = name.lower()
        if key in header:
            idx[name] = header.index(key)
    out = []
    for r, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
        if row is None or all(_s(v) == "" for v in row):
            continue
        out.append((r, {name: (row[i] if i < len(row) else None) for name, i in idx.items()}))
    return out, idx


def read_xlsx(db, path):
    """Kembalikan (rencana, daftar_kesalahan). Tidak mengubah database."""
    from openpyxl import load_workbook
    errors = []
    try:
        wb = load_workbook(path, data_only=True)
    except Exception as e:  # noqa: BLE001
        return None, [f"File tidak bisa dibuka sebagai Excel (.xlsx): {e}"]

    def need(name):
        if name not in wb.sheetnames:
            errors.append(f"Lembar \"{name}\" tidak ditemukan. Pakai file hasil Ekspor sebagai dasar.")
            return None
        return wb[name]

    ws_p, ws_b = need("Profil"), need("Bel")
    if errors:
        return None, errors

    def err(sheet, row, msg):
        errors.append(f"{sheet}, baris {row}: {msg}")

    # profil
    profiles, seen = [], {}
    rows, idx = _rows(ws_p, PROFILE_COLS)
    for col in ("Nama", "Jenis"):
        if col not in idx:
            errors.append(f"Lembar Profil: kolom \"{col}\" tidak ditemukan.")
    if errors:
        return None, errors
    for r, d in rows:
        name = _s(d.get("Nama"))
        if not name:
            err("Profil", r, "kolom Nama kosong.")
            continue
        if name.lower() in seen:
            err("Profil", r, f"nama \"{name}\" sudah dipakai di baris {seen[name.lower()]}. Nama profil harus berbeda.")
            continue
        seen[name.lower()] = r
        kind_s = _s(d.get("Jenis")).lower()
        if kind_s not in ("reguler", "event", "regular"):
            err("Profil", r, f"Jenis \"{_s(d.get('Jenis'))}\" tidak dikenal. Isi Reguler atau Event.")
            continue
        p = {"name": name, "kind": "event" if kind_s == "event" else "regular", "note": _s(d.get("Catatan")),
             "mode": "override", "priority": 0, "start_date": None, "end_date": None,
             "start_time": "", "end_time": ""}
        try:
            p["enabled"] = int(parse_yes(d.get("Aktif")))
        except ValueError:
            err("Profil", r, "kolom Aktif harus Ya atau Tidak.")
        try:
            p["active"] = p["kind"] == "regular" and parse_yes(d.get("Dipakai sekarang"), default=False)
        except ValueError:
            err("Profil", r, "kolom Dipakai sekarang harus Ya atau dikosongkan.")
            p["active"] = False
        if p["kind"] == "event":
            for col, key in (("Tanggal mulai", "start_date"), ("Tanggal selesai", "end_date")):
                try:
                    p[key] = parse_date(d.get(col))
                except ValueError:
                    err("Profil", r, f"{col} \"{_s(d.get(col))}\" tidak dikenali. Contoh benar: 14/12/2026.")
            if p["start_date"] and p["end_date"] and p["end_date"] < p["start_date"]:
                err("Profil", r, "Tanggal selesai lebih awal dari tanggal mulai.")
            try:
                st, et = parse_time(d.get("Jam mulai")), parse_time(d.get("Jam selesai"))
                if bool(st) != bool(et):
                    err("Profil", r, "isi Jam mulai DAN Jam selesai, atau kosongkan keduanya (sepanjang hari).")
                elif st and et <= st:
                    err("Profil", r, "Jam selesai harus setelah Jam mulai.")
                p["start_time"], p["end_time"] = st or "", et or ""
            except ValueError:
                err("Profil", r, "Jam mulai/selesai tidak dikenali. Contoh benar: 07:00.")
            rule = _s(d.get("Aturan")).lower()
            if rule in ("", "ganti", "override"):
                p["mode"] = "override"
            elif rule in ("tambah", "merge", "tambahkan"):
                p["mode"] = "merge"
            else:
                err("Profil", r, "Aturan harus Ganti atau Tambah.")
            try:
                p["priority"] = _num(d.get("Prioritas"), 1, 99) or 10
            except ValueError:
                err("Profil", r, "Prioritas harus angka 1 sampai 99.")
        profiles.append(p)
    actives = [p for p in profiles if p.get("active")]
    if len(actives) > 1:
        errors.append("Lembar Profil: kolom \"Dipakai sekarang\" berisi Ya lebih dari satu. Pilih satu jadwal reguler saja.")
    if profiles and not any(p["kind"] == "regular" for p in profiles):
        errors.append("Lembar Profil: belum ada satu pun jadwal berjenis Reguler.")

    # suara: dari komputer ini + folder "<file> - suara"
    audio_names = {a["name"].lower(): a for a in db.list_audio()}
    folder = suara_dir(path)
    folder_files = {}
    if os.path.isdir(folder):
        for fn in os.listdir(folder):
            if fn.lower().endswith((".mp3", ".wav")):
                folder_files[os.path.splitext(fn)[0].lower()] = os.path.join(folder, fn)
                folder_files[fn.lower()] = os.path.join(folder, fn)
    sheet_names = {}
    if "Daftar Suara" in wb.sheetnames:
        for _, d in _rows(wb["Daftar Suara"], ["Nama suara", "Nama file"])[0]:
            if _s(d.get("Nama suara")):
                sheet_names[_s(d.get("Nama suara")).lower()] = _s(d.get("Nama file"))

    def resolve_audio(name):
        """('ada', audio, nama) jika suara sudah ada di komputer ini, ('folder', path, nama) jika diambil
        dari folder suara di samping file Excel, atau None."""
        key = name.lower()
        if key in audio_names:
            return ("ada", audio_names[key], name)
        fn = sheet_names.get(key, "")
        if fn and fn.lower() in folder_files:
            return ("folder", folder_files[fn.lower()], name)
        if key in folder_files:
            return ("folder", folder_files[key], name)
        return None

    # bel
    bells = []
    names = {p["name"].lower(): p["name"] for p in profiles}
    rows, idx = _rows(ws_b, BELL_COLS)
    for col in ("Profil", "Jam", "Nama bel"):
        if col not in idx:
            errors.append(f"Lembar Bel: kolom \"{col}\" tidak ditemukan.")
    if errors:
        return None, errors
    for r, d in rows:
        b = {}
        prof = _s(d.get("Profil"))
        if prof.lower() not in names:
            err("Bel", r, f"Profil \"{prof}\" tidak ada di lembar Profil." if prof else "kolom Profil kosong.")
        b["profile"] = names.get(prof.lower(), prof)
        b["name"] = _s(d.get("Nama bel"))
        if not b["name"]:
            err("Bel", r, "kolom Nama bel kosong.")
        try:
            b["time"] = parse_time(d.get("Jam"))
            if not b["time"]:
                raise ValueError
        except ValueError:
            err("Bel", r, f"Jam \"{_s(d.get('Jam'))}\" tidak dikenali. Contoh benar: 07:00.")
        try:
            b["days"] = parse_days(d.get("Hari"))
        except ValueError:
            err("Bel", r, f"Hari \"{_s(d.get('Hari'))}\" tidak dikenali. Contoh: Sen-Jum, Setiap hari, Sen, Rab, Jum.")
        sname = _s(d.get("Suara"))
        b["audio"] = resolve_audio(sname) if sname else None
        if not sname:
            err("Bel", r, "kolom Suara kosong.")
        elif not b["audio"]:
            err("Bel", r, f"suara \"{sname}\" tidak ada di komputer ini. Tambahkan dulu di menu Audio, atau taruh "
                          f"filenya di folder \"{os.path.basename(folder)}\".")
        try:
            b["play_mode"] = parse_mode(d.get("Cara putar"))
        except ValueError:
            err("Bel", r, "Cara putar harus 1 kali, Ulang beberapa kali, atau Ulang selama.")
            b["play_mode"] = "once"
        amount = d.get("Jumlah / menit")
        try:
            if b["play_mode"] == "count":
                b["repeat_count"] = _num(amount, 2, 50) or 3
            elif b["play_mode"] == "duration":
                b["duration_min"] = _num(amount, 0.5, 60, as_int=False) or 1
        except ValueError:
            err("Bel", r, "Jumlah harus 2 sampai 50 kali (Ulang beberapa kali) atau 0,5 sampai 60 menit (Ulang selama).")
        try:
            gap = _num(d.get("Jeda (detik)"), 0, 60, as_int=False)
            b["gap_sec"] = 2 if gap is None else gap
            vol = _num(d.get("Volume (%)"), 10, 100)
            b["volume"] = 100 if vol is None else vol
        except ValueError:
            err("Bel", r, "Jeda harus 0 sampai 60 detik dan Volume 10 sampai 100.")
        try:
            b["enabled"] = int(parse_yes(d.get("Aktif")))
        except ValueError:
            err("Bel", r, "kolom Aktif harus Ya atau Tidak.")
        b["row"] = r
        bells.append(b)

    # Auto-OFF (opsional)
    tasks = []
    if "Auto-OFF" in wb.sheetnames:
        for r, d in _rows(wb["Auto-OFF"], POWER_COLS)[0]:
            t = {}
            try:
                t["action"] = parse_action(d.get("Aksi"))
            except ValueError:
                err("Auto-OFF", r, "Aksi harus Matikan, Mulai ulang, Tidur, atau Hibernasi.")
            try:
                t["time"] = parse_time(d.get("Jam"))
                if not t["time"]:
                    raise ValueError
            except ValueError:
                err("Auto-OFF", r, "Jam tidak dikenali. Contoh benar: 15:30.")
            try:
                t["days"] = parse_days(d.get("Hari"))
            except ValueError:
                err("Auto-OFF", r, "Hari tidak dikenali. Contoh: Sen-Jum.")
            try:
                t["countdown_sec"] = _num(d.get("Hitung mundur (detik)"), 10, 300) or 30
                t["enabled"] = int(parse_yes(d.get("Aktif")))
            except ValueError:
                err("Auto-OFF", r, "Hitung mundur harus 10 sampai 300 detik dan Aktif harus Ya atau Tidak.")
            tasks.append(t)

    if errors:
        return None, errors
    new_sounds = sorted({b["audio"][2] for b in bells if b["audio"] and b["audio"][0] == "folder"})
    return {"profiles": profiles, "bells": bells, "tasks": tasks, "new_sounds": new_sounds}, []


# ---------------------------------------------------------------- terapkan
def backup(db):
    folder = os.path.join(config.DATA_DIR, "cadangan")
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, f"jadwal-sebelum-impor-{dt.datetime.now():%Y%m%d-%H%M%S}.xlsx")
    export_xlsx(db, path, copy_sounds=False)
    return path


def apply_plan(db, plan):
    """Ganti seluruh jadwal (profil, bel, Auto-OFF) dengan isi rencana. Riwayat, PIN, tampilan tidak disentuh."""
    backup_path = backup(db)
    # suara baru dari folder
    audio_ids = {}
    by_path = {}
    for b in plan["bells"]:
        kind, ref, name = b["audio"]
        if kind == "ada":
            audio_ids[id(b)] = ref["id"]
        else:
            if ref not in by_path:
                existing = {a["name"].lower(): a for a in db.list_audio()}
                if name.lower() in existing:
                    by_path[ref] = existing[name.lower()]["id"]
                else:
                    by_path[ref] = dbmod.import_audio_file(db, ref, name)
            audio_ids[id(b)] = by_path[ref]
    with db._lock:
        conn = db.conn
        conn.execute("BEGIN")
        try:
            conn.execute("DELETE FROM bells")
            conn.execute("DELETE FROM profiles")
            conn.execute("DELETE FROM power_tasks")
            pid = {}
            for p in plan["profiles"]:
                cur = conn.execute(
                    "INSERT INTO profiles(name, kind, start_date, end_date, start_time, end_time, mode, priority, "
                    "enabled, note) VALUES (?,?,?,?,?,?,?,?,?,?)",
                    (p["name"], p["kind"], p["start_date"], p["end_date"], p["start_time"], p["end_time"],
                     p["mode"], p["priority"], p.get("enabled", 1), p["note"]))
                pid[p["name"]] = cur.lastrowid
            for b in plan["bells"]:
                conn.execute(
                    "INSERT INTO bells(profile_id, name, time, days, audio_id, play_mode, repeat_count, gap_sec, "
                    "duration_min, volume, enabled) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                    (pid[b["profile"]], b["name"], b["time"], b["days"], audio_ids[id(b)], b["play_mode"],
                     b.get("repeat_count", 1), b["gap_sec"], b.get("duration_min", 1), b["volume"], b["enabled"]))
            for t in plan["tasks"]:
                conn.execute("INSERT INTO power_tasks(action, time, days, countdown_sec, enabled) VALUES (?,?,?,?,?)",
                             (t["action"], t["time"], t["days"], t["countdown_sec"], t["enabled"]))
            chosen = next((pid[p["name"]] for p in plan["profiles"] if p.get("active")), None)
            if chosen is None:
                chosen = next((pid[p["name"]] for p in plan["profiles"] if p["kind"] == "regular"), 0)
            conn.execute("INSERT OR REPLACE INTO settings(key, value) VALUES ('active_regular_id', ?)", (str(chosen),))
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            raise
        db.revision += 1
    return backup_path
