"""Tema warna, nama hari/bulan Indonesia, dan pemilihan font."""
import tkinter.font as tkfont

THEMES = {
    "Biru Malam": dict(bg="#0B1426", panel="#14233F", fg="#F4F7FB", muted="#93A6C6",
                       accent="#FFC83D", ok="#3DDC97", alert="#FF4D57"),
    "Hijau Sekolah": dict(bg="#0C2A1E", panel="#15402D", fg="#F1FBF5", muted="#9CC9B2",
                          accent="#FFD84D", ok="#6CF0A8", alert="#FF5A5F"),
    "Hitam Kontras Tinggi": dict(bg="#000000", panel="#161616", fg="#FFFFFF", muted="#C8C8C8",
                                 accent="#FFF200", ok="#00FF88", alert="#FF3B30"),
    "Merah Putih": dict(bg="#7A0E14", panel="#9A1A21", fg="#FFFFFF", muted="#F5CACD",
                        accent="#FFFFFF", ok="#B8FFCF", alert="#FFE14D"),
    "Terang": dict(bg="#F3F5F9", panel="#FFFFFF", fg="#0F172A", muted="#556074",
                   accent="#1746C9", ok="#0E8A4F", alert="#D11A2A"),
}

HARI = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]
BULAN = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus",
         "September", "Oktober", "November", "Desember"]


def theme(name):
    return THEMES.get(name) or THEMES["Biru Malam"]


def format_date(d, fmt="long"):
    if fmt == "short":
        return f"{HARI[d.weekday()][:3]}, {d:%d/%m/%Y}"
    return f"{HARI[d.weekday()]}, {d.day} {BULAN[d.month - 1]} {d.year}"


def pick_family(root, candidates, fallback="TkDefaultFont"):
    available = {f.lower() for f in tkfont.families(root)}
    for c in candidates:
        if c.lower() in available:
            return c
    return fallback


UI_FAMILY = ("Segoe UI", "Arial", "Helvetica", "DejaVu Sans")
MONO_FAMILY = ("Consolas", "Cascadia Mono", "Lucida Console", "Courier New", "DejaVu Sans Mono")
