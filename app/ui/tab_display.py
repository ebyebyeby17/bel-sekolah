"""Tab 5: Tampilan & identitas sekolah."""
import os
import shutil
import tkinter as tk
from tkinter import filedialog, ttk

from .. import config
from .theme import MODE_LABEL, PRESETS
from .widgets import error, info

try:
    from PIL import Image  # dibundel di .exe
except Exception:  # noqa: BLE001
    Image = None

LOGO_CHOICES = {"": "Logo bawaan (SMP Negeri 8 Jakarta)", "custom": "Logo pilihan sendiri", "none": "Tanpa logo"}


class DisplayTab(ttk.Frame):
    def __init__(self, master, app):
        super().__init__(master, padding=12)
        self.app, self.db = app, app.db
        s = self.db.get_settings()
        self.name = tk.StringVar(value=s.get("school_name", ""))
        self.sub = tk.StringVar(value=s.get("school_subtitle", ""))
        self.mode = tk.StringVar(value=MODE_LABEL.get(s.get("theme_mode", "light"), "Terang"))
        self.preset = tk.StringVar(value=s.get("color_preset", "Indigo"))
        self.datefmt = tk.StringVar(value=s.get("date_format", "long"))
        self.secs = tk.IntVar(value=int(bool(s.get("show_seconds", True))))
        self.anim = tk.IntVar(value=int(bool(s.get("animations", True))))
        lf = s.get("logo_file") or ""
        self.logo = tk.StringVar(value=lf if lf in ("", "none") else "custom")

        form = ttk.Frame(self)
        form.pack(fill="x")
        r = 0

        def row(label, widget, note=None):
            nonlocal r
            ttk.Label(form, text=label).grid(row=r, column=0, sticky="nw", pady=6, padx=(0, 14))
            widget.grid(row=r, column=1, sticky="w", pady=6)
            if note:
                ttk.Label(form, text=note, foreground="#575A6B").grid(row=r, column=2, sticky="w", padx=10)
            r += 1

        row("Nama sekolah", ttk.Entry(form, textvariable=self.name, width=46, font=("Segoe UI", 12)))
        row("Baris kedua (opsional)", ttk.Entry(form, textvariable=self.sub, width=46),
            "Misalnya alamat. Kosongkan bila tidak perlu.")
        mf = ttk.Frame(form)
        for v in MODE_LABEL.values():
            ttk.Radiobutton(mf, text=v, value=v, variable=self.mode).pack(side="left", padx=(0, 12))
        row("Mode tampilan", mf, "Bisa juga diganti lewat tombol matahari/bulan di layar jam.")
        row("Warna identitas", ttk.Combobox(form, values=list(PRESETS), textvariable=self.preset,
                                            state="readonly", width=14),
            "Indigo diambil dari warna logo sekolah.")
        df = ttk.Frame(form)
        ttk.Radiobutton(df, text="Rabu, 9 Desember 2026", value="long", variable=self.datefmt).pack(side="left")
        ttk.Radiobutton(df, text="Rab, 09/12/2026", value="short", variable=self.datefmt).pack(side="left", padx=12)
        row("Format tanggal", df)
        row("Jam", ttk.Checkbutton(form, text="Tampilkan detik (3 kartu)", variable=self.secs))
        row("Animasi", ttk.Checkbutton(form, text="Animasi kartu flip & indikator suara", variable=self.anim),
            "Matikan untuk PC yang sangat lambat.")

        lg = ttk.LabelFrame(self, text=" Logo sekolah ", padding=8)
        lg.pack(fill="x", pady=(12, 0))
        for key, text in LOGO_CHOICES.items():
            ttk.Radiobutton(lg, text=text, value=key, variable=self.logo).pack(anchor="w")
        bar = ttk.Frame(lg)
        bar.pack(anchor="w", pady=(6, 0))
        ttk.Button(bar, text="Pilih file logo...", command=self.choose_logo).pack(side="left")
        ttk.Label(bar, foreground="#575A6B",
                  text="PNG berlatar transparan paling bagus. Latar putih di sudut gambar dihapus otomatis.")\
            .pack(side="left", padx=10)

        ttk.Button(self, text="Simpan dan terapkan", command=self.save).pack(anchor="e", pady=(14, 0))

    def choose_logo(self):
        path = filedialog.askopenfilename(parent=self.winfo_toplevel(), title="Pilih logo",
                                          filetypes=[("Gambar", "*.png *.jpg *.jpeg *.gif")])
        if not path:
            return
        try:
            if Image:
                im = Image.open(path).convert("RGBA")
                im = _remove_corner_white(im)
                im.thumbnail((600, 600))
                im.save(config.LOGO_PATH, "PNG")
            else:
                shutil.copy2(path, config.LOGO_PATH)
        except Exception as e:  # noqa: BLE001
            error(self.winfo_toplevel(), "Logo", f"Gambar tidak bisa dibuka: {e}")
            return
        self.logo.set("custom")
        self.db.set("logo_file", "custom")
        self.app.screen.apply_settings()

    def save(self):
        mode = next(k for k, v in MODE_LABEL.items() if v == self.mode.get())
        logo = self.logo.get()
        if logo == "custom" and not os.path.exists(config.LOGO_PATH):
            error(self.winfo_toplevel(), "Logo", "Belum ada logo pilihan. Klik 'Pilih file logo...' dulu.")
            return
        self.db.set_many({"school_name": self.name.get().strip(), "school_subtitle": self.sub.get().strip(),
                          "theme_mode": mode, "color_preset": self.preset.get(),
                          "date_format": self.datefmt.get(), "show_seconds": bool(self.secs.get()),
                          "animations": bool(self.anim.get()), "logo_file": logo})
        self.app.screen.apply_settings()
        info(self.winfo_toplevel(), "Tersimpan", "Tampilan diperbarui.")


def _remove_corner_white(im, thresh=40):
    """Jika sudut gambar putih pekat, hapus latar putih yang tersambung ke sudut (logo JPG)."""
    from PIL import ImageDraw
    w, h = im.size
    corners = [(0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)]
    if not all(im.getpixel(c)[3] > 200 and min(im.getpixel(c)[:3]) > 235 for c in corners):
        return im
    ref = im.convert("RGB")
    for c in corners:
        ImageDraw.floodfill(ref, c, (255, 0, 254), thresh=thresh)
    px, out = ref.load(), im.copy()
    op = out.load()
    for y in range(h):
        for x in range(w):
            if px[x, y] == (255, 0, 254):
                op[x, y] = op[x, y][:3] + (0,)
    return out.crop(out.getbbox() or (0, 0, w, h))
