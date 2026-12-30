# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""The phone apps' own part (mobile/): EaveLuxOS answering only the app's
window, leaving the lights alone until asked, and coming back after iOS took
its listening socket."""
import http.client
import os
import shutil
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "mobile" / "src"))
from eaveluxos_mobile import local  # noqa: E402


class PhoneTests(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir, ignore_errors=True)
        # (patch.dict also takes back what Phone sets)
        for p in (mock.patch.dict(os.environ, {"EAVELUXOS_BACKGROUND": "0"}), mock.patch.object(local, "CHECK_EVERY", 0.1)):
            p.start()
            self.addCleanup(p.stop)
        self.phone = local.Phone(self.dir)
        self.addCleanup(self.stop)

    def stop(self):
        self.phone.closing.set()
        self.phone.server.shutdown()
        self.phone.server.server_close()

    def ask(self, path, method="GET", **headers):
        c = http.client.HTTPConnection(local.HOST, self.phone.port, timeout=5)
        try:
            c.request(method, path, headers=headers)
            r = c.getresponse()
            r.read()
            return r
        finally:
            c.close()

    def test_only_the_apps_window_is_answered(self):
        for method, path in (("GET", "/"), ("GET", "/api/settings"), ("POST", "/api/action"), ("GET", "/?key=wrong"),
                             ("GET", "/api/settings?key=" + self.phone.key)):
            self.assertEqual(self.ask(path, method).status, 403, (method, path))
        self.assertEqual(self.ask("/", Cookie=f"{local.COOKIE}=wrong").status, 403)
        r = self.ask("/?key=" + self.phone.key)
        self.assertEqual((r.status, r.getheader("Location")), (303, "/"))
        cookie = r.getheader("Set-Cookie").split(";")[0]
        self.assertEqual(self.ask("/api/settings", Cookie=cookie).status, 200)

    def test_the_lights_are_left_alone_until_resumed(self):
        self.assertIn("since", self.phone.app.store.settings["paused"])

    def test_the_page_comes_back_on_the_same_port(self):
        port, first = self.phone.port, self.phone.server
        first.shutdown()
        first.server_close()
        end = time.monotonic() + 20
        while self.phone.server is first and time.monotonic() < end:
            time.sleep(0.05)
        self.assertIsNot(self.phone.server, first)
        self.assertTrue(self.phone.answers())
        self.assertEqual(self.phone.port, port)


if __name__ == "__main__":
    unittest.main()
