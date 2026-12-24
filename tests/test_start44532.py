# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""4.45.32 (Chris's log, Dec 23, 8:08 PM): the app was quit at 8:01 (the
lights went to the controller's own timers) and 4.45.30 was started at
8:08. It sent "on" and the pattern over the home network within three
seconds, and the lights stayed off until Run the schedule at 8:12.

Since 4.29.1 a switch over the home network is also told to Trimlight's
cloud while the cloud still has Timer mode (or the cloud's next read puts
the controller back on its timers). But the app only learned what the
cloud had from its five-minute read, and a start more than half an hour
after the last change sets the lights at once, before any read."""
import logging
import subprocess
import sys
import time
import unittest
from pathlib import Path

from eaveluxos import controller as C
from tests.test_local43 import ServerBase

HERE = Path(__file__).resolve().parent
DEV = "TL-EDGE-01"


class StartAfterQuit(ServerBase):
    def setUp(self):
        super().setUp()
        self.app.local_commands(True)
        self.c = self.app.ctrl
        self.c.devices = []                    # as at a start: nothing listed, nothing read
        self.c.cloud_switch.clear()

    def cloud_switches(self):
        return [b["payload"]["switchState"] for p, b in self.F.STATE["log"]
                if p == "/device/update" and "switchState" in (b.get("payload") or {})]

    def first_tick(self, on=True):
        # (choosing by hand wakes the scheduler's own thread, which may set
        # the lights before the tick below does: what either says is kept)
        with self.assertLogs(C.log, logging.INFO) as cm:
            self.c.manual(on, "christmas") if on else self.c.manual(False)
            self.c.next_try = 0
            self.c.tick()
            end = time.monotonic() + 5
            while self.c.lan_state.get(DEV) != (1 if on else 0) and time.monotonic() < end:
                time.sleep(0.02)
        return cm.output

    def test_the_standalone_repro(self):
        run = lambda *a: subprocess.run([sys.executable, str(HERE / "repro_min_start_after_quit_stays_off.py"), *a],
                                        capture_output=True, text=True, timeout=30).stdout
        self.assertTrue(run().startswith("BUG"))
        self.assertTrue(run("--fixed").startswith("OK"))

    def test_the_first_on_after_a_start_tells_a_cloud_left_on_timers(self):
        self.F.STATE["dev"]["switchState"] = 2          # as Quit left it
        said = self.first_tick()
        self.assertEqual(self.c.lan_state[DEV], 1, "on over the home network, as always")
        self.assertEqual(self.cloud_switches(), [1], "and the cloud told: on")
        self.assertEqual(self.F.STATE["dev"]["switchState"], 1, "so its next read leaves the controller alone")
        self.assertTrue(any("Also told Trimlight's cloud the lights are on (it still had them in Timer mode" in r for r in said), said)

    def test_and_the_first_off(self):
        self.F.STATE["dev"]["switchState"] = 2
        self.first_tick(on=False)
        self.assertEqual(self.c.lan_state[DEV], 0)
        self.assertEqual(self.cloud_switches(), [0])

    def test_a_cloud_that_has_them_on_or_off_is_told_nothing_extra(self):
        for had in (0, 1):
            with self.subTest(had=had):
                self.c.devices = []
                self.c.cloud_switch.clear()
                self.c._invalidate()
                self.F.STATE["dev"]["switchState"] = had
                n = len(self.cloud_switches())
                self.first_tick()
                self.assertEqual(self.c.cloud_switch[DEV], had, "known from the list")
                self.assertEqual(self.cloud_switches()[n:], [], "on went over the home network only")

    def test_a_fuller_read_still_replaces_what_the_list_said(self):
        self.F.STATE["dev"]["switchState"] = 0
        self.first_tick()
        self.F.STATE["dev"]["switchState"] = 2
        self.c.last_verify = 0
        self.c.tick()
        self.assertEqual(self.c.cloud_switch[DEV], 2)

    def test_a_list_from_last_time_says_nothing_about_now(self):
        src = (HERE.parent / "eaveluxos" / "controller.py").read_text(encoding="utf-8")
        i = src.index("4.45.32 (Chris's log, Dec 23, 8:08 PM)")
        self.assertIn("if not self.devices_from_cache:", src[i - 200:i])


if __name__ == "__main__":
    unittest.main()
