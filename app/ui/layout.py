"""Komposisi layar utama sebagai daftar gambar ("display list").

Fungsi build() murni: menerima keadaan + ukuran layar, mengembalikan daftar elemen beserta posisinya.
Daftar yang sama digambar oleh kanvas Tk (aplikasi) maupun Pillow (pratinjau & tes), sehingga
tampilan bisa diperiksa tanpa membuka Windows.

Komposisi (alasan, antislop R-31):
- Grid desain 1500 x 1080, diskalakan proporsional ke layar apa pun (16:9, 16:10, 4:3).
- Satu titik fokus: kartu jam flip, elemen terbesar di tengah.
- Identitas sekolah (logo + nama) berdampingan di atas, tidak bersaing dengan jam.
- Panel bel selebar deretan kartu sehingga tepi kiri/kanannya segaris dengan kartu.
- Garis engsel kartu diulang sebagai pembatas kolom di panel bel (motif identitas).
"""
import math

from . import fonts, graphics
from .theme import BULAN, HARI

DESIGN_W, DESIGN_H = 1500, 1080


def _countdown(now, when):
    secs = int((when - now).total_seconds())
    days = (when.date() - now.date()).days
    if days == 0:
        if secs < 3600:
            m, s = divmod(max(0, secs), 60)
            return f"{m:02d}:{s:02d}", "menit lagi"
        h, rem = divmod(secs, 3600)
        return f"{h} jam {rem // 60} mnt", "lagi"
    if days == 1:
        return "Besok", f"pukul {when:%H:%M}"
    return HARI[when.weekday()], f"pukul {when:%H:%M}"


def build(st, W, H, pal, flip):
    s = min(W / DESIGN_W, H / DESIGN_H)
    oy = (H - DESIGN_H * s) / 2
    cx = W / 2
    M = 48 * s
    ops, controls = [], {}
    animating = False

    def Y(v):
        return oy + v * s

    def P(v, floor=13):
        """Ukuran huruf proporsional, tapi tidak pernah di bawah batas terbaca."""
        return max(floor, v * s)

    def text(key, x, y, t, role, px, color, anchor="w"):
        ops.append(("text", key, x, y, t, role, int(px), color, anchor))

    def img(key, x, y, im, anchor="nw"):
        ops.append(("img", key, x, y, im, anchor))

    def button(name, x, y, w, h, r, fill, on, hover_fill=None):
        f = hover_fill if (st.get("hover") == name and hover_fill) else fill
        img(f"{name}_bg", x, y, graphics.rrect(int(w), int(h), int(r), f, on))
        controls[name] = (x, y, x + w, y + h)

    def focus_ring(name, color):
        if st.get("focus") != name or name not in controls:
            return
        x0, y0, x1, y1 = controls[name]
        g = 6 * s
        w, h = int(x1 - x0 + 2 * g), int(y1 - y0 + 2 * g)
        img("focus", x0 - g, y0 - g, graphics.rrect(w, h, int(20 * s), None, None, color, max(2, int(3 * s))))

    # ------------------------------------------------ baris atas
    bs = 64 * s
    ty = Y(40)
    button("menu", M, ty, bs, bs, 16 * s, pal["surface"], pal["bg"], pal["surface_hover"])
    img("menu_icon", M + bs / 2, ty + bs / 2, graphics.icon("menu", int(34 * s), pal["ink"],
        pal["surface_hover"] if st.get("hover") == "menu" else pal["surface"]), "center")

    def chip(key, x, label, value, value_color, align="left"):
        lpx, vpx = P(15), P(22, 16)
        w = max(fonts.width("medium", lpx, label), fonts.width("semibold", vpx, value)) + 40 * s
        x0 = x if align == "left" else x - w
        img(f"{key}_bg", x0, ty, graphics.rrect(int(w), int(bs), int(16 * s), pal["surface"], pal["bg"]))
        text(f"{key}_l", x0 + 20 * s, ty + bs * 0.32, label, "medium", lpx, pal["muted"])
        text(f"{key}_v", x0 + 20 * s, ty + bs * 0.66, value, "semibold", vpx, value_color)
        return w

    if st.get("profile_name"):
        chip("profile", M + bs + 12 * s, "Event aktif" if st.get("profile_kind") == "event" else "Jadwal aktif",
             st["profile_name"], pal["ink"])
    else:
        chip("profile", M + bs + 12 * s, "Jadwal aktif", "Belum ada", pal["alert_text"])

    tx = W - M - bs
    button("theme", tx, ty, bs, bs, 16 * s, pal["surface"], pal["bg"], pal["surface_hover"])
    img("theme_icon", tx + bs / 2, ty + bs / 2, graphics.icon(
        "moon" if pal["mode"] == "light" else "sun", int(30 * s), pal["ink"],
        pal["surface_hover"] if st.get("hover") == "theme" else pal["surface"]), "center")
    level, muted = st.get("volume", (None, None))
    if level is None:
        vlabel, vval, vcol = "Audio", "Tidak terdeteksi", pal["muted"]
    elif muted:
        vlabel = "Audio (dinyalakan saat bel)" if st.get("guard") else "Audio"
        vval, vcol = "Dibisukan", pal["alert_text"]
    else:
        low = st.get("guard") and level < st.get("vol_min", 80)
        vlabel = f"Volume (naik ke {st.get('vol_min', 80)}% saat bel)" if low else "Volume"
        vval, vcol = f"{level}%", pal["ink"]
    chip("volume", tx - 12 * s, vlabel, vval, vcol, align="right")

    # ------------------------------------------------ identitas sekolah
    logo_im = None
    if st.get("logo"):
        try:
            logo_im = graphics.scaled_logo(st["logo"], st.get("logo_mtime", 0), int(128 * s))
        except OSError:
            logo_im = None
    name, sub = st.get("school_name") or "", st.get("subtitle") or ""
    lh = 128 * s
    lw = logo_im.width if logo_im else 0
    logo = logo_im
    gap = 28 * s if logo else 0
    max_text = 1180 * s - lw - gap
    npx = fonts.fit("semibold", 46 * s, name, max_text)
    spx = 24 * s
    sub = fonts.ellipsize("regular", spx, sub, max_text) if sub else ""
    tw = max(fonts.width("semibold", npx, name), fonts.width("regular", spx, sub) if sub else 0)
    x0 = cx - (lw + gap + tw) / 2
    ly = Y(128)
    if logo:
        img("logo", x0, ly, logo)
    mid = ly + lh / 2
    if sub:
        text("name", x0 + lw + gap, mid - 17 * s, name, "semibold", npx, pal["ink"])
        text("sub", x0 + lw + gap, mid + 24 * s, sub, "regular", spx, pal["muted"])
    else:
        text("name", x0 + lw + gap, mid, name, "semibold", npx, pal["ink"])

    # ------------------------------------------------ tanggal + kartu flip (titik fokus)
    now = st["now"]
    values = [f"{now:%H}", f"{now:%M}"] + ([f"{now:%S}"] if st.get("show_seconds", True) else [])
    n = len(values)
    cw, cg = (400, 40) if n == 3 else (470, 48)
    ch = 340
    total = (n * cw + (n - 1) * cg) * s
    cx0 = cx - total / 2
    cy0 = Y(376)
    pad = flip.pad(int(ch * s))
    for i, v in enumerate(values):
        im, anim = flip.frame(f"card{i}", v, int(cw * s), int(ch * s), pal)
        animating |= anim
        img(f"card{i}", cx0 + i * (cw + cg) * s - pad, cy0 - pad, im)
    # tanggal digambar setelah kartu agar tidak tertutup bayangan kartu
    text("date", cx, Y(330), st["date_text"], "regular", 38 * s, pal["ink"], "center")

    # ------------------------------------------------ panel bel
    px0, py0, pw, ph = cx0, Y(772), total, 168 * s
    playing = st.get("playing")
    pbg = pal["alert"] if playing else pal["surface"]
    img("panel", px0, py0, graphics.rrect(int(pw), int(ph), int(24 * s), pbg, pal["bg"]))
    lx = px0 + 40 * s
    right_w = 360 * s
    left_max = pw - 80 * s - (right_w if (playing or st.get("next")) else 0)

    def left_block(label, title, meta, c_label, c_title, c_meta, x=lx, max_w=left_max):
        tpx = fonts.fit("semibold", 50 * s, title, max_w)
        text("p_label", x, py0 + 42 * s, label, "medium", P(22, 15), c_label)
        text("p_title", x, py0 + 86 * s, title, "semibold", tpx, c_title)
        text("p_meta", x, py0 + 130 * s, fonts.ellipsize("regular", P(24, 15), meta, max_w), "regular", P(24, 15), c_meta)

    def hinge(color):
        hx = px0 + pw - right_w
        ops.append(("rect", "p_hinge", hx, py0 + 28 * s, hx + max(2, 3 * s), py0 + ph - 28 * s, color))
        return hx

    if playing:
        # equalizer: hanya bergerak selama bel benar-benar berbunyi (penanda status, bukan hiasan)
        phase = st.get("phase", 0.0)
        bx, bw_, bg_ = lx, 9 * s, 6 * s
        base_y, max_h = py0 + ph / 2 + 26 * s, 52 * s
        for i in range(4):
            hgt = max_h * (0.3 + 0.7 * abs(math.sin(phase + i * 1.1))) if st.get("motion", True) else max_h * 0.6
            x = bx + i * (bw_ + bg_)
            ops.append(("rect", f"eq{i}", x, base_y - hgt, x + bw_, base_y, pal["on_alert"]))
        animating = True
        tx0 = bx + 4 * (bw_ + bg_) + 22 * s
        parts = [playing.get("mode", "")]
        if playing.get("total"):
            parts.append(f"putaran {playing.get('iteration', 1)} dari {playing['total']}")
        if playing.get("remaining") is not None:
            r = int(playing["remaining"])
            parts.append(f"sisa {r // 60:02d}:{r % 60:02d}")
        left_block("Tes bunyi" if playing.get("source") == "tes" else "Sedang berbunyi",
                   playing.get("title", ""), "  ·  ".join(p for p in parts if p),
                   pal["on_alert_muted"], pal["on_alert"], pal["on_alert_muted"], x=tx0,
                   max_w=left_max - (tx0 - lx))
        hx = hinge(pal["on_alert_muted"])
        sw_, sh_ = 250 * s, 68 * s
        sx, sy = hx + (right_w - sw_) / 2, py0 + (ph - sh_) / 2
        hover = st.get("hover") == "stop"
        button("stop", sx, sy, sw_, sh_, 16 * s, "#FFE3E6" if hover else "#FFFFFF", pal["alert"])
        text("stop_t", sx + sw_ / 2, sy + sh_ / 2, "Hentikan bel", "semibold", 26 * s, "#B3142A", "center")
        focus_ring("stop", pal["on_alert"])
    elif st.get("next"):
        nx = st["next"]
        when = nx["when"]
        meta = (f"Pukul {when:%H:%M}" if when.date() == now.date()
                else f"{HARI[when.weekday()]}, {when.day} {BULAN[when.month - 1]}")
        left_block("Bel berikutnya", nx["name"], f"{meta}  ·  {nx['profile']}",
                   pal["muted"], pal["ink"], pal["muted"])
        hx = hinge(pal["split"])
        value, label = _countdown(now, when)
        rc = hx + right_w / 2
        vpx = fonts.fit("semibold", 46 * s, value, right_w - 40 * s)
        text("p_cd", rc, py0 + 74 * s, value, "semibold", vpx, pal["ink"], "center")
        text("p_cdl", rc, py0 + 120 * s, label, "medium", P(22, 15), pal["muted"], "center")
    elif st.get("has_bells"):
        left_block("Tidak ada bel dalam 7 hari ke depan", "Standby",
                   "Periksa jadwal dan event lewat menu di pojok kiri atas", pal["muted"], pal["ink"], pal["muted"])
    else:
        left_block("Belum ada jadwal bel", "Tambahkan bel pertama",
                   "Ketuk menu di pojok kiri atas, lalu buka tab Jadwal & Event",
                   pal["muted"], pal["ink"], pal["muted"])

    # ------------------------------------------------ peringatan & kaki
    if st.get("error_text"):
        text("error", cx, Y(984), fonts.ellipsize("medium", P(22, 15), st["error_text"], total),
             "medium", P(22, 15), pal["alert_text"], "center")
    fy = Y(1040)
    text("hint", M, fy, "Ketuk menu atau tekan Ctrl+Shift+S untuk pengaturan.  Tab untuk berpindah tombol.",
         "regular", P(18), pal["muted"])
    text("ver", W - M, fy, st.get("version", ""), "regular", P(18), pal["muted"], "e")

    focus_ring("menu", pal["brand"])
    focus_ring("theme", pal["brand"])
    return ops, controls, animating
