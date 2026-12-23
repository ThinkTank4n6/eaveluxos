# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""4.45.17: the network self-check (netcheck.py), and the two 4.45.16
screens that hadn't been opened in a browser. Nothing here contacts
anything: every lookup, connection and ping is a stand-in."""
import copy
import subprocess
import sys
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from eaveluxos import netcheck, server
from eaveluxos.server import make_server
from tests import test_roles
from tests.test_local43 import ServerBase

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

HERE = Path(__file__).resolve().parent
CTL = {"Front": "10.0.0.5"}


def check(address="10.0.0.20", dns="203.0.113.9", cloud=True, other=True, router="10.0.0.1", pings=None, ctl=CTL):
    """netcheck.check with stand-ins. pings: {address or host: True/False/None}."""
    pings = pings or {}
    asked = []

    def pinger(a):
        asked.append(a)
        return pings.get(a, True)
    r = netcheck.check(ctl, "cloud.example", local=lambda a: address, lookup=lambda h: dns,
                       connect=lambda h, p: other if h == netcheck.OTHER[0] else cloud, router=lambda: router,
                       pinger=pinger, now=lambda: 1000.0)
    r["asked"] = asked
    return r


class Verdicts(unittest.TestCase):
    def test_each_case(self):
        dead = {"10.0.0.1": False, "10.0.0.5": False, "cloud.example": False}
        cases = {
            "ok_now": check(),
            "controller": check(pings={"10.0.0.5": False}),           # 4.45.18
            "no_address": check(address=None),
            "no_router": check(dns=None, cloud=False, other=False, pings=dead),
            "nothing": check(dns=None, cloud=False, other=False, router=None, pings=dead),
            "no_internet": check(dns=None, cloud=False, other=False, pings={"cloud.example": False}),
            "app_only": check(dns=None, cloud=False, other=False),
            "trimlight": check(cloud=False),
            "unclear": check(other=False),
        }
        for kind, r in cases.items():
            self.assertEqual(r["kind"], kind, r)
            self.assertTrue(r["text"].startswith(netcheck.VERDICTS[kind]), kind)
        self.assertEqual(set(cases), set(netcheck.VERDICTS), "every verdict has a case")

    def test_what_is_and_isnt_tried(self):
        self.assertEqual(check()["asked"], ["10.0.0.1", "10.0.0.5"], "all well: Trimlight isn't pinged")
        self.assertEqual(check(cloud=False)["asked"], ["10.0.0.1", "10.0.0.5", "cloud.example"])
        self.assertEqual(check(address=None)["asked"], [], "no address: nothing to try")
        r = check(ctl={"Front": "10.0.0.5", "Typo": "8.8.8.8", "Junk": "nope"})
        self.assertEqual([c["name"] for c in r["controllers"]], ["Front"], "only private addresses on the home network")

    def test_the_facts_are_in_the_text(self):
        r = check(dns=None, cloud=False, other=False, pings={"10.0.0.1": False, "10.0.0.5": False, "cloud.example": False})
        for part in ("this computer's address 10.0.0.20", "router 10.0.0.1 didn't answer a ping", "Trimlight's name not found",
                     "GitHub did not connect", "Front (10.0.0.5) didn't answer a ping"):
            self.assertIn(part, r["text"])
        self.assertIn("Front (10.0.0.5) couldn't be pinged", check(pings={"10.0.0.5": None})["text"])
        for a, want in (("10.1.2.3", True), ("172.16.0.9", True), ("172.32.0.9", False), ("192.168.5.5", True), ("192.0.2.2", False),
                        ("127.0.0.1", False), ("169.254.1.1", False), ("8.8.8.8", False), ("fe80::1", False), ("x", False)):
            self.assertIs(netcheck._private(a), want, a)

    def test_a_controller_saved_on_another_network_is_said(self):
        """Jeff, Dec 22: the computer at 10.140.1.129, the controllers saved at 192.168.1.134."""
        r = check(address="10.140.1.129", ctl={"Deck": "192.168.1.134"}, router="10.140.1.1", pings={"192.168.1.134": False})
        self.assertIn("Deck is saved at 192.168.1.134 and this computer is at 10.140.1.129: those look like different networks", r["text"])
        self.assertEqual(r["kind"], "controller")
        self.assertNotIn("different networks", check()["text"])
        # 4.45.18: a home whose router joins two networks reaches across them; not said for one that answers
        self.assertNotIn("different networks", check(address="10.140.1.129", ctl={"Deck": "192.168.1.134"})["text"])
        self.assertTrue(netcheck.other_network("192.168.1.5", "10.0.0.5"))
        self.assertFalse(netcheck.other_network("192.168.1.5", "192.168.0.5"), "could be one network: not claimed")
        self.assertFalse(netcheck.other_network("10.168.168.155", "10.168.168.35"))
        self.assertFalse(netcheck.other_network("10.0.0.5", "8.8.8.8"), "not claimed for anything but home addresses")


class SystemTools(unittest.TestCase):
    def test_ping_reads_an_answer_in_any_language(self):
        win_ok = "Reply from 10.0.0.1: bytes=32 time=1ms TTL=64"
        win_unreachable = "Reply from 10.0.0.20: Destination host unreachable."      # Windows exits 0 for this
        for out, want in ((win_ok, True), (win_unreachable, False), ("Request timed out.", False),
                          ("64 bytes from 10.0.0.1: icmp_seq=1 ttl=64 time=0.4 ms", True),
                          ("Antwort von 10.0.0.1: Bytes=32 Zeit=1ms TTL=64", True), ("", False)):
            self.assertIs(netcheck.ping("10.0.0.1", "Windows", run=lambda cmd: out), want, out)
        self.assertIsNone(netcheck.ping("10.0.0.1", "Linux", run=lambda cmd: None), "ping isn't there")
        cmds = []
        for system in ("Windows", "Darwin", "Linux"):
            netcheck.ping("10.0.0.1", system, run=lambda cmd: cmds.append(cmd) or "")
        self.assertEqual([c[:3] for c in cmds], [["ping", "-n", "1"], ["ping", "-c", "1"], ["ping", "-c", "1"]], "one packet")

    def test_the_router_is_found_and_only_a_private_one(self):
        win = "IPv4 Route Table\n===\nActive Routes:\nNetwork Destination  Netmask  Gateway  Interface  Metric\n" \
              "          0.0.0.0          0.0.0.0    10.168.168.1   10.168.168.155     25\n"
        self.assertEqual(netcheck.gateway("Windows", run=lambda c: win), "10.168.168.1")
        self.assertEqual(netcheck.gateway("Linux", run=lambda c: "default via 192.168.1.1 dev wlan0 proto dhcp"), "192.168.1.1")
        self.assertEqual(netcheck.gateway("Darwin", run=lambda c: "   route to: default\n    gateway: 10.0.0.1\n"), "10.0.0.1")
        for out in (None, "", "default via 8.8.8.8 dev ppp0", "default via 999.1.1.1 dev x"):
            self.assertIsNone(netcheck.gateway("Linux", run=lambda c: out), out)

    def test_a_command_that_isnt_there_is_none(self):
        self.assertIsNone(netcheck._run(["eaveluxos-no-such-program-44517"]))

    def test_the_cloud_host(self):
        self.assertEqual(netcheck.cloud_host("https://trimlight.ledhue.com/trimlight"), "trimlight.ledhue.com")
        self.assertEqual(netcheck.cloud_host("http://127.0.0.1:8123/trimlight"), "127.0.0.1")
        self.assertEqual(netcheck.cloud_host(""), "trimlight.ledhue.com")


class Watching(unittest.TestCase):
    def watch(self, **kw):
        self.runs, self.clock = [], [0.0]
        w = netcheck.Watch(lambda: CTL, "cloud.example", now=lambda: self.clock[0],
                           checker=lambda c, h: self.runs.append((c, h)) or {"kind": "no_router", "text": "t", "at": 1},
                           start=lambda fn: fn(), **kw)
        w.enabled = True
        return w

    def test_two_network_errors_in_a_row_start_one_check(self):
        w = self.watch()
        net = "Network error calling /v1/oauth/resources/device/update: timed out"
        w.record(False, net)
        self.assertEqual(self.runs, [])
        with self.assertLogs("eaveluxos", "WARNING") as logs:
            w.record(False, net)
        self.assertEqual(self.runs, [(CTL, "cloud.example")])
        self.assertIn("Network check: t", logs.output[0])
        self.assertEqual(w.last["kind"], "no_router")
        for _ in range(20):
            w.record(False, net)
        self.assertEqual(len(self.runs), 1, "not again within half an hour")
        self.clock[0] = 1801
        with self.assertLogs("eaveluxos", "WARNING"):
            w.record(False, net)
        self.assertEqual(len(self.runs), 2)

    def test_what_doesnt_start_one(self):
        w = self.watch()
        net = "Network error calling x: timed out"
        w.record(False, net)
        w.record(True)
        w.record(False, net)
        self.assertEqual(self.runs, [], "a request that worked starts the count again")
        w = self.watch()
        for _ in range(5):
            w.record(False, "code 12006 (Device data could not be parsed.)", 12006)
            w.record(False, "auth failed", 10002)
        self.assertEqual(self.runs, [], "Trimlight answered: the network works")
        w = self.watch()
        w.enabled = False
        w.record(False, net)
        w.record(False, net)
        self.assertEqual(self.runs, [], "never in a test's App")

    def test_a_check_that_breaks_is_logged_and_the_next_one_still_runs(self):
        w = self.watch()
        w.checker = mock.Mock(side_effect=RuntimeError("boom"))
        with self.assertLogs("eaveluxos", "ERROR"):
            w.record(False, "Network error: x")
            w.record(False, "Network error: x")
        self.assertFalse(w.busy)

    def test_1_the_standalone_repro(self):
        run = lambda *a: subprocess.run([sys.executable, str(HERE / "repro_min_which_one_failed.py"), *a],
                                        capture_output=True, text=True, timeout=60).stdout
        self.assertIn("BUG:", run())
        self.assertIn("OK:", run("--fixed"))


class InTheApp(ServerBase):
    def test_nothing_outside_is_contacted_from_a_test(self):
        self.assertFalse(self.app.netwatch.enabled)
        self.assertEqual(self.app.netwatch.cloud_host, "127.0.0.1")
        with mock.patch.object(netcheck, "check", side_effect=AssertionError("ran")):
            for _ in range(4):
                from eaveluxos import api
                api.RECORDER(self.dev["deviceId"], "/device/update", 5.0, False, "Network error calling x: timed out", None)
        self.assertEqual(self.app.health.summary(self.dev["deviceId"])["today"]["fail"], 4, "still counted for Controller health")

    def test_the_controllers_it_would_ping(self):
        # 4.45.18: from what is saved, with no live list (the app started during the outage) and no request made
        self.assertEqual(self.app.ctrl.devices, [])
        self.F.STATE["log"].clear()
        self.assertEqual(self.app._netcheck_controllers(), {"Controller": "127.0.0.1"})
        s = copy.deepcopy(self.app.store.settings)
        s["lan"] = {"devices": {"dev-a": "10.0.0.5", "dev-b": "10.0.0.6", "dev-c": ""}}
        s["service"] = {**s.get("service", {}), "devices": ["dev-a"]}
        self.app.store.save_settings(s)
        self.assertEqual(self.app._netcheck_controllers(), {"dev-a": "10.0.0.5"}, "only the ones this app runs")
        self.app._acct = [{"deviceId": "dev-a", "name": "Front"}, {"deviceId": "dev-b", "name": "Deck"}]
        self.assertEqual(self.app._netcheck_controllers(), {"Front": "10.0.0.5"})
        self.assertEqual(self.F.STATE["log"], [], "Trimlight's cloud isn't asked")

    def test_check_now_and_what_health_shows(self):
        self.assertIsNone(self.app.health_status()["network_check"])
        self.app.netwatch.checker = lambda c, h: {"at": 5.0, "kind": "ok_now", "text": "All well.", "extra": 1}
        got = self.app.network_check()
        self.assertEqual(got["network_check"], {"at": 5.0, "kind": "ok_now", "text": "All well."})
        self.assertIn("/api/health/network", server.EDITOR_POSTS)
        self.assertIn("/api/health/network", server.AUDIT_SKIP)
        self.app.netwatch.busy = True              # 4.45.18: one by itself is running: the same place
        with self.assertRaises(server.ApiError) as e:
            self.app.network_check()
        self.assertEqual(e.exception.code, 409)
        self.app.netwatch.busy = False
        self.app.netwatch.checker = mock.Mock(side_effect=RuntimeError("boom"))
        with self.assertLogs("eaveluxos", "ERROR"):
            with self.assertRaises(server.ApiError) as e:
                self.app.network_check()
        self.assertEqual(e.exception.code, 503, "not the answer from before shown as this one's")
        self.assertFalse(self.app.netwatch.busy)


@unittest.skipIf(sync_playwright is None, "Playwright isn't installed")
class Pages(ServerBase):
    call, add, login = test_roles.Roles.call, test_roles.Roles.add, test_roles.Roles.login

    def setUp(self):
        super().setUp()
        self.srv = make_server(self.app, "127.0.0.1", 0)
        self.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.addCleanup(self.srv.server_close)
        self.addCleanup(self.srv.shutdown)
        try:
            self.pw = sync_playwright().start()
            self.br = self.pw.chromium.launch()
        except Exception as e:
            self.skipTest(f"Chromium can't start: {e}")
        self.addCleanup(self.pw.stop)
        self.addCleanup(self.br.close)
        self.base = f"http://localhost:{self.port}"
        self.errs = []

    def page(self, **kw):
        pg = self.br.new_page(viewport={"width": 1200, "height": 1000}, **kw)
        pg.on("pageerror", lambda e: self.errs.append(str(e)))
        return pg

    def test_health_shows_the_check_and_the_button_runs_one(self):
        self.app.netwatch.checker = lambda c, h: {"at": time.time(), "kind": "no_router", "text": netcheck.VERDICTS["no_router"]}
        pg = self.page()
        pg.goto(self.base + "/#health")
        pg.wait_for_selector("#netcheck", timeout=20000)
        self.assertIn("Not checked since the app started", pg.inner_text("#netcheck"))
        pg.click("[data-ncheck]")
        pg.wait_for_selector("#netcheck .callout.warn", timeout=20000)
        self.assertIn("got no answer from its own router", pg.inner_text("#netcheck"))
        pg.screenshot(path="/tmp/netcheck-health.png", full_page=True)
        self.assertEqual(self.errs, [])

    def test_a_viewer_sees_private_in_place_of_away_mode(self):
        s = copy.deepcopy(self.app.store.settings)
        s["away"] = {"enabled": True, "until": "2099-01-05", "minutes": 20}
        self.app.save_settings(s)
        self.add("owner", "admin")
        self.add("guest", "viewer")
        hdr = self.login("guest")
        pg = self.page(extra_http_headers={k: v for k, v in hdr.items() if k in ("X-Forwarded-For", "X-Session")})
        pg.goto(self.base + "/#schedule")
        pg.wait_for_selector('[data-fold="away"]', timeout=20000)
        for _ in range(6):                       # open it, and whatever it sits inside
            pg.evaluate("""() => { for (let f = document.querySelector('[data-fold="away"]'); f; f = f.parentElement.closest('.fold'))
                                     if (f.classList.contains('closed')) f.querySelector('.foldbar').click(); }""")
            time.sleep(0.2)
        pg.wait_for_selector("#awaybox .note", timeout=20000)     # (a fold hides its panel's own heading)
        text = pg.inner_text('[data-fold="away"]')
        self.assertIn("Viewer accounts can\u2019t see it", text)
        self.assertNotIn("2099", pg.content())
        pg.screenshot(path="/tmp/viewer-away.png")
        self.assertEqual(self.errs, [])

    def test_home_says_the_schedule_isnt_running(self):
        s = copy.deepcopy(self.app.store.settings)
        s["effects"], s["rules"], s["weather_rules"] = {}, [], []
        for k in ("security", "gameday", "holidays", "automations", "quick", "mood", "countdowns"):
            s.pop(k, None)
        self.app.store.save_settings(s)          # round the ordinary save, which refuses this (as a restored backup can)
        self.app.rebuild()
        self.assertTrue(self.app.ctrl.stale)
        self.app.ctrl.tick()
        pg = self.page()
        pg.goto(self.base + "/#home")
        pg.wait_for_selector(".hero h1", timeout=20000)
        self.assertEqual(pg.inner_text(".hero h1"), "The schedule isn\u2019t running")
        self.assertIn("Create at least one pattern", pg.inner_text(".hero"))
        self.assertIn("leaves the lights as they are", pg.inner_text(".hero"))
        whole = pg.inner_text("#main")
        self.assertNotIn("Lights off in", whole, "nothing is coming up while it isn't running")
        self.assertNotIn("Christmas season", whole)
        self.assertEqual(pg.locator("table.week .win").count(), 0)
        pg.screenshot(path="/tmp/stale-home.png")
        self.assertEqual(self.errs, [])


if __name__ == "__main__":
    unittest.main()
