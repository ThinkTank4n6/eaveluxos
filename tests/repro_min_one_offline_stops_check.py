"""4.43.2 review #1: one controller that Trimlight's cloud calls offline (code
12003) stopped the check of every controller. Prints BUG or OK; --fixed runs
the fixed rule. No network: the cloud is a stand-in."""
import sys

class TrimlightError(Exception):
    def __init__(self, code): super().__init__(f"code {code}"); self.code = code

def get_device(dev):                      # the Deck is unplugged: the cloud answers 12003
    if dev == "deck": raise TrimlightError(12003)
    return {"connectivity": 1, "switchState": 0}

def read_devices(devs, fixed):
    out = []
    for d in devs:
        try:
            det = get_device(d)
        except TrimlightError as e:
            if not fixed or e.code != 12003: raise
            det = {"connectivity": 0, "switchState": None}   # offline, and the rest still checked
        out.append({"id": d, "online": det["connectivity"] == 1, "switch": det["switchState"]})
    return out

try:
    snap = read_devices(["house", "deck"], "--fixed" in sys.argv)
    print("OK: House checked (lights %s), Deck marked offline" % snap[0]["switch"])
except TrimlightError:
    print("BUG: the House wasn't checked either, and the Deck wasn't marked offline")
