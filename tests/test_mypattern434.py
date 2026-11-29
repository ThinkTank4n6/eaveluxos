# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""4.34: Music from this computer › My pattern. One of your own patterns,
shown live: its brightness follows the music and it steps along the roofline
on each beat (the 18 music patterns are inside the controller and can't be
changed)."""
import copy
import json
import threading
import time
import unittest
from unittest import mock

from eaveluxos import lanlink as L
from eaveluxos import musicsync as M
from tests.test_multi45 import DECK, FRONT, TwoBase
from tests.test_music413 import STATIC, node, sync_playwright

Z = "const Z = require(%s);" % json.dumps(str(STATIC / "musiczones.js"))
P = "{colors: ['#FF0000', '#00FF00', '#FFFFFF'], counts: [4, 4, 4]}"


class Frames(unittest.TestCase):
    def f(self, extra):
        return node(Z + f"console.log(JSON.stringify(Z.patternFrame({{...{P}, ...{extra}}})))")

    def test_as_saved_at_full_music(self):
        self.assertEqual(self.f("{music: {bass: 1}}")["colors"], ["#FF0000", "#00FF00", "#FFFFFF"])
        self.assertEqual(self.f("{music: {bass: 1}}")["counts"], [4, 4, 4])

    def test_brightness_follows_the_music_never_dark(self):
        quiet = self.f("{music: {}}")["colors"]
        self.assertEqual(quiet, ["#800000", "#008000", "#808080"], "4.34.1: half in a quiet bit (a quarter looked off in daylight)")
        half = self.f("{music: {mid: 0.5}}")["colors"][0]
        self.assertTrue("#800000" < half < "#FF0000", half)
        self.assertEqual(self.f("{music: {pulse: 1}}")["colors"][0], "#FF0000", "full on a beat")

    def show(self, steps):
        return node(Z + f"const out = []; let h = null; for (const [m, t, b] of {json.dumps(steps)})"
                        " { const [lv, h2] = Z.showLevel(m, t, h, b); h = h2; out.push(lv); } console.log(JSON.stringify(out))")

    def test_a_pump_on_every_beat(self):
        """4.34.1 (Chris, Nov 29: "the lights weren't dancing"): steady loud
        music kept the brightness full, so nothing seemed to move. Now each
        beat is a full picture and it rests lower between beats."""
        r = self.show([[{"bass": 1}, 0, False], [{"bass": 1}, 250, True], [{"bass": 1}, 500, False],
                       [{"bass": 0.3}, 750, False], [{"bass": 1}, 1000, True]])
        self.assertEqual(r[1], 1, "the beat: full")
        self.assertEqual(r[2], 0.75, "loud, between beats: lower, so the beat stands out")
        self.assertLess(r[3], r[2], "quieter, lower still")
        self.assertGreaterEqual(r[3], 0.4, "never below 40%")
        self.assertEqual(r[4], 1)

    def test_full_while_nothing_is_heard(self):
        r = self.show([[{}, 0, False], [{}, 1000, False], [{"mid": 0.5}, 1500, False], [{}, 2000, False],
                       [{}, 4400, False], [{}, 4600, False]])
        self.assertEqual(r[:2], [1, 1], "nothing heard yet: full, so the pattern shows")
        self.assertLess(r[2], 1, "music: it follows")
        self.assertEqual(r[3], 0.4, "a quiet bit: 40%")
        self.assertEqual(r[4], 0.4, "still within 3 seconds")
        self.assertEqual(r[5], 1, "3 seconds of nothing: full")

    def test_stepping_along(self):
        self.assertEqual(self.f("{music: {bass: 1}, offset: 4}")["colors"], ["#00FF00", "#FFFFFF", "#FF0000"], "one color along")
        r = self.f("{music: {bass: 1}, offset: 2}")
        self.assertEqual((r["colors"], r["counts"]), (["#FF0000", "#00FF00", "#FFFFFF", "#FF0000"], [2, 4, 4, 2]), "half a block")
        self.assertEqual(self.f("{music: {bass: 1}, offset: 12}"), self.f("{music: {bass: 1}, offset: 0}"), "a whole turn")
        self.assertEqual(self.f("{music: {bass: 1}, offset: -4}")["colors"][0], "#FFFFFF", "either way")
        self.assertEqual(node(Z + "console.log(JSON.stringify([Z.beatStep([4, 4, 4]), Z.beatStep([10, 2, 6]), Z.beatStep([])]))"), [4, 2, 1])

    def test_a_full_pattern_moves_by_whole_blocks(self):
        r = node(Z + "const c = Array.from({length: 30}, (_, i) => i % 2 ? '#FF0000' : '#0000FF');"
                     "console.log(JSON.stringify(Z.patternFrame({colors: c, counts: Array(30).fill(3), music: {bass: 1}, offset: 1})))")
        self.assertEqual(len(r["colors"]), 30, "never more than the controller's 30 blocks")

    def test_long_blocks_and_odd_input(self):
        r = node(Z + "console.log(JSON.stringify(Z.patternFrame({colors: ['#FF0000', '#FF0000'], counts: [60, 60], music: {bass: 1}})))")
        self.assertEqual(r["counts"], [90, 30], "a block holds 90 bulbs at most")
        out = node(Z + "const r = []; for (const p of [{colors: [], counts: []}, {colors: ['#FF0000'], counts: [1, 2]}])"
                       " { try { Z.patternFrame({...p, music: {}}); r.push('ok'); } catch (e) { r.push(e.message); } } console.log(JSON.stringify(r))")
        self.assertTrue(all("Choose one of your patterns" in x for x in out), out)
        self.assertEqual(node(Z + "console.log(JSON.stringify(Z.patternFrame({colors: ['bad'], counts: [3], music: {bass: 1}}).colors))"), ["#000000"])


class Correction(TwoBase):
    """Review (4.34): My pattern's frames get your color correction, then
    the music's brightness, in that order."""

    def setUp(self):
        super().setUp()
        self.fed = []
        outer = self

        class Stub:
            def feed(self, colors, counts, tab):
                outer.fed.append(colors)
                return True

            def running(self):
                return True

            def status(self):
                return {"running": True}
        self.app.zoneshows[DECK] = Stub()
        self.app.ctrl.cfg.gamma = 2.2

    def send(self, **extra):
        self.app.musiczones({"op": "frame", "tab": "t", "frames": {DECK: {"colors": ["#FF8000"], "counts": [4]}}, **extra})
        return self.fed[-1][0]

    def test_corrected_then_dimmed(self):
        from eaveluxos.schedule import gamma_correct
        full = "#%06X" % gamma_correct(0xFF8000, 2.2)
        self.assertEqual(self.send(correct=True), full)
        dim = self.send(correct=True, level=0.25)
        self.assertEqual(dim, "#%02X%02X00" % (round(0xFF * 0.25), round(int(full[3:5], 16) * 0.25)), "a quarter of the corrected color")
        self.assertGreater(int(dim[1:3], 16), 40, "still visible in a quiet bit")

    def test_zones_and_exact_colors_unchanged(self):
        self.assertEqual(self.send(), "#FF8000", "My zones: as before")
        self.assertEqual(self.send(correct=False, level=1), "#FF8000", "a pattern of exact colors")

    def test_checked(self):
        from eaveluxos.server import ApiError
        for bad in (0, 2, True, "1"):
            with self.assertRaises(ApiError):
                self.send(level=bad)


class LightsOn(TwoBase):
    """4.34.1 (Chris, Nov 29, 11:18 AM): a zones or My pattern show started
    while the schedule had the lights off showed nothing: live frames don't
    show while the controller is off."""

    def setUp(self):
        super().setUp()
        self.app.local_address(DECK, "127.0.0.1")
        self.app.ctrl.devices = [{"deviceId": DECK, "name": "Deck"}, {"deviceId": FRONT, "name": "Front"}]
        s = copy.deepcopy(self.app.store.settings)
        s.setdefault("music_zones", {})["tested"] = {DECK: {"fps": 4, "rates": []}}
        self.app.store.save_settings(s)         # (as the speed test keeps it)

    def powers(self):
        return [b for _, _, b in self.ctl.frames(L.CMD_REQUEST) if b[:1] == bytes([L.SUB_POWER])]

    def test_the_show_switches_them_on_first(self):
        n = len(self.ctl.frames(L.CMD_REQUEST))
        self.app.musiczones({"op": "start", "tab": "t1", "devices": [DECK], "minutes": 5})
        self.addCleanup(lambda: self.app.musiczones({"op": "stop", "tab": "t1"}))
        reqs = [b for _, _, b in self.ctl.frames(L.CMD_REQUEST)][n:]
        reqs = [b for b in reqs if b[:1] != bytes([L.SUB_TIME])]      # (the clock, set as it connects)
        self.assertTrue(reqs and reqs[0] == bytes([L.SUB_POWER, 0, 1, 1]), reqs[:2])
        self.assertEqual(self.app.ctrl.lan_state.get(DECK), 1, "noted, so the schedule's off afterward is sent")
        self.assertIn("switch", self.app.ctrl.lan_sent.get(DECK, ()))
        self.app.musiczones({"op": "frame", "tab": "t1", "frames": {DECK: {"colors": ["#FF0000"], "counts": [4]}}})
        for _ in range(100):
            if any(b[:1] == bytes([L.SUB_PREVIEW]) for _, _, b in self.ctl.frames(L.CMD_REQUEST)[n:]):
                break
            time.sleep(0.05)
        kinds = [b[:1] for _, _, b in self.ctl.frames(L.CMD_REQUEST)[n:]]
        self.assertLess(kinds.index(bytes([L.SUB_POWER])), kinds.index(bytes([L.SUB_PREVIEW])), "on before the first frame")

    def test_the_first_frame_is_in_the_log(self):
        self.app.musiczones({"op": "start", "tab": "t2", "devices": [DECK], "minutes": 5})
        self.addCleanup(lambda: self.app.musiczones({"op": "stop", "tab": "t2"}))
        with self.assertLogs("eaveluxos.musicsync", "INFO") as lg:
            self.app.musiczones({"op": "frame", "tab": "t2", "frames": {DECK: {"colors": ["#FF0000", "#002200"], "counts": [4, 4]}}})
            for _ in range(100):
                if any("first frame" in x for x in lg.output):
                    break
                time.sleep(0.05)
        line = next(x for x in lg.output if "first frame" in x)
        self.assertIn("2 colors: #FF0000 x4, #002200 x4; the brightest channel 100%", line)


@unittest.skipIf(sync_playwright is None, "Playwright isn't installed")
class Browser(TwoBase):
    SHOTS = None

    def test_my_pattern_to_a_fake_microphone(self):
        from eaveluxos.server import make_server
        self.app.local_address(DECK, "127.0.0.1")
        self.app.ctrl.devices = [{"deviceId": DECK, "name": "Deck"}, {"deviceId": FRONT, "name": "Front"}]
        self.addCleanup(setattr, M, "TEST_SECONDS", M.TEST_SECONDS)
        self.addCleanup(setattr, M, "RATES", M.RATES)
        M.TEST_SECONDS, M.RATES = 0.5, (2, 4)
        s = copy.deepcopy(self.app.store.settings)
        s["effects"]["xmas"] = {"label": "My Christmas", "colors": ["#FF0000", "#00AA00"], "counts": [5, 3]}
        self.app.save_settings(s)
        fed = []
        real = M.ZoneStreamer.feed
        p = mock.patch.object(M.ZoneStreamer, "feed", lambda zs, c, n, tab: (fed.append((list(c), list(n))), real(zs, c, n, tab))[1])
        p.start()
        self.addCleanup(p.stop)
        srv = make_server(self.app, "127.0.0.1", 0)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        try:
            pw = sync_playwright().start()
            br = pw.chromium.launch(args=["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream",
                                          "--autoplay-policy=no-user-gesture-required"])
        except Exception as e:
            self.skipTest(f"Chromium can't start: {e}")
        self.addCleanup(pw.stop)
        self.addCleanup(br.close)
        errors = []

        def until(cond, what, n=300):
            for _ in range(n):
                if cond():
                    return
                time.sleep(0.05)
            self.fail(f"never: {what}")
        pg = br.new_page(viewport={"width": 1300, "height": 1100})
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.goto(f"http://localhost:{srv.server_address[1]}/#music")
        pg.wait_for_selector('[data-lkeng="mine"]')
        pg.click('[data-lkeng="mine"]')
        pg.wait_for_selector("#lkmine")
        self.assertIn("My Christmas", pg.inner_text("#lkmine"))
        pg.check(f'[data-lkzdev="{DECK}"]')
        pg.wait_for_selector("#lkmine")
        pg.select_option("#lkmine", "xmas")
        pg.click(f'[data-lkztest="{DECK}"]')
        pg.click("#dlg .primary")
        until(lambda: ((self.app.store.settings.get("music_zones") or {}).get("tested", {}).get(DECK) or {}).get("fps") == 4, "the speed test")
        pg.wait_for_selector("[data-lkgo]:not([disabled])")
        if self.SHOTS:
            pg.locator("#linkbox").screenshot(path=f"{self.SHOTS}/mine.png")
        pg.click("[data-lkgo]")
        pg.wait_for_selector("#lkmeters")
        until(lambda: self.app.musiczones_status()["devices"][DECK]["show"].get("frames", 0) >= 3, "frames reach the controller")
        reds = {c[0] for c, n in fed}
        self.assertTrue(all(sorted(n) in ([3, 5], [1, 2, 5], [2, 3, 3], [1, 4, 3], [3, 4, 1]) or sum(n) == 8 for c, n in fed), fed[:5])
        self.assertTrue(all(len(c) <= 30 for c, n in fed))
        self.assertTrue(any(x.startswith("#") for x in reds))
        until(lambda: pg.evaluate("!!(LINK.music && LINK.music.pulse > 0.2)"), "beats from the fake microphone's beeps")
        until(lambda: pg.evaluate("LINK.offset > 0"), "it stepped along on a beat")
        pg.click("[data-lkstop]")
        until(lambda: not self.app.musiczones_status()["running"], "stopped in the app too (not left to time out)", n=60)
        self.assertIsNone(self.app.ctrl.music)
        self.assertEqual(errors, [])


if __name__ == "__main__":
    unittest.main()
