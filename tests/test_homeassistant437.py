# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""4.37: Home Assistant through MQTT discovery (against a small test broker)."""
import json
import time
import unittest
from unittest import mock

from eaveluxos import homeassistant as HA
from tests.fake_mqtt import Broker


def wait(cond, secs=5):
    end = time.time() + secs
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.02)
    return False


class Wire(unittest.TestCase):
    def test_lengths(self):
        self.assertEqual(HA._len(0), b"\x00")
        self.assertEqual(HA._len(127), b"\x7f")
        self.assertEqual(HA._len(128), b"\x80\x01")
        self.assertEqual(HA._len(16383), b"\xff\x7f")

    def test_connect_has_the_will_and_user(self):
        p = HA.connect_packet("cid", "u", "p", "w/t", "offline")
        self.assertEqual(p[0], 0x10)
        self.assertEqual(p[2:8], b"\x00\x04MQTT")
        self.assertEqual(p[8], 4)
        self.assertEqual(p[9], 0x02 | 0x04 | 0x20 | 0x80 | 0x40)

    def test_a_password_without_a_user_isnt_sent(self):
        self.assertFalse(HA.connect_packet("cid", None, "p", "w", "o")[9] & 0xC0)


class Settings(unittest.TestCase):
    def test_cleaned(self):
        c = HA.clean_settings({"enabled": True, "host": " mqtts://ha.local/ ", "port": "8883", "tls": True}, {})
        self.assertEqual((c["host"], c["port"], c["tls"]), ("ha.local", 8883, True))

    def test_refused(self):
        for b in ({"enabled": True, "host": ""}, {"host": "http://x y"}, {"port": 0}, {"port": "abc"},
                  {"prefix": "a b"}, {"username": "x" * 200}):
            with self.assertRaises(ValueError):
                HA.clean_settings(b, {})


class Hooks:
    def __init__(self, port, user="eave", pw="secret"):
        self.cfg = {"enabled": True, "host": "127.0.0.1", "port": port, "username": user, "prefix": "homeassistant"}
        self.pw = pw
        self.effs = [("christmas", "Christmas", False), ("fall", "Fall", False), ("fall2", "Fall", False), ("split", "Each", True)]
        self.devs = [("TL-1", "Deck"), ("TL-2", "Front")]
        self.st = {"on": True, "effect_key": "christmas", "label": "Christmas (schedule)", "paused": False, "parts": {}}
        self.cmds = []

    def hooks(self):
        return {"settings": lambda: self.cfg, "password": lambda: self.pw, "effects": lambda: self.effs,
                "devices": lambda: self.devs, "state": lambda: dict(self.st),
                "command": lambda what, **kw: self.cmds.append((what, kw))}


class Bridge(unittest.TestCase):
    def setUp(self):
        self.broker = Broker("eave", "secret")
        self.addCleanup(self.broker.close)
        self.h = Hooks(self.broker.port)
        self.b = HA.Bridge("seed", "4.37.0", self.h.hooks())
        self.addCleanup(self.b.stop)
        p = mock.patch.object(HA, "STATE_EVERY", 0.1)
        p.start()
        self.addCleanup(p.stop)

    def connected(self):
        self.b.start()
        self.assertTrue(wait(lambda: self.b.st["connected"]), self.b.st)
        # sent after the house's and the schedule's, so those are there too (a slow Mac caught it halfway)
        self.assertTrue(wait(lambda: f"{self.b.base}/showing" in self.broker.retained))

    def config(self, kind, oid):
        return json.loads(self.broker.retained[f"homeassistant/{kind}/{self.b.node}/{oid}/config"])

    def test_announces_the_house_each_controller_and_the_rest(self):
        self.connected()
        house = self.config("light", "house")
        self.assertEqual(house["name"], "House lights")
        self.assertEqual(house["effect_list"], ["Christmas", "Fall", "Fall (2)", "Each"], "names kept apart")
        self.assertNotIn("Each", self.config("light", "tl_1")["effect_list"], "a split pattern: the house light only")
        self.assertEqual(house["supported_color_modes"], ["onoff"])
        self.assertEqual(self.config("light", "tl_1")["name"], "Deck")
        self.assertIn("command_topic", self.config("switch", "schedule"))
        self.assertIn("command_topic", self.config("button", "run"))
        self.assertIn("state_topic", self.config("sensor", "showing"))
        self.assertEqual(self.broker.retained[f"{self.b.base}/status"], b"online")
        self.assertEqual(json.loads(self.broker.retained[f"{self.b.base}/house/state"]),
                         {"state": "ON", "effect": "Christmas"})
        self.assertEqual(self.broker.retained[f"{self.b.base}/showing"], b"Christmas (schedule)")

    def test_commands_come_back(self):
        self.connected()
        send = self.broker.publish
        send(f"{self.b.base}/house/set", json.dumps({"state": "ON", "effect": "Fall (2)"}))
        send(f"{self.b.base}/dev/tl_2/set", '{"state":"OFF"}')
        send(f"{self.b.base}/schedule/set", "OFF")
        send(f"{self.b.base}/run/set", "PRESS")
        self.assertTrue(wait(lambda: len(self.h.cmds) == 4), self.h.cmds)
        self.assertEqual(self.h.cmds, [("on", {"effect_key": "fall2", "device": None}), ("off", {"device": "TL-2"}),
                                       ("pause", {}), ("run", {})])

    def test_odd_commands_change_nothing(self):
        self.connected()
        send = self.broker.publish
        send(f"{self.b.base}/house/set", '{"state":"ON","effect":"Not a pattern"}')
        send(f"{self.b.base}/house/set", "not json {")
        send(f"{self.b.base}/house/set", '["a list"]')
        send(f"{self.b.base}/dev/someone_elses/set", '{"state":"OFF"}')
        send(f"{self.b.base}/schedule/set", "MAYBE")
        send(f"{self.b.base}/dev/tl_1/set", '{"state":"ON","effect":"Each"}')
        send(f"{self.b.base}/house/set", "x" * (HA.MAX_IN + 10))
        send(f"{self.b.base}/run/set", "PRESS")            # (a last one that works, to wait for)
        self.assertTrue(wait(lambda: self.h.cmds))
        self.assertEqual(self.h.cmds, [("run", {})])

    def test_state_changes_are_sent(self):
        self.connected()
        self.h.st = {"on": False, "effect_key": None, "label": "Off (schedule)", "paused": True, "parts": {}}
        self.assertTrue(wait(lambda: self.broker.retained.get(f"{self.b.base}/schedule/state") == b"OFF"))
        self.assertEqual(json.loads(self.broker.retained[f"{self.b.base}/house/state"]), {"state": "OFF"})

    def test_a_refused_password_is_said_and_retried_slower(self):
        self.h.pw = "wrong"
        self.b.start()
        self.assertTrue(wait(lambda: self.b.st["error"]))
        self.assertIn("user name or password", self.b.st["error"])
        self.assertFalse(self.b.st["connected"])

    def test_stop_marks_it_unavailable(self):
        self.connected()
        self.b.stop()
        self.assertTrue(wait(lambda: self.broker.retained.get(f"{self.b.base}/status") == b"offline"))

    def test_a_dropped_connection_leaves_the_will_and_comes_back(self):
        self.connected()
        n = self.broker.connects
        self.b.conn.sock.close()                          # the network dropped
        self.assertTrue(wait(lambda: self.broker.connects > n, 10))
        self.assertTrue(wait(lambda: self.broker.retained.get(f"{self.b.base}/status") == b"online"))

    def test_home_assistant_restarting_gets_it_all_again(self):
        self.connected()
        topic = f"homeassistant/light/{self.b.node}/house/config"
        self.broker.retained.pop(topic)
        self.broker.publish("homeassistant/status", "online")
        self.assertTrue(wait(lambda: topic in self.broker.retained))

    def test_a_controller_no_longer_run_is_removed(self):
        self.connected()
        self.h.devs = [("TL-1", "Deck"), ("TL-2", "Front"), ("TL-3", "Garage")]
        topic = f"homeassistant/light/{self.b.node}/tl_3/config"
        self.assertTrue(wait(lambda: topic in self.broker.retained))
        self.h.devs = [("TL-1", "Deck"), ("TL-2", "Front")]
        self.assertTrue(wait(lambda: topic not in self.broker.retained), "an empty retained message removes it")

    def test_new_settings_reconnect_quietly(self):
        self.connected()
        n = self.broker.connects
        self.b.restart()
        self.assertTrue(wait(lambda: self.broker.connects > n, 3), "at once, not after a 5-second wait")
        self.assertTrue(wait(lambda: self.b.st["connected"]))
        self.assertIsNone(self.b.st["error"])

    def test_turned_off_in_settings_it_waits(self):
        self.h.cfg["enabled"] = False
        self.b.start()
        time.sleep(0.3)
        self.assertEqual(self.broker.connects, 0)


if __name__ == "__main__":
    unittest.main()


from tests.test_local43 import ServerBase  # noqa: E402


class InTheApp(ServerBase):
    def test_commands_change_the_lights(self):
        c = self.app.ctrl
        self.app._ha_command("on", effect_key="christmas")
        t = c._target(commit=False)
        self.assertTrue(t.on)
        self.assertEqual(t.effect.key, "christmas")
        st = self.app._ha_state()
        self.assertEqual((st["on"], st["effect_key"]), (True, "christmas"))
        self.assertIn("Christmas", st["label"])
        self.app._ha_command("off")
        self.assertFalse(c._target(commit=False).on)
        self.app._ha_command("on")                          # just "on": the last one shown
        self.assertEqual(c._target(commit=False).effect.key, "christmas")

    def test_pause_resume_and_run(self):
        self.app._ha_command("pause")
        self.assertTrue(self.app.store.settings.get("paused"))
        self.assertTrue(self.app._ha_state()["paused"])
        self.app._ha_command("resume")
        self.assertFalse(self.app.store.settings.get("paused"))
        self.app._ha_command("pause")
        self.app._ha_command("run")
        self.assertFalse(self.app.store.settings.get("paused"))

    def test_end_to_end_through_a_broker(self):
        from eaveluxos import homeassistant
        broker = Broker()
        self.addCleanup(broker.close)
        self.app.ha_save({"enabled": True, "host": "127.0.0.1", "port": broker.port})
        self.app.ha.start()
        self.addCleanup(self.app.ha.stop)
        self.assertTrue(wait(lambda: self.app.ha.st["connected"]), self.app.ha.st)
        base = self.app.ha.base
        self.assertTrue(wait(lambda: f"homeassistant/light/{self.app.ha.node}/house/config" in broker.retained))
        names = json.loads(broker.retained[f"homeassistant/light/{self.app.ha.node}/house/config"])["effect_list"]
        label = self.app.cfg.effects["christmas"].label
        self.assertIn(label, names)
        broker.publish(f"{base}/house/set", json.dumps({"state": "ON", "effect": label}))
        self.assertTrue(wait(lambda: self.app.ctrl._target(commit=False).on))
        self.assertTrue(wait(lambda: json.loads(broker.retained.get(f"{base}/house/state", b"{}")).get("effect") == label))
        self.assertIsInstance(homeassistant.Bridge, type)

    def test_settings_are_private_and_the_password_never_shows(self):
        from eaveluxos.server import ADMIN_GETS, HOUSEHOLD_KEYS, PRIVATE_KEYS, SENSITIVE
        self.assertIn("/api/homeassistant/settings", SENSITIVE)
        self.assertIn("/api/homeassistant", ADMIN_GETS)
        self.assertIn("homeassistant", HOUSEHOLD_KEYS)
        self.assertIn("homeassistant", PRIVATE_KEYS)
        v = self.app.ha_save({"host": "ha.local", "password": "s3cret"})
        self.assertTrue(v["has_password"])
        self.assertNotIn("s3cret", json.dumps(v))
        self.assertNotIn("s3cret", json.dumps(self.app.store.settings))
        self.assertTrue(self.app.ha_save({"password": ""}) and not self.app.ha_view()["has_password"])


try:
    from playwright.sync_api import sync_playwright
except ImportError:          # pragma: no cover
    sync_playwright = None


@unittest.skipIf(sync_playwright is None, "Playwright isn't installed")
class Panel(ServerBase):
    def test_the_panel_saves_and_says_connected(self):
        import threading
        from eaveluxos.server import make_server
        broker = Broker("eave", "pw")
        self.addCleanup(broker.close)
        self.app.started = True
        self.addCleanup(self.app.ha.stop)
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
        pg = br.new_page(viewport={"width": 1300, "height": 900})
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(f"http://127.0.0.1:{srv.server_address[1]}/#app")
        pg.evaluate("localStorage.setItem('fold:homeassistant','1')")
        pg.reload()
        pg.wait_for_selector("#hahost", timeout=15000)
        pg.check("#haon")
        pg.fill("#hahost", "127.0.0.1")
        pg.fill("#haport", str(broker.port))
        pg.fill("#hauser", "eave")
        pg.fill("#hapw", "pw")
        pg.click("[data-hasave]")
        pg.wait_for_selector("#habox .callout.ok", timeout=15000)
        self.assertIn("Connected to 127.0.0.1", pg.inner_text("#habox"))
        self.assertEqual(errs, [])


class HalfOpen(unittest.TestCase):
    def test_silence_from_the_broker_drops_the_connection(self):
        m = HA.Mqtt("x", 1)
        sent = []
        m.sock = type("S", (), {"sendall": lambda self, d: sent.append(d)})()
        m.last_in = time.monotonic() - HA.KEEPALIVE * 0.9
        m.ping_if_due()
        self.assertEqual(sent, [b"\xc0\x00"], "a ping when the broker's been quiet a while")
        m.last_in = time.monotonic() - HA.KEEPALIVE * 1.6
        with self.assertRaises(HA.MqttError):
            m.ping_if_due()


class KeepsGoing(unittest.TestCase):
    def test_a_failing_hook_doesnt_end_it(self):
        broker = Broker()
        self.addCleanup(broker.close)
        h = Hooks(broker.port, user=None, pw=None)
        calls = []

        def state():
            calls.append(1)
            if len(calls) == 1:
                raise AttributeError("settings were being rebuilt")
            return dict(h.st)
        hooks = {**h.hooks(), "state": state}
        b = HA.Bridge("seed2", "4.37.0", hooks)
        self.addCleanup(b.stop)
        with mock.patch.object(HA, "RETRY", (0.1, 0.1, 0.1, 0.1)), self.assertLogs(HA.log, "ERROR"):
            b.start()
            self.assertTrue(wait(lambda: len(calls) >= 2 and b.st["connected"], 8), b.st)
        self.assertTrue(b.thread.is_alive())
