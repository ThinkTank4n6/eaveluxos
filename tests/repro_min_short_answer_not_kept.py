"""Standalone: Jeff, Nov 30. His Deck controller (45 patterns) answered every
read with fewer patterns than it said. EaveLuxOS refused it (rightly) but
kept nothing of it and logged nothing, so there was nothing to look at.
Run: python3 tests/repro_min_short_answer_not_kept.py [--fixed]"""
import sys

FIXED = "--fixed" in sys.argv
HEAD, RECORD = 23, 182
kept, logged = [], []


def read(answer: bytes):
    n = answer[22]
    if len(answer) < HEAD + RECORD * n:
        if FIXED:                                   # 4.34.4
            logged.append(f"says {n} patterns, room for {(len(answer) - HEAD) // RECORD}")
            kept.append(answer)
        raise ValueError("shorter than its pattern count says")


answer = bytes(22) + bytes([45]) + bytes(8192 - 23)    # 45 patterns said, cut at 8 KB
try:
    read(answer)
except ValueError:
    pass
if not kept or not logged:
    print("BUG: the cut-short answer was refused and nothing of it was kept or logged")
    sys.exit(1)
print(f"OK: refused, logged ({logged[0]}) and kept ({len(kept[0])} bytes) to look at")
