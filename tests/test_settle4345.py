# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""4.34.5 (Chris, Nov 30 and Dec 2-3): at sunset the lights came on showing
0-Security, the pattern shown by number that morning, though Christmas was
sent 1.5 to 4.5 seconds after "on" and taken. As it starts, the controller
brings back the last pattern it showed by number. A pattern sent right after
"on" is now sent again once it has finished starting, unless something else
was sent meanwhile."""
import threading
import time
import unittest

from eaveluxos import lanlink as L
from tests.test_local43 import ServerBase
from tests.test_local44 import DEV

XMAS = {"category": 1, "mode": 1, "speed": 60, "brightness": 113,
        "pixels": [{"index": 0, "count": 4, "color": 0xFF0000, "disable": False},
                   {"index": 1, "count": 4, "color": 0x008900, "disable": False}]}


class Settle(ServerBase):
    def setUp(self):
        super().setUp()
        self.app.local_commands(True)
        self.app.ctrl.devices = [{"deviceId": DEV, "name": "Trimlight"}]
        self.lan = self.app.ctrl.lan
        self.lan.AGAIN_AT = (0.2, 0.4)
        self.lan.timer = threading.Timer
        self.addCleanup(time.sleep, 0.6)            # let any pending send finish before the fake closes

    def previews(self):
        return [b for _, _, b in self.ctl.frames(L.CMD_REQUEST) if b[:1] == bytes([L.SUB_PREVIEW])]

    def test_sent_again_after_on(self):
        self.assertTrue(self.lan.power(DEV, True))
        with self.assertLogs("eaveluxos.localmode", "INFO") as lg:
            self.assertTrue(self.lan.preview(DEV, XMAS))
            time.sleep(0.7)
        p = self.previews()
        self.assertEqual(len(p), 3, "once, then at 8 and 16 seconds")
        self.assertEqual(len(set(p)), 1, "the same pattern each time")
        self.assertTrue(any("finished starting" in x for x in lg.output), lg.output)

    def test_not_when_they_were_already_on(self):
        self.assertTrue(self.lan.power(DEV, True))
        self.lan.on_at[DEV] = (time.monotonic() - 60, 0)     # on a minute ago
        self.assertTrue(self.lan.preview(DEV, XMAS))
        time.sleep(0.6)
        self.assertEqual(len(self.previews()), 1)

    def test_a_newer_change_wins(self):
        self.assertTrue(self.lan.power(DEV, True))
        self.assertTrue(self.lan.preview(DEV, XMAS))
        self.assertTrue(self.lan.show(DEV, 3))                # a saved pattern chosen right after
        time.sleep(0.7)
        p = self.previews()
        self.assertEqual(len(p), 1, "the first pattern isn't sent again over the newer one")
        shows = [b for _, _, b in self.ctl.frames(L.CMD_REQUEST) if b[:1] == bytes([L.SUB_SHOW])]
        self.assertGreaterEqual(len(shows), 1)

    def test_off_cancels_it(self):
        self.assertTrue(self.lan.power(DEV, True))
        self.assertTrue(self.lan.preview(DEV, XMAS))
        self.assertTrue(self.lan.power(DEV, False))
        time.sleep(0.6)
        self.assertEqual(len(self.previews()), 1, "not sent again once they're off")

    def test_through_the_cloud_cancels_it(self):
        self.assertTrue(self.lan.power(DEV, True))
        self.assertTrue(self.lan.preview(DEV, XMAS))
        self.lan.superseded(DEV)
        time.sleep(0.6)
        self.assertEqual(len(self.previews()), 1)


if __name__ == "__main__":
    unittest.main()
