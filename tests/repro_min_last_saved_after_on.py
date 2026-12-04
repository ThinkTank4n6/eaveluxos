"""Standalone: Chris, Nov 30 and Dec 2-3. 0-Security (saved pattern 14) was
shown by number at 6 AM. At sunset EaveLuxOS switched the lights on and sent
Christmas 1.5 seconds later; the controller, still starting, then brought
back its last pattern shown by number, and 0-Security showed all evening.
Run: python3 tests/repro_min_last_saved_after_on.py [--fixed]"""
import sys

FIXED = "--fixed" in sys.argv


class Controller:
    STARTUP = 5.0                                # seconds until it brings back its last saved pattern

    def __init__(self):
        self.last_saved, self.showing, self.events = 14, None, []

    def at(self, t, what, value=None):
        self.events.append((t, what, value))

    def run(self):
        on_at = None
        for t, what, value in sorted(self.events + [], key=lambda e: e[0]):
            if what == "on":
                on_at = t
                self.events.append((t + self.STARTUP, "resume", None))
        for t, what, value in sorted(self.events, key=lambda e: e[0]):
            if what == "show":
                self.showing = value
            elif what == "resume":
                self.showing = f"saved {self.last_saved}"
        return self.showing


c = Controller()
c.at(0.0, "on")
c.at(1.5, "show", "Christmas")
if FIXED:                                        # 4.34.5: sent again at 8 and 16 seconds after "on"
    c.at(8.0, "show", "Christmas")
    c.at(16.0, "show", "Christmas")
shown = c.run()
if shown != "Christmas":
    print(f"BUG: Christmas was sent and taken, but the lights show {shown} (0-Security)")
    sys.exit(1)
print("OK: the lights show Christmas")
