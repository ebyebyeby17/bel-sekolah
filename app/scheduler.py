"""Mesin penjadwal (scheduler engine).

Prinsip agar tidak ada bel yang terlewat walau PC lag / sleep / jam bergeser:
1. Penjadwal berjalan di thread terpisah dari tampilan, sehingga UI yang macet tidak
   menghentikan bel.
2. Setiap detik, penjadwal memeriksa JENDELA WAKTU (waktu_cek_terakhir, sekarang],
   bukan sekadar "apakah sekarang pas 07:00:00". Jadi kalau thread tertunda 5 detik,
   bel 07:00 tetap tertangkap.
3. Setelah PC bangun dari sleep, jendela itu bisa panjang. Bel yang terlambat
   <= toleransi (default 60 dtk) tetap dibunyikan (hanya yang paling baru); yang lebih
   lama dicatat "terlewati" di riwayat supaya bisa diaudit.
4. Setiap jadwal punya kunci unik (tanggal|id_bel|jam) yang dicatat di database,
   sehingga bel tidak pernah berbunyi dua kali, termasuk setelah aplikasi restart.
5. Waktu cek terakhir disimpan ke database, jadi setelah listrik padam & PC menyala
   lagi, bel yang terlewat tetap tercatat.
"""
import datetime as dt
import logging
import threading
import time
from dataclasses import dataclass

log = logging.getLogger(__name__)

DAY_SHORT = ["Sen", "Sel", "Rab", "Kam", "Jum", "Sab", "Min"]
MAX_CATCHUP = dt.timedelta(hours=24)


# ---------------------------------------------------------------- utilitas waktu
def hm_to_min(s):
    h, m = str(s).split(":")
    return int(h) * 60 + int(m)


def parse_date(s):
    if not s:
        return None
    try:
        return dt.date.fromisoformat(str(s))
    except ValueError:
        return None


def day_allowed(mask, d):
    return bool(mask) and len(mask) == 7 and mask[d.weekday()] == "1"


def days_text(mask):
    if mask == "1111111":
        return "Setiap hari"
    if mask == "1111100":
        return "Sen–Jum"
    if mask == "1111110":
        return "Sen–Sab"
    names = [DAY_SHORT[i] for i, c in enumerate(mask or "") if c == "1"]
    return ", ".join(names) or "-"


def mode_text(mode, count=1, duration_min=1):
    if mode == "count":
        return f"Ulang {int(count)}x"
    if mode == "duration":
        dm = float(duration_min)
        return f"Ulang {dm:g} menit"
    return "1x"


# ---------------------------------------------------------------- aturan prioritas
@dataclass
class Occurrence:
    when: dt.datetime
    bell: dict
    profile: dict
    rank: int  # 0 = reguler, makin besar makin tinggi prioritasnya

    @property
    def key(self):
        return f"{self.when.date().isoformat()}|{self.bell['id']}|{self.when.strftime('%H:%M')}"


def profile_covers_date(p, d):
    if not p.get("enabled"):
        return False
    if p["kind"] == "regular":
        return True
    sd, ed = parse_date(p.get("start_date")), parse_date(p.get("end_date"))
    if sd and d < sd:
        return False
    if ed and d > ed:
        return False
    return True


def in_window(p, minute):
    st, et = p.get("start_time") or "", p.get("end_time") or ""
    start = hm_to_min(st) if st else 0
    end = hm_to_min(et) if et else 24 * 60 - 1
    return start <= minute <= end


def pick_regular(profiles, active_regular_id):
    regs = [p for p in profiles if p["kind"] == "regular" and p.get("enabled")]
    for p in regs:
        if p["id"] == active_regular_id:
            return p
    return regs[0] if regs else None


def events_for_date(profiles, d):
    evs = [p for p in profiles if p["kind"] == "event" and profile_covers_date(p, d)]
    # Urut dari prioritas terendah ke tertinggi; yang diproses terakhir "menang".
    return sorted(evs, key=lambda p: (int(p.get("priority") or 0), p.get("start_date") or "", p["id"]))


def resolve_day(d, profiles, bells_by_profile, active_regular_id):
    """Hasilkan daftar bel final untuk tanggal d setelah aturan prioritas diterapkan:
    - Mulai dari profil reguler aktif.
    - Setiap event yang berlaku di tanggal itu diproses dari prioritas terendah:
        override -> hapus bel yang sudah ada di dalam rentang jam event, lalu tambah bel event
        merge    -> tambah bel event saja
    - Jika dua bel jatuh di menit yang sama, bel dari prioritas lebih tinggi yang dipakai.
    """
    slots = {}

    def add(profile, rank):
        for b in bells_by_profile.get(profile["id"], []):
            if not b.get("enabled") or not day_allowed(b.get("days"), d):
                continue
            minute = hm_to_min(b["time"])
            when = dt.datetime.combine(d, dt.time(minute // 60, minute % 60))
            slots[minute] = Occurrence(when, b, profile, rank)

    reg = pick_regular(profiles, active_regular_id)
    if reg:
        add(reg, 0)
    for rank, ev in enumerate(events_for_date(profiles, d), start=1):
        if ev.get("mode", "override") == "override":
            for minute in [m for m in slots if in_window(ev, m)]:
                del slots[minute]
        add(ev, rank)
    return [slots[m] for m in sorted(slots)]


def active_profile_at(now, profiles, active_regular_id):
    """Profil yang sedang 'menguasai' saat ini, untuk ditampilkan di header."""
    minute = now.hour * 60 + now.minute
    live = [e for e in events_for_date(profiles, now.date()) if in_window(e, minute)]
    if live:
        return live[-1]
    return pick_regular(profiles, active_regular_id)


def validate(profiles, bells_by_profile, active_regular_id=None):
    """Kembalikan daftar peringatan (bentrok, data tidak lengkap, dll.)."""
    warns = []
    regs = [p for p in profiles if p["kind"] == "regular" and p.get("enabled")]
    if not regs:
        warns.append("Belum ada profil reguler yang aktif. Bel harian tidak akan berbunyi.")
    for p in profiles:
        bells = [b for b in bells_by_profile.get(p["id"], []) if b.get("enabled")]
        seen = {}
        for b in bells:
            for i, c in enumerate(b.get("days") or ""):
                if c != "1":
                    continue
                k = (b["time"], i)
                if k in seen:
                    warns.append(f"[{p['name']}] Bentrok: '{seen[k]}' dan '{b['name']}' sama-sama "
                                 f"jam {b['time']} hari {DAY_SHORT[i]}.")
                else:
                    seen[k] = b["name"]
            if not b.get("audio_id"):
                warns.append(f"[{p['name']}] Bel '{b['name']}' belum memilih file audio.")
            if p["kind"] == "event" and not in_window(p, hm_to_min(b["time"])):
                warns.append(f"[{p['name']}] Bel '{b['name']}' ({b['time']}) di luar rentang jam event.")
        if p["kind"] == "event":
            sd, ed = parse_date(p.get("start_date")), parse_date(p.get("end_date"))
            if not sd or not ed:
                warns.append(f"[{p['name']}] Tanggal mulai/selesai event belum lengkap.")
            elif ed < sd:
                warns.append(f"[{p['name']}] Tanggal selesai lebih awal dari tanggal mulai.")
            elif ed < dt.date.today() and p.get("enabled"):
                warns.append(f"[{p['name']}] Event sudah lewat (selesai {ed:%d-%m-%Y}).")
    evs = [p for p in profiles if p["kind"] == "event" and p.get("enabled")]
    for i, a in enumerate(evs):
        for b in evs[i + 1:]:
            sa, ea = parse_date(a.get("start_date")), parse_date(a.get("end_date"))
            sb, eb = parse_date(b.get("start_date")), parse_date(b.get("end_date"))
            if not (sa and ea and sb and eb):
                continue
            if sa <= eb and sb <= ea and int(a.get("priority") or 0) == int(b.get("priority") or 0):
                warns.append(f"Event '{a['name']}' dan '{b['name']}' tumpang tindih dengan prioritas "
                             f"sama ({a.get('priority')}). Ubah salah satu prioritas agar jelas mana yang menang.")
    return warns


# ---------------------------------------------------------------- mesin
class SchedulerEngine(threading.Thread):
    def __init__(self, db, player, ui_queue, now_fn=dt.datetime.now):
        super().__init__(daemon=True, name="scheduler")
        self.db = db
        self.player = player
        self.ui_queue = ui_queue
        self.now_fn = now_fn
        self._stop_evt = threading.Event()
        self._rev = -1
        self._cache = {}
        self._profiles = []
        self._bells = {}
        self._settings = {}
        self._power = []
        self.last_check = None
        self._last_persist = 0.0
        self.heartbeat = time.monotonic()
        self._lock = threading.RLock()

    # ---- data
    def _reload_if_needed(self):
        if self.db.revision == self._rev:
            return
        with self._lock:
            self._rev = self.db.revision
            self._profiles = self.db.list_profiles()
            self._bells = {}
            for b in self.db.list_bells():
                self._bells.setdefault(b["profile_id"], []).append(b)
            self._settings = self.db.get_settings()
            self._power = self.db.list_power_tasks()
            self._cache.clear()

    def occurrences_for(self, d):
        self._reload_if_needed()
        with self._lock:
            if d not in self._cache:
                if len(self._cache) > 10:
                    self._cache.clear()
                self._cache[d] = resolve_day(d, self._profiles, self._bells,
                                             self._settings.get("active_regular_id"))
            return self._cache[d]

    def next_occurrence(self, now):
        for i in range(8):
            d = now.date() + dt.timedelta(days=i)
            for o in self.occurrences_for(d):
                if o.when > now:
                    return o
        return None

    def has_bells(self):
        self._reload_if_needed()
        with self._lock:
            return any(b.get("enabled") for bells in self._bells.values() for b in bells)

    def active_profile(self, now):
        self._reload_if_needed()
        with self._lock:
            return active_profile_at(now, self._profiles, self._settings.get("active_regular_id"))

    # ---- loop
    def stop(self):
        self._stop_evt.set()

    def run(self):
        saved = self.db.get_meta("last_check")
        if saved:
            try:
                self.last_check = dt.datetime.fromisoformat(saved)
            except ValueError:
                self.last_check = None
        log.info("Penjadwal mulai. Cek terakhir: %s", self.last_check)
        while not self._stop_evt.is_set():
            try:
                self.tick(self.now_fn())
            except Exception:
                log.exception("Kesalahan di penjadwal (penjadwal tetap berjalan)")
            self.heartbeat = time.monotonic()
            # Bangun sedikit setelah pergantian detik berikutnya.
            self._stop_evt.wait(1.0 - (time.time() % 1.0) + 0.02)

    def tick(self, now):
        self._reload_if_needed()
        last = self.last_check or (now - dt.timedelta(seconds=1))
        if now < last - dt.timedelta(seconds=2):
            log.warning("Jam sistem mundur dari %s ke %s; jendela cek diatur ulang.", last, now)
            self.last_check = now
            return
        if now - last > MAX_CATCHUP:
            last = now - MAX_CATCHUP
        self._check_bells(last, now)
        self._check_power(last, now)
        self.last_check = now
        if time.monotonic() - self._last_persist > 15:
            self.db.set_meta("last_check", now.isoformat(timespec="seconds"))
            self._last_persist = time.monotonic()

    def _due(self, last, now, items_for_date):
        out = []
        d = last.date()
        while d <= now.date():
            for item in items_for_date(d):
                when = item[0]
                if last < when <= now:
                    out.append(item)
            d += dt.timedelta(days=1)
        return out

    def _check_bells(self, last, now):
        due = self._due(last, now, lambda d: [(o.when, o) for o in self.occurrences_for(d)])
        if not due:
            return
        grace = dt.timedelta(seconds=int(self._settings.get("grace_sec", 60)))
        playable = [o for _, o in due if now - o.when <= grace]
        to_play = playable[-1] if playable else None
        for _, o in due:
            if o is to_play:
                continue
            late = int((now - o.when).total_seconds())
            reason = "tertimpa bel berikutnya" if late <= grace.total_seconds() else \
                f"terlambat {late} dtk (PC mati/sleep/lag)"
            self.db.claim_fire(o.key, o.bell["name"], o.profile["name"],
                               mode_text(o.bell["play_mode"], o.bell["repeat_count"], o.bell["duration_min"]),
                               "terlewati", reason)
        if to_play:
            self._fire(to_play, now)

    def _fire(self, o, now):
        b = o.bell
        mt = mode_text(b["play_mode"], b["repeat_count"], b["duration_min"])
        if not self.db.claim_fire(o.key, b["name"], o.profile["name"], mt, "diputar"):
            return  # sudah pernah diputar
        path = self.db.audio_path(b.get("audio_file"))
        log.info("Bel: %s (%s) %s", b["name"], o.profile["name"], mt)
        from .audio import PlayRequest
        key = o.key

        def done(status, detail, key=key):
            self.db.finish_history(key, status, detail)

        self.player.play(PlayRequest(
            title=b["name"], path=path, mode=b["play_mode"], count=int(b["repeat_count"] or 1),
            gap_sec=float(b["gap_sec"] or 0), duration_min=float(b["duration_min"] or 1),
            volume=int(b["volume"] or 100), profile=o.profile["name"], on_done=done))

    def _check_power(self, last, now):
        def items(d):
            out = []
            for t in self._power:
                if t.get("enabled") and day_allowed(t["days"], d):
                    m = hm_to_min(t["time"])
                    out.append((dt.datetime.combine(d, dt.time(m // 60, m % 60)), t))
            return out

        for when, t in self._due(last, now, items):
            key = f"power|{when:%Y-%m-%d|%H:%M}|{t['id']}"
            if now - when > dt.timedelta(seconds=90):
                self.db.claim_fire(key, f"Daya: {t['action']}", "Auto-OFF", "", "terlewati",
                                   "PC tidak menyala saat jadwal")
                continue
            if self.db.claim_fire(key, f"Daya: {t['action']}", "Auto-OFF", "", "dijadwalkan"):
                self.ui_queue.put(("power", dict(t)))
