"""Standalone (no app, no network): Chris's log, Nov 28, 12:00 to 12:30 AM
(4.28.2): "Trimlight's cloud reported: before off; now on", and the lights
kept coming back on. 4.29.1 told the cloud the switch only while it had Timer
mode; here it had a plain "on". Run: python3 tests/repro_min_cloud_on_loop.py [--fixed]"""
import sys

FIXED = "--fixed" in sys.argv
cloud, on_times = 1, 0                     # the cloud still has the lights on
for minute in range(0, 30, 6):
    if cloud in (1, 2):
        on_times += 1                      # the cloud turns them back on
    # EaveLuxOS turns them off over the home network, and tells the cloud...
    if cloud == 2 or (FIXED and cloud == 1):
        cloud = 0                          # ...4.29.1 only for Timer mode; 4.33.1 also for "on"
if on_times > 1:
    print(f"BUG: the lights came back on {on_times} times in half an hour")
else:
    print("OK: lights off tells a cloud that still has them on, and they stay off")
sys.exit(1 if on_times > 1 else 0)
