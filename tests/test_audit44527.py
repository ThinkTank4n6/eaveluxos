# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""4.45.27: the second audit's two findings about putting a backup back,
each tried here first; both held.

 EL-04  When a photo couldn't be put in place and a photo from before
        couldn't be put back either, the record of what to undo was
        removed and the answer was "Nothing was changed".
 EL-09  A house photo added or replaced after looking at what a backup
        would replace was written over without a word."""
import base64
import copy
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

from eaveluxos.server import ApiError
from tests import test_followup44518 as base
from tests.test_followup44518 import JPEG, PASS, other
from tests.test_local43 import ServerBase

HERE = Path(__file__).resolve().parent
B64 = lambda raw: base64.b64encode(raw).decode()
TWO = {"front.jpg": B64(JPEG + b" new front"), "side.jpg": B64(JPEG + b" new side")}


class Base(ServerBase):
    sealed, photos = base.Restores.sealed, base.Restores.photos

    def setUp(self):
        super().setUp()
        self.new = other(self)
        self.d = self.new.store.dir / "photos"
        self.d.mkdir(exist_ok=True)
        (self.d / "front.jpg").write_bytes(JPEG + b" old front")
        (self.d / "side.jpg").write_bytes(JPEG + b" old side")
        self.before = self.photos(self.new)

    def failing(self, back_too=True):
        """os.replace with a full disk for side.jpg going in, and (back_too) for front.jpg going back."""
        real = os.replace

        def bad(a, b):
            a, b = str(a), str(b)
            if a.endswith("side.jpg.restoring") or (back_too and a.endswith("front.jpg.before") and b.endswith("front.jpg")):
                raise OSError(28, "No space left on device")
            return real(a, b)
        return mock.patch("os.replace", bad)

    def double_fault(self):
        with self.failing(), self.assertLogs("eaveluxos", "ERROR"):
            with self.assertRaises(ApiError) as e:
                self.new.restore_encrypted(self.sealed(photos=TWO), PASS)
        return e.exception


class RollbackFails(Base):
    def test_el04_the_standalone_repro(self):
        run = lambda *a: subprocess.run([sys.executable, str(HERE / "repro_min_rollback_fails_nothing_changed.py"), *a],
                                        capture_output=True, text=True, timeout=30).stdout
        self.assertTrue(run().startswith("BUG"))
        self.assertTrue(run("--fixed").startswith("OK"))

    def test_el04_it_says_what_happened_and_keeps_the_record(self):
        rev = self.new.store.settings["_rev"]
        e = self.double_fault()
        self.assertNotIn("Nothing was changed", str(e))
        self.assertIn("couldn't be put back", str(e))
        self.assertIn("Restart EaveLuxOS", str(e))
        self.assertEqual(self.new.store.settings["_rev"], rev, "the settings were not changed")
        plan = json.loads((self.d / "restore.journal").read_text(encoding="utf-8"))
        self.assertEqual(plan, {"rev": 0, "undo": True, "photos": [{"name": "front.jpg", "existed": True}]})
        self.assertEqual((self.d / "front.jpg").read_bytes(), JPEG + b" new front", "the state the failure left")
        self.assertEqual((self.d / "side.jpg").read_bytes(), JPEG + b" old side")

    def test_el04_the_next_start_puts_the_photo_back(self):
        self.double_fault()
        with self.assertLogs("eaveluxos", "WARNING") as logs:
            self.new._finish_restore()
        self.assertIn("The photo from before is back", logs.output[0])
        self.assertEqual(self.photos(self.new), self.before, "the photos from before, and nothing else")

    def test_el04_saves_made_since_dont_make_it_look_finished(self):
        self.double_fault()
        for _ in range(3):
            s = copy.deepcopy(self.new.store.settings)
            s["security"] = {**s["security"], "minutes": 6 if s["security"]["minutes"] == 5 else 5}
            self.new.save_settings(s)
        with self.assertLogs("eaveluxos", "WARNING"):
            self.new._finish_restore()
        self.assertEqual(self.photos(self.new), self.before)

    def test_el04_a_photo_saved_before_the_restart_is_kept(self):
        self.double_fault()
        with self.assertLogs("eaveluxos", "WARNING"):
            self.new.save_photo(self.d / "front.jpg", JPEG + b" a new one")
        self.assertEqual((self.d / "front.jpg").read_bytes(), JPEG + b" a new one")
        self.assertEqual(sorted(f.name for f in self.d.iterdir()), ["front.jpg", "side.jpg"])
        self.new._finish_restore()                    # nothing left to do
        self.assertEqual((self.d / "front.jpg").read_bytes(), JPEG + b" a new one")

    def test_el04_the_next_restore_finishes_the_undo_first(self):
        self.double_fault()
        with self.assertLogs("eaveluxos", "WARNING"):
            got = self.new.restore_encrypted(self.sealed(photos={"side.jpg": TWO["side.jpg"]}), PASS)
        self.assertTrue(got["ok"])
        self.assertEqual((self.d / "front.jpg").read_bytes(), JPEG + b" old front", "back, and not in this backup")
        self.assertEqual((self.d / "side.jpg").read_bytes(), JPEG + b" new side")
        self.assertEqual(sorted(f.name for f in self.d.iterdir()), ["front.jpg", "side.jpg"])

    def test_el04_and_waits_if_it_still_cant(self):
        self.double_fault()
        with self.failing(), self.assertLogs("eaveluxos", "ERROR"):
            with self.assertRaises(ApiError) as e:
                self.new.restore_encrypted(self.sealed(photos=TWO), PASS)
        self.assertIn("still can't be", str(e.exception))
        self.assertTrue((self.d / "restore.journal").is_file())
        self.assertTrue((self.d / "front.jpg.before").is_file(), "the photo from before is still there to put back")

    def test_el04_a_look_is_still_allowed_meanwhile(self):
        self.double_fault()
        self.assertTrue(self.new.restore_encrypted(self.sealed(photos=TWO), PASS, preview=True)["preview"])
        self.assertTrue((self.d / "restore.journal").is_file())

    def test_el04_when_the_undo_works_nothing_was_changed(self):
        with self.failing(back_too=False):
            with self.assertRaises(ApiError) as e:
                self.new.restore_encrypted(self.sealed(photos=TWO), PASS)
        self.assertIn("Nothing was changed", str(e.exception))
        self.assertEqual(self.photos(self.new), self.before)


class PhotoSinceTheLook(Base):
    def look(self, photos=None):
        self.blob = self.sealed(photos=photos or {"front.jpg": B64(JPEG + b" backup front")})
        return self.new.restore_encrypted(self.blob, PASS, preview=True)["rev"]

    def refused(self, rev):
        with self.assertRaises(ApiError) as e:
            self.new.restore_encrypted(self.blob, PASS, expect_rev=rev)
        self.assertIn("a house photo", str(e.exception))
        self.assertIn("Look again", str(e.exception))

    def test_el09_a_photo_replaced_since_the_look_isnt_written_over(self):
        rev = self.look()
        self.new.save_photo(self.d / "front.jpg", JPEG + b" taken since the look")
        self.refused(rev)
        self.assertEqual((self.d / "front.jpg").read_bytes(), JPEG + b" taken since the look")

    def test_el09_nor_one_added_or_removed(self):
        rev = self.look()
        self.new.save_photo(self.d / "back.jpg", JPEG + b" a new side")
        self.refused(rev)
        rev = self.look()
        (self.d / "side.jpg").unlink()
        self.refused(rev)

    def test_el09_nothing_changed_since_the_look_goes_through(self):
        rev = self.look()
        self.assertEqual(rev, self.new.restore_stamp())
        self.assertTrue(self.new.restore_encrypted(self.blob, PASS, expect_rev=rev)["ok"])
        self.assertEqual((self.d / "front.jpg").read_bytes(), JPEG + b" backup front")

    def test_el09_a_setting_changed_since_the_look_is_still_caught(self):
        rev = self.look()
        s = copy.deepcopy(self.new.store.settings)
        s["security"] = {**s["security"], "minutes": 6 if s["security"]["minutes"] == 5 else 5}
        self.new.save_settings(s)
        with self.assertRaises(ApiError):
            self.new.restore_encrypted(self.blob, PASS, expect_rev=rev)

    def test_el09_a_restore_with_no_look_is_as_before(self):
        self.assertTrue(self.new.restore_encrypted(self.sealed(photos=TWO), PASS)["ok"])


if __name__ == "__main__":
    unittest.main()
