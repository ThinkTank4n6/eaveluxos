# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""4.45.11: Advent and Lent (added by John Elsbree, pull request #6) are seasons:
they rank under the single holidays inside them, the Holidays panel shows
Advent's length as a number, and the morning note says "It's Lent"."""
import json
import subprocess
import sys
import threading
import time
import unittest
from datetime import date
from pathlib import Path

from eaveluxos import holidays as H
from tests.test_holidays319 import HolidayRules, settings
from tests.test_local43 import ServerBase

try:
    from playwright.sync_api import sync_playwright
except ImportError:            # pragma: no cover
    sync_playwright = None

HERE = Path(__file__).resolve().parent


def picked(*keys, **more):
    s = settings()
    s["holidays"] = {"enabled": True, "list": [{"key": k, "effects": ["warm_white"], "on": "17:00", "off": "23:00"} for k in keys], **more}
    return s


class Ranks(unittest.TestCase):
    setUp, ctrl, at = HolidayRules.setUp, HolidayRules.ctrl, HolidayRules.at

    def test_which_are_seasons(self):
        self.assertEqual({k for k in H.HOLIDAYS if H.is_season(k)}, {"advent", "lent"})
        self.assertLess(H.COUNTRY_PRIORITY, H.SEASON_PRIORITY)
        self.assertLess(H.SEASON_PRIORITY, H.HOLIDAY_PRIORITY)
        c = self.ctrl(picked("lent", "hanukkah", "kwanzaa", "advent", "easter"))
        self.assertEqual({r.holiday: (r.priority, r.season) for r in c.cfg.schedule.rules if r.holiday},
                         {"Lent": (208, True), "Advent": (208, True), "Hanukkah": (210, False), "Kwanzaa": (210, False),
                          "Easter": (210, False)})

    def test_1_the_day_inside_a_season_wins_whatever_the_order(self):
        for keys in (("lent", "st_patricks"), ("st_patricks", "lent")):
            c = self.ctrl(picked(*keys))
            self.assertEqual(self.at(c, 2027, 3, 17, 20).source, "St. Patrick's Day", keys)
            self.assertEqual(self.at(c, 2027, 3, 16, 20).source, "Lent", keys)
            self.assertEqual(self.at(c, 2027, 3, 18, 20).source, "Lent", keys)
        c = self.ctrl(picked("advent", "christmas_eve", "hanukkah"))
        self.assertEqual(self.at(c, 2026, 12, 24, 20).source, "Christmas Eve")
        self.assertEqual(self.at(c, 2026, 12, 5, 20).source, "Hanukkah", "its first night is the evening before Dec 5")
        self.assertEqual(self.at(c, 2026, 12, 20, 20).source, "Advent")
        self.assertEqual(self.at(c, 2026, 12, 25, 20).source, "Christmas season", "Advent ends on Christmas Eve")

    def test_1_the_standalone_repro(self):
        script = str(HERE / "repro_min_season_hides_holiday.py")
        run = lambda *a: subprocess.run([sys.executable, script, *a], capture_output=True, text=True, timeout=60).stdout
        self.assertIn("BUG:", run())
        self.assertIn("OK:", run("--fixed"))

    def test_a_season_still_beats_dated_rules_and_country_holidays(self):
        c = self.ctrl(picked("advent", country={"code": "CA", "effects": ["christmas"]}),
                      country_dates={"CA": [date(2026, 12, 10)]})
        self.assertEqual(self.at(c, 2026, 12, 9, 20).source, "Advent", "over the Christmas season rule (200)")
        self.assertEqual(self.at(c, 2026, 12, 10, 20).source, "Advent", "over a public holiday (205)")

    def test_the_morning_note_reads_as_a_season(self):
        c = self.ctrl(picked("advent", "thanksgiving"))
        self.at(c, 2026, 12, 1, 9, 0)
        self.assertEqual(len([e for e in c.events if "It's Advent: tonight's lights are" in e["msg"]]), 1)
        self.assertFalse([e for e in c.events if "Today is" in e["msg"]])
        self.assertTrue(c.status()["holiday"]["season"])
        c = self.ctrl(picked("advent", "thanksgiving"))
        self.at(c, 2026, 11, 26, 9, 0)
        self.assertEqual(len([e for e in c.events if "Today is Thanksgiving:" in e["msg"]]), 1)
        self.assertFalse(c.status()["holiday"]["season"])


class Panel(unittest.TestCase):
    def test_lengths_go_out_as_numbers(self):
        rows = {h["key"]: h for h in H.summary(date(2026, 12, 19), {})}
        json.dumps(list(rows.values()))
        self.assertEqual((rows["advent"]["nights"], rows["advent"]["nights_vary"], rows["advent"]["season"]), (26, True, True),
                         "this year's Advent: Nov 29 to Dec 24")
        self.assertEqual(H.summary(date(2026, 12, 26), {})[[h["key"] for h in H.summary(date(2026, 12, 26), {})].index("advent")]["nights"],
                         27, "the coming one: Nov 28 to Dec 24, 2027")
        self.assertEqual((rows["lent"]["nights"], rows["lent"]["nights_vary"], rows["lent"]["season"]), (44, False, True))
        self.assertEqual((rows["hanukkah"]["nights"], rows["hanukkah"]["nights_vary"], rows["hanukkah"]["season"]), (8, False, False))
        for h in rows.values():
            self.assertIsInstance(h["nights"], int, h["key"])
            self.assertGreaterEqual(h["nights"], 1, h["key"])

    def test_every_new_holiday_has_a_pattern_and_a_date(self):
        for key in ("advent", "election_day", "epiphany", "lent", "pentecost"):
            self.assertTrue(H.THEMES.get(key), key)
            for y in range(2026, 2040):
                self.assertEqual(len(H.occurrences(key, y)), 1, (key, y))


@unittest.skipIf(sync_playwright is None, "Playwright isn't installed")
class Page(ServerBase):
    def test_the_panel_shows_advents_length(self):
        from eaveluxos.server import make_server
        s = dict(self.app.store.settings)
        eff = next(iter(s["effects"]))
        s["holidays"] = {"enabled": True, "list": [{"key": "advent", "effects": [eff]}, {"key": "hanukkah", "effects": [eff]}]}
        self.app.store.save_settings(s)
        self.app.rebuild()
        srv = make_server(self.app, "127.0.0.1", 0)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        try:
            pw = sync_playwright().start()
            br = pw.chromium.launch()
        except Exception as e:
            self.skipTest(f"Chromium can't start: {e}")
        self.addCleanup(pw.stop)
        self.addCleanup(br.close)
        errs = []
        pg = br.new_page(viewport={"width": 1200, "height": 900})
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(f"http://localhost:{srv.server_address[1]}/#schedule")
        pg.wait_for_selector('[data-fold="holidays"]', timeout=20000)
        if "closed" in (pg.get_attribute('[data-fold="holidays"]', "class") or ""):
            pg.click('[data-fold="holidays"] .foldbar')
        pg.wait_for_selector("#holbox [data-holdel]", timeout=20000)
        for _ in range(100):
            text = pg.inner_text("#holbox")
            if "Advent" in text:
                break
            time.sleep(0.05)
        self.assertRegex(text, r"Christian · 2[2-8] nights this time")
        self.assertIn("Jewish · 8 nights", text)
        self.assertNotIn("8 nights this time", text)
        self.assertNotIn("end,", text)
        self.assertEqual(errs, [])


if __name__ == "__main__":
    unittest.main()
