"""Standalone: Chris, Dec 3. Flyers at 7:30 PM, game-time lights on: no team
colors, and nothing under Coming up. A team's game-time rules (one per start
time) share an order; the schedule's window cache was keyed by (order, date),
so the 6:45 PM rule's "no game tonight" answered for the 7:15 PM rule too.
Run: python3 tests/repro_min_gametime_shared_order.py [--fixed]"""
import sys

FIXED = "--fixed" in sys.argv


class Rule:
    def __init__(self, name, order, nights):
        self.name, self.order, self.nights = name, order, nights

    def window(self, night):
        return self.name if night in self.nights else None


rules = [Rule("Flyers game time (6:45 PM)", 7, {"Nov 3"}), Rule("Flyers game time (7:15 PM)", 7, {"Dec 3"})]
cache = {}


def window(rule, night):
    key = (id(rule), night) if FIXED else (rule.order, night)     # 4.34.6: the rule itself
    if key not in cache:
        cache[key] = rule.window(night)
    return cache[key]


tonight = [w for r in rules if (w := window(r, "Dec 3"))]
if not tonight:
    print("BUG: the 7:15 PM game-time rule wasn't seen on Dec 3 (the 6:45 PM rule's answer was used)")
    sys.exit(1)
print(f"OK: {tonight[0]} runs on Dec 3")
