# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""4.45.21: the second program's own "4.45.20", read beside this code.
What held and was taken, most serious first:

 1. A button pressed while the app waited to ask the controller again (12
    seconds, after a request the controller ignored) sat that wait out, and
    the older order was then sent once more before the new one. The same
    wait in the read-back and in the home-network check held a press too.
 2. A screen that couldn't be opened was left blank, with nothing said.
 3. A screen still loading could finish over the screen opened after it.
 4. After signing out and in as someone else, an answer still on its way
    for the first person could be kept for the second."""
import subprocess
import sys
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from eaveluxos import api as A
from eaveluxos import controller as C
from eaveluxos import lanlink as L
from eaveluxos import localmode, newer
from eaveluxos.server import make_server
from tests.test_local43 import ServerBase

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

HERE = Path(__file__).resolve().parent


class Link:
    """A connection the controller ignores `ignored` times, then answers."""
    opened = 0
    ignored = 1

    def __init__(self, host):
        pass

    def open(self):
        type(self).opened += 1
        self.n = type(self).opened
        return self

    def ping(self):
        if self.n <= self.ignored:
            raise L.LinkError("0 bytes came")

    def close(self):
        pass


class Waits(unittest.TestCase):
    def setUp(self):
        Link.opened, Link.ignored = 0, 1
        self.cmd = localmode.Commands(lambda: True, lambda dev: "10.0.0.9", threading.Lock(), lambda: False,
                                      link_factory=Link)
        self.sent = []

    def send(self, what):
        return self.cmd._do("a", lambda link: self.sent.append(what) or True)

    def test_1_the_wait_gives_way_to_something_newer(self):
        pressed = threading.Event()
        threading.Timer(0.2, pressed.set).start()
        t0 = time.monotonic()
        with mock.patch.object(localmode, "RECONNECT_WAIT", 12):
            with self.assertRaises(newer.Newer):
                with newer.scope(pressed.is_set):
                    self.send("older")
        self.assertLess(time.monotonic() - t0, 2.0, "not the 12 seconds")
        self.assertEqual(self.sent, [], "the older order isn't sent again")
        self.assertEqual(Link.opened, 1)
        self.assertTrue(self.cmd.io.acquire(blocking=False), "the connection is free for the newer order")
        self.cmd.io.release()
        self.assertEqual(self.cmd.failed_at, {}, "given way isn't a failure: the home network is still used")
        self.assertEqual(self.cmd.trouble, {})
        self.assertIs(self.send("newer"), True)
        self.assertEqual(self.sent, ["newer"])

    def test_1_with_nothing_newer_it_waits_and_asks_again_as_before(self):
        with mock.patch.object(localmode, "RECONNECT_WAIT", 0.2):
            t0 = time.monotonic()
            with newer.scope(lambda: False):
                self.assertIs(self.send("only"), True)
            self.assertGreaterEqual(time.monotonic() - t0, 0.2)
        self.assertEqual((self.sent, Link.opened), (["only"], 2))

    def test_1_outside_a_scope_nothing_changes(self):
        """Pages, the backup timers and anything else that runs whole."""
        slept = []
        newer.wait(12, sleep=slept.append)
        self.assertEqual(slept, [12])
        newer.check()
        self.assertFalse(newer.asked())
        with mock.patch.object(localmode, "RECONNECT_WAIT", 0.05):
            self.assertIs(self.send("whole"), True)

    def test_1_one_threads_scope_isnt_anothers(self):
        seen = []
        with newer.scope(lambda: True):
            t = threading.Thread(target=lambda: seen.append(newer.asked()))
            t.start()
            t.join()
            self.assertTrue(newer.asked())
        self.assertEqual(seen, [False])
        self.assertFalse(newer.asked())

    def test_1_an_inner_scope_keeps_the_outer_one(self):
        with newer.scope(lambda: True):
            with newer.scope(lambda: False):
                self.assertTrue(newer.asked())
        with newer.scope(lambda: False):
            with newer.scope(lambda: True):
                self.assertTrue(newer.asked())
            self.assertFalse(newer.asked())

    def test_1_a_second_try_that_fails_is_still_a_failure(self):
        Link.ignored = 2
        with mock.patch.object(localmode, "RECONNECT_WAIT", 0.05), self.assertLogs("eaveluxos.localmode", "WARNING"):
            with newer.scope(lambda: False):
                self.assertIsNone(self.send("x"))
        self.assertIn("a", self.cmd.failed_at)

    def test_1_the_clouds_waits_give_way_too(self):
        api = A.TrimlightAPI("id", "secret")
        api.resync_wait = 12
        with mock.patch.object(api, "_request", return_value={}):
            t0 = time.monotonic()
            with self.assertRaises(newer.Newer), newer.scope(lambda: True):
                api.resync("a", __import__("datetime").datetime(2026, 12, 23, 18, 0))
            self.assertLess(time.monotonic() - t0, 1.0)


class Scheduler(ServerBase):
    def setUp(self):
        super().setUp()
        self.c = self.app.ctrl
        self.c.tick(maintenance=False)
        with self.c.lock:
            self.c.next_try, self.c.fail_count = 0.0, 0

    def test_1_an_order_dropped_in_a_wait_is_followed_by_the_newer_one_in_full(self):
        c = self.c
        with c.lock:
            c._invalidate()
        calls = []

        def apply(*a, **kw):
            calls.append(newer.asked())
            if len(calls) == 1:
                with c.lock:
                    c.change_gen += 1               # a button is pressed while it goes out
                newer.wait(12)                      # ...during the wait before a second try
            return True
        with mock.patch.object(c, "_apply", side_effect=apply), mock.patch.object(c, "_ensure_devices"):
            t0 = time.monotonic()
            c.tick(maintenance=False)
            self.assertLess(time.monotonic() - t0, 2.0)
            with c.lock:
                self.assertIsNone(c.applied_key, "nothing counts as shown")
                self.assertEqual((c.fail_count, c.last_error), (0, None), "and it isn't a failure")
            self.assertTrue(c.wake.is_set())
            c.tick(maintenance=False)
        self.assertEqual(calls, [False, False])
        with c.lock:
            self.assertIsNotNone(c.applied_key)

    def test_1_the_read_back_gives_way_with_one_controller(self):
        c = self.c
        c.devices = [{"deviceId": "a", "name": "A"}]
        seen = []

        def get(dev, now):
            seen.append(newer.asked())
            with c.lock:
                c.change_gen += 1
            newer.wait(12)
        with c.lock:
            c.last_verify, t = 0.0, c._target(commit=False)
        with mock.patch.object(c.api, "get_device", side_effect=get), mock.patch.object(c, "_safety_step"):
            t0 = time.monotonic()
            c._maintenance(t)
        self.assertLess(time.monotonic() - t0, 2.0)
        self.assertEqual(seen, [False])
        self.assertEqual(c.last_verify, 0.0, "not read: due again on the next pass")
        self.assertTrue(c.wake.is_set())

    def test_1_the_home_network_check_lets_go_of_the_connection(self):
        c = self.c
        with c.lock:
            t = c._target(commit=False)
            wish = (c.apply_gen, c.change_gen)
            c.change_gen += 1

        class Lan:
            def switch(self, dev):
                newer.wait(12)
        c.lan = Lan()
        t0 = time.monotonic()
        with self.assertNoLogs("eaveluxos", "ERROR"):
            c._lan_watch_run(t, time.time(), wish)
        self.assertLess(time.monotonic() - t0, 2.0)

    def test_1_a_fade_dropped_for_something_newer_isnt_a_fade_that_failed(self):
        c = self.c
        c.devices = [{"deviceId": "a", "name": "A"}]

        class Lan:
            def fade(self, *a, **kw):
                raise newer.Newer()
        c.lan = Lan()
        with mock.patch("eaveluxos.transitions.frames", return_value=[{}]):
            with self.assertRaises(newer.Newer):
                c._fade("a", None, {"category": 1}, 2.0)

    def test_1_superseded_is_the_same_kind(self):
        self.assertTrue(issubclass(C.Superseded, newer.Newer))

    def test_1_the_standalone_repro(self):
        for args, want in (([], "BUG"), (["--fixed"], "OK")):
            out = subprocess.run([sys.executable, str(HERE / "repro_min_button_waits_12s.py"), *args],
                                 capture_output=True, text=True, timeout=60).stdout
            self.assertTrue(out.startswith(want), out)
            self.assertTrue(out.isascii())


@unittest.skipIf(sync_playwright is None, "Playwright isn't installed")
class Pages(ServerBase):
    def setUp(self):
        super().setUp()
        self.srv = make_server(self.app, "127.0.0.1", 0)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.addCleanup(self.srv.server_close)
        self.addCleanup(self.srv.shutdown)
        try:
            self.pw = sync_playwright().start()
            self.br = self.pw.chromium.launch()
        except Exception as e:
            self.skipTest(f"Chromium can't start: {e}")
        self.addCleanup(self.pw.stop)
        self.addCleanup(self.br.close)
        self.errs = []
        self.pg = self.br.new_page(viewport={"width": 1200, "height": 1000})
        self.pg.on("pageerror", lambda e: self.errs.append(str(e)))
        self.pg.goto(f"http://localhost:{self.srv.server_address[1]}/#home")
        self.pg.wait_for_function("() => /Quick butt/.test(document.querySelector('#main').innerText)")
        # answers asked for while __slow is set come 800 ms late; __fail makes a path fail
        self.pg.evaluate("""() => { window.__slow = false; window.__fail = null; const f = window.fetch;
            window.fetch = (u, ...a) => { const s = window.__slow;
                if (window.__fail && String(u).includes(window.__fail)) return Promise.reject(new TypeError('Failed to fetch'));
                return f(u, ...a).then(r => s ? new Promise(res => setTimeout(() => res(r), 800)) : r); }; }""")

    def main(self):
        return self.pg.evaluate("document.querySelector('#main').innerText")

    def test_3_a_screen_still_loading_doesnt_draw_over_the_next_one(self):
        pg = self.pg
        for view, heading in (("lights", "Lights"), ("time", "Date and time"), ("access", "Accounts & access"),
                              ("app", "App"), ("manual", "Manual"), ("map", "House")):
            with self.subTest(view):
                pg.evaluate("v => { window.__slow = true; go(v); window.__slow = false; go('home'); }", view)
                pg.wait_for_function("() => /Quick butt/.test(document.querySelector('#main').innerText)")
                pg.wait_for_timeout(1500)
                text = self.main()
                self.assertIn("Quick butt", text)
                self.assertFalse(text.lstrip().startswith(heading), text[:60])
                self.assertEqual(pg.evaluate("[S.view, location.hash]"), ["home", "#home"])
                self.assertEqual(self.errs, [], "the screen left behind ends quietly")

    def test_3_a_screen_redrawing_itself_after_a_command_doesnt_either(self):
        pg = self.pg
        pg.evaluate("go('time')")
        pg.wait_for_function("() => document.querySelector('#main').innerText.startsWith('Date and time')")
        # as after "Set the controllers' clock": the answer comes, then the screen draws itself again
        pg.evaluate("() => { setTimeout(() => VIEWS.time(), 300); go('home'); }")
        pg.wait_for_function("() => /Quick butt/.test(document.querySelector('#main').innerText)")
        pg.wait_for_timeout(1200)
        self.assertIn("Quick butt", self.main())
        # the screen that is showing still redraws itself, and its other names count
        pg.evaluate("go('app')")
        pg.wait_for_function("() => document.querySelector('#main').innerText.startsWith('App')")
        pg.evaluate("() => { document.querySelector('#main').innerHTML = ''; return VIEWS.settings('app'); }")
        pg.wait_for_function("() => document.querySelector('#main').innerText.startsWith('App')")
        self.assertEqual(self.errs, [])

    def test_3_nothing_draws_over_the_sign_in(self):
        pg = self.pg
        pg.evaluate("() => { window.__slow = true; go('lights'); window.__slow = false; gate(); }")
        pg.wait_for_timeout(1500)
        self.assertIn("EaveLuxOS", self.main())
        self.assertFalse(self.main().lstrip().startswith("Lights"))
        self.assertEqual(pg.evaluate("[S.view, S.timers.length]"), ["gate", 0])

    def test_2_a_screen_that_cant_be_opened_says_so(self):
        pg = self.pg
        pg.evaluate("() => { window.__fail = 'api/account'; go('access'); }")
        pg.wait_for_selector("#main [role=alert]")
        self.assertIn("This screen couldn\u2019t be opened", self.main())
        self.assertNotIn("Quick butt", self.main(), "not the screen before it, under the new tab")
        pg.evaluate("window.__fail = null")
        pg.click("#main [data-openagain]")
        pg.wait_for_function("() => document.querySelector('#main').innerText.startsWith('Accounts & access')")
        # one opened since isn't written over by the failure of the one before
        pg.evaluate("() => { window.__fail = 'api/account'; window.__slow = true; go('access'); window.__slow = false; window.__fail = null; go('home'); }")
        pg.wait_for_function("() => /Quick butt/.test(document.querySelector('#main').innerText)")
        pg.wait_for_timeout(600)
        self.assertNotIn("couldn", self.main())
        self.assertEqual(self.errs, [])

    def test_2_opening_is_only_shown_when_it_takes_a_while(self):
        pg = self.pg
        got = pg.evaluate("""async () => { window.__slow = true; go('access'); window.__slow = false;
            const el = document.querySelector('#main .opening'), at0 = getComputedStyle(el).opacity;
            await new Promise(r => setTimeout(r, 600));
            const el2 = document.querySelector('#main .opening');
            return [at0, el2 && getComputedStyle(el2).opacity]; }""")
        self.assertEqual(got, ["0", "1"])
        pg.wait_for_function("() => document.querySelector('#main').innerText.startsWith('Accounts & access')")
        self.assertIsNone(pg.query_selector("#main .opening"))

    def test_4_an_answer_for_the_sign_in_before_isnt_kept(self):
        pg = self.pg
        got = pg.evaluate("""async () => {
            window.__slow = true; const p = loadSettings(true).then(() => 'kept', e => e.message); window.__slow = false;
            S.settings = { mark: 1 }; S.devices = [1]; S.account = { a: 1 }; S.photos = new Set(); S.aiOn = true;
            newSession();                                   // signed out, and someone else in
            return [await p, S.settings.mark, S.devices, S.account, S.photos === undefined, S.aiOn === undefined]; }""")
        self.assertEqual(got, ["That was asked before you signed in or out.", 1, None, None, True, True])

    def test_4_a_late_not_signed_in_doesnt_sign_the_next_person_out(self):
        pg = self.pg
        got = pg.evaluate("""async () => {
            const f = window.fetch, was = token.get();
            window.fetch = () => new Promise(res => setTimeout(() => res(new Response('{}', { status: 401 })), 300));
            const p = api('status').then(() => 'answered', e => e.message);
            token.set('the-next-session');
            const said = await p, now = token.get();
            window.fetch = f; token.set(was);
            return [said, now]; }""")
        self.assertEqual(got, ["That was asked before you signed in or out.", "the-next-session"])

    def test_5_skip_to_the_main_content(self):
        pg = self.pg
        pg.keyboard.press("Tab")
        self.assertEqual(pg.evaluate("document.activeElement.id"), "skipmain", "the first Tab stop")
        pg.keyboard.press("Enter")
        self.assertEqual(pg.evaluate("[document.activeElement.id, location.hash]"), ["main", "#home"],
                         "the address stays on the screen")
        pg.evaluate("go('time')")
        pg.wait_for_function("() => document.querySelector('#main').innerText.startsWith('Date and time')")
        self.assertEqual(pg.evaluate("document.querySelector('#main').tabIndex"), -1, "the next screen's <main> too")

    def test_5_a_dialog_is_named_by_its_heading(self):
        pg = self.pg
        pg.evaluate("() => { confirmBox('Delete pattern?', 'x'); }")
        pg.wait_for_selector("#dlg[open]")
        self.assertEqual(pg.evaluate("document.getElementById(document.querySelector('#dlg').getAttribute('aria-labelledby')).textContent"),
                         "Delete pattern?")
        pg.keyboard.press("Escape")
        pg.evaluate("() => { dialog('<p>No heading here</p>'); }")
        self.assertIsNone(pg.evaluate("document.querySelector('#dlg').getAttribute('aria-labelledby')"))

    def test_3_in_the_source(self):
        js = (HERE.parent / "eaveluxos" / "static" / "app.js").read_text(encoding="utf-8")
        for name in ("freshMain('gate')", "freshMain('invite')", "freshMain('wizard')", "freshMain('stopped')"):
            self.assertIn(name, js)
        self.assertIn("new Proxy({}", js)


if __name__ == "__main__":
    unittest.main()
