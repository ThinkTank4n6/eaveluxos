# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""4.45.39: a music show that ends with the lights going off leaves the
controller in a pattern, not in music mode (Chris's log, Dec 28, 3:31 PM:
Trimlight's cloud could no longer read it until sunset). See
tests/repro_min_music_mode_left_on.py."""
import subprocess
import sys
import time
import unittest
from pathlib import Path

from eaveluxos import lanlink as L
from tests.test_confirm44533 import Base, DEV

ROOT = Path(__file__).resolve().parent.parent


class Repro(unittest.TestCase):
    def test_it_prints_bug_then_ok(self):
        run = lambda *a: subprocess.run([sys.executable, str(ROOT / "tests" / "repro_min_music_mode_left_on.py"), *a],
                                        capture_output=True, text=True, encoding="utf-8", timeout=30).stdout
        self.assertTrue(run().startswith("BUG"), run())
        self.assertTrue(run("--fixed").startswith("OK"), run("--fixed"))

    def test_el39_01_prints_bug_then_ok(self):
        run = lambda *a: subprocess.run([sys.executable, str(ROOT / "tests" / "repro_min_music_recovery_forgotten.py"), *a],
                                        capture_output=True, text=True, encoding="utf-8", timeout=30).stdout
        self.assertTrue(run().startswith("BUG"), run())
        self.assertTrue(run("--fixed").startswith("OK"), run("--fixed"))


class AfterTheShow(Base):
    """The whole app, with nothing scheduled: off at any hour."""

    def setUp(self):
        super().setUp()
        self.c.cfg.schedule.rules = []
        self.settle()

    def sent(self, since):
        """What was asked of the pretend controller, by kind, clock aside."""
        return [b[0] for _, _, b in self.ctl.frames(L.CMD_REQUEST)][since:]

    def mark(self):
        return len(self.ctl.frames(L.CMD_REQUEST))

    def show(self):
        self.app.musiclink({"op": "start", "tab": "t1", "pattern": 0, "sensitivity": 8})
        self.addCleanup(lambda: self.app.musiclink({"op": "stop", "tab": "t1"}))
        end = time.monotonic() + 5
        while self.ctl.switch != 1 and time.monotonic() < end:
            time.sleep(0.02)
        self.assertEqual(self.ctl.switch, 1)
        while L.SUB_MUSIC not in self.sent(0)[-1:] and time.monotonic() < end:     # (its settings follow "on")
            time.sleep(0.02)

    def off_again(self):
        end = time.monotonic() + 5
        while self.ctl.switch != 0 and time.monotonic() < end:
            self.settle()
            time.sleep(0.02)
        self.assertEqual(self.ctl.switch, 0, "the lights are off when the show is over")

    def test_stopped_with_the_lights_going_off_a_pattern_goes_first(self):
        self.show()
        n = self.mark()
        with self.assertLogs("eaveluxos", "INFO") as lg:
            self.app.musiclink({"op": "stop", "tab": "t1"})
            self.off_again()
        got = [k for k in self.sent(n) if k in (L.SUB_PREVIEW, L.SUB_SHOW, L.SUB_POWER, L.SUB_MUSIC)]
        self.assertEqual(got[:2], [L.SUB_PREVIEW, L.SUB_POWER], got)
        self.assertNotIn(L.SUB_MUSIC, got, "and no music settings after it")
        self.assertFalse(self.c.after_music)
        self.assertTrue(any("leaves music mode" in m for m in lg.output), "and the log says why")

    def test_off_pressed_during_the_show_does_the_same(self):
        self.show()
        n = self.mark()
        self.c.manual(False)
        self.off_again()
        got = [k for k in self.sent(n) if k in (L.SUB_PREVIEW, L.SUB_SHOW, L.SUB_POWER)]
        self.assertEqual(got[:2], [L.SUB_PREVIEW, L.SUB_POWER], got)

    def test_an_ordinary_off_sends_no_pattern(self):
        self.show()
        self.app.musiclink({"op": "stop", "tab": "t1"})
        self.off_again()
        self.set(True)
        n = self.mark()
        self.set(False)
        self.assertNotIn(L.SUB_PREVIEW, self.sent(n))

    def test_lights_that_come_on_after_the_show_get_their_pattern_once(self):
        self.show()
        n = self.mark()
        self.c.manual(True, "christmas")
        self.settle()
        self.assertFalse(self.c.after_music)
        got = [k for k in self.sent(n) if k in (L.SUB_PREVIEW, L.SUB_SHOW)]
        self.assertEqual(len(got), 1, got)
        n = self.mark()
        self.set(False)
        self.assertNotIn(L.SUB_PREVIEW, self.sent(n), "and the off after that is an ordinary one")

    def test_a_pattern_that_cannot_be_shown_never_holds_up_the_off(self):
        self.show()
        self.c.lan.preview = lambda dev, payload: (_ for _ in ()).throw(RuntimeError("no"))
        n = self.mark()
        self.app.musiclink({"op": "stop", "tab": "t1"})
        self.off_again()
        self.assertIn(L.SUB_POWER, self.sent(n))
        self.assertNotIn(L.SUB_PREVIEW, self.sent(n))

    def broken_then_mended(self, how):
        """The show ends while no pattern can be shown; then it can."""
        self.show()
        real = self.c.lan.preview
        self.c.lan.preview = how
        with self.assertLogs("eaveluxos", "INFO") as lg:
            self.app.musiclink({"op": "stop", "tab": "t1"})
            self.off_again()
        self.assertTrue(any("tried again at the next" in m for m in lg.output), lg.output)
        self.assertEqual(self.c.after_music, {DEV: True}, "EL39-01: 4.45.39 as first sent forgot it here")
        self.c.lan.preview = real

    def test_el39_01_it_is_tried_again_at_the_next_off(self):
        for how in (lambda dev, payload: False, lambda dev, payload: (_ for _ in ()).throw(RuntimeError("no"))):
            with self.subTest(how=how):
                self.broken_then_mended(how)
                n = self.mark()
                self.settle()
                self.c.tick()
                self.assertNotIn(L.SUB_PREVIEW, self.sent(n), "nothing by itself: lights that are off don't flash later")
                n = self.mark()
                self.c.manual(False)                      # Off pressed again
                self.settle()
                got = [k for k in self.sent(n) if k in (L.SUB_PREVIEW, L.SUB_POWER)]
                self.assertEqual(got[:2], [L.SUB_PREVIEW, L.SUB_POWER], got)
                self.assertEqual(self.c.after_music, {})
                self.assertEqual(self.ctl.switch, 0, "and the lights stayed off")

    def test_el39_01_or_the_next_on_settles_it(self):
        self.broken_then_mended(lambda dev, payload: False)
        self.c.manual(True, "christmas")
        self.settle()
        self.assertEqual(self.c.after_music, {})
        n = self.mark()
        self.set(False)
        self.assertNotIn(L.SUB_PREVIEW, self.sent(n), "and the off after that is an ordinary one")

    def test_el39_01_each_controller_by_itself(self):
        """One reached, one not: only the one not reached is still listed."""
        self.c.after_music = {DEV: True, "TL-OTHER": True}
        self.c._sent(DEV, "pattern", True)
        self.assertEqual(set(self.c.after_music), {"TL-OTHER"})
        self.c._sent("TL-OTHER", "pattern", False)        # through the cloud: not known to end music mode
        self.assertEqual(set(self.c.after_music), {"TL-OTHER"})
        self.c._sent("TL-OTHER", "switch", True)
        self.assertEqual(set(self.c.after_music), {"TL-OTHER"})

    def test_el39_01_with_no_home_network_nothing_is_kept_waiting(self):
        self.show()
        self.app.musiclink({"op": "stop", "tab": "t1"})
        self.off_again()
        self.c.after_music = {DEV: True}
        lan, self.c.lan = self.c.lan, None
        self.addCleanup(setattr, self.c, "lan", lan)
        self.c.manual(False)
        self.settle()
        self.assertEqual(self.c.after_music, {})

    def test_a_controller_left_off_through_the_show_is_not_flashed(self):
        self.show()
        self.c.lan_state[DEV] = 0          # as for a second controller the show wasn't on
        n = self.mark()
        self.app.musiclink({"op": "stop", "tab": "t1"})
        self.off_again()
        self.assertNotIn(L.SUB_PREVIEW, self.sent(n))
        self.assertFalse(self.c.after_music)

    def test_el39_03_a_saved_pattern_that_cannot_be_looked_up_gives_way_to_one_the_app_holds(self):
        """4.45.40: its number comes from Trimlight's cloud, unreadable just then."""
        from eaveluxos.schedule import Effect
        self.show()
        self.c.cfg.effects["on_the_controller"] = Effect("on_the_controller", "Saved there", "saved", saved_name="X")
        self.c.default_on_effect = lambda dev=None: "on_the_controller"
        self.c._saved_effect = lambda dev, e: (_ for _ in ()).throw(RuntimeError("Trimlight's cloud can't read it"))
        n = self.mark()
        self.app.musiclink({"op": "stop", "tab": "t1"})
        self.off_again()
        got = [k for k in self.sent(n) if k in (L.SUB_PREVIEW, L.SUB_SHOW, L.SUB_POWER)]
        self.assertEqual(got[:2], [L.SUB_PREVIEW, L.SUB_POWER], got)
        self.assertEqual(self.c.after_music, {})

    def test_el39_03_with_only_saved_patterns_it_waits_as_before(self):
        from eaveluxos.schedule import Effect
        self.show()
        self.c.cfg.effects.clear()
        self.c.cfg.effects["on_the_controller"] = Effect("on_the_controller", "Saved there", "saved", saved_name="X")
        self.c._saved_effect = lambda dev, e: (_ for _ in ()).throw(RuntimeError("Trimlight's cloud can't read it"))
        with self.assertLogs("eaveluxos", "INFO") as lg:
            self.app.musiclink({"op": "stop", "tab": "t1"})
            self.off_again()
        self.assertTrue(any("can't read it" in m and "tried again at the next" in m for m in lg.output), lg.output)
        self.assertEqual(self.c.after_music, {DEV: True})

    def test_nothing_is_asked_through_trimlights_cloud_for_it(self):
        self.show()
        before = len(self.F.STATE["log"])
        self.app.musiclink({"op": "stop", "tab": "t1"})
        self.off_again()
        new = [e for e in self.F.STATE["log"][before:] if "preview" in str(e).lower() or "effect" in str(e).lower()]
        self.assertEqual(new, [], "no pattern goes through the cloud")



if __name__ == "__main__":
    unittest.main()
