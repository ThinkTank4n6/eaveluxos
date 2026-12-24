# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""4.45.26: a second program's audit of 4.45.25, each finding tried here
before anything was changed. The three about signing in, which held:

 EL-01  A sign-in begun with the old password could finish after the
        password was changed and still be given a session.
 EL-03  Any number of passwords were checked at once (32 MB each), and
        tries sent together were all let in before the first was counted.
 EL-05  A backup could put back an Administrator nobody can sign in as (a
        shortened or capital-letter password digest), or one with no id."""
import json
import subprocess
import sys
import threading
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

from eaveluxos import server, store
from eaveluxos.server import make_server
from tests import test_roles
from tests.test_local43 import ServerBase

HERE = Path(__file__).resolve().parent
PW = "password-xxxx"


class Web(ServerBase):
    call, add, login = test_roles.Roles.call, test_roles.Roles.add, test_roles.Roles.login

    def setUp(self):
        super().setUp()
        self.srv = make_server(self.app, "127.0.0.1", 0)
        self.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.addCleanup(self.srv.server_close)
        self.addCleanup(self.srv.shutdown)
        self.add("owner", "admin")
        self.add("sam", "editor")

    def uid(self, name):
        return self.app.store.user_by_name(name)[0]["id"]

    def held_check(self):
        """check_password, held after it has decided until `go` is set."""
        real, entered, go = server.check_password, threading.Event(), threading.Event()

        def slow(pw, h):
            r = real(pw, h)
            entered.set()
            go.wait(10)
            return r
        return slow, entered, go

    def sign_in_while(self, act, name="sam"):
        slow, entered, go = self.held_check()
        out = {}
        with mock.patch.object(server, "check_password", slow):
            t = threading.Thread(target=lambda: out.update(r=self.call("/api/login", {"username": name, "password": PW},
                                                                       test_roles.PROXY)))
            t.start()
            self.assertTrue(entered.wait(10))
            act()
            go.set()
            t.join(15)
        return out["r"]


class OldPassword(Web):
    def test_el01_the_standalone_repro(self):
        run = lambda *a: subprocess.run([sys.executable, str(HERE / "repro_min_old_password_after_reset.py"), *a],
                                        capture_output=True, text=True, timeout=30).stdout
        self.assertTrue(run().startswith("BUG"))
        self.assertTrue(run("--fixed").startswith("OK"))

    def test_el01_no_session_for_a_password_changed_during_the_check(self):
        st, body = self.sign_in_while(lambda: self.app.store.save_user(self.uid("sam"), "sam", "editor", False,
                                                                       password="a brand new password 1"))
        self.assertEqual(st, 403, body)
        self.assertNotIn("token", body)
        with self.app.store.lock:
            n = self.app.store.con.execute("SELECT count(*) FROM sessions WHERE user_id=?", (self.uid("sam"),)).fetchone()[0]
        self.assertEqual(n, 0)
        self.assertEqual(self.call("/api/login", {"username": "sam", "password": "a brand new password 1"}, test_roles.PROXY)[0], 200)

    def test_el01_nor_for_an_account_turned_off_or_deleted_during_it(self):
        st, body = self.sign_in_while(lambda: self.app.store.save_user(self.uid("sam"), "sam", "editor", True))
        self.assertEqual((st, "token" in body), (403, False))
        self.app.store.save_user(self.uid("sam"), "sam", "editor", False)
        st, body = self.sign_in_while(lambda: self.app.store.delete_user(self.uid("sam")))
        self.assertEqual((st, "token" in body), (403, False))

    def test_el01_a_sign_in_nothing_interrupts_still_works(self):
        st, body = self.sign_in_while(lambda: None)
        self.assertEqual(st, 200, body)
        self.assertEqual(self.call("/api/settings", hdr={**test_roles.PROXY, "X-Session": body["token"]})[0], 200)

    def test_el01_an_older_hash_is_upgraded_only_over_itself(self):
        st, uid = self.app.store, self.uid("sam")
        old = store._legacy_pbkdf2(PW, b"0123456789abcdef")
        st.set_password_hash(uid, old)
        self.assertFalse(st.set_password_hash(uid, store.hash_password(PW), was="pbkdf2$00$00"), "not over another hash")
        self.assertEqual(st.password_hash_of(uid), old)
        # the sign-in with the old password is upgrading the hash; the password is changed first
        real = server.hash_password

        def upgrade(pw):
            st.save_user(uid, "sam", "editor", False, password="a brand new password 1")
            return real(pw)
        with mock.patch.object(server, "hash_password", upgrade):
            code, body = self.call("/api/login", {"username": "sam", "password": PW}, test_roles.PROXY)
        self.assertEqual((code, "token" in body), (403, False))
        self.assertTrue(store.check_password("a brand new password 1", st.password_hash_of(uid)), "the new password stands")
        self.assertFalse(store.check_password(PW, st.password_hash_of(uid)))

    def test_el01_an_older_hash_still_signs_in_and_is_upgraded(self):
        st, uid = self.app.store, self.uid("sam")
        st.set_password_hash(uid, store._legacy_pbkdf2(PW, b"0123456789abcdef"))
        code, body = self.call("/api/login", {"username": "sam", "password": PW}, test_roles.PROXY)
        self.assertEqual(code, 200, body)
        self.assertTrue(st.password_hash_of(uid).startswith("scrypt$"))
        self.assertEqual(self.call("/api/settings", hdr={**test_roles.PROXY, "X-Session": body["token"]})[0], 200)

    def test_el01_changing_my_password_over_one_changed_meanwhile_is_refused(self):
        h = self.login("sam")
        slow, entered, go = self.held_check()
        out = {}
        with mock.patch.object(server, "check_password", slow):
            t = threading.Thread(target=lambda: out.update(r=self.call("/api/password", {"current": PW, "new": "mine mine mine 22"}, h)))
            t.start()
            self.assertTrue(entered.wait(10))
            self.app.store.save_user(self.uid("sam"), "sam", "editor", False, password="the admin's reset 33")
            go.set()
            t.join(15)
        self.assertNotEqual(out["r"][0], 200, out["r"])
        self.assertTrue(store.check_password("the admin's reset 33", self.app.store.password_hash_of(self.uid("sam"))))


class ManyAtOnce(Web):
    def none_under_way(self):
        """What is still counted as under way, once the server has had a
        moment. A try is counted back out after its answer has been sent, so
        the test can have the answer a moment before that (4.45.32: it did,
        on GitHub's Linux, and read a count of 1)."""
        end = time.monotonic() + 5
        while self.app.trying and time.monotonic() < end:
            time.sleep(0.01)
        return dict(self.app.trying)

    def test_el03_tries_under_way_count_toward_the_ten(self):
        live, peak, lock, nap = [0], [0], threading.Lock(), time.sleep

        def slow(pw, h):
            with lock:
                live[0] += 1
                peak[0] = max(peak[0], live[0])
            nap(0.5)
            with lock:
                live[0] -= 1
            return False
        res = []
        with mock.patch.object(server, "check_password", slow), mock.patch.object(server.time, "sleep", lambda s: None):
            ts = [threading.Thread(target=lambda: res.append(self.call("/api/login", {"username": "owner", "password": "wrong wrong"},
                                                                       test_roles.PROXY)[0])) for _ in range(24)]
            [t.start() for t in ts]
            [t.join(20) for t in ts]
        self.assertLessEqual(peak[0], 10)
        self.assertEqual(res.count(403), 10, res)
        self.assertEqual(res.count(429), 14, res)
        self.assertEqual(self.none_under_way(), {}, "every try under way was counted back out")

    def test_el03_a_right_password_leaves_nothing_counted(self):
        for _ in range(12):
            self.assertEqual(self.call("/api/login", {"username": "sam", "password": PW}, test_roles.PROXY)[0], 200)
        self.assertEqual(self.none_under_way(), {})

    def test_el03_two_passwords_are_checked_at_a_time(self):
        real, live, peak, lock = store.hashlib.scrypt, [0], [0], threading.Lock()

        def counted(*a, **k):
            with lock:
                live[0] += 1
                peak[0] = max(peak[0], live[0])
            try:
                time.sleep(0.05)
                return real(*a, **k)
            finally:
                with lock:
                    live[0] -= 1
        h = store.hash_password(PW)
        got = []
        with mock.patch.object(store.hashlib, "scrypt", counted):
            ts = [threading.Thread(target=lambda: got.append(store.check_password(PW, h))) for _ in range(10)]
            [t.start() for t in ts]
            [t.join(30) for t in ts]
        self.assertEqual(got, [True] * 10)
        self.assertLessEqual(peak[0], store.KDF_AT_ONCE)
        self.assertEqual(store.KDF_AT_ONCE, 2)

    def test_el03_when_the_wait_is_too_long_it_says_try_again(self):
        for _ in range(store.KDF_AT_ONCE):
            self.assertTrue(store._kdf_gate.acquire(timeout=5))
        try:
            with mock.patch.object(store, "KDF_WAIT", 0.05):
                with self.assertRaises(store.Busy):
                    store.check_password(PW, store._legacy_pbkdf2(PW, b"0123456789abcdef"))
                r = urllib.request.Request(f"http://127.0.0.1:{self.port}/api/login",
                                           data=json.dumps({"username": "sam", "password": PW}).encode(), headers=test_roles.PROXY)
                with self.assertRaises(urllib.error.HTTPError) as e:
                    urllib.request.urlopen(r, timeout=10)
                self.assertEqual(e.exception.code, 503)
                self.assertEqual(e.exception.headers.get("Retry-After"), "5")
                e.exception.close()
        finally:
            for _ in range(store.KDF_AT_ONCE):
                store._kdf_gate.release()
        self.assertEqual(self.app.fails.get("203.0.113.66", []), [], "being busy isn't a wrong password")
        self.assertEqual(self.call("/api/login", {"username": "sam", "password": PW}, test_roles.PROXY)[0], 200)


class BackupAccounts(unittest.TestCase):
    def row(self, **k):
        return [{"id": "a1b2", "username": "owner", "password_hash": store.hash_password(PW), "role": "admin", "created": 1.0, **k}]

    def test_el05_what_the_app_itself_stores_is_taken(self):
        self.assertEqual(len(store.Store.check_users(self.row())), 1)
        self.assertEqual(len(store.Store.check_users(self.row(password_hash=store._legacy_pbkdf2(PW, b"0123456789abcdef")))), 1)
        self.assertEqual(len(store.Store.check_users(self.row(disabled=1) + self.row(id="b2", username="two"))), 2)

    def test_el05_a_digest_no_password_can_match_is_refused(self):
        p = store.hash_password(PW).split("$")
        for what, h in (("cut short", "$".join(p[:5] + [p[5][:32]])), ("in capitals", "$".join(p[:5] + [p[5].upper()])),
                        ("with a space", "$".join(p[:5] + [p[5] + " "])), ("too long", "$".join(p[:5] + [p[5] + "00"])),
                        ("salt in capitals", "$".join(p[:4] + [p[4].upper(), p[5]])),
                        ("old kind, cut short", "pbkdf2$" + "00" * 16 + "$" + "ab" * 16)):
            with self.subTest(what):
                if what != "salt in capitals":       # (that one would still check; the app never writes it)
                    self.assertFalse(store.check_password(PW, h))
                self.assertFalse(store.usable_hash(h))
                with self.assertRaises(ValueError):
                    store.Store.check_users(self.row(password_hash=h))

    def test_el05_an_account_is_refused_not_cut_to_fit(self):
        for what, k in (("no id", {"id": ""}), ("an id of spaces", {"id": "  "}), ("a long id", {"id": "x" * 65}),
                        ("a long name", {"username": "x" * 65}), ("a name with a space", {"username": "a b"}),
                        ("no name", {"username": " "}), ("a time that isn't one", {"created": float("nan")}),
                        ("an endless time", {"created": float("inf")}), ("disabled as text", {"disabled": "no"})):
            with self.subTest(what):
                with self.assertRaises(ValueError):
                    store.Store.check_users(self.row(**k))


if __name__ == "__main__":
    unittest.main()
