"""4.45.38: three sign-in features the owner asked for (Dec 27).

1. A sign-in from a device the account hasn't used before is reported.
2. More of the changes that are hard to undo ask a signed-in phone for the
   password again (22 did already; server.SENSITIVE).
3. Editors and Viewers can be given hours. Outside them they are signed out
   at their next request and can't sign in; Administrators never are."""
import datetime
import time
import unittest

from eaveluxos import server, store
from pathlib import Path

from tests import test_roles
from tests.test_roles import PROXY

Roles = None      # (named here, the loader would run the role tests again)

DEV_A, DEV_B = "a" * 32, "b" * 32
PHONE = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 Version/18.0 Mobile/15E148 Safari/604.1"


class Base(test_roles.Roles):
    def setUp(self):
        super().setUp()
        self.sent = []
        self.app.alerts.send_raw = lambda *a: self.sent.append(a)
        self.app.alerts.update({"enabled": True, "topic": "eaveluxos-test-topic-1"})

    def sign_in(self, name, device=DEV_A, hdr=PROXY, pw="password-xxxx"):
        body = {"username": name, "password": pw, "device": PHONE}
        if device is not None:
            body["device_id"] = device
        return self.call("/api/login", body, hdr)

    def alerts(self):
        end = time.monotonic() + 3              # (sent from the alert's own thread)
        while not self.sent and time.monotonic() < end:
            time.sleep(0.02)
        time.sleep(0.05)
        return [a[1] for a in self.sent]

    def audit(self):
        return [r["what"] for r in self.app.store.audit_rows()]


class NewDevice(Base):
    def test_the_first_sign_in_from_a_device_is_reported_once(self):
        self.add("owner", "admin")
        self.assertEqual(self.sign_in("owner")[0], 200)
        self.assertEqual(self.alerts(), ["EaveLuxOS: Sign-in from a new device"])
        self.assertIn("Signed in from a new device", self.audit())
        self.sent.clear()
        self.app._device_alerts.clear()
        self.assertEqual(self.sign_in("owner")[0], 200)
        self.assertEqual(self.alerts(), [], "the same device again is not news")

    def test_the_alert_says_who_and_roughly_what_and_no_more(self):
        self.add("owner", "admin")
        self.add("sam", "editor")
        self.sign_in("sam")
        self.alerts()
        text = self.sent[0][2]
        self.assertIn("sam signed in from a device this account hasn't used before", text)
        self.assertIn("Safari on iPhone", text)
        self.assertIn("203.0.113.66", text)
        self.assertNotIn(DEV_A, text)
        self.assertNotIn("password", text.split("If that wasn't")[0])
        self.assertEqual(self.sent[0][4], "high")

    def test_another_device_and_another_account_are_each_new(self):
        self.add("owner", "admin")
        self.add("sam", "viewer")
        self.sign_in("owner")
        self.alerts()
        self.sent.clear()
        self.app._device_alerts.clear()
        self.sign_in("owner", DEV_B)
        self.assertEqual(len(self.alerts()), 1, "the same account, another device")
        self.sent.clear()
        self.sign_in("sam", DEV_A)
        self.assertEqual(len(self.alerts()), 1, "a device one account knows is new to another")

    def test_a_device_that_does_not_say_which_it_is_counts_as_new_every_time(self):
        self.add("owner", "admin")
        for bad in (None, "", "short", "x" * 65, "has spaces in it !!", 12345678901234567):
            self.sent.clear()
            self.app._device_alerts.clear()
            self.assertEqual(self.sign_in("owner", bad)[0], 200, bad)
            self.assertEqual(len(self.alerts()), 1, bad)
        self.assertIn("didn't say which it is", self.sent[0][2])
        n = self.app.store.con.execute("SELECT COUNT(*) FROM devices").fetchone()[0]
        self.assertEqual(n, 0, "nothing is kept for them")

    def test_only_the_name_s_sha256_is_kept(self):
        self.add("owner", "admin")
        self.sign_in("owner")
        rows = self.app.store.con.execute("SELECT hash, label FROM devices").fetchall()
        self.assertEqual(len(rows), 1)
        self.assertNotIn(DEV_A, rows[0][0])
        self.assertEqual(len(rows[0][0]), 64)

    def test_a_wrong_password_reports_nothing_and_learns_nothing(self):
        self.add("owner", "admin")
        self.assertEqual(self.sign_in("owner", pw="not-the-password")[0], 403)
        time.sleep(0.2)
        self.assertEqual(self.sent, [])
        self.assertEqual(self.app.store.con.execute("SELECT COUNT(*) FROM devices").fetchone()[0], 0)

    def test_signing_in_at_this_computer_is_remembered_not_reported(self):
        self.add("owner", "admin")
        self.app.store.save_secrets(local_login=True)
        from tests.test_roles import H
        self.assertEqual(self.sign_in("owner", hdr=H)[0], 200)
        time.sleep(0.2)
        self.assertEqual(self.sent, [])
        self.assertEqual(self.app.store.con.execute("SELECT COUNT(*) FROM devices").fetchone()[0], 1)

    def test_with_alerts_off_it_is_still_in_the_log_and_the_audit_log(self):
        self.add("owner", "admin")
        self.app.alerts.update({"enabled": False})
        with self.assertLogs("eaveluxos", "WARNING") as got:
            self.sign_in("owner")
        self.assertTrue(any("hasn't used before" in m for m in got.output), got.output)
        time.sleep(0.2)
        self.assertEqual(self.sent, [])
        self.assertIn("Signed in from a new device", self.audit())

    def test_a_burst_of_them_sends_one_alert_a_minute_for_an_account(self):
        self.add("owner", "admin")
        for _ in range(4):
            self.sign_in("owner", None)
        self.assertEqual(len(self.alerts()), 1)
        self.assertEqual(self.audit().count("Signed in from a new device"), 4, "each one is in the audit log")

    def test_an_alert_server_that_hangs_does_not_hold_the_sign_in(self):
        self.add("owner", "admin")
        import threading
        hang, went = threading.Event(), threading.Event()
        self.app.alerts.send_raw = lambda *a: (went.set(), hang.wait(20))
        t = time.monotonic()
        self.assertEqual(self.sign_in("owner")[0], 200)
        self.assertLess(time.monotonic() - t, 4)
        self.assertTrue(went.wait(5), "and the alert was on its way")
        hang.set()
        time.sleep(0.2)                         # (its thread writes the alert history before the folder goes)

    def test_deleting_the_account_forgets_its_devices(self):
        self.add("owner", "admin")
        sam = self.add("sam", "viewer")
        self.sign_in("sam")
        self.assertEqual(self.call("/api/users/delete", {"id": sam["id"]})[0], 200)
        self.assertEqual(self.app.store.con.execute("SELECT COUNT(*) FROM devices").fetchone()[0], 0)

    def test_at_most_fifty_are_kept_for_an_account(self):
        self.add("owner", "admin")
        uid = self.app.store.user_by_name("owner")[0]["id"]
        for i in range(store.DEVICES_KEPT + 5):
            self.assertTrue(self.app.store.note_device(uid, f"device-number-{i:04d}-xxxx"))
        self.assertEqual(self.app.store.con.execute("SELECT COUNT(*) FROM devices").fetchone()[0], store.DEVICES_KEPT)
        self.assertFalse(self.app.store.note_device(uid, f"device-number-{store.DEVICES_KEPT + 4:04d}-xxxx"), "the newest is known")

    def test_what_a_device_calls_itself_is_cut_down_before_it_is_shown(self):
        self.assertEqual(server._brief_agent(PHONE), "Safari on iPhone")
        self.assertEqual(server._brief_agent("Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0 Safari/537.36 Edg/131.0"), "Edge on Windows")
        odd = server._brief_agent("curl/8\n<b>\x1b[31m" + "z" * 300)
        self.assertNotIn("\n", odd)
        self.assertNotIn("<", odd)
        self.assertLessEqual(len(odd), 60)
        self.assertEqual(server._brief_agent(""), "an unnamed device")


class PasswordAgain(Base):
    NEWLY = ("/api/device/update", "/api/local/ports", "/api/local/address", "/api/musiclink/address",
             "/api/alerts/settings", "/api/update/settings", "/api/backups/restore", "/api/history/restore",
             "/api/local/delete")

    def test_they_are_on_the_list(self):
        for p in self.NEWLY:
            self.assertIn(p, server.SENSITIVE, p)

    def test_each_is_a_route_only_an_administrator_has(self):
        src = Path(server.__file__).read_text(encoding="utf-8")
        for p in self.NEWLY:
            self.assertIn(f'"{p}"', src.split("def do_POST")[1], p)
            self.assertNotIn(p, server.EDITOR_POSTS, p)
            self.assertNotIn(p, server.VIEWER_POSTS, p)

    def test_a_signed_in_phone_is_asked_and_this_computer_is_not(self):
        self.add("owner", "admin")
        st, r = self.sign_in("owner")
        phone = {**PROXY, "X-Session": r["token"]}
        for p in self.NEWLY:
            st, r = self.call(p, {}, phone)
            self.assertEqual((st, r.get("reauth")), (403, True), p)
        st, r = self.call("/api/update/settings", {"enabled": False, "confirm_password": "wrong-one-xx"}, phone)
        self.assertEqual((st, r.get("reauth")), (403, True))
        st, r = self.call("/api/update/settings", {"enabled": False, "confirm_password": "password-xxxx"}, phone)
        self.assertEqual(st, 200, r)
        st, r = self.call("/api/update/settings", {"enabled": True}, phone)
        self.assertEqual(st, 200, "for five minutes after, it isn't asked again")
        st, r = self.call("/api/update/settings", {"enabled": True})          # this computer
        self.assertEqual(st, 200, r)

    def test_an_editor_is_refused_before_any_password_is_asked(self):
        self.add("owner", "admin")
        self.add("sam", "editor")
        st, r = self.sign_in("sam")
        st, r = self.call("/api/device/update", {}, {**PROXY, "X-Session": r["token"]})
        self.assertEqual(st, 403)
        self.assertFalse(r.get("reauth"))


class Hours(Base):
    def at(self, hhmm):
        h, m = map(int, hhmm.split(":"))
        self.app.now = lambda: datetime.datetime(2026, 12, 27, h, m).astimezone()

    def setUp(self):
        super().setUp()
        self.add("owner", "admin")
        self.add("ed", "editor")
        self.add("vi", "viewer")
        self.app.alerts.update({"enabled": False})

    def test_spans_are_read_strictly(self):
        self.assertEqual(store.parse_access_hours("07:00-22:00"), (420, 1320))
        self.assertEqual(store.parse_access_hours("18:00-01:00"), (1080, 60))
        for bad in ("7:00-22:00", "07:00-07:00", "24:00-01:00", "07:60-08:00", "07:00", "", None, 7, "07:00-22:00\n", " 07:00-22:00"):
            self.assertIsNone(store.parse_access_hours(bad), repr(bad))

    def test_inside_and_outside_also_past_midnight(self):
        day, night = (420, 1320), (1080, 60)
        self.assertTrue(store.in_access_hours(day, 420))
        self.assertTrue(store.in_access_hours(day, 1319))
        self.assertFalse(store.in_access_hours(day, 1320))
        self.assertFalse(store.in_access_hours(day, 419))
        self.assertTrue(store.in_access_hours(night, 1439))
        self.assertTrue(store.in_access_hours(night, 0))
        self.assertFalse(store.in_access_hours(night, 60))
        self.assertFalse(store.in_access_hours(night, 720))

    def test_with_no_hours_set_nothing_changes(self):
        self.at("03:00")
        self.assertEqual(self.sign_in("ed")[0], 200)
        self.assertEqual(self.app.outside_hours({"role": "editor"}), "")

    def test_outside_them_an_editor_or_viewer_cannot_sign_in_and_is_told_why(self):
        self.app.store.set_access_hours("07:00-22:00")
        self.at("23:15")
        for who, role in (("ed", "Editor"), ("vi", "Viewer")):
            st, r = self.sign_in(who)
            self.assertEqual(st, 403, who)
            self.assertIn(f"{role} accounts can use the app from 7:00 AM to 10:00 PM", r["error"])
        self.assertEqual(self.app.store.con.execute("SELECT COUNT(*) FROM sessions").fetchone()[0], 0)
        self.at("07:00")
        self.assertEqual(self.sign_in("ed")[0], 200)

    def test_a_wrong_password_outside_them_is_told_nothing_about_hours(self):
        self.app.store.set_access_hours("07:00-22:00")
        self.at("23:15")
        st, r = self.sign_in("ed", pw="not-the-password")
        self.assertEqual(st, 403)
        self.assertNotIn("7:00", r["error"])

    def test_being_refused_for_the_hour_is_not_counted_as_a_wrong_password(self):
        self.app.store.set_access_hours("07:00-22:00")
        self.at("23:15")
        for _ in range(12):
            self.assertEqual(self.sign_in("ed")[0], 403)
        self.at("08:00")
        self.assertEqual(self.sign_in("ed")[0], 200, "not locked out by it")

    def test_signed_in_when_they_end_out_at_the_next_request(self):
        self.app.store.set_access_hours("07:00-22:00")
        self.at("21:59")
        st, r = self.sign_in("ed")
        ed = {**PROXY, "X-Session": r["token"]}
        self.assertEqual(self.call("/api/settings", hdr=ed)[0], 200)
        self.at("22:00")
        with self.assertLogs("eaveluxos", "INFO") as got:
            self.assertEqual(self.call("/api/settings", hdr=ed)[0], 401)
        self.assertTrue(any("ed was signed out" in m for m in got.output), got.output)
        self.at("09:00")
        self.assertEqual(self.call("/api/settings", hdr=ed)[0], 401, "the sign-in is gone, not asleep")

    def test_an_administrator_is_never_held_to_them(self):
        self.app.store.set_access_hours("07:00-22:00")
        self.at("03:00")
        st, r = self.sign_in("owner")
        self.assertEqual(st, 200)
        self.assertEqual(self.call("/api/settings", hdr={**PROXY, "X-Session": r["token"]})[0], 200)
        self.assertEqual(self.call("/api/settings")[0], 200, "nor is this computer")

    def test_only_an_administrator_sets_them_and_a_phone_is_asked_for_the_password(self):
        st, r = self.sign_in("ed")
        ed = {**PROXY, "X-Session": r["token"]}
        self.assertEqual(self.call("/api/session_policy", {"access_hours": None}, ed)[0], 403)
        st, r = self.sign_in("owner")
        ow = {**PROXY, "X-Session": r["token"]}
        st, r = self.call("/api/session_policy", {"access_hours": "07:00-22:00"}, ow)
        self.assertEqual((st, r.get("reauth")), (403, True))
        st, r = self.call("/api/session_policy", {"access_hours": "07:00-22:00", "confirm_password": "password-xxxx"}, ow)
        self.assertEqual((st, r.get("access_hours")), (200, "07:00-22:00"), r)
        self.assertEqual(self.app.store.access_hours(), (420, 1320))
        st, r = self.call("/api/session", hdr=ow)
        self.assertEqual(self.call("/api/session_policy", {"access_hours": None}, ow)[0], 200)
        self.assertIsNone(self.app.store.access_hours())

    def test_a_span_that_is_not_one_is_refused_and_nothing_changes(self):
        self.app.store.set_access_hours("07:00-22:00")
        for bad in ("7-22", "07:00-07:00", 7, ["07:00", "22:00"], "07:00-25:00"):
            st, r = self.call("/api/session_policy", {"access_hours": bad})
            self.assertEqual(st, 400, bad)
        self.assertEqual(self.app.store.access_hours(), (420, 1320))

    def test_the_idle_time_is_still_set_the_old_way(self):
        st, r = self.call("/api/session_policy", {"idle_hours": 24})
        self.assertEqual((st, r["idle_hours"]), (200, 24))
        st, r = self.call("/api/session_policy", {"idle_hours": 1, "access_hours": "08:00-20:00"})
        self.assertEqual((st, r["idle_hours"], r["access_hours"]), (200, 1, "08:00-20:00"))

    def test_an_api_token_is_not_an_account_and_keeps_working(self):
        self.app.store.set_access_hours("07:00-22:00")
        self.at("03:00")
        self.assertEqual(self.app.outside_hours({"role": "editor", "token": True, "local": False}),
                         self.app.outside_hours({"role": "editor"}))
        # (the check is on sessions and sign-ins only: App.outside_hours isn't asked about tokens)
        src = Path(server.__file__).read_text(encoding="utf-8")
        i = src.index("def _user(self) -> dict | None:")
        body = src[i:src.index("def _bearer", i)]
        self.assertLess(body.index("token_user"), body.index("outside_hours"))
        self.assertIn("elif self._local()", body)

    def test_they_come_back_with_an_encrypted_backup(self):
        self.assertIn("access_hours", server.App.BACKUP_SECRETS)

    def test_the_page_has_the_setting_and_says_what_it_does_not_do(self):
        js = (Path(server.__file__).parent / "static" / "app.js").read_text(encoding="utf-8")
        self.assertIn('id="hourson"', js)
        self.assertIn("Administrators are never held to them", js)
        self.assertIn("a pattern or schedule already set keeps running", js)
        self.assertIn("device_id: deviceId()", js)


for _c in (Base, NewDevice, PasswordAgain, Hours):       # (the role tests themselves aren't run again here)
    for _n in [n for n in dir(test_roles.Roles) if n.startswith("test_")]:
        setattr(_c, _n, None)
globals().pop("_c", None), globals().pop("_n", None)      # (left in the module, the loader would run that class twice)

if __name__ == "__main__":
    unittest.main()
