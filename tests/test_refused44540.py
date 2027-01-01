# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""4.45.40 (Chris's log, Dec 29, 3:20 to 3:23 PM, on 4.45.39; and Dec 25):
his controller answered "off" 13 times to "on". The log's "While refusing"
line was never written: the separate read for it came back empty each time
(0 bytes). And the header said "Lights on" throughout. The report now comes
from the very answer that said "off", at the first sign; and the header says
it isn't confirmed."""
import threading
import unittest

from eaveluxos import lanlink as L
from eaveluxos.server import make_server
from tests import test_confirm44533 as base, test_local43

try:
    from playwright.sync_api import sync_playwright
except ImportError:                     # pragma: no cover
    sync_playwright = None

DEV = base.DEV


class Repro(unittest.TestCase):
    def test_it_prints_bug_then_ok(self):
        import subprocess
        import sys
        from pathlib import Path
        f = Path(__file__).resolve().parent / "repro_min_refusal_report_empty.py"
        run = lambda *a: subprocess.run([sys.executable, str(f), *a], capture_output=True, text=True,
                                        encoding="utf-8", timeout=30).stdout
        self.assertTrue(run().startswith("BUG"), run())
        self.assertTrue(run("--fixed").startswith("OK"), run("--fixed"))


class TheAnswerItself(base.Base):
    def test_at_the_first_sign_from_the_answer_that_said_off(self):
        self.ctl.deaf_power = 999
        self.set(True)
        said = self.step()[1]
        line = [r for r in said if "While saying otherwise, Trimlight reports:" in r]
        self.assertEqual(len(line), 1, said)
        self.assertIn("switch 0", line[0])
        self.assertIn("after the patterns", line[0])
        more = self.step()[1]
        self.assertEqual([r for r in more if "While saying otherwise" in r], [], "once a round")

    def test_no_second_read_is_needed_for_it(self):
        """Dec 29, 3:22:06 PM: that read got 0 bytes, and nothing was logged."""
        self.ctl.deaf_power = 999
        self.c.lan.state_brief = lambda dev: None           # the separate read: unanswered, as on his controller
        self.set(True)
        said = []
        for _ in range(4):
            said += self.step()[1]
        line = [r for r in said if "While refusing, Trimlight reports:" in r]
        self.assertEqual(len(line), 1, said)
        self.assertIn("switch 0", line[0])

    def test_the_last_answer_is_kept_for_each_controller(self):
        self.assertIsNone(self.c.lan.said_brief("TL-NEVER-ASKED"))
        self.assertEqual(self.c.lan.ask_once(DEV)[1], "")
        self.assertIn("switch", self.c.lan.said_brief(DEV))
        self.c.lan.said.clear()
        self.assertIn(self.c.lan.switch(DEV), (0, 1, 2))
        self.assertIn("switch", self.c.lan.said_brief(DEV))

    def test_a_well_controller_is_still_read_fresh(self):
        self.set(True)
        self.c.lan.said[DEV] = b""
        got = []
        self.c.lan.state_brief = lambda dev: got.append(dev) or "switch 1, fresh"
        with self.assertLogs("eaveluxos", "INFO") as lg:
            self.c._confirm_report(DEV, "Trimlight", "For comparison, with its lights on and well")
        self.assertEqual(got, [DEV])
        self.assertIn("fresh", lg.output[0])


class Brief(unittest.TestCase):
    def test_all_of_what_follows_the_patterns_up_to_256_bytes(self):
        """A well controller of his holds 190 bytes there; 96 were shown."""
        for rest, shown in ((190, 190), (300, 256)):
            text = L.brief(L.request(L.SUB_TIME, bytes(L.HEAD) + bytes(rest)))
            self.assertIn(f"after the patterns ({rest} bytes) ", text)
            self.assertEqual(len(text.split("bytes) ")[-1].split()), shown)


@unittest.skipIf(sync_playwright is None, "Playwright isn't installed")
class Header(test_local43.ServerBase):
    def test_it_says_when_the_controller_says_otherwise(self):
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
        pg.goto(f"http://127.0.0.1:{srv.server_address[1]}/#home")
        pg.wait_for_function("() => typeof S !== 'undefined' && S.status && S.status.target")
        pill = lambda on, check: pg.evaluate(
            """([on, check]) => { const st = structuredClone(S.status); st.error = null; st.target.on = on;
                 st.target.reason = 'manual'; st.target.applied = true;      // (4.45.41: not sent yet is Checking too)
                 st.switch_check = check ? { a: check } : {};
                 statusPill(st); const p = document.querySelector('#pill'); return [p.textContent, p.className]; }""",
            [on, check])
        self.assertEqual(pill(True, None), ["Lights on", "pill ok"])
        self.assertEqual(pill(True, {"state": "checking", "says": None, "want": 1}), ["Checking\u2026", "pill"], "asked, no answer yet (4.45.41)")
        self.assertEqual(pill(True, {"state": "checking", "says": 0, "want": 1, "tried": False})[0], "Checking\u2026",
                         "4.45.41: until it has been sent again in vain")
        self.assertEqual(pill(True, {"state": "checking", "says": 0, "want": 1, "tried": True}), ["Lights on? Not confirmed", "pill bad"])
        self.assertEqual(pill(True, {"state": "failed", "says": 0, "want": 1}), ["Lights on? Not confirmed", "pill bad"])
        self.assertEqual(pill(False, {"state": "failed", "says": 1, "want": 0}), ["Lights off? Not confirmed", "pill bad"])
        self.assertEqual(pill(True, {"state": "confirmed", "says": 1, "want": 1}), ["Lights on", "pill ok"])


if __name__ == "__main__":
    unittest.main()
