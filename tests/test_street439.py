# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""4.39: street shows: houses playing the same show are on the same step at
the same moment, whenever each one's night started."""
import copy
import unittest
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from eaveluxos import sharecode, studio
from eaveluxos.schedule import ConfigError, Effect, Rule

NY = ZoneInfo("America/New_York")
EFFS = {k: Effect(k, k.title(), "builtin") for k in ("red", "green", "white")}


def rule(street=True, **kw):
    c = {"name": "Street", "on": "sunset", "off": "23:00", "effect": ["red", "green", "white"],
         "rotate_each": [2, 1, 3], "street": street, **kw}
    return Rule.from_config(0, c, EFFS)


class SameStep(unittest.TestCase):
    def test_houses_that_started_at_different_times_agree(self):
        r = rule()
        now = datetime(2026, 12, 5, 19, 7, 30, tzinfo=NY)
        a = r.pick(datetime(2026, 12, 5, 16, 41, tzinfo=NY), now)     # started at sunset
        b = r.pick(datetime(2026, 12, 5, 18, 0, tzinfo=NY), now)      # started at 6:00
        self.assertEqual(a, b)

    def test_and_across_time_zones(self):
        r = rule()
        now_ny = datetime(2026, 12, 5, 19, 7, 30, tzinfo=NY)
        now_la = now_ny.astimezone(ZoneInfo("America/Los_Angeles"))
        self.assertEqual(r.pick(now_ny - timedelta(hours=2), now_ny)[0].key,
                         r.pick(now_la - timedelta(minutes=5), now_la)[0].key)

    def test_steps_change_on_the_minute_in_the_playlist_order(self):
        r = rule()
        base = datetime(2026, 12, 5, 0, 0, tzinfo=timezone.utc)      # a whole number of 6-minute cycles since 1970
        self.assertEqual(int(base.timestamp() // 60) % 6, 0)
        got = [r.pick(base, base + timedelta(minutes=m, seconds=30))[0].key for m in range(7)]
        self.assertEqual(got, ["red", "red", "green", "white", "white", "white", "red"])
        a = r.pick(base, base + timedelta(minutes=1, seconds=59))
        b = r.pick(base, base + timedelta(minutes=2, seconds=0))
        self.assertNotEqual(a[1], b[1], "a new step at :00")

    def test_without_it_each_counts_from_its_own_start(self):
        r = rule(street=False)
        now = datetime(2026, 12, 5, 19, 7, 30, tzinfo=NY)
        a = r.pick(datetime(2026, 12, 5, 19, 0, tzinfo=NY), now)
        b = r.pick(datetime(2026, 12, 5, 19, 3, tzinfo=NY), now)
        self.assertNotEqual(a[0].key, b[0].key)

    def test_one_pattern_or_nightly_isnt_a_street_show(self):
        self.assertFalse(Rule.from_config(0, {"name": "x", "on": "sunset", "off": "23:00", "effect": "red", "street": True}, EFFS).street)
        self.assertFalse(rule(rotate="nightly", rotate_each=None).street)

    def test_street_is_true_or_false(self):
        with self.assertRaises(ConfigError):
            rule(street="yes")


class SharedAndSaved(unittest.TestCase):
    SHOW = {"name": "Our street", "fade": 0, "street": True,
            "keyframes": [{"pattern": {"label": "Red", "colors": ["#FF0000"], "counts": [1]}, "minutes": 2},
                          {"pattern": {"label": "Green", "colors": ["#00FF00"], "counts": [1]}, "minutes": 1}]}

    def test_the_code_keeps_it(self):
        code = sharecode.encode_show(self.SHOW)["code"]
        self.assertTrue(sharecode.decode(code)["show"].get("street"))
        plain = sharecode.encode_show({**self.SHOW, "street": False})["code"]
        self.assertNotIn("street", sharecode.decode(plain)["show"])

    def test_refused_when_not_a_yes_or_no(self):
        with self.assertRaises(ValueError):
            studio.check_show({**self.SHOW, "street": "1"})


from tests.test_local43 import ServerBase  # noqa: E402


class InTheApp(ServerBase):
    def test_studio_save_makes_a_street_rule(self):
        out = self.app.studio("save", {"show": SharedAndSaved.SHOW, "schedule": True, "on": "sunset", "off": "23:00"})
        r = next(x for x in self.app.store.settings["rules"] if x["name"] == out["rule"])
        self.assertTrue(r["street"])
        self.assertEqual(r["rotate_each"], [2, 1])

    def test_the_scheduler_wakes_on_the_minute_while_one_runs(self):
        s = copy.deepcopy(self.app.store.settings)
        keys = list(s["effects"])[:2]
        s["rules"] = [{"name": "Street", "on": "00:00", "off": "23:59", "effect": keys, "rotate_each": [1, 1], "street": True}]
        self.app.save_settings(s)
        self.app.rebuild()
        c = self.app.ctrl
        with c.lock:
            self.assertTrue(c._street_now())
        st = c.status()
        self.assertTrue(st["rotation"]["street"])


if __name__ == "__main__":
    unittest.main()


import socket  # noqa: E402
import struct  # noqa: E402
import threading  # noqa: E402
import time  # noqa: E402

from eaveluxos import clocksync, schedule  # noqa: E402


def fake_ntp(offset, kod=False):
    """A time server on this computer, offset seconds ahead."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.bind(("127.0.0.1", 0))

    def serve():
        try:
            data, addr = s.recvfrom(512)
        except OSError:
            return
        now = time.time() + offset + clocksync.NTP_EPOCH

        def pk(t):
            return struct.pack("!II", int(t), int((t % 1) * 2 ** 32))
        resp = bytes([0x24, 0 if kod else 2]) + bytes(22) + data[40:48] + pk(now) + pk(now)
        s.sendto(resp, addr)
    threading.Thread(target=serve, daemon=True).start()
    return s


class ClockCheck(unittest.TestCase):
    def query(self, offset, **kw):
        srv = fake_ntp(offset, **kw)
        self.addCleanup(srv.close)
        port = srv.getsockname()[1]

        class S(socket.socket):
            def sendto(self, data, addr):
                return super().sendto(data, ("127.0.0.1", port))
        return clocksync.sntp("ignored", sock_factory=lambda: S(socket.AF_INET, socket.SOCK_DGRAM))

    def test_measures_the_offset(self):
        off, rtt = self.query(4.2)
        self.assertAlmostEqual(off, 4.2, delta=0.05)
        self.assertGreaterEqual(rtt, -0.01)

    def test_kiss_of_death_is_refused(self):
        with self.assertRaises(OSError):
            self.query(1.0, kod=True)

    def test_check_applies_a_small_offset_and_not_a_huge_one(self):
        c = clocksync.Clock(servers=("a",), query=lambda h: (3.5, 0.02))
        self.assertEqual(c.check()["offset"], 3.5)
        self.assertEqual(c.offset, 3.5)
        c = clocksync.Clock(servers=("a",), query=lambda h: (7200.0, 0.02))
        st = c.check()
        self.assertEqual(c.offset, 0.0)
        self.assertIn("120 minutes slow", st["error"])

    def test_falls_back_to_the_next_server_and_says_when_none_answer(self):
        calls = []

        def q(h):
            calls.append(h)
            if h == "a":
                raise OSError("timed out")
            return (-1.25, 0.03)
        c = clocksync.Clock(servers=("a", "b"), query=q)
        self.assertEqual(c.check()["server"], "b")
        c = clocksync.Clock(servers=("a",), query=lambda h: (_ for _ in ()).throw(OSError("no network")))
        self.assertIn("couldn't be reached", c.check()["error"])
        self.assertEqual(c.offset, 0.0)

    def test_street_shows_use_internet_time(self):
        r = rule()
        base = datetime(2026, 12, 5, 0, 1, 59, tzinfo=timezone.utc)     # red ends at 0:02
        old = schedule.street_offset
        try:
            schedule.street_offset = lambda: 0.0
            a = r.pick(base, base)
            schedule.street_offset = lambda: 2.0        # this clock is 2 s slow: it's already the next minute
            b = r.pick(base, base)
        finally:
            schedule.street_offset = old
        self.assertNotEqual(a[1], b[1])


try:
    from playwright.sync_api import sync_playwright
except ImportError:          # pragma: no cover
    sync_playwright = None


@unittest.skipIf(sync_playwright is None, "Playwright isn't installed")
class Screens(ServerBase):
    def test_studio_saves_a_street_show_and_the_rule_says_so(self):
        import json as _json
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
        base = f"http://127.0.0.1:{srv.server_address[1]}/"
        pg.goto(base + "#home")
        pg.evaluate("s => localStorage.setItem('elx-studio', s)", _json.dumps({k: v for k, v in SharedAndSaved.SHOW.items() if k != "street"}))
        pg.goto(base + "#studio")
        pg.wait_for_selector("#ststreet", state="attached", timeout=15000)
        self.assertIn("This computer", pg.inner_text(".panel:has(#ststreet)"))
        pg.click("label:has(#ststreet)")
        self.assertTrue(pg.eval_on_selector("#ststreet", "e => e.checked"))
        pg.click("[data-stsave]")
        for _ in range(50):
            if any(r.get("street") for r in self.app.store.settings.get("rules") or []):
                break
            pg.wait_for_timeout(100)
        r = next(r for r in self.app.store.settings["rules"] if r.get("street"))
        self.assertEqual(r["rotate_each"], [2, 1])
        pg.goto(base + "#schedule")
        pg.reload()
        pg.wait_for_selector(".badge:has-text('Street show')", state="attached", timeout=15000)
        self.assertEqual(errs, [])
