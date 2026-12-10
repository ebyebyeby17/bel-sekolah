"""Titik masuk aplikasi Bel Sekolah Otomatis.

Jalankan:   pythonw main.py           (tanpa jendela konsol)
            python  main.py           (dengan konsol, untuk melihat pesan kesalahan)
            python  main.py --reset-pin   (hapus PIN jika lupa)
"""
import logging
import sys
import traceback


def main():
    from app import config, winsys
    from app.main_app import BellApp, setup_logging

    setup_logging()

    if "--reset-pin" in sys.argv:
        from app.db import Database
        Database().set("pin_hash", "")
        print("PIN pengaturan sudah dihapus. Jalankan aplikasi seperti biasa.")
        return

    if not winsys.acquire_single_instance():
        logging.info("Aplikasi sudah berjalan; instance kedua ditutup.")
        return

    try:
        app = BellApp()
        if "--smoke" in sys.argv:  # uji cepat: buka aplikasi 8 detik lalu tutup
            app.root.after(8000, lambda: app.quit_app(confirmed=True))
        if "--screenshot" in sys.argv:
            from app import screenshot
            i = sys.argv.index("--screenshot")
            out = sys.argv[i + 1] if len(sys.argv) > i + 1 else "screenshots"
            screenshot.run(app, out)
        app.run()
    except Exception:
        logging.critical("Kesalahan fatal:\n%s", traceback.format_exc())
        if "--smoke" in sys.argv:  # uji cepat: buka aplikasi 8 detik lalu tutup
            app.root.after(8000, lambda: app.quit_app(confirmed=True))
        if "--screenshot" in sys.argv:
            raise
        try:
            import tkinter as tk
            from tkinter import messagebox
            r = tk.Tk()
            r.withdraw()
            messagebox.showerror(config.APP_NAME, "Terjadi kesalahan fatal. Detail tersimpan di:\n" + config.LOG_PATH)
        except Exception:
            pass
        raise


if __name__ == "__main__":
    main()
