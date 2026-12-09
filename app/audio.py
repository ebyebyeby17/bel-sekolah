"""Pemutar bel. Di Windows memakai MCI (winmm.dll) bawaan Windows: bisa MP3 & WAV
tanpa pustaka tambahan dan sangat hemat memori.

Semua perintah audio dijalankan di SATU thread khusus (BellPlayer), sehingga
tampilan tidak pernah tersendat dan perintah MCI selalu dari thread yang sama.
"""
import ctypes
import logging
import os
import queue
import threading
import time
from dataclasses import dataclass, field
from typing import Callable, Optional

from . import config, volume
from .scheduler import mode_text

log = logging.getLogger(__name__)


@dataclass
class PlayRequest:
    title: str
    path: str
    mode: str = "once"          # once | count | duration
    count: int = 1
    gap_sec: float = 2.0
    duration_min: float = 1.0
    volume: int = 100           # volume file (0-100), terpisah dari volume master
    profile: str = ""
    source: str = "jadwal"      # jadwal | tes | manual
    on_done: Optional[Callable] = field(default=None, repr=False)


class _MciBackend:
    ALIAS = "belsekolah"

    def __init__(self):
        self._send = ctypes.windll.winmm.mciSendStringW
        self._err = ctypes.windll.winmm.mciGetErrorStringW
        self.opened = False

    def _cmd(self, cmd):
        buf = ctypes.create_unicode_buffer(256)
        rc = self._send(cmd, buf, 255, None)
        return rc, buf.value

    def _error(self, rc):
        buf = ctypes.create_unicode_buffer(256)
        self._err(rc, buf, 255)
        return buf.value or f"kode MCI {rc}"

    def open(self, path):
        self.close()
        rc = 0
        for cmd in (f'open "{path}" type mpegvideo alias {self.ALIAS}',
                    f'open "{path}" alias {self.ALIAS}'):
            rc, _ = self._cmd(cmd)
            if rc == 0:
                self.opened = True
                return True, ""
        return False, self._error(rc)

    def set_volume(self, pct):
        self._cmd(f"setaudio {self.ALIAS} volume to {int(max(0, min(100, pct)) * 10)}")

    def play(self):
        rc, _ = self._cmd(f"play {self.ALIAS} from 0")
        return rc == 0

    def is_playing(self):
        rc, v = self._cmd(f"status {self.ALIAS} mode")
        return rc == 0 and v.strip().lower() == "playing"

    def stop(self):
        if self.opened:
            self._cmd(f"stop {self.ALIAS}")

    def close(self):
        if self.opened:
            self._cmd(f"close {self.ALIAS}")
            self.opened = False


class _NullBackend:
    """Pengganti untuk non-Windows (pengembangan/tes): pura-pura memutar 2 detik."""

    def __init__(self):
        self._until = 0

    def open(self, path):
        return (os.path.exists(path), "" if os.path.exists(path) else "file tidak ditemukan")

    def set_volume(self, pct):
        pass

    def play(self):
        self._until = time.monotonic() + 2
        return True

    def is_playing(self):
        return time.monotonic() < self._until

    def stop(self):
        self._until = 0

    def close(self):
        self._until = 0


class BellPlayer(threading.Thread):
    def __init__(self, db):
        super().__init__(daemon=True, name="audio")
        self.db = db
        self._q = queue.Queue()
        self._interrupt = threading.Event()
        self._quit = threading.Event()
        self._state_lock = threading.Lock()
        self._state = None
        self.backend_name = "-"

    # ---- API untuk thread lain
    def play(self, req: PlayRequest):
        """Bel baru selalu menggantikan bel yang sedang berbunyi."""
        self._interrupt.set()
        self._q.put(req)

    def stop(self):
        """Tombol darurat: hentikan bel yang sedang berbunyi & batalkan antrean."""
        try:
            while True:
                self._q.get_nowait()
        except queue.Empty:
            pass
        self._interrupt.set()

    def shutdown(self):
        self._quit.set()
        self.stop()
        self._q.put(None)

    @property
    def state(self):
        with self._state_lock:
            return dict(self._state) if self._state else None

    def _set_state(self, **kw):
        with self._state_lock:
            if kw.get("clear"):
                self._state = None
            else:
                self._state = {**(self._state or {}), **kw}

    # ---- thread audio
    def run(self):
        if config.IS_WINDOWS:
            ctypes.windll.ole32.CoInitializeEx(None, 0x2)
            backend = _MciBackend()
            self.backend_name = "Windows MCI (winmm)"
        else:
            backend = _NullBackend()
            self.backend_name = "Simulasi (bukan Windows)"
        while not self._quit.is_set():
            try:
                req = self._q.get(timeout=0.5)
            except queue.Empty:
                continue
            if req is None:
                break
            self._interrupt.clear()
            try:
                status, detail = self._execute(backend, req)
            except Exception as e:
                log.exception("Gagal memutar bel")
                status, detail = "gagal", str(e)
            finally:
                backend.close()
                self._set_state(clear=True)
            log.info("Bel '%s' selesai: %s %s", req.title, status, detail)
            if req.on_done:
                try:
                    req.on_done(status, detail)
                except Exception:
                    log.exception("on_done gagal")

    def _wait(self, seconds, deadline=None):
        """Tunggu sambil tetap bisa dihentikan. True = dihentikan."""
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            if self._interrupt.is_set():
                return True
            if deadline and time.monotonic() >= deadline:
                return False
            time.sleep(0.1)
        return False

    def _execute(self, backend, req: PlayRequest):
        if not req.path or not os.path.exists(req.path):
            return "gagal", "file audio tidak ditemukan"
        ok, err = backend.open(req.path)
        if not ok:
            return "gagal", f"tidak bisa membuka audio: {err}"
        backend.set_volume(req.volume)

        settings = self.db.get_settings()
        before = None
        if settings.get("volume_guard"):
            before = volume.ensure_audible(int(settings.get("volume_min", 80)))

        mode_label = mode_text(req.mode, req.count, req.duration_min)
        deadline = time.monotonic() + req.duration_min * 60 if req.mode == "duration" else None
        total = req.count if req.mode == "count" else (1 if req.mode == "once" else None)
        self._set_state(title=req.title, mode=mode_label, profile=req.profile, source=req.source,
                        iteration=0, total=total, deadline=deadline, started=time.monotonic())
        gap = max(0.2, float(req.gap_sec))
        i = 0
        try:
            while True:
                i += 1
                self._set_state(iteration=i)
                if not backend.play():
                    return "gagal", "perintah play ditolak Windows"
                t0 = time.monotonic()
                # beri waktu sebentar sampai status menjadi 'playing'
                while backend.is_playing() or time.monotonic() - t0 < 0.4:
                    if self._interrupt.is_set():
                        backend.stop()
                        return "dihentikan", f"dihentikan pada putaran ke-{i}"
                    if deadline and time.monotonic() >= deadline:
                        backend.stop()
                        return "berhasil", f"durasi {req.duration_min:g} menit tercapai"
                    time.sleep(0.1)
                if req.mode == "once":
                    break
                if req.mode == "count" and i >= req.count:
                    break
                if deadline and time.monotonic() >= deadline:
                    break
                if self._wait(gap, deadline):
                    return "dihentikan", f"dihentikan setelah putaran ke-{i}"
                if deadline and time.monotonic() >= deadline:
                    break
            return "berhasil", f"{i} putaran"
        finally:
            backend.stop()
            if before and settings.get("volume_restore"):
                volume.restore(before)
