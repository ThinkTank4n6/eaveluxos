# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""4.36: while Trimlight's cloud can't be read, the controllers' switches are
checked over the home network (every 10 minutes, the switch only), and two
wrong answers in a row set the lights again."""
import unittest

from eaveluxos import controller as C, lanlink as L
from eaveluxos.api import TrimlightError
from tests.test_power4166 import ShortPowerCut

DEV = "TL-EDGE-01"


class ReadSwitch(unittest.TestCase):
    def body(self, sw, n_said=44, n_held=2):
        d = bytes([sw]) + bytes(21) + bytes([n_said]) + bytes(L.RECORD * n_held)
        return bytes([L.SUB_TIME]) + len(d).to_bytes(2, "big") + d

    def test_a_cut_short_answer_still_tells_the_switch(self):
        with self.assertRaises(L.LinkError):
            L.read_state(self.body(1))               # Jeff's: the full read is refused
        self.assertEqual(L.read_switch(self.body(1)), 1)
        self.assertEqual(L.read_switch(self.body(0)), 0)
        self.assertEqual(L.read_switch(self.body(2)), 2)

    def test_odd_answers_are_refused(self):
        for b in (b"", b"\x99\x00\x01\x01", self.body(7)):
            with self.assertRaises(L.LinkError):
                L.read_switch(b)


class CloudDown(ShortPowerCut):
    def setUp(self):
        super().setUp()

        def down(*a, **k):
            raise TrimlightError("Network error: the internet is down")
        self.c.api.get_device = down
        self.asked = []
        self.answer = 1                                  # the lights are on, as they should be
        self.c.lan.switch = lambda dev: self.asked.append(dev) or self.answer

    def watch(self, n=1):
        said = []
        for _ in range(n):
            self.c.lan_watch_at = 0                       # (10 minutes on)
            said += self.check()
            if self.c.lan_watch_thread:                   # (it asks on its own thread)
                self.c.lan_watch_thread.join(5)
            said += self.check(0) + [e["msg"] for e in list(self.c.events)[-2:]]
        return said

    def test_asks_the_controller_itself_when_the_cloud_cant_be_read(self):
        self.watch()
        self.assertEqual(self.asked, [DEV])
        self.assertEqual(self.c.lan_watch[DEV]["switch"], 1)
        self.assertEqual(self.c.lan_watch[DEV]["want"], 1)

    def test_not_more_than_every_10_minutes(self):
        self.watch()
        self.check(3)                                     # cloud checks fail again, sooner
        self.assertEqual(len(self.asked), 1)

    def test_two_wrong_answers_set_the_lights_again(self):
        self.answer = 0                                   # switched off from outside
        self.assertFalse([m for m in self.watch() if "Restoring" in m], "one isn't enough")
        said = self.watch()
        self.assertTrue(any("the controller itself said so over the home network" in m for m in said), said)
        self.assertIsNone(self.c.applied_key, "sent again on the next pass")

    def test_a_right_answer_between_resets_the_count(self):
        self.answer = 0
        self.watch()
        self.answer = 1
        self.watch()
        self.answer = 0
        self.assertFalse([m for m in self.watch() if "Restoring" in m])

    def test_the_count_starts_again_for_new_lights(self):
        self.answer = 0                                   # wrong once while they should be on
        self.watch()
        self.c.manual(False)                              # new lights: off
        self.c.next_try = 0
        self.c.tick()
        self.answer = 1                                   # wrong for these, the first time
        self.assertFalse([m for m in self.watch() if "Restoring" in m], "the first wrong answer for these lights")

    def test_no_answer_is_not_wrong(self):
        self.answer = None
        self.assertFalse([m for m in self.watch(3) if "Restoring" in m])

    def test_not_while_the_controllers_own_timers_run_it(self):
        for t in (C.Target("x|timer|0", True, delegated=True), C.Target("off|timer", False)):
            self.c.applied_key = t.key
            self.c.lan_watch_at = 0
            self.c._lan_watch(t, 10_000.0)
        self.assertIsNone(self.c.lan_watch_thread)
        self.assertEqual(self.asked, [])

    def test_not_before_the_lights_are_settled(self):
        self.c.applied_key = "something else"
        self.c._lan_watch(C.Target("y", True), 10_000.0)
        self.assertEqual(self.asked, [])

    def test_a_silent_controller_doesnt_hold_the_schedule(self):
        import threading, time
        gate = threading.Event()
        self.c.lan.switch = lambda dev: gate.wait(5) and None
        self.c.lan_watch_at = 0
        t0 = time.monotonic()
        self.check()
        self.assertLess(time.monotonic() - t0, 2, "the tick went on while the check waited")
        self.assertTrue(self.c.lan_watch_thread.is_alive())
        self.c.lan_watch_at = 0
        self.check()                                      # no second check while one is asking
        gate.set()
        self.c.lan_watch_thread.join(5)

    def test_answers_for_lights_that_moved_on_are_dropped(self):
        self.answer = 0
        self.watch()
        def moved(dev):
            self.c.applied_key = "the lights moved on"
            return 0
        self.c.lan.switch = moved
        self.c.lan_watch_at = 0
        self.check()
        self.c.lan_watch_thread.join(5)
        self.assertEqual(self.c.lan_wrong, 1, "not counted")

    def test_the_cloud_answering_again_clears_the_count(self):
        self.answer = 0
        self.watch()
        self.c.api.get_device = type(self.c.api).get_device.__get__(self.c.api)
        self.check()
        self.assertEqual(self.c.lan_wrong, 0)


for _n in [n for n in vars(ShortPowerCut) if n.startswith("test_")]:     # (only the tests here)
    setattr(CloudDown, _n, None)


class HealthShowsIt(ShortPowerCut):
    def test_health_status_has_the_watch(self):
        self.c.lan_watch[DEV] = {"at": 1.0, "switch": 1, "want": 1}
        d = next(x for x in self.app.health_status()["devices"] if x["id"] == DEV)
        self.assertEqual(d["watch"]["switch"], 1)



for _n in [n for n in vars(ShortPowerCut) if n.startswith("test_")]:
    setattr(HealthShowsIt, _n, None)


if __name__ == "__main__":
    unittest.main()


try:
    from playwright.sync_api import sync_playwright
except ImportError:          # pragma: no cover
    sync_playwright = None


@unittest.skipIf(sync_playwright is None, "Playwright isn't installed")
class HealthScreen(ShortPowerCut):
    def test_the_card_says_what_the_controller_said(self):
        import threading
        import time
        from eaveluxos.server import make_server
        self.c.lan_watch[DEV] = {"at": time.time() - 120, "switch": 1, "want": 0}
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
        pg = br.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(f"http://127.0.0.1:{srv.server_address[1]}/#health")
        pg.wait_for_selector(".hcard", timeout=15000)
        txt = pg.inner_text("#main")
        self.assertIn("asked the controller itself 2 min", txt)
        self.assertIn("on, should be off", txt)
        self.assertEqual(errs, [])


for _n in [n for n in vars(ShortPowerCut) if n.startswith("test_")]:
    setattr(HealthScreen, _n, None)
