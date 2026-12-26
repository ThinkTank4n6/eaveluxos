# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""4.45.35 (Chris's log, Dec 25, 5:29:35 PM, on 4.45.34): a Music zones show
was started 6 seconds after an "on". The pattern that is sent again 8 seconds
after "on" waited for the show to finish starting, then opened a second
connection to a controller that takes one: no answer, and the home network
was set aside for five minutes. 4.45.34 had kept its own on/off check out of
Music zones; the commands themselves still didn't know about them."""
import subprocess
import sys
import time
import types
import unittest
from pathlib import Path

from eaveluxos import lanlink as L, localmode
from tests import test_confirm44533 as base

HERE = Path(__file__).resolve().parent
DEV = base.DEV


class DuringMusicZones(base.Base):
    def hold(self, dev=DEV):
        self.app.zoneshows[dev] = types.SimpleNamespace(running=lambda: True)
        self.addCleanup(self.app.zoneshows.clear)

    def got(self):
        return len(self.ctl.frames(L.CMD_REQUEST))

    def test_the_standalone_repro(self):
        run = lambda *a: subprocess.run([sys.executable, str(HERE / "repro_min_pattern_again_into_music_zones.py"), *a],
                                        capture_output=True, text=True, timeout=30).stdout
        self.assertTrue(run().startswith("BUG"), run())
        self.assertTrue(run("--fixed").startswith("OK"), run("--fixed"))

    def test_the_pattern_sent_again_after_on_stays_out_of_the_show(self):
        self.set(True)
        again = [t for t in self.later.q if t.fn != self.c._confirm_run]
        self.assertTrue(again, "the pattern is due again 8 and 16 seconds after on")
        self.hold()                                 # the show started 6 seconds after the on
        n = self.got()
        for t in again:
            t.fn(*t.args)
        self.assertEqual(self.got(), n, "nothing reached the controller")
        self.app.zoneshows.clear()
        self.assertTrue(self.c.lan.usable(DEV), "and the home network isn't set aside")
        self.assertNotIn(DEV, self.c.lan.trouble)

    def test_no_command_or_read_reaches_a_controller_in_a_show(self):
        lan = self.c.lan
        self.set(True)
        self.hold()
        n = self.got()
        self.assertFalse(lan.usable(DEV))
        self.assertFalse(lan.power(DEV, True))
        self.assertFalse(lan.power(DEV, False))
        self.assertIsNone(lan.switch(DEV))
        self.assertEqual(lan.switch_why(DEV), (None, "busy"))
        self.assertFalse(lan.timer_mode(DEV))
        self.assertEqual(self.got(), n)
        self.app.zoneshows.clear()
        self.assertTrue(lan.usable(DEV))
        self.assertTrue(lan.power(DEV, True), "and afterward it works as before")

    def test_a_show_that_starts_while_a_command_waits_for_the_connection(self):
        lan = self.c.lan
        self.set(True)
        n = self.got()
        self.assertTrue(self.app.lan_io.acquire(timeout=1))     # the show holds it while it starts
        import threading
        out = []
        t = threading.Thread(target=lambda: out.append(lan.power(DEV, True)))
        t.start()
        time.sleep(0.3)
        self.hold()                                 # started
        self.app.lan_io.release()
        t.join(10)
        self.assertEqual(out, [False])
        self.assertEqual(self.got(), n, "it didn't open a second connection")
        self.app.zoneshows.clear()
        self.assertTrue(lan.usable(DEV))

    def test_another_controller_isnt_held(self):
        lan = self.c.lan
        self.hold("TL-OTHER")
        self.assertTrue(lan.usable(DEV))
        self.assertTrue(lan.power(DEV, True))
        self.assertTrue(self.app._zones_hold("TL-OTHER"))
        self.assertFalse(self.app._zones_hold(DEV))

    def test_a_show_object_that_isnt_running_doesnt_hold(self):
        self.app.zoneshows[DEV] = types.SimpleNamespace(running=lambda: False)
        self.addCleanup(self.app.zoneshows.clear)
        self.assertTrue(self.c.lan.usable(DEV))

    def test_setup_pages_dont_read_a_controller_in_a_show(self):
        self.hold()
        n = self.got()
        loc, dev = self.app.local(write=False, dev=DEV)
        with self.assertRaises(localmode.LocalError) as cm:
            loc._open()
        self.assertIn("music show from this computer", str(cm.exception))
        self.assertEqual(self.got(), n)
        self.assertFalse(self.app.lan_io.locked(), "and the connection isn't left held")


class Pieces(unittest.TestCase):
    def test_a_check_that_breaks_doesnt_break_commands(self):
        import threading
        c = localmode.Commands(lambda: True, lambda dev: "10.0.0.9", threading.Lock(), lambda: False,
                               held=lambda dev: 1 / 0)
        self.assertTrue(c.usable("x"))
        c = localmode.Commands(lambda: True, lambda dev: "10.0.0.9", threading.Lock(), lambda: False)
        self.assertTrue(c.usable("x"), "and without one (older callers)")


if __name__ == "__main__":
    unittest.main()
