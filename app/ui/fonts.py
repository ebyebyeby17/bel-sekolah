"""Huruf Barlow (lisensi OFL, ikut dibundel).

Alasan pilihan (antislop R-06): Barlow adalah grotesk bergaya rambu (DIN) dengan angka yang tegas
dan terbaca dari jauh, cocok untuk papan informasi di lorong sekolah. Dibundel agar tampilan sama
di Windows 7 sampai 11, tanpa bergantung pada huruf yang terpasang di komputer.
"""
import ctypes
import os

from .. import config

FONT_DIR = os.path.join(config.RESOURCE_DIR, "assets", "fonts")
FILES = {"regular": "Barlow-Regular.ttf", "medium": "Barlow-Medium.ttf",
         "semibold": "Barlow-SemiBold.ttf", "bold": "Barlow-Bold.ttf"}
# Nama keluarga huruf menurut Windows (GDI) untuk tiap berkas.
TK_FAMILY = {"regular": ("Barlow", "normal"), "medium": ("Barlow Medium", "normal"),
             "semibold": ("Barlow SemiBold", "normal"), "bold": ("Barlow", "bold")}

_pil_cache = {}


def register_private_fonts():
    """Daftarkan Barlow khusus untuk proses ini (tidak dipasang ke sistem). Panggil sebelum Tk dibuat."""
    if not config.IS_WINDOWS:
        return
    for fn in FILES.values():
        path = os.path.join(FONT_DIR, fn)
        if os.path.exists(path):
            ctypes.windll.gdi32.AddFontResourceExW(path, 0x10, None)  # FR_PRIVATE


def pil(role, px):
    from PIL import ImageFont
    px = max(6, int(px))
    key = (role, px)
    if key not in _pil_cache:
        try:
            _pil_cache[key] = ImageFont.truetype(os.path.join(FONT_DIR, FILES[role]), px)
        except OSError:
            _pil_cache[key] = ImageFont.load_default(px)
    return _pil_cache[key]


def tk(role, px):
    fam, weight = TK_FAMILY[role]
    return (fam, -max(6, int(px)), weight)


def width(role, px, text):
    return pil(role, px).getlength(text)


def fit(role, px, text, max_w, min_px=10):
    """Kecilkan ukuran huruf sampai teks muat di max_w (untuk nama sekolah/bel yang panjang)."""
    px = int(px)
    while px > min_px and width(role, px, text) > max_w:
        px -= 2
    return px


def ellipsize(role, px, text, max_w):
    if width(role, px, text) <= max_w:
        return text
    while text and width(role, px, text + "...") > max_w:
        text = text[:-1]
    return text.rstrip() + "..."
