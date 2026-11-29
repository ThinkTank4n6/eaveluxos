# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""4.30: video tutorials (one per feature, a YouTube playlist in order 00 to
49) and, after an update, a What's new note once per device, with a "Watch
how" for each change that has a video."""
import json
import re
import shutil
import subprocess
import threading
import unittest
from pathlib import Path

from eaveluxos.version import VERSION

STATIC = Path(__file__).resolve().parents[1] / "eaveluxos" / "static"


def node(expr):
    r = subprocess.run(["node", "-e", f"const T = require({json.dumps(str(STATIC / 'tutorials.js'))}); {expr}"],
                       capture_output=True, text=True, encoding="utf-8", timeout=30)
    if r.returncode:
        raise AssertionError(r.stderr)
    return json.loads(r.stdout)


@unittest.skipUnless(shutil.which("node"), "Node.js isn't installed")
class Logic(unittest.TestCase):
    def test_fifty_in_order_and_links(self):
        t = node("console.log(JSON.stringify({n: T.LIST.length, first: T.LIST[0], tail: T.LIST[46], u: T.url(46), p: T.playlistUrl()}))")
        self.assertEqual(t["n"], 53)
        self.assertEqual(t["first"], "Set up EaveLuxOS")
        self.assertEqual(t["tail"], "Away from home with Tailscale")
        self.assertEqual(t["u"], "https://www.youtube.com/watch?list=PLCBJvcrvb6B0&index=47", "positions count from 1")
        self.assertEqual(t["p"], "https://www.youtube.com/playlist?list=PLCBJvcrvb6B0")

    def test_versions_compare_as_numbers(self):
        r = node("console.log(JSON.stringify([T.cmp('4.9.0','4.10.0'), T.cmp('4.29.1','4.29.1'), T.cmp('4.30','4.29.9'), T.cmp('4.29','4.29.0')]))")
        self.assertEqual(r, [-1, 0, 1, 0])

    def test_since(self):
        r = node("console.log(JSON.stringify(['4.28.2','4.29.1',null,'4.30.0','4.31.0'].map(s => T.since(s, '4.30.0').map(n => n.v))))")
        self.assertEqual(r[0], ["4.30.0", "4.29.1", "4.29.0"], "everything after 4.28.2, newest first")
        self.assertEqual(r[1], ["4.30.0"])
        self.assertEqual(r[2], [], "a new device isn't told about updates")
        self.assertEqual(r[3], [])
        self.assertEqual(r[4], [], "a device that saw a newer one (going back a version)")

    def test_news_is_tidy(self):
        news = node("console.log(JSON.stringify(T.NEWS))")
        vs = [n["v"] for n in news]
        self.assertEqual(vs[0], VERSION.rsplit(".", 1)[0] + ".0" if VERSION.endswith(".0") else vs[0])
        self.assertEqual(vs, sorted(vs, key=lambda v: [int(x) for x in v.split(".")], reverse=True), "newest first")
        for n in news:
            for text, tut in n["items"]:
                self.assertTrue(text)
                self.assertTrue(tut is None or 0 <= tut < 53, (n, tut))
        self.assertTrue(any(n["v"] == VERSION for n in news), f"this version ({VERSION}) is in What's new")

    def test_find(self):
        r = node("console.log(JSON.stringify([T.find('tailscale').map(x => x.n), T.find('weather').map(x => x.n), T.find('').length, T.find('zzz').length, T.groupOf(31)]))")
        self.assertEqual(r[0], [46])
        self.assertEqual(r[1], [28, 29, 30])
        self.assertEqual((r[2], r[3]), (53, 0))
        self.assertEqual(r[4], "Alerts")


try:
    from playwright.sync_api import sync_playwright
except ImportError:            # pragma: no cover
    sync_playwright = None
from tests.test_local43 import ServerBase   # noqa: E402


@unittest.skipIf(sync_playwright is None, "Playwright isn't installed")
class Pages(ServerBase):
    def setUp(self):
        super().setUp()
        from eaveluxos.server import make_server
        srv = make_server(self.app, "127.0.0.1", 0)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        self.base = f"http://localhost:{srv.server_address[1]}/"
        try:
            self.pw = sync_playwright().start()
            self.br = self.pw.chromium.launch()
        except Exception as e:
            self.skipTest(f"Chromium can't start: {e}")
        self.addCleanup(self.pw.stop)
        self.addCleanup(self.br.close)
        self.errs = []

    def page(self, seen=None):
        ctx = self.br.new_context(viewport={"width": 1100, "height": 900})
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: self.errs.append(str(e)))
        if seen is not None:                    # this device last looked at `seen` (set once)
            pg.goto(self.base + "offline.html")
            pg.evaluate(f"localStorage.setItem('elx.seen', {json.dumps(seen)})")
        return pg

    def test_a_new_device_isnt_told(self):
        pg = self.page()
        pg.goto(self.base + "#home")
        pg.wait_for_selector("#top:not([hidden])")
        # (polled here: the page's own wait_for_function evaluates a string, which
        # the app's Content Security Policy refuses when it has to try again)
        for _ in range(200):
            if pg.evaluate("localStorage.getItem('elx.seen')") is not None:
                break
            pg.wait_for_timeout(50)
        self.assertEqual(pg.evaluate("localStorage.getItem('elx.seen')"), VERSION)
        self.assertTrue(pg.is_hidden("#newbar"))
        self.assertEqual(self.errs, [])

    def test_after_an_update_once(self):
        pg = self.page(seen="4.28.2")
        pg.goto(self.base + "#home")
        pg.wait_for_selector("#newbar:not([hidden])")
        self.assertIn(f"EaveLuxOS {VERSION} is installed", pg.inner_text("#newbar"))
        pg.click("[data-newshow]")
        pg.wait_for_selector("#dlg[open] >> text=Invite someone with a link")
        links = pg.eval_on_selector_all("#dlg a.btn", "as => as.map(a => [a.textContent.trim(), a.href, a.target])")
        self.assertIn(["▶ Watch how", "https://www.youtube.com/watch?list=PLCBJvcrvb6B0&index=45", "_blank"], links)
        pg.click("#dlg button.primary")
        pg.wait_for_selector("#newbar", state="hidden")
        self.assertEqual(pg.evaluate("localStorage.getItem('elx.seen')"), VERSION)
        pg.reload()
        pg.wait_for_selector("#top:not([hidden])")
        pg.wait_for_timeout(300)
        self.assertTrue(pg.is_hidden("#newbar"), "once")
        self.assertEqual(self.errs, [])

    def test_the_tutorials_page(self):
        pg = self.page(seen=VERSION)
        pg.goto(self.base + "#manual")
        pg.wait_for_selector("[data-tutorials]")
        pg.click("[data-tutorials]")
        pg.wait_for_selector("#tlist .item")
        self.assertEqual(pg.locator("#tlist .item").count(), 53)
        self.assertIn("#tutorials", pg.url)
        pg.fill("#tq", "tailscale")
        self.assertEqual(pg.locator("#tlist .item").count(), 1)
        self.assertIn("46 Away from home with Tailscale", pg.inner_text("#tlist"))
        pg.fill("#tq", "qqqq")
        self.assertTrue(pg.is_visible("#tnone"))
        pg.fill("#q", "video")
        pg.wait_for_selector("#qres >> text=Video tutorials")
        self.assertEqual(self.errs, [])
