# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""4.45.22: an audit of the whole program (security first). What it found,
most serious first:

 1. A page of another website, open on the app computer, could make the
    app read the controller as often as it liked.
 2. The six-digit setup code could be worked through from many addresses.
 3. A Viewer could list who lives here (Setup > This phone).
 4. Every job of the release build could write to the repository."""
import copy
import json
import subprocess
import sys
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

from eaveluxos.server import make_server
from tests.test_local43 import ServerBase

HERE = Path(__file__).resolve().parent
OUTSIDE = {"X-Forwarded-For": "203.0.113.9"}        # not "this computer"


class Web(ServerBase):
    def setUp(self):
        super().setUp()
        self.srv = make_server(self.app, "127.0.0.1", 0)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.addCleanup(self.srv.server_close)
        self.addCleanup(self.srv.shutdown)
        self.base = f"http://127.0.0.1:{self.srv.server_address[1]}"

    def ask(self, path, headers=None, body=None):
        h = dict(headers or {})
        data = None
        if body is not None:
            data = json.dumps(body).encode()
            h.setdefault("X-Requested-With", "eaveluxos")
            h["Content-Type"] = "application/json"
        req = urllib.request.Request(self.base + path, headers=h, data=data, method="POST" if body is not None else "GET")
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                raw = r.read()
                return r.status, (json.loads(raw) if raw[:1] in (b"{", b"[") else raw)
        except urllib.error.HTTPError as e:
            raw = e.read()
            return e.code, (json.loads(raw) if raw[:1] == b"{" else raw)


class OtherSites(Web):
    def test_1_a_page_of_another_website_gets_no_answer_and_reads_nothing(self):
        with mock.patch.object(self.app, "local_state", return_value={"ok": True}) as read:
            for site in ("cross-site", "same-site", "CROSS-SITE"):
                with self.subTest(site), self.assertLogs("eaveluxos", "WARNING"):
                    code, out = self.ask("/api/local?fresh=1", {"Sec-Fetch-Site": site})
                    self.assertEqual(code, 403)
                    self.assertIn("another website", out["error"])
            self.assertEqual(read.call_count, 0, "the controller wasn't read")
            # this app's own page, an address typed or bookmarked, and programs that aren't browsers
            for site in ("same-origin", "none", None):
                with self.subTest(site):
                    code, _ = self.ask("/api/local?fresh=1", {"Sec-Fetch-Site": site} if site else {})
                    self.assertEqual(code, 200)
            self.assertEqual(read.call_count, 3)

    def test_1_every_get_under_api_is_covered_not_a_list_of_them(self):
        for path in ("/api/status", "/api/settings", "/api/safety/timers?fresh=1", "/api/export", "/api/session"):
            with self.subTest(path), self.assertLogs("eaveluxos", "WARNING"):
                self.assertEqual(self.ask(path, {"Sec-Fetch-Site": "cross-site"})[0], 403)

    def test_1_changes_too(self):
        with self.assertLogs("eaveluxos", "WARNING"):
            code, _ = self.ask("/api/action", {"Sec-Fetch-Site": "cross-site"}, {"action": "off"})
        self.assertEqual(code, 403)
        self.assertEqual(self.F.STATE["log"], [], "nothing was sent to the lights")

    def test_1_the_page_itself_and_webhooks_are_as_before(self):
        code, page = self.ask("/", {"Sec-Fetch-Site": "cross-site"})          # a link from another site opens the app
        self.assertEqual(code, 200)
        self.assertIn(b"<main", page)
        self.app.store.save_secrets(webhook_token="h" * 32)
        code, out = self.ask("/api/hook/status", {"Sec-Fetch-Site": "cross-site", "X-Token": "h" * 32})
        self.assertEqual(code, 200, "a webhook answers by its token alone")
        self.assertIn("on", out)

    def test_1_the_standalone_repro(self):
        for args, want in (([], "BUG"), (["--fixed"], "OK")):
            out = subprocess.run([sys.executable, str(HERE / "repro_min_other_site_reads.py"), *args],
                                 capture_output=True, text=True, timeout=60).stdout
            self.assertTrue(out.startswith(want), out)
            self.assertTrue(out.isascii())


class SetupCode(Web):
    def setUp(self):
        super().setUp()
        s = copy.deepcopy(self.app.store.settings)
        s["setup_done"] = False
        self.app.store.save_settings(s)

    def try_code(self, code, n=0):
        return self.ask("/api/login", {"X-Forwarded-For": f"203.0.113.{n % 250 + 1}"}, {"code": code})

    def test_2_twenty_wrong_tries_from_anywhere_and_the_code_is_replaced(self):
        st = self.app.store
        first = st.setup_code
        wrong = "000000" if first != "000000" else "111111"
        with mock.patch("eaveluxos.server.time.sleep"):
            for n in range(st.SETUP_CODE_TRIES - 1):
                self.assertEqual(self.try_code(wrong, n)[0], 403)        # each from another address
            self.assertEqual(st.setup_code, first, "not before the twentieth")
            with self.assertLogs("eaveluxos", "WARNING") as logs:
                self.assertEqual(self.try_code(wrong, 99)[0], 403)
        self.assertNotEqual(st.setup_code, first)
        self.assertTrue(any(st.setup_code in line for line in logs.output), "the owner can read the new one in the log")
        self.assertEqual(self.try_code(first, 100)[0], 403, "the old code is finished")
        code, out = self.try_code(st.setup_code, 101)
        self.assertEqual(code, 200)
        self.assertTrue(out["token"])

    def test_2_a_right_code_among_a_few_wrong_ones_still_works(self):
        st = self.app.store
        wrong = "000000" if st.setup_code != "000000" else "111111"
        with mock.patch("eaveluxos.server.time.sleep"):
            for n in range(3):
                self.try_code(wrong, n)
        self.assertEqual(self.try_code(st.setup_code, 50)[0], 200)

    def test_2_account_sign_ins_arent_counted(self):
        st = self.app.store
        st.save_user(None, "owner", "admin", password="correct horse battery 9")
        first = st.setup_code
        with mock.patch("eaveluxos.server.time.sleep"):
            for n in range(25):
                self.ask("/api/login", {"X-Forwarded-For": f"203.0.113.{n + 1}"}, {"username": "owner", "password": "no"})
        self.assertEqual(st.setup_code, first)


class WhoLivesHere(Web):
    def test_3_a_viewer_isnt_told(self):
        st = self.app.store
        s = copy.deepcopy(st.settings)
        s["presence"] = {"people": ["Zebulon"]}
        self.app.save_settings(s)
        tok = {}
        for name, role in (("ad", "admin"), ("vw", "viewer"), ("ed", "editor")):
            tok[role] = st.new_session("t", st.save_user(None, name, role, password="correct horse battery 9")["id"])
        code, out = self.ask("/api/phone", {**OUTSIDE, "X-Session": tok["viewer"]})
        self.assertEqual((code, out["people"]), (200, []))
        self.assertTrue(out["port"], "the rest of Setup > This phone is as before")
        for role in ("editor", "admin"):
            self.assertEqual(self.ask("/api/phone", {**OUTSIDE, "X-Session": tok[role]})[1]["people"], ["Zebulon"])
        # nowhere else either: every GET a Viewer is answered
        import re
        src = (HERE.parent / "eaveluxos" / "server.py").read_text(encoding="utf-8")
        for path in sorted(set(re.findall(r'"(/api/[a-z0-9_/]+)"', src))):
            code, out = self.ask(path, {**OUTSIDE, "X-Session": tok["viewer"]})
            if code == 200:
                self.assertNotIn("Zebulon", json.dumps(out) if not isinstance(out, bytes) else out.decode("latin-1"), path)


class Release(unittest.TestCase):
    def test_4_only_the_publishing_job_can_write_to_the_repository(self):
        wf = (HERE.parent / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
        top = wf.split("\njobs:")[0]
        self.assertIn("permissions:\n  contents: read", top)
        self.assertNotIn("contents: write", top)
        jobs = wf.split("\njobs:")[1]
        self.assertEqual(jobs.count("contents: write"), 1)
        publish = jobs.split("\n  publish:")[1].split("\n  container:")[0]
        self.assertIn("contents: write", publish)
        self.assertIn("softprops/action-gh-release", publish)


if __name__ == "__main__":
    unittest.main()
