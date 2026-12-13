"""Tes ekspor-impor Excel:  python -m unittest tests.test_transfer -v"""
import datetime as dt
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app import db as dbmod  # noqa: E402
from app import transfer as tr  # noqa: E402


def make_db(tmp, name):
    d = dbmod.Database(os.path.join(tmp, name))
    return d


class ParseTests(unittest.TestCase):
    def test_time(self):
        self.assertEqual(tr.parse_time("7:05"), "07:05")
        self.assertEqual(tr.parse_time("07.30"), "07:30")
        self.assertEqual(tr.parse_time("0730"), "07:30")
        self.assertEqual(tr.parse_time(dt.time(13, 0)), "13:00")
        self.assertEqual(tr.parse_time(0.5), "12:00")
        with self.assertRaises(ValueError):
            tr.parse_time("25:00")

    def test_days(self):
        self.assertEqual(tr.parse_days("Sen-Jum"), "1111100")
        self.assertEqual(tr.parse_days("Senin – Sabtu"), "1111110")
        self.assertEqual(tr.parse_days("Setiap hari"), "1111111")
        self.assertEqual(tr.parse_days("Sen, Rab, Jum"), "1010100")
        self.assertEqual(tr.parse_days("Jumat dan Sabtu"), "0000110")
        with self.assertRaises(ValueError):
            tr.parse_days("Libur")

    def test_mode_date_yes(self):
        self.assertEqual(tr.parse_mode("Ulang beberapa kali"), "count")
        self.assertEqual(tr.parse_mode("Ulang selama"), "duration")
        self.assertEqual(tr.parse_mode(""), "once")
        self.assertEqual(tr.parse_date("14/12/2026"), "2026-12-14")
        self.assertEqual(tr.parse_date(dt.datetime(2026, 12, 14)), "2026-12-14")
        self.assertFalse(tr.parse_yes("Tidak"))


class RoundTripTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.snd = os.path.join(self.tmp, "src.wav")
        open(self.snd, "wb").write(b"RIFF0000WAVE")

    def test_export_import_to_other_computer(self):
        from app import config
        config.SOUNDS_DIR = os.path.join(self.tmp, "snd1")
        os.makedirs(config.SOUNDS_DIR)
        a = make_db(self.tmp, "a.db")
        aid = dbmod.import_audio_file(a, self.snd, "Bel Khusus")
        reg = a.save_profile({"name": "Reguler", "kind": "regular"})
        a.set("active_regular_id", reg)
        ev = a.save_profile({"name": "Ujian", "kind": "event", "start_date": "2026-12-14", "end_date": "2026-12-18",
                             "start_time": "07:00", "end_time": "10:00", "mode": "override", "priority": 20})
        a.save_bell({"profile_id": reg, "name": "Masuk", "time": "07:00", "days": "1111110", "audio_id": aid,
                     "play_mode": "count", "repeat_count": 3})
        a.save_bell({"profile_id": ev, "name": "Mulai ujian", "time": "07:30", "days": "1111111", "audio_id": aid,
                     "play_mode": "duration", "duration_min": 1.5})
        a.save_power_task({"action": "sleep", "time": "15:30", "days": "1111100"})
        x = os.path.join(self.tmp, "Jadwal Bel.xlsx")
        stats = tr.export_xlsx(a, x)
        self.assertEqual((stats["profil"], stats["bel"], stats["auto_off"], stats["suara"]), (2, 2, 1, 1))

        # komputer 2: belum punya suara "Bel Khusus" -> diambil dari folder suara
        config.SOUNDS_DIR = os.path.join(self.tmp, "snd2")
        config.DATA_DIR = self.tmp
        os.makedirs(config.SOUNDS_DIR)
        b = make_db(self.tmp, "b.db")
        old = b.save_profile({"name": "Lama", "kind": "regular"})
        b.save_bell({"profile_id": old, "name": "Lama", "time": "06:00", "days": "1111111"})
        b.claim_fire("k1", "x", "y", "z", "berhasil")
        plan, errors = tr.read_xlsx(b, x)
        self.assertEqual(errors, [])
        self.assertEqual(plan["new_sounds"], ["Bel Khusus"])
        backup = tr.apply_plan(b, plan)
        self.assertTrue(os.path.exists(backup))
        names = sorted(p["name"] for p in b.list_profiles())
        self.assertEqual(names, ["Reguler", "Ujian"])
        bells = {bb["name"]: bb for bb in b.list_bells()}
        self.assertEqual(bells["Masuk"]["repeat_count"], 3)
        self.assertEqual(bells["Mulai ujian"]["duration_min"], 1.5)
        self.assertEqual(bells["Masuk"]["audio_name"], "Bel Khusus")
        self.assertEqual(b.get_profile(b.get("active_regular_id"))["name"], "Reguler")
        self.assertEqual(b.list_power_tasks()[0]["action"], "sleep")
        self.assertEqual(len(b.list_history()), 1)  # riwayat tidak disentuh

    def test_errors_reported_and_nothing_changed(self):
        from openpyxl import load_workbook
        from app import config
        config.SOUNDS_DIR = os.path.join(self.tmp, "snd3")
        os.makedirs(config.SOUNDS_DIR)
        a = make_db(self.tmp, "c.db")
        aid = dbmod.import_audio_file(a, self.snd, "Bel A")
        reg = a.save_profile({"name": "Reguler", "kind": "regular"})
        a.save_bell({"profile_id": reg, "name": "Masuk", "time": "07:00", "days": "1111100", "audio_id": aid})
        x = os.path.join(self.tmp, "salah.xlsx")
        tr.export_xlsx(a, x, copy_sounds=False)
        wb = load_workbook(x)
        ws = wb["Bel"]
        for r, row in ((3, ["Reguler", "7 pagi", "Istirahat", "Sen-Jum", "Bel A", "1 kali", None, None, 100, "Ya"]),
                       (4, ["Tidak Ada", "10:00", "Pulang", "Libur", "Suara Hilang", "1 kali", None, None, 100, "Ya"])):
            for c, v in enumerate(row, start=1):
                ws.cell(r, c, v)
        wb.save(x)
        plan, errors = tr.read_xlsx(a, x)
        self.assertIsNone(plan)
        text = "\n".join(errors)
        self.assertIn("baris 3", text)
        self.assertIn("Jam \"7 pagi\"", text)
        self.assertIn("Profil \"Tidak Ada\"", text)
        self.assertIn("Hari \"Libur\"", text)
        self.assertIn("Suara Hilang", text)
        self.assertEqual(len(a.list_bells()), 1)


if __name__ == "__main__":
    unittest.main()
