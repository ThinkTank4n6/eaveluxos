# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""4.43.3: newer firmware keeps a built-in effect's pattern in 32 bytes (Len's
controller, Dec 6: 39 patterns, 7 of them built-in effects, read as "5 short"
however many he deleted). Made-up patterns here, laid out as his answer was."""
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

from eaveluxos import lanlink as L

ROOT = Path(__file__).resolve().parent.parent
CLOCK = bytes([26, 12, 6, 17, 21, 5, 0])           # 2026-12-06 17:21:05, Sunday


def builtin(pid, name, effect=83, reverse=1, speed=231, brightness=255, compact=True):
    r = bytes([pid]) + name.encode().ljust(L.NAME_LEN, b"\0") + bytes([1, 153, speed, brightness, effect, reverse])
    return r if compact else r.ljust(L.RECORD, b"\0")


def colors(pid, name):
    return L.pattern_record(pid, name, 0, 128, 255, [(5, (255, 0, 0), True), (5, (0, 255, 0), True)])


def tail(lightning=(), pairs=()):
    """The end of the answer: room for the daily timers (left empty), what's
    offered, the Lightning list, the (kind, number) pairs, 00 and the clock."""
    return bytes(24) + bytes([0x0F, len(lightning), *lightning, len(pairs), *[b for p in pairs for b in p], 0]) + CLOCK


def answer(records, end, ports=((1, 600),) * 4, switch=1):
    head = bytes([switch, 0, 0]) + b"".join(s.to_bytes(2, "big") + e.to_bytes(2, "big") for s, e in ports) + \
        bytes([0, 0, 0]) + bytes([len(records)])
    d = head + b"".join(records) + end
    assert len(d) - len(end) - len(b"".join(records)) == L.HEAD
    return bytes([L.SUB_TIME]) + len(d).to_bytes(2, "big") + d


LENS = [colors(1, "Red"), colors(2, "Green"), builtin(3, "Twinkle A"), builtin(4, "Twinkle B"), colors(5, "Spooky"),
        builtin(6, "Pulse"), builtin(7, "Breath"), builtin(8, "Background"), builtin(9, "New Twinkle"),
        builtin(10, "Blue White"), colors(11, "Warm")]


class Compact(unittest.TestCase):
    def test_every_pattern_and_the_effects_are_read(self):
        st = L.read_state(answer(LENS, tail(lightning=[5], pairs=[(0, 5), (1, 3)])))
        self.assertTrue(st["compact"])
        self.assertEqual([p["id"] for p in st["patterns"]], list(range(1, 12)))
        self.assertEqual(st["unreadable"], 0)
        self.assertEqual(st["patterns"][2]["name"], "Twinkle A")
        self.assertEqual((st["patterns"][2]["kind"], st["patterns"][2]["effect"], st["patterns"][2]["reverse"]), (1, 83, True))
        self.assertEqual(st["patterns"][2]["slots"], [[0, "#000000", 0]] * L.SLOTS, "no color slots: empty")
        self.assertEqual(st["patterns"][4]["slots"][0], [5, "#FF0000", 1])
        self.assertEqual(st["effects"], [(0, 5), (1, 3)])
        self.assertEqual(st["effects_lightning"], [5])

    def test_review_one_builtin_that_fits_the_old_layout_isnt_read_garbled(self):
        """A single 32-byte record leaves enough bytes for 182 each when the
        end is long, so the old layout 'fits' and reads garbage after it."""
        recs = [colors(1, "Red"), builtin(2, "Twinkle"), colors(3, "Green")]
        end = bytes(200) + tail()
        st = L.read_state(answer(recs, end))
        self.assertTrue(st["compact"])
        self.assertEqual([p["name"] for p in st["patterns"]], ["Red", "Twinkle", "Green"])

    def test_older_firmware_is_read_as_before(self):
        recs = [colors(1, "Red"), builtin(2, "Twinkle", compact=False), colors(3, "Green")]
        st = L.read_state(answer(recs, tail(lightning=[1], pairs=[(0, 1)])))
        self.assertFalse(st["compact"])
        self.assertEqual([p["name"] for p in st["patterns"]], ["Red", "Twinkle", "Green"])
        self.assertEqual(st["effects"], [(0, 1)])

    def test_without_the_clock_it_isnt_guessed(self):
        recs = [colors(1, "Red"), builtin(2, "Twinkle")]
        with self.assertRaises(L.ShortList):
            L.read_state(answer(recs, bytes(13)))

    def test_a_really_short_answer_is_still_refused(self):
        body = bytearray(answer(LENS, tail()))
        cut = bytes(body[:3 + L.HEAD + 400])
        cut = cut[:1] + (len(cut) - 3).to_bytes(2, "big") + cut[3:]
        with self.assertRaises(L.ShortList):
            L.read_state(cut)

    def test_a_compact_answer_isnt_kept_as_unreadable(self):
        link = L.Link.__new__(L.Link)
        link.host, link.buf = "192.0.2.9", b""
        with mock.patch.object(L, "save_unread") as saved:
            link._kept_if_short(answer(LENS, tail()))
            saved.assert_not_called()
            link._kept_if_short(answer(LENS, bytes(13)))
            saved.assert_called_once()

    def test_4451_a_01_before_the_clock(self):
        """A 4.45.0 owner's controller, Dec 8: laid out as Len's but 01 just
        before the clock. Read, with its effects; anything else still isn't."""
        end = tail(lightning=[5], pairs=[(1, 3), (0, 5)])
        one = end[:-8] + bytes([1]) + end[-7:]
        st = L.read_state(answer(LENS, one))
        self.assertTrue(st["compact"])
        self.assertEqual(len(st["patterns"]), 11)
        self.assertEqual(st["effects"], [(1, 3), (0, 5)])
        self.assertEqual(st["effects_lightning"], [5])
        two = end[:-8] + bytes([2]) + end[-7:]
        with self.assertRaises(L.ShortList):
            L.read_state(answer(LENS, two))
        self.assertEqual(L.effects_problem(two), "something unknown follows the effects lists")
        r = subprocess.run([sys.executable, str(ROOT / "tests" / "repro_min_byte_before_clock.py"), "--fixed"],
                           capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertIn("OK: read", r.stdout)

    def test_the_repro(self):
        r = subprocess.run([sys.executable, str(ROOT / "tests" / "repro_min_compact_records.py"), "--fixed"],
                           capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertIn("OK: all 10 patterns read", r.stdout)


if __name__ == "__main__":
    unittest.main()
