# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""4.34.8: the usability changes from the 4.34.7 review."""
import threading
import unittest
from datetime import date

try:
    from playwright.sync_api import sync_playwright
except ImportError:          # pragma: no cover
    sync_playwright = None
from tests.test_local43 import ServerBase


class TonightsGames(ServerBase):
    def test_coming_up_lists_tonights_games(self):
        today = self.app.cfg.loc.now().date() if self.app.cfg else date.today()
        self.app._upcoming_games = lambda: {today: [{"team": "Flyers", "start": "19:30", "league": "NHL"}],
                                           date(2000, 1, 1): [{"team": "Old", "start": None}]}
        self.assertEqual(self.app.coming_up()["tonight"], [{"team": "Flyers", "start": "19:30"}])

    def test_a_failure_there_leaves_the_rest(self):
        def boom():
            raise RuntimeError("feed down")
        self.app._upcoming_games = boom
        out = self.app.coming_up()
        self.assertEqual(out["tonight"], [])
        self.assertIn("holiday", out)


@unittest.skipIf(sync_playwright is None, "Playwright isn't installed")
class Screens(ServerBase):
    def setUp(self):
        super().setUp()
        from eaveluxos.server import make_server
        srv = make_server(self.app, "127.0.0.1", 0)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        self.base = f"http://127.0.0.1:{srv.server_address[1]}/"
        try:
            self.pw = sync_playwright().start()
            self.br = self.pw.chromium.launch()
        except Exception as e:
            raise unittest.SkipTest(f"Chromium can't start: {e}")
        self.addCleanup(self.pw.stop)
        self.addCleanup(self.br.close)
        self.errs = []

    def page(self, w=1300, h=900):
        pg = self.br.new_page(viewport={"width": w, "height": h})
        pg.on("pageerror", lambda e: self.errs.append(str(e)))
        return pg

    def until(self, pg, js, secs=15):
        """Polls (the page's CSP refuses wait_for_function's string)."""
        import time
        end = time.time() + secs
        while time.time() < end:
            if pg.evaluate(js):
                return
            pg.wait_for_timeout(200)
        self.fail("timed out: " + js)

    def test_pattern_cards_put_folder_share_delete_under_more(self):
        pg = self.page()
        pg.goto(self.base + "#patterns")
        pg.wait_for_selector("details.more")
        card = pg.locator(".card").first
        self.assertFalse(card.locator("[data-del]").is_visible())
        card.locator("details.more summary").click()
        self.assertTrue(card.locator("[data-del]").is_visible())
        pg.locator("main h2").first.click()               # a click elsewhere closes it
        self.assertEqual(pg.evaluate("document.querySelectorAll('details.more[open]').length"), 0)
        card.locator("details.more summary").click()
        pg.keyboard.press("Escape")
        self.assertEqual(pg.evaluate("document.querySelectorAll('details.more[open]').length"), 0)
        self.assertEqual(self.errs, [])

    def test_month_view_names_a_rule_once_per_run(self):
        pg = self.page()
        pg.goto(self.base + "#schedule")
        pg.evaluate("localStorage.setItem('fold:upcoming','1')")
        pg.reload()
        pg.wait_for_selector("#upcbox button:has-text('Month')")
        pg.click("#upcbox button:has-text('Month')")
        pg.wait_for_selector(".calday .bar")
        bars = pg.evaluate("[...document.querySelectorAll('.calday')].map(d => [...d.querySelectorAll('.bar')].map(b => b.textContent))")
        named = [b for day in bars for b in day if b]
        self.assertTrue(named, "a run is named")
        # (counted for each rule: on Jan 1 Christmas season's last day is there as well)
        self.assertLessEqual(max(map(named.count, named)), 6, "at most once a week row for one rule")
        self.assertEqual(self.errs, [])

    def test_who_wins_tonight_has_a_summary(self):
        pg = self.page()
        pg.goto(self.base + "#schedule")
        self.until(pg, "document.querySelector('[data-sum=whowins]')?.textContent.length > 0")
        self.assertRegex(pg.inner_text("[data-sum=whowins]"), r"–|Lights off tonight")

    def test_setup_sections_in_groups_and_a_list_on_a_phone(self):
        pg = self.page()
        pg.goto(self.base + "#time")
        pg.wait_for_selector("#subnav .subgrp")
        self.assertEqual(pg.locator("#subnav .sublabel").all_inner_texts(), ["THE LIGHTS", "THIS APP"])
        self.assertFalse(pg.is_visible("#subpick"))
        ph = self.page(390, 844)
        ph.goto(self.base + "#time")
        ph.wait_for_selector("#subpick")
        self.assertTrue(ph.is_visible("#subpick"))
        self.assertFalse(ph.locator("#subnav .subgrp").first.is_visible())
        ph.select_option("#subpick", "app")
        self.until(ph, "location.hash === '#app'")
        self.assertEqual(self.errs, [])

    def test_invite_says_an_administrator_is_needed_first(self):
        if self.app.store.has_users():
            self.skipTest("this fixture has accounts")
        pg = self.page()
        pg.goto(self.base + "#access")
        pg.wait_for_selector("[data-invmake]", state="attached", timeout=15000)
        self.assertTrue(pg.evaluate("document.querySelector('[data-invmake]').disabled"))
        self.assertIn("Administrator account first", pg.text_content("#invbox"))

    def test_local_mode_delete_only_after_edit_list(self):
        pg = self.page()
        pg.goto(self.base + "#local")
        pg.wait_for_selector("[data-lcedit]", timeout=15000)
        self.assertFalse(pg.locator("[data-lcdel]").first.is_visible())
        pg.click("[data-lcedit]")
        self.assertTrue(pg.locator("[data-lcdel]").first.is_visible())
        self.assertEqual(pg.inner_text("[data-lcedit]"), "Done")
        pg.click("[data-lcedit]")
        self.assertFalse(pg.locator("[data-lcdel]").first.is_visible())


if __name__ == "__main__":
    unittest.main()
