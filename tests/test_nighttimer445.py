# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""4.45: the controllers' own daily timers over the home network, read only:
the plan a backup timer would set, what it would change, and a warning when
the controller's own timers are on beside this app's schedule."""
import sys
import unittest
from datetime import date
from pathlib import Path

from eaveluxos import nighttimer as N
from eaveluxos.schedule import Effect
from tests.test_local43 import ServerBase

ROOT = Path(__file__).resolve().parent.parent
PATS = [{"id": 1, "name": "NEW YEAR"}, {"id": 20, "name": "Christmas"}, {"id": 21, "name": "Warm white"}]
DAY = date(2026, 12, 7)


def entry(label, start, end, slot=None, day=DAY, rule="r"):
    return {"month": day.month, "day": day.day, "start": list(start), "end": list(end), "slot": slot or label,
            "label": label, "rule": rule}


def slots(*effs):
    return {e.label: (e, {}) for e in effs}


XMAS = Effect("christmas", "Christmas", "custom")
WARM = Effect("warm", "Warm white", "custom")
MINE = Effect("mine", "Only in this app", "custom")
SAVED = Effect("s1", "New year (controller)", "saved", saved_id=1)


class Plan(unittest.TestCase):
    def test_tonight_on_timer_1_every_day(self):
        p = N.plan_daily([entry("Christmas", (16, 45), (23, 59))], slots(XMAS), PATS, DAY)
        self.assertEqual(p["timers"][0], {"id": 0, "enable": True, "effectId": 20, "pattern": "Christmas",
                                          "repetition": 1, "start": "16:45", "end": "23:59", "rule": "r"})
        self.assertEqual(p["timers"][1], {"id": 1, "enable": False})
        self.assertEqual(p["skipped"], [])

    def test_morning_and_evening_in_time_order(self):
        es = [entry("Christmas", (16, 45), (23, 0)), entry("Warm white", (6, 0), (7, 15))]
        p = N.plan_daily(es, slots(XMAS, WARM), PATS, DAY)
        self.assertEqual([(t["pattern"], t["start"]) for t in p["timers"]], [("Warm white", "06:00"), ("Christmas", "16:45")])

    def test_only_the_two_longest_and_the_rest_named(self):
        es = [entry("Christmas", (17, 0), (23, 0)), entry("Warm white", (6, 0), (6, 30)),
              entry("Warm white", (5, 0), (6, 0), slot="Warm white")]
        p = N.plan_daily(es, slots(XMAS, WARM), PATS, DAY)
        self.assertEqual([t["start"] for t in p["timers"]], ["05:00", "17:00"])
        self.assertEqual(p["left_out"], ["Warm white 06:00–06:30"])

    def test_a_pattern_only_in_this_app_cant_be_a_timer(self):
        p = N.plan_daily([entry("Only in this app", (17, 0), (23, 0))], slots(MINE), PATS, DAY)
        self.assertEqual(p["skipped"], ["Only in this app"])
        self.assertFalse(p["timers"][0]["enable"])

    def test_a_controller_pattern_by_number_and_other_days_ignored(self):
        es = [entry("New year (controller)", (18, 0), (22, 0)),
              entry("Christmas", (17, 0), (23, 0), day=date(2026, 12, 8))]
        p = N.plan_daily(es, slots(SAVED, XMAS), PATS, DAY)
        self.assertEqual((p["timers"][0]["effectId"], p["timers"][0]["pattern"]), (1, "NEW YEAR"))
        self.assertFalse(p["timers"][1]["enable"], "tomorrow isn't tonight")

    def test_by_name_case_and_space(self):
        self.assertEqual(N.find_saved(Effect("x", "  christmas ", "custom"), PATS)["id"], 20)
        self.assertIsNone(N.find_saved(None, PATS))
        self.assertIsNone(N.find_saved(XMAS, [{"id": "20", "name": "Christmas"}, "junk"]), "odd reads aren't trusted")


class Changes(unittest.TestCase):
    PLAN = [{"id": 0, "enable": True, "effectId": 20, "pattern": "Christmas", "repetition": 1, "start": "16:45", "end": "23:59"},
            {"id": 1, "enable": False}]

    def test_your_controller_today(self):
        # As your controller's Dec 5 backup read: both off
        cur = [{"id": 0, "enable": False, "effectId": 1, "repetition": 0, "start": "19:35", "end": "00:00"},
               {"id": 1, "enable": False, "effectId": 1, "repetition": 0, "start": "00:02", "end": "00:03"}]
        self.assertEqual(N.changes(cur, self.PLAN), ["Timer 1: Christmas 16:45–23:59, every day"])
        self.assertEqual(N.own_timers_on(cur), [])

    def test_already_there_and_turning_one_off(self):
        same = [dict(self.PLAN[0]), {"id": 1, "enable": True, "effectId": 1, "repetition": 1, "start": "05:00", "end": "06:00"}]
        self.assertEqual(N.changes(same, self.PLAN), ["Timer 2: turn off"])
        self.assertEqual(len(N.own_timers_on(same)), 2)
        self.assertEqual(N.changes(None, self.PLAN), ["The controller's timers couldn't be read."])
        self.assertIn("Timer 1", N.changes([], self.PLAN)[0], "a short read: every timer changes")


class Watch(unittest.TestCase):
    def test_a_failing_check_never_stops_it(self):
        def boom():
            raise RuntimeError("no answer")
        w = N.TimerWatch(boom, now=lambda: 5.0)
        self.assertEqual(w.run_once(), {})
        self.assertEqual(w.error, "no answer")
        w.check = lambda: {"d": {"daily": []}}
        self.assertEqual(w.run_once(), {"d": {"daily": []}})
        self.assertEqual((w.error, w.at), (None, 5.0))


class Capture(unittest.TestCase):
    def test_the_capture_tool_names_message_0x13(self):
        sys.path.insert(0, str(ROOT / "tools" / "music-capture"))
        try:
            import summarize_capture as S
        finally:
            sys.path.pop(0)
        what, det = S.describe("msg", 0x04, bytes([0x13, 0, 15, 0, 1, 5, 1, 18, 0, 23, 0, 26, 12, 7, 1, 8, 30, 0]), False)
        self.assertEqual(what, "set daily timer 1")
        self.assertIn("on, pattern #5, every day, 18:00–23:00", det)
        self.assertIn("1a 0c 07 01 08 1e 00", det, "the bytes after it, as they are")
        self.assertIn("2026-12-07 08:30:00", det)
        self.assertEqual(S.describe("msg", 0x04, bytes([0x13, 0, 3, 1, 2, 3]), False)[0], "request 0x13", "too short: not guessed")


class Server(ServerBase):
    def _state(self, daily):
        return {"daily": daily, "patterns": [{"id": 20, "name": "Christmas"}, {"id": 1, "name": "NEW YEAR"}]}

    def _setup(self, daily, error=None):
        from eaveluxos.server import ApiError
        app = self.app
        dev = app._account(fetch=True)[0]["id"]
        app._run_devices = lambda: [dev]

        def read(fresh=False, dev=None):
            if error:
                raise ApiError(error, 502)
            return self._state(daily)
        app.local_state = read
        return dev

    def test_the_check_and_the_alert(self):
        on = [{"id": 0, "enable": True, "effectId": 1, "repetition": 1, "start": "19:35", "end": "00:00", "pattern": "NEW YEAR"},
              {"id": 1, "enable": False, "effectId": 1, "repetition": 0, "start": "00:02", "end": "00:03"}]
        dev = self._setup(on)
        self.assertEqual(self.app.alert_probe()["own_timers"], (False, ""), "not checked yet: no alert")
        with self.assertLogs("eaveluxos.web", "WARNING") as logs:
            self.app.timerwatch.run_once()
        self.assertIn("own daily timers are on", logs.output[0])
        flag, detail = self.app.alert_probe()["own_timers"]
        self.assertTrue(flag)
        self.assertIn("timer 1, 19:35–00:00 (NEW YEAR)", detail)
        v = self.app.timers_view()
        c = v["controllers"][0]
        self.assertEqual((c["device"], len(c["on"]), v["can_write"]), (dev, 1, False))
        self.assertIn("captured", v["why_not"])
        self.assertIn("plan", c)
        self.assertIn("changes", c)

    def test_off_timers_no_alert_and_a_failed_read_said(self):
        self._setup([{"id": 0, "enable": False}, {"id": 1, "enable": False}])
        self.app.timerwatch.run_once()
        self.assertEqual(self.app.alert_probe()["own_timers"], (False, ""))
        self._setup(None, error="The controller didn't answer.")
        self.app.timerwatch.run_once()
        c = self.app.timers_view()["controllers"][0]
        self.assertEqual(c["error"], "The controller didn't answer.")
        self.assertEqual(self.app.alert_probe()["own_timers"], (False, ""))

    def test_a_music_show_waits(self):
        self._setup([])
        self.app.lanshow.running = lambda: True
        self.app.timerwatch.run_once()
        self.assertIn("music show", self.app.timerwatch.error)

    def test_review_1_the_hand_off_option_needs_them_on(self):
        import copy
        import subprocess
        on = [{"id": 0, "enable": True, "effectId": 1, "repetition": 1, "start": "17:00", "end": "23:00"}]
        self._setup(on)
        s = copy.deepcopy(self.app.store.settings)
        s["lan"] = {**(s.get("lan") or {}), "timer_on_quit": True}
        self.app.store.save_settings(s)
        with self.assertLogs("eaveluxos.web", "INFO") as logs:
            self.app.timerwatch.run_once()
        self.assertTrue(any("for the hand-off" in m for m in logs.output))
        self.assertFalse(any("WARNING" in m for m in logs.output))
        self.assertEqual(self.app.alert_probe()["own_timers"], (False, ""), "no alert")
        self.assertTrue(self.app.timers_view()["handoff"])
        dev = self.app._account()[0]["id"]
        self.assertIsNone(self.app._own_timer_lines(dev), "no health warning either")
        r = subprocess.run([sys.executable, str(ROOT / "tests" / "repro_min_own_timers_handoff.py"), "--fixed"],
                           capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertIn("OK:", r.stdout)

    def test_review_3_on_controller_health(self):
        on = [{"id": 1, "enable": True, "effectId": 1, "repetition": 1, "start": "00:02", "end": "00:03", "pattern": "NEW YEAR"}]
        dev = self._setup(on)
        self.app.timerwatch.run_once()
        self.assertEqual(self.app._own_timer_lines(dev), ["timer 2, 00:02\u201300:03 (NEW YEAR)"])

    def test_review_2_one_read_at_a_time(self):
        import threading
        import time as _t
        inside, most = [0], [0]

        def slow():
            inside[0] += 1
            most[0] = max(most[0], inside[0])
            _t.sleep(0.05)
            inside[0] -= 1
            return {}
        w = N.TimerWatch(slow)
        ts = [threading.Thread(target=w.run_once) for _ in range(4)]
        [t.start() for t in ts]
        [t.join() for t in ts]
        self.assertEqual(most[0], 1)

    def test_administrators_only(self):
        from eaveluxos.server import ADMIN_GETS
        self.assertIn("/api/safety/timers", ADMIN_GETS)


try:
    from playwright.sync_api import sync_playwright
except ImportError:            # pragma: no cover
    sync_playwright = None


@unittest.skipIf(sync_playwright is None, "Playwright isn't installed")
class Browser(Server):
    def test_backup_timer_panel_and_health(self):
        import threading
        import time as _t
        from eaveluxos.server import make_server
        on = [{"id": 0, "enable": True, "effectId": 1, "repetition": 1, "start": "19:35", "end": "00:00", "pattern": "NEW YEAR",
               "repeat": "every day"}, {"id": 1, "enable": False, "effectId": 1, "repetition": 0, "start": "00:02", "end": "00:03"}]
        self._setup(on)
        self.app.timerwatch.run_once()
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
        base = f"http://localhost:{srv.server_address[1]}/"
        for w in (1300, 390):
            pg = br.new_page(viewport={"width": w, "height": 900})
            errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.goto(base + "#lights")
            pg.wait_for_selector('[data-fold="safety"]', timeout=20000)
            if "closed" in (pg.get_attribute('[data-fold="safety"]', "class") or ""):
                pg.click('[data-fold="safety"] .foldbar')
            pg.wait_for_selector("#owntimers [data-ownread]", timeout=20000)
            txt = pg.inner_text("#owntimers")
            self.assertIn("Timer 1: On", txt)
            self.assertIn("7:35 PM", txt)
            self.assertIn("Timers on", txt)
            self.assertIn("can turn the lights on or off by itself", txt)
            self.assertIn("hasn\u2019t been captured", txt.replace("'", "\u2019"))
            pg.click("[data-ownread]")
            _t.sleep(0.5)
            self.assertLessEqual(pg.evaluate("document.documentElement.scrollWidth"), w)
            self.assertEqual(errs, [])
            pg.close()


if __name__ == "__main__":
    unittest.main()
