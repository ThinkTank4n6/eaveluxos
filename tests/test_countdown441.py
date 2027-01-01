# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""4.41: countdowns, and birthdays from the calendar."""
import copy
import threading
import unittest
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from eaveluxos import calfeed, countdown as CD
from eaveluxos.catalog import mode_index
from eaveluxos.schedule import ConfigError

NY = ZoneInfo("America/New_York")
NYE = {"id": "newyear", "name": "New Year's Eve", "at": "new_year", "colors": ["#FFD700", "#FFFFFF"], "build": 10,
       "celebrate": 15, "enabled": True}


class Checked(unittest.TestCase):
    def test_good_and_defaults(self):
        c = CD.check([{"id": "a", "at": "2026-12-25T07:00", "build": 5, "celebrate": 30}])[0]
        self.assertEqual((c["name"], c["colors"]), ("Countdown", CD.NEW_YEAR_COLORS))
        self.assertEqual(CD.check([{"id": "n", "at": "new_year"}])[0]["name"], "New Year's Eve")

    def test_refused(self):
        for bad in ([{"id": "a", "at": "tomorrow"}], [{"id": "a", "at": "new_year", "build": 7}],
                    [{"id": "a", "at": "new_year", "colors": ["gold"]}], [{"at": "new_year"}],
                    [{"id": "a", "at": "new_year"}, {"id": "a", "at": "new_year"}]):
            with self.assertRaises(ConfigError):
                CD.check(bad)


class Timeline(unittest.TestCase):
    def test_the_next_new_year(self):
        self.assertEqual(CD.moment(NYE, datetime(2026, 12, 31, 23, 0, tzinfo=NY)), datetime(2027, 1, 1, tzinfo=NY))
        self.assertEqual(CD.moment(NYE, datetime(2027, 1, 1, 0, 10, tzinfo=NY)), datetime(2027, 1, 1, tzinfo=NY), "still celebrating")
        self.assertEqual(CD.moment(NYE, datetime(2027, 1, 1, 0, 20, tzinfo=NY)), datetime(2028, 1, 1, tzinfo=NY))

    def test_a_moment_passed(self):
        c = dict(NYE, at="2026-12-25T07:00")
        self.assertIsNone(CD.moment(c, datetime(2026, 12, 25, 8, 0, tzinfo=NY)))

    def test_phases(self):
        m = datetime(2027, 1, 1, tzinfo=NY)
        at = lambda s: CD.plan(NYE, m, m + timedelta(seconds=s))      # noqa: E731
        self.assertIsNone(at(-601))
        self.assertEqual(at(-600)[:2], ("build", 0))
        self.assertEqual(at(-571)[:2], ("build", 0))
        self.assertEqual(at(-570)[:2], ("build", 1))
        self.assertEqual(at(-11)[0], "build")
        self.assertEqual(at(-10)[:2], ("final", 10))
        self.assertEqual(at(-9.5)[:2], ("final", 10))
        self.assertEqual(at(-0.5)[:2], ("final", 1))
        self.assertEqual(at(0)[0], "celebrate")
        self.assertEqual(at(15 * 60 - 1)[0], "celebrate")
        self.assertIsNone(at(15 * 60))

    def test_the_last_step_lasts_until_the_final_seconds(self):
        """Dec 31, 2026, 11:59:34 PM: "off", 17 seconds before them."""
        m = datetime(2027, 1, 1, tzinfo=NY)
        for build in CD.BUILD_CHOICES:
            c, end = dict(NYE, build=build), None
            for s in range(build * 60, 10, -1):
                p = CD.plan(c, m, m - timedelta(seconds=s))
                if p[:2] != end:
                    end, until = p[:2], s - p[3]
                self.assertLessEqual(until, s, (build, s))
            self.assertEqual(until, 10, build)

    def test_only_the_final_seconds_are_quick(self):
        self.assertEqual([CD.step_effect(NYE, p, 1, 9).quick for p in ("build", "final", "celebrate")], [False, True, False])

    def test_steps_build(self):
        a, b = CD.step_effect(NYE, "build", 0, 19), CD.step_effect(NYE, "build", 18, 19)
        self.assertLess(a.payload["speed"], b.payload["speed"])
        self.assertLess(a.payload["brightness"], b.payload["brightness"])
        self.assertEqual(CD.step_effect(NYE, "celebrate", 0, 1).payload["mode"], mode_index("Firework"))
        self.assertEqual(CD.step_effect(NYE, "final", 3, 10).label, "New Year's Eve: 3")


class Runner(unittest.TestCase):
    def run_through(self, fast=True, start=-620, end=920, step=0.5, cds=(NYE,)):
        m = datetime(2027, 1, 1, tzinfo=NY)
        shown = []
        r = CD.Countdowns({"list": lambda: list(cds), "now": None, "fast": lambda: fast,
                           "show": lambda eff, secs, label: shown.append((round(t, 1), eff.label, secs)) or True})
        t = start
        while t < end:
            r.step(m + timedelta(seconds=t))
            t += step
        return shown

    def test_each_step_once_in_order(self):
        shown = self.run_through()
        builds = [s for s in shown if "to go" in s[1]]
        finals = [s for s in shown if s[1].split(": ")[-1].isdigit()]
        self.assertEqual(len(builds), 20)
        self.assertEqual([s[1].split(": ")[-1] for s in finals], [str(k) for k in range(10, 0, -1)])
        self.assertEqual(shown[-1][1], "New Year's Eve!")
        self.assertEqual(shown[-1][0], 0.0, "the celebration at the moment itself")
        self.assertEqual(len(shown), len(set((s[0], s[1]) for s in shown)), "nothing sent twice")

    def test_through_the_cloud_the_last_step_holds(self):
        shown = self.run_through(fast=False)
        self.assertFalse([s for s in shown if s[1].split(": ")[-1].isdigit()], "no one-second steps")
        held = [s for s in shown if s[0] == -10.0]
        self.assertEqual(len(held), 1)
        self.assertGreaterEqual(held[0][2], 10)

    def test_joins_late_at_the_right_step(self):
        shown = self.run_through(start=-125)
        self.assertIn("2 min to go", shown[0][1])

    def test_the_time_a_step_took_to_send_counts(self):
        r = CD.Countdowns({})
        waits = []
        r.wake.wait = lambda s: (waits.append(s), r.stop.set())
        r.step = lambda: threading.Event().wait(0.3) or 1.0
        r._loop()
        self.assertLess(waits[0], 0.75)

    def test_off_ones_dont_run(self):
        self.assertEqual(self.run_through(cds=(dict(NYE, enabled=False),)), [])

    def test_try_it(self):
        shown = []
        r = CD.Countdowns({"list": lambda: [], "now": None, "fast": lambda: True,
                           "show": lambda eff, secs, label: shown.append(eff.label) or True})
        done = threading.Event()
        r.try_now(NYE, sleep=lambda s: None)
        for _ in range(100):
            if shown and shown[-1].endswith("!"):
                done.set()
                break
            threading.Event().wait(0.02)
        self.assertTrue(done.is_set(), shown)
        self.assertEqual(len(shown), 12)


class CalendarBirthdays(unittest.TestCase):
    ICS = """BEGIN:VCALENDAR
BEGIN:VEVENT
UID:1
DTSTART;VALUE=DATE:20261210
SUMMARY:Mom's Birthday
END:VEVENT
BEGIN:VEVENT
UID:2
DTSTART;VALUE=DATE:20261212
SUMMARY:Our anniversary
END:VEVENT
BEGIN:VEVENT
UID:3
DTSTART;VALUE=DATE:20261214
SUMMARY:Lights: Eagles colors
END:VEVENT
BEGIN:VEVENT
UID:4
DTSTART;VALUE=DATE:20261215
SUMMARY:Dentist
END:VEVENT
BEGIN:VEVENT
UID:5
DTSTART;VALUE=DATE:20261216
SUMMARY:Buy birthday present for Jim
END:VEVENT
END:VCALENDAR"""

    def test_only_with_the_choice(self):
        got = calfeed.occurrences(self.ICS, NY, date(2026, 12, 1), date(2026, 12, 31))
        self.assertEqual([e["look"] for e in got], ["Eagles colors"])
        got = calfeed.occurrences(self.ICS, NY, date(2026, 12, 1), date(2026, 12, 31), birthdays=True)
        self.assertEqual([e["look"] for e in got], ["Birthday", "Anniversary", "Eagles colors"])

    def test_the_setting(self):
        from eaveluxos.schedule import calendar_settings
        self.assertTrue(calendar_settings({"birthdays": True})["birthdays"])
        self.assertFalse(calendar_settings({"birthdays": "yes"})["birthdays"])


from tests.test_local43 import ServerBase  # noqa: E402


class InTheApp(ServerBase):
    def test_saved_checked_and_shown(self):
        s = copy.deepcopy(self.app.store.settings)
        s["countdowns"] = [NYE]
        self.app.save_settings(s)
        self.app.rebuild()
        v = self.app.countdowns_view()
        self.assertEqual(v["countdowns"][0]["name"], "New Year's Eve")
        self.assertTrue(v["countdowns"][0]["next"].startswith(("2027-01-01", "2028-01-01")))
        s["countdowns"] = [dict(NYE, build=7)]
        with self.assertRaises(Exception):
            self.app.save_settings(s)

    def test_a_countdown_outranks_an_automation_flash_and_its_steps_are_quiet(self):
        from eaveluxos.countdown import step_effect
        c = self.app.ctrl
        n0 = len(c.events)
        self.assertTrue(self.app._countdown_show(step_effect(NYE, "build", 0, 19), 32, "New Year's Eve"))
        self.assertTrue(self.app._countdown_show(step_effect(NYE, "build", 1, 19), 32, "New Year's Eve"))
        notes = [e["msg"] for e in list(c.events)[:len(c.events) - n0]]
        self.assertEqual(sum("started" in m for m in notes), 1, notes)
        self.assertLessEqual(sum("lights on" in m for m in notes), 1, "the next steps aren't each noted")
        from eaveluxos.triggers import flash_effect
        self.assertFalse(c.start_flash(seconds=20, effect=flash_effect({}, None, color="#FF0000"), label="Doorbell", kind="automation"))


try:
    from playwright.sync_api import sync_playwright
except ImportError:          # pragma: no cover
    sync_playwright = None


@unittest.skipIf(sync_playwright is None, "Playwright isn't installed")
class Panel(ServerBase):
    def test_add_new_years_eve_and_try_it(self):
        from eaveluxos.server import make_server
        srv = make_server(self.app, "127.0.0.1", 0)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        try:
            pw = sync_playwright().start()
            br = pw.chromium.launch()
        except Exception as e:
            raise unittest.SkipTest(f"Chromium can't start: {e}")
        self.addCleanup(pw.stop)
        self.addCleanup(br.close)
        pg = br.new_page(viewport={"width": 1300, "height": 900})
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        tried = []
        self.app.countdowns.try_now = lambda c, sleep=None: tried.append(c["id"]) or {"ok": True}
        pg.goto(f"http://127.0.0.1:{srv.server_address[1]}/#schedule")
        pg.evaluate("localStorage.setItem('fold:countdowns','1')")
        pg.reload()
        pg.wait_for_selector("[data-cdny]", timeout=15000)
        pg.click("[data-cdny]")
        pg.wait_for_selector("[data-cdtry]", timeout=15000)
        self.assertIn("Midnight, New Year", pg.inner_text("#cdbox"))
        self.assertIn("the moment", pg.inner_text("#cdbox"))
        pg.click("[data-cdtry]")
        for _ in range(50):
            if tried:
                break
            pg.wait_for_timeout(100)
        self.assertEqual(tried, ["newyear"])
        pg.select_option("[data-cdk=build]", "30")
        for _ in range(50):
            if (self.app.store.settings["countdowns"][0].get("build")) == 30:
                break
            pg.wait_for_timeout(100)
        self.assertEqual(self.app.store.settings["countdowns"][0]["build"], 30)
        self.assertEqual(errs, [])
