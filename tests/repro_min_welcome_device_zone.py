"""Standalone: 4.40's Welcome home sent its pattern to every controller. A
zone's bulb numbers belong to one controller ("Porch": bulbs 5-14 of Front),
so the Deck lit its own bulbs 5-14 too. Run: python3 tests/repro_min_welcome_device_zone.py [--fixed]"""
import sys
FIXED = "--fixed" in sys.argv
zone = {"name": "Porch", "start": 5, "end": 14, "device": "FRONT"}
controllers = {"FRONT": 107, "DECK": 92}             # bulbs on each
lit = {}
def flash(dev, start, end, total): lit[dev] = (start, end, total)
if FIXED and zone.get("device"):
    d = zone["device"]; flash(d, zone["start"], zone["end"], controllers[d])        # that controller only
else:
    for d in controllers:                            # every controller, numbered as one house
        flash(d, zone["start"], zone["end"], max(controllers.values()))
if "DECK" in lit:
    print(f"BUG: the Deck lit bulbs {lit['DECK'][0]}-{lit['DECK'][1]} for the Front porch's welcome")
    sys.exit(1)
print(f"OK: only the Front controller lit its bulbs {lit['FRONT'][0]}-{lit['FRONT'][1]} (of {lit['FRONT'][2]})")
