# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""4.40: Welcome home: a zone bright, the rest of the house as it was."""
import copy
import json
import threading
import unittest

from eaveluxos import automations, triggers
from eaveluxos.schedule import ConfigError


def bulbs(payload):
    out = []
    for p in payload["pixels"]:
        out += [None if p["disable"] else p["color"]] * p["count"]
    return out


BASE = {"category": 1, "mode": 1, "speed": 120, "brightness": 128,
        "pixels": [{"index": 0, "count": 1, "color": 0xFF0000, "disable": False},
                   {"index": 1, "count": 1, "color": 0x00FF00, "disable": False}]}


class Payload(unittest.TestCase):
    def test_the_zone_is_bright_and_exact(self):
        p = triggers.welcome_payload(BASE, 41, 60, 300, 0xFFE6C0)
        b = bulbs(p)
        self.assertEqual(len(b), 300)
        self.assertEqual(set(b[40:60]), {0xFFE6C0})
        self.assertNotIn(0xFFE6C0, b[:40] + b[60:])
        self.assertLessEqual(len(p["pixels"]), triggers.MAX_SLOTS)
        self.assertEqual((p["mode"], p["brightness"]), (0, 255))

    def test_the_rest_keeps_its_colors_dimmed_to_its_brightness(self):
        b = bulbs(triggers.welcome_payload(BASE, 41, 60, 300, 0xFFFFFF))
        rest = set(b[:40] + b[60:])
        self.assertEqual(rest, {0x800000, 0x008000}, "red and green at half (brightness 128)")

    def test_long_strands_and_zones_at_the_ends_fit(self):
        for start, end, total in ((1, 10, 1000), (990, 1000, 1000), (500, 510, 2000), (1, 2000, 2000)):
            p = triggers.welcome_payload(BASE, start, end, total, 0xFFFFFF)
            self.assertLessEqual(len(p["pixels"]), triggers.MAX_SLOTS, (start, end, total))
            self.assertEqual(len(bulbs(p)), total)
            self.assertEqual(set(bulbs(p)[start - 1:end]), {0xFFFFFF})

    def test_without_colors_to_keep_a_warm_white(self):
        b = bulbs(triggers.welcome_payload(None, 1, 10, 50, 0xFFFFFF))
        self.assertEqual(len(set(b[10:])), 1)
        self.assertNotEqual(b[20], 0xFFFFFF)

    def test_lights_off_stay_off_around_it(self):
        b = bulbs(triggers.welcome_payload(BASE, 11, 20, 50, 0xFFFFFF, rest_off=True))
        self.assertEqual(set(b[:10] + b[20:]), {None})

    def test_a_zone_outside_the_lights(self):
        with self.assertRaises(ValueError):
            triggers.welcome_payload(BASE, 40, 60, 50, 0xFFFFFF)


class Automation(unittest.TestCase):
    def auto(self, **then):
        return {"id": "welcome", "name": "Welcome home", "when": {"type": "arrive", "person": "any"},
                "if": [{"type": "dark", "from": "sunset", "to": "sunrise"}], "then": [{"type": "welcome", **then}]}

    def test_checked(self):
        got = automations.parse([self.auto(color="#ffe6c0", zone="Porch", seconds=300)], {}, set(), people=["Chris"])
        self.assertEqual(got[0]["then"][0], {"type": "welcome", "color": "#FFE6C0", "zone": "Porch", "seconds": 300})
        for bad in ({"color": "white"}, {"seconds": 5}, {"seconds": 99999}):
            with self.assertRaises(ConfigError):
                automations.parse([self.auto(**bad)], {}, set(), people=["Chris"])
        self.assertIn("welcome home: porch bright for 5 min", automations.describe(got[0]).lower())


from tests.test_local43 import ServerBase  # noqa: E402


class InTheApp(ServerBase):
    def setUp(self):
        super().setUp()
        s = copy.deepcopy(self.app.store.settings)
        s.setdefault("map", {})["zones"] = [{"name": "Porch", "start": 5, "end": 14}]
        s.setdefault("presence", {})["people"] = ["Chris"]
        s["automations"] = [{"id": "welcome", "name": "Welcome home", "enabled": True, "priority": 150, "cooldown": 600, "beats_manual": True,
                             "when": {"type": "arrive", "person": "any"}, "if": [],
                             "then": [{"type": "welcome", "color": "#FFFFFF", "zone": "Porch", "seconds": 120}]}]
        self.app.save_settings(s)
        self.app.rebuild()

    def test_an_arrival_lights_the_porch_and_keeps_the_rest(self):
        c = self.app.ctrl
        c.manual(True, "christmas")
        c.next_try = 0
        c.tick()
        r = self.app.presence_set("Chris", "home")
        self.assertTrue(any("Welcome home" in x for x in r.get("automations") or []), r)
        t = c._target(commit=False)
        self.assertEqual(t.reason, "flash")
        b = bulbs(t.effect.payload)
        self.assertEqual(len(set(b[4:14])), 1, "the porch in one color")
        self.assertNotIn(b[4], b[:4] + b[14:], "and only the porch")
        self.assertGreater(len(set(b[:4] + b[14:])), 0)
        self.assertNotIn(None, b[:4] + b[14:], "the rest isn't turned off")

    def test_from_home_assistant(self):
        self.app._ha_command("presence", person="Chris", state="home")
        self.assertEqual(self.app.presence_status()["home"], ["Chris"])


try:
    from playwright.sync_api import sync_playwright
except ImportError:          # pragma: no cover
    sync_playwright = None


@unittest.skipIf(sync_playwright is None, "Playwright isn't installed")
class Card(ServerBase):
    def test_the_card_turns_it_on(self):
        from eaveluxos.server import make_server
        s = copy.deepcopy(self.app.store.settings)
        s.setdefault("map", {})["zones"] = [{"name": "Front porch", "start": 5, "end": 14}]
        s.setdefault("presence", {})["people"] = ["Chris"]
        self.app.save_settings(s)
        self.app.rebuild()
        srv = make_server(self.app, "127.0.0.1", 0)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        try:
            pw = sync_playwright().start()
            br = pw.chromium.launch()
        except Exception as e:
            raise unittest.SkipTest(f"Chromium can't start: {e}")
        self.addCleanup(pw.stop)
        self.addCleanup(br.close)
        pg = br.new_page(viewport={"width": 1300, "height": 900})
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(f"http://127.0.0.1:{srv.server_address[1]}/#alerts")
        pg.evaluate("localStorage.setItem('fold:people','1')")
        pg.reload()
        pg.wait_for_selector("#welcomebox", timeout=15000)
        self.assertEqual(pg.eval_on_selector("#wczone", "e => e.value"), "Front porch", "the porch is guessed")
        pg.click("[data-wcsave]")
        pg.wait_for_selector("#welcomebox .pill.ok", timeout=15000)
        a = next(x for x in self.app.store.settings["automations"] if x["id"] == "welcome")
        self.assertEqual(a["then"][0]["zone"], "Front porch")
        self.assertEqual(a["if"][0]["type"], "dark")
        pg.click("[data-wcoff]")
        pg.wait_for_selector("#welcomebox .pill:not(.ok)", timeout=15000)
        self.assertEqual(errs, [])


class OneControllersZone(ServerBase):
    def test_a_zone_on_one_controller_lights_only_that_one(self):
        dev = "TL-EDGE-01"
        s = copy.deepcopy(self.app.store.settings)
        s.setdefault("map", {})["zones"] = [{"name": "Porch", "start": 5, "end": 14, "device": dev}]
        s.setdefault("presence", {})["people"] = ["Chris"]
        s["automations"] = [{"id": "welcome", "name": "Welcome home", "enabled": True, "beats_manual": True,
                             "when": {"type": "arrive", "person": "any"}, "if": [],
                             "then": [{"type": "welcome", "color": "#FFFFFF", "zone": "Porch", "seconds": 120}]}]
        self.app.save_settings(s)
        self.app.rebuild()
        c = self.app.ctrl
        c.devices = [{"deviceId": dev, "name": "Front"}, {"deviceId": "TL-DECK", "name": "Deck"}]
        self.app._dev_bulbs[dev] = 50
        got = []
        marked = []
        c.flash_one = lambda d, eff, secs, private=False: (got.append((d, eff, secs)), marked.append(private))
        c.start_flash = lambda **k: self.fail("not sent to every controller")
        c.manual(True, "christmas")
        self.app.presence_set("Chris", "home")
        self.assertEqual(len(got), 1)
        self.assertEqual(marked, [True], "4.45.28: started by an arrival, so not shown to a Viewer")
        d, eff, secs = got[0]
        self.assertEqual((d, secs), (dev, 120))
        self.assertEqual(len(bulbs(eff.payload)), 50, "out of that controller's own bulbs")
