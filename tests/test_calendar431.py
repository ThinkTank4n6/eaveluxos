# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""4.31: calendar-driven lights. Reading iCal the way Google, iCloud and
Outlook write it, and only the events that ask for lights."""
import json
import shutil
import tempfile
import unittest
from datetime import date
from pathlib import Path
from zoneinfo import ZoneInfo

from eaveluxos import calfeed as CF

NY = ZoneInfo("America/New_York")
D1, D2 = date(2026, 12, 1), date(2026, 12, 15)


def cal(*events, crlf=True):
    body = "BEGIN:VCALENDAR\nVERSION:2.0\nPRODID:-//Google Inc//Google Calendar 70.9054//EN\n" + "".join(events) + "END:VCALENDAR\n"
    return body.replace("\n", "\r\n") if crlf else body


def ev(summary, start, end=None, uid="u1", extra=""):
    s = f"BEGIN:VEVENT\nUID:{uid}\nSUMMARY:{summary}\n{start}\n" + (f"{end}\n" if end else "") + extra + "END:VEVENT\n"
    return s


class Reading(unittest.TestCase):
    def occ(self, text, kw="Lights", frm=D1, to=D2):
        return CF.occurrences(text, NY, frm, to, kw)

    def test_a_timed_event_in_utc(self):
        o = self.occ(cal(ev("Lights: Eagles colors", "DTSTART:20261206T003000Z", "DTEND:20261206T040000Z")))
        self.assertEqual(o, [{"date": "2026-12-05", "start": "19:30", "end": "23:00", "allday": False,
                              "look": "Eagles colors", "title": "Lights: Eagles colors"}])

    def test_tzid_floating_and_outlook_names(self):
        o = self.occ(cal(ev("Lights: A", "DTSTART;TZID=America/Chicago:20261205T180000", "DTEND;TZID=America/Chicago:20261205T200000"),
                         ev("Lights: B", "DTSTART:20261206T180000", "DTEND:20261206T190000", uid="u2"),
                         ev("Lights: C", 'DTSTART;TZID="Eastern Standard Time":20261207T170000',
                            'DTEND;TZID="Eastern Standard Time":20261207T180000', uid="u3")))
        self.assertEqual([(x["look"], x["start"], x["end"]) for x in o], [("A", "19:00", "21:00"), ("B", "18:00", "19:00"), ("C", "17:00", "18:00")])

    def test_only_events_for_the_lights_and_their_words(self):
        o = self.occ(cal(ev("Dentist", "DTSTART:20261205T150000Z", "DTEND:20261205T160000Z"),
                         ev("lights - Candy cane", "DTSTART:20261205T220000Z", "DTEND:20261206T020000Z", uid="u2"),
                         ev("Lightsaber party", "DTSTART:20261206T220000Z", "DTEND:20261207T020000Z", uid="u3"),
                         ev("Holiday Lights:  Fall ", "DTSTART:20261207T220000Z", "DTEND:20261208T020000Z", uid="u4")))
        self.assertEqual([x["look"] for x in o], ["Candy cane"], "nothing else in the calendar is kept")
        self.assertEqual([x["look"] for x in self.occ(cal(ev("House: Fall", "DTSTART:20261205T220000Z", "DTEND:20261206T020000Z")), "house")],
                         ["Fall"], "your own word")

    def test_folded_escaped_and_alarms(self):
        text = ("BEGIN:VCALENDAR\r\nBEGIN:VEVENT\r\nUID:x\r\nSUMMARY:Lights: Red\\, white \r\n and blue\r\n"
                "DTSTART:20261205T220000Z\r\nDTEND:20261206T020000Z\r\nBEGIN:VALARM\r\nSUMMARY:Lights: not this\r\n"
                "TRIGGER:-PT10M\r\nEND:VALARM\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n")
        o = self.occ(text)
        self.assertEqual([x["look"] for x in o], ["Red, white and blue"])

    def test_all_day_and_several_days(self):
        o = self.occ(cal(ev("Lights: Christmas", "DTSTART;VALUE=DATE:20261224", "DTEND;VALUE=DATE:20261227")), to=date(2026, 12, 31))
        self.assertEqual([(x["date"], x["allday"]) for x in o], [("2026-12-24", True), ("2026-12-25", True), ("2026-12-26", True)])
        o = self.occ(cal(ev("Lights: X", "DTSTART;VALUE=DATE:20261205")))
        self.assertEqual([x["date"] for x in o], ["2026-12-05"], "no end: one day")

    def test_repeats(self):
        weekly = ev("Lights: Game night", "DTSTART;TZID=America/New_York:20261101T190000",
                    "DTEND;TZID=America/New_York:20261101T220000",
                    extra="RRULE:FREQ=WEEKLY;BYDAY=SU,TH\nEXDATE;TZID=America/New_York:20261210T190000\n")
        o = self.occ(cal(weekly))
        self.assertEqual([x["date"] for x in o], ["2026-12-03", "2026-12-06", "2026-12-13"], "Thursday the 10th was skipped")
        self.assertTrue(all((x["start"], x["end"]) == ("19:00", "22:00") for x in o), "the clock time across daylight saving")
        yearly = ev("Lights: Birthday", "DTSTART;VALUE=DATE:20101207", "DTEND;VALUE=DATE:20101208", uid="b", extra="RRULE:FREQ=YEARLY\n")
        self.assertEqual([x["date"] for x in self.occ(cal(yearly))], ["2026-12-07"])
        counted = ev("Lights: Daily", "DTSTART:20261130T230000Z", "DTEND:20261201T010000Z", uid="c", extra="RRULE:FREQ=DAILY;COUNT=3;INTERVAL=2\n")
        self.assertEqual([x["date"] for x in self.occ(cal(counted))], ["2026-12-02", "2026-12-04"], "Nov 30, Dec 2, Dec 4 (local)")
        until = ev("Lights: M", "DTSTART;VALUE=DATE:20260905", "DTEND;VALUE=DATE:20260906", uid="m", extra="RRULE:FREQ=MONTHLY;UNTIL=20261231\n")
        self.assertEqual([x["date"] for x in self.occ(cal(until))], ["2026-12-05"])

    def test_one_changed_or_canceled_occurrence(self):
        base = ev("Lights: Game night", "DTSTART;TZID=America/New_York:20261203T190000", "DTEND;TZID=America/New_York:20261203T220000",
                  uid="g", extra="RRULE:FREQ=WEEKLY\n")
        moved = ev("Lights: Candy cane", "DTSTART;TZID=America/New_York:20261210T180000", "DTEND;TZID=America/New_York:20261210T210000",
                   uid="g", extra="RECURRENCE-ID;TZID=America/New_York:20261210T190000\n")
        gone = ev("Lights: Game night", "DTSTART;TZID=America/New_York:20261203T190000", "DTEND;TZID=America/New_York:20261203T220000",
                  uid="g", extra="RECURRENCE-ID;TZID=America/New_York:20261203T190000\nSTATUS:CANCELLED\n")
        o = self.occ(cal(base, moved, gone))
        self.assertEqual([(x["date"], x["look"], x["start"]) for x in o], [("2026-12-10", "Candy cane", "18:00")])

    def test_what_isnt_read_is_skipped_not_guessed(self):
        odd = ev("Lights: 2nd Sunday", "DTSTART:20261108T230000Z", "DTEND:20261109T010000Z", extra="RRULE:FREQ=MONTHLY;BYDAY=2SU\n")
        self.assertEqual(self.occ(cal(odd)), [], "the first one is in November; the repeats aren't guessed")
        for bad in ("DTSTART:garbage", "DTSTART:20261305T100000"):
            self.assertEqual(self.occ(cal(ev("Lights: X", bad, "DTEND:20261206T020000Z"))), [])
        self.assertEqual(self.occ(cal(ev("Lights: X", "DTSTART:20261205T220000Z"))), [], "a timed event with no length")
        self.assertEqual(self.occ("nonsense"), [])

    def test_long_events_are_capped(self):
        o = self.occ(cal(ev("Lights: X", "DTSTART:20261205T220000Z", "DTEND:20261208T020000Z")))
        self.assertEqual([(x["date"], x["start"], x["end"]) for x in o], [("2026-12-05", "17:00", "13:00")], "20 hours at most, as any window")

    def test_the_address(self):
        self.assertEqual(CF.clean_url(" webcal://p52-caldav.icloud.com/published/2/abc "), "https://p52-caldav.icloud.com/published/2/abc")
        for bad in ("http://x.com/a.ics", "ftp://x", "https://user:pw@x.com/a.ics", "", None, "https://" + "a" * 2001):
            with self.assertRaises(CF.CalendarError, msg=bad):
                CF.clean_url(bad)
        for inside in ("127.0.0.1", "10.0.0.5", "192.168.1.1", "169.254.1.1", "::1", "localhost"):
            with self.assertRaises(CF.CalendarError, msg=inside):
                CF._public_host(inside, 443)
        self.assertNotIn("private", CF.hint("https://calendar.google.com/calendar/ical/x/private-abcdef123456/basic.ics"))


class Feed(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.d, True)
        self.text = cal(ev("Lights: Eagles colors", "DTSTART:20261206T003000Z", "DTEND:20261206T040000Z"))
        self.fail_next = False

        def fetch(url):
            if self.fail_next:
                raise CF.CalendarError("Couldn't reach the calendar.")
            return self.text.encode()
        self.f = CF.CalendarFeed(self.d, fetch_fn=fetch, now=lambda: 1000.0)

    def test_refresh_keep_on_failure_and_reload(self):
        self.assertTrue(self.f.refresh("https://x.example/a.ics", "Lights", NY, date(2026, 12, 1)))
        self.assertFalse(self.f.refresh("https://x.example/a.ics", "Lights", NY, date(2026, 12, 1)), "the same: no change")
        self.fail_next = True
        self.assertFalse(self.f.refresh("https://x.example/a.ics", "Lights", NY, date(2026, 12, 1)))
        self.assertEqual(len(self.f.events()), 1, "a calendar that's down keeps tonight's lights")
        self.assertIn("Couldn't reach", self.f.status()["error"])
        again = CF.CalendarFeed(self.d, fetch_fn=lambda u: b"")
        self.assertEqual(again.events(), self.f.events(), "kept across a restart")
        self.assertNotIn("x.example", (self.d / "calendar.json").read_text(), "the address isn't in the file")

    def test_not_a_calendar(self):
        self.text = "<html>Sign in</html>"
        self.f.refresh("https://x.example/a.ics", "Lights", NY, date(2026, 12, 1))
        self.assertIn("isn't a calendar", self.f.status()["error"])

    def test_a_damaged_file_is_ignored(self):
        for junk in ("[1,2]", '{"events": [{"date": "x"}], "fetched": "no"}', "not json"):
            (self.d / "calendar.json").write_text(junk)
            f = CF.CalendarFeed(self.d)
            self.assertEqual((f.events(), f.status()["fetched"]), ([], None), junk)


if __name__ == "__main__":
    unittest.main()


from unittest import mock                                    # noqa: E402
from tests.test_security417 import H, PROXY, Live            # noqa: E402

ICS = cal(ev("Lights: Christmas", "DTSTART;VALUE=DATE:{d}", None),
          ev("Lights: Nope", "DTSTART;VALUE=DATE:{d}", None, uid="u2"),
          ev("Doctor", "DTSTART;VALUE=DATE:{d}", None, uid="u3"))


class Server(Live):
    """Settings, who may change them, and the events reaching the schedule."""

    def setUp(self):
        super().setUp()
        import copy
        s = copy.deepcopy(self.app.store.settings)
        s["location"] = {"latitude": 39.9, "longitude": -75.3, "timezone": "America/New_York"}
        s["effects"]["christmas"] = {"label": "Christmas", "colors": ["#FF0000", "#00AA00"]}
        self.app.store.save_settings(s)
        self.app.store.save_secrets(client_id="x", client_secret="y")
        self.assertTrue(self.app.rebuild(), self.app.problem)
        self.today = self.app.cfg.loc.now().date()
        body = ICS.replace("{d}", self.today.strftime("%Y%m%d"))
        self.app.calendar.fetch = lambda url: body.encode()
        p = mock.patch.object(CF, "_public_host", lambda h, p: None)
        p.start()
        self.addCleanup(p.stop)

    def test_set_read_and_lights(self):
        st, r = self.call("/api/calendar/settings", {"enabled": True, "url": "webcal://calendar.example.com/x/private-abc123/basic.ics"})
        self.assertEqual(st, 200, r)
        self.assertEqual(self.app.store.secrets["calendar_url"], "https://calendar.example.com/x/private-abc123/basic.ics")
        self.assertNotIn("private-abc123", json.dumps(self.app.store.settings), "the address is a secret, not a setting")
        self.assertNotIn("private-abc123", json.dumps(r))
        st, r = self.call("/api/calendar/refresh", {})
        self.assertEqual(st, 200, r)
        self.assertEqual([(e["look"], e["pattern"]) for e in r["events"]], [("Christmas", "Christmas"), ("Nope", None)])
        rules = [x for x in self.app.cfg.schedule.rules if getattr(x, "calendar", False)]
        self.assertEqual(len(rules), 1, "the event naming a pattern of yours, on its date")
        self.assertTrue(rules[0].applies_on(self.today))
        self.assertNotIn("Doctor", (self.app.store.dir / "calendar.json").read_text(), "nothing else in the calendar is kept")

    def test_checked_before_saving(self):
        for body, why in (({"enabled": True}, "address first"), ({"url": "http://x.com/a.ics"}, "https"),
                          ({"keyword": "1234"}, "letters"), ({"allday_on": "noonish"}, "time")):
            st, r = self.call("/api/calendar/settings", body)
            self.assertEqual(st, 400, body)
            self.assertIn(why, r["error"])
        self.assertNotIn("calendar_url", self.app.store.secrets)
        self.assertFalse((self.app.store.settings.get("calendar") or {}).get("enabled"))

    def test_removing_the_address_ends_its_events(self):
        self.call("/api/calendar/settings", {"enabled": True, "url": "https://calendar.example.com/a.ics"})
        self.call("/api/calendar/refresh", {})
        st, r = self.call("/api/calendar/settings", {"url": "", "enabled": False})
        self.assertEqual(st, 200, r)
        self.assertEqual(r["events"], [])
        self.assertFalse([x for x in self.app.cfg.schedule.rules if getattr(x, "calendar", False)])

    def test_who_may(self):
        self.call("/api/password", {"new": "porchlights1"})
        self.call("/api/users", {"username": "ed", "role": "editor", "password": "porchlights3"})
        self.call("/api/users", {"username": "vi", "role": "viewer", "password": "porchlights4"})
        ed = self.call("/api/login", {"username": "ed", "password": "porchlights3"}, PROXY)[1]["token"]
        vi = self.call("/api/login", {"username": "vi", "password": "porchlights4"}, PROXY)[1]["token"]
        st, _ = self.call("/api/calendar/settings", {"enabled": False}, {**PROXY, "X-Session": ed})
        self.assertEqual(st, 403, "Administrators only")
        st, r = self.call("/api/calendar", None, {**PROXY, "X-Session": vi})
        self.assertEqual((st, r["hint"]), (200, ""), "anyone sees the events, never the address")
        import copy
        s = copy.deepcopy(self.call("/api/settings", None, {**PROXY, "X-Session": ed})[1])
        s["calendar"] = {"enabled": True}
        st, r = self.call("/api/settings", s, {**PROXY, "X-Session": ed})
        self.assertEqual(st, 403, "nor through the settings")
        tok = self.token(role="admin")
        st, _ = self.call("/api/calendar/settings", {"enabled": False}, {**H, "Authorization": "Bearer " + tok})
        self.assertEqual(st, 403, "never with an API token")


try:
    from playwright.sync_api import sync_playwright
except ImportError:            # pragma: no cover
    sync_playwright = None
from tests.test_local43 import ServerBase   # noqa: E402
SHOT = None                                 # a path to look at the panel


@unittest.skipIf(sync_playwright is None, "Playwright isn't installed")
class Page(ServerBase):
    def test_set_it_up_on_the_schedule_tab(self):
        import threading
        from eaveluxos.server import make_server
        today = self.app.cfg.loc.now().date()
        body = ICS.replace("{d}", today.strftime("%Y%m%d"))
        self.app.calendar.fetch = lambda url: body.encode()
        p = mock.patch.object(CF, "_public_host", lambda h, p: None)
        p.start()
        self.addCleanup(p.stop)
        import copy
        s = copy.deepcopy(self.app.store.settings)
        s["effects"]["christmas"] = {"label": "Christmas", "colors": ["#FF0000", "#00AA00"]}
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
            self.skipTest(f"Chromium can't start: {e}")
        self.addCleanup(pw.stop)
        self.addCleanup(br.close)
        errs = []
        pg = br.new_page(viewport={"width": 1100, "height": 1000})
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(f"http://localhost:{srv.server_address[1]}/#schedule")
        pg.wait_for_selector('[data-fold="calendar"]')
        if "closed" in (pg.get_attribute('[data-fold="calendar"]', "class") or ""):
            pg.click('[data-fold="calendar"] .foldbar')
        pg.wait_for_selector("#calurl")
        pg.check("#calon")
        pg.fill("#calurl", "webcal://calendar.example.com/x/private-abc/basic.ics")
        pg.click("[data-calsave]")
        pg.wait_for_selector("[data-calnow]")
        pg.click("[data-calnow]")
        pg.wait_for_selector("#calbox >> text=✓ Christmas")
        txt = pg.inner_text("#calbox")
        self.assertIn("No pattern named “Nope”", txt)
        self.assertNotIn("Doctor", txt)
        self.assertIn("Saved (calendar.example.com", pg.get_attribute("#calurl", "placeholder"))
        self.assertIn("Lights", pg.text_content('[data-fold="calendar"] .fs'), "the summary on the bar")
        if SHOT:
            pg.locator('[data-fold="calendar"]').screenshot(path=SHOT)
        self.assertEqual(errs, [])


class ReviewFixes(unittest.TestCase):
    def test_1_a_repeat_from_years_ago(self):
        old = ev("Lights: Porch", "DTSTART;TZID=America/New_York:20150101T180000", "DTEND;TZID=America/New_York:20150101T200000",
                 extra="RRULE:FREQ=DAILY\n")
        o = CF.occurrences(cal(old), NY, D1, date(2026, 12, 3))
        self.assertEqual([x["date"] for x in o], ["2026-12-01", "2026-12-02", "2026-12-03"])
        wk = ev("Lights: Sundays", "DTSTART;VALUE=DATE:20120101", "DTEND;VALUE=DATE:20120102", uid="w",
                extra="RRULE:FREQ=WEEKLY;INTERVAL=2;BYDAY=SU\n")
        days = [x["date"] for x in CF.occurrences(cal(wk), NY, D1, D2)]
        self.assertEqual(len(days), 1)
        self.assertEqual(date.fromisoformat(days[0]).weekday(), 6)
        self.assertEqual((date.fromisoformat(days[0]) - date(2012, 1, 1)).days % 14, 0, "every other Sunday, counted from the first")
        mo = ev("Lights: Monthly", "DTSTART;VALUE=DATE:20100105", None, uid="m", extra="RRULE:FREQ=MONTHLY\n")
        self.assertEqual([x["date"] for x in CF.occurrences(cal(mo), NY, D1, D2)], ["2026-12-05"])

    def test_2_a_mixed_start_and_end_is_skipped(self):
        odd = ev("Lights: Odd", "DTSTART:20261205T220000Z", "DTEND;VALUE=DATE:20261206", extra="RRULE:FREQ=DAILY;COUNT=2\n")
        fine = ev("Lights: Fine", "DTSTART:20261205T220000Z", "DTEND:20261206T020000Z", uid="f")
        self.assertEqual([x["look"] for x in CF.occurrences(cal(odd, fine), NY, D1, D2)], ["Fine"])


class LoopKeepsGoing(unittest.TestCase):
    """4.34.3: a failure reading the settings ended the calendar's thread for
    good (seen on GitHub's Windows tests); now it's tried again, and a closed
    database (the app stopping) ends it quietly."""

    class Ticks:
        def __init__(self, n, clock):
            self.n, self.clock = n, clock

        def wait(self, t):
            self.n -= 1
            self.clock[0] += 100_000            # each wait: long enough for the next try
            return self.n < 0

    def feed(self, n):
        import tempfile, shutil
        d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, d, True)
        clock = [0.0]
        f = CF.CalendarFeed(d, fetch_fn=lambda u: b"", now=lambda: clock[0])
        f.stop = self.Ticks(n, clock)
        f.refresh = lambda *a: False
        return f, clock

    def test_tried_again_after_a_failure(self):
        f, clock = self.feed(3)
        calls = []

        def args():
            calls.append(1)
            if len(calls) == 1:
                raise OSError("the settings can't be read for a moment")
            return ("https://example.org/a.ics", "Lights:", None, None)
        with self.assertLogs(CF.log, "ERROR"):
            f._loop(args)
        self.assertEqual(len(calls), 3, "kept going")

    def test_a_closed_database_ends_it(self):
        import sqlite3
        f, clock = self.feed(5)
        calls = []

        def args():
            calls.append(1)
            raise sqlite3.ProgrammingError("Cannot operate on a closed database.")
        f._loop(args)
        self.assertEqual(len(calls), 1)
