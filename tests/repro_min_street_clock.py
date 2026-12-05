"""Standalone: 4.39's street shows trusted each computer's clock. Windows sets
its clock from internet time about once a week, and drifts seconds between,
so two houses changed looks seconds apart. Run with --fixed: each corrects by
its offset from internet time (SNTP), and they change together.
Run: python3 tests/repro_min_street_clock.py [--fixed]"""
import sys
FIXED = "--fixed" in sys.argv
TRUE_NOW = 1_796_500_000.0                         # the real moment (Dec 2026)
houses = {"Chris": +4.2, "Neighbor": -1.3}         # how far off each computer's clock is (seconds)
def step(clock_now, offset): return int((clock_now + (offset if FIXED else 0)) // 60)   # 1-minute looks
changed_at = {}
for name, drift in houses.items():
    measured = -drift                               # SNTP: internet time minus this clock
    for t in range(0, 120):                         # two minutes, second by second, of the real time
        if step(TRUE_NOW + t + drift, measured) != step(TRUE_NOW + drift, measured):
            changed_at[name] = t; break
apart = abs(changed_at["Chris"] - changed_at["Neighbor"])
if apart > 1:
    print(f"BUG: the houses changed looks {apart} seconds apart: {changed_at}")
    sys.exit(1)
print(f"OK: they changed within {apart} s of each other: {changed_at}")
