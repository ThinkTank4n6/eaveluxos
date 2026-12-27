# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""4.45.34 (Chris's log, Dec 24, 3:57 and 4:12 PM, on 4.45.33): a Music zones
show started a few seconds after an "on". The on/off check of 4.45.33 asked
the controller anyway (it only knew about music from this computer), got no
answer because the show holds the controller's one connection, set the home
network aside for five minutes and sent "on" through Trimlight's cloud in
the middle of the show. During any music show nothing is asked or sent."""
import subprocess
import sys
import types
import unittest
from pathlib import Path

from eaveluxos import lanlink as L
from tests import test_confirm44533 as base

HERE = Path(__file__).resolve().parent
DEV = base.DEV


class DuringAShow(base.Base):
    def reads(self):
        return len([1 for _, _, b in self.ctl.frames(L.CMD_REQUEST) if b[:1] == bytes([L.SUB_TIME])])

    def quiet(self, n, reads):
        self.assertEqual(self.sent()[n:], [], "nothing sent over the home network")
        self.assertEqual(self.cloud_switches(), [], "nothing through Trimlight's cloud")
        self.assertEqual(self.reads(), reads, "and the controller wasn't asked")
        self.assertTrue(self.c.lan.usable(DEV), "the home network isn't set aside")
        self.assertEqual(self.c.switch_check[DEV]["state"], "unknown")
        self.assertEqual(self.checks(), [], "and that check is over")

    def test_the_standalone_repro(self):
        run = lambda *a: subprocess.run([sys.executable, str(HERE / "repro_min_check_during_music_zones.py"), *a],
                                        capture_output=True, text=True, timeout=30).stdout
        self.assertTrue(run().startswith("BUG"), run())
        self.assertTrue(run("--fixed").startswith("OK"), run("--fixed"))

    def test_music_zones_started_after_the_on(self):
        self.ctl.deaf_power = 99                   # (even with the lights wrong: the show has them now)
        self.set(True)
        n, reads = len(self.sent()), self.reads()
        self.app.zoneshows[DEV] = types.SimpleNamespace(running=lambda: True)      # as at 3:57 PM
        self.addCleanup(self.app.zoneshows.clear)
        _, said = self.step()
        self.assertTrue(any("wasn't asked whether its lights are on: a music show is running" in r for r in said), said)
        self.assertFalse(any(r.startswith("WARNING") for r in said), said)
        self.app.zoneshows.clear()      # (4.45.35: during the show the home network isn't used for it at all)
        self.quiet(n, reads)

    def test_the_music_button_and_music_from_this_computer_too(self):
        for how in ("button", "this computer"):
            with self.subTest(how):
                self.set(False)
                self.step()
                self.set(True)
                n, reads = len(self.sent()), self.reads()
                if how == "button":
                    self.c.music = {"since": self.c.cfg.loc.now(), "until": None, "by": None}
                else:
                    self.app.lanshow.running = lambda: True
                self.step()
                self.c.music = None
                self.app.lanshow.running = lambda: False
                self.quiet(n, reads)

    def test_a_show_that_starts_while_the_controller_is_being_asked(self):
        self.set(True)
        n = len(self.sent())
        self.ctl.silent_reads = 99                 # no answer
        self.step()
        self.step()                                # (4.45.35: the first two only ask once and ask again later)
        real = self.c.lan.switch_why

        def asked(dev):                            # the third: the show takes the connection while it is asked
            out = real(dev)
            self.c.music = {"since": self.c.cfg.loc.now(), "until": None, "by": "lan"}
            return out
        self.c.lan.switch_why = asked
        _, said = self.step()
        self.c.music = None
        self.assertTrue(any("a music show took its connection just then; the home network is fine" in r for r in said), said)
        self.assertEqual(self.cloud_switches(), [])
        self.assertEqual(self.sent()[n:], [])
        self.assertTrue(self.c.lan.usable(DEV), "taken back: the next command still goes over the home network")
        self.assertNotIn(DEV, self.c.lan.trouble, "and no 'works again' line later for a failure that wasn't one")
        self.assertEqual(self.checks(), [])

    def test_and_while_it_is_asked_the_first_time(self):
        self.set(True)
        n = len(self.sent())
        self.ctl.silent_reads = 99
        real = self.c.lan.ask_once

        def asked(dev):
            out = real(dev)
            self.c.music = {"since": self.c.cfg.loc.now(), "until": None, "by": "lan"}
            return out
        self.c.lan.ask_once = asked
        self.step()
        self.c.music = None
        self.assertEqual((self.sent()[n:], self.cloud_switches()), ([], []))
        self.assertTrue(self.c.lan.usable(DEV))
        self.assertEqual(self.checks(), [], "the show has the lights: that check is over")

    def test_a_show_that_starts_between_the_answer_and_sending_again(self):
        self.ctl.deaf_power = 99
        self.set(True)
        n = len(self.sent())
        calls = []
        self.c.show_running = lambda dev=None: calls.append(1) is None and len(calls) > 2
        self.step()
        self.assertEqual((self.sent()[n:], self.cloud_switches()), ([], []), "not sent again into the show")

    def test_and_before_trimlights_cloud_is_told(self):
        self.ctl.deaf_power = 99
        self.set(True)
        self.step()
        self.step()
        calls = []
        self.c.show_running = lambda dev=None: calls.append(1) is None and len(calls) > 2
        self.step()
        self.assertEqual(self.cloud_switches(), [], "no 'on' through the cloud in the middle of the show")

    def test_after_the_show_the_schedule_sets_the_lights_and_that_is_checked(self):
        self.set(True)
        self.c.music = {"since": self.c.cfg.loc.now(), "until": None, "by": None}
        self.step()
        self.c.music = None
        self.set(False)
        _, said = self.step()
        self.assertTrue(any("confirmed its lights are off" in r for r in said), said)


class Pieces(base.Base):
    def test_the_app_tells_the_controller_about_every_kind_of_show(self):
        f = self.c.show_running
        self.assertFalse(f())
        self.app.zoneshows["other"] = types.SimpleNamespace(running=lambda: True)
        self.assertTrue(f(), "Music zones: the one 4.45.33 missed")
        self.app.zoneshows.clear()
        self.app.lanshow.running = lambda: True
        self.assertTrue(f())
        self.app.lanshow.running = lambda: False
        with self.app.local_busy:
            self.assertTrue(f(), "a job over the home network (the speed test)")
        self.assertFalse(f())

    def test_a_check_of_the_shows_that_breaks_doesnt_break_this(self):
        self.c.show_running = lambda dev=None: 1 / 0
        self.assertFalse(self.c._confirm_show())
        self.c.show_running = None
        self.assertFalse(self.c._confirm_show())

    def test_forgive_only_takes_back_that_failure(self):
        import time
        lan = self.c.lan
        self.assertFalse(lan.forgive(DEV, time.monotonic()), "nothing to take back")
        self.ctl.silent_reads = 99
        self.assertEqual(lan.switch_why(DEV), (None, "silent"))
        self.assertFalse(lan.forgive(DEV, time.monotonic() + 1), "a failure from before isn't taken back")
        self.assertFalse(lan.usable(DEV))
        self.assertTrue(lan.forgive(DEV, time.monotonic() - 60))
        self.assertTrue(lan.usable(DEV))

    def test_without_a_show_a_silent_controller_still_gets_the_cloud(self):
        # (4.45.33's behavior, unchanged)
        self.set(True)
        self.ctl.silent_reads = 99
        self.step()
        self.step()
        _, said = self.step()
        self.assertTrue(any(r.startswith("WARNING") and "didn't answer when asked" in r for r in said), said)
        self.assertEqual(self.cloud_switches(), [1])


if __name__ == "__main__":
    unittest.main()
