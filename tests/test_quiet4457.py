# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""4.45.7 (a contributor's Windows test run, Dec 12): a client that goes away
isn't an error on Windows either, and the threads that read settings stop
before the settings database closes."""
import logging
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.request
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from unittest import mock

from eaveluxos.server import App, make_server


class Quiet(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.app = App(self.dir, start=False)
        self.addCleanup(shutil.rmtree, self.dir, True)

    def test_a_client_gone_on_windows_isnt_logged_as_a_failure(self):
        srv = make_server(self.app, "127.0.0.1", 0)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            gone = ConnectionAbortedError(10053, "An established connection was aborted")
            with self.assertNoLogs("eaveluxos.web", logging.ERROR), \
                    mock.patch.object(BaseHTTPRequestHandler, "end_headers", side_effect=gone):
                with self.assertRaises(Exception):
                    urllib.request.urlopen(f"http://127.0.0.1:{srv.server_address[1]}/api/status", timeout=10).read()
        finally:
            srv.shutdown()
            srv.server_close()
            self.app.store.close()

    def test_settings_readers_stop_before_the_database_closes(self):
        cam, ha = self.app.cam, self.app.ha
        self.assertFalse(cam.stop.is_set() or ha.stop_evt.is_set())
        self.app.store.close()
        self.assertTrue(cam.stop.is_set() and ha.stop_evt.is_set() and ha.wake.is_set())
        # a check caught mid-way ends quietly: no "failed" in the log, no thread traceback
        with self.assertNoLogs("eaveluxos", logging.ERROR):
            cam.stop.wait = lambda t: False if not getattr(cam, "_once", False) and not setattr(cam, "_once", True) else True
            cam._loop()                       # step() reads the closed database, the loop returns
            ha._run()                         # stopped: returns at once
        ha.stop_evt.clear()                   # even told to run again, a closed database isn't a traceback...
        ha.stop_evt.is_set = lambda n=[0]: (n.__setitem__(0, n[0] + 1), n[0] > 1)[1]
        ha._run()                             # ...when stop arrives as it reads

    def test_a_real_failure_is_still_logged(self):
        self.addCleanup(self.app.store.close)
        self.app.cam.step = mock.Mock(side_effect=RuntimeError("boom"))
        waits = iter([False, True])
        self.app.cam.stop.wait = lambda t: next(waits)
        with self.assertLogs("eaveluxos", logging.ERROR):
            self.app.cam._loop()

    def test_repro(self):
        self.addCleanup(self.app.store.close)
        repro = str(Path(__file__).with_name("repro_min_client_gone_windows.py"))
        run = lambda *a: subprocess.run([sys.executable, repro, *a], capture_output=True, text=True, timeout=120).stdout
        self.assertTrue(run().startswith("BUG"))
        self.assertTrue(run("--fixed").startswith("OK"))


if __name__ == "__main__":
    unittest.main()
