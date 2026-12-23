# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""4.45.23, pass 1 of reading every line: the scheduler and the controller
(controller.py, schedule.py, localmode.py, lanlink.py, safety.py, api.py,
commandgate.py). What it found, most serious first:

 1. A request holding NaN was saved, and no screen could load after it.
 2. Names and labels of any kind were taken (a list, 5,000 characters); two
    rules named 3 and "x" stopped the scheduler on a two-controller house.
 3. A file could carry in a port or address the app couldn't start with,
    and a check interval so long the schedule was never looked at.
 4. Something unexpected while sending left the scheduler retrying every
    few seconds, with nothing said on Home.
 5. Settings of the wrong shape got an error page, not a message.
 6. Trimlight's cloud was followed to another address, signed headers too.
 7. Reading what the controller sent during a music show had no upper end."""
import copy
import http.server
import json
import subprocess
import sys
import threading
import time
import unittest
import urllib.request
from pathlib import Path
from unittest import mock

from eaveluxos import api as A
from eaveluxos import jsonin
from eaveluxos import lanlink as L
from eaveluxos import vault
from eaveluxos.schedule import ConfigError, build_config
from eaveluxos.server import ApiError
from eaveluxos.store import DEFAULT_SETTINGS
from tests.test_audit44522 import Web
from tests.test_local43 import ServerBase

HERE = Path(__file__).resolve().parent


class Numbers(Web):
    def post_raw(self, body: bytes):
        req = urllib.request.Request(self.base + "/api/settings", data=body, method="POST",
                                     headers={"X-Requested-With": "eaveluxos", "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return r.status
        except urllib.error.HTTPError as e:
            return e.code

    def served(self) -> str:
        with urllib.request.urlopen(self.base + "/api/settings", timeout=20) as r:
            return r.read().decode()

    def test_1_nan_infinity_and_1e999_are_refused_and_nothing_is_saved(self):
        s = copy.deepcopy(self.app.store.settings)
        key = list(s["effects"])[0]
        s["effects"][key]["brightness"] = "HERE"
        before = self.app.store.stamp()
        for bad in ("NaN", "Infinity", "-Infinity", "1e999", "-1e999"):
            with self.subTest(bad):
                self.assertEqual(self.post_raw(json.dumps(s).replace('"HERE"', bad).encode()), 400)
        self.assertEqual(self.app.store.stamp(), before)
        jsonin.loads(self.served())
        self.assertEqual(self.post_raw(json.dumps(s).replace('"HERE"', "200.0").encode()), 200, "an ordinary number still is")

    def test_1_one_saved_by_an_older_version_no_longer_stops_the_page(self):
        s = copy.deepcopy(self.app.store.settings)
        s.setdefault("usage", {})["watts"] = float("nan")
        s["usage"]["rate"] = float("inf")
        self.app.store.save_settings(s)                      # as 4.45.22 would have saved it
        text = self.served()
        doc = jsonin.loads(text)                             # strict, as a browser is
        self.assertIsNone(doc["usage"]["watts"])
        self.assertIsNone(doc["usage"]["rate"])
        self.assertTrue(doc["effects"])

    def test_1_a_backup_holding_one_isnt_put_back(self):
        if not vault.available():
            self.skipTest("needs the cryptography package")
        blob = vault.seal({"settings": {"usage": {"watts": float("nan")}}}, "a passphrase here")
        with self.assertRaisesRegex(vault.VaultError, "NaN or infinity"):
            vault.open_(blob, "a passphrase here")
        self.assertEqual(vault.open_(vault.seal({"a": 1.5}, "a passphrase here"), "a passphrase here"), {"a": 1.5})

    def test_1_the_reader_itself(self):
        self.assertEqual(jsonin.loads('{"a": [1, 2.5, -3e5, "NaN", null, true]}'), {"a": [1, 2.5, -300000.0, "NaN", None, True]})
        for bad in ("NaN", "[Infinity]", '{"a": -Infinity}', "1e400", "[1, 2, 1e999]"):
            with self.subTest(bad), self.assertRaises(ValueError):
                jsonin.loads(bad)
        self.assertEqual(jsonin.clean({"a": [float("nan"), 1.0, {"b": float("-inf")}], "c": "NaN"}),
                         {"a": [None, 1.0, {"b": None}], "c": "NaN"})

    def test_1_the_standalone_repro(self):
        for args, want in (([], "BUG"), (["--fixed"], "OK")):
            out = subprocess.run([sys.executable, str(HERE / "repro_min_nan_breaks_every_screen.py"), *args],
                                 capture_output=True, text=True, timeout=60).stdout
            self.assertTrue(out.startswith(want), out)
            self.assertTrue(out.isascii())


class Settings(ServerBase):
    def setUp(self):
        super().setUp()
        self.base = copy.deepcopy(self.app.store.settings)
        self.key = list(self.base["effects"])[0]

    def refused(self, change, says):
        m = copy.deepcopy(self.base)
        change(m)
        with self.assertRaisesRegex((ApiError, ConfigError), says):
            self.app.validate(m)

    def test_0_what_is_saved_now_and_the_defaults_are_still_fine(self):
        self.app.validate(self.base)
        d = copy.deepcopy(DEFAULT_SETTINGS)
        d["location"] = {"latitude": 40.0, "longitude": -75.0, "timezone": "America/New_York"}
        build_config(d, {}, need_secrets=False)
        m = copy.deepcopy(self.base)
        m["service"] = {**(m.get("service") or {}), "web_host": "", "web_port": 8787}      # "" listens everywhere, and worked
        build_config(m, {}, need_secrets=False)
        m["effects"][self.key]["label"] = "Caf\u00e9 lights \u2744 " + "x" * 150           # long, and not only ASCII
        m["rules"][0]["name"] = "Every evening \u2013 front & garage"
        self.app.validate(m)
        m["effects"][self.key]["label"] = None                                             # no label: named from its key
        self.app.validate(m)

    def test_2_a_name_or_label_is_text(self):
        for bad in ([], {}, ["x"], {"x": 1}, 7, 3.5, True, "a" * 5000):
            with self.subTest(bad=str(bad)[:12]):
                self.refused(lambda m, bad=bad: m["effects"][self.key].__setitem__("label", bad), "label")
                self.refused(lambda m, bad=bad: m["rules"][0].__setitem__("name", bad), "name")
                self.refused(lambda m, bad=bad: m.__setitem__("weather_rules", [
                    {"name": bad, "when": ["snow"], "effect": self.key}]), "name")
        self.refused(lambda m: m["effects"].__setitem__(self.key, "x"), "must be an object")
        self.refused(lambda m: m["rules"].__setitem__(0, "x"), "must be an object")
        for bad in ("x", {"x": 1}, 5):
            self.refused(lambda m, bad=bad: m["effects"][self.key].__setitem__("colors", bad), "colors must be a list|needs one of")
        self.refused(lambda m: m.setdefault("map", {}).__setitem__("landmarks", [{"name": ["x"], "bulb": 3}]), "landmark")
        self.refused(lambda m: m.setdefault("map", {}).__setitem__("landmarks", [{"name": "L", "bulb": True}]), "landmark")

    def test_2_the_scheduler_no_longer_meets_two_kinds_of_name(self):
        """What it did with them: sorted() of 3 and "x" is a TypeError, every tick."""
        with self.assertRaises(TypeError):
            sorted({3, "x"})
        m = copy.deepcopy(self.base)
        m["rules"][0]["name"] = 3
        with self.assertRaises((ApiError, ConfigError)):
            self.app.validate(m)

    def test_3_where_the_app_runs(self):
        def cfg(**svc):
            m = copy.deepcopy(self.base)
            m["service"] = {**(m.get("service") or {}), **svc}
            return build_config(m, {}, need_secrets=False)
        for port in (-1, 0, 65536, 10**12, 3.7, True, "8787", None):
            with self.subTest(port=port), self.assertRaisesRegex(ConfigError, "web port"):
                cfg(web_port=port)
        for host in (None, 5, [], "bad host!", "a" * 300):
            with self.subTest(host=str(host)[:10]), self.assertRaisesRegex(ConfigError, "address the app listens on"):
                cfg(web_host=host)
        for host in ("0.0.0.0", "127.0.0.1", "::", "::1", "localhost", "192.168.1.20"):
            self.assertEqual(cfg(web_host=host).web_host, host)
        self.assertEqual(cfg(web_port=1).web_port, 1)
        self.assertEqual(cfg(web_port=65535).web_port, 65535)
        self.assertEqual(cfg(check_interval_seconds=10**12).interval, 300, "the schedule is still looked at")
        self.assertEqual(cfg(check_interval_seconds=1).interval, 5)
        self.assertEqual(cfg(check_interval_seconds=20).interval, 20)
        m = copy.deepcopy(self.base)
        m["weather"] = {**(m.get("weather") or {}), "check_minutes": 10**9}
        self.assertEqual(build_config(m, {}, need_secrets=False).weather["check_minutes"], 1440)

    def test_5_the_wrong_shape_gets_a_message(self):
        for part, bad in (("location", "x"), ("location", []), ("effects", ["x"]), ("rules", {"x": 1}), ("rules", "x"),
                          ("weather_rules", 5), ("weather", "x"), ("security", [1]), ("service", "x")):
            with self.subTest(part=part, bad=str(bad)):
                m = copy.deepcopy(self.base)
                m[part] = bad
                with self.assertRaises((ApiError, ConfigError)):
                    self.app.validate(m)
        for field in ("zones", "landmarks"):
            for bad in (5, "x", True, {"a": 1}):
                with self.subTest(field=field, bad=str(bad)):
                    m = copy.deepcopy(self.base)
                    m["map"] = {field: bad}
                    with self.assertRaises(ApiError):
                        self.app.validate(m)


class Scheduler(ServerBase):
    def setUp(self):
        super().setUp()
        self.c = self.app.ctrl
        self.c.tick(maintenance=False)
        with self.c.lock:
            self.c.next_try, self.c.fail_count = 0.0, 0
            self.c._invalidate()

    def test_4_something_unexpected_while_sending_waits_and_says_so(self):
        c = self.c
        with mock.patch.object(c, "_apply", side_effect=TypeError("int() argument must be a string, not 'NoneType'")) as ap, \
                mock.patch.object(c, "_ensure_devices"), self.assertLogs("eaveluxos", "ERROR"):
            c.tick()                                         # the scheduler's own pass: it doesn't raise
            self.assertEqual(ap.call_count, 1)
            with c.lock:
                self.assertIn("unexpected", c.last_error)
                self.assertGreater(c.next_try, time.time() + 20)
                self.assertEqual(c.fail_count, 1)
            c.tick()                                         # ...and it isn't tried again at once
            self.assertEqual(ap.call_count, 1)
        self.assertIn("Retrying in 30s", c.events[0]["msg"])
        self.assertIn("unexpected", self.app.ctrl.status()["error"])

    def test_4_a_buttons_own_press_still_gets_the_error(self):
        c = self.c
        with mock.patch.object(c, "_apply", side_effect=TypeError("boom")), mock.patch.object(c, "_ensure_devices"), \
                self.assertLogs("eaveluxos", "ERROR"), self.assertRaises(TypeError):
            c.tick(maintenance=False)
        self.assertFalse(c.apply_lock.locked(), "and the gate is let go")

    def test_4_then_it_works_again(self):
        c = self.c
        with mock.patch.object(c, "_apply", side_effect=TypeError("boom")), mock.patch.object(c, "_ensure_devices"), \
                self.assertLogs("eaveluxos", "ERROR"):
            c.tick()
        with c.lock:
            c.next_try = 0.0
        c.tick()
        with c.lock:
            self.assertIsNone(c.last_error)
            self.assertEqual(c.fail_count, 0)
            self.assertIsNotNone(c.applied_key)


class Cloud(unittest.TestCase):
    def test_6_a_redirect_isnt_followed(self):
        seen = []

        class Elsewhere(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                seen.append(dict(self.headers))
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b'{"code": 0, "payload": {"data": []}}')
            do_POST = do_GET

            def log_message(self, *a):
                pass

        other = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Elsewhere)

        class Cloudy(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(302)
                self.send_header("Location", f"http://127.0.0.1:{other.server_address[1]}/elsewhere")
                self.end_headers()
            do_POST = do_GET

            def log_message(self, *a):
                pass

        cloud = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Cloudy)
        for s in (other, cloud):
            threading.Thread(target=s.serve_forever, daemon=True).start()
            self.addCleanup(s.server_close)
            self.addCleanup(s.shutdown)
        api = A.TrimlightAPI("id", "secret", base_url=f"http://127.0.0.1:{cloud.server_address[1]}")
        api.read_retry_wait = 0
        with self.assertRaisesRegex(A.TrimlightError, "HTTP 302"):
            api.list_devices()
        with self.assertRaisesRegex(A.TrimlightError, "HTTP 302"):
            api.set_switch("dev", 1)
        self.assertEqual(seen, [], "the signed headers went nowhere else")


class Link(unittest.TestCase):
    def test_7_reading_during_a_show_has_an_upper_end(self):
        class Sock:
            def settimeout(self, t):
                pass

            def recv(self, n):
                return b"\x00" * 65536                   # something that never stops sending

            def close(self):
                pass
        link = L.Link("10.0.0.9")
        link.sock = Sock()
        with self.assertRaisesRegex(L.LinkError, "too much"):
            link.drain()
        self.assertLessEqual(len(link.buf), 4 * L.MAX_FRAME + 65536)


if __name__ == "__main__":
    unittest.main()
