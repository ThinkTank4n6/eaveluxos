# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""4.42: the nights' record and the season recap."""
import shutil
import tempfile
import threading
import unittest
from datetime import date, datetime
from pathlib import Path
from unittest import mock
from zoneinfo import ZoneInfo

from eaveluxos import nightlog as NL

NY = ZoneInfo("America/New_York")


class Nights(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.d, True)

    def test_noon_to_noon(self):
        self.assertEqual(NL.night_of(datetime(2026, 12, 6, 1, 30, tzinfo=NY)), date(2026, 12, 5))
        self.assertEqual(NL.night_of(datetime(2026, 12, 6, 12, 0, tzinfo=NY)), date(2026, 12, 6))

    def test_minutes_add_up_and_a_sleeping_computer_doesnt(self):
        n = NL.NightLog(self.d)
        at = datetime(2026, 12, 5, 20, 0, tzinfo=NY)
        n.add(at, "christmas", "Christmas", mono=0)
        n.add(at, "christmas", "Christmas", mono=60)
        n.add(at, "fall", "Fall", mono=120)            # the minute before counts for Christmas
        n.add(at, None, None, mono=180)                  # ...and this one for Fall
        n.add(at, "fall", "Fall", mono=5000)             # off meanwhile: nothing counted
        n.add(at, "fall", "Fall", mono=50000)            # asleep for hours: 2 minutes at most
        got = n.between(date(2026, 12, 5), date(2026, 12, 5))["2026-12-05"]
        self.assertEqual(got["christmas"]["minutes"], 2.0)
        self.assertEqual(got["fall"]["minutes"], 1.0 + NL.MAX_STEP / 60)

    def test_saved_and_kept_400_nights(self):
        n = NL.NightLog(self.d)
        n.nights = {f"{y}-{m:02d}-{d:02d}": {"keys": {"x": {"label": "X", "minutes": 5}}}
                    for y in (2024, 2025) for m in range(1, 13) for d in range(1, 29)}
        n.save()
        m = NL.NightLog(self.d)
        self.assertEqual(len(m.nights), NL.KEEP_NIGHTS)
        self.assertEqual(m.first(), sorted(n.nights)[0])

    def test_a_damaged_file_starts_empty(self):
        (self.d / "nights.json").write_text("{not json")
        self.assertEqual(NL.NightLog(self.d).nights, {})


from tests.test_local43 import ServerBase  # noqa: E402


class Recap(ServerBase):
    def setUp(self):
        super().setUp()
        with self.app.store.lock:
            self.app.store._set_meta("installed", "2025-01-01")      # (installed long ago)

    def at(self, y, m, d):
        return mock.patch.object(self.app.cfg.loc, "now", lambda: datetime(y, m, d, 21, 0, tzinfo=self.app.cfg.loc.tz))

    def test_the_holiday_season_planned_before_the_record(self):
        with self.at(2026, 12, 5):
            r = self.app.recap()
        self.assertEqual((r["from"], r["to"]), ("2026-11-01", "2026-12-05"))
        self.assertIn("2026", r["title"])
        self.assertTrue(r["nights"])
        self.assertTrue(all(n["source"] == "planned" for n in r["nights"]))
        self.assertGreater(r["stats"]["hours"], 0)
        self.assertTrue(r["stats"]["top"])

    def test_what_showed_wins_from_when_it_was_kept(self):
        log = self.app.ctrl.nightlog
        log.nights = {"2026-12-03": {"keys": {"christmas": {"label": "Christmas", "minutes": 300}}}}
        with self.at(2026, 12, 5):
            r = self.app.recap()
        by = {n["date"]: n for n in r["nights"]}
        self.assertEqual(by["2026-12-03"]["source"], "shown")
        self.assertEqual(by["2026-12-03"]["items"][0]["minutes"], 300)
        self.assertEqual(by["2026-12-02"]["source"], "planned", "before the record: the plan")
        self.assertNotIn("2026-12-04", by, "recorded, and nothing showed")
        self.assertEqual(r["recorded_from"], "2026-12-03")

    def test_february_is_the_season_just_ended(self):
        with self.at(2027, 2, 14):
            r = self.app.recap()
        self.assertEqual((r["from"], r["to"]), ("2026-11-01", "2027-01-31"))

    def test_summer_is_the_last_90_nights(self):
        with self.at(2026, 7, 4):
            r = self.app.recap()
        self.assertEqual(r["title"], "The last 90 nights")
        self.assertEqual(r["to"], "2026-07-04")

    def test_the_scheduler_records_what_shows(self):
        c = self.app.ctrl
        c.manual(True, "christmas")
        c.next_try = 0
        c.tick()
        c._night_add()
        c.nightlog.last = (c.nightlog.last[0] - 60, *c.nightlog.last[1:])
        c._night_add()
        night = NL.night_of(c.cfg.loc.now()).isoformat()
        self.assertGreater(c.nightlog.nights[night]["keys"]["christmas"]["minutes"], 0.9)


try:
    from playwright.sync_api import sync_playwright
except ImportError:          # pragma: no cover
    sync_playwright = None


@unittest.skipIf(sync_playwright is None, "Playwright isn't installed")
class Player(ServerBase):
    def test_plays_and_saves_a_video(self):
        from eaveluxos.server import make_server
        # 4.43: installed long ago. A store made this morning has no night to
        # show before noon (last night came before it), so this test failed
        # in the mornings from Dec 6 on.
        self.app.store._set_meta("installed", "2025-01-01")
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
        ctx = br.new_context(viewport={"width": 1300, "height": 900}, accept_downloads=True)
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(f"http://127.0.0.1:{srv.server_address[1]}/#home")
        pg.wait_for_selector("[data-recap]", timeout=15000)
        pg.click("[data-recap]")
        pg.wait_for_selector("#rccv", timeout=15000)
        pg.wait_for_timeout(4500)                        # past the title, into the first chapter
        lit = pg.evaluate("""() => { const d = document.querySelector('#rccv').getContext('2d').getImageData(0, 0, 1280, 720).data;
            let n = 0; for (let i = 0; i < d.length; i += 4) if (d[i] + d[i + 1] + d[i + 2] > 300) n++; return n; }""")
        self.assertGreater(lit, 200, "lights and words are drawn")
        n = pg.evaluate("Recap.chapters([{date:'2026-12-01',items:[{label:'A',minutes:5}]},{date:'2026-12-02',items:[{label:'A',minutes:5}]},{date:'2026-12-04',items:[{label:'A',minutes:5}]}]).length")
        self.assertEqual(n, 2, "a gap starts a new chapter")
        if pg.evaluate("!!document.querySelector('[data-rcsave]')"):
            pg.evaluate("Recap._fast = true")
            with pg.expect_download(timeout=120000) as dl:
                pg.click("[data-rcsave]")
            path = dl.value.path()
            self.assertGreater(Path(path).stat().st_size, 10000)
            self.assertTrue(dl.value.suggested_filename.startswith("eaveluxos-the-"))
        self.assertEqual(errs, [])


class SinceInstalled(ServerBase):
    def at(self, y, m, d):
        return mock.patch.object(self.app.cfg.loc, "now", lambda: datetime(y, m, d, 21, 0, tzinfo=self.app.cfg.loc.tz))

    def test_no_planned_nights_before_it_was_installed(self):
        with self.app.store.lock:
            self.app.store._set_meta("installed", "2026-11-20")
        with self.at(2026, 12, 5):
            r = self.app.recap()
        self.assertGreaterEqual(r["nights"][0]["date"], "2026-11-20")
        self.assertEqual(r["installed"], "2026-11-20")

    def test_worked_out_once_for_an_older_copy(self):
        st = self.app.store
        day = st.installed_on(["2026-10"])
        self.assertRegex(day, r"^\d{4}-\d\d-\d\d$")
        self.assertEqual(st.installed_on(["2025-01"]), day, "recorded once")
