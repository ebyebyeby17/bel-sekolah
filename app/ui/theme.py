"""Palet warna (terang & gelap), nama hari/bulan Indonesia, dan pengecekan kontras WCAG.

Alasan palet (antislop R-31):
- Warna identitas bawaan "Indigo" diambil dari logo SMP Negeri 8 Jakarta, jadi layar terasa milik sekolah.
- Merah dipakai HANYA saat bel berbunyi (satu aksen di momen terpenting, juga warna merah di logo).
- Latar abu-abu dingin + kartu putih meniru jam flip fisik: kartu adalah satu-satunya benda yang "terangkat".
- Semua pasangan teks/latar lolos WCAG AA (lihat tests/test_theme.py).
"""
from .. import config

# Warna identitas. "ink" = warna angka & teks utama di mode terang.
# "brand" = penanda fokus/aksen kecil di mode terang, "brand_dark" = versi terangnya untuk mode gelap.
PRESETS = {
    "Indigo": dict(ink="#221A4D", brand="#2A1A6E", brand_dark="#8F86E8"),
    "Hijau": dict(ink="#0F3324", brand="#1C5A3E", brand_dark="#6FCF9F"),
    "Biru": dict(ink="#0E2A4F", brand="#174A8B", brand_dark="#7DB0F0"),
    "Marun": dict(ink="#3D0F17", brand="#7A1F2B", brand_dark="#F08C98"),
    "Netral": dict(ink="#1E1F24", brand="#3A3D47", brand_dark="#B5B8C4"),
}
DEFAULT_PRESET = "Indigo"
MODE_LABEL = {"light": "Terang", "dark": "Gelap", "system": "Ikuti Windows"}

HARI = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]
BULAN = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus",
         "September", "Oktober", "November", "Desember"]


def system_mode():
    """Baca pilihan tema aplikasi di Windows (AppsUseLightTheme). Default terang."""
    if not config.IS_WINDOWS:
        return "light"
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as k:
            value, _ = winreg.QueryValueEx(k, "AppsUseLightTheme")
            return "light" if value else "dark"
    except OSError:
        return "light"


def resolve_mode(setting):
    return system_mode() if setting == "system" else ("dark" if setting == "dark" else "light")


def palette(preset_name, mode):
    p = PRESETS.get(preset_name) or PRESETS[DEFAULT_PRESET]
    if mode == "dark":
        return dict(mode="dark", bg="#0F0F16", surface="#1B1A26", surface_hover="#262536",
                    ink="#F2F1F7", muted="#A6A5B8", brand=p["brand_dark"], split="#0F0F16",
                    alert="#C21F33", on_alert="#FFFFFF", on_alert_muted="#FFE3E6",
                    alert_text="#FF8A93", card_shadow=False,
                    # token untuk jendela pengaturan
                    field="#24233A", field_hover="#2E2D46", line="#33324A", control_off="#77768F",
                    on_brand="#0F0F16", ok_text="#6FCF9F", seg_track="#24233A", seg_on="#3B3A55")
    return dict(mode="light", bg="#EDEEF2", surface="#FFFFFF", surface_hover="#E2E4EC",
                ink=p["ink"], muted="#575A6B", brand=p["brand"], split="#EDEEF2",
                alert="#C8102E", on_alert="#FFFFFF", on_alert_muted="#FFE3E6",
                alert_text="#C8102E", card_shadow=True,
                field="#F3F4F7", field_hover="#E7E9EF", line="#DFE1E8", control_off="#878B9D",
                on_brand="#FFFFFF", ok_text="#1B7A48", seg_track="#E4E6EC", seg_on="#FFFFFF")


def mix(a, b, t):
    """Campur dua warna hex; t=0 -> a, t=1 -> b."""
    ra, rb = hex_rgb(a), hex_rgb(b)
    return "#%02X%02X%02X" % tuple(int(x + (y - x) * t) for x, y in zip(ra, rb))


def format_date(d, fmt="long"):
    if fmt == "short":
        return f"{HARI[d.weekday()][:3]}, {d:%d/%m/%Y}"
    return f"{HARI[d.weekday()]}, {d.day} {BULAN[d.month - 1]} {d.year}"


def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def contrast(fg, bg):
    def lum(c):
        out = []
        for v in hex_rgb(c):
            v /= 255
            out.append(v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4)
        return 0.2126 * out[0] + 0.7152 * out[1] + 0.0722 * out[2]
    a, b = sorted((lum(fg), lum(bg)), reverse=True)
    return (a + 0.05) / (b + 0.05)


def pick_family(root, candidates, fallback="TkDefaultFont"):
    import tkinter.font as tkfont
    available = {f.lower() for f in tkfont.families(root)}
    for c in candidates:
        if c.lower() in available:
            return c
    return fallback
