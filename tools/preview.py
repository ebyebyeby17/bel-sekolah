"""Pratinjau layar utama tanpa Windows/Tk:  python tools/preview.py  -> folder preview/"""
import datetime as dt
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app.ui import layout  # noqa: E402
from app.ui.graphics import FlipCards  # noqa: E402
from app.ui.render import render_pil  # noqa: E402
from app.ui.theme import format_date, palette  # noqa: E402

DEFAULT_LOGO = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "logo_default.png")
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "preview")
NOW = dt.datetime(2026, 12, 9, 18, 9, 24)


def base(**kw):
    st = dict(now=NOW, school_name="SMP Negeri 8 Jakarta", subtitle="Jl. Taman Bukit Duri, Tebet, Jakarta Selatan",
              logo=DEFAULT_LOGO, logo_mtime=0, date_text=format_date(NOW), show_seconds=True,
              profile_kind="regular", profile_name="Jadwal Reguler", volume=(44, False), guard=True, vol_min=80,
              next=dict(name="Bel Masuk", when=dt.datetime(2026, 12, 10, 7, 0), profile="Jadwal Reguler"),
              has_bells=True, version="Bel Sekolah Otomatis v1.1.0")
    st.update(kw)
    return st


CASES = {
    "1_terang_berikutnya": (base(), "light", 1920, 1080),
    "2_gelap_berbunyi": (base(playing=dict(title="Masuk Setelah Istirahat", mode="Ulang 3x", iteration=2, total=3,
                                           source="jadwal"), profile_kind="event",
                              profile_name="Ujian Akhir Semester", volume=(80, False), focus="stop"),
                         "dark", 1920, 1080),
    "3_gelap_hitungmundur": (base(next=dict(name="Istirahat", when=dt.datetime(2026, 12, 9, 18, 21, 0),
                                            profile="Jadwal Reguler"), volume=(0, True), focus="menu"),
                             "dark", 1920, 1080),
    "4_terang_kosong_4x3": (base(next=None, has_bells=False, profile_name=None, show_seconds=False,
                                 subtitle="", error_text="Bel \"Pulang\" pukul 13:00 gagal: file audio tidak ditemukan. Cek tab Audio."),
                            "light", 1024, 768),
    "5_terang_berbunyi_1366": (base(playing=dict(title="Pulang", mode="Ulang 1 menit", iteration=3, total=None,
                                                 remaining=34, source="jadwal")), "light", 1366, 768),
}

if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for name, (st, mode, W, H) in CASES.items():
        pal = palette("Indigo", mode)
        ops, controls, _ = layout.build(st, W, H, pal, FlipCards())
        render_pil(ops, W, H, pal["bg"]).save(os.path.join(OUT, name + ".png"))
        print("ok", name)
