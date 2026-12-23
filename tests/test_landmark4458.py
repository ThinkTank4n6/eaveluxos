# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""4.45.8 (GitHub issue #4): "the button only says 'bulb 1' and I can't
figure out how to drop a pin". A landmark's bulb could only come from the
bulb finder, and nothing said so. It has its own Bulb box now."""
import threading
import time
import unittest

from tests.test_local43 import ServerBase

try:
    from playwright.sync_api import sync_playwright
except ImportError:            # pragma: no cover
    sync_playwright = None


@unittest.skipIf(sync_playwright is None, "Playwright isn't installed")
class Landmarks(ServerBase):
    def test_a_landmark_at_a_typed_bulb(self):
        from eaveluxos.server import make_server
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
        errors = []

        def until(cond, what):
            for _ in range(400):
                if cond():
                    return
                time.sleep(0.05)
            self.fail(f"never: {what}")
        marks = lambda: [(l["name"], l["bulb"]) for l in (self.app.store.settings.get("map") or {}).get("landmarks") or []]
        pg = br.new_page(viewport={"width": 1300, "height": 900})
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.goto(f"http://localhost:{srv.server_address[1]}/#map")
        pg.wait_for_selector("#fgo")
        if "closed" in (pg.get_attribute('[data-fold="landmarks"]', "class") or ""):
            pg.click('[data-fold="landmarks"] .foldbar')
        pg.wait_for_selector("#lmbulb")
        box = pg.inner_text('[data-fold="landmarks"]')
        self.assertIn("Save landmark", box)
        self.assertIn("follows the bulb finder", box)
        self.assertIn("make a zone", box)
        self.assertEqual(pg.input_value("#lmbulb"), "1")
        # the reporter's case: the finder on bulb 1, the top left at bulb 92
        pg.fill("#lmname", "Top left")
        pg.fill("#lmbulb", "92")
        pg.click("[data-savelm]")
        until(lambda: marks() == [("Top left", 92)], "saved at the typed bulb")
        self.assertEqual(pg.input_value("#fgo"), "1", "the finder wasn't moved")
        # 4.45.21: the page draws the list again once the save is answered,
        # which empties the name box. This test typed "40" before that about
        # one run in twenty, the redraw put "1" back, and it then waited for
        # a 40 that never came (it failed 4 of 70 runs on 4.45.20 too).
        until(lambda: pg.input_value("#lmname") == "", "the page drew the saved landmark")
        # it follows the finder until one is typed
        pg.fill("#fgo", "40")
        pg.dispatch_event("#fgo", "change")
        until(lambda: pg.input_value("#lmbulb") == "40", "follows Go to bulb")
        pg.fill("#lmname", "Garage start")
        pg.click("[data-savelm]")
        until(lambda: ("Garage start", 40) in marks(), "saved at the finder's bulb")
        until(lambda: pg.input_value("#lmname") == "", "the page drew it")
        # not a bulb: refused, nothing saved
        for bad in ("0", "99999", "2.5", ""):
            pg.fill("#lmname", "Nowhere")
            pg.fill("#lmbulb", bad)
            pg.click("[data-savelm]")
            time.sleep(0.25)
        self.assertEqual(len(marks()), 2)
        self.assertEqual(errors, [])

    def test_repro(self):
        import subprocess, sys
        from pathlib import Path
        repro = str(Path(__file__).with_name("repro_min_landmark_bulb.py"))
        run = lambda *a: subprocess.run([sys.executable, repro, *a], capture_output=True, text=True, timeout=60).stdout
        self.assertTrue(run().startswith("BUG"))
        self.assertTrue(run("--fixed").startswith("OK"))


if __name__ == "__main__":
    unittest.main()
