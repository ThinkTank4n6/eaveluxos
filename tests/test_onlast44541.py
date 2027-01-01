# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""4.45.41 (Chris, Dec 30, Wireshark and his log): Off, then Flyers, and the
lights stayed dark while the page and the log said on. A live pattern sent
right after "on" makes his controller drop the "on". So the pattern goes
first and "on" last and alone, only "on" is sent again while the controller
says off, and the page says Checking until the controller has answered."""
import json
import logging
import subprocess
import sys
import threading
import unittest
from pathlib import Path

from eaveluxos import controller as C, lanlink as L
from eaveluxos.localmode import look_of
from eaveluxos.server import make_server
from tests import test_confirm44533 as base, test_local43

try:
    from playwright.sync_api import sync_playwright
except ImportError:                     # pragma: no cover
    sync_playwright = None

HERE, DEV = Path(__file__).resolve().parent, base.DEV


class Repro(unittest.TestCase):
    def test_it_prints_bug_then_ok(self):
        run = lambda *a: subprocess.run([sys.executable, str(HERE / "repro_min_live_pattern_undoes_on.py"), *a],
                                        capture_output=True, text=True, timeout=30).stdout
        self.assertTrue(run().startswith("BUG"), run())
        self.assertTrue(run("--fixed").startswith("OK"), run("--fixed"))


class OnLast(base.Base):
    def setUp(self):
        super().setUp()
        self.ctl.live_undoes_on = True

    def order(self, since):
        names = {L.SUB_POWER: "switch", L.SUB_PREVIEW: "live", L.SUB_SHOW: "saved"}
        return [names[b[0]] for _, _, b in self.ctl.frames(L.CMD_REQUEST)[since:] if b[0] in names]

    def due(self):
        """The colors' turn to be sent again (or, the last, only asked)."""
        t = [t for t in self.later.q if t.fn != self.c._confirm_run][0]
        self.later.q.remove(t)
        with self.assertLogs(C.log, logging.INFO) as cm:
            C.log.info("(due)")
            t.fn(*t.args)
        return cm.output[1:]

    def test_off_then_a_pattern_and_the_lights_come_on(self):
        n = len(self.ctl.frames(L.CMD_REQUEST))
        self.set(True)
        self.assertEqual(self.order(n), ["switch", "live", "switch"], "\"on\" last, with nothing after it")
        self.assertEqual(self.ctl.switch, 1)
        self.step()
        self.assertEqual(self.c.switch_check[DEV]["state"], "confirmed")
        for _ in range(3):
            self.due()
        self.assertEqual(self.order(n), ["switch", "live", "switch", "live", "live"], "again at 8 and 16 seconds, as since 4.34.5")
        self.assertEqual(self.ctl.switch, 1)

    def test_only_on_is_sent_again_while_it_says_off(self):
        self.ctl.deaf_power = 2
        n = len(self.ctl.frames(L.CMD_REQUEST))
        self.set(True)
        self.step()
        self.due()                                  # due at 8 seconds: it says off, so no colors
        self.assertEqual(self.order(n), ["switch", "live", "switch", "switch"])
        self.step()
        self.assertEqual(self.order(n), ["switch", "live", "switch", "switch", "switch"])
        self.assertEqual(self.ctl.switch, 1)
        self.later.q = self.checks()
        self.step()
        self.assertEqual(self.c.switch_check[DEV]["state"], "confirmed")
        self.due()
        self.assertEqual(self.order(n)[5:], ["live"], "and the colors once it has said on")
        self.assertEqual(self.ctl.switch, 1)

    def test_dark_again_after_it_said_on(self):
        """Its "on" was wrong, or the colors sent again put it off."""
        self.set(True)
        self.step()
        self.ctl.switch = 0
        n = len(self.ctl.frames(L.CMD_REQUEST))
        said = self.due()
        self.assertTrue(any("had confirmed its lights are on and now says they are off" in r for r in said), said)
        self.assertEqual(self.order(n), ["switch"], "\"on\" alone")
        self.assertEqual(self.c.switch_check[DEV]["state"], "checking")
        self.later.q = [t for t in self.later.q if t.fn != self.c._confirm_run][-2:] + self.checks()
        self.due()                                  # the ones left from before give way
        self.step()
        self.assertEqual(self.order(n), ["switch"], "and no colors after it")
        self.assertEqual((self.ctl.switch, self.c.switch_check[DEV]["state"]), (1, "confirmed"))
        self.c.went_dark(DEV)
        self.assertEqual(self.order(n), ["switch"], "once for each on")
        self.assertEqual(self.c.status()["switch_check"][DEV]["state"], "failed", "and the page doesn't go on saying on")

    def test_off_meanwhile_is_left_alone(self):
        self.set(True)
        self.step()
        old = [t for t in self.later.q if t.fn != self.c._confirm_run]
        self.set(False)
        n = len(self.ctl.frames(L.CMD_REQUEST))
        for t in old:
            t.fn(*t.args)
        self.c.went_dark(DEV)
        self.assertEqual(self.order(n), [])

    def test_a_pattern_the_controller_holds_goes_by_number_after_on(self):
        self.c.lan.holds = lambda dev, payload: True
        self.c.lan.show_like = lambda dev, payload, name=None: self.c.lan.show(dev, 3) and 3
        n = len(self.ctl.frames(L.CMD_REQUEST))
        self.set(True)
        self.assertEqual(self.order(n), ["switch", "saved"], "that has worked every time")

    def test_holds(self):
        lan = self.c.lan
        px = [{"index": 0, "count": 4, "color": 0xFF0000, "disable": False}]
        mine = {"category": 1, "mode": 1, "speed": 60, "brightness": 113, "pixels": px}
        lan._once = lambda dev, fn, wait=3: (None, "ignored")
        self.assertFalse(lan.holds(DEV, mine), "it didn't say")
        self.assertFalse(lan.holds(DEV, {"category": 0, "mode": 3}), "a built-in effect")
        lan._once = lambda dev, fn, wait=3: ({look_of(mine): []}, "")
        lan.looks.clear()                           # (after sunset the schedule has read them already, in setUp)
        self.assertTrue(lan.holds(DEV, mine))

    def test_on_goes_whatever_happens_to_the_pattern(self):
        self.c.lan.holds = lambda dev, payload: 1 / 0
        n = len(self.sent())
        self.set(True)
        self.assertEqual(self.sent()[n:], [1])

    def test_when_the_home_network_stops_between_them_the_cloud_gets_both(self):
        self.c.lan.power = lambda dev, on: self.c.lan.failed_at.__setitem__(dev, C.time.monotonic()) or False
        self.F.STATE["log"].clear()
        self.c.manual(True, "christmas")
        self.settle()
        self.assertEqual(self.cloud_switches(), [1])
        self.assertIn("/device/effect/preview", [p for p, _ in self.F.STATE["log"]])

    def test_the_log_and_activity_say_what_was_sent(self):
        with self.assertLogs("eaveluxos", logging.INFO) as cm:
            self.set(True)
        self.assertTrue(any('sent "lights on".' in r for r in cm.output), cm.output)
        self.assertFalse(any("): lights on" in r or ":Lights on" in r for r in cm.output), cm.output)
        self.assertTrue(self.c.events[0]["msg"].startswith("Sent: lights on ("), self.c.events[0])


class Page(unittest.TestCase):
    def test_the_headline(self):
        src = (HERE.parent / "eaveluxos" / "static" / "app.js").read_text(encoding="utf-8")
        cut = lambda name: src[src.index(f"function {name}(st) {{"):].split("\n}\n")[0] + "\n}\n"
        js = ("const ctlList = () => [];\n" + cut("lightsCheck") + cut("stateLine") + "const st = (c, t) => ({ target: { on: true, "
              "effect: 'Flyers', reason: 'manual', applied: true, ...t }, switch_check: c });\n"
              "const a = (state, says, tried) => ({ a: { state, says, tried, want: 1 } });\n"
              "console.log(JSON.stringify([st({}), st(a('checking', null)), st(a('checking', 0, false)), st(a('checking', 0, true)), st(a('failed', 0)), "
              "st(a('unknown', null)), st(a('confirmed', 1)), st(a('confirmed', 1), { applied: false }), "
              "st({}, { on: false })].map(s => stateLine(s).head)))")
        out = subprocess.run(["node", "-e", js], capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(json.loads(out.stdout), [
            "The lights are on", "Checking the lights", "Checking the lights", "The lights may not be on", "The lights may not be on",
            "The lights should be on", "The lights are on", "Checking the lights", "The lights are off"])


@unittest.skipIf(sync_playwright is None, "Playwright isn't installed")
class InABrowser(test_local43.ServerBase):
    def test_checking_then_on_without_touching_the_page(self):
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
        pg.wait_for_selector(".hero h1")
        pg.evaluate("""() => { const real = api; let n = 0; api = async (p, o) => { const r = await real(p, o);
            if (p === 'status') { r.error = null; Object.assign(r.target, { on: true, reason: 'manual', applied: true });
              r.switch_check = { a: { want: 1, says: n ? 1 : null, state: n++ ? 'confirmed' : 'checking' } }; } return r; };
            document.querySelector('.hero').dataset.same = '1'; return refreshStatus(); }""")
        both = lambda: pg.evaluate("() => [$('#pill').textContent, $('.hero h1').textContent, $('.hero').dataset.same]")
        self.assertEqual(both(), ["Checking\u2026", "Checking the lights", "1"])
        pg.wait_for_function("() => $('#pill').textContent === 'Lights on'", timeout=6000)
        self.assertEqual(both(), ["Lights on", "The lights are on", "1"])


if __name__ == "__main__":
    unittest.main()
