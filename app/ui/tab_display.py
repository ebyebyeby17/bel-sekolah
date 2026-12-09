"""Tab 5: Tampilan & identitas sekolah."""
import os
import shutil
import tkinter as tk
from tkinter import filedialog, ttk

from .. import config
from .theme import THEMES
from .widgets import error, info

try:
    from PIL import Image  # opsional
except Exception:  # noqa: BLE001
    Image = None


class DisplayTab(ttk.Frame):
    def __init__(self, master, app):
        super().__init__(master, padding=12)
        self.app, self.db = app, app.db
        s = self.db.get_settings()
        self.name = tk.StringVar(value=s.get("school_name", ""))
        self.sub = tk.StringVar(value=s.get("school_subtitle", ""))
        self.theme = tk.StringVar(value=s.get("theme", "Biru Malam"))
        self.datefmt = tk.StringVar(value=s.get("date_format", "long"))
        self.secs = tk.IntVar(value=int(bool(s.get("show_seconds", True))))
        self.scale = tk.DoubleVar(value=float(s.get("clock_scale", 1.0)))

        form = ttk.Frame(self)
        form.pack(fill="x")
        rows = [
            ("Nama sekolah/instansi", ttk.Entry(form, textvariable=self.name, width=50, font=("Segoe UI", 12))),
            ("Teks kecil di bawah nama", ttk.Entry(form, textvariable=self.sub, width=50)),
            ("Tema warna", ttk.Combobox(form, values=list(THEMES), textvariable=self.theme, state="readonly")),
        ]
        for i, (label, w) in enumerate(rows):
            ttk.Label(form, text=label).grid(row=i, column=0, sticky="w", pady=6, padx=(0, 12))
            w.grid(row=i, column=1, sticky="w")
        i = len(rows)
        ttk.Label(form, text="Format tanggal").grid(row=i, column=0, sticky="w", pady=6)
        df = ttk.Frame(form)
        df.grid(row=i, column=1, sticky="w")
        ttk.Radiobutton(df, text="Rabu, 9 Desember 2026", value="long", variable=self.datefmt).pack(side="left")
        ttk.Radiobutton(df, text="Rab, 09/12/2026", value="short", variable=self.datefmt).pack(side="left", padx=10)
        ttk.Label(form, text="Jam").grid(row=i + 1, column=0, sticky="w", pady=6)
        ttk.Checkbutton(form, text="Tampilkan detik (HH:MM:SS)", variable=self.secs).grid(row=i + 1, column=1, sticky="w")
        ttk.Label(form, text="Ukuran jam").grid(row=i + 2, column=0, sticky="w", pady=6)
        ttk.Scale(form, from_=0.6, to=1.4, variable=self.scale, length=260).grid(row=i + 2, column=1, sticky="w")

        lg = ttk.LabelFrame(self, text=" Logo sekolah ", padding=8)
        lg.pack(fill="x", pady=(10, 0))
        self.logo_lbl = ttk.Label(lg)
        self.logo_lbl.pack(side="left")
        ttk.Button(lg, text="Pilih logo…", command=self.choose_logo).pack(side="left", padx=8)
        ttk.Button(lg, text="Hapus logo", command=self.remove_logo).pack(side="left")
        ttk.Label(lg, foreground="#666",
                  text="Gunakan PNG berlatar transparan, tinggi ±300 piksel." +
                       ("" if Image else " (JPG bisa dipakai bila Pillow terpasang)")).pack(side="left", padx=10)
        self._logo_text()

        ttk.Button(self, text="💾  Simpan & terapkan", command=self.save).pack(anchor="e", pady=(14, 0))

    def _logo_text(self):
        on = self.db.get("logo_file") and os.path.exists(config.LOGO_PATH)
        self.logo_lbl.config(text="Logo: terpasang" if on else "Logo: belum ada")

    def choose_logo(self):
        types = [("Gambar", "*.png *.gif *.jpg *.jpeg")] if Image else [("Gambar PNG/GIF", "*.png *.gif")]
        path = filedialog.askopenfilename(parent=self.winfo_toplevel(), title="Pilih logo", filetypes=types)
        if not path:
            return
        try:
            if Image:
                Image.open(path).convert("RGBA").save(config.LOGO_PATH, "PNG")
            elif path.lower().endswith(".png"):
                shutil.copy2(path, config.LOGO_PATH)
            else:  # GIF: konversi lewat Tk
                img = tk.PhotoImage(file=path)
                img.write(config.LOGO_PATH, format="png")
        except Exception as e:  # noqa: BLE001
            error(self.winfo_toplevel(), "Logo", f"Gagal memuat gambar: {e}")
            return
        self.db.set("logo_file", os.path.basename(path))
        self._logo_text()
        self.app.screen.apply_settings()

    def remove_logo(self):
        self.db.set("logo_file", "")
        try:
            os.remove(config.LOGO_PATH)
        except OSError:
            pass
        self._logo_text()
        self.app.screen.apply_settings()

    def save(self):
        self.db.set_many({"school_name": self.name.get().strip(), "school_subtitle": self.sub.get().strip(),
                          "theme": self.theme.get(), "date_format": self.datefmt.get(),
                          "show_seconds": bool(self.secs.get()),
                          "clock_scale": round(float(self.scale.get()), 2)})
        self.app.screen.apply_settings()
        info(self.winfo_toplevel(), "Tersimpan", "Tampilan diperbarui.")
