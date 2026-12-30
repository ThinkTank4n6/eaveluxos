# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""4.45.37: a second program's audit of 4.45.36, each finding tried here
before anything was changed. The ones that held and are fixed:

 EL36-01  My own new password saved the whole account again from what was
          read when the request arrived, undoing an Administrator's change
          made meanwhile (the account turned off, another role or name).
 EL36-02  A house photo could be saved or deleted while a restore that was
          cut off still couldn't be finished; the next start then finished
          that restore over it.
 EL36-03  The record of a restore under way was rewritten in place, and one
          that couldn't be read was deleted.
 EL36-04  The on/off check knew about the Music button and shows from this
          computer, not about a music show from the schedule or a paused
          schedule: a check queued just before could send into them.
 EL36-05  A Music zones show on one controller stopped the check for all.
 EL36-06  Home said nothing when the controller couldn't be asked."""
import json
import os
import subprocess
import threading
import time
import types
import unittest
from pathlib import Path
from unittest import mock

from eaveluxos import controller as C, server, store
from eaveluxos.server import ApiError
from tests import test_audit44526 as web, test_audit44527 as restore, test_confirm44533 as base

HERE = Path(__file__).resolve().parent
DEV = base.DEV
JPEG = restore.JPEG


class SteppedBack(base.Base):
    """EL36-04."""

    def hands_off(self, reason):
        t = C.Target(f"{reason}|x", True, None, {}, reason, "Evening show" if reason == "music" else "Schedule paused",
                     None, hands_off=True)
        self.c._target = lambda commit=True: t
        self.addCleanup(lambda: self.c.__dict__.pop("_target", None))

    def nothing_done(self, n, said, why):
        self.assertTrue(any(f"wasn't asked whether its lights are on: {why}." in r for r in said), said)
        self.assertEqual(self.sent()[n:], [], "nothing sent over the home network")
        self.assertEqual(self.cloud_switches(), [], "nor through Trimlight's cloud")
        self.assertEqual(self.checks(), [], "and that check is over")

    def test_a_music_show_from_the_schedule(self):
        self.ctl.deaf_power = 99
        self.set(True)
        n = len(self.sent())
        self.assertIsNone(self.c.music, "not the Music button: the schedule's own show")
        self.hands_off("music")
        self.nothing_done(n, self.step()[1], "a music show is running")

    def test_a_paused_schedule(self):
        self.ctl.deaf_power = 99
        self.set(True)
        n = len(self.sent())
        self.hands_off("paused")                    # "this app leaves the lights as they are"
        self.nothing_done(n, self.step()[1], "the schedule is paused")

    def test_before_it_sends_again_and_before_the_cloud(self):
        for upto in (1, 2):
            with self.subTest(upto):
                self.c.__dict__.pop("_target", None)
                self.set(False)
                self.step()
                self.ctl.deaf_power = 99
                self.set(True)
                for _ in range(upto):
                    self.step()
                n, cloud = len(self.sent()), len(self.cloud_switches())
                self.hands_off("paused")
                self.step()
                self.assertEqual((self.sent()[n:], len(self.cloud_switches())), ([], cloud))
                self.ctl.deaf_power = 0

    def test_stepping_back_ends_every_check_under_way(self):
        self.ctl.deaf_power = 99
        self.set(True)
        old = self.checks()[0]
        self.hands_off("music")
        with self.c.lock:
            self.c._invalidate()
        self.c.next_try = 0
        self.c.tick()                               # the show begins: nothing is sent, and the checks are dropped
        self.assertEqual(self.c.switch_check, {})
        self.c.__dict__.pop("_target", None)        # (even if the show were over by the time the old check runs)
        n = len(self.sent())
        old.fn(*old.args)
        self.assertEqual(self.sent()[n:], [])

    def test_a_target_that_cant_be_worked_out_sends_nothing(self):
        self.ctl.deaf_power = 99
        self.set(True)
        n = len(self.sent())

        def broken(commit=True):
            raise RuntimeError("settings being saved")
        self.c._target = broken
        self.addCleanup(lambda: self.c.__dict__.pop("_target", None))
        self.step()
        self.assertEqual((self.sent()[n:], self.cloud_switches()), ([], []))

    def test_an_ordinary_target_is_checked_as_before(self):
        self.set(True)
        _, said = self.step()
        self.assertTrue(any("confirmed its lights are on" in r for r in said), said)
        self.assertEqual(self.c._confirm_show(DEV), "")


class EachController(base.Base):
    """EL36-05."""

    def test_a_music_zones_show_counts_for_its_own_controller(self):
        f = self.c.show_running
        self.app.zoneshows["TL-OTHER"] = types.SimpleNamespace(running=lambda: True)
        self.addCleanup(self.app.zoneshows.clear)
        self.assertFalse(f(DEV))
        self.assertTrue(f("TL-OTHER"))
        self.assertTrue(f(), "asked without a controller: any")
        self.assertEqual(self.c._confirm_show(DEV), "")
        self.assertEqual(self.c._confirm_show("TL-OTHER"), "a music show is running")

    def test_and_this_controllers_on_is_still_confirmed(self):
        self.app.zoneshows["TL-OTHER"] = types.SimpleNamespace(running=lambda: True)
        self.addCleanup(self.app.zoneshows.clear)
        self.ctl.deaf_power = 1
        self.set(True)
        _, said = self.step()
        self.assertTrue(any("sent it again" in r for r in said), said)
        self.assertEqual(self.ctl.switch, 1)

    def test_music_from_this_computer_and_a_job_still_count_for_all(self):
        f = self.c.show_running
        self.app.lanshow.running = lambda: True
        self.assertTrue(f(DEV))
        self.app.lanshow.running = lambda: False
        with self.app.local_busy:
            self.assertTrue(f(DEV))
        self.assertFalse(f(DEV))


class HomeSays(unittest.TestCase):
    """EL36-06."""

    def subs(self, cases):
        src = (HERE.parent / "eaveluxos" / "static" / "app.js").read_text(encoding="utf-8")
        i, k = src.index("function stateLine(st) {"), src.index("function lightsCheck(st) {")      # (4.45.41)
        fn = src[k:src.index("\n}", k)] + "\n}\n" + src[i:src.index("return { head, sub };", i)] + "return { head, sub }; }"
        js = ("const ctlList = () => [];\n" + fn + "\nconsole.log(JSON.stringify(JSON.parse(process.argv[1]).map(c => stateLine(c).sub)))")
        out = subprocess.run(["node", "-e", js, json.dumps(cases)], capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(out.returncode, 0, out.stderr)
        return json.loads(out.stdout)

    def test_not_confirmed(self):
        t = lambda reason, **k: {"on": True, "effect": "Christmas", "reason": reason, "applied": True, **k}
        unk, chk, bad = {"a": {"state": "unknown"}}, {"a": {"state": "checking"}}, {"a": {"state": "failed"}}
        plain, unknown, music, paused, checking, failed, both, sending = self.subs([
            {"target": t("manual"), "switch_check": {}},
            {"target": t("manual"), "switch_check": unk},
            {"target": t("music"), "switch_check": unk, "music": {"scheduled": False, "until": None}},
            {"target": t("paused"), "switch_check": unk, "paused": {"since": "4:00 PM"}},
            {"target": t("manual"), "switch_check": {**unk, "b": chk["a"]}},
            {"target": t("manual"), "switch_check": {**unk, "b": bad["a"]}},
            {"target": t("manual"), "switch_check": {"a": {"state": "confirmed"}, "b": unk["a"]}},
            {"target": t("manual", applied=False), "switch_check": unk}])
        self.assertEqual(unknown, plain + " Not confirmed by the controller.")
        self.assertNotIn("Not confirmed", music, "the app has stepped back for the show")
        self.assertNotIn("Not confirmed", paused)
        self.assertTrue(checking.endswith(" Checking with the controller…"), "asking outranks it")
        self.assertTrue(failed.endswith(" A controller says otherwise: see Activity below."), "and a refusal outranks both")
        self.assertTrue(both.endswith(" Not confirmed by the controller."), "one of two controllers")
        self.assertNotIn("Not confirmed", sending)


class Photos(restore.Base):
    """EL36-02 and EL36-03."""

    def stuck(self):
        """A restore that failed, with a photo that couldn't be put back, and still can't be."""
        self.double_fault()
        self.assertTrue((self.d / "restore.journal").is_file())
        return self.failing()

    def test_a_photo_isnt_saved_over_a_restore_that_cant_be_finished(self):
        with self.stuck(), self.assertLogs("eaveluxos", "ERROR"):
            with self.assertRaises(ApiError) as e:
                self.new.save_photo(self.d / "front.jpg", JPEG + b" a new one")
        self.assertEqual(e.exception.code, 409)
        self.assertIn("hasn't been cleared up yet", str(e.exception))
        self.assertNotEqual((self.d / "front.jpg").read_bytes(), JPEG + b" a new one")
        self.assertTrue((self.d / "restore.journal").is_file())
        self.assertTrue((self.d / "front.jpg.before").is_file(), "the photo from before is still there to put back")
        self.assertFalse([f.name for f in self.d.iterdir() if f.name.endswith(".tmp")])

    def test_nor_deleted(self):
        with self.stuck(), self.assertLogs("eaveluxos", "ERROR"):
            with self.assertRaises(ApiError) as e:
                self.new.delete_photo(self.d / "side.jpg")
        self.assertEqual(e.exception.code, 409)
        self.assertTrue((self.d / "side.jpg").is_file())

    def test_once_it_can_be_finished_both_work(self):
        self.double_fault()
        with self.assertLogs("eaveluxos", "WARNING"):
            self.new.save_photo(self.d / "back.jpg", JPEG + b" new back")
        self.assertFalse((self.d / "restore.journal").exists())
        self.assertEqual((self.d / "front.jpg").read_bytes(), JPEG + b" old front", "the restore was finished first")
        self.new.delete_photo(self.d / "back.jpg")
        self.assertFalse((self.d / "back.jpg").exists())
        self.new.delete_photo(self.d / "back.jpg")          # (already gone: fine)

    def test_with_no_restore_under_way_nothing_changes(self):
        self.new.save_photo(self.d / "front.jpg", JPEG + b" a new one")
        self.assertEqual((self.d / "front.jpg").read_bytes(), JPEG + b" a new one")
        self.new.delete_photo(self.d / "front.jpg")
        self.assertFalse((self.d / "front.jpg").exists())

    def test_the_record_is_never_half_written(self):
        j = self.d / "restore.journal"
        self.new._write_journal(j, {"rev": 7, "photos": [{"name": "front.jpg", "existed": True}]})
        whole = j.read_text(encoding="utf-8")
        self.assertEqual(json.loads(whole)["rev"], 7)

        def cut(obj, fp, *a, **k):
            fp.write('{"rev": 0, "undo": tr')              # the disk fills here
            raise OSError(28, "No space left on device")
        with mock.patch.object(server.json, "dump", cut):
            with self.assertRaises(OSError):
                self.new._write_journal(j, {"rev": 0, "undo": True, "photos": []})
        self.assertEqual(j.read_text(encoding="utf-8"), whole, "the record from before, whole")
        self.assertEqual(sorted(f.name for f in self.d.iterdir() if "journal" in f.name), ["restore.journal"])
        j.unlink()

    def test_a_stuck_photo_whose_record_cant_be_rewritten_is_still_put_back(self):
        real = self.new._write_journal
        calls = []

        def full(journal, plan):
            calls.append(plan)
            if plan.get("undo"):
                raise OSError(28, "No space left on device")
            return real(journal, plan)
        self.new._write_journal = full
        self.double_fault()
        self.assertTrue(any(p.get("undo") for p in calls), "the rewrite was tried")
        plan = json.loads((self.d / "restore.journal").read_text(encoding="utf-8"))
        self.assertNotIn("undo", plan, "the record from before the swap is what remains")
        self.assertTrue((self.d / "front.jpg.before").is_file())
        with self.assertLogs("eaveluxos", "WARNING"):
            self.new._finish_restore()                      # the next start
        self.assertEqual(self.photos(self.new), self.before, "every photo as before the restore")
        self.assertEqual(sorted(f.name for f in self.d.iterdir()), ["front.jpg", "side.jpg"])

    def test_a_record_that_cant_be_read_is_kept(self):
        j = self.d / "restore.journal"
        j.write_text('{"rev": 3, "photos": [{"name": "../../etc/passwd", "existed": true}]}', encoding="utf-8")
        with self.assertLogs("eaveluxos", "WARNING") as cm:
            self.new._finish_restore()
        self.assertFalse(j.exists(), "out of the way: a photo can be saved again")
        kept = [f for f in self.d.iterdir() if f.name.startswith("restore.journal.unreadable-")]
        self.assertEqual(len(kept), 1)
        self.assertIn("passwd", kept[0].read_text(encoding="utf-8"), "what it said is still there to look at")
        self.assertTrue(any(kept[0].name in r for r in cm.output))
        self.assertEqual([p for p in self.photos(self.new) if p[0].endswith(".jpg")], self.before, "the photos as they were")
        self.new.save_photo(self.d / "front.jpg", JPEG + b" a new one")

    def test_the_page_is_told(self):
        from tests import test_roles
        srv = server.make_server(self.new, "127.0.0.1", 0)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(lambda: (srv.shutdown(), srv.server_close()))
        self.port = srv.server_address[1]
        with self.stuck(), self.assertLogs("eaveluxos", "ERROR"):
            st, r = test_roles.Roles.call(self, "/api/photo/delete", {"side": "side"})
        self.assertEqual(st, 409, r)
        self.assertIn("hasn't been cleared up yet", r["error"])
        self.assertTrue((self.d / "side.jpg").is_file())


class OwnPassword(web.Web):
    """EL36-01."""

    def setUp(self):
        super().setUp()                             # (the server, and the accounts owner and sam)
        self.s = self.app.store

    def change(self, meanwhile):
        """sam changes his password; `meanwhile` runs after his current one was checked."""
        h = self.login("sam")
        real = self.s.change_own_password

        def then(*a, **k):
            meanwhile()
            return real(*a, **k)
        with mock.patch.object(self.s, "change_own_password", then):
            return self.call("/api/password", {"current": web.PW, "new": "mine mine mine 22"}, h)

    def test_an_account_turned_off_meanwhile_stays_off(self):
        st, r = self.change(lambda: self.s.save_user(self.uid("sam"), "sam", "editor", True))
        self.assertEqual(st, 400, r)
        self.assertIn("turned off", r["error"])
        u = self.s.user_by_name("sam")
        self.assertTrue(u[0]["disabled"], "it used to be switched back on")
        self.assertTrue(store.check_password(web.PW, u[1]), "and the password isn't changed either")

    def test_a_role_changed_meanwhile_stays_changed(self):
        st, r = self.change(lambda: self.s.save_user(self.uid("sam"), "sam", "viewer", False))
        self.assertEqual(st, 200, r)
        u = self.s.user_by_name("sam")
        self.assertEqual(u[0]["role"], "viewer", "it used to go back to Editor")
        self.assertTrue(store.check_password("mine mine mine 22", u[1]))

    def test_a_name_changed_meanwhile_stays_changed(self):
        uid = self.uid("sam")
        st, r = self.change(lambda: self.s.save_user(uid, "samuel", "editor", False))
        self.assertEqual(st, 200, r)
        self.assertIsNone(self.s.user_by_name("sam"))
        self.assertTrue(store.check_password("mine mine mine 22", self.s.user_by_name("samuel")[1]))

    def test_an_account_deleted_meanwhile(self):
        uid = self.uid("sam")
        st, r = self.change(lambda: self.s.delete_user(uid))
        self.assertEqual(st, 400, r)
        self.assertIsNone(self.s.user_by_name("sam"))

    def test_an_ordinary_change_signs_out_everywhere_else(self):
        other = self.login("sam")
        h = self.login("sam")
        st, r = self.call("/api/password", {"current": web.PW, "new": "mine mine mine 22"}, h)
        self.assertEqual(st, 200, r)
        self.assertEqual(self.call("/api/settings", hdr=h)[0], 200, "this device stays signed in")
        self.assertEqual(self.call("/api/settings", hdr=other)[0], 401)
        u = self.s.user_by_name("sam")
        self.assertEqual((u[0]["role"], bool(u[0]["disabled"])), ("editor", False))
        self.assertEqual(self.login("sam", "mine mine mine 22")["X-Requested-With"], "eaveluxos")

    def test_the_store_method_on_its_own(self):
        uid = self.uid("sam")
        had = self.s.password_hash_of(uid)
        with self.assertRaises(ValueError):
            self.s.change_own_password(uid, "short", checked_hash=had)
        with self.assertRaises(ValueError) as e:
            self.s.change_own_password(uid, "long enough 123", checked_hash="scrypt$not$the$one")
        self.assertIn("changed somewhere else", str(e.exception))
        with self.assertRaises(ValueError):
            self.s.change_own_password("nobody", "long enough 123", checked_hash=had)
        self.assertTrue(store.check_password(web.PW, self.s.password_hash_of(uid)), "nothing was changed by any of those")
        self.s.change_own_password(uid, "long enough 123", checked_hash=had)
        self.assertTrue(store.check_password("long enough 123", self.s.password_hash_of(uid)))
        self.assertTrue(self.s.user_by_name("owner"), "and nobody else's")


for _cls, _base in ((Photos, restore.Base), (OwnPassword, web.Web)):
    for _n in dir(_base):                   # (their own tests aren't run a second time from here)
        if _n.startswith("test_") and _n not in _cls.__dict__:
            setattr(_cls, _n, None)
del _cls, _base, _n                      # 4.45.39: left in the module, the loader ran the last of each a second time


if __name__ == "__main__":
    unittest.main()
