# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""4.29: invite links. An Administrator makes a link for a Viewer or an
Editor; the person opens it, chooses their own user name and password, and
is signed in. A link works once, runs out, can be canceled, and stops working
if the Administrator who made it no longer is one."""
import hashlib
import threading
import time
import unittest

from eaveluxos import store as ST
from tests.test_security417 import H, PROXY, Live

AWAY = {**H, "X-Forwarded-For": "203.0.113.77"}       # the invited person's phone, through a proxy


class Invites(Live):
    def setUp(self):
        super().setUp()
        self.call("/api/password", {"new": "porchlights1"})          # the first Administrator, "admin"

    def make(self, role="viewer", days=2, note="Mom", hdr=H):
        st, r = self.call("/api/invites", {"role": role, "days": days, "note": note}, hdr)
        self.assertEqual(st, 200, r)
        return r

    def accept(self, inv, name="mom", pw="snowflakes9", hdr=AWAY):
        return self.call("/api/invite/accept", {"invite": inv, "username": name, "password": pw, "device": "test"}, hdr)

    def test_the_whole_way(self):
        r = self.make()
        self.assertTrue(r["token"].startswith(ST.INVITE_PREFIX))
        self.assertTrue(r["links"] and r["links"][0]["where"] == "home")
        self.assertTrue(r["links"][0]["url"].endswith("/#invite=" + r["token"]), "after # so it never reaches a log")
        st, info = self.call("/api/invite/check", {"invite": r["token"]}, AWAY)
        self.assertEqual((st, info["role"], info["note"]), (200, "viewer", "Mom"))
        st, j = self.accept(r["token"])
        self.assertEqual(st, 200, j)
        self.assertEqual(j["user"], {"username": "mom", "role": "viewer"})
        st, s = self.call("/api/session", None, {**AWAY, "X-Session": j["token"]})
        self.assertEqual((s["user"]["username"], s["user"]["role"]), ("mom", "viewer"), "signed in at once")
        st, j2 = self.accept(r["token"], name="someone")
        self.assertEqual(st, 404, "a link works once")
        self.assertEqual(self.call("/api/invites")[1], [], "used: no longer waiting")
        st, back = self.call("/api/login", {"username": "mom", "password": "snowflakes9"}, AWAY)
        self.assertEqual(st, 200, "their own password works")

    def test_only_its_hash_is_kept(self):
        r = self.make()
        rows = self.app.store.con.execute("SELECT hash FROM invites").fetchall()
        self.assertEqual(rows, [(hashlib.sha256(r["token"].encode()).hexdigest(),)])
        self.assertNotIn(r["token"], str(self.call("/api/invites")[1]))
        log = str(self.call("/api/audit?limit=50")[1])
        self.assertIn("Made an invite link", log)
        self.assertNotIn(r["token"], log, "the link isn't in the audit log")

    def test_never_an_administrator_and_checked_choices(self):
        for body, why in (({"role": "admin", "days": 2}, "Administrator"), ({"role": "viewer", "days": 30}, "how long"),
                          ({"role": "viewer", "days": True}, "how long"), ({"role": "boss", "days": 2}, "Viewer")):
            st, r = self.call("/api/invites", body)
            self.assertEqual(st, 400, body)
            self.assertIn(why, r["error"])

    def test_the_role_comes_from_the_link_not_the_request(self):
        r = self.make(role="viewer")
        st, j = self.call("/api/invite/accept", {"invite": r["token"], "username": "kid", "password": "snowflakes9", "role": "admin"}, AWAY)
        self.assertEqual(st, 200)
        self.assertEqual(j["user"]["role"], "viewer")

    def test_a_taken_name_leaves_the_link_working(self):
        r = self.make()
        st, j = self.accept(r["token"], name="admin")
        self.assertEqual(st, 400)
        self.assertIn("taken", j["error"])
        self.assertEqual(self.accept(r["token"], name="mom2")[0], 200)

    def test_bad_names_and_passwords(self):
        r = self.make()
        self.assertEqual(self.accept(r["token"], name="Bad Name!")[0], 400)
        self.assertEqual(self.accept(r["token"], pw="short")[0], 400)
        self.assertEqual(self.accept(r["token"], pw=None)[0], 400)
        self.assertEqual(self.accept(r["token"])[0], 200, "still works after mistakes")

    def test_canceled_and_expired_links_dont_work(self):
        a, b = self.make(), self.make()
        self.assertEqual(self.call("/api/invites/cancel", {"id": a["id"]})[0], 200)
        self.assertEqual(self.call("/api/invite/check", {"invite": a["token"]}, AWAY)[0], 404)
        self.app.store.con.execute("UPDATE invites SET expires=?", (time.time() - 1,))
        self.assertEqual(self.accept(b["token"])[0], 404)
        self.assertEqual(self.call("/api/invites/cancel", {"id": a["id"]})[0], 404)

    def test_a_link_dies_with_its_administrator(self):
        self.call("/api/users", {"username": "dad", "role": "admin", "password": "porchlights2"})
        s = self.call("/api/login", {"username": "dad", "password": "porchlights2"}, PROXY)[1]["token"]
        st, r = self.call("/api/invites", {"role": "editor", "days": 1, "confirm_password": "porchlights2"},
                          {**PROXY, "X-Session": s})
        self.assertEqual(st, 200, r)
        self.assertEqual(self.call("/api/invites")[1][0]["by"], "dad")
        dad = next(u for u in self.call("/api/users")[1] if u["username"] == "dad")
        self.call("/api/users", {"id": dad["id"], "username": "dad", "role": "viewer"})
        self.assertEqual(self.accept(r["token"])[0], 404, "made by someone who's no longer an Administrator")

    def test_only_administrators_and_never_a_token(self):
        self.call("/api/users", {"username": "ed", "role": "editor", "password": "porchlights3"})
        s = self.call("/api/login", {"username": "ed", "password": "porchlights3"}, PROXY)[1]["token"]
        self.assertEqual(self.call("/api/invites", {"role": "viewer", "days": 2}, {**PROXY, "X-Session": s})[0], 403)
        self.assertEqual(self.call("/api/invites", None, {**PROXY, "X-Session": s})[0], 403)
        tok = self.token(role="admin")
        st, r = self.call("/api/invites", {"role": "viewer", "days": 2}, {**H, "Authorization": "Bearer " + tok})
        self.assertEqual(st, 403, r)

    def test_from_a_phone_it_asks_for_the_password_again(self):
        s = self.call("/api/login", {"password": "porchlights1"}, PROXY)[1]["token"]
        st, r = self.call("/api/invites", {"role": "viewer", "days": 2}, {**PROXY, "X-Session": s})
        self.assertEqual(st, 403)
        self.assertTrue(r.get("reauth"))

    def test_wrong_links_count_as_failed_sign_ins(self):
        for i in range(10):
            self.assertEqual(self.call("/api/invite/check", {"invite": ST.INVITE_PREFIX + "x" * 32}, AWAY)[0], 404)
        r = self.make()
        self.assertEqual(self.call("/api/invite/check", {"invite": r["token"]}, AWAY)[0], 429, "then a wait")
        self.assertEqual(self.accept(r["token"])[0], 429)

    def test_odd_requests(self):
        for inv in (None, 5, "", "elx_" + "a" * 30, ST.INVITE_PREFIX + "a" * 200, ["x"]):
            st, _ = self.call("/api/invite/check", {"invite": inv}, AWAY)
            self.assertEqual(st, 404, inv)
        st, _ = self.call("/api/invite/accept", {"invite": "x"}, {"Content-Type": "application/json"})
        self.assertEqual(st, 403, "the request header is needed, as for every change")

    def test_at_most_twenty_waiting(self):
        for _ in range(ST.INVITE_MAX):
            self.make()
        st, r = self.call("/api/invites", {"role": "viewer", "days": 2})
        self.assertEqual(st, 400)
        self.assertIn("Cancel some", r["error"])


class ReviewFixes(unittest.TestCase):
    def setUp(self):
        import tempfile, shutil
        from pathlib import Path
        self.d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.d, True)
        self.s = ST.Store(self.d)
        self.addCleanup(self.s.close)

    def test_1_no_invites_before_an_administrator(self):
        with self.assertRaises(ValueError):
            self.s.new_invite("viewer", 1, None)            # setup: no accounts yet
        self.assertEqual(self.s.users(), [])

    def test_1_nor_joining_once_none_is_left(self):
        a = self.s.save_user(None, "admin", "admin", password="porchlights1")
        inv = self.s.new_invite("viewer", 1, None)["token"]
        self.s.con.execute("UPDATE users SET disabled=1 WHERE id=?", (a["id"],))   # (as only a repair could)
        with self.assertRaises(LookupError):
            self.s.accept_invite(inv, "kid", "snowflakes9")

    def test_3_a_restored_backup_ends_the_links(self):
        self.s.save_user(None, "admin", "admin", password="porchlights1")
        inv = self.s.new_invite("viewer", 1, None)["token"]
        self.s.replace_users(self.s.export_users())
        self.assertIsNone(self.s.invite_info(inv))
        self.assertEqual(self.s.invites(), [])


class Race(unittest.TestCase):
    """Two people opening the same link at the same moment: one account."""

    def test_used_once_even_at_the_same_time(self):
        import tempfile, shutil
        from pathlib import Path
        d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, d, True)
        s = ST.Store(d)
        self.addCleanup(s.close)
        s.save_user(None, "admin", "admin", password="porchlights1")
        inv = s.new_invite("viewer", 1, None)["token"]
        got, errs = [], []
        go = threading.Barrier(4)

        def take(i):
            go.wait()
            try:
                got.append(s.accept_invite(inv, f"p{i}", "snowflakes9"))
            except LookupError as e:
                errs.append(e)
        ts = [threading.Thread(target=take, args=(i,)) for i in range(4)]
        [t.start() for t in ts]
        [t.join() for t in ts]
        self.assertEqual(len(got), 1, (got, errs))
        self.assertEqual(len(errs), 3)
        self.assertEqual(len(s.users()), 2)


if __name__ == "__main__":
    unittest.main()


try:
    from playwright.sync_api import sync_playwright
except ImportError:            # pragma: no cover
    sync_playwright = None
from tests.test_local43 import ServerBase   # noqa: E402


@unittest.skipIf(sync_playwright is None, "Playwright isn't installed")
class InvitePages(ServerBase):
    """The real pages: an Administrator makes a link; someone opens it."""

    def test_make_a_link_and_join_with_it(self):
        from eaveluxos.server import make_server
        self.app.store.save_user(None, "admin", "admin", password="porchlights1")
        self.app.store.save_secrets(local_login=True)          # this browser isn't trusted as the app computer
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
        errs = []
        a = br.new_context(viewport={"width": 1100, "height": 900}).new_page()
        a.on("pageerror", lambda e: errs.append(str(e)))
        a.goto(base)
        a.fill("#guser", "admin")
        a.fill("#gpw", "porchlights1")
        a.click("#gbtn")
        a.wait_for_selector("#top:not([hidden])")
        a.goto(base + "#access")
        a.wait_for_selector("#invbox [data-invmake]", state="attached")
        a.click("text=Invite someone")
        a.fill("#invnote", "Mom")
        a.select_option("#invrole", "editor")
        from unittest import mock
        p = mock.patch("eaveluxos.server.lan_addresses", lambda: [])     # review #2: no home-network address found
        p.start()
        self.addCleanup(p.stop)
        a.click("[data-invmake]")
        a.wait_for_selector("#reauth[open] input")                 # a change to accounts: the password again
        a.fill("#reauth input", "porchlights1")
        a.click("#reauth button.primary")
        a.wait_for_selector("#invbox .callout.ok code")
        url = a.inner_text("#invbox .callout.ok code")
        self.assertTrue(url.startswith(base + "#invite=elxi_"), url)     # the address this page is on
        self.assertIn("Mom", a.inner_text("#invbox"), "listed as waiting")
        inv = url.split("#invite=", 1)[1]

        b = br.new_context(viewport={"width": 390, "height": 800}).new_page()
        b.on("pageerror", lambda e: errs.append(str(e)))
        b.goto(base + "#invite=" + inv)
        b.wait_for_selector("#ibtn")
        self.assertIn("You're invited, Mom", b.inner_text("#main"))
        self.assertIn("Editor", b.inner_text("#main"))
        b.fill("#iuser", "mom")
        b.fill("#ipw", "snowflakes9")
        b.fill("#ipw2", "snowflakes8")
        b.click("#ibtn")
        b.wait_for_selector(".toast.bad")
        self.assertIn("aren't the same", b.inner_text("#toast"))
        b.fill("#ipw2", "snowflakes9")
        b.click("#ibtn")
        b.wait_for_selector("#top:not([hidden])")
        self.assertIn("mom", b.inner_text("#who"))
        self.assertIn("Editor", b.inner_text("#who"))
        self.assertNotIn("invite", b.url, "the link is gone from the address bar")

        c = br.new_context().new_page()                        # the same link again
        c.goto(base + "#invite=" + inv)
        c.wait_for_selector(".gate .callout.warn")
        self.assertIn("isn't valid any more", c.inner_text("#main"))
        c.click("[data-invskip]")
        c.wait_for_selector("#guser")
        self.assertEqual(errs, [])
