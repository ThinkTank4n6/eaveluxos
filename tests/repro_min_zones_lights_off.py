"""Standalone (no app, no network): Chris, Nov 29, 11:18 AM. My pattern (a
zones show) started while the schedule had the lights off. The frames went
out, but a controller that's off doesn't show them, so the roofline stayed
dark. Run: python3 tests/repro_min_zones_lights_off.py [--fixed]"""
import sys

FIXED = "--fixed" in sys.argv


class Controller:
    def __init__(self):
        self.on, self.showing = False, None

    def power(self, on):
        self.on = on

    def frame(self, colors):
        if self.on:                        # live frames show only while it's on
            self.showing = colors


ctl = Controller()                         # the schedule had the lights off
if FIXED:
    ctl.power(True)                        # 4.34.1: the show switches them on first
for _ in range(10):
    ctl.frame(["#FF0000", "#00C000", "#FFFFFF"])
if ctl.showing is None:
    print("BUG: the show sent 10 frames and the lights showed none of them (the controller was off)")
    sys.exit(1)
print("OK: the lights came on and showed the pattern")
