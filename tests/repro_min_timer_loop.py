"""Standalone (no app, no network): Chris's log, Nov 27, 11:11 to 11:51 PM.
After a hand-over to the controller's own timers, Trimlight's cloud keeps
Timer mode (a switch over the home network never reaches it), and each of its
reads puts the controller back into Timer mode, where the controller's own
calendar turns the lights on. Run: python3 tests/repro_min_timer_loop.py [--fixed]"""
import sys

FIXED = "--fixed" in sys.argv
cloud, controller, on_times = 2, 2, 0          # after Quit: Timer mode in both
for minute in range(0, 60, 5):                 # a read every 5 minutes, 11 PM to midnight
    controller = cloud                         # the read sets the controller as the cloud has it
    if controller == 2:
        on_times += 1                          # its own calendar: lights on
    controller = 0                             # EaveLuxOS: off over the home network
    if FIXED and cloud == 2:
        cloud = 0                              # the fix: the cloud is told the switch too
if on_times > 1:
    print(f"BUG: the lights came on {on_times} times after 11 PM")
else:
    print("OK: after taking the lights back, the cloud no longer puts the controller into Timer mode")
sys.exit(1 if on_times > 1 else 0)
