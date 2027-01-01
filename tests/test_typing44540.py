# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""4.45.40: what is being typed survives a page redrawing itself (the Create
page lost a description that way, 4.45.39; a sound clip's length the same
day). And only that: a box whose typing is finished shows what was saved."""
import threading
import unittest

from eaveluxos.server import make_server
from tests import test_local43

try:
    from playwright.sync_api import sync_playwright
except ImportError:                     # pragma: no cover
    sync_playwright = None

BOX = '<input data-zz="1" value="5"><input data-zz="2" value="7"><button id="zzb">b</button>'


@unittest.skipIf(sync_playwright is None, "Playwright isn't installed")
class Typing(test_local43.ServerBase):
    def setUp(self):
        super().setUp()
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
        self.errors = []
        self.pg = br.new_page()
        self.pg.on("pageerror", lambda e: self.errors.append(str(e)))
        self.pg.goto(f"http://127.0.0.1:{srv.server_address[1]}/#home")
        self.pg.wait_for_selector("#pill")
        # a part of the page the app itself never draws into
        self.pg.evaluate("h => { const d = document.createElement('div'); d.id = 'zz'; document.body.append(d); d.innerHTML = h; }", BOX)

    def redraw(self, html=BOX):
        self.pg.evaluate("h => { document.querySelector('#zz').innerHTML = h; }", html)
        self.pg.wait_for_timeout(50)
        return self.pg.evaluate("""() => [document.querySelector('[data-zz="1"]').value,
                                          document.activeElement.getAttribute('data-zz')]""")

    def type(self, text="12"):
        self.pg.click('[data-zz="1"]')
        self.pg.keyboard.press("End")
        self.pg.keyboard.type(text)

    def test_typing_survives_a_redraw_and_goes_on(self):
        self.type()
        self.assertEqual(self.redraw(), ["512", "1"])
        self.pg.keyboard.type("3")
        self.assertEqual(self.redraw(), ["5123", "1"], "and a second redraw")
        self.assertEqual(self.errors, [])

    def test_a_page_opened_while_the_app_loads_is_drawn_once(self):
        """After 4.45.40 (the invite test, GitHub, Jan 1): a page opened while
        the app was still loading was drawn again when it had loaded, and what
        was typed and finished in between was lost."""
        pg = self.pg.context.browser.new_page()
        pg.on("pageerror", lambda e: self.errors.append(str(e)))
        pg.add_init_script("""const f = window.fetch; window.draws = 0;
            window.fetch = async (...a) => { const r = await f(...a);
              if (/api\\/settings$/.test(String(a[0].url || a[0]))) await new Promise(d => setTimeout(d, 1000)); return r; };
            new MutationObserver(ms => ms.forEach(m => m.addedNodes.forEach(n => { if (n.querySelector?.('#invbox')) window.draws++; })))
              .observe(document, { childList: true, subtree: true });""")
        pg.goto(self.pg.url)
        pg.wait_for_selector("#top:not([hidden])")
        pg.evaluate("location.hash = '#access'")
        pg.wait_for_selector("#invbox [data-invmake]", state="attached")
        pg.wait_for_timeout(1500)
        self.assertEqual(pg.evaluate("window.draws"), 1)
        self.assertEqual(self.errors, [])

    def test_not_once_it_is_finished(self):
        for how, done in (("Enter", lambda: self.pg.keyboard.press("Enter")), ("Tab", lambda: self.pg.keyboard.press("Tab")),
                          ("a tap elsewhere", lambda: self.pg.click("#zzb"))):
            with self.subTest(how=how):
                self.redraw()
                self.type()
                done()
                self.assertEqual(self.redraw()[0], "5", "the page shows what it holds")

    def test_not_when_the_pages_own_value_changed_meanwhile(self):
        self.type()
        self.assertEqual(self.redraw(BOX.replace('value="5"', 'value="9"'))[0], "9")

    def test_not_when_it_cant_be_told_which_box(self):
        self.type()
        self.assertEqual(self.redraw(BOX + '<input data-zz="1" value="5">')[0], "5")
        self.redraw()
        plain = '<input value="5">'
        self.pg.evaluate("h => { document.querySelector('#zz').innerHTML = h; }", plain)
        self.pg.click("#zz input")
        self.pg.keyboard.type("1")
        self.pg.evaluate("h => { document.querySelector('#zz').innerHTML = h; }", plain)
        self.pg.wait_for_timeout(50)
        self.assertEqual(self.pg.input_value("#zz input"), "5", "no id and no data- attribute: left alone")

    def test_never_a_password(self):
        pw = '<input type="password" data-zz="1" value=""><button id="zzb">b</button>'
        self.pg.evaluate("h => { document.querySelector('#zz').innerHTML = h; }", pw)
        self.pg.click('[data-zz="1"]')
        self.pg.keyboard.type("secret")
        self.pg.evaluate("h => { document.querySelector('#zz').innerHTML = h; }", pw)
        self.pg.wait_for_timeout(50)
        self.assertEqual(self.pg.input_value('[data-zz="1"]'), "")

    def test_a_number_box_and_a_long_text_box(self):
        for html, typed, want in (('<input type="number" data-zz="1" value="5">', "1", "51"),
                                  ('<textarea id="zzt" data-zz="1">ab</textarea>', "c\nd", "abc\nd")):
            with self.subTest(html=html):
                self.pg.evaluate("h => { document.querySelector('#zz').innerHTML = h; }", html)
                self.pg.click('[data-zz="1"]')
                self.pg.keyboard.press("Control+End")
                self.pg.keyboard.type(typed)
                self.assertEqual(self.redraw(html), [want, "1"])
        self.assertEqual(self.errors, [])


if __name__ == "__main__":
    unittest.main()
