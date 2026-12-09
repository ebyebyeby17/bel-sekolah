"""Gambar bentuk halus (anti-alias) dengan Pillow: kotak bersudut bulat, ikon, dan kartu flip.

Kanvas Tk di Windows tidak menghaluskan tepi bentuk, jadi semua bentuk melengkung dibuat sebagai
gambar Pillow (digambar 2x lalu diperkecil) dan disimpan di cache agar hemat CPU.
"""
import math
import time
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFilter

from . import fonts
from .theme import hex_rgb

SS = 2  # supersampling


def _rgba(hex_color, a=255):
    return hex_rgb(hex_color) + (a,)


@lru_cache(maxsize=256)
def rrect(w, h, r, fill, on=None, outline=None, outline_w=0):
    """Kotak bersudut bulat. on=None -> latar transparan (RGBA)."""
    w, h = max(1, int(w)), max(1, int(h))
    big = Image.new("RGBA", (w * SS, h * SS), _rgba(on) if on else (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    box = (0, 0, w * SS - 1, h * SS - 1)
    if fill:
        d.rounded_rectangle(box, radius=int(r * SS), fill=_rgba(fill))
    if outline and outline_w:
        d.rounded_rectangle(box, radius=int(r * SS), outline=_rgba(outline), width=int(outline_w * SS))
    return big.resize((w, h), Image.LANCZOS)


@lru_cache(maxsize=64)
def icon(name, size, color, on):
    """Ikon sederhana buatan sendiri (bukan pustaka ikon), sesuai fungsi: menu, matahari, bulan."""
    s = int(size) * SS
    im = Image.new("RGBA", (s, s), _rgba(on))
    d = ImageDraw.Draw(im)
    c = _rgba(color)
    if name == "menu":
        bar_h, gap, w = s * 0.09, s * 0.2, s * 0.62
        x0 = (s - w) / 2
        for i in (-1, 0, 1):
            y = s / 2 + i * gap
            d.rounded_rectangle((x0, y - bar_h / 2, x0 + w, y + bar_h / 2), radius=bar_h / 2, fill=c)
    elif name == "sun":
        cx = cy = s / 2
        rr = s * 0.17
        d.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), fill=c)
        for k in range(8):
            a = k * math.pi / 4
            r1, r2 = s * 0.27, s * 0.38
            d.line((cx + r1 * math.cos(a), cy + r1 * math.sin(a), cx + r2 * math.cos(a), cy + r2 * math.sin(a)),
                   fill=c, width=max(2, int(s * 0.07)))
    elif name == "moon":
        rr = s * 0.3
        cx = cy = s / 2
        d.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), fill=c)
        off = s * 0.16
        d.ellipse((cx - rr + off, cy - rr - off * 0.7, cx + rr + off, cy + rr - off * 0.7), fill=_rgba(on))
    return im.resize((int(size), int(size)), Image.LANCZOS)


@lru_cache(maxsize=8)
def scaled_logo(path, mtime, height):
    im = Image.open(path).convert("RGBA")
    ratio = height / im.height
    return im.resize((max(1, int(im.width * ratio)), int(height)), Image.LANCZOS)


@lru_cache(maxsize=8)
def _card_mask(w, h, r):
    big = Image.new("L", (w * SS, h * SS), 0)
    ImageDraw.Draw(big).rounded_rectangle((0, 0, w * SS - 1, h * SS - 1), radius=r * SS, fill=255)
    return big.resize((w, h), Image.LANCZOS)


class FlipCards:
    """Kartu angka bergaya jam flip, dengan animasi lipat saat angka berganti.

    Animasi (MOTION 2, alasan: menandai pergantian waktu seperti jam flip fisik, bukan hiasan):
    setengah atas angka lama terlipat ke engsel, lalu setengah bawah angka baru turun. 0,4 detik.
    """
    DURATION = 0.4

    def __init__(self):
        self.anim = True
        self._state = {}      # key -> (value, prev_value, start_time)
        self._cards = {}      # (value, w, h, pal) -> Image RGB
        self._sig = None

    def reset(self):
        self._cards.clear()

    def _card(self, value, w, h, pal):
        key = (value, w, h, pal["surface"], pal["ink"], pal["bg"])
        im = self._cards.get(key)
        if im is not None:
            return im
        if len(self._cards) > 200:
            self._cards.clear()
        pad = self.pad(h)
        W, H = w + 2 * pad, h + 2 * pad
        base = Image.new("RGBA", (W, H), _rgba(pal["bg"]))
        r = int(h * 0.085)
        if pal["card_shadow"]:
            sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            ImageDraw.Draw(sh).rounded_rectangle((pad + w * 0.02, pad + h * 0.025, pad + w * 0.98, pad + h + h * 0.02),
                                                 radius=r, fill=(20, 22, 40, 30))
            base.alpha_composite(sh.filter(ImageFilter.GaussianBlur(h * 0.03)))
        base.alpha_composite(rrect(w, h, r, pal["surface"]), (pad, pad))
        # angka: tiap digit di slot lebar tetap supaya posisi tidak bergeser saat berganti
        px = int(h * 0.74)
        f = fonts.pil("bold", px)
        # lebar slot = rata-rata lebar digit: rapat seperti jam flip, tetapi posisi tetap
        slot = sum(f.getlength(str(d)) for d in range(10)) / 10
        gap = h * 0.012
        total = slot * 2 + gap
        x = pad + (w - total) / 2
        d = ImageDraw.Draw(base)
        top, bottom = f.getbbox("0")[1], f.getbbox("0")[3]
        y = pad + (h - (bottom - top)) / 2 - top
        for i, ch in enumerate(value):
            cx = x + i * (slot + gap) + slot / 2
            d.text((cx - f.getlength(ch) / 2, y), ch, font=f, fill=_rgba(pal["ink"]))
        # garis engsel di tengah (motif identitas yang diulang di panel bel)
        lh = max(2, int(h * 0.016))
        d.rectangle((pad, pad + h // 2 - lh // 2, pad + w, pad + h // 2 - lh // 2 + lh), fill=_rgba(pal["split"]))
        im = base.convert("RGB")
        self._cards[key] = im
        return im

    @staticmethod
    def pad(h):
        return int(h * 0.12)

    def frame(self, key, value, w, h, pal, now=None):
        """Kembalikan (gambar, sedang_animasi)."""
        now = now or time.monotonic()
        st = self._state.get(key)
        if st is None or not self.anim:
            self._state[key] = (value, value, 0.0)
            return self._card(value, w, h, pal), False
        cur, prev, t0 = st
        if value != cur:
            prev, cur, t0 = cur, value, now
            self._state[key] = (cur, prev, t0)
        t = (now - t0) / self.DURATION
        if t >= 1 or prev == cur:
            return self._card(cur, w, h, pal), False
        old, new = self._card(prev, w, h, pal), self._card(cur, w, h, pal)
        pad = self.pad(h)
        hinge = pad + h // 2
        mask = _card_mask(w, h, int(h * 0.085))
        img = new.copy()
        img.paste(old.crop((0, hinge, old.width, old.height)), (0, hinge))   # bawah: masih angka lama
        if t < 0.5:
            fh = max(1, int((hinge - pad) * math.cos(math.pi * t)))
            flap = old.crop((pad, pad, pad + w, hinge)).resize((w, fh), Image.BILINEAR)
            flap = Image.blend(flap, Image.new("RGB", flap.size, (0, 0, 0)), 0.18 * t * 2)
            m = mask.crop((0, 0, w, hinge - pad)).resize((w, fh), Image.BILINEAR)
            img.paste(flap, (pad, hinge - fh), m)
        else:
            fh = max(1, int((pad + h - hinge) * -math.cos(math.pi * t)))
            flap = new.crop((pad, hinge, pad + w, pad + h)).resize((w, fh), Image.BILINEAR)
            m = mask.crop((0, hinge - pad, w, h)).resize((w, fh), Image.BILINEAR)
            img.paste(flap, (pad, hinge), m)
        return img, True
