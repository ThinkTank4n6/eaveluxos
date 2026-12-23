# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""4.45.30: the two tests that failed on GitHub's Mac for 4.45.29.

 1. An HTTP error from Trimlight's cloud whose text couldn't be read (the
    connection was closed after the first line) went out as the failure
    to read it, not as the HTTP error: nothing treated it as an answer
    from Trimlight. On Linux and Windows the text read as empty; a Mac
    reports the closed connection.
 2. The music test that waits for the pace to drop never saw it drop on a
    slow runner (the test's fault; see tests/test_music413.py).
 3. Not a failure, but in the same log: saving the Home Assistant settings
    while the connection was being read logged a traceback."""
import io
import unittest
import urllib.error
from unittest import mock

from eaveluxos import api as A


class Closed(io.BytesIO):
    def read(self, *a):
        raise ConnectionResetError(54, "Connection reset by peer")


class Opener:
    def __init__(self, fp):
        self.fp = fp

    def open(self, req, timeout=None):
        raise urllib.error.HTTPError(req.full_url, 302, "Found", {}, self.fp)


class ErrorText(unittest.TestCase):
    def api(self):
        a = A.TrimlightAPI("id", "secret", base_url="http://127.0.0.1:9")
        a.read_retry_wait = 0
        return a

    def test_1_an_http_error_is_one_even_when_its_text_cant_be_read(self):
        with mock.patch.object(A.urllib.request, "build_opener", lambda *h: Opener(Closed())):
            with self.assertRaisesRegex(A.TrimlightError, "HTTP 302") as e:
                self.api().set_switch("dev", 1)
        self.assertEqual((e.exception.kind, e.exception.status), ("http", 302))

    def test_1_and_its_text_is_still_said_when_it_can(self):
        with mock.patch.object(A.urllib.request, "build_opener", lambda *h: Opener(io.BytesIO(b"no such device"))):
            with self.assertRaisesRegex(A.TrimlightError, "HTTP 302 from .*: no such device"):
                self.api().set_switch("dev", 1)


class Closing(unittest.TestCase):
    def test_3_a_read_after_the_connection_was_closed_is_a_closed_connection(self):
        from eaveluxos import homeassistant as H
        c = H.Mqtt("127.0.0.1", 1883)
        self.assertIsNone(c.sock)
        with self.assertRaises(OSError):          # what the reconnect after new settings expects, not AttributeError
            c._fill()


if __name__ == "__main__":
    unittest.main()
