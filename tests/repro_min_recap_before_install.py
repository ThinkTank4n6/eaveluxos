"""Standalone: 4.42's recap filled the nights before its record began with
what the schedule planned, even nights before EaveLuxOS was installed: a
house that started on Nov 20 saw "26 nights lit" from Nov 1.
Run: python3 tests/repro_min_recap_before_install.py [--fixed]"""
import sys
from datetime import date, timedelta
FIXED = "--fixed" in sys.argv
season_from, today = date(2026, 11, 1), date(2026, 12, 5)
installed, record_from = date(2026, 11, 20), date(2026, 12, 6)      # installed Nov 20; the record (4.42) starts later
planned = lambda d: True                                             # the schedule lights every night
nights, d = [], season_from
while d <= today:
    if d < record_from and planned(d) and (not FIXED or d >= installed):
        nights.append(d)
    d += timedelta(days=1)
before = [n for n in nights if n < installed]
if before:
    print(f"BUG: {len(before)} nights from before EaveLuxOS was installed are in the recap ({before[0]} on)")
    sys.exit(1)
print(f"OK: the recap starts on {nights[0]}, when EaveLuxOS was installed ({len(nights)} nights)")
