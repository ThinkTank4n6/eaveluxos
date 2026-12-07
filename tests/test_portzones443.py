# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""4.43: Make a zone for each port (House › Zones), and a controller that cuts
its pattern list short (Len, Dec 5: "54 patterns said, room for 49")."""
import copy
import json
import shutil
import subprocess
import threading
import time
import unittest
from pathlib import Path

from eaveluxos import lanlink, localmode
from tests.test_multi45 import DECK, FRONT, TwoBase

try:
    from playwright.sync_api import sync_playwright
except ImportError:            # pragma: no cover
    sync_playwright = None

ROOT = Path(__file__).resolve().parent.parent
MIX = ROOT / "eaveluxos" / "static" / "zonemix.js"


def port_zones(**kw):
    js = f"const Z = require({json.dumps(str(MIX))}); console.log(JSON.stringify(Z.portZones({json.dumps(kw)})));"
    return json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, encoding="utf-8",
                                     check=True).stdout)


def ports(*rows):
    return [{"id": i, "start": s, "end": e, "unused": u, "set_here": False} for i, (s, e, u) in enumerate(rows)]


HOUSE = {"id": "h", "name": "House", "ports": ports((1, 150, False), (151, 260, False), (261, 420, False), (1, 600, True))}


@unittest.skipUnless(shutil.which("node"), "Node.js isn't installed")
class PortZones(unittest.TestCase):
    def test_one_controller_gets_port_1_2_3(self):
        r = port_zones(devices=[HOUSE])
        self.assertEqual(r["add"], [{"name": "Port 1", "start": 1, "end": 150}, {"name": "Port 2", "start": 151, "end": 260},
                                    {"name": "Port 3", "start": 261, "end": 420}], "the house's zones: no controller")
        self.assertEqual([s["port"] for s in r["skipped"]], [4])
        self.assertIn("is marked Not connected", r["skipped"][0]["why"])
        self.assertEqual(r["skipped"][0]["kind"], "empty")

    def test_a_port_that_was_never_set_up_is_left_out(self):
        d = {"id": "h", "name": "House", "ports": ports((1, 120, False), (1, 600, False), (1, 600, False), (1, 600, False))}
        r = port_zones(devices=[d])
        self.assertEqual([z["name"] for z in r["add"]], ["Port 1"])
        self.assertTrue(all("1–600" in s["why"] for s in r["skipped"]), r["skipped"])
        # one the owner said is really connected (set_here) counts
        d["ports"][1]["set_here"] = True
        self.assertEqual([z["name"] for z in port_zones(devices=[d])["add"]], ["Port 1", "Port 2"])

    def test_nothing_already_there_is_doubled_or_replaced(self):
        zones = [{"name": "port 1", "start": 1, "end": 150}, {"name": "Garage roof", "start": 151, "end": 260}]
        r = port_zones(devices=[HOUSE], zones=zones)
        self.assertEqual([z["name"] for z in r["add"]], ["Port 3"])
        why = " | ".join(s["why"] for s in r["skipped"])
        self.assertIn("Port 1 already has a zone", why)
        self.assertIn("same bulbs as “Garage roof”", why)
        # the same name with other bulbs: left alone and said
        r = port_zones(devices=[HOUSE], zones=[{"name": "Port 2", "start": 5, "end": 9}])
        self.assertNotIn("Port 2", [z["name"] for z in r["add"]])
        self.assertIn("already a zone named “Port 2” (bulbs 5–9)", " ".join(s["why"] for s in r["skipped"]))

    def test_mirrored_ports_give_one_zone(self):
        d = {"id": "h", "name": "House", "ports": ports((1, 83, False), (84, 138, False), (84, 138, False))}
        r = port_zones(devices=[d])
        self.assertEqual([z["name"] for z in r["add"]], ["Port 1", "Port 2"])
        self.assertIn("same bulbs as “Port 2”", r["skipped"][0]["why"])

    def test_two_controllers_each_get_their_own(self):
        deck = {"id": "d", "name": "Deck", "ports": ports((1, 83, False), (84, 138, False))}
        r = port_zones(devices=[HOUSE, deck], owned=True)
        self.assertEqual([(z["name"], z["device"]) for z in r["add"]],
                         [("Port 1", "h"), ("Port 2", "h"), ("Port 3", "h"), ("Port 1", "d"), ("Port 2", "d")])
        self.assertIn("on House", r["skipped"][0]["why"])
        # A house-wide zone with a port's bulbs doesn't stop a controller's own
        r = port_zones(devices=[deck], owned=True, zones=[{"name": "Roof", "start": 1, "end": 83}])
        self.assertEqual([z["name"] for z in r["add"]], ["Port 1", "Port 2"])

    def test_odd_ports_are_left_out_not_trusted(self):
        d = {"id": "h", "ports": [{"id": 0, "start": 0, "end": 0}, {"id": 1, "start": 50, "end": 40},
                                  {"id": 2, "start": 1, "end": 20000}, {"id": 7, "start": 1, "end": 5}, {"start": 1, "end": 5}]}
        r = port_zones(devices=[d])
        self.assertEqual(r["add"], [])
        self.assertEqual(sorted(s["port"] for s in r["skipped"]), [1, 2, 3])

    def test_what_it_makes_passes_the_servers_checks(self):
        from eaveluxos.server import App
        deck = {"id": DECK, "name": "Deck", "ports": ports((1, 83, False), (84, 138, False), (100, 138, False))}
        front = {"id": FRONT, "name": "Front", "ports": ports((1, 120, False))}
        r = port_zones(devices=[deck, front], owned=True)
        App._validate_map({"zones": r["add"]})


def short_answer(n_said=54, room=49):
    """A checked answer, as Len's controller sends it: its count says n_said
    patterns, its bytes hold room of them."""
    recs = [lanlink.pattern_record(i + 1, f"P{i + 1}", 2, 100, 255, [(5, (255, 0, 0), True)]) for i in range(room)]
    body = lanlink.state_payload([(1, 150), (151, 260), (261, 420), (0, 0)], recs, tail=b"")
    d = bytearray(body)
    d[3 + 22] = n_said                        # the count byte, after the 3-byte sub and length
    return bytes(d)


class CutShort(unittest.TestCase):
    def test_a_short_list_is_its_own_error_with_ports_and_names(self):
        with self.assertRaises(lanlink.ShortList) as cm:
            lanlink.read_state(short_answer())
        e = cm.exception
        self.assertIsInstance(e, lanlink.LinkError, "callers that catch LinkError still do")
        self.assertEqual((e.said, e.room), (54, 49))
        self.assertEqual([(p["start"], p["end"]) for p in e.ports[:3]], [(1, 150), (151, 260), (261, 420)])
        self.assertEqual(e.names[:2], ["P1", "P2"])
        self.assertEqual(len(e.names), 49)
        self.assertIn("54 patterns said, room for 49", str(e))

    def test_the_advice_doesnt_blame_the_trimlight_app(self):
        e = lanlink.ShortList(54, 49)
        self.assertNotIn("close it fully", localmode.advice(e))
        self.assertNotIn("Delete saved patterns", localmode.advice(e), "4.43.1: it's always 5 short (Len)")
        self.assertIn("deleting patterns doesn't help", localmode.advice(e))
        self.assertNotIn("5 fewer", localmode.advice(e), "4.43.3: that was the 32-byte records, now read")
        self.assertIn("lan-unread", localmode.advice(e))
        self.assertIn("Pattern Library", localmode.advice(e))
        self.assertEqual(localmode.advice(lanlink.LinkError("no answer")), localmode.ONE_AT_A_TIME)

    def _local(self, answers):
        loc = localmode.Local("127.0.0.1", now=lambda: None, backup=lambda d: None)
        opened = []

        class Link:
            def state(self, now):
                a = answers.pop(0)
                if isinstance(a, Exception):
                    raise a
                return a
        loc._open = lambda: opened.append(1) or Link()
        loc._close = lambda link: None
        return loc, opened

    def test_read_asks_once_more_and_carries_what_came(self):
        cut = lambda: lanlink.ShortList(54, 49, [{"port": 1, "start": 1, "end": 150}], ["P1"])
        loc, opened = self._local([cut(), cut()])
        with self.assertRaises(localmode.LocalError) as cm:
            loc.read()
        self.assertEqual(len(opened), 2, "asked again on a fresh connection, as for any failed read")
        self.assertIsNotNone(cm.exception.cut)
        self.assertEqual(cm.exception.cut.said, 54)
        self.assertIn("isn't laid out like any seen so far", str(cm.exception))
        self.assertIsNone(localmode.LocalError("x").cut)

    def test_review_1_a_list_cut_short_once_is_read_the_second_time(self):
        loc, opened = self._local([lanlink.ShortList(54, 49), {"patterns": []}])
        self.assertEqual(loc.read(), {"patterns": []})
        r = subprocess.run([__import__("sys").executable, str(ROOT / "tests" / "repro_min_cut_short_no_retry.py"),
                            "--fixed"], capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertIn("OK:", r.stdout)

    def test_start_says_what_came_too(self):
        loc, _ = self._local([])

        class Link:
            def state(self, now):
                raise lanlink.ShortList(54, 49)
        with self.assertRaises(localmode.LocalError) as cm:
            loc._start(Link())
        self.assertIsNotNone(cm.exception.cut)
        self.assertIn("so nothing was changed", str(cm.exception))


class Identify(TwoBase):
    def test_find_and_match_still_tells_it_apart(self):
        cut = lanlink.ShortList(54, 49, [{"port": 1, "start": 1, "end": 120}] +
                                      [{"port": i, "start": 1, "end": 600} for i in (2, 3, 4)], ["NEW YEAR", "EASTER"])

        def read(self_):
            raise localmode.LocalError("Couldn't read the controller: cut short.", cut=cut)
        orig = localmode.Local.read
        localmode.Local.read = read
        self.addCleanup(setattr, localmode.Local, "read", orig)
        got = self.app.local_identify("127.0.0.2")
        self.assertEqual(got["count"], 54)
        self.assertEqual(got["patterns"], ["NEW YEAR", "EASTER"])
        self.assertEqual(got["cut_short"], {"said": 54, "room": 49})
        self.assertEqual(got["ports"][0], {"port": 1, "start": 1, "end": 120})


@unittest.skipIf(sync_playwright is None, "Playwright isn't installed")
class Browser(TwoBase):
    def test_make_a_zone_for_each_port(self):
        from eaveluxos.server import make_server
        srv = make_server(self.app, "127.0.0.1", 0)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        base = f"http://localhost:{srv.server_address[1]}/"
        try:
            pw = sync_playwright().start()
            br = pw.chromium.launch()
        except Exception as e:
            self.skipTest(f"Chromium can't start: {e}")
        self.addCleanup(pw.stop)
        self.addCleanup(br.close)
        errors = []

        def until(cond, what):
            for _ in range(400):
                if cond():
                    return
                time.sleep(0.05)
            self.fail(f"never: {what}")
        zones = lambda: (self.app.store.settings.get("map") or {}).get("zones") or []
        pg = br.new_page(viewport={"width": 1300, "height": 900})
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.goto(base + "#map")
        pg.wait_for_selector("#hdev")
        if "closed" in (pg.get_attribute('[data-fold="zones"]', "class") or ""):
            pg.click('[data-fold="zones"] .foldbar')
        # Every controller: the Deck's three ports and the Front's one
        pg.click("[data-portzones]")
        pg.wait_for_selector("#dlg[open]")
        txt = pg.inner_text("#dlg")
        self.assertIn("Add 4 zones?", txt)
        self.assertIn("Port 3 on", txt)
        self.assertIn("4 ports have no bulbs and no zone.", txt, "the Deck's port 4 and the Front's 2-4, counted")
        self.assertNotIn("Left out:", txt)
        self.assertIn("Combine patterns by zone", txt)
        pg.click("#dlg button[value=yes]")
        until(lambda: len(zones()) == 4, "four zones saved")
        self.assertEqual(sorted((z["name"], z["device"]) for z in zones()),
                         sorted([("Port 1", DECK), ("Port 2", DECK), ("Port 3", DECK), ("Port 1", FRONT)]))
        # Again: nothing new, and it says so
        pg.click("[data-portzones]")
        pg.wait_for_selector("#dlg[open]")
        self.assertIn("No new zones", pg.inner_text("#dlg"))
        pg.click("#dlg button[value=yes]")
        self.assertEqual(len(zones()), 4)
        # Cancel adds nothing
        s = copy.deepcopy(self.app.store.settings)
        s["map"]["zones"] = []
        self.app.save_settings(s)
        pg.reload()
        pg.wait_for_selector("[data-portzones]")
        pg.click("[data-portzones]")
        pg.wait_for_selector("#dlg[open]")
        pg.click("#dlg button[value=no]")
        time.sleep(0.4)
        self.assertEqual(zones(), [])
        self.assertEqual(errors, [])


if __name__ == "__main__":
    unittest.main()
