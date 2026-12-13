"""Komponen antarmuka modern untuk jendela pengaturan (pengganti widget bawaan Tk yang kuno).

Arah desain (antislop R-31): mengikuti pola panel pengaturan macOS/GNOME. Pengaturan dikelompokkan
dalam kartu bersudut bulat, satu baris = satu pengaturan (judul + penjelasan di kiri, kontrol di kanan),
sakelar untuk ya/tidak, segmen untuk pilihan sedikit, pemilih jam/tanggal yang bisa diketik atau
diklik. Warna & huruf sama dengan layar jam (Barlow, palet dari logo), ikut mode terang/gelap.
Setiap kontrol bisa dipakai dengan keyboard (Tab, Enter/Spasi, panah) dan punya cincin fokus.
"""
import calendar
import datetime as dt
import tkinter as tk

from PIL import ImageTk

from . import fonts, graphics
from .theme import BULAN, HARI, mix

P = {}            # palet aktif, diisi use()
HAND = "hand2"


def use(pal):
    P.clear()
    P.update(pal)


def F(role, px):
    return fonts.tk(role, px)


def bind_tree(widget, seq, fn):
    widget.bind(seq, fn, add="+")
    for ch in widget.winfo_children():
        bind_tree(ch, seq, fn)


class _Canvas(tk.Canvas):
    """Kanvas tanpa bingkai yang menyimpan referensi gambar agar tidak hilang."""

    def __init__(self, master, w, h, bg, **kw):
        super().__init__(master, width=w, height=h, bg=bg, highlightthickness=0, bd=0, **kw)
        self._ph = []

    def pic(self, im, x, y, anchor="nw"):
        ph = ImageTk.PhotoImage(im)
        self._ph.append(ph)
        return self.create_image(x, y, image=ph, anchor=anchor)

    def clear(self):
        self.delete("all")
        self._ph.clear()


def parent_bg(master):
    try:
        return master.cget("bg")
    except tk.TclError:
        return P["surface"]


# ---------------------------------------------------------------- tombol
class Button(_Canvas):
    """kind: primary | secondary | danger | ghost | danger_ghost | chip | chip_on | icon"""
    PAD = 3

    def __init__(self, master, text="", command=None, kind="secondary", icon=None, height=40, width=None,
                 font_px=15, bg=None, tip=None, icon_right=False):
        self.text, self.command, self.kind, self.icon = text, command, kind, icon
        self.icon_right = icon_right
        self.on = (bg or parent_bg(master)).upper()
        self.font_px = font_px
        self.hover = self.pressed = self.focus = False
        self.enabled = True
        tw = fonts.width("semibold", font_px, text) if text else 0
        iw = 18 if icon else 0
        gap = 8 if (icon and text) else 0
        padx = 18 if text else 0
        self.bw = int(width or (tw + iw + gap + padx * 2 if text else height))
        self.bh = int(height)
        super().__init__(master, self.bw + 2 * self.PAD, self.bh + 2 * self.PAD, bg or parent_bg(master),
                         takefocus=1, cursor=HAND)
        for seq, fn in (("<Enter>", lambda e: self._set(hover=True)), ("<Leave>", lambda e: self._set(hover=False, pressed=False)),
                        ("<ButtonPress-1>", lambda e: self._set(pressed=True)), ("<ButtonRelease-1>", self._release),
                        ("<FocusIn>", lambda e: self._set(focus=True)), ("<FocusOut>", lambda e: self._set(focus=False)),
                        ("<Return>", self._invoke), ("<space>", self._invoke)):
            self.bind(seq, fn)
        self.draw()

    def _set(self, **kw):
        changed = any(getattr(self, k) != v for k, v in kw.items())
        for k, v in kw.items():
            setattr(self, k, v)
        if changed:
            self.draw()

    def _release(self, e):
        was = self.pressed
        self._set(pressed=False)
        if was and 0 <= e.x <= self.winfo_width() and 0 <= e.y <= self.winfo_height():
            self._invoke()

    def _invoke(self, e=None):
        if self.enabled and self.command:
            self.command()
        return "break"

    def set_enabled(self, on):
        self.enabled = on
        self.configure(cursor=HAND if on else "arrow", takefocus=1 if on else 0)
        self.draw()

    def set_kind(self, kind):
        self.kind = kind
        self.draw()

    def set_text(self, text):
        self.text = text
        self.draw()

    def colors(self):
        k = self.kind
        if not self.enabled:
            return (P["field"] if k not in ("ghost", "danger_ghost", "icon") else None), P["control_off"]
        if k == "primary" or k == "chip_on":
            base, fg = P["brand"], P["on_brand"]
            fill = mix(base, P["surface"], 0.12) if self.hover else base
            if self.pressed:
                fill = mix(base, "#000000", 0.15)
            return fill, fg
        if k == "danger":
            fill = mix(P["alert"], "#000000", 0.12) if (self.hover or self.pressed) else P["alert"]
            return fill, P["on_alert"]
        if k in ("ghost", "danger_ghost", "icon"):
            fill = P["field_hover"] if (self.hover or self.pressed) else None
            fg = P["alert_text"] if k == "danger_ghost" else (P["ink"] if k == "icon" else P["brand"])
            return fill, fg
        if self.on == P["bg"].upper():   # di atas latar halaman: putih dengan garis tepi agar terlihat
            fill = P["field_hover"] if (self.hover or self.pressed) else P["surface"]
        else:
            fill = P["field_hover"] if (self.hover or self.pressed) else P["field"]
        return fill, P["ink"]

    def draw(self):
        self.clear()
        fill, fg = self.colors()
        r = min(10, self.bh // 2) if self.kind not in ("chip", "chip_on") else self.bh // 2
        if self.focus:
            self.pic(graphics.rrect(self.bw + 2 * self.PAD, self.bh + 2 * self.PAD, r + 3, None, None,
                                    P["brand"], 2), 0, 0)
        if fill:
            outline = P["line"] if (self.kind in ("secondary", "chip") and self.on == P["bg"].upper()
                                    and self.enabled) else None
            self.pic(graphics.rrect(self.bw, self.bh, r, fill, None, outline, 1 if outline else 0), self.PAD, self.PAD)
        cx, cy = self.PAD + self.bw / 2, self.PAD + self.bh / 2
        tw = fonts.width("semibold", self.font_px, self.text) if self.text else 0
        if self.icon and self.icon_right and self.text:
            tx = self.PAD + 16 + tw / 2
            self.pic(graphics.glyph(self.icon, 18, fg), self.PAD + self.bw - 22, cy, "center")
        elif self.icon:
            ix = cx - (tw + 8 + 18) / 2 + 9 if self.text else cx
            self.pic(graphics.glyph(self.icon, 18, fg), ix, cy, "center")
            tx = ix + 9 + 8 + tw / 2
        else:
            tx = cx
        if self.text:
            self.create_text(tx, cy, text=self.text, font=F("semibold", self.font_px), fill=fg)


# ---------------------------------------------------------------- sakelar
class Switch(_Canvas):
    W, H, PAD = 46, 28, 3

    def __init__(self, master, value=False, command=None, bg=None):
        self.value, self.command = bool(value), command
        self.focus = False
        super().__init__(master, self.W + 2 * self.PAD, self.H + 2 * self.PAD, bg or parent_bg(master),
                         takefocus=1, cursor=HAND)
        self.bind("<Button-1>", self.toggle)
        self.bind("<space>", self.toggle)
        self.bind("<Return>", self.toggle)
        self.bind("<FocusIn>", lambda e: self._f(True))
        self.bind("<FocusOut>", lambda e: self._f(False))
        self.draw()

    def _f(self, v):
        self.focus = v
        self.draw()

    def get(self):
        return self.value

    def set(self, v):
        self.value = bool(v)
        self.draw()

    def toggle(self, e=None):
        self.value = not self.value
        self.draw()
        if self.command:
            self.command(self.value)
        return "break"

    def draw(self):
        self.clear()
        p, W, H = self.PAD, self.W, self.H
        if self.focus:
            self.pic(graphics.rrect(W + 2 * p, H + 2 * p, (H + 2 * p) // 2, None, None, P["brand"], 2), 0, 0)
        self.pic(graphics.rrect(W, H, H // 2, P["brand"] if self.value else P["control_off"], None), p, p)
        k = H - 6
        x = p + (W - k - 3 if self.value else 3)
        self.pic(graphics.rrect(k, k, k // 2, "#FFFFFF", None), x, p + 3)


# ---------------------------------------------------------------- segmen
class Segmented(_Canvas):
    def __init__(self, master, options, value, command=None, bg=None, font_px=14, height=36):
        self.options = list(options)  # [(value, label)]
        self.value, self.command = value, command
        self.font_px, self.h = font_px, height
        self.focus = False
        self.widths = [int(fonts.width("semibold", font_px, lbl) + 28) for _, lbl in self.options]
        self.tw = sum(self.widths) + 8
        super().__init__(master, self.tw + 6, height + 6, bg or parent_bg(master), takefocus=1, cursor=HAND)
        self.bind("<Button-1>", self._click)
        self.bind("<Left>", lambda e: self._step(-1))
        self.bind("<Right>", lambda e: self._step(1))
        self.bind("<FocusIn>", lambda e: self._f(True))
        self.bind("<FocusOut>", lambda e: self._f(False))
        self.draw()

    def _f(self, v):
        self.focus = v
        self.draw()

    def get(self):
        return self.value

    def set(self, v):
        self.value = v
        self.draw()

    def _choose(self, v):
        if v != self.value:
            self.value = v
            self.draw()
            if self.command:
                self.command(v)

    def _step(self, d):
        keys = [k for k, _ in self.options]
        i = keys.index(self.value) if self.value in keys else 0
        self._choose(keys[(i + d) % len(keys)])
        return "break"

    def _click(self, e):
        x = 3 + 4
        for (k, _), w in zip(self.options, self.widths):
            if x <= e.x < x + w:
                self._choose(k)
                break
            x += w
        self.focus_set()

    def draw(self):
        self.clear()
        h = self.h
        if self.focus:
            self.pic(graphics.rrect(self.tw + 6, h + 6, 12, None, None, P["brand"], 2), 0, 0)
        self.pic(graphics.rrect(self.tw, h, 10, P["seg_track"], None), 3, 3)
        x = 3 + 4
        for (k, lbl), w in zip(self.options, self.widths):
            on = k == self.value
            if on:
                self.pic(graphics.rrect(w, h - 8, 8, P["seg_on"], None, P["line"], 1), x, 7)
            self.create_text(x + w / 2, 3 + h / 2, text=lbl, fill=P["ink"] if on else P["muted"],
                             font=F("semibold" if on else "medium", self.font_px))
            x += w


# ---------------------------------------------------------------- kotak isian
class _Box(_Canvas):
    """Kotak bersudut bulat dengan garis tepi; berwarna merek saat fokus."""

    def __init__(self, master, w, h, bg=None, **kw):
        self.bw, self.bh = w, h
        self.has_focus = False
        super().__init__(master, w, h, bg or parent_bg(master), **kw)

    def draw_box(self):
        self.delete("box")
        color = P["brand"] if self.has_focus else P["line"]
        ph = ImageTk.PhotoImage(graphics.rrect(self.bw, self.bh, 10, P["field"], None, color, 2 if self.has_focus else 1))
        self._box_ph = ph
        self.create_image(0, 0, image=ph, anchor="nw", tags="box")
        self.tag_lower("box")


class TextField(_Box):
    def __init__(self, master, value="", width=320, command=None, placeholder="", bg=None):
        super().__init__(master, width, 42, bg)
        self.command = command
        self.var = tk.StringVar(value=value or "")
        self.entry = tk.Entry(self, textvariable=self.var, relief="flat", bd=0, highlightthickness=0,
                              bg=P["field"], fg=P["ink"], insertbackground=P["ink"], font=F("regular", 16),
                              selectbackground=P["brand"], selectforeground=P["on_brand"])
        self.create_window(14, 21, window=self.entry, anchor="w", width=width - 28)
        self.entry.bind("<FocusIn>", lambda e: self._focus(True))
        self.entry.bind("<FocusOut>", lambda e: self._focus(False))
        self.entry.bind("<Return>", lambda e: self._commit())
        self.draw_box()

    def _focus(self, v):
        self.has_focus = v
        self.draw_box()
        if not v:
            self._commit()

    def _commit(self):
        if self.command:
            self.command(self.get())

    def get(self):
        return self.var.get().strip()

    def set(self, v):
        self.var.set(v or "")


class Stepper(tk.Frame):
    """Angka dengan tombol - dan + yang besar (bukan panah kecil)."""

    def __init__(self, master, value, lo, hi, step=1, command=None, unit="", decimals=0, bg=None):
        bg = bg or parent_bg(master)
        super().__init__(master, bg=bg)
        self.lo, self.hi, self.step, self.command, self.decimals = lo, hi, step, command, decimals
        Button(self, icon="minus", kind="secondary", height=38, command=lambda: self.bump(-1), bg=bg).pack(side="left")
        box = _Box(self, 84, 38, bg)
        box.pack(side="left", padx=4)
        self.var = tk.StringVar()
        self.entry = tk.Entry(box, textvariable=self.var, relief="flat", bd=0, highlightthickness=0, justify="center",
                              bg=P["field"], fg=P["ink"], insertbackground=P["ink"], font=F("semibold", 16), width=6)
        box.create_window(42, 19, window=self.entry, width=64)
        box.draw_box()
        self.box = box
        Button(self, icon="plus", kind="secondary", height=38, command=lambda: self.bump(1), bg=bg).pack(side="left")
        if unit:
            tk.Label(self, text=unit, bg=bg, fg=P["muted"], font=F("regular", 15)).pack(side="left", padx=(8, 0))
        self.entry.bind("<FocusIn>", lambda e: self._f(True))
        self.entry.bind("<FocusOut>", lambda e: (self._f(False), self._commit()))
        self.entry.bind("<Return>", lambda e: self._commit())
        self.entry.bind("<Up>", lambda e: self.bump(1))
        self.entry.bind("<Down>", lambda e: self.bump(-1))
        self.entry.bind("<MouseWheel>", lambda e: self.bump(1 if e.delta > 0 else -1))
        self.set(value)

    def _f(self, v):
        self.box.has_focus = v
        self.box.draw_box()

    def _fmt(self, v):
        return f"{v:.{self.decimals}f}" if self.decimals else str(int(round(v)))

    def get(self):
        try:
            v = float(self.var.get().replace(",", "."))
        except ValueError:
            v = self.lo
        v = max(self.lo, min(self.hi, v))
        return v if self.decimals else int(round(v))

    def set(self, v):
        self.var.set(self._fmt(max(self.lo, min(self.hi, float(v)))))

    def bump(self, d):
        self.set(self.get() + d * self.step)
        self._commit()
        return "break"

    def _commit(self):
        self.set(self.get())
        if self.command:
            self.command(self.get())


class Slider(_Canvas):
    def __init__(self, master, value, lo, hi, command=None, width=240, suffix="%", bg=None):
        self.lo, self.hi, self.command, self.w, self.suffix = lo, hi, command, width, suffix
        self.value = value
        self.focus = False
        super().__init__(master, width + 56, 34, bg or parent_bg(master), takefocus=1, cursor=HAND)
        self.bind("<Button-1>", self._drag)
        self.bind("<B1-Motion>", self._drag)
        self.bind("<ButtonRelease-1>", lambda e: self._done())
        self.bind("<Left>", lambda e: self._key(-5))
        self.bind("<Right>", lambda e: self._key(5))
        self.bind("<FocusIn>", lambda e: self._f(True))
        self.bind("<FocusOut>", lambda e: self._f(False))
        self.draw()

    def _f(self, v):
        self.focus = v
        self.draw()

    def get(self):
        return int(self.value)

    def _drag(self, e):
        self.focus_set()
        t = max(0, min(1, (e.x - 11) / (self.w - 22)))
        self.value = round(self.lo + t * (self.hi - self.lo))
        self.draw()

    def _key(self, d):
        self.value = max(self.lo, min(self.hi, self.value + d))
        self.draw()
        self._done()
        return "break"

    def _done(self):
        if self.command:
            self.command(self.get())

    def draw(self):
        self.clear()
        t = (self.value - self.lo) / (self.hi - self.lo)
        x0, x1, cy = 11, self.w - 11, 17
        kx = x0 + t * (x1 - x0)
        self.pic(graphics.rrect(int(x1 - x0), 6, 3, P["line"], None), x0, cy - 3)
        if kx - x0 > 1:
            self.pic(graphics.rrect(int(kx - x0) + 3, 6, 3, P["brand"], None), x0, cy - 3)
        if self.focus:
            self.pic(graphics.rrect(30, 30, 15, None, None, P["brand"], 2), kx - 15, cy - 15)
        self.pic(graphics.rrect(22, 22, 11, "#FFFFFF", None, P["control_off"], 1), kx - 11, cy - 11)
        self.create_text(self.w + 8, cy, text=f"{self.get()}{self.suffix}", anchor="w", fill=P["ink"],
                         font=F("semibold", 15))


# ---------------------------------------------------------------- popover
class Popover(tk.Toplevel):
    """Jendela kecil mengambang di bawah sebuah kontrol (untuk pemilih jam/tanggal/daftar)."""

    def __init__(self, anchor, width=None):
        top = anchor.winfo_toplevel()
        super().__init__(top)
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.configure(bg=P["line"])
        self.body = tk.Frame(self, bg=P["surface"], padx=14, pady=14)
        self.body.pack(padx=1, pady=1)
        self.anchor_w = anchor
        self.bind("<Escape>", lambda e: self.close())
        self.bind("<FocusOut>", lambda e: self.after(80, self._check_focus))
        self._closing = False

    def show(self):
        self.update_idletasks()
        a = self.anchor_w
        x, y = a.winfo_rootx(), a.winfo_rooty() + a.winfo_height() + 4
        w, h = self.winfo_reqwidth(), self.winfo_reqheight()
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        if y + h > sh - 8:
            y = max(8, a.winfo_rooty() - h - 4)
        x = max(8, min(x, sw - w - 8))
        self.geometry(f"+{x}+{y}")
        self.focus_force()

    def _check_focus(self):
        f = self.focus_get()
        if f is None or not str(f).startswith(str(self)):
            self.close()

    def close(self):
        if not self._closing:
            self._closing = True
            try:
                self.destroy()
            except tk.TclError:
                pass


# ---------------------------------------------------------------- pemilih jam
class TimeField(tk.Frame):
    """Jam:menit besar yang bisa diketik langsung, digeser roda mouse / panah, atau dipilih
    dari panel jam & menit (ikon jam)."""

    def __init__(self, master, value="07:00", command=None, bg=None):
        bg = bg or parent_bg(master)
        super().__init__(master, bg=bg)
        self.command = command
        self.box = _Box(self, 132, 48, bg)
        self.box.pack(side="left")
        self.h, self.m = tk.StringVar(), tk.StringVar()
        self.eh = self._entry(self.h, 23)
        self.em = self._entry(self.m, 59)
        self.box.create_window(36, 24, window=self.eh, width=44)
        self.box.create_text(66, 23, text=":", fill=P["ink"], font=F("semibold", 24))
        self.box.create_window(96, 24, window=self.em, width=44)
        self.box.draw_box()
        Button(self, icon="clock", kind="secondary", height=44, command=self.open_picker, bg=bg)\
            .pack(side="left", padx=(6, 0))
        self.set(value)

    def _entry(self, var, hi):
        e = tk.Entry(self.box, textvariable=var, relief="flat", bd=0, highlightthickness=0, justify="center",
                     bg=P["field"], fg=P["ink"], insertbackground=P["ink"], font=F("semibold", 24), width=2,
                     selectbackground=P["brand"], selectforeground=P["on_brand"])
        e.bind("<FocusIn>", lambda ev: (self._f(True), e.after(1, lambda: e.select_range(0, "end"))))
        e.bind("<FocusOut>", lambda ev: (self._f(False), self._normalize()))
        e.bind("<Up>", lambda ev: self._bump(var, hi, 1))
        e.bind("<Down>", lambda ev: self._bump(var, hi, -1))
        e.bind("<MouseWheel>", lambda ev: self._bump(var, hi, 1 if ev.delta > 0 else -1))
        e.bind("<KeyRelease>", lambda ev: self._typed(ev, var, e))
        e.bind("<Return>", lambda ev: self._normalize())
        return e

    def _f(self, v):
        self.box.has_focus = v
        self.box.draw_box()

    def _typed(self, ev, var, e):
        digits = "".join(c for c in var.get() if c.isdigit())[:2]
        if var.get() != digits:
            var.set(digits)
        if len(digits) == 2 and ev.char.isdigit() and e is self.eh:
            self.em.focus_set()

    def _bump(self, var, hi, d):
        try:
            v = int(var.get() or 0)
        except ValueError:
            v = 0
        var.set(f"{(v + d) % (hi + 1):02d}")
        self._changed()
        return "break"

    def _normalize(self):
        for var, hi in ((self.h, 23), (self.m, 59)):
            try:
                v = min(hi, max(0, int(var.get() or 0)))
            except ValueError:
                v = 0
            var.set(f"{v:02d}")
        self._changed()

    def _changed(self):
        if self.command:
            self.command(self.get())

    def get(self):
        return f"{int(self.h.get() or 0):02d}:{int(self.m.get() or 0):02d}"

    def set(self, value):
        try:
            h, m = (value or "07:00").split(":")
            self.h.set(f"{int(h):02d}")
            self.m.set(f"{int(m):02d}")
        except ValueError:
            self.h.set("07")
            self.m.set("00")

    def open_picker(self):
        pop = Popover(self)
        b = pop.body
        cur_h = int(self.h.get() or 0)
        tk.Label(b, text="Pilih jam", bg=P["surface"], fg=P["muted"], font=F("medium", 14)).grid(row=0, column=0,
                                                                                         columnspan=6, sticky="w")
        for i in range(24):
            Button(b, f"{i:02d}", kind="chip_on" if i == cur_h else "chip", height=34, width=50, font_px=15,
                   command=lambda i=i: self._pick_hour(i, pop),
                   bg=P["surface"]).grid(row=1 + i // 6, column=i % 6, padx=1, pady=1)
        pop.show()

    def _pick_hour(self, i, pop):
        self.h.set(f"{i:02d}")
        self._changed()
        pop.close()
        self.after(30, self._open_minutes)

    def _open_minutes(self):
        pop = Popover(self)
        b = pop.body
        cur_m = int(self.m.get() or 0)
        tk.Label(b, text=f"Pilih menit (jam {self.h.get()})", bg=P["surface"], fg=P["muted"], font=F("medium", 14))\
            .grid(row=0, column=0, columnspan=6, sticky="w")
        for i, m in enumerate(range(0, 60, 5)):
            Button(b, f"{m:02d}", kind="chip_on" if m == cur_m else "chip", height=34, width=50, font_px=15,
                   command=lambda m=m: (self.m.set(f"{m:02d}"), self._changed(), pop.close()),
                   bg=P["surface"]).grid(row=1 + i // 6, column=i % 6, padx=1, pady=1)
        tk.Label(b, text="Menit lain (mis. 07): ketik langsung di kotak.", bg=P["surface"], fg=P["muted"],
                 font=F("regular", 13)).grid(row=4, column=0, columnspan=6, sticky="w", pady=(8, 0))
        pop.show()


# ---------------------------------------------------------------- pemilih tanggal
class DateField(tk.Frame):
    def __init__(self, master, value=None, command=None, bg=None):
        bg = bg or parent_bg(master)
        super().__init__(master, bg=bg)
        self.command = command
        try:
            self.value = dt.date.fromisoformat(value) if value else dt.date.today()
        except ValueError:
            self.value = dt.date.today()
        self.btn = Button(self, "", icon="calendar", kind="secondary", height=44, width=232,
                          command=self.open_picker, bg=bg)
        self.btn.pack(side="left")
        self._label()

    def _label(self):
        d = self.value
        self.btn.set_text(f"{HARI[d.weekday()][:3]}, {d.day} {BULAN[d.month - 1][:3]} {d.year}")

    def get(self):
        return self.value.isoformat()

    def set(self, iso):
        self.value = dt.date.fromisoformat(iso)
        self._label()

    def open_picker(self, month=None):
        pop = Popover(self)
        b = pop.body
        month = month or self.value.replace(day=1)
        head = tk.Frame(b, bg=P["surface"])
        head.grid(row=0, column=0, columnspan=7, sticky="ew", pady=(0, 6))
        Button(head, icon="chevron_left", kind="icon", height=34, bg=P["surface"],
               command=lambda: (pop.close(), self.open_picker(_add_month(month, -1)))).pack(side="left")
        tk.Label(head, text=f"{BULAN[month.month - 1]} {month.year}", bg=P["surface"], fg=P["ink"],
                 font=F("semibold", 17)).pack(side="left", expand=True)
        Button(head, icon="chevron_right", kind="icon", height=34, bg=P["surface"],
               command=lambda: (pop.close(), self.open_picker(_add_month(month, 1)))).pack(side="right")
        for i, n in enumerate(("Sen", "Sel", "Rab", "Kam", "Jum", "Sab", "Min")):
            tk.Label(b, text=n, bg=P["surface"], fg=P["muted"], font=F("medium", 13), width=4)\
                .grid(row=1, column=i)
        today = dt.date.today()
        for r, week in enumerate(calendar.Calendar(0).monthdatescalendar(month.year, month.month)):
            for c, d in enumerate(week):
                if d.month != month.month:
                    continue
                kind = "chip_on" if d == self.value else ("secondary" if d == today else "chip")
                Button(b, str(d.day), kind=kind, height=36, width=40, font_px=15, bg=P["surface"],
                       command=lambda d=d: self._pick(d, pop)).grid(row=2 + r, column=c, padx=1, pady=1)
        pop.show()

    def _pick(self, d, pop):
        self.value = d
        self._label()
        pop.close()
        if self.command:
            self.command(self.get())


def _add_month(d, n):
    m = d.month - 1 + n
    return dt.date(d.year + m // 12, m % 12 + 1, 1)


# ---------------------------------------------------------------- pilihan hari
DAY_SHORT = ["Sen", "Sel", "Rab", "Kam", "Jum", "Sab", "Min"]


class DayChips(tk.Frame):
    def __init__(self, master, mask="1111100", command=None, bg=None):
        bg = bg or parent_bg(master)
        super().__init__(master, bg=bg)
        self.command = command
        self.mask = list((mask or "0000000").ljust(7, "0"))
        row = tk.Frame(self, bg=bg)
        row.pack(anchor="w")
        self.chips = []
        for i, n in enumerate(DAY_SHORT):
            b = Button(row, n, kind="chip", height=36, width=54, font_px=15, bg=bg, command=lambda i=i: self._toggle(i))
            b.pack(side="left", padx=(0, 2))
            self.chips.append(b)
        quick = tk.Frame(self, bg=bg)
        quick.pack(anchor="w", pady=(4, 0))
        for label, m in (("Sen–Jum", "1111100"), ("Sen–Sab", "1111110"), ("Setiap hari", "1111111")):
            Button(quick, label, kind="ghost", height=30, font_px=14, bg=bg, command=lambda m=m: self.set(m, True))\
                .pack(side="left", padx=(0, 2))
        self._paint()

    def _paint(self):
        for b, v in zip(self.chips, self.mask):
            b.set_kind("chip_on" if v == "1" else "chip")

    def _toggle(self, i):
        self.mask[i] = "0" if self.mask[i] == "1" else "1"
        self._paint()
        if self.command:
            self.command(self.get())

    def get(self):
        return "".join(self.mask)

    def set(self, mask, notify=False):
        self.mask = list(mask)
        self._paint()
        if notify and self.command:
            self.command(self.get())


# ---------------------------------------------------------------- daftar pilihan
class Select(tk.Frame):
    def __init__(self, master, options, value, command=None, width=260, bg=None):
        bg = bg or parent_bg(master)
        super().__init__(master, bg=bg)
        self.options = list(options)  # [(value, label)]
        self.value, self.command = value, command
        self.btn = Button(self, "", kind="secondary", height=42, width=width, command=self.open, bg=bg,
                          icon="chevron_down", icon_right=True)
        self.btn.pack()
        self._label()

    def _label(self):
        lbl = next((l for v, l in self.options if v == self.value), "Pilih...")
        self.btn.set_text(fonts.ellipsize("semibold", 15, lbl, self.btn.bw - 60))

    def set_options(self, options, value=None):
        self.options = list(options)
        if value is not None:
            self.value = value
        self._label()

    def get(self):
        return self.value

    def open(self):
        pop = Popover(self)
        for v, l in self.options:
            Button(pop.body, l, kind="chip_on" if v == self.value else "ghost", height=38,
                   width=max(self.btn.bw, 200), bg=P["surface"],
                   command=lambda v=v: self._pick(v, pop)).pack(anchor="w")
        pop.show()

    def _pick(self, v, pop):
        pop.close()
        self.value = v
        self._label()
        if self.command:
            self.command(v)


class Swatches(tk.Frame):
    """Lingkaran warna untuk memilih warna identitas."""

    def __init__(self, master, options, value, command=None, bg=None):
        bg = bg or parent_bg(master)
        super().__init__(master, bg=bg)
        self.value, self.command = value, command
        self.cv = []
        for name, color in options:
            c = _Canvas(self, 40, 40, bg, cursor=HAND, takefocus=1)
            c.pack(side="left", padx=(0, 4))
            c.name, c.color = name, color
            c.bind("<Button-1>", lambda e, n=name: self._pick(n))
            c.bind("<space>", lambda e, n=name: self._pick(n))
            c.bind("<FocusIn>", lambda e: self._paint())
            c.bind("<FocusOut>", lambda e: self._paint())
            self.cv.append(c)
        self._paint()

    def _pick(self, n):
        self.value = n
        self._paint()
        if self.command:
            self.command(n)

    def _paint(self):
        for c in self.cv:
            c.clear()
            on = c.name == self.value
            if on or c.focus_get() is c:
                c.pic(graphics.rrect(38, 38, 19, None, None, P["ink"], 2), 1, 1)
            c.pic(graphics.rrect(28, 28, 14, c.color, None), 6, 6)
            if on:
                c.pic(graphics.glyph("check", 18, "#FFFFFF"), 20, 20, "center")


# ---------------------------------------------------------------- tata letak
class Card(tk.Canvas):
    """Kartu bersudut bulat; isi ditaruh di .body (Frame)."""
    INSET = 6

    def __init__(self, master, bg=None, fill=None, radius=14):
        self.fill = fill or P["surface"]
        self.radius = radius
        super().__init__(master, bg=bg or parent_bg(master), highlightthickness=0, bd=0, height=20)
        self.body = tk.Frame(self, bg=self.fill)
        self.win = self.create_window(self.INSET, self.INSET, window=self.body, anchor="nw")
        self._size = (0, 0)
        self._ph = None
        self.bind("<Configure>", self._on_cv)
        self.body.bind("<Configure>", self._on_body)

    def _on_body(self, e):
        h = self.body.winfo_reqheight() + 2 * self.INSET
        if int(self.cget("height")) != h:
            self.configure(height=h)

    def _on_cv(self, e):
        self.itemconfigure(self.win, width=max(10, e.width - 2 * self.INSET))
        if (e.width, e.height) != self._size and e.width > 4 and e.height > 4:
            self._size = (e.width, e.height)
            self.delete("bg")
            self._ph = ImageTk.PhotoImage(graphics.rrect(e.width, e.height, self.radius, self.fill, None))
            self.create_image(0, 0, image=self._ph, anchor="nw", tags="bg")
            self.tag_lower("bg")


def section(parent, title, note=None, bg=None):
    bg = bg or P["bg"]
    f = tk.Frame(parent, bg=bg)
    f.pack(fill="x", pady=(18, 6))
    tk.Label(f, text=title, bg=bg, fg=P["ink"], font=F("semibold", 17), anchor="w").pack(fill="x")
    if note:
        wrap_label(f, note, bg=bg, fg=P["muted"], px=14).pack(fill="x")
    return f


def wrap_label(parent, text, bg, fg, px=15, role="regular", wrap=None):
    """Label yang membungkus teks mengikuti lebarnya. wrap = lebar awal (agar tinggi dialog benar sejak awal)."""
    lbl = tk.Label(parent, text=text, bg=bg, fg=fg, font=F(role, px), justify="left", anchor="w",
                   wraplength=wrap or 0)
    lbl.bind("<Configure>", lambda e: lbl.configure(wraplength=max(120, e.width - 4)))
    return lbl


class Rows:
    """Kumpulan baris dalam satu kartu, dipisah garis tipis."""

    def __init__(self, parent, bg=None):
        self.card = Card(parent, bg=bg or P["bg"])
        self.card.pack(fill="x")
        self.body = self.card.body
        self.count = 0

    def sep(self):
        if self.count:
            tk.Frame(self.body, bg=P["line"], height=1).pack(fill="x", padx=(16, 0))
        self.count += 1

    def row(self, title, subtitle=None, control=None, stack=False):
        """control: fungsi(parent)->widget. stack=True menaruh kontrol di bawah judul (untuk kontrol lebar)."""
        self.sep()
        r = tk.Frame(self.body, bg=P["surface"], padx=16, pady=12)
        r.pack(fill="x")
        left = tk.Frame(r, bg=P["surface"])
        tk.Label(left, text=title, bg=P["surface"], fg=P["ink"], font=F("medium", 16), anchor="w").pack(fill="x")
        if subtitle:
            wrap_label(left, subtitle, P["surface"], P["muted"], px=14).pack(fill="x")
        widget = None
        if control and not stack:
            widget = control(r)
            widget.pack(side="right", padx=(16, 0))
            left.pack(side="left", fill="x", expand=True)
        else:
            left.pack(fill="x")
            if control:
                widget = control(r)
                widget.pack(anchor="w", pady=(10, 0))
        r.widget = widget
        return r

    def custom(self, pady=12):
        self.sep()
        r = tk.Frame(self.body, bg=P["surface"], padx=16, pady=pady)
        r.pack(fill="x")
        return r


class ListRow(tk.Frame):
    """Baris daftar yang bisa dipilih/diklik, dengan tombol aksi di kanan."""

    def __init__(self, parent, title, subtitle="", lead=None, badge=None, on_click=None, selected=False):
        self.bg0 = mix(P["brand"], P["surface"], 0.9) if selected else P["surface"]
        super().__init__(parent, bg=self.bg0, padx=16, pady=10, cursor=HAND if on_click else "")
        self.on_click = on_click
        if lead:
            tk.Label(self, text=lead, bg=self.bg0, fg=P["ink"], font=F("semibold", 22), width=5, anchor="w")\
                .pack(side="left")
        self.actions = tk.Frame(self, bg=self.bg0)
        self.actions.pack(side="right")
        mid = tk.Frame(self, bg=self.bg0)
        mid.pack(side="left", fill="x", expand=True)
        top = tk.Frame(mid, bg=self.bg0)
        top.pack(fill="x")
        tk.Label(top, text=title, bg=self.bg0, fg=P["brand"] if selected else P["ink"], font=F("semibold", 16),
                 anchor="w").pack(side="left")
        if badge:
            text, color = badge
            tk.Label(top, text=f" {text} ", bg=mix(color, P["surface"], 0.86), fg=color, font=F("semibold", 13))\
                .pack(side="left", padx=8)
        if subtitle:
            wrap_label(mid, subtitle, self.bg0, P["muted"], px=14).pack(fill="x")
        if on_click:
            for w in (self, mid, top) + tuple(top.winfo_children()) + tuple(mid.winfo_children()):
                w.bind("<Button-1>", lambda e: on_click())

    def action(self, icon, command, kind="icon", tip=None):
        b = Button(self.actions, icon=icon, kind=kind, height=36, command=command, bg=self.bg0)
        b.pack(side="left", padx=1)
        return b

    def add_widget(self, factory):
        w = factory(self.actions)
        w.pack(side="left", padx=(6, 0))
        return w


class Scroll(tk.Frame):
    """Area bergulir dengan bilah gulir tipis modern dan roda mouse."""

    def __init__(self, master, bg):
        super().__init__(master, bg=bg)
        self.cv = tk.Canvas(self, bg=bg, highlightthickness=0, bd=0)
        self.bar = tk.Canvas(self, width=10, bg=bg, highlightthickness=0, bd=0)
        self.bar.pack(side="right", fill="y", padx=(0, 2))
        self.cv.pack(side="left", fill="both", expand=True)
        self.inner = tk.Frame(self.cv, bg=bg)
        self.win = self.cv.create_window(0, 0, window=self.inner, anchor="nw")
        self.inner.bind("<Configure>", lambda e: self._update())
        self.cv.bind("<Configure>", lambda e: (self.cv.itemconfigure(self.win, width=e.width), self._update()))
        self.bar.bind("<B1-Motion>", self._drag)
        self.bar.bind("<Button-1>", self._drag)
        self.bind_all_wheel()

    def bind_all_wheel(self):
        self.bind("<Enter>", lambda e: self.cv.bind_all("<MouseWheel>", self._wheel))
        self.bind("<Leave>", lambda e: self.cv.unbind_all("<MouseWheel>"))

    def _wheel(self, e):
        if self.inner.winfo_reqheight() > self.cv.winfo_height():
            self.cv.yview_scroll(int(-e.delta / 120) * 3, "units")
            self._draw_bar()

    def _update(self):
        self.cv.configure(scrollregion=(0, 0, self.cv.winfo_width(), self.inner.winfo_reqheight()))
        self._draw_bar()

    def _drag(self, e):
        h = max(1, self.bar.winfo_height())
        self.cv.yview_moveto(max(0, min(1, e.y / h - 0.05)))
        self._draw_bar()

    def _draw_bar(self):
        self.bar.delete("all")
        total = self.inner.winfo_reqheight()
        view = self.cv.winfo_height()
        if total <= view or view < 10:
            return
        a, b = self.cv.yview()
        h = self.bar.winfo_height()
        self.bar.create_rectangle(2, a * h + 2, 8, b * h - 2, fill=P["control_off"], width=0)

    def to_top(self):
        self.cv.yview_moveto(0)
        self._draw_bar()


# ---------------------------------------------------------------- dialog
class Sheet(tk.Toplevel):  # noqa: D101
    """Dialog modal bergaya lembar: judul, isi bergulir, tombol di bawah."""

    def __init__(self, parent, title, width=620):
        super().__init__(parent)
        self.parent = parent
        self.result = None
        self.title(title)
        self.configure(bg=P["bg"])
        self.transient(parent.winfo_toplevel())
        self.attributes("-topmost", True)
        self.resizable(False, False)
        self.width = width
        head = tk.Frame(self, bg=P["bg"], padx=24, pady=16)
        head.pack(fill="x")
        tk.Label(head, text=title, bg=P["bg"], fg=P["ink"], font=F("semibold", 22), anchor="w").pack(side="left")
        self.footer = tk.Frame(self, bg=P["bg"], padx=24, pady=16)
        self.footer.pack(side="bottom", fill="x")
        self.scroll = Scroll(self, P["bg"])
        self.scroll.pack(fill="both", expand=True, padx=(24, 8))
        self.body = self.scroll.inner
        self.bind("<Escape>", lambda e: self.destroy())

    def buttons(self, ok_text="Simpan", ok=None, cancel_text="Batal", extra=(), danger=False):
        for text, icon, cmd in extra:
            Button(self.footer, text, icon=icon, kind="secondary", command=cmd, bg=P["bg"]).pack(side="left",
                                                                                               padx=(0, 6))
        if ok:
            Button(self.footer, ok_text, kind="danger" if danger else "primary", command=ok, bg=P["bg"])\
                .pack(side="right")
        if cancel_text:
            Button(self.footer, cancel_text, kind="secondary", command=self.destroy, bg=P["bg"])\
                .pack(side="right", padx=6)

    def run(self):
        self.update_idletasks()
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        content = self.body.winfo_reqheight()
        h = min(sh - 80, content + 150)
        w = min(self.width, sw - 40)
        self.geometry(f"{w}x{h}+{(sw - w) // 2}+{max(10, (sh - h) // 2 - 10)}")
        self.grab_set()
        self.focus_force()
        self.parent.wait_window(self)
        return self.result


def _message(parent, title, text, ok_text, cancel_text, danger=False):
    s = Sheet(parent, title, width=560)
    wrap_label(s.body, text, P["bg"], P["ink"], px=16, wrap=480).pack(fill="x", pady=(0, 8))

    def ok():
        s.result = True
        s.destroy()
    s.buttons(ok_text, ok, cancel_text, danger=danger)
    return bool(s.run())


def confirm(parent, title, text, ok_text="Ya", danger=False):
    return _message(parent, title, text, ok_text, "Batal", danger)


def alert(parent, title, text):
    _message(parent, title, text, "Oke", None)


def ask_text(parent, title, label, value=""):
    s = Sheet(parent, title, width=520)
    tk.Label(s.body, text=label, bg=P["bg"], fg=P["muted"], font=F("medium", 14), anchor="w").pack(fill="x")
    tf = TextField(s.body, value, width=440, bg=P["bg"])
    tf.pack(anchor="w", pady=(6, 8))

    def ok():
        s.result = tf.get()
        s.destroy()
    tf.entry.bind("<Return>", lambda e: ok())
    s.buttons("Simpan", ok)
    s.after(50, tf.entry.focus_set)
    return s.run()


def toast(container, text):
    """Pemberitahuan kecil "Tersimpan" yang hilang sendiri."""
    lbl = tk.Label(container, text=f"  {text}  ", bg=P["ink"], fg=P["bg"], font=F("semibold", 14), padx=10, pady=6)
    lbl.place(relx=0.5, rely=1.0, y=-18, anchor="s")
    lbl.after(1800, lbl.destroy)
