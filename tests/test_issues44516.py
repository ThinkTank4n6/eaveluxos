# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""4.45.16, two reports from Dec 22.

1. A controller with dated (calendar) timers whose count is also one over
   ("declared 37 and candidate 36") couldn't be read over the home network.
   Made-up patterns and timers, laid out as that controller's answer was.
2. Install now on a copy from the Linux .tar.gz downloaded the .deb and
   failed with "not a gzip file"."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from eaveluxos import lanlink as L, localmode, selfupdate, updates
from tests.test_countoff4453 import PATS, answer, end, says

HERE = Path(__file__).resolve().parent
ROTATION = bytes([1, 7, 2])
DATED = [bytes([1, 3, 11, 15, 11, 27, 16, 57, 22, 15]), bytes([2, 200, 11, 28, 12, 27, 0, 0, 0, 1]),
         bytes([3, 5, 10, 12, 10, 31, 18, 44, 22, 5]), bytes([4, 6, 12, 28, 1, 3, 17, 5, 22, 30])]
TIMERS = bytes([0, 200, 1, 21, 37, 22, 36, 0, 1, 0, 0, 2, 0, 3])
NOW = bytes([2, 1, 0, 255, 45]).ljust(40, b"\0")


def daily(dated=DATED):
    return ROTATION + bytes([len(dated)]) + b"".join(dated) + TIMERS + NOW


class DatedTimers(unittest.TestCase):
    def test_the_daily_timers_are_found_after_them(self):
        got = L.read_daily(daily())
        self.assertEqual([(t["enable"], t["effectId"], t["start"], t["end"]) for t in got],
                         [(False, 200, "21:37", "22:36"), (False, 1, "00:02", "00:03")])
        self.assertEqual(L.read_daily(daily([])), got, "none: as every controller before")

    def test_one_over_with_dated_timers_is_read(self):
        st = L.read_state(says(answer(PATS, end(daily())), 8))
        self.assertEqual((len(st["patterns"]), st["declared"], st["count_off"]), (7, 8, 1))
        self.assertEqual(len(st["daily"]), 2)
        self.assertIn("declared 8 and candidate 7", localmode.count_off_message(st))

    def test_the_right_count_reads_as_before_with_its_timers(self):
        st = L.read_state(answer(PATS, end(daily())))
        self.assertEqual((len(st["patterns"]), st["count_off"], len(st["daily"])), (7, 0, 2))

    def test_anything_not_laid_out_that_way_is_not_read(self):
        bad = {"a month of 13": [DATED[0][:2] + bytes([13]) + DATED[0][3:]] + DATED[1:],
               "numbered out of order": [DATED[1], DATED[0]],
               "an hour of 25": [DATED[0][:6] + bytes([25]) + DATED[0][7:]],
               "a day of 0": [DATED[0][:3] + bytes([0]) + DATED[0][4:]]}
        for why, dated in bad.items():
            self.assertIsNone(L.read_daily(daily(dated)), why)
            with self.assertRaises(L.LinkError, msg=why):
                L.read_state(says(answer(PATS, end(daily(dated))), 8))
        self.assertIsNone(L.read_daily(ROTATION + bytes([31]) + b"".join(DATED) * 8 + TIMERS + NOW), "more than 30")
        self.assertIsNone(L.read_daily(ROTATION + bytes([4]) + b"".join(DATED[:3])), "cut off")


NAMES = ["EaveLuxOS-Windows.zip", "eaveluxos_9_arm64.deb", "eaveluxos_9_amd64.deb",
         "EaveLuxOS-Linux-aarch64.tar.gz", "EaveLuxOS-Linux-x86_64.tar.gz", "SHA256SUMS.txt"]


class TheRightDownload(unittest.TestCase):
    def pick(self, machine, exe, names=NAMES):
        with mock.patch.object(updates.sys, "frozen", True, create=True), \
                mock.patch.object(updates.platform, "system", return_value="Linux"), \
                mock.patch.object(updates.platform, "machine", return_value=machine):
            return updates.asset_for_this_computer(names, exe=exe)

    def test_a_copy_from_the_tar_gz_gets_the_tar_gz(self):
        self.assertEqual(self.pick("aarch64", "/home/pi/EaveLuxOS/eaveluxos"), "EaveLuxOS-Linux-aarch64.tar.gz")
        self.assertEqual(self.pick("x86_64", "/home/me/EaveLuxOS/eaveluxos"), "EaveLuxOS-Linux-x86_64.tar.gz")

    def test_a_copy_from_the_package_gets_the_package(self):
        self.assertEqual(self.pick("aarch64", "/opt/eaveluxos/eaveluxos"), "eaveluxos_9_arm64.deb")
        self.assertEqual(self.pick("x86_64", "/usr/bin/eaveluxos"), "eaveluxos_9_amd64.deb")

    def test_the_other_kind_is_still_linked_when_its_own_is_missing(self):
        self.assertEqual(self.pick("aarch64", "/home/pi/EaveLuxOS/eaveluxos", [n for n in NAMES if "tar.gz" not in n]),
                         "eaveluxos_9_arm64.deb")

    def test_install_refuses_a_download_it_cant_put_in_place(self):
        d = Path(tempfile.mkdtemp())
        fetched = []
        plan = {"ok": True, "why": "", "files": ["eaveluxos"], "dir": str(d), "kind": "linux", "supervised": False}
        up = selfupdate.Updater(d, plan_=plan, restarts=lambda: True)
        with mock.patch.object(selfupdate, "download", side_effect=lambda *a, **k: fetched.append(a)):
            with self.assertRaises(selfupdate.UpdateError) as e:
                up.prepare({"version": "9", "assets": {n: "https://example.invalid/" + n for n in NAMES}}, "eaveluxos_9_arm64.deb")
        self.assertIn(".tar.gz download", str(e.exception))
        self.assertIn("eaveluxos_9_arm64.deb", str(e.exception))
        self.assertEqual(fetched, [], "said before anything is downloaded")


class Repros(unittest.TestCase):
    def test_the_standalone_repros(self):
        for name in ("repro_min_wrong_download.py", "repro_min_dated_timers.py"):
            run = lambda *a: subprocess.run([sys.executable, str(HERE / name), *a], capture_output=True, text=True, timeout=60).stdout
            self.assertIn("BUG:", run(), name)
            self.assertIn("OK:", run("--fixed"), name)
