# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""4.45.19: a second program's own 4.45.18, read beside this code. What
was taken from it, most serious first:

 1. A button pressed while a send was failing waited 30 seconds or more.
 2. A button pressed during the read-back waited behind it (now: turns in
    order, buttons first; commandgate.py).
 3. A read-back from before a change could be judged against the lights
    after it, when the same choice had come round again.
 4. A second copy of the app starting could undo a restore under way.
 5. Esc on a "Continue?" box left whatever was waiting on it waiting for good.
 6. "Who wins tonight" showed times in the phone's time zone, not the lights'.
 7. New: what a backup would replace, before it's put back.
 8. New: a report for support with the private parts left out."""
import base64
import copy
import json
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from eaveluxos import server, vault
from eaveluxos.api import TrimlightError
from eaveluxos.commandgate import BUTTON, HOUSEKEEPING, SCHEDULE, CommandGate
from eaveluxos.server import ApiError, make_server
from tests import test_roles
from tests.test_local43 import ServerBase
from tests.test_review44516 import HASH, PASS, other

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

HERE = Path(__file__).resolve().parent
JPEG = b"\xff\xd8 a photo"


def wait_for(cond, what="it", seconds=5):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if cond():
            return
        time.sleep(0.01)
    raise AssertionError(f"never: {what}")


class Gate(unittest.TestCase):
    def queue(self, gate, ranks):
        """Threads waiting with these ranks, queued in this order; the order they got their turn."""
        got, threads = [], []
        for i, rank in enumerate(ranks):
            def work(i=i, rank=rank):
                with gate.turn(rank, str(i)):
                    got.append(i)
            t = threading.Thread(target=work, daemon=True)
            t.start()
            threads.append(t)
            wait_for(lambda: gate.waiting() == i + 1, "queued")
        return got, threads

    def test_2_buttons_first_then_the_schedule_then_housekeeping(self):
        g = CommandGate()
        g.acquire(what="held")
        got, threads = self.queue(g, [HOUSEKEEPING, SCHEDULE, BUTTON, HOUSEKEEPING, BUTTON, SCHEDULE])
        g.release()
        for t in threads:
            t.join(5)
        self.assertEqual(got, [2, 4, 1, 5, 0, 3], "by rank, and first come first served within one")
        self.assertFalse(g.locked())

    def test_2_a_long_wait_goes_first_whatever_it_is(self):
        now = [0.0]
        g = CommandGate(clock=lambda: now[0], age=30)
        g.acquire()
        got, threads = self.queue(g, [HOUSEKEEPING])
        now[0] = 31.0
        got2, more = self.queue_more(g, got, [BUTTON, BUTTON])
        g.release()
        for t in threads + more:
            t.join(5)
        self.assertEqual(got[0], 0, "housekeeping that waited 30 seconds isn't starved by buttons")

    def queue_more(self, gate, got, ranks):
        threads = []
        start = gate.waiting()
        for i, rank in enumerate(ranks):
            def work(i=i, rank=rank):
                with gate.turn(rank):
                    got.append(100 + i)
            t = threading.Thread(target=work, daemon=True)
            t.start()
            threads.append(t)
            wait_for(lambda: gate.waiting() == start + i + 1, "queued")
        return got, threads

    def test_it_is_the_lock_it_replaces(self):
        g = CommandGate()
        with g:
            self.assertTrue(g.locked())
            self.assertFalse(g.acquire(blocking=False))
            t0 = time.monotonic()
            got = []
            t = threading.Thread(target=lambda: got.append(g.acquire(timeout=0.1)), daemon=True)
            t.start()
            t.join(5)
            self.assertEqual(got, [False])
            self.assertLess(time.monotonic() - t0, 3)
            with self.assertRaises(RuntimeError):
                g.acquire()                      # the plain lock hung here for good
            err = []
            t = threading.Thread(target=lambda: err.append(self.released_by_another(g)), daemon=True)
            t.start()
            t.join(5)
            self.assertEqual(err, [True])
        self.assertFalse(g.locked())
        self.assertTrue(g.acquire(blocking=False))
        g.release()
        self.assertEqual(g.waiting(), 0)

    @staticmethod
    def released_by_another(g):
        try:
            g.release()
        except RuntimeError:
            return True
        return False

    def test_an_error_inside_a_turn_gives_it_up(self):
        g = CommandGate()
        with self.assertRaises(ValueError):
            with g.turn(SCHEDULE):
                raise ValueError("x")
        self.assertFalse(g.locked())


class Scheduler(ServerBase):
    def setUp(self):
        super().setUp()
        self.c = self.app.ctrl
        self.c.tick(maintenance=False)
        with self.c.lock:
            self.c.next_try, self.c.fail_count = 0.0, 0

    def test_1_a_button_pressed_while_a_send_is_failing_doesnt_wait(self):
        c = self.c

        def fails(*a, **k):
            with c.lock:
                c._kick()                        # a button is pressed while this send is out
            raise TrimlightError("Network error calling /v1/x: timed out")
        with c.lock:
            c._invalidate()
        with mock.patch.object(c, "_apply", side_effect=fails):
            with self.assertLogs("eaveluxos", "WARNING") as logs:
                c.tick(maintenance=False)
        self.assertIn("A newer change is sent next.", logs.output[-1])
        self.assertEqual((c.next_try, c.fail_count), (0.0, 0), "no wait, and not counted against the new choice")
        self.assertIsNone(c.applied_key)

    def test_1_with_nothing_newer_it_backs_off_as_before(self):
        c = self.c
        with c.lock:
            c._invalidate()
        with mock.patch.object(c, "_apply", side_effect=TrimlightError("Network error calling /v1/x: timed out")):
            with self.assertLogs("eaveluxos", "WARNING") as logs:
                c.tick(maintenance=False)
        self.assertIn("Retrying in 30s.", logs.output[-1])
        self.assertEqual(c.fail_count, 1)
        self.assertGreater(c.next_try, time.time() + 20)

    def test_1_the_standalone_repro(self):
        run = lambda *a: subprocess.run([sys.executable, str(HERE / "repro_min_stale_failure_delay.py"), *a],
                                        capture_output=True, text=True, timeout=60).stdout
        self.assertIn("BUG:", run())
        self.assertIn("OK:", run("--fixed"))

    def test_2_the_read_back_has_its_own_turn_after_the_send(self):
        c = self.c
        seen = []
        real = c.apply_lock.turn

        def turn(rank=BUTTON, what=""):
            seen.append(rank)
            return real(rank, what)
        with mock.patch.object(c.apply_lock, "turn", turn), \
                mock.patch.object(c, "_maintenance", side_effect=lambda t: seen.append(("read-back", c.apply_lock.locked(), t.key))):
            c.tick()
            c.tick(maintenance=False)
        with c.lock:
            key = c._target(commit=False).key
        self.assertEqual(seen, [SCHEDULE, HOUSEKEEPING, ("read-back", True, key), BUTTON])

    def test_2_a_button_gets_in_before_the_read_back(self):
        c = self.c
        order = []
        sending, go = threading.Event(), threading.Event()

        def slow_send(*a, **k):
            sending.set()
            go.wait(5)
            order.append("send")
            return True
        with c.lock:
            c._invalidate()
        with mock.patch.object(c, "_apply", side_effect=slow_send), \
                mock.patch.object(c, "_maintenance", side_effect=lambda t: order.append("read-back")):
            sched = threading.Thread(target=c.tick, daemon=True)
            sched.start()
            self.assertTrue(sending.wait(5))
            button = threading.Thread(target=lambda: (c.apply_lock.acquire(rank=BUTTON), order.append("button"), c.apply_lock.release()),
                                      daemon=True)
            button.start()
            wait_for(lambda: c.apply_lock.waiting() == 1, "the button waiting")
            go.set()
            sched.join(5)
            button.join(5)
        self.assertEqual(order, ["send", "button", "read-back"])

    def test_3_a_read_back_from_before_a_change_isnt_judged(self):
        c = self.c
        with c.lock:
            c.last_verify, before = 0.0, (c.mismatches, c.lan_wrong)
            t = c._target(commit=False)
        snap = [{"deviceId": self.dev["deviceId"], "switchState": 0, "connectivity": 1}]

        def read():
            with c.lock:
                c._kick()                        # the lights are asked for something else while this is read
            return snap
        notes = len(c.events)
        with mock.patch.object(c, "_read_devices", side_effect=read), mock.patch.object(c, "_safety_step"):
            c._maintenance(t)
        self.assertEqual(c.status_cache["data"], snap, "kept for the page")
        self.assertEqual((c.mismatches, c.lan_wrong), before, "not judged")
        self.assertEqual(len(c.events), notes, "and nothing 'restored'")

    def test_3_the_home_network_check_too(self):
        c = self.c
        with c.lock:
            t = c._target(commit=False)
            c.applied_key = t.key
            wish = (c.apply_gen, c.change_gen)
            c._kick()
            c.applied_key = t.key                # the same choice has come round again
        c.lan = mock.Mock()
        c.lan.switch.return_value = 0 if t.on else 1
        c.devices = [{"deviceId": "d1", "name": "Front"}]
        wrong = c.lan_wrong
        c._lan_watch_ask(t, time.time(), wish)
        self.assertEqual(c.lan_wrong, wrong)


class Restores(ServerBase):
    def sealed(self, **change):
        body = {"app": "EaveLuxOS", "version": "4.45.19", "created": "2026-12-22T00:00:00+00:00",
                "settings": {k: v for k, v in copy.deepcopy(self.app.store.settings).items() if k != "_rev"},
                "secrets": dict(self.app.store.secrets), "users": [], "photos": {}}
        body.update(change)
        return vault.seal(body, PASS)

    def test_7_what_it_would_replace_and_nothing_is_changed(self):
        new = other(self)
        d = new.store.dir / "photos"
        d.mkdir(exist_ok=True)
        (d / "front.jpg").write_bytes(JPEG + b" mine")
        before = (json.dumps(new.store.settings, sort_keys=True), dict(new.store.secrets), sorted(f.name for f in d.iterdir()))
        users = [{"id": "u1", "username": "owner", "password_hash": HASH, "role": "admin"}]
        b64 = base64.b64encode(JPEG).decode()
        got = new.restore_encrypted(self.sealed(users=users, photos={"front.jpg": b64, "side.jpg": b64}), PASS, preview=True)
        mine = self.app.store.settings
        self.assertEqual((got["preview"], got["version"], got["accounts"], got["photos"], got["photos_replaced"], got["trimlight_keys"]),
                         (True, "4.45.19", 1, 2, 1, True))
        self.assertEqual(got["then"], {"effects": len(mine["effects"]), "rules": len(mine["rules"]), "automations": len(mine.get("automations") or [])})
        self.assertEqual(got["now"]["effects"], len(new.store.settings.get("effects") or {}))
        self.assertEqual(got["rev"], new.restore_stamp())     # 4.45.27: the photos too
        text = json.dumps(got)
        for private in (self.F.CID, self.F.SECRET, HASH, "owner", b64[:20]):
            self.assertNotIn(private, text)
        self.assertEqual((json.dumps(new.store.settings, sort_keys=True), dict(new.store.secrets), sorted(f.name for f in d.iterdir())), before)
        self.assertEqual(new.restore_encrypted(self.sealed(users=users), PASS, accounts=False, preview=True)["accounts"], 0)

    def test_7_what_is_refused_for_real_is_refused_in_the_preview(self):
        new = other(self)
        for change in ({"users": [{"id": "u", "username": "a", "password_hash": "junk", "role": "admin"}]},
                       {"photos": {"front.jpg": "not base64 !!"}}, {"secrets": []},
                       {"photos": {"Front.jpg": base64.b64encode(JPEG).decode(), "front.jpg": base64.b64encode(JPEG).decode()}}):
            with self.assertRaises(ApiError):
                new.restore_encrypted(self.sealed(**change), PASS, preview=True)
        with self.assertRaises(ApiError):
            new.restore_encrypted(self.sealed(), "the wrong passphrase", preview=True)

    def test_7_settings_changed_since_the_look_look_again(self):
        new = other(self)
        blob = self.sealed()
        rev = new.restore_encrypted(blob, PASS, preview=True)["rev"]
        s = copy.deepcopy(new.store.settings)
        s["lan"] = {**s.get("lan", {}), "timer_on_quit": True}
        new.store.save_settings(s)
        for stale in (rev, "1", True):
            with self.assertRaises(ApiError) as e:
                new.restore_encrypted(blob, PASS, expect_rev=stale)
            self.assertEqual(e.exception.code, 409)
        self.assertTrue(new.store.settings["lan"]["timer_on_quit"])
        rev = new.restore_encrypted(blob, PASS, preview=True)["rev"]
        new.store.save_secrets(ai_key="changed meanwhile")           # a key, not the settings
        with self.assertRaises(ApiError) as e:
            new.restore_encrypted(blob, PASS, expect_rev=rev)
        self.assertEqual(e.exception.code, 409)
        rev = new.restore_encrypted(blob, PASS, preview=True)["rev"]
        new.store.replace_users([{"id": "u9", "username": "newcomer", "password_hash": HASH, "role": "admin"}])   # an account
        with self.assertRaises(ApiError):
            new.restore_encrypted(blob, PASS, expect_rev=rev)
        rev = new.restore_encrypted(blob, PASS, preview=True)["rev"]
        self.assertTrue(new.restore_encrypted(blob, PASS, expect_rev=rev)["ok"])

    def test_7_it_asks_for_the_password_and_isnt_in_the_audit_log(self):
        self.assertIn("/api/backup/preview", server.SENSITIVE)
        self.assertIn("/api/backup/preview", server.TOKEN_NEVER)
        self.assertIn("/api/backup/preview", server.AUDIT_SKIP)
        self.assertNotIn("/api/backup/preview", server.EDITOR_POSTS)

    def test_4_a_restore_is_only_finished_once_the_port_is_held(self):
        new = other(self)
        d = new.store.dir / "photos"
        d.mkdir(exist_ok=True)
        (d / "front.jpg").write_bytes(JPEG + b" being restored")
        (d / "front.jpg.before").write_bytes(JPEG + b" from before")
        (d / "restore.journal").write_text(json.dumps({"rev": new.store.settings["_rev"] + 1,
                                                       "photos": [{"name": "front.jpg", "existed": True}]}))
        from eaveluxos.server import App
        second = App(new.store.dir, start=False)       # another copy beginning to start, the port not its own
        self.addCleanup(second.store.close)
        self.assertEqual((d / "front.jpg").read_bytes(), JPEG + b" being restored", "it touches nothing")
        self.assertTrue((d / "restore.journal").is_file())
        src = (HERE.parent / "eaveluxos" / "server.py").read_text(encoding="utf-8")
        start = src[src.index("    def start(self):"):src.index("    def start(self):") + 1400]
        self.assertIn("self._finish_restore()", start)
        init = src[src.index("class App:"):src.index("    def start(self):")]
        self.assertNotIn("self._finish_restore()", init)
        self.assertIn("os.fsync(jf.fileno())", src, "the record is on the disk before a photo moves")


class Report(ServerBase):
    call, add, login = test_roles.Roles.call, test_roles.Roles.add, test_roles.Roles.login

    def test_8_what_is_in_it_and_what_never_is(self):
        dev = self.dev["deviceId"]
        s = copy.deepcopy(self.app.store.settings)
        s["presence"] = {"people": ["Samantha", "Al"]}
        s["lan"] = {"devices": {dev: "10.168.168.35"}, "commands": True}
        self.app.store.save_settings(s)
        self.app.rebuild()
        c = self.app.ctrl
        c.devices = [{"deviceId": dev, "name": "Front Porch"}]
        self.app._acct = [{"deviceId": dev, "name": "Front Porch", "connectivity": 1, "fwVersionName": "1.17.77"}]
        self.app.health.record(dev, "/device/update", 5, False,
                               f"Network error calling /v1/device/update for {dev} at 10.168.168.35: timed out", None)
        c.note("Over the home network (10.168.168.35): Front Porch didn't answer. See https://example.invalid/x?token=abc")
        c.note("Samantha left (set by hand).", private=True)
        c.note("Lights on (Warm) for Al and samantha, mail me@example.com")
        self.app.netwatch.last = {"at": time.time(), "kind": "no_router", "text": "this computer's address 10.168.168.155",
                                  "address": "10.168.168.155", "router": "10.168.168.1", "ping_router": False, "dns": None,
                                  "cloud": False, "other": False, "controllers": [{"name": "Front Porch", "address": "10.168.168.35", "ping": False}]}
        r = self.app.support_report()
        text = json.dumps(r)
        for private in (dev, "10.168.168", "Front Porch", "front porch", "Samantha", "samantha", "example.invalid", "token=abc",
                        "me@example.com", self.F.CID, self.F.SECRET, str(self.app.store.dir)):
            self.assertNotIn(private, text)
        self.assertNotIn(" Al ", text)
        self.assertEqual(r["app"]["version"], server.VERSION)
        self.assertEqual(r["controllers"][0]["name"], "Controller 1")
        self.assertEqual((r["controllers"][0]["firmware"], r["controllers"][0]["home_network_address_saved"]), ("1.17.77", True))
        self.assertIn("Network error calling /v1/device/update for [Controller 1] at [address]: timed out",
                      r["controllers"][0]["last_problem"]["text"])
        self.assertEqual((r["network_check"]["result"], r["network_check"]["router_answered"]), ("no_router", False))
        self.assertEqual(r["settings"]["home_network_commands"], True)
        self.assertIn("patterns", r["settings"])
        events = [e["text"] for e in r["recent_events"]]
        self.assertIn("Over the home network ([address]): Controller 1 didn't answer. See [link]", events)
        self.assertFalse([e for e in events if "left" in e], "nothing about who's home")
        self.assertIn("Lights on (Warm) for [someone] and [someone], mail [email]", events)

    def test_8_before_setup_is_finished_it_still_makes_one(self):
        new = other(self)
        r = new.support_report()
        self.assertEqual((r["controllers"], r["scheduler"], r["network_check"]), ([], None, None))
        json.dumps(r)

    def test_8_administrators_only(self):
        self.assertIn("/api/health/report", server.ADMIN_GETS)
        srv = make_server(self.app, "127.0.0.1", 0)
        self.port = srv.server_address[1]
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        self.add("owner", "admin")
        self.add("helper", "editor")
        self.assertEqual(self.call("/api/health/report", hdr=self.login("helper"))[0], 403)
        st, r = self.call("/api/health/report", hdr=self.login("owner"))
        self.assertEqual((st, r["report"]), (200, "EaveLuxOS support report"))


class Screens(unittest.TestCase):
    def test_5_esc_is_cancel(self):
        js = (HERE.parent / "eaveluxos" / "static" / "app.js").read_text(encoding="utf-8")
        self.assertIn("d.addEventListener('cancel', esc_);", js)
        self.assertNotIn("() => { d.close(); res(b.value === 'yes'); }", js)

    def test_6_who_wins_shows_the_lights_own_time(self):
        js = (HERE.parent / "eaveluxos" / "static" / "app.js").read_text(encoding="utf-8")
        panel = js[js.index("async function winPanel("):js.index("async function winPanel(") + 1500]
        self.assertIn("String(x).match(/T(\\d{2}):(\\d{2})/)", panel)
        self.assertNotIn("new Date(x).toLocaleTimeString", panel)


@unittest.skipIf(sync_playwright is None, "Playwright isn't installed")
class Pages(ServerBase):
    def test_putting_a_backup_back_shows_what_it_holds_and_esc_cancels(self):
        blob = self.app.encrypted_backup(PASS)
        f = Path(tempfile.mkdtemp()) / "home.elxbackup"
        f.write_text(json.dumps(blob), encoding="utf-8")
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
        pg = br.new_page(viewport={"width": 1200, "height": 1000})
        pg.on("pageerror", lambda e: errs.append(str(e)))
        base = f"http://localhost:{srv.server_address[1]}"
        pg.goto(base + "/#app")
        pg.wait_for_selector("#vaultbox [data-vrestore]", state="attached", timeout=20000)
        pg.evaluate("() => { document.querySelector('#vaultbox details').open = true; }")
        pg.set_input_files("#vfile", str(f))
        pg.fill("#vopen", PASS)
        rev = self.app.store.settings["_rev"]
        pg.click("[data-vrestore]")
        pg.wait_for_selector("#dlg[open]", timeout=20000)
        text = pg.inner_text("#dlg")
        n = len(self.app.store.settings["effects"])
        self.assertIn(f"{n} patterns (now {n})", text)
        self.assertIn("by EaveLuxOS " + server.VERSION, text)
        self.assertIn("The accounts here stay as they are", text)
        self.assertIn("The Trimlight keys in it replace the ones here", text)
        pg.screenshot(path="/tmp/restore-preview.png")
        pg.keyboard.press("Escape")
        pg.wait_for_selector("#dlg[open]", state="detached", timeout=20000)
        self.assertEqual(self.app.store.settings["_rev"], rev, "Esc: nothing put back")
        self.assertFalse(pg.is_disabled("[data-vrestore]"), "and the button works again")
        pg.click("[data-vrestore]")
        pg.wait_for_selector("#dlg[open]", timeout=20000)
        pg.click("#dlg button[value=yes]")
        wait_for(lambda: self.app.store.settings["_rev"] == rev + 1, "the backup put back", 20)
        # the report for support
        pg.goto(base + "/#health")
        pg.wait_for_selector("[data-hreport]", timeout=20000)
        with pg.expect_download(timeout=20000) as dl:
            pg.click("[data-hreport]")
        got = json.loads(Path(dl.value.path()).read_text(encoding="utf-8"))
        self.assertEqual(got["report"], "EaveLuxOS support report")
        self.assertTrue(dl.value.suggested_filename.startswith("eaveluxos-support-"))
        self.assertEqual(errs, [])


if __name__ == "__main__":
    unittest.main()
