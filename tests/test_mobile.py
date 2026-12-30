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
from eaveluxos import secretbox  # noqa: E402
from eaveluxos.store import Store  # noqa: E402
from eaveluxos_mobile import local  # noqa: E402


class PretendKey:
    """Stands in for the phone's key: not encryption, only another form."""
    def __init__(self, n):
        self.n = n

    def encrypt(self, nonce, data, name):
        return bytes(b ^ self.n ^ 0x80 for b in name + b"|" + data)

    def decrypt(self, nonce, data, name):
        plain = bytes(b ^ self.n ^ 0x80 for b in data)
        if not plain.startswith(name + b"|"):
            raise ValueError
        return plain[len(name) + 1:]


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

    def test_secrets_are_encrypted_with_the_phones_key(self):
        """Also one an earlier build saved readable; another phone's key opens nothing."""
        d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, d, ignore_errors=True)
        self.addCleanup(setattr, secretbox, "PHONE_KEY", None)
        st = Store(d)
        st.con.execute("INSERT INTO secrets VALUES('client_secret', '\"readable-1234\"')")
        st.close()
        for key, found, warned in ((PretendKey(1), "readable-1234", False), (PretendKey(2), None, True)):
            secretbox.PHONE_KEY = key
            st = Store(d)
            self.assertEqual((st.secrets.get("client_secret"), any("can only be read" in w for w in st.warnings)), (found, warned))
            self.assertFalse(any("unencrypted" in w for w in st.warnings))
            st.close()
            for f in d.rglob("*"):
                self.assertFalse(f.is_file() and b"readable-1234" in f.read_bytes(), f)
        self.assertFalse(list(d.rglob("secret.key")), "no key beside the data")

    def test_a_phone_without_its_key_store_doesnt_start(self):
        with mock.patch.object(local, "phone_key", side_effect=OSError("no")), self.assertRaises(OSError):
            local.Phone(self.dir)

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
