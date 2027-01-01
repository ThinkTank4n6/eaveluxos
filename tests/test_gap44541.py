# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""4.45.41, second test version (Chris, Dec 30, 6:21 PM, Wireshark): an on or
off next to a question ("what do you hold?") is lost, so lanlink.GAP seconds
go between the two, either way, and the retries too."""
import json
import subprocess
import sys
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from eaveluxos import controller as C, lanlink as L, newer
from eaveluxos.localmode import look_of
from eaveluxos.server import make_server
from tests import test_confirm44533 as base

try:
    from playwright.sync_api import sync_playwright
except ImportError:                     # pragma: no cover
    sync_playwright = None

HERE, DEV = Path(__file__).resolve().parent, base.DEV
GAP = 0.4


class Repro(unittest.TestCase):
    def test_it_prints_bug_then_ok(self):
        run = lambda *a: subprocess.run([sys.executable, str(HERE / "repro_min_question_undoes_switch.py"), *a],
                                        capture_output=True, text=True, timeout=30).stdout
        self.assertTrue(run().startswith("BUG"), run())
        self.assertTrue(run("--fixed").startswith("OK"), run("--fixed"))


class Gap(base.Base):
    def setUp(self):
        super().setUp()
        L._last.clear()
        p = mock.patch.object(L, "GAP", GAP)
        p.start()
        self.addCleanup(p.stop)
        self.addCleanup(L._last.clear)
        self.lan = self.c.lan

    def test_without_the_gap_it_is_lost(self):
        """The pretend controller does what Chris's did."""
        self.ctl.needs_gap, L.GAP = 30, 0          # (30: a slow computer took more than 0.3 seconds between the two)
        self.ctl._power_at, self.ctl.switch = -1e9, 1
        self.lan.switch(DEV)
        self.lan.power(DEV, False)
        self.assertEqual(self.ctl.switch, 1)

    def test_a_press_right_after_a_question(self):
        self.ctl.needs_gap = 0.3
        for on in (False, True, False):
            self.lan.switch(DEV)
            self.assertTrue(self.lan.power(DEV, on))
            self.assertEqual(self.lan.switch(DEV), int(on), "and the question after it waits too")

    def test_an_on_or_off_right_after_another_goes_at_once(self):
        self.lan.power(DEV, True)
        t = time.monotonic()
        self.lan.power(DEV, False)
        self.assertLess(time.monotonic() - t, GAP)

    def test_a_waiting_question_lets_a_press_go_first(self):
        self.lan.power(DEV, True)
        th = threading.Thread(target=self.lan.switch, args=(DEV,))
        th.start()
        time.sleep(0.05)
        t = time.monotonic()
        self.assertTrue(self.lan.power(DEV, False))
        self.assertLess(time.monotonic() - t, GAP)
        self.ctl.needs_gap = 0.3
        th.join(5)
        self.assertEqual(self.ctl.switch, 0, "and it waited again after that press")

    def test_a_newer_press_ends_the_wait(self):
        self.lan.switch(DEV)
        n = len(self.ctl.powers)
        with self.assertRaises(newer.Newer), newer.scope(lambda: True):
            self.lan.power(DEV, True)
        self.assertEqual(len(self.ctl.powers), n)

    def test_the_retry_waits_and_works(self):
        self.set(False)
        time.sleep(GAP)
        self.later.q.clear()
        self.ctl.deaf_power = 1
        self.set(True)
        self.ctl.needs_gap = 0.3
        n = len(self.ctl.powers)
        self.step()                                     # it says off
        self.assertEqual(len(self.ctl.powers), n, "not on the heels of the question")
        chk = self.c.switch_check[DEV]
        self.assertEqual((chk["state"], chk["says"], chk["tried"]), ("checking", 0, False), "the page: still Checking")
        self.assertTrue(0 < self.checks()[-1].delay <= GAP)
        time.sleep(GAP)
        self.step()                                     # sent again
        self.assertEqual((len(self.ctl.powers), self.ctl.switch), (n + 1, 1))
        time.sleep(GAP)
        self.step()
        self.assertEqual(self.c.switch_check[DEV]["state"], "confirmed")

    def test_tried_once_it_has_been_sent_again_in_vain(self):
        self.ctl.deaf_power = 9
        L.GAP = 0
        self.set(True)
        self.step()
        self.assertFalse(self.c.switch_check[DEV]["tried"])
        self.step()
        self.assertTrue(self.c.switch_check[DEV]["tried"])

    def test_a_press_before_the_retry_goes_ends_it(self):
        self.ctl.deaf_power = 1
        self.set(True)
        self.step()
        waiting = self.checks()[-1]
        self.set(False)
        n = len(self.ctl.powers)
        waiting.fn(*waiting.args)
        self.assertEqual(len(self.ctl.powers), n)

    def test_the_colors_use_the_checks_answer(self):
        """8 seconds after "on": the check asked at 5, so no question more."""
        self.set(False)
        self.later.q.clear()
        self.set(True)
        self.step()
        reads = lambda: sum(b[:1] == bytes([L.SUB_TIME]) for _, _, b in self.ctl.frames(L.CMD_REQUEST))
        n, shown = reads(), len(self.ctl.previews)
        t = [t for t in self.later.q if t.fn != self.c._confirm_run][0]
        t.fn(*t.args)
        self.assertEqual((reads(), len(self.ctl.previews)), (n, shown + 1))

    def test_the_real_numbers(self):
        self.assertGreaterEqual(C.CONFIRM_AT[0], 5.0)


class SecondLook(base.Base):
    """The production review of test version 2 (Dec 30): faults its own tests missed."""

    def setUp(self):
        super().setUp()
        L._last.clear()
        self.addCleanup(L._last.clear)
        self.lan = self.c.lan

    def gap(self, needs=0.3):
        p = mock.patch.object(L, "GAP", GAP)
        p.start()
        self.addCleanup(p.stop)
        self.ctl.needs_gap = needs
        self.ctl._read_at = -1e9                        # (what setUp asked is long ago)
        self.assertNotEqual(self.ctl.switch, 1)

    def shown(self):
        """What the page says, from what the app really sends it."""
        src = (HERE.parent / "eaveluxos" / "static" / "app.js").read_text(encoding="utf-8")
        cut = src[src.index("function lightsCheck(st) {"):].split("\n}\n")[0] + "\n}\n"
        st = json.dumps({k: v for k, v in self.c.status().items() if k in ("switch_check", "target", "error")})
        return subprocess.run(["node", "-e", f"{cut}console.log(lightsCheck({st}))"], capture_output=True, text=True,
                              encoding="utf-8", timeout=30).stdout.strip()

    def test_a_page_opened_as_on_is_being_sent(self):
        self.gap()
        self.ctl.greet_delay = 0.15
        loc, _ = self.app.local(write=False, dev=DEV)
        th = threading.Thread(target=self.lan.power, args=(DEV, True))
        th.start()
        time.sleep(0.05)                                # it has the connection; the page waits for it
        loc.read()
        th.join()
        self.assertEqual(self.ctl.switch, 1)

    def test_and_test_connection(self):
        self.gap()
        self.lan.power(DEV, True)
        with mock.patch.object(L, "take", wraps=L.take) as took, mock.patch.object(L, "TCP_PORT", self.ctl.port):
            self.app.musiclink_test("127.0.0.1", read=True)
        self.assertEqual(took.call_args[0][2], "read")
        self.assertEqual(self.ctl.switch, 1)

    def test_the_page_says_checking_until_a_retry_failed(self):
        self.ctl.deaf_power = 9
        self.set(True)
        self.assertEqual(self.shown(), "checking")
        self.step()
        self.assertEqual(self.shown(), "checking", "sent again just now")
        self.step()
        self.assertEqual(self.shown(), "otherwise", "the retry failed too")

    def test_no_retry_is_claimed_that_wasnt_sent(self):
        self.ctl.deaf_power = 9
        self.set(True)
        self.lan.ask_once = lambda dev: (None, "ignored")
        self.step()                                     # it didn't answer: nothing was sent again
        del self.lan.ask_once
        self.step()
        self.assertFalse(self.c.switch_check[DEV]["tried"])

    def test_a_shows_next_look_sends_only_the_pattern(self):
        self.set(True)
        self.lan.on_at.clear()                          # (switched on a while ago)
        n, shown = len(self.ctl.powers), len(self.ctl.previews)
        px = lambda c: C.Effect.from_config("x", {"colors": [c], "counts": [4]})
        wish = self.c.manual(True, obj=px("#FF0000"), expires_min=10, keep_on=True)
        self.settle()
        self.assertEqual((len(self.ctl.powers) - n, len(self.ctl.previews) - shown), (0, 1))
        self.c.manual(True, obj=px("#00FF00"), expires_min=10, unless_newer_than=wish)
        self.settle()
        self.assertGreaterEqual(len(self.ctl.powers) - n, 1, "anything else by hand still switches them on")

    def test_a_flash_seconds_after_on(self):
        self.ctl.live_undoes_on = True
        self.set(True)
        L._last.pop((self.lan.host(DEV), "read"), None)      # (setUp's; "on" would wait for it, past the flash's end)
        with mock.patch.object(L, "GAP", 5.0):
            n = len(self.ctl.powers)
            self.c.start_flash(seconds=5, label="Test", effect=self.c.cfg.effects["christmas"])
            self.settle()
        self.assertEqual(self.ctl.switch, 1)
        self.assertEqual([v for _, v in self.ctl.powers[n:]], [1], "\"on\" again, after the pattern")

    def test_patterns_this_app_changed_are_read_again(self):
        self.lan.looks[DEV] = (time.monotonic(), {"a": []})
        self.assertEqual(self.lan._known(DEV)[1], {"a": []})
        L.note(self.lan.host(DEV), "patterns")
        self.assertIsNone(self.lan._known(DEV)[1])

    def test_no_answer_isnt_not_there(self):
        px = [{"index": 0, "count": 4, "color": 0xFF0000, "disable": False}]
        mine = {"category": 1, "mode": 1, "speed": 60, "brightness": 113, "pixels": px}
        self.lan.looks[DEV] = (time.monotonic() - 3000, {look_of(mine): []})
        self.lan._once = lambda dev, fn, wait=3: (None, "ignored")
        self.assertTrue(self.lan.holds(DEV, mine))

    def test_dark_twice_is_said(self):
        self.set(True)
        self.step()
        self.c._confirm_mark(DEV, self.lan.power_sent[DEV], dark=True)
        self.c.went_dark(DEV)
        self.assertIn("off again", self.c.events[0]["msg"])

    def test_off_during_music_zones_ends_the_show_first(self):
        class Show:
            why, last_error = None, ""

            def stop(self, tab, why):
                self.why = why

            def running(self):
                return self.why is None
        z = self.app.zoneshows[DEV] = Show()
        self.addCleanup(self.app.zoneshows.clear)
        self.c.end_show()
        self.assertEqual(z.why, "app")

    # The fresh read of the third test version (Dec 31)

    def test_the_cloud_keeps_the_same_distance(self):
        self.gap()
        self.lan.ask_once(DEV)                          # a question, just now
        t = time.monotonic()
        with mock.patch.object(self.lan, "power", return_value=False):      # the home network can't be used
            self.c._switch(DEV, 1)
        self.assertGreater(time.monotonic() - t, GAP * 0.7)
        self.assertEqual(self.cloud_switches()[-1:], [1])
        self.assertGreater(L.gap_left(self.lan.host(DEV), "read"), 0, "and no question right after it")

    def test_a_first_press_doesnt_ask_first(self):
        px = [{"index": 0, "count": 4, "color": 0xFF0000, "disable": False}]
        mine = {"category": 1, "mode": 1, "speed": 60, "brightness": 113, "pixels": px}
        self.lan.looks[DEV] = (time.monotonic() - 9000, {"other": []})
        with mock.patch.object(self.lan, "_once", return_value=(None, "ignored")) as asked:
            self.assertFalse(self.lan.holds(DEV, mine))
            self.assertFalse(asked.called)
            self.lan.looks.clear()
            for _ in range(3):
                self.assertFalse(self.lan.holds(DEV, mine))
            self.assertEqual(asked.call_count, 1, "never answered: asked once, not at every press")

    def test_back_to_the_schedule_with_fades_seconds_after_on(self):
        self.ctl.live_undoes_on = True
        self.set(True)
        L._last.pop((self.lan.host(DEV), "read"), None)
        with mock.patch.object(L, "GAP", 5.0):
            self.c._apply(True, self.c.cfg.effects["christmas"], fade=2)
        self.assertEqual(self.ctl.switch, 1)

    def test_a_show_isnt_started_right_after_a_press(self):
        self.gap()
        self.lan.power(DEV, True)
        self.assertEqual(self.ctl.switch, 1)
        self.app.musiclink({"op": "start", "tab": "t1", "pattern": 0, "sensitivity": 8})
        self.addCleanup(self.app.lanshow.stop)
        self.assertEqual(self.ctl.switch, 1)

    def test_off_while_a_show_is_connecting(self):
        self.ctl.greet_delay = 0.4
        err = []

        def start():
            try:
                self.app.musiclink({"op": "start", "tab": "t1", "pattern": 0, "sensitivity": 8})
            except Exception as e:
                err.append(str(e))
        th = threading.Thread(target=start)
        th.start()
        time.sleep(0.15)
        self.c.manual(False)
        th.join()
        self.assertIn("stopped while it was starting", err[0])
        self.assertNotIn(1, self.sent()[-1:])
        self.assertFalse(self.app.lanshow.running())


class OnPatternOn(base.Base):
    """Test version 4 (Chris, Dec 31, 12:12 to 12:31 PM, Wireshark): his
    controller ignored each pattern sent while its lights were off, and came
    on in the last one it had for 9 seconds; and after music from this
    computer it refused "on" over the home network in 2 rounds of 3, and took
    it through Trimlight's cloud."""

    def order(self, since):
        names = {L.SUB_POWER: "switch", L.SUB_PREVIEW: "live", L.SUB_SHOW: "saved"}
        return [names[b[0]] for _, _, b in self.ctl.frames(L.CMD_REQUEST)[since:] if b[0] in names]

    def frames(self):
        return len(self.ctl.frames(L.CMD_REQUEST))

    def test_the_right_pattern_comes_on(self):
        self.ctl.live_undoes_on = True
        self.ctl.showing, n = None, self.frames()
        self.set(True)
        self.assertEqual(self.order(n), ["switch", "live", "switch"])
        self.assertEqual(self.ctl.switch, 1)
        self.assertIsNotNone(self.ctl.showing, "it took the pattern: its lights were on")

    def test_no_question_between_them(self):
        """Nothing known of its saved patterns: not asked right after "on"."""
        self.c.lan.looks.clear()
        n = self.frames()
        with mock.patch.object(self.c.lan, "holds", return_value=False):
            self.set(True)
        asked = [b[0] for _, _, b in self.ctl.frames(L.CMD_REQUEST)[n:]]
        self.assertNotIn(L.SUB_TIME, asked)

    def test_with_the_lights_on_the_pattern_goes_first(self):
        self.set(True)
        self.step()
        n = self.frames()
        self.set(True)
        self.assertEqual(self.order(n), ["live", "switch"], "no wait, and no moment of the old pattern")

    def count(self, phase, i=1):
        from eaveluxos.countdown import step_effect
        c = {"id": "n", "name": "NYE", "colors": ["#FFD700", "#FFFFFF", "#C0C0C0"]}
        n = self.frames()
        self.assertTrue(self.app._countdown_show(step_effect(c, phase, i, 19), 30, "NYE"))
        self.settle()
        return self.order(n)

    def test_a_countdowns_next_step_when_on_was_refused(self):
        """Dec 31, 11:50 PM: refused, and 16 patterns went to dark lights."""
        self.ctl.deaf_power = 99
        self.assertEqual(self.count("build", 0), ["switch", "live", "switch"])
        while self.checks():
            self.step()
        self.assertEqual(self.c.switch_check[DEV]["state"], "failed")
        self.ctl.deaf_power = 0
        self.assertEqual(self.count("build", 1), ["switch", "live", "switch"])
        self.assertEqual(self.ctl.switch, 1)
        self.step()
        self.c.lan.on_at.clear()                        # (on for a while)
        self.assertEqual(self.count("build", 2), ["live"], "and the pattern alone once they are on")

    def test_a_countdowns_last_seconds_are_only_colors(self):
        """Each took 1.5 seconds with its "on", and midnight came 3 seconds late."""
        self.count("build", 0)
        with mock.patch.object(L, "GAP", 5.0):          # seconds after an "on"
            self.assertEqual([self.count("final", k) for k in (10, 9, 8)], [["live"]] * 3)

    def test_about_two_seconds_between_them(self):
        with mock.patch.object(L, "ON_TAKES", 0.5):
            self.set(True)
        (a, _), (b, _) = self.ctl.powers[-2:]
        live = self.ctl.previews[-1]
        self.assertGreater(live - a, 0.45)
        self.assertGreaterEqual(b, live)

    def test_off_pressed_between_them(self):
        with mock.patch.object(L, "ON_TAKES", 1.0):
            th = threading.Thread(target=self.c.manual, args=(True, "christmas"))
            th.start()
            time.sleep(0.4)
            self.c.manual(False)
            th.join()
        self.settle()
        self.assertEqual(self.ctl.switch, 0)
        self.assertEqual(self.ctl.powers[-1][1], 0)

    def show(self):
        """A show of the Music button's, begun and ended; then Off."""
        self.c.start_music(None)
        self.settle()
        self.c.stop_music()
        self.c.manual(False)
        self.settle()
        self.ctl.switch = 0
        self.F.STATE["log"].clear()

    def test_after_a_show_the_cloud_at_the_first_refusal(self):
        self.show()
        self.ctl.deaf_power = 9
        self.set(True)
        n = len(self.ctl.powers)
        self.step()
        self.assertEqual((self.cloud_switches(), len(self.ctl.powers) - n), ([1], 0))
        self.ctl.deaf_power, self.ctl.switch = 0, 1             # it took that one
        said = self.step()[1]
        self.assertTrue(any("sending it 1 time over the home network and once through" in r for r in said), said)
        self.assertNotIn(DEV, self.c.since_show)

    def test_the_right_pattern_follows_the_clouds_on(self):
        """Dec 31, 12:27:01 PM: the last pattern for 23 seconds after it."""
        self.show()
        self.ctl.deaf_power = 9
        self.set(True)
        self.step()
        self.ctl.deaf_power, self.ctl.switch = 0, 1
        lan = self.c.lan
        L._last[(lan.host(DEV), "power")] = time.monotonic() - 10        # (the check comes 10 seconds after it)
        with mock.patch.object(lan, "timer", wraps=lan.timer) as timer:
            self.step()
        waits = [k.args[0] for k in timer.call_args_list if k.args[1] != self.c._confirm_well]
        self.assertLess(min(waits), 0.1, "sent now, not 8 seconds after the answer")

    def test_and_over_the_home_network_when_the_cloud_is_down(self):
        self.show()
        self.ctl.deaf_power = 1
        self.set(True)
        with mock.patch.object(self.c.api, "set_switch", side_effect=C.TrimlightError("down")):
            self.step()
            t = self.later.q[-1]
            t.fn(*t.args)
        self.assertEqual(self.ctl.switch, 1)

    def test_the_cloud_didnt_help(self):
        """After a show, and it says off after the cloud too: over the home network."""
        self.show()
        self.ctl.deaf_power = 1
        self.set(True)
        self.step()
        self.assertEqual((self.cloud_switches(), self.ctl.switch), ([1], 0))
        self.step()
        self.assertEqual(self.ctl.switch, 1)
        self.step()
        self.assertEqual(self.c.switch_check[DEV]["state"], "confirmed")

    def test_the_pattern_between_them_fails(self):
        """It goes through the cloud, and "on" still goes after it."""
        self.F.STATE["log"].clear()
        with mock.patch.object(self.c.lan, "preview", return_value=False):
            n = len(self.ctl.powers)
            self.set(True)
        self.assertEqual([v for _, v in self.ctl.powers[n:]], [1, 1])

    def test_a_fade_that_has_no_steps_still_waits(self):
        self.c.known_on = False
        with mock.patch.object(L, "ON_TAKES", 0.5), mock.patch.object(self.c, "_fade", return_value=False) as f:
            self.c._apply(True, self.c.cfg.effects["christmas"], fade=3)
        self.assertTrue(f.called)
        self.assertGreater(self.ctl.previews[-1] - self.ctl.powers[-2][0], 0.45)

    def test_switched_off_elsewhere_since(self):
        self.set(True)
        self.step()
        self.c.lan.said_at[DEV] = (time.monotonic(), 0)
        n = self.frames()
        self.set(True)
        self.assertEqual(self.order(n), ["switch", "live", "switch"])

    def test_at_any_other_time_the_home_network_again(self):
        self.show()
        self.set(True)
        self.step()                                     # confirmed: the show is behind it
        self.set(False)
        self.ctl.deaf_power = 1
        self.F.STATE["log"].clear()
        self.set(True)
        self.step()
        self.assertEqual((self.cloud_switches(), self.ctl.switch), ([], 1))

    def test_a_pages_answer_is_enough_for_the_check(self):
        lan = self.c.lan
        self.set(True)
        L._last[(lan.host(DEV), "power")] = time.monotonic() - 6
        self.app._local_read(fresh=True, dev=DEV)
        with mock.patch.object(L, "GAP", 5.0), mock.patch.object(lan, "_once", side_effect=AssertionError("asked again")):
            self.assertEqual(lan.ask_once(DEV), (1, ""))
        L._last[(lan.host(DEV), "power")] = time.monotonic()        # but not one from before the on or off
        with mock.patch.object(L, "GAP", 5.0), mock.patch.object(lan, "_once", return_value=(0, "")):
            self.assertEqual(lan.ask_once(DEV), (0, ""))


@unittest.skipIf(sync_playwright is None, "Playwright isn't installed")
class PageAndApp(base.Base):
    def test_lights_that_never_answer_to_on(self):
        """The real page, server and app; only the controller is pretend.
        Test version 2's own tests gave the page made-up answers, and passed."""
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
        pg.goto(f"http://127.0.0.1:{srv.server_address[1]}/#home")
        pg.wait_for_function("() => typeof S !== 'undefined' && S.status && S.status.target")
        pill = lambda: pg.evaluate("async () => { await refreshStatus(); return document.querySelector('#pill').textContent; }")
        self.ctl.deaf_power = 9
        self.set(True)
        self.assertEqual(pill(), "Checking\u2026")
        self.step()
        self.assertEqual(pill(), "Checking\u2026", "sent again just now")
        self.step()
        self.assertEqual(pill(), "Lights on? Not confirmed")
        self.ctl.deaf_power = 0
        self.set(True)
        self.step()
        self.assertEqual(pill(), "Lights on")


if __name__ == "__main__":
    unittest.main()
