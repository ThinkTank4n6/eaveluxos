"""Standalone: 4.36's home-network check ran on the scheduler's thread. Two
controllers that connect but don't answer held it ~9 s each, so the 11:00 PM
"off" went out late. Run: python3 tests/repro_min_lanwatch_stall.py [--fixed]"""
import sys, threading, time
FIXED = "--fixed" in sys.argv
SILENT = 0.45                      # stands in for 9 s (3 s, then asked again for 6)
def read_switch(dev): time.sleep(SILENT); return None    # connects, never answers
def watch():                       # the check: each controller in turn
    for dev in ("Deck", "Front"): read_switch(dev)
start = time.monotonic()
sent_off_at = None
for tick in range(2):              # the scheduler's loop: tick 0 runs the check, tick 1 is 11:00 PM
    if tick == 0:
        threading.Thread(target=watch, daemon=True).start() if FIXED else watch()
    else:
        sent_off_at = time.monotonic() - start            # "off" is sent now
if sent_off_at > SILENT:
    print(f"BUG: the 11:00 PM off waited {sent_off_at:.2f} s behind the check (about 18 s for real)")
    sys.exit(1)
print(f"OK: the off went out after {sent_off_at:.3f} s; the check runs beside the schedule")
