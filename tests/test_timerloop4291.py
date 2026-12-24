# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""4.29.1 (Chris's log, Nov 27, 11:11 to 11:51 PM): after the lights were
handed to the controller's own timers (Quit), Trimlight's cloud kept Timer
mode, since a switch over the home network never reaches it, and its reads
put the controller back into Timer mode, where its own calendar turned the
lights on every few minutes. Now the cloud is told the switch too, while it
still has Timer mode; otherwise nothing extra goes to the cloud."""
import logging

from eaveluxos import controller as C
from tests.test_power4166 import ShortPowerCut

DEV = "TL-EDGE-01"


class CloudStillOnTimers(ShortPowerCut):
    def cloud_switches(self):
        return [b["payload"]["switchState"] for p, b in self.F.STATE["log"]
                if p == "/device/update" and "switchState" in (b.get("payload") or {})]

    def test_the_cloud_is_told_when_it_still_has_timer_mode(self):
        self.F.STATE["dev"]["switchState"] = 2          # as after the hand-over at Quit
        self.check()                                     # read: the cloud has Timer mode
        self.assertEqual(self.c.cloud_switch[DEV], 2)
        n = len(self.cloud_switches())
        with self.assertLogs(C.log, logging.INFO) as cm:
            self.c.manual(False)
            self.c.next_try = 0
            self.c.tick()
        self.assertEqual(self.c.lan_state[DEV], 0, "off over the home network, as always")
        self.assertEqual(self.cloud_switches()[n:], [0], "and the cloud told: off")
        self.assertEqual(self.F.STATE["dev"]["switchState"], 0)
        self.assertTrue(any("Also told Trimlight's cloud the lights are off" in r for r in cm.output), cm.output)
        said = self.check(4)
        self.assertFalse([m for m in said if "changed outside" in m], "no more putting it back every few minutes")

    def test_off_tells_a_cloud_that_still_has_them_on(self):
        # 4.33.1 (Chris's log, Nov 28, 12:12 AM): "before off; now on"
        self.F.STATE["dev"]["switchState"] = 1
        self.check()
        n = len(self.cloud_switches())
        self.c.manual(False)
        self.c.next_try = 0
        self.c.tick()
        self.assertEqual(self.cloud_switches()[n:], [0])
        self.assertEqual(self.F.STATE["dev"]["switchState"], 0)

    def test_nothing_extra_otherwise(self):
        self.F.STATE["dev"]["switchState"] = 0          # the cloud missed an "on": normal
        self.check()
        n = len(self.cloud_switches())
        self.c.manual(False)
        self.c.next_try = 0
        self.c.tick()
        self.c.manual(True, "christmas")
        self.c.tick()
        self.assertEqual(self.cloud_switches()[n:], [], "on and off went over the home network only")

    def test_a_cloud_that_cant_be_reached_doesnt_stop_the_lights(self):
        self.F.STATE["dev"]["switchState"] = 2
        self.check()
        def boom(*a, **k):
            raise C.TrimlightError("cloud down")
        self.c.api.set_switch = boom
        self.c.manual(False)
        self.c.next_try = 0
        self.c.tick()
        self.assertEqual(self.c.lan_state[DEV], 0)

    def test_the_log_says_what_was_seen(self):
        self.c.manual(False)
        self.c.next_try = 0
        self.c.tick()
        self.check(2)
        self.F.STATE["dev"]["switchState"] = 2
        self.c.cloud_switch[DEV] = 0                     # (so the restore itself doesn't tell the cloud)
        self.c.lan = None                                # the cloud's word only (sent through the cloud)
        self.c.lan_sent.pop(DEV, None)
        self.check()                                     # (applies the choice through the cloud)
        with self.assertLogs(C.log, logging.INFO) as cm:
            for _ in range(3):
                self.F.STATE["dev"]["switchState"] = 2   # the controller keeps going back
                self.check()
        self.assertTrue(any("should be off: Trimlight's cloud reported in Timer mode" in r for r in cm.output), cm.output)


class WhoseWord(ShortPowerCut):
    """4.34.1 (Chris's log, Nov 28 to 29: "before off; now on" every 12
    minutes): the line says what the cloud said and what the controller
    itself said over the home network, so the log shows whether the lights
    really came back on."""

    def test_cloud_on_controller_on(self):
        self.c.manual(False)
        self.c.next_try = 0
        self.c.tick()
        self.check(2)
        self.F.STATE["dev"]["switchState"] = 1           # the cloud says on, and so does the controller itself
        self.ctl.switch = 1                              # (4.45.33: the pretend controller keeps its own switch)
        with self.assertLogs(C.log, logging.INFO) as cm:
            self.check(2)
        line = next((r for r in cm.output if "What Trimlight's cloud reported" in r), None)
        self.assertIsNotNone(line, cm.output)
        self.assertIn("before off; now ", line)
        self.assertIn("(Trimlight's cloud said on; the controller itself, over the home network, on.)", line)

    def test_controller_off_is_no_change(self):
        """When the controller itself says off, the cloud's "on" is its own
        lag: nothing is restored (as before). So in Chris's log, "now on"
        meant the controller itself said on, or didn't answer: the new words
        tell which."""
        self.c.manual(False)
        self.c.next_try = 0
        self.c.tick()
        self.check(2)
        self.F.STATE["dev"]["switchState"] = 1
        self.c.lan.switch = lambda dev: 0
        self.assertFalse([m for m in self.check(3) if "changed outside" in m])

    def test_controller_not_answering(self):
        self.c.manual(False)
        self.c.next_try = 0
        self.c.tick()
        self.check(2)
        self.F.STATE["dev"]["switchState"] = 1
        self.c.lan.switch = lambda dev: None
        with self.assertLogs(C.log, logging.INFO) as cm:
            self.check(2)
        line = next(r for r in cm.output if "What Trimlight's cloud reported" in r)
        self.assertIn("(Trimlight's cloud said on; the controller didn't answer over the home network.)", line)

    def test_words(self):
        self.assertEqual(C._switch_sources({"cloud_switch_raw": 1}), "", "not asked over the home network: nothing added")
        self.assertIn("didn't answer", C._switch_sources({"cloud_switch_raw": 1, "lan_switch_raw": None}))
        self.assertIn("over the home network, on.", C._switch_sources({"cloud_switch_raw": 1, "lan_switch_raw": 1}))
