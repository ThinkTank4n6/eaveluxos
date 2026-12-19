# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""4.45.10: "Ask me first" for game-time lights: Home asks on game day, and
the team's colors show only if someone answers yes. And a bug it turned up:
game-time lights never ended with the game, because the schedule remembered
the window it was asked for during the game."""
import json
import subprocess
import sys
import threading
import time
import unittest
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from eaveluxos import gameday
from eaveluxos.alerts import Alerts
from eaveluxos.schedule import ConfigError, build_config
from tests.test_gameday import SECRETS, settings
from tests.test_local43 import ServerBase

try:
    from playwright.sync_api import sync_playwright
except ImportError:            # pragma: no cover
    sync_playwright = None

HERE = Path(__file__).resolve().parent
NY = ZoneInfo("America/New_York")
MON = date(2026, 12, 14)         # 8:15 PM game


def team(**kw):
    return {"enabled": True, "teams": [{"league": "nfl", "team": "phi", "name": "Eagles", "effect": "eagles",
                                         "during": "game", **kw}]}


class Clean(unittest.TestCase):
    def setUp(self):
        for d in (gameday.ENDED, gameday.ANSWERS):
            d.clear()
            self.addCleanup(d.clear)


class Rules(Clean):
    def build(self, g):
        return build_config(settings(gameday=g), SECRETS, gamedates={"nfl-phi": {MON}},
                            gamestarts={"nfl-phi": {MON: "20:15"}})

    def test_1_the_final_score_ends_the_lights_the_scheduler_already_asked_about(self):
        s = self.build(team()).schedule
        self.assertEqual(s.active_window(datetime(2026, 12, 14, 21, 0, tzinfo=NY)).rule.name, "Eagles game time (8:00 PM)")
        gameday.ENDED[("nfl-phi", "2026-12-14")] = datetime(2026, 12, 14, 23, 20, tzinfo=NY).timestamp()
        self.assertEqual(s.active_window(datetime(2026, 12, 14, 23, 30, tzinfo=NY)).rule.name, "Eagles game time (8:00 PM)",
                         "15 minutes after the final, as chosen")
        w = s.active_window(datetime(2026, 12, 14, 23, 50, tzinfo=NY))
        self.assertNotIn("Eagles", w.rule.name if w else "", "not until the longest a game could run")
        self.assertEqual([p.end.strftime("%H:%M") for p in s.day_plans(MON) if "Eagles" in p.rule.name], ["23:35"])

    def test_1_the_standalone_repro(self):
        script = str(HERE / "repro_min_game_end_cached.py")
        run = lambda *a: subprocess.run([sys.executable, script, *a], capture_output=True, text=True, timeout=60).stdout
        self.assertIn("BUG:", run())
        self.assertIn("OK:", run("--fixed"))

    def test_no_answer_no_team_colors(self):
        s = self.build(team(ask=True)).schedule
        at = datetime(2026, 12, 14, 21, 0, tzinfo=NY)
        usual = s.active_window(at)
        self.assertNotIn("Eagles", usual.rule.name if usual else "", "the usual schedule runs")
        self.assertFalse([p for p in s.day_plans(MON) if "Eagles" in p.rule.name])
        gameday.ANSWERS[("nfl-phi", "2026-12-14")] = True
        self.assertEqual(s.active_window(at).rule.name, "Eagles game time (8:00 PM)", "yes, after it was asked about")
        gameday.ANSWERS[("nfl-phi", "2026-12-14")] = False
        self.assertNotIn("Eagles", (s.active_window(at) or usual).rule.name, "not tonight after all")

    def test_a_yes_is_for_that_game_only(self):
        c = build_config(settings(gameday=team(ask=True)), SECRETS,
                         gamedates={"nfl-phi": {MON, MON + timedelta(days=7)}},
                         gamestarts={"nfl-phi": {MON: "20:15", MON + timedelta(days=7): "20:15"}})
        gameday.ANSWERS[("nfl-phi", "2026-12-14")] = True
        r, = [r for r in c.schedule.rules if r.ask_key]
        self.assertIsNotNone(r.window(MON, c.loc))
        self.assertIsNone(r.window(MON + timedelta(days=7), c.loc), "next week's game asks again")
        self.assertIsNotNone(r.window(MON + timedelta(days=7), c.loc, ignore_ask=True))

    def test_all_evening_asks_too_and_teams_that_dont_ask_run_as_before(self):
        r, = [r for r in self.build(team(ask=True, during="evening")).schedule.rules if "Eagles" in r.name]
        self.assertEqual((r.ask_key, r.ask_name, r.game_key), ("nfl-phi", "Eagles", None))
        self.assertIsNone(r.window(MON, self.build(team()).loc))
        for g in (team(), team(ask=False)):
            r, = [r for r in self.build(g).schedule.rules if "Eagles" in r.name]
            self.assertIsNone(r.ask_key)
            self.assertIsNotNone(r.window(MON, self.build(g).loc))

    def test_bad_setting(self):
        for bad in ("yes", 1, None):
            with self.assertRaises(ConfigError, msg=bad):
                self.build(team(ask=bad))


class Kept(Clean):
    def test_answers_survive_a_restart_and_old_nights_go(self):
        import tempfile
        p = Path(tempfile.mkdtemp()) / "game-answers.json"
        today = date(2026, 12, 14)
        gameday.ANSWERS.update({("nfl-phi", "2026-12-14"): True, ("nhl-phi", "2026-12-13"): False,
                                ("nhl-phi", "2026-12-01"): True})
        gameday.save_answers(p, today)
        gameday.ANSWERS.clear()
        gameday.load_answers(p, today)
        self.assertEqual(gameday.ANSWERS, {("nfl-phi", "2026-12-14"): True, ("nhl-phi", "2026-12-13"): False})
        for junk in ("nope", '{"answers": 5}', '{"answers": [["a", "2026-12-14", "yes"], ["a", "tonight", true], [1, 2]]}'):
            p.write_text(junk, encoding="utf-8")
            gameday.load_answers(p, today)
            self.assertEqual(gameday.ANSWERS, {}, junk)
        gameday.load_answers(p.with_name("missing.json"), today)
        self.assertEqual(gameday.ANSWERS, {})


class PhoneAlert(unittest.TestCase):
    def test_once_for_each_game_and_only_when_chosen(self):
        import tempfile
        sent, cond = [], {}
        a = Alerts(Path(tempfile.mkdtemp()), probe=lambda: cond, now=lambda: 1_000_000.0,
                   send=lambda url, title, msg, tags, prio: sent.append((title, msg, tags, prio)))
        a.update({"enabled": True})
        cond["game_ask"] = (True, "", [("nhl-phi 2026-12-19", "Flyers game at 7:00 PM.")])
        a.step(), a.step()
        self.assertEqual(sent, [("EaveLuxOS: Game tonight: team colors?", "Flyers game at 7:00 PM.", "question", "default")])
        cond["game_ask"] = (True, "", [("nhl-phi 2026-12-19", "Flyers game at 7:00 PM."), ("mls-10739 2026-12-19", "Union game.")])
        a.step()
        self.assertEqual([m for _, m, _, _ in sent], ["Flyers game at 7:00 PM.", "Union game."])
        cond["game_ask"] = (False, "", [])
        a.step()
        self.assertEqual(len(sent), 2, "no 'back to normal' for a question")
        a.update({"events": {"game_ask": False}})
        cond["game_ask"] = (True, "", [("nfl-phi 2026-12-20", "Eagles game.")])
        a.step()
        self.assertEqual(len(sent), 2, "its box is unticked")
        self.assertIn("game_ask", a.settings()["events"])


class Server(ServerBase):
    def setUp(self):
        super().setUp()
        for d in (gameday.ENDED, gameday.ANSWERS):
            d.clear()
            self.addCleanup(d.clear)
        now = self.app.cfg.loc.now()
        self.today = now.date().isoformat()
        self.hm = now.strftime("%H:%M")
        self.app.gameday.cache = {"nhl-phi": {"dates": [self.today], "fetched": time.time(), "error": None,
                                              "starts": {self.today: self.hm}}}
        self.put()

    def put(self, **kw):
        s = dict(self.app.store.settings)
        s["effects"] = {**s.get("effects", {}), "flyers": {"label": "Flyers", "colors": ["#F74902", "#000000"]}}
        s["gameday"] = {"enabled": True, "teams": [{"league": "nhl", "team": "phi", "name": "Flyers", "effect": "flyers",
                                                    "during": "game", "before": 0, "daytime": True, "ask": True, **kw}]}
        self.app.store.save_settings(s)
        self.app.rebuild()

    def running(self):
        w = self.app.cfg.schedule.active_window(self.app.cfg.loc.now())
        return w.rule.name if w else None

    def test_asked_answered_changed_and_kept(self):
        ask, = self.app.game_asks()
        self.assertEqual((ask["key"], ask["date"], ask["team"], ask["start"], ask["answer"]),
                         ("nhl-phi", self.today, "Flyers", self.hm, None))
        self.assertNotIn("Flyers", self.running() or "")
        self.assertEqual(self.app.gameday_status()["asks"], [ask])
        kicked = []
        self.app.ctrl._kick = lambda: kicked.append(1)
        got = self.app.game_answer("nhl-phi", self.today, True)
        self.assertEqual(got["asks"][0]["answer"], True)
        self.assertIn("Flyers game time", self.running())
        self.assertEqual(kicked, [1], "the lights follow now, not at the next check")
        self.assertEqual(json.loads(self.app.answers_path.read_text(encoding="utf-8")), {"answers": [["nhl-phi", self.today, True]]})
        gameday.ANSWERS.clear()
        gameday.load_answers(self.app.answers_path, date.fromisoformat(self.today))     # a restart during the game
        self.assertIn("Flyers game time", self.running())
        self.app.game_answer("nhl-phi", self.today, False)
        self.assertNotIn("Flyers", self.running() or "")
        self.assertEqual(self.app.game_asks()[0]["answer"], False)

    def test_what_isnt_a_question_is_refused(self):
        from eaveluxos.server import ApiError
        for key, day, show in (("nhl-phi", "2020-01-01", True), ("nfl-phi", self.today, True), (None, None, True),
                               ("nhl-phi", self.today, "yes"), ("nhl-phi", self.today, 1)):
            with self.assertRaises(ApiError, msg=(key, day, show)):
                self.app.game_answer(key, day, show)
        self.assertEqual(gameday.ANSWERS, {})

    def test_a_team_that_doesnt_ask_has_no_question(self):
        self.put(ask=False)
        self.assertEqual(self.app.game_asks(), [])
        self.assertIn("Flyers game time", self.running())
        self.assertEqual(self.app.alert_probe()["game_ask"], (False, "", []))

    def test_over_when_the_game_is(self):
        gameday.ENDED[("nhl-phi", self.today)] = time.time() - 3600       # final an hour ago, 15 minutes after chosen
        self.assertEqual(self.app.game_asks(), [])

    def test_the_phone_is_asked_within_the_hour(self):
        active, _, asks = self.app.alert_probe()["game_ask"]
        (gid, text), = asks
        self.assertTrue(active)
        self.assertEqual(gid, f"nhl-phi {self.today}")
        self.assertIn("Flyers game at ", text)
        self.assertIn("Without an answer the usual schedule runs", text)
        self.app.game_answer("nhl-phi", self.today, False)
        self.assertEqual(self.app.alert_probe()["game_ask"], (False, "", []), "answered: nothing to ask")

    def test_coming_up_says_it_asks(self):
        day = {d["date"]: d for d in self.app.upcoming(2)}[self.today]
        self.assertTrue(day["games"][0]["ask"])
        self.assertFalse([w for w in day["windows"] if "Flyers" in w["rule"]], "no lights planned without a yes")

    def test_over_the_web_editors_only(self):
        from eaveluxos import server
        self.assertIn("/api/gameday/answer", server.EDITOR_POSTS)
        self.assertNotIn("/api/gameday/answer", server.VIEWER_POSTS)
        srv = server.make_server(self.app, "127.0.0.1", 0)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        base = f"http://localhost:{srv.server_address[1]}"
        st = json.loads(urllib.request.urlopen(base + "/api/status", timeout=20).read())
        self.assertEqual([(a["team"], a["answer"]) for a in st["game_asks"]], [("Flyers", None)])

        def post(body):
            req = urllib.request.Request(base + "/api/gameday/answer", data=json.dumps(body).encode(), method="POST",
                                         headers={"Content-Type": "application/json", "X-Requested-With": "eaveluxos"})
            return json.loads(urllib.request.urlopen(req, timeout=20).read())
        self.assertEqual(post({"key": "nhl-phi", "date": self.today, "show": True})["asks"][0]["answer"], True)
        with self.assertRaises(urllib.error.HTTPError) as e:
            post({"key": "nhl-phi", "date": "2020-01-01", "show": True})
        self.assertEqual(e.exception.code, 409)
        e.exception.close()


@unittest.skipIf(sync_playwright is None, "Playwright isn't installed")
class Pages(Server):
    def test_home_asks_and_the_panel_shows_the_answer(self):
        from unittest import mock
        from eaveluxos.server import make_server
        p = mock.patch.object(gameday, "_fetch", lambda u: b'{"events": []}')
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
        errs = []

        def until(cond, what):
            for _ in range(400):
                if cond():
                    return
                time.sleep(0.05)
            self.fail(f"never: {what}")
        pg = br.new_page(viewport={"width": 1200, "height": 900})
        pg.on("pageerror", lambda e: errs.append(str(e)))
        base = f"http://localhost:{srv.server_address[1]}"
        pg.goto(base + "/#home")
        pg.wait_for_selector("[data-askcard]", timeout=20000)
        card = pg.inner_text("[data-askcard]")
        self.assertIn("Flyers game at", card)
        self.assertIn("Without an answer the usual schedule runs", card)
        pg.click("[data-askcard] [data-askshow='1']")
        until(lambda: gameday.ANSWERS.get(("nhl-phi", self.today)) is True, "the yes saved")
        until(lambda: pg.query_selector("[data-askcard]") is None, "an answered question leaves Home")
        # the team's panel: the answer, and a way to change it
        pg.goto(base + "/#schedule")
        pg.wait_for_selector('[data-fold="game"]', timeout=20000)
        if "closed" in (pg.get_attribute('[data-fold="game"]', "class") or ""):
            pg.click('[data-fold="game"] .foldbar')
        pg.wait_for_selector("[data-gdask]", timeout=20000)
        pg.wait_for_selector("[data-askcard]", timeout=20000)
        self.assertTrue(pg.is_checked("[data-gdask]"))
        self.assertIn("Tonight: showing the team", pg.inner_text("[data-askcard]"))
        pg.click("[data-askcard] [data-askshow='0']")
        until(lambda: gameday.ANSWERS.get(("nhl-phi", self.today)) is False, "not tonight after all")
        until(lambda: "not showing them" in pg.inner_text("[data-askcard]"), "the panel says so")
        # unticking it: the team runs as before, with no question
        pg.uncheck("[data-gdask]")
        until(lambda: "ask" not in self.app.store.settings["gameday"]["teams"][0], "saved without ask")
        until(lambda: pg.query_selector("[data-askcard]") is None, "no question left")
        self.assertEqual(self.app.game_asks(), [])
        self.assertEqual(errs, [])


if __name__ == "__main__":
    unittest.main()
