# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""4.45.9: a review of the roofline and painter code (adapted from Trimlight
Home Studio in 3.4 and 3.5). The page's side is checked in roofline_check.js
and painter_check.js (run by test_roofline and test_painter); this is the
app's side, and the repro."""
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

from eaveluxos.api import split_runs

HERE = Path(__file__).resolve().parent
px = lambda *runs: {"pixels": [{"index": i, "count": n, "color": c, "disable": False} for i, (c, n) in enumerate(runs)]}
got = lambda p: [(x["index"], x["color"], x["count"]) for x in p["pixels"]]


class SplitRuns(unittest.TestCase):
    def test_neighbors_of_one_color_are_one_run_first(self):
        self.assertEqual(got(split_runs(px((1, 90), (1, 10), (2, 90)), 60)), [(0, 1, 60), (1, 1, 40), (2, 2, 60), (3, 2, 30)])
        self.assertEqual(got(split_runs(px((1, 90), (1, 90)), 60)), [(0, 1, 60), (1, 1, 60), (2, 1, 60)])   # 3, it was 4

    def test_fits_where_it_was_refused(self):
        # 15 colors of 100 bulbs: 30 slots (60 + 40 each); cut piece by piece it was 45, refused
        runs = [r for c in range(15) for r in ((c, 90), (c, 10))]
        out = split_runs(px(*runs), 60)
        self.assertEqual(len(out["pixels"]), 30)
        self.assertEqual(sum(x["count"] for x in out["pixels"]), 1500)
        self.assertIsNone(split_runs(px(*[(c, 90) for c in range(30)]), 60), "30 colors of 90 still can't")

    def test_only_true_neighbors_and_only_alike(self):
        self.assertEqual(got(split_runs(px((1, 90), (2, 5), (1, 90)), 60)),
                         [(0, 1, 60), (1, 1, 30), (2, 2, 5), (3, 1, 60), (4, 1, 30)])
        p = px((1, 90), (1, 90))
        p["pixels"][1]["disable"] = True                     # same color, not the same: kept apart
        self.assertEqual([x["count"] for x in split_runs(p, 60)["pixels"]], [60, 30, 60, 30])

    def test_unchanged_where_nothing_is_over(self):
        self.assertIsNone(split_runs(px((1, 60), (1, 40)), 60))
        p = px((1, 90), (1, 10))
        split_runs(p, 60)
        self.assertEqual(got(p), [(0, 1, 90), (1, 1, 10)], "the pattern given isn't changed")


class Repro(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "Node.js isn't installed")
    def test_repro(self):
        run = lambda *a: subprocess.run([sys.executable, str(HERE / "repro_min_roofline_topmost.py"), *a],
                                        capture_output=True, text=True, timeout=60).stdout
        self.assertTrue(run("--fixed").startswith("OK: the roof"), run("--fixed"))
        self.assertIn("already fixed", run())


if __name__ == "__main__":
    unittest.main()
