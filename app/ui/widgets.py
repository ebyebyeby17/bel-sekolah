"""Dialog kecil yang juga dipakai dari layar jam: papan PIN dan hitung mundur Auto-OFF."""
import tkinter as tk

from . import graphics, kit
from .kit import P


def error(parent, title, text):
    kit.alert(parent, title, text)


def ask_pin(parent, title="Masukkan PIN", prompt="Masukkan PIN pengaturan"):
    """Papan angka besar bergaya ponsel (bisa disentuh atau diketik). None jika dibatalkan."""
    win = tk.Toplevel(parent)
    win.title(title)
    win.configure(bg=P["surface"])
    win.resizable(False, False)
    win.attributes("-topmost", True)
    win.transient(parent.winfo_toplevel())
    result = {"pin": None}
    pin = []
    body = tk.Frame(win, bg=P["surface"], padx=28, pady=24)
    body.pack()
    tk.Label(body, text=title, bg=P["surface"], fg=P["ink"], font=kit.F("semibold", 22)).pack()
    tk.Label(body, text=prompt, bg=P["surface"], fg=P["muted"], font=kit.F("regular", 15)).pack(pady=(2, 14))
    dots = kit._Canvas(body, 260, 24, P["surface"])
    dots.pack(pady=(0, 18))

    def paint():
        dots.clear()
        n = max(4, len(pin))
        gap = 22
        x0 = 130 - (n - 1) * gap / 2
        for i in range(n):
            filled = i < len(pin)
            dots.pic(graphics.rrect(14, 14, 7, P["ink"] if filled else None, None, P["control_off"], 0 if filled else 2),
                     x0 + i * gap - 7, 5)

    def press(d):
        if len(pin) < 12:
            pin.append(d)
            paint()

    def back():
        if pin:
            pin.pop()
            paint()

    def ok(*_):
        result["pin"] = "".join(pin)
        win.destroy()

    grid = tk.Frame(body, bg=P["surface"])
    grid.pack()
    keys = ["1", "2", "3", "4", "5", "6", "7", "8", "9", "hapus", "0", "ok"]
    for i, k in enumerate(keys):
        if k == "hapus":
            b = kit.Button(grid, "Hapus", kind="icon", height=64, width=72, font_px=15, command=back)
        elif k == "ok":
            b = kit.Button(grid, icon="check", kind="primary", height=64, width=72, command=ok)
        else:
            b = kit.Button(grid, k, kind="chip", height=64, width=72, font_px=26, command=lambda k=k: press(k))
        b.grid(row=i // 3, column=i % 3, padx=4, pady=4)
    kit.Button(body, "Batal", kind="ghost", command=win.destroy, height=40).pack(pady=(12, 0))
    win.bind("<Return>", ok)
    win.bind("<Escape>", lambda e: win.destroy())
    win.bind("<BackSpace>", lambda e: back())
    for d in "0123456789":
        win.bind(d, lambda e, d=d: press(d))
        win.bind(f"<KP_{d}>", lambda e, d=d: press(d))
    paint()
    win.update_idletasks()
    w, h = win.winfo_reqwidth(), win.winfo_reqheight()
    win.geometry(f"+{(win.winfo_screenwidth() - w) // 2}+{max(0, (win.winfo_screenheight() - h) // 2)}")
    win.grab_set()
    win.focus_force()
    parent.wait_window(win)
    return result["pin"]


class CountdownDialog:
    """Hitung mundur besar sebelum PC dimatikan, dengan tombol Batalkan yang menonjol."""

    def __init__(self, root, title, seconds, on_confirm, on_cancel=None):
        self.left = int(seconds)
        self.on_confirm, self.on_cancel = on_confirm, on_cancel
        self.win = tk.Toplevel(root)
        self.win.title(title)
        self.win.configure(bg=P["surface"])
        self.win.attributes("-topmost", True)
        self.win.resizable(False, False)
        self.win.protocol("WM_DELETE_WINDOW", self.cancel)
        b = tk.Frame(self.win, bg=P["surface"], padx=40, pady=30)
        b.pack()
        tk.Label(b, text=title, bg=P["surface"], fg=P["ink"], font=kit.F("semibold", 24)).pack()
        tk.Label(b, text="Komputer akan menjalankan perintah ini dalam", bg=P["surface"], fg=P["muted"],
                 font=kit.F("regular", 16)).pack(pady=(4, 0))
        self.lbl = tk.Label(b, bg=P["surface"], fg=P["ink"], font=kit.F("bold", 96))
        self.lbl.pack()
        tk.Label(b, text="detik", bg=P["surface"], fg=P["muted"], font=kit.F("medium", 16)).pack(pady=(0, 18))
        row = tk.Frame(b, bg=P["surface"])
        row.pack()
        cancel = kit.Button(row, "Batalkan", icon="close", kind="primary", height=52, width=220, font_px=18,
                            command=self.cancel)
        cancel.pack(side="left", padx=6)
        kit.Button(row, "Lakukan sekarang", kind="secondary", height=52, command=self.confirm).pack(side="left", padx=6)
        self.win.bind("<Escape>", lambda e: self.cancel())
        self.win.update_idletasks()
        w, h = self.win.winfo_reqwidth(), self.win.winfo_reqheight()
        self.win.geometry(f"+{(self.win.winfo_screenwidth() - w) // 2}+{(self.win.winfo_screenheight() - h) // 2}")
        self.win.grab_set()
        self.win.focus_force()
        cancel.focus_set()
        self._tick()

    def _tick(self):
        if not self.win.winfo_exists():
            return
        self.lbl.configure(text=str(self.left))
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
