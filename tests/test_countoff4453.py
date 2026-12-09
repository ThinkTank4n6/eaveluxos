# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""4.45.3 (issue #3): a controller that says one more pattern than it holds.
Trimlight's cloud refused the same controller ("declared 28 and candidate
27"). Made-up patterns, laid out as that controller's answer was."""
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

from eaveluxos import lanlink as L, localmode
from tests.test_compact4433 import answer, builtin, colors

CLOCK = bytes([26, 12, 7, 13, 15, 31, 1])
DAILY = bytes([1, 0, 5, 0, 1, 5, 1, 17, 0, 6, 0, 0, 1, 0, 1, 0, 0, 2, 2]).ljust(24, b"\0")
PATS = [builtin(1, "Sparkle")] + [colors(i, f"Colors {i}") for i in range(2, 8)]


def end(daily=DAILY, before_clock=1):
    return daily + bytes([0x0F, 2, 3, 4, 2, 0, 3, 1, 5, before_clock]) + CLOCK


def says(body: bytes, n: int) -> bytes:
    return body[:3 + 22] + bytes([n]) + body[3 + 23:]


class OneOver(unittest.TestCase):
    def test_read_in_full_and_marked(self):
        st = L.read_state(says(answer(PATS, end()), 8))
        self.assertEqual([p["id"] for p in st["patterns"]], list(range(1, 8)))
        self.assertEqual((st["declared"], st["count_off"], st["unreadable"]), (8, 1, 0))
        self.assertTrue(st["compact"])
        self.assertEqual(st["effects"], [(0, 3), (1, 5)])
        self.assertTrue(st["daily"][0]["enable"])
        msg = localmode.count_off_message(st)
        self.assertIn("says it holds 8 patterns but holds 7", msg)
        self.assertIn("declared 8 and candidate 7", msg)

    def test_a_right_count_is_unmarked(self):
        st = L.read_state(answer(PATS, end()))
        self.assertEqual(st["count_off"], 0)
        self.assertIsNone(localmode.count_off_message(st))

    def test_anything_else_is_not_guessed(self):
        for body in (says(answer(PATS, end()), 9),                       # two over
                     says(answer(PATS, end(daily=bytes(24))), 8),        # no daily timers where they go
                     says(answer(PATS, end(before_clock=2)), 8),         # not the usual ending
                     says(answer(PATS, end()[:-1] + b"\x09"), 8)):                # weekday 9
            with self.assertRaises(L.ShortList):
                L.read_state(body)

    def test_old_firmware_layout_unchanged(self):
        st = L.read_state(answer([colors(i, f"C{i}") for i in range(1, 4)], bytes(37)))
        self.assertEqual((len(st["patterns"]), st["count_off"]), (3, 0))

    def test_nothing_is_changed_on_it(self):
        st = L.read_state(says(answer(PATS, end()), 8))
        loc = localmode.Local("192.168.1.9")
        link = mock.Mock()
        link.state.return_value = st
        with self.assertRaises(localmode.LocalError) as c:
            loc._start(link)
        self.assertIn("no patterns, effects or ports are changed", str(c.exception))
        link.state.return_value = L.read_state(answer(PATS, end()))
        self.assertEqual(len(loc._start(link)["patterns"]), 7)

    def test_repro(self):
        repro = Path(__file__).with_name("repro_min_count_one_over.py")
        out = subprocess.run([sys.executable, str(repro)], capture_output=True, text=True).stdout
        self.assertTrue(out.startswith("BUG"), out)
        out = subprocess.run([sys.executable, str(repro), "--fixed"], capture_output=True, text=True).stdout
        self.assertTrue(out.startswith("OK"), out)


if __name__ == "__main__":
    unittest.main()
