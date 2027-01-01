# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""4.34.7: the whole-app review."""
import threading
import time
import unittest
from unittest import mock

from eaveluxos import musicsync


class SlowLink:
    made = []

    def __init__(self, host, gate=None):
        self.closed, self.gate = False, gate
        SlowLink.made.append(self)

    def open(self):
        if self.gate:
            self.gate.wait(5)
        else:
            time.sleep(0.3)
        return self

    def ping(self):
        return 5.0

    def power(self, on):
        pass

    def _send(self, data):
        pass

    def send_ping(self):
        pass

    def drain(self):
        return []

    def close(self):
        self.closed = True


class ZoneStarts(unittest.TestCase):
    def setUp(self):
        SlowLink.made = []

    def streams(self):
        return [t for t in threading.enumerate() if t.name == "music-zones"]

    def test_two_pages_starting_together_get_one_stream(self):
        ends = []
        z = musicsync.ZoneStreamer(link_factory=SlowLink, idle=30, on_end=lambda w, s: ends.append(w))
        errs = []

        def go(tab):
            try:
                z.start("10.0.0.5", tab, 4, "s")
            except Exception as e:
                errs.append(str(e))
        ts = [threading.Thread(target=go, args=(f"page-{i}",)) for i in (1, 2)]
        for t in ts:
            t.start()
        for t in ts:
            t.join()
        self.assertEqual(len(self.streams()), 1)
        self.assertEqual(len(SlowLink.made), 1, "the second page doesn't open a connection at all")
        self.assertIn("another page", errs[0])
        z.stop()
        self.assertEqual(self.streams(), [])

    def test_stop_while_connecting_is_kept(self):
        gate = threading.Event()
        ends = []
        z = musicsync.ZoneStreamer(link_factory=lambda h: SlowLink(h, gate), idle=30,
                                   on_end=lambda w, s: ends.append(w))
        t = threading.Thread(target=z.start, args=("10.0.0.5", "page-1", 4, "s"))
        t.start()
        time.sleep(0.1)
        self.assertTrue(z.running(), "claimed while it connects")
        self.assertTrue(z.stop(why="stopped"))
        gate.set()
        t.join()
        self.assertFalse(z.running())
        self.assertEqual(self.streams(), [])
        self.assertTrue(SlowLink.made[0].closed)
        self.assertEqual(ends, ["stopped"])

    def test_a_failed_connection_frees_the_show(self):
        class Bad(SlowLink):
            def open(self):
                raise musicsync.L.LinkError("The controller didn't answer.")
        z = musicsync.ZoneStreamer(link_factory=Bad, idle=30)
        with self.assertRaises(musicsync.L.LinkError):
            z.start("10.0.0.5", "page-1", 4, "s")
        self.assertFalse(z.running())
        self.assertIsNone(z.status()["error"])


if __name__ == "__main__":
    unittest.main()


from tests import test_settle4345 as _s  # noqa: E402
XMAS, DEV = _s.XMAS, _s.DEV


class SettleRace(_s.Settle):
    """An Off sent while the "send again" waited for the connection went
    first; the pattern was sent after it all the same."""
    def test_off_between_the_check_and_the_send(self):
        self.assertTrue(self.lan.power(DEV, True))
        real = self.lan._once                    # (4.45.41: a live pattern asks first, on that connection)
        bumped = []

        def do(dev, fn, **kw):                    # (4.45.35: the send-again passes how long it waits)
            if threading.current_thread().name != "MainThread" and not bumped:
                bumped.append(1)
                self.lan._bump(dev)               # an Off took the connection first
            return real(dev, fn, **kw)
        self.lan._once = do
        self.assertTrue(self.lan.preview(DEV, XMAS))
        time.sleep(0.7)
        self.assertEqual(len(self.previews()), 1)
        self.assertEqual(bumped, [1], "the send-again did run, and gave way on the connection")


for _n in [n for n in dir(SettleRace) if n.startswith("test_") and n != "test_off_between_the_check_and_the_send"]:
    setattr(SettleRace, _n, None)


try:
    from playwright.sync_api import sync_playwright
except ImportError:          # pragma: no cover
    sync_playwright = None
from tests.test_local43 import ServerBase  # noqa: E402


@unittest.skipIf(sync_playwright is None, "Playwright isn't installed")
class MusicTabSaysWhatsOn(ServerBase):
    def test_paused_is_said_and_a_grayed_start_says_why(self):
        import copy
        from eaveluxos.server import make_server
        s = copy.deepcopy(self.app.store.settings)
        s["paused"] = {"since": "2026-12-03T20:00:00"}
        self.app.store.save_settings(s)
        self.app.rebuild()
        srv = make_server(self.app, "127.0.0.1", 0)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        try:
            pw = sync_playwright().start()
            br = pw.chromium.launch()
        except Exception as e:
            raise unittest.SkipTest(f"Chromium can't start: {e}")
        self.addCleanup(pw.stop)
        self.addCleanup(br.close)
        pg = br.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(f"http://127.0.0.1:{srv.server_address[1]}/#music")
        pg.wait_for_selector("[data-moodgo]", timeout=15000)
        self.assertIn("schedule is paused", pg.inner_text("#main .note"))
        self.assertIn("Choose a pattern for each of the three", pg.inner_text("#main"))
        self.assertEqual(errs, [])
