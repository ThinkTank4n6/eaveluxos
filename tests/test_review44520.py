# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""4.45.20: the second program's own "4.45.19", read beside this code.
What held and was taken, most serious first:

 1. A box ticked and unticked quickly was saved ticked.
 2. A button pressed during a fade being tried was written over when the fade ended.
 3. With two controllers, a button pressed while the first was sent to
    waited for the rest of the order it had replaced.
 4. The read-back of several controllers held a button press until all were read.
 5. A list of controllers kept from another Trimlight account was used
    when the cloud was down; one arriving after the keys changed was kept.
 6. A Studio show's next step could land on top of a button pressed a moment before.
 7. Home's open panels snapped shut at every refresh; an answer for one
    night could be drawn over a later pick."""
import copy
import json
import os
import subprocess
import sys
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from eaveluxos import controller as C
from eaveluxos.api import TrimlightError
from eaveluxos.commandgate import BUTTON, HOUSEKEEPING, CommandGate
from eaveluxos.server import make_server
from tests.test_local43 import ServerBase
from tests.test_review44519 import wait_for

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

HERE = Path(__file__).resolve().parent


class Scheduler(ServerBase):
    def setUp(self):
        super().setUp()
        self.c = self.app.ctrl
        self.c.tick(maintenance=False)
        with self.c.lock:
            self.c.next_try, self.c.fail_count = 0.0, 0
        self.key = next(k for k, e in self.c.cfg.effects.items() if e.kind == "custom")

    def test_2_a_button_pressed_during_a_fade_being_tried_wins(self):
        c = self.c
        c.lan = mock.Mock()

        presses = []

        def fade(dev, old, new, seconds):
            before = c.change_gen                # Off is pressed while it fades (from the page: another thread,
            t = threading.Thread(target=c.manual, args=(False,), daemon=True)      # which then waits its turn)
            t.start()
            presses.append(t)
            wait_for(lambda: c.change_gen != before, "Off pressed")
        with mock.patch.object(c, "_fade", side_effect=fade), mock.patch.object(c, "_apply", return_value=False):
            got = c.try_fade(self.key, 2)
            for t in presses:
                t.join(5)
        self.assertEqual(got, {"ok": False, "superseded": True})
        self.assertEqual((c.override["on"], c.override["effect"]), (False, None), "Off stands")

    def test_2_with_nothing_pressed_it_shows_the_pattern(self):
        c = self.c
        c.lan = mock.Mock()
        with mock.patch.object(c, "_fade"), mock.patch.object(c, "_apply", return_value=True):
            self.assertEqual(c.try_fade(self.key, 2), {"ok": True})
        self.assertEqual((c.override["on"], c.override["effect"]), (True, self.key))

    def test_6_only_if_nothing_newer_was_asked(self):
        c = self.c
        with mock.patch.object(c, "_apply", return_value=True):
            wish = c.manual(True, self.key)
            self.assertEqual(wish, c.change_gen)
            self.assertIsNone(c.manual(False, unless_newer_than=wish - 1), "something was asked since: not done")
            self.assertTrue(c.override["on"])
            again = c.manual(False, unless_newer_than=wish)
            self.assertEqual(again, c.change_gen)
            self.assertFalse(c.override["on"])
        src = (HERE.parent / "eaveluxos" / "controller.py").read_text(encoding="utf-8")
        self.assertIn("mine = self.manual(True, obj=e, expires_min=10, unless_newer_than=mine)", src)

    def test_3_between_controllers_an_older_order_stops(self):
        c = self.c
        c.devices = [{"deviceId": "a", "name": "A"}, {"deviceId": "b", "name": "B"}, {"deviceId": "c", "name": "C"}]
        sent = []

        def switch(dev, state):
            sent.append(dev)
            if sent == ["a"]:
                with c.lock:
                    c._kick()                    # a button is pressed while the first is sent to
        with c.lock:
            c._invalidate()
            c.override = {"on": False, "effect": None, "obj": None, "since": c.cfg.loc.now(), "expires": None}
        with mock.patch.object(c, "_switch", side_effect=switch), mock.patch.object(c, "_ensure_devices"):
            c.tick(maintenance=False)
            self.assertEqual(sent, ["a"], "the rest of the older order isn't sent")
            self.assertEqual((c.applied_key, c.applied_parts, c.fail_count, c.next_try), (None, {}, 0, 0.0))
            c.tick(maintenance=False)
        self.assertEqual(sent, ["a", "a", "b", "c"], "the newer one goes to them all")
        self.assertIsNotNone(c.applied_key)

    def test_3_one_controller_is_never_stopped_part_way(self):
        c = self.c
        c.devices = [{"deviceId": "a", "name": "A"}]
        with c.lock:
            wish = (c.apply_gen, c.change_gen - 5)
        with mock.patch.object(c, "_switch") as sw, mock.patch.object(c, "_ensure_devices"):
            c._apply(False, None, wish=wish)
        self.assertEqual(sw.call_count, 1)

    def test_4_the_read_back_gives_way_between_controllers(self):
        c = self.c
        c.devices = [{"deviceId": "a", "name": "A"}, {"deviceId": "b", "name": "B"}]
        read = []

        def get(dev, now):
            read.append(dev)
            return {"deviceId": dev, "switchState": 0, "connectivity": 1}
        with mock.patch.object(c.api, "get_device", side_effect=get), \
                mock.patch.object(c.apply_lock, "button_waiting", return_value=True):
            with self.assertRaises(C.Yield):
                c._read_devices()
            self.assertEqual(read, ["a"])
            with c.lock:
                c.last_verify, t = 0.0, c._target(commit=False)
            with mock.patch.object(c, "_safety_step"):
                c._maintenance(t)
            self.assertEqual(c.last_verify, 0.0, "not read: due again on the next pass")
        g = CommandGate()
        g.acquire()
        self.assertFalse(g.button_waiting())
        for rank, want in ((HOUSEKEEPING, False), (BUTTON, True)):
            t = threading.Thread(target=lambda r=rank: (g.acquire(rank=r), g.release()), daemon=True)
            t.start()
            wait_for(lambda: g.waiting() >= 1)
            if rank == BUTTON:
                wait_for(lambda: g.button_waiting())
            self.assertEqual(g.button_waiting(), want)
        g.release()

    def cache(self):
        return Path(self.c._devices_cache())

    def test_5_a_list_from_another_account_isnt_used_offline(self):
        c = self.c
        c.lan = mock.Mock()
        c.devices = []
        c._ensure_devices()                      # listed: kept with its account
        kept = json.loads(self.cache().read_text(encoding="utf-8"))
        self.assertTrue(kept and all(len(d.get("account", "")) == 16 for d in kept))
        self.assertNotIn(self.F.CID, self.cache().read_text(encoding="utf-8"), "not the key itself")
        down = mock.patch.object(c.api, "list_devices", side_effect=TrimlightError("Network error calling /v1/x: timed out"))
        c.devices = []
        with down, self.assertLogs("eaveluxos", "WARNING"):
            c._ensure_devices()                  # the same account, the cloud down: used
        self.assertEqual([d["deviceId"] for d in c.devices], [d["deviceId"] for d in kept])
        self.cache().write_text(json.dumps([{**d, "account": "0" * 16} for d in kept]), encoding="utf-8")
        c.devices = []
        with down, self.assertRaises(TrimlightError):
            c._ensure_devices()                  # another account's: not used
        self.assertEqual(c.devices, [])
        self.cache().write_text(json.dumps([{k: v for k, v in d.items() if k != "account"} for d in kept]), encoding="utf-8")
        c._cache_noted = False
        with down, self.assertLogs("eaveluxos", "WARNING"):
            c._ensure_devices()                  # one kept by an earlier version: used as before
        self.assertEqual(len(c.devices), len(kept))

    def test_5_a_list_that_arrives_after_the_keys_changed_is_dropped(self):
        c = self.c
        c.devices = []
        old = c.api

        def listed():
            c.api = mock.Mock()                  # the keys are changed while the list is on its way
            return [{"deviceId": "theirs", "name": "Not ours"}]
        with mock.patch.object(old, "list_devices", side_effect=listed):
            with self.assertRaises(TrimlightError) as e:
                c._ensure_devices()
        self.assertIn("listing them again", str(e.exception))
        self.assertEqual(c.devices, [])


class Screens(unittest.TestCase):
    JS = (HERE.parent / "eaveluxos" / "static" / "app.js").read_text(encoding="utf-8")

    def test_1_the_standalone_repro(self):
        run = lambda *a: subprocess.run([sys.executable, str(HERE / "repro_min_quick_reversal.py"), *a],
                                        capture_output=True, text=True, timeout=60).stdout
        self.assertIn("BUG:", run())
        self.assertIn("OK:", run("--fixed"))

    def test_7_in_the_source(self):
        self.assertIn("S.homeOpen = $$('details', m).map(x => x.open);", self.JS)
        self.assertIn("if (asked !== winPanel.asked) return;", self.JS)
        self.assertIn("S.settings = Merge.apply(clone(S.settings), changes);", self.JS)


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
        self.base = f"http://localhost:{self.srv.server_address[1]}"

    SAVE = """async ([first, second, wait]) => {
        const set = v => { const n = clone(S.settings); n.security = { ...(n.security || {}), minutes: v }; return saveSettings(n, 'x'); };
        const a = set(first);
        if (wait) await new Promise(r => setTimeout(r, wait));
        const b = set(second);
        await Promise.allSettled([a, b]);
        return [S.settings.security.minutes, S.settings._rev, SAVEQ.confirmed === null, SAVEQ.pending === null];
    }"""

    def test_1_a_quick_change_and_back_is_saved_as_shown(self):
        pg = self.pg
        pg.goto(self.base + "/#home")
        pg.wait_for_selector(".hero h1", timeout=20000)
        was = (self.app.store.settings.get("security") or {}).get("minutes", 5)
        other = 9 if was != 9 else 8
        # both within the short wait that gathers changes
        got = pg.evaluate(self.SAVE, [other, was, 0])
        self.assertEqual(self.app.store.settings["security"]["minutes"], was, "back to what it was, as the page shows")
        self.assertEqual((got[0], got[2], got[3]), (was, True, True))
        # the second while the first is on its way
        slow = {"n": 0}

        def hold(route):
            slow["n"] += 1
            if slow["n"] == 1 and route.request.method == "POST":
                time.sleep(0.6)
            route.continue_()
        pg.route("**/api/settings", hold)
        got = pg.evaluate(self.SAVE, [other, was, 300])
        self.assertEqual(self.app.store.settings["security"]["minutes"], was)
        self.assertEqual(got[0], was)
        self.assertEqual(got[1], self.app.store.settings["_rev"], "the page holds the revision the app computer does")
        pg.unroute("**/api/settings")
        # two different things, one after the other: both count (as since 4.0.1)
        got = pg.evaluate("""async () => {
            const n1 = clone(S.settings); n1.security = { ...(n1.security || {}), minutes: 7 };
            const a = saveSettings(n1, 'x');
            const n2 = clone(S.settings); n2.lan = { ...(n2.lan || {}), timer_on_quit: true };
            await Promise.all([a, saveSettings(n2, 'x')]);
            return [S.settings.security.minutes, S.settings.lan.timer_on_quit];
        }""")
        self.assertEqual(got, [7, True])
        s = self.app.store.settings
        self.assertEqual((s["security"]["minutes"], s["lan"]["timer_on_quit"]), (7, True))
        self.assertEqual(self.errs, [])

    def test_1_a_save_thats_refused_leaves_the_page_on_what_is_saved(self):
        pg = self.pg
        pg.goto(self.base + "/#home")
        pg.wait_for_selector(".hero h1", timeout=20000)
        rev = self.app.store.settings["_rev"]
        got = pg.evaluate("""async () => {
            const n = clone(S.settings); n.quick = 'not a list';
            let said = null;
            try { await saveSettings(n, 'x'); } catch (e) { said = e.message; }
            return [said, S.settings.quick === 'not a list', S.settings._rev, SAVEQ.confirmed === null];
        }""")
        self.assertIn("Quick", got[0])
        self.assertEqual(got[1:], [False, rev, True])
        self.assertEqual(self.app.store.settings["_rev"], rev)

    def test_7_homes_open_panels_stay_open(self):
        pg = self.pg
        pg.goto(self.base + "/#home")
        pg.wait_for_selector(".hero h1", timeout=20000)
        n = pg.locator("#main details").count()
        self.assertGreaterEqual(n, 1)
        pg.evaluate("() => { const d = [...document.querySelectorAll('#main details')].pop(); d.querySelector('summary').click(); }")
        pg.wait_for_function("() => [...document.querySelectorAll('#main details')].pop().open")
        pg.click("#quick [data-q=off]")
        wait_for(lambda: self.app.ctrl.override is not None and self.app.ctrl.override["on"] is False, "Off sent", 20)
        pg.wait_for_timeout(600)
        opened = pg.evaluate("() => [...document.querySelectorAll('#main details')].map(d => d.open)")
        self.assertEqual(len(opened), n)
        self.assertTrue(opened[-1], "still open after the page drew itself again")
        self.assertEqual(self.errs, [])


if __name__ == "__main__":
    unittest.main()
