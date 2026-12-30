# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""4.45.41, second test version (Chris, Dec 30, 6:21 PM, Wireshark): an on or
off next to a question ("what do you hold?") is lost, so lanlink.GAP seconds
go between the two, either way, and the retries too."""
import subprocess
import sys
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from eaveluxos import controller as C, lanlink as L, newer
from tests import test_confirm44533 as base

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
        self.ctl.needs_gap, L.GAP = 0.3, 0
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


if __name__ == "__main__":
    unittest.main()
