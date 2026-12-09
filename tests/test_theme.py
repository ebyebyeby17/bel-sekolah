"""Kontras WCAG AA untuk semua palet (antislop R-25). Teks normal 4.5:1, ring fokus & batas 3:1."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app.ui.theme import PRESETS, contrast, palette  # noqa: E402


class ContrastTests(unittest.TestCase):
    def test_all_palettes(self):
        for preset in PRESETS:
            for mode in ("light", "dark"):
                p = palette(preset, mode)
                text_pairs = [("ink", "bg"), ("ink", "surface"), ("muted", "bg"), ("muted", "surface"),
                              ("alert_text", "bg"), ("alert_text", "surface"),
                              ("on_alert", "alert"), ("on_alert_muted", "alert")]
                for fg, bg in text_pairs:
                    r = contrast(p[fg], p[bg])
                    self.assertGreaterEqual(r, 4.5, f"{preset}/{mode}: {fg} di atas {bg} = {r:.2f}")
                for fg, bg in (("ink", "field"), ("muted", "field"), ("on_brand", "brand"), ("ok_text", "surface"),
                               ("ink", "seg_on"), ("muted", "seg_track"), ("brand", "surface")):
                    r = contrast(p[fg], p[bg])
                    self.assertGreaterEqual(r, 4.5, f"{preset}/{mode}: {fg} di atas {bg} = {r:.2f}")
                for fg, bg in (("brand", "bg"), ("on_alert", "alert"), ("control_off", "surface"),
                               ("brand", "field")):
                    self.assertGreaterEqual(contrast(p[fg], p[bg]), 3.0, f"{preset}/{mode}: {fg}/{bg}")

    def test_stop_button(self):
        for bg in ("#FFFFFF", "#FFE3E6"):
            self.assertGreaterEqual(contrast("#B3142A", bg), 4.5)


if __name__ == "__main__":
    unittest.main()
