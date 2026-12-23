# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""4.45.24, pass 2 of reading every line: the rest of server.py. What it
found, most serious first:

 1. With the backup timer paused, one button still set timers through
    Trimlight's cloud.
 2. Settings of the wrong shape, once saved, kept the app from starting.
 3. In a container (its clock on UTC) some times were shown in UTC.
 4. Requests of the wrong shape got an error page, not a message."""
import copy
import csv
import io
import json
import subprocess
import sys
import unittest
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

from eaveluxos import safety
from eaveluxos.server import ApiError
from tests.test_audit44522 import Web
from tests.test_local43 import ServerBase

HERE = Path(__file__).resolve().parent


class Paused(Web):
    def test_1_no_timer_is_set_through_the_cloud_while_the_backup_timer_is_paused(self):
        p = mock.patch.object(safety, "PAUSED", True)        # as shipped (the tests' base turns it off)
        p.start()
        self.addCleanup(p.stop)
        self.F.STATE["dev"]["daily"] = [{"id": 0, "enable": True, "effectId": 1, "repetition": 1,
                                         "startTime": {"hours": 17, "minutes": 0}, "endTime": {"hours": 23, "minutes": 0}}]
        before = len(self.F.STATE["log"])
        code, out = self.ask("/api/safety/daily_off", body={})
        self.assertEqual(code, 409)
        self.assertIn("Trimlight Edge app", out["error"])
        self.assertEqual(self.F.STATE["log"][before:], [], "nothing went to Trimlight's cloud")
        self.assertTrue(self.F.STATE["dev"]["daily"][0]["enable"])

    def test_1_with_it_running_again_the_button_works_as_it_did(self):
        with mock.patch.object(safety, "PAUSED", False), \
                mock.patch.object(self.app.safety, "disable_app_daily_timers", return_value=2) as off:
            code, out = self.ask("/api/safety/daily_off", body={})
        self.assertEqual((code, out["turned_off"]), (200, 2))
        self.assertTrue(off.called)

    def test_1_as_shipped_it_is_paused(self):
        src = (HERE.parent / "eaveluxos" / "safety.py").read_text(encoding="utf-8")
        self.assertIn("\nPAUSED = True\n", src)

    def test_1_the_standalone_repro(self):
        for args, want in (([], "BUG"), (["--fixed"], "OK")):
            out = subprocess.run([sys.executable, str(HERE / "repro_min_paused_but_writes.py"), *args],
                                 capture_output=True, text=True, timeout=60).stdout
            self.assertTrue(out.startswith(want), out)
            self.assertTrue(out.isascii())


class Starting(ServerBase):
    def test_2_settings_of_the_wrong_shape_dont_stop_the_app(self):
        for boom in (AttributeError("'str' object has no attribute 'get'"), KeyError("start")):
            with self.subTest(type(boom).__name__), mock.patch("eaveluxos.server.build_config", side_effect=boom), \
                    self.assertLogs("eaveluxos", "WARNING"):
                self.assertIs(self.app.rebuild(), False)             # said, not raised
                self.assertTrue(self.app.problem)
        self.assertIsNotNone(self.app.ctrl, "and the scheduler keeps the settings that worked")
        self.assertIs(self.app.rebuild(), True)
        self.assertIsNone(self.app.problem)


class HomeTime(Web):
    def test_3_times_are_the_homes_not_the_computers(self):
        tz = self.app.cfg.loc.tz
        at = datetime(2026, 12, 23, 3, 30, tzinfo=timezone.utc).timestamp()         # 10:30 PM the evening before, in New York
        self.app.store.audit("someone", "Did a thing", "", role="admin", via="x")
        self.app.store.con.execute("UPDATE audit SET at=?", (at,))
        self.app.store.con.commit()
        with urllib.request.urlopen(self.base + "/api/audit?format=csv", timeout=20) as r:
            rows = list(csv.reader(io.StringIO(r.read().decode("utf-8-sig"))))
        want = datetime.fromtimestamp(at, tz).replace(tzinfo=None).isoformat(timespec="seconds")
        self.assertEqual(rows[1][0], want)
        self.assertTrue(want.startswith("2026-12-22T22:30"), want)
        self.app.updates.state["checked"] = at
        label = self.app.update_summary()["checked_label"]
        self.assertEqual(label, datetime.fromtimestamp(at, tz).strftime("%b %d, %I:%M %p").replace(" 0", " "))
        self.assertIn("Dec 22, 10:30 PM", label)
        code, out = self.ask("/api/export")
        self.assertEqual(code, 200)
        there = datetime.fromisoformat(out["exported"])
        self.assertLess(abs((there - self.app.now().replace(tzinfo=None)).total_seconds()), 120)


class Shapes(Web):
    def test_4_a_message_not_an_error_page(self):
        s = copy.deepcopy(self.app.store.settings)
        cases = [("/api/device/update", {"deviceId": "dev1", "ports": ["x"]}),
                 ("/api/device/update", {"deviceId": "dev1", "ports": [{"id": 0}]}),
                 ("/api/device/update", {"deviceId": "dev1", "ports": 5}),
                 ("/api/import", {"settings": {"effects": ["x"]}}),
                 ("/api/import", {"settings": {"effects": {}, "rules": "x"}}),
                 ("/api/session_policy", {"idle_hours": "soon"}),
                 ("/api/settings", {**s, "map": {"zones": [{"name": 7, "start": 1, "end": 5}]}}),
                 ("/api/settings", {**s, "map": {"zones": [{"name": "Z", "start": True, "end": 5}]}}),
                 ("/api/settings", {**s, "map": {"sides": [{"id": "front", "name": ["x"]}]}})]
        for path, body in cases:
            with self.subTest(path=path, body=json.dumps(body)[:60]):
                code, out = self.ask(path, body=body)
                self.assertIn(code, (400, 409), out)
                self.assertTrue(out["error"])
        self.assertEqual(self.F.STATE["log"], [], "and nothing was sent anywhere")


if __name__ == "__main__":
    unittest.main()
