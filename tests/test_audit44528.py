# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""4.45.28: the second audit's findings about privacy and about what the
app takes from the network, each tried here first.

 EL-06  While an automation started by someone arriving ran, a Viewer was
        sent its name and its pattern in the lights' status.
 EL-07  The support report left out "every address" of the 1.2.3.4 kind
        only, and kept this computer's folders and user name.
 EL-12  (the parts that held) The camera's password could go to a proxy;
        2 MB was read from anyone not signed in; a request with two
        lengths, or cut short, was taken."""
import copy
import getpass
import json
import socket
import subprocess
import sys
import threading
import time
import unittest
import urllib.request
from pathlib import Path
from unittest import mock

from eaveluxos import camcheck, server
from eaveluxos.server import make_server
from tests import test_review44516 as base
from tests import test_roles
from tests.test_local43 import ServerBase

HERE = Path(__file__).resolve().parent


class WhoCameHome(base.Viewers):
    def status(self, who):
        st, s = self.call("/api/status", hdr=self.login(who))
        self.assertEqual(st, 200)
        return s

    def test_el06_the_standalone_repro(self):
        run = lambda *a: subprocess.run([sys.executable, str(HERE / "repro_min_viewer_sees_welcome_home.py"), *a],
                                        capture_output=True, text=True, timeout=30).stdout
        self.assertTrue(run().startswith("BUG"))
        self.assertTrue(run("--fixed").startswith("OK"))

    def test_el06_a_viewer_isnt_sent_what_an_arrival_started(self):
        self.app.presence_set("Sam", "home", "set by hand")
        time.sleep(0.3)
        s = self.status("guest")
        self.assertTrue(s["flash"]["active"], "it is running")
        self.assertTrue(s["target"]["on"], "and a Viewer still sees that the lights are on")
        self.assertEqual((s["flash"]["label"], s["target"]["effect"], s["target"]["source"], s["target"]["effect_key"]),
                         ("An automation", "An automation", "An automation", None))
        for word in ("Welcome home", "Porch", "Sam"):
            self.assertNotIn(word, json.dumps(s))

    def test_el06_editors_and_administrators_still_see_it(self):
        self.app.presence_set("Sam", "home", "set by hand")
        time.sleep(0.3)
        for who in ("helper", "owner"):
            s = self.status(who)
            self.assertEqual(s["flash"]["label"], "Welcome home", who)
            self.assertIn("Welcome home", s["target"]["effect"], who)

    def test_el06_a_flash_nobodys_arrival_started_is_shown_as_before(self):
        self.app.ctrl.start_flash(seconds=60, effect=next(iter(self.app.ctrl.cfg.effects.values())), label="Flyers scored!", kind="score")
        s = self.status("guest")
        self.assertEqual(s["flash"]["label"], "Flyers scored!")
        self.assertFalse(s["flash"]["private"])

    def test_el06_one_controllers_part_too(self):
        st = {"events": [1], "flash": {"active": False, "label": None, "private": False},
              "target": {"on": True, "effect": "Front: Welcome home \u00b7 Porch \u00b7 Back: Warm", "effect_key": "each", "source": "Evening",
                         "parts": {"d1": {"on": True, "effect": "Welcome home \u00b7 Porch", "manual": True, "private": True},
                                   "d2": {"on": True, "effect": "Warm", "manual": False}}}}
        keep = copy.deepcopy(st)
        got = server.viewer_view("/api/status", st)
        self.assertEqual(st, keep, "what was given is never changed")
        self.assertNotIn("Welcome home", json.dumps(got))
        self.assertEqual(got["target"]["parts"]["d2"]["effect"], "Warm")
        self.assertEqual(got["target"]["parts"]["d1"]["effect"], "An automation")
        self.assertEqual(got["target"]["source"], "Evening")

    def test_el06_the_controller_marks_what_an_arrival_started(self):
        c = self.app.ctrl
        eff = next(iter(c.cfg.effects.values()))
        self.assertTrue(c.start_flash(seconds=60, effect=eff, label="X", kind="automation", private=True))
        self.assertTrue(c.flash["private"])
        dev = c.devices[0]["deviceId"]
        c.flash_one(dev, eff, 30, private=True)
        self.assertTrue(c.dev_override[dev].get("private"))
        c.flash_one(dev, eff, 30)
        self.assertFalse(c.dev_override[dev].get("private"))
        src = (HERE.parent / "eaveluxos" / "server.py").read_text(encoding="utf-8")
        self.assertEqual(src.count("private=automations.is_private(a)"), 4, "both actions, on one controller or all")


for _name in dir(base.Viewers):          # only this class's own tests: the ones it inherits run in their own file
    if _name.startswith("test_"):
        setattr(WhoCameHome, _name, None)


class Report(ServerBase):
    def text_of(self, note):
        self.app.ctrl.note(note)
        return self.app.support_report()["recent_events"][0]["text"]

    def test_el07_every_kind_of_address(self):
        for said, kept in (("Refused webhook from fd12:3456::99 (bad token)", "Refused webhook from [address] (bad token)"),
                           ("from 2001:db8::1/64 and ::1 and ::ffff:10.0.0.7", "from [address] and [address] and [address]"),
                           ("on fe80::1ff:fe23:4567:890a%eth0 now", "on [address] now"),
                           ("adapter 00:1A:2B:3C:4D:5E, also 00-1a-2b-3c-4d-5e", "adapter [hardware address], also [hardware address]"),
                           ("at 10.168.168.35 still", "at [address] still")):
            with self.subTest(said):
                self.assertEqual(self.text_of(said), kept)

    def test_el07_times_and_ratios_arent_addresses(self):
        for said in ("Lights on at 10:30:15, off at 1:05", "ratio 16:9 at 12:00", "bulbs 1-50: red"):
            with self.subTest(said):
                self.assertEqual(self.text_of(said), said)

    def test_el07_this_computers_folders_and_user(self):
        home, who = str(Path.home()), getpass.getuser()
        got = self.text_of(f"[Errno 13] Permission denied: '{self.app.store.dir}/eaveluxos.db'; see {home}/notes.txt")
        self.assertNotIn(str(self.app.store.dir), got)
        self.assertNotIn(home, got)
        self.assertIn("'[folder]/eaveluxos.db'", got)
        if len(who) >= 3:
            self.assertEqual(self.text_of(f"started by {who} at login"), "started by [user] at login")

    def test_el07_it_says_what_it_keeps(self):
        r = self.app.support_report()
        self.assertIn("folders and user name", r["left_out"])
        self.assertIn("patterns, rules, automations and zones", r["kept"])
        js = (HERE.parent / "eaveluxos" / "static" / "app.js").read_text(encoding="utf-8")
        self.assertNotIn("addresses or names in it", js)
        self.assertEqual(js.count("no names of people or controllers"), 2)


class Camera(unittest.TestCase):
    def test_el12_never_through_a_proxy(self):
        seen = []

        def build(*handlers):
            seen.extend(handlers)
            raise camcheck.CameraError("stop here")
        with mock.patch.object(camcheck, "_home_host"), mock.patch.object(camcheck.urllib.request, "build_opener", build), \
                mock.patch.dict("os.environ", {"HTTP_PROXY": "http://proxy.example:3128", "http_proxy": "http://proxy.example:3128"}):
            with self.assertRaises(camcheck.CameraError):
                camcheck.fetch("http://192.168.1.60/snap.jpg", "viewer", "secret")
        proxies = [h for h in seen if isinstance(h, urllib.request.ProxyHandler)]
        self.assertEqual(len(proxies), 1)
        self.assertEqual(proxies[0].proxies, {})


class Bodies(ServerBase):
    call, add, login = test_roles.Roles.call, test_roles.Roles.add, test_roles.Roles.login

    def setUp(self):
        super().setUp()
        self.srv = make_server(self.app, "127.0.0.1", 0)
        self.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.addCleanup(self.srv.server_close)
        self.addCleanup(self.srv.shutdown)
        self.add("owner", "admin")

    def raw(self, head: str, body: bytes = b"", half_close=False) -> int:
        with socket.create_connection(("127.0.0.1", self.port), timeout=10) as s:
            s.sendall(head.encode() + body)
            if half_close:
                s.shutdown(socket.SHUT_WR)
            got = b""
            while b"\r\n" not in got:
                more = s.recv(4096)
                if not more:
                    break
                got += more
        return int(got.split()[1]) if got else 0

    HEAD = ("POST /api/login HTTP/1.1\r\nHost: 127.0.0.1\r\nX-Requested-With: eaveluxos\r\n"
            "X-Forwarded-For: 203.0.113.66\r\nContent-Type: application/json\r\n")

    def test_el12_someone_not_signed_in_sends_little(self):
        big = {"username": "owner", "password": "x" * 100_000}
        self.assertEqual(self.call("/api/login", big, test_roles.PROXY)[0], 413)
        self.assertEqual(server.UNSIGNED_BODY_MAX, 64_000)
        ok = {"username": "owner", "password": "password-xxxx", "device": "y" * 50_000}
        self.assertEqual(self.call("/api/login", ok, test_roles.PROXY)[0], 200, "under the limit is read as before")

    def test_el12_signed_in_or_on_this_computer_as_before(self):
        h = self.login("owner")
        st, r = self.call("/api/password", {"current": "wrong", "new": "z" * 100_000}, h)
        self.assertNotEqual(st, 413, r)
        st, r = self.call("/api/users", {"username": "x" * 100_000, "role": "viewer", "password": "password-xxxx"})
        self.assertNotEqual(st, 413, r)

    def test_el12_two_lengths_are_refused(self):
        body = b'{"username":"owner","password":"password-xxxx"}'
        self.assertEqual(self.raw(self.HEAD + f"Content-Length: {len(body)}\r\nContent-Length: 5\r\n\r\n", body), 400)
        self.assertEqual(self.raw(self.HEAD + f"Content-Length: +{len(body)}\r\n\r\n", body), 400)
        self.assertEqual(self.raw(self.HEAD + f"Content-Length: {len(body)}\r\n\r\n", body), 200, "one length, in digits")

    def test_el12_a_request_cut_short_is_refused(self):
        self.assertEqual(self.raw(self.HEAD + "Content-Length: 60\r\n\r\n", b'{"username":', half_close=True), 400)
        self.assertEqual(self.app.fails.get("203.0.113.66", []), [], "and isn't counted as a wrong password")


if __name__ == "__main__":
    unittest.main()
