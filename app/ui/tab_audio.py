"""Tab 2: Manajemen file audio bel."""
import os
from tkinter import filedialog, simpledialog, ttk

from .. import config
from .. import db as dbmod
from ..audio import PlayRequest
from .widgets import confirm, error, info, make_tree, selected_id


class AudioTab(ttk.Frame):
    def __init__(self, master, app):
        super().__init__(master, padding=8)
        self.app, self.db = app, app.db
        ttk.Label(self, text="File disalin ke folder data aplikasi, jadi tetap aman walau file aslinya "
                             "dipindah/dihapus. Format: MP3 atau WAV.").pack(anchor="w", pady=(0, 6))
        self.tree = make_tree(self, ("nama", "file", "ukuran", "dipakai"),
                              ("Nama tampilan", "Nama file", "Ukuran", "Dipakai oleh"), (220, 260, 90, 110))
        bar = ttk.Frame(self)
        bar.pack(fill="x", pady=(6, 0))
        for text, cmd in (("+ Tambah file…", self.add), ("Ganti nama", self.rename), ("▶ Tes", self.test),
                          ("■ Stop", self.app.player.stop), ("Hapus", self.delete),
                          ("Buka folder audio", self.open_folder)):
            ttk.Button(bar, text=text, command=cmd).pack(side="left", padx=(0, 4))
        self.tree.bind("<Double-1>", lambda e: self.test())
        self.refresh()

    def refresh(self):
        self.tree.delete(*self.tree.get_children())
        for a in self.db.list_audio():
            p = self.db.audio_path(a["filename"])
            size = f"{os.path.getsize(p) / 1024:.0f} KB" if os.path.exists(p) else "⚠ hilang"
            self.tree.insert("", "end", iid=str(a["id"]), values=(
                a["name"], a["filename"], size, f"{self.db.audio_usage(a['id'])} bel"))

    def add(self):
        paths = filedialog.askopenfilenames(parent=self.winfo_toplevel(), title="Pilih file bel (bisa banyak)",
                                            filetypes=[("Audio", "*.mp3 *.wav"), ("Semua file", "*.*")])
        for p in paths:
            try:
                dbmod.import_audio_file(self.db, p)
            except OSError as e:
                error(self.winfo_toplevel(), "Gagal menyalin", f"{p}\n{e}")
        self.refresh()

    def rename(self):
        aid = selected_id(self.tree)
        if not aid:
            return
        a = self.db.get_audio(aid)
        name = simpledialog.askstring("Ganti nama", "Nama baru:", initialvalue=a["name"],
                                      parent=self.winfo_toplevel())
        if name and name.strip():
            self.db.rename_audio(aid, name.strip())
            self.refresh()

    def test(self):
        aid = selected_id(self.tree)
        if aid:
            a = self.db.get_audio(aid)
            self.app.player.play(PlayRequest(title=f"Tes: {a['name']}", path=self.db.audio_path(a["filename"]),
                                             source="tes"))

    def delete(self):
        aid = selected_id(self.tree)
        if not aid:
            return
        a = self.db.get_audio(aid)
        used = self.db.audio_usage(aid)
        msg = f"Hapus audio '{a['name']}'?"
        if used:
            msg += f"\n\n⚠ Dipakai oleh {used} bel. Bel tersebut akan kehilangan audionya."
        if confirm(self.winfo_toplevel(), "Hapus audio", msg):
            self.db.delete_audio(aid)
            try:
                os.remove(self.db.audio_path(a["filename"]))
            except OSError:
                pass
            self.refresh()

    def open_folder(self):
        if config.IS_WINDOWS:
            os.startfile(config.SOUNDS_DIR)
        else:
            info(self.winfo_toplevel(), "Folder audio", config.SOUNDS_DIR)
