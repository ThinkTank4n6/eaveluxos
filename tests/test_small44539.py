# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""4.45.39: what stays on the server and what the browser keeps (the audit
Chris asked for on Dec 28), a second new device within the minute, Start
automatically on a Raspberry Pi started outside a login (John, Dec 28), and
the nightly test run."""
import json
import re
import threading
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from eaveluxos import autostart
from eaveluxos.server import make_server
from tests import test_local43, test_roles, test_signin44538

ROOT = Path(__file__).resolve().parent.parent
STATIC = ROOT / "eaveluxos" / "static"


class SecretsStayOnTheServer(test_local43.ServerBase):
    """Every address the app answers is asked, as each kind of account, with
    made-up secrets saved first; none may come back."""

    SECRETS = {"ai_key": "sk-CANARY-AIKEY-1234567890", "calendar_url": "https://calendar.example/CANARY-CAL-abcdef/basic.ics",
               "camera_url": "https://10.0.0.9/CANARY-CAMURL", "camera_password": "CANARY-CAMPW-zzz",
               "mqtt_password": "CANARY-MQTT-yyy", "webhook_token": "CANARY-WEBHOOK-xxxxxxxxxxxxxxxx"}
    # Shown on purpose, to an Administrator only, because they have to be
    # copied somewhere: the webhook address into the other service, the alert
    # topic into the phone's ntfy app, the Client ID as Trimlight lists it.
    SHOWN_TO_AN_ADMINISTRATOR = {("/api/account", "client_id"), ("/api/account", "webhook_token"), ("/api/alerts", "topic")}

    def setUp(self):
        super().setUp()
        self.app.alerts.send_raw = lambda *a: None          # (nothing leaves this computer)
        st = self.app.store
        st.save_secrets(**self.SECRETS)
        self.app.alerts.update({"enabled": True, "topic": "CANARY-TOPIC-eaveluxos-123456"})
        self.cans = {**self.SECRETS, "topic": "CANARY-TOPIC-eaveluxos-123456",
                     "client_id": st.secrets["client_id"], "client_secret": st.secrets["client_secret"]}
        srv = make_server(self.app, "127.0.0.1", 0)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        self.port = srv.server_address[1]

    def call(self, path, body=None, hdr=test_roles.H):
        r = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}",
                                   data=None if body is None else json.dumps(body).encode(), headers=hdr)
        try:
            with urllib.request.urlopen(r, timeout=20) as x:
                return x.status, x.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode("utf-8", "replace")

    def test_no_answer_holds_a_secret(self):
        who = {"this computer": test_roles.H}
        for name, role in (("owner", "admin"), ("ed", "editor"), ("vi", "viewer")):
            self.assertEqual(self.call("/api/users", {"username": name, "role": role, "password": "password-xxxx"})[0], 200)
            st, r = self.call("/api/login", {"username": name, "password": "password-xxxx", "device_id": "a" * 48}, test_roles.PROXY)
            self.assertEqual(st, 200, r)
            token = json.loads(r)["token"]
            who[role] = {**test_roles.PROXY, "X-Session": token}
            self.cans[f"the session of {name}"] = token
        for n, (h,) in enumerate(self.app.store.con.execute("SELECT password_hash FROM users")):
            self.cans[f"password hash {n}"] = h
        paths = sorted(set(re.findall(r'"(/api/[a-z_/0-9]+)"', (ROOT / "eaveluxos" / "server.py").read_text(encoding="utf-8"))))
        self.assertGreater(len(paths), 120, "the app's addresses were found")
        found = set()
        for role, hdr in who.items():
            for p in paths:
                body = self.call(p, hdr=hdr)[1]
                for what, value in self.cans.items():
                    if value in body and value != hdr.get("X-Session"):
                        found.add((p, what, role))
        self.assertEqual({(p, w) for p, w, _ in found}, self.SHOWN_TO_AN_ADMINISTRATOR)
        self.assertEqual({r for _, _, r in found}, {"admin", "this computer"}, "never to an Editor or a Viewer")


class WhatTheBrowserKeeps(unittest.TestCase):
    """Every name the pages keep something under in the browser. A new one
    fails here until it is added, with a look at what is kept under it."""

    KEPT = {"TOKEN_KEY": "the sign-in token (see the note in app.js: not a cookie, which every port on the computer would get)",
            "oldKey": "the sign-in token under the app's two earlier names, moved once and removed",
            "DEVICE_KEY": "this browser's random name for the new-device check (4.45.38)",
            "'elx-theme'": "light or dark", "'elx-update-hidden'": "the version whose update bar was closed",
            "'elx-install-hidden'": "the install bar was closed", "'elx.start'": "the installed app's start page",
            "'elx:' + k": "how the Patterns list is sorted and which folder is open",
            "'fold:' + key": "a section folded or open", "'fold:' + f.f": "the same", "'fold:' + f.dataset.fold": "the same",
            "'fold:people'": "the same", "'linkopts'": "Music from this computer: input, pattern, sensitivity",
            "'elx-me'": "which person this phone belongs to (arriving and leaving)",
            "KEY": "which What's new notes were read", "STUDIO_KEY": "a show being put together in the studio"}

    def test_the_list_is_complete_and_nothing_else_is_used(self):
        used = set()
        for f in sorted(STATIC.glob("*.js")):
            src = f.read_text(encoding="utf-8")
            used |= {m.group(1).strip() for m in re.finditer(r"localStorage\.(?:getItem|setItem|removeItem)\(\s*([^,)]+)", src)}
            self.assertIsNone(re.search(r"localStorage(?!\.(?:getItem|setItem|removeItem)\()", src), f.name)
            for other in ("sessionStorage", "document.cookie", "indexedDB"):
                self.assertNotIn(other, src, f.name)
        self.assertEqual(used, set(self.KEPT))

    def test_the_names_behind_the_constants_are_the_ones_listed(self):
        app = (STATIC / "app.js").read_text(encoding="utf-8")
        self.assertIn("const TOKEN_KEY = 'eaveluxos_session';", app)
        self.assertIn("const DEVICE_KEY = 'elx_device';", app)
        self.assertIn("const STUDIO_KEY = 'elx-studio';", (STATIC / "studio.js").read_text(encoding="utf-8"))
        self.assertIn("const KEY = 'elx.seen';", (STATIC / "tutorials.js").read_text(encoding="utf-8"))

    def test_the_offline_copy_never_keeps_an_answer(self):
        sw = (STATIC / "sw.js").read_text(encoding="utf-8")
        self.assertIn("if (url.pathname.includes('/api/')) return;", sw)


class TwoNewDevices(test_signin44538.Base):
    def test_a_second_new_device_within_the_minute_is_reported_too(self):
        self.add("owner", "admin")
        self.sign_in("owner", test_signin44538.DEV_A)
        self.sign_in("owner", test_signin44538.DEV_B)
        end = time.monotonic() + 3
        while len(self.sent) < 2 and time.monotonic() < end:
            time.sleep(0.02)
        self.assertEqual(len(self.sent), 2, "4.45.38 sent one: the second was held back by the one-a-minute limit")

    def test_the_same_two_again_are_not_news(self):
        self.add("owner", "admin")
        for d in (test_signin44538.DEV_A, test_signin44538.DEV_B):
            self.sign_in("owner", d)
        self.alerts()
        time.sleep(0.2)
        self.sent.clear()
        for d in (test_signin44538.DEV_A, test_signin44538.DEV_B):
            self.sign_in("owner", d)
        self.assertEqual(self.alerts(), [])


class StartAutomaticallyOutsideALogin(unittest.TestCase):
    def test_the_logins_folder_is_named_when_it_is_missing_and_there(self):
        env = autostart._user_bus_env({"PATH": "/usr/bin"}, uid=1000, isdir=lambda p: p == "/run/user/1000")
        self.assertEqual(env, {"PATH": "/usr/bin", "XDG_RUNTIME_DIR": "/run/user/1000"})

    def test_one_already_set_is_left_alone(self):
        env = autostart._user_bus_env({"XDG_RUNTIME_DIR": "/somewhere"}, uid=1000, isdir=lambda p: True)
        self.assertEqual(env["XDG_RUNTIME_DIR"], "/somewhere")

    def test_with_no_such_folder_nothing_is_made_up(self):
        self.assertEqual(autostart._user_bus_env({"PATH": "/usr/bin"}, uid=1000, isdir=lambda p: False), {"PATH": "/usr/bin"})

    def test_the_callers_environment_is_not_changed(self):
        mine = {"PATH": "/usr/bin"}
        autostart._user_bus_env(mine, uid=1000, isdir=lambda p: True)
        self.assertEqual(mine, {"PATH": "/usr/bin"})

    def test_registering_and_unregistering_use_it(self):
        src = (ROOT / "eaveluxos" / "autostart.py").read_text(encoding="utf-8")
        calls = re.findall(r'subprocess\.run\(\["systemctl", "--user", "(?:enable|disable)"[^\n]*\n?[^\n]*', src)
        self.assertEqual(len(calls), 3)
        for c in calls:
            self.assertIn("env=_user_bus_env()", c)


class ReleaseWaitsForTests(unittest.TestCase):
    """4.45.40 (EL39-02): nothing is built unless Tests passed on that commit."""
    WF = (ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")

    def test_the_build_needs_it(self):
        self.assertIn("  build:\n    needs: [test, tested]\n", self.WF)
        self.assertRegex(self.WF, r"(?m)^  publish:\n    needs: build$")

    def test_it_asks_about_this_commit_and_counts_only_passes(self):
        job = self.WF.split("  tested:\n")[1].split("  build:\n")[0]
        self.assertIn("actions/workflows/tests.yml/runs?head_sha=$GITHUB_SHA", job)
        self.assertIn('select(.head_sha == env.GITHUB_SHA and .conclusion == "success")', job)
        self.assertIn("exit 1", job)
        self.assertIn("      actions: read\n", job)
        self.assertNotIn("uses:", job, "no code is checked out or run for it")


class Nightly(unittest.TestCase):
    def test_the_tests_also_run_every_night(self):
        wf = (ROOT / ".github" / "workflows" / "tests.yml").read_text(encoding="utf-8")
        self.assertRegex(wf, r'(?m)^  schedule:\n    - cron: "\d+ \d+ \* \* \*"$')


if __name__ == "__main__":
    unittest.main()
