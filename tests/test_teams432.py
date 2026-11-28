# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""4.32: team patterns. Two ready-made patterns for every team (colors and
chase) in the team's own colors, under Patterns › Teams."""
import json
import shutil
import subprocess
import threading
import unittest
from pathlib import Path
from unittest import mock

STATIC = Path(__file__).resolve().parents[1] / "eaveluxos" / "static"


def node(expr):
    r = subprocess.run(["node", "-e", f"const T = require({json.dumps(str(STATIC / 'teams.js'))}); console.log(JSON.stringify({expr}))"],
                       capture_output=True, text=True, encoding="utf-8", timeout=30)
    if r.returncode:
        raise AssertionError(r.stderr)
    return json.loads(r.stdout)


@unittest.skipUnless(shutil.which("node"), "Node.js isn't installed")
class Logic(unittest.TestCase):
    def test_colors(self):
        self.assertEqual(node("T.colors(['#004c54', '#A5ACAF'])"), ["#004C54", "#A5ACAF"], "upper case")
        self.assertEqual(node("T.colors(['#000000', '#A5ACAF'])"), ["#A5ACAF", "#FFFFFF"], "no black; white added")
        self.assertEqual(node("T.colors(['#C8102E', '#C9112F'])"), ["#C8102E", "#FFFFFF"], "no two alike")
        self.assertEqual(node("T.colors(['#FFFFFF'])"), ["#FFFFFF"])
        self.assertEqual(node("T.colors(['x', null, 5])"), ["#FFFFFF"])
        self.assertEqual(node("T.colors(['#111111', '#FF0000', '#00FF00', '#0000FF'])"), ["#FF0000", "#00FF00", "#0000FF"], "three at most")

    def test_looks(self):
        ls = node("T.looks('nfl', {team: 'phi', name: 'Philadelphia Eagles', colors: ['#004C54', '#A5ACAF']})")
        self.assertEqual([l["key"] for l in ls], ["team_nfl_phi", "team_nfl_phi_chase"], "the game-day key: never two")
        self.assertEqual([l["def"]["custom_mode"] for l in ls], [0, 1])
        self.assertEqual(ls[0]["def"]["label"], "Philadelphia Eagles colors")
        self.assertEqual({l["def"]["folder"] for l in ls}, {"Teams"})
        odd = node("T.looks('cfb', {team: '2509', name: 'Texas A&M Aggies', colors: []})")
        self.assertEqual(odd[0]["key"], "team_cfb_2509")
        self.assertEqual(odd[1]["def"]["colors"], ["#FFFFFF"])

    def test_every_look_is_a_valid_pattern(self):
        from eaveluxos.schedule import Effect
        for l in node("T.looks('nba', {team: 'bos', name: 'Boston Celtics', colors: ['#007A33', '#BA9653']})"):
            Effect.from_config(l["key"], l["def"])           # raises if not


ESPN = json.dumps({"sports": [{"leagues": [{"teams": [
    {"team": {"id": "21", "abbreviation": "PHI", "displayName": "Philadelphia Eagles", "color": "004c54", "alternateColor": "a5acaf"}},
    {"team": {"id": "6", "abbreviation": "DAL", "displayName": "Dallas Cowboys", "color": "002a5c", "alternateColor": "b0b7bc"}},
    {"team": {"id": "13", "abbreviation": "LV", "displayName": "Las Vegas Raiders", "color": "000000", "alternateColor": "a5acaf"}}]}]}]}).encode()

try:
    from playwright.sync_api import sync_playwright
except ImportError:            # pragma: no cover
    sync_playwright = None
from tests.test_local43 import ServerBase   # noqa: E402
SHOT = None


@unittest.skipIf(sync_playwright is None, "Playwright isn't installed")
class Page(ServerBase):
    def test_find_try_and_add(self):
        from eaveluxos import gameday
        from eaveluxos.server import make_server
        p = mock.patch.object(gameday, "_fetch", lambda url: ESPN)
        p.start()
        self.addCleanup(p.stop)
        srv = make_server(self.app, "127.0.0.1", 0)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        try:
            pw = sync_playwright().start()
            br = pw.chromium.launch()
        except Exception as e:
            self.skipTest(f"Chromium can't start: {e}")
        self.addCleanup(pw.stop)
        self.addCleanup(br.close)
        errs = []
        pg = br.new_page(viewport={"width": 1100, "height": 900})
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(f"http://localhost:{srv.server_address[1]}/#patterns")
        pg.click('[data-ptab="teams"]')
        pg.wait_for_selector("#tmlist .card")
        self.assertEqual(pg.locator("#tmlist .card").count(), 3)
        pg.fill("#tmq", "eagles")
        self.assertEqual(pg.locator("#tmlist .card").count(), 1)
        n = len(self.ctl.frames())
        pg.click('[data-tmtry="phi"][data-tmi="1"]')
        pg.wait_for_selector(".toast >> text=Philadelphia Eagles chase")
        pg.click('[data-tmadd="phi"]')
        pg.wait_for_selector("#tmlist >> text=In your patterns")
        effs = self.app.store.settings["effects"]
        self.assertEqual((effs["team_nfl_phi"]["custom_mode"], effs["team_nfl_phi_chase"]["custom_mode"]), (0, 1))
        self.assertEqual(effs["team_nfl_phi"]["colors"], ["#004C54", "#A5ACAF"])
        pg.fill("#tmq", "raiders")
        raiders = pg.locator("#tmlist .card").first.inner_html()
        self.assertNotIn("#000000", raiders.upper(), "no black on the lights")
        if SHOT:
            pg.fill("#tmq", "")
            pg.screenshot(path=SHOT)
        self.assertEqual(errs, [])
