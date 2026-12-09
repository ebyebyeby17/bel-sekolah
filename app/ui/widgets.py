"""Komponen formulir yang ramah pengguna: input jam, tanggal, hari, PIN, dan dialog hitung mundur."""
import datetime as dt
import tkinter as tk
from tkinter import messagebox, ttk

from ..scheduler import DAY_SHORT
from .theme import BULAN


def make_modal(win, parent):
    win.transient(parent)
    win.attributes("-topmost", True)
    win.update_idletasks()
    # pusatkan terhadap layar
    w, h = win.winfo_reqwidth(), win.winfo_reqheight()
    x = (win.winfo_screenwidth() - w) // 2
    y = max(0, (win.winfo_screenheight() - h) // 2)
    win.geometry(f"+{x}+{y}")
    win.grab_set()
    win.focus_force()


def make_tree(parent, columns, headings, widths, height=10):
    frame = ttk.Frame(parent)
    frame.pack(fill="both", expand=True)
    tree = ttk.Treeview(frame, columns=columns, show="headings", selectmode="browse", height=height)
    for c, h, w in zip(columns, headings, widths):
        tree.heading(c, text=h)
        tree.column(c, width=w, minwidth=40, stretch=True, anchor="w")
    sb = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=sb.set)
    tree.pack(side="left", fill="both", expand=True)
    sb.pack(side="right", fill="y")
    return tree


def selected_id(tree):
    sel = tree.selection()
    return int(sel[0]) if sel else None


class TimeField(ttk.Frame):
    """Input jam & menit dengan tombol naik/turun (tanpa perlu mengetik format)."""

    def __init__(self, master, value="07:00"):
        super().__init__(master)
        self.h = tk.StringVar()
        self.m = tk.StringVar()
        ttk.Spinbox(self, from_=0, to=23, width=4, wrap=True, textvariable=self.h,
                    format="%02.0f", font=("Segoe UI", 12)).pack(side="left")
        ttk.Label(self, text=" : ", font=("Segoe UI", 12, "bold")).pack(side="left")
        ttk.Spinbox(self, from_=0, to=59, width=4, wrap=True, textvariable=self.m,
                    format="%02.0f", font=("Segoe UI", 12)).pack(side="left")
        self.set(value)

    def set(self, value):
        try:
            h, m = (value or "07:00").split(":")
            self.h.set(f"{int(h):02d}")
            self.m.set(f"{int(m):02d}")
        except ValueError:
            self.h.set("07")
            self.m.set("00")

    def get(self):
        h, m = int(self.h.get()), int(self.m.get())
        if not (0 <= h <= 23 and 0 <= m <= 59):
            raise ValueError("Jam harus 00–23 dan menit 00–59.")
        return f"{h:02d}:{m:02d}"


class DateField(ttk.Frame):
    """Input tanggal: hari, nama bulan, tahun."""

    def __init__(self, master, value=None):
        super().__init__(master)
        self.d = tk.StringVar()
        self.mo = tk.StringVar()
        self.y = tk.StringVar()
        ttk.Spinbox(self, from_=1, to=31, width=4, wrap=True, textvariable=self.d,
                    font=("Segoe UI", 12)).pack(side="left")
        ttk.Combobox(self, values=BULAN, width=11, state="readonly", textvariable=self.mo,
                     font=("Segoe UI", 12)).pack(side="left", padx=4)
        ttk.Spinbox(self, from_=2020, to=2100, width=6, textvariable=self.y,
                    font=("Segoe UI", 12)).pack(side="left")
        self.set(value)

    def set(self, value):
        try:
            d = dt.date.fromisoformat(value) if value else dt.date.today()
        except ValueError:
            d = dt.date.today()
        self.d.set(str(d.day))
        self.mo.set(BULAN[d.month - 1])
        self.y.set(str(d.year))

    def get(self):
        try:
            return dt.date(int(self.y.get()), BULAN.index(self.mo.get()) + 1, int(self.d.get())).isoformat()
        except (ValueError, IndexError):
            raise ValueError("Tanggal tidak valid (cek tanggal 29–31 di bulan tersebut).")


class DaysField(ttk.Frame):
    """Centang hari Senin–Minggu + tombol cepat."""

    def __init__(self, master, mask="1111100"):
        super().__init__(master)
        row = ttk.Frame(self)
        row.pack(anchor="w")
        self.vars = []
        for name in DAY_SHORT:
            v = tk.IntVar()
            ttk.Checkbutton(row, text=name, variable=v).pack(side="left", padx=(0, 6))
            self.vars.append(v)
        quick = ttk.Frame(self)
        quick.pack(anchor="w", pady=(4, 0))
        for label, m in (("Sen–Jum", "1111100"), ("Sen–Sab", "1111110"),
                         ("Setiap hari", "1111111"), ("Kosongkan", "0000000")):
            ttk.Button(quick, text=label, command=lambda m=m: self.set(m)).pack(side="left", padx=(0, 4))
        self.set(mask)

    def set(self, mask):
        mask = (mask or "0000000").ljust(7, "0")
        for v, c in zip(self.vars, mask):
            v.set(1 if c == "1" else 0)

    def get(self):
        return "".join("1" if v.get() else "0" for v in self.vars)


def ask_pin(parent, title="Masukkan PIN", prompt="Masukkan PIN pengaturan"):
    """Dialog PIN dengan papan angka besar (cocok untuk layar sentuh). None jika dibatalkan."""
    win = tk.Toplevel(parent)
    win.title(title)
    win.resizable(False, False)
    result = {"pin": None}
    pin = tk.StringVar()
    frm = ttk.Frame(win, padding=16)
    frm.pack()
    ttk.Label(frm, text=prompt, font=("Segoe UI", 13)).grid(row=0, column=0, columnspan=3, pady=(0, 8))
    shown = ttk.Label(frm, text="", font=("Consolas", 26), width=10, anchor="center", relief="sunken")
    shown.grid(row=1, column=0, columnspan=3, pady=(0, 10), sticky="ew")

    def refresh(*_):
        shown.config(text="●" * len(pin.get()))

    pin.trace_add("write", refresh)

    def press(ch):
        if len(pin.get()) < 12:
            pin.set(pin.get() + ch)

    def ok(*_):
        result["pin"] = pin.get()
        win.destroy()

    keys = ["1", "2", "3", "4", "5", "6", "7", "8", "9", "⌫", "0", "OK"]
    for i, k in enumerate(keys):
        if k == "⌫":
            cmd = lambda: pin.set(pin.get()[:-1])
        elif k == "OK":
            cmd = ok
        else:
            cmd = lambda k=k: press(k)
        tk.Button(frm, text=k, width=5, height=2, font=("Segoe UI", 16, "bold"), command=cmd)\
            .grid(row=2 + i // 3, column=i % 3, padx=4, pady=4)
    ttk.Button(frm, text="Batal", command=win.destroy).grid(row=6, column=0, columnspan=3, pady=(8, 0), sticky="ew")
    win.bind("<Return>", ok)
    win.bind("<Escape>", lambda e: win.destroy())
    win.bind("<BackSpace>", lambda e: pin.set(pin.get()[:-1]))
    for d in "0123456789":
        win.bind(d, lambda e, d=d: press(d))
    make_modal(win, parent)
    parent.wait_window(win)
    return result["pin"]


class CountdownDialog:
    """Hitung mundur besar sebelum PC dimatikan, dengan tombol BATAL."""

    def __init__(self, root, title, seconds, on_confirm, on_cancel=None):
        self.root = root
        self.left = int(seconds)
        self.on_confirm = on_confirm
        self.on_cancel = on_cancel
        self.win = tk.Toplevel(root)
        self.win.title(title)
        self.win.configure(bg="#1B1B1B")
        self.win.protocol("WM_DELETE_WINDOW", self.cancel)
        tk.Label(self.win, text=title, font=("Segoe UI", 22, "bold"), fg="#FFFFFF", bg="#1B1B1B")\
            .pack(padx=40, pady=(30, 10))
        self.lbl = tk.Label(self.win, font=("Consolas", 64, "bold"), fg="#FFC83D", bg="#1B1B1B")
        self.lbl.pack(padx=40)
        tk.Label(self.win, text="Tekan BATALKAN jika komputer masih digunakan.",
                 font=("Segoe UI", 13), fg="#CCCCCC", bg="#1B1B1B").pack(pady=(4, 16))
        row = tk.Frame(self.win, bg="#1B1B1B")
        row.pack(pady=(0, 30))
        tk.Button(row, text="BATALKAN", font=("Segoe UI", 18, "bold"), bg="#FF4D57", fg="white",
                  padx=30, pady=10, command=self.cancel).pack(side="left", padx=10)
        tk.Button(row, text="Lakukan sekarang", font=("Segoe UI", 12), padx=10, pady=10,
                  command=self.confirm).pack(side="left", padx=10)
        make_modal(self.win, root)
        self._tick()

    def _tick(self):
        if not self.win.winfo_exists():
            return
        self.lbl.config(text=f"{self.left:02d}")
        if self.left <= 0:
            self.confirm()
            return
        self.left -= 1
        self.win.after(1000, self._tick)

    def confirm(self):
        if self.win.winfo_exists():
            self.win.destroy()
            self.on_confirm()

    def cancel(self):
        if self.win.winfo_exists():
            self.win.destroy()
            if self.on_cancel:
                self.on_cancel()


def info(parent, title, text):
    messagebox.showinfo(title, text, parent=parent)


def error(parent, title, text):
    messagebox.showerror(title, text, parent=parent)


def confirm(parent, title, text):
    return messagebox.askyesno(title, text, parent=parent)
