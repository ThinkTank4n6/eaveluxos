"""4.45.38: "Music from this computer" switches the lights on first.

Chris, Dec 27, 12:02 PM, on 4.45.37: the show was started while the schedule
had the lights off. Home never said on and his camera showed no show: the
app sent the controller its music settings and never switched it on. Music
zones has sent "on" first since 4.34.1 (tests/test_mypattern434.LightsOn)."""
import subprocess
import sys
import time
import unittest
from pathlib import Path

from eaveluxos import lanlink as L
from tests import fake_lan
from tests.test_confirm44533 import Base, DEV

ROOT = Path(__file__).resolve().parent.parent


class Repro(unittest.TestCase):
    def test_it_prints_bug_then_ok(self):
        run = lambda *a: subprocess.run([sys.executable, str(ROOT / "tests" / "repro_min_music_show_lights_off.py"), *a],
                                        capture_output=True, text=True, encoding="utf-8", timeout=30).stdout
        self.assertTrue(run().startswith("BUG"), run())
        self.assertTrue(run("--fixed").startswith("OK"), run("--fixed"))


class TheStream(unittest.TestCase):
    """lanlink.Streamer on its own, against the pretend controller."""

    def setUp(self):
        self.ctl = fake_lan.FakeController()
        self.addCleanup(self.ctl.close)
        self._port = L.TCP_PORT
        L.TCP_PORT = self.ctl.port
        self.addCleanup(lambda: setattr(L, "TCP_PORT", self._port))
        self.s = L.Streamer()
        self.addCleanup(self.s.stop)

    def subs(self, want=1):
        end = time.monotonic() + 5            # (frames are read by the pretend controller's own thread)
        while True:
            got = [b[0] for _, _, b in self.ctl.frames(L.CMD_REQUEST) if b[:1] != bytes([L.SUB_TIME])]
            if len(got) >= want or time.monotonic() > end:
                return got
            time.sleep(0.02)

    def test_on_goes_before_the_music_settings(self):
        self.ctl.switch = 0
        self.s.start("127.0.0.1", 0, 8, "t1", power_on=True)
        got = self.subs(2)
        self.assertEqual(got[:2], [L.SUB_POWER, L.SUB_MUSIC], got)
        self.assertEqual(self.ctl.powers[-1][1], 1, "on, not Timer mode")
        self.assertEqual(self.ctl.switch, 1)

    def test_without_it_nothing_about_on_or_off_is_sent(self):
        self.ctl.switch = 0
        self.s.start("127.0.0.1", 0, 8, "t1")
        self.assertEqual(self.subs()[:1], [L.SUB_MUSIC])
        self.assertEqual(self.ctl.powers, [])

    def test_new_settings_for_a_running_show_send_no_second_on(self):
        self.ctl.switch = 0
        self.s.start("127.0.0.1", 0, 8, "t1", power_on=True)
        self.s.start("127.0.0.1", 2, 5, "t1", power_on=True)
        self.subs(3)
        self.assertEqual(len(self.ctl.powers), 1, self.ctl.powers)

    def clock(self):
        import datetime
        return datetime.datetime(2026, 12, 27, 12, 2)

    def test_lights_the_controller_says_are_on_get_no_on(self):
        """An ordinary evening: the show opens as it always has."""
        self.ctl.switch = 1
        self.s.start("127.0.0.1", 0, 8, "t1", clock=self.clock, power_on=True)
        self.assertEqual(self.subs()[:1], [L.SUB_MUSIC])
        self.assertEqual(self.ctl.powers, [])
        self.assertFalse(self.s.switched_on)

    def test_off_or_timer_mode_by_its_own_answer_gets_on(self):
        for sw in (0, 2):
            ctl = fake_lan.FakeController()
            self.addCleanup(ctl.close)
            L.TCP_PORT = ctl.port
            ctl.switch = sw
            s = L.Streamer()
            self.addCleanup(s.stop)
            s.start("127.0.0.1", 0, 8, "t1", clock=self.clock, power_on=True)
            self.assertTrue(s.switched_on, sw)
            self.assertEqual(ctl.powers[-1][1], 1, sw)

    def test_an_answer_that_does_not_say_is_treated_as_off_and_the_show_still_starts(self):
        def cannot(body):
            raise L.LinkError("The controller's answer wasn't in the expected layout.")
        real = L.read_switch
        L.read_switch = cannot
        self.addCleanup(lambda: setattr(L, "read_switch", real))
        self.s.start("127.0.0.1", 0, 8, "t1", clock=self.clock, power_on=True)
        self.assertTrue(self.s.switched_on)
        self.assertEqual(self.subs(2)[:2], [L.SUB_POWER, L.SUB_MUSIC])


class TheShow(Base):
    """The whole app: the lights are off (by hand, so at any hour)."""

    def start(self):
        self.app.musiclink({"op": "start", "tab": "t1", "pattern": 0, "sensitivity": 8})
        self.addCleanup(lambda: self.app.musiclink({"op": "stop", "tab": "t1"}))

    def requests(self, since=0):
        return [b for _, _, b in self.ctl.frames(L.CMD_REQUEST)][since:]

    def test_started_with_the_lights_off_it_switches_them_on(self):
        n = len(self.requests())
        self.assertEqual(self.ctl.switch, 0)
        self.start()
        end = time.monotonic() + 5
        while time.monotonic() < end:
            got = [b for b in self.requests(n) if b[:1] != bytes([L.SUB_TIME])]
            if len(got) >= 2:
                break
            time.sleep(0.02)
        self.assertEqual(got[0], bytes([L.SUB_POWER, 0, 1, 1]), got[:2])
        self.assertEqual(got[1][0], L.SUB_MUSIC, got[:3])
        self.assertEqual(self.ctl.switch, 1, "the pretend controller's lights are on for the show")

    def test_lights_already_on_are_left_as_they_were_noted(self):
        self.set(True)
        self.settle()
        self.assertEqual(self.ctl.switch, 1)
        n = len(self.ctl.powers)
        self.start()
        self.assertEqual(len(self.ctl.powers), n, "no second on")
        self.assertFalse(self.app.lanshow.switched_on)

    def test_the_on_is_noted_so_the_off_afterward_is_sent(self):
        self.start()
        self.assertEqual(self.c.lan_state.get(DEV), 1)
        self.assertIn("switch", self.c.lan_sent.get(DEV, ()))
        self.app.musiclink({"op": "stop", "tab": "t1"})
        self.settle()                 # back on the schedule: off by day, on after sunset
        self.c.manual(False)          # so, at any hour: off
        self.settle()
        end = time.monotonic() + 5
        while self.ctl.switch != 0 and time.monotonic() < end:
            time.sleep(0.05)
        self.assertEqual(self.ctl.switch, 0, "the lights are off again when the show is over")
        self.assertEqual(self.c.lan_state.get(DEV), 0)

    def test_nothing_is_asked_through_trimlights_cloud_for_it(self):
        self.start()
        self.assertEqual(self.cloud_switches(), [], "the on for a show goes over the home network only")

    def test_no_on_off_check_runs_during_the_show(self):
        self.start()
        self.assertEqual(self.checks(), [], "the show holds the controller's one connection")

    def test_a_show_that_cannot_start_notes_nothing(self):
        from eaveluxos.server import ApiError
        self.ctl.close()
        with self.assertRaises(ApiError):
            self.app.musiclink({"op": "start", "tab": "t1", "pattern": 0, "sensitivity": 8})
        self.assertNotEqual(self.c.lan_state.get(DEV), 1)
        self.assertIsNone(self.c.music, "and the app hasn't stepped aside for a show that isn't running")


class WhichController(Base):
    def test_the_address_names_its_controller(self):
        self.assertEqual(self.app._lan_dev(self.app._lan_address()), DEV)
        self.assertEqual(self.app._lan_dev(""), "")
        self.assertEqual(self.app._lan_dev("10.9.9.9"), DEV if len(self.app._account()) == 1 else "")


for _c in (TheShow, WhichController):                # (Base's own tests aren't run again here)
    for _n in [n for n in dir(Base) if n.startswith("test_")]:
        setattr(_c, _n, None)
globals().pop("_c", None), globals().pop("_n", None)      # (left in the module, the loader would run that class twice)

if __name__ == "__main__":
    unittest.main()
