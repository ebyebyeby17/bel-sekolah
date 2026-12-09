"""Mode tangkapan layar otomatis:  BelSekolah.exe --screenshot <folder>

Dipakai di server Windows GitHub untuk memotret layar jam, setiap tab pengaturan, dan setiap
formulir, tanpa ada yang menekan tombol. Hasilnya dipakai untuk memeriksa tampilan sebelum dipakai.
"""
import logging
import os

log = logging.getLogger(__name__)


def run(app, out_dir):
    from PIL import ImageGrab

    os.makedirs(out_dir, exist_ok=True)
    root = app.root
    steps = []
    count = [0]

    def grab(name, widget=None):
        root.update_idletasks()
        root.update()
        if widget is None:
            im = ImageGrab.grab()
        else:
            x, y = widget.winfo_rootx(), widget.winfo_rooty()
            im = ImageGrab.grab(bbox=(x, y, x + widget.winfo_width(), y + widget.winfo_height()))
        count[0] += 1
        path = os.path.join(out_dir, f"{count[0]:02d}_{name}.png")
        im.save(path)
        log.info("Tangkapan layar: %s", path)

    def grab_dialog(name):
        def cb():
            w = root.grab_current()
            if w is not None and w is not root:
                grab(name, w.winfo_toplevel())
                w.winfo_toplevel().destroy()
        return cb

    def step(delay):
        def deco(fn):
            steps.append((delay, fn))
            return fn
        return deco

    @step(3000)
    def _main_light():
        grab("layar_jam_terang")

    @step(800)
    def _main_dark():
        app.toggle_theme()

    @step(1500)
    def _grab_dark():
        grab("layar_jam_gelap")
        app.toggle_theme()

    @step(1000)
    def _open_settings():
        app.open_settings()

    tabs = ["jadwal_event", "audio", "auto_on_off", "sistem_keamanan", "tampilan", "riwayat", "keluar"]
    for i, name in enumerate(tabs):
        def _tab(i=i, name=name):
            sw = app.settings_win
            sw.nb.select(i)
        steps.append((1200, _tab))

        def _g(name=name):
            grab(f"pengaturan_{name}", app.settings_win.win)
        steps.append((900, _g))

    @step(800)
    def _dlg_bell():
        sw = app.settings_win
        sw.nb.select(0)
        t = sw.tabs["schedule"]
        kids = t.btree.get_children()
        if kids:
            t.btree.selection_set(kids[0])
        root.after(1500, grab_dialog("formulir_bel"))
        t.edit_bell()

    @step(800)
    def _dlg_event():
        t = app.settings_win.tabs["schedule"]
        root.after(1500, grab_dialog("formulir_event"))
        t.add_profile("event")

    @step(800)
    def _dlg_power():
        sw = app.settings_win
        sw.nb.select(2)
        root.after(1500, grab_dialog("formulir_auto_off"))
        sw.tabs["power"].add()

    @step(800)
    def _dlg_preview():
        sw = app.settings_win
        sw.nb.select(0)
        sw.tabs["schedule"].preview()

    @step(1500)
    def _grab_preview():
        grab_dialog("pratinjau_jadwal")()

    @step(800)
    def _dlg_pin():
        from .ui.widgets import ask_pin
        root.after(1500, grab_dialog("papan_pin"))
        ask_pin(app.settings_win.win)

    @step(800)
    def _countdown():
        app.run_power_countdown({"action": "shutdown", "countdown_sec": 30}, dry_run=True)

    @step(1500)
    def _grab_countdown():
        grab_dialog("hitung_mundur_auto_off")()

    @step(800)
    def _close_settings():
        app.settings_win.close()
        from .audio import PlayRequest
        a = app.db.list_audio()
        if a:
            app.player.play(PlayRequest(title="Bel Masuk", path=app.db.audio_path(a[0]["filename"]),
                                        mode="count", count=3, gap_sec=2, source="jadwal"))

    @step(1200)
    def _grab_ringing():
        grab("layar_jam_saat_bel_berbunyi")
        app.player.stop()

    @step(2500)
    def _grab_after():
        grab("layar_jam_setelah_bel")

    @step(500)
    def _quit():
        app.quit_app(confirmed=True)

    def run_step(i):
        if i >= len(steps):
            return
        delay, fn = steps[i]

        def go():
            try:
                fn()
            except Exception:
                log.exception("Langkah tangkapan layar gagal: %s", fn.__name__)
            root.after(10, lambda: run_step(i + 1))
        root.after(delay, go)

    run_step(0)
    root.after(180_000, lambda: app.quit_app(confirmed=True))  # pengaman
