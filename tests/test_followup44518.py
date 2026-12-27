# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""4.45.18: a second program's review of 4.45.17, and its own fixes, read
beside this code. What held, most serious first:

 1. A failed request for the list of controllers wasn't seen by the
    network self-check (so not at start-up, when it matters).
 2. A check asked for by hand and one started by itself could run together.
 3. A restore could write over a save made while it ran; two restores, or
    a restore and a photo upload, could mix their photos.
 4. Removing a leftover file after a restore had succeeded could report it
    as failed and skip applying it.
 5. A restored account could have a password nobody can sign in with, or
    one that asks for gigabytes at sign-in (its recommendation, not built there).
 6. A restore cut off between the photos and the settings (theirs: recommended only).
 7. The self-check named a culprit on evidence that only suggests one.
 8. A name lookup that never returns; the lookup inside a connection.
 9. Smaller: [] passing as "no secrets", a photo that isn't a JPEG, the
    passphrase length when opening, Health asking the cloud just to open."""
import base64
import copy
import json
import subprocess
import sys
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from eaveluxos import api, netcheck, server, store, vault
from eaveluxos.server import ApiError
from eaveluxos.store import Conflict, hash_password, usable_hash
from tests.test_local43 import ServerBase
from tests.test_review44516 import PASS, other

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

HERE = Path(__file__).resolve().parent
NET = "Network error calling /v1/oauth/resources/devices: timed out"
JPEG = b"\xff\xd8 a photo"


class Seen(ServerBase):
    def test_1_a_failed_list_of_controllers_is_reported(self):
        got = []
        with mock.patch.object(api, "RECORDER", lambda *a: got.append(a)):
            c = self.app.client()
            with mock.patch.object(c, "_request_once", side_effect=api.TrimlightError(NET)):
                with self.assertRaises(api.TrimlightError):
                    c.list_devices()
            c.list_devices()
        self.assertEqual([(a[0], a[3]) for a in got], [(None, False), (None, True)])

    def test_1_and_reaches_the_watch_without_counting_for_a_controller(self):
        w = self.app.netwatch
        runs = []
        w.enabled, w.checker, w.start = True, (lambda c, h: runs.append(1) or {"kind": "ok_now", "text": "t", "at": 1}), (lambda fn: fn())
        before = json.dumps(self.app.health.data, sort_keys=True)
        api.RECORDER(None, "/v1/oauth/resources/devices", 5.0, False, NET, None)
        api.RECORDER(None, "/v1/oauth/resources/devices", 5.0, False, NET, None)
        self.assertEqual(runs, [1])
        self.assertEqual(json.dumps(self.app.health.data, sort_keys=True), before, "Health counts only what names a controller")

    def test_1_the_standalone_repro(self):
        run = lambda *a: subprocess.run([sys.executable, str(HERE / "repro_min_list_failure_unseen.py"), *a],
                                        capture_output=True, text=True, timeout=60).stdout
        self.assertIn("BUG:", run())
        self.assertIn("OK:", run("--fixed"))


class OneAtATime(unittest.TestCase):
    def watch(self, checker):
        w = netcheck.Watch(lambda: {}, "cloud.example", checker=checker, start=lambda fn: threading.Thread(target=fn, daemon=True).start())
        w.enabled = True
        return w

    def test_2_by_hand_and_by_itself_share_one_place(self):
        go, started = threading.Event(), threading.Event()

        def slow(c, h):
            started.set()
            go.wait(5)
            return {"kind": "no_router", "text": "t", "at": 1}
        w = self.watch(slow)
        with self.assertLogs("eaveluxos", "WARNING"):
            w.record(False, NET)
            w.record(False, NET)                  # one starts by itself
            self.assertTrue(started.wait(5))
            with self.assertRaises(netcheck.Busy):
                w.run_now()
            go.set()
            for _ in range(100):
                if not w.busy:
                    break
                time.sleep(0.02)
        self.assertFalse(w.busy)
        self.assertEqual(w.run_now()["kind"], "no_router")
        w.record(False, NET)
        w.record(False, NET)
        self.assertFalse(w.busy, "one by hand counts toward the half hour too")

    def test_an_answer_from_trimlight_ends_the_run_of_failures(self):
        runs = []
        w = netcheck.Watch(lambda: {}, "h", checker=lambda c, h: runs.append(1) or {"kind": "ok_now", "text": "t", "at": 1}, start=lambda fn: fn())
        w.enabled = True
        w.record(False, NET)
        w.record(False, "code 12006 (Device data could not be parsed.)", 12006)
        w.record(False, NET)
        self.assertEqual(runs, [], "Trimlight answered in between: the network carried it")
        w.record(False, NET)
        self.assertEqual(runs, [1])

    def test_a_check_that_cant_start_can_be_tried_again(self):
        w = netcheck.Watch(lambda: {}, "h", start=mock.Mock(side_effect=RuntimeError("can't start new thread")))
        w.enabled = True
        with self.assertLogs("eaveluxos", "ERROR"):
            w.record(False, NET)
            w.record(False, NET)
        self.assertEqual((w.busy, w.ran), (False, None))

    def test_a_clock_set_back_doesnt_hold_the_next_check_off(self):
        self.assertIs(netcheck.Watch(lambda: {}, "h").now, time.monotonic)


class Lookups(unittest.TestCase):
    def test_8_a_lookup_that_never_returns_cant_pile_up(self):
        hang = threading.Event()
        def never(*a, **k):
            hang.wait(10)
            raise OSError("gave up")
        with mock.patch.object(netcheck.socket, "getaddrinfo", never):
            t0 = time.monotonic()
            got = [netcheck.resolve("stuck.example", timeout=0.05) for _ in range(8)]
            self.assertLess(time.monotonic() - t0, 3)
            self.assertEqual(got, [None] * 8)
            stuck = [t for t in threading.enumerate() if t.name == "netcheck-dns"]
            self.assertLessEqual(len(stuck), 4)
        hang.set()
        for t in stuck:
            t.join(5)
        with mock.patch.object(netcheck.socket, "getaddrinfo", return_value=[(0, 0, 0, "", ("203.0.113.9", 443))]):
            self.assertEqual(netcheck.resolve("fine.example"), "203.0.113.9", "the places are given back")

    def test_8_a_connection_looks_the_name_up_first(self):
        made = []

        class Conn:
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False
        with mock.patch.object(netcheck.socket, "create_connection", side_effect=lambda addr, timeout: made.append(addr) or Conn()):
            self.assertTrue(netcheck.tcp("api.example", 443, lookup=lambda h, t: "203.0.113.9"))
            self.assertFalse(netcheck.tcp("api.example", 443, lookup=lambda h, t: None), "no address: no connection is tried")
            self.assertTrue(netcheck.tcp("203.0.113.7", 443, lookup=mock.Mock(side_effect=AssertionError("looked up"))))
        self.assertEqual(made, [("203.0.113.9", 443), ("203.0.113.7", 443)], "never a name: the system's lookup has no time limit")


class Words(unittest.TestCase):
    def test_7_what_was_seen_and_what_it_usually_means(self):
        v = netcheck.VERDICTS
        self.assertIn("A few routers are set not to answer a ping", v["no_router"])
        self.assertIn("most likely at Trimlight's end", v["trimlight"])
        self.assertIn("would look the same", v["trimlight"])
        self.assertIn("not that Trimlight's service is answering properly", v["ok_now"])
        self.assertIn("Restart EaveLuxOS, not the computer", v["app_only"], "what to do next stays")
        self.assertIn("didn't answer a ping", v["controller"])
        for text in v.values():
            for word in ("TCP", "IPv4", "DNS/TCP", "probe"):
                self.assertNotIn(word, text, "plain words")


class Hashes(unittest.TestCase):
    def test_5_what_can_be_signed_in_with(self):
        good = hash_password("a password")
        self.assertTrue(usable_hash(good))
        self.assertTrue(usable_hash(store._legacy_pbkdf2("a password", b"12345678")), "from before 3.3")
        n, r, p, salt, dk = good.split("$")[1:]
        for bad in ("", "x", None, 5, "scrypt$1$2", f"scrypt${n}${r}${p}${salt}$zz", f"scrypt${n}${r}${p}$$" + dk,
                    f"scrypt${2 ** 20}$32$1${salt}${dk}", f"scrypt${2 ** 15 + 1}${r}${p}${salt}${dk}", "pbkdf2$00$11",
                    "bcrypt$whatever"):
            self.assertFalse(usable_hash(bad), bad)
        self.assertLessEqual(128 * store.SCRYPT_N * store.SCRYPT_R, store.HASH_MEMORY_MAX)

    def test_5_a_backup_with_one_that_cant_is_refused(self):
        row = {"id": "u1", "username": "owner", "role": "admin", "password_hash": "not a hash"}
        with self.assertRaises(ValueError) as e:
            store.Store.check_users([row])
        self.assertIn("can't be used", str(e.exception))
        self.assertEqual(len(store.Store.check_users([{**row, "password_hash": hash_password("pw")}])), 1)


class Restores(ServerBase):
    def sealed(self, app=None, **change):
        app = app or self.app
        body = {"app": "EaveLuxOS", "version": "x", "created": "2026-12-22T00:00:00+00:00",
                "settings": {k: v for k, v in copy.deepcopy(app.store.settings).items() if k != "_rev"},
                "secrets": dict(app.store.secrets), "users": [], "photos": {}}
        body.update(change)
        return vault.seal(body, PASS)

    def photos(self, app):
        d = app.store.dir / "photos"
        return sorted((f.name, f.read_bytes()) for f in d.iterdir()) if d.is_dir() else []

    def test_3_a_save_made_while_it_ran_isnt_written_over(self):
        new = other(self)
        blob = self.sealed()
        real = new.validate

        def someone_saves(data, secrets=None):
            real(data, secrets=secrets)
            s = copy.deepcopy(new.store.settings)
            s["lan"] = {**s.get("lan", {}), "timer_on_quit": True}
            new.store.save_settings(s)
        with mock.patch.object(new, "validate", someone_saves):
            with self.assertRaises(Conflict):
                new.restore_encrypted(blob, PASS)
        self.assertTrue(new.store.settings["lan"]["timer_on_quit"], "their save is still there")
        self.assertTrue(new.restore_encrypted(blob, PASS)["ok"], "and the restore can be done again")

    def test_3_one_restore_backup_or_photo_change_at_a_time(self):
        new = other(self)
        held = threading.Event()
        go = threading.Event()

        def hold():
            with new._backup_lock:
                held.set()
                go.wait(5)
        t = threading.Thread(target=hold, daemon=True)
        t.start()
        self.assertTrue(held.wait(5))
        try:
            with self.assertRaises(ApiError) as e:
                new.restore_encrypted(self.sealed(), PASS)
            self.assertEqual(e.exception.code, 409)
        finally:
            go.set()
            t.join(5)
        self.assertTrue(new.restore_encrypted(self.sealed(), PASS)["ok"])
        src = (HERE.parent / "eaveluxos" / "server.py").read_text(encoding="utf-8")
        for part in ("    def save_photo(self, f: Path, jpeg: bytes):\n        with self._backup_lock:",
                     # (4.45.37: deleting a photo is App.delete_photo, which also finishes a cut-off restore first)
                     "    def delete_photo(self, f: Path):\n        with self._backup_lock:",
                     "                app.delete_photo(app.photo_path(str(b.get(\"side\", \"\"))))",
                     "        with self._backup_lock:\n            return self._encrypted_backup(passphrase, photos)",
                     "        with self.store.lock:        # 4.45.18: settings, secrets and accounts from the same moment"):
            self.assertIn(part, src)

    def test_4_a_leftover_that_cant_be_removed_doesnt_fail_a_restore_that_worked(self):
        new = other(self)
        d = new.store.dir / "photos"
        d.mkdir(exist_ok=True)
        (d / "front.jpg").write_bytes(JPEG + b" old")
        real = Path.unlink

        def stuck(self_, missing_ok=False):
            if self_.name.endswith((".before", ".restoring")):
                raise OSError("in use")
            return real(self_, missing_ok=missing_ok)
        with mock.patch.object(Path, "unlink", stuck):
            with self.assertLogs("eaveluxos", "WARNING") as logs:
                got = new.restore_encrypted(self.sealed(photos={"front.jpg": base64.b64encode(JPEG + b" new").decode()}), PASS)
        self.assertTrue(got["ok"])
        self.assertEqual(got["photos"], 1)
        self.assertEqual((d / "front.jpg").read_bytes(), JPEG + b" new")
        self.assertTrue(any("Couldn't remove" in m for m in logs.output))
        self.assertIsNone(new.problem, "and it was applied")

    def test_9_what_else_is_refused_first(self):
        new = other(self)
        before = json.dumps(new.store.settings, sort_keys=True)
        b64 = lambda raw: base64.b64encode(raw).decode()
        for why, change in {"secrets that are a list, even an empty one": {"secrets": []},
                            "photos that are a list, even an empty one": {"photos": []},
                            "a photo that isn't a JPEG": {"photos": {"front.jpg": b64(b"<html>")}},
                            "a photo that isn't text": {"photos": {"front.jpg": 5}}}.items():
            with self.assertRaises(ApiError, msg=why):
                new.restore_encrypted(self.sealed(**change), PASS)
            self.assertEqual(json.dumps(new.store.settings, sort_keys=True), before, why)
        self.assertTrue(new.restore_encrypted(self.sealed(secrets=None, photos=None), PASS)["ok"], "none at all is fine")
        with self.assertRaises(vault.VaultError):
            vault.open_(self.sealed(), "x" * 257)
        with self.assertRaises(vault.VaultError):
            vault.open_(self.sealed(), None)

    def test_6_a_restore_cut_off_before_the_settings_were_saved(self):
        new = other(self)
        d = new.store.dir / "photos"
        d.mkdir(exist_ok=True)
        (d / "front.jpg").write_bytes(JPEG + b" old front")
        before = self.photos(new)
        rev = new.store.settings["_rev"]
        two = {"front.jpg": base64.b64encode(JPEG + b" new front").decode(), "side.jpg": base64.b64encode(JPEG + b" new side").decode()}

        class PowerCut(BaseException):
            pass
        # the power goes after the photos are swapped and before the commit:
        # nothing after that point runs, so the app's own undo is skipped too
        def cut(settings, secrets, users, before_commit=None, on_rollback=None, **kw):
            before_commit(rev + 1)
            raise PowerCut()
        with mock.patch.object(new.store, "restore_all", cut), mock.patch.object(Path, "unlink", side_effect=PowerCut()):
            with self.assertRaises(PowerCut):
                new.restore_encrypted(self.sealed(photos=two), PASS)
        self.assertEqual((d / "front.jpg").read_bytes(), JPEG + b" new front", "the state the power cut left")
        self.assertTrue((d / "restore.journal").is_file())
        with self.assertLogs("eaveluxos", "WARNING") as logs:
            new._finish_restore()                 # the next start
        self.assertIn("the house photos from before are back", logs.output[0])
        self.assertEqual(self.photos(new), before, "the photos from before, and nothing else")
        self.assertEqual(new.store.settings["_rev"], rev)

    def test_6_a_restore_cut_off_after_the_settings_were_saved(self):
        new = other(self)
        d = new.store.dir / "photos"
        d.mkdir(exist_ok=True)
        (d / "front.jpg").write_bytes(JPEG + b" new front")
        (d / "front.jpg.before").write_bytes(JPEG + b" old front")
        (d / "side.jpg.restoring").write_bytes(JPEG + b" half")
        rev = new.store.settings["_rev"]
        (d / "restore.journal").write_text(json.dumps({"rev": rev, "photos": [{"name": "front.jpg", "existed": True},
                                                                                {"name": "side.jpg", "existed": False}]}))
        with self.assertLogs("eaveluxos", "WARNING") as logs:
            new._finish_restore()
        self.assertIn("Its settings were saved", logs.output[0])
        self.assertEqual(self.photos(new), [("front.jpg", JPEG + b" new front")])

    def test_6_a_record_that_cant_be_read_touches_nothing(self):
        new = other(self)
        d = new.store.dir / "photos"
        d.mkdir(exist_ok=True)
        (d / "front.jpg").write_bytes(JPEG)
        for bad in ("not json", json.dumps({"rev": 1, "photos": [{"name": "../../x.jpg", "existed": True}]}), json.dumps({"rev": "x"})):
            (d / "restore.journal").write_text(bad)
            with self.assertLogs("eaveluxos", "WARNING"):
                new._finish_restore()
            # (4.45.37: the record is kept under another name, not deleted; the photos are as they were)
            self.assertEqual([p for p in self.photos(new) if p[0].endswith(".jpg")], [("front.jpg", JPEG)], bad)
            self.assertFalse((d / "restore.journal").exists())
            kept = sorted(f for f in d.iterdir() if f.name.startswith("restore.journal.unreadable-"))
            self.assertTrue(kept, bad)
            self.assertEqual(kept[-1].read_text(), bad)
            for f in kept:
                f.unlink()
        new._finish_restore()                     # none: nothing to do, nothing said

    def test_6_an_ordinary_restore_leaves_no_record(self):
        new = other(self)
        new.restore_encrypted(self.sealed(photos={"front.jpg": base64.b64encode(JPEG).decode()}), PASS)
        self.assertEqual(self.photos(new), [("front.jpg", JPEG)])


class Health(ServerBase):
    def test_9_opening_health_asks_trimlight_nothing(self):
        self.app._acct, self.app.ctrl.account, self.app.ctrl.devices = [], [], []
        with mock.patch.object(self.app, "_account", side_effect=AssertionError("asked")):
            got = self.app.health_status(fetch=False)
        self.assertEqual(got["devices"], [])
        self.assertEqual((got["network_check_running"], got["container"]), (False, False))
        src = (HERE.parent / "eaveluxos" / "server.py").read_text(encoding="utf-8")
        self.assertIn("return self._json(200, app.health_status(fetch=False))", src)


@unittest.skipIf(sync_playwright is None, "Playwright isn't installed")
class Pages(ServerBase):
    def test_the_health_page(self):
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
        errs = []
        go = threading.Event()

        def slow(c, h):
            go.wait(20)
            return {"at": time.time(), "kind": "controller", "text": netcheck.VERDICTS["controller"]}
        self.app.netwatch.checker = slow
        pg = br.new_page(viewport={"width": 1200, "height": 1000})
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(f"http://localhost:{srv.server_address[1]}/#health")
        pg.wait_for_selector("#netcheck", timeout=20000)
        self.assertEqual(pg.inner_text("[data-hcheck]"), "Check controllers")
        order = pg.evaluate("() => [...document.querySelectorAll('#main .view > *')].map(e => e.id || e.className)")
        self.assertLess(order.index("netcheck"), order.index("cols"), "the network panel comes first")
        pg.wait_for_selector("#cambox input", timeout=20000)
        pg.fill("#cambox input", "http://192.0.2.9/typing.jpg")
        pg.click("[data-ncheck]")
        pg.wait_for_selector("#netrunning", timeout=20000)
        self.assertEqual(pg.inner_text("[data-ncheck]"), "Checking\u2026")
        self.assertTrue(pg.is_disabled("[data-ncheck]"))
        pg.screenshot(path="/tmp/health-checking.png")
        go.set()
        pg.wait_for_selector("#netcheck .callout.warn", timeout=20000)
        self.assertIn("a controller didn't answer a ping", pg.inner_text("#netcheck"))
        self.assertEqual(pg.inner_text("[data-ncheck]"), "Check the network now")
        self.assertEqual(pg.input_value("#cambox input"), "http://192.0.2.9/typing.jpg", "what was being typed below is still there")
        pg.screenshot(path="/tmp/health-done.png", full_page=True)
        self.assertEqual(errs, [])


if __name__ == "__main__":
    unittest.main()
