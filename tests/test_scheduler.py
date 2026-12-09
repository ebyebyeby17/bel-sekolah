"""Tes logika penjadwal. Jalankan:  python -m unittest discover -s tests -v"""
import datetime as dt
import os
import queue
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import db as dbmod  # noqa: E402
from app import scheduler as sch  # noqa: E402

RABU = dt.date(2026, 12, 9)  # hari Rabu


def bell(id_, pid, time, days="1111111", name=None):
    return {"id": id_, "profile_id": pid, "name": name or f"Bel {time}", "time": time, "days": days,
            "enabled": 1, "audio_id": 1, "play_mode": "once", "repeat_count": 1, "duration_min": 1}


REG = {"id": 1, "name": "Reguler", "kind": "regular", "enabled": 1, "priority": 0}
UJIAN = {"id": 2, "name": "Ujian", "kind": "event", "enabled": 1, "priority": 10, "mode": "override",
         "start_date": "2026-12-07", "end_date": "2026-12-12", "start_time": "07:00", "end_time": "10:00"}
UPACARA = {"id": 3, "name": "Upacara", "kind": "event", "enabled": 1, "priority": 5, "mode": "merge",
           "start_date": "2026-12-09", "end_date": "2026-12-09", "start_time": "", "end_time": ""}


class ResolveTests(unittest.TestCase):
    def setUp(self):
        self.bells = {1: [bell(1, 1, "07:00"), bell(2, 1, "09:00"), bell(3, 1, "12:00"),
                          bell(4, 1, "13:00", days="0000011")],
                      2: [bell(10, 2, "07:30"), bell(11, 2, "09:30")],
                      3: [bell(20, 3, "06:45"), bell(21, 3, "12:00", name="Upacara siang")]}

    def times(self, occs):
        return [(o.when.strftime("%H:%M"), o.profile["name"]) for o in occs]

    def test_regular_only_respects_weekday(self):
        r = sch.resolve_day(RABU, [REG], self.bells, 1)
        self.assertEqual(self.times(r), [("07:00", "Reguler"), ("09:00", "Reguler"), ("12:00", "Reguler")])

    def test_event_override_inside_time_window(self):
        r = sch.resolve_day(RABU, [REG, UJIAN], self.bells, 1)
        self.assertEqual(self.times(r), [("07:30", "Ujian"), ("09:30", "Ujian"), ("12:00", "Reguler")])

    def test_merge_adds_and_wins_same_minute(self):
        r = sch.resolve_day(RABU, [REG, UPACARA], self.bells, 1)
        self.assertIn(("06:45", "Upacara"), self.times(r))
        self.assertIn(("12:00", "Upacara"), self.times(r))
        self.assertNotIn(("12:00", "Reguler"), self.times(r))

    def test_event_outside_date_ignored(self):
        r = sch.resolve_day(dt.date(2026, 12, 14), [REG, UJIAN], self.bells, 1)
        self.assertTrue(all(p == "Reguler" for _, p in self.times(r)))

    def test_active_profile_label(self):
        self.assertEqual(sch.active_profile_at(dt.datetime(2026, 12, 9, 8, 0), [REG, UJIAN], 1)["name"], "Ujian")
        self.assertEqual(sch.active_profile_at(dt.datetime(2026, 12, 9, 11, 0), [REG, UJIAN], 1)["name"], "Reguler")

    def test_validate_detects_clash(self):
        bells = {1: [bell(1, 1, "07:00"), bell(2, 1, "07:00")]}
        w = sch.validate([REG], bells)
        self.assertTrue(any("Bentrok" in x for x in w))


class FakePlayer:
    def __init__(self):
        self.played = []

    def play(self, req):
        self.played.append(req.title)


class EngineTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.db = dbmod.Database(os.path.join(self.tmp, "t.db"))
        aid = self.db.add_audio("x", "x.wav")
        pid = self.db.save_profile({"name": "Reguler", "kind": "regular"})
        self.db.set("active_regular_id", pid)
        for t in ("07:00", "07:01", "09:00"):
            self.db.save_bell({"profile_id": pid, "name": f"Bel {t}", "time": t, "days": "1111111",
                               "audio_id": aid})
        self.player = FakePlayer()
        self.eng = sch.SchedulerEngine(self.db, self.player, queue.Queue())

    def statuses(self):
        return {h["bell_name"]: h["status"] for h in self.db.list_history()}

    def run_ticks(self, start, seconds, step=1):
        t = start
        for _ in range(0, seconds, step):
            self.eng.tick(t)
            t += dt.timedelta(seconds=step)

    def test_fires_exactly_once(self):
        self.run_ticks(dt.datetime(2026, 12, 9, 6, 59, 50), 30)
        self.assertEqual(self.player.played, ["Bel 07:00"])
        # restart aplikasi: mesin baru dengan cek terakhir lama tidak memutar ulang
        eng2 = sch.SchedulerEngine(self.db, self.player, queue.Queue())
        eng2.last_check = dt.datetime(2026, 12, 9, 6, 59)
        eng2.tick(dt.datetime(2026, 12, 9, 7, 0, 20))
        self.assertEqual(self.player.played, ["Bel 07:00"])

    def test_lag_still_fires(self):
        self.eng.tick(dt.datetime(2026, 12, 9, 6, 59, 58))
        self.eng.tick(dt.datetime(2026, 12, 9, 7, 0, 7))  # thread tertunda 9 detik
        self.assertEqual(self.player.played, ["Bel 07:00"])

    def test_wake_from_sleep(self):
        self.eng.tick(dt.datetime(2026, 12, 9, 6, 0, 0))
        self.eng.tick(dt.datetime(2026, 12, 9, 7, 1, 30))  # bangun 07:01:30
        self.assertEqual(self.player.played, ["Bel 07:01"])
        self.assertEqual(self.statuses()["Bel 07:00"], "terlewati")
        self.eng.tick(dt.datetime(2026, 12, 9, 9, 5, 0))   # sleep lagi, bangun 09:05 (> toleransi)
        self.assertEqual(self.player.played, ["Bel 07:01"])
        self.assertEqual(self.statuses()["Bel 09:00"], "terlewati")

    def test_clock_backwards_no_refire(self):
        self.eng.tick(dt.datetime(2026, 12, 9, 6, 59, 59))
        self.eng.tick(dt.datetime(2026, 12, 9, 7, 0, 0))
        self.eng.tick(dt.datetime(2026, 12, 9, 6, 50, 0))  # jam disetel mundur
        self.run_ticks(dt.datetime(2026, 12, 9, 6, 59, 58), 5)
        self.assertEqual(self.player.played, ["Bel 07:00"])

    def test_power_task_queued(self):
        self.db.save_power_task({"action": "shutdown", "time": "15:00", "days": "1111111"})
        self.eng.tick(dt.datetime(2026, 12, 9, 14, 59, 59))
        self.eng.tick(dt.datetime(2026, 12, 9, 15, 0, 1))
        self.assertEqual(self.eng.ui_queue.get_nowait()[0], "power")

    def test_next_occurrence(self):
        o = self.eng.next_occurrence(dt.datetime(2026, 12, 9, 7, 30))
        self.assertEqual(o.bell["name"], "Bel 09:00")
        o = self.eng.next_occurrence(dt.datetime(2026, 12, 9, 22, 0))
        self.assertEqual(o.when, dt.datetime(2026, 12, 10, 7, 0))


if __name__ == "__main__":
    unittest.main()
