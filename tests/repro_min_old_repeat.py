"""4.31 review #1, standalone: a calendar event repeating every day since
2015 never reached December 2026, because the repeats were walked from the
first one, 2000 at most. Run: python3 tests/repro_min_old_repeat.py [--fixed]"""
import sys
from datetime import date, timedelta

FIXED = "--fixed" in sys.argv
first, frm, to = date(2015, 1, 1), date(2026, 12, 1), date(2026, 12, 3)
i0 = max(0, (frm - first).days - 1) if FIXED else 0      # the fix: start near the dates asked for
found = [first + timedelta(days=i) for i in range(i0, i0 + 2000) if frm <= first + timedelta(days=i) <= to]
if not found:
    print("BUG: an event repeating daily since 2015 isn't found in December 2026")
else:
    print(f"OK: found {len(found)} days ({found[0]} to {found[-1]})")
sys.exit(0 if found else 1)
