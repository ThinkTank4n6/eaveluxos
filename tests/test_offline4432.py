# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""4.43.2: code 12003 ("The device is offline") in plain words (a new user,
Dec 6, with the lights on), and one offline controller no longer stops the
check of the others."""
import copy
import subprocess
import sys
import unittest
from pathlib import Path

from eaveluxos.api import OFFLINE, OFFLINE_HELP, TrimlightError
from tests.test_local43 import ServerBase

ROOT = Path(__file__).resolve().parent.parent
DEV, GONE = "TL-EDGE-01", "TL-GONE-02"


class Words(unittest.TestCase):
    def test_the_help_says_what_it_means_and_what_to_try(self):
        for want in ("can't reach this controller", "may still be on", "Wi-Fi off", "30 seconds", "STA/AP",
                     "2.4 GHz", "Lights & controller"):
            self.assertIn(want, OFFLINE_HELP)
        self.assertNotIn("/v1/", OFFLINE_HELP)
        e = TrimlightError("x", code=OFFLINE)
        self.assertTrue(e.offline)
        self.assertFalse(TrimlightError("x", code=12006).offline)


class Cloud(ServerBase):
    def setUp(self):
        super().setUp()
        F = self.F
        gone = copy.deepcopy(F.STATE["dev"])
        gone.update(deviceId=GONE, name="Old deck")
        F.STATE["more"] = [gone]
        self.addCleanup(F.STATE.__setitem__, "more", [])
        F.STATE["offline_get"] = {GONE}
        self.addCleanup(F.STATE.pop, "offline_get", None)
        self.c = self.app.ctrl
        self.c.devices = [{"deviceId": DEV, "name": "Trimlight"}, {"deviceId": GONE, "name": "Old deck"}]

    def test_the_message_is_plain(self):
        with self.assertRaises(TrimlightError) as cm:
            self.app.client().get_device(GONE, self.app.now())
        msg = str(cm.exception)
        self.assertTrue(msg.startswith("Trimlight's cloud can't reach this controller"), msg)
        self.assertIn("(Details: code 12003, The device is offline)", msg)
        self.assertNotIn("/v1/oauth", msg)
        self.assertTrue(cm.exception.offline)

    def test_review_1_the_others_are_still_checked(self):
        snap = self.c._read_devices()
        self.assertEqual([(d["id"], d["online"]) for d in snap], [(DEV, True), (GONE, False)])
        self.c.last_verify = 0
        self.c.tick()
        self.assertIsNone(self.c.read_error, "the check ran")
        self.assertEqual(self.c.offline, {GONE}, "so the Controller offline alert can come")
        self.assertEqual({d["id"] for d in self.c.status_cache["data"]}, {DEV, GONE})
        r = subprocess.run([sys.executable, str(ROOT / "tests" / "repro_min_one_offline_stops_check.py"), "--fixed"],
                           capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertIn("OK:", r.stdout)

    def test_back_online_is_set_again(self):
        self.c.last_verify = 0
        self.c.tick()
        self.F.STATE["offline_get"] = set()
        self.c.last_verify = 0
        self.c.tick()
        self.assertEqual(self.c.offline, set())
        self.assertTrue(any("back online" in e["msg"] for e in list(self.c.events)))

    def test_none_answering_is_as_before(self):
        self.F.STATE["offline_get"] = {DEV, GONE}
        with self.assertRaises(TrimlightError):
            self.c._read_devices()

    def test_other_errors_still_stop_it(self):
        self.F.STATE["offline_get"] = set()
        self.F.STATE["fail_get"] = {GONE}
        self.addCleanup(self.F.STATE.pop, "fail_get", None)
        with self.assertRaises(TrimlightError) as cm:
            self.c._read_devices()
        self.assertFalse(cm.exception.offline)


if __name__ == "__main__":
    unittest.main()
