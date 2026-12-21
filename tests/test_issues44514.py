# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""4.45.14, two GitHub issues.
#7: "Invalid parameter [mode]": the newer animations (17-22) were never
    swapped for the ones Trimlight's cloud lists, because the check looked
    for a category no pattern has.
#8: a backup restored on a new computer ran every controller, the ones
    left out on purpose too."""
import copy
import subprocess
import sys
import unittest
from pathlib import Path

from eaveluxos import catalog
from eaveluxos.api import TrimlightError
from eaveluxos.controller import effect_matches
from eaveluxos.schedule import Effect
from tests.test_local43 import ServerBase

HERE = Path(__file__).resolve().parent


def run_repro(name, *a):
    return subprocess.run([sys.executable, str(HERE / name), *a], capture_output=True, text=True, timeout=60).stdout


class CloudModes(unittest.TestCase):
    def test_1_every_pattern_this_app_makes_gets_the_stand_in(self):
        for n in range(17, 23):
            e = Effect.from_config("k", {"colors": ["#FF0000", "#FFFFFF"], "counts": [3, 3], "custom_mode": n})
            self.assertEqual(e.payload["category"], 1, "a pattern of your own colors")
            safe = catalog.cloud_safe(e.payload)
            self.assertEqual(safe["mode"], catalog.CLOUD_STANDIN[n], n)
            self.assertLessEqual(safe["mode"], catalog.CLOUD_MAX_MODE)
            self.assertEqual(e.payload["mode"], n, "the pattern itself keeps its number, for the home network")
            self.assertEqual({k: v for k, v in safe.items() if k != "mode"}, {k: v for k, v in e.payload.items() if k != "mode"})

    def test_what_is_left_alone(self):
        b = Effect.from_config("k", {"builtin": 150}).payload
        self.assertEqual((b["category"], catalog.cloud_safe(b)), (0, b), "a built-in effect: its own numbers, 0-179")
        for p in ({"category": 1, "mode": 16}, {"category": 1, "mode": 0}, {"category": 1}, {"category": 1, "mode": True},
                  {"category": 1, "mode": "19"}, {"id": 4}):
            self.assertIs(catalog.cloud_safe(p), p, p)
        self.assertEqual(catalog.cloud_safe({"mode": 22})["mode"], 1, "no category given: not a built-in")

    def test_1_the_standalone_repro(self):
        self.assertIn("BUG:", run_repro("repro_min_cloud_mode.py"))
        self.assertIn("OK:", run_repro("repro_min_cloud_mode.py", "--fixed"))

    def test_shown_as_its_stand_in_still_counts_as_what_was_sent(self):
        sent = Effect.from_config("k", {"colors": ["#FF0000", "#FFFFFF"], "counts": [3, 3], "custom_mode": 19}).payload
        self.assertTrue(effect_matches({**catalog.cloud_safe(sent), "id": -1}, sent), "through the cloud")
        self.assertTrue(effect_matches({**sent, "id": -1}, sent), "over the home network")
        self.assertFalse(effect_matches({**sent, "mode": 2, "id": -1}, sent), "another animation is another pattern")
        self.assertFalse(effect_matches({**sent, "mode": 5, "speed": 1, "id": -1}, sent))


class ThroughTheCloud(ServerBase):
    def test_the_cloud_takes_a_newer_animation(self):
        dev = self.dev["deviceId"]
        api = self.app.client()
        for n in range(17, 23):
            p = Effect.from_config("k", {"colors": ["#FF0000", "#FFFFFF"], "counts": [3, 3], "custom_mode": n}).payload
            self.F.STATE["log"].clear()
            api.preview_effect(dev, p)
            (path, body), = [(a, b) for a, b in self.F.STATE["log"] if a == "/device/effect/preview"]
            self.assertEqual(body["payload"]["mode"], catalog.CLOUD_STANDIN[n])
            api.save_effect(dev, {**p, "id": -1, "name": f"T{n}"})
            self.assertEqual([b["payload"]["mode"] for a, b in self.F.STATE["log"] if a == "/device/effect/save"],
                             [catalog.CLOUD_STANDIN[n]])

    def test_the_stand_in_cloud_refuses_what_the_real_one_does(self):
        """The fake cloud now answers like issue #7's, so this can't come back unnoticed."""
        api = self.app.client()
        for p in ({"category": 1, "mode": 17, "pixels": []}, {"category": 0, "mode": 180}, {"category": 1, "mode": -1, "pixels": []}):
            with self.assertRaises(TrimlightError) as e:
                api._request("POST", "/v1/oauth/resources/device/effect/preview", {"deviceId": self.dev["deviceId"], "payload": p})
            self.assertIn("Invalid parameter [mode]", str(e.exception))
        api._request("POST", "/v1/oauth/resources/device/effect/preview",
                     {"deviceId": self.dev["deviceId"], "payload": {"category": 0, "mode": 179, "speed": 1, "brightness": 1}})

    def test_a_countdown_with_fireworks_goes_through(self):
        from eaveluxos.catalog import mode_index
        p = {"category": 1, "mode": mode_index("Firework"), "speed": 200, "brightness": 255,
             "pixels": [{"index": 0, "count": 3, "color": 0xFF0000, "disable": False}]}
        self.app.client().preview_effect(self.dev["deviceId"], p)
        self.assertEqual(self.F.STATE["log"][-1][1]["payload"]["mode"], 5)


class Restore(ServerBase):
    def other(self):
        """A second install: a new computer, nothing chosen yet."""
        import shutil
        import tempfile
        from eaveluxos.server import App
        d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, d, True)
        app = App(d, start=False)
        self.addCleanup(app.store.close)
        return app

    def backup(self, **service):
        s = copy.deepcopy(self.app.store.settings)
        s["service"] = {**s.get("service", {}), **service}
        self.app.store.save_settings(s)
        self.app.rebuild()
        return self.app.encrypted_backup("correct horse battery staple")

    def test_1_only_the_controllers_chosen_are_run_after_a_restore(self):
        one = self.dev["deviceId"]
        blob = self.backup(devices=[one], web_port=8787, check_interval_seconds=45)
        new = self.other()
        s = copy.deepcopy(new.store.settings)
        s["service"] = {**s.get("service", {}), "web_port": 9000, "web_host": "127.0.0.1", "devices": []}
        new.store.save_settings(s)
        got = new.restore_encrypted(blob, "correct horse battery staple")
        self.assertTrue(got["ok"])
        svc = new.store.settings["service"]
        self.assertEqual(svc["devices"], [one], "the controller left out on purpose stays left out")
        self.assertEqual((svc["web_port"], svc["web_host"]), (9000, "127.0.0.1"), "where this computer runs the app stays")
        self.assertEqual(svc["check_interval_seconds"], 45, "a choice, not a place: it comes with the backup")
        self.assertEqual(new.cfg.devices, [one])
        self.assertEqual(new.target_devices(), [one])

    def test_a_backup_that_ran_them_all_still_does(self):
        blob = self.backup(devices=[])
        new = self.other()
        s = copy.deepcopy(new.store.settings)
        s["service"] = {**s.get("service", {}), "devices": ["someone-elses"], "web_port": 9001}
        new.store.save_settings(s)
        new.restore_encrypted(blob, "correct horse battery staple")
        self.assertEqual(new.store.settings["service"]["devices"], [])
        self.assertEqual(new.store.settings["service"]["web_port"], 9001)

    def test_an_install_with_no_place_saved_gets_none_from_the_backup(self):
        blob = self.backup(devices=[self.dev["deviceId"]], web_port=8123, web_host="0.0.0.0")
        new = self.other()
        s = copy.deepcopy(new.store.settings)
        s.pop("service", None)
        new.store.save_settings(s)
        new.restore_encrypted(blob, "correct horse battery staple")
        svc = new.store.settings["service"]
        self.assertEqual(svc.get("devices"), [self.dev["deviceId"]])
        self.assertNotIn("web_port", svc, "the old computer's port isn't brought along")
        self.assertNotIn("web_host", svc)

    def test_the_rest_of_the_backup_comes_back_as_before(self):
        s = copy.deepcopy(self.app.store.settings)
        s["location"]["latitude"] = 41.5
        self.app.store.save_settings(s)
        blob = self.backup(devices=[self.dev["deviceId"]])
        new = self.other()
        new.restore_encrypted(blob, "correct horse battery staple")
        self.assertEqual(new.store.settings["location"]["latitude"], 41.5)
        self.assertEqual(new.store.secrets.get("client_id"), self.F.CID)
        with self.assertRaises(Exception):
            new.restore_encrypted(blob, "the wrong words entirely")

    def test_1_the_standalone_repro(self):
        self.assertIn("BUG:", run_repro("repro_min_restore_controllers.py"))
        self.assertIn("OK:", run_repro("repro_min_restore_controllers.py", "--fixed"))


if __name__ == "__main__":
    unittest.main()
