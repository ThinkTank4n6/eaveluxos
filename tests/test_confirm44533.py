# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""4.45.33 (Chris's log and what he saw: Dec 19 10:05 PM, Dec 23 8:08 PM,
Dec 24 8:43 and 8:49 AM): the log said "Over the home network: lights on",
Home said on, and the lights were dark until Run the schedule. The
controller doesn't answer an on or off, and the app never asked it
afterwards. Now it does: 5 seconds after each one; wrong, the command
again (twice); then through Trimlight's cloud as well; and once more after
that. The pretend controller here keeps its own switch and can take in an
on/off and do nothing, as his did."""
import json
import logging
import subprocess
import sys
import time
import types
import unittest
from pathlib import Path

from eaveluxos import controller as C, lanlink as L
from tests.test_local43 import ServerBase

HERE = Path(__file__).resolve().parent
DEV = "TL-EDGE-01"


class Later:
    """In place of threading.Timer: kept, and run when the test says."""

    def __init__(self):
        self.q = []

    def __call__(self, delay, fn, args=()):
        t = types.SimpleNamespace(delay=delay, fn=fn, args=args, daemon=True, start=lambda: None)
        self.q.append(t)
        return t


class Base(ServerBase):
    def setUp(self):
        super().setUp()
        self.app.local_commands(True)
        self.c = self.app.ctrl
        self.ctl.switch = 0                     # the lights are off, and the controller says so
        self.later = self.c.lan.timer = Later()
        self.c.tick()                           # (the controllers listed, whatever the schedule has sent)
        self.settle()
        # 4.45.37: off by hand, whatever the hour. The schedule these tests
        # start from turns the lights on at sunset in Philadelphia (4:43 PM that
        # day; 4.45.37 said "5 PM"); a test run after that began
        # with the lights on and the pretend controller saying so, and the
        # tests about a controller that ignores "on" then found it "on"
        # already. (Every full run of 4.45.33 to 4.45.36 here, and on GitHub,
        # happened to be earlier in the day; 4.45.37's own run crossed sunset.)
        self.c.manual(False)
        self.settle()
        self.ctl.switch = 0
        self.later.q.clear()
        self.F.STATE["log"].clear()

    def settle(self):
        """Nothing being sent: the scheduler's own thread has finished too."""
        end = time.monotonic() + 5
        while time.monotonic() < end:
            with self.c.lock:
                t = self.c._target(commit=False)
                if t.key == self.c.applied_key:
                    break
            self.c.next_try = 0
            self.c.tick()
            time.sleep(0.02)

    def set(self, on=True):
        n = len(self.ctl.powers)
        self.later.q.clear()
        self.c.manual(on, "christmas") if on else self.c.manual(False)
        end = time.monotonic() + 5
        while time.monotonic() < end and (len(self.ctl.powers) == n or not self.checks()):
            self.c.next_try = 0
            self.c.tick()
            time.sleep(0.02)
        self.settle()

    def checks(self):
        """Not the first "on"'s of a pair ("on", the pattern, "on": 4.45.41),
        which does nothing."""
        return [t for t in self.later.q if t.fn == self.c._confirm_run and t.args[4] == self.c.lan.pgen.get(DEV)]

    def step(self):
        """The next check, as its timer would run it. Returns what was logged."""
        t = self.checks()[0]
        self.later.q.remove(t)
        with self.assertLogs(C.log, logging.INFO) as cm:
            C.log.info("(step)")
            t.fn(*t.args)
        return t.delay, cm.output[1:]

    def sent(self):
        """Each on/off; "on", a live pattern, "on" counts once."""
        out, last = [], None
        for at, v in self.ctl.powers:
            if not (v == 1 and last and last[1] == 1 and any(last[0] < p < at for p in self.ctl.previews) and at - last[0] < 1):
                out.append(v)
            last = (at, v)
        return out

    def cloud_switches(self):
        return [b["payload"]["switchState"] for p, b in self.F.STATE["log"]
                if p == "/device/update" and "switchState" in (b.get("payload") or {})]


class Confirmed(Base):
    def test_the_standalone_repro(self):
        run = lambda *a: subprocess.run([sys.executable, str(HERE / "repro_min_on_written_never_checked.py"), *a],
                                        capture_output=True, text=True, timeout=30).stdout
        self.assertTrue(run().startswith("BUG"), run())
        self.assertTrue(run("--fixed").startswith("OK"), run("--fixed"))

    def test_an_ordinary_on_is_asked_about_once_and_nothing_else_is_sent(self):
        n = len(self.sent())
        self.set(True)
        self.assertEqual(self.sent()[n:], [1])
        self.assertEqual(self.c.switch_check[DEV]["state"], "checking")
        delay, said = self.step()
        self.assertEqual(delay, 5.0)
        self.assertTrue(any("confirmed its lights are on" in r for r in said), said)
        self.assertEqual(self.sent()[n:], [1], "not sent again")
        self.assertEqual(self.cloud_switches(), [], "and not through Trimlight's cloud")
        self.assertEqual(self.checks(), [], "one check, and done")
        self.assertEqual(self.c.switch_check[DEV]["state"], "confirmed")
        self.assertEqual(self.c.status()["switch_check"][DEV], {"want": 1, "state": "confirmed", "says": 1, "sent": 1, "tried": None})

    def test_and_an_ordinary_off(self):
        self.set(True)
        self.step()
        n = len(self.sent())
        self.set(False)
        _, said = self.step()
        self.assertEqual(self.sent()[n:], [0])
        self.assertTrue(any("confirmed its lights are off" in r for r in said), said)

    def test_an_on_the_controller_took_in_and_did_nothing_with_is_sent_again(self):
        self.ctl.deaf_power = 1                 # as on Dec 24, 8:43 AM
        n = len(self.sent())
        self.set(True)
        self.assertEqual(self.ctl.switch, 0, "the lights are dark, and the log says on")
        _, said = self.step()
        self.assertTrue(any("says its lights are off" in r and "sent it again" in r for r in said), said)
        self.assertEqual(self.sent()[n:], [1, 1])
        self.assertEqual(self.ctl.switch, 1, "lit")
        self.assertEqual(self.cloud_switches(), [])
        delay, said = self.step()
        self.assertEqual(delay, 5.0, "after the one sent again")
        self.assertTrue(any("now says its lights are on (after sending it 2 times over the home network)" in r
                            for r in said), said)
        self.assertEqual(self.c.switch_check[DEV]["sent"], 2)

    def test_then_the_pattern_follows_by_itself(self):
        """4.45.41: it used to go with one more "on" before it, which is what
        kept Chris's controller off."""
        self.ctl.deaf_power = 1
        self.set(True)
        self.step()
        n, p = len(self.sent()), len(self.ctl.previews)
        self.later.q = self.checks()
        self.step()
        self.assertEqual(self.sent()[n:], [])
        again = [t for t in self.later.q if t.fn != self.c._confirm_run]
        self.assertEqual(len(again), 3, "8 and 16 seconds from now, and one last look")
        again[0].fn(*again[0].args)
        self.assertEqual(len(self.ctl.previews), p + 1)
        self.assertEqual(self.checks(), [])

    def test_a_controller_that_keeps_ignoring_it_gets_it_through_the_cloud_too(self):
        self.ignored_three_times()

    def ignored_three_times(self):
        self.ctl.deaf_power = 99
        n = len(self.sent())
        self.set(True)
        self.step()
        self.step()
        self.assertEqual(self.sent()[n:], [1, 1, 1], "three times over the home network")
        self.assertEqual(self.cloud_switches(), [])
        delay, said = self.step()
        self.assertEqual(delay, 5.0, "after the second one sent again")
        self.assertEqual(self.cloud_switches(), [1], "then through Trimlight's cloud as well")
        self.assertTrue(any("sent it through Trimlight's cloud as well" in r and "(3 times)" in r for r in said), said)
        self.assertEqual(self.sent()[n:], [1, 1, 1], "(the switch only: nothing else went another way)")
        self.assertEqual(self.c.cloud_switch[DEV], 1)

    def test_and_says_so_when_the_cloud_did_it(self):
        self.ignored_three_times()
        self.ctl.switch = 1                     # (Trimlight's cloud reached it)
        delay, said = self.step()
        self.assertEqual(delay, C.CONFIRM_AFTER_CLOUD)
        self.assertTrue(any("now says its lights are on" in r and "and once through Trimlight's cloud" in r for r in said), said)
        self.assertEqual(self.c.switch_check[DEV]["state"], "confirmed")

    def test_and_says_so_on_home_when_nothing_worked(self):
        self.ignored_three_times()
        before = self.c.last_verify
        _, said = self.step()
        self.assertTrue(any("still says its lights are off" in r and "Check the controller" in r for r in said), said)
        self.assertEqual(self.c.switch_check[DEV]["state"], "failed")
        self.assertIn("still says its lights are off", self.c.events[0]["msg"])
        self.assertEqual(self.c.events[0]["level"], "warning")
        self.assertLessEqual(self.c.last_verify, before, "the regular check is due soon")
        self.assertEqual(self.checks(), [], "and that's the end of it: nothing is sent over and over")

    def test_an_off_it_ignored_is_sent_again_too(self):
        self.set(True)
        self.step()
        self.ctl.deaf_power = 1
        n = len(self.sent())
        self.set(False)
        self.assertEqual(self.ctl.switch, 1, "still lit")
        self.step()
        self.assertEqual(self.sent()[n:], [0, 0])
        self.assertEqual(self.ctl.switch, 0)
        _, said = self.step()
        self.assertTrue(any("now says its lights are off" in r for r in said), said)
        self.assertFalse(any("Sending the pattern again" in r for r in said), "off needs no pattern")

    def test_a_controller_that_doesnt_answer_gets_it_through_the_cloud(self):
        self.set(True)
        n = len(self.sent())
        self.ctl.silent_reads = 99              # as on Dec 23, 8:08 PM: "0 bytes came", twice
        for _ in range(2):                      # 4.45.35: asked once each time at first, and again at the next check
            _, said = self.step()
            self.assertTrue(any("didn't answer when asked whether its lights are on; asking again" in r for r in said), said)
            self.assertEqual((self.sent()[n:], self.cloud_switches()), ([], []), "nothing sent on a guess")
            self.assertTrue(self.c.lan.usable(DEV), "and an unanswered question isn't a failure of the home network")
        _, said = self.step()                   # the third time it is asked twice, 12 seconds apart, as before
        self.assertEqual(self.cloud_switches(), [1])
        self.assertTrue(any("didn't answer when asked" in r and "Trimlight's cloud as well" in r for r in said), said)
        _, said = self.step()
        self.assertTrue(any("couldn't be asked" in r and "regular check reads it next" in r for r in said), said)
        self.assertEqual(self.c.switch_check[DEV]["state"], "unknown")

    def test_trimlights_cloud_down_as_well_is_said(self):
        self.ctl.deaf_power = 99
        self.set(True)
        self.step()
        self.step()

        def down(*a, **k):
            raise C.TrimlightError("Network error: the internet is down")
        self.c.api.set_switch = down
        _, said = self.step()
        self.assertTrue(any("Trimlight's cloud couldn't be told either" in r for r in said), said)
        self.assertEqual(self.c.switch_check[DEV]["state"], "failed")
        self.assertEqual(self.checks(), [])


class GivesWay(Base):
    def test_a_newer_off_ends_the_check_of_the_on_before_it(self):
        self.ctl.deaf_power = 1
        self.set(True)
        old = self.checks()[0]
        self.set(False)                         # (clears the list: the old check is run by hand below)
        n = len(self.sent())
        old.fn(*old.args)
        self.assertEqual(self.sent()[n:], [], "the on isn't sent again over the off")
        self.assertEqual(self.ctl.switch, 0)
        _, said = self.step()
        self.assertTrue(any("confirmed its lights are off" in r for r in said), said)

    def test_quits_hand_over_ends_it(self):
        self.ctl.deaf_power = 1
        self.set(True)
        old = self.checks()[0]
        self.assertTrue(self.c.lan.timer_mode(DEV))
        self.assertEqual(self.ctl.switch, 2)
        n = len(self.sent())
        old.fn(*old.args)
        self.assertEqual(self.sent()[n:], [], "nothing after the lights went to the controller's own timers")
        self.assertEqual(self.cloud_switches(), [])
        self.assertEqual(self.ctl.switch, 2)

    def test_a_switch_through_the_cloud_ends_it(self):
        self.ctl.deaf_power = 1
        self.set(True)
        old = self.checks()[0]
        self.c.lan.power = lambda dev, on: False          # the home network set aside
        self.later.q.clear()
        self.c._switch(DEV, 0)
        self.assertNotIn(DEV, self.c.switch_check)
        n = len(self.sent())
        old.fn(*old.args)
        self.assertEqual(self.sent()[n:], [])
        self.assertEqual(self.checks(), [], "and a switch through the cloud isn't checked this way")

    def test_stopping_ends_it(self):
        self.ctl.deaf_power = 1
        self.set(True)
        n = len(self.sent())
        self.c.stop_event.set()
        self.addCleanup(self.c.stop_event.clear)
        t = self.checks()[0]
        t.fn(*t.args)
        self.assertEqual(self.sent()[n:], [])

    def test_a_show_from_this_computer_is_left_alone(self):
        self.ctl.deaf_power = 99
        self.set(True)
        n = len(self.sent())
        self.app.lanshow.running = lambda: True           # it holds the connection
        self.step()                                       # (4.45.34: over at the first one; it used to ask three times)
        self.assertEqual(self.sent()[n:], [], "a command now would end the show")
        self.assertEqual(self.cloud_switches(), [])
        self.assertEqual(self.c.switch_check[DEV]["state"], "unknown")
        self.assertEqual(self.checks(), [])

    def test_the_pattern_isnt_sent_again_over_and_over(self):
        self.c.confirm_redo = [time.time(), time.time()]
        self.c._confirm_pattern_again("Front")
        self.assertIsNotNone(self.c.applied_key, "twice in ten minutes is the most")
        self.c.confirm_redo = [time.time() - 700, time.time() - 650]
        self.c._confirm_pattern_again("Front")
        self.assertIsNone(self.c.applied_key, "older ones don't count")

    def test_a_check_that_breaks_is_logged_not_lost(self):
        self.set(True)
        self.c.lan.ask_once = lambda dev: 1 / 0
        t = self.checks()[0]
        with self.assertLogs(C.log, logging.ERROR) as cm:
            t.fn(*t.args)
        self.assertTrue(any("Checking the lights over the home network failed" in r for r in cm.output))


    def test_a_connection_in_use_when_sending_again_waits_for_the_next_check(self):
        self.ctl.deaf_power = 1
        self.set(True)
        real = self.c.lan.power_again
        self.c.lan.power_again = lambda *a: False          # (the connection was held by something else)
        n = len(self.sent())
        self.step()
        self.assertEqual((self.sent()[n:], self.cloud_switches()), ([], []), "not Trimlight's cloud for that")
        self.c.lan.power_again = real
        self.step()
        self.assertEqual(self.sent()[n:], [1])
        self.assertEqual(self.ctl.switch, 1)

    def test_with_real_timers_and_the_scheduler_running(self):
        """All of it on its own threads, as in the app (shorter waits)."""
        import threading
        mine = self.c._confirm_run

        def timer(delay, fn, args=()):
            if fn != mine:                      # (not the pattern sent again 8 and 16 seconds on: tests/__init__.py)
                return types.SimpleNamespace(daemon=True, start=lambda: None)
            return threading.Timer(delay, fn, args=args)
        self.c.lan.timer = timer
        saved = C.CONFIRM_AT
        C.CONFIRM_AT = (0.2, 0.5, 0.9)
        self.addCleanup(setattr, C, "CONFIRM_AT", saved)
        self.ctl.deaf_power = 1
        n = len(self.sent())
        self.c.manual(True, "christmas")
        end = time.monotonic() + 20
        while time.monotonic() < end and not (self.ctl.switch == 1 and len(self.sent()) - n >= 2
                                              and self.c.switch_check.get(DEV, {}).get("state") == "confirmed"):
            if self.c.wake.is_set():            # (the scheduler's loop, which the tests don't run, wakes on this)
                self.c.wake.clear()
                self.c.tick()
            time.sleep(0.05)
        self.assertEqual(self.ctl.switch, 1)
        self.assertEqual(self.sent()[n:], [1, 1], "on; on again; and no third one with the pattern (4.45.41)")
        self.assertEqual(self.c.switch_check[DEV]["state"], "confirmed")
        self.assertEqual(self.cloud_switches(), [])


class Pieces(Base):
    def test_switch_why(self):
        lan = self.c.lan
        self.ctl.switch = 2
        self.assertEqual(lan.switch_why(DEV), (2, ""))
        self.app.lanshow.running = lambda: True
        self.assertEqual(lan.switch_why(DEV), (None, "busy"))
        self.app.lanshow.running = lambda: False
        self.ctl.silent_reads = 99
        self.assertEqual(lan.switch_why(DEV), (None, "silent"))
        self.assertEqual(lan.switch_why(DEV), (None, "busy"), "set aside for five minutes after that")

    def test_power_again_only_while_its_still_the_latest(self):
        lan = self.c.lan
        self.assertTrue(lan.power(DEV, True))
        pg, g = lan.pgen[DEV], lan.gen[DEV]
        self.assertTrue(lan.power_again(DEV, True, pg))
        self.assertEqual(lan.gen[DEV], g, "a pattern waiting to be sent again after on still follows")
        self.assertTrue(lan.power(DEV, False))
        n = len(self.sent())
        self.assertFalse(lan.power_again(DEV, True, pg))
        self.assertEqual(self.sent()[n:], [])

    def test_home_isnt_told_checking_for_good(self):
        now = 1_000_000.0
        st = lambda state, age: C._check_state({"state": state, "at": now - age}, now)
        self.assertEqual(st("checking", 30), "checking")
        self.assertEqual(st("checking", 91), "unknown", "a check that never finished (settings saved meanwhile)")
        self.assertEqual(st("failed", 1700), "failed")
        self.assertEqual(st("failed", 1801), "unknown")
        self.assertEqual(st("confirmed", 99999), "confirmed")

    def test_quit_right_after_an_on_makes_its_check_stale(self):
        lan = self.c.lan
        self.assertTrue(lan.power(DEV, True))
        self.assertTrue(lan.timer_mode(DEV))                # before the controller noted which on/off to check
        self.later.q.clear()
        self.c._confirm_later(DEV, 1)
        n = len(self.sent())
        self.ctl.switch = 0
        t = self.later.q[0]
        t.fn(*t.args)
        self.assertEqual(self.sent()[n:], [], "the on isn't sent again after the hand-over")

    def test_a_list_read_again_replaces_what_the_cloud_had(self):
        # a second program's audit of 4.45.32 (EL32-08): setdefault kept the older value
        self.c.cloud_switch[DEV] = 2
        self.F.STATE["dev"]["switchState"] = 0
        self.c.devices = []
        self.c._ensure_devices()
        self.assertEqual(self.c.cloud_switch[DEV], 0)

    def test_without_timers_nothing_is_checked(self):
        # (every other test in this suite: tests/__init__.py)
        from tests import _NoTimer
        self.c.lan.timer = _NoTimer
        self.later.q.clear()
        self.set_plain()
        self.assertEqual(self.checks(), [])

    def set_plain(self):
        self.c._confirm_later(DEV, 1)

    def test_home_says_what_is_known(self):
        src = (HERE.parent / "eaveluxos" / "static" / "app.js").read_text(encoding="utf-8")
        i, k = src.index("function stateLine(st) {"), src.index("function lightsCheck(st) {")      # (4.45.41)
        fn = src[k:src.index("\n}", k)] + "\n}\n" + src[i:src.index("return { head, sub };", i)] + "return { head, sub }; }"
        js = ("const ctlList = () => [];\n" + fn + "\nconst st = c => ({ target: { on: true, effect: 'Christmas', "
              "reason: 'manual', applied: true }, switch_check: c });\n"
              "console.log(JSON.stringify([stateLine(st({})).sub, stateLine(st({ a: { state: 'checking' } })).sub, "
              "stateLine(st({ a: { state: 'confirmed' } })).sub, stateLine(st({ a: { state: 'failed' } })).sub, "
              "stateLine({ target: { on: true, effect: 'Christmas', reason: 'manual', applied: true } }).sub]))")
        out = subprocess.run(["node", "-e", js], capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(out.returncode, 0, out.stderr)
        plain, checking, ok, failed, old = json.loads(out.stdout)
        self.assertEqual(plain, "Christmas, set by hand.")
        self.assertEqual(checking, plain + " Checking with the controller…")
        self.assertEqual(ok, plain)
        self.assertEqual(failed, plain + " A controller says otherwise: see Activity below.")
        self.assertEqual(old, plain, "a server from before 4.45.33 sends no switch_check")


if __name__ == "__main__":
    unittest.main()
