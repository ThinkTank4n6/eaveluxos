# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""4.45.35: two findings of a second program's audit of 4.45.32 that hold
(EL32-04, EL32-09), and the Server header (the owner's OWASP ZAP scan)."""
import http.client
import json
import os
import unittest
import urllib.error
from unittest import mock

from eaveluxos import api as A, controller as C
from eaveluxos.version import VERSION
from tests import test_roles
from tests.test_local43 import ServerBase


class StateFile(ServerBase):
    def setUp(self):
        super().setUp()
        self.app.local_commands(True)
        self.c = self.app.ctrl
        self.c.tick()

    def saved(self):
        with open(self.c.state_path, encoding="utf-8") as f:
            return json.load(f)

    def test_a_write_that_failed_is_tried_again(self):
        c = self.c
        c._save_state()
        c.last_on = "before"
        real = os.replace
        with mock.patch("os.replace", side_effect=OSError("the disk is full")):
            c.last_on = "after"
            c._save_state()                     # fails
        self.assertNotEqual(self.saved().get("last_on"), "after")
        self.assertFalse([n for n in os.listdir(os.path.dirname(c.state_path)) if n.endswith(".tmp")], "no half-written file left")
        self.assertIs(os.replace, real)
        c._save_state()                         # the same state: it used to be taken as saved already
        self.assertEqual(self.saved().get("last_on"), "after")

    def test_an_unchanged_state_isnt_written_again(self):
        c = self.c
        c._save_state()
        with mock.patch("os.replace", side_effect=AssertionError("written again")):
            c._save_state()


class CutOff(unittest.TestCase):
    def call(self, exc=None, read=None):
        api = A.TrimlightAPI("id", "secret") if hasattr(A, "TrimlightAPI") else None
        self.assertIsNotNone(api)

        class Resp:
            def __enter__(s):
                return s

            def __exit__(s, *a):
                return False

            def read(s):
                return read()

        class Opener:
            def open(s, req, timeout=None):
                if exc is not None:
                    raise exc
                return Resp()
        with mock.patch("urllib.request.build_opener", return_value=Opener()):
            return api._request_once("GET", "/v1/oauth/resources/devices")

    def test_an_answer_cut_off_part_way_is_a_network_error(self):
        def cut():
            raise http.client.IncompleteRead(b'{"code": 0, "pay', 40)
        with self.assertRaises(A.TrimlightError) as cm:
            self.call(read=cut)
        self.assertIn("Network error", str(cm.exception))
        self.assertIn("IncompleteRead", str(cm.exception))

    def test_other_broken_answers_too(self):
        for exc in (http.client.BadStatusLine("garbage"), http.client.RemoteDisconnected("closed"),
                    http.client.LineTooLong("header line")):
            with self.subTest(type(exc).__name__):
                with self.assertRaises(A.TrimlightError) as cm:
                    self.call(exc=exc)
                self.assertIn("Network error", str(cm.exception))

    def test_an_error_page_cut_off_keeps_its_http_code(self):
        class Body:
            def read(s):
                raise http.client.IncompleteRead(b"<html", 100)

            def close(s):
                pass
        err = urllib.error.HTTPError("https://x", 502, "Bad Gateway", {}, Body())
        with self.assertRaises(A.TrimlightError) as cm:
            self.call(exc=err)
        self.assertIn("HTTP 502", str(cm.exception))

    def test_what_is_a_trimlight_error_for_the_callers(self):
        self.assertFalse(issubclass(http.client.IncompleteRead, (OSError, ValueError)), "why it escaped")
        self.assertTrue(issubclass(http.client.IncompleteRead, http.client.HTTPException))


class ManyConnections(test_roles.Roles):
    def test_new_connections_can_wait_their_turn(self):
        import threading
        from eaveluxos import server
        self.assertGreaterEqual(server._Server.request_queue_size, 64, "Python's own default is 5")
        self.assertIsInstance(self.srv, server._Server)
        res, errs = [], []

        def one():
            try:
                res.append(self.call("/api/session", hdr=test_roles.PROXY)[0])
            except Exception as e:
                errs.append(repr(e))
        ts = [threading.Thread(target=one) for _ in range(60)]
        [t.start() for t in ts]
        [t.join(30) for t in ts]
        self.assertEqual(errs, [], "none reset")
        self.assertEqual(res, [200] * 60)


class ServerHeader(test_roles.Roles):
    def header(self, path, hdr=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        try:
            c.request("GET", path, headers=hdr or {})
            r = c.getresponse()
            r.read()
            return r.status, r.getheader("Server")
        finally:
            c.close()

    def test_no_version_in_the_server_header(self):
        for path, hdr in (("/", None), ("/api/session", test_roles.PROXY), ("/api/nope", test_roles.PROXY), ("/app.js", None)):
            with self.subTest(path):
                st, server = self.header(path, hdr)
                self.assertEqual(server, "EaveLuxOS")
                self.assertNotIn(VERSION, server)
                self.assertNotIn("Python", server)

    def test_a_refused_host_and_an_unknown_method_dont_say_it_either(self):
        st, server = self.header("/", {"Host": "evil.example"})
        self.assertEqual((st, server), (421, "EaveLuxOS"))
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        try:
            c.request("TRACE", "/")
            r = c.getresponse()
            body = r.read()
            self.assertNotIn(VERSION.encode(), body + (r.getheader("Server") or "").encode())
            self.assertNotIn(b"Python", body + (r.getheader("Server") or "").encode())
        finally:
            c.close()


for _n in dir(test_roles.Roles):            # (its own tests aren't run a second time from here)
    if _n.startswith("test_") and _n not in ServerHeader.__dict__:
        setattr(ServerHeader, _n, None)
    if _n.startswith("test_") and _n not in ManyConnections.__dict__:
        setattr(ManyConnections, _n, None)


if __name__ == "__main__":
    unittest.main()
