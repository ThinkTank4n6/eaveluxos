# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""4.44: soccer (a request on Dec 7: MLS, "soccer/usa.1", and the other
leagues ESPN lists). The shapes here are ESPN's, as seen on Dec 7, 2026:
soccer teams by number, schedules without a season type, a shootout level
on goals with the winner marked."""
import json
import subprocess
import sys
import threading
import time
import unittest
from datetime import date, datetime, timezone
from pathlib import Path
from unittest import mock
from zoneinfo import ZoneInfo

from eaveluxos import gameday, scores
from eaveluxos.schedule import celebrate_points

try:
    from playwright.sync_api import sync_playwright
except ImportError:            # pragma: no cover
    sync_playwright = None
from tests.test_local43 import ServerBase   # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
NY = ZoneInfo("America/New_York")
TEAMS = json.dumps({"sports": [{"leagues": [{"slug": "usa.1", "teams": [
    {"team": {"id": "10739", "abbreviation": "PHI", "displayName": "Philadelphia Union", "color": "051f31",
              "alternateColor": "e0d0a6"}},
    {"team": {"id": "18418", "abbreviation": "ATL", "displayName": "Atlanta United FC", "color": "9d2235"}}]}]}]}).encode()


def sched(*dates):
    return json.dumps({"events": [{"date": d, "competitions": [{"date": d}]} for d in dates]}).encode()


def board(state, us, them, so=None, winner=None, name="STATUS_FINAL_PEN"):
    comps = [{"homeAway": "home", "score": str(us), "winner": winner == "PHI", "team": {"id": "10739", "abbreviation": "PHI"}},
             {"homeAway": "away", "score": str(them), "winner": winner == "NYC", "team": {"id": "17606", "abbreviation": "NYC"}}]
    if so:
        comps[0]["shootoutScore"], comps[1]["shootoutScore"] = so
    return json.dumps({"events": [{"id": "77", "date": "2026-12-06T23:00Z",
                                   "status": {"type": {"state": state, "name": name, "shortDetail": "FT-Pens"}},
                                   "competitions": [{"competitors": comps}]}]}).encode()


class Leagues(unittest.TestCase):
    def test_mls_and_the_rest(self):
        self.assertEqual(gameday.LEAGUES["mls"], ("soccer/usa.1", "MLS"))
        self.assertEqual(len(gameday.SOCCER), 29)
        for k, (code, _) in gameday.SOCCER.items():
            self.assertEqual(gameday.league_info(k)[0], f"soccer/{code}")
            self.assertTrue(gameday.is_soccer(k) and gameday.by_number(k))
            self.assertEqual(gameday.game_max_minutes(k), 180, "extra time and a shootout")
            self.assertEqual(celebrate_points(k), 1, "every goal")
        self.assertEqual(gameday.game_max_minutes("nfl"), 240, "the others as before")
        self.assertFalse(gameday.is_soccer("nfl"))

    def test_another_espn_league_by_its_code(self):
        self.assertEqual(gameday.league_info("soc.eng.3"), ("soccer/eng.3", "ESPN soccer eng.3"))
        self.assertEqual(gameday.league_info("soc.concacaf.leagues.cup")[0], "soccer/concacaf.leagues.cup")
        for bad in ("soc.", "soc.eng", "soc..eng.1", "soc.eng..1", "soc.eng/1", "soc.ENG.1", "soc.eng.1?x=1",
                    "soc.e.1", "soccer/usa.1", "soc.eng.1.2.3.4"):
            self.assertIsNone(gameday.league_info(bad), bad)

    def test_soccer_teams_by_number_only(self):
        self.assertEqual(gameday.check_team({"league": "mls", "team": "10739", "name": "Union"})["team"], "10739")
        with self.assertRaises(gameday.GameDayError) as cm:
            gameday.check_team({"league": "mls", "team": "phi"})
        self.assertIn("10739", str(cm.exception))
        self.assertEqual(gameday.check_team({"league": "nfl", "team": "phi"})["team"], "phi", "the others as before")
        with self.assertRaises(gameday.GameDayError):
            gameday.check_team({"league": "soc..x", "team": "1"})

    def test_the_picker_saves_numbers(self):
        ts = gameday.parse_teams(TEAMS, "mls")
        self.assertEqual([(t["team"], t["abbr"]) for t in ts], [("18418", "ATL"), ("10739", "PHI")])
        self.assertEqual(ts[1]["colors"], ["#051F31", "#E0D0A6"])
        self.assertEqual(gameday.teams_url("soc.eng.3"), gameday.HOST + "soccer/eng.3/teams?limit=1000")

    def test_union_preset(self):
        p = next(x for x in gameday.PRESETS if x["id"] == "mls-10739")
        self.assertEqual((p["league"], p["team"], p["name"]), ("mls", "10739", "Union"))
        gameday.check_team(p)


class Schedules(unittest.TestCase):
    def test_soccer_is_asked_once_without_a_season_type(self):
        asked = []

        def fetch(u):
            asked.append(u)
            return sched("2026-12-06T23:00Z", "2026-11-08T21:00Z")
        gd = gameday.GameDays(Path(self._dir()), fetch=fetch)
        gd.refresh([{"league": "mls", "team": "10739", "name": "Union"}], NY)
        self.assertEqual(asked, [gameday.HOST + "soccer/usa.1/teams/10739/schedule"])
        self.assertEqual(sorted(gd.dates()["mls-10739"]), [date(2026, 11, 8), date(2026, 12, 6)])
        st = gd.starts()["mls-10739"]
        self.assertEqual(st[date(2026, 12, 6)] if date(2026, 12, 6) in st else st["2026-12-06"], "18:00")

    def test_the_others_still_ask_for_both_seasons(self):
        asked = []
        gd = gameday.GameDays(Path(self._dir()), fetch=lambda u: asked.append(u) or sched("2026-12-07T18:00Z"))
        gd.refresh([{"league": "nfl", "team": "phi", "name": "Eagles"}], NY)
        self.assertEqual([u.rsplit("?", 1)[-1] for u in asked], ["seasontype=2", "seasontype=3"])

    def _dir(self):
        import tempfile
        d = tempfile.mkdtemp()
        self.addCleanup(__import__("shutil").rmtree, d, True)
        return d


class Scores(unittest.TestCase):
    def test_goals_and_the_shootout(self):
        boards = [board("in", 0, 0, name="STATUS_IN_PROGRESS")]
        parties, ends = [], []
        w = scores.ScoreWatch(lambda t, pts, g: parties.append(pts), fetch=lambda u: boards[0], now=lambda: 1000.0,
                              on_game=lambda t, kind, g: ends.append((kind, g.get("winner"), g["teams"])))
        team = {"mls-10739": {"league": "mls", "team": "10739", "name": "Union", "min_points": 1}}
        days = {"mls-10739": {date(2026, 12, 6)}}
        w.check(team, days, date(2026, 12, 6), force=True, hour=18)
        boards[0] = board("in", 1, 1, name="STATUS_IN_PROGRESS")
        w.now = lambda: 1100.0
        w.check(team, days, date(2026, 12, 6), force=True, hour=19)
        self.assertEqual(parties, [1], "a goal")
        boards[0] = board("post", 1, 1, so=(4, 2), winner="PHI")
        w.now = lambda: 1300.0
        w.check(team, days, date(2026, 12, 6), force=True, hour=20)
        self.assertEqual(parties, [1], "the shootout's kicks aren't goals")
        self.assertEqual(ends[-1][:2], ("end", "10739"), "the winner, by the number the team is saved as")

    def _watch(self):
        cur = [0]
        w = scores.ScoreWatch(lambda t, pts, g: parties.append(w.now()), fetch=lambda u: board("in", cur[0], 0, name="X"),
                              now=lambda: 0.0)
        parties = []
        team = {"mls-10739": {"league": "mls", "team": "10739", "name": "Union", "min_points": 1}}
        days = {"mls-10739": {date(2026, 12, 6)}}

        def at(t, score):
            cur[0] = score
            w.now = lambda: float(t)
            w.check(team, days, date(2026, 12, 6), force=True, hour=19)
        return at, parties

    def test_review_1_a_var_goal_then_a_new_one(self):
        at, parties = self._watch()
        for t, s in [(0, 0), (100, 1), (160, 0), (200, 0), (500, 0), (1300, 1)]:
            at(t, s)
        self.assertEqual(parties, [100.0, 1300.0], "the new goal 20 minutes later is celebrated")

    def test_a_review_restored_soon_is_not_celebrated_twice(self):
        at, parties = self._watch()
        for t, s in [(0, 0), (100, 7), (160, 0), (300, 7)]:
            at(t, s)
        self.assertEqual(parties, [100.0], "as before 4.44")
        r = subprocess.run([sys.executable, str(ROOT / "tests" / "repro_min_var_goal.py"), "--fixed"],
                           capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertIn("OK:", r.stdout)

    def test_parse_marks_the_winner(self):
        g = scores.parse_games(board("post", 1, 1, so=(2, 4), winner="NYC"))[0]
        self.assertEqual(g["winner"], "nyc")
        self.assertIsNone(scores.parse_games(board("post", 0, 0, name="STATUS_FULL_TIME"))[0]["winner"])


class Results(ServerBase):
    def _end(self, us, them, winner):
        seen = []
        self.app._auto_event = lambda ev: seen.append(ev["result"])
        self.app.celebrate_win = lambda team: seen.append("lights")
        g = {"teams": {"10739": us, "nyc": them}, "winner": winner, "home": "10739"}
        self.app.on_game({"key": "mls-10739", "team": "10739", "win_effect": "x", "name": "Union"}, "end", g)
        return seen

    def test_won_on_penalties(self):
        self.assertEqual(self._end(1, 1, "10739"), ["lights", "win"])

    def test_lost_on_penalties(self):
        self.assertEqual(self._end(1, 1, "nyc"), ["loss"])

    def test_a_draw_is_a_tie(self):
        self.assertEqual(self._end(2, 2, None), ["tie"])

    def test_won_in_regulation(self):
        self.assertEqual(self._end(3, 1, "10739"), ["lights", "win"])


class Sounds(ServerBase):
    def test_sound_files_for_soccer_and_long_college_numbers(self):
        for ok in ("mls-10739", "soc.eng.3-363", "cfb-1234567", "nfl-phi"):
            self.assertTrue(str(self.app._sound_file(ok)).endswith(f"{ok}.sound"), ok)
        for bad in ("soc..x-1", "../x-1", "soc.eng/3-1", "mls-12345678", "soc.eng.3-", "x-1"):
            with self.assertRaises(Exception, msg=bad):
                self.app._sound_file(bad)


@unittest.skipIf(sync_playwright is None, "Playwright isn't installed")
class Browser(ServerBase):
    def test_pick_mls_and_another_league(self):
        from eaveluxos.server import make_server
        p = mock.patch.object(gameday, "_fetch", lambda u: TEAMS if "/teams?" in u else b'{"events": []}')
        p.start()
        self.addCleanup(p.stop)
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
        pg = br.new_page(viewport={"width": 390, "height": 900})
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(f"http://localhost:{srv.server_address[1]}/#schedule")
        pg.wait_for_selector('[data-fold="game"]', timeout=20000)
        if "closed" in (pg.get_attribute('[data-fold="game"]', "class") or ""):
            pg.click('[data-fold="game"] .foldbar')
        pg.wait_for_selector("#gdpick", timeout=20000)
        self.assertIn("Union (MLS)", pg.inner_text("#gdpick"))
        pg.select_option("#gdpick", "other")
        groups = pg.eval_on_selector_all("#gdleague optgroup", "gs => gs.map(g => g.label)")
        self.assertEqual(groups, ["US sports", "Soccer"])
        self.assertIn("Premier League", pg.inner_text("#gdleague"))

        def teams_saved(n):
            for _ in range(100):
                ts = (self.app.store.settings.get("gameday") or {}).get("teams") or []
                if len(ts) == n:
                    return ts
                time.sleep(0.05)
            self.fail(f"never {n} teams")

        def wait_list():
            for _ in range(100):
                if pg.eval_on_selector_all("#gdteams option", "o => o.length") == 2:
                    return
                time.sleep(0.05)
            self.fail("no team list")
        pg.select_option("#gdleague", "mls")
        wait_list()
        pg.fill("#gdteam", "Philadelphia Union (PHI)")
        pg.click("[data-gdadd]")
        ts = teams_saved(1)
        self.assertEqual((ts[0]["league"], ts[0]["team"], ts[0]["name"]), ("mls", "10739", "Philadelphia Union"))
        for _ in range(100):
            if "every goal" in pg.inner_text("body"):
                break
            time.sleep(0.05)
        self.assertIn("every goal", pg.inner_text("body"))
        # Another league by its code (the fake answers with the same list)
        pg.select_option("#gdpick", "other")
        pg.select_option("#gdleague", "soc?")
        self.assertTrue(pg.is_visible("#gdsoc"))
        pg.fill("#gdsoc", "eng..3")
        pg.dispatch_event("#gdsoc", "change")
        time.sleep(0.3)
        self.assertIn("isn’t an ESPN soccer league code", pg.inner_text("body"))
        pg.fill("#gdsoc", "eng.3")
        pg.dispatch_event("#gdsoc", "change")
        wait_list()
        pg.fill("#gdteam", "Atlanta United FC (ATL)")
        pg.click("[data-gdadd]")
        ts = teams_saved(2)
        self.assertEqual((ts[1]["league"], ts[1]["team"]), ("soc.eng.3", "18418"))
        self.assertLessEqual(pg.evaluate("document.documentElement.scrollWidth"), 390)
        self.assertEqual(errs, [])


if __name__ == "__main__":
    unittest.main()
