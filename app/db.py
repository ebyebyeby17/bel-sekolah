"""Penyimpanan lokal berbasis SQLite (bawaan Python, tanpa server, tetap jalan tanpa internet)."""
import datetime as dt
import json
import os
import shutil
import sqlite3
import threading

from . import config

SCHEMA_VERSION = 1

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (
    key   TEXT PRIMARY KEY,
    value TEXT
);
CREATE TABLE IF NOT EXISTS settings (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL              -- disimpan sebagai JSON
);
CREATE TABLE IF NOT EXISTS audio (
    id         INTEGER PRIMARY KEY,
    name       TEXT NOT NULL,
    filename   TEXT NOT NULL UNIQUE, -- nama file di folder data/sounds
    created_at TEXT
);
-- Profil = wadah sekumpulan bel.
--   kind 'regular' : jadwal dasar (Reguler, Ujian, dll). Satu yang dipilih sebagai aktif.
--   kind 'event'   : berlaku otomatis pada rentang tanggal (dan opsional rentang jam).
--   mode 'override': bel reguler di dalam rentang jam event DIGANTI oleh bel event.
--   mode 'merge'   : bel event DITAMBAHKAN ke jadwal reguler.
CREATE TABLE IF NOT EXISTS profiles (
    id         INTEGER PRIMARY KEY,
    name       TEXT NOT NULL,
    kind       TEXT NOT NULL CHECK (kind IN ('regular','event')),
    start_date TEXT,                 -- YYYY-MM-DD (event)
    end_date   TEXT,
    start_time TEXT,                 -- HH:MM, kosong = sepanjang hari
    end_time   TEXT,
    mode       TEXT NOT NULL DEFAULT 'override' CHECK (mode IN ('override','merge')),
    priority   INTEGER NOT NULL DEFAULT 10,
    enabled    INTEGER NOT NULL DEFAULT 1,
    note       TEXT
);
CREATE TABLE IF NOT EXISTS bells (
    id           INTEGER PRIMARY KEY,
    profile_id   INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    name         TEXT NOT NULL,
    time         TEXT NOT NULL,      -- HH:MM
    days         TEXT NOT NULL DEFAULT '1111100',  -- Sen..Min, 1 = aktif
    audio_id     INTEGER REFERENCES audio(id) ON DELETE SET NULL,
    play_mode    TEXT NOT NULL DEFAULT 'once' CHECK (play_mode IN ('once','count','duration')),
    repeat_count INTEGER NOT NULL DEFAULT 1,
    gap_sec      REAL NOT NULL DEFAULT 2,
    duration_min REAL NOT NULL DEFAULT 1,
    volume       INTEGER NOT NULL DEFAULT 100,
    enabled      INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS power_tasks (
    id            INTEGER PRIMARY KEY,
    action        TEXT NOT NULL CHECK (action IN ('shutdown','restart','sleep','hibernate')),
    time          TEXT NOT NULL,
    days          TEXT NOT NULL DEFAULT '1111100',
    countdown_sec INTEGER NOT NULL DEFAULT 30,
    enabled       INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS history (
    id           INTEGER PRIMARY KEY,
    ts           TEXT NOT NULL,
    fire_key     TEXT,               -- kunci unik agar satu jadwal tidak berbunyi dua kali
    bell_name    TEXT,
    profile_name TEXT,
    play_mode    TEXT,
    status       TEXT,               -- diputar / berhasil / gagal / terlewati / dihentikan / tes
    detail       TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_history_key ON history(fire_key) WHERE fire_key IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_history_ts ON history(ts);
"""

PROFILE_FIELDS = ("name", "kind", "start_date", "end_date", "start_time", "end_time",
                  "mode", "priority", "enabled", "note")
BELL_FIELDS = ("profile_id", "name", "time", "days", "audio_id", "play_mode", "repeat_count",
               "gap_sec", "duration_min", "volume", "enabled")
POWER_FIELDS = ("action", "time", "days", "countdown_sec", "enabled")


def now_str():
    return dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class Database:
    def __init__(self, path=config.DB_PATH):
        self._lock = threading.RLock()
        self.conn = sqlite3.connect(path, check_same_thread=False, isolation_level=None, timeout=10)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.execute("PRAGMA synchronous=NORMAL")
        self.conn.execute("PRAGMA foreign_keys=ON")
        self.conn.executescript(SCHEMA)
        self.set_meta("schema_version", str(SCHEMA_VERSION))
        # Naik setiap kali jadwal/pengaturan berubah -> penjadwal tahu kapan harus memuat ulang.
        self.revision = 0

    # ---------- utilitas ----------
    def _q(self, sql, params=()):
        with self._lock:
            return [dict(r) for r in self.conn.execute(sql, params)]

    def _one(self, sql, params=()):
        rows = self._q(sql, params)
        return rows[0] if rows else None

    def _x(self, sql, params=(), changed=True):
        with self._lock:
            cur = self.conn.execute(sql, params)
            if changed:
                self.revision += 1
            return cur.lastrowid

    def _save(self, table, fields, data):
        values = [data.get(f) for f in fields]
        if data.get("id"):
            sets = ", ".join(f"{f}=?" for f in fields)
            self._x(f"UPDATE {table} SET {sets} WHERE id=?", values + [data["id"]])
            return data["id"]
        cols = ", ".join(fields)
        marks = ", ".join("?" for _ in fields)
        return self._x(f"INSERT INTO {table} ({cols}) VALUES ({marks})", values)

    # ---------- meta ----------
    def get_meta(self, key, default=None):
        row = self._one("SELECT value FROM meta WHERE key=?", (key,))
        return row["value"] if row else default

    def set_meta(self, key, value):
        self._x("INSERT OR REPLACE INTO meta(key, value) VALUES (?, ?)", (key, value), changed=False)

    # ---------- pengaturan ----------
    def get_settings(self):
        s = dict(config.DEFAULT_SETTINGS)
        for r in self._q("SELECT key, value FROM settings"):
            try:
                s[r["key"]] = json.loads(r["value"])
            except ValueError:
                pass
        return s

    def get(self, key):
        return self.get_settings().get(key)

    def set_many(self, values: dict):
        with self._lock:
            for k, v in values.items():
                self.conn.execute("INSERT OR REPLACE INTO settings(key, value) VALUES (?, ?)",
                                  (k, json.dumps(v)))
            self.revision += 1

    def set(self, key, value):
        self.set_many({key: value})

    # ---------- audio ----------
    def list_audio(self):
        return self._q("SELECT * FROM audio ORDER BY name COLLATE NOCASE")

    def get_audio(self, audio_id):
        return self._one("SELECT * FROM audio WHERE id=?", (audio_id,))

    def add_audio(self, name, filename):
        return self._x("INSERT INTO audio(name, filename, created_at) VALUES (?, ?, ?)",
                       (name, filename, now_str()))

    def rename_audio(self, audio_id, name):
        self._x("UPDATE audio SET name=? WHERE id=?", (name, audio_id))

    def delete_audio(self, audio_id):
        self._x("DELETE FROM audio WHERE id=?", (audio_id,))

    def audio_usage(self, audio_id):
        return self._one("SELECT COUNT(*) AS n FROM bells WHERE audio_id=?", (audio_id,))["n"]

    @staticmethod
    def audio_path(filename):
        return os.path.join(config.SOUNDS_DIR, filename) if filename else ""

    # ---------- profil ----------
    def list_profiles(self):
        return self._q("SELECT * FROM profiles ORDER BY kind DESC, priority DESC, start_date, name")

    def get_profile(self, pid):
        return self._one("SELECT * FROM profiles WHERE id=?", (pid,))

    def save_profile(self, data):
        d = {"mode": "override", "priority": 10, "enabled": 1, "note": ""}
        d.update(data)
        return self._save("profiles", PROFILE_FIELDS, d)

    def delete_profile(self, pid):
        self._x("DELETE FROM profiles WHERE id=?", (pid,))

    def duplicate_profile(self, pid):
        p = self.get_profile(pid)
        if not p:
            return None
        p = dict(p)
        p.pop("id")
        p["name"] = p["name"] + " (salinan)"
        new_id = self.save_profile(p)
        for b in self.list_bells(pid):
            nb = {f: b[f] for f in BELL_FIELDS}
            nb["profile_id"] = new_id
            self.save_bell(nb)
        return new_id

    # ---------- bel ----------
    def list_bells(self, profile_id=None):
        sql = ("SELECT b.*, a.name AS audio_name, a.filename AS audio_file FROM bells b "
               "LEFT JOIN audio a ON a.id = b.audio_id")
        if profile_id is None:
            return self._q(sql + " ORDER BY b.time")
        return self._q(sql + " WHERE b.profile_id=? ORDER BY b.time", (profile_id,))

    def get_bell(self, bid):
        return self._one("SELECT * FROM bells WHERE id=?", (bid,))

    def save_bell(self, data):
        d = {"days": "1111100", "play_mode": "once", "repeat_count": 1, "gap_sec": 2,
             "duration_min": 1, "volume": 100, "enabled": 1}
        d.update(data)
        return self._save("bells", BELL_FIELDS, d)

    def delete_bell(self, bid):
        self._x("DELETE FROM bells WHERE id=?", (bid,))

    # ---------- tugas daya ----------
    def list_power_tasks(self):
        return self._q("SELECT * FROM power_tasks ORDER BY time")

    def save_power_task(self, data):
        d = {"days": "1111100", "countdown_sec": 30, "enabled": 1}
        d.update(data)
        return self._save("power_tasks", POWER_FIELDS, d)

    def delete_power_task(self, tid):
        self._x("DELETE FROM power_tasks WHERE id=?", (tid,))

    # ---------- riwayat ----------
    def claim_fire(self, fire_key, bell_name, profile_name, play_mode, status, detail=""):
        """Catat satu jadwal. Mengembalikan False jika kunci ini sudah pernah dicatat
        (artinya bel sudah diputar/ditandai sebelumnya, jangan diputar lagi)."""
        try:
            self._x("INSERT INTO history(ts, fire_key, bell_name, profile_name, play_mode, status, detail) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (now_str(), fire_key, bell_name, profile_name, play_mode, status, detail),
                    changed=False)
            return True
        except sqlite3.IntegrityError:
            return False

    def add_history(self, bell_name, profile_name, play_mode, status, detail=""):
        self._x("INSERT INTO history(ts, bell_name, profile_name, play_mode, status, detail) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (now_str(), bell_name, profile_name, play_mode, status, detail), changed=False)

    def finish_history(self, fire_key, status, detail=""):
        self._x("UPDATE history SET status=?, detail=? WHERE fire_key=?",
                (status, detail, fire_key), changed=False)

    def list_history(self, limit=500):
        return self._q("SELECT * FROM history ORDER BY id DESC LIMIT ?", (limit,))

    def purge_history(self, older_than_days):
        cutoff = (dt.datetime.now() - dt.timedelta(days=older_than_days)).strftime("%Y-%m-%d")
        self._x("DELETE FROM history WHERE ts < ?", (cutoff,), changed=False)


def import_audio_file(db, src_path, display_name=None):
    """Salin file audio ke folder data/sounds (nama file aman) lalu daftarkan ke database."""
    import re
    base = os.path.basename(src_path)
    stem, ext = os.path.splitext(base)
    safe = re.sub(r"[^A-Za-z0-9_-]+", "_", stem).strip("_") or "audio"
    filename = f"{safe}{ext.lower()}"
    n = 1
    while os.path.exists(os.path.join(config.SOUNDS_DIR, filename)):
        n += 1
        filename = f"{safe}_{n}{ext.lower()}"
    shutil.copy2(src_path, os.path.join(config.SOUNDS_DIR, filename))
    return db.add_audio(display_name or stem, filename)


def seed_defaults(db):
    """Isi data contoh saat aplikasi pertama kali dijalankan."""
    if db.list_profiles():
        return
    ids = {}
    if os.path.isdir(config.DEFAULT_SOUNDS_DIR):
        for fn in sorted(os.listdir(config.DEFAULT_SOUNDS_DIR)):
            if fn.lower().endswith((".wav", ".mp3")):
                pretty = os.path.splitext(fn)[0].replace("_", " ").title()
                ids[fn] = import_audio_file(db, os.path.join(config.DEFAULT_SOUNDS_DIR, fn), pretty)
    bel = ids.get("bel_sekolah.wav")
    ding = ids.get("ding_dong.wav", bel)
    pendek = ids.get("bel_pendek.wav", bel)

    reg = db.save_profile({"name": "Jadwal Reguler", "kind": "regular", "priority": 0})
    contoh = [
        ("Bel Masuk", "07:00", "1111110", bel, "count", 3),
        ("Pergantian Jam", "08:20", "1111110", pendek, "once", 1),
        ("Istirahat", "09:40", "1111110", ding, "once", 1),
        ("Masuk Setelah Istirahat", "10:00", "1111110", bel, "count", 2),
        ("Pulang", "13:00", "1111100", bel, "duration", 1),
    ]
    for name, t, days, aid, mode, cnt in contoh:
        db.save_bell({"profile_id": reg, "name": name, "time": t, "days": days, "audio_id": aid,
                      "play_mode": mode, "repeat_count": cnt, "gap_sec": 2, "duration_min": 1})
    db.set("active_regular_id", reg)
