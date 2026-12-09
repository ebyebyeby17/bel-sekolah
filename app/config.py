"""Lokasi file, versi, dan pengaturan bawaan aplikasi."""
import os
import sys

APP_NAME = "Bel Sekolah Otomatis"
APP_ID = "BelSekolahOtomatis"
VERSION = "1.1.0"
IS_WINDOWS = sys.platform.startswith("win")


def _base_dir():
    # Saat dibundel PyInstaller, folder kerja = folder tempat .exe berada.
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


BASE_DIR = _base_dir()
# Aset bawaan (suara contoh) ikut dibundel; PyInstaller menaruhnya di _MEIPASS.
RESOURCE_DIR = getattr(sys, "_MEIPASS", BASE_DIR)


def _data_dir():
    """Data disimpan di folder 'data' di samping aplikasi (portabel).
    Jika folder itu tidak bisa ditulis (mis. di Program Files), pakai %LOCALAPPDATA%."""
    candidate = os.path.join(BASE_DIR, "data")
    try:
        os.makedirs(candidate, exist_ok=True)
        probe = os.path.join(candidate, ".tulis_tes")
        with open(probe, "w") as f:
            f.write("ok")
        os.remove(probe)
        return candidate
    except OSError:
        root = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
        fallback = os.path.join(root, APP_ID)
        os.makedirs(fallback, exist_ok=True)
        return fallback


DATA_DIR = _data_dir()
SOUNDS_DIR = os.path.join(DATA_DIR, "sounds")
DB_PATH = os.path.join(DATA_DIR, "belsekolah.db")
LOG_PATH = os.path.join(DATA_DIR, "app.log")
LOGO_PATH = os.path.join(DATA_DIR, "logo.png")
DEFAULT_SOUNDS_DIR = os.path.join(RESOURCE_DIR, "assets", "sounds")
os.makedirs(SOUNDS_DIR, exist_ok=True)

DEFAULT_SETTINGS = {
    # Tampilan
    "school_name": "SMP Negeri 8 Jakarta",
    "school_subtitle": "",
    "logo_file": "",              # "" = logo bawaan, "custom" = data/logo.png, "none" = tanpa logo
    "theme_mode": "light",        # light | dark | system
    "color_preset": "Indigo",
    "animations": True,           # animasi kartu flip & indikator suara
    "date_format": "long",        # long = "Rabu, 9 Desember 2026", short = "Rab, 09/12/2026"
    "show_seconds": True,
    # Perilaku layar & sistem
    "fullscreen": True,
    "kiosk_mode": True,           # selalu di atas jendela lain
    "autostart": False,
    "keep_awake": True,           # cegah PC/monitor tidur selama aplikasi jalan
    "pin_hash": "",
    # Audio
    "volume_guard": True,         # auto-unmute + naikkan volume saat bel
    "volume_min": 80,
    "volume_restore": True,       # kembalikan volume semula setelah bel selesai
    # Penjadwal
    "grace_sec": 60,              # toleransi keterlambatan (detik) sebelum bel dianggap terlewat
    "active_regular_id": 0,
    # Daya
    "wake_time": "06:30",
    "wake_days": "1111110",
}
