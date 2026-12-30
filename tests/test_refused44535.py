# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""4.45.35 (Chris's log and camera, Dec 25, 4:42-5:27 PM, on 4.45.34): the
controller refused "on" for 45 minutes. The app noticed within 7 seconds
each time and sent "on" three times and once through Trimlight's cloud, in
nine rounds; none took. What the controller reported about itself, and what
Trimlight's cloud answered while it couldn't read it (12:55-4:48 PM), were
never in the log. Now they are; and after a refused round the next ones only
ask, as sending more didn't help."""
import random
import threading
import time
import unittest

from eaveluxos import controller as C, lanlink as L
from tests import fake_lan, test_confirm44533 as base

DEV = base.DEV


class Refused(base.Base):
    def refused_round(self):
        self.ctl.deaf_power = 999
        self.set(True)
        said = []
        for _ in range(4):
            said += self.step()[1]
        return said

    def restored(self):
        """The regular check puts the lights back (every five minutes)."""
        n = len(self.sent())
        self.later.q.clear()
        with self.c.lock:
            self.c._invalidate()
        end = time.monotonic() + 5
        while time.monotonic() < end and (len(self.sent()) == n or not self.checks()):
            self.c.next_try = 0
            self.c.tick()
            time.sleep(0.02)
        self.settle()

    def test_the_refusal_is_reported_with_what_the_controller_says_of_itself(self):
        said = self.refused_round()
        line = [r for r in said if "While refusing, Trimlight reports:" in r]
        self.assertEqual(len(line), 1, said)
        self.assertIn("switch 0", line[0])
        self.assertRegex(line[0], r"says \d+ patterns and holds \d+")
        self.assertIn("start 00", line[0])
        self.assertIn("after the patterns", line[0])
        self.assertIn("tries all of this again in half an hour or when you press a pattern or Run the schedule",
                      self.c.events[0]["msg"])
        self.assertEqual(self.c.confirm_failed[DEV][0], 1)

    def test_the_next_rounds_only_ask(self):
        self.refused_round()
        notes = len([e for e in self.c.events if e["level"] == "warning"])
        for _ in range(3):                          # three more five-minute restores
            self.restored()
            n, cloud = len(self.sent()), len(self.cloud_switches())
            before = self.c.last_verify
            _, said = self.step()
            self.assertTrue(any("still says its lights are off" in r and "not sent again for now" in r for r in said), said)
            self.assertFalse(any(r.startswith("WARNING") for r in said), said)
            self.assertEqual(self.sent()[n:], [], "the on isn't sent again and again")
            self.assertEqual(len(self.cloud_switches()), cloud, "nor through Trimlight's cloud")
            self.assertEqual(self.checks(), [])
            self.assertEqual(self.c.last_verify, before, "and the regular check isn't hurried")
            self.assertEqual(self.c.switch_check[DEV]["state"], "failed", "Home still says so")
        self.assertEqual(len([e for e in self.c.events if e["level"] == "warning"]), notes, "one warning, not one a round")

    def test_and_say_so_when_it_obeys_again(self):
        self.refused_round()
        self.ctl.deaf_power = 0                     # (as after the Music zones show at 5:27 PM)
        self.restored()
        _, said = self.step()
        self.assertTrue(any(r.startswith("WARNING") and "now says its lights are on. It had refused since" in r
                            for r in said), said)
        self.assertFalse(any("Sending the pattern again" in r for r in said), "4.45.41: no second \"on\" for a live pattern")
        self.assertNotIn(DEV, self.c.confirm_failed)
        self.assertEqual(self.c.switch_check[DEV]["state"], "confirmed")

    def test_a_persons_press_gets_a_full_round(self):
        for press in (lambda: self.c.manual(True, "christmas"), lambda: self.c.resume(force=True),
                      lambda: self.c.manual_one(DEV, True, "christmas")):
            with self.subTest(press):
                self.c.confirm_failed[DEV] = (1, time.time())
                press()
                self.assertEqual(self.c.confirm_failed, {})

    def test_and_that_round_sends_it_again(self):
        self.refused_round()
        self.set(False)
        self.step()
        self.ctl.deaf_power = 999
        self.set(True)                              # by hand (clears it)
        n = len(self.sent())
        _, said = self.step()
        self.assertTrue(any("sent it again" in r for r in said), said)
        self.assertEqual(self.sent()[n:], [1])

    def test_half_an_hour_later_a_full_round_again(self):
        self.refused_round()
        self.c.confirm_failed[DEV] = (1, time.time() - C.CONFIRM_QUIET - 1)
        self.restored()
        n = len(self.sent())
        _, said = self.step()
        self.assertTrue(any("sent it again" in r for r in said), said)
        self.assertEqual(self.sent()[n:], [1])

    def test_an_off_after_a_refused_on_is_checked_in_full(self):
        self.refused_round()
        self.c.confirm_failed[DEV] = (1, time.time())
        self.later.q.clear()
        self.c._confirm_later(DEV, 0)
        self.assertNotIn(DEV, self.c.confirm_failed)
        self.assertFalse(self.c.switch_check[DEV]["quiet"])


class WhenWell(base.Base):
    def wells(self):
        return [t for t in self.later.q if t.fn == self.c._confirm_well]

    def test_once_a_run_what_it_reports_when_well(self):
        self.set(True)
        _, said = self.step()
        self.assertFalse(any("reports:" in r for r in said), "not right away: the pattern is sent again 8 and 16 seconds on")
        w = self.wells()
        self.assertEqual([t.delay for t in w], [C.CONFIRM_WELL_AFTER])
        with self.assertLogs(C.log, "INFO") as cm:
            w[0].fn(*w[0].args)
        line = [r for r in cm.output if "For comparison, with its lights on and well, Trimlight reports: switch 1" in r]
        self.assertEqual(len(line), 1, cm.output)
        self.later.q.clear()
        self.set(False)
        self.step()
        self.set(True)
        self.step()
        self.assertEqual(self.wells(), [], "once a run")

    def test_not_into_a_music_show_and_then_at_the_next_on(self):
        self.set(True)
        self.step()
        w = self.wells()[0]
        self.c.music = {"since": self.c.cfg.loc.now(), "until": None, "by": None}
        n = len(self.ctl.frames(L.CMD_REQUEST))
        w.fn(*w.args)
        self.c.music = None
        self.assertEqual(len(self.ctl.frames(L.CMD_REQUEST)), n, "the controller wasn't asked during the show")
        self.assertNotIn(DEV, self.c.confirm_well_logged)

    def test_a_report_that_gets_no_answer_isnt_a_failure_of_the_home_network(self):
        lan = self.c.lan
        self.ctl.silent_reads = 99
        self.assertIsNone(lan.state_brief(DEV))
        self.assertTrue(lan.usable(DEV), "a line for the log must never send the lights through the cloud")
        self.assertNotIn(DEV, lan.trouble)
        self.ctl.silent_reads = 0
        self.assertIn("switch", lan.state_brief(DEV))
        self.app.zoneshows[DEV] = __import__("types").SimpleNamespace(running=lambda: True)
        self.addCleanup(self.app.zoneshows.clear)
        self.assertIsNone(lan.state_brief(DEV), "and not during a Music zones show")

    def test_an_off_isnt_the_comparison(self):
        self.set(True)
        self.step()
        self.c.confirm_well_logged.clear()
        self.later.q.clear()
        self.set(False)
        self.step()
        self.assertEqual(self.wells(), [])


class CloudUnreadable(base.Base):
    def test_what_the_cloud_answered_is_in_the_log(self):
        c = self.c
        real = c._read_devices
        msg = "Trimlight error 12006: invalid recovered effect boundary, declared 28 and candidate 27"

        def refuse():
            raise C.TrimlightError(msg)
        c._read_devices = refuse
        c._lan_watch = lambda *a: None              # (its own thread; not what this is about)
        t = c._target(commit=False)
        c.last_verify = 0
        with self.assertLogs(C.log, "INFO") as cm:
            c._maintenance(t)
        self.assertTrue(any("Trimlight's cloud couldn't be read for the regular check: " + msg in r for r in cm.output), cm.output)
        self.assertEqual(c.read_error, msg)
        c.last_verify = 0
        with self.assertLogs(C.log, "INFO") as cm:
            C.log.info("(again)")
            c._maintenance(t)
        self.assertFalse(any("couldn't be read for the regular check" in r for r in cm.output), "said once, not every five minutes")
        c._read_devices = lambda: (_ for _ in ()).throw(C.TrimlightError("Network error: timed out"))
        c.last_verify = 0
        with self.assertLogs(C.log, "INFO") as cm:
            c._maintenance(t)
        self.assertTrue(any("couldn't be read for the regular check: Network error" in r for r in cm.output), "a new reason is said")
        c._read_devices = real
        c.last_verify = 0
        with self.assertLogs(C.log, "INFO") as cm:
            c._maintenance(t)
        self.assertTrue(any("Trimlight's cloud can be read again (it couldn't from " in r for r in cm.output), cm.output)
        self.assertIsNone(c.read_error)
        self.assertIsNone(c.read_error_since)


class AskOnce(base.Base):
    def test_an_ignored_question_isnt_a_failure(self):
        lan = self.c.lan
        self.ctl.switch = 2
        self.assertEqual(lan.ask_once(DEV), (2, ""))
        self.ctl.silent_reads = 2               # (a read asks twice on its one connection: lanlink.read_all)
        t0 = time.monotonic()
        self.assertEqual(lan.ask_once(DEV), (None, "ignored"))
        self.assertLess(time.monotonic() - t0, 10, "no second try on the spot")
        self.assertTrue(lan.usable(DEV))
        self.assertNotIn(DEV, lan.trouble)
        self.assertFalse(self.app.lan_io.locked())
        self.assertEqual(lan.ask_once(DEV), (2, ""), "and the next one is answered")

    def test_busy(self):
        lan = self.c.lan
        self.app.lanshow.running = lambda: True
        self.assertEqual(lan.ask_once(DEV), (None, "busy"))
        self.app.lanshow.running = lambda: False
        lan.link_factory = lambda host: (_ for _ in ()).throw(L.LinkError("Couldn't reach the controller"))
        self.assertEqual(lan.ask_once(DEV), (None, "ignored"))
        self.assertFalse(self.app.lan_io.locked())

    def test_the_pattern_sent_again_waits_for_a_question_being_asked(self):
        self.set(True)
        again = [t for t in self.later.q if t.fn != self.c._confirm_run][0]
        n = len(self.ctl.frames(L.CMD_REQUEST))
        self.assertTrue(self.app.lan_io.acquire(timeout=1))         # the controller ignores a question: held 4 seconds
        threading.Timer(4.0, self.app.lan_io.release).start()
        again.fn(*again.args)
        self.assertGreater(len(self.ctl.frames(L.CMD_REQUEST)), n, "it used to give up after 3 seconds, and the pattern wasn't sent")


class Brief(unittest.TestCase):
    def body(self, d):
        return L.request(L.SUB_TIME, d)

    def test_a_well_controller(self):
        text = L.brief(self.body(fake_lan.DUMP))
        self.assertIn("switch 1", text)
        self.assertRegex(text, r"says \d+ patterns")
        self.assertIn("start 01", text)

    def test_no_names_or_colors_from_the_patterns(self):
        # (a pattern record carries its name in plain bytes)
        rec = bytearray(L.RECORD)
        rec[0] = 1
        rec[1:1 + 16] = b"Grandma's secret"
        d = bytes([0, 0, 0]) + bytes(19) + bytes([1]) + bytes(rec) + bytes(37)
        text = L.brief(self.body(d))
        self.assertNotIn("Grandma", text)
        self.assertNotIn(b"Grandma".hex(" "), text)
        self.assertIn("switch 0", text)

    def test_never_raises(self):
        rnd = random.Random(44535)
        for _ in range(400):
            raw = bytes(rnd.randrange(256) for _ in range(rnd.randrange(0, 400)))
            self.assertIsInstance(L.brief(raw), str)
            self.assertIsInstance(L.brief(bytes([L.SUB_TIME]) + raw), str)
        self.assertIn("another layout", L.brief(b""))
        self.assertIn("cut short", L.brief(self.body(b"\x01\x02")))

    def test_a_count_thats_off_is_said(self):
        d = bytes([0]) + bytes(21) + bytes([40]) + bytes(60)
        text = L.brief(self.body(d))
        self.assertIn("says 40 patterns", text)


if __name__ == "__main__":
    unittest.main()
