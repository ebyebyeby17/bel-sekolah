"""Mode tangkapan layar otomatis:  BelSekolah.exe --screenshot <folder>

Dipakai di server Windows GitHub: memotret layar jam, setiap halaman pengaturan, formulir, dan
pemilih jam/tanggal tanpa ada yang menekan tombol. Hasilnya dipakai untuk memeriksa tampilan.
"""
import logging
import os

log = logging.getLogger(__name__)


def find(widget, cls):
    out = []
    for ch in widget.winfo_children():
        if isinstance(ch, cls):
            out.append(ch)
        out.extend(find(ch, cls))
    return out


def run(app, out_dir):
    from PIL import ImageGrab

    from .ui import forms, kit, pages
    from .ui.widgets import ask_pin

    os.makedirs(out_dir, exist_ok=True)
    root = app.root
    count = [0]

    def grab(name, widget=None):
        root.update_idletasks()
        root.update()
        if widget is None:
            im = ImageGrab.grab()
        else:
            w = widget.winfo_toplevel()
            x, y = w.winfo_rootx(), w.winfo_rooty()
            im = ImageGrab.grab(bbox=(x, y, x + w.winfo_width(), y + w.winfo_height()))
        count[0] += 1
        im.save(os.path.join(out_dir, f"{count[0]:02d}_{name}.png"))
        log.info("Tangkapan layar %s", name)

    def dialog():
        w = root.grab_current()
        return w.winfo_toplevel() if w is not None and w is not root else None

    def chain(steps, done=None):
        """Jalankan langkah berurutan; tiap langkah (jeda_ms, fungsi)."""
        def go(i):
            if i >= len(steps):
                if done:
                    root.after(10, done)
                return
            delay, fn = steps[i]

            def run_one():
                try:
                    fn()
                except Exception:
                    log.exception("Langkah gagal: %s", getattr(fn, "__name__", fn))
                root.after(10, lambda: go(i + 1))
            root.after(delay, run_one)
        go(0)

    def blocking(open_fn, inside):
        """Buka dialog modal, lalu jalankan langkah 'inside' selama dialog terbuka; dialog ditutup di akhir."""
        def fn():
            chain(inside + [(300, lambda: dialog() and dialog().destroy())])
            open_fn()
        return fn

    sw = lambda: app.settings_win  # noqa: E731

    def page(key, name, scroll=False):
        steps = [(100, lambda: sw().show(key)), (1000, lambda: grab(f"pengaturan_{name}", sw().win))]
        if scroll:
            steps += [(100, lambda: sw().scroll.cv.yview_moveto(1.0)), (700, lambda: grab(f"pengaturan_{name}_bawah", sw().win))]
        return steps

    def first_bell_dialog():
        s = sw()
        prof = app.db.get_profile(s.sched_sel)
        forms.bell_dialog(s.win, app, prof, app.db.list_bells(prof["id"])[0])

    def open_time_picker():
        tf = find(dialog(), kit.TimeField)[0]
        tf.open_picker()

    def pick_hour():
        pop = [w for w in dialog().winfo_children() if isinstance(w, kit.Popover)][0]
        btns = find(pop, kit.Button)
        btns[7].command()  # pilih jam 07, lalu panel menit terbuka

    def close_popovers():
        for w in dialog().winfo_children():
            if isinstance(w, kit.Popover):
                w.close()

    def mode_count():
        seg = [w for w in find(dialog(), kit.Segmented) if any(k == "count" for k, _ in w.options)][0]
        seg._choose("count")

    def open_date_picker():
        find(dialog(), kit.DateField)[0].open_picker()

    def open_select():
        find(dialog(), kit.Select)[0].open()

    steps = [
        (3000, lambda: grab("layar_jam_terang")),
        (300, app.toggle_theme),
        (1500, lambda: grab("layar_jam_gelap")),
        (300, app.toggle_theme),
        (800, app.open_settings),
    ]
    steps += page("schedule", "1_jadwal", scroll=True)
    steps += page("audio", "2_audio")
    steps += page("power", "3_auto_on_off", scroll=True)
    steps += page("system", "4_sistem", scroll=True)
    steps += page("display", "5_tampilan", scroll=True)
    steps += page("history", "6_riwayat", scroll=True)
    steps += page("exit", "7_keluar")
    steps += [
        (300, lambda: sw().show("schedule")),
        (800, blocking(first_bell_dialog, [
            (1500, lambda: grab("formulir_bel", dialog())),
            (200, mode_count), (700, lambda: grab("formulir_bel_ulang", dialog())),
            (200, open_time_picker), (900, lambda: grab("pemilih_jam")),
            (200, pick_hour), (900, lambda: grab("pemilih_menit")),
            (200, close_popovers), (200, open_select), (900, lambda: grab("pilihan_suara")),
            (200, close_popovers)])),
        (500, blocking(lambda: forms.profile_dialog(sw().win, app.db, "event"), [
            (1500, lambda: grab("formulir_event", dialog())),
            (200, open_date_picker), (900, lambda: grab("pemilih_tanggal")), (200, close_popovers)])),
        (500, blocking(lambda: forms.power_dialog(sw().win, app.db), [
            (1500, lambda: grab("formulir_auto_off", dialog()))])),
        (500, blocking(lambda: forms.preview_dialog(sw().win, app), [
            (1500, lambda: grab("pratinjau_jadwal", dialog()))])),
        (500, blocking(lambda: kit.confirm(sw().win, "Hapus bel?", "Bel \"Bel Masuk\" pukul 07:00 akan dihapus.",
                                           "Hapus", danger=True), [
            (1200, lambda: grab("konfirmasi_hapus", dialog()))])),
        (500, blocking(lambda: ask_pin(sw().win), [(1200, lambda: grab("papan_pin", dialog()))])),
        (500, lambda: app.run_power_countdown({"action": "shutdown", "countdown_sec": 30}, dry_run=True)),
        (1500, lambda: grab("hitung_mundur_auto_off", dialog())),
        (200, lambda: dialog() and dialog().destroy()),
        (500, lambda: sw().close()),
        (1500, lambda: grab("layar_jam_setelah_pengaturan")),
        # mode gelap untuk jendela pengaturan & formulir
        (300, app.toggle_theme),
        (800, app.open_settings),
    ]
    steps += page("schedule", "gelap_1_jadwal")
    steps += page("display", "gelap_5_tampilan")
    steps += [
        (300, lambda: sw().show("schedule")),
        (800, blocking(first_bell_dialog, [
            (1500, lambda: grab("gelap_formulir_bel", dialog())),
            (200, open_time_picker), (900, lambda: grab("gelap_pemilih_jam"))])),
        (500, lambda: sw().close()),
        (300, app.toggle_theme),
    ]
    # ---------------------------------------------------------- uji fungsi (bukan hanya tampilan)
    results = []

    def check(name, ok):
        results.append(f"{'LULUS' if ok else 'GAGAL'}  {name}")
        log.info("UJI FUNGSI %s: %s", name, "LULUS" if ok else "GAGAL")

    def click(text):
        b = [b for b in find(dialog(), kit.Button) if b.text == text][0]
        b.command()

    def fill_bell():
        find(dialog(), kit.TextField)[0].set("Uji Otomatis")
        find(dialog(), kit.TimeField)[0].set("11:11")

    def fill_event():
        find(dialog(), kit.TextField)[0].set("Event Uji")
        dfs = find(dialog(), kit.DateField)
        dfs[0].set("2026-12-14")
        dfs[1].set("2026-12-16")

    xl_good, xl_bad = [None], [None]

    def prepare_excel():
        from openpyxl import load_workbook
        from . import transfer
        good = os.path.join(out_dir, "uji_jadwal.xlsx")
        st = transfer.export_xlsx(app.db, good)
        check("ekspor Excel membuat file + folder suara",
              os.path.exists(good) and os.path.isdir(transfer.suara_dir(good)) and st["bel"] > 0)
        wb = load_workbook(good)
        ws = wb["Bel"]
        r = st["bel"] + 2
        for c, v in enumerate(["Jadwal Reguler", "14:15", "Bel Uji Excel", "Sen-Jum", "Bel Sekolah", "1 kali",
                               None, None, 100, "Ya"], start=1):
            ws.cell(r, c, v)
        wb.save(good)
        xl_good[0] = good
        bad = os.path.join(out_dir, "uji_salah.xlsx")
        wb = load_workbook(good)
        ws = wb["Bel"]
        for c, v in enumerate(["Jadwal Reguler", "7 pagi", "Istirahat", "Libur", "Suara Hilang", "1 kali"], start=1):
            ws.cell(r + 1, c, v)
        wb.save(bad)
        xl_bad[0] = bad

    def toggle_setting():
        sw().show("system")
        before = app.db.get("volume_restore")
        # urutan sakelar: autostart, fullscreen, kiosk, keep_awake, volume_guard, volume_restore
        find(sw().win, kit.Switch)[5].toggle()
        check("sakelar pengaturan langsung tersimpan", bool(app.db.get("volume_restore")) != bool(before))

    def rename_school():
        sw().show("display")  # sw() bisa berganti objek setelah simpan; ambil ulang
        tf = find(sw().win, kit.TextField)[0]
        tf.set("Nama Uji")
        tf._commit()
        check("nama sekolah tersimpan", app.db.get("school_name") == "Nama Uji")
        app.db.set("school_name", "SMP Negeri 8 Jakarta")

    steps += [
        (500, app.open_settings),
        (500, lambda: sw().show("schedule")),
        (500, blocking(lambda: forms.bell_dialog(sw().win, app, app.db.get_profile(sw().sched_sel)), [
            (1000, fill_bell), (300, lambda: click("Simpan"))])),
        (300, lambda: check("tambah bel lewat formulir",
                            any(b["name"] == "Uji Otomatis" and b["time"] == "11:11" for b in app.db.list_bells()))),
        (300, lambda: check("bel baru masuk jadwal hari ini",
                            any(o.bell["name"] == "Uji Otomatis" for o in
                                app.engine.occurrences_for(__import__("datetime").date(2026, 12, 9))))),
        (500, blocking(lambda: forms.profile_dialog(sw().win, app.db, "event"), [
            (1000, fill_event), (300, lambda: click("Simpan"))])),
        (300, lambda: check("tambah event lewat formulir",
                            any(p["name"] == "Event Uji" and p["start_date"] == "2026-12-14"
                                for p in app.db.list_profiles()))),
        (500, blocking(lambda: forms.power_dialog(sw().win, app.db), [(1000, lambda: click("Simpan"))])),
        (300, lambda: check("tambah jadwal Auto-OFF", len(app.db.list_power_tasks()) == 1)),
        (300, lambda: sw().show("schedule")),
        (300, prepare_excel),
        (500, blocking(lambda: pages.xl_import(sw(), xl_bad[0]), [
            (1500, lambda: grab("impor_excel_ada_kesalahan", dialog()))])),
        (500, blocking(lambda: pages.xl_import(sw(), xl_good[0]), [
            (1500, lambda: grab("impor_excel_konfirmasi", dialog())), (300, lambda: click("Ganti jadwal"))])),
        (500, lambda: check("impor Excel menambah bel dari file",
                            any(b["name"] == "Bel Uji Excel" and b["time"] == "14:15" for b in app.db.list_bells()))),
        (300, lambda: check("impor Excel membuat cadangan jadwal lama",
                            os.path.isdir(os.path.join(__import__("app.config", fromlist=["x"]).DATA_DIR, "cadangan")))),
        (1000, lambda: grab("pengaturan_setelah_impor_excel", sw().win)),
        (500, toggle_setting),
        (500, rename_school),
        (300, lambda: sw().close()),
        (300, lambda: open(os.path.join(out_dir, "uji_fungsi.txt"), "w").write("\n".join(results) + "\n")),
    ]
    chain(steps, done=lambda: app.quit_app(confirmed=True))
    root.after(300_000, lambda: app.quit_app(confirmed=True))  # pengaman
