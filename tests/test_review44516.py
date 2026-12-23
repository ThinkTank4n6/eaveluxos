# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""4.45.16: an outside review of 4.45.15. Each finding was checked against
the code first; these are the ones that held, most serious first.

 1. A Viewer was sent who lives here, away mode and arrivals (privacy).
 2. A backup refused part-way had already replaced settings and secrets.
 3. Importing patterns rewrote your own split patterns.
 4. A running scheduler carried on with deleted patterns until a restart.
 5. A backup's camera and Home Assistant secrets weren't put back.
 6. A save made from an overtaken copy wrote older settings back.
 7. Camera settings: the address was saved before the rest was checked.
 8. A backup could be made bigger than this app takes back.
 9. A made-up backup file could ask for 2 GB of memory to unlock.
10. No limit on requests at once."""
import base64
import copy
import json
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from eaveluxos import automations, server, vault
from eaveluxos.schedule import ConfigError
from eaveluxos.server import ApiError, App, make_server
from eaveluxos.store import Conflict, hash_password
from tests import test_roles
from tests.test_local43 import ServerBase

HERE = Path(__file__).resolve().parent
HASH = hash_password("a password")             # 4.45.18: a restored account's password must be one that can be checked
PASS = "correct horse battery staple"
PRESENCE_AUTO = {"id": "welcome", "name": "Welcome home", "enabled": True, "priority": 150, "cooldown": 600, "beats_manual": True,
                 "when": {"type": "arrive", "person": "any"}, "if": [],
                 "then": [{"type": "welcome", "color": "#FFFFFF", "zone": "Porch", "seconds": 120}]}


def other(case):
    """A second install: a new computer."""
    d = Path(tempfile.mkdtemp())
    case.addCleanup(shutil.rmtree, d, True)
    app = App(d, start=False)
    case.addCleanup(app.store.close)
    return app


class Viewers(ServerBase):
    call, add, login = test_roles.Roles.call, test_roles.Roles.add, test_roles.Roles.login

    def setUp(self):
        super().setUp()
        s = copy.deepcopy(self.app.store.settings)
        s.setdefault("map", {})["zones"] = [{"name": "Porch", "start": 5, "end": 14}]
        s["presence"] = {"people": ["Sam", "Alex"]}
        s["away"] = {"enabled": True, "until": "2099-01-05", "minutes": 20}
        plain = {**PRESENCE_AUTO, "id": "dusk", "name": "Dusk", "when": {"type": "lights", "on": True}, "then": [{"type": "flash"}]}
        s["automations"] = [PRESENCE_AUTO, plain]
        try:
            self.app.save_settings(s)
        except ApiError:                       # the plain one's action isn't the point
            s["automations"] = [PRESENCE_AUTO]
            self.app.save_settings(s)
        self.srv = make_server(self.app, "127.0.0.1", 0)
        self.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.addCleanup(self.srv.server_close)
        self.addCleanup(self.srv.shutdown)
        self.add("owner", "admin")
        self.add("guest", "viewer")
        self.add("helper", "editor")
        self.app.presence_set("Sam", "away", "set by hand")
        self.app.ctrl.note("Lights on (Warm)")

    def test_1_a_viewer_is_sent_nothing_about_whos_home(self):
        v = self.login("guest")
        self.assertEqual(self.call("/api/presence", hdr=v)[0], 403)
        st, s = self.call("/api/settings", hdr=v)
        self.assertEqual(st, 200)
        self.assertNotIn("presence", s)
        self.assertNotIn("away", s)
        self.assertNotIn("welcome", [a["id"] for a in s.get("automations", [])])
        self.assertIn("effects", s, "the rest is still there")
        st, status = self.call("/api/status", hdr=v)
        self.assertEqual(st, 200)
        self.assertEqual(status["events"], [], "4.45.17: none of them; an arrival shows in lines nobody marked")
        st, exp = self.call("/api/export", hdr=v)
        self.assertEqual(st, 200)
        self.assertNotIn("welcome", [a["id"] for a in exp["settings"].get("automations", [])], "4.45.17: the export too")
        self.assertNotIn("Welcome home", json.dumps(exp))
        for body in (json.dumps(s), json.dumps(status), json.dumps(self.call("/api/automations/history", hdr=v)[1])):
            for word in ("Sam", "Alex", "2099-01-05", "Welcome home"):
                self.assertNotIn(word, body)

    def test_editors_and_administrators_still_see_it(self):
        for who in ("helper", "owner"):
            h = self.login(who)
            s = self.call("/api/settings", hdr=h)[1]
            self.assertEqual(s["presence"], {"people": ["Sam", "Alex"]}, who)
            self.assertTrue(s["away"]["enabled"], who)
            self.assertIn("welcome", [a["id"] for a in s["automations"]], who)
            self.assertIn("Sam left (set by hand).", [e["msg"] for e in self.call("/api/status", hdr=h)[1]["events"]], who)
        self.assertIn("presence", self.app.store.settings, "the saved settings aren't touched by a Viewer's read")

    def test_a_viewer_token_is_treated_the_same(self):
        self.assertEqual(server.viewer_view("/api/settings", {"away": 1, "presence": 2, "x": 3, "automations": [PRESENCE_AUTO, "junk"]}),
                         {"x": 3, "automations": []})
        ev = [{"msg": "a"}, {"msg": "b", "private": True}]
        self.assertEqual(server.viewer_view("/api/status", {"events": ev, "k": 1}), {"events": [], "k": 1})
        self.assertEqual(len(ev), 2, "the scheduler's own list isn't changed")
        exp = {"format": "eaveluxos", "settings": {"effects": {}, "automations": [PRESENCE_AUTO, {"id": "x", "when": {"type": "time"}}]}}
        self.assertEqual([a["id"] for a in server.viewer_view("/api/export", exp)["settings"]["automations"]], ["x"])
        self.assertEqual(len(exp["settings"]["automations"]), 2)
        self.assertEqual(server.viewer_view("/api/catalog", {"away": 1}), {"away": 1})

    def test_what_counts_as_private(self):
        self.assertTrue(automations.is_private(PRESENCE_AUTO))
        self.assertTrue(automations.is_private({"when": {"type": "time"}, "if": [{"type": "nobody_home"}]}))
        self.assertTrue(automations.is_private({"when": {"type": "leave", "person": "Sam"}}))
        self.assertFalse(automations.is_private({"when": {"type": "time"}, "if": [{"type": "dark"}]}))
        self.assertTrue(automations.is_private("junk"))

    def test_the_page_says_so_in_place_of_off(self):
        js = (HERE.parent / "eaveluxos" / "static" / "app.js").read_text(encoding="utf-8")
        self.assertIn("so Viewer accounts can\\u2019t see it", js)
        self.assertIn("if (role() === 'viewer') return 'Private';", js)

    def test_1_the_standalone_repro(self):
        run = lambda *a: subprocess.run([sys.executable, str(HERE / "repro_min_viewer_sees_whos_home.py"), *a],
                                        capture_output=True, text=True, timeout=60).stdout
        self.assertIn("BUG:", run())
        self.assertIn("OK:", run("--fixed"))

    def test_an_overtaken_save_over_http_is_a_409(self):
        with mock.patch.object(self.app, "timer_on_quit", side_effect=Conflict()):
            st, r = self.call("/api/local/timer_on_quit", {"on": True})
        self.assertEqual(st, 409, r)
        self.assertIn("make your change again", r["error"])


class Restore(ServerBase):
    def filled(self):
        self.app.store.save_secrets(camera_url="http://192.0.2.7/snap.jpg", camera_password="cam-pw", mqtt_password="mqtt-pw",
                                    calendar_url="https://example.invalid/cal.ics", webhook_token="tok-0123456789abcdef")
        d = self.app.store.dir / "photos"
        d.mkdir(exist_ok=True)
        (d / "front.jpg").write_bytes(b"\xff\xd8 the old photo")
        return self.app

    def sealed(self, **change):
        body = {"app": "EaveLuxOS", "version": "x", "created": "2026-12-22T00:00:00+00:00",
                "settings": {k: v for k, v in copy.deepcopy(self.app.store.settings).items() if k != "_rev"},
                "secrets": dict(self.app.store.secrets), "users": self.app.store.export_users(), "photos": {}}
        body.update(change)
        return vault.seal(body, PASS)

    def test_5_every_secret_comes_back(self):
        blob = self.filled().encrypted_backup(PASS)
        new = other(self)
        self.assertTrue(new.restore_encrypted(blob, PASS)["ok"])
        for k in ("camera_url", "camera_password", "mqtt_password", "calendar_url", "webhook_token", "client_id", "client_secret"):
            self.assertEqual(new.store.secrets.get(k), self.app.store.secrets.get(k), k)

    def test_5_no_secret_can_be_forgotten_again(self):
        """Every secret name in the source is on the list a restore keeps."""
        names = set()
        for f in (HERE.parent / "eaveluxos").glob("*.py"):
            src = f.read_text(encoding="utf-8")
            names |= set(re.findall(r"save_secrets\(\s*([a-z_]+)=", src)) | set(re.findall(r"secrets\.get\(\"([a-z_]+)\"\)", src))
            names |= set(re.findall(r"save_secrets\([a-z_]+=[^)]*?,\s*([a-z_]+)=", src))
        self.assertGreaterEqual(len(names), 10, names)
        self.assertEqual(names - set(App.BACKUP_SECRETS), set())

    def state(self, app):
        d = app.store.dir / "photos"
        return (json.dumps(app.store.settings, sort_keys=True), dict(app.store.secrets), app.store.export_users(),
                sorted((f.name, f.read_bytes()) for f in d.iterdir()) if d.is_dir() else [])

    def test_2_a_refused_backup_changes_nothing(self):
        self.filled()
        new = other(self)
        new.store.save_secrets(camera_url="http://192.0.2.9/mine.jpg", ai_key="mine")
        s = copy.deepcopy(new.store.settings)
        s["effects"] = {**s.get("effects", {}), "kept": {"label": "Kept", "colors": ["#00FF00"], "counts": [1], "custom_mode": 0}}
        new.save_settings(s)
        (new.store.dir / "photos").mkdir(exist_ok=True)
        (new.store.dir / "photos" / "front.jpg").write_bytes(b"\xff\xd8 mine")
        before = self.state(new)
        ok_photo = base64.b64encode(b"\xff\xd8 new").decode()
        bad = {
            "no Administrator that's turned on": {"users": [{"id": "u1", "username": "x", "password_hash": HASH, "role": "admin", "disabled": True}],
                                                  "photos": {"front.jpg": ok_photo}},
            "a malformed account": {"users": [{"id": "u1", "username": "x", "role": "admin"}]},
            "an account with a bad date": {"users": [{"id": "u1", "username": "x", "password_hash": HASH, "role": "admin", "created": "soon"}]},
            "a damaged photo": {"photos": {"front.jpg": "not base64 !!"}},
            "settings that don't check out": {"settings": {**copy.deepcopy(self.app.store.settings), "quick": "junk"}},
        }
        for why, change in bad.items():
            with self.assertRaises(ApiError, msg=why):
                new.restore_encrypted(self.sealed(**change), PASS)
            self.assertEqual(self.state(new), before, why)
        self.assertEqual(list((new.store.dir / "photos").glob("*.restoring")), [], "nothing left behind")

    def test_2_a_good_one_goes_in_whole(self):
        new = other(self)
        photo = b"\xff\xd8 new photo"
        users = [{"id": "u1", "username": "Owner", "password_hash": HASH, "role": "admin"}]
        got = new.restore_encrypted(self.sealed(users=users, photos={"front.jpg": base64.b64encode(photo).decode(), "../x.jpg": "AAAA"}), PASS)
        self.assertEqual((got["accounts"], got["photos"], got["signed_out"]), (1, 1, True))
        self.assertEqual((new.store.dir / "photos" / "front.jpg").read_bytes(), photo)
        self.assertEqual([u["username"] for u in new.store.export_users()], ["owner"])
        self.assertEqual(new.store.secrets.get("client_id"), self.app.store.secrets.get("client_id"))
        self.assertEqual(new.store.history(1)[0]["rev"], new.store.settings["_rev"], "one save, in the history")

    def test_2_the_accounts_can_be_left_out(self):
        new = other(self)
        users = [{"id": "u1", "username": "x", "password_hash": HASH, "role": "admin", "disabled": True}]
        got = new.restore_encrypted(self.sealed(users=users), PASS, accounts=False)
        self.assertEqual(got["accounts"], 0)

    def test_8_a_backup_is_never_bigger_than_what_is_taken_back(self):
        self.assertLess(App.BACKUP_PHOTOS_MAX * 16 / 9 + 2 ** 20, server.RESTORE_MAX, "photos are encoded twice: x 16/9")
        with mock.patch.object(server, "RESTORE_MAX", 70_000):
            with self.assertRaises(ApiError) as e:
                self.app.encrypted_backup(PASS)
        self.assertIn("too big to put back", str(e.exception))
        self.assertIn("data", self.app.encrypted_backup(PASS))


class Vault(unittest.TestCase):
    def test_9_a_file_that_asks_for_too_much_memory_isnt_tried(self):
        blob = vault.seal({"a": 1}, PASS)
        self.assertEqual(vault.open_(blob, PASS), {"a": 1}, "this app's own: 32 MB")
        for n, r in ((2 ** 20, 16), (2 ** 20, 1), (2 ** 16, 16)):
            big = {**blob, "kdf": {**blob["kdf"], "n": n, "r": r}}
            with mock.patch.object(vault, "_key", side_effect=AssertionError("tried")):
                with self.assertRaises(vault.VaultError) as e:
                    vault.open_(big, PASS)
            self.assertIn("more memory", str(e.exception), (n, r))
        self.assertLessEqual(128 * vault.N * vault.R, vault.MAX_KDF_MEMORY)


class Imports(ServerBase):
    def test_3_your_own_split_pattern_is_left_alone(self):
        dev = self.dev["deviceId"]
        s = copy.deepcopy(self.app.store.settings)
        s["effects"]["mine"] = {"label": "Mine", "colors": ["#FF0000"], "counts": [1], "custom_mode": 0}
        s["effects"]["my_split"] = {"label": "My split", "split": {dev: "mine"}}
        self.app.save_settings(s)
        incoming = {"effects": {"mine": {"label": "Mine", "colors": ["#0000FF"], "counts": [2], "custom_mode": 0},
                                "their_split": {"label": "Their split", "split": {dev: "mine"}}}}
        self.app.import_settings({"settings": incoming, "mode": "merge"})
        e = self.app.store.settings["effects"]
        self.assertEqual(e["my_split"]["split"], {dev: "mine"}, "yours still shows your pattern")
        self.assertEqual(e["mine"]["colors"], ["#FF0000"])
        self.assertEqual(e["mine_2"]["colors"], ["#0000FF"])
        self.assertEqual(e["their_split"]["split"], {dev: "mine_2"}, "theirs shows the pattern it came with")


class Camera(ServerBase):
    def test_7_a_refused_change_saves_nothing(self):
        self.app.store.save_secrets(camera_url="http://192.0.2.7/works.jpg", camera_password="works")
        before = (dict(self.app.store.secrets), self.app.store.settings["_rev"])
        for bad in ({"url": "http://192.0.2.8/new.jpg", "every": 7}, {"password": "new", "device": "nope"},
                    {"url": "http://192.0.2.8/new.jpg", "password": "new", "bulbs": [0, 1]}, {"url": "", "enabled": True}):
            with self.assertRaises(ApiError, msg=bad):
                self.app.cam_save(bad)
            self.assertEqual((dict(self.app.store.secrets), self.app.store.settings["_rev"]), before, bad)

    def test_7_a_good_one_is_saved(self):
        self.app.cam_save({"url": "http://192.0.2.8/new.jpg", "password": "new", "every": 60})
        self.assertEqual((self.app.store.secrets["camera_url"], self.app.store.secrets["camera_password"]),
                         ("http://192.0.2.8/new.jpg", "new"))
        self.assertEqual(self.app.store.settings["camera"]["every"], 60)
        self.app.cam_save({"url": "", "password": None})
        self.assertNotIn("camera_url", self.app.store.secrets)
        self.assertNotIn("camera_password", self.app.store.secrets)


class Stale(ServerBase):
    def test_4_deleting_the_last_pattern_stops_the_schedule_at_once(self):
        c = self.app.ctrl
        self.assertIsNone(c.stale)
        kept = copy.deepcopy(self.app.store.settings)
        s = copy.deepcopy(kept)
        s["effects"], s["rules"], s["weather_rules"] = {}, [], []
        for k in ("security", "gameday", "holidays", "automations", "quick", "mood", "countdowns"):
            s.pop(k, None)
        with self.assertRaises(ApiError) as e:            # 4.45.17: the ordinary save says no, and what to do
            self.app.save_settings(copy.deepcopy(s))
        self.assertIn("That would stop the schedule", str(e.exception))
        self.assertIn("add the new pattern before deleting the last one", str(e.exception))
        self.assertEqual(self.app.store.settings["_rev"], kept["_rev"], "nothing saved")
        self.assertIsNone(c.stale)
        self.app.store.save_settings(s)                   # a way round it (as a restored backup is)
        self.app.rebuild()
        self.assertIn("pattern", self.app.problem)
        self.assertEqual(c.stale, self.app.problem)
        with c.lock:
            t = c._target(commit=False)
        self.assertTrue(t.hands_off)
        self.assertEqual((t.reason, t.on, t.effect), ("paused", bool(c.known_on), None))
        self.assertTrue(t.key.startswith("stale|"))
        self.assertTrue(c.cfg.effects, "what it holds is from before, which is why it steps back")
        back = {**kept, "_rev": self.app.store.settings["_rev"]}
        self.app.save_settings(back)
        self.assertIsNone(self.app.problem)
        self.assertIsNone(c.stale)
        with c.lock:
            self.assertFalse(c._target(commit=False).key.startswith("stale|"))

    def test_4_a_fault_that_isnt_setup_keeps_the_last_settings_that_worked(self):
        c = self.app.ctrl
        cfg = c.cfg
        with mock.patch.object(server, "build_config", side_effect=ConfigError("a calendar event broke it")):
            with self.assertLogs("eaveluxos", "WARNING") as logs:
                self.assertFalse(self.app.rebuild())
                self.assertFalse(self.app.rebuild())
        self.assertEqual(len([m for m in logs.output if "keeps the last ones that worked" in m]), 1, "said once")
        self.assertIsNone(c.stale)
        self.assertIs(c.cfg, cfg)
        self.assertTrue(self.app.rebuild())
        self.assertIsNone(self.app.problem)


class Together(ServerBase):
    """4.45.17, from a second review's version of these fixes."""

    def test_a_panels_password_and_settings_go_in_together_or_not_at_all(self):
        self.app.store.save_secrets(camera_url="http://192.0.2.7/works.jpg")
        before = (dict(self.app.store.secrets), self.app.store.settings["_rev"])
        with mock.patch.object(self.app.store, "_settings_in", side_effect=RuntimeError("disk")):
            for save, body in ((self.app.cam_save, {"url": "http://192.0.2.8/new.jpg", "every": 60}),
                               (self.app.ha_save, {"password": "new-mqtt"})):
                with self.assertRaises(RuntimeError):
                    save(body)
                self.assertEqual((dict(self.app.store.secrets), self.app.store.settings["_rev"]), before, save.__name__)
        self.app.ha_save({"password": "new-mqtt"})
        self.assertEqual(self.app.store.secrets["mqtt_password"], "new-mqtt")
        self.assertEqual(self.app.store.settings["_rev"], before[1] + 1, "one save")

    def test_the_same_account_twice_is_said(self):
        u = {"id": "u1", "username": "Owner", "password_hash": HASH, "role": "admin"}
        for rows in ([u, {**u, "username": "other"}], [u, {**u, "id": "u2", "username": "OWNER "}]):
            with self.assertRaises(ValueError) as e:
                self.app.store.check_users(rows)
            self.assertIn("twice", str(e.exception))
        self.assertEqual(len(self.app.store.check_users([u, {**u, "id": "u2", "username": "other"}])), 2)

    def sealed(self, **change):
        body = {"app": "EaveLuxOS", "version": "x", "created": "2026-12-22T00:00:00+00:00",
                "settings": {k: v for k, v in copy.deepcopy(self.app.store.settings).items() if k != "_rev"},
                "secrets": dict(self.app.store.secrets), "users": [], "photos": {}}
        body.update(change)
        return vault.seal(body, PASS)

    def test_a_photo_that_cant_be_put_in_place_undoes_the_restore(self):
        new = other(self)
        d = new.store.dir / "photos"
        d.mkdir(exist_ok=True)
        (d / "front.jpg").write_bytes(b"\xff\xd8 mine")
        before = (json.dumps(new.store.settings, sort_keys=True), dict(new.store.secrets))
        two = {"front.jpg": base64.b64encode(b"\xff\xd8 new front").decode(), "side.jpg": base64.b64encode(b"\xff\xd8 new side").decode()}
        real, n = server.os.replace, []

        def fails_on_the_last(src, dst):
            if str(src).endswith("side.jpg.restoring"):
                raise OSError("disk full")
            n.append(dst)
            return real(src, dst)
        with mock.patch.object(server.os, "replace", fails_on_the_last):
            with self.assertRaises(ApiError) as e:
                new.restore_encrypted(self.sealed(photos=two), PASS)
        self.assertIn("Nothing was changed", str(e.exception))
        self.assertTrue(n, "the first photo had been swapped in")
        self.assertEqual((json.dumps(new.store.settings, sort_keys=True), dict(new.store.secrets)), before)
        self.assertEqual(sorted((f.name, f.read_bytes()) for f in d.iterdir()), [("front.jpg", b"\xff\xd8 mine")])
        new.restore_encrypted(self.sealed(photos=two), PASS)
        self.assertEqual(sorted((f.name, f.read_bytes()) for f in d.iterdir()),
                         [("front.jpg", b"\xff\xd8 new front"), ("side.jpg", b"\xff\xd8 new side")], "and nothing left beside them")

    def test_what_else_in_a_backup_is_checked_first(self):
        new = other(self)
        before = json.dumps(new.store.settings, sort_keys=True)
        for why, change in {"secrets that aren't a list of them": {"secrets": ["x"]},
                            "a secret of the wrong kind": {"secrets": {"client_id": 5}},
                            "local_login that isn't yes or no": {"secrets": {"local_login": "yes"}},
                            "accounts that aren't a list": {"users": {"a": 1}},
                            "photos that aren't a list of them": {"photos": ["x"]},
                            "the same account twice": {"users": [{"id": "u", "username": "a", "password_hash": HASH, "role": "admin"}] * 2}}.items():
            with self.assertRaises(ApiError, msg=why):
                new.restore_encrypted(self.sealed(**change), PASS)
            self.assertEqual(json.dumps(new.store.settings, sort_keys=True), before, why)

    def test_the_container_takes_and_makes_smaller_backups(self):
        self.assertEqual(server.restore_max(), server.RESTORE_MAX)
        with mock.patch.object(server, "IN_CONTAINER", True):
            self.assertEqual(server.restore_max(), 24 * 1024 * 1024)
            d = self.app.store.dir / "photos"
            d.mkdir(exist_ok=True)
            (d / "front.jpg").write_bytes(b"\xff\xd8" + b"x" * (13 * 1024 * 1024))
            with mock.patch.object(Path, "read_bytes", side_effect=AssertionError("read")):
                with self.assertRaises(ApiError) as e:
                    self.app.encrypted_backup(PASS, photos=True)
            self.assertIn("too big for one backup", str(e.exception))
        src = (HERE.parent / "eaveluxos" / "server.py").read_text(encoding="utf-8")
        self.assertIn("limit = restore_max()", src)

    def test_a_passphrase_has_a_longest(self):
        self.assertIn("data", vault.seal({}, "x" * 256))
        with self.assertRaises(vault.VaultError):
            vault.seal({}, "x" * 257)

    def test_replace_everything_checks_the_revision(self):
        src = (HERE.parent / "eaveluxos" / "server.py").read_text(encoding="utf-8")
        self.assertIn('self.save_settings(new, cur.get("_rev"))', src)


class Overtaken(ServerBase):
    def test_6_a_copy_another_save_overtook_is_refused(self):
        mine = copy.deepcopy(self.app.store.settings)
        theirs = copy.deepcopy(self.app.store.settings)
        theirs["lan"] = {**theirs.get("lan", {}), "timer_on_quit": True}
        self.app.store.save_settings(theirs)
        mine["lan"] = {**mine.get("lan", {}), "commands": True}
        with self.assertRaises(Conflict):
            self.app.store.save_settings(mine)
        with self.assertRaises(ApiError) as e:
            self.app.save_settings(mine)
        self.assertEqual(e.exception.code, 409)
        self.assertTrue(self.app.store.settings["lan"]["timer_on_quit"], "the other save is still there")
        self.assertNotIn("commands", self.app.store.settings["lan"])

    def test_6_what_still_saves(self):
        s = copy.deepcopy(self.app.store.settings)
        rev = self.app.store.save_settings(s)
        self.assertEqual(self.app.store.save_settings({**s, "_rev": rev}), rev + 1, "a copy that's up to date")
        s.pop("_rev")
        self.assertEqual(self.app.store.save_settings(s), rev + 2, "no revision in it: as before")
        self.assertEqual(self.app.store.save_settings({**s, "_rev": 1}, rev + 2), rev + 3, "one given by the caller decides")
        self.app.timer_on_quit(True)
        self.app.local_commands(True)
        self.assertEqual((self.app.store.settings["lan"]["timer_on_quit"], self.app.store.settings["lan"]["commands"]), (True, True))


class AtOnce(ServerBase):
    def test_10_one_more_than_the_most_is_closed_and_the_rest_carry_on(self):
        srv = make_server(self.app, "127.0.0.1", 0)
        srv.MAX_AT_ONCE = 2
        port = srv.server_address[1]
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        idle = [socket.create_connection(("127.0.0.1", port), timeout=5) for _ in range(2)]   # open, saying nothing
        time.sleep(0.3)
        extra = socket.create_connection(("127.0.0.1", port), timeout=5)
        extra.sendall(b"GET /api/session HTTP/1.1\r\nHost: 127.0.0.1\r\n\r\n")
        try:
            got = extra.recv(100)
        except ConnectionError:
            got = b""
        self.assertEqual(got, b"", "closed, not answered")
        extra.close()
        for s in idle:
            s.close()
        end = time.time() + 10
        while time.time() < end:
            with socket.create_connection(("127.0.0.1", port), timeout=5) as s:
                s.sendall(b"GET /api/session HTTP/1.1\r\nHost: 127.0.0.1\r\nConnection: close\r\n\r\n")
                try:
                    got = s.recv(100)
                except ConnectionError:
                    got = b""
            if got.startswith(b"HTTP/1.1 200"):
                break
            time.sleep(0.2)
        self.assertTrue(got.startswith(b"HTTP/1.1 200"), got)


if __name__ == "__main__":
    unittest.main()
